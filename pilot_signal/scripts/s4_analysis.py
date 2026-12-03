"""Step 2: funnel, winner's curse (A1), sponsor follow-up behaviour (A2). Writes report/a_*.tsv + a_summary.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).parent))
from bayes import domain_of, posterior, priors_by_domain  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MIN_LATER_N = 10
THRESH = 0.20
N_BOOT = 2000
RNG = np.random.default_rng(20261202)
SNAPSHOT = pd.Timestamp("2026-12-02")
FOLLOW_CUTOFF = SNAPSHOT - pd.DateOffset(years=6)  # early trials after this have an incomplete 6-year window


def add_shrinkage(D: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    D = D.assign(domain=D.tumor_coarse.map(domain_of))
    pri = priors_by_domain(D)
    post_mean, p_ge = np.zeros(len(D)), np.zeros(len(D))
    for dom, (a, b) in pri.items():
        m = (D.domain == dom).values
        pm, pg = posterior(D.responders.values[m], D.evaluable.values[m], a, b, THRESH)
        post_mean[m], p_ge[m] = pm, pg
    D = D.assign(raw_orr=D.responders / D.evaluable, shrunk_orr=post_mean, p_orr_ge20=p_ge)
    return D, {k: {"a": round(v[0], 3), "b": round(v[1], 3), "prior_mean": round(v[0] / (v[0] + v[1]), 3)} for k, v in pri.items()}


def boot_by_drug(df: pd.DataFrame, stat) -> tuple[float, float, float]:
    drugs = df.drug.unique()
    groups = {d: df[df.drug == d] for d in drugs}
    vals = []
    for _ in range(N_BOOT):
        pick = RNG.choice(drugs, len(drugs), replace=True)
        vals.append(stat(pd.concat([groups[d] for d in pick])))
    return float(stat(df)), float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def a1_winners_curse(D: pd.DataFrame) -> dict:
    C = D[D.later_mono_evaluable.fillna(0) >= MIN_LATER_N].copy()
    C["later_orr"] = C.later_mono_responders / C.later_mono_evaluable
    C.to_csv(ROOT / "report/a1_units.tsv", sep="\t", index=False)
    if len(C) < 10:
        return {"n_units": len(C), "note": "too few units"}
    mae = lambda col: (lambda x: float(np.mean(np.abs(x[col] - x.later_orr))))
    slope = lambda x: float(np.polyfit(x.raw_orr, x.later_orr, 1)[0]) if x.raw_orr.std() > 0 else np.nan
    gap = lambda x: float(np.mean(x.raw_orr - x.later_orr))
    out = {
        "n_units": int(len(C)), "n_drugs": int(C.drug.nunique()),
        "mae_raw": boot_by_drug(C, mae("raw_orr")),
        "mae_shrunk": boot_by_drug(C, mae("shrunk_orr")),
        "mean_raw_minus_later": boot_by_drug(C, gap),
        "slope_later_on_raw": boot_by_drug(C, slope),
        "share_shrunk_closer": float(np.mean(np.abs(C.shrunk_orr - C.later_orr) < np.abs(C.raw_orr - C.later_orr))),
    }
    for lab, sub in (("small_n_lt15", C[C.evaluable < 15]), ("n_ge15", C[C.evaluable >= 15])):
        if len(sub) >= 5:
            out[lab] = {"n": int(len(sub)), "mean_raw_minus_later": gap(sub), "mae_raw": mae("raw_orr")(sub), "mae_shrunk": mae("shrunk_orr")(sub)}
    C["confirmed_ge20"] = C.later_orr >= THRESH
    if C.confirmed_ge20.nunique() == 2:
        out["auc_confirm"] = {c: float(roc_auc_score(C.confirmed_ge20, C[c])) for c in ("raw_orr", "shrunk_orr", "p_orr_ge20", "evaluable")}
        out["confirm_rate"] = float(C.confirmed_ge20.mean())
    return out


def a2_followup(D: pd.DataFrame) -> dict:
    D = D[pd.to_datetime(D.first_post, errors="coerce") <= FOLLOW_CUTOFF]
    out = {"n_units_complete_window": int(len(D)), "window_cutoff": str(FOLLOW_CUTOFF.date())}
    for target in ("followed_any_6y", "followed_mono_6y", "followed_ph2plus_6y"):
        y = D[target].astype(bool)
        if y.nunique() < 2:
            continue
        out[target] = {
            "rate": float(y.mean()),
            "auc_raw": float(roc_auc_score(y, D.raw_orr)),
            "auc_shrunk": float(roc_auc_score(y, D.shrunk_orr)),
            "auc_p_ge20": float(roc_auc_score(y, D.p_orr_ge20)),
            "auc_n": float(roc_auc_score(y, D.evaluable)),
        }
    # do sponsors chase small-n high raw signals? compare follow-up rates in raw>=30% by n
    hi = D[D.raw_orr >= 0.30]
    tab = hi.assign(n_bin=pd.cut(hi.evaluable, [0, 9, 19, 10_000], labels=["5-9", "10-19", "20+"])).groupby("n_bin", observed=True).agg(
        units=("unit_id", "size"), followed_any=("followed_any_6y", "mean"), followed_mono=("followed_mono_6y", "mean"), mean_raw=("raw_orr", "mean"), mean_shrunk=("shrunk_orr", "mean"))
    tab.to_csv(ROOT / "report/a2_highsignal_by_n.tsv", sep="\t")
    out["high_raw_ge30_by_n"] = json.loads(tab.round(3).reset_index().to_json(orient="records"))
    # "discordant": raw >= 30% but posterior P(>=20%) < 0.5 (small-n mirages) vs robust signals
    D2 = D.assign(mirage=(D.raw_orr >= 0.30) & (D.p_orr_ge20 < 0.5), robust=(D.p_orr_ge20 >= 0.8))
    out["mirage_vs_robust_followup"] = {
        "mirage_units": int(D2.mirage.sum()), "mirage_followed_any": float(D2[D2.mirage].followed_any_6y.mean()) if D2.mirage.any() else None,
        "robust_units": int(D2.robust.sum()), "robust_followed_any": float(D2[D2.robust].followed_any_6y.mean()) if D2.robust.any() else None,
        "low_units": int((D2.p_orr_ge20 < 0.2).sum()), "low_followed_any": float(D2[D2.p_orr_ge20 < 0.2].followed_any_6y.mean()),
    }
    # within-trial contrast: multi-tumor trials, is the followed cohort the higher-signal one?
    W = D[D.groupby("nct_id").unit_id.transform("size") >= 2]
    W = W[W.groupby("nct_id").followed_any_6y.transform(lambda s: s.any() and (~s).any())]
    if len(W):
        def top_followed(g, col):
            return bool(g.loc[g[col].idxmax(), "followed_any_6y"])
        out["within_trial"] = {
            "trials": int(W.nct_id.nunique()),
            "top_raw_is_followed": float(W.groupby("nct_id").apply(lambda g: top_followed(g, "raw_orr"), include_groups=False).mean()),
            "top_shrunk_is_followed": float(W.groupby("nct_id").apply(lambda g: top_followed(g, "shrunk_orr"), include_groups=False).mean()),
            "chance_followed_share": float(W.followed_any_6y.mean()),
        }
    return out


def funnel(D: pd.DataFrame, T: pd.DataFrame) -> list[dict]:
    later_ok = D.later_mono_evaluable.fillna(0) >= MIN_LATER_N
    rows = [
        ("early trials with a response outcome (CT.gov results)", len(T)),
        ("  single-agent early trials", int((T.n_drugs == 1).sum())),
        ("early units (drug x tumor, n>=5, single agent)", len(D)),
        ("  distinct early trials", D.nct_id.nunique()),
        ("  distinct drugs", D.drug.nunique()),
        ("  early trials with >=2 tumor units", int((D.groupby("nct_id").size() >= 2).sum())),
        ("units with any later same-drug same-tumor trial (any time)", int((D.n_later_same_tumor > 0).sum())),
        ("units with a complete 6y window (early first post <= 2020-12-02)", int((pd.to_datetime(D.first_post, errors="coerce") <= FOLLOW_CUTOFF).sum())),
        ("units followed within 6y (any regimen)", int(D.followed_any_6y.sum())),
        ("units followed within 6y (monotherapy trial)", int(D.followed_mono_6y.sum())),
        ("units with later monotherapy ORR, N>=10 (confirmation set)", int(later_ok.sum())),
        ("  distinct drugs in confirmation set", int(D[later_ok].drug.nunique())),
        ("multi-tumor early trials with followed AND unfollowed units", int(D.groupby("nct_id").followed_any_6y.agg(lambda s: s.any() and (~s).any()).sum())),
    ]
    return [{"step": s, "count": int(c)} for s, c in rows]


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_linked.tsv", sep="\t")
    T = pd.read_csv(ROOT / "data/early_trials_meta.tsv", sep="\t")
    D, pri = add_shrinkage(D)
    D.to_csv(ROOT / "data/units_analysis.tsv", sep="\t", index=False)
    F = funnel(D, T)
    pd.DataFrame(F).to_csv(ROOT / "report/a0_funnel.tsv", sep="\t", index=False)
    summary = {"priors": pri, "funnel": F, "a1": a1_winners_curse(D), "a2": a2_followup(D)}
    (ROOT / "report/a_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
