"""Transportability seed analysis (no new model calls).

Do identity-blind forecasts given an ABSTRACT later population + early data anticipate how the response rate changes
from the early cohort to the later population? Compares predicted change (pred - early raw) with actual change
(later - early raw) against the Bayes change (shrunk - raw), overall and on pairs the model did not recognise
(M8 abstract-recognition probe); groups by M6 relation label (gpt-6.2-sol classifier).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from s15_population_forecast import MODELS, pairs  # noqa: E402
from units import mentions_drug, norm_name  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(17)
BIG = 0.10


def _results(name):
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        if r.get("ok") and not r.get("tool_used") and r["id"] in tasks:
            yield tasks[r["id"]], r.get("parsed") or {}


def corr(a, b):
    return float(np.corrcoef(a, b)[0, 1])


def _resid(y, x):
    X = np.c_[np.ones(len(x)), x]
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]


def partial_beyond_bayes(g: pd.DataFrame) -> dict:
    """Partial correlation of later ORR with the forecast controlling for the Bayes estimate, and R^2 gain.
    (Change-score correlations share the early raw / Bayes term and are inflated; this is the clean test.)"""
    def pc(d):
        return float(np.corrcoef(_resid(d.later.values, d.shr.values), _resid(d.pred.values, d.shr.values))[0, 1])

    def r2(d, cols):
        X = np.c_[np.ones(len(d)), d[cols].values]
        y = d.later.values
        b = np.linalg.lstsq(X, y, rcond=None)[0]
        return float(1 - ((y - X @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum())

    drugs = g.drug.unique()
    bs = []
    for _ in range(1000):
        s = pd.concat([g[g.drug == x] for x in RNG.choice(drugs, len(drugs))])
        bs.append(pc(s))
    cs = []
    for _ in range(1000):
        s = pd.concat([g[g.drug == x] for x in RNG.choice(drugs, len(drugs))])
        if s.pred.std() > 0:
            cs.append(float(np.polyfit(s.pred, s.later, 1)[0]))
    return {"partial_corr": [round(pc(g), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
            "r2_bayes": round(r2(g, ["shr"]), 3), "r2_bayes_plus_forecast": round(r2(g, ["shr", "pred"]), 3),
            # calibration slope of truth on forecast: > 1 would mean forecasts are too conservative (compressed)
            "calibration_slope": [round(float(np.polyfit(g.pred, g.later, 1)[0]), 3), round(float(np.percentile(cs, 2.5)), 3), round(float(np.percentile(cs, 97.5)), 3)]}


def summarise(g: pd.DataFrame) -> dict:
    cm, cb = corr(g.model_delta, g.actual_delta), corr(g.bayes_delta, g.actual_delta)
    drugs = g.drug.unique()
    bs = []
    for _ in range(1000):
        s = pd.concat([g[g.drug == x] for x in RNG.choice(drugs, len(drugs))])
        bs.append(corr(s.model_delta, s.actual_delta) - corr(s.bayes_delta, s.actual_delta))
    big = g[g.actual_delta.abs() >= BIG]
    return {"n": int(len(g)), "drugs": int(len(drugs)), "corr_model": round(cm, 3), "corr_bayes": round(cb, 3),
            "corr_diff": [round(cm - cb, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
            "n_big_change": int(len(big)),
            "direction_model": round(float((np.sign(big.model_delta) == np.sign(big.actual_delta)).mean()), 3),
            "direction_bayes": round(float((np.sign(big.bayes_delta) == np.sign(big.actual_delta)).mean()), 3)}


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    Di = D.set_index("unit_id")
    P = pairs(D)
    P["raw"], P["shr"] = P.unit_id.map(Di.raw_orr), P.unit_id.map(Di.shrunk_orr)
    P["actual_delta"] = P.lr / P.ln - P.raw
    P["bayes_delta"] = P.shr - P.raw
    rel = {(t["unit_id"], t["later_nct"]): p.get("relation") for t, p in _results("m6") if t["model"] == "gpt-6.2-sol"}
    P["relation"] = [rel.get(k, "unknown") for k in zip(P.unit_id, P.later_nct)]
    recog = {}
    for t, p in _results("m8ra"):
        u = Di.loc[t["unit_id"]]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        recog[(t["later_nct"], t["model"])] = mentions_drug(str(p.get("drug_guess", "")), al) or t["later_nct"] in str(p.get("nct_guess", "")).upper()
    FA = pd.DataFrame([{"unit_id": t["unit_id"], "later_nct": t["later_nct"], "model": t["model"], "cond": t["cond"], "pred": max(0.0, float(p.get("predicted_orr_pct", np.nan)) / 100)}
                       for t, p in _results("m8f")])
    F = FA[FA.cond == "blind_data_abspop"]
    out = {"condition": "identity hidden + abstract later population + early data", "models": {}}
    for m in MODELS:
        g = F[F.model == m].merge(P, on=["unit_id", "later_nct"])
        g["model_delta"] = g.pred - g.raw
        g["recognised"] = [recog.get((l, m), False) for l in g.later_nct]
        u = g[~g.recognised]
        by_rel = {r: {"n": int(len(x)), "actual_delta": round(float(x.actual_delta.mean()), 4), "model_delta": round(float(x.model_delta.mean()), 4),
                      "bayes_delta": round(float(x.bayes_delta.mean()), 4)} for r, x in u.groupby("relation") if len(x) >= 6}
        g2 = FA[(FA.model == m) & (FA.cond == "blind_nodata_abspop")].merge(P, on=["unit_id", "later_nct"])
        g2["recognised"] = [recog.get((l, m), False) for l in g2.later_nct]
        for d_ in (u, g2):
            d_["later"] = d_.lr / d_.ln
        out["models"][m] = {"all": summarise(g), "unrecognised": summarise(u), "unrecognised_by_relation": by_rel,
                            "beyond_bayes_unrecognised": {"abstract_pop_plus_data": partial_beyond_bayes(u), "abstract_pop_only": partial_beyond_bayes(g2[~g2.recognised])}}
    (ROOT / "report/s17_transport.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
