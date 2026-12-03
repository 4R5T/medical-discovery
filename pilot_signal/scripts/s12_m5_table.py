"""Assemble the prospective prediction registry (report/m5_predictions.tsv): BHM + LLM forecasts for follow-up
trials whose results were not posted at snapshot time. The git commit containing this file timestamps the forecasts.
Scoring later: fetch each later_nct's results when posted and compare with predicted ORR / P(>=20%)."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "2026-12-02"


def _prob(x) -> float:
    v = float(x)
    return v / 100 if v > 1 else v


def main() -> None:
    P = pd.read_csv(ROOT / "data/prospective_targets.tsv", sep="\t")
    P = P[P.tier == "prospective"].copy()
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m5_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m5/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if not t or not r.get("ok") or r.get("tool_used"):
            continue
        p = r.get("parsed") or {}
        rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "col": f"{t['model']}|{t['variant']}",
                     "pred": round(max(0.0, float(p.get("predicted_orr_pct", float("nan"))) / 100), 4), "p20": round(_prob(p.get("prob_orr_ge_20pct", float("nan"))), 4)})
    R = pd.DataFrame(rows)
    wide = R.pivot_table(index=["unit_id", "later_nct"], columns="col", values=["pred", "p20"])
    wide.columns = [f"{b}__{a}" for a, b in wide.columns]
    out = P.merge(wide.reset_index(), on=["unit_id", "later_nct"], how="left")
    out.insert(0, "snapshot", SNAPSHOT)
    out = out.rename(columns={"shrunk_orr": "bayes_pred", "p_orr_ge20": "bayes_p20"})
    out.to_csv(ROOT / "report/m5_predictions.tsv", sep="\t", index=False)
    pred_cols = [c for c in out.columns if c.endswith("__pred")]
    print(f"registry rows={len(out)} later trials={out.later_nct.nunique()} drugs={out.drug.nunique()} prediction columns={len(pred_cols)}")
    print(out[["bayes_pred"] + pred_cols].describe().round(3).to_string())


if __name__ == "__main__":
    main()
