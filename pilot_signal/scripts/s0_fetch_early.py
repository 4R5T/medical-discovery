"""Step 0: fetch current CT.gov records for every early trial whose posted results include a response-type outcome.
Input: phase-1 trial_results.tsv.gz. Output: raw/early_records.json.gz (network; cached in raw/cache_early/)."""
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import fetch_by_ids  # noqa: E402
from paths import ROOT, phase1_data_dir  # noqa: E402

RESP = (r"objective response|overall response|\bORR\b|best overall response|response rate|complete remission|"
        r"overall remission|complete response|partial response|\bCR\b|tumou?r response")


def main() -> None:
    r = pd.read_csv(phase1_data_dir() / "trial_results.tsv.gz", sep="\t", low_memory=False, usecols=["result_type", "nct_id", "outcome"])
    ids = sorted(set(r[(r.result_type == "outcome_measure") & r.outcome.str.contains(RESP, case=False, na=False)].nct_id))
    studies = fetch_by_ids(ids, ROOT / "raw/cache_early")
    with gzip.open(ROOT / "raw/early_records.json.gz", "wt") as f:
        json.dump(studies, f)
    print(f"early trials with a response-type outcome: {len(ids)}; fetched {len(studies)}")


if __name__ == "__main__":
    main()
