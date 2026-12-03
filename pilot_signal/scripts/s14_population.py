"""M6: population-match check for the main alternative explanation (later trials enrolled a different population).

build: one prompt per (early unit, contributing later trial) pair; drug names masked; two classifier models.
score: keep pairs that BOTH classifiers judge comparable for ORR; recompute the later ORR from those pairs only and
       re-run the identity x evidence comparison on units that still have >= 10 later evaluable patients.
Usage: python scripts/s14_population.py build | score
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from units import _arm_is_mono, _arms, norm_name, specific_aliases  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CLASSIFIERS = ["gpt-6.2-sol", "gpt-6.1-terra"]
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["relation", "comparable_for_orr", "reason"],
    "properties": {
        "relation": {"type": "string", "enum": ["same", "biomarker_enriched", "biomarker_broader", "earlier_line", "later_line", "different_setting", "other"]},
        "comparable_for_orr": {"type": "boolean"}, "reason": {"type": "string"},
    },
}
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
RNG = np.random.default_rng(14)


def mask(text: str, aliases) -> str:
    for a in sorted(aliases, key=len, reverse=True):
        if len(a) >= 4:
            text = re.sub(re.escape(a).replace(r"\-", r"[- ]?").replace(r"\ ", r"[- ]?"), "[study drug]", text, flags=re.I)
    return text


def elig(rec: dict, n=1400) -> str:
    return re.sub(r"\s+", " ", ((rec["protocolSection"].get("eligibilityModule") or {}).get("eligibilityCriteria") or ""))[:n]


def describe(rec: dict, extra: str, aliases) -> str:
    ps = rec["protocolSection"]
    t = ps["identificationModule"].get("officialTitle") or ps["identificationModule"].get("briefTitle", "")
    conds = "; ".join((ps.get("conditionsModule") or {}).get("conditions", []) or [])
    ph = "/".join((ps.get("designModule") or {}).get("phases", []) or [])
    return mask(f"Title: {t}\nPhase: {ph}\nConditions: {conds}\n{extra}\nEligibility (excerpt): {elig(rec)}", aliases)


def build() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    C = D[D.later_mono_evaluable.fillna(0) >= 10]
    early = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "early_records")}
    later = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}
    rows = []
    sch = ROOT / "scripts/schemas/schema_m6.json"
    sch.write_text(json.dumps(SCHEMA, indent=1))
    for u in C.itertuples():
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        er = early[u.nct_id]
        e_txt = describe(er, f"Early cohort used: {u.groups[:300]} (tumor: {u.tumor_fine})", al)
        for t in str(u.later_mono_trials).split(";"):
            if not t:
                continue
            lnct = t.split(":")[0]
            lr = later.get(lnct)
            if lr is None:
                continue
            arms = [a.get("label", "") + ": " + (a.get("description") or "")[:200] for a in _arms(lr) if _arm_is_mono(a, specific_aliases(al) or al)]
            l_txt = describe(lr, "Monotherapy arm(s): " + " | ".join(arms)[:500], al)
            prompt = (
                "Compare the patient populations of two oncology trials of the same drug ([study drug]).\n\n"
                f"EARLY TRIAL COHORT\n{e_txt}\n\nLATER TRIAL (monotherapy arm)\n{l_txt}\n\n"
                "Is the later monotherapy population the same kind of population as the early cohort, so that their objective "
                "response rates are directly comparable? Consider tumor subtype, biomarker selection, line of therapy and setting "
                "(metastatic vs adjuvant/neoadjuvant/maintenance). relation: same | biomarker_enriched (later requires a biomarker the "
                "early cohort did not) | biomarker_broader | earlier_line | later_line | different_setting | other.\n"
                'Return JSON {"relation": str, "comparable_for_orr": bool, "reason": str (<=25 words)}.'
            )
            for m in CLASSIFIERS:
                rows.append({"id": f"m6_{u.unit_id}_{lnct}_{m}", "model": m, "effort": "medium", "prompt": prompt,
                             "schema": "scripts/schemas/schema_m6.json", "unit_id": u.unit_id, "nct_id": u.nct_id,
                             "tumor_fine": u.tumor_fine, "later_nct": lnct, "later_counts": t.split(":")[1]})
    (ROOT / "runs/m6_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"M6 tasks: {len(rows)} ({len(rows) // len(CLASSIFIERS)} pairs)")


def boot_mean(d: pd.Series, drug: pd.Series, n=1000) -> list[float]:
    drugs = drug.unique()
    vals = [np.mean(pd.concat([d[drug == x] for x in RNG.choice(drugs, len(drugs))])) for _ in range(n)]
    return [round(float(d.mean()), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score() -> None:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m6_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m6/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            p = r.get("parsed") or {}
            rows.append({**{k: t[k] for k in ("unit_id", "nct_id", "tumor_fine", "later_nct", "later_counts", "model")},
                         "relation": p.get("relation"), "comparable": bool(p.get("comparable_for_orr"))})
    Rr = pd.DataFrame(rows)
    piv = Rr.pivot_table(index=["unit_id", "nct_id", "tumor_fine", "later_nct", "later_counts"], columns="model", values="comparable", aggfunc="first").reset_index()
    piv["both"] = piv[CLASSIFIERS].all(axis=1)
    agree = float((piv[CLASSIFIERS[0]] == piv[CLASSIFIERS[1]]).mean())
    rel = Rr.groupby(["model", "relation"]).size().unstack(fill_value=0).to_dict(orient="index")
    piv["r"] = piv.later_counts.str.split("/").str[0].astype(int)
    piv["n"] = piv.later_counts.str.split("/").str[1].astype(int)
    m = piv[piv.both].groupby(["unit_id", "nct_id", "tumor_fine"]).agg(r=("r", "sum"), n=("n", "sum")).reset_index()
    m = m[m.n >= 10].assign(later_matched=lambda d: d.r / d.n)
    P = pd.read_csv(ROOT / "report/m4_unit_predictions.tsv", sep="\t").merge(m[["nct_id", "tumor_fine", "later_matched"]], on=["nct_id", "tumor_fine"])
    P["err"] = (P.pred_orr - P.later_matched).abs()
    base = P.drop_duplicates(["nct_id", "tumor_fine"])
    out = {"pairs": int(len(piv)), "pairs_comparable_both": int(piv.both.sum()), "classifier_agreement": round(agree, 3), "relations": rel,
           "matched_units": int(len(base)), "matched_drugs": int(base.drug.nunique()),
           "mae_bayes": round(float((base.shrunk_orr - base.later_matched).abs().mean()), 4),
           "mae_raw": round(float((base.raw_orr - base.later_matched).abs().mean()), 4),
           "slope_later_on_raw": round(float(np.polyfit(base.raw_orr, base.later_matched, 1)[0]), 3), "models": {}}
    for mm, g in P.groupby("model"):
        w = g.pivot_table(index=["nct_id", "tumor_fine", "drug"], columns="variant", values="err").reset_index()
        out["models"][mm] = {v: round(float(w[v].mean()), 4) for v in ("mech_nodata", "masked", "blind_data", "name_nodata", "named")}
        out["models"][mm]["add_data_change_given_mech"] = boot_mean(w.masked - w.mech_nodata, w.drug)
        out["models"][mm]["blind_minus_bayes"] = boot_mean(w.blind_data - (base.set_index(["nct_id", "tumor_fine"]).loc[list(zip(w.nct_id, w.tumor_fine))].shrunk_orr.values - base.set_index(["nct_id", "tumor_fine"]).loc[list(zip(w.nct_id, w.tumor_fine))].later_matched.values).__abs__(), w.drug)
    sc = ROOT / "report/m6_spotcheck.tsv"
    if sc.exists():  # independent 20-pair human-style review, stratified by the classifiers' both-rule call
        S = pd.read_csv(sc, sep="\t")
        S["stratum"] = S.pair.str.extract(r"\[(\w+)\]")[0]
        S["comparable"] = S["your call"].str.startswith("可比")
        n_false, n_true = int((~piv.both & ~piv[CLASSIFIERS].any(axis=1)).sum()), int(piv[CLASSIFIERS].any(axis=1).sum())
        bf, et = S[S.stratum == "both_false"], S[S.stratum != "both_false"]
        k, n = int(bf.comparable.sum()), len(bf)
        z = 1.96; ph = k / n; d = 1 + z * z / n; c = (ph + z * z / (2 * n)) / d; h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
        share_true = float(et.comparable.mean())
        est = lambda q: (n_false * q + n_true * share_true) / len(piv)
        out["spotcheck"] = {"n_reviewed": int(len(S)), "agree_with_both_rule": int((S.agree == "yes").sum()),
                            "both_false_comparable": f"{k}/{n}", "either_true_comparable": f"{int(et.comparable.sum())}/{len(et)}",
                            "est_comparable_share": round(est(ph), 3), "est_comparable_share_ci": [round(est(c - h), 3), round(est(c + h), 3)]}
    piv.to_csv(ROOT / "report/m6_pairs.tsv", sep="\t", index=False)
    (ROOT / "report/m6_population.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
