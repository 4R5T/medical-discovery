"""Score the pre-registered prospective forecasts (see PREREGISTRATION.md).

Fetches the registry's later trials from the CT.gov current API, extracts monotherapy ORR with the frozen v4 parser,
and computes the pre-registered contrasts H1-H4 (drug-weighted MAE, drug bootstrap) when enough pairs are scorable,
plus the secondary contrasts H5-H6 of amendment 1 (matched identity cue; LLM vs registered feature baseline).
Amendment 2 removes one mislabelled combination trial from the primary set.
Interim runs only report counts. `--dry-run-retrospective` scores the same pipeline on retrospective M7/M8 pairs
(known outcomes) to check the code path.
Usage: python scripts/s21_score_prospective.py [--final] [--dry-run-retrospective]
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import fetch_by_ids  # noqa: E402
from units import build_units, norm_name, same_tumor, specific_aliases  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
MIN_N, MIN_PAIRS = 10, 25
RNG = np.random.default_rng(2026)
HYP = {"H1": ("bayes", "mech_nodata_nopop"), "H2": ("mech_nodata_nopop", "m5_masked"),
       "H3": ("bayes", "blind_data_abspop"), "H4": ("blind_nodata_abspop", "blind_data_abspop")}
# amendment 1 (2026-12-03, after the retrospective second review, before any prospective outcome): secondary contrasts
HYP2 = {"H5": ("blind_nodata_nopop", "mech_nodata_nopop"), "H6": ("feature", "blind_data_abspop")}
# amendment 2 (2026-12-04, before any primary pair was scorable): drop a combination trial mislabelled as single-agent whose
# response results were already published (PubMed check, s29_pubmed.py); the original 46-pair set is a sensitivity analysis
AMENDMENT2_EXCLUDE = {"NCT04822337": "belantamab + KRd combination, not single-agent; results published 2026-02-20 (PMID 41719502)"}


def later_orr(rec: dict, aliases: set, tumor: tuple) -> tuple[int, int] | None:
    us = [u for u in build_units(rec, mono_aliases=specific_aliases(aliases) or aliases, min_n=1) if same_tumor(tumor, (u["tumor_fine"], u["tumor_coarse"]))]
    if not us:
        return None
    r, n = sum(u["responders"] for u in us), sum(u["evaluable"] for u in us)
    return (r, n) if n >= MIN_N else None


def drug_weighted_diff(df: pd.DataFrame, a: str, b: str) -> list[float]:
    d = (df[a] - df.truth).abs() - (df[b] - df.truth).abs()
    est = float(d.groupby(df.drug).mean().mean())
    drugs = df.drug.unique()
    vals = []
    for _ in range(2000):
        pick = RNG.choice(drugs, len(drugs))
        vals.append(float(np.mean([d[df.drug == x].mean() for x in pick])))
    return [round(est, 4), round(float(np.percentile(vals, 2.5)), 4), round(float(np.percentile(vals, 97.5)), 4)]


def analyse(T: pd.DataFrame, hyp: dict = HYP) -> dict:
    out = {}
    need = {c for ab in hyp.values() for c in ab}
    for m in MODELS:
        cols = {"bayes": "shrunk_orr", "m5_masked": f"{m}|masked__pred", "feature": "feature_baseline_pred"} | {
            c: f"{m}|{c}" for c in ("mech_nodata_nopop", "blind_data_abspop", "blind_nodata_abspop", "blind_nodata_nopop")}
        cols = {k: v for k, v in cols.items() if k in need}
        df = T.rename(columns={v: k for k, v in cols.items()})
        if not all(k in df.columns for k in cols):
            continue
        df = df.dropna(subset=list(cols) + ["truth"])
        out[m] = {h: drug_weighted_diff(df, a, b) for h, (a, b) in hyp.items()}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true", help="run the pre-registered primary analysis")
    ap.add_argument("--dry-run-retrospective", action="store_true")
    args = ap.parse_args()
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    if args.dry_run_retrospective:
        # code-path check on retrospective pairs with known outcomes, using M7/M8 conditions
        sys.path.insert(0, str(Path(__file__).parent))
        from s19_review_checks import load_pairs
        _, P, F, _ = load_pairs()
        W = F.pivot_table(index=["unit_id", "later_nct", "model"], columns="cond", values="pred").reset_index()
        rows = []
        for m in MODELS:
            g = W[W.model == m].merge(P, on=["unit_id", "later_nct"])
            conds = ("mech_nodata_nopop", "blind_data_abspop", "blind_nodata_abspop", "blind_nodata_nopop")
            rows.append(g.assign(**{f"{m}|{c}": g[c] for c in conds}, **{f"{m}|masked__pred": g["mech_data_pop"]}, truth=g.lr / g.ln, shrunk_orr=g.shr,
                                 feature_baseline_pred=g.shr)
                        [["unit_id", "later_nct", "drug", "truth", "shrunk_orr", "feature_baseline_pred"] + [f"{m}|{c}" for c in conds] + [f"{m}|masked__pred"]])
        T = rows[0]
        for r in rows[1:]:
            T = T.merge(r.drop(columns=["drug", "truth", "shrunk_orr", "feature_baseline_pred"]), on=["unit_id", "later_nct"])
        res = {"mode": "dry-run on retrospective pairs (M5 'masked' replaced by M7 mech_data_pop; feature baseline replaced by Bayes)",
               "pairs": int(len(T)), "results": analyse(T), "secondary_amendment1": analyse(T, HYP2)}
        print(json.dumps(res, indent=1))
        return
    A = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    B = pd.read_csv(ROOT / "report/m5_factorial_predictions.tsv", sep="\t")
    T = A.merge(B[["unit_id", "later_nct"] + [c for c in B.columns if "|" in c]], on=["unit_id", "later_nct"], how="left")
    Fb = pd.read_csv(ROOT / "report/m5_feature_baseline_predictions.tsv", sep="\t")[["unit_id", "later_nct", "feature_baseline_pred"]]
    T = T.merge(Fb, on=["unit_id", "later_nct"], how="left")
    recs = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in fetch_by_ids(sorted(T.later_nct.unique()), ROOT / f"raw/cache_score_{dt.date.today()}", batch=50)}
    truth = []
    for t in T.itertuples():
        rec = recs.get(t.later_nct)
        u = D.loc[t.unit_id]
        al = {norm_name(a) for a in str(u.aliases).split("|")} | {u.drug}
        rn = later_orr(rec, al, (u.tumor_fine, u.tumor_coarse)) if rec and rec.get("hasResults") else None
        truth.append(rn[0] / rn[1] if rn else np.nan)
    T["truth"] = truth
    T = T.rename(columns={"bayes_pred": "shrunk_orr"})
    primary = T[T.clean_prospective & ~T.later_nct.isin(AMENDMENT2_EXCLUDE)]
    out = {"run_date": str(dt.date.today()), "scorable_primary": int(primary.truth.notna().sum()), "scorable_all": int(T.truth.notna().sum()),
           "primary_pairs": int(len(primary)), "excluded_amendment2": AMENDMENT2_EXCLUDE}
    if args.final or out["scorable_primary"] >= MIN_PAIRS:
        out["primary"] = analyse(primary)
        out["sensitivity_all_pairs"] = analyse(T)
        out["sensitivity_amendment2_pair_included"] = analyse(T[T.clean_prospective])
        out["secondary_amendment1"] = analyse(primary, HYP2)
    else:
        out["note"] = f"interim: fewer than {MIN_PAIRS} scorable primary pairs; effects not reported (see PREREGISTRATION.md)"
    (ROOT / f"report/prospective_scores_{dt.date.today()}.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
