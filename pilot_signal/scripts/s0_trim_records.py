"""Trim cached CT.gov records to the fields the pipeline reads, so the snapshot can be versioned.

Keeps protocolSection modules used by the code and resultsSection.outcomeMeasuresModule; drops adverse events,
participant flow, baseline, contacts/locations, eligibility text and descriptions.
Usage: python scripts/s0_trim_records.py  (writes raw/*.min.json.gz next to the full files)
"""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP_PROTOCOL = ["identificationModule", "statusModule", "sponsorCollaboratorsModule", "conditionsModule",
                 "designModule", "armsInterventionsModule", "outcomesModule"]


def trim(rec: dict) -> dict:
    ps = rec.get("protocolSection", {})
    out = {"protocolSection": {k: ps[k] for k in KEEP_PROTOCOL if k in ps}, "hasResults": rec.get("hasResults", False)}
    elig = ps.get("eligibilityModule") or {}
    out["protocolSection"]["eligibilityModule"] = {k: elig[k] for k in ("minimumAge", "maximumAge", "sex") if k in elig}
    ident = out["protocolSection"].get("identificationModule", {})
    out["protocolSection"]["identificationModule"] = {k: ident.get(k) for k in ("nctId", "briefTitle", "officialTitle", "orgStudyIdInfo") if k in ident}
    om = (rec.get("resultsSection") or {}).get("outcomeMeasuresModule")
    if om:
        out["resultsSection"] = {"outcomeMeasuresModule": om}
    return out


def main() -> None:
    for name in ("early_records", "later_records", "prospective_records"):
        src = ROOT / f"raw/{name}.json.gz"
        if not src.exists():
            continue
        recs = json.load(gzip.open(src, "rt"))
        dst = ROOT / f"raw/{name}.min.json.gz"
        with gzip.open(dst, "wt") as f:
            json.dump([trim(r) for r in recs], f, separators=(",", ":"))
        print(f"{name}: {len(recs)} records, {src.stat().st_size / 1e6:.1f} MB -> {dst.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
