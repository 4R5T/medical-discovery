"""Second independent review: adversarial check of the temporal holdout (3.13) and the stronger-baseline analysis (3.14).

Builds runs/review2_tasks.jsonl with the rendered report text of 3.13-3.14 plus the analysis code (s22, s23).
Run: python scripts/review2_build.py && python scripts/codex_runner.py --tasks runs/review2_tasks.jsonl --out runs/review2
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWERS = [("gpt-6.2-sol", "high"), ("gpt-6.1-terra", "high")]


def section_text() -> str:
    h = (ROOT / "report/final_report.html").read_text()
    a, b = h.find("<h3>3.13"), h.find("<h2>4.")
    t = re.sub(r"</(p|tr|h3|li)>", "\n", h[a:b])
    t = re.sub(r"</t[dh]>", " | ", t)
    return html.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[a-zA-Z/!][^>]*>", "", t))).strip()


def main() -> None:
    code = "\n\n".join(f"### {f}\n{(ROOT / 'scripts' / f).read_text()}" for f in ("s22_temporal.py", "s23_strong_baseline.py"))
    prompt = (
        "You are a skeptical methods reviewer (clinical epidemiology + ML evaluation). Context: LLMs forecast the objective response rate (ORR) "
        "of later oncology trials from early-trial data under a factorial design (identity hidden / mechanism text; early data yes/no; later-population "
        "text none / full / abstract). 'Bayes' = empirical-Bayes shrinkage of the early ORR. Pairs = (early unit, later trial), 199 pairs, 38 drugs, "
        "bootstrap resamples drugs. Below are two report sections (Chinese) and the exact analysis code. Identify at most 8 problems that could "
        "invalidate or materially weaken these two sections' conclusions: code bugs, leakage between training and evaluation, whether the cut date "
        "or baseline variants were chosen after seeing results, whether the two-way fixed-effects estimate is identified and interpreted correctly, "
        "selection effects of the 'doubly clean' subset, multiple comparisons, and wording the CIs do not support. For each give severity "
        "(critical/major/minor), the claim affected, the problem, the evidence or a concrete check, and a fix or rewording. Answer in Chinese. "
        "Return JSON matching the schema.\n\nREPORT SECTIONS:\n\n" + section_text() + "\n\nCODE:\n\n" + code)
    rows = [{"id": f"review2_{m}_{e}", "model": m, "effort": e, "prompt": prompt, "schema": "scripts/schemas/schema_review.json"} for m, e in REVIEWERS]
    (ROOT / "runs/review2_tasks.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print("review2 tasks", len(rows), "prompt chars", len(prompt))


if __name__ == "__main__":
    main()
