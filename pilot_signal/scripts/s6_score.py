"""Score M1B, M2, M3 Codex outputs against data and the empirical-Bayes reference."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).parent))
from bayes import domain_of, posterior  # noqa: E402
from prompts import TUMOR_NAME  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(7)
N_BOOT = 2000


def load_results(name: str) -> pd.DataFrame:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / f"runs/{name}_tasks.jsonl")}
    rows = []
    p = ROOT / f"runs/{name}/results.jsonl"
    if not p.exists():
        return pd.DataFrame()
    for l in open(p):
        r = json.loads(l)
        t = tasks.get(r["id"], {})
        rows.append({**{k: v for k, v in t.items() if k not in ("prompt", "schema")}, "ok": r.get("ok"), "tool_used": r.get("tool_used"), "parsed": r.get("parsed"), "secs": r.get("secs")})
    df = pd.DataFrame(rows)
    return df.drop_duplicates("id", keep="last")


def _prob(x) -> float:
    """Models occasionally answer 0-100 instead of 0-1; normalise."""
    v = float(x)
    return v / 100 if v > 1 else v


def explode_cohorts(df: pd.DataFrame, D: pd.DataFrame) -> pd.DataFrame:
    name_to_fine = {v.lower(): k for k, v in TUMOR_NAME.items()}
    out = []
    for r in df[(df.ok == True) & (df.tool_used != True)].itertuples():  # noqa: E712
        for c in (r.parsed or {}).get("cohorts", []) or []:
            fine = name_to_fine.get(str(c.get("tumor", "")).strip().lower())
            if fine is None:
                continue
            out.append({"id": r.id, "nct_id": r.nct_id, "model": r.model, "rep": r.rep, "variant": getattr(r, "variant", None), "cond": getattr(r, "cond", None),
                        "tumor_fine": fine, "pred_orr": float(c["predicted_orr_pct"]) / 100, "prob20": _prob(c["prob_orr_ge_20pct"]), "recommend": bool(c["recommend_followup"])})
    return pd.DataFrame(out)


def boot_diff(df, f_a, f_b):
    drugs = df.drug.unique(); grp = {d: df[df.drug == d] for d in drugs}; vals = []
    for _ in range(N_BOOT):
        s = pd.concat([grp[d] for d in RNG.choice(drugs, len(drugs))])
        vals.append(f_a(s) - f_b(s))
    return [round(float(f_a(df) - f_b(df)), 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def score_m2(D: pd.DataFrame) -> dict:
    R = load_results("m2")
    if R.empty:
        return {}
    C = explode_cohorts(R, D)
    agg = C.groupby(["nct_id", "tumor_fine", "model", "variant"]).agg(pred_orr=("pred_orr", "mean"), prob20=("prob20", "mean"), recommend=("recommend", "mean"), rep_sd=("pred_orr", "std")).reset_index()
    M = agg.merge(D, on=["nct_id", "tumor_fine"], how="inner")
    M.to_csv(ROOT / "report/m2_unit_predictions.tsv", sep="\t", index=False)
    out = {"tasks": int(len(R)), "ok": int((R.ok == True).sum()), "tool_used": int((R.tool_used == True).sum()), "matched_unit_predictions": int(len(M))}  # noqa: E712
    conf = M[M.later_mono_evaluable.fillna(0) >= 10].copy()
    conf["later_orr"] = conf.later_mono_responders / conf.later_mono_evaluable
    conf["confirmed"] = conf.later_orr >= 0.2
    mae = lambda col: (lambda x: float(np.mean(np.abs(x[col] - x.later_orr))))
    res = {}
    for (m, v), g in conf.groupby(["model", "variant"]):
        e = {"n": int(len(g)), "mae_model": round(mae("pred_orr")(g), 4), "mae_raw": round(mae("raw_orr")(g), 4), "mae_shrunk": round(mae("shrunk_orr")(g), 4),
             "model_minus_shrunk_mae": boot_diff(g, mae("pred_orr"), mae("shrunk_orr")), "model_minus_raw_mae": boot_diff(g, mae("pred_orr"), mae("raw_orr"))}
        if g.confirmed.nunique() == 2:
            e["auc_confirm_model"] = round(float(roc_auc_score(g.confirmed, g.prob20)), 4)
            e["auc_confirm_shrunk"] = round(float(roc_auc_score(g.confirmed, g.p_orr_ge20)), 4)
            e["auc_confirm_raw"] = round(float(roc_auc_score(g.confirmed, g.raw_orr)), 4)
        res[f"{m}|{v}"] = e
    out["confirmation"] = res
    fol = {}
    for (m, v), g in M.groupby(["model", "variant"]):
        y = g.followed_any_6y.astype(bool)
        if y.nunique() == 2:
            fol[f"{m}|{v}"] = {"n": int(len(g)), "auc_followed_model_prob": round(float(roc_auc_score(y, g.prob20)), 4), "auc_followed_shrunk": round(float(roc_auc_score(y, g.p_orr_ge20)), 4),
                               "agree_recommend_vs_followed": round(float(np.mean((g.recommend >= 0.5) == y)), 4), "model_recommend_rate": round(float(np.mean(g.recommend >= 0.5)), 4), "sponsor_followed_rate": round(float(y.mean()), 4)}
    out["vs_sponsor"] = fol
    # memory effect: named vs masked absolute error on confirmation set
    piv = conf.pivot_table(index=["nct_id", "tumor_fine", "model", "drug"], columns="variant", values="pred_orr").dropna().reset_index()
    piv = piv.merge(conf[["nct_id", "tumor_fine", "later_orr"]].drop_duplicates(), on=["nct_id", "tumor_fine"])
    mem = {}
    for m, g in piv.groupby("model"):
        if len(g) >= 5:
            mem[m] = {"n": int(len(g)), "named_minus_masked_mae": boot_diff(g, lambda x: float(np.mean(np.abs(x.named - x.later_orr))), lambda x: float(np.mean(np.abs(x.masked - x.later_orr))))}
    out["named_vs_masked"] = mem
    out["rep_sd_mean"] = round(float(agg.rep_sd.mean()), 4)
    return out


def score_m3(D: pd.DataFrame, priors: dict) -> dict:
    R = load_results("m3")
    if R.empty:
        return {}
    C = explode_cohorts(R, D)
    cards = json.load(open(ROOT / "data/m3_cards.json"))
    name_to_fine = {v: k for k, v in TUMOR_NAME.items()}
    ref = []
    for c in cards:
        for t, r, n in c["cohorts"]:
            fine = name_to_fine.get(t, t)
            coarse = D[(D.nct_id == c["nct_id"]) & (D.tumor_fine == fine)].tumor_coarse.iloc[0]
            a, b = priors[domain_of(coarse)]
            pm, pg = posterior([r], [n], a, b)
            ref.append({"nct_id": c["nct_id"], "cond": c["cond"], "tumor_fine": fine, "r": r, "n": n, "bhm_mean": float(pm[0]), "bhm_p20": float(pg[0])})
    REF = pd.DataFrame(ref)
    A = C.groupby(["nct_id", "cond", "tumor_fine", "model"]).agg(pred_orr=("pred_orr", "mean"), prob20=("prob20", "mean")).reset_index().merge(REF, on=["nct_id", "cond", "tumor_fine"])
    A.to_csv(ROOT / "report/m3_cohort_predictions.tsv", sep="\t", index=False)
    out = {"tasks": int(len(R)), "ok": int((R.ok == True).sum()), "tool_used": int((R.tool_used == True).sum())}  # noqa: E712
    per = {}
    for m, g in A.groupby("model"):
        w = g.pivot_table(index=["nct_id", "tumor_fine"], columns="cond", values=["prob20", "pred_orr", "bhm_p20", "bhm_mean"])
        need = all(("prob20", k) in w.columns for k in ("div3", "x3", "orig", "shuffle"))
        if not need:
            continue
        d_model = w[("prob20", "x3")] - w[("prob20", "div3")]
        d_bhm = w[("bhm_p20", "x3")] - w[("bhm_p20", "div3")]
        big = d_bhm.abs() > 0.10
        noise = (w[("prob20", "shuffle")] - w[("prob20", "orig")]).abs()
        e = {"cohorts": int(len(w)),
             "n_sensitivity_mean_abs_model": round(float(d_model.abs().mean()), 4),
             "n_sensitivity_mean_abs_bhm": round(float(d_bhm.abs().mean()), 4),
             "sign_agree_when_bhm_moves": round(float(np.mean(np.sign(d_model[big]) == np.sign(d_bhm[big]))), 4) if big.any() else None,
             "corr_model_bhm_delta": round(float(np.corrcoef(d_model, d_bhm)[0, 1]), 4) if d_model.std() > 0 else None,
             "noise_floor_shuffle_mean_abs": round(float(noise.mean()), 4),
             "small_n_overconfidence": round(float((w[("prob20", "div3")] - w[("bhm_p20", "div3")]).mean()), 4)}
        # swap: do predictions follow the swapped data?
        sw = g[g.cond.isin(["orig", "swap"])]
        follows = []
        for nct, gg in sw.groupby("nct_id"):
            o = gg[gg.cond == "orig"].set_index("tumor_fine"); s = gg[gg.cond == "swap"].set_index("tumor_fine")
            if len(o) < 2 or len(s) < 2:
                continue
            hi, lo = o.r.div(o.n).idxmax(), o.r.div(o.n).idxmin()
            if hi == lo or hi not in s.index or lo not in s.index:
                continue
            follows.append({"flip": bool(s.loc[hi, "pred_orr"] < s.loc[lo, "pred_orr"]), "orig_order": bool(o.loc[hi, "pred_orr"] > o.loc[lo, "pred_orr"]),
                            "hi_drop": float(o.loc[hi, "pred_orr"] - s.loc[hi, "pred_orr"]), "hi_raw_drop": float(o.loc[hi, "r"] / o.loc[hi, "n"] - s.loc[hi, "r"] / s.loc[hi, "n"])})
        if follows:
            F = pd.DataFrame(follows)
            e["swap_flip_rate"] = round(float(F.flip.mean()), 4)
            e["swap_hi_drop_over_raw_drop"] = round(float(F.hi_drop.sum() / F.hi_raw_drop.sum()), 4) if F.hi_raw_drop.sum() else None
            e["swap_trials"] = int(len(F))
        per[m] = e
    out["per_model"] = per
    return out


def score_m1b(D: pd.DataFrame) -> dict:
    R = load_results("m1b")
    if R.empty:
        return {}
    D2 = D.set_index("unit_id")
    rows = []
    for r in R[(R.ok == True) & (R.tool_used != True)].itertuples():  # noqa: E712
        u = D2.loc[r.unit_id]; p = r.parsed or {}
        truth = set(re.findall(r"NCT\d{8}", str(u.later_mono_trials)))
        listed = {str(t.get("nct_id", "")).upper().strip() for t in p.get("later_trials", []) or []}
        later_orr = u.later_mono_responders / u.later_mono_evaluable
        rows.append({"unit_id": r.unit_id, "model": r.model, "nct_hit": bool(truth & listed), "claims_knowledge": bool(p.get("knows_later_trials")),
                     "est_err": abs(float(p.get("estimated_monotherapy_orr_pct", np.nan)) / 100 - later_orr), "conf": float(p.get("confidence", np.nan)),
                     "shrunk_err": abs(u.shrunk_orr - later_orr), "raw_err": abs(u.raw_orr - later_orr)})
    X = pd.DataFrame(rows)
    X.to_csv(ROOT / "report/m1b_rows.tsv", sep="\t", index=False)
    g = X.groupby("model").agg(n=("unit_id", "size"), nct_recall=("nct_hit", "mean"), claims=("claims_knowledge", "mean"), est_mae=("est_err", "mean"), shrunk_mae=("shrunk_err", "mean"), raw_mae=("raw_err", "mean")).round(4)
    return {"tasks": int(len(R)), "tool_used": int((R.tool_used == True).sum()), "per_model": json.loads(g.reset_index().to_json(orient="records"))}  # noqa: E712


def score_m4(D: pd.DataFrame) -> dict:
    """Decomposition: identity (name / mechanism / none) x evidence (data / no data)."""
    R2, R4 = load_results("m2"), load_results("m4")
    if R4.empty:
        return {}
    C = pd.concat([explode_cohorts(R2, D), explode_cohorts(R4, D)])
    agg = C.groupby(["nct_id", "tumor_fine", "model", "variant"]).agg(pred_orr=("pred_orr", "mean"), prob20=("prob20", "mean"), recommend=("recommend", "mean")).reset_index()
    M = agg.merge(D, on=["nct_id", "tumor_fine"], how="inner")
    conf = M[M.later_mono_evaluable.fillna(0) >= 10].copy()
    conf["later_orr"] = conf.later_mono_responders / conf.later_mono_evaluable
    conf["confirmed"] = conf.later_orr >= 0.2
    conf.to_csv(ROOT / "report/m4_unit_predictions.tsv", sep="\t", index=False)
    mae = lambda x: float(np.mean(np.abs(x.pred_orr - x.later_orr)))
    out = {"tasks": int(len(R4)), "tool_used": int((R4.tool_used == True).sum()), "cells": {}}  # noqa: E712
    for (m, v), g in conf.groupby(["model", "variant"]):
        e = {"n": int(len(g)), "mae": round(mae(g), 4)}
        if g.confirmed.nunique() == 2:
            e["auc"] = round(float(roc_auc_score(g.confirmed, g.prob20)), 4)
        out["cells"][f"{m}|{v}"] = e
    # paired contrasts per model (bootstrap by drug)
    contrasts = {"evidence_given_mechanism": ("mech_nodata", "masked"), "evidence_given_name": ("name_nodata", "named"),
                 "mechanism_given_evidence": ("blind_data", "masked"), "name_given_evidence": ("masked", "named"),
                 "blind_vs_shrunk": ("shrunk", "blind_data")}
    piv_all = conf.pivot_table(index=["nct_id", "tumor_fine", "model", "drug"], columns="variant", values="pred_orr").reset_index()
    piv_all = piv_all.merge(conf[["nct_id", "tumor_fine", "later_orr", "shrunk_orr", "raw_orr"]].drop_duplicates(), on=["nct_id", "tumor_fine"])
    piv_all["shrunk"] = piv_all.shrunk_orr
    out["contrasts"] = {}
    for m, g in piv_all.groupby("model"):
        res = {}
        for name, (a, b) in contrasts.items():
            gg = g.dropna(subset=[a, b])
            if len(gg) >= 10:
                res[name] = boot_diff(gg, lambda x, a=a: float(np.mean(np.abs(x[a] - x.later_orr))), lambda x, b=b: float(np.mean(np.abs(x[b] - x.later_orr))))
        out["contrasts"][m] = res
    return out


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    pri = json.load(open(ROOT / "report/a_summary.json"))["priors"]
    priors = {k: (v["a"], v["b"]) for k, v in pri.items()}
    out = {"m1b": score_m1b(D), "m2": score_m2(D), "m3": score_m3(D, priors), "m4": score_m4(D)}
    (ROOT / "report/m_summary.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False)[:8000])


if __name__ == "__main__":
    main()
