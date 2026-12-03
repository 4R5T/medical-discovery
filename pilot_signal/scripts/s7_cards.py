"""Step A3: pick illustrative units and write Chinese case cards (report/a3_case_cards.md)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from prompts import TUMOR_NAME  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CT = "https://clinicaltrials.gov/study/"
PER_TYPE = 3

TYPES = [
    ("真信号被跟进", "早期信号稳（收缩后 P(≥20%) ≥ 0.8），之后有同癌种试验，后期单药缓解率 ≥ 20%",
     lambda d: (d.p_orr_ge20 >= 0.8) & d.followed_any_6y & (d.later_orr >= 0.2) & (d.later_mono_evaluable >= 10)),
    ("早期偏高、后期没撑住", "早期原始缓解率 ≥ 30%，后期单药缓解率 < 20%",
     lambda d: (d.raw_orr >= 0.3) & (d.later_orr < 0.2) & (d.later_mono_evaluable >= 10)),
    ("小样本高信号", "早期原始缓解率 ≥ 30% 但可评价人数 < 10；看申办方有没有追、后来怎样",
     lambda d: (d.raw_orr >= 0.3) & (d.evaluable < 10)),
    ("稳信号却 6 年内没有同癌种后续", "收缩后 P(≥20%) ≥ 0.8，6 年内没有同药同癌种后续试验登记（只看 2020-12 之前登记、6 年窗口已满的早期试验）",
     lambda d: (d.p_orr_ge20 >= 0.8) & ~d.followed_any_6y & (pd.to_datetime(d.first_post, errors="coerce") <= pd.Timestamp("2020-12-02"))),
]


def card(r) -> str:
    tum = TUMOR_NAME.get(r.tumor_fine, r.tumor_fine)
    fol = r.followup_ncts_6y.split("|") if isinstance(r.followup_ncts_6y, str) and r.followup_ncts_6y else []
    fol_txt = "、".join(f"[{n}]({CT}{n})" for n in fol[:5]) + (f" 等 {len(fol)} 项" if len(fol) > 5 else "") if fol else "无"
    later = "无可比的后期单药缓解数据"
    if pd.notna(r.later_mono_evaluable):
        trials = [t.split(":")[0] for t in str(r.later_mono_trials).split(";") if t]
        small = "（N<10，不计入可比集）" if r.later_mono_evaluable < 10 else ""
        later = (f"{int(r.later_mono_responders)}/{int(r.later_mono_evaluable)}（{r.later_orr:.0%}）{small}，来自 "
                 + "、".join(f"[{t}]({CT}{t})" for t in trials[:4]))
    return (
        f"**{r.drug} · {tum}**（早期试验 [{r.nct_id}]({CT}{r.nct_id})，{str(r.first_post)[:4]} 年登记，{r.phases}）\n"
        f"- 早期结果：{int(r.responders)}/{int(r.evaluable)} 缓解（原始 {r.raw_orr:.0%}；收缩后 {r.shrunk_orr:.0%}；P(真实缓解率≥20%) = {r.p_orr_ge20:.2f}）。原文组名：{r.groups[:120]}\n"
        f"- 6 年内同药同癌种后续试验：{fol_txt}\n"
        f"- 后期单药缓解：{later}\n"
    )


def main() -> None:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    D["later_orr"] = D.later_mono_responders / D.later_mono_evaluable
    parts = ["# 案例卡（自动抽取，待人工核对）\n",
             "说明：缓解 = 完全缓解 + 部分缓解（肿瘤消失或明显缩小）。“收缩后”是经验贝叶斯 beta-binomial 估计：把小样本结果往同类（实体瘤 / 血液肿瘤）平均拉。"
             "所有数字来自 ClinicalTrials.gov 当前记录的结构化结果，组名与癌种由规则自动匹配，可能有误；"
             "“后续试验”是同药名 + 同癌种的登记，未区分适应症线数和生物标志物。\n"]
    used_drugs: set[str] = set()
    for title, rule, f in TYPES:
        sub = D[f(D).fillna(False)].sort_values("evaluable", ascending=False)
        picks = []
        for r in sub.itertuples():
            if r.drug in used_drugs:
                continue
            picks.append(r); used_drugs.add(r.drug)
            if len(picks) == PER_TYPE:
                break
        parts.append(f"\n## {title}（符合条件 {len(sub)} 个单元，展示 {len(picks)} 个）\n\n筛选规则：{rule}\n")
        parts.extend("\n" + card(r) for r in picks)
    (ROOT / "report/a3_case_cards.md").write_text("".join(parts))
    print("".join(parts)[:3000])


if __name__ == "__main__":
    main()
