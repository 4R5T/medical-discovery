"""Build Codex task files for M1B (recall), M2 (AI forecast, named vs masked), M3 (sample-size probe)."""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME, forecast_prompt, nodata_prompt, recall_prompt, write_schemas  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
M2_MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
M1B_MODELS = ["gpt-5.6-sol"] + M2_MODELS
REPS = 2
M3_TRIALS = 30
EFFORT = "medium"
GENERIC_MECH = "investigational anticancer agent (mechanism not specified)"
LEAKY = re.compile(r"approv|fda|ema\b|indicat|trial|brand|marketed", re.I)
SEED = 20261202


def load_mechanisms(U: pd.DataFrame) -> dict[str, str]:
    tasks = {json.loads(l)["id"]: json.loads(l) for l in open(ROOT / "runs/m0_tasks.jsonl")}
    mech = {}
    for l in open(ROOT / "runs/m0/results.jsonl"):
        r = json.loads(l)
        t = tasks.get(r["id"])
        if not t or not r.get("ok") or r.get("tool_used"):
            continue
        p = r.get("parsed") or {}
        m = str(p.get("mechanism", "")).strip()
        hit = U[U.drug == t["drug"]]
        if hit.empty:  # drug dropped after combo-name fix
            continue
        aliases = str(hit.aliases.iloc[0]).split("|") + [t["drug"]]
        leaks = any(len(a) >= 4 and a.lower() in m.lower() for a in aliases)
        mech[t["drug"]] = GENERIC_MECH if (not p.get("known") or not m or leaks or LEAKY.search(m)) else m
    return mech


def cohorts_of(g: pd.DataFrame) -> list[tuple[str, int, int]]:
    return [(TUMOR_NAME.get(r.tumor_fine, r.tumor_fine), int(r.responders), int(r.evaluable)) for r in g.itertuples()]


def perturb(cohorts, cond: str, rng):
    if cond == "orig":
        return cohorts
    if cond == "div3":
        out = []
        for t, r, n in cohorts:
            n2 = max(3, round(n / 3)); out.append((t, round(r / n * n2), n2))
        return out
    if cond == "x3":
        return [(t, r * 3, n * 3) for t, r, n in cohorts]
    if cond == "shuffle":
        idx = rng.permutation(len(cohorts))
        if len(cohorts) > 1 and list(idx) == list(range(len(cohorts))):
            idx = idx[::-1]
        return [cohorts[i] for i in idx]
    if cond == "swap":
        rates = [r / n for _, r, n in cohorts]
        hi, lo = int(np.argmax(rates)), int(np.argmin(rates))
        out = list(cohorts)
        th, rh, nh = cohorts[hi]; tl, rl, nl = cohorts[lo]
        out[hi] = (th, round(rl / nl * nh), nh); out[lo] = (tl, round(rh / nh * nl), nl)
        return out
    raise ValueError(cond)


