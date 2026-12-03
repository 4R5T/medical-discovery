"""Stress test of the one positive LLM result: "identity-blind + abstract later population + early data beats Bayes".

1. Feature baseline: a transparent statistical model given the SAME information as the blind_data_abspop prompt.
   Features are fixed a priori from the abstract population fields (regex, no outcome-driven tuning) plus early
   Bayes ORR, solid/heme, later phase, log early n and the M6 population-relation label (all known at registration;
   the EB prior uses early data only; M6 read registry text, not results). Ridge regression with
   leave-one-drug-out (LODO) prediction and inner-LODO choice of the penalty; two variants (all features penalised;
   Bayes estimate as an unpenalised offset, features model the residual; all features plus coarse tumour dummies); the
   headline uses nested selection (variant and penalty chosen inside each outer fold); all variants are reported. The LLM is compared with it on all
   pairs, on probe-negative pairs (M8 abstract recognition), on doubly-clean pairs (also no outcome claim in M11),
   and on post-cutoff pairs (results posted from 2024-07-01).
2. Outcome knowledge within pair: does a model that recalls the later trial's ORR (M11, within 5 pp) forecast that
   pair better than a model that does not? Two-way (pair, model) fixed effects; drug bootstrap.
Writes report/s23_strong_baseline.json.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from s15_population_forecast import MODELS  # noqa: E402
from s19_review_checks import load_pairs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(23)
NB = 1000
CUT = pd.Timestamp("2024-07-01")
ALPHAS = (1.0, 10.0, 100.0, 1000.0, 10000.0)
FIELDS = ("tumor subtype", "line of therapy", "biomarker selection", "setting", "prior therapy", "other key criteria")
CONDS = ("mech_nodata_nopop", "mech_nodata_pop", "blind_nodata_pop", "blind_data_pop", "mech_data_pop", "blind_data_abspop", "blind_nodata_abspop")


def split_fields(txt: str) -> dict:
    pat = "|".join(re.escape(f) for f in FIELDS)
    parts = re.split(rf"(?:^|; )({pat}):", txt)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}


def text_features(txt: str) -> dict:
    """Pre-specified indicators from the abstract population (same text the LLM sees)."""
    f = split_fields(txt)
    line, bio, sett, prior = (f.get(k, "").lower() for k in ("line of therapy", "biomarker selection", "setting", "prior therapy"))
    later_pat = r"second|third|fourth|fifth|\blater\b|refractory|relapsed|previously treated|at least (one|1|two|2) prior|prior .*(failed|progress)"
    first_pat = r"first[- ]line|newly diagnosed|untreated|treatment[- ]na[iï]ve|no prior (systemic |anticancer )?(therapy|treatment)"
    # the line field decides when it is informative; the prior-therapy field is the fallback (QA'd on 12 random texts)
    cat = ("later" if re.search(later_pat, line) else "first" if re.search(first_pat, line) else
           "first" if re.search(first_pat, prior) else "later" if re.search(later_pat, prior + " " + sett) else "unspecified")
    return {"biomarker_selected": float(not re.match(r"\s*(no|none|not)\b", bio)),
            "first_line": float(cat == "first"), "later_line": float(cat == "later"),
            "relapsed_refractory": float(bool(re.search(r"relapsed|refractory", sett + " " + line))),
            "non_metastatic": float(bool(re.search(r"\b(neo)?adjuvant\b|\bmaintenance\b|\bconsolidation\b|(?<!un)resectable|early[- ]stage", sett + " " + line)))}


def design(P: pd.DataFrame) -> pd.DataFrame:
    abstract = json.load(open(ROOT / "data/m8_abstract_population.json"))
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    T = pd.DataFrame([text_features(abstract.get(n, "")) for n in P.later_nct], index=P.index)
    ph = [" ".join((recs[n]["protocolSection"].get("designModule") or {}).get("phases", []) or []) for n in P.later_nct]
    # only inputs known when the later trial is registered: the later evaluable n (outcome denominator) is NOT used
    X = T.assign(shr=P.shr.values, heme=(P.unit_id.map(D.domain) == "heme").astype(float).values,
                 later_phase3=[float("PHASE3" in p) for p in ph], log_early_n=np.log(P.unit_id.map(D.evaluable).values.astype(float)))
    rel = pd.get_dummies(P.relation, prefix="rel").astype(float).drop(columns=["rel_same"], errors="ignore")
    return pd.concat([X, rel], axis=1)


def ridge_fit(X, y, alpha):
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    A = Z.T @ Z + alpha * np.eye(Z.shape[1])
    b = np.linalg.solve(A, Z.T @ (y - y.mean()))
    return lambda Xn: y.mean() + ((Xn - mu) / sd) @ b


def lodo_predict(X: np.ndarray, y: np.ndarray, drug: np.ndarray, offset: np.ndarray | None = None) -> tuple[np.ndarray, list]:
    """LODO ridge with inner-LODO alpha. With `offset`, the model fits y - offset (offset enters unpenalised, coef 1)."""
    off = np.zeros(len(y)) if offset is None else offset
    y = y - off
    pred, chosen = np.zeros(len(y)), []
    for d in np.unique(drug):
        tr, te = drug != d, drug == d
        def inner_mae(a):
            errs = []
            for d2 in np.unique(drug[tr]):
                itr, ite = tr & (drug != d2), drug == d2
                errs.append(np.abs(np.clip(off[ite] + ridge_fit(X[itr], y[itr], a)(X[ite]), 0, 1) - (y + off)[ite]).mean())
            return np.mean(errs)
        a = min(ALPHAS, key=inner_mae)
        chosen.append(a)
        pred[te] = np.clip(off[te] + ridge_fit(X[tr], y[tr], a)(X[te]), 0, 1)
    return pred, chosen


def lodo_predict_nested(variants: dict, y: np.ndarray, drug: np.ndarray) -> tuple[np.ndarray, list]:
    """LODO where the variant AND the penalty are chosen inside each outer training set (inner LODO MAE).
    variants: name -> (X, offset or None). Addresses selecting the baseline on the evaluation pairs."""
    pred, chosen = np.zeros(len(y)), []
    for d in np.unique(drug):
        tr, te = drug != d, drug == d
        best = None
        for name, (X, offset) in variants.items():
            off = np.zeros(len(y)) if offset is None else offset
            yy = y - off
            for a in ALPHAS:
                errs = []
                for d2 in np.unique(drug[tr]):
                    itr, ite = tr & (drug != d2), drug == d2
                    errs.append(np.abs(np.clip(off[ite] + ridge_fit(X[itr], yy[itr], a)(X[ite]), 0, 1) - y[ite]).mean())
                if best is None or np.mean(errs) < best[0]:
                    best = (np.mean(errs), name, a)
        _, name, a = best
        X, offset = variants[name]
        off = np.zeros(len(y)) if offset is None else offset
        pred[te] = np.clip(off[te] + ridge_fit(X[tr], (y - off)[tr], a)(X[te]), 0, 1)
        chosen.append(f"{name}@{a:g}")
    return pred, chosen


def boot_drug(df: pd.DataFrame, stat) -> list:
    """Drug-cluster bootstrap. Each draw relabels repeated drugs (drug#i) so drug-weighted statistics keep the sampling weights."""
    drugs = df.drug.unique()
    g = {d: df[df.drug == d] for d in drugs}
    vals = [stat(pd.concat([g[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return [round(float(stat(df)), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def compare(g: pd.DataFrame) -> dict:
    dw = lambda d, a, b: float((d[a] - d[b]).groupby(d.drug).mean().mean())
    return {"n_pairs": int(len(g)), "n_drugs": int(g.drug.nunique()),
            "mae": {k: round(float(g[k].mean()), 4) for k in ("e_llm", "e_feat", "e_bayes")},
            "llm_better_than_feature": boot_drug(g, lambda d: float((d.e_feat - d.e_llm).mean())),
            "llm_better_than_feature_drug_weighted": boot_drug(g, lambda d: dw(d, "e_feat", "e_llm")),
            "llm_better_than_bayes": boot_drug(g, lambda d: float((d.e_bayes - d.e_llm).mean())),
            "llm_better_than_bayes_drug_weighted": boot_drug(g, lambda d: dw(d, "e_bayes", "e_llm")),
            "feature_better_than_bayes": boot_drug(g, lambda d: float((d.e_bayes - d.e_feat).mean())),
            "early_data_gain_given_abstract_pop": boot_drug(g, lambda d: float(((d.blind_nodata_abspop - d.later).abs() - d.e_llm).mean()))}


def _gamma(s: pd.DataFrame) -> float:
    s = s.assign(yy=s.y - s.groupby("pair").y.transform("mean") - s.groupby("model").y.transform("mean") + s.y.mean(),
                 kk=s.k - s.groupby("pair").k.transform("mean") - s.groupby("model").k.transform("mean") + s.k.mean())
    return float((s.yy * s.kk).sum() / (s.kk ** 2).sum())


def fe_checks(W: pd.DataFrame) -> dict:
    """Balanced-panel assumption, explicit dummy regression, informative pairs, and a direct test of the abstract-pop
    coefficient with vs without early data (paired drug bootstrap)."""
    assert W.groupby(["unit_id", "later_nct"]).model.nunique().eq(len(MODELS)).all() and not W[list(CONDS) + ["correct"]].isna().any().any()
    d = W.assign(pair=W.unit_id + "|" + W.later_nct, k=W.correct.astype(float))
    y = (d.e_bayes - (d.blind_data_abspop - d.later).abs()).values
    Xd = np.column_stack([d.k.values, pd.get_dummies(d.pair).values.astype(float), pd.get_dummies(d.model, drop_first=True).values.astype(float)])
    explicit = float(np.linalg.lstsq(Xd, y, rcond=None)[0][0])
    inf = d.groupby("pair").k.nunique() > 1
    def diff(s):
        a = _gamma(s.assign(y=s.e_bayes - (s.blind_data_abspop - s.later).abs()))
        b = _gamma(s.assign(y=s.e_bayes - (s.blind_nodata_abspop - s.later).abs()))
        return a - b
    drugs = d.drug.unique()
    grp = {x: d[d.drug == x] for x in drugs}
    vals = [diff(pd.concat([grp[x].assign(pair=grp[x].pair + f"#{i}", drug=f"{x}#{i}") for i, x in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return {"balanced_complete": True, "gamma_blind_data_abspop_explicit_dummy_ols": round(explicit, 4),
            "informative_pairs": int(inf.sum()), "informative_drugs": int(d[d.pair.isin(inf[inf].index)].drug.nunique()),
            "abspop_gamma_with_minus_without_data": [round(diff(d), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]}


def knowledge_fe(W: pd.DataFrame) -> dict:
    """adv_{p,m} = a_p + b_m + gamma * correct_{p,m}; two-way demeaning (balanced: every pair has all models, checked in fe_checks)."""
    out = {}
    for c in CONDS:
        d = W.assign(y=W.e_bayes - (W[c] - W.later).abs(), k=W.correct.astype(float), pair=W.unit_id + "|" + W.later_nct)

        gamma = _gamma
        # bootstrap resamples drugs; pair ids stay unique within a draw by suffixing the draw index
        drugs = d.drug.unique()
        grp = {x: d[d.drug == x] for x in drugs}
        vals = [gamma(pd.concat([grp[x].assign(pair=grp[x].pair + f"#{i}") for i, x in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
        out[c] = [round(gamma(d), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]
    return out


def main() -> None:
    _, P, F, recog = load_pairs()
    X = design(P)
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    Xt = pd.concat([X, pd.get_dummies(P.unit_id.map(D.tumor_coarse), prefix="tum").astype(float)], axis=1)
    y, dr = P.later.values, P.drug.values
    fits = {"ridge_all": lodo_predict(X.values.astype(float), y, dr), "ridge_offset_bayes": lodo_predict(X.values.astype(float), y, dr, offset=P.shr.values),
            "ridge_all_plus_tumor": lodo_predict(Xt.values.astype(float), y, dr)}
    fits["nested_variant_selection"] = lodo_predict_nested({"ridge_all": (X.values.astype(float), None), "ridge_offset_bayes": (X.values.astype(float), P.shr.values),
                                                            "ridge_all_plus_tumor": (Xt.values.astype(float), None)}, y, dr)
    mae = {k: float(np.abs(v[0] - y).mean()) for k, v in fits.items()}
    # headline: nested selection (variant and penalty chosen inside each outer fold), fixed after the second review; all variants reported
    best = "nested_variant_selection"
    pred, alphas = fits[best]
    P = P.assign(feat=pred, **{f"feat_{k}": v[0] for k, v in fits.items()})
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}
    P["post"] = [pd.to_datetime(((recs[n]["protocolSection"].get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date"),
                                errors="coerce") >= CUT for n in P.later_nct]
    K = pd.read_csv(ROOT / "report/m11_outcome_knowledge.tsv", sep="\t")[["later_nct", "model", "claim", "correct"]]
    W = F.pivot_table(index=["unit_id", "later_nct", "model"], columns="cond", values="pred").reset_index()
    W = W.merge(P, on=["unit_id", "later_nct"]).merge(K, on=["later_nct", "model"], how="left")
    W = W.assign(e_llm=(W.blind_data_abspop - W.later).abs(), e_feat=(W.feat - W.later).abs(), e_bayes=(W.shr - W.later).abs(),
                 probe_neg=[not recog.get((l, m), False) for l, m in zip(W.later_nct, W.model)])
    out = {"features": list(X.columns), "feature_prevalence": {c: round(float(X[c].mean()), 3) for c in X.columns if c.islower() and X[c].isin([0, 1]).all()},
           "baseline_mae_lodo": {k: round(v, 4) for k, v in mae.items()}, "baseline_used": best,
           "nested_choice_counts": {c: alphas.count(c) for c in sorted(set(alphas))},
           "overall": {"mae_feature_lodo": round(float((P.feat - P.later).abs().mean()), 4), "mae_bayes": round(float((P.shr - P.later).abs().mean()), 4),
                       "feature_better_than_bayes": boot_drug(P.assign(e_feat=(P.feat - P.later).abs(), e_bayes=(P.shr - P.later).abs()),
                                                              lambda d: float((d.e_bayes - d.e_feat).mean()))},
           "llm_vs_feature": {}, "knowledge_within_pair_fe": knowledge_fe(W),
           "knowledge_rates": {m: {"correct": round(float(g.correct.mean()), 3), "doubly_clean_pairs": int((g.probe_neg & ~g.claim).sum())} for m, g in W.groupby("model")}}
    W["dneg"] = W.probe_neg & ~W.claim
    common = W.groupby(["unit_id", "later_nct"]).dneg.transform("all")
    W["common_dneg"] = common
    subsets = lambda g: [("all", g), ("probe_negative", g[g.probe_neg]), ("doubly_clean", g[g.dneg]), ("common_double_negative", g[g.common_dneg]),
                         ("post_cutoff", g[g.post])]
    out["fe_checks"] = fe_checks(W)
    out["llm_minus_each_variant"] = {}
    for m in MODELS:
        g = W[W.model == m]
        out["llm_vs_feature"][m] = {name: compare(sub) for name, sub in subsets(g)}
        out["llm_minus_each_variant"][m] = {name: {k: boot_drug(sub, lambda d, k=k: float(((d[f"feat_{k}"] - d.later).abs() - d.e_llm).mean())) for k in fits}
                                            for name, sub in subsets(g)}
    (ROOT / "report/s23_strong_baseline.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("baseline_mae_lodo", "baseline_used", "overall", "nested_choice_counts", "feature_prevalence", "knowledge_rates")}, indent=1))
    print(json.dumps(out["fe_checks"]))
    for m, r in out["llm_vs_feature"].items():
        for s, v in r.items():
            print(m, s, v["n_pairs"], v["n_drugs"], v["mae"], "L-F", v["llm_better_than_feature"], "dw", v["llm_better_than_feature_drug_weighted"],
                  "L-B", v["llm_better_than_bayes"], "dw", v["llm_better_than_bayes_drug_weighted"])
    print(json.dumps(out["knowledge_within_pair_fe"], indent=0))


if __name__ == "__main__":
    main()
