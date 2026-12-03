"""Prospective registry: early units whose same-drug same-tumor monotherapy follow-up trial has NOT posted results.

Predictions recorded now (BHM + LLMs) can only be scored when those results post, so they are free of memorization of
the outcome. Writes data/prospective_targets.tsv.
"""
import gzip
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import fetch_by_ids  # noqa: E402
from s3_link import is_mono_listing  # noqa: E402
from taxonomy import same_tumor  # noqa: E402
from units import _arms, _arm_is_mono, mentions_drug, norm_name, same_drug, specific_aliases  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OPEN_STATUS = {"RECRUITING", "ACTIVE_NOT_RECRUITING", "NOT_YET_RECRUITING", "ENROLLING_BY_INVITATION", "COMPLETED"}
ORR_OUTCOME = re.compile(r"objective response|overall response|\borr\b|best overall response|response rate|tumou?r response", re.I)
NOT_INDEPENDENT = re.compile(r"extension|roll-?over|continuation|long[- ]term follow|expanded access|compassionate|treatment protocol", re.I)


def orr_outcomes(rec: dict) -> list[str]:
    om = rec["protocolSection"].get("outcomesModule") or {}
    out = []
    for kind in ("primaryOutcomes", "secondaryOutcomes"):
        for o in om.get(kind, []) or []:
            if ORR_OUTCOME.search(o.get("measure", "")) and not re.search(r"duration|time to", o.get("measure", ""), re.I):
                out.append(f"{kind[:-8]}: {o.get('measure', '')[:120]}")
    return out


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    L = pd.read_csv(ROOT / "data/later_listing.tsv", sep="\t")
    L = L[L.drug.isin(set(D.drug)) & (~L.has_results) & (~L.title.fillna("").str.contains(NOT_INDEPENDENT))].copy()
    L["fp"] = pd.to_datetime(L.first_post, errors="coerce")
    cand = []
    for u in D.itertuples():
        al = {norm_name(a) for a in str(u.aliases).split("|")}
        spec = specific_aliases(al) or al
        sub = L[(L.drug == u.drug) & (L.later_nct != u.nct_id) & (L.fp > pd.to_datetime(u.first_post))]
        for r in sub.itertuples():
            labs = [tuple(x) for x in json.loads(r.tumor_labels)]
            if any(same_tumor((u.tumor_fine, u.tumor_coarse), l) for l in labs) and is_mono_listing(r.interventions, spec):
                cand.append({"unit_id": u.unit_id, "later_nct": r.later_nct, "drug": u.drug, "tumor_fine": u.tumor_fine})
    C = pd.DataFrame(cand)
    print(f"candidate (unit, later-without-results) pairs: {len(C)}; distinct later trials: {C.later_nct.nunique() if len(C) else 0}")
    if C.empty:
        return
    import os
    from ctgov import load_records
    if os.environ.get("OFFLINE") == "1":
        rec_list = load_records(ROOT, "prospective_records")
    else:
        rec_list = fetch_by_ids(sorted(C.later_nct.unique()), ROOT / "raw/cache_prospective", batch=50)
        with gzip.open(ROOT / "raw/prospective_records.json.gz", "wt") as f:
            json.dump(rec_list, f)
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in rec_list}
    rows = []
    for c in C.itertuples():
        rec = recs.get(c.later_nct)
        if rec is None:
            continue
        ps = rec["protocolSection"]
        status = (ps.get("statusModule") or {}).get("overallStatus")
        u = D[D.unit_id == c.unit_id].iloc[0]
        al = specific_aliases({norm_name(a) for a in str(u.aliases).split("|")})
        mono_arms = [a.get("label") for a in _arms(rec) if _arm_is_mono(a, al)]
        outs = orr_outcomes(rec)
        if status not in OPEN_STATUS or not outs or not mono_arms or not same_drug(rec, al):
            continue
        sm = ps.get("statusModule") or {}
        rows.append({
            "unit_id": c.unit_id, "early_nct": u.nct_id, "drug": u.drug, "tumor_fine": u.tumor_fine,
            "early_responders": int(u.responders), "early_evaluable": int(u.evaluable),
            "shrunk_orr": round(float(u.shrunk_orr), 4), "p_orr_ge20": round(float(u.p_orr_ge20), 4),
            "later_nct": c.later_nct, "later_title": ps["identificationModule"].get("briefTitle"),
            "later_status": status, "later_phase": "|".join((ps.get("designModule") or {}).get("phases", [])),
            "later_first_post": (sm.get("studyFirstPostDateStruct") or {}).get("date"),
            "later_primary_completion": (sm.get("primaryCompletionDateStruct") or {}).get("date"),
            "later_enrollment": ((ps.get("designModule") or {}).get("enrollmentInfo") or {}).get("count"),
            "mono_arms": " | ".join(mono_arms)[:200], "orr_outcomes": " || ".join(outs)[:300],
        })
    P = pd.DataFrame(rows).drop_duplicates(["unit_id", "later_nct"])
    P.to_csv(ROOT / "data/prospective_targets.tsv", sep="\t", index=False)
    print(f"prospective targets: {len(P)} pairs, {P.unit_id.nunique() if len(P) else 0} units, {P.later_nct.nunique() if len(P) else 0} later trials, {P.drug.nunique() if len(P) else 0} drugs")
    if len(P):
        print(P.later_status.value_counts().to_dict())
        print(P.later_primary_completion.str[:4].value_counts().sort_index().to_dict())


if __name__ == "__main__":
    main()
