"""M7: does knowing the LATER trial's population explain the identity advantage?

Pair-level (early unit x contributing later monotherapy trial, later n >= 10) full factorial:
identity {blind, mechanism} x early data {yes, no} x later-population description {yes, no}; 3 models, 1 rep.
Truth = that later trial's own monotherapy ORR. Drug names are masked in every text.
Usage: python scripts/s15_population_forecast.py build | score
"""
import json
import re
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from prompts import TUMOR_NAME  # noqa: E402
from s5_build_tasks import GENERIC_MECH, load_mechanisms  # noqa: E402
from units import _arm_is_mono, _arms, norm_name, specific_aliases  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
MIN_N = 10
RNG = np.random.default_rng(15)
BLIND = "Agent X — an investigational anticancer agent (identity and mechanism not disclosed)"


def mask(text: str, aliases) -> str:
    for a in sorted(aliases, key=len, reverse=True):
        if len(a) >= 4:
            text = re.sub(re.escape(a).replace(r"\-", r"[- ]?").replace(r"\ ", r"[- ]?"), "Agent X", text, flags=re.I)
    return text


def population(rec: dict, aliases) -> str:
    ps = rec["protocolSection"]
    t = ps["identificationModule"].get("officialTitle") or ps["identificationModule"].get("briefTitle", "")
    ph = "/".join((ps.get("designModule") or {}).get("phases", []) or []).replace("PHASE", "phase ").lower()
    conds = "; ".join((ps.get("conditionsModule") or {}).get("conditions", []) or [])
    arms = [a.get("label", "") for a in _arms(rec) if _arm_is_mono(a, specific_aliases(aliases) or aliases)]
    el = re.sub(r"\s+", " ", ((ps.get("eligibilityModule") or {}).get("eligibilityCriteria") or ""))[:900]
    return mask(f'"{t}" ({ph}); conditions: {conds}; monotherapy arm: {" | ".join(arms)[:150]}; eligibility excerpt: {el}', aliases)


def prompt(identity: str, data: bool, pop: str | None, tumor: str, r: int, n: int, phase: str, year: str) -> str:
    ph = phase.replace("PHASE", "phase ").replace("|", "/").lower()
    ev = (f"Earlier evidence: in an early-phase trial ({ph}, first registered {year}), {r}/{n} patients with {tumor} had an objective "
          f"response (complete + partial) on this agent alone ({100 * r / n:.0f}%)." if data else
          f"An early-phase trial of this agent ({ph}, first registered {year}) enrolled patients with {tumor}; its results are NOT shown to you.")
    tgt = (f"Target trial (a later, separate trial of this agent): {pop}" if pop else
           f"Target trial: a later, separate trial testing this agent as monotherapy in {tumor} (no further details).")
    return (
        "You are forecasting an oncology trial result.\n"
        f"Agent: {identity}\n{ev}\n{tgt}\n"
        "Predict the objective response rate reported for the arm receiving this agent as MONOTHERAPY in the target trial, the probability "
        "that it is at least 20%, and your confidence (0-1). Base your answer on the information above and general oncology knowledge.\n"
        'Return JSON {"predicted_orr_pct": number, "prob_orr_ge_20pct": number, "confidence": number, "rationale": str (<=25 words)}.'
    )


def pairs(D: pd.DataFrame) -> pd.DataFrame:
    C = D[D.later_mono_evaluable.fillna(0) >= 10]
    rows = [(u.unit_id, u.nct_id, u.tumor_fine, u.drug, t.split(":")[0], int(t.split(":")[1].split("/")[0]), int(t.split(":")[1].split("/")[1]))
            for u in C.itertuples() for t in str(u.later_mono_trials).split(";") if t]
    P = pd.DataFrame(rows, columns=["unit_id", "nct_id", "tumor_fine", "drug", "later_nct", "lr", "ln"])
    return P[P.ln >= MIN_N].reset_index(drop=True)


def build() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    mech = load_mechanisms(U)
    later = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}
    Di = D.set_index("unit_id")
    rows = []
    for p in pairs(D).itertuples():
        u = Di.loc[p.unit_id]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        pop = population(later[p.later_nct], al)
        tum = TUMOR_NAME.get(p.tumor_fine, p.tumor_fine)
        for ident, data, withpop in product(("blind", "mech"), (True, False), (True, False)):
            line = BLIND if ident == "blind" else f"Agent X — {mech.get(u.drug, GENERIC_MECH)}"
            cond = f"{ident}_{'data' if data else 'nodata'}_{'pop' if withpop else 'nopop'}"
            pr = prompt(line, data, pop if withpop else None, tum, int(u.responders), int(u.evaluable), str(u.phases), str(u.first_post)[:4])
            for m in MODELS:
                rows.append({"id": f"m7_{p.unit_id}_{p.later_nct}_{cond}_{m}", "model": m, "effort": "medium", "prompt": pr,
                             "schema": "scripts/schemas/schema_m5.json", "unit_id": p.unit_id, "later_nct": p.later_nct, "cond": cond})
    (ROOT / "runs/m7_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"M7 tasks: {len(rows)} ({len(rows) // (8 * len(MODELS))} pairs)")


def boot(d: pd.Series, drug: pd.Series, n=1000) -> list[float]:
    drugs = drug.unique()
    vals = [np.mean(pd.concat([d[drug == x] for x in RNG.choice(drugs, len(drugs))])) for _ in range(n)]
    return [round(float(d.mean()), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    P = pairs(D)
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m7_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m7/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "cond": t["cond"], "model": t["model"],
                         "pred": max(0.0, float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100)})
    R = pd.DataFrame(rows).merge(P, on=["unit_id", "later_nct"])
    R["err"] = (R.pred - R.lr / R.ln).abs()
    shr = D.set_index("unit_id").shrunk_orr
    base = P.assign(bayes_err=(P.unit_id.map(shr) - P.lr / P.ln).abs())
    out = {"pairs": int(len(P)), "units": int(P.unit_id.nunique()), "drugs": int(P.drug.nunique()),
           "mae_bayes_unit_estimate": round(float(base.bayes_err.mean()), 4), "cells": {}, "contrasts": {}}
    contrasts = {
        "population_effect_blind_with_data": ("blind_data_nopop", "blind_data_pop"),
        "population_effect_mech_no_data": ("mech_nodata_nopop", "mech_nodata_pop"),
        "identity_effect_with_pop_no_data": ("blind_nodata_pop", "mech_nodata_pop"),
        "identity_effect_with_pop_and_data": ("blind_data_pop", "mech_data_pop"),
        "identity_effect_no_pop_no_data": ("blind_nodata_nopop", "mech_nodata_nopop"),
        "evidence_effect_mech_pop": ("mech_nodata_pop", "mech_data_pop"),
        "evidence_effect_blind_pop": ("blind_nodata_pop", "blind_data_pop"),
        "evidence_effect_mech_nopop": ("mech_nodata_nopop", "mech_data_nopop"),
        "blind_pop_data_vs_mech_nopop_nodata": ("mech_nodata_nopop", "blind_data_pop"),
    }
    for m, g in R.groupby("model"):
        w = g.pivot_table(index=["unit_id", "later_nct", "drug"], columns="cond", values="err").reset_index()
        out["cells"][m] = {c: round(float(w[c].mean()), 4) for c in sorted(set(g.cond))}
        # positive = the second condition has LOWER error (the added information helps)
        out["contrasts"][m] = {k: boot(w[a] - w[b], w.drug) for k, (a, b) in contrasts.items()}
    (ROOT / "report/m7_population_forecast.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
