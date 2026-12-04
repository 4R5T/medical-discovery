"""Generate report/final_report.html: the final results, the reasoning behind the design, and slide-by-slide talk notes.
Every number is read from report/*.json|tsv so the page cannot drift from the analysis."""
import html
import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from s15_population_forecast import pairs  # noqa: E402
from s21_score_prospective import AMENDMENT2_EXCLUDE  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "report"
J = lambda name: json.load(open(R / name))
A, M, X, M6, M7, M8 = J("a_summary.json"), J("m_summary.json"), J("s11_extra.json"), J("m6_population.json"), J("m7_population_forecast.json"), J("m8_recognition.json")
S19, S22, S23, S25 = J("s19_review_checks.json"), J("s22_temporal.json"), J("s23_strong_baseline.json"), J("s25_retest.json")
M10, M12, M13, M14, FB = J("m10_leak_summary.json"), J("m12_evidence_sensitivity.json"), J("m13_response_function.json"), J("m14_replication.json"), J("m5_feature_baseline_model.json")
S29 = J("s29_pubmed.json")
P5 = pd.read_csv(R / "m5_predictions.tsv", sep="\t")
INTERIM = [json.load(open(f)) for f in sorted(R.glob("prospective_scores_*.json"))]
DECK = {"en": J("teacher_deck_en.notes.json")["slides"], "zh": J("teacher_deck.notes.json")["slides"]}  # written by scripts/deck/build_deck.js
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
SHORT = {"gpt-6-luna": "Luna", "gpt-6.1-terra": "Terra", "gpt-6.2-sol": "Sol"}
N_RESULTS = sum(sum(1 for _ in open(f)) for f in sorted((ROOT / "runs").glob("*/results.jsonl")) if f.parent.name != "smoke")  # smoke test excluded

# ---------------------------------------------------------------- derived numbers used in several places
sens = {  # counterfactual input sensitivity (slope on early ORR), n=10, 71 analysis units
    "blind": lambda m: M12["cells"][m]["blind_n10"]["sensitivity"],
    "fake": lambda m: M12["controls"]["cells"][m]["fake_name_n10"]["sensitivity"],
    "mech": lambda m: M12["cells"][m]["mech_n10"]["sensitivity"],
    "name": lambda m: M12["name_identity"]["cells"][m]["name_n10"]["sensitivity"],
    "neutral": lambda m: M12["controls"]["cells"][m]["name_neutral_n10"]["sensitivity"],
    "instr": lambda m: M12["instruction"]["cells"][m]["name_instr_n10"]["sensitivity"],
}
RATIO71 = [sens["name"](m)[0] / sens["blind"](m)[0] for m in MODELS]
RATIO14 = [M14["models"][m]["name_slope"][0] / M14["models"][m]["blind_slope"][0] for m in MODELS]
RHO71 = [M12["confidence_moderation"][m]["spearman_conf_drop_n10"][0] for m in MODELS]
RHO14 = [M14["models"][m]["spearman_conf_drop"][0] for m in MODELS]
CAL = [M12["confidence_moderation"][m]["spearman_conf_prior_error"] for m in MODELS]
EXAMPLE = {  # slide-4 worked example: Sol's mean forecast at early ORR 6/60 vs 30/60, by identity cue
    "blind": M12["cells"]["gpt-6.2-sol"]["blind_n60"],
    "fake": M12["controls"]["cells"]["gpt-6.2-sol"]["fake_name_n60"],
    "name": M12["name_identity"]["cells"]["gpt-6.2-sol"]["name_n60"],
}
EX = {k: f"{c['pred_lo']:.0%} → {c['pred_hi']:.0%}" for k, c in EXAMPLE.items()}
FAR = {m: M13["same_format_prior"]["by_distance"][m]["name|>20pp"]["slope"] for m in MODELS}
NEAR = {m: (M13["same_format_prior"]["by_distance"][m]["name|<10pp"]["slope"], M13["same_format_prior"]["by_distance"][m]["blind|<10pp"]["slope"]) for m in MODELS}
INS60 = [M12["instruction"]["contrasts"][m]["instr_minus_name_n60"][0] for m in MODELS]
EG = [-M["m4"]["contrasts"][m]["evidence_given_mechanism"][0] for m in MODELS]  # error change when early data are added to mechanism
RECOG = [M8["recognition"][m]["drug_named"] for m in MODELS]
RECOG_ABS = [M8["recognition_from_abstract"][m]["drug_named"] for m in MODELS]
RECALL = [r["nct_recall"] for r in M["m1b"]["per_model"]]
COMPARABLE = M6["spotcheck"]["est_comparable_share"]
KFE = [S23["knowledge_within_pair_fe"][c][0] for c in ("mech_nodata_pop", "blind_nodata_pop", "blind_data_pop", "mech_data_pop")]


def pp(x, d=1):
    return f"{x * 100:.{d}f}"


def sg(x, d=1):
    v = x * 100
    return ("+" if v > 0 else "") + f"{v:.{d}f}"


def ci3(t, d=1):  # [est, lo, hi] -> "est（lo, hi）" in pp
    return f"{sg(t[0], d)}（{sg(t[1], d)}, {sg(t[2], d)}）"


