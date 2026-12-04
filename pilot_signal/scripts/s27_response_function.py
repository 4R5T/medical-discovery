"""M13: response function of the forecast to the early ORR, identity hidden vs real drug name.

M12 measured one two-point slope (10% vs 50%). The third review noted that this cannot tell blanket anchoring from
plausibility gating, where a model updates normally when the early result is near its own impression of the drug and
discounts results far from it (robust, outlier-rejecting updating). M13 uses 6 levels, ORR 5/15/25/35/45/55% at n = 40,
and identity hidden or the real drug name, in the M12 prompt format. No later outcome is needed.

The model's impression of the drug is its own M1B estimate (drug name, tumour, year; no early data).
For each unit, the local slope between adjacent levels is binned by |segment midpoint - impression|.

Written before running:
- If anchoring is blanket, name-condition slopes are low at every distance.
- If it is plausibility gating, name-condition slopes are close to identity-hidden near the impression and fall with
  distance.

Usage: python scripts/s27_response_function.py build | score
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME  # noqa: E402
from s15_population_forecast import BLIND, MODELS, prompt  # noqa: E402
from s26_evidence_sensitivity import units, validate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
N = 40
LEVELS = (0.05, 0.15, 0.25, 0.35, 0.45, 0.55)
BINS = [0, 0.10, 0.20, 1.0]
BIN_LABELS = ["<10pp", "10-20pp", ">20pp"]
RNG = np.random.default_rng(27)
NB = 1000


def build() -> None:
    rows = []
    for u in units().itertuples():
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        als = [a for a in str(u.aliases).split("|") if a != u.drug][:8]
        for ident, line in (("blind", BLIND), ("name", f"{u.drug} (other names: {', '.join(als)})")):
            for lv in LEVELS:
                pr = prompt(line, True, None, tum, int(round(lv * N)), N, str(u.phases), str(u.first_post)[:4])
                for m in MODELS:
                    rows.append({"id": f"m13_{u.unit_id}_{ident}_{int(lv * 100):02d}_{m}", "model": m, "effort": "medium", "prompt": pr,
                                 "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": ident, "level": lv})
    (ROOT / "runs/m13_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    # follow-up: the model's prior in the SAME prompt format (real name, early results withheld), replacing M1B as the impression
    rows_p = []
    for u in units().itertuples():
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        als = [a for a in str(u.aliases).split("|") if a != u.drug][:8]
        pr = prompt(f"{u.drug} (other names: {', '.join(als)})", False, None, tum, 0, N, str(u.phases), str(u.first_post)[:4])
        for m in MODELS:
            rows_p.append({"id": f"m13p_{u.unit_id}_name_nodata_{m}", "model": m, "effort": "medium", "prompt": pr,
                           "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": "name_nodata", "level": None})
    (ROOT / "runs/m13p_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_p))
    print("M13 tasks", len(rows), "| M13p (same-format prior) tasks", len(rows_p))


def impressions() -> pd.DataFrame:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m1b_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m1b/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        v = (r.get("parsed") or {}).get("estimated_monotherapy_orr_pct")
        if t and r.get("ok") and not r.get("tool_used") and isinstance(v, (int, float)):
            rows.append({"unit_id": t["unit_id"], "model": t["model"], "impression": float(v) / 100})
    return pd.DataFrame(rows).groupby(["unit_id", "model"], as_index=False).impression.mean()


def boot(df: pd.DataFrame, stat) -> list:
    drugs = df.drug.unique()
    g = {d: df[df.drug == d] for d in drugs}
    vals = [stat(pd.concat([g[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return [round(float(stat(df)), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]


def score() -> None:
    n_ok = validate("m13")
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m13_tasks.jsonl")}
    R = pd.DataFrame([{k: tasks[r["id"]][k] for k in ("unit_id", "model", "ident", "level")} | {"pred": float(r["parsed"]["predicted_orr_pct"]) / 100}
                      for r in map(json.loads, open(ROOT / "runs/m13/results.jsonl"))])
    D = units().set_index("unit_id")
    R["drug"] = R.unit_id.map(D.drug)
    curve = R.groupby(["model", "ident", "level"]).pred.mean().unstack("level").round(4)
    seg = []
    for (u, m, i), g in R.sort_values("level").groupby(["unit_id", "model", "ident"]):
        p, lv = g.pred.values, g.level.values
        for k in range(len(lv) - 1):
            seg.append({"unit_id": u, "model": m, "ident": i, "mid": (lv[k] + lv[k + 1]) / 2, "slope": (p[k + 1] - p[k]) / (lv[k + 1] - lv[k])})
    S = pd.DataFrame(seg).merge(impressions(), on=["unit_id", "model"], how="inner")
    S["drug"] = S.unit_id.map(D.drug)
    S["dist"] = (S.mid - S.impression).abs()
    S["bin"] = pd.cut(S.dist, BINS, labels=BIN_LABELS, right=False)
    out = {"n_calls_ok": n_ok, "n": N, "levels": list(LEVELS), "mean_curve": {f"{m}|{i}": {str(k): v for k, v in row.items()} for (m, i), row in curve.iterrows()},
           "overall_slope": {}, "by_distance": {}, "name_minus_blind_by_distance": {}, "trend_name": {}}
    for m in MODELS:
        g = S[S.model == m]
        out["overall_slope"][m] = {i: boot(x, lambda d: float(d.slope.mean())) for i, x in g.groupby("ident")}
        out["by_distance"][m] = {f"{i}|{b}": {"n_segments": int(len(x)), "slope": boot(x, lambda d: float(d.slope.mean()))}
                                 for (i, b), x in g.groupby(["ident", "bin"], observed=True)}
        w = g.pivot_table(index=["unit_id", "drug", "mid", "bin"], columns="ident", values="slope", observed=True).reset_index()
        w["diff"] = w.name - w.blind
        out["name_minus_blind_by_distance"][m] = {b: boot(x, lambda d: float(d["diff"].mean())) for b, x in w.groupby("bin", observed=True)}
        near, far = w[w.bin == BIN_LABELS[0]], w[w.bin == BIN_LABELS[-1]]
        # gating predicts the name-blind gap is smaller (less negative) near the impression than far from it
        out["trend_name"][m] = boot(pd.concat([near.assign(f=0), far.assign(f=1)]),
                                    lambda d: float(d[d.f == 0]["diff"].mean() - d[d.f == 1]["diff"].mean()))
    if (ROOT / "runs/m13p/results.jsonl").exists():
        out["same_format_prior"] = same_format(pd.DataFrame(seg), D)
    (ROOT / "report/m13_response_function.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("overall_slope", "name_minus_blind_by_distance", "trend_name")}, indent=1))


def same_format(seg: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Robustness: impression = the model's own no-data forecast in the same prompt format (M13p). Separate RNG."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(271)
    n_ok = validate("m13p")
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m13p_tasks.jsonl")}
    pri = pd.DataFrame([{"unit_id": tasks[r["id"]]["unit_id"], "model": tasks[r["id"]]["model"], "prior": float(r["parsed"]["predicted_orr_pct"]) / 100}
                        for r in map(json.loads, open(ROOT / "runs/m13p/results.jsonl"))])
    imp = impressions().merge(pri, on=["unit_id", "model"])
    S = seg.merge(pri, on=["unit_id", "model"])
    S["drug"] = S.unit_id.map(D.drug)
    S["bin"] = pd.cut((S.mid - S.prior).abs(), BINS, labels=BIN_LABELS, right=False)
    out = {"n_calls_ok": n_ok, "corr_with_m1b_impression": {m: round(float(g.impression.corr(g.prior)), 3) for m, g in imp.groupby("model")},
           "by_distance": {}, "name_minus_blind_by_distance": {}, "trend_name": {}}
    for m in MODELS:
        g = S[S.model == m]
        out["by_distance"][m] = {f"{i}|{b}": {"n_segments": int(len(x)), "slope": round(float(x.slope.mean()), 4)} for (i, b), x in g.groupby(["ident", "bin"], observed=True)}
        w = g.pivot_table(index=["unit_id", "drug", "mid", "bin"], columns="ident", values="slope", observed=True).reset_index()
        w["diff"] = w.name - w.blind
        out["name_minus_blind_by_distance"][m] = {b: boot(x, lambda d: float(d["diff"].mean())) for b, x in w.groupby("bin", observed=True)}
        near, far = w[w.bin == BIN_LABELS[0]], w[w.bin == BIN_LABELS[-1]]
        out["trend_name"][m] = boot(pd.concat([near.assign(f=0), far.assign(f=1)]), lambda d: float(d[d.f == 0]["diff"].mean() - d[d.f == 1]["diff"].mean()))
    RNG = main_rng
    return out


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
