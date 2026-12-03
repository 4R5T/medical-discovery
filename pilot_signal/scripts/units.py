"""Shared helpers: drug identity from CT.gov records and (trial, tumor) response units.

v2 (after QA round 1): arm-level monotherapy check, one analysis population per outcome, study-part '+'
stripping, specific (non-mechanism) aliases, early single-agent exclusion of combination titles/radiation,
CR-only outcomes kept only for leukemia/MDS, generic-solid trials do not get a trial-level tumor label.
"""
from __future__ import annotations

import re
from collections import defaultdict

from response import PLACEBO_GROUP, TOTAL_GROUP, GroupResponse, all_responses
from taxonomy import GENERIC_SOLID, labels, same_tumor

DRUG_TYPES = {"DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION_PRODUCT"}
ACTIVE_TYPES = DRUG_TYPES | {"RADIATION"}
ACTIVE_PROCEDURE = re.compile(r"surgery|resection|transplant|ablation|radiother|radiation|sbrt|stereotactic|chemoemboli|hipec", re.I)
NON_INVESTIGATIONAL = re.compile(
    r"placebo|best supportive|standard of care|saline|vehicle|\bsoc\b|investigator'?s choice|physician'?s choice|"
    r"biopsy|blood (sample|draw)|questionnaire|imaging|\bpet\b|\bmri\b|\bct scan|pharmacokinetic|laboratory|"
    r"biomarker|tissue|specimen|assessment|survey",
    re.I,
)
GENERIC_ALIAS = re.compile(
    r"^(anti[- ]?\S+.*|.*\binhibitor\b.*|.*\bantibody\b.*|monoclonal.*|vaccine|.*\bcells?\b.*|car[- ]?t.*|"
    r"(pd-?l?1|ctla-?4|her2|egfr|cd\d+|bcma)( .*)?|tablets?|capsules?|drug|study drug|investigational product|"
    r"chemotherapy|immunotherapy|targeted therapy|.*\bagent\b.*)$",
    re.I,
)
COMBO_NAME = re.compile(r"\+|\bplus\b|\band\b|combination|combined|\bwith\b|/", re.I)
COMBO_TEXT = re.compile(r"\+|\bplus\b|combination|combined with|\bin combo|\band\b|\bwith\b|followed by|/", re.I)
EARLY_COMBO_TITLE = re.compile(r"in combination|combination with|combined with|\bplus\b|\+|\bwith (low[- ]dose )?[a-z]+(mab|nib|platin|taxel|rubicin|mide|zomib|sone|tecan|abine|olimus)\b", re.I)
STUDY_PART_PLUS = re.compile(r"\b(parts?|arms?|cohorts?|groups?|stages?)\s+[a-z0-9]{1,3}\s*(\+|and|&|/)\s*[a-z0-9]{1,3}\b", re.I)
DOSE_UNIT_SLASH = re.compile(r"\d+(\.\d+)?\s*(mg|mcg|µg|ug|g)\s*/\s*(kg|m2|m\^2|m²|day|d|week|dose)|q\d+w|/\s*(kg|m2|m\^2|day)", re.I)
POP_TAG = [
    ("evaluable", re.compile(r"evaluable|efficacy[- ](analysis|set|population)|response[- ]evaluable|measurable", re.I)),
    ("itt", re.compile(r"\bitt\b|intent[- ]to[- ]treat|full analysis|\bfas\b|\bmitt\b|all (enrolled|treated)", re.I)),
    ("pp", re.compile(r"per[- ]protocol|\bpp\b", re.I)),
    ("safety", re.compile(r"safety (set|population|analysis)", re.I)),
]
NOT_SPECIFIC_TUMOR = re.compile(r"\bother\b|or lymphoma|solid tumou?rs|\bnon[- ](?!small|hodgkin)\w+|all comers|various|mixed|multiple tumou?r", re.I)
STUDY_PART = re.compile(r"\b(phase (i{1,3}|[123])[ab]?|part [a-z0-9]+|dose escalation( portion)?|(dose )?expansion( portion)?|dose( level)?( [a-z0-9])?\b|escalation|cohort [a-z0-9]+|arm [a-z0-9]+|portion)\b", re.I)
CANCER_WORD = re.compile(r"cancer|carcinoma|lymphoma|leuk[ae]mia|myeloma|tumou?r|sarcoma|melanoma|glioma|neoplasm|malignan", re.I)
DOSE_NOISE = re.compile(r"\(.*?\)|\d+(\.\d+)?\s*(mg|mcg|µg|ug|g|ml|mg/kg|mg/m2|mg/m\^2)\b|\b(tablets?|capsules?|injection|infusion|iv|oral|sc|subcutaneous|intravenous)\b", re.I)
CR_ONLY_OK = {"aml", "all", "mds"}


