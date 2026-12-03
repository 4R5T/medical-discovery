"""Regression tests distilled from the four record-level QA rounds (report/qa*_audit.tsv).

Fast tests check the parsing rules; record tests rebuild specific units from the versioned trimmed records;
the slow test rebuilds data/units_analysis.tsv offline and compares it with the committed table.
Run: python -m pytest -q tests            (add -m "not slow" to skip the rebuild)
"""
import gzip
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import response as R  # noqa: E402
from taxonomy import labels, same_tumor  # noqa: E402
from units import build_units, drug_entities, mentions_drug, specific_aliases  # noqa: E402


# ---------- taxonomy (rounds 1, 3, 4)
@pytest.mark.parametrize("text,fine", [
    ("Part 2: Ixazomib 1.76 mg/m^2-Non-small Cell Lung Cancer(NSCLC)", "nsclc"),   # NSCLC was read as SCLC
    ("Small Cell Lung Cancer", "sclc"),
    ("Hodgkin Lymphoma", "hodgkin"),
    ("Esophagogastric adenocarcinoma", "esophageal"),                            # was gastric (no word boundary)
    ("Kaposi Sarcoma", "kaposi"),                                                # was soft-tissue sarcoma
    ("ALK-activated Anaplastic Large Cell Lymphoma (ALCL)", "tcell_lymphoma"),
])
def test_tumor_labels(text, fine):
    assert labels(text)[0][0] == fine


@pytest.mark.parametrize("text", ["all comers", "All Participants", "net benefit", "Recurrent respiratory papillomatosis of the larynx"])
def test_no_false_tumor(text):
    assert labels(text) == []


def test_strict_matching():
    assert same_tumor(("lung_nos", "lung"), ("nsclc", "lung"))
    assert not same_tumor(("follicular", "lymphoma"), ("dlbcl", "lymphoma"))
    assert not same_tumor(("tnbc", "breast"), ("breast", "breast"))


# ---------- response categories (rounds 1, 2)
def test_outcome_kinds():
    assert R.outcome_kind({"title": "Objective Response Rate"}) == "orr"
    assert R.outcome_kind({"title": "Complete Response Rate"}) == "cr_only"
    assert R.outcome_kind({"title": "Rate of VGPR or better"}) is None
    assert R.outcome_kind({"title": "Duration of Response"}) is None


def test_response_labels():
    assert not R._is_orr_label("Non- Responders") and not R._is_responder_label("Non- Responders")
    assert R._is_responder_label("Complete response unconfirmed")      # CRu counts (lymphoma)
    assert not R._is_responder_label("Partial response unconfirmed")
    assert not R._is_orr_label("CR + PR + SD")


def test_aliases_and_matching():
    assert mentions_drug("Apalutamide (ARN 509)", {"arn-509"})
    assert not mentions_drug("Pirtobrutinib", {"acalabrutinib"})
    assert specific_aliases({"anti pd-l1", "avelumab"}) == {"avelumab"}  # mechanism names cannot link drugs


# ---------- specific records (rounds 1-4), rebuilt from raw/*.min.json.gz
def _records(name):
    return {r["protocolSection"]["identificationModule"]["nctId"]: r for r in json.load(gzip.open(ROOT / f"raw/{name}.min.json.gz", "rt"))}


@pytest.fixture(scope="module")
def early():
    return _records("early_records")


@pytest.fixture(scope="module")
def later():
    return _records("later_records")


def _unit(study, tumor, mono=None):
    us = [u for u in build_units(study, mono_aliases=mono, min_n=1) if u["tumor_fine"] == tumor]
    return (us[0]["responders"], us[0]["evaluable"]) if us else None


def test_keynote001_parts_c_plus_f_kept(early):
    # "Parts C+F" was read as a combination and the largest NSCLC group (n=287) dropped
    assert _unit(early["NCT01295827"], "nsclc") == (113, 550)


def test_non_responders_not_counted(later):
    assert _unit(later["NCT02705820"], "nsclc", {"pembrolizumab", "mk-3475"}) == (7, 48)


def test_comparator_arm_excluded(later):
    assert _unit(later["NCT02991482"], "mesothelioma", {"pembrolizumab", "mk-3475"}) == (16, 73)


def test_combination_trials_not_monotherapy(later):
    # pembrolizumab + nab-paclitaxel; durvalumab neoadjuvant chemo; mocetinostat dose groups
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    linked = ";".join(D.later_mono_trials.fillna(""))
    for nct in ("NCT02752685", "NCT02572843", "NCT02429375"):
        assert nct not in linked


