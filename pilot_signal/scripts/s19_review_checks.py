"""Checks requested by the independent (cross-vendor) review, using existing outputs only.

1. Interaction: is the early-data gain larger when the recognition probe does not detect the trial? (M8, abstract population)
2. Drug-weighted sensitivity for the key contrasts (average within drug first, then across drugs).
3. Statistical transport baseline: leave-one-drug-out linear model  later ~ Bayes + population-relation dummies (M6 labels),
   i.e. the same coarse population information as the abstract text, compared with the LLM on probe-negative pairs.
4. Selectivity: paired bootstrap CI for (model precision - Bayes precision at the same pursue rate).
5. Pairing structure: later trials reused across units / drugs.
Writes report/s19_review_checks.json.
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
RNG = np.random.default_rng(19)
NB = 1000


def _results(name):
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        if r.get("ok") and not r.get("tool_used") and r["id"] in tasks:
            yield tasks[r["id"]], r.get("parsed") or {}


def ci(vals, est):
    return [round(float(est), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def boot_drug(df, stat):
    drugs = df.drug.unique()
    groups = {d: df[df.drug == d] for d in drugs}
    # relabel repeated drugs within a draw so drug-weighted statistics keep the sampling weights
    return ci([stat(pd.concat([groups[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)], stat(df))


def load_pairs():
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    Di = D.set_index("unit_id")
    P = pairs(D)
    P["shr"] = P.unit_id.map(Di.shrunk_orr)
    P["later"] = P.lr / P.ln
    rel = {(t["unit_id"], t["later_nct"]): p.get("relation") for t, p in _results("m6") if t["model"] == "gpt-6.2-sol"}
    P["relation"] = [rel.get(k, "other") for k in zip(P.unit_id, P.later_nct)]
    recog = {}
    for t, p in _results("m8ra"):
        u = Di.loc[t["unit_id"]]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        recog[(t["later_nct"], t["model"])] = mentions_drug(str(p.get("drug_guess", "")), al) or t["later_nct"] in str(p.get("nct_guess", "")).upper()
    F = pd.DataFrame([{"unit_id": t["unit_id"], "later_nct": t["later_nct"], "model": t["model"], "cond": t["cond"],
                       "pred": max(0.0, float(p.get("predicted_orr_pct", np.nan)) / 100)} for name in ("m7", "m8f") for t, p in _results(name)])
    return D, P, F, recog


def interaction(P, F, recog):
    out = {}
    for m in MODELS:
        g = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
        g["gain"] = (g.blind_nodata_abspop - g.later).abs() - (g.blind_data_abspop - g.later).abs()
        g["probe_neg"] = [not recog.get((l, m), False) for l in g.later_nct]
        stat = lambda d: d[d.probe_neg].gain.mean() - d[~d.probe_neg].gain.mean()
        out[m] = {"gain_probe_negative": round(float(g[g.probe_neg].gain.mean()), 4), "gain_probe_positive": round(float(g[~g.probe_neg].gain.mean()), 4),
                  "difference": boot_drug(g, stat), "n_neg": int(g.probe_neg.sum()), "n_pos": int((~g.probe_neg).sum())}
    return out


def drug_weighted(P, F, recog):
    """Key contrasts with every drug weighted equally (mean within drug, then across drugs)."""
    out = {}
    for m in MODELS:
        g = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
        e = lambda c: (g[c] - g.later).abs()
        g = g.assign(e_bayes=(g.shr - g.later).abs(), e_mech=e("mech_nodata_nopop"), e_mechdata=e("mech_data_nopop"), e_blinddata=e("blind_data_nopop"),
                     e_abs=e("blind_nodata_abspop"), e_absdata=e("blind_data_abspop"))
        g["probe_neg"] = [not recog.get((l, m), False) for l in g.later_nct]
        dw = lambda d, a, b: float((d[a] - d[b]).groupby(d.drug).mean().mean())
        res = {}
        for name, (a, b), sub in [("mech_vs_bayes", ("e_bayes", "e_mech"), g), ("data_gain_given_mech", ("e_mech", "e_mechdata"), g),
                                  ("blind_data_vs_bayes", ("e_bayes", "e_blinddata"), g),
                                  ("probe_neg_absdata_vs_bayes", ("e_bayes", "e_absdata"), g[g.probe_neg]),
                                  ("probe_neg_data_gain_given_abs", ("e_abs", "e_absdata"), g[g.probe_neg])]:
            res[name] = {"pair_weighted": round(float((sub[a] - sub[b]).mean()), 4), "drug_weighted": boot_drug(sub, lambda d, a=a, b=b: dw(d, a, b))}
        out[m] = res
    return out


def stat_transport_baseline(P, F, recog):
    """LODO OLS: later ~ shr + relation dummies. Same coarse population info, no language model at prediction time."""
    X = pd.get_dummies(P.relation, prefix="rel", drop_first=True).astype(float)
    X.insert(0, "shr", P.shr)
    X.insert(0, "const", 1.0)
    pred = np.zeros(len(P))
    for d in P.drug.unique():
        tr, te = (P.drug != d).values, (P.drug == d).values
        b = np.linalg.lstsq(X.values[tr], P.later.values[tr], rcond=None)[0]
        pred[te] = X.values[te] @ b
    P = P.assign(stat_pred=np.clip(pred, 0, 1))
    out = {"overall_mae_stat_baseline": round(float((P.stat_pred - P.later).abs().mean()), 4), "overall_mae_bayes": round(float((P.shr - P.later).abs().mean()), 4), "models": {}}
    for m in MODELS:
        g = F[(F.model == m) & (F.cond == "blind_data_abspop")].merge(P, on=["unit_id", "later_nct"])
        g = g[[not recog.get((l, m), False) for l in g.later_nct]]
        g = g.assign(e_llm=(g.pred - g.later).abs(), e_stat=(g.stat_pred - g.later).abs(), e_bayes=(g.shr - g.later).abs())
        out["models"][m] = {"n_probe_negative": int(len(g)), "mae_llm_absdata": round(float(g.e_llm.mean()), 4), "mae_stat_baseline": round(float(g.e_stat.mean()), 4),
                            "mae_bayes": round(float(g.e_bayes.mean()), 4), "llm_minus_stat": boot_drug(g, lambda d: float((d.e_stat - d.e_llm).mean()))}
    return out


def selectivity_ci():
    P = pd.read_csv(ROOT / "report/m2_unit_predictions.tsv", sep="\t")
    P = P[P.later_mono_evaluable.fillna(0) >= 10].copy()
    P["confirmed"] = P.later_mono_responders / P.later_mono_evaluable >= 0.2
    out = {}
    for m in MODELS:
        g = P[(P.model == m) & (P.variant == "masked")].copy()
        g["pick"] = g.recommend >= 0.5

        def stat(d):
            k = int(d.pick.sum())
            if k == 0 or k == len(d):
                return np.nan
            top = d.p_orr_ge20.rank(ascending=False, method="first") <= k
            return float(d[d.pick].confirmed.mean() - d[top].confirmed.mean())

        vals = []
        drugs = g.drug.unique()
        for _ in range(NB):
            s = pd.concat([g[g.drug == d] for d in RNG.choice(drugs, len(drugs))])
            vals.append(stat(s))
        vals = [v for v in vals if not np.isnan(v)]
        out[m] = ci(vals, stat(g))
    return out


def pairing_structure(P):
    by_later = P.groupby("later_nct").agg(units=("unit_id", "nunique"), drugs=("drug", "nunique"))
    return {"pairs": int(len(P)), "later_trials": int(len(by_later)), "later_trials_used_by_>1_unit": int((by_later.units > 1).sum()),
            "later_trials_used_by_>1_drug": int((by_later.drugs > 1).sum()), "max_pairs_per_drug": int(P.groupby("drug").size().max()),
            "median_pairs_per_drug": float(P.groupby("drug").size().median())}


def main() -> None:
    D, P, F, recog = load_pairs()
    out = {"pairing_structure": pairing_structure(P), "interaction_recognition_x_evidence": interaction(P, F, recog),
           "drug_weighted": drug_weighted(P, F, recog), "statistical_transport_baseline": stat_transport_baseline(P, F, recog),
           "selectivity_model_minus_bayes_same_rate": selectivity_ci(),
           "eb_prior_note": "Beta priors are fit by marginal likelihood on the EARLY responders/evaluable of all early units (inputs only); no later outcome is used."}
    (ROOT / "report/s19_review_checks.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
