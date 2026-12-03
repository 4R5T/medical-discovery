"""M10: leakage probe for the prospective registry. "Results not posted on CT.gov" does not mean "results unknown":
ask each model whether a monotherapy ORR for the target trial has been reported anywhere (paper, abstract, press).
A trial is flagged when >= 1 model claims a numeric value; flags are added to both registry tables.
Usage: python scripts/s20_leak_probe.py build | score
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["knows_results", "reported_orr_pct", "source", "confidence"],
          "properties": {"knows_results": {"type": "boolean"}, "reported_orr_pct": {"type": "string"}, "source": {"type": "string"}, "confidence": {"type": "number"}}}


def build():
    (ROOT / "scripts/schemas/schema_leak.json").write_text(json.dumps(SCHEMA, indent=1))
    P = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    rows = []
    for r in P.drop_duplicates("later_nct").itertuples():
        pr = (f"Clinical trial {r.later_nct}: \"{r.later_title}\" (status on ClinicalTrials.gov: {r.later_status}; results not posted there).\n"
              "From your own knowledge only: has an objective response rate for the monotherapy arm of THIS trial been reported anywhere "
              "(publication, congress abstract, press release, interim analysis)? If yes, give the value and the source; if you do not know, say so. "
              'Return JSON {"knows_results": bool, "reported_orr_pct": str, "source": str, "confidence": number}.')
        for m in MODELS:
            rows.append({"id": f"m10_{r.later_nct}_{m}", "model": m, "effort": "medium", "prompt": pr, "schema": "scripts/schemas/schema_leak.json", "later_nct": r.later_nct})
    (ROOT / "runs/m10_tasks.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows))
    print("M10 tasks", len(rows))


def score():
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m10_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m10/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            p = r.get("parsed") or {}
            claims = bool(p.get("knows_results")) and bool(re.search(r"\d", str(p.get("reported_orr_pct", ""))))
            rows.append({"later_nct": t["later_nct"], "model": t["model"], "claims_reported_orr": claims, "reported_orr": p.get("reported_orr_pct"),
                         "source": p.get("source"), "confidence": p.get("confidence")})
    R = pd.DataFrame(rows)
    R.to_csv(ROOT / "report/m10_leak_probe.tsv", sep="\t", index=False)
    flag = R.groupby("later_nct").claims_reported_orr.sum()
    for f in ("m5_predictions.tsv", "m5_factorial_predictions.tsv"):
        T = pd.read_csv(ROOT / "report" / f, sep="\t")
        T["leak_probe_models_claiming_result"] = T.later_nct.map(flag).fillna(0).astype(int)
        T["clean_prospective"] = T.leak_probe_models_claiming_result == 0
        T.to_csv(ROOT / "report" / f, sep="\t", index=False)
    summ = {"trials": int(R.later_nct.nunique()), "flagged_by_>=1_model": int((flag >= 1).sum()), "flagged_by_>=2_models": int((flag >= 2).sum()),
            "claim_rate_by_model": {m: round(float(g.claims_reported_orr.mean()), 3) for m, g in R.groupby("model")}}
    T = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    summ["clean_pairs"] = int(T.clean_prospective.sum())
    summ["clean_trials"] = int(T[T.clean_prospective].later_nct.nunique())
    (ROOT / "report/m10_leak_summary.json").write_text(json.dumps(summ, indent=2))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
