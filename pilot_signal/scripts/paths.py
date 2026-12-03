"""Locate the phase-1 dataset (early_trials / trial_results / verified_history) in either layout:
repo:  <repo>/data/*.tsv.gz  with this pilot in <repo>/pilot_signal/
local: <workspace>/github-ready/data/*.tsv.gz"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def phase1_data_dir() -> Path:
    for cand in (ROOT.parent / "data", ROOT.parent / "github-ready" / "data"):
        if (cand / "trial_results.tsv.gz").exists():
            return cand
    raise FileNotFoundError("phase-1 data (trial_results.tsv.gz) not found next to pilot_signal/")
