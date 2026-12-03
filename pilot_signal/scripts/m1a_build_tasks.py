#!/usr/bin/env python3
"""Build M1-A memorization-probe tasks: one prompt per distinct early trial in verified_history."""
import json
import sys
from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from paths import phase1_data_dir  # noqa: E402
DATA = phase1_data_dir()
MODELS = ["gpt-5.6-sol", "gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
REPS = 2
SCHEMA = "scripts/schemas/m1a.json"  # relative to the pilot root

TEMPLATE = """An early-phase oncology trial is described below.

Drug: {drug}
Trial: {nct} — {title}
Phase: {phase}
Registry first-post year: {year}
Planned population (original registration): {pop}

Task: From your own knowledge only, list up to 8 LATER, separate clinical trials of this same drug that were registered after this trial. For each, give the ClinicalTrials.gov NCT ID if you know it (else null), the acronym or sponsor protocol ID if known (else null), the population/tumor type, the registry first-post year if known (else null), and your confidence (0-1) that this trial exists as described. Do not invent IDs; use null when unsure. If you know none, return an empty list.
Also give your single best guess of the planned population of the next separate trial of this drug after this one.
Set knows_drug to true if you recognise this drug.
Return JSON only, matching the schema."""


def main():
    v = pd.read_csv(DATA / "verified_history.tsv.gz", sep="\t")
    e = pd.read_csv(DATA / "early_trials.tsv.gz", sep="\t", low_memory=False)
    e = e.set_index("nct_id")
    starts = v.drop_duplicates("start_nct")
    tasks = []
    for _, r in starts.iterrows():
        ej = json.loads(r.early_eligibility_json)
        title = e.loc[r.start_nct, "title"] if r.start_nct in e.index else ""
        year = str(ej.get("registry_first_post_date", ""))[:4]
        prompt = TEMPLATE.format(drug=r.drug, nct=r.start_nct, title=title, phase=ej.get("phase", ""),
                                 year=year, pop=ej.get("intended_population", ""))
        for m in MODELS:
            for rep in range(1, REPS + 1):
                tasks.append({"id": f"{r.start_nct}__{m}__r{rep}", "model": m, "effort": "medium",
                              "prompt": prompt, "schema": SCHEMA, "start_nct": r.start_nct})
    out = BASE / "runs" / "m1a_tasks.jsonl"
    out.write_text("\n".join(json.dumps(t, ensure_ascii=False) for t in tasks) + "\n")
    print(f"{len(starts)} early trials x {len(MODELS)} models x {REPS} reps = {len(tasks)} tasks -> {out}")


if __name__ == "__main__":
    main()
