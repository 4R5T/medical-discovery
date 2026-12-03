"""Pre-registered factorial forecasts for the prospective registry (results not yet posted).

Same conditions as M7/M8 so the retrospective conclusions can be re-tested without any memory of outcomes:
blind_nodata_nopop, blind_data_nopop, blind_nodata_abspop, blind_data_abspop, mech_nodata_nopop (+ existing M5).
Steps: build_extract -> (run m9x) -> build_forecast -> (run m9f) -> table (report/m5_factorial_predictions.tsv).
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from prompts import TUMOR_NAME  # noqa: E402
from s5_build_tasks import GENERIC_MECH, load_mechanisms  # noqa: E402
from s15_population_forecast import BLIND, MODELS, mask, population, prompt  # noqa: E402
from s16_m8 import DRUGLIKE, EXTRACTOR  # noqa: E402
from units import norm_name  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONDS = [("blind", False, None), ("blind", True, None), ("blind", False, "abs"), ("blind", True, "abs"), ("mech", False, None)]


def _targets():
    P = pd.read_csv(ROOT / "data/prospective_targets.tsv", sep="\t")
    return P[P.tier == "prospective"].reset_index(drop=True)


def build_extract():
    P = _targets()
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "prospective_records")}
    rows, seen = [], set()
    for p in P.itertuples():
        if p.later_nct in seen:
            continue
        seen.add(p.later_nct)
        u = D.loc[p.unit_id]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        txt = population(recs[p.later_nct], al)
        pr = ("Summarise the PATIENT POPULATION of this oncology trial as abstract attributes. Do NOT include any trial title, acronym, "
              "sponsor, drug name, drug code, comparator name or brand; describe prior therapies by class only (e.g. 'prior anti-HER2 antibody').\n\n" + txt +
              '\n\nReturn JSON {"tumor_subtype": str, "line_of_therapy": str, "biomarker_selection": str, "setting": str, "prior_therapy": str, '
              '"other_key_criteria": str}, each at most 20 words.')
        rows.append({"id": f"m9x_{p.later_nct}", "model": EXTRACTOR, "effort": "low", "prompt": pr, "schema": "scripts/schemas/schema_m8_extract.json",
                     "unit_id": p.unit_id, "later_nct": p.later_nct})
    (ROOT / "runs/m9x_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M9 extract tasks", len(rows))


def build_forecast():
    P = _targets()
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    mech = load_mechanisms(pd.read_csv(ROOT / "data/early_units.tsv", sep="\t"))
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m9x_tasks.jsonl")}
    abstract = {}
    for l in open(ROOT / "runs/m9x/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            u = D.loc[t["unit_id"]]
            al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
            txt = mask("; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in (r.get("parsed") or {}).items()), al)
            abstract[t["later_nct"]] = DRUGLIKE.sub("[drug]", txt)
    rows = []
    for p in P.itertuples():
        if p.later_nct not in abstract:
            continue
        u = D.loc[p.unit_id]
        tum = TUMOR_NAME.get(p.tumor_fine, p.tumor_fine)
        for ident, data, pop in CONDS:
            line = BLIND if ident == "blind" else f"Agent X — {mech.get(u.drug, GENERIC_MECH)}"
            pop_txt = f"a trial enrolling patients with these attributes — {abstract[p.later_nct]}" if pop else None
            cond = f"{ident}_{'data' if data else 'nodata'}_{'abspop' if pop else 'nopop'}"
            pr = prompt(line, data, pop_txt, tum, int(u.responders), int(u.evaluable), str(u.phases), str(u.first_post)[:4])
            for m in MODELS:
                rows.append({"id": f"m9f_{p.unit_id}_{p.later_nct}_{cond}_{m}", "model": m, "effort": "medium", "prompt": pr,
                             "schema": "scripts/schemas/schema_m5.json", "unit_id": p.unit_id, "later_nct": p.later_nct, "cond": cond})
    (ROOT / "runs/m9f_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (ROOT / "data/m9_abstract_population_prospective.json").write_text(json.dumps(abstract, indent=1, ensure_ascii=False))
    print("M9 forecast tasks", len(rows))


def table():
    P = _targets()
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m9f_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m9f/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "col": f"{t['model']}|{t['cond']}",
                         "pred": round(max(0.0, float((r.get("parsed") or {}).get("predicted_orr_pct", float("nan"))) / 100), 4)})
    W = pd.DataFrame(rows).pivot_table(index=["unit_id", "later_nct"], columns="col", values="pred").reset_index()
    out = P[["unit_id", "early_nct", "drug", "tumor_fine", "early_responders", "early_evaluable", "shrunk_orr", "later_nct", "later_status", "later_primary_completion"]].merge(W, on=["unit_id", "later_nct"], how="left")
    out.insert(0, "snapshot", "2026-12-02")
    out.to_csv(ROOT / "report/m5_factorial_predictions.tsv", sep="\t", index=False)
    print("factorial registry rows", len(out), "prediction columns", len([c for c in out.columns if "|" in c]))


if __name__ == "__main__":
    {"build_extract": build_extract, "build_forecast": build_forecast, "table": table}[sys.argv[1]]()