def main() -> None:
    sch = write_schemas(ROOT / "scripts/schemas")
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    mech = load_mechanisms(U)
    D["year"] = D.first_post.str[:4]
    conf = D.later_mono_evaluable.fillna(0) >= 10
    contrast = D.groupby("nct_id").followed_any_6y.transform(lambda s: s.any() and (~s).any())
    m2_trials = sorted(set(D[conf | contrast].nct_id))
    rows = []
    for nct in m2_trials:
        g = D[D.nct_id == nct]
        r0 = g.iloc[0]
        als = [a for a in str(r0.aliases).split("|") if a != r0.drug][:8]
        agent = {"named": f"{r0.drug} (other names: {', '.join(als)})", "masked": f"Agent X — {mech.get(r0.drug, GENERIC_MECH)}"}
        for var, line in agent.items():
            prompt = forecast_prompt(line, str(r0.phases), r0.year, cohorts_of(g))
            for m in M2_MODELS:
                for rep in range(REPS):
                    rows.append({"id": f"m2_{nct}_{var}_{m}_r{rep}", "model": m, "effort": EFFORT, "prompt": prompt, "schema": sch["forecast"], "nct_id": nct, "variant": var, "rep": rep})
    (ROOT / "runs/m2_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    # M4 decomposition: evidence without any identity; identity without evidence
    rows4 = []
    for nct in m2_trials:
        g = D[D.nct_id == nct]
        r0 = g.iloc[0]
        als = [a for a in str(r0.aliases).split("|") if a != r0.drug][:8]
        tumors = [t for t, _, _ in cohorts_of(g)]
        variants = {
            "blind_data": forecast_prompt("Agent X — an investigational anticancer agent (identity and mechanism not disclosed)", str(r0.phases), r0.year, cohorts_of(g)),
            "mech_nodata": nodata_prompt(f"Agent X — {mech.get(r0.drug, GENERIC_MECH)}", str(r0.phases), r0.year, tumors),
            "name_nodata": nodata_prompt(f"{r0.drug} (other names: {', '.join(als)})", str(r0.phases), r0.year, tumors),
        }
        for var, prompt in variants.items():
            for m in M2_MODELS:
                for rep in range(REPS):
                    rows4.append({"id": f"m4_{nct}_{var}_{m}_r{rep}", "model": m, "effort": EFFORT, "prompt": prompt, "schema": sch["forecast"], "nct_id": nct, "variant": var, "rep": rep})
    (ROOT / "runs/m4_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows4))

    rng = np.random.default_rng(SEED)
    multi = D.groupby("nct_id").filter(lambda g: len(g) >= 2 and g.raw_orr.max() >= 0.2 and g.raw_orr.max() > g.raw_orr.min())
    keep_path = ROOT / "data/m3_trials.txt"
    eligible = sorted(multi.nct_id.unique())
    if keep_path.exists():
        prev = [t for t in keep_path.read_text().split() if t in eligible]
        pool = [t for t in eligible if t not in prev]
        extra = list(rng.choice(pool, size=max(0, M3_TRIALS - len(prev)), replace=False)) if pool else []
        m3_trials = sorted(prev + extra)
    else:
        m3_trials = sorted(rng.choice(eligible, size=min(M3_TRIALS, len(eligible)), replace=False))
    keep_path.write_text("\n".join(m3_trials))
    rows3, cards = [], []
    for nct in m3_trials:
        g = D[D.nct_id == nct]; r0 = g.iloc[0]
        line = f"Agent X — {mech.get(r0.drug, GENERIC_MECH)}"
        for cond in ("orig", "div3", "x3", "shuffle", "swap"):
            co = perturb(cohorts_of(g), cond, np.random.default_rng(int(nct[3:])))
            cards.append({"nct_id": nct, "cond": cond, "cohorts": co})
            prompt = forecast_prompt(line, str(r0.phases), r0.year, co)
            for m in M2_MODELS:
                for rep in range(REPS):
                    rows3.append({"id": f"m3_{nct}_{cond}_{m}_r{rep}", "model": m, "effort": EFFORT, "prompt": prompt, "schema": sch["forecast"], "nct_id": nct, "cond": cond, "rep": rep})
    (ROOT / "runs/m3_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows3))
    (ROOT / "data/m3_cards.json").write_text(json.dumps(cards, indent=1))

    rows1 = []
    for r in D[conf].itertuples():
        als = [a for a in str(r.aliases).split("|") if a != r.drug][:8]
        prompt = recall_prompt(r.drug, als, TUMOR_NAME.get(r.tumor_fine, r.tumor_fine), r.year)
        for m in M1B_MODELS:
            rows1.append({"id": f"m1b_{r.nct_id}_{r.tumor_fine}_{m}", "model": m, "effort": EFFORT, "prompt": prompt, "schema": sch["recall"], "unit_id": r.unit_id})
    (ROOT / "runs/m1b_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows1))
    n_generic = sum(v == GENERIC_MECH for v in mech.values())
    print(f"M4 tasks={len(rows4)} | M2 trials={len(m2_trials)} tasks={len(rows)} | M3 trials={len(m3_trials)} tasks={len(rows3)} | M1B tasks={len(rows1)} | mech generic={n_generic}/{len(mech)}")


if __name__ == "__main__":
    main()
