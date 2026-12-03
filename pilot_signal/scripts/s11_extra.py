"""Extra analyses on M4 predictions.

1. Decomposition stratified by whether the model recalled the later trial (M1B nct_hit).
2. Hybrid: LLM prior (no-data condition) updated by early data with a beta-binomial weight k (leave-one-drug-out).
3. A1 robustness of the regression slope.
Writes report/s11_extra.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(5)
K_GRID = [0.5, 1, 2, 3, 5, 8, 12, 20, 35, 60]


def boot_mean(d: pd.Series, drug: pd.Series, n=1000) -> list[float]:
    drugs = drug.unique()
    vals = [np.mean(pd.concat([d[drug == x] for x in RNG.choice(drugs, len(drugs))])) for _ in range(n)]
    return [round(float(d.mean()), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def stratified(P: pd.DataFrame, X: pd.DataFrame, D: pd.DataFrame) -> dict:
    M = P.merge(X[["nct_id", "tumor_fine", "model", "nct_hit"]].drop_duplicates(["nct_id", "tumor_fine", "model"]), on=["nct_id", "tumor_fine", "model"], how="left")
    M["err"] = (M.pred_orr - M.later_orr).abs()
    out = {}
    for (m, hit), g in M.groupby(["model", "nct_hit"]):
        w = g.pivot_table(index=["nct_id", "tumor_fine", "drug"], columns="variant", values="err").dropna(subset=["mech_nodata", "masked", "blind_data"]).reset_index()
        w = w.merge(D[["nct_id", "tumor_fine", "shrunk_orr", "later_mono_responders", "later_mono_evaluable"]], on=["nct_id", "tumor_fine"])
        bayes = (w.shrunk_orr - w.later_mono_responders / w.later_mono_evaluable).abs()
        out[f"{m}|recall={hit}"] = {"n": int(len(w)), "mae_mech_only": round(float(w.mech_nodata.mean()), 4), "mae_mech_plus_data": round(float(w.masked.mean()), 4),
                                    "mae_data_only": round(float(w.blind_data.mean()), 4), "mae_bayes": round(float(bayes.mean()), 4),
                                    "data_gain_given_mech": boot_mean(w.mech_nodata - w.masked, w.drug)}
    return out


def hybrid(P: pd.DataFrame) -> dict:
    out = {}
    for (m, var), g in P[P.variant.isin(["mech_nodata", "name_nodata"])].groupby(["model", "variant"]):
        w = g.copy()
        w["pr"] = w.pred_orr.clip(0.005, 0.995)
        hyb = lambda df, k: (df.responders + k * df.pr) / (df.evaluable + k)
        errs = []
        for d in w.drug.unique():
            tr, te = w[w.drug != d], w[w.drug == d]
            kb = min(K_GRID, key=lambda k: np.mean(np.abs(hyb(tr, k) - tr.later_orr)))
            errs.extend(np.abs(hyb(te, kb) - te.later_orr))
        out[f"{m}|{var}"] = {"n": int(len(w)), "mae_prior_only": round(float(np.mean(np.abs(w.pr - w.later_orr))), 4),
                             "mae_bayes_data_only": round(float(np.mean(np.abs(w.shrunk_orr - w.later_orr))), 4),
                             "mae_hybrid_lodo": round(float(np.mean(errs)), 4),
                             "best_k_full_sample": min(K_GRID, key=lambda k: np.mean(np.abs(hyb(w, k) - w.later_orr)))}
    return out


def slope_robustness(D: pd.DataFrame) -> dict:
    def summ(C):
        C = C.assign(later=C.later_mono_responders / C.later_mono_evaluable)
        if len(C) < 8:
            return {"n": int(len(C))}
        drugs = C.drug.unique()
        bs = []
        for _ in range(1000):
            s = pd.concat([C[C.drug == d] for d in RNG.choice(drugs, len(drugs))])
            bs.append(np.polyfit(s.raw_orr, s.later, 1)[0] if s.raw_orr.std() > 0 else np.nan)
        return {"n": int(len(C)), "drugs": int(C.drug.nunique()), "slope": round(float(np.polyfit(C.raw_orr, C.later, 1)[0]), 3),
                "ci": [round(float(np.nanpercentile(bs, 2.5)), 3), round(float(np.nanpercentile(bs, 97.5)), 3)],
                "mae_raw": round(float(np.mean(np.abs(C.raw_orr - C.later))), 4), "mae_shrunk": round(float(np.mean(np.abs(C.shrunk_orr - C.later))), 4)}
    base = D[D.later_mono_evaluable.fillna(0) >= 10]
    return {
        "main_later_n_ge10": summ(base), "later_n_ge20": summ(D[D.later_mono_evaluable.fillna(0) >= 20]),
        "solid": summ(base[base.domain == "solid"]), "heme": summ(base[base.domain == "heme"]),
        "one_unit_per_drug": summ(base.sort_values("evaluable", ascending=False).drop_duplicates("drug")),
        "early_n_ge15": summ(base[base.evaluable >= 15]), "early_n_lt15": summ(base[base.evaluable < 15]),
        "constant_baseline_mae": round(float(np.mean(np.abs((base.later_mono_responders / base.later_mono_evaluable) - (base.later_mono_responders / base.later_mono_evaluable).mean()))), 4),
    }


def temporal_split(P: pd.DataFrame, X: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Split comparable units by when the later monotherapy results were first posted (>=2023 = 'recent')."""
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from ctgov import load_records
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}

    def first_post(s):
        ds = []
        for t in str(s).split(";"):
            r = recs.get(t.split(":")[0])
            d = (((r or {}).get("protocolSection", {}).get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date")
            if d:
                ds.append(d)
        return min(ds) if ds else None

    C = D[D.later_mono_evaluable.fillna(0) >= 10].copy()
    C["recent"] = pd.to_datetime(C.later_mono_trials.map(first_post), errors="coerce").dt.year >= 2023
    key = C[["nct_id", "tumor_fine", "recent"]]
    Pm = P.merge(key, on=["nct_id", "tumor_fine"]).assign(err=lambda d: (d.pred_orr - d.later_orr).abs())
    Xm = X.merge(key, on=["nct_id", "tumor_fine"])
    out = {"recall_by_period": {f"{m}|recent={r}": round(float(v), 3) for (m, r), v in Xm.groupby(["model", "recent"]).nct_hit.mean().items()}, "cells": {}}
    for rec, g in Pm.groupby("recent"):
        b = g.drop_duplicates(["nct_id", "tumor_fine"])
        out["cells"][f"recent={rec}"] = {"units": int(len(b)), "drugs": int(b.drug.nunique()), "mae_bayes": round(float((b.shrunk_orr - b.later_orr).abs().mean()), 4)}
        w = g.pivot_table(index=["nct_id", "tumor_fine", "drug", "model"], columns="variant", values="err").reset_index()
        for m, ww in w.groupby("model"):
            out["cells"][f"recent={rec}"][m] = {v: round(float(ww[v].mean()), 4) for v in ("mech_nodata", "masked", "blind_data", "name_nodata", "named")}
            out["cells"][f"recent={rec}"][m]["add_data_change"] = boot_mean(ww.masked - ww.mech_nodata, ww.drug)
    return out


def main() -> None:
    P = pd.read_csv(ROOT / "report/m4_unit_predictions.tsv", sep="\t")
    X = pd.read_csv(ROOT / "report/m1b_rows.tsv", sep="\t")
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    Di = D.set_index("unit_id")
    X["nct_id"] = X.unit_id.map(Di.nct_id); X["tumor_fine"] = X.unit_id.map(Di.tumor_fine)
    out = {"stratified_by_recall": stratified(P, X, D), "hybrid_llm_prior_plus_bayes": hybrid(P), "a1_slope_robustness": slope_robustness(D),
           "temporal_split": temporal_split(P, X, D)}
    (ROOT / "report/s11_extra.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1)[:3000])


if __name__ == "__main__":
    main()
