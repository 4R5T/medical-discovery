"""Step 1a: build early (trial, tumor) single-agent response units from cached CT.gov records."""
import gzip
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from units import build_units, drug_entities, early_single_agent  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def trial_meta(s: dict, ents: list[dict]) -> dict:
    ps = s["protocolSection"]
    sm = ps.get("statusModule", {})
    elig = ps.get("eligibilityModule", {})
    return {
        "nct_id": ps["identificationModule"]["nctId"],
        "n_drugs": len(ents),
        "drug": ents[0]["name"] if len(ents) == 1 else None,
        "aliases": "|".join(sorted(ents[0]["aliases"])) if len(ents) == 1 else None,
        "phases": "|".join((ps.get("designModule") or {}).get("phases", [])),
        "first_post": (sm.get("studyFirstPostDateStruct") or {}).get("date"),
        "start": (sm.get("startDateStruct") or {}).get("date"),
        "sponsor": ((ps.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("name"),
        "title": ps["identificationModule"].get("briefTitle"),
        "conditions": "|".join((ps.get("conditionsModule") or {}).get("conditions", [])),
        "min_age": elig.get("minimumAge"),
        "enrollment": ((sm and ps.get("designModule", {}).get("enrollmentInfo")) or {}).get("count"),
    }


def main() -> None:
    studies = load_records(ROOT, "early_records")
    trials, units = [], []
    for s in studies:
        ents = drug_entities(s)
        ok = early_single_agent(s, ents)
        trials.append({**trial_meta(s, ents), "single_agent_ok": ok})
        if ok:
            units.extend({**u, "drug": ents[0]["name"]} for u in build_units(s))
    T, U = pd.DataFrame(trials), pd.DataFrame(units)
    U = U.merge(T[["nct_id", "first_post", "start", "phases", "aliases", "sponsor"]], on="nct_id", how="left")
    U.insert(0, "unit_id", [f"E{i:04d}" for i in range(len(U))])
    T.to_csv(ROOT / "data/early_trials_meta.tsv", sep="\t", index=False)
    U.to_csv(ROOT / "data/early_units.tsv", sep="\t", index=False)
    print(f"trials={len(T)} single_drug={(T.n_drugs == 1).sum()} single_agent_ok={T.single_agent_ok.sum()} units={len(U)} "
          f"unit_trials={U.nct_id.nunique()} drugs={U.drug.nunique()} "
          f"multi_tumor_trials={(U.groupby('nct_id').size() >= 2).sum()}")
    print(U.tumor_coarse.value_counts().head(25).to_dict())


if __name__ == "__main__":
    main()
