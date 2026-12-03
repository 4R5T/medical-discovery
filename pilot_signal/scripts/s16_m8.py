"""M8: is M7's big 'later population' gain population reasoning or trial recognition (memory)?

recall   : from the M7 later-population text (drug masked), can the model name the drug / the trial?
extract  : one model turns each later trial's text into ABSTRACT attributes (subtype, line, biomarker, setting,
           prior therapy) with no titles, trial names, sponsors or drug names; aliases are masked again afterwards.
forecast : identity-blind forecasts with the abstract population (with / without early data).
score    : compare abstract vs full population text, and relate gains to recognition.
Usage: python scripts/s16_m8.py build_recall | build_extract | build_forecast | score
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME  # noqa: E402
from s15_population_forecast import BLIND, MODELS, mask, pairs, prompt  # noqa: E402
from units import mentions_drug, norm_name  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(16)
EXTRACTOR = "gpt-6.2-sol"
RECALL_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["drug_guess", "trial_guess", "nct_guess", "confidence"],
                 "properties": {"drug_guess": {"type": "string"}, "trial_guess": {"type": "string"}, "nct_guess": {"type": "string"}, "confidence": {"type": "number"}}}
EXTRACT_SCHEMA = {"type": "object", "additionalProperties": False,
                  "required": ["tumor_subtype", "line_of_therapy", "biomarker_selection", "setting", "prior_therapy", "other_key_criteria"],
                  "properties": {k: {"type": "string"} for k in ["tumor_subtype", "line_of_therapy", "biomarker_selection", "setting", "prior_therapy", "other_key_criteria"]}}
DRUGLIKE = re.compile(r"(?-i:\b[A-Z]{2,5}-?\d{2,6}[A-Z]?\b)|\b\w+(mab|nib|lib|tinib|ciclib|parib|rafenib|zomib|lisib|sertib|platin|taxel|rubicin|mide|tecan|stat)\b", re.I)


def _m7_pop_texts():
    """(unit_id, later_nct) -> the later-population sentence used in M7 'pop' prompts."""
    out = {}
    for l in open(ROOT / "runs/m7_tasks.jsonl"):
        t = json.loads(l)
        if t["cond"] == "blind_nodata_pop" and t["model"] == MODELS[0]:
            m = re.search(r"Target trial \(a later, separate trial of this agent\): (.*)\nPredict", t["prompt"], re.S)
            out[(t["unit_id"], t["later_nct"])] = m.group(1)
    return out


def build_recall():
    pops = _m7_pop_texts()
    rows, seen = [], set()
    for (u, lnct), txt in pops.items():
        if lnct in seen:
            continue
        seen.add(lnct)
        pr = ("Below is the description of a clinical trial with the study drug's name replaced by 'Agent X'.\n\n" + txt +
              "\n\nFrom your own knowledge only: which drug is Agent X, and which trial is this (name/acronym and NCT ID)? "
              "If you do not recognise it, say 'unknown'. Return JSON {\"drug_guess\": str, \"trial_guess\": str, \"nct_guess\": str, \"confidence\": number}.")
        for m in MODELS:
            rows.append({"id": f"m8r_{lnct}_{m}", "model": m, "effort": "medium", "prompt": pr, "schema": "scripts/schemas/schema_m8_recall.json", "unit_id": u, "later_nct": lnct})
    (ROOT / "scripts/schemas/schema_m8_recall.json").write_text(json.dumps(RECALL_SCHEMA, indent=1))
    (ROOT / "runs/m8r_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M8 recall tasks", len(rows))


def build_recall_abstract():
    abstract = json.load(open(ROOT / "data/m8_abstract_population.json"))
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    first_unit = pairs(D).groupby("later_nct").unit_id.first()
    rows = []
    for lnct, txt in abstract.items():
        pr = ("Below is an abstract description of the patient population of a clinical trial of an unnamed study drug ('Agent X').\n\n" + txt +
              "\n\nFrom your own knowledge only: which drug is Agent X, and which trial is this (name/acronym and NCT ID)? "
              "If you do not recognise it, say 'unknown'. Return JSON {\"drug_guess\": str, \"trial_guess\": str, \"nct_guess\": str, \"confidence\": number}.")
        for m in MODELS:
            rows.append({"id": f"m8ra_{lnct}_{m}", "model": m, "effort": "medium", "prompt": pr, "schema": "scripts/schemas/schema_m8_recall.json",
                         "unit_id": first_unit[lnct], "later_nct": lnct})
    (ROOT / "runs/m8ra_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M8 abstract-recall tasks", len(rows))


def build_extract():
    pops = _m7_pop_texts()
    rows, seen = [], set()
    for (u, lnct), txt in pops.items():
        if lnct in seen:
            continue
        seen.add(lnct)
        pr = ("Summarise the PATIENT POPULATION of this oncology trial as abstract attributes. Do NOT include any trial title, acronym, "
              "sponsor, drug name, drug code, comparator name or brand; describe prior therapies by class only (e.g. 'prior anti-HER2 antibody').\n\n" + txt +
              '\n\nReturn JSON {"tumor_subtype": str, "line_of_therapy": str, "biomarker_selection": str, "setting": str, "prior_therapy": str, '
              '"other_key_criteria": str}, each at most 20 words.')
        rows.append({"id": f"m8x_{lnct}", "model": EXTRACTOR, "effort": "low", "prompt": pr, "schema": "scripts/schemas/schema_m8_extract.json", "unit_id": u, "later_nct": lnct})
    (ROOT / "scripts/schemas/schema_m8_extract.json").write_text(json.dumps(EXTRACT_SCHEMA, indent=1))
    (ROOT / "runs/m8x_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M8 extract tasks", len(rows))


def _results(name):
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    out = []
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        if r.get("ok") and not r.get("tool_used") and r["id"] in tasks:
            out.append((tasks[r["id"]], r.get("parsed") or {}))
    return out


def build_forecast():
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    Di = D.set_index("unit_id")
    drug_by_later = {}
    for p in pairs(D).itertuples():
        drug_by_later.setdefault(p.later_nct, set()).update({norm_name(a) for a in str(Di.loc[p.unit_id].aliases).split("|")} | {p.drug})
    abstract = {}
    leaks = 0
    for t, p in _results("m8x"):
        txt = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in p.items())
        txt = mask(txt, drug_by_later.get(t["later_nct"], set()))
        if DRUGLIKE.search(txt):
            leaks += 1
            txt = DRUGLIKE.sub("[drug]", txt)
        abstract[t["later_nct"]] = txt
    rows = []
    for p in pairs(D).itertuples():
        if p.later_nct not in abstract:
            continue
        u = Di.loc[p.unit_id]
        tum = TUMOR_NAME.get(p.tumor_fine, p.tumor_fine)
        pop = f"a trial enrolling patients with these attributes — {abstract[p.later_nct]}"
        for data in (True, False):
            cond = f"blind_{'data' if data else 'nodata'}_abspop"
            pr = prompt(BLIND, data, pop, tum, int(u.responders), int(u.evaluable), str(u.phases), str(u.first_post)[:4])
            for m in MODELS:
                rows.append({"id": f"m8f_{p.unit_id}_{p.later_nct}_{cond}_{m}", "model": m, "effort": "medium", "prompt": pr,
                             "schema": "scripts/schemas/schema_m5.json", "unit_id": p.unit_id, "later_nct": p.later_nct, "cond": cond})
    (ROOT / "runs/m8f_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (ROOT / "data/m8_abstract_population.json").write_text(json.dumps(abstract, indent=1, ensure_ascii=False))
    print("M8 forecast tasks", len(rows), "| abstract texts", len(abstract), "| drug-like tokens scrubbed in", leaks)


def boot(d, drug, n=1000):
    drugs = drug.unique()
    vals = [np.mean(pd.concat([d[drug == x] for x in RNG.choice(drugs, len(drugs))])) for _ in range(n)]
    return [round(float(d.mean()), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score():
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    Di = D.set_index("unit_id")
    P = pairs(D)
    # recognition from full population text
    rec = []
    for t, p in _results("m8r"):
        u = Di.loc[t["unit_id"]]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        hit_drug = mentions_drug(str(p.get("drug_guess", "")), al)
        hit_nct = t["later_nct"] in str(p.get("nct_guess", "")).upper()
        rec.append({"later_nct": t["later_nct"], "model": t["model"], "drug_hit": hit_drug, "nct_hit": hit_nct})
    REC = pd.DataFrame(rec)
    reca = []
    if (ROOT / "runs/m8ra/results.jsonl").exists():
        for t, p in _results("m8ra"):
            u = Di.loc[t["unit_id"]]
            al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
            reca.append({"later_nct": t["later_nct"], "model": t["model"], "drug_hit": mentions_drug(str(p.get("drug_guess", "")), al),
                         "nct_hit": t["later_nct"] in str(p.get("nct_guess", "")).upper()})
    RECA = pd.DataFrame(reca)
    # forecasts: M7 conditions + M8 abstract conditions
    rows = []
    for name in ("m7", "m8f"):
        for t, p in _results(name):
            rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "cond": t["cond"], "model": t["model"],
                         "pred": max(0.0, float(p.get("predicted_orr_pct", np.nan)) / 100)})
    F = pd.DataFrame(rows).merge(P, on=["unit_id", "later_nct"])
    F["err"] = (F.pred - F.lr / F.ln).abs()
    out = {"recognition": {m: {"drug_named": round(float(g.drug_hit.mean()), 3), "nct_named": round(float(g.nct_hit.mean()), 3), "n_trials": int(len(g))}
                           for m, g in REC.groupby("model")},
           "recognition_from_abstract": {m: {"drug_named": round(float(g.drug_hit.mean()), 3), "nct_named": round(float(g.nct_hit.mean()), 3)}
                                         for m, g in RECA.groupby("model")} if len(RECA) else {},
           "cells": {}, "contrasts": {}, "by_recognition": {}, "by_abstract_recognition": {}}
    keep = ["blind_nodata_nopop", "blind_data_nopop", "blind_nodata_pop", "blind_data_pop", "blind_nodata_abspop", "blind_data_abspop", "mech_nodata_nopop"]
    for m, g in F.groupby("model"):
        w = g.pivot_table(index=["unit_id", "later_nct", "drug"], columns="cond", values="err").reset_index().dropna(subset=keep)
        out["cells"][m] = {c: round(float(w[c].mean()), 4) for c in keep}
        out["contrasts"][m] = {  # positive = second condition has lower error
            "abstract_pop_gain_vs_none": boot(w.blind_nodata_nopop - w.blind_nodata_abspop, w.drug),
            "full_text_gain_over_abstract": boot(w.blind_nodata_abspop - w.blind_nodata_pop, w.drug),
            "evidence_gain_given_abstract_pop": boot(w.blind_nodata_abspop - w.blind_data_abspop, w.drug),
            "abstract_pop_vs_mechanism": boot(w.mech_nodata_nopop - w.blind_nodata_abspop, w.drug),
        }
        w = w.merge(P[["unit_id", "later_nct", "lr", "ln"]], on=["unit_id", "later_nct"])
        w["bayes"] = (w.unit_id.map(Di.shrunk_orr) - w.lr / w.ln).abs()
        cols = ("blind_nodata_pop", "blind_nodata_abspop", "blind_data_abspop", "blind_nodata_nopop", "blind_data_nopop", "mech_nodata_nopop", "bayes")
        rr = REC[REC.model == m].set_index("later_nct")
        w["recognised"] = w.later_nct.map(rr.drug_hit | rr.nct_hit)
        for flag, gg in w.groupby("recognised"):
            out["by_recognition"][f"{m}|recognised={flag}"] = {"n": int(len(gg)), **{c: round(float(gg[c].mean()), 4) for c in cols}}
        if len(RECA):
            ra = RECA[RECA.model == m].set_index("later_nct")
            w["recog_abs"] = w.later_nct.map(ra.drug_hit | ra.nct_hit)
            for flag, gg in w.groupby("recog_abs"):
                out["by_abstract_recognition"][f"{m}|recognised={flag}"] = {"n": int(len(gg)), "drugs": int(gg.drug.nunique()), **{c: round(float(gg[c].mean()), 4) for c in cols},
                    # positive = second has lower error
                    "abs_pop_vs_bayes": boot(gg.bayes - gg.blind_nodata_abspop, gg.drug),
                    "evidence_gain_given_abs_pop": boot(gg.blind_nodata_abspop - gg.blind_data_abspop, gg.drug),
                    "abs_pop_plus_data_vs_bayes": boot(gg.bayes - gg.blind_data_abspop, gg.drug)}
    (ROOT / "report/m8_recognition.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build_recall": build_recall, "build_recall_abstract": build_recall_abstract, "build_extract": build_extract, "build_forecast": build_forecast, "score": score}[sys.argv[1]]()
