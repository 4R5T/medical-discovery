"""M5: prospective predictions for later trials that have not posted results (pre-registration via git timestamp)."""
import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME, write_schemas  # noqa: E402
from s5_build_tasks import GENERIC_MECH, load_mechanisms  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
CLEAN_FROM = pd.Timestamp("2027-01-01")

M5_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["predicted_orr_pct", "prob_orr_ge_20pct", "confidence", "rationale"],
    "properties": {"predicted_orr_pct": {"type": "number"}, "prob_orr_ge_20pct": {"type": "number"},
                   "confidence": {"type": "number"}, "rationale": {"type": "string"}},
}


def mask(text: str, aliases: list[str]) -> str:
    for a in sorted(aliases, key=len, reverse=True):
        if len(a) >= 4:
            text = re.sub(re.escape(a).replace(r"\-", r"[- ]?").replace(r"\ ", r"[- ]?"), "Agent X", text, flags=re.I)
    return text


def prompt(agent_line: str, tumor: str, r: int, n: int, year: str, later_title: str, phase: str, enroll) -> str:
    return (
        "You are forecasting an oncology trial result that has NOT been published yet.\n"
        f"Agent: {agent_line}\n"
        f"Earlier evidence: in an early-phase trial first registered {year}, {r}/{n} patients with {tumor} had an objective response "
        f"(complete + partial) on this agent alone ({100 * r / n:.0f}%).\n"
        f"Target trial (ongoing or completed, results not yet posted): \"{later_title}\" ({phase.replace('PHASE', 'phase ').replace('|', '/').lower()}, planned enrollment {enroll}).\n"
        "Predict the objective response rate that will be reported for the arm receiving this agent as MONOTHERAPY in the target trial, "
        "the probability that it is at least 20%, and your confidence (0-1).\n"
        'Return JSON {"predicted_orr_pct": number, "prob_orr_ge_20pct": number, "confidence": number, "rationale": str (<=30 words)}.'
    )


def main() -> None:
    sch_path = ROOT / "scripts/schemas/schema_m5.json"
    sch_path.write_text(json.dumps(M5_SCHEMA, indent=1))
    P = pd.read_csv(ROOT / "data/prospective_targets.tsv", sep="\t")
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t").set_index("unit_id")
    U = pd.read_csv(ROOT / "data/early_units.tsv", sep="\t")
    mech = load_mechanisms(U)
    pc = pd.to_datetime(P.later_primary_completion, errors="coerce")
    P["tier"] = ["prospective" if (c >= CLEAN_FROM or s in ("RECRUITING", "NOT_YET_RECRUITING")) else "completed_unposted"
                 for c, s in zip(pc, P.later_status)]
    P.to_csv(ROOT / "data/prospective_targets.tsv", sep="\t", index=False)
    rows = []
    for p in P[P.tier == "prospective"].itertuples():
        u = D.loc[p.unit_id]
        als = [a for a in str(u.aliases).split("|")] + [u.drug]
        tum = TUMOR_NAME.get(p.tumor_fine, p.tumor_fine)
        year = str(u.first_post)[:4]
        variants = {
            "masked": prompt(f"Agent X — {mech.get(u.drug, GENERIC_MECH)}", tum, int(u.responders), int(u.evaluable), year, mask(p.later_title, als), str(p.later_phase), p.later_enrollment),
            "named": prompt(f"{u.drug} (other names: {', '.join([a for a in als if a != u.drug][:8])})", tum, int(u.responders), int(u.evaluable), year, p.later_title, str(p.later_phase), p.later_enrollment),
        }
        for var, pr in variants.items():
            for m in MODELS:
                rows.append({"id": f"m5_{p.unit_id}_{p.later_nct}_{var}_{m}", "model": m, "effort": "medium", "prompt": pr,
                             "schema": "scripts/schemas/schema_m5.json", "unit_id": p.unit_id, "later_nct": p.later_nct, "variant": var})
    (ROOT / "runs/m5_tasks.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"tiers: {P.tier.value_counts().to_dict()} | M5 tasks: {len(rows)}")


if __name__ == "__main__":
    main()
