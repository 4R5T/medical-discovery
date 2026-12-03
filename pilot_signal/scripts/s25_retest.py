"""Test-retest of the abstract-population conditions (M8f was run once per condition).

build : runs/m8f2_tasks.jsonl, a second independent sample of blind_data_abspop and blind_nodata_abspop for all pairs.
score : agreement between the two samples, and whether the key abstract-population results replicate in sample 2 alone
        and with the two samples averaged:
        - LLM vs Bayes (all pairs and double-probe-negative pairs),
        - early-data gain given the abstract population.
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


def build() -> None:
    rows = [dict(t, id=t["id"] + "_r2") for t in map(json.loads, open(ROOT / "runs/m8f_tasks.jsonl")) if t["cond"] in CONDS]
    (ROOT / "runs/m8f2_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("m8f2 tasks", len(rows))


def _preds(name: str) -> pd.DataFrame:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    rows = []
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used") and t["cond"] in CONDS:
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
    W["dneg"] = [not recog.get((l, m), False) for l, m in zip(W.later_nct, W.model)] & ~W.claim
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
    (ROOT / "report/s25_retest.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out["agreement"], indent=1))
    for m, r in out["results"].items():
        for s, x in r.items():
            for sub, v in x.items():
                print(m, s, sub, v["n"], "vsB", v["llm_vs_bayes"], "dw", v["llm_vs_bayes_drug_weighted"], "gain", v["data_gain_given_abspop"])


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
