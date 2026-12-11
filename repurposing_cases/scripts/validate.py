"""Validate the repurposing-case tables using only this directory and the Python standard library."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
TABLES = ["cases", "drugs", "drug_indications", "pubmed_refs", "fda_new_indication_supplements",
          "fda_new_indication_by_year", "fda_new_indication_docs", "fda_case_coverage"]
FILES = {"README.md", "DATA_DICTIONARY.md", "scripts/validate.py", "data/summary.json"} | {f"data/{t}.tsv" for t in TABLES}

CASE_COLUMNS = [
    "case_id", "drug", "drug_type", "structure_class", "original_objective", "original_indication", "original_year",
    "new_indication", "new_year", "new_indication_region", "other_new_indications", "repurposing_type",
    "primary_effect", "secondary_effect", "targets_original", "targets_new", "moa_link", "moa_explanation",
    "discovery_process", "discovery_route_primary", "discovery_route_secondary", "evidence_level", "current_status",
    "key_trials", "refs", "notes", "chembl_id", "chembl_molecule_type", "chembl_target_genes", "smiles",
    "original_year_num", "new_year_num", "evidence", "case_set", "info_type", "failure_mode", "years_to_new_use"]
INFO_TYPE = {"SIDE_EFFECT": "human_phenotype", "CLINICAL_OBSERVATION": "human_phenotype",
             "TRIAL_SECONDARY_SIGNAL": "human_phenotype", "EPIDEMIOLOGY": "human_phenotype",
             "MECHANISM": "known_biology", "CLASS_EXTRAPOLATION": "known_biology", "BIOMARKER": "known_biology",
             "GENETICS": "known_biology", "ANIMAL_MODEL": "experiment", "SCREENING": "experiment",
             "COMPUTATIONAL": "computational", "TRADITIONAL": "traditional"}
TYPES = {"REPURPOSE", "RESCUE", "EXPAND", "REFORM"}
MOA = {"SHARED_PATHWAY", "SAME_TARGET_OTHER_PHYSIOLOGY", "OFF_TARGET", "PATHOGEN_SHARED", "UNCLEAR"}
LEVELS = {"A1", "A2", "B", "C", "D", "N"}
FAILURE_MODES = {"early_small_or_surrogate", "model_not_translated", "exploratory_signal_not_replicated",
                 "exposure_not_achievable", "observational_bias"}
DRUG_TYPES = {"small molecule", "monoclonal antibody", "peptide", "protein", "toxin", "nucleoside analogue",
              "combination", "other"}
CASE_ID = re.compile(r"[A-E][0-9]{2}\Z")
CHEMBL = re.compile(r"CHEMBL[0-9]+\Z")
PMID = re.compile(r"PMID:\s*([0-9]+)")
PRIVATE = re.compile(
    r"(?:/Users/|/private/(?:tmp|var)/|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|"
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{25,}|"
    r"github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{24,})\b)"
)
EXPECTED = {
    "cases": 118, "drugs": 113, "drug_indications": 5719, "pubmed_refs": 457,
    "fda_new_indication_supplements": 1608, "fda_case_coverage": 90,
    "evidence_success": {"A1": 90, "A2": 1, "B": 4, "C": 6, "D": 2},
    "evidence_failure": {"N": 14, "D": 1},
}


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def table(name):
    with (ROOT / "data" / f"{name}.tsv").open(encoding="utf-8", newline="") as stream:
        parser = csv.DictReader(stream, delimiter="\t")
        assert parser.fieldnames and len(set(parser.fieldnames)) == len(parser.fieldnames), name
        rows = []
        for item in parser:
            assert None not in item and all(value is not None for value in item.values()), name
            assert not PRIVATE.search("\t".join(item.values())), name
            rows.append(item)
    return parser.fieldnames, rows


def codes(cell):
    return [c.strip() for c in re.split(r"[;+,]", cell) if c.strip()]


def year_or_none(cell):
    return int(float(cell)) if cell else None


def manifest():
    actual = set()
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        assert not p.is_symlink(), rel
        if p.is_dir():
            assert rel.as_posix() in {"data", "scripts"}, rel
        else:
            actual.add(rel.as_posix())
    assert actual == FILES | {"SHA256SUMS"}, actual ^ (FILES | {"SHA256SUMS"})
    lines = "".join(f"{sha(ROOT / name)}  {name}\n" for name in sorted(FILES))
    assert (ROOT / "SHA256SUMS").read_text(encoding="utf-8") == lines, "SHA256SUMS is out of date"
    for doc in ("README.md", "DATA_DICTIONARY.md"):
        text = (ROOT / doc).read_text(encoding="utf-8")
        assert not PRIVATE.search(text), doc
        for link in re.findall(r"\]\(([^)]+)\)", text):
            target = urlsplit(link)
            if not (target.scheme or target.netloc) and target.path:
                destination = (ROOT / unquote(target.path)).resolve()
                assert destination.is_relative_to(ROOT) and destination.is_file(), link


def check_case(r, drug_ids):
    cid = r["case_id"]
    primary, secondary = codes(r["discovery_route_primary"]), codes(r["discovery_route_secondary"])
    assert len(primary) == 1 and all(c in INFO_TYPE for c in primary + secondary), cid
    assert r["info_type"] == INFO_TYPE[primary[0]], cid
    assert r["repurposing_type"] == "+".join(sorted(codes(r["repurposing_type"]))), cid
    assert set(codes(r["repurposing_type"])) <= TYPES and r["moa_link"] in MOA, cid
    assert r["drug_type"] in DRUG_TYPES, cid
    assert r["evidence"] in LEVELS and r["evidence_level"].split(" ")[0] == r["evidence"], cid
    failure = cid.startswith("E")
    assert r["case_set"] == ("failure" if failure else "success"), cid
    assert (r["failure_mode"] in FAILURE_MODES) if failure else not r["failure_mode"], cid
    ids = r["chembl_id"].split("; ")
    assert all(CHEMBL.fullmatch(i) and i in drug_ids for i in ids), cid
    assert len(r["smiles"].split("; ")) == len(ids) if r["smiles"] else True, cid
    start, new = year_or_none(r["original_year_num"]), year_or_none(r["new_year_num"])
    assert new is not None and 1800 <= new <= 2026, cid
    if start is None:
        assert not r["years_to_new_use"], cid
    else:
        assert year_or_none(r["years_to_new_use"]) == new - start, cid
    assert r["refs"] and r["key_trials"], cid
    return ids


def counts():
    columns, cases = table("cases")
    assert columns == CASE_COLUMNS
    assert len(cases) == EXPECTED["cases"] and len({r["case_id"] for r in cases}) == len(cases)
    assert all(CASE_ID.fullmatch(r["case_id"]) for r in cases)

    _, drugs = table("drugs")
    drug_ids = {r["chembl_id"] for r in drugs}
    assert len(drugs) == len(drug_ids) == EXPECTED["drugs"]
    used = {i for r in cases for i in check_case(r, drug_ids)}
    assert used == drug_ids, drug_ids - used

    _, indications = table("drug_indications")
    assert len(indications) == EXPECTED["drug_indications"]
    per_drug = Counter(r["chembl_id"] for r in indications)
    phase4 = Counter(r["chembl_id"] for r in indications if r["max_phase_for_ind"] == "4.0")
    for r in drugs:
        assert int(r["n_indications"]) == per_drug[r["chembl_id"]], r["chembl_id"]
        assert int(r["n_indications_phase4"]) == phase4[r["chembl_id"]], r["chembl_id"]

    _, refs = table("pubmed_refs")
    cited = {(r["case_id"], p) for r in cases for p in PMID.findall(r["refs"])}
    checked = {(r["case_id"], r["pmid"]) for r in refs if r["exists"] == "True" and r["title"]}
    assert len(refs) == EXPECTED["pubmed_refs"] and cited == checked, cited ^ checked

    _, supplements = table("fda_new_indication_supplements")
    assert len(supplements) == EXPECTED["fda_new_indication_supplements"]
    per_year = Counter(r["year"] for r in supplements)
    assert all(r["SubmissionStatusDate"].startswith(r["year"]) and r["ApplType"] in {"NDA", "BLA"} for r in supplements)
    _, by_year = table("fda_new_indication_by_year")
    assert all(int(r["new_indication"]) == per_year[r["year"]] for r in by_year)

    _, coverage = table("fda_case_coverage")
    approved = {r["case_id"] for r in cases if r["evidence_level"] == "A1" and r["case_set"] == "success"}
    assert len(coverage) == EXPECTED["fda_case_coverage"] and {r["case_id"] for r in coverage} <= approved

    success = Counter(r["evidence"] for r in cases if r["case_set"] == "success")
    failure = Counter(r["evidence"] for r in cases if r["case_set"] == "failure")
    assert success == EXPECTED["evidence_success"] and failure == EXPECTED["evidence_failure"]
    summary = json.loads((ROOT / "data" / "summary.json").read_text(encoding="utf-8"))
    assert summary["n_cases"] == len(cases) and summary["evidence_success_set"] == dict(success)
    assert summary["evidence_failure_set"] == dict(failure) and summary["validation_problems"] == []
    print(f"Validated {len(cases)} cases ({sum(success.values())} successful or ongoing, {sum(failure.values())} failures), "
          f"{len(drugs)} ChEMBL molecules, {len(indications):,} indication records, "
          f"{len({p for _, p in cited})} PubMed references and {len(supplements):,} FDA supplements.")


if __name__ == "__main__":
    manifest()
    counts()