def test_combination_named_early_trial_excluded(early):
    ents = drug_entities(early["NCT01241292"])  # elotuzumab + lenalidomide/dex registered as one drug
    from units import early_single_agent
    assert not early_single_agent(early["NCT01241292"], ents)


# ---------- full offline rebuild
@pytest.mark.slow
@pytest.mark.parametrize("txt,expect", [
    # cases from the s23 feature QA (12 random abstract texts)
    ("tumor subtype: NSCLC; line of therapy: Second line after first-line EGFR inhibitor alone; biomarker selection: EGFR T790M; "
     "setting: Locally advanced or metastatic disease; prior therapy: First-line EGFR TKI; other key criteria: none",
     {"first_line": 0.0, "later_line": 1.0, "biomarker_selected": 1.0, "non_metastatic": 0.0}),
    ("tumor subtype: gastric; line of therapy: Second-line therapy after progression on or after first-line treatment; biomarker selection: Known HER2 status; "
     "setting: Metastatic or locally advanced unresectable disease; prior therapy: Prior platinum doublet; other key criteria: none",
     {"first_line": 0.0, "later_line": 1.0, "non_metastatic": 0.0}),
    ("tumor subtype: CRC; line of therapy: First-line systemic therapy for metastatic disease; biomarker selection: No biomarker selection specified; "
     "setting: Stage IV; prior therapy: No prior systemic therapy; other key criteria: none",
     {"first_line": 1.0, "later_line": 0.0, "biomarker_selected": 0.0}),
    ("tumor subtype: NSCLC; line of therapy: Consolidation after definitive chemoradiotherapy; biomarker selection: No biomarker selection specified; "
     "setting: Locally advanced, unresectable stage III disease; prior therapy: platinum chemoradiation; other key criteria: none",
     {"non_metastatic": 1.0}),
])
def test_abstract_population_features(txt, expect):
    from s23_strong_baseline import text_features
    f = text_features(txt)
    assert {k: f[k] for k in expect} == expect


def test_drug_bootstrap_keeps_repeated_drug_weight(monkeypatch):
    """Review fix: a drug drawn twice must count twice in drug-weighted statistics."""
    import numpy as np
    import s23_strong_baseline as S

    class Fixed:
        def choice(self, a, n):
            return np.array(["A", "A"])
    monkeypatch.setattr(S, "RNG", Fixed())
    monkeypatch.setattr(S, "NB", 3)
    df = pd.DataFrame({"drug": ["A", "B"], "x": [1.0, 0.0]})
    est, lo, hi = S.boot_drug(df, lambda d: float(d.groupby("drug").x.mean().mean()))
    assert est == 0.5 and lo == hi == 1.0


def test_registered_feature_baseline_is_reproducible(tmp_path):
    """The archived prospective feature-baseline predictions (pre-registration amendment 1) must be regenerable."""
    committed = (ROOT / "report/m5_feature_baseline_predictions.tsv").read_text()
    backup = tmp_path / "fb.tsv"
    backup.write_text(committed)
    try:
        subprocess.run([sys.executable, str(ROOT / "scripts/s24_register_feature_baseline.py")], check=True, capture_output=True, cwd=ROOT)
        assert (ROOT / "report/m5_feature_baseline_predictions.tsv").read_text() == committed
    finally:
        (ROOT / "report/m5_feature_baseline_predictions.tsv").write_text(committed)


def test_offline_rebuild_matches_committed(tmp_path):
    work = tmp_path / "pilot"
    shutil.copytree(ROOT / "scripts", work / "scripts")
    (work / "raw").mkdir()
    for f in (ROOT / "raw").glob("*.min.json.gz"):
        shutil.copy(f, work / "raw" / f.name)
    (work / "data").mkdir(); (work / "report").mkdir(); (work / "runs").mkdir()
    shutil.copy(ROOT / "data/later_listing.tsv", work / "data/later_listing.tsv")
    env = {"OFFLINE": "1", "PATH": "/usr/bin:/bin"}
    for s in ("s1_build_early.py", "s3_link.py", "s4_analysis.py"):
        subprocess.run([sys.executable, f"scripts/{s}"], cwd=work, check=True, capture_output=True, env={**env, **{"HOME": str(tmp_path)}})
    a = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    b = pd.read_csv(work / "data/units_analysis.tsv", sep="\t")
    cols = ["unit_id", "nct_id", "drug", "tumor_fine", "responders", "evaluable", "later_mono_responders", "later_mono_evaluable", "followed_any_6y"]
    pd.testing.assert_frame_equal(a[cols], b[cols])
