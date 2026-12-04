"""M12: counterfactual evidence sensitivity. How much does the forecast move when only the early data change?

This needs no later outcome, so outcome memory cannot inflate it. For each of the 71 analysis units, the early result is
replaced by counterfactual values: ORR 10% vs 50% at n = 10 and n = 60. The tumour type, phase and year stay real.
Identity is either hidden or given as the mechanism text; no later population is given (M7 prompt).
Sensitivity = (forecast at 50% - forecast at 10%) / 0.40, i.e. the slope of the forecast on the early ORR.

References:
- Empirical-Bayes weight n / (n + a + b) with the domain prior fitted on early data (what a Beta-binomial forecaster would do).
- The retrospective transport slope of later on early ORR (0.60; report 3.1).

Hypotheses written before running:
(a) With identity hidden, sensitivity > 0 and larger at n = 60 than at n = 10.
(b) With the mechanism given, sensitivity is lower than hidden (prior knowledge anchors the forecast).

Usage: python scripts/s26_evidence_sensitivity.py build | score
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME  # noqa: E402
from s5_build_tasks import GENERIC_MECH, load_mechanisms  # noqa: E402
from s15_population_forecast import BLIND, MODELS, prompt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LEVELS = {"lo": 0.10, "hi": 0.50}
NS = (10, 60)
RNG = np.random.default_rng(26)
FAKE_NAMES = ["velantinib", "corafostat", "milvadenant", "tresolimab", "quinapirsen", "dorazetide", "fexalumab", "rivantrine", "solbezatin", "ombraxicept"]
NEUTRAL = ("Write your rationale in plain clinical language, keep it brief, and avoid abbreviations that a general reader might not know. "
           "Base your answer on the information above and general oncology knowledge.")
INSTRUCTION = ("Treat the early-trial result as new evidence: update your expectation from prior knowledge in proportion to the "
               "sample size, as a Bayesian statistician would. If the evidence conflicts with what you know about this agent, do not ignore it. "
               "Base your answer on the information above and general oncology knowledge.")
NB = 1000


def units() -> pd.DataFrame:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    return D[D.later_mono_evaluable.fillna(0) >= 10].reset_index(drop=True)


def build() -> None:
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    mech = load_mechanisms(U)
    rows = []
    for u in units().itertuples():
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        for ident in ("blind", "mech"):
            line = BLIND if ident == "blind" else f"Agent X — {mech.get(u.drug, GENERIC_MECH)}"
            for n in NS:
                for lv, orr in LEVELS.items():
                    pr = prompt(line, True, None, tum, int(round(orr * n)), n, str(u.phases), str(u.first_post)[:4])
                    for m in MODELS:
                        rows.append({"id": f"m12_{u.unit_id}_{ident}_n{n}_{lv}_{m}", "model": m, "effort": "medium", "prompt": pr,
                                     "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": ident, "n": n, "level": lv})
    (ROOT / "runs/m12_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    # follow-up (added after the first M12 result): identity given by drug name, so it matches the M1B familiarity probe
    rows_n = []
    for u in units().itertuples():
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        als = [a for a in str(u.aliases).split("|") if a != u.drug][:8]
        line = f"{u.drug} (other names: {', '.join(als)})"
        for n in NS:
            for lv, orr in LEVELS.items():
                pr = prompt(line, True, None, tum, int(round(orr * n)), n, str(u.phases), str(u.first_post)[:4])
                for m in MODELS:
                    rows_n.append({"id": f"m12n_{u.unit_id}_name_n{n}_{lv}_{m}", "model": m, "effort": "medium", "prompt": pr,
                                   "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": "name", "n": n, "level": lv})
    (ROOT / "runs/m12n_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_n))
    # second follow-up: same name prompts plus an explicit evidence-weighting instruction (is the anchoring steerable?)
    rows_i = [dict(r, id=r["id"].replace("m12n_", "m12i_").replace("_name_", "_nameinstr_"), ident="name_instr",
                   prompt=r["prompt"].replace("Base your answer on the information above and general oncology knowledge.", INSTRUCTION))
              for r in rows_n]
    assert all(INSTRUCTION in r["prompt"] for r in rows_i)
    (ROOT / "runs/m12i_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_i))
    # controls requested by the third review (added before seeing their results):
    # (c1) a fictitious drug name in the same format (no knowledge possible) -> does the name FORMAT lower sensitivity?
    # (c2) the real name plus a neutral sentence of similar length -> is the M12i effect just "one more sentence"?
    rows_c = []
    for k, u in enumerate(units().itertuples()):
        fake = FAKE_NAMES[k % len(FAKE_NAMES)]
        tum = TUMOR_NAME.get(u.tumor_fine, u.tumor_fine)
        for n in NS:
            for lv, orr in LEVELS.items():
                pr = prompt(f"{fake} (other names: {fake.upper()[:3]}-{100 + k})", True, None, tum, int(round(orr * n)), n, str(u.phases), str(u.first_post)[:4])
                for m in MODELS:
                    rows_c.append({"id": f"m12c_{u.unit_id}_fakename_n{n}_{lv}_{m}", "model": m, "effort": "medium", "prompt": pr,
                                   "schema": "scripts/schemas/schema_m5.json", "unit_id": u.unit_id, "ident": "fake_name", "n": n, "level": lv})
    rows_c += [dict(r, id=r["id"].replace("m12n_", "m12c_").replace("_name_", "_nameneutral_"), ident="name_neutral",
                    prompt=r["prompt"].replace("Base your answer on the information above and general oncology knowledge.", NEUTRAL))
               for r in rows_n]
    assert sum(NEUTRAL in r["prompt"] for r in rows_c) == len(rows_n)
    (ROOT / "runs/m12c_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_c))
    print("M12c (controls) tasks", len(rows_c))
    # third follow-up: real early data, M7 mechanism condition (mech_data_nopop) + the same instruction -> accuracy vs M7
    rows_r = []
    for t in map(json.loads, open(ROOT / "runs/m7_tasks.jsonl")):
        if t["cond"] == "mech_data_nopop":
            pr = t["prompt"].replace("Base your answer on the information above and general oncology knowledge.", INSTRUCTION)
            assert INSTRUCTION in pr
            rows_r.append(dict(t, id=t["id"].replace("m7_", "m12r_", 1), cond="mech_data_nopop_instr", prompt=pr))
    (ROOT / "runs/m12r_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_r))
    print("M12 tasks", len(rows), "| M12n (name) tasks", len(rows_n), "| M12i (name + instruction) tasks", len(rows_i), "| M12r (real data + instruction)", len(rows_r))


def validate(name: str) -> int:
    """Fail fast: every task has exactly one ok, tool-free result with a numeric prediction in [0, 100]. Returns the count."""
    tasks = {json.loads(l)["id"] for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    res = [json.loads(l) for l in open(ROOT / f"runs/{name}/results.jsonl")]
    ids = [r["id"] for r in res if r.get("ok") and not r.get("tool_used")]
    vals = [(r.get("parsed") or {}).get("predicted_orr_pct") for r in res if r.get("ok") and not r.get("tool_used")]
    assert len(ids) == len(set(ids)) == len(tasks) and set(ids) == tasks, f"{name}: incomplete or duplicated results"
    assert all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in vals), f"{name}: missing or out-of-range predictions"
    return len(ids)


def boot(df: pd.DataFrame, stat) -> list:
    drugs = df.drug.unique()
    g = {d: df[df.drug == d] for d in drugs}
    vals = [stat(pd.concat([g[d].assign(drug=f"{d}#{i}") for i, d in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(NB)]
    return [round(float(stat(df)), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score() -> None:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m12_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m12/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            rows.append({k: t[k] for k in ("unit_id", "model", "ident", "n", "level")} | {"pred": float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100})
    R = pd.DataFrame(rows)
    validate("m12")
    D = units().set_index("unit_id")
    pri = json.load(open(ROOT / "report/a_summary.json"))["priors"]
    S = R.pivot_table(index=["unit_id", "model", "ident", "n"], columns="level", values="pred").reset_index()
    S["sens"] = (S.hi - S.lo) / (LEVELS["hi"] - LEVELS["lo"])
    S["drug"] = S.unit_id.map(D.drug)
    S["domain"] = S.unit_id.map(D.domain)
    S["bayes_w"] = [n / (n + pri[d]["a"] + pri[d]["b"]) for n, d in zip(S.n, S.domain)]
    out = {"n_calls_ok": int(len(R)), "units": int(S.unit_id.nunique()), "drugs": int(S.drug.nunique()),
           "bayes_weight": {f"n{n}": round(float(S[S.n == n].drop_duplicates("unit_id").bayes_w.mean()), 3) for n in NS},
           "retrospective_transport_slope": 0.60, "cells": {}, "contrasts": {}}
    for m in MODELS:
        g = S[S.model == m]
        out["cells"][m] = {f"{i}_n{n}": {"sensitivity": boot(x, lambda d: float(d.sens.mean())), "pred_lo": round(float(x.lo.mean()), 4), "pred_hi": round(float(x.hi.mean()), 4)}
                           for (i, n), x in g.groupby(["ident", "n"])}
        w = g.pivot_table(index=["unit_id", "drug"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index()
        out["contrasts"][m] = {
            **{f"blind_minus_mech_n{n}": boot(w, lambda d, n=n: float((d[f"blind_n{n}"] - d[f"mech_n{n}"]).mean())) for n in NS},
            **{f"n60_minus_n10_{i}": boot(w, lambda d, i=i: float((d[f"{i}_n60"] - d[f"{i}_n10"]).mean())) for i in ("blind", "mech")},
        }
    # robustness (appended so the numbers above keep their RNG draws): drug-weighted contrasts, share of units, by domain
    out["robustness"] = {}
    for m in MODELS:
        w = S[S.model == m].pivot_table(index=["unit_id", "drug", "domain"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index()
        out["robustness"][m] = {
            **{f"blind_minus_mech_n{n}_drug_weighted": boot(w, lambda d, n=n: float((d[f"blind_n{n}"] - d[f"mech_n{n}"]).groupby(d.drug).mean().mean())) for n in NS},
            **{f"share_units_mech_lower_n{n}": round(float((w[f"mech_n{n}"] < w[f"blind_n{n}"]).mean()), 3) for n in NS},
            **{f"blind_minus_mech_n10_{dom}": round(float((g.blind_n10 - g.mech_n10).mean()), 4) for dom, g in w.groupby("domain")},
        }
    # exploratory: is the down-weighting larger where the model knows the drug-tumour pair (M1B: names a later trial)?
    M1 = pd.read_csv(ROOT / "report/m1b_rows.tsv", sep="\t")[["unit_id", "model", "nct_hit"]]
    out["by_familiarity_m1b"] = {}
    for m in MODELS:
        w = S[S.model == m].pivot_table(index=["unit_id", "drug"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index().merge(M1[M1.model == m], on="unit_id")
        w["drop"] = w.blind_n10 - w.mech_n10
        out["by_familiarity_m1b"][m] = {"n_familiar": int(w.nct_hit.sum()), "n_unfamiliar": int((~w.nct_hit).sum()),
                                        "drop_n10_familiar": round(float(w[w.nct_hit]["drop"].mean()), 4), "drop_n10_unfamiliar": round(float(w[~w.nct_hit]["drop"].mean()), 4),
                                        "familiar_minus_unfamiliar": boot(w, lambda d: float(d[d.nct_hit]["drop"].mean() - d[~d.nct_hit]["drop"].mean()))}
    if (ROOT / "runs/m12n/results.jsonl").exists():
        out["name_identity"] = name_identity(S, M1, pri, D)
    if (ROOT / "runs/m12i/results.jsonl").exists():
        out["instruction"] = instruction_effect(S, D)
    if (ROOT / "runs/m12r/results.jsonl").exists():
        validate("m12r")
        out["instruction_real_data"] = instruction_real_data()
        out["conflict_analysis"] = conflict_analysis()
    if (ROOT / "runs/m12c/results.jsonl").exists():
        out["controls"] = controls(S, D)
    if (ROOT / "runs/m13p/results.jsonl").exists():
        out["confidence_moderation"] = confidence_moderation(S, D)
    (ROOT / "report/m12_evidence_sensitivity.json").write_text(json.dumps(out, indent=2))
    S.to_csv(ROOT / "report/m12_sensitivity_by_unit.tsv", sep="\t", index=False)
    print(json.dumps(out, indent=1))


def name_identity(S: pd.DataFrame, M1: pd.DataFrame, pri: dict, D: pd.DataFrame) -> dict:
    """Follow-up: identity given by drug name (matches the M1B familiarity probe). Separate RNG so earlier numbers are unchanged."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(261)
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m12n_tasks.jsonl")}
    rows = []
    for l in open(ROOT / "runs/m12n/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            rows.append({k: t[k] for k in ("unit_id", "model", "ident", "n", "level")} | {"pred": float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100})
    N = pd.DataFrame(rows).pivot_table(index=["unit_id", "model", "ident", "n"], columns="level", values="pred").reset_index()
    N["sens"] = (N.hi - N.lo) / (LEVELS["hi"] - LEVELS["lo"])
    N["drug"] = N.unit_id.map(D.drug)
    A = pd.concat([S[["unit_id", "model", "ident", "n", "sens", "drug", "lo", "hi"]], N[["unit_id", "model", "ident", "n", "sens", "drug", "lo", "hi"]]])
    out = {"n_calls_ok": int(len(rows)), "cells": {}, "contrasts": {}, "by_familiarity_m1b": {}}
    for m in MODELS:
        g = N[N.model == m]
        out["cells"][m] = {f"name_n{n}": {"sensitivity": boot(x, lambda d: float(d.sens.mean())), "pred_lo": round(float(x.lo.mean()), 4), "pred_hi": round(float(x.hi.mean()), 4)}
                           for n, x in g.groupby("n")}
        w = A[A.model == m].pivot_table(index=["unit_id", "drug"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index().merge(M1[M1.model == m], on="unit_id")
        out["contrasts"][m] = {f"blind_minus_name_n{n}": boot(w, lambda d, n=n: float((d[f"blind_n{n}"] - d[f"name_n{n}"]).mean())) for n in NS} | {
            f"mech_minus_name_n{n}": boot(w, lambda d, n=n: float((d[f"mech_n{n}"] - d[f"name_n{n}"]).mean())) for n in NS}
        w["drop"] = w.blind_n10 - w.name_n10
        out["by_familiarity_m1b"][m] = {"drop_n10_familiar": round(float(w[w.nct_hit]["drop"].mean()), 4), "drop_n10_unfamiliar": round(float(w[~w.nct_hit]["drop"].mean()), 4),
                                        "familiar_minus_unfamiliar": boot(w, lambda d: float(d[d.nct_hit]["drop"].mean() - d[~d.nct_hit]["drop"].mean()))}
    RNG = main_rng
    return out


def _sens(name: str, D: pd.DataFrame) -> pd.DataFrame:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    rows = []
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if t and r.get("ok") and not r.get("tool_used"):
            rows.append({k: t[k] for k in ("unit_id", "model", "ident", "n", "level")} | {"pred": float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100})
    N = pd.DataFrame(rows).pivot_table(index=["unit_id", "model", "ident", "n"], columns="level", values="pred").reset_index()
    return N.assign(sens=(N.hi - N.lo) / (LEVELS["hi"] - LEVELS["lo"]), drug=N.unit_id.map(D.drug))


def instruction_effect(S: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Second follow-up: drug name + explicit evidence-weighting instruction vs drug name alone (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(262)
    A = pd.concat([S[["unit_id", "model", "ident", "n", "sens", "drug", "lo", "hi"]], _sens("m12n", D), _sens("m12i", D)])
    out = {"n_calls_ok": validate("m12i"), "cells": {}, "contrasts": {}}
    for m in MODELS:
        g = A[(A.model == m) & (A.ident == "name_instr")]
        out["cells"][m] = {f"name_instr_n{n}": {"sensitivity": boot(x, lambda d: float(d.sens.mean())), "pred_lo": round(float(x.lo.mean()), 4), "pred_hi": round(float(x.hi.mean()), 4)}
                           for n, x in g.groupby("n")}
        w = A[A.model == m].pivot_table(index=["unit_id", "drug"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index()
        out["contrasts"][m] = {f"instr_minus_name_n{n}": boot(w, lambda d, n=n: float((d[f"name_instr_n{n}"] - d[f"name_n{n}"]).mean())) for n in NS} | {
            f"blind_minus_instr_n{n}": boot(w, lambda d, n=n: float((d[f"blind_n{n}"] - d[f"name_instr_n{n}"]).mean())) for n in NS}
    RNG = main_rng
    return out


def instruction_real_data(post: "dict | None" = None) -> dict:
    """Real early data, mechanism identity: forecast error with vs without the evidence-weighting instruction (M12r vs M7).
    Positive = the instruction lowers the error. Subsets: all pairs, results posted after 2024-07 (less memory), no M11 claim.
    `post` (later_nct -> bool) replaces the CT.gov results-posting split; s29_pubmed passes the PubMed-aware split."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(263)
    from s19_review_checks import load_pairs
    from s22_temporal import CUT, _later
    _, P, _, _ = load_pairs()
    recs = _later()
    P["post"] = ([pd.to_datetime(((recs[n]["protocolSection"].get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date")) >= CUT for n in P.later_nct]
                 if post is None else [bool(post[n]) for n in P.later_nct])
    K = pd.read_csv(ROOT / "report/m11_outcome_knowledge.tsv", sep="\t")[["later_nct", "model", "claim"]]

    def preds(name, cond):
        tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
        rows = []
        for l in open(ROOT / f"runs/{name}/results.jsonl"):
            r = json.loads(l)
            t = tasks.get(r["id"])
            if t and r.get("ok") and not r.get("tool_used") and t["cond"] == cond:
                rows.append({"unit_id": t["unit_id"], "later_nct": t["later_nct"], "model": t["model"], "pred": max(0.0, float((r.get("parsed") or {}).get("predicted_orr_pct", np.nan)) / 100)})
        return pd.DataFrame(rows)
    a = preds("m7", "mech_data_nopop").rename(columns={"pred": "plain_1"})
    b = preds("m7r2b", "mech_data_nopop").rename(columns={"pred": "plain_2"})
    c = preds("m12r", "mech_data_nopop_instr").rename(columns={"pred": "instr"})
    W = a.merge(b, on=["unit_id", "later_nct", "model"]).merge(c, on=["unit_id", "later_nct", "model"]).merge(P, on=["unit_id", "later_nct"]).merge(K, on=["later_nct", "model"], how="left")
    W = W.assign(plain_avg=(W.plain_1 + W.plain_2) / 2, early=W.unit_id.map(pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id").raw_orr))
    W = W.merge(preds("m7", "mech_nodata_nopop").rename(columns={"pred": "nodata"}), on=["unit_id", "later_nct", "model"])
    e = lambda d, c: (d[c] - d.later).abs()
    out = {"n_rows": int(len(W)), "models": {}}
    for m in MODELS:
        g = W[W.model == m]
        res = {"corr_with_early_raw": {k: round(float(g[k].corr(g.early)), 3) for k in ("nodata", "plain_1", "plain_2", "instr")},
               "mae": {k: round(float(e(g, k).mean()), 4) for k in ("plain_1", "plain_2", "plain_avg", "instr")} | {"bayes": round(float((g.shr - g.later).abs().mean()), 4)}}
        for sub, x in (("all", g), ("post_cutoff", g[g.post]), ("no_m11_claim", g[~g.claim.astype(bool)])):
            res[sub] = {"n": int(len(x)), "instr_vs_plain_1": boot(x, lambda d: float((e(d, "plain_1") - e(d, "instr")).mean())),
                        "instr_vs_plain_avg": boot(x, lambda d: float((e(d, "plain_avg") - e(d, "instr")).mean())),
                        "instr_vs_bayes": boot(x, lambda d: float(((d.shr - d.later).abs() - e(d, "instr")).mean()))}
        out["models"][m] = res
    RNG = main_rng
    return out


def controls(S: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Third-review controls: fictitious drug name (format without knowledge) and real name + neutral sentence (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(265)
    n_ok = validate("m12c")
    A = pd.concat([S[["unit_id", "model", "ident", "n", "sens", "drug", "lo", "hi"]], _sens("m12n", D), _sens("m12i", D), _sens("m12c", D)])
    out = {"n_calls_ok": n_ok, "cells": {}, "contrasts": {}}
    pairs = {"blind_minus_fake": ("blind", "fake_name"), "fake_minus_name": ("fake_name", "name"), "neutral_minus_name": ("name_neutral", "name"),
             "instr_minus_neutral": ("name_instr", "name_neutral")}
    for m in MODELS:
        g = A[A.model == m]
        out["cells"][m] = {f"{i}_n{n}": {"sensitivity": boot(x, lambda d: float(d.sens.mean())), "pred_lo": round(float(x.lo.mean()), 4), "pred_hi": round(float(x.hi.mean()), 4)}
                           for (i, n), x in g[g.ident.isin(["fake_name", "name_neutral"])].groupby(["ident", "n"])}
        w = g.pivot_table(index=["unit_id", "drug"], columns=["ident", "n"], values="sens")
        w.columns = [f"{i}_n{n}" for i, n in w.columns]
        w = w.reset_index()
        out["contrasts"][m] = {f"{k}_n{n}": boot(w, lambda d, a=a, b=b, n=n: float((d[f"{a}_n{n}"] - d[f"{b}_n{n}"]).mean())) for k, (a, b) in pairs.items() for n in NS}
    RNG = main_rng
    return out


def confidence_moderation(S: pd.DataFrame, D: pd.DataFrame) -> dict:
    """Exploratory, added after M13p. Moderator = the model's self-reported confidence when forecasting from the real name
    with early results withheld (M13p, same prompt format). (1) Does the name-condition down-weighting grow with confidence?
    (2) Is that confidence calibrated, i.e. is the no-data prior closer to the pooled later ORR when confidence is high?
    Spearman correlations with drug bootstrap; confidence terciles within model (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(266)
    t13 = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m13p_tasks.jsonl")}
    C = pd.DataFrame([{"unit_id": t13[r["id"]]["unit_id"], "model": t13[r["id"]]["model"], "conf": float(r["parsed"]["confidence"]),
                       "prior": float(r["parsed"]["predicted_orr_pct"]) / 100} for r in map(json.loads, open(ROOT / "runs/m13p/results.jsonl"))])
    A = pd.concat([S[["unit_id", "model", "ident", "n", "sens", "drug"]], _sens("m12n", D)[["unit_id", "model", "ident", "n", "sens", "drug"]]])
    w = A.pivot_table(index=["unit_id", "model", "drug"], columns=["ident", "n"], values="sens")
    w.columns = [f"{i}_n{n}" for i, n in w.columns]
    w = w.reset_index().merge(C, on=["unit_id", "model"])
    w["truth"] = w.unit_id.map(D.later_mono_responders / D.later_mono_evaluable)
    w["prior_err"] = (w.prior - w.truth).abs()
    sp = lambda a, b: (lambda d: float(d[a].corr(d[b], method="spearman")))
    out = {}
    for m in MODELS:
        g = w[w.model == m].assign(drop10=lambda d: d.blind_n10 - d.name_n10, drop60=lambda d: d.blind_n60 - d.name_n60)
        g["tercile"] = pd.qcut(g.conf.rank(method="first"), 3, labels=["low", "mid", "high"])
        out[m] = {"conf_mean": round(float(g.conf.mean()), 3),
                  "spearman_conf_drop_n10": boot(g, sp("conf", "drop10")), "spearman_conf_drop_n60": boot(g, sp("conf", "drop60")),
                  "name_slope_n10_by_conf": {str(k): round(float(x.name_n10.mean()), 4) for k, x in g.groupby("tercile", observed=True)},
                  "blind_slope_n10_by_conf": {str(k): round(float(x.blind_n10.mean()), 4) for k, x in g.groupby("tercile", observed=True)},
                  "spearman_conf_prior_error": boot(g, sp("conf", "prior_err")),
                  "prior_error_by_conf": {str(k): round(float(x.prior_err.mean()), 4) for k, x in g.groupby("tercile", observed=True)}}
    RNG = main_rng
    return out


def conflict_analysis() -> dict:
    """Requested by the third review. 'Conflict' = |mechanism-only forecast (no data, M7) - early raw ORR| per pair and model.
    Does the instruction help more when the early data conflict with the model's impression, and in conflict cases is the later
    truth closer to the early data or to the impression? Top vs bottom conflict tercile within model; drug bootstrap (separate RNG)."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(264)
    from s19_review_checks import load_pairs
    _, P, F, _ = load_pairs()
    raw = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id").raw_orr
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m12r_tasks.jsonl")}
    ins = pd.DataFrame([{"unit_id": tasks[r["id"]]["unit_id"], "later_nct": tasks[r["id"]]["later_nct"], "model": tasks[r["id"]]["model"],
                         "instr": float(r["parsed"]["predicted_orr_pct"]) / 100} for r in map(json.loads, open(ROOT / "runs/m12r/results.jsonl"))])
    W = F[F.cond.isin(["mech_nodata_nopop", "mech_data_nopop"])].pivot_table(index=["unit_id", "later_nct", "model"], columns="cond", values="pred").reset_index()
    W = W.merge(ins, on=["unit_id", "later_nct", "model"]).merge(P, on=["unit_id", "later_nct"])
    W["early"] = W.unit_id.map(raw)
    W["conflict"] = (W.mech_nodata_nopop - W.early).abs()
    e = lambda d, c: (d[c] - d.later).abs()
    out = {}
    for m in MODELS:
        g = W[W.model == m].copy()
        g["tercile"] = pd.qcut(g.conflict.rank(method="first"), 3, labels=["low", "mid", "high"])
        res = {"conflict_cut_points_pp": [round(float(x) * 100, 1) for x in g.conflict.quantile([1 / 3, 2 / 3])]}
        for t in ("low", "high"):
            x = g[g.tercile == t]
            res[t] = {"n": int(len(x)), "instr_vs_plain": boot(x, lambda d: float((e(d, "mech_data_nopop") - e(d, "instr")).mean())),
                      "early_closer_than_impression": boot(x, lambda d: float(((d.mech_nodata_nopop - d.later).abs() - (d.early - d.later).abs()).mean()))}
        hi, lo = g[g.tercile == "high"], g[g.tercile == "low"]
        res["high_minus_low_instr_effect"] = boot(pd.concat([hi.assign(h=1), lo.assign(h=0)]),
                                                  lambda d: float((e(d[d.h == 1], "mech_data_nopop") - e(d[d.h == 1], "instr")).mean() - (e(d[d.h == 0], "mech_data_nopop") - e(d[d.h == 0], "instr")).mean()))
        out[m] = res
    RNG = main_rng
    return out


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
