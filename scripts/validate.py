"""Validate the four delivered dataset tables using only this directory."""
import csv
import gzip
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
TABLES = {
    "early_trials": "ad2af1a5fa414c7a24c0a4fd13af6e65263be43826c058e19ee9ede3ec4c09d1",
    "followups": "ea0a5c42d0cb5a9566a4acd4965414381feadee485009cce1d7b556f16f1d3e9",
    "trial_results": "9ac5e6714f285505e9fa70cfe0ffc86b969412ca50b687ff6919090106cfb2a7",
    "verified_history": "8d0e8029f784aff76d1b46e113024ae7aa4bc9fb4ae73dd5ee66d002bbe845f5",
}
SIMPLE_FILES = {"README.md", "DATA_DICTIONARY.md", ".gitignore", "scripts/validate.py"}
# Self-contained datasets with their own README, checksums and validator.
SUBPROJECTS = {"repurposing_cases"}
TRIAL = re.compile(r"NCT[0-9]{8}\Z")
PRIVATE = re.compile(
    r"(?:/Users/|/private/(?:tmp|var)/|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{25,}|"
    r"github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{24,})\b)"
)


def sha(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        digest.update(block)
    return digest.hexdigest()


def records(table):
    with gzip.open(ROOT / "data" / f"{table}.tsv.gz", "rt", encoding="utf-8", newline="") as stream:
        parser = csv.DictReader(stream, delimiter="\t")
        assert parser.fieldnames and len(set(parser.fieldnames)) == len(parser.fieldnames), table
        for item in parser:
            assert None not in item and all(value is not None for value in item.values()), table
            assert not PRIVATE.search("\t".join(item.values())), table
            yield item


def url(value):
    return value.startswith("https://") or value.startswith("http://")


def date_or_none(value):
    return date.fromisoformat(value) if value else None


def manifest():
    table_paths = {f"data/{name}.tsv.gz" for name in TABLES}
    expected = SIMPLE_FILES | table_paths
    actual = set()
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if ".git" in rel.parts or rel.parts[0] in SUBPROJECTS:
            continue
        assert not p.is_symlink(), rel
        if p.is_dir():
            assert rel.as_posix() in {"data", "scripts"}, rel
        else:
            actual.add(rel.as_posix())
    assert actual == expected | {"SHA256SUMS"}, actual ^ (expected | {"SHA256SUMS"})
    lines = []
    for name in sorted(expected):
        with (ROOT / name).open("rb") as stream:
            lines.append(f"{sha(stream)}  {name}\n")
    assert (ROOT / "SHA256SUMS").read_text(encoding="utf-8") == "".join(lines)
    for name, digest in TABLES.items():
        with gzip.open(ROOT / "data" / f"{name}.tsv.gz", "rb") as stream:
            assert sha(stream) == digest, f"Unexpected dataset contents: {name}"
    for path in (ROOT / "README.md", ROOT / "DATA_DICTIONARY.md"):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            target = urlsplit(link)
            if not (target.scheme or target.netloc) and target.path:
                destination = (ROOT / unquote(target.path)).resolve()
                assert destination.is_relative_to(ROOT) and destination.is_file(), link


def counts():
    early = {}
    for r in records("early_trials"):
        n = r["nct_id"]
        assert TRIAL.fullmatch(n) and n not in early and url(r["source_url"])
        assert r["eligibility_basis"] == "current_registry_snapshot"
        early[n] = r["first_post_date"]
    assert len(early) == 9066

    outcomes = Counter()
    result_keys = set()
    no_denominator = 0
    for r in records("trial_results"):
        n, kind, row = r["nct_id"], r["result_type"], r["row_in_trial"]
        assert (n, kind, row) not in result_keys and n in early and row.isdecimal() and url(r["source_url"])
        result_keys.add((n, kind, row))
        outcomes[kind] += 1
        date_or_none(r["results_first_post_date"])
        if kind == "participant_flow":
            assert r["flow_status"] and not r["outcome_denominators_by_unit"] and not r["outcome"]
        elif kind == "outcome_measure":
            assert not (r["flow_status"] or r["participant_count"] or r["unit_count"])
            if r["outcome_denominators_by_unit"]:
                d = json.loads(r["outcome_denominators_by_unit"])
                assert isinstance(d, dict) and all(isinstance(items, list) for items in d.values())
            else:
                no_denominator += 1
    assert outcomes == {"participant_flow": 50865, "outcome_measure": 346673}

    candidates = set()
    for r in records("followups"):
        a, b = r["start_nct"], r["later_nct"]
        assert TRIAL.fullmatch(b) and a in early and a != b and (a, b) not in candidates
        assert r["later_first_post_date"] and early[a] == r["early_first_post_date"] < r["later_first_post_date"]
        assert r["shared_agent"] and r["later_title"] and r["later_protocol_id"]
        assert r["eligibility_basis"] == "current_registry_snapshot"
        assert r["candidate_basis"] in {"registry_screening", "current_registry_review"}
        assert all(url(r[key]) for key in ("early_registry_url", "later_registry_url", "later_registry_history_url"))
        candidates.add((a, b))
    assert len(candidates) == 5388 and len({a for a, _ in candidates}) == 1045

    verified = set()
    observations = 0
    for r in records("verified_history"):
        a, b = r["start_nct"], r["later_nct"]
        assert a in early and TRIAL.fullmatch(b) and a != b and (a, b) not in verified
        verified.add((a, b))
        assert r["drug"] and url(r["first_public_plan_url"])
        boundary = date.fromisoformat(r["first_public_plan_date"])
        for field in ("early_eligibility_json", "later_eligibility_json"):
            summary = json.loads(r[field])
            assert summary["intended_population"] and url(summary["source_url"])
            date.fromisoformat(summary["scope_public_date"])
        report = json.loads(r["reported_results_json"])
        assert report
        for metric in report:
            assert metric["metric"] and url(metric["source_url"])
            assert date.fromisoformat(metric["source_public_date"]) < boundary
            observations += 1
    assert len(verified) == 20 and observations == 94
    print(f"Validated {len(early):,} early trials, {sum(outcomes.values()):,} result rows, "
          f"{len(candidates):,} follow-up candidates and {len(verified)} historical pairs ({observations} observations).")


if __name__ == "__main__":
    manifest()
    counts()
