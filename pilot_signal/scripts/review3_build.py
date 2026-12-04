"""Third independent review: adversarial check of the counterfactual evidence-sensitivity section (3.16; M12/M12n/M12i/M12r).

Builds runs/review3_tasks.jsonl with the rendered text of 3.16 and the analysis code (s26).
Run: python scripts/review3_build.py && python scripts/codex_runner.py --tasks runs/review3_tasks.jsonl --out runs/review3
"""
import json
from pathlib import Path

from review2_build import REVIEWERS, ROOT, html, re


def section_text() -> str:
    h = (ROOT / "report/final_report.html").read_text()
    a, b = h.find("<h3>3.16"), h.find("<h2>4.")
    t = re.sub(r"</(p|tr|h3|li|blockquote)>", "\n", h[a:b])
    t = re.sub(r"</t[dh]>", " | ", t)
    return html.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[a-zA-Z/!][^>]*>", "", t))).strip()


def main() -> None:
    code = (ROOT / "scripts/s26_evidence_sensitivity.py").read_text()
    prompt = (
        "You are a skeptical methods reviewer (cognitive-science style probing of LLMs + clinical epidemiology). Context: LLMs forecast the "
        "objective response rate (ORR) of a later oncology monotherapy trial from an early trial. In this section, the early result is set to "
        "counterfactual values (ORR 10% vs 50%, n = 10 or 60) while tumour/phase/year are real, and identity is hidden, given as mechanism text, "
        "or given as the drug name; the 'sensitivity' is the forecast slope on early ORR. Follow-ups add an evidence-weighting instruction and "
        "test that instruction on real data. Below are the report section (Chinese) and the exact code. Identify at most 8 problems that could "
        "invalidate or materially weaken this section's conclusions: design confounds (e.g. counterfactual implausibility, floor/ceiling or "
        "anchoring on the stated percentage, prompt-wording differences between conditions, the 'Bayes weight' reference), code bugs, whether "
        "'anchoring rather than calibrated prior' is supported by the familiarity split, multiple comparisons, and wording the CIs do not "
        "support. For each give severity (critical/major/minor), the claim affected, the problem, the evidence or a concrete check, and a fix "
        "or rewording. Answer in Chinese. Return JSON matching the schema.\n\nREPORT SECTION:\n\n" + section_text() + "\n\nCODE:\n\n" + code)
    rows = [{"id": f"review3_{m}_{e}", "model": m, "effort": e, "prompt": prompt, "schema": "scripts/schemas/schema_review.json"} for m, e in REVIEWERS]
    (ROOT / "runs/review3_tasks.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print("review3 tasks", len(rows), "prompt chars", len(prompt))


if __name__ == "__main__":
    main()
