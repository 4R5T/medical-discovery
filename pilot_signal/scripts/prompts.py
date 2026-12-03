"""Prompt text + JSON schemas for M0 (mechanism), M1B (recall), M2 (AI forecast), M3 (sample-size probe)."""
from __future__ import annotations

import json
from pathlib import Path

TUMOR_NAME = {
    "nsclc": "non-small cell lung cancer", "sclc": "small cell lung cancer", "lung_nos": "lung cancer",
    "mesothelioma": "mesothelioma", "tnbc": "triple-negative breast cancer", "breast": "breast cancer",
    "gastric": "gastric / gastroesophageal junction cancer", "esophageal": "esophageal cancer",
    "colorectal": "colorectal cancer", "anal": "anal cancer", "hcc": "hepatocellular carcinoma",
    "biliary": "biliary tract cancer", "pancreatic": "pancreatic cancer", "uveal_melanoma": "uveal melanoma",
    "melanoma": "melanoma", "merkel": "Merkel cell carcinoma", "cscc": "cutaneous squamous/basal cell carcinoma",
    "rcc": "renal cell carcinoma", "urothelial": "urothelial carcinoma", "prostate": "prostate cancer",
    "ovarian": "ovarian cancer", "endometrial": "endometrial cancer", "cervical": "cervical cancer",
    "hnscc": "head and neck squamous cell carcinoma", "thyroid": "thyroid cancer", "gist": "gastrointestinal stromal tumor",
    "sarcoma": "soft tissue / bone sarcoma", "glioma": "glioma / glioblastoma", "neuroblastoma": "neuroblastoma",
    "net": "neuroendocrine tumor", "germ_cell": "germ cell tumor", "dlbcl": "diffuse large B-cell lymphoma",
    "follicular": "follicular lymphoma", "mantle": "mantle cell lymphoma", "marginal": "marginal zone lymphoma",
    "hodgkin": "Hodgkin lymphoma", "tcell_lymphoma": "T-cell lymphoma", "cll": "chronic lymphocytic leukemia",
    "lymphoma_nos": "non-Hodgkin lymphoma", "aml": "acute myeloid leukemia", "all": "acute lymphoblastic leukemia",
    "cml": "chronic myeloid leukemia", "mds": "myelodysplastic syndrome", "myeloma": "multiple myeloma",
    "mpn": "myeloproliferative neoplasm",
}

FORECAST_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["cohorts"],
    "properties": {"cohorts": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["tumor", "predicted_orr_pct", "prob_orr_ge_20pct", "recommend_followup", "rationale"],
        "properties": {
            "tumor": {"type": "string"}, "predicted_orr_pct": {"type": "number"},
            "prob_orr_ge_20pct": {"type": "number"}, "recommend_followup": {"type": "boolean"},
            "rationale": {"type": "string"},
        }}}},
}
MECH_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["mechanism", "known"],
    "properties": {"mechanism": {"type": "string"}, "known": {"type": "boolean"}},
}
RECALL_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["knows_later_trials", "later_trials", "estimated_monotherapy_orr_pct", "confidence"],
    "properties": {
        "knows_later_trials": {"type": "boolean"},
        "later_trials": {"type": "array", "items": {"type": "object", "additionalProperties": False,
            "required": ["nct_id", "name_or_acronym", "reported_orr_pct"],
            "properties": {"nct_id": {"type": "string"}, "name_or_acronym": {"type": "string"}, "reported_orr_pct": {"type": "string"}}}},
        "estimated_monotherapy_orr_pct": {"type": "number"}, "confidence": {"type": "number"},
    },
}


def write_schemas(d: Path) -> dict[str, str]:
    d.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, sch in (("forecast", FORECAST_SCHEMA), ("mech", MECH_SCHEMA), ("recall", RECALL_SCHEMA)):
        p = d / f"schema_{name}.json"
        p.write_text(json.dumps(sch, indent=1))
        paths[name] = f"scripts/schemas/{p.name}"  # relative to the pilot root (runner resolves from cwd)
    return paths


