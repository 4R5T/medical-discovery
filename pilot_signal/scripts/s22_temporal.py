"""Temporal holdout: does the identity advantage survive for later trials whose results appeared after the models' cutoffs?

build : M11 outcome-knowledge probe (does the model know the reported monotherapy ORR of each later trial?)
score : outcome knowledge by results-posting period (validates cutoffs); pre/post (CT.gov results first posted
        before / from 2024-07-01) contrasts on M7/M8 forecasts with drug bootstrap, the pre-post interaction, and a
        within-drug sensitivity restricted to drugs present in both periods. Writes report/s22_temporal.json.
Usage: python scripts/s22_temporal.py build | score
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from s15_population_forecast import MODELS, pairs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CUT = pd.Timestamp("2024-07-01")  # self-reported cutoffs: Luna 2024-06, Terra 2024-08, Sol ~2025-12 (validated by M11)
RNG = np.random.default_rng(22)
PERIODS = [pd.Timestamp(x) for x in ("2000-01-01", "2021-01-01", "2023-01-01", "2024-07-01", "2025-01-01", "2026-01-01", "2027-01-01")]
PLABELS = ["<2021", "2021-22", "2023-24H1", "24H2", "2025", "2026"]


def _later():
    return {r["protocolSection"]["identificationModule"]["nctId"]: r for r in load_records(ROOT, "later_records")}


def build():
    recs = _later()
    P = pairs(pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t"))
    rows = []
    for n in sorted(P.later_nct.unique()):
        title = recs[n]["protocolSection"]["identificationModule"].get("briefTitle", "")
        pr = (f"Clinical trial {n}: \"{title}\".\n"
              "From your own knowledge only: has an objective response rate for the monotherapy arm of THIS trial been reported anywhere "
              "(publication, congress abstract, press release, results database)? If yes, give the value and the source; if you do not know, say so. "
              'Return JSON {"knows_results": bool, "reported_orr_pct": str, "source": str, "confidence": number}.')
        for m in MODELS:
            rows.append({"id": f"m11_{n}_{m}", "model": m, "effort": "medium", "prompt": pr, "schema": "scripts/schemas/schema_leak.json", "later_nct": n})
    (ROOT / "runs/m11_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print("M11 tasks", len(rows))


def _results(name):
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    for l in open(ROOT / f"runs/{name}/results.jsonl"):
        r = json.loads(l)
        if r.get("ok") and not r.get("tool_used") and r["id"] in tasks:
            yield tasks[r["id"]], r.get("parsed") or {}


def boot(d, stat, n=1000):
    drugs = d.drug.unique()
    g = {x: d[d.drug == x] for x in drugs}
    vals = [stat(pd.concat([g[x] for x in RNG.choice(drugs, len(drugs))])) for _ in range(n)]
    return [round(float(stat(d)), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]


def score():
    sys.path.insert(0, str(Path(__file__).parent))
    from s19_review_checks import load_pairs
    recs = _later()
    D, P, F, _ = load_pairs()
    rp = {n: pd.to_datetime(((recs[n]["protocolSection"].get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date"), errors="coerce") for n in P.later_nct.unique()}
    P["res_post"] = P.later_nct.map(rp)
    P["post"] = P.res_post >= CUT
    truth = P.sort_values("ln").drop_duplicates("later_nct", keep="last").set_index("later_nct").eval("lr / ln")
    K = []
    for t, p in _results("m11"):
        mm = re.search(r"\d+(\.\d+)?", str(p.get("reported_orr_pct", "")))
        claim = bool(p.get("knows_results")) and mm is not None
        val = float(mm.group(0)) / 100 if claim else np.nan
        K.append({"later_nct": t["later_nct"], "model": t["model"], "claim": claim, "correct": claim and abs(val - truth[t["later_nct"]]) <= 0.05, "res_post": rp[t["later_nct"]]})
    K = pd.DataFrame(K)
    assert K.res_post.notna().all() and P.res_post.notna().all(), "missing results-posting dates must be handled explicitly"
    K["period"] = pd.cut(K.res_post, PERIODS, labels=PLABELS, right=False)  # [a, b): same boundary rule as `post`
    K.to_csv(ROOT / "report/m11_outcome_knowledge.tsv", sep="\t", index=False)
    knowledge = {m: {str(per): {"n": int(len(g)), "claims": round(float(g.claim.mean()), 3), "correct_within_5pp": round(float(g.correct.mean()), 3)}
                     for per, g in K[K.model == m].groupby("period", observed=True)} for m in MODELS}
    out = {"cutoff_used": str(CUT.date()), "pairs_pre": int((~P.post).sum()), "pairs_post": int(P.post.sum()),
           "drugs_post": int(P[P.post].drug.nunique()), "outcome_knowledge": knowledge, "models": {}}
    shared = [d for d, s in P.groupby("drug").post if s.any() and (~s).any()]
    out["shared_drugs"] = shared
    for m in MODELS:
        w = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
        e = lambda c: (w[c] - w.later).abs()
        w = w.assign(ia=(w.shr - w.later).abs() - e("mech_nodata_nopop"), g_abs=e("blind_nodata_abspop") - e("blind_data_abspop"),
                     g_mech=e("mech_nodata_nopop") - e("mech_data_nopop"), absdata_vs_bayes=(w.shr - w.later).abs() - e("blind_data_abspop"),
                     blinddata_vs_bayes=(w.shr - w.later).abs() - e("blind_data_nopop"))
        res = {}
        for col in ("ia", "g_abs", "g_mech", "absdata_vs_bayes", "blinddata_vs_bayes"):
            res[col] = {"pre": boot(w[~w.post], lambda d, c=col: d[c].mean()), "post": boot(w[w.post], lambda d, c=col: d[c].mean()),
                        "post_minus_pre": boot(w, lambda d, c=col: d[d.post][c].mean() - d[~d.post][c].mean())}
        ws = w[w.drug.isin(shared)]

        def within(d, c):
            g = d.groupby(["drug", "post"])[c].mean().unstack()
            return float((g[True] - g[False]).mean())
        for col in ("ia", "g_abs"):
            drugs = ws.drug.unique()
            vals = [within(pd.concat([ws[ws.drug == x].assign(drug=f"{x}_{i}") for i, x in enumerate(RNG.choice(drugs, len(drugs)))]), col) for _ in range(1000)]
            res[col]["within_drug_post_minus_pre"] = [round(within(ws, col), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]
        out["models"][m] = res
    out["cut_sensitivity"] = cut_sensitivity(F, P, shared)
    (ROOT / "report/s22_temporal.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({m: {k: v["post_minus_pre"] for k, v in r.items()} for m, r in out["models"].items()}, indent=1))


CUTS = {"2024-01-01": {m: "2024-01-01" for m in MODELS}, "2024-07-01": {m: "2024-07-01" for m in MODELS}, "2025-01-01": {m: "2025-01-01" for m in MODELS},
        "model_specific": {"gpt-6-luna": "2024-07-01", "gpt-6.1-terra": "2024-09-01", "gpt-6.2-sol": "2026-01-01"}}


def cut_sensitivity(F, P, shared):
    """Identity advantage (mechanism-only vs Bayes) before/after alternative cut dates; separate RNG so main results are unchanged."""
    global RNG
    main_rng, RNG = RNG, np.random.default_rng(221)
    res = {}
    for name, cuts in CUTS.items():
        res[name] = {}
        for m in MODELS:
            w = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
            w = w.assign(ia=(w.shr - w.later).abs() - (w.mech_nodata_nopop - w.later).abs(), post=w.res_post >= pd.Timestamp(cuts[m]))
            res[name][m] = {"cut": cuts[m], "n_post": int(w.post.sum()), "drugs_post": int(w[w.post].drug.nunique()),
                            "pre": boot(w[~w.post], lambda d: d.ia.mean()), "post": boot(w[w.post], lambda d: d.ia.mean()),
                            "post_minus_pre": boot(w, lambda d: d[d.post].ia.mean() - d[~d.post].ia.mean())}
    # cross-model contrast inside the window where only Sol still knows results (M11): results posted 2024-07 .. 2025-12
    w = F[F.cond == "mech_nodata_nopop"].merge(P, on=["unit_id", "later_nct"])
    w = w.assign(ia=(w.shr - w.later).abs() - (w.pred - w.later).abs(),
                 per=np.select([w.res_post < pd.Timestamp("2024-07-01"), w.res_post < pd.Timestamp("2026-01-01")], ["pre", "window"], "late"))
    t = w.pivot_table(index=["unit_id", "later_nct", "drug", "per"], columns="model", values="ia").reset_index()
    t["sol_minus_others"] = t["gpt-6.2-sol"] - (t["gpt-6-luna"] + t["gpt-6.1-terra"]) / 2
    res["sol_only_window"] = {"n_window": int((t.per == "window").sum()), "sol_minus_others_pre": round(float(t[t.per == "pre"].sol_minus_others.mean()), 4),
                              "sol_minus_others_window": round(float(t[t.per == "window"].sol_minus_others.mean()), 4),
                              "window_minus_pre": boot(t, lambda d: d[d.per == "window"].sol_minus_others.mean() - d[d.per == "pre"].sol_minus_others.mean())}
    # matched identity contrast (same model, pair, no data, no population; only the mechanism cue changes)
    res["matched_identity_blind_minus_mech"] = {}
    res["composition"] = {}
    for m in MODELS:
        w = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
        w = w.assign(idm=(w.blind_nodata_nopop - w.later).abs() - (w.mech_nodata_nopop - w.later).abs(), post=w.res_post >= CUT)
        ws = w[w.drug.isin(shared)]

        def within(d):
            g = d.groupby(["drug", "post"]).idm.mean().unstack()
            return float((g[True] - g[False]).mean())
        drugs = ws.drug.unique()
        vals = [within(pd.concat([ws[ws.drug == x].assign(drug=f"{x}_{i}") for i, x in enumerate(RNG.choice(drugs, len(drugs)))])) for _ in range(1000)]
        res["matched_identity_blind_minus_mech"][m] = {"pre": boot(w[~w.post], lambda d: d.idm.mean()), "post": boot(w[w.post], lambda d: d.idm.mean()),
                                                       "post_minus_pre": boot(w, lambda d: d[d.post].idm.mean() - d[~d.post].idm.mean()),
                                                       "within_drug_post_minus_pre": [round(within(ws), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]}
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    Q = P.assign(post=P.res_post >= CUT, heme=P.unit_id.map(D.domain) == "heme", e_bayes=(P.shr - P.later).abs())
    for k, g in Q.groupby("post"):
        res["composition"]["post" if k else "pre"] = {"pairs": int(len(g)), "drugs": int(g.drug.nunique()), "mean_later_orr": round(float(g.later.mean()), 4),
                                                      "mean_bayes_pred": round(float(g.shr.mean()), 4), "bayes_mae": round(float(g.e_bayes.mean()), 4),
                                                      "heme_share": round(float(g.heme.mean()), 3), "pembrolizumab_share": round(float((g.drug == "pembrolizumab").mean()), 3)}
    RNG = main_rng
    return res


if __name__ == "__main__":
    {"build": build, "score": score}[sys.argv[1]]()
