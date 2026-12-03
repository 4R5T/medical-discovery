"""Register a transparent statistical baseline for the prospective test (PREREGISTRATION.md, amendment 1).

Trains the s23 structured-feature ridge on all 199 retrospective pairs (known later outcomes) and predicts the
prospective registry pairs before their results exist. M6 relation labels do not exist for prospective pairs, so the
registered model uses the abstract-population indicators, Bayes estimate, solid/heme, later phase 3 and log early n.
Variant and penalty are chosen by leave-one-drug-out MAE on the retrospective pairs; the model is then refit on all
of them. Writes report/m5_feature_baseline_predictions.tsv and report/m5_feature_baseline_model.json.
Usage: python scripts/s24_register_feature_baseline.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from s19_review_checks import load_pairs  # noqa: E402
from s23_strong_baseline import ALPHAS, ridge_fit, text_features  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["biomarker_selected", "first_line", "later_line", "relapsed_refractory", "non_metastatic", "shr", "heme", "later_phase3", "log_early_n"]


def features(pairs: pd.DataFrame, abstract: dict, phase3: list, D: pd.DataFrame) -> pd.DataFrame:
    T = pd.DataFrame([text_features(abstract[n]) for n in pairs.later_nct], index=pairs.index)
    X = T.assign(shr=pairs.shr.values, heme=(pairs.unit_id.map(D.domain) == "heme").astype(float).values, later_phase3=phase3,
                 log_early_n=np.log(pairs.unit_id.map(D.evaluable).values.astype(float)))
    return X[FEATURES].astype(float)


def lodo_mae(X: np.ndarray, y: np.ndarray, drug: np.ndarray, off: np.ndarray, a: float) -> float:
    errs = [np.abs(np.clip(off[drug == d] + ridge_fit(X[drug != d], (y - off)[drug != d], a)(X[drug == d]), 0, 1) - y[drug == d]).mean()
            for d in np.unique(drug)]
    return float(np.mean(errs))


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    _, P, _, _ = load_pairs()
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}
    ph = [float("PHASE3" in ((recs[n]["protocolSection"].get("designModule") or {}).get("phases", []) or [])) for n in P.later_nct]
    Xr = features(P, json.load(open(ROOT / "data/m8_abstract_population.json")), ph, D)
    A = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    A = A.assign(shr=A.bayes_pred)
    Xp = features(A, json.load(open(ROOT / "data/m9_abstract_population_prospective.json")), [float("PHASE3" in str(p)) for p in A.later_phase], D)
    y, drug = P.later.values, P.drug.values
    grid = {(v, a): lodo_mae(Xr.values, y, drug, P.shr.values if v == "ridge_offset_bayes" else np.zeros(len(y)), a)
            for v in ("ridge_all", "ridge_offset_bayes") for a in ALPHAS}
    (v, a), mae = min(grid.items(), key=lambda kv: kv[1])
    off_r = P.shr.values if v == "ridge_offset_bayes" else np.zeros(len(y))
    off_p = A.shr.values if v == "ridge_offset_bayes" else np.zeros(len(A))
    f = ridge_fit(Xr.values, y - off_r, a)
    A["feature_baseline_pred"] = np.clip(off_p + f(Xp.values), 0, 1).round(4)
    A[["unit_id", "later_nct", "drug", "bayes_pred", "feature_baseline_pred"]].to_csv(ROOT / "report/m5_feature_baseline_predictions.tsv", sep="\t", index=False)
    eb = np.abs(P.shr - P.later)
    info = {"selection_metric": "drug-weighted LODO MAE (mean of per-drug MAE), as in the pre-registered primary metric",
            "variant": v, "alpha": a, "retrospective_lodo_mae_drug_weighted": round(mae, 4),
            "retrospective_bayes_mae_drug_weighted": round(float(eb.groupby(P.drug).mean().mean()), 4),
            "retrospective_bayes_mae_pair_weighted": round(float(eb.mean()), 4),
            "features": FEATURES, "n_train_pairs": int(len(P)), "n_prospective_pairs": int(len(A)),
            "grid_lodo_mae": {f"{k[0]}@{k[1]:g}": round(m, 4) for k, m in grid.items()},
            "prospective_feature_prevalence": {c: round(float(Xp[c].mean()), 3) for c in FEATURES if Xp[c].isin([0, 1]).all()}}
    (ROOT / "report/m5_feature_baseline_model.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
