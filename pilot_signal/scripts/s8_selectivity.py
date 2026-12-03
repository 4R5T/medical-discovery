"""If follow-up decisions had followed the AI (or the Bayesian rule) instead of sponsors: futile trials avoided vs signals missed.

Only units that sponsors DID follow with a monotherapy trial have an observed later outcome (selection bias): the analysis
asks, among what sponsors pursued, how well each rule would have filtered futile follow-ups (later ORR < 20%).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
THRESH = 0.20


def rule_stats(y_conf: np.ndarray, pick: np.ndarray, later_n: np.ndarray) -> dict:
    tp = int(((pick == 1) & y_conf).sum()); fp = int(((pick == 1) & ~y_conf).sum())
    fn = int(((pick == 0) & y_conf).sum()); tn = int(((pick == 0) & ~y_conf).sum())
    return {
        "pursue_rate": round(float(pick.mean()), 3),
        "precision_confirmed_among_pursued": round(tp / max(1, tp + fp), 3),
        "recall_of_confirmed": round(tp / max(1, tp + fn), 3),
        "futile_avoided": tn, "confirmed_missed": fn,
        "patients_in_avoided_futile_trials": int(later_n[(pick == 0) & ~y_conf].sum()),
        "patients_in_missed_confirmed_trials": int(later_n[(pick == 0) & y_conf].sum()),
    }


def main() -> None:
    P = pd.read_csv(ROOT / "report/m2_unit_predictions.tsv", sep="\t")
    P = P[P.later_mono_evaluable.fillna(0) >= 10].copy()
    P["later_orr"] = P.later_mono_responders / P.later_mono_evaluable
    y_all = P.groupby(["nct_id", "tumor_fine"]).later_orr.first() >= THRESH
    out = {"n_units": int(len(y_all)), "sponsor_baseline": {"pursue_rate": 1.0, "precision_confirmed_among_pursued": round(float(y_all.mean()), 3)}}
    base = P.drop_duplicates(["nct_id", "tumor_fine"]).set_index(["nct_id", "tumor_fine"])
    yb = (base.later_orr >= THRESH).values; nb = base.later_mono_evaluable.values
    out["bayes_p20_ge_0.5"] = rule_stats(yb, (base.p_orr_ge20 >= 0.5).astype(int).values, nb)
    out["raw_ge_20pct"] = rule_stats(yb, (base.raw_orr >= THRESH).astype(int).values, nb)
    for (m, v), g in P.groupby(["model", "variant"]):
        g = g.set_index(["nct_id", "tumor_fine"]).loc[base.index]
        out[f"{m}|{v}"] = rule_stats(yb, (g.recommend >= 0.5).astype(int).values, nb)
        # Bayes rule at the same pursue rate as the model (rank-matched comparison)
        k = int(round((g.recommend >= 0.5).mean() * len(g)))
        top = base.p_orr_ge20.rank(ascending=False, method="first") <= k
        out[f"{m}|{v}"]["bayes_same_rate_precision"] = round(float(yb[top.values].mean()) if k else float("nan"), 3)
    (ROOT / "report/s8_selectivity.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
