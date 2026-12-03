"""Test-retest of single-sample conditions (M7/M8f were run once per condition).

build : runs/m8f2_tasks.jsonl, a second independent sample of blind_data_abspop and blind_nodata_abspop for all pairs;
        runs/m7r2_tasks.jsonl, the same for mech_nodata_nopop and blind_nodata_nopop (used by the 3.13 contrasts);
        runs/m7r2b_tasks.jsonl, the remaining six M7 conditions.
score : agreement between the two samples, and whether the key abstract-population results replicate in sample 2 alone
        and with the two samples averaged:
        - LLM vs Bayes (all pairs and double-probe-negative pairs),
        - early-data gain given the abstract population.
        For M7, the 3.13 contrasts (mechanism vs Bayes; matched identity cue) before/after the cut on two-sample averages,
        and all eight M7 cells and the s15 contrasts on sample 2 and on averages.
        Writes report/s25_retest.json.
Usage: python scripts/s25_retest.py build | score
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from s15_population_forecast import MODELS  # noqa: E402
from s19_review_checks import load_pairs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONDS = ("blind_data_abspop", "blind_nodata_abspop")
RNG = np.random.default_rng(25)
NB = 1000


M7_CONDS = ("mech_nodata_nopop", "blind_nodata_nopop")
M7_REST = ("blind_data_nopop", "mech_data_nopop", "blind_nodata_pop", "blind_data_pop", "mech_nodata_pop", "mech_data_pop")


def build() -> None:
    rows = [dict(t, id=t["id"] + "_r2") for t in map(json.loads, open(ROOT / "runs/m8f_tasks.jsonl")) if t["cond"] in CONDS]
    (ROOT / "runs/m8f2_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    rows7 = [dict(t, id=t["id"] + "_r2") for t in map(json.loads, open(ROOT / "runs/m7_tasks.jsonl")) if t["cond"] in M7_CONDS]
    (ROOT / "runs/m7r2_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows7))
    rows7b = [dict(t, id=t["id"] + "_r2") for t in map(json.loads, open(ROOT / "runs/m7_tasks.jsonl")) if t["cond"] in M7_REST]
    (ROOT / "runs/m7r2b_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows7b))
    print("m8f2 tasks", len(rows), "| m7r2 tasks", len(rows7), "| m7r2b tasks", len(rows7b))


def _preds(name: str, conds=CONDS) -> pd.DataFrame:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    rows = []
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used") and t["cond"] in conds:
            rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "model": t["model"], "cond": t["cond"],
                         "pred": max(0.0, float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100)})
    return pd.DataFrame(rows)


def boot(df: pd.DataFrame, stat) -> list:
    drugs = df.drug.unique()
    g = {d: df[df.drug == d] for d in drugs}
    vals = [stat(pd.concat([g[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return [round(float(stat(df)), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score() -> None:
    _, P, _, recog = load_pairs()
    K = pd.read_csv(ROOT / "report/m11_outcome_knowledge.tsv", sep="\t")[["later_nct", "model", "claim"]]
    a, b = _preds("m8f"), _preds("m8f2")
    W = a.merge(b, on=["unit_id", "later_nct", "model", "cond"], suffixes=("_1", "_2")).merge(P, on=["unit_id", "later_nct"])
    W = W.merge(K, on=["later_nct", "model"], how="left")
    W["dneg"] = pd.Series([not recog.get((l, m), False) for l, m in zip(W.later_nct, W.model)], index=W.index) & ~W.claim.astype(bool)
    W["pred_avg"] = (W.pred_1 + W.pred_2) / 2
    out = {"n_rows": int(len(W)), "agreement": {}, "results": {}}
    dw = lambda d, c: float(c(d).groupby(d.drug).mean().mean())
    for m in MODELS:
        out["agreement"][m] = {c: {"pearson_r": round(float(g.pred_1.corr(g.pred_2)), 3), "mean_abs_diff_pp": round(float((g.pred_1 - g.pred_2).abs().mean() * 100), 2),
                                   "mae_1": round(float((g.pred_1 - g.later).abs().mean()), 4), "mae_2": round(float((g.pred_2 - g.later).abs().mean()), 4),
                                   "mae_avg": round(float((g.pred_avg - g.later).abs().mean()), 4)}
                               for c, g in W[W.model == m].groupby("cond")}
        w = W[W.model == m].pivot_table(index=["unit_id", "later_nct", "drug", "shr", "later", "dneg"], columns="cond", values=["pred_1", "pred_2", "pred_avg"]).reset_index()
        w.columns = ["_".join(x for x in c if x) for c in w.columns]
        res = {}
        for s in ("pred_1", "pred_2", "pred_avg"):
            vs_bayes = lambda d, s=s: (d.shr - d.later).abs() - (d[f"{s}_blind_data_abspop"] - d.later).abs()
            gain = lambda d, s=s: (d[f"{s}_blind_nodata_abspop"] - d.later).abs() - (d[f"{s}_blind_data_abspop"] - d.later).abs()
            res[s] = {sub: {"llm_vs_bayes": boot(g, lambda d: float(vs_bayes(d).mean())), "llm_vs_bayes_drug_weighted": boot(g, lambda d: dw(d, vs_bayes)),
                            "data_gain_given_abspop": boot(g, lambda d: float(gain(d).mean())), "n": int(len(g))}
                      for sub, g in (("all", w), ("double_negative", w[w.dneg]))}
        out["results"][m] = res
    if (ROOT / "runs/m7r2/results.jsonl").exists():
        out["m7_identity"] = m7_identity(P)
    if (ROOT / "runs/m7r2b/results.jsonl").exists():
        out["m7_full"] = m7_full(P)
    (ROOT / "report/s25_retest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["agreement"], indent=1))
    print(json.dumps(out.get("m7_identity", {}), indent=1))
    for m, r in out["results"].items():
        for s, x in r.items():
            for sub, v in x.items():
                print(m, s, sub, v["n"], "vsB", v["llm_vs_bayes"], "dw", v["llm_vs_bayes_drug_weighted"], "gain", v["data_gain_given_abspop"])


def m7_identity(P: pd.DataFrame) -> dict:
    """Retest of the M7 identity conditions and the 3.13 contrasts recomputed on two-sample averages (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(251)
    from s22_temporal import CUT, _later
    recs = _later()
    rp = {n: pd.to_datetime(((recs[n]["protocolSection"].get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date")) for n in P.later_nct.unique()}
    a, b = _preds("m7", M7_CONDS), _preds("m7r2", M7_CONDS)
    W = a.merge(b, on=["unit_id", "later_nct", "model", "cond"], suffixes=("_1", "_2")).merge(P, on=["unit_id", "later_nct"])
    W["pred_avg"] = (W.pred_1 + W.pred_2) / 2
    out = {"agreement": {m: {c: {"pearson_r": round(float(g.pred_1.corr(g.pred_2)), 3), "mean_abs_diff_pp": round(float((g.pred_1 - g.pred_2).abs().mean() * 100), 2)}
                             for c, g in W[W.model == m].groupby("cond")} for m in MODELS}, "contrasts": {}}
    shared = None
    for m in MODELS:
        w = W[W.model == m].pivot_table(index=["unit_id", "later_nct", "drug", "shr", "later"], columns="cond", values=["pred_1", "pred_2", "pred_avg"]).reset_index()
        w.columns = ["_".join(x for x in c if x) for c in w.columns]
        w["post"] = w.later_nct.map(rp) >= CUT
        if shared is None:
            shared = [d for d, g in w.groupby("drug").post if g.any() and (~g).any()]
        res = {}
        for s_ in ("pred_1", "pred_2", "pred_avg"):
            e = lambda d, c, s_=s_: (d[f"{s_}_{c}"] - d.later).abs()
            w[f"ia_{s_}"] = (w.shr - w.later).abs() - e(w, "mech_nodata_nopop")
            w[f"idm_{s_}"] = e(w, "blind_nodata_nopop") - e(w, "mech_nodata_nopop")
            for k in ("ia", "idm"):
                col = f"{k}_{s_}"
                ws = w[w.drug.isin(shared)]

                def within(d, col=col):
                    g = d.groupby(["drug", "post"])[col].mean().unstack()
                    return float((g[True] - g[False]).mean())
                drugs = ws.drug.unique()
                vals = [within(pd.concat([ws[ws.drug == x].assign(drug=f"{x}_{i}") for i, x in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
                res[col] = {"pre": boot(w[~w.post], lambda d, col=col: float(d[col].mean())), "post": boot(w[w.post], lambda d, col=col: float(d[col].mean())),
                            "post_minus_pre": boot(w, lambda d, col=col: float(d[d.post][col].mean() - d[~d.post][col].mean())),
                            "within_drug_post_minus_pre": [round(within(ws), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]}
        out["contrasts"][m] = res
    RNG = main_rng
    return out


M7_CONTRASTS = {  # same definitions as s15 (positive = the second condition has lower error)
    "population_effect_blind_with_data": ("blind_data_nopop", "blind_data_pop"),
    "population_effect_mech_no_data": ("mech_nodata_nopop", "mech_nodata_pop"),
    "identity_effect_with_pop_no_data": ("blind_nodata_pop", "mech_nodata_pop"),
    "identity_effect_with_pop_and_data": ("blind_data_pop", "mech_data_pop"),
    "identity_effect_no_pop_no_data": ("blind_nodata_nopop", "mech_nodata_nopop"),
    "evidence_effect_mech_pop": ("mech_nodata_pop", "mech_data_pop"),
    "evidence_effect_blind_pop": ("blind_nodata_pop", "blind_data_pop"),
    "evidence_effect_mech_nopop": ("mech_nodata_nopop", "mech_data_nopop"),
    "blind_pop_data_vs_mech_nopop_nodata": ("mech_nodata_nopop", "blind_data_pop"),
}


def m7_full(P: pd.DataFrame) -> dict:
    """All 8 M7 conditions with two samples: agreement, cell MAE and the s15 contrasts on sample 2 and on averages (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(252)
    allc = M7_CONDS + M7_REST
    a = _preds("m7", allc)
    b = pd.concat([_preds("m7r2", M7_CONDS), _preds("m7r2b", M7_REST)])
    W = a.merge(b, on=["unit_id", "later_nct", "model", "cond"], suffixes=("_1", "_2")).merge(P, on=["unit_id", "later_nct"])
    W["pred_avg"] = (W.pred_1 + W.pred_2) / 2
    out = {"n_rows": int(len(W)), "agreement": {}, "cell_mae": {}, "contrasts": {}}
    for m in MODELS:
        g = W[W.model == m]
        out["agreement"][m] = {c: {"pearson_r": round(float(x.pred_1.corr(x.pred_2)), 3), "mean_abs_diff_pp": round(float((x.pred_1 - x.pred_2).abs().mean() * 100), 2)}
                               for c, x in g.groupby("cond")}
        out["cell_mae"][m] = {c: {s_: round(float((x[s_] - x.later).abs().mean()), 4) for s_ in ("pred_1", "pred_2", "pred_avg")} for c, x in g.groupby("cond")}
        res = {}
        for s_ in ("pred_1", "pred_2", "pred_avg"):
            w = g.pivot_table(index=["unit_id", "later_nct", "drug", "later"], columns="cond", values=s_).reset_index()
            res[s_] = {k: boot(w.assign(d_=(w[x] - w.later).abs() - (w[y] - w.later).abs()), lambda d: float(d.d_.mean())) for k, (x, y) in M7_CONTRASTS.items()}
        out["contrasts"][m] = res
    out["cell_mae_model_average"] = {c: {s_: round(float(np.mean([out["cell_mae"][m][c][s_] for m in MODELS])), 4) for s_ in ("pred_1", "pred_2", "pred_avg")} for c in allc}
    RNG = main_rng
    return out


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