def norm_name(name: str) -> str:
    s = STUDY_PART.sub(" ", name.lower())
    s = DOSE_NOISE.sub(" ", s)
    s = re.sub(r"[^a-z0-9\- ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def specific_aliases(aliases) -> set[str]:
    return {a for a in aliases if len(a) >= 4 and not GENERIC_ALIAS.match(a) and not a.isdigit() and not labels(a)}


def _interventions(study: dict) -> list[dict]:
    return (study["protocolSection"].get("armsInterventionsModule") or {}).get("interventions", []) or []


def drug_entities(study: dict) -> list[dict]:
    """Distinct investigational drug entities: [{name, aliases:set}] merging overlapping aliases."""
    ents: list[dict] = []
    for iv in _interventions(study):
        if iv.get("type") not in DRUG_TYPES:
            continue
        name = iv.get("name") or ""
        if NON_INVESTIGATIONAL.search(name):
            continue
        if COMBO_NAME.search(DOSE_UNIT_SLASH.sub(" ", re.sub(r"\(.*?\)", " ", name))):
            ents.extend([{"name": norm_name(name), "aliases": {norm_name(name)}, "combo": True}] * 2)
            continue
        aliases = {norm_name(name)} | {norm_name(o) for o in iv.get("otherNames", []) or [] if o}
        aliases = {a for a in aliases if len(a) >= 3}
        if not aliases:
            continue
        merged = False
        for e in ents:
            if e["aliases"] & aliases or any(a in b or b in a for a in aliases for b in e["aliases"] if min(len(a), len(b)) >= 5):
                e["aliases"] |= aliases
                merged = True
                break
        if not merged:
            nm = norm_name(name) or sorted(aliases, key=len, reverse=True)[0]
            ents.append({"name": nm, "aliases": set(aliases)})
    return ents


def early_single_agent(study: dict, ents: list[dict]) -> bool:
    """Single investigational drug, no radiation/combination wording, drug name not a disease."""
    if len(ents) != 1 or ents[0].get("combo"):
        return False
    if labels(ents[0]["name"]) or not specific_aliases(ents[0]["aliases"]):
        return False
    ident = study["protocolSection"]["identificationModule"]
    titles = (ident.get("briefTitle") or "") + " " + (ident.get("officialTitle") or "")
    if EARLY_COMBO_TITLE.search(titles):
        return False
    return not any(iv.get("type") == "RADIATION" for iv in _interventions(study))


def trial_tumor_labels(study: dict) -> list[tuple[str, str]]:
    conds = (study["protocolSection"].get("conditionsModule") or {}).get("conditions", []) or []
    title = study["protocolSection"]["identificationModule"].get("briefTitle", "")
    return labels(" ; ".join(conds) + " ; " + title)


GENERIC_TITLE = re.compile(r"solid tumou?rs|malignancies|advanced cancers|multiple tumou?r|various tumou?r|basket", re.I)


def is_generic_solid(study: dict) -> bool:
    """Basket/dose-escalation style: any generic condition (without a specific label) or a generic title."""
    conds = (study["protocolSection"].get("conditionsModule") or {}).get("conditions", []) or []
    title = study["protocolSection"]["identificationModule"].get("briefTitle", "") or ""
    return any(GENERIC_SOLID.search(c) and not labels(c) for c in conds) or bool(GENERIC_TITLE.search(title))


def single_trial_tumor(study: dict) -> tuple[str, str] | None:
    if is_generic_solid(study):
        return None
    labs = trial_tumor_labels(study)
    if len({c for _, c in labs}) != 1:
        return None
    return labs[0]


def group_tumor(gr: GroupResponse) -> tuple[str, str] | None:
    if NOT_SPECIFIC_TUMOR.search(gr.group_title):
        return None
    labs = labels(gr.group_title)
    if not labs and CANCER_WORD.search(gr.group_desc) and not NOT_SPECIFIC_TUMOR.search(gr.group_desc):
        labs = labels(gr.group_desc)
    return labs[0] if len({c for _, c in labs}) == 1 else None


def _canon(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _ngrams(text: str) -> set[str]:
    w = re.findall(r"[a-z0-9]+", text.lower())
    out = set()
    for n in (1, 2, 3):
        for i in range(len(w) - n + 1):
            out.add("".join(w[i : i + n]))
    return out


def mentions_drug(text: str, aliases: set[str]) -> bool:
    grams = _ngrams(text)
    return any(_canon(a) in grams for a in aliases if len(_canon(a)) >= 3)


CHEMO_RX = re.compile(r"platin|taxel|rubicin|fluorouracil|5-fu|gemcitabine|pemetrexed|etoposide|irinotecan|capecitabine|cyclophosphamide|"
                      r"vincristine|azacitidine|azacytidine|decitabine|cytarabine|dexamethasone|prednis|radiat|radiother|chemo|placebo|"
                      r"surgery|ccrt|sbrt|imrt|proton|nivolumab|pembrolizumab|ipilimumab|atezolizumab|durvalumab|tremelimumab|rituximab|"
                      r"bendamustine|lenalidomide|bortezomib", re.I)


def expand_aliases(aliases: set[str], records: list[dict], blacklist: set[str] | None = None) -> set[str]:
    """Add names from later intervention entries whose name/otherName EXACTLY equals a known specific alias.

    Candidates must not be combination names, other known drugs (blacklist, canonical form), chemo/radiation words,
    or placebo; a chemo-like candidate is only allowed if it already canonically equals a known alias.
    """
    spec = specific_aliases(aliases)
    known = {_canon(a) for a in spec}
    black = blacklist or set()
    out = set(aliases)
    for rec in records:
        for iv in _interventions(rec):
            names = [iv.get("name") or ""] + list(iv.get("otherNames", []) or [])
            if COMBO_NAME.search(DOSE_UNIT_SLASH.sub(" ", re.sub(r"\(.*?\)", " ", names[0]))):
                continue
            if not any(_canon(norm_name(n)) in known or _canon(n) in known for n in names):
                continue
            for n in names:
                nn = norm_name(n)
                c = _canon(nn)
                if not nn or c in known or COMBO_NAME.search(n) or c in black or CHEMO_RX.search(nn):
                    continue
                if specific_aliases({nn}):
                    out.add(nn)
    return out


def _active_names(study: dict) -> list[tuple[str, str]]:
    out = []
    for iv in _interventions(study):
        t, n = iv.get("type"), iv.get("name") or ""
        if NON_INVESTIGATIONAL.search(n):
            continue
        if t in ACTIVE_TYPES or (t == "PROCEDURE" and ACTIVE_PROCEDURE.search(n)):
            out.append((t, n))
    return out


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", s.lower()))


GENERIC_TOKENS = {"arm", "a", "b", "c", "d", "e", "f", "cohort", "group", "part", "phase", "dose", "mg", "kg", "m2", "1", "2", "3", "4", "5", "the", "of", "in", "with", "and", "or", "patients", "participants"}
STRONG_COMBO = re.compile(r"\+|\bplus\b|combination|combined with|\bin combo|followed by", re.I)


def _arms(study: dict) -> list[dict]:
    return (study["protocolSection"].get("armsInterventionsModule") or {}).get("armGroups", []) or []


def _match_arm(study: dict, group_title: str) -> dict | None:
    gt = _tokens(group_title) - GENERIC_TOKENS
    best, best_j = None, 0.0
    for a in _arms(study):
        lab = a.get("label") or ""
        if lab.strip().lower() == group_title.strip().lower():
            return a
        at = _tokens(lab) - GENERIC_TOKENS
        if not at or not gt:
            continue
        j = len(gt & at) / len(gt | at)
        if at <= gt or gt <= at:
            j = max(j, 0.75)
        if j > best_j:
            best, best_j = a, j
    return best if best_j >= 0.5 else None


DESC_WITH_DRUG = re.compile(r"\b(with|and|plus)\s+(\w+[\s-]+){0,2}(nab-?paclitaxel|paclitaxel|docetaxel|carboplatin|cisplatin|oxaliplatin|gemcitabine|"
                            r"pemetrexed|etoposide|capecitabine|fluorouracil|irinotecan|doxorubicin|cyclophosphamide|dexamethasone|rituximab|"
                            r"chemotherapy|chemoradiation|radiotherapy|radiation)\b", re.I)
ARM_COMBO = re.compile(r"\+|\bplus\b|ccrt|chemoradi|followed by|combination|combined|concurrent", re.I)


def _combo_named(name: str) -> bool:
    return bool(COMBO_NAME.search(DOSE_UNIT_SLASH.sub(" ", re.sub(r"\(.*?\)", " ", name.partition(":")[2] or name))))


def _arm_is_mono(arm: dict, aliases: set[str]) -> bool:
    if ARM_COMBO.search((arm.get("label") or "") + " " + (arm.get("description") or "")):
        return False
    names = [n for n in arm.get("interventionNames", []) or [] if not NON_INVESTIGATIONAL.search(n)]
    if not names or any(_combo_named(n) for n in names):
        return False
    for n in names:
        typ, _, nm = n.partition(":")
        typ = typ.strip().upper()
        if typ == "RADIATION" or (typ == "PROCEDURE" and ACTIVE_PROCEDURE.search(nm)):
            return False
        if typ in ("DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION PRODUCT", "COMBINATION_PRODUCT") and not mentions_drug(nm, aliases):
            return False
    return mentions_drug(" ".join(names), aliases)


def group_is_mono(study: dict, gr: GroupResponse, aliases: set[str]) -> bool:
    """Group is monotherapy of the target drug (arm-level check; strict on combinations)."""
    title = STUDY_PART_PLUS.sub(" ", DOSE_UNIT_SLASH.sub(" ", gr.group_title))
    if PLACEBO_GROUP.search(gr.group_title) or STRONG_COMBO.search(title):
        return False
    if ARM_COMBO.search(gr.group_desc) or DESC_WITH_DRUG.search(gr.group_desc):
        return False
    arm0 = _match_arm(study, gr.group_title)
    if arm0 is not None and ARM_COMBO.search((arm0.get("label") or "") + " " + (arm0.get("description") or "")):
        return False
    active = _active_names(study)
    if any(mentions_drug(n, aliases) and _combo_named(n) for _, n in active):
        return False
    if active and all(t not in ("RADIATION", "PROCEDURE") and mentions_drug(n, aliases) for t, n in active):
        return True
    if re.search(r"\band\b|\bwith\b", title, re.I):
        return False
    others = {norm_name(n) for t, n in active if not mentions_drug(n, aliases)}
    if any(len(o) >= 4 and mentions_drug(title, {o}) for o in others):
        return False
    arm = _match_arm(study, gr.group_title)
    if arm is not None:
        return _arm_is_mono(arm, aliases)
    mono_arms = [a for a in _arms(study) if _arm_is_mono(a, aliases)]
    return len(mono_arms) == 1 and mentions_drug(title, aliases)


def _single_population(grs: list[GroupResponse]) -> list[GroupResponse]:
    tagged = {}
    for g in grs:
        for tag, rx in POP_TAG:
            if rx.search(g.group_title):
                tagged[g.group_id] = tag
                break
    tags = set(tagged.values())
    if len(tags) <= 1:
        return grs
    keep = next(t for t, _ in POP_TAG if t in tags)
    return [g for g in grs if tagged.get(g.group_id) == keep]


IMMUNE_RELATED = re.compile(r"immune[- ]related|\birrc\b|irecist|\bir-?bor\b", re.I)
EARLY_DESC_COMBO = re.compile(r"in combination with|combined with|\bplus\b|\+\s*[a-z]", re.I)


def _enrollment(study: dict) -> int | None:
    v = ((study["protocolSection"].get("designModule") or {}).get("enrollmentInfo") or {}).get("count")
    return int(v) if v else None


def build_units(study: dict, mono_aliases: set[str] | None = None, min_n: int = 5) -> list[dict]:
    """(trial, tumor) units from response outcomes.

    mono_aliases None: early single-agent trial (groups with combination wording dropped).
    mono_aliases set: later trial; keep only arm-verified monotherapy groups of that drug.
    """
    nct = study["protocolSection"]["identificationModule"]["nctId"]
    resp = all_responses(study)
    if not resp:
        return []
    trial_tumor = single_trial_tumor(study)
    enroll = _enrollment(study)
    by_outcome: dict[int, list[GroupResponse]] = defaultdict(list)
    for gr in resp:
        by_outcome[gr.outcome_idx].append(gr)
    candidates: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for _, grs in by_outcome.items():
        otitle = grs[0].outcome_title
        kept = []
        for gr in grs:
            if PLACEBO_GROUP.search(gr.group_title):
                continue
            if mono_aliases is None:
                stripped = STUDY_PART_PLUS.sub(" ", DOSE_UNIT_SLASH.sub(" ", gr.group_title))
                if re.search(r"\+|\bplus\b|combination|combined", stripped, re.I) or EARLY_DESC_COMBO.search(gr.group_desc):
                    continue
            elif not group_is_mono(study, gr, mono_aliases):
                continue
            kept.append(gr)
        kept = _single_population(kept)
        if not kept:
            continue
        totals = [g for g in kept if TOTAL_GROUP.search(g.group_title)]
        nontotal = [g for g in kept if not TOTAL_GROUP.search(g.group_title)]
        explicit: dict[tuple[str, str], list[GroupResponse]] = defaultdict(list)
        fallback: list[GroupResponse] = []
        for g in nontotal:
            t = group_tumor(g)
            if t:
                explicit[t].append(g)
            elif trial_tumor and not labels(g.group_title + " " + g.group_desc):
                fallback.append(g)
        if trial_tumor and fallback:
            if trial_tumor in explicit:
                explicit[trial_tumor] = explicit[trial_tumor] + fallback
                fallback = []
        for t, gs in explicit.items():
            candidates[t].append(_agg(nct, otitle, gs, "group_tumor", enroll))
        if trial_tumor and trial_tumor not in explicit:
            use = totals[:1] if totals else fallback
            if use:
                candidates[trial_tumor].append(_agg(nct, otitle, use, "trial_tumor", enroll))
    units = []
    for t, cands in candidates.items():
        if t[1] not in CR_ONLY_OK:
            cands = [c for c in cands if c["kind"] == "orr"]
        if not cands:
            continue
        best = max(cands, key=lambda u: (u["kind"] == "orr", not IMMUNE_RELATED.search(u["outcome_title"]), u["evaluable"], u["outcome_type"] == "PRIMARY", u["outcome_idx"]))
        if best["evaluable"] >= min_n:
            units.append({**best, "tumor_fine": t[0], "tumor_coarse": t[1]})
    return units


def _agg(nct: str, otitle: str, gs: list[GroupResponse], basis: str, enroll: int | None = None) -> dict:
    if enroll and len(gs) > 1 and sum(g.evaluable for g in gs) > enroll:
        gs = [max(gs, key=lambda g: g.evaluable)]  # overlapping populations: keep the largest single group
    return {
        "nct_id": nct,
        "outcome_title": otitle,
        "outcome_type": gs[0].outcome_type,
        "kind": gs[0].kind,
        "groups": " | ".join(g.group_title for g in gs),
        "n_groups": len(gs),
        "responders": sum(g.responders for g in gs),
        "evaluable": sum(g.evaluable for g in gs),
        "method": ",".join(sorted({g.method for g in gs})),
        "tumor_basis": basis,
        "outcome_idx": max(g.outcome_idx for g in gs),
    }


def same_drug(study: dict, aliases: set[str]) -> bool:
    """Later record really contains the target drug (by specific alias)."""
    spec = specific_aliases(aliases)
    return any(mentions_drug((iv.get("name") or "") + " " + " ".join(iv.get("otherNames", []) or []), spec) for iv in _interventions(study))


__all__ = ["drug_entities", "early_single_agent", "build_units", "single_trial_tumor", "trial_tumor_labels",
           "same_tumor", "norm_name", "mentions_drug", "specific_aliases", "same_drug"]
