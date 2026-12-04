"""Generate report/final_report.html: the final results, the reasoning behind the design, and slide-by-slide talk notes.
Every number is read from report/*.json|tsv so the page cannot drift from the analysis."""
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "report"
J = lambda name: json.load(open(R / name))
A, M, X, M6, M7, M8 = J("a_summary.json"), J("m_summary.json"), J("s11_extra.json"), J("m6_population.json"), J("m7_population_forecast.json"), J("m8_recognition.json")
S19, S22, S23, S25 = J("s19_review_checks.json"), J("s22_temporal.json"), J("s23_strong_baseline.json"), J("s25_retest.json")
M10, M12, M13, M14, FB = J("m10_leak_summary.json"), J("m12_evidence_sensitivity.json"), J("m13_response_function.json"), J("m14_replication.json"), J("m5_feature_baseline_model.json")
P5 = pd.read_csv(R / "m5_predictions.tsv", sep="\t")
INTERIM = [json.load(open(f)) for f in sorted(R.glob("prospective_scores_*.json"))]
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
    cal_txt = "，".join(f"{SHORT[m]} {c[0]:+.2f}（{c[1]:+.2f}, {c[2]:+.2f}）" for m, c in zip(MODELS, CAL))

    body = f"""
<section class="band top"><div class="wrap">
<p class="meta">个人阅读版 · 数据快照 2026-12-02（ClinicalTrials.gov 当前记录）· GPT-6 Luna / 6.1 Terra / 6.2 Sol，经 Codex CLI 调用</p>
<h1>知道是哪个药，模型就少看证据：LLM 预测早期肿瘤信号的信息来源</h1>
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
<h2>1. 研究问题与设计</h2>
<p><b>为什么问这个问题。</b>“发现”意味着模型要根据新的、它没见过答案的证据改变判断。在历史数据上，模型可能早就“知道”答案，所以必须把它的判断拆开：哪部分来自对药物的已有认识，哪部分来自眼前的早期数据。会上原定的任务“预测下一项试验招谁”的答案是申办方的决定而不是医学事实，所以不作为评估目标。</p>
<p><b>任务。</b>一个单元是一个药在一个癌种上的早期单药结果（I 期或 I/II 期，可评价 ≥5 人）。后期结果是之后同药、同癌种、经臂级核对的单药组缓解率。参照是经验贝叶斯收缩：按实体瘤 / 血液肿瘤分别把小样本缓解率往平均拉，先验只用早期数据拟合。</p>
<div>{funnel_html()}</div>
<p><b>数据质量。</b>独立 agent 对照原始记录逐条核查，残余错误为：早期单元 {e4w}/{len(e4)}，后续配对 {l4w}/{len(l4)}。核查判例已写成回归测试。</p>
<p><b>两类实验。</b></p>
<ul>
<li><b>信息拆解（回顾性，要用后期真值）：</b>同一批单元或配对，分别给或不给药物身份（药名 / 机制描述 / 隐藏）、早期数据、后期试验的人群描述，看预测误差怎么变；另用记忆和识别探针测模型认出了多少。</li>
<li><b>反事实证据敏感度（不需要真值）：</b>其余信息不变，只把早期缓解率换成反事实的值，看预测跟着动多少。因为不需要真值，模型记得的答案不会让结果变好看。</li>
</ul>
<p class="note">模型：GPT-6 Luna、6.1 Terra、6.2 Sol（Codex，关闭联网与工具，逐次审计）；推理强度 medium。区间为按药聚类的 bootstrap 95% CI。</p>

<h2>2. 结果一：历史数据测不出证据利用</h2>
<h3>2.1 早期数据本身有信息</h3>
<div>{bins_html()}</div>
<p>早期信号会回落：后期对早期缓解率的回归斜率为 {a1['slope_later_on_raw'][0]:.2f}（{a1['slope_later_on_raw'][1]:.2f}–{a1['slope_later_on_raw'][2]:.2f}）。但早期数据有信息：贝叶斯收缩的误差为 {pp(a1['mae_shrunk'][0])} 个百分点，常数基线为 {pp(X['a1_slope_robustness']['constant_baseline_mae'])}；预测“后期 ≥20%”的 AUC 为 {a1['auc_confirm']['p_orr_ge20']:.2f}。所以下面“模型没用上数据”不是因为数据没信息。</p>
<h3>2.2 模型的准来自身份，不来自早期数据</h3>
<p>单元层面的平均绝对误差（百分点）：</p>
<div class="scroll"><table><thead><tr><th>给模型的信息</th>{''.join(f'<th class=n>{SHORT[m]}</th>' for m in MODELS)}</tr></thead><tbody>{m4_table()}</tbody></table></div>
<p>只给机制、不给数据，模型就比贝叶斯准；在此之上加入早期数据，误差没有改善（区间都含 0）。身份完全隐藏时，模型和贝叶斯差不多。</p>
<p>配对层面（{M7['pairs']} 对，预测每项后期试验自己的缓解率），把后期试验的人群描述也作为一种信息：</p>
<div class="scroll"><table><thead><tr><th>给模型的信息</th>{''.join(f'<th class=n>{SHORT[m]}</th>' for m in MODELS)}</tr></thead><tbody>{info_table()}</tbody></table></div>
<p>信息越接近“这是哪项试验”，误差越低。但这些描述会暴露身份：药名遮蔽后，模型仍能从试验描述里认出 {pct_rng(RECOG)} 的药物，改写成抽象的人群属性后也还有 {pct_rng(RECOG_ABS)}。只给药名、癌种和年份，模型能报出 {pct_rng(RECALL)} 的后续单药试验编号。</p>
<h3>2.3 后续试验大多换了人群</h3>
<p>模型判读加 20 对独立复核估计，只有约 {COMPARABLE:.0%}（{M6['spotcheck']['est_comparable_share_ci'][0]:.0%}–{M6['spotcheck']['est_comparable_share_ci'][1]:.0%}）的“早期队列 → 后期试验”配对人群可比，其余换了线数、标志物或治疗场景。所以“后期结果”主要反映药物之后在新人群里的表现，历史数据里几乎没有同一人群的对照。</p>
<div class="box"><p><b>小结。</b>在公开历史试验上，模型的准确率来自认出药和试验，加上后期人群信息；早期数据在已知身份时测不出增益。这套数据回答不了“模型会不会利用新证据”。</p></div>

<h2>3. 结果二：反事实证据敏感度</h2>
<h3>3.1 设计</h3>
<p>对 {M12['units']} 个分析单元（{M12['drugs']} 个药），癌种、期别、年份用真实值，不给后期人群；早期缓解率设为 10% 或 50%，样本量 n=10 或 60。<b>敏感度</b> =（50% 时的预测 − 10% 时的预测）/ 0.40，即预测对早期缓解率的斜率。身份线索有六种：隐藏、虚构药名（与真药名格式相同，不可能有具体知识）、机制描述、真药名、真药名 + 一句中性附加句、真药名 + 一句证据加权指令。作为描述性参照，固定领域先验下早期后验均值的斜率 n/(n+a+b) 在 n=10 时为 {bw['n10']:.2f}，n=60 时为 {bw['n60']:.2f}；它不是“正确答案”，因为已知身份时合理的先验是药物特异的。</p>
<h3>3.2 知道是哪个真实的药，对证据的反应就小得多</h3>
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
<h3>3.3 离自身印象越远的证据，越被忽略</h3>
<p>早期缓解率取 6 个水平（5%–55%，n=40），比较隐藏身份与真药名。平均预测：</p>
{curve_table()}
<p>按“这一段离模型自身先验多远”分组的局部斜率；先验为同一提示格式下只凭药名、不看早期数据的预测：</p>
{distance_table()}
<p>隐藏身份时，斜率不随距离变化。给真药名时，即使数据接近模型的先验，斜率也明显低于隐藏身份（Terra {NEAR['gpt-6.1-terra'][0]:.2f} 对 {NEAR['gpt-6.1-terra'][1]:.2f}，Sol {NEAR['gpt-6.2-sol'][0]:.2f} 对 {NEAR['gpt-6.2-sol'][1]:.2f}）；离先验超过 20 个百分点时，Terra、Sol 几乎完全不更新（{FAR['gpt-6.1-terra']:.2f}、{FAR['gpt-6.2-sol']:.2f}）。也就是说，模型在整体降权之上，还对与印象冲突的数据近乎不理，而这正是“发现”最需要认真对待的那类证据。</p>
<h3>3.4 越有把握越不看数据，但把握没有校准</h3>
<p>用模型只凭药名、不看早期数据时自报的置信度作调节变量。另外在其余 {M14['units']} 个早期单元（{M14['drugs']} 个药，后来没有可比单药试验、整体更冷门）上做了样本外复制：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>71 单元：降权与置信度的相关</th><th class=n>真药名斜率：低 / 高置信</th><th class=n>{M14['units']} 单元：相关</th><th class=n>真药名斜率：低 / 高置信</th><th class=n>置信度与先验误差的相关</th></tr></thead><tbody>{conf_table()}</tbody></table></div>
<ul>
<li>降权随置信度增大，在两批药上都成立（区间都排除 0）。在冷门药那批里，模型最没把握时真药名斜率接近隐藏身份；在知名药那批里，即使最没把握的三分之一，降权也仍然明显。</li>
<li>在冷门药上降权较小：真药名斜率约为隐藏身份的 {sum(RATIO14) / 3:.0%}，因为模型对这些药更没把握。所以 {pct_rng(RATIO71)} 描述的是知名药物。</li>
<li>但没有检出置信度与先验准确度的关联：置信度与“先验离后期汇总缓解率的误差”的相关为 {cal_txt}，区间都含 0。模型像是在按它自认的先验精度给证据加权，而没有证据表明这份精度经过校准。</li>
</ul>
<h3>3.5 这种降权在历史数据上吃亏了吗</h3>
<p>在真实配对上（“机制 + 真实早期数据”），加不加证据加权指令，以及在早期数据与模型印象冲突最大的配对上，后期真值更接近谁（百分点，正值 = 指令更准 / 早期数据更接近）：</p>
{real_table()}
<p>加指令没有检出准确率变化；在冲突最大的配对上，后期真值反而更接近模型的印象。因为真实早期数据大多与模型印象一致：不给数据、只给机制时，预测与早期缓解率的相关已有 {rng([M12['instruction_real_data']['models'][m]['corr_with_early_raw']['nodata'] for m in MODELS])}。所以在这批数据上，降权没有吃亏；但这些“印象”可能本身来自记住的后期结果，因此历史数据无法判断降权在新药、新证据上是否恰当。</p>
<div class="box"><p><b>小结。</b>被测模型知道是哪个真实药物时，会大幅降低对早期证据的权重；降权跟着它的自信走，而这份自信未检出校准；与印象冲突的证据最容易被忽略。这种行为可以被一句指令部分改变。它在历史数据上不吃亏，风险恰在“证据与印象冲突”的发现情形。</p></div>

<h2>4. 前瞻检验</h2>
<p>为 {len(P5)} 对“早期单元 → 尚未在 CT.gov 公布结果的同药同癌种单药后续试验”存档了预测（{P5.later_nct.nunique()} 项试验，{(yrs.isin(['2027', '2028'])).mean():.0%} 预计 2027–2028 年完成），其中 {M10['clean_pairs']} 对经泄漏探针未见别处已发表的结果。存档内容为贝叶斯、3 个模型的各信息条件预测，以及一个透明统计基线（回顾性误差 {pp(FB['retrospective_lodo_mae_drug_weighted'])}，贝叶斯 {pp(FB['retrospective_bayes_mae_drug_weighted'])}）。分析规则见 <code>PREREGISTRATION.md</code>：主假设 H1–H4，次要假设 H5–H6；药物等权误差为主指标；可打分 ≥25 对或到 2028 年底时做主分析。{f"最近一次中期运行（{interim['run_date']}）：主集合 {interim['primary_pairs']} 对中可打分 {interim['scorable_primary']} 对，按规则不报告效应。" if interim else ""}</p>

<h2>5. 这些结果意味着什么</h2>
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

<section class="band" style="background:var(--soft)"><div class="wrap">
<h2>6. PPT 逐页讲解（约 8–10 分钟）</h2>
<div class="slide"><h3>第 1 页 · 问题：AI 判断早期肿瘤信号，靠的是证据还是“认识这个药”</h3>
<p><b>讲解思路：</b>先讲动机，再把问题落到可检验的任务上，最后用三个数字预告结论。</p>
<div class="script">郭老师，这次我们问的是一个“发现”的前提：AI 能不能从新的人体数据里学到东西。具体任务是，早期试验里某个癌种看起来有效，后来在专门的单药试验里能不能站住。我们关心的不只是模型准不准，而是它的判断有多少来自早期数据本身。三个数字先放在这：我们拿到 {a1['n_units']} 个核查过的单元；知道药是什么时，加入早期数据的增益约等于 0；在一个不需要答案的反事实实验里，告诉模型真实药名后，它对早期数据的反应只剩隐藏身份时的 {pct_rng(RATIO71)}。</div>
<p class="note">可能被问：“核查过”是什么意思？答：独立 agent 对照原始记录逐条核对，残余错误早期 {e4w}/{len(e4)}、配对 {l4w}/{len(l4)}。</p></div>
<div class="slide"><h3>第 2 页 · 方法：配对，再拆开模型的信息来源</h3>
<p><b>讲解思路：</b>漏斗说明数据从哪来；然后讲两类实验，重点是第二类不需要答案。</p>
<div class="script">数据来自 ClinicalTrials.gov 的结构化结果。1,341 项有缓解类结果的早期试验，按单药和癌种拆成单元，最后有可比后期单药缓解率的是 {a1['n_units']} 个。参照是贝叶斯收缩。我们做了两类实验。第一类是信息拆解：分别给或不给药名、机制、早期数据、后期人群描述，看误差怎么变。第二类是反事实实验：其他都不变，只把早期缓解率换成 10% 或 50%，看预测跟着动多少。第二类不需要后期真值，所以模型记得答案也没用。</div>
<p class="note">可能被问：为什么只用单药？答：联合用药的后期结果无法归因到这个药。</p></div>
<div class="slide"><h3>第 3 页 · 发现一：历史数据里，模型的准来自认出药和试验</h3>
<p><b>讲解思路：</b>先看柱图的顺序，再讲三个限定，结论是回顾性准确率回答不了我们的问题。</p>
<div class="script">柱图是预测后期缓解率的误差，越短越准。什么都不给最差；只给早期数据和贝叶斯差不多；给机制更好；给后期试验的人群描述最好。但这有个问题：人群描述会暴露身份，药名遮掉以后，模型仍能认出 {pct_rng(RECOG)} 的药。已知机制时再加早期数据，误差没有改善。另外，约 {1 - COMPARABLE:.0%} 的后续试验换了人群，历史数据里几乎没有同一人群的对照。所以在历史数据上，我们测不出模型会不会用证据。</div>
<p class="note">可能被问：早期数据是不是本来就没信息？答：有。贝叶斯误差 {pp(a1['mae_shrunk'][0])}，比常数基线 {pp(X['a1_slope_robustness']['constant_baseline_mae'])} 好得多，AUC {a1['auc_confirm']['p_orr_ge20']:.2f}。</p></div>
<div class="slide"><h3>第 4 页 · 发现二：知道是哪个药，模型就少看证据</h3>
<p><b>讲解思路：</b>这是全场最重要的一页。先用左边的例子讲清楚实验怎么做，再用右边柱图说明三个模型都这样，最后讲下面三条：降权幅度、和自信的关系、可以引导。</p>
<div class="script">这一页不需要答案。先看左边的例子：同一个问题问两次，只把早期结果从“60 人里 6 人有效”换成“30 人有效”，其他完全不变。不告诉是什么药时，Sol 的预测是 {EX["blind"]}，跟着数据走；编一个假药名也一样，{EX["fake"]}；告诉它真实药名，只有 {EX["name"]}，不管数据好坏，都停在它对这个药的印象附近。右边柱图把这个比较推广到三个模型和五种身份线索，柱子越高说明越跟着数据走。隐藏身份时，三个模型都会跟着数据走，样本越大走得越多；告诉真实药名，反应只剩隐藏时的 {pct_rng(RATIO71)}；换成虚构药名就不会，说明是因为它认识这个药。再细看两点：一是它越有把握越不看数据，但它的把握和它判断准不准看不出关系；二是数据离它的印象越远，越被忽略，差距超过 20 个百分点时，最强的模型几乎完全不动。这对“发现”是个障碍，因为发现恰恰是证据和印象不一样的时候。好消息是，提示里加一句“按样本量更新”，就能拉回一部分；加一句无关的话几乎没有作用。所以这是 agent 设计里可以控制的。</div>
<p class="note">可能被问：知道药以后少看数据，是不是错的？答：不一定。如果它的认识可靠，少用小样本数据是合理的；在历史数据上这种降权也没有吃亏。但没有检出它的自信与判断准确度的关联，所以要用模型没见过的真值来判断，这正是前瞻登记和院内数据要回答的。</p>
<p class="note">可能被问：冷门药也这样吗？答：在另外 {M14['drugs']} 个冷门药上复制，降权仍在但较小（约剩 {sum(RATIO14) / 3:.0%}），因为模型对这些药更没把握。</p></div>
<div class="slide"><h3>第 5 页 · 结论与下一步</h3>
<p><b>讲解思路：</b>先给结论，再说已经做了的前瞻登记，最后把需要老师判断的三件事说清楚。</p>
<div class="script">结论是：用公开的历史试验，测不出 AI 的发现能力，因为模型的准来自认出药和试验。但不需要答案的反事实实验能测，而且测出了一个具体问题：知道药名后，模型对证据的反应大幅降低，越自信降得越多，而这份自信和判断准不准看不出关系。我们已经为 {len(P5)} 对还没出结果的后续试验存档了预测，规则已预注册，大多 2027 到 2028 年揭晓。想请您判断三件事：第一，能不能用院内数据检验“跨人群迁移”，需要知道病种、年份和 IRB；第二，用后期单药缓解率作为“证实”标准站不站得住；第三，您是否愿意给出专家预测，作为人类基线。</div>
<p class="note">可能被问：这能发表吗？答：作为 AI 评估方向的方法学论文可以，核心是“身份 × 证据”拆解和反事实证据敏感度这套诊断，以及它测出的降权现象；医学结论本身新意有限。</p></div>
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
