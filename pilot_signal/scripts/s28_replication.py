"""M14: out-of-sample replication of the counterfactual evidence-sensitivity results on the other early units.

M12/M12n/M13p used the 71 analysis units, whose drugs later had comparable monotherapy trials and are therefore better
known. M14 repeats the core contrast on the remaining early units, which need no later outcome:
- identity hidden vs real drug name, early ORR 10% vs 50% at n = 10 (the M12 prompt);
- the model's no-data forecast and self-reported confidence with the real name (the M13p prompt).

Questions, written before running:
(1) Is the name-condition slope again lower than identity-hidden?
(2) Does the down-weighting again rise with self-reported confidence?

Usage: python scripts/s28_replication.py build | score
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
N = 10
LEVELS = {"lo": 0.10, "hi": 0.50}
RNG = np.random.default_rng(28)
NB = 1000


def other_units() -> pd.DataFrame:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    return D[~D.unit_id.isin(set(units().unit_id))].reset_index(drop=True)


def build() -> None:
    rows = []
    for u in other_units().itertuples():
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        als = [a for a in str(u.aliases).split("|") if a != u.drug][:8]
        name = f"{u.drug} (other names: {', '.join(als)})"
        for ident, line in (("blind", BLIND), ("name", name)):
            for lv, orr in LEVELS.items():
                pr = prompt(line, True, None, tum, int(round(orr * N)), N, str(u.phases), str(u.first_post)[:4])
                for m in MODELS:
                    rows.append({"id": f"m14_{u.unit_id}_{ident}_{lv}_{m}", "model": m, "effort": "medium", "prompt": pr,
                                 "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": ident, "level": lv})
        pr = prompt(name, False, None, tum, 0, N, str(u.phases), str(u.first_post)[:4])
        for m in MODELS:
            rows.append({"id": f"m14_{u.unit_id}_name_nodata_{m}", "model": m, "effort": "medium", "prompt": pr,
                         "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": "name_nodata", "level": None})
    (ROOT / "runs/m14_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M14 tasks", len(rows), "| units", other_units().shape[0], "| drugs", other_units().drug.nunique())


def boot(df: pd.DataFrame, stat) -> list:
    drugs = df.drug.unique()
    g = {d: df[df.drug == d] for d in drugs}
    vals = [stat(pd.concat([g[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return [round(float(stat(df)), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]


def score() -> None:
    n_ok = validate("m14")
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m14_tasks.jsonl")}
    rows = [{k: tasks[r["id"]][k] for k in ("unit_id", "model", "ident", "level")} | {"pred": float(r["parsed"]["predicted_orr_pct"]) / 100,
                                                                                       "conf": float(r["parsed"]["confidence"])}
            for r in map(json.loads, open(ROOT / "runs/m14/results.jsonl"))]
    R = pd.DataFrame(rows)
    U = other_units().set_index("unit_id")
    S = R[R.ident != "name_nodata"].pivot_table(index=["unit_id", "model", "ident"], columns="level", values="pred").reset_index()
    S["sens"] = (S.hi - S.lo) / (LEVELS["hi"] - LEVELS["lo"])
    w = S.pivot_table(index=["unit_id", "model"], columns="ident", values="sens").reset_index()
    C = R[R.ident == "name_nodata"][["unit_id", "model", "conf", "pred"]].rename(columns={"pred": "prior"})
    w = w.merge(C, on=["unit_id", "model"])
    w["drug"] = w.unit_id.map(U.drug)
    w["drop"] = w.blind - w.name
    out = {"n_calls_ok": n_ok, "units": int(w.unit_id.nunique()), "drugs": int(w.drug.nunique()), "models": {}}
    sp = lambda d: float(d.conf.corr(d["drop"], method="spearman"))
    for m in MODELS:
        g = w[w.model == m].copy()
        g["tercile"] = pd.qcut(g.conf.rank(method="first"), 3, labels=["low", "mid", "high"])
        out["models"][m] = {"blind_slope": boot(g, lambda d: float(d.blind.mean())), "name_slope": boot(g, lambda d: float(d.name.mean())),
                            "blind_minus_name": boot(g, lambda d: float(d["drop"].mean())), "conf_mean": round(float(g.conf.mean()), 3),
                            "spearman_conf_drop": boot(g, sp),
                            "name_slope_by_conf": {str(k): round(float(x.name.mean()), 4) for k, x in g.groupby("tercile", observed=True)},
                            "blind_slope_by_conf": {str(k): round(float(x.blind.mean()), 4) for k, x in g.groupby("tercile", observed=True)}}
    (ROOT / "report/m14_replication.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