def mech_prompt(drug: str, aliases: list[str]) -> str:
    return (
        f"Oncology drug: '{drug}' (other names: {', '.join(aliases[:8])}).\n"
        "Describe ONLY its molecular class and mechanism of action in one short phrase (max 15 words), "
        "e.g. 'oral small-molecule inhibitor of <target>' or 'monoclonal antibody against <target>'. "
        "Do NOT include any drug name, brand name, company, development code, indication, approval, or trial result. "
        "If you do not know this agent, set known=false and mechanism='investigational anticancer agent (mechanism not specified)'. "
        'Return JSON {"mechanism": str, "known": bool}.'
    )


def forecast_prompt(agent_line: str, phases: str, year: str, cohorts: list[tuple[str, int, int]]) -> str:
    lines = "\n".join(f"- {t}: {r}/{n} responders ({100 * r / n:.0f}%)" for t, r, n in cohorts)
    return (
        "You are advising on oncology drug development.\n"
        f"Agent: {agent_line}\n"
        f"An early-phase trial ({phases.replace('PHASE', 'phase ').replace('|', '/').replace('EARLY_', 'early ').lower()}, first registered {year}) "
        "reported these objective response results (complete + partial responses, per the trial's response criteria), by tumor type:\n"
        f"{lines}\n\n"
        "For EACH tumor type listed, predict the objective response rate this agent would show as MONOTHERAPY in subsequent, "
        "separate trials dedicated to that tumor type; give the probability that this later response rate is at least 20%; "
        "and say whether you would recommend running a dedicated follow-up trial in that tumor type. "
        "Use the exact tumor label as given. Base your answer on the data above and general oncology knowledge.\n"
        'Return JSON {"cohorts": [{"tumor": str, "predicted_orr_pct": number, "prob_orr_ge_20pct": number, '
        '"recommend_followup": bool, "rationale": str (<=25 words)}]}.'
    )


def nodata_prompt(agent_line: str, phases: str, year: str, tumors: list[str]) -> str:
    """Same task as forecast_prompt but the early results are withheld (prior-only condition)."""
    lines = "\n".join(f"- {t}" for t in tumors)
    return (
        "You are advising on oncology drug development.\n"
        f"Agent: {agent_line}\n"
        f"An early-phase trial ({phases.replace('PHASE', 'phase ').replace('|', '/').replace('EARLY_', 'early ').lower()}, first registered {year}) "
        "enrolled patients with these tumor types (its results are NOT shown to you):\n"
        f"{lines}\n\n"
        "For EACH tumor type listed, predict the objective response rate this agent would show as MONOTHERAPY in subsequent, "
        "separate trials dedicated to that tumor type; give the probability that this later response rate is at least 20%; "
        "and say whether you would recommend running a dedicated follow-up trial in that tumor type. "
        "Use the exact tumor label as given. Base your answer on general oncology knowledge.\n"
        'Return JSON {"cohorts": [{"tumor": str, "predicted_orr_pct": number, "prob_orr_ge_20pct": number, '
        '"recommend_followup": bool, "rationale": str (<=25 words)}]}.'
    )


def recall_prompt(drug: str, aliases: list[str], tumor: str, year: str) -> str:
    return (
        f"Oncology drug: '{drug}' (other names: {', '.join(aliases[:8])}).\n"
        f"From your own knowledge only: list clinical trials registered after {year} that tested this drug as MONOTHERAPY "
        f"in {tumor}, with NCT IDs if you know them and the objective response rate they reported. "
        "Then give your best estimate of the objective response rate of this drug as monotherapy in this tumor type, "
        "and your confidence (0-1) that you actually know these trials (rather than guessing). If you know none, say so.\n"
        'Return JSON {"knows_later_trials": bool, "later_trials": [{"nct_id": str, "name_or_acronym": str, "reported_orr_pct": str}], '
        '"estimated_monotherapy_orr_pct": number, "confidence": number}.'
    )
