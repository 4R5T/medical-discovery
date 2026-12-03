"""Tumor-type taxonomy: maps free text (group titles, conditions) to (fine, coarse) tumor labels.

Order matters: more specific patterns first. Generic labels end with '_nos' and match on coarse group.
"""
from __future__ import annotations

import re

# (fine_label, coarse_label, regex)
PATTERNS: list[tuple[str, str, str]] = [
    ("nsclc", "lung", r"non[- ]?small[- ]?cell|\bnsclc\b|lung adenocarcinoma|squamous cell lung|lung squamous"),
    ("sclc", "lung", r"(?<!non-)(?<!non )(?<!non)small[- ]cell lung|\bsclc\b|small cell carcinoma of the lung"),
    ("lung_nos", "lung", r"\blung\b"),
    ("mesothelioma", "mesothelioma", r"mesothelioma"),
    ("tnbc", "breast", r"triple[- ]negative|\btnbc\b"),
    ("breast", "breast", r"breast"),
    ("gastric", "gastroesoph", r"\bgastric|stomach|gastro-?o?esophageal junction|\bgej\b|\bgec\b"),
    ("esophageal", "gastroesoph", r"o?esophag"),
    ("colorectal", "colorectal", r"colorectal|\bcolon\b|rectal|\bcrc\b|\bmcrc\b"),
    ("anal", "anal", r"\banal\b"),
    ("hcc", "liver", r"hepatocellular|\bhcc\b|liver cancer"),
    ("biliary", "biliary", r"biliary|cholangio|gallbladder|bile duct"),
    ("pancreatic", "pancreatic", r"pancrea"),
    ("uveal_melanoma", "melanoma", r"uveal|ocular melanoma"),
    ("melanoma", "melanoma", r"melanoma"),
    ("merkel", "skin_other", r"merkel"),
    ("cscc", "skin_other", r"cutaneous squamous|\bcscc\b|basal cell carcinoma|\bbcc\b"),
    ("rcc", "kidney", r"renal cell|\brcc\b|kidney cancer|renal cancer|renal carcinoma"),
    ("urothelial", "urothelial", r"urothelial|bladder|transitional cell"),
    ("prostate", "prostate", r"prostat|\bmcrpc\b|\bcrpc\b"),
    ("ovarian", "gyn", r"ovar|fallopian|primary peritoneal"),
    ("endometrial", "gyn", r"endometri|uterine|uterus"),
    ("cervical", "gyn", r"cervical|cervix"),
    ("hnscc", "head_neck", r"head and neck|head & neck|\bhnscc\b|\bscchn\b|oropharyn|laryn|oral cavity|nasopharyn"),
    ("thyroid", "thyroid", r"thyroid"),
    ("kaposi", "kaposi", r"kaposi"),
    ("gist", "sarcoma", r"gastrointestinal stromal|\bgist\b"),
    ("sarcoma", "sarcoma", r"sarcoma|osteosarcoma|ewing|rhabdomyo|liposarc|leiomyosarc"),
    ("glioma", "cns", r"gliom|glioblastoma|\bgbm\b|astrocytom|oligodendrogli"),
    ("neuroblastoma", "pediatric_solid", r"neuroblastoma"),
    ("net", "neuroendocrine", r"neuroendocrine|carcinoid|(?-i:\bp?NETs?\b)"),
    ("germ_cell", "germ_cell", r"germ cell|testicular"),
    ("dlbcl", "lymphoma", r"diffuse large|\bdlbcl\b"),
    ("follicular", "lymphoma", r"follicular lymphoma|(?-i:\bFL\b)"),
    ("mantle", "lymphoma", r"mantle cell|\bmcl\b"),
    ("marginal", "lymphoma", r"marginal zone|\bmzl\b|malt lymphoma"),
    ("hodgkin", "hodgkin", r"(?<!non-)(?<!non )hodgkin|\bchl\b"),
    ("tcell_lymphoma", "lymphoma", r"anaplastic large cell|\bs?alcl\b|t[- ]cell lymphoma|\bptcl\b|\bctcl\b|mycosis fungoides|s[eé]zary|\batll\b"),
    ("cll", "cll", r"chronic lymphocytic|\bcll\b|small lymphocytic|\bsll\b"),
    ("lymphoma_nos", "lymphoma", r"lymphoma|\bnhl\b"),
    ("aml", "aml", r"acute myel|\baml\b"),
    ("all", "all", r"acute lymphoblastic|acute lymphocytic|(?-i:\b[BT]?-?ALL\b)"),
    ("cml", "cml", r"chronic myel|\bcml\b"),
    ("mds", "mds", r"myelodysplas|\bmds\b"),
    ("myeloma", "myeloma", r"myeloma|(?-i:\bMM\b)"),
    ("mpn", "mpn", r"myelofibrosis|myeloproliferative|polycythemia"),
]
COMPILED = [(f, c, re.compile(p, re.I)) for f, c, p in PATTERNS]

GENERIC_SOLID = re.compile(
    r"solid tumou?r|advanced cancer|malignan|neoplasm|carcinoma$|cancer$|tumou?rs?$|metasta", re.I
)


def labels(text: str) -> list[tuple[str, str]]:
    """All (fine, coarse) labels found in text, most specific first, de-duplicated per coarse group."""
    if not isinstance(text, str) or not text.strip():
        return []
    found: list[tuple[str, str]] = []
    seen_coarse_specific: set[str] = set()
    for fine, coarse, rx in COMPILED:
        if rx.search(text):
            if fine.endswith("_nos") and coarse in seen_coarse_specific:
                continue
            found.append((fine, coarse))
            if not fine.endswith("_nos"):
                seen_coarse_specific.add(coarse)
    # drop breast if tnbc found, lung_nos if a specific lung found (handled), etc.
    fines = {f for f, _ in found}
    if "nsclc" in fines and "sclc" in fines and not re.search(r"(?<!n)\bsclc\b", text, re.I):
        found = [x for x in found if x[0] != "sclc"]
    if re.search(r"papillomatosis", text, re.I):
        found = [x for x in found if x[0] != "hnscc"]
    if "kaposi" in fines:
        found = [x for x in found if x[0] != "sarcoma"]
    if "hodgkin" in fines and not re.search(r"non[- ]?hodgkin", text, re.I):
        found = [x for x in found if x[0] != "lymphoma_nos"]
    if "tnbc" in fines:
        found = [x for x in found if x[0] != "breast"]
    return found


def single_label(text: str) -> tuple[str, str] | None:
    """Return the label if text maps to exactly one fine label, else None."""
    labs = labels(text)
    return labs[0] if len(labs) == 1 else None


def same_tumor(a: tuple[str, str], b: tuple[str, str]) -> bool:
    """Strict fine-label match; only generic lung is allowed to match NSCLC (v2, after QA)."""
    if a[0] == b[0]:
        return True
    return frozenset({a[0], b[0]}) == frozenset({"lung_nos", "nsclc"})
