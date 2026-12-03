"""Extract per-group objective-response counts (responders / evaluable) from CT.gov API v2 records.

v2 (after QA round 1): CR-only outcomes are tagged (kept only for leukemia/MDS downstream), 'Non- Responders'
handled, CRu counted as response (lymphoma), proportions (0-1) scaled by N, ORR classes that include SD rejected.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

RESP_TITLE = re.compile(
    r"objective response|overall response|\borr\b|best overall response|\bbor\b|response rate|"
    r"tumou?r response|complete (response|remission)|overall remission|cr\s*\+\s*pr|"
    r"partial response|responders?\b",
    re.I,
)
EXCLUDE_TITLE = re.compile(
    r"duration|time to|\bdor\b|\bttr\b|pharmacodynamic|immune response|antibod|immunogenic|molecular|"
    r"cytogenetic|hematologic improvement|biomarker|\bpsa\b|ca-?125|metabolic|\bpet\b|pathologic|\bpcr\b|"
    r"disease control|clinical benefit|\bdcr\b|\bcbr\b|minimal residual|\bmrd\b|serolog|virolog|"
    r"quality of life|pain|symptom|survival|progression[- ]free|correlat|association|change from|"
    r"biochemical|radiographic progression|transfusion|spleen|vgpr or better|(>=|≥|at least)\s*(a\s*)?vgpr|"
    r"very good partial response or better|clinical complete|histolog|clearance|\bcbr\b|sustained|or better|or stable|\bor sd\b|/sd\b|"
    r"good tolerance|intracranial|\bcns\b|rano-bm|after (neo)?adjuvant|post[- ]neoadjuvant|following (neoadjuvant|chemo)",
    re.I,
)
ORR_TERMS = re.compile(
    r"objective|overall response|\borr\b|best overall|\bbor\b|partial|cr\s*\+\s*pr|cr or pr|cr/pr|tumou?r response|"
    r"overall remission|(?<!complete )(?<!complete remission )response rate",
    re.I,
)
CR_ONLY_TITLE = re.compile(r"complete (response|remission)|\bcr\b|\bcrc\b|composite complete", re.I)
ORR_CLASS = re.compile(
    r"objective response|overall response|\borr\b|cr\s*\+\s*pr|cr\s*/\s*pr|cr or pr|complete or partial|"
    r"responders?$|^responders?|^response$|^yes$|confirmed response|best overall response of (cr|pr)",
    re.I,
)
CR_PR_CLASS = re.compile(
    r"complete (response|remission)|partial (response|remission)|\bs?cr[ihpu]?\b|\bpr\b|\bvgpr\b|"
    r"very good partial|stringent",
    re.I,
)
CRU_CLASS = re.compile(r"\bcru\b|complete (response|remission),?\s*(\(?unconfirmed|unconfirmed)|unconfirmed complete", re.I)
NON_RESP_CLASS = re.compile(
    r"stable|progress|not evaluable|non[-\s]*evaluable|unknown|missing|minor|\bmr\b|\bsd\b|\bpd\b|\bne\b|"
    r"no response|non[-\s]*respon|\bnon\b|unconfirmed|molecular|\bmrd\b|hematologic|cytogenetic|^no$|not assessed|"
    r"\bnr\b|disease control|clinical benefit",
    re.I,
)
AGG_LABEL = re.compile(r"cr\s*[+/]\s*pr|cr or pr|complete or partial|objective response|\borr\b", re.I)
TOTAL_GROUP = re.compile(r"(^|[\s_:(\-])(all|total|overall)\b|all (subjects|participants|patients|cohorts|treated)", re.I)
PLACEBO_GROUP = re.compile(
    r"placebo|best supportive|observation|standard of care|\bsoc\b|investigator'?s choice|physician'?s choice|"
    r"standard chemotherapy|\bextreme\b|control arm|comparator",
    re.I,
)


@dataclass(frozen=True)
class GroupResponse:
    nct_id: str
    outcome_title: str
    outcome_type: str
    group_id: str
    group_title: str
    group_desc: str
    responders: int
    evaluable: int
    method: str
    kind: str  # 'orr' or 'cr_only'
    outcome_idx: int = 0


def _num(x) -> float | None:
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _denoms(om: dict) -> dict[str, int]:
    out: dict[str, int] = {}
    for d in om.get("denoms", []) or []:
        if str(d.get("units", "")).lower().startswith("participant"):
            for c in d.get("counts", []) or []:
                v = _num(c.get("value"))
                if v is not None:
                    out[c.get("groupId")] = int(v)
    return out


def _labelled_values(om: dict) -> list[tuple[str, str, float]]:
    """(label, groupId, value) for every measurement; label = class title + category title."""
    rows = []
    for cl in om.get("classes", []) or []:
        ct = (cl.get("title") or "").strip()
        for cat in cl.get("categories", []) or []:
            cat_t = (cat.get("title") or "").strip()
            label = (ct + " " + cat_t).strip()
            for m in cat.get("measurements", []) or []:
                v = _num(m.get("value"))
                if v is not None:
                    rows.append((label, m.get("groupId"), v))
    return rows


CONTEXT_STRIP = re.compile(
    r"\(?\b(stringent |very good |morphologic |immune[- ]related |confirmed )?(complete|partial) (response|remission)\b\)?|"
    r"\(?\b(s?cr[ihpu]?|pr|vgpr)\b\)?|cr/ned|,?\s*\(?unconfirmed\)?",
    re.I,
)
CONTEXT_PRIORITY = [
    re.compile(r"(?<!un)confirmed", re.I),
    re.compile(r"overall|best", re.I),
    re.compile(r"central|independent|icrrc|\birc\b|bicr|blinded", re.I),
    re.compile(r"investigator", re.I),
    re.compile(r"^on treatment$", re.I),
]


def _context(label: str) -> str:
    return re.sub(r"[\s:,\-()]+", " ", CONTEXT_STRIP.sub(" ", label)).strip().lower()


def _pick_context(resp_labels: set[str], vals: list) -> tuple[set[str], str] | None:
    """If response labels span several contexts (timepoints/assessors), keep one context."""
    from taxonomy import labels as tumor_labels

    ctx = {l: _context(l) for l in resp_labels}
    contexts = set(ctx.values())
    if len(contexts) <= 1:
        return resp_labels, ""
    if any(tumor_labels(c) for c in contexts if c):
        return None
    for rx in CONTEXT_PRIORITY:
        hits = [c for c in contexts if rx.search(c)]
        if len(hits) == 1:
            return {l for l, c in ctx.items() if c == hits[0]}, "_ctx"
    totals = {c: sum(v for lab, _, v in vals if ctx.get(lab) == c) for c in contexts}
    best = max(totals, key=totals.get)
    return {l for l, c in ctx.items() if c == best}, "_ctxmax"


def outcome_kind(om: dict) -> str | None:
    """'orr', 'cr_only', or None if not a response outcome."""
    title = om.get("title") or ""
    if not RESP_TITLE.search(title) or EXCLUDE_TITLE.search(title):
        return None
    if ORR_TERMS.search(title):
        return "orr"
    if CR_ONLY_TITLE.search(title):
        return "cr_only"
    return "orr"


def is_response_outcome(om: dict) -> bool:
    return outcome_kind(om) is not None


def _is_responder_label(l: str) -> bool:
    if CRU_CLASS.search(l):
        return True
    return bool(CR_PR_CLASS.search(l)) and not NON_RESP_CLASS.search(l)


def _is_orr_label(l: str) -> bool:
    return bool(ORR_CLASS.search(l)) and not NON_RESP_CLASS.search(l) and not re.search(r"\bsd\b|stable", l, re.I)


def extract(nct_id: str, om: dict, idx: int = 0) -> list[GroupResponse]:
    """Per-group responders/evaluable for one response outcome; [] if not parseable."""
    kind = outcome_kind(om)
    if kind is None:
        return []
    unit = (om.get("unitOfMeasure") or "").lower()
    is_pct = "percent" in unit or "%" in unit
    is_prop = "proportion" in unit or "fraction" in unit
    is_count = "participant" in unit or "patient" in unit or "subject" in unit
    if not (is_pct or is_count or is_prop):
        return []
    if (om.get("paramType") or "") not in ("COUNT_OF_PARTICIPANTS", "NUMBER", "COUNT_OF_UNITS"):
        return []
    denoms = _denoms(om)
    vals = _labelled_values(om)
    if not vals:
        return []
    if not is_pct and vals and all(v <= 1 for _, _, v in vals) and any(0 < v < 1 for _, _, v in vals):
        is_prop = True
    labels = {lab for lab, _, _ in vals}
    by_group: dict[str, float] = {}
    if labels == {""}:
        method = "unlabelled_orr"
        for _, g, v in vals:
            by_group[g] = by_group.get(g, 0) + v
    else:
        orr_labels = [l for l in labels if _is_orr_label(l)]
        if len(orr_labels) == 1:
            method = "orr_class"
            for lab, g, v in vals:
                if lab == orr_labels[0]:
                    by_group[g] = v
        else:
            resp_labels = {l for l in labels if _is_responder_label(l)}
            agg = {l for l in resp_labels if AGG_LABEL.search(l)}
            if agg and (resp_labels - agg):
                resp_labels -= agg
            if not resp_labels:
                return []
            picked = _pick_context(resp_labels, vals)
            if picked is None:
                return []
            resp_labels, suffix = picked
            method = "sum_cr_pr" + suffix
            for lab, g, v in vals:
                if lab in resp_labels:
                    by_group[g] = by_group.get(g, 0) + v
    out = []
    groups = {g.get("id"): g for g in om.get("groups", []) or []}
    for gid, v in by_group.items():
        n = denoms.get(gid)
        if not n or n <= 0:
            continue
        if is_pct:
            resp = round(v / 100.0 * n)
        elif is_prop:
            resp = round(v * n)
        else:
            resp = int(round(v))
        if resp < 0 or resp > n:
            continue
        g = groups.get(gid, {})
        out.append(
            GroupResponse(
                nct_id=nct_id,
                outcome_title=om.get("title") or "",
                outcome_type=om.get("type") or "",
                group_id=gid,
                group_title=g.get("title") or "",
                group_desc=(g.get("description") or "")[:400],
                responders=resp,
                evaluable=n,
                method=method + ("_pct" if is_pct else "_prop" if is_prop else ""),
                kind=kind,
                outcome_idx=idx,
            )
        )
    return out


def all_responses(study: dict) -> list[GroupResponse]:
    nct = study["protocolSection"]["identificationModule"]["nctId"]
    oms = ((study.get("resultsSection") or {}).get("outcomeMeasuresModule") or {}).get("outcomeMeasures", []) or []
    out: list[GroupResponse] = []
    for i, om in enumerate(oms):
        out.extend(extract(nct, om, i))
    return out
