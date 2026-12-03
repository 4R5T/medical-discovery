"""Step 1c: link each early unit to later same-drug same-tumor trials; derive follow-up and later ORR."""
import gzip
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from taxonomy import same_tumor  # noqa: E402
from units import build_units, expand_aliases, mentions_drug, norm_name, same_drug, specific_aliases  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FOLLOW_WINDOW_YEARS = 6
NOT_INDEPENDENT = re.compile(r"extension|roll-?over|continuation|long[- ]term follow|expanded access|compassionate|treatment protocol", re.I)
DRUG_TYPES = ("DRUG:", "BIOLOGICAL:", "GENETIC:", "COMBINATION_PRODUCT:")
NON_INV = re.compile(r"placebo|best supportive|standard of care|saline|vehicle", re.I)


def is_mono_listing(interventions: str, aliases: set[str]) -> bool:
    drugs = [p.split(":", 1)[1] for p in str(interventions).split("|") if p.startswith(DRUG_TYPES)]
    drugs = [d for d in drugs if not NON_INV.search(d)]
    return bool(drugs) and all(mentions_drug(d, aliases) for d in drugs)


def later_units_by_trial(later_recs: list[dict], drug_aliases: dict[str, set[str]], listing: pd.DataFrame) -> dict:
    """{(drug, later_nct): [unit dicts]} for monotherapy groups of that drug."""
    rec_by_id = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in later_recs}
    out = {}
    pairs = listing[listing.has_results][["drug", "later_nct"]].drop_duplicates()
    for drug, lnct in pairs.itertuples(index=False):
        rec = rec_by_id.get(lnct)
        if rec is None:
            continue
        if not same_drug(rec, drug_aliases[drug]):
            out[(drug, lnct)] = []
            continue
        out[(drug, lnct)] = build_units(rec, mono_aliases=specific_aliases(drug_aliases[drug]), min_n=1)
    return out


def main() -> None:
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    L = pd.read_csv(ROOT / "data/later_listing.tsv", sep="\t")
    L = L[L.drug.isin(set(U.drug))].copy()
    L["fp"] = pd.to_datetime(L.first_post, errors="coerce")
    L = L[~L.title.fillna("").str.contains(NOT_INDEPENDENT)]
    recs = load_records(ROOT, "later_records")
    aliases = {d: {norm_name(a) for a in str(al).split("|") if len(a) >= 3} for d, al in U.groupby("drug").aliases.first().items()}
    rec_by_drug = {}
    rec_by_id_all = {r["protocolSection"]["identificationModule"]["nctId"]: r for r in recs}
    for d, g in L.groupby("drug"):
        rec_by_drug[d] = [rec_by_id_all[n] for n in g.later_nct.unique() if n in rec_by_id_all]
    canon = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    all_known = {d: {canon(x) for x in a} for d, a in aliases.items()}
    def black_for(d):
        return set().union(*[v for k, v in all_known.items() if k != d]) - all_known[d]
    aliases = {d: expand_aliases(a, rec_by_drug.get(d, []), black_for(d)) for d, a in aliases.items()}
    spec = {d: specific_aliases(a) or a for d, a in aliases.items()}
    lu = later_units_by_trial(recs, aliases, L)

    rows = []
    for u in U.itertuples(index=False):
        ufp = pd.to_datetime(u.first_post, errors="coerce")
        tum = (u.tumor_fine, u.tumor_coarse)
        cand = L[(L.drug == u.drug) & (L.later_nct != u.nct_id) & (L.fp > ufp)]
        matched = cand[[any(same_tumor(tum, tuple(x)) for x in json.loads(t)) for t in cand.tumor_labels]] if len(cand) else cand
        in_win = matched[matched.fp <= ufp + pd.DateOffset(years=FOLLOW_WINDOW_YEARS)] if len(matched) else matched
        mono_win = in_win[[is_mono_listing(iv, spec[u.drug]) for iv in in_win.interventions]] if len(in_win) else in_win
        ph2 = in_win[in_win.phases.fillna("").str.contains("PHASE2|PHASE3")] if len(in_win) else in_win
        # later ORR from monotherapy groups in same tumor (all later trials, any time after early)
        lr, ln, ltr = 0, 0, []
        for lnct in matched.later_nct.unique() if len(matched) else []:
            for lu_ in lu.get((u.drug, lnct), []):
                if same_tumor(tum, (lu_["tumor_fine"], lu_["tumor_coarse"])):
                    lr += lu_["responders"]; ln += lu_["evaluable"]
                    ltr.append(f"{lnct}:{lu_['responders']}/{lu_['evaluable']}")
        rows.append({
            **u._asdict(),
            "n_later_same_tumor": len(matched),
            "followed_any_6y": len(in_win) > 0,
            "followed_mono_6y": len(mono_win) > 0,
            "followed_ph2plus_6y": len(ph2) > 0,
            "first_followup_gap_y": round(((in_win.fp.min() - ufp).days / 365.25), 2) if len(in_win) else None,
            "followup_ncts_6y": "|".join(sorted(in_win.later_nct)[:15]) if len(in_win) else "",
            "later_mono_responders": lr if ln else None,
            "later_mono_evaluable": ln if ln else None,
            "later_mono_trials": ";".join(ltr),
        })
    D = pd.DataFrame(rows)
    D.to_csv(ROOT / "data/units_linked.tsv", sep="\t", index=False)
    has_later = D.later_mono_evaluable.fillna(0) >= 10
    print(f"units={len(D)} followed_any_6y={D.followed_any_6y.sum()} followed_mono_6y={D.followed_mono_6y.sum()} "
          f"ph2plus={D.followed_ph2plus_6y.sum()} with_later_mono_ORR(N>=10)={has_later.sum()} "
          f"trials_with_contrast={(D.groupby('nct_id').followed_any_6y.agg(lambda s: s.any() and (~s).any())).sum()}")


if __name__ == "__main__":
    main()
