"""Step 1b: for each early drug, list later same-drug interventional trials (CT.gov current API),
then fetch full records (with results) for later trials whose tumor matches an early unit."""
import gzip
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import fetch_by_ids, get_all  # noqa: E402
from units import specific_aliases, trial_tumor_labels  # noqa: E402
from taxonomy import same_tumor  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GENERIC_ALIAS = re.compile(r"^(antibody|inhibitor|vaccine|tablets?|capsules?|drug|placebo|monoclonal antibody|study drug|investigational product)$", re.I)
LIST_FIELDS = ",".join([
    "NCTId", "BriefTitle", "Phase", "StudyType", "StudyFirstPostDate", "StartDate", "Condition",
    "InterventionName", "InterventionOtherName", "InterventionType", "HasResults", "LeadSponsorName",
    "OverallStatus", "EnrollmentCount",
])


def query_terms(aliases: list[str], max_terms: int = 10) -> str:
    keep = [a for a in specific_aliases(aliases) if not GENERIC_ALIAS.match(a)]
    keep = sorted(set(keep), key=len, reverse=True)[:max_terms]
    return " OR ".join(f'"{a}"' for a in keep)


def main() -> None:
    import os
    if os.environ.get("OFFLINE") == "1":
        print("OFFLINE=1: using versioned data/later_listing.tsv and raw/later_records(.min).json.gz")
        return
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    per_drug = U.groupby("drug").agg(aliases=("aliases", "first"), first_post=("first_post", "min")).reset_index()
    listing_rows, failures = [], []
    for i, r in per_drug.iterrows():
        terms = query_terms(str(r.aliases).split("|"))
        if not terms:
            failures.append((r.drug, "no_terms"))
            continue
        params = {
            "format": "json", "pageSize": 1000, "fields": LIST_FIELDS,
            "query.intr": terms,
            "filter.advanced": f"AREA[StudyType]INTERVENTIONAL AND AREA[StudyFirstPostDate]RANGE[{r.first_post},MAX]",
        }
        try:
            studies = get_all(params, ROOT / "raw/cache_later_list")
        except RuntimeError as exc:
            failures.append((r.drug, str(exc)[:200]))
            continue
        for s in studies:
            ps = s["protocolSection"]
            labs = trial_tumor_labels(s)
            ivs = (ps.get("armsInterventionsModule") or {}).get("interventions", []) or []
            listing_rows.append({
                "drug": r.drug,
                "later_nct": ps["identificationModule"]["nctId"],
                "title": ps["identificationModule"].get("briefTitle"),
                "phases": "|".join((ps.get("designModule") or {}).get("phases", [])),
                "first_post": ((ps.get("statusModule") or {}).get("studyFirstPostDateStruct") or {}).get("date"),
                "has_results": s.get("hasResults", False),
                "sponsor": ((ps.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("name"),
                "conditions": "|".join((ps.get("conditionsModule") or {}).get("conditions", [])),
                "tumor_labels": json.dumps(labs),
                "interventions": "|".join(f"{iv.get('type')}:{iv.get('name')}" for iv in ivs),
            })
        if i % 25 == 0:
            print(f"[{i}/{len(per_drug)}] {r.drug}: {len(studies)} later trials", flush=True)
    L = pd.DataFrame(listing_rows)
    L.to_csv(ROOT / "data/later_listing.tsv", sep="\t", index=False)
    pd.DataFrame(failures, columns=["drug", "error"]).to_csv(ROOT / "data/later_listing_failures.tsv", sep="\t", index=False)
    print(f"listing rows={len(L)} distinct later={L.later_nct.nunique()} failures={len(failures)}")

    # later trials with results whose tumor matches any early unit of that drug
    need = set()
    for drug, ug in U.groupby("drug"):
        lg = L[(L.drug == drug) & (L.has_results)]
        utum = [(a, b) for a, b in zip(ug.tumor_fine, ug.tumor_coarse)]
        for _, lr in lg.iterrows():
            labs = [tuple(x) for x in json.loads(lr.tumor_labels)]
            if any(same_tumor(u, l) for u in utum for l in labs) or not labs:
                need.add(lr.later_nct)
    need -= set(U.nct_id)
    need = sorted(need)
    print(f"later trials with results to fetch: {len(need)}", flush=True)
    out_path = ROOT / "raw/later_records.json.gz"
    have = {}
    if out_path.exists():
        have = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in json.load(gzip.open(out_path, "rt"))}
    missing = [n for n in need if n not in have]
    print(f"already have {len(need) - len(missing)}, fetching {len(missing)}", flush=True)
    for r in fetch_by_ids(missing, ROOT / "raw/cache_later_full", batch=50):
        have[r["protocolSection"]["identificationModule"]["nctId"]] = r
    recs = [have[n] for n in need if n in have]
    with gzip.open(out_path, "wt") as f:
        json.dump(list(have.values()), f)
    print(f"fetched full later records: {len(recs)}")


if __name__ == "__main__":
    main()