def wilson(k, n, z=1.96):
    if n == 0:
        return (0, 0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def funnel_html():
    F = A["funnel"]
    keep = [0, 1, 2, 6, 8, 9, 10]
    labels = ["有缓解类结果的早期肿瘤试验", "只含一个在研药", "早期单元：药 × 癌种，可评价 ≥5 人", "之后有同药同癌种试验登记",
              "6 年内同药同癌种试验（任意方案）", "6 年内同药同癌种单药试验", "后期有可比单药缓解率（N ≥10）"]
    top = F[0]["count"]
    out = []
    for lab, k in zip(labels, keep):
        c = F[k]["count"]
        hi = " hi" if k == 10 else ""
        out.append(f'<div class="fr{hi}"><div class="num">{c:,}</div><div><div class="bar" style="width:{max(1.2, c / top * 100):.1f}%"></div><div class="lab">{lab}</div></div></div>')
    return "".join(out)


def bins_html():
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    C = D[D.later_mono_evaluable.fillna(0) >= 10].copy()
    C["later"] = C.later_mono_responders / C.later_mono_evaluable
    C["bin"] = pd.cut(C.raw_orr, [-.01, .1, .2, .4, 1.01], labels=["<10%", "10–20%", "20–40%", "≥40%"])
    g = C.groupby("bin", observed=True).agg(n=("unit_id", "size"), raw=("raw_orr", "mean"), later=("later", "mean"), share20=("later", lambda x: (x >= .2).mean()))
    out = []
    for b, r in g.iterrows():
        a, l = r.raw / .7 * 100, r.later / .7 * 100
        out.append(f'<div class="dr"><div>早期 {str(b).replace("<", "&lt;")}<br><span class="note">n={int(r.n)}</span></div><div class="track"><div class="axis"></div>'
                   f'<div class="seg" style="left:{min(a, l):.1f}%;width:{abs(l - a):.1f}%"></div><div class="dot e" style="left:{a:.1f}%"></div>'
                   f'<div class="dot l" style="left:{l:.1f}%"></div></div><div class="nw">{r.raw:.0%} → <b class="red">{r.later:.0%}</b>（{r.share20:.0%} ≥20%）</div></div>')
    return "".join(out)


ZH_TUMOR = {"nsclc": "非小细胞肺癌", "breast": "乳腺癌", "melanoma": "黑色素瘤", "myeloma": "多发性骨髓瘤", "colorectal": "结直肠癌", "sarcoma": "肉瘤"}
EXAMPLE_UNITS = [  # illustrative analysis units for section 2: (unit_id, registry drug name shown with its common name)
    ("E0061", "ldk378（ceritinib）"), ("E0071", "pembrolizumab"), ("E0020", "ixazomib"),
    ("E0227", "ds-8201a（trastuzumab deruxtecan）"), ("E0129", "kcp-330（selinexor）")]


def analysis_units() -> pd.DataFrame:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    C = D[D.later_mono_evaluable.fillna(0) >= 10]
    return C.assign(later=C.later_mono_responders / C.later_mono_evaluable, n_later=C.later_mono_trials.astype(str).str.count(";") + 1)


def example_units_table(C: pd.DataFrame) -> str:
    U = C.set_index("unit_id")
    rows = []
    for uid, name in EXAMPLE_UNITS:
        u = U.loc[uid]
        assert name.startswith(u.drug), (uid, u.drug)
        ph = "I/II 期" if "PHASE2" in u.phases else "I 期"
        rows.append(f"<tr><td>{name}</td><td>{ZH_TUMOR[u.tumor_fine]}</td><td>{ph}，{str(u.first_post)[:4]}</td>"
                    f"<td class=n>{int(u.responders)}/{int(u.evaluable)}（{u.raw_orr:.0%}）</td><td class=n>{int(u.n_later)}</td>"
                    f"<td class=n>{int(u.later_mono_responders)}/{int(u.later_mono_evaluable)}（{u.later:.0%}）</td></tr>")
    head = ("<tr><th>药（登记名）</th><th>癌种</th><th>早期试验</th><th class=n>早期：有效 / 可评价</th>"
            "<th class=n>后续单药试验数</th><th class=n>后期合并：有效 / 可评价</th></tr>")
    return f"<div class='scroll'><table><thead>{head}</thead><tbody>{''.join(rows)}</tbody></table></div>"


def data_profile(C: pd.DataFrame) -> dict:
    P = pairs(pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t"))
    assert len(P) == M7["pairs"], (len(P), M7["pairs"])
    top = C.tumor_fine.value_counts().head(3)
    return {"solid": int((C.domain == "solid").sum()), "heme": int((C.domain == "heme").sum()),
            "top": "、".join(f"{ZH_TUMOR[k]} {v}" for k, v in top.items()),
            "ph1": int((C.phases == "PHASE1").sum()), "ph12": int((C.phases == "PHASE1|PHASE2").sum()),
            "y0": str(C.first_post.min())[:4], "y1": str(C.first_post.max())[:4],
            "n_med": int(C.evaluable.median()), "n_min": int(C.evaluable.min()), "n_max": int(C.evaluable.max()),
            "orr_med": C.raw_orr.median(), "later_med": C.later.median(), "nl_max": int(C.n_later.max()),
            "pembro_units": int((C.drug == "pembrolizumab").sum()), "pembro_pairs": (P.drug == "pembrolizumab").mean()}


def lohi(k: str) -> tuple:
    return round(EXAMPLE[k]["pred_lo"] * 100), round(EXAMPLE[k]["pred_hi"] * 100)


def plain_table() -> str:
    labs = [("blind", "不告诉是什么药（“药物 X”）"), ("fake", "编一个不存在的药名"), ("name", "告诉它真实药名")]
    rows = "".join(f"<tr{' class=red' if k == 'name' else ''}><td>{lab}</td><td class=n>{lohi(k)[0]}%</td><td class=n>{lohi(k)[1]}%</td>"
                   f"<td class=n>{lohi(k)[1] - lohi(k)[0]} 个百分点</td></tr>" for k, lab in labs)
    return ("<div class='scroll'><table><thead><tr><th>告诉 AI 的身份</th><th class=n>早期 6/60（10%）时预测</th><th class=n>早期 30/60（50%）时预测</th>"
            f"<th class=n>两次相差</th></tr></thead><tbody>{rows}</tbody></table></div>")


def pubmed_html() -> str:
    c, r = S29["coverage"], S29["later_rule_based"]
    f = lambda k: f"{c[k]['with_any_pmid']}/{c[k]['trials']}"
    g = lambda k: c[k]["with_results_like"]
    return (f"<p><b>和 PubMed 的关联。</b>每项试验的 CT.gov 记录里有登记方引用的文章和按 NCT 号自动挂上的文章；后期和前瞻试验再按 NCT 号在 PubMed 检索一遍。"
            f"共 {c['n_links']} 条“试验 → 文章”关联、{c['n_articles']} 篇文章，只保存题目、期刊、发表日期、文章类型等元数据。</p><ul>"
            f"<li>有关联文章的试验：71 个分析单元对应的早期试验 {f('early_71_units')}，后期试验 {f('later_199_pairs')}，前瞻试验 {f('prospective_61_pairs')}。</li>"
            f"<li>其中有“结果类”文章（不是综述、评论或方案，并且题目或摘要讲到缓解）的：早期 {g('early_71_units')}、后期 {g('later_199_pairs')}、前瞻 {g('prospective_61_pairs')}。这是规则判定；影响结论的那部分已逐篇人工核对（见附录 A 和第 6 节）。</li>"
            f"<li>后期试验的论文往往比 CT.gov 结果早：有结果类文章的 {r['with_results_like']} 项里，{r['article_before_ctgov_posting']} 项的文章更早，中位早 {r['median_lead_days_when_earlier'] / 365:.1f} 年。所以只看 CT.gov 日期，会把一些早已公开的结果当成新结果。</li></ul>"
            "<p class='note'>只覆盖 PubMed：会议摘要和新闻稿不在其中；文章要写了 NCT 号或被登记方引用才能关联上。</p>")


def temporal_pubmed_item() -> str:
    sp, T, K = S29["split"], S29["temporal_identity_advantage"], S29["outcome_knowledge_post_ctgov"]["gpt-6.2-sol"]
    post = lambda m: T[m]["ctgov_or_pubmed"]["post"][0] * 100
    pre = lambda m: T[m]["ctgov_or_pubmed"]["pre"][0] * 100
    return (f"<b>用 PubMed 复核公布时间：</b>{sp['post_trials_ctgov']} 项“2024-07 之后才在 CT.gov 公布结果”的后期试验里，{sp['trials_moved_to_pre']} 项此前已有论文报告同一试验、同一组的疗效（逐篇人工判定，"
            f"<code>data/pubmed_adjudication.tsv</code>）。把公布日期改为 CT.gov 与论文中较早的一个后，截止后剩 {sp['post_pairs_strict']} 对、{sp['post_drugs_strict']} 个药，结论不变："
            f"只给机制的优势截止前 Terra {pre('gpt-6.1-terra'):+.1f}、Sol {pre('gpt-6.2-sol'):+.1f} 个百分点，截止后 Terra {post('gpt-6.1-terra'):+.1f}、Sol {post('gpt-6.2-sol'):+.1f}；"
            f"证据加权指令在截止后的效果仍未检出。知识探针也对得上：这 {sp['trials_moved_to_pre']} 项里 Sol 报对缓解率（误差 ≤5 个百分点）的比例为 {K['paper_before_cut']['correct_within_5pp']:.0%}，"
            f"其余 {K['no_paper_before_cut']['trials']} 项为 {K['no_paper_before_cut']['correct_within_5pp']:.0%}（<code>s29_pubmed.py</code>）。")


def prospective_pubmed() -> str:
    pr = S29["prospective"]
    hit = pr["clean_with_results_article"]
    assert [h["nct"] for h in hit] == ["NCT04822337"], "the sentence below describes NCT04822337; rewrite it if the PubMed check changes"
    assert set(AMENDMENT2_EXCLUDE) == {h["nct"] for h in hit}
    prim = P5[P5.clean_prospective & ~P5.later_nct.isin(AMENDMENT2_EXCLUDE)]
    which = "；".join(f"{h['nct']}（{h['pairs']} 对），{h['first_public'][:7]} 发表" for h in hit)
    return (f"PubMed 复核：主集合 {pr['clean_trials']} 项试验中，{len(hit)} 项已有报告缓解结果的论文：{which}，而且它是 belantamab 与 KRd 的联合用药试验，登记表把它的分组误当成单药组；"
            f"按预注册修订 2（2026-12-04，任何一对可打分之前）把它移出主集合，主集合现为 {len(prim)} 对 / {prim.later_nct.nunique()} 项试验 / {prim.drug.nunique()} 个药，放回后的结果作为敏感性分析单独报告。"
            f"泄漏探针标记的 {pr['flagged_by_leak_probe']} 项中，{pr['flagged_with_results_like_article']} 项在 PubMed 有结果类文章。")


SLIDE_PLAN = [
    "先讲动机，再把问题落到可检验的任务上，最后用底部三个数字预告结论。",
    "上面的漏斗说明数据从哪来；下面五行里重点讲“信息拆解”和“反事实实验”，强调后者不需要答案。",
    "先看左边柱图的顺序，再讲右边三条，结论是回顾性准确率回答不了我们的问题。",
    "全场最重要的一页。先用左边的例子讲清实验怎么做，再用右边柱图说明三个模型都这样，最后讲底部三条：降权幅度、和自信的关系、可以引导。",
    "先给结论，再说已经做了的前瞻登记，最后把需要老师判断的三件事说清楚。",
]


def slides_html(qa: list) -> str:
    """Slide-by-slide walkthrough; titles and scripts come from the deck builds, so the HTML matches both decks."""
    en, zh = DECK["en"], DECK["zh"]
    assert len(en) == len(zh) == len(SLIDE_PLAN) == len(qa)
    esc = lambda s: html.escape(s, quote=False)
    return "".join(f'<div class="slide"><h3>第 {i} 页 · {esc(e["title"])}</h3><p class="note">中文版：{esc(z["title"])}</p>'
                   f'<p><b>讲解思路：</b>{plan}</p><div class="script" lang="en">{esc(e["notes"])}</div>'
                   f'<details><summary>中文讲稿</summary><div class="script">{esc(z["notes"])}</div></details>{q}</div>'
                   for i, (e, z, plan, q) in enumerate(zip(en, zh, SLIDE_PLAN, qa), 1))


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#ffffff,#0e0e0e);--ink:light-dark(#111111,#f1f1f1);--red:light-dark(#c8102e,#ff4d6a);--grey:light-dark(#666,#a3a3a3);--soft:light-dark(#f2f3f5,#1b1b1b);--line:light-dark(#d6d6d6,#333)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{background:var(--bg);color:var(--ink);font:16px/1.65 "PingFang SC","Hiragino Sans GB","Noto Sans SC","Microsoft YaHei",system-ui,sans-serif;margin:0;overflow-x:clip}
.band{padding-block:clamp(24px,3.5vw,48px);padding-left:max(5vw,16px,env(safe-area-inset-left,0px));padding-right:max(5vw,16px,env(safe-area-inset-right,0px))}
.wrap{max-width:1080px;margin:0 auto}
.top{border-top:10px solid var(--ink)}
h1{font-size:clamp(28px,4vw,44px);line-height:1.12;letter-spacing:-.02em;margin:0 0 14px}
h2{font-size:clamp(21px,2.4vw,27px);line-height:1.2;margin:34px 0 10px;border-top:2px solid var(--ink);padding-top:14px}
h3{font-size:17px;margin:20px 0 6px}
p,li{max-width:50em}
.meta,.note{color:var(--grey);font-size:14px}
.lede{font-size:18px}
.red{color:var(--red)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(12em,1fr));gap:16px 26px;margin:22px 0;border-top:2px solid var(--ink);padding-top:14px}
.kpi .n{font-weight:800;font-size:clamp(30px,3.6vw,42px);line-height:1;font-variant-numeric:tabular-nums}
.kpi .t{font-size:14px;color:var(--grey);margin-top:6px}
.fr{display:grid;grid-template-columns:5em minmax(0,1fr);gap:14px;align-items:center;padding:6px 0;border-bottom:1px solid var(--line)}
.fr .num{font-weight:800;font-size:20px;text-align:right;font-variant-numeric:tabular-nums}
.fr .bar{height:12px;background:var(--ink)}.fr.hi .bar{background:var(--red)}.fr.hi .num{color:var(--red)}
.fr .lab{font-size:14px;color:var(--grey);margin-top:3px}
.dr{display:grid;grid-template-columns:6em minmax(0,1fr) 11em;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px}
.track{position:relative;height:22px}.axis{position:absolute;left:0;right:0;top:10px;height:1px;background:var(--line)}
.seg{position:absolute;top:9px;height:3px;background:var(--grey)}.dot{position:absolute;top:4px;width:14px;height:14px;border-radius:50%;margin-left:-7px}
.dot.e{background:var(--bg);border:2px solid var(--ink)}.dot.l{background:var(--red)}
.nw{white-space:nowrap}
.scroll{overflow-x:auto;margin:8px 0 6px}
table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
th{text-align:left;border-bottom:2px solid var(--ink);padding:6px 8px;white-space:nowrap}
td{border-bottom:1px solid var(--line);padding:6px 8px;vertical-align:top}
td.n,th.n{text-align:right;white-space:nowrap}
tr.red td{color:var(--red);font-weight:700}
.box{background:var(--soft);padding:16px 18px;border-left:6px solid var(--red);margin:12px 0}
.slide{border:1px solid var(--line);padding:14px 18px;margin:14px 0}
.slide h3{margin-top:0}
.script{background:var(--soft);padding:12px 14px;font-size:15px}
details{margin:8px 0}summary{cursor:pointer;color:var(--grey);font-size:14px}
.band.soft{background:var(--soft)}.band.soft .script{background:var(--bg)}
code{font-size:13.5px;overflow-wrap:anywhere}
@media(max-width:640px){table{font-size:13px}th,td{padding:5px 4px}.dr{grid-template-columns:4.6em minmax(0,1fr) 8.5em;font-size:13px}}
"""


def rng(xs, f=lambda v: f"{v:.2f}"):
    return f"{f(min(xs))}–{f(max(xs))}"


def pct_rng(xs):
    return f"{min(xs):.0%}–{max(xs):.0%}"


def srng(xs):
    return f"{sg(min(xs))} 到 {sg(max(xs))}"


def ci2(t):
    return f"{t[0]:+.2f}（{t[1]:+.2f}, {t[2]:+.2f}）"


def info_table() -> str:
    """M7/M8: mean absolute error by information given (pair level, 199 pairs)."""
    conds = [("blind_nodata_nopop", "什么都不给"), ("blind_data_nopop", "只给早期数据（身份隐藏）"), ("mech_nodata_nopop", "只给机制"),
             ("mech_data_nopop", "机制 + 早期数据"), ("abspop", "只给后期人群（抽象属性）"), ("blind_nodata_pop", "只给后期人群（试验描述全文）")]
    val = lambda m, c: M8["cells"][m]["blind_nodata_abspop"] if c == "abspop" else M7["cells"][m][c]
    rows = [f"<tr><td>贝叶斯收缩（早期数据）</td><td class=n colspan=3>{pp(M7['mae_bayes_unit_estimate'])}</td></tr>"]
    for c, lab in conds:
        red = " class=red" if c in ("mech_nodata_nopop", "mech_data_nopop") else ""
        rows.append(f"<tr{red}><td>{lab}</td>" + "".join(f"<td class=n>{pp(val(m, c))}</td>" for m in MODELS) + "</tr>")
    return "".join(rows)


def m4_table() -> str:
    names = [("blind_data", "只给早期数据（身份隐藏）"), ("mech_nodata", "只给机制"), ("masked", "机制 + 早期数据"), ("name_nodata", "只给药名"), ("named", "药名 + 早期数据")]
    rows = [f"<tr><td>常数基线</td><td class=n colspan=3>{pp(X['a1_slope_robustness']['constant_baseline_mae'])}</td></tr>",
            f"<tr><td>贝叶斯收缩（早期数据）</td><td class=n colspan=3>{pp(A['a1']['mae_shrunk'][0])}</td></tr>"]
    for v, lab in names:
        rows.append(f"<tr><td>{lab}</td>" + "".join(f"<td class=n>{pp(M['m4']['cells'][f'{m}|{v}']['mae'])}</td>" for m in MODELS) + "</tr>")
    neg = lambda c: [-c[0], -c[2], -c[1]]  # contrast is "error reduction"; show the error change instead
    rows.append("<tr class=red><td>已知机制时加入早期数据：误差变化</td>" + "".join(f"<td class=n>{ci3(neg(M['m4']['contrasts'][m]['evidence_given_mechanism']))}</td>" for m in MODELS) + "</tr>")
    return "".join(rows)


def sens_table() -> str:
    cols = [("blind", "隐藏身份"), ("fake", "虚构药名"), ("mech", "机制描述"), ("name", "真药名"), ("neutral", "真药名 + 中性句"), ("instr", "真药名 + 加权指令")]
    hdr = "".join(f"<th class=n>{l}</th>" for _, l in cols)
    rows = "".join(f"<tr><td>{SHORT[m]}</td>" + "".join(f"<td class=n>{sens[k](m)[0]:.2f}</td>" for k, _ in cols) + "</tr>" for m in MODELS)
    return f"<div class='scroll'><table><thead><tr><th>模型</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>"


def contrast_rows() -> str:
    C, N = M12["controls"]["contrasts"], M12["name_identity"]["contrasts"]
    items = [("隐藏 − 真药名（知道药名后的降权）", N, "blind_minus_name_n10"), ("虚构药名 − 真药名（排除提示格式）", C, "fake_minus_name_n10"),
             ("中性句 − 真药名（多一句话本身的作用）", C, "neutral_minus_name_n10"), ("加权指令 − 中性句（指令内容的作用）", C, "instr_minus_neutral_n10")]
    return "".join(f"<tr><td>{lab}</td>" + "".join(f"<td class=n>{ci2(src[m][key])}</td>" for m in MODELS) + "</tr>" for lab, src, key in items)

def conf_table() -> str:
    rows = ""
    for m in MODELS:
        cm, rp = M12["confidence_moderation"][m], M14["models"][m]
        rows += (f"<tr><td>{SHORT[m]}</td><td class=n>{cm['spearman_conf_drop_n10'][0]:.2f}（{cm['spearman_conf_drop_n10'][1]:.2f}–{cm['spearman_conf_drop_n10'][2]:.2f}）</td>"
                 f"<td class=n>{cm['name_slope_n10_by_conf']['low']:.2f} / {cm['name_slope_n10_by_conf']['high']:.2f}</td>"
                 f"<td class=n>{rp['spearman_conf_drop'][0]:.2f}（{rp['spearman_conf_drop'][1]:.2f}–{rp['spearman_conf_drop'][2]:.2f}）</td>"
                 f"<td class=n>{rp['name_slope_by_conf']['low']:.2f} / {rp['name_slope_by_conf']['high']:.2f}</td>"
                 f"<td class=n>{cm['spearman_conf_prior_error'][0]:+.2f}（{cm['spearman_conf_prior_error'][1]:+.2f}, {cm['spearman_conf_prior_error'][2]:+.2f}）</td></tr>")
    return rows


def curve_table() -> str:
    lv = M13["levels"]
    rows = "".join(f"<tr><td>{SHORT[k.split('|')[0]]}，{'隐藏身份' if k.endswith('blind') else '真药名'}</td>" + "".join(f"<td class=n>{v[str(l)]:.0%}</td>" for l in lv) + "</tr>"
                   for k, v in M13["mean_curve"].items())
    return f"<div class='scroll'><table><thead><tr><th>模型，身份</th>{''.join(f'<th class=n>早期 {l:.0%}</th>' for l in lv)}</tr></thead><tbody>{rows}</tbody></table></div>"


def distance_table() -> str:
    F = M13["same_format_prior"]["by_distance"]
    bins = [("<10pp", "&lt;10"), ("10-20pp", "10–20"), (">20pp", "&gt;20")]
    rows = "".join(f"<tr><td>{SHORT[m]}</td>" + "".join(f"<td class=n>{F[m][f'blind|{b}']['slope']:.2f}</td>" for b, _ in bins)
                   + "".join(f"<td class=n>{F[m][f'name|{b}']['slope']:.2f}</td>" for b, _ in bins) + "</tr>" for m in MODELS)
    hdr = "".join(f"<th class=n>隐藏：{l}</th>" for _, l in bins) + "".join(f"<th class=n>真药名：{l}</th>" for _, l in bins)
    return f"<div class='scroll'><table><thead><tr><th>模型（离自身先验的距离，百分点）</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>"


def real_table() -> str:
    T, CA = M12["instruction_real_data"]["models"], M12["conflict_analysis"]
    rows = "".join(f"<tr><td>{SHORT[m]}</td><td class=n>{ci3(T[m]['all']['instr_vs_plain_1'])}</td><td class=n>{ci3(T[m]['post_cutoff']['instr_vs_plain_1'])}</td>"
                   f"<td class=n>{ci3(CA[m]['high']['early_closer_than_impression'])}</td></tr>" for m in MODELS)
    return (f"<div class='scroll'><table><thead><tr><th>模型</th><th class=n>指令 比 不加：全部配对</th><th class=n>指令 比 不加：2024-07 后公布</th>"
            f"<th class=n>冲突最大的三分之一：早期数据比印象更接近真值</th></tr></thead><tbody>{rows}</tbody></table></div>")


def robustness_list() -> str:
    r7 = {m: [v["pearson_r"] for v in S25["m7_full"]["agreement"][m].values()] for m in MODELS}
    st = S23["llm_minus_each_variant"]
    dcv = [v[0] for m in MODELS for v in st[m]["doubly_clean"].values()]
    inter = [S19["interaction_recognition_x_evidence"][m]["difference"] for m in MODELS]
    items = [
        f"<b>重测：</b>M7 全部 8 个条件和抽象人群两个条件各独立重采一次（<code>s25_retest.py</code>）。两次预测的相关：Terra {rng(r7['gpt-6.1-terra'])}，Sol {rng(r7['gpt-6.2-sol'])}，Luna {rng(r7['gpt-6-luna'])}。Terra、Sol 的结论都重现；Luna 噪声较大，只依赖 Luna 的结论不作为主结论。",
        f"<b>记忆：</b>只给药名、癌种和年份，模型能报出 {pct_rng(RECALL)} 的后续单药试验编号；同一对试验上，在探针里报对结果的模型在给出后期人群描述时误差低 {rng(KFE, pp)} 个百分点（配对 × 模型固定效应，关联而非因果；<code>s23_strong_baseline.py</code>）。",
        "<b>按结果公布时间分层：</b>“只给机制胜过贝叶斯”的优势在 2024-07 之后公布结果的试验上消失，但截止前后的药物构成不同，同模型的匹配对比没有变小，所以只能说与“部分来自记忆”相容（<code>s22_temporal.py</code>）。",
        temporal_pubmed_item(),
        f"<b>更强的统计基线：</b>用同样的人群信息训练的透明特征模型（留一个药岭回归）不比贝叶斯好；在模型既没认出药、也没自称知道结果的配对上，LLM（抽象人群 + 早期数据）比它好 {rng([x * 100 for x in dcv], lambda v: f'{v:.0f}')} 个百分点，是否显著取决于统计模型的设定，所以“LLM 比统计方法更会做跨人群迁移”没有确立（<code>s23_strong_baseline.py</code>）。",
        f"<b>识别 × 证据交互：</b>没有检出“模型认不出试验时，早期数据更有用”（{sum(c[1] <= 0 <= c[2] for c in inter)}/3 个模型的差值区间含 0；<code>s19_review_checks.py</code>）。",
        "<b>按药等权：</b>pembrolizumab 占配对近一半；先在药内平均再在药间平均，主要排序不变，个别 Luna 的结论会变。",
        "<b>结果完整性：</b>所有实验的结果都经过断言检查：每个任务恰有一条有效结果，预测值在 0–100 之间，没有工具调用。",
        "<b>独立审阅：</b>由另一家模型（gpt-6.2-sol、gpt-6.1-terra，高推理强度）做对抗式审阅，另由独立 agent 做全文一致性核查（<code>runs/review*/</code>）。",
        f"<b>申办方行为（背景）：</b>申办方跟进主要看早期原始缓解率和样本量，没有专追小样本高信号（AUC {A['a2']['followed_any_6y']['auc_raw']:.2f}；<code>s4_analysis.py</code>）。",
    ]
    return "".join(f"<li>{x}</li>" for x in items)


def main() -> None:
    a1 = A["a1"]
    q4 = pd.read_csv(R / "qa4_audit.tsv", sep="\t")
    e4, l4 = q4[q4.kind == "early_unit"], q4[q4.kind == "later_pair"]
    e4w, l4w = int((e4.verdict == "wrong").sum()), int((l4.verdict == "wrong").sum())
    bw = M12["bayes_weight"]
    sol60 = M12["name_identity"]["cells"]["gpt-6.2-sol"]["name_n60"]
    yrs = P5.later_primary_completion.astype(str).str[:4]
    interim = INTERIM[-1] if INTERIM else None
    C = analysis_units()
    dp = data_profile(C)
    n_all = len(pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t"))
    lo_b, hi_b = lohi("blind")
    lo_f, hi_f = lohi("fake")
    lo_n, hi_n = lohi("name")
    tf = [FAR["gpt-6.1-terra"], FAR["gpt-6.2-sol"]]
    interim_txt = (f"；前瞻登记最近一次检查（{interim['run_date']}）时，还没有可打分的后续结果" if interim and interim["scorable_primary"] == 0
                   else (f"；前瞻登记最近一次检查（{interim['run_date']}）时可打分 {interim['scorable_primary']} 对" if interim else ""))
    qa = [
        f'<p class="note">可能被问：“核查过”是什么意思？答：独立 agent 对照原始记录逐条核对，残余错误早期 {e4w}/{len(e4)}、配对 {l4w}/{len(l4)}。</p>',
        '<p class="note">可能被问：为什么只用单药？答：联合用药的后期结果无法归因到这个药。</p>',
        f'<p class="note">可能被问：早期数据是不是本来就没信息？答：有。贝叶斯误差 {pp(a1["mae_shrunk"][0])}，比常数基线 {pp(X["a1_slope_robustness"]["constant_baseline_mae"])} 好得多，AUC {a1["auc_confirm"]["p_orr_ge20"]:.2f}。</p>',
        '<p class="note">可能被问：知道药以后少看数据，是不是错的？答：不一定。如果它的认识可靠，少用小样本数据是合理的；在历史数据上这种降权也没有吃亏。但没有检出它的自信与判断准确度的关联，所以要用模型没见过的真值来判断，这正是前瞻登记和院内数据要回答的。</p>'
        f'<p class="note">可能被问：冷门药也这样吗？答：在另外 {M14["drugs"]} 个冷门药上复制，降权仍在但较小（约剩 {sum(RATIO14) / 3:.0%}），因为模型对这些药更没把握。</p>',
        '<p class="note">可能被问：这能发表吗？答：作为 AI 评估方向的方法学论文可以，核心是“身份 × 证据”拆解和反事实证据敏感度这套诊断，以及它测出的降权现象；医学结论本身新意有限。</p>',
    ]
    cal_txt = "，".join(f"{SHORT[m]} {c[0]:+.2f}（{c[1]:+.2f}, {c[2]:+.2f}）" for m, c in zip(MODELS, CAL))

    body = f"""
<section class="band top"><div class="wrap">
<p class="meta">个人阅读版 · 数据快照 2026-12-02（ClinicalTrials.gov 当前记录）· GPT-6 Luna / 6.1 Terra / 6.2 Sol，经 Codex CLI 调用</p>
<h1>知道是哪个药，模型就少看证据</h1>
<p class="lede">AI 预测早期肿瘤信号时，靠的是我们给它的数据，还是它对这个药的印象？</p>
<p class="note">不熟悉医学背景的话，先读第 1 节“大白话版”；第 2 节说明现在的数据是什么样子。下面四段是给专业读者的摘要。</p>
<p class="lede"><b>问题。</b>AI 要做医学发现，必须能从新的人体证据里学到东西。我们检验：模型预测“早期试验里某个癌种的疗效信号，后来在专门的单药试验里能不能站住”时，有多少本事来自早期数据本身。</p>
<p class="lede"><b>结果一：历史试验数据测不出证据利用。</b>在 {a1['n_units']} 个核查过的“早期信号 → 后期单药缓解率”单元（{a1['n_drugs']} 个药）上，模型的“准”来自认出药和试验：药名遮蔽后仍能从试验描述里认出 {pct_rng(RECOG)} 的药物；已知机制时再加入早期数据，误差变化 {srng(EG)} 个百分点，置信区间都含 0。而且约 {1 - COMPARABLE:.0%} 的后续试验换了人群，历史数据里几乎没有“同一人群复现”的检验。</p>
<p class="lede"><b>结果二：不需要答案的反事实实验能测，而且测出了“知道药就少看证据”。</b>只改早期数据、看预测移动多少：隐藏身份时，模型按证据和样本量更新；给出真药名后，对同样证据的反应只剩隐藏身份时的 {pct_rng(RATIO71)}（较知名的药），在另外 {M14['drugs']} 个冷门药上约剩 {sum(RATIO14) / 3:.0%}。换成虚构药名不会这样，说明降权与对真实药物的知识有关。降权跟着模型的自信走（相关 {rng(RHO71 + RHO14)}），但没有检出这份自信与它的判断准不准有关联；离它印象越远的数据越被忽略。一句“按样本量更新”的指令能部分纠正。</p>
<p class="lede"><b>结论。</b>公开历史试验不能用来评估 AI 的发现能力。反事实证据敏感度不受答案泄漏影响，可以作为评估和改进“发现 agent”的指标。降权是否恰当，要用模型没见过的真值判断：已为 {len(P5)} 对尚未出结果的后续试验登记了预测，分析规则已预注册。</p>
<div class="kpis">
<div class="kpi"><div class="n">{a1['n_units']}</div><div class="t">核查过的“早期信号 → 后期结果”单元（{a1['n_drugs']} 个药）</div></div>
<div class="kpi"><div class="n red">≈0</div><div class="t">已知机制时早期数据的增益（误差变化 {srng(EG)} 个百分点，区间含 0）</div></div>
<div class="kpi"><div class="n red">{pct_rng(RATIO71)}</div><div class="t">知道真药名后，对早期证据的反应相对隐藏身份的比例（知名药物；冷门药物约 {sum(RATIO14) / 3:.0%}）</div></div>
<div class="kpi"><div class="n">{len(P5)}</div><div class="t">对已存档、已预注册的前瞻预测</div></div>
</div>
</div></section>

<section class="band"><div class="wrap">
<h2>1. 大白话版</h2>
<h3>我们想检验什么</h3>
<ul>
<li>新药一般先做<b>早期试验</b>：病人少（这批数据里可评价人数中位 {dp['n_med']} 人），主要看安全，顺便看效果。</li>
<li>效果用<b>缓解率</b>衡量：用药后肿瘤明显缩小的病人占多少。20 人里 5 人缩小，缓解率就是 25%。</li>
<li>早期在某种癌症上看起来有效，才会做更大的<b>后期试验</b>。早期样本小，常常“看起来有效，后来不行”，所以要判断一个早期信号值不值得追。</li>
</ul>
<p>“AI 做医学发现”的前提是：AI 能从<b>新的证据</b>里学到东西，而不只是复述它已经知道的。所以我们问：AI 预测“这个药后来在大试验里效果怎样”时，是在<b>看我们给它的早期数据</b>，还是在<b>凭它对这个药的印象</b>？就像学生做题：是用题目给的条件推理，还是早就背过答案。</p>

<h3>实验一：用历史上真实的试验考 AI</h3>
<p>我们从公开的试验登记库里整理出 {a1['n_units']} 组“早期结果 → 后来大试验结果”（{a1['n_drugs']} 个药），给 AI 不同组合的信息，让它预测后来的缓解率，再和真实结果比：告诉它药名、只告诉作用机制，或者什么身份都不说；给或不给早期数据；告诉或不告诉后来那个试验招的是什么病人。</p>
<ul>
<li><b>AI 预测得准，主要因为它认出了是哪个药、哪个试验。</b>药名遮掉以后，它仍能从试验描述里认出 {pct_rng(RECOG)} 的药。</li>
<li><b>知道是哪个药以后，再给早期数据，没有带来可测的提升</b>（误差变化 {srng(EG)} 个百分点，都在误差范围内）。</li>
<li><b>后来的试验大多换了病人</b>（约 {1 - COMPARABLE:.0%}），比如换成更早线的病人，或带某种基因突变的病人。</li>
</ul>
<div class="box"><p><b>为什么“换了病人”会妨碍考试。</b>药物研发本来就是一步步缩小人群：早期在较宽的病人里试，看在哪种病上有苗头；后期针对更具体的人群。这是正常做法，问题出在拿它当标准答案考 AI。后期结果同时取决于两件事：药本身有没有效，以及换成了什么病人。举个假想的例子：早期 30 个“其他药都没用”的病人里 6 人有效（20%）；后期专门招带某个突变的病人，60% 有效。后期高不是因为早期的 20% 估错了，而是病人变了，而早期数据不可能告诉你后来会换成哪种病人。AI 却可能从文献里知道这个药后来用在了哪种病人身上，这也算一种“背答案”。所以历史数据里很少有“同样的病人、再试一次”的干净对照，我们分不清 AI 是在用早期数据推理，还是在用它对这个药后来去向的记忆。这是评估方法的局限，不是说药厂做法有问题。</p></div>

<h3>实验二：只改数据，看 AI 跟不跟着走</h3>
<p>既然真实答案 AI 可能见过，我们换个思路：<b>不看它答得对不对，只看它跟不跟着数据走。</b></p>
<p><b>问它什么。</b>一个数字：这个药之后在同一种癌症上再做一次单药试验，大约百分之多少的病人会有效。不是问“会不会推广”。</p>
<p><b>怎么问。</b>给 AI 一段描述，比如：“某个药在一个早期试验里治疗乳腺癌，60 人中 6 人有效（10%）。之后再做一次这个药治疗乳腺癌的试验，有效率大约是多少？”然后只把数字换成“60 人中 30 人有效（50%）”再问一次，其他完全不变（每个单元用它自己的真实癌种、期别和年份）。如果 AI 在看数据，第二次应该乐观得多。这种测法不需要真实答案，所以它背没背过答案都不影响。</p>
<p>结果（最强的 Sol，{M12['units']} 个单元的平均预测）：</p>
{plain_table()}
<ul>
<li><b>不告诉是什么药时</b>，预测从 {lo_b}% 变到 {hi_b}%，跟着数据走；病人数越多，它越相信数据。</li>
<li><b>编一个不存在的药名</b>，同样跟着数据走（{lo_f}% → {hi_f}%）。</li>
<li><b>告诉真实药名后</b>，只从 {lo_n}% 变到 {hi_n}%：不管早期数据说好还是说差，它都回答二三十左右，也就是它心里对这个药的印象。这就是“知道真药名后就不太理数据了”。假药名不会这样，说明原因是它<b>认识这个真实的药</b>，而不是“药名”这几个字。</li>
<li>换成另外两个模型、换成 10 个病人，结论一样：告诉真药名后，“两次相差”只剩不告诉药名时的 {pct_rng(RATIO71)}（较知名的药）；在另外 {M14['drugs']} 个冷门药上约 {sum(RATIO14) / 3:.0%}。</li>
<li><b>它越自信，越不看数据</b>，但没有发现它的自信和它判断准不准有关系。</li>
<li><b>数据和它的印象差得越多，越不理。</b>差距超过 20 个百分点时，Terra 和 Sol 几乎不动（斜率 {rng(tf)}）。</li>
<li>提示里加一句“请按样本量考虑新证据”，能部分改回来；加一句无关的话几乎没用。</li>
</ul>
<p><b>为什么重要。</b>“发现”往往就是新数据和原来的印象不一样，比如一个大家以为没用的药，在某种病人身上效果很好。打个比方：老医生“知道”某个药有效，来了一个新的小试验说没效果，他基本不理会。如果他的印象是对的，这很稳妥；但要发现新东西，恰恰要重视和印象不一样的证据，而这正是 AI 最容易忽略的。</p>

<h3>结论和下一步</h3>
<ol>
<li>用公开的历史试验，测不出 AI 的“发现能力”，因为它可能早就见过答案。</li>
<li>“只改数据、看它动不动”的测法有效，不受背答案影响，可以当作评估 AI 的新指标。</li>
<li>测出来的问题：AI 一旦认识这个药，就很少根据新证据改判断，而且越自信越不看；可以用提示部分纠正。</li>
</ol>
<p>下一步：① 等真实的新答案：已为 {len(P5)} 组还没出结果的后期试验提前存档了预测，大多 2027–2028 年揭晓；② 用医院自己的数据（AI 没见过），测它能不能把一种病人的结果推到另一种病人身上；③ 改进用法：让 AI 先说出判断和把握，再用统计方法把新数据合进去；④ 换其他公司的模型再测。</p>
</div></section>

<section class="band soft"><div class="wrap">
<h2>2. 数据现在是什么样子</h2>
<p><b>来源。</b>全部数据来自 ClinicalTrials.gov（美国的临床试验登记库）公开的结构化结果，通过官方 API v2 下载，快照日期 2026-12-02；缓解人数全部取自这里，不用论文全文或付费数据库。PubMed 只用来给试验挂上已发表的文章，确定结果最早什么时候公开（见下文）。快照之后没有新增数据{interim_txt}。</p>
<p><b>一条数据是什么。</b>一个<b>单元</b>是一个药在一个癌种上的早期单药结果：多少病人可评价，其中多少人缓解。每个单元再连上之后同药、同癌种的单药试验（可能有好几项），记下每项的缓解人数和可评价人数。几个真实单元：</p>
{example_units_table(C)}
<p class="note">早期试验为 I 期或 I/II 期，年份为首次登记年。“后期合并”是全部后续单药试验的合计；单元层面的分析用它，配对层面的分析用每项试验自己的结果。</p>
<p><b>规模。</b>从有缓解类结果的早期肿瘤试验，一步步筛到能打分的单元：</p>
<div>{funnel_html()}</div>
<p><b>构成。</b></p>
<ul>
<li>{a1['n_units']} 个分析单元、{a1['n_drugs']} 个药：实体瘤 {dp['solid']}、血液肿瘤 {dp['heme']}；最多的癌种是{dp['top']}。</li>
<li>早期试验：I 期 {dp['ph1']}、I/II 期 {dp['ph12']}，登记于 {dp['y0']}–{dp['y1']} 年；可评价人数中位 {dp['n_med']}（{dp['n_min']}–{dp['n_max']}）；早期缓解率中位 {dp['orr_med']:.0%}。</li>
<li>后期：{M7['pairs']} 个“单元 → 后续单药试验”配对，每个单元 1–{dp['nl_max']} 项；后期合并缓解率中位 {dp['later_med']:.0%}。</li>
<li>集中度：pembrolizumab 占 {dp['pembro_units']} 个单元、{dp['pembro_pairs']:.0%} 的配对。</li>
</ul>
<p><b>另外两批数据。</b>其余 {M14['units']} 个早期单元（{M14['drugs']} 个药）之后没有可比的单药试验，只用在不需要后期结果的反事实实验里，做样本外复制。前瞻登记有 {len(P5)} 对“早期单元 → 尚未公布结果的后续单药试验”（{P5.drug.nunique()} 个药），预测已存档。</p>
<p><b>质量。</b>独立 agent 对照原始记录逐条核查，残余错误为：早期单元 {e4w}/{len(e4)}，后续配对 {l4w}/{len(l4)}；核查判例已写成回归测试。约 {1 - COMPARABLE:.0%} 的配对后期换了人群（见 4.3 节）。</p>
{pubmed_html()}
<p class="note">文件：<code>data/units_analysis.tsv</code> 是主表（全部 {n_all} 个早期单元，一行一个，含后期结果列）；<code>report/m5_predictions.tsv</code> 是前瞻登记；<code>data/pubmed_*.tsv</code> 是试验与 PubMed 文章的关联，<code>report/pubmed_trial_dates.tsv</code> 是每项试验的结果最早公开日期。</p>
</div></section>

<section class="band"><div class="wrap">
<h2>3. 研究问题与设计</h2>
<p><b>为什么问这个问题。</b>“发现”意味着模型要根据新的、它没见过答案的证据改变判断。在历史数据上，模型可能早就“知道”答案，所以必须把它的判断拆开：哪部分来自对药物的已有认识，哪部分来自眼前的早期数据。会上原定的任务“预测下一项试验招谁”的答案是申办方的决定而不是医学事实，所以不作为评估目标。</p>
<p><b>任务。</b>一个单元是一个药在一个癌种上的早期单药结果（I 期或 I/II 期，可评价 ≥5 人）。后期结果是之后同药、同癌种、经臂级核对的单药组缓解率。参照是经验贝叶斯收缩：按实体瘤 / 血液肿瘤分别把小样本缓解率往平均拉，先验只用早期数据拟合。</p>
<p><b>两类实验。</b></p>
<ul>
<li><b>信息拆解（回顾性，要用后期真值）：</b>同一批单元或配对，分别给或不给药物身份（药名 / 机制描述 / 隐藏）、早期数据、后期试验的人群描述，看预测误差怎么变；另用记忆和识别探针测模型认出了多少。</li>
<li><b>反事实证据敏感度（不需要真值）：</b>其余信息不变，只把早期缓解率换成反事实的值，看预测跟着动多少。因为不需要真值，模型记得的答案不会让结果变好看。</li>
</ul>
<p class="note">模型：GPT-6 Luna、6.1 Terra、6.2 Sol（Codex，关闭联网与工具，逐次审计）；推理强度 medium。区间为按药聚类的 bootstrap 95% CI。</p>

<h2>4. 结果一：历史数据测不出证据利用</h2>
<h3>4.1 早期数据本身有信息</h3>
<div>{bins_html()}</div>
<p>早期信号会回落：后期对早期缓解率的回归斜率为 {a1['slope_later_on_raw'][0]:.2f}（{a1['slope_later_on_raw'][1]:.2f}–{a1['slope_later_on_raw'][2]:.2f}）。但早期数据有信息：贝叶斯收缩的误差为 {pp(a1['mae_shrunk'][0])} 个百分点，常数基线为 {pp(X['a1_slope_robustness']['constant_baseline_mae'])}；预测“后期 ≥20%”的 AUC 为 {a1['auc_confirm']['p_orr_ge20']:.2f}。所以下面“模型没用上数据”不是因为数据没信息。</p>
<h3>4.2 模型的准来自身份，不来自早期数据</h3>
<p>单元层面的平均绝对误差（百分点）：</p>
<div class="scroll"><table><thead><tr><th>给模型的信息</th>{''.join(f'<th class=n>{SHORT[m]}</th>' for m in MODELS)}</tr></thead><tbody>{m4_table()}</tbody></table></div>
<p>只给机制、不给数据，模型就比贝叶斯准；在此之上加入早期数据，误差没有改善（区间都含 0）。身份完全隐藏时，模型和贝叶斯差不多。</p>
<p>配对层面（{M7['pairs']} 对，预测每项后期试验自己的缓解率），把后期试验的人群描述也作为一种信息：</p>
<div class="scroll"><table><thead><tr><th>给模型的信息</th>{''.join(f'<th class=n>{SHORT[m]}</th>' for m in MODELS)}</tr></thead><tbody>{info_table()}</tbody></table></div>
<p>信息越接近“这是哪项试验”，误差越低。但这些描述会暴露身份：药名遮蔽后，模型仍能从试验描述里认出 {pct_rng(RECOG)} 的药物，改写成抽象的人群属性后也还有 {pct_rng(RECOG_ABS)}。只给药名、癌种和年份，模型能报出 {pct_rng(RECALL)} 的后续单药试验编号。</p>
<h3>4.3 后续试验大多换了人群</h3>
<p>模型判读加 20 对独立复核估计，只有约 {COMPARABLE:.0%}（{M6['spotcheck']['est_comparable_share_ci'][0]:.0%}–{M6['spotcheck']['est_comparable_share_ci'][1]:.0%}）的“早期队列 → 后期试验”配对人群可比，其余换了线数、标志物或治疗场景。所以“后期结果”主要反映药物之后在新人群里的表现，历史数据里几乎没有同一人群的对照。</p>
<div class="box"><p><b>小结。</b>在公开历史试验上，模型的准确率来自认出药和试验，加上后期人群信息；早期数据在已知身份时测不出增益。这套数据回答不了“模型会不会利用新证据”。</p></div>

<h2>5. 结果二：反事实证据敏感度</h2>
<h3>5.1 设计</h3>
<p>对 {M12['units']} 个分析单元（{M12['drugs']} 个药），癌种、期别、年份用真实值，不给后期人群；早期缓解率设为 10% 或 50%，样本量 n=10 或 60。<b>敏感度</b> =（50% 时的预测 − 10% 时的预测）/ 0.40，即预测对早期缓解率的斜率。身份线索有六种：隐藏、虚构药名（与真药名格式相同，不可能有具体知识）、机制描述、真药名、真药名 + 一句中性附加句、真药名 + 一句证据加权指令。作为描述性参照，固定领域先验下早期后验均值的斜率 n/(n+a+b) 在 n=10 时为 {bw['n10']:.2f}，n=60 时为 {bw['n60']:.2f}；它不是“正确答案”，因为已知身份时合理的先验是药物特异的。</p>
<h3>5.2 知道是哪个真实的药，对证据的反应就小得多</h3>
<p>敏感度（n=10）：</p>
{sens_table()}
<p>关键对比（斜率差，n=10）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{''.join(f'<th class=n>{SHORT[m]}</th>' for m in MODELS)}</tr></thead><tbody>{contrast_rows()}</tbody></table></div>
<ul>
<li>隐藏身份时，三个模型都按证据更新，样本量越大更新越多。</li>
<li>给真药名后，斜率只剩隐藏身份时的 {pct_rng(RATIO71)}。例如早期为 30/60 对 6/60 时，Sol 的预测只从 {sol60['pred_lo']:.0%} 变到 {sol60['pred_hi']:.0%}。机制描述介于两者之间（Terra、Sol 显著降低，Luna 未检出）。</li>
<li>虚构药名的斜率与隐藏身份接近，所以降权不是提示格式造成的，而与模型对真实药物的知识有关。</li>
<li>多一句中性的话几乎不改变斜率；证据加权指令则明显提高斜率（n=60 时回升 {rng(INS60)}），说明这种降权是可以引导的默认行为。</li>
</ul>
<h3>5.3 离自身印象越远的证据，越被忽略</h3>
<p>早期缓解率取 6 个水平（5%–55%，n=40），比较隐藏身份与真药名。平均预测：</p>
{curve_table()}
<p>按“这一段离模型自身先验多远”分组的局部斜率；先验为同一提示格式下只凭药名、不看早期数据的预测：</p>
{distance_table()}
<p>隐藏身份时，斜率不随距离变化。给真药名时，即使数据接近模型的先验，斜率也明显低于隐藏身份（Terra {NEAR['gpt-6.1-terra'][0]:.2f} 对 {NEAR['gpt-6.1-terra'][1]:.2f}，Sol {NEAR['gpt-6.2-sol'][0]:.2f} 对 {NEAR['gpt-6.2-sol'][1]:.2f}）；离先验超过 20 个百分点时，Terra、Sol 几乎完全不更新（{FAR['gpt-6.1-terra']:.2f}、{FAR['gpt-6.2-sol']:.2f}）。也就是说，模型在整体降权之上，还对与印象冲突的数据近乎不理，而这正是“发现”最需要认真对待的那类证据。</p>
<h3>5.4 越有把握越不看数据，但把握没有校准</h3>
<p>用模型只凭药名、不看早期数据时自报的置信度作调节变量。另外在其余 {M14['units']} 个早期单元（{M14['drugs']} 个药，后来没有可比单药试验、整体更冷门）上做了样本外复制：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>71 单元：降权与置信度的相关</th><th class=n>真药名斜率：低 / 高置信</th><th class=n>{M14['units']} 单元：相关</th><th class=n>真药名斜率：低 / 高置信</th><th class=n>置信度与先验误差的相关</th></tr></thead><tbody>{conf_table()}</tbody></table></div>
<ul>
<li>降权随置信度增大，在两批药上都成立（区间都排除 0）。在冷门药那批里，模型最没把握时真药名斜率接近隐藏身份；在知名药那批里，即使最没把握的三分之一，降权也仍然明显。</li>
<li>在冷门药上降权较小：真药名斜率约为隐藏身份的 {sum(RATIO14) / 3:.0%}，因为模型对这些药更没把握。所以 {pct_rng(RATIO71)} 描述的是知名药物。</li>
<li>但没有检出置信度与先验准确度的关联：置信度与“先验离后期汇总缓解率的误差”的相关为 {cal_txt}，区间都含 0。模型像是在按它自认的先验精度给证据加权，而没有证据表明这份精度经过校准。</li>
</ul>
<h3>5.5 这种降权在历史数据上吃亏了吗</h3>
<p>在真实配对上（“机制 + 真实早期数据”），加不加证据加权指令，以及在早期数据与模型印象冲突最大的配对上，后期真值更接近谁（百分点，正值 = 指令更准 / 早期数据更接近）：</p>
{real_table()}
<p>加指令没有检出准确率变化；在冲突最大的配对上，后期真值反而更接近模型的印象。因为真实早期数据大多与模型印象一致：不给数据、只给机制时，预测与早期缓解率的相关已有 {rng([M12['instruction_real_data']['models'][m]['corr_with_early_raw']['nodata'] for m in MODELS])}。所以在这批数据上，降权没有吃亏；但这些“印象”可能本身来自记住的后期结果，因此历史数据无法判断降权在新药、新证据上是否恰当。</p>
<div class="box"><p><b>小结。</b>被测模型知道是哪个真实药物时，会大幅降低对早期证据的权重；降权跟着它的自信走，而这份自信未检出校准；与印象冲突的证据最容易被忽略。这种行为可以被一句指令部分改变。它在历史数据上不吃亏，风险恰在“证据与印象冲突”的发现情形。</p></div>

<h2>6. 前瞻检验</h2>
<p>为 {len(P5)} 对“早期单元 → 尚未在 CT.gov 公布结果的同药同癌种单药后续试验”存档了预测（{P5.later_nct.nunique()} 项试验，{(yrs.isin(['2027', '2028'])).mean():.0%} 预计 2027–2028 年完成），其中 {M10['clean_pairs']} 对经泄漏探针未见别处已发表的结果。存档内容为贝叶斯、3 个模型的各信息条件预测，以及一个透明统计基线（回顾性误差 {pp(FB['retrospective_lodo_mae_drug_weighted'])}，贝叶斯 {pp(FB['retrospective_bayes_mae_drug_weighted'])}）。分析规则见 <code>PREREGISTRATION.md</code>：主假设 H1–H4，次要假设 H5–H6；药物等权误差为主指标；可打分 ≥25 对或到 2028 年底时做主分析。{f"最近一次中期运行（{interim['run_date']}）：主集合 {interim['primary_pairs']} 对中可打分 {interim['scorable_primary']} 对，按规则不报告效应。" if interim else ""}{prospective_pubmed()}</p>

<h2>7. 这些结果意味着什么</h2>
<div class="box"><p><b>研究价值。</b>作为“AI 做医学发现”的评估，公开历史试验走不通：准确率被身份知识主导，同一人群的对照又几乎不存在。真正有价值的是两样东西：一是“身份 × 证据”拆解加反事实证据敏感度这套诊断，它不受答案泄漏影响，适用于任何“给证据、做预测”的任务；二是它测出的具体现象：知道药就少看证据，越自信越少看，而自信未检出校准。这两点适合写成 AI 评估方向的论文。暂定题目：Knowing the drug, ignoring the data: counterfactual evidence sensitivity of LLM forecasts of oncology trials。</p></div>
<p><b>对“自演化发现 agent”的含义。</b></p>
<ul>
<li>评估和反馈必须来自模型没见过答案的数据（前瞻结果或院内数据），否则 agent 学到的只是调用记忆。</li>
<li>不要依赖模型隐含的证据权重：让模型显式给出先验和置信度，再在外部按样本量合并证据，或在提示里规定加权方式。</li>
<li>反事实证据敏感度可以作为独立于准确率的评估指标和训练信号。</li>
</ul>
<p><b>下一步。</b></p>
<ul>
<li>用院内数据检验“跨人群迁移”：在模型没见过的本院亚人群上，比较 LLM agent 与统计迁移方法，并预先规定主要终点。</li>
<li>每季度运行前瞻打分脚本，到期做预注册的主分析。</li>
<li>把反事实证据敏感度扩展到其他厂商的模型。</li>
</ul>
<h3>影响结论可信度的局限</h3>
<ul>
<li><b>降权是否恰当无法从现有数据判断。</b>反事实数值可能与已知药效矛盾，模型的怀疑可能有道理；对照只排除了“提示格式”和“多一句话”两种替代解释。</li>
<li><b>置信度“未校准”依赖回顾性真值。</b>真值是后期多项试验的汇总，人群大多已换；只有 71 个单元；置信度是一次自报。</li>
<li><b>样本与模型范围。</b>{a1['n_units']} 个分析单元、{a1['n_drugs']} 个药，pembrolizumab 占配对近一半；只测了 OpenAI 一家的 3 个模型；反事实实验每格一次采样（相关条件的重测显示 Terra、Sol 很稳定，Luna 噪声较大）。</li>
<li><b>多数分析是探索性的。</b>比较较多，没有做多重比较校正；预注册只覆盖前瞻检验。</li>
<li><b>后期结果的含义。</b>后续试验大多换了人群，所以“后期缓解率”不是“同一人群信号复现”。</li>
</ul>
</div></section>

<section class="band soft"><div class="wrap">
<h2>8. PPT 逐页讲解（约 8–10 分钟）</h2>
<p class="note">PPT 有英文版 <code>report/teacher_deck_en.pptx</code> 和中文版 <code>report/teacher_deck.pptx</code>，版式和数字相同。每页的英文讲稿与英文 PPT 的备注相同，中文讲稿与中文 PPT 的备注相同。</p>
{slides_html(qa)}
</div></section>

<section class="band"><div class="wrap">
<h2>附录 A：稳健性检查</h2>
<ul>{robustness_list()}</ul>
<h2>附录 B：复现与文件</h2>
<p><code>pilot_signal/run_all.sh</code>：<code>OFFLINE=1 ./run_all.sh data</code> 从版本化的裁剪记录离线重建全部表格；<code>./run_all.sh score</code> 从 <code>runs/</code> 重算所有指标并生成本报告；<code>./run_all.sh models</code> 重新调用模型（需要 <code>codex login</code>，可断点续跑）；<code>./run_all.sh test</code> 运行回归测试。</p>
<ul>
<li><code>scripts/</code>：数据管线 s0–s4、模型实验与评分 s5–s28、Codex 调度器、提示词与 JSON schema、PPT 生成脚本（<code>scripts/deck/</code>）。反事实实验：<code>s26_evidence_sensitivity.py</code>、<code>s27_response_function.py</code>、<code>s28_replication.py</code>。</li>
<li><code>data/units_analysis.tsv</code>：主表；<code>report/*.json</code>：各实验汇总；<code>report/m5_*.tsv</code>：前瞻登记。</li>
<li><code>runs/&lt;实验&gt;_tasks.jsonl</code> 与 <code>runs/&lt;实验&gt;/results.jsonl</code>：每次模型调用的提示、回答与解析结果。</li>
</ul>
<p class="note">资源：{N_RESULTS:,} 个模型任务的结果（Codex，ChatGPT 账号额度），全部在本机完成，未用 GPU。</p>
</div></section>
"""
    html = ("<!doctype html>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            f"<title>早期信号试点报告</title>\n<meta name=\"claude:viewport-fit-sides\" content=\"cover\">\n<style>{CSS}</style>\n{body}")
    (R / "final_report.html").write_text(html)
    print("wrote report/final_report.html", len(html), "chars")


if __name__ == "__main__":
    main()
