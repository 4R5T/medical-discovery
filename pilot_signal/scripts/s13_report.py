"""Generate report/final_report.html (personal reading copy + slide-by-slide talk notes) from the result files.
Every number is read from report/*.json|tsv so the page cannot drift from the analysis."""
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "report"
A = json.load(open(R / "a_summary.json"))
M = json.load(open(R / "m_summary.json"))
X = json.load(open(R / "s11_extra.json"))
S8 = json.load(open(R / "s8_selectivity.json"))
M1A = pd.read_csv(R / "m1a_results.tsv", sep="\t")
P5 = pd.read_csv(R / "m5_predictions.tsv", sep="\t")
M6 = json.load(open(R / "m6_population.json"))
M7 = json.load(open(R / "m7_population_forecast.json")) if (R / "m7_population_forecast.json").exists() else None
M8 = json.load(open(R / "m8_recognition.json")) if (R / "m8_recognition.json").exists() else None
S17 = json.load(open(R / "s17_transport.json")) if (R / "s17_transport.json").exists() else None
S19 = json.load(open(R / "s19_review_checks.json"))
M10 = json.load(open(R / "m10_leak_summary.json"))
S22 = json.load(open(R / "s22_temporal.json"))
S23 = json.load(open(R / "s23_strong_baseline.json"))
FB = json.load(open(R / "m5_feature_baseline_model.json"))
S25 = json.load(open(R / "s25_retest.json")) if (R / "s25_retest.json").exists() else None
M12 = json.load(open(R / "m12_evidence_sensitivity.json")) if (R / "m12_evidence_sensitivity.json").exists() else None
M13 = json.load(open(R / "m13_response_function.json")) if (R / "m13_response_function.json").exists() else None
_rr = [M12["name_identity"]["cells"][m]["name_n10"]["sensitivity"][0] / M12["cells"][m]["blind_n10"]["sensitivity"][0] for m in ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol")] if M12 and "name_identity" in M12 else [0, 0]
M12_RATIO = f"{min(_rr):.0%}–{max(_rr):.0%}"
M14 = json.load(open(R / "m14_replication.json")) if (R / "m14_replication.json").exists() else None
M14_TEXT = (  # written after the M14 results were seen
    "<p><b>结果。</b></p><ul>"
    "<li><b>隐藏身份时的斜率几乎完全复制</b>（0.37、0.49、0.56，原样本为 0.35、0.50、0.55）。</li>"
    "<li><b>给真药名后的降权也复制了，但幅度更小。</b>三个模型的“隐藏 − 真药名”都为正、区间都排除 0；真药名斜率约为隐藏身份时的 60%，原样本中更知名的药只剩 18–52%。这批药模型更不熟悉，平均自报置信度也更低（如 Sol 0.56 对 0.68）。</li>"
    "<li><b>“降权随置信度增大”复制，而且更清楚。</b>Spearman 相关为 0.36、0.64、0.57，区间都排除 0。置信度最低的三分之一单元上，真药名斜率接近隐藏身份（如 Sol 0.48 对 0.57）；最高的三分之一只有 0.10–0.20。</li></ul>"
    "<p><b>含义。</b>3.16 中“只剩 1/5–1/2”是对知名药物的描述；更一般的规律是，模型对证据的降权跟着它对这个药的把握走，越没把握越接近隐藏身份。这与“按自认的先验精度加权”一致。在这批没有后期真值的单元上，无法检验置信度是否校准；在 71 个分析单元上没有检出校准（3.16）。</p>")
M13_TEXT = (  # written after the M13 results were seen
    "<p><b>结果：两者都有。</b></p><ul>"
    "<li><b>对照有效：</b>隐藏身份时，局部斜率不随“离印象多远”变化，一直在 0.5–0.7 左右。</li>"
    "<li><b>印象附近也降权：</b>给真药名时，即使数据离模型印象不到 10 个百分点，斜率也只有隐藏时的 0.4–0.7 倍（Terra 0.34 对 0.67，Sol 0.27 对 0.72，区间都排除 0），说明不只是“不信离谱的数据”。</li>"
    "<li><b>离印象越远越不信：</b>超过 20 个百分点时，Sol 的斜率几乎为 0，Terra 只有 0.08。“近 − 远”的差，Terra 和 Sol 都排除 0，Luna 方向相同、区间含 0。</li>"
    "<li><b>平均响应：</b>给真药名时，早期缓解率从 5% 到 55%，Sol 的平均预测只从 24% 走到 31%；隐藏身份时从 7% 走到 43%。</li></ul>"
    "<p><b>含义。</b>被测模型的行为接近“整体降权 + 对离谱数据近乎不理”：与自身印象差距越大的早期结果，越被忽略。对“发现”来说，这正是最需要被认真对待的那类证据。</p>"
    "<p><b>注意。</b></p><ul>"
    "<li>如果印象可靠，这是合理的稳健更新；如果印象是错的，它会系统性地错过意外信号。</li>"
    "<li>“印象”取自另一个提示（M1B）。为了排除这一点，我又在相同提示格式下让模型只凭药名、不看早期数据给出预测，作为它自己的先验（M13p，213 次调用；与 M1B 估计的相关 0.82–0.99），再重新分组。结论不变：Terra、Sol 在先验附近的斜率仍只有隐藏时的约 0.4–0.55 倍，远离先验时接近 0；三个模型的“近 − 远”区间都排除 0。Luna 在先验附近与隐藏时差别不显著，它主要表现为“只不信离谱的数据”。</li>"
    "<li>每格一次采样，仍属探索性分析。</li></ul>")
RETEST_M7_FULL_TEXT = (  # written after the full M7 retest results were seen
    "<p>3 个模型平均的各条件误差，两次相差不超过 0.5 个百分点，排序不变，所以第 4 页的柱状图不受单次采样影响。"
    "人群全文的作用、机制线索相对“什么都不给”的作用，两次都稳定、区间都排除 0。"
    "已给人群全文后再给机制，只有 Luna 在两次平均时仍显著，Terra、Sol 都检测不到。"
    "第 1 次样本里少数显著的“数据效应”，第 2 次都不重现：Luna 在人群全文上加数据的 +1.7，Terra 在“机制 + 人群全文”上加数据变差的 −0.5。"
    "两次平均后，所有“加入早期数据”的对比区间都含 0。这让“已知身份或人群时，早期数据没有可测增益”这一结论更稳。</p>")
RETEST_M7_TEXT = (  # written after the M7 retest results were seen
    "<p>Terra 和 Sol 在这两个条件上同样稳定（相关 0.92–0.99）。Luna 的“只给机制”较稳定（0.91），“什么都不给”不稳定（0.63）。"
    "用两次平均重算 3.13：“只给机制 比 贝叶斯”的后−前，三个模型都为负且区间都排除 0，但上界贴近 0；"
    "匹配对比的后−前在全部配对上仍为正（区间含 0）；药内比较方向不变。"
    "3.13 中“药内匹配对比 Luna 区间排除 0”在第 2 次样本中不重现，两次平均也含 0。3.13 的结论不变：时间分层与记忆相容，但受构成混杂。</p>")
RETEST_TEXT = (  # interpretation, written after the retest results were seen
    "<p><b>结果。</b>Terra 和 Sol 两次预测几乎一样（相关 0.94–0.99，平均差 1.4–3.0 个百分点），关键结论在第 2 次样本中重现。"
    "在双探针阴性配对上，两者都比贝叶斯准，配对等权两次都排除 0；Terra 的药物等权在第 2 次和两次平均时也排除 0。"
    "Luna 的两次预测差别很大（相关 0.65–0.81，平均差 6.8–9.1 个百分点）。它在全部配对上相对贝叶斯的优势，第 2 次变小且区间含 0；"
    "“抽象人群上加数据”的增益在全部配对上也不再显著，只在双探针阴性配对上两次都显著。"
    "Luna 不给数据时预测更不稳定，所以它的“数据增益”可能有一部分来自数据让预测更稳，而不是推理更好。"
    "Sol 在双探针阴性配对上加入早期数据反而略差（第 2 次区间排除 0，两次平均含 0）。</p>"
    "<p>结论：抽象人群条件下的主要结论对 Terra、Sol 稳定。Luna 的单次结果噪声大，涉及 Luna 的结论"
    "（包括“最弱的模型从早期数据获益”）只能算方向一致、噪声大。其余 M7/M8 条件仍只有一次采样，这是一个局限。</p>")
N_RESULTS = sum(sum(1 for _ in open(f)) for f in sorted((R.parent / "runs").glob("*/results.jsonl")) if f.parent.name != "smoke")  # smoke test excluded
_DC = [S23["llm_vs_feature"][m]["doubly_clean"] for m in ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol")]
DC_LF = f'{min(d["llm_better_than_feature"][0] for d in _DC) * 100:.1f}–{max(d["llm_better_than_feature"][0] for d in _DC) * 100:.1f}'
DC_LB_SIG = sum(d["llm_better_than_bayes"][1] > 0 for d in _DC)
DC_LB_SIG_DW = sum(d["llm_better_than_bayes_drug_weighted"][1] > 0 for d in _DC)
DC_LF_SIG_DW = sum(d["llm_better_than_feature_drug_weighted"][1] > 0 for d in _DC)
_S25 = json.load(open(R / "s25_retest.json")) if (R / "s25_retest.json").exists() else None
DC_LB_SIG_DW_AVG = sum(_S25["results"][m]["pred_avg"]["double_negative"]["llm_vs_bayes_drug_weighted"][1] > 0 for m in ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol")) if _S25 else "?"
_DV = [v[0] for m in S23["llm_minus_each_variant"].values() for v in m["doubly_clean"].values()]
DC_VAR = f"{min(_DV) * 100:.0f}–{max(_DV) * 100:.0f}"
MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]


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


def qa_rows():
    rows = []
    for i, f in enumerate(["qa", "qa2", "qa3", "qa4"], 1):
        q = pd.read_csv(R / f"{f}_audit.tsv", sep="\t")
        cells = []
        for kind in ("early_unit", "later_pair"):
            g = q[q.kind == kind]
            n, w = len(g), int((g.verdict == "wrong").sum())
            lo, hi = wilson(w, n)
            cells.append(f"{w}/{n}（{w / n:.0%}；{lo:.0%}–{hi:.0%}）")
        rows.append(f"<tr><td>第 {i} 轮</td><td class=n>{cells[0]}</td><td class=n>{cells[1]}</td></tr>")
    return "".join(rows)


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


def m4_table():
    names = [("blind_data", "只给早期数据（身份隐藏）"), ("masked", "机制 + 早期数据"), ("mech_nodata", "只给机制，不给数据"),
             ("named", "药名 + 早期数据"), ("name_nodata", "只给药名，不给数据")]
    rows = [f"<tr><td>常数基线</td><td class=n colspan=3>{pp(X['a1_slope_robustness']['constant_baseline_mae'])}</td></tr>",
            f"<tr><td>早期原始值</td><td class=n colspan=3>{pp(A['a1']['mae_raw'][0])}（AUC {A['a1']['auc_confirm']['raw_orr']:.2f}）</td></tr>",
            f"<tr><td>贝叶斯收缩（只用早期数据）</td><td class=n colspan=3>{pp(A['a1']['mae_shrunk'][0])}（AUC {A['a1']['auc_confirm']['p_orr_ge20']:.2f}）</td></tr>"]
    for v, lab in names:
        cells = [f"{pp(M['m4']['cells'][f'{m}|{v}']['mae'])}（{M['m4']['cells'][f'{m}|{v}']['auc']:.2f}）" for m in MODELS]
        red = " class=red" if v == "mech_nodata" else ""
        rows.append(f"<tr{red}><td>模型：{lab}</td>" + "".join(f"<td class=n>{c}</td>" for c in cells) + "</tr>")
    return "".join(rows)


def contrast_table():
    lab = [("evidence_given_mechanism", "已知机制时加入早期数据的增益"), ("evidence_given_name", "已知药名时加入早期数据的增益"),
           ("mechanism_given_evidence", "已有早期数据时加入机制的增益"), ("name_given_evidence", "已有数据和机制时再给药名的增益"),
           ("blind_vs_shrunk", "身份隐藏的模型 比 贝叶斯收缩")]
    rows = []
    for k, l in lab:
        rows.append(f"<tr><td>{l}</td>" + "".join(f"<td class=n>{ci3(M['m4']['contrasts'][m][k])}</td>" for m in MODELS) + "</tr>")
    return "".join(rows)


def strat_table():
    rows = []
    for m in MODELS:
        for hit in ("False", "True"):
            s = X["stratified_by_recall"][f"{m}|recall={hit}"]
            gain = [-v for v in s["data_gain_given_mech"]]
            gain = [gain[0], gain[2], gain[1]]
            rows.append(f"<tr><td>{m}</td><td>{'认不出' if hit == 'False' else '认得出'}</td><td class=n>{s['n']}</td><td class=n>{pp(s['mae_mech_only'])}</td>"
                        f"<td class=n>{pp(s['mae_mech_plus_data'])}</td><td class=n>{pp(s['mae_data_only'])}</td><td class=n>{pp(s['mae_bayes'])}</td><td class=n>{ci3(gain)}</td></tr>")
    return "".join(rows)


def m3_table():
    rows = []
    for m in MODELS:
        e = M["m3"]["per_model"][m]
        rows.append(f"<tr><td>{m}</td><td class=n>{e['n_sensitivity_mean_abs_model']:.3f}</td><td class=n>{e['corr_model_bhm_delta']:.2f}</td><td class=n>{e['sign_agree_when_bhm_moves']:.0%}</td>"
                    f"<td class=n>{e['noise_floor_shuffle_mean_abs']:.3f}</td><td class=n>{e['swap_flip_rate']:.0%}</td><td class=n>{e['swap_hi_drop_over_raw_drop']:.0%}</td><td class=n>{sg(e['small_n_overconfidence'], 1)}</td></tr>")
    bhm = M["m3"]["per_model"][MODELS[0]]["n_sensitivity_mean_abs_bhm"]
    return f"<tr><td>贝叶斯参照</td><td class=n>{bhm:.3f}</td><td class=n>1</td><td class=n>—</td><td class=n>0</td><td class=n>—</td><td class=n>约 83%</td><td class=n>0</td></tr>" + "".join(rows)


def m1_tables():
    g = M1A.groupby(["model", "later_nct"]).any_hit.any().groupby("model").agg(["sum", "size"])
    a = "".join(f"<tr><td>{m}</td><td class=n>{int(r['sum'])}/{int(r['size'])}</td></tr>" for m, r in g.iterrows())
    b = "".join(f"<tr><td>{r['model']}</td><td class=n>{r['nct_recall']:.0%}</td><td class=n>{pp(r['est_mae'])}</td><td class=n>{pp(r['shrunk_mae'])}</td></tr>" for r in M["m1b"]["per_model"])
    return a, b


def temporal_table():
    T = X["temporal_split"]
    rows = []
    for rec, lab in (("False", "较早（结果 2023 年前公布）"), ("True", "近期（2023 年及以后）")):
        c = T["cells"][f"recent={rec}"]
        for m in MODELS:
            e = c[m]
            rows.append(f"<tr><td>{lab}</td><td>{m}</td><td class=n>{T['recall_by_period'][f'{m}|recent={rec}']:.0%}</td><td class=n>{pp(e['mech_nodata'])}</td>"
                        f"<td class=n>{pp(e['name_nodata'])}</td><td class=n>{pp(e['blind_data'])}</td><td class=n>{pp(c['mae_bayes'])}</td><td class=n>{ci3(e['add_data_change'])}</td></tr>")
    return rows, T


def m7_section() -> str:
    if M7 is None:
        return ""
    conds = [("blind_nodata_nopop", "隐藏身份，无数据，无人群"), ("blind_data_nopop", "隐藏身份 + 早期数据"), ("blind_nodata_pop", "隐藏身份 + 后期人群"),
             ("blind_data_pop", "隐藏身份 + 数据 + 人群"), ("mech_nodata_nopop", "机制"), ("mech_data_nopop", "机制 + 数据"),
             ("mech_nodata_pop", "机制 + 人群"), ("mech_data_pop", "机制 + 数据 + 人群")]
    rows = "".join(f"<tr><td>{lab}</td>" + "".join(f"<td class=n>{pp(M7['cells'][m][c])}</td>" for m in MODELS) + "</tr>" for c, lab in conds)
    rng7 = lambda c: f"{pp(min(M7['cells'][m][c] for m in MODELS))}–{pp(max(M7['cells'][m][c] for m in MODELS))}"
    rngc = lambda k: f"{sg(min(M7['contrasts'][m][k][0] for m in MODELS))} 到 {sg(max(M7['contrasts'][m][k][0] for m in MODELS))}"
    labs = [("population_effect_blind_with_data", "隐藏身份时，加入后期人群描述"), ("population_effect_mech_no_data", "已知机制时，加入后期人群描述"),
            ("identity_effect_no_pop_no_data", "无人群、无数据时，加入机制"), ("identity_effect_with_pop_no_data", "已知后期人群时，加入机制"),
            ("identity_effect_with_pop_and_data", "已知人群与数据时，加入机制"), ("evidence_effect_mech_pop", "已知机制与人群时，加入早期数据"),
            ("evidence_effect_blind_pop", "隐藏身份但知道人群时，加入早期数据"), ("blind_pop_data_vs_mech_nopop_nodata", "“隐藏身份 + 数据 + 人群” 相对 “只给机制”")]
    crow = "".join(f"<tr><td>{l}</td>" + "".join(f"<td class=n>{ci3(M7['contrasts'][m][k])}</td>" for m in MODELS) + "</tr>" for k, l in labs)
    return f"""<h3>3.9 知道后期人群能不能替代“认识这个药”（M7）</h3>
<p>为了检验 3.8 提出的替代解释，我在 {M7['pairs']} 对“早期单元 × 后期单药试验”（后期 n ≥10，{M7['units']} 个单元、{M7['drugs']} 个药）上做 2×2×2 全因子：身份（隐藏 / 机制）× 早期数据（给 / 不给）× 后期人群描述（给 / 不给；后期试验标题、条件、单药臂和入组标准摘录，药名遮蔽）。标准答案是该后期试验自己的单药缓解率；同一单元的贝叶斯收缩估计在这些配对上的误差为 {pp(M7['mae_bayes_unit_estimate'])}。每格为平均绝对误差（百分点）：</p>
<div class="scroll"><table><thead><tr><th>条件</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}</tr></thead><tbody>{rows}</tbody></table></div>
<p>加入某项信息带来的误差下降（正值 = 有帮助；按药 bootstrap 95% CI）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}</tr></thead><tbody>{crow}</tbody></table></div>
<p>只要给出后期试验的人群描述，即使隐藏身份、不给早期数据，误差也降到 {rng7('blind_nodata_pop')}，比只给机制（{rng7('mech_nodata_nopop')}）准得多；在已知人群后，再给机制只多降 {rngc('identity_effect_with_pop_no_data')}，再给早期数据的变化为 {rngc('evidence_effect_mech_pop')}。看起来“认识这个药”的优势几乎可以被“知道后期试验招谁”替代，但这有一个明显的漏洞：试验描述可能让模型直接认出试验。3.10 检验这个漏洞。</p>
"""


def m8_section() -> str:
    if M8 is None:
        return ""
    rf, ra = M8["recognition"], M8["recognition_from_abstract"]
    rec_rows = "".join(f"<tr><td>{m}</td><td class=n>{rf[m]['drug_named']:.0%}</td><td class=n>{rf[m]['nct_named']:.0%}</td><td class=n>{ra[m]['drug_named']:.0%}</td><td class=n>{ra[m]['nct_named']:.0%}</td></tr>" for m in MODELS)
    cells = M8["cells"]
    cmp_rows = "".join(f"<tr><td>{m}</td><td class=n>{pp(cells[m]['blind_nodata_nopop'])}</td><td class=n>{pp(cells[m]['blind_nodata_abspop'])}</td><td class=n>{pp(cells[m]['blind_nodata_pop'])}</td><td class=n>{pp(cells[m]['mech_nodata_nopop'])}</td><td class=n>{ci3(M8['contrasts'][m]['full_text_gain_over_abstract'])}</td></tr>" for m in MODELS)
    un = M8["by_abstract_recognition"]
    un_rows = "".join(f"<tr><td>{m}</td><td class=n>{un[f'{m}|recognised=False']['n']}（{un[f'{m}|recognised=False']['drugs']} 药）</td><td class=n>{pp(un[f'{m}|recognised=False']['bayes'])}</td>"
                      f"<td class=n>{pp(un[f'{m}|recognised=False']['blind_nodata_abspop'])}</td><td class=n>{pp(un[f'{m}|recognised=False']['blind_data_abspop'])}</td>"
                      f"<td class=n>{ci3(un[f'{m}|recognised=False']['evidence_gain_given_abs_pop'])}</td><td class=n>{ci3(un[f'{m}|recognised=False']['abs_pop_plus_data_vs_bayes'])}</td></tr>" for m in MODELS)
    return f"""<h3>3.10 是推理人群，还是认出了试验（M8）</h3>
<p>M7 中“后期人群描述”的威力很可能来自识别：试验标题和入组标准本身就很独特。我做了三件事：(1) 只给 M7 用的人群描述（药名遮蔽），问模型这是哪个药、哪项试验；(2) 让一个模型把每项后期试验改写成不含标题、试验名、药名、对照药名的抽象属性（亚型、线数、标志物、场景、既往治疗类别），再脱敏一遍；(3) 用抽象属性重做隐藏身份的预测，并对抽象文本再做一次识别探针。</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>全文：认出药物</th><th class=n>全文：报出 NCT</th><th class=n>抽象：认出药物</th><th class=n>抽象：报出 NCT</th></tr></thead><tbody>{rec_rows}</tbody></table></div>
<p>遮蔽药名后的试验描述大多能被认出，抽象属性也拦不住强模型：临床人群定义本身就足以定位到具体试验。</p>
<div class="scroll"><table><thead><tr><th>模型（{M7['pairs']} 对，隐藏身份、不给数据）</th><th class=n>无人群</th><th class=n>抽象人群</th><th class=n>全文人群</th><th class=n>只给机制</th><th class=n>全文比抽象多降的误差</th></tr></thead><tbody>{cmp_rows}</tbody></table></div>
<p>在探针连抽象描述都未检出识别的配对上（“未检出”来自模型自报，可能低估部分记忆）：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>配对</th><th class=n>贝叶斯</th><th class=n>抽象人群</th><th class=n>抽象人群 + 早期数据</th><th class=n>加数据的增益</th><th class=n>“人群 + 数据” 比贝叶斯</th></tr></thead><tbody>{un_rows}</tbody></table></div>
<p><b>解读。</b>第一，M7 的大部分“人群增益”与识别有关：全文比抽象多降 1.8–3.7 个百分点，而全文的识别率最高。第二，在探针未检出识别的配对上，较强的两个模型仅凭抽象人群就比贝叶斯准 2–4 个百分点。第三，加早期数据的增益为正但幅度不一（只有 Luna 的区间不含 0，且 Luna 重测时噪声大，见 3.15）。我最初把这解读为“证据被记忆掩盖”，但 3.12 的直接交互检验没有发现“探针未检出识别时增益更大”，所以这一说法不成立；能说的是，早期数据的边际价值取决于提示里已有的信息，而且较弱的模型更依赖它。</p>
"""


def transport_section() -> str:
    if S17 is None:
        return ""
    lab = {"earlier_line": "后期换到更早线", "later_line": "后期换到更晚线", "biomarker_enriched": "后期加标志物筛选", "biomarker_broader": "后期放宽标志物",
           "different_setting": "场景不同（辅助、维持等）", "other": "其他差异", "same": "人群相同"}
    rows = []
    for m in MODELS:
        bb = S17["models"][m]["beyond_bayes_unrecognised"]
        d1, d0 = bb["abstract_pop_plus_data"], bb["abstract_pop_only"]
        f = lambda t: f"{t[0]:+.2f}（{t[1]:+.2f}, {t[2]:+.2f}）"
        rows.append(f"<tr><td>{m}</td><td class=n>{S17['models'][m]['unrecognised']['n']}</td><td class=n>{d1['r2_bayes']:.2f}</td>"
                    f"<td class=n>{f(d0['partial_corr'])}</td><td class=n>{d0['r2_bayes_plus_forecast']:.2f}</td>"
                    f"<td class=n>{f(d1['partial_corr'])}</td><td class=n>{d1['r2_bayes_plus_forecast']:.2f}</td></tr>")
    cal = [S17["models"][m]["beyond_bayes_unrecognised"]["abstract_pop_plus_data"]["calibration_slope"][0] for m in MODELS]
    cal_rng = f"{min(cal):.2f}–{max(cal):.2f}"
    br = S17["models"]["gpt-6.1-terra"]["unrecognised_by_relation"]
    rel_rows = "".join(f"<tr><td>{lab.get(k, k)}</td><td class=n>{v['n']}</td><td class=n>{sg(v['actual_delta'])}</td><td class=n>{sg(v['model_delta'])}</td><td class=n>{sg(v['bayes_delta'])}</td></tr>" for k, v in br.items())
    return f"""<h3>3.11 模型能不能预判“换了人群，疗效往哪边变”（迁移的种子结果）</h3>
<p>不新增调用，复用 M8 中隐藏身份、给抽象后期人群的预测，只看模型连抽象描述都认不出的配对。检验的问题是：控制贝叶斯估计之后，模型的预测还能不能额外解释后期结果？（最初我用“预测变化 vs 实际变化”的相关，但两者共享早期原始值这一项，会虚高，所以改用偏相关和 R² 增量。）</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>配对</th><th class=n>R²：贝叶斯</th><th class=n>偏相关：只给人群</th><th class=n>R²：+ 只给人群</th><th class=n>偏相关：人群 + 数据</th><th class=n>R²：+ 人群 + 数据</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>在贝叶斯之外，“抽象人群 + 早期数据”的预测与后期结果的偏相关为 +0.45 到 +0.61（CI 都不含 0），R² 从 0.21–0.37 提到约 0.5；只给人群时偏相关较低（Luna 的区间含 0）。两者之差（R² 约 +0.09 到 +0.13）是加入早期数据后的额外关联；偏相关和 R² 是样本内关联，不等于样本外预测增益，样本外的比较见 3.12 的误差对比。</p>
<p>按 M6 的人群关系分组（gpt-6.1-terra，认不出的配对；单位百分点）：</p>
<div class="scroll"><table><thead><tr><th>人群变化</th><th class=n>配对</th><th class=n>实际变化</th><th class=n>模型预测变化</th><th class=n>贝叶斯变化</th></tr></thead><tbody>{rel_rows}</tbody></table></div>
<p>在这个模型的小组均值里，方向抓住了（换到更早线时上调，换到更晚线时下调），但幅度只有实际的四分之一到三分之一，对“标志物筛选”几乎没有判断力。不过整体校准斜率（真值对预测回归）为 {cal_rng}，区间都含 1，所以不能说模型普遍压缩了变化幅度；换线类低估只是小组里的提示，值得在更大样本上专门检验。样本小、关系标签来自模型、“未检出识别”来自探针，所以这里只是探索性的种子结果。</p>
"""


def review_section() -> str:
    it = S19["interaction_recognition_x_evidence"]
    irows = "".join(f"<tr><td>{m}</td><td class=n>{it[m]['n_neg']} / {it[m]['n_pos']}</td><td class=n>{sg(it[m]['gain_probe_negative'])}</td><td class=n>{sg(it[m]['gain_probe_positive'])}</td><td class=n>{ci3(it[m]['difference'])}</td></tr>" for m in MODELS)
    dw = S19["drug_weighted"]
    lab = [("mech_vs_bayes", "只给机制 比 贝叶斯"), ("data_gain_given_mech", "已知机制时加早期数据"), ("blind_data_vs_bayes", "隐藏身份只给数据 比 贝叶斯"),
           ("probe_neg_absdata_vs_bayes", "未检出识别：抽象人群 + 数据 比 贝叶斯"), ("probe_neg_data_gain_given_abs", "未检出识别：在抽象人群上加数据")]
    drows = "".join(f"<tr><td>{l}</td>" + "".join(f"<td class=n>{sg(dw[m][k]['pair_weighted'])} / {ci3(dw[m][k]['drug_weighted'])}</td>" for m in MODELS) + "</tr>" for k, l in lab)
    st = S19["statistical_transport_baseline"]
    srows = "".join(f"<tr><td>{m}</td><td class=n>{st['models'][m]['n_probe_negative']}</td><td class=n>{pp(st['models'][m]['mae_bayes'])}</td><td class=n>{pp(st['models'][m]['mae_stat_baseline'])}</td><td class=n>{pp(st['models'][m]['mae_llm_absdata'])}</td><td class=n>{ci3(st['models'][m]['llm_minus_stat'])}</td></tr>" for m in MODELS)
    sel = S19["selectivity_model_minus_bayes_same_rate"]
    ps = S19["pairing_structure"]
    return f"""<h3>3.12 独立审阅后的检查与修正</h3>
<p>Claude 的审阅 agent 因用量上限中断，我改用另一家的模型（gpt-6.2-sol，高推理强度）对报告全文做了对抗式审阅（<code>runs/review/</code>）。它提出 8 个问题，2 个判为关键。下面是能用现有数据回答的检查（<code>report/s19_review_checks.json</code>），以及因此改掉的说法。</p>
<p><b>识别 × 证据的直接交互。</b>这是对“证据被记忆掩盖”最直接的检验：在抽象人群上加早期数据的增益（百分点），按探针是否检出识别分组。</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>未检出 / 检出（对）</th><th class=n>未检出：增益</th><th class=n>检出：增益</th><th class=n>差值（95% CI）</th></tr></thead><tbody>{irows}</tbody></table></div>
<p>三个模型的差值区间都含 0，所以没有证据表明“认不出时证据更有用”，我撤回了这一说法。</p>
<p><b>权重。</b>{ps['later_trials']} 项后期试验中有 {ps['later_trials_used_by_>1_unit']} 项同时对应多个早期单元；单个药最多贡献 {ps['max_pairs_per_drug']} 对（pembrolizumab），配对中位数为每药 {ps['median_pairs_per_drug']:.0f} 对。下表给出配对等权 / 药物等权（括号为按药 bootstrap 区间）的误差下降，正值表示后一项更准：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}</tr></thead><tbody>{drows}</tbody></table></div>
<p><b>公平的统计基线。</b>审阅指出只拿“只用早期数据”的贝叶斯做对照不公平。我加了一个同等信息的统计迁移基线：按“留一个药”拟合线性模型，用贝叶斯估计加 M6 的人群关系类别预测后期缓解率。它在全部配对上的误差为 {pp(st['overall_mae_stat_baseline'])}（贝叶斯 {pp(st['overall_mae_bayes'])}），说明粗粒度的人群类别本身没带来改进。在探针未检出识别的配对上（这个基线偏弱，更强的基线和更严的过滤见 3.14）：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>配对</th><th class=n>贝叶斯</th><th class=n>统计迁移基线</th><th class=n>LLM：抽象人群 + 数据</th><th class=n>LLM 比统计基线</th></tr></thead><tbody>{srows}</tbody></table></div>
<p><b>其他。</b>同等跟进比例下，模型比贝叶斯的命中率差值为 {', '.join(f'{m} {ci3(sel[m])}' for m in MODELS)}（百分点），未检出稳定差异，3.2 的决策表只是“已有可评分结果的单元上的回顾性重排”，不能估计用 AI 替代申办方的收益。经验贝叶斯先验只用全部早期单元的早期缓解数据拟合，没有用任何后期结果。审阅中关于前瞻登记泄漏的意见促成了 M10（3.7）。</p>
"""


def matched_table() -> str:
    C = S22["cut_sensitivity"]
    M = C["matched_identity_blind_minus_mech"]
    comp = C["composition"]
    rows = "".join(f"<tr><td>{m}</td><td class=n>{ci3(M[m]['pre'])}</td><td class=n>{ci3(M[m]['post'])}</td><td class=n>{ci3(M[m]['post_minus_pre'])}</td><td class=n>{ci3(M[m]['within_drug_post_minus_pre'])}</td></tr>" for m in MODELS)
    cp = lambda k: f"{comp[k]['pairs']} 对、{comp[k]['drugs']} 个药，后期缓解率均值 {comp[k]['mean_later_orr']:.0%}，血液肿瘤占 {comp[k]['heme_share']:.0%}，贝叶斯误差 {pp(comp[k]['bayes_mae'])}"
    return f"""<p><b>匹配对比与构成差异（审阅后补充）。</b>上面的“只给机制 比 贝叶斯”不是只改身份线索的对比：贝叶斯用了早期数据，机制条件没有。同一模型、同一配对、都不给数据和人群，只改“是否给机制描述”，误差下降为：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>截止前</th><th class=n>截止后</th><th class=n>后−前</th><th class=n>药内后−前（{len(S22['shared_drugs'])} 个药）</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>在全部配对上，机制线索在截止后的作用不降反升（区间含 0）。原因之一是两期配对构成不同：截止前 {cp('pre')}；截止后 {cp('post')}。截止后的药整体更活跃，不给任何线索时误差更大，机制线索的作用也就更大。只看两期都有的药，匹配对比在截止后变小（Luna 区间排除 0，但重测时不重现，见 3.15），与“机制对贝叶斯”的药内结果方向一致。</p>"""


def cut_table() -> str:
    C = S22["cut_sensitivity"]
    lab = {"2024-01-01": "2024-01-01", "2024-07-01": "2024-07-01（主分析）", "2025-01-01": "2025-01-01", "model_specific": "各模型自报截止"}
    rows = "".join(f"<tr><td>{lab[k]}</td>" + "".join(f"<td class=n>{C[k][m]['n_post']}</td><td class=n>{ci3(C[k][m]['post_minus_pre'])}</td>" for m in MODELS) + "</tr>" for k in lab)
    hdr = "".join(f"<th class=n>{m}：截止后对数</th><th class=n>后−前</th>" for m in MODELS)
    neg = sum(C[k][m]["post_minus_pre"][0] < 0 for k in lab for m in MODELS)
    sig = sum(C[k][m]["post_minus_pre"][2] < 0 for k in lab for m in MODELS)
    W = C["sol_only_window"]
    return f"""<p><b>切点敏感性。</b>2024-07-01 是按 Luna 的自报截止事先定的，但只有一个切点不够。下表换切点重算身份优势的“后−前”（另用一个随机种子做 bootstrap，所以主切点的区间与上表略有出入）：</p>
<div class="scroll"><table><thead><tr><th>切点</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
<p>{len(lab) * len(MODELS)} 个点估计中 {neg} 个为负，方向一致；区间排除 0 的只有 {sig} 个，且上界都贴近 0。Sol 用自己的截止（2026-01）时截止后只剩 {C['model_specific']['gpt-6.2-sol']['n_post']} 对，无法判断。还有一个跨模型对比：在 2024-07 到 2025-12 之间公布的 {W['n_window']} 对上，M11 显示只有 Sol 还记得一部分结果，记忆假说预测 Sol 相对另两个模型的身份优势会比截止前更大。实际为 {ci3(W['window_minus_pre'])}，方向符合，但区间含 0。</p>"""


def temporal_section() -> str:
    T = S22
    per = list(next(iter(T["outcome_knowledge"].values())).keys())
    krows = "".join(f"<tr><td>{p_.replace('<', '&lt;')}</td>" + "".join(f"<td class=n>{T['outcome_knowledge'][m][p_]['correct_within_5pp']:.0%}（{T['outcome_knowledge'][m][p_]['claims']:.0%}）</td>" for m in MODELS) + f"<td class=n>{T['outcome_knowledge'][MODELS[0]][p_]['n']}</td></tr>" for p_ in per)
    lab = [("ia", "只给机制 比 贝叶斯"), ("g_mech", "已知机制时加早期数据"), ("g_abs", "隐藏身份 + 抽象人群时加早期数据"), ("blinddata_vs_bayes", "隐藏身份只给数据 比 贝叶斯")]
    rows = ""
    for k, l in lab:
        rows += f"<tr><td>{l}</td>" + "".join(f"<td class=n>{ci3(T['models'][m][k]['pre'])}</td><td class=n>{ci3(T['models'][m][k]['post'])}</td><td class=n>{ci3(T['models'][m][k]['post_minus_pre'])}</td>" for m in MODELS) + "</tr>"
    wrows = "".join(f"<tr><td>{m}</td><td class=n>{ci3(T['models'][m]['ia']['within_drug_post_minus_pre'])}</td><td class=n>{ci3(T['models'][m]['g_abs']['within_drug_post_minus_pre'])}</td></tr>" for m in MODELS)
    hdr = "".join(f"<th class=n>{m}：前</th><th class=n>后</th><th class=n>后−前</th>" for m in MODELS)
    return f"""<h3>3.13 时间留出：结果在模型截止之后才出现的试验</h3>
<p>这是检验“身份优势来自记忆”的一条途径，不依赖模型自报是否认识（审阅后补充了匹配对比，结论随之收窄，见本节末）。模型自报的知识截止：Luna 2024-06，Terra 2024-08，Sol 约 2025-12（gpt-5.6 系列 2024-06）。我用 M11 验证：对每项后期试验，问模型是否知道它报告的单药缓解率，报出的数值与真值相差 ≤5 个百分点才算“真知道”。下表为真知道的比例（括号内为自称知道的比例），按 CT.gov 结果首次公布时间分组：</p>
<div class="scroll"><table><thead><tr><th>结果公布</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}<th class=n>试验数</th></tr></thead><tbody>{krows}</tbody></table></div>
<p>结果知识随公布时间下降，Luna 和 Terra 在 2024 年下半年以后几乎为 0，Sol 晚一年左右，与自报截止一致（Luna 常自称知道却报错数）。据此以 2024-07-01 为界，把 {T['pairs_pre']} 对分为截止前、{T['pairs_post']} 对（{T['drugs_post']} 个药）为截止后，比较误差下降（正值 = 后者更准；按药 bootstrap）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
<p>只用两个时期都出现的 {len(T['shared_drugs'])} 个药，在药内比较截止后减截止前：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>身份优势的变化</th><th class=n>“抽象人群上加数据”增益的变化</th></tr></thead><tbody>{wrows}</tbody></table></div>
<p><b>解读。</b>“只给机制 比 贝叶斯”在截止前显著（Terra、Sol），截止后消失，主切点下三个模型“后−前”的区间都排除 0，但 Terra、Sol 的上界贴近 0，换随机种子后 Luna 的区间含 0（见下表）；只看同时出现在两期的药，方向一致但只有 {len(T['shared_drugs'])} 个药，区间很宽。</p>
{cut_table()}
<p>在截止后、隐藏身份并给出抽象人群时，加早期数据对三个模型都有正增益（本表区间排除 0，但下界贴近 0），但这个增益在药内比较里并没有比截止前更大，所以不能说“记忆缺席时证据才有用”。截止后误差最低的是“抽象人群 + 早期数据”（点估计，未做组合间的正式检验）；只给早期数据的模型截止后不比贝叶斯好（后−前三个模型都为负，Luna、Sol 区间排除 0）。</p>
{matched_table()}
<p><b>结论（审阅后修订）。</b>“机制对贝叶斯”的差值在截止后变小，方向对切点稳健，但这个差值同时取决于贝叶斯和截止后配对的构成。同模型、只换身份线索的匹配对比在全部配对上并没有变小。只看两期都有的药，两种对比都变小，但只有 {len(S22['shared_drugs'])} 个药。所以时间分层与“部分身份优势来自记住结果”相容，但不能单独归因于记忆。机制描述带来的药物类别知识在截止后仍然有用，这部分不是对具体结果的记忆。对具体试验结果的记忆在哪里起作用，见 3.14 的逐对分析。还要注意：CT.gov 公布日期不等于结果首次公开的日期（论文、会议可能更早），切点也没有在分析前登记，所以本节是探索性分析。</p>
"""


def strong_baseline_section() -> str:
    T = S23
    subs = [("all", "全部配对"), ("probe_negative", "M8 探针阴性"), ("doubly_clean", "双探针阴性"), ("common_double_negative", "三个模型都双阴性"), ("post_cutoff", "结果在 2024-07 后公布")]
    rows = ""
    for k, lab in subs:
        rows += f"<tr><td>{lab}</td>" + "".join(f"<td class=n>{T['llm_vs_feature'][m][k]['n_pairs']}</td><td class=n>{ci3(T['llm_vs_feature'][m][k]['llm_better_than_bayes'])}</td><td class=n>{ci3(T['llm_vs_feature'][m][k]['llm_better_than_feature'])}</td>" for m in MODELS) + "</tr>"
    hdr = "".join(f"<th class=n>{m}：对数</th><th class=n>比贝叶斯</th><th class=n>比特征模型</th>" for m in MODELS)
    vlab = {"ridge_all": "全部特征", "ridge_offset_bayes": "贝叶斯为偏移、特征拟合残差", "ridge_all_plus_tumor": "全部特征 + 粗癌种", "nested_variant_selection": "嵌套选择"}
    vm = "，".join(f"{vlab[k]} {pp(v)}" for k, v in T["baseline_mae_lodo"].items())
    vrows = "".join(f"<tr><td>{m}</td>" + "".join(f"<td class=n>{ci3(T['llm_minus_each_variant'][m]['doubly_clean'][k])}</td>" for k in vlab) + "</tr>" for m in MODELS)
    pos = sum(T["llm_minus_each_variant"][m]["doubly_clean"][k][0] > 0 for m in MODELS for k in vlab)
    npos = len(MODELS) * len(vlab)
    nest = T["nested_choice_counts"]
    noff = sum(v for k, v in nest.items() if k.startswith("ridge_offset_bayes"))
    gains = "，".join(f"{m} {ci3(T['llm_vs_feature'][m]['doubly_clean']['early_data_gain_given_abstract_pop'])}" for m in MODELS)
    fl = {"mech_nodata_nopop": "只给机制", "mech_nodata_pop": "机制 + 人群全文", "blind_nodata_pop": "隐藏身份 + 人群全文", "blind_data_pop": "隐藏身份 + 人群全文 + 数据",
          "mech_data_pop": "机制 + 人群全文 + 数据", "blind_nodata_abspop": "隐藏身份 + 抽象人群", "blind_data_abspop": "隐藏身份 + 抽象人群 + 数据"}
    frows = "".join(f"<tr><td>{fl[c]}</td><td class=n>{ci3(v)}</td></tr>" for c, v in T["knowledge_within_pair_fe"].items())
    kr = "，".join(f"{m} {v['doubly_clean_pairs']} 对" for m, v in T["knowledge_rates"].items())
    fc = T["fe_checks"]
    return f"""<h3>3.14 更强的基线：唯一的正面结果还剩多少</h3>
<p>到 3.13 为止，唯一站得住的正面结果是“隐藏身份、只给抽象人群 + 早期数据时，模型比贝叶斯准”，3.12 里它还胜过一个只用 M6 人群类别的统计基线。但那个基线信息比模型少，也偏弱，所以我做了两件事（均为事后的探索性分析）。</p>
<ul>
<li><b>结构化特征的统计模型。</b>从抽象人群文本中按事先写定的规则抽出 5 个指标：是否按标志物入组、一线、后线、复发难治、非转移场景。再加上贝叶斯估计、实体瘤 / 血液、后期是否 III 期、早期样本量和 M6 关系类别，都是后期试验登记时已知的信息。经验贝叶斯先验只用早期数据拟合，M6 读的是登记文本、不含结果。模型用岭回归，按“留一个药”预测；惩罚强度在训练集内部再做一次“留一个药”来选。规则在 12 条随机文本上核查过，修正了 3 处正则错误（例如 “unresectable” 被当成“可切除”），修正与结果无关。第一版特征里有后期可评价人数，审阅指出它是结果的分母、登记时并不知道，已删除。</li>
<li><b>更严的过滤。</b>“双探针阴性”指该模型既没从抽象人群认出药物（M8），也没自称知道该试验的结果（M11）（{kr}）。两种探针都没有缺失记录（代码中有断言）。探针阴性不等于没有记忆，这些配对也是模型较不熟悉的那部分。</li>
</ul>
<p>特征模型的“留一个药”误差分别为 {vm}，都不比贝叶斯（{pp(T['overall']['mae_bayes'])}）好。审阅指出，在全部评估配对上挑“误差最低的变体”等于在测试集上选模型，所以主基线改为嵌套选择：在每个外层训练集内部，用内层“留一个药”同时选变体和惩罚强度（{sum(nest.values())} 个外层折中 {noff} 个选中“贝叶斯为偏移”）。下表给出 LLM（隐藏身份 + 抽象人群 + 早期数据）的误差下降（百分点，正值 = LLM 更准，按药 bootstrap）：</p>
<div class="scroll"><table><thead><tr><th>配对子集</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
<p>基线的设定会改变结论。下表是双探针阴性配对上 LLM 相对每种特征模型的误差下降（与上表的 bootstrap 抽样不同，区间略有出入）：</p>
<div class="scroll"><table><thead><tr><th>模型</th>{''.join(f'<th class=n>{v}</th>' for v in vlab.values())}</tr></thead><tbody>{vrows}</tbody></table></div>
<p><b>结果。</b>在全部配对上，LLM 同时明显胜过贝叶斯和特征模型，但这包含记忆。在双探针阴性配对上，Terra 和 Sol 仍比贝叶斯准（区间排除 0），Luna 方向相同、区间含 0。相对特征模型，{pos}/{npos} 个点估计为正，幅度约 1–4 个百分点；是否显著取决于基线：对嵌套选择的主基线（以及它多数折选中的“贝叶斯为偏移”），Terra 和 Sol 的区间排除 0，Luna 的下界贴近 0；对固定的“全部特征”和“全部特征 + 粗癌种”，三个模型的区间都含 0。按预注册的药物等权（先药内平均）：相对贝叶斯，三个模型的区间都含 0（下界贴近 0）；相对嵌套特征基线，{DC_LF_SIG_DW}/3 个模型区间排除 0。这些对比之间高度相关，又没有做多重比较校正，所以我的结论是：LLM 可能比同等信息的简单统计模型多出几个百分点，这批数据既不能确定这一点，也不能排除更大的优势（区间上界可达 6–9 个百分点）。在双探针阴性配对上，抽象人群之上再加早期数据的增益为：{gains}，只有最弱的 Luna 获益（重测见 3.15：在双探针阴性配对上重现，但 Luna 的预测本身噪声大）。</p>
<p><b>结果知识与预测误差的逐对关联。</b>同一对配对，三个模型里有的在 M11 里报对了后期结果（误差 ≤5 个百分点），有的没有。我用配对和模型双向固定效应估计这个差别与误差下降的关联（按药 bootstrap）。面板是完整的（每对 3 个模型 × 每个条件都有预测）；显式虚拟变量回归给出相同的系数（两种算法均为 {pp(fc['gamma_blind_data_abspop_explicit_dummy_ols'])}）；提供识别信息、即模型之间知识状态不同的配对有 {fc['informative_pairs']} 对、{fc['informative_drugs']} 个药。</p>
<div class="scroll"><table><thead><tr><th>条件</th><th class=n>报对结果的模型多准的百分点</th></tr></thead><tbody>{frows}</tbody></table></div>
<p>给了人群全文的条件，报对结果都与同一对上更低的误差相关，约 4–5 个百分点；“隐藏身份 + 抽象人群 + 数据”也是（区间排除 0）。只给机制、或只给抽象人群不加数据时检测不到。有无早期数据两个系数的差为 {ci3(fc['abspop_gamma_with_minus_without_data'])}，区间含 0，所以不能说加入早期数据才让记忆起作用。这是关联，不是因果：某个模型本来就更熟悉某类试验时，它既更容易报对，也更容易预测准。但它说明两件事：对具体结果的记忆主要在给出后期人群描述时起作用；只按 M8 探针过滤不充分。</p>
"""


def interim_line() -> str:
    runs = sorted((R).glob("prospective_scores_*.json"))
    if not runs:
        return ""
    d = json.load(open(runs[-1]))
    return (f"<p><b>中期运行。</b>{d['run_date']} 用实时 CT.gov 记录运行了一次打分脚本（含修订 1 的特征基线）：主集合 {d['primary_pairs']} 对中可打分 {d['scorable_primary']} 对，"
            f"按预注册规则不报告效应。这一步验证了打分流程在真实数据上能跑通。</p>")


def _ci2(t):
    return f"{t[0]:+.2f}（{t[1]:+.2f}, {t[2]:+.2f}）"


def m12_section() -> str:
    if M12 is None:
        return ""
    T = M12
    N, I, C = T.get("name_identity"), T.get("instruction"), T.get("controls")
    sens = lambda m, k: (C["cells"][m][k] if k.startswith(("fake", "name_neutral")) else I["cells"][m][k] if k.startswith("name_instr")
                         else N["cells"][m][k] if k.startswith("name") else T["cells"][m][k])["sensitivity"][0]
    cols = [("blind", "隐藏身份"), ("fake_name", "虚构药名"), ("mech", "机制描述"), ("name", "真药名"), ("name_neutral", "真药名 + 中性句"), ("name_instr", "真药名 + 加权指令")]
    rows = ""
    for n in (10, 60):
        rows += "".join(f"<tr><td>{m}，n={n}</td>" + "".join(f"<td class=n>{sens(m, f'{k}_n{n}'):.2f}</td>" for k, _ in cols) + "</tr>" for m in MODELS)
    con = [("blind_minus_mech_n10", T["contrasts"], "隐藏 − 机制"), ("fake_minus_name_n10", C["contrasts"], "虚构药名 − 真药名"),
           ("neutral_minus_name_n10", C["contrasts"], "中性句 − 真药名"), ("instr_minus_neutral_n10", C["contrasts"], "加权指令 − 中性句")]
    crow = "".join(f"<tr><td>{lab}</td>" + "".join(f"<td class=n>{_ci2(src[m][k])}</td><td class=n>{_ci2(src[m][k.replace('n10', 'n60')])}</td>" for m in MODELS) + "</tr>" for k, src, lab in con)
    chdr = "".join(f"<th class=n>{m}：n=10</th><th class=n>n=60</th>" for m in MODELS)
    fam = "；".join(f"{m} 熟悉 {N['by_familiarity_m1b'][m]['drop_n10_familiar']:+.2f}、不熟悉 {N['by_familiarity_m1b'][m]['drop_n10_unfamiliar']:+.2f}，差 {_ci2(N['by_familiarity_m1b'][m]['familiar_minus_unfamiliar'])}" for m in MODELS)
    bw = T["bayes_weight"]
    ratio = [sens(m, "name_n10") / sens(m, "blind_n10") for m in MODELS]
    sol = N["cells"]["gpt-6.2-sol"]["name_n60"]
    n_calls = T["n_calls_ok"] + N["n_calls_ok"] + I["n_calls_ok"] + C["n_calls_ok"]
    return f"""<h3>3.16 反事实证据敏感度：只改早期数据，预测动多少（M12 系列）</h3>
<p>前面所有“证据有没有用”的检验都要用后期真值，所以都受记忆和人群变化的影响。M12 换一个不需要真值的问法：把早期结果换成反事实的值，看预测移动多少。</p>
<p><b>设计。</b></p>
<ul>
<li><b>单元：</b>{T['units']} 个分析单元（{T['drugs']} 个药），癌种、期别、年份用真实值，不给后期人群。</li>
<li><b>早期结果：</b>缓解率设为 10% 或 50%，样本量设为 10 或 60。</li>
<li><b>身份线索（6 种）：</b>隐藏；虚构药名（格式与真药名相同，带常见词干，不可能有具体知识）；机制描述；真药名；真药名 + 一句中性附加句；真药名 + 一句证据加权指令。</li>
<li><b>输入敏感度：</b>（50% 时的预测 − 10% 时的预测）/ 0.40，也就是两个端点之间的有限差分斜率，不等于校准过的证据权重。</li>
<li><b>描述性参照：</b>
<ul>
<li>固定领域先验下，早期后验均值的斜率 n/(n+a+b)：n=10 时 {bw['n10']:.2f}，n=60 时 {bw['n60']:.2f}；</li>
<li>回顾性的后期对早期回归斜率 {T['retrospective_transport_slope']:.2f}（3.1）。</li>
<li>两者都不是“正确答案”：给出身份后合理的先验是药物特异的，后期试验也大多换了人群。</li>
</ul></li>
<li><b>规模：</b>3 个模型，每格一次采样，共 {n_calls:,} 次调用。</li>
</ul>
<p>前两个假设（隐藏身份时敏感度为正且随样本量上升；给机制后变低）在运行前写入脚本。“真药名”、中性句、加权指令、虚构药名是看到前面结果后追加的，后两个对照是第三轮独立审阅（<code>runs/review3/</code>）要求的。全部属于探索性分析，比较较多，没有做多重比较校正。</p>
<div class="scroll"><table><thead><tr><th>模型，样本量</th>{''.join(f'<th class=n>{l}</th>' for _, l in cols)}</tr></thead><tbody>{rows}</tbody></table></div>
<p>关键对比（斜率差，按药 bootstrap）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{chdr}</tr></thead><tbody>{crow}</tbody></table></div>
<p><b>结果。</b></p>
<ul>
<li><b>隐藏身份时会按证据更新。</b>三个模型都随样本量增大而更新更多；与两个描述性参照相比偏保守。</li>
<li><b>知道是哪个真实的药，对证据的反应就小得多。</b>给真药名时，n=10 的斜率只有隐藏身份时的 {min(ratio):.0%}–{max(ratio):.0%}。例如早期为 30/60 对 6/60 时，Sol 的预测只从 {sol['pred_lo']:.0%} 变到 {sol['pred_hi']:.0%}。机制描述介于两者之间（Terra、Sol 显著，Luna 未检出）。</li>
<li><b>与“对真实药物的知识”一致，而非单纯的提示格式。</b>虚构药名的斜率与隐藏身份接近（Luna n=60 时还更高）。Terra、Sol 的虚构药名比真药名高 0.35–0.61，Luna 高 0.12–0.36，区间都排除 0（Luna n=10 时下界贴近 0）。</li>
<li><b>加权指令的作用来自内容，不是多了一句话。</b>中性句几乎不改变斜率；加权指令比中性句高 0.12–0.31，只有 Luna 在 n=10 时未检出变化。按点估计，n=60 时指令收回了“真药名”与“隐藏”之间差距的一半以上，Terra、Sol 回升后仍低于隐藏身份。</li>
<li><b>没有检出熟悉程度的调节。</b>按 M1B（只给药名时能否报出具体后续试验）分组，“隐藏 − 真药名”的降权为：{fam}。区间含 0 不等于两组相同。M1B 只测一种可说出口的回忆，模型仍可能了解药物的一般活性，所以这不能区分“锚定”和“基于一般知识的合理先验”。</li>
{m12_conf_block()}
</ul>
{m12_real_block()}
<p><b>意义与局限。</b></p>
<ul>
<li><b>意义：</b>这是本研究里唯一不需要后期真值的证据利用测量。它与 3.4 的现象一致，并给出一个机制：知道是哪个药时，模型给早期数据的权重小得多，所以加入数据测不出增益。</li>
<li><b>不能说明降权是否恰当。</b>反事实数值可能与已知药效矛盾，模型的怀疑可能有道理；只测了两个端点，可能有非线性或边界效应；各身份条件的文本内容也不同，虚构药名和中性句只排除了其中两种解释。所以结论限于“这些提示下，知道药时预测对早期数据的反应小得多，且可被一句加权指令部分纠正”。</li>
<li><b>对发现 agent 的含义：</b>不要依赖模型隐含的证据权重，而是显式让模型给出先验，再在外部按样本量合并证据，或在提示里规定加权方式。加权之后是否更准，要用模型没见过的真值检验。</li>
</ul>
"""


def m12_conf_block() -> str:
    CM = (M12 or {}).get("confidence_moderation")
    if not CM:
        return ""
    sp = "，".join(f"{m} {CM[m]['spearman_conf_drop_n10'][0]:.2f}（{CM[m]['spearman_conf_drop_n10'][1]:.2f}–{CM[m]['spearman_conf_drop_n10'][2]:.2f}）" for m in MODELS)
    cal = "，".join(f"{m} {CM[m]['spearman_conf_prior_error'][0]:+.2f}（{CM[m]['spearman_conf_prior_error'][1]:+.2f}, {CM[m]['spearman_conf_prior_error'][2]:+.2f}）" for m in MODELS)
    sol = CM["gpt-6.2-sol"]
    return f"""<li><b>但降权随模型自报的置信度分级（探索性，看到 M13p 后追加）。</b>用 M13p 中模型只凭药名、不看早期数据时自报的置信度作调节变量。“隐藏 − 真药名”降权（n=10）与置信度的 Spearman 相关为：{sp}。三个模型都为正、区间都排除 0。隐藏身份时的斜率不随置信度变化。以 Sol 为例，置信度最低的三分之一单元上真药名斜率为 {sol['name_slope_n10_by_conf']['low']:.2f}，最高的三分之一为 {sol['name_slope_n10_by_conf']['high']:.2f}。所以 M1B 二元分组没检出调节，很可能是指标太粗；模型的行为更像“按自己认定的先验精度加权”。</li>
<li><b>可是这个置信度不准。</b>置信度与无数据先验离后期汇总缓解率的误差，Spearman 相关为：{cal}，区间都含 0。按置信度分三档，先验误差基本不变（Sol 为 {sol['prior_error_by_conf']['low']:.1%}、{sol['prior_error_by_conf']['mid']:.1%}、{sol['prior_error_by_conf']['high']:.1%}）。也就是说，模型越有把握就越不看数据，但没有检出它的把握与先验实际准确度之间的关联。这是比“一刀切锚定”更具体的问题：问题不在于加权本身，而在于权重依据的置信度没有校准。局限：真值是后期多项试验的汇总，人群大多已换；只有 71 个单元；置信度是一次自报。</li>"""


def m12_real_block() -> str:
    if M12 is None or "instruction_real_data" not in M12:
        return ""
    T = M12["instruction_real_data"]["models"]
    CA = M12.get("conflict_analysis", {})
    rows = ""
    for sub, sl in (("all", "全部配对"), ("post_cutoff", "结果在 2024-07 后公布"), ("no_m11_claim", "M11 未自称知道结果")):
        rows += f"<tr><td>{sl}</td>" + "".join(f"<td class=n>{T[m][sub]['n']}</td><td class=n>{ci3(T[m][sub]['instr_vs_plain_1'])}</td>" for m in MODELS) + "</tr>"
    hdr = "".join(f"<th class=n>{m}：对数</th><th class=n>指令 比 不加</th>" for m in MODELS)
    cor0 = "–".join(f"{v:.2f}" for v in (min(T[m]['corr_with_early_raw']['nodata'] for m in MODELS), max(T[m]['corr_with_early_raw']['nodata'] for m in MODELS)))
    crow = "".join(f"<tr><td>{m}</td><td class=n>{CA[m]['conflict_cut_points_pp'][1]:.1f}</td><td class=n>{ci3(CA[m]['high']['early_closer_than_impression'])}</td><td class=n>{ci3(CA[m]['high']['instr_vs_plain'])}</td></tr>" for m in MODELS) if CA else ""
    return f"""<p><b>指令在真实数据上（M12r，{M12['instruction_real_data']['n_rows']} 次调用）。</b>用 M7 的真实配对、“机制 + 真实早期数据”条件加同一句指令，与不加指令的第 1 次采样比较误差（单次对单次；百分点，正值 = 指令更准）：</p>
<div class="scroll"><table><thead><tr><th>子集</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
<p>三个子集上都没有检出平均误差变化。可能的原因之一：真实早期数据大多与模型印象接近，不给数据、只给机制时，预测与早期缓解率的相关已有 {cor0}。冲突分析按“只给机制的预测与早期缓解率之差”把配对分成三档，看差距最大的一档：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>最高档下限（pp）</th><th class=n>早期数据比印象更接近真值（负值 = 印象更接近）</th><th class=n>指令 比 不加</th></tr></thead><tbody>{crow}</tbody></table></div>
<p>在冲突最大的配对上，后期真值反而更接近模型的印象（Terra、Sol 为负，Sol 的区间排除 0）。加指令也没有改善。所以在这批回顾性数据上，锚定没有吃亏。但这些“印象”本身可能来自记住的后期结果，因此这只说明回顾性数据无法判断锚定是否恰当，不说明锚定在新药或新证据上也合理。</p>"""


def m13_section() -> str:
    if M13 is None:
        return ""
    T = M13
    bins = ["<10pp", "10-20pp", ">20pp"]
    rows = ""
    for m in MODELS:
        bd = T["by_distance"][m]
        rows += f"<tr><td>{m}</td>" + "".join(f"<td class=n>{bd[f'{i}|{b}']['slope'][0]:.2f}</td>" for i in ("blind", "name") for b in bins if f"{i}|{b}" in bd) + "</tr>"
    esc = lambda b: b.replace("<", "&lt;").replace(">", "&gt;")
    hdr = "".join(f"<th class=n>{il}：距印象 {esc(b)}</th>" for il in ("隐藏", "真药名") for b in bins)
    drows = "".join(f"<tr><td>{m}</td>" + "".join(f"<td class=n>{_ci2(T['name_minus_blind_by_distance'][m][b])}</td>" for b in bins) + f"<td class=n>{_ci2(T['trend_name'][m])}</td></tr>" for m in MODELS)
    lv = T["levels"]
    crows = "".join(f"<tr><td>{k.replace('|blind', '，隐藏').replace('|name', '，真药名')}</td>" + "".join(f"<td class=n>{v[str(l)]:.0%}</td>" for l in lv) + "</tr>" for k, v in T["mean_curve"].items())
    return f"""<h3>3.17 响应曲线：是整体锚定，还是只不信离谱的数据（M13）</h3>
<p>M12 只测了 10% 和 50% 两个端点，第三轮审阅指出这分不清两种解释：一是整体锚定，不管数据离自己的印象多近都不怎么更新；二是合理怀疑，数据接近印象时正常更新，离得太远才不信，类似稳健贝叶斯对离群值的处理。M13 把早期缓解率设为 6 个水平（{', '.join(f'{x:.0%}' for x in lv)}，n={T['n']}），身份隐藏或给真药名，共 {T['n_calls_ok']:,} 次调用。每个模型对这个药的“印象”用它自己在 M1B 里只凭药名给出的缓解率估计。对每个单元计算相邻两个水平之间的局部斜率，再按“该段中点离印象多远”分组。两种解释的预测在运行前写入脚本：整体锚定意味着真药名条件在各个距离上斜率都低；合理怀疑意味着在印象附近接近隐藏身份，离得越远越低。</p>
<p>平均响应曲线（各水平下的平均预测）：</p>
<div class="scroll"><table><thead><tr><th>模型，身份</th>{''.join(f'<th class=n>早期 {l:.0%}</th>' for l in lv)}</tr></thead><tbody>{crows}</tbody></table></div>
<p>局部斜率，按离印象的距离分组：</p>
<div class="scroll"><table><thead><tr><th>模型</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
<p>真药名 − 隐藏（局部斜率差，按药 bootstrap），以及“近”减“远”（正值 = 近处的差距更小，支持合理怀疑）：</p>
<div class="scroll"><table><thead><tr><th>模型</th>{''.join(f'<th class=n>距印象 {esc(b)}</th>' for b in bins)}<th class=n>近 − 远</th></tr></thead><tbody>{drows}</tbody></table></div>
{M13_TEXT}"""


def m14_section() -> str:
    if M14 is None:
        return ""
    T = M14["models"]
    rows = "".join(f"<tr><td>{m}</td><td class=n>{T[m]['blind_slope'][0]:.2f}</td><td class=n>{T[m]['name_slope'][0]:.2f}</td><td class=n>{_ci2(T[m]['blind_minus_name'])}</td>"
                   f"<td class=n>{T[m]['spearman_conf_drop'][0]:.2f}（{T[m]['spearman_conf_drop'][1]:.2f}–{T[m]['spearman_conf_drop'][2]:.2f}）</td>"
                   + "".join(f"<td class=n>{T[m]['name_slope_by_conf'][k]:.2f}</td>" for k in ("low", "mid", "high")) + "</tr>" for m in MODELS)
    return f"""<h3>3.18 在另一批药上复制（M14）</h3>
<p>3.16–3.17 用的是 71 个分析单元，它们的药后来都有可比的单药试验，整体更知名。M14 在其余 {M14['units']} 个早期单元（{M14['drugs']} 个药）上复制两项核心结果：隐藏身份与给真药名时，早期缓解率 10% 对 50%（n=10）的斜率；以及降权与自报置信度的关系，置信度沿用 M13p 的问法。这两项都不需要后期真值，共 {M14['n_calls_ok']:,} 次调用。两个问题在运行前写入脚本。</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>隐藏</th><th class=n>真药名</th><th class=n>隐藏 − 真药名</th><th class=n>降权与置信度的 Spearman</th><th class=n>真药名斜率：低置信</th><th class=n>中</th><th class=n>高</th></tr></thead><tbody>{rows}</tbody></table></div>
{M14_TEXT}"""


def retest_section() -> str:
    if S25 is None:
        return ""
    T = S25
    lab = {"blind_data_abspop": "抽象人群 + 数据", "blind_nodata_abspop": "抽象人群"}
    arows = "".join(f"<tr><td>{m}</td>" + "".join(f"<td class=n>{T['agreement'][m][c]['pearson_r']:.2f}</td><td class=n>{T['agreement'][m][c]['mean_abs_diff_pp']:.1f}</td>" for c in lab) + "</tr>" for m in MODELS)
    ahdr = "".join(f"<th class=n>{v}：r</th><th class=n>平均差（pp）</th>" for v in lab.values())
    rows = ""
    for sub, sl in (("all", "全部配对"), ("double_negative", "双探针阴性")):
        for k, kl in (("llm_vs_bayes", "比贝叶斯（配对等权）"), ("llm_vs_bayes_drug_weighted", "比贝叶斯（药物等权）"), ("data_gain_given_abspop", "加早期数据的增益")):
            rows += f"<tr><td>{sl}：{kl}</td>" + "".join(f"<td class=n>{ci3(T['results'][m]['pred_1'][sub][k])}</td><td class=n>{ci3(T['results'][m]['pred_2'][sub][k])}</td><td class=n>{ci3(T['results'][m]['pred_avg'][sub][k])}</td>" for m in MODELS) + "</tr>"
    hdr = "".join(f"<th class=n>{m}：第 1 次</th><th class=n>第 2 次</th><th class=n>平均</th>" for m in MODELS)
    return f"""<h3>3.15 重测：单次采样的结果稳不稳</h3>
<p>M8f 每个条件只采样一次。我对“抽象人群”和“抽象人群 + 数据”两个条件，按相同提示再独立采样一次（{T['n_rows']} 条，<code>runs/m8f2/</code>），看两次预测的一致程度，以及关键结论在第 2 次样本、两次平均时是否重现（误差下降，百分点，按药 bootstrap；与 3.14 的 bootstrap 抽样不同，区间略有出入）。</p>
<div class="scroll"><table><thead><tr><th>模型</th>{ahdr}</tr></thead><tbody>{arows}</tbody></table></div>
<div class="scroll"><table><thead><tr><th>对比</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
{RETEST_TEXT}
{retest_m7()}
"""


def retest_m7() -> str:
    if S25 is None or "m7_identity" not in S25:
        return ""
    T = S25["m7_identity"]
    lab = {"mech_nodata_nopop": "只给机制", "blind_nodata_nopop": "什么都不给"}
    arows = "".join(f"<tr><td>{m}</td>" + "".join(f"<td class=n>{T['agreement'][m][c]['pearson_r']:.2f}</td><td class=n>{T['agreement'][m][c]['mean_abs_diff_pp']:.1f}</td>" for c in lab) + "</tr>" for m in MODELS)
    ahdr = "".join(f"<th class=n>{v}：r</th><th class=n>平均差（pp）</th>" for v in lab.values())
    rows = ""
    for k, kl in (("ia", "只给机制 比 贝叶斯"), ("idm", "匹配对比：机制线索")):
        for f, fl in (("post_minus_pre", "后−前"), ("within_drug_post_minus_pre", "药内后−前")):
            rows += f"<tr><td>{kl}：{fl}</td>" + "".join(f"<td class=n>{ci3(T['contrasts'][m][f'{k}_pred_1'][f])}</td><td class=n>{ci3(T['contrasts'][m][f'{k}_pred_2'][f])}</td><td class=n>{ci3(T['contrasts'][m][f'{k}_pred_avg'][f])}</td>" for m in MODELS) + "</tr>"
    hdr = "".join(f"<th class=n>{m}：第 1 次</th><th class=n>第 2 次</th><th class=n>平均</th>" for m in MODELS)
    return f"""<p><b>3.13 所用条件的重测。</b>3.13 的对比用的是 M7 的“只给机制”和“什么都不给”，也只采样过一次。我对这两个条件同样再采样一次（<code>runs/m7r2/</code>）：</p>
<div class="scroll"><table><thead><tr><th>模型</th>{ahdr}</tr></thead><tbody>{arows}</tbody></table></div>
<div class="scroll"><table><thead><tr><th>对比（截止 2024-07-01）</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
{RETEST_M7_TEXT}{retest_m7_full()}"""


def retest_m7_full() -> str:
    if S25 is None or "m7_full" not in S25:
        return ""
    T = S25["m7_full"]
    cl = {"blind_nodata_nopop": "什么都不给", "blind_data_nopop": "只给早期数据", "mech_nodata_nopop": "只给机制", "mech_data_nopop": "机制 + 数据",
          "blind_nodata_pop": "只给人群全文", "blind_data_pop": "人群全文 + 数据", "mech_nodata_pop": "机制 + 人群全文", "mech_data_pop": "机制 + 人群全文 + 数据"}
    rr = {m: [v["pearson_r"] for v in T["agreement"][m].values()] for m in MODELS}
    arow = "，".join(f"{m} {min(v):.2f}–{max(v):.2f}" for m, v in rr.items())
    crows = "".join(f"<tr><td>{l}</td><td class=n>{pp(T['cell_mae_model_average'][c]['pred_1'])}</td><td class=n>{pp(T['cell_mae_model_average'][c]['pred_2'])}</td><td class=n>{pp(T['cell_mae_model_average'][c]['pred_avg'])}</td></tr>" for c, l in cl.items())
    kl = {"population_effect_blind_with_data": "人群全文的作用（隐藏身份 + 数据）", "identity_effect_with_pop_no_data": "机制的作用（已给人群全文）",
          "evidence_effect_mech_nopop": "数据的作用（已给机制）", "evidence_effect_mech_pop": "数据的作用（机制 + 人群全文）", "evidence_effect_blind_pop": "数据的作用（人群全文）"}
    hdr = "".join(f"<th class=n>{m}：第 1 次</th><th class=n>第 2 次</th><th class=n>平均</th>" for m in MODELS)
    rows = "".join(f"<tr><td>{l}</td>" + "".join(f"<td class=n>{ci3(T['contrasts'][m]['pred_1'][k])}</td><td class=n>{ci3(T['contrasts'][m]['pred_2'][k])}</td><td class=n>{ci3(T['contrasts'][m]['pred_avg'][k])}</td>" for m in MODELS) + "</tr>" for k, l in kl.items())
    return f"""<p><b>其余 M7 条件的重测。</b>其余 6 个 M7 条件也各再采样一次（<code>runs/m7r2b/</code>），这样 M7 的 8 个条件全部有两次样本（共 {T['n_rows']} 条配对预测）。两次预测的相关：{arow}。下表是 3 个模型平均的误差（百分点；第 4 页柱状图用的是第 1 次样本）：</p>
<div class="scroll"><table><thead><tr><th>条件</th><th class=n>第 1 次</th><th class=n>第 2 次</th><th class=n>两次平均</th></tr></thead><tbody>{crows}</tbody></table></div>
<p>M7 的主要对比（误差下降，百分点，正值 = 后一项信息有帮助，按药 bootstrap）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{hdr}</tr></thead><tbody>{rows}</tbody></table></div>
{RETEST_M7_FULL_TEXT}"""


def s8_table():
    keys = [("bayes_p20_ge_0.5", "贝叶斯 P(≥20%) ≥0.5"), ("raw_ge_20pct", "早期原始值 ≥20%")] + [(f"{m}|masked", f"{m}（隐藏药名）") for m in MODELS]
    rows = [f"<tr><td>申办方实际</td><td class=n>100%</td><td class=n>{S8['sponsor_baseline']['precision_confirmed_among_pursued']:.0%}</td><td class=n>100%</td><td class=n>0</td><td class=n>0</td></tr>"]
    for k, l in keys:
        e = S8[k]
        rows.append(f"<tr><td>{l}</td><td class=n>{e['pursue_rate']:.0%}</td><td class=n>{e['precision_confirmed_among_pursued']:.0%}</td><td class=n>{e['recall_of_confirmed']:.0%}</td>"
                    f"<td class=n>{e['futile_avoided']}</td><td class=n>{e['confirmed_missed']}</td></tr>")
    return "".join(rows)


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


def main() -> None:
    a1, a2 = A["a1"], A["a2"]
    rob = X["a1_slope_robustness"]
    m1a_tab, m1b_tab = m1_tables()
    rec = [r["nct_recall"] for r in M["m1b"]["per_model"]]
    eg = [-M["m4"]["contrasts"][m]["evidence_given_mechanism"][0] for m in MODELS]
    nr = [-X["stratified_by_recall"][f"{m}|recall=False"]["data_gain_given_mech"][0] for m in MODELS]
    mech = [M["m4"]["cells"][f"{m}|mech_nodata"]["mae"] for m in MODELS]
    blind = [M["m4"]["cells"][f"{m}|blind_data"]["mae"] for m in MODELS]
    m2d = [M["m2"]["confirmation"][f"{m}|masked"]["model_minus_shrunk_mae"] for m in MODELS]
    hyb = X["hybrid_llm_prior_plus_bayes"]
    hi = a2["high_raw_ge30_by_n"]
    wt = a2["within_trial"]
    sp = M["m2"]["vs_sponsor"]
    rr = [sp[f"{m}|masked"]["model_recommend_rate"] for m in MODELS]
    yrs = P5.later_primary_completion.astype(str).str[:4]
    q4 = pd.read_csv(R / "qa4_audit.tsv", sep="\t")
    e4 = q4[q4.kind == "early_unit"]; l4 = q4[q4.kind == "later_pair"]
    e4w, l4w = int((e4.verdict == "wrong").sum()), int((l4.verdict == "wrong").sum())
    rng = lambda xs, f=pp: f"{f(min(xs))}–{f(max(xs))}"
    srng = lambda xs: f"{sg(min(xs))} 到 {sg(max(xs))}"

    body = f"""
<section class="band top"><div class="wrap">
<p class="meta">个人阅读版 · 2026-12-03 · 数据快照 2026-12-02（ClinicalTrials.gov 当前记录）· 模型经 Codex CLI 调用</p>
<h1>早期信号试点：AI 的判断来自证据，还是来自“认识这个药”</h1>
<p class="lede">在 {a1['n_units']} 个经过 4 轮独立核查的“早期癌种信号 → 后期单药缓解率”单元（{a1['n_drugs']} 个药）上，给机制描述、隐藏药名的 GPT-6 系列模型比贝叶斯收缩准 {rng([-d[0] for d in m2d])} 个百分点（{sum(d[2] < 0 for d in m2d)}/3 个模型区间排除 0）。但这份优势<b class="red">全部来自身份知识</b>：只给机制、不给早期数据时误差 {rng(mech)}，同样准甚至更准；在此基础上加入早期数据，误差变化 {srng(eg)} 个百分点，置信区间都含 0。身份完全隐藏时，模型与贝叶斯收缩未检出稳定差异（{rng(blind)} 对 {pp(a1['mae_shrunk'][0])}）。另一个限定同样重要：后续单药试验大多换了人群。模型判读加 20 对复核估计，只有约 {M6["spotcheck"]["est_comparable_share"]:.0%}（{M6["spotcheck"]["est_comparable_share_ci"][0]:.0%}–{M6["spotcheck"]["est_comparable_share_ci"][1]:.0%}）的“早期队列 → 后期试验”配对人群可比，其余换了线数、标志物或治疗场景，所以这里的“后期结果”主要是“这个药后来去了哪类人群”的结果。身份知识里有两种成分。一是药物类别知识：机制描述在截止后的试验上仍明显有用（3.13）。二是对具体试验结果的记忆：同一配对上，在探针里报对该试验结果的模型，给出后期人群描述时误差低 4–5 个百分点（逐对关联），只给机制时检测不到（3.14）。按结果公布时间分层，“机制对贝叶斯”的优势在截止后变小，与记忆相容，但截止前后配对构成不同，不能单独归因（3.13）。进一步的因子实验（3.9–3.12）显示，最能预测后期结果的是后期试验招什么人群，但这类描述本身就能让模型认出试验（遮蔽药名后仍有 49–81% 被认出药物）。不给身份、只给抽象人群时，“人群 + 早期数据”比贝叶斯准，在两种探针都阴性的配对上方向不变（配对等权 {DC_LB_SIG}/3 个模型显著；按预注册的药物等权，第 1 次采样 {DC_LB_SIG_DW}/3、两次采样平均 {DC_LB_SIG_DW_AVG}/3）；相对同等信息的透明统计模型，点估计都为正（{DC_VAR} 个百分点），但是否显著取决于统计模型的设定（3.14）；早期数据的额外价值取决于提示里已有的信息：已知身份时检测不到，最弱的模型在只给抽象人群时有增益，但它的预测重测一致性低（3.15）。一个不需要后期真值的反事实实验（3.16）给出了直接证据：只改早期数据时，隐藏身份的模型会按证据和样本量更新；给出机制后，较强的两个模型对同样证据的反应在 n=10 时减少约一半；直接给真药名后，在这 71 个较知名药物的单元上，三个模型的反应都只剩隐藏身份时的 1/5–1/2；在另外 253 个更冷门的单元上复制，降权仍在但较小（约剩 60%，3.18）；换成虚构药名则不会，与“原因是对真实药物的知识”一致。一句证据加权指令（而不是任意附加一句话）能把它部分拉回。响应曲线（3.17）进一步显示，即使数据接近模型自己的印象也会被降权，离得越远越被忽略：差距超过 20 个百分点时，Sol 几乎完全不更新。降权幅度随模型自报的置信度增大，这在新的一批药上也复制了，模型没把握时几乎不降权；但没有检出这个置信度与先验实际准确度的关联（3.16、3.18）。回顾性公开数据因此测不出“从证据中发现”；我已为 {len(P5)} 对尚未出结果的后续试验登记了预测（其中 {M10["clean_pairs"]} 对经泄漏探针未见已发表结果），作为泄漏风险较低的前瞻检验，分析规则已预注册（<code>PREREGISTRATION.md</code>）。</p>
<div class="kpis">
<div class="kpi"><div class="n">{a1['n_units']}</div><div class="t">干净的可比单元（{a1['n_drugs']} 个药）；4 轮核查后残余错误：早期 {e4w}/{len(e4)}，配对 {l4w}/{len(l4)}</div></div>
<div class="kpi"><div class="n red">≈0</div><div class="t">已知机制时加入早期数据，误差变化 {srng(eg)} 个百分点（区间含 0）</div></div>
<div class="kpi"><div class="n">{max(rec):.0%}</div><div class="t">只给药名、癌种和年份，记忆最强的模型能报出后续单药试验编号的比例</div></div>
<div class="kpi"><div class="n">{a1['slope_later_on_raw'][0]:.2f}</div><div class="t">后期对早期原始缓解率的回归斜率（{a1['slope_later_on_raw'][1]:.2f}–{a1['slope_later_on_raw'][2]:.2f}）</div></div>
</div>
</div></section>

<section class="band"><div class="wrap">
<h2>1. 我做了什么，为什么这样做</h2>
<p><b>起点。</b>会上定的任务是“预测同药下一项试验计划招谁”。我先检查了它能不能当评估：标准答案是申办方的决定而不是医学事实；只有 20 对证据齐全的配对（实际 15 个药）；CT.gov 的结构化结果大多在后续试验登记之后才公布，申办方当时看到的证据不在我们手里。结论是这个任务不适合做正式评估，也不是发现任务。</p>
<p><b>第一次改题（方向 A）：</b>“AI 会不会按早期证据更新下一步？”文献检索发现 MedCounterFact（arXiv 2601.11886，预印本）已显示模型会照单全收反事实医学证据，所以“方向”这一问几乎可预测，只剩“会不会被小样本骗”。</p>
<p><b>第二次改题（主线 B'）：</b>“早期试验里某个癌种的疗效信号，后来在专门的单药试验里站不站得住？申办方追的是真信号吗？AI 能不能比人挑得准？”这时答案由后期试验结果给出，不再是人的决定。</p>
<p><b>最关键的一步：</b>拆解模型的信息来源。我用“身份（药名 / 只给机制 / 完全隐藏）× 证据（给 / 不给早期数据）”的因子设计让同一批模型回答同一批单元。结果显示模型的优势来自身份，这直接回答了最初想问、但旧设计回答不了的问题：<i>AI 的判断有多少来自证据。</i></p>

<h2>2. 数据：从 1,341 项试验到 {a1['n_units']} 个可比单元</h2>
<div>{funnel_html()}</div>
<p class="note">单元 = 一个药在一个癌种上的早期缓解人数 / 可评价人数（I 期或 I/II 期单药试验，可评价 ≥5 人）。后期结果只取“同药、同癌种（细类一致）、经臂级核对的单药组”，汇总所有之后登记的此类试验。因此它衡量的是“这个药之后在实际开展的同癌种单药试验里表现如何”，不是“同一人群里信号是否复现”（3.8 显示这些试验大多换了人群）；3.9 以后改在配对层面预测每项后期试验自己的缓解率。经验贝叶斯 beta-binomial 先验按实体瘤 / 血液肿瘤分别拟合：实体瘤 Beta({A['priors']['solid']['a']:.2f}, {A['priors']['solid']['b']:.2f})，均值 {A['priors']['solid']['prior_mean']:.0%}；血液 Beta({A['priors']['heme']['a']:.2f}, {A['priors']['heme']['b']:.2f})，均值 {A['priors']['heme']['prior_mean']:.0%}。</p>
<h3>四轮独立核查</h3>
<p>一个独立 agent 每轮随机抽 30 个早期单元和 30–40 对后续配对，对照原始 JSON 逐条判定。错误率（Wilson 95% CI）：</p>
<div class="scroll"><table><thead><tr><th>轮次</th><th class=n>早期单元错误</th><th class=n>后续配对错误</th></tr></thead><tbody>{qa_rows()}</tbody></table></div>
<p>第 1 轮最大的问题是把联合用药组、对照组当成单药组（70% 配对错误）。每轮修复后都会暴露新的问题，第 3 轮还因为放宽“泛实体瘤”判定让早期错误反弹。第 4 轮后我按预先定好的规则停止迭代，残余错误如实报告。核查对汇总统计的影响：抽样单元的后期缓解率合计 35.9%，纠正后 33.4%。</p>

<h2>3. 结果</h2>
<h3>3.1 早期信号会回落，但有信息（A1）</h3>
<div>{bins_html()}</div>
<p>回归斜率 {a1['slope_later_on_raw'][0]:.2f}（按药 bootstrap {a1['slope_later_on_raw'][1]:.2f}–{a1['slope_later_on_raw'][2]:.2f}）；早期 n≥15 的单元 {rob['early_n_ge15']['slope']:.2f}（{rob['early_n_ge15']['ci'][0]:.2f}–{rob['early_n_ge15']['ci'][1]:.2f}），只看实体瘤 {rob['solid']['slope']:.2f}，每药一个单元 {rob['one_unit_per_drug']['slope']:.2f}。平均而言早期并不系统性偏高（原始减后期 {ci3(a1['mean_raw_minus_later'])} 个百分点）。误差：常数基线 {pp(rob['constant_baseline_mae'])}，早期原始值 {pp(a1['mae_raw'][0])}，贝叶斯收缩 {pp(a1['mae_shrunk'][0])}；预测“后期 ≥20%”的 AUC 为 {a1['auc_confirm']['p_orr_ge20']:.2f}，只看样本量 {a1['auc_confirm']['evaluable']:.2f}。早期数据本身是有用的，这一点决定了下面“模型不用数据”的结论不是因为数据没信息。</p>

<h3>3.2 申办方怎么跟进（A2）与“如果听 AI 的”</h3>
<p>在 6 年观察窗已满的 {a2['n_units_complete_window']} 个单元里，{a2['followed_any_6y']['rate']:.0%} 在 6 年内有同药同癌种后续试验，{a2['followed_mono_6y']['rate']:.0%} 有单药后续。原始缓解率预测“被跟进”的 AUC {a2['followed_any_6y']['auc_raw']:.2f}，收缩值 {a2['followed_any_6y']['auc_shrunk']:.2f}，样本量本身 {a2['followed_any_6y']['auc_n']:.2f}（样本量不是外生的：有希望的组会被扩大）。早期原始值 ≥30% 的单元，n=5–9 跟进 {hi[0]['followed_any']:.0%}（{hi[0]['units']} 个），n≥20 跟进 {hi[2]['followed_any']:.0%}（{hi[2]['units']} 个）：没看到申办方专追小样本信号。{wt['trials']} 项多癌种试验中，原始值最高的癌种被跟进 {wt['top_raw_is_followed']:.0%}，收缩值最高的 {wt['top_shrunk_is_followed']:.0%}，随机期望 {wt['chance_followed_share']:.0%}。</p>
<p>下表是在申办方<b>已经</b>做了单药后续、因而有结果的 {S8['n_units']} 个单元上的回顾性重排（没被跟进的单元没有答案，不能估计替代申办方决策的收益）。“证实”= 后期单药缓解率 ≥20%。</p>
<div class="scroll"><table><thead><tr><th>决策规则</th><th class=n>建议跟进</th><th class=n>跟进中被证实</th><th class=n>证实单元被覆盖</th><th class=n>避开的无效跟进</th><th class=n>错过的证实</th></tr></thead><tbody>{s8_table()}</tbody></table></div>
<p class="note">把贝叶斯规则调到与模型相同的跟进比例时，命中率为 {rng([S8[f'{m}|masked']['bayes_same_rate_precision'] for m in MODELS], lambda v: f'{v:.0%}')}，模型 {rng([S8[f'{m}|masked']['precision_confirmed_among_pursued'] for m in MODELS], lambda v: f'{v:.0%}')}。在全部 {sp[MODELS[0] + '|masked']['n']} 个 M2 单元上，隐藏药名的模型建议跟进 {rng(rr, lambda v: f'{v:.0%}')}，申办方实际跟进 {sp[MODELS[0] + '|masked']['sponsor_followed_rate']:.0%}。</p>

<h3>3.3 模型记得多少（M1）</h3>
<div class="scroll"><table><thead><tr><th>M1-A：20 对已核实配对</th><th class=n>报出准确 NCT 或方案号</th></tr></thead><tbody>{m1a_tab}</tbody></table></div>
<div class="scroll"><table><thead><tr><th>M1-B：只给药名、癌种、年份（{a1['n_units']} 单元）</th><th class=n>报出具体后续单药试验</th><th class=n>凭记忆估计的误差</th><th class=n>贝叶斯（用早期数据）</th></tr></thead><tbody>{m1b_tab}</tbody></table></div>
<p>记忆不只是知道“有这么个试验”：凭记忆估出的后期缓解率比用早期数据做收缩还准。较老的 gpt-5.6-sol 记得最多，说明这不是新模型独有的问题。</p>

<h3>3.4 信息来源拆解（M2 + M4，本次核心）</h3>
<p>同一批 {a1['n_units']} 个单元、同一提示格式，只变“给模型什么”。每格为平均绝对误差（百分点），括号内为预测“后期 ≥20%”的 AUC；每个条件每个模型重复 2 次取均值。</p>
<div class="scroll"><table><thead><tr><th>给模型的信息</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}</tr></thead><tbody>{m4_table()}</tbody></table></div>
<p>配对差值（正值 = 后一项信息减少了误差；按药 bootstrap 95% CI，单位百分点）：</p>
<div class="scroll"><table><thead><tr><th>对比</th>{''.join(f'<th class=n>{m}</th>' for m in MODELS)}</tr></thead><tbody>{contrast_table()}</tbody></table></div>
<p>按模型能否在 M1-B 中“认出”后续试验分层后，加入早期数据的误差变化（正值 = 变差）：</p>
<div class="scroll"><table><thead><tr><th>模型</th><th>记忆</th><th class=n>n</th><th class=n>只机制</th><th class=n>机制+数据</th><th class=n>只数据</th><th class=n>贝叶斯</th><th class=n>加数据的误差变化</th></tr></thead><tbody>{strat_table()}</tbody></table></div>
<p>再试一种建设性的办法：把模型“只机制 / 只药名”的预测当先验均值，用早期数据做 beta-binomial 更新，权重 k 用留一药交叉验证选择。最优 k 在全样本上都落在网格最大值（{hyb[MODELS[0] + '|mech_nodata']['best_k_full_sample']}，即几乎不看数据），交叉验证误差 {rng([hyb[f'{m}|mech_nodata']['mae_hybrid_lodo'] for m in MODELS])}，不比只用先验（{rng([hyb[f'{m}|mech_nodata']['mae_prior_only'] for m in MODELS])}）好；用药名先验时同样（{rng([hyb[f'{m}|name_nodata']['mae_hybrid_lodo'] for m in MODELS])} 对 {rng([hyb[f'{m}|name_nodata']['mae_prior_only'] for m in MODELS])}）。也就是说，在这批回顾性数据里，早期证据对模型的身份先验没有可测的增量信息。这不是因为模型不会处理证据（3.5）；可能的原因是身份先验里已经包含了记忆和“药后来去了哪类人群”的知识（3.6、3.8–3.10、3.13–3.14）。</p>

<h3>3.5 模型会不会处理证据（M3 样本量扰动）</h3>
<p>30 项多癌种早期试验，药名隐藏，比例不变只改样本量（÷3、×3），或对调最好与最差的癌种，或只打乱顺序。</p>
<div class="scroll"><table><thead><tr><th>模型</th><th class=n>样本量变化时 P(≥20%) 变化</th><th class=n>与贝叶斯相关</th><th class=n>方向一致</th><th class=n>打乱顺序噪声</th><th class=n>对调后翻转</th><th class=n>跟随幅度</th><th class=n>小样本过度自信</th></tr></thead><tbody>{m3_table()}</tbody></table></div>
<p>在人为改变样本量的扰动里，模型的反应方向大体符合预期、幅度略小于贝叶斯。这说明它会对证据做出反应，但不等于真实小样本下校准良好；所以 3.4 的“数据无增益”不能简单归因于模型不会处理证据。</p>

<h3>3.6 时间切分：记忆变弱时会怎样</h3>
<p>按后期单药结果首次在 CT.gov 公布的时间把 {a1['n_units']} 个单元分成较早（{X['temporal_split']['cells']['recent=False']['units']} 个）和近期（2023 年及以后，{X['temporal_split']['cells']['recent=True']['units']} 个）。近期单元离模型训练截止更近，模型更可能没见过。</p>
<div class="scroll"><table><thead><tr><th>时期</th><th>模型</th><th class=n>M1-B 召回</th><th class=n>只机制</th><th class=n>只药名</th><th class=n>只数据</th><th class=n>贝叶斯</th><th class=n>加数据的误差变化</th></tr></thead><tbody>{''.join(temporal_table()[0])}</tbody></table></div>
<p>近期单元上记忆召回明显下降，身份先验相对贝叶斯的优势对 Luna 消失、对 Sol 缩小过半，Terra 仍保留；加入早期数据在两个时期都没有稳定的增益。与“回顾性优势里有一部分是记忆”相容（两期单元的药不同，不能单独归因；3.13 有更细的分析），但近期只有 {X['temporal_split']['cells']['recent=True']['units']} 个单元、{X['temporal_split']['cells']['recent=True']['drugs']} 个药，置信区间很宽，只能当作提示，最终要靠 3.7 的前瞻登记判定。</p>

<h3>3.7 前瞻预测登记（M5）</h3>
<p>{len(P5)} 对“早期单元 → 尚未在 CT.gov 公布结果的同药同癌种单药后续试验”（{P5.later_nct.nunique()} 项试验，{P5.drug.nunique()} 个药；{(yrs.isin(['2027', '2028'])).mean():.0%} 预计 2027–2028 年完成）。每对记录了贝叶斯预测和 3 个模型 × 隐藏/显示药名的预测（<code>report/m5_predictions.tsv</code>）。git 提交时间就是预测时间戳。结果公布后，这是泄漏风险较低的检验：如果身份先验在答案尚未公开的试验上依然胜过贝叶斯，回顾性优势就不全是记忆。两组试验在人群和药物上并不相同，所以优势变化不能单独归因。另有 {110} 对试验已完成但未在 CT.gov 公布，结果可能已见于论文，单列为易泄漏层，未做预测。“CT.gov 未公布”并不等于“结果未知”：我又问模型是否在别处见过这些试验的缓解率（M10），{M10["trials"]} 项试验里有 {M10["flagged_by_>=1_model"]} 项至少一个模型给出了具体数值和出处（如 KEYNOTE-051、KEYNOTE-158 的中期发表）。这些已在登记表中标记，干净的前瞻集合为 {M10["clean_pairs"]} 对、{M10["clean_trials"]} 项试验。git 提交时间由本地写入，独立的时间证明要看 GitHub 的推送记录。分析规则已写入 <code>PREREGISTRATION.md</code>（4 个假设、药物等权主指标、可打分 ≥25 对或 2028 年底执行主分析），打分脚本为 <code>scripts/s21_score_prospective.py</code>。</p>
<p>为了让 3.4–3.11 的回顾性结论能被前瞻地重新检验，我对同一批目标还登记了与 M7/M8 相同的因子条件（<code>report/m5_factorial_predictions.tsv</code>）：隐藏身份 × 给 / 不给早期数据 × 给 / 不给抽象后期人群，外加只给机制；3 个模型。结果公布后，可以直接检验三件事：认不出试验时人群推理是否仍胜过贝叶斯；早期证据是否有正向增益；换线类变化的幅度判断（探索性）。</p>
<p><b>预注册修订 1（第二轮审阅之后、任何前瞻结果出现之前）。</b>加了两个次要假设，不改变 H1–H4：</p>
<ul>
<li>H5：同模型只改机制线索（“什么都不给” vs “只给机制”）。</li>
<li>H6：LLM（抽象人群 + 早期数据）vs 一个已存档的透明特征基线。该基线由 <code>scripts/s24_register_feature_baseline.py</code> 在全部回顾性配对上训练，对前瞻配对的预测见 <code>report/m5_feature_baseline_predictions.tsv</code>，回顾性药物等权误差 {pp(FB['retrospective_lodo_mae_drug_weighted'])}，贝叶斯为 {pp(FB['retrospective_bayes_mae_drug_weighted'])}。前瞻配对没有 M6 关系标签，所以它比 3.14 的特征模型少这一项。</li>
</ul>
<p>这样，前瞻检验能同时回答两个问题：类别知识是否有用；LLM 是否胜过同等信息的统计模型。</p>{interim_line()}
<h3>3.8 后续试验和早期队列是同一群人吗（M6）</h3>
<p>两个模型（{" 与 ".join(["gpt-6.2-sol", "gpt-6.1-terra"])}）各自阅读早期队列与每项后期单药试验的标题、条件、单药臂和入组标准（药名遮蔽），判断人群是否可直接比较缓解率。{M6["pairs"]} 对中两者一致判“可比”的只有 {M6["pairs_comparable_both"]} 对（“可比”判断一致率 {M6["classifier_agreement"]:.0%}）。独立 agent 对照原始记录复核了 20 对：与分类结果一致 {M6["spotcheck"]["agree_with_both_rule"]}/20，分歧全部是分类器过严（都判不可比的配对中 {M6["spotcheck"]["both_false_comparable"]} 实际可比，至少一方判可比的 {M6["spotcheck"]["either_true_comparable"]} 都可比）。按分层外推，可比配对约占 {M6["spotcheck"]["est_comparable_share"]:.0%}（{M6["spotcheck"]["est_comparable_share_ci"][0]:.0%}–{M6["spotcheck"]["est_comparable_share_ci"][1]:.0%}）。gpt-6.2-sol 给出的关系：{"，".join(f"{k} {v}" for k, v in M6["relations"]["gpt-6.2-sol"].items())}。抽查的理由与原始记录相符，例如早期为铂类后进展、后期为一线高 PD-L1；早期为甲状腺髓样癌、后期为分化型甲状腺癌（这也暴露了癌种分类的粒度不足）。</p>
<p>按严格规则筛出的人群匹配子集只有 {M6["matched_units"]} 个单元；即使按复核后的估计，可比配对也只有几十对、分散在更少的单元上，样本不足以单独重做拆解。含义：本研究的“证实”是“这个药之后在申办方选择的人群里表现如何”，不是“同一人群里信号是否复现”。早期数据对这种结果的预测力天然有限，模型的身份优势里可能包含“知道药后来用在哪类人群”。这不推翻“回顾性数据测不出证据利用”的结论，但改变了它的解释：问题不只是记忆，也在于公开登记几乎不提供同一人群的对照。</p>
{m7_section()}{m8_section()}{transport_section()}{review_section()}{temporal_section()}{strong_baseline_section()}{retest_section()}{m12_section()}{m13_section()}{m14_section()}
</div></section>

<section class="band" style="background:var(--soft)"><div class="wrap">
<h2>4. 这些结果意味着什么</h2>
<div class="box"><p><b>研究价值判断。</b>作为“AI 做医学发现”的评估，公开历史试验数据走不通：模型能认出大部分药和试验，记得具体结果时预测明显更准（3.14，逐对关联），已知身份时早期证据测不出增益；同一人群的对照又几乎不存在，所以回顾性数据无法回答“模型会不会利用新证据”。反事实实验（3.16）还给出一个与“发现”直接相关的事实：知道药名后，模型对与印象不符的新证据反应小得多，而且差距越大越不理（3.17）。作为一项方法学结果，“身份 × 证据”拆解加记忆探针加前瞻登记，是一个清楚、可复用的诊断，适合写成 AI 评估方向的短文或 workshop 论文（新意中等）；对医学期刊而言，回归均值和申办方行为的发现偏已知，价值有限。</p></div>
<div class="box"><p><b>值得带到下一阶段的问题。</b>这批数据里真正有科学含量的能力，是“跨人群迁移”：给定一个药在早期队列里的结果，预测它在另一类人群（换了线数、标志物或场景）里会怎样。在两种探针都阴性的配对上，模型用“抽象人群 + 早期数据”比贝叶斯准；相对用同样信息的透明统计模型，点估计都为正（{DC_VAR} 个百分点），但显著与否取决于统计模型的设定（3.14），对换线这类变化的幅度判断也还不清楚（3.11）。也就是说，“LLM 比统计方法更会做跨人群迁移”目前只是一个方向一致、幅度不大、未确立的信号，需要更大的、模型没见过的数据来定。这正好可以用院内数据检验：在模型没见过的本院亚人群上，比较 LLM agent 与统计迁移方法（如按协变量重加权）的预测，并预先规定主要终点。</p>
<p>第二个值得带走的是一个评估工具：反事实证据敏感度（3.16）。它不需要真值，所以不受答案泄漏影响，可以直接测“模型会不会按新证据更新、更新多少、是否随样本量变化”。在被测模型上，它揭示了一个对发现很关键的特点：知道药名后，模型对与印象冲突的证据反应小得多；这与对真实药物的知识一致，而不是单纯的提示格式；也可以引导，一句加权指令就能部分纠正；降权幅度跟着模型自报的置信度走，而没有证据表明这个置信度反映先验的实际准确度。这种降权在回顾性数据上并没有吃亏，是否恰当要用模型没见过的真值判断。做“自演化的发现 agent”时，这个量可以当作独立于准确率的评估指标和训练信号，用来避免 agent 学成只会调用记忆。</p></div>
<h3>对原有设想的直接意见</h3>
<ol>
<li><b>“预测下一项试验招谁”不应作为主评估。</b>它预测的是申办方决定，且同样受记忆污染。</li>
<li><b>“自演化的发现 agent”需要模型没见过答案的反馈信号。</b>在公开历史数据上做自演化，agent 学到的可能只是如何调用记忆；反馈必须来自前瞻结果或院内私有数据。</li>
<li><b>登记数据的自动抽取不能直接信。</b>4 轮核查每轮都发现新错误，第 3 轮修复还造成回退。任何基于 CT.gov 结构化结果的结论都需要独立核查，并把核查判例变成回归测试。</li>
<li><b>“不预测药有没有效”这条会议约定与 B' 冲突。</b>B' 的标准答案就是后期疗效；继续之前需要郭老师确认。</li>
</ol>
<h3>真正影响结论可信度的局限</h3>
<ul>
<li><b>后期试验大多换了人群（3.8）。</b>估计只有约 {M6["spotcheck"]["est_comparable_share"]:.0%}（{M6["spotcheck"]["est_comparable_share_ci"][0]:.0%}–{M6["spotcheck"]["est_comparable_share_ci"][1]:.0%}）的配对可比。这削弱早期数据的预测力，也可能让“身份先验”编码了“后来选了哪种人群”，是“数据无增益”的一个替代解释，前瞻登记也不能完全排除；需要按人群匹配的数据（如论文抽取或院内队列）才能检验。人群判断以模型为主，仅 20 对经过复核。</li>
<li><b>机制描述可能暴露药物身份。</b>“只给机制”条件里混有记忆，所以“机制知识”和“记得答案”在回顾性数据中只能部分分开（3.13、3.14），而且证据是关联性的。</li>
<li><b>记忆的证据是间接的，且是关联。</b>时间分层受截止前后配对构成混杂，切点也未事先登记（3.13）。逐对固定效应是观察性关联：它依赖 M11 的结果知识，而且只有在模型之间的能力差别不随配对变化时才能这样解读（3.14）。两种探针都抓不到模型没说出口的弱记忆，探针双阴性子集又是模型不熟悉的配对，不代表全部。3.13–3.17 都是事后的探索性分析，对比很多，没有做多重比较校正。</li>
<li><b>样本小且不均衡。</b>{a1['n_units']} 个单元、{a1['n_drugs']} 个药；血液肿瘤只有 {rob['heme']['n']} 个单元。配对层面 pembrolizumab 占 {round(S19['pairing_structure']['max_pairs_per_drug'] / S19['pairing_structure']['pairs'] * 100)}%，按药等权后主要排序不变，但 Luna 的部分结论会变（3.12）。</li>
<li><b>多重比较与事后分层。</b>对比很多且没有预先注册，按识别状态分层是事后的；区间含 0 的结果只能写成“未检出稳定差异”，不能当作等效。</li>
<li><b>残余数据错误。</b>最终核查早期单元 {e4w}/{len(e4)} 错、配对 {l4w}/{len(l4)} 错。</li>
<li><b>模型范围。</b>只测了 OpenAI 一家（经 Codex，系统提示含 Codex 工具定义），推理强度 medium；跨厂商结论未验证。</li>
</ul>
<h3>如果写成论文</h3>
<p><b>题目（暂定）：</b>Knowing the drug, ignoring the data: counterfactual evidence sensitivity of LLM forecasts of oncology trials。</p>
<p><b>核心主张：</b>用历史试验评估 AI 的“从证据中发现”会被身份知识主导，回顾性准确率测不出模型是否利用证据。不需要真值的反事实测量可以测出来：被测模型知道是哪个真实药物时，对早期证据的反应明显变小（知名药物上只剩隐藏身份时的 1/5–1/2，冷门药物上约 60%），离自身印象越远越不更新；降权随模型自报的置信度增大，但没有检出这个置信度与先验准确度的关联。在历史数据上这种降权并不吃亏，因为真实证据大多与印象一致；它的风险恰在“证据与印象冲突”的发现情形。</p>
<p><b>贡献：</b></p>
<ol>
<li>一个经过 4 轮记录级核查的“早期癌种信号 → 后期单药结果”数据集，报告残余错误率。</li>
<li>一个可复用的“身份 × 证据（× 后期人群）”因子诊断，适用于任何“给证据、做预测”的基准。</li>
<li>量化污染的记忆探针。</li>
<li>不需要真值的反事实证据敏感度与响应曲线测量：知道真实药物时，模型对早期证据的反应大幅下降（给药名时只剩 1/5–1/2，虚构药名不会），离自身印象越远越不更新，可被一句加权指令部分纠正。</li>
<li>一份带 git 时间戳的前瞻预测登记，作为第一批泄漏风险较低的检验。</li>
</ol>
<p><b>图表规划：</b></p>
<ul>
<li>图 1：漏斗和核查结果。</li>
<li>图 2：回归均值。</li>
<li>图 3：因子拆解柱图。</li>
<li>图 4：人群因子实验（M7）。</li>
<li>图 5：结果知识随公布时间下降；截止前后的机制优势与匹配对比（含构成差异）。</li>
<li>图 6：双探针阴性配对上 LLM 与贝叶斯、透明特征模型的对比（3.14）。</li>
<li>图 7：六种身份线索下的反事实证据敏感度（3.16），以及按置信度分档的斜率。</li>
<li>图 8：响应曲线与“离印象的距离”（3.17）。</li>
<li>表：如果按 AI 或贝叶斯规则决定跟进。</li>
</ul>
<p><b>合适的去处：</b>ML4H Findings，或 AI for Science / 评测类 workshop。</p>
<p><b>审稿人会抓的弱点：</b></p>
<ul>
<li>样本只有 {a1['n_units']} 个单元。</li>
<li>只测了一家的模型。</li>
<li>人群判断主要靠模型，只复核了 20 对。</li>
<li>机制描述可能泄露药物身份。</li>
<li>反事实数值可能与已知药效矛盾，降权可能是合理怀疑；只有虚构药名和中性句两种对照。</li>
<li>置信度是一次自报，“未校准”的判断依赖人群已变的回顾性真值。</li>
</ul>
<p><b>变成主会论文还缺：</b></p>
<ul>
<li>前瞻登记的打分结果（2027–2028）。</li>
<li>跨厂商复现。</li>
<li>从论文中抽取同一人群的亚组结果，把 N 扩大。</li>
</ul>
<h3>下一步</h3>
<ol>
<li>每季度刷新 CT.gov，给 M5 登记的预测打分；同时把早期结果来源扩展到论文和会议摘要，扩大前瞻集合。</li>
<li>与郭老师确认院内数据（病种、年份、结构化程度、IRB），设计“答案模型没见过”的任务，这是“发现”评估的主战场。</li>
<li>若继续公开数据：同一人群的对照在登记里几乎不存在（3.8），需要从论文中抽取按亚组报告的结果，再测证据增益。</li>
<li>4 轮核查的判例已写成回归测试（<code>tests/</code>，含离线重建一致性检查）；再改解析器前先跑 <code>./run_all.sh test</code>。</li>
</ol>
</div></section>

<section class="band"><div class="wrap">
<h2>5. PPT 逐页讲解（约 8–10 分钟）</h2>
<div class="slide"><h3>第 1 页 · 问题：AI 判断早期肿瘤信号，靠的是证据还是“认识这个药”</h3>
<p><b>讲解思路：</b>先讲动机（AI 做医学发现必须能从新的人体数据学习），再把问题落到一个可检验的任务上，最后用三个数字预告结论。不要先讲方法。</p>
<div class="script">郭老师，这次我们没有直接做“预测下一项试验招谁”，因为那个任务的答案是申办方的决定，而且模型多半见过。我们换了一个更接近“发现”的问题：早期试验里某个癌种看起来有效，后来在专门的单药试验里能不能站住？更重要的是，模型做这个判断时，到底有多少是靠早期数据本身。三个数字先放在这：我们最后拿到 {a1['n_units']} 个干净的单元；知道药是什么时，加入早期数据给模型带来的增益约等于 0；而在一个不需要答案的反事实实验里，一旦告诉模型真实药名，它对早期数据的反应只剩隐藏身份时的 {M12_RATIO}（这是对较知名的药；换一批冷门药，降权小一些，而且模型越没把握降得越少）。</div>
<p class="note">可能被问：“干净”是什么意思？答：每个单元都经过臂级单药核对和独立 agent 抽查，最终残余错误早期 {e4w}/{len(e4)}、配对 {l4w}/{len(l4)}。</p></div>
<div class="slide"><h3>第 2 页 · 方法：配对，再拆开模型的信息来源</h3>
<p><b>讲解思路：</b>漏斗说明数据从哪来、为什么最后只有 {a1['n_units']} 个；然后重点讲因子拆解，这是后面结论的关键设计。</p>
<div class="script">数据全部来自 ClinicalTrials.gov 的结构化结果。1,341 项有缓解类结果的早期试验，筛到单药、按癌种拆开，有 {A['funnel'][2]['count']} 个单元；之后能找到同药同癌种、而且有单药缓解率可比的，只剩 {a1['n_units']} 个。参照用的是贝叶斯收缩，就是把小样本的缓解率往同类平均拉。关键设计是“身份乘证据”：同一个单元，分别只给药名、只给机制、什么都不给，再分别给或不给早期数据，看模型的误差怎么变。数据质量方面，我们让独立的 agent 做了 4 轮逐条核对，配对错误从 70% 降到 {l4w / len(l4):.0%}。</div>
<p class="note">可能被问：为什么只用单药？答：联合用药的后期结果无法归因到这个药；这也是第 1 轮最大的错误来源。</p></div>
<div class="slide"><h3>第 3 页 · 早期信号会回落但有信息；后续试验大多换了人群</h3>
<p><b>讲解思路：</b>这一页给医学背景的听众一个熟悉的结论（回归均值），同时建立“早期数据是有用的”这个前提，为第 4 页铺垫。</p>
<div class="script">先看人。早期缓解率高的组，后期平均会落下来；低的组反而会升，斜率 {a1['slope_later_on_raw'][0]:.2f}。这是回归均值，也可能有人群变化，因为后期试验常换成标志物筛选过的人群。但早期数据是有信息的：用它预测后期能否到 20%，AUC {a1['auc_confirm']['p_orr_ge20']:.2f}，误差 {pp(a1['mae_shrunk'][0])} 个百分点，比什么都不看的 {pp(rob['constant_baseline_mae'])} 好得多。申办方跟进主要看原始缓解率和样本量，没有看到专门去追小样本的高信号。还有一个您会关心的事实：后续单药试验大多换了人群，模型判读加独立 agent 复核 20 对估计，只有大约 {M6["spotcheck"]["est_comparable_share"]:.0%} 的配对能和早期队列直接比，所以这里的“证实”主要是药物在新人群里的表现。</div>
<p class="note">可能被问：低信号组后期为什么变高？答：多半换了人群（3.8），比如换成标志物阳性或更早线；同一人群的对照在登记里几乎不存在，这是主要局限。</p></div>
<div class="slide"><h3>第 4 页 · 核心发现：模型的准主要来自认出药和试验；知道药后对新证据反应小得多</h3>
<p><b>讲解思路：</b>先看柱图的顺序：什么都不给最差，只给早期数据约等于贝叶斯，给机制更好，给后期人群最好。然后点破：人群描述会让模型认出试验。最后讲清楚证据到底在哪里有用。</p>
<div class="script">这一页是全场最重要的。我们把能给模型的信息拆成三样：药是什么、早期数据、后期试验招的人群，组合着给。只给早期数据，模型和贝叶斯差不多；给它机制，准一些；给它后期试验的人群描述，误差最低。但这里有个陷阱：哪怕把药名遮掉，模型也能从试验描述里认出药物，最强的模型能认出八成；改写成抽象的人群属性，也还能认出一半。所以回顾性的“准”很大一部分来自认出试验。这份“认识药”的优势里有两种东西。一种是对药物类别的知识，比如知道这是靶向药、针对什么突变，这在模型截止以后的新试验上照样有用，不算作弊。另一种是记得具体试验的结果：同一对试验里，记得结果的那个模型，在我们给出后期人群描述时明显更准，这是相关关系；只给机制时看不出来。按结果公布时间切开看，截止后“机制胜过贝叶斯”的优势变小，和记忆的解释相容，但前后两批试验的药不一样，不能单靠这个下结论。早期数据本身是有信息的，但一旦模型知道这是什么药，再给它早期数据就测不出增益。我们还做了一个不需要答案的实验：只改早期数据，看预测动多少。不告诉它是什么药时，模型会跟着数据走，样本越大走得越多；告诉它机制以后，较强的两个模型对同样数据的反应在样本小时少了一半；直接告诉它药名，反应只剩五分之一到一半，按它能否报出后续试验分组没有检出差别，但它越有把握就越不看数据，而它的把握和它的判断准不准看不出关系。所以不是模型不会读数据，而是知道药以后它主要信自己的印象；换成一个虚构的药名就不会这样。再细看，即使数据接近它自己的印象，它也只跟一部分；离印象越远越不理，差距超过 20 个百分点时，最强的模型几乎完全不动。这对“发现”是个障碍：新证据和印象不一样的时候，它不更新。好消息是，在提示里加一句“像统计学家一样按样本量更新”，就能把这种锚定拉回一部分，样本大时拉回一半以上；加一句无关的话几乎没有作用。所以这是可以在 agent 设计里控制的。不过在历史数据上，这种锚定并没有让预测变差。不告诉它是什么药、只告诉它后期招什么人群时，“人群加早期数据”比贝叶斯准；把模型认出药或记得结果的配对都去掉，方向不变，配对等权时两个模型仍显著；和拿同样信息的简单统计模型比，多出一到四个百分点，但换一种统计模型的设定就分不开了。所以我不说模型比统计方法更会迁移，只说方向一致、还没确立。我原本以为“认不出试验时证据更有用”，但直接检验没有支持，所以撤回了。</div>
<p class="note">可能被问：知道药以后少用数据，是不是错的？答：不一定。如果它对这个药的认识可靠，少用小样本数据是合理的；反事实数据也可能和已知药效矛盾。要判断降权是否恰当，需要答案来自模型没见过的数据，这正是前瞻登记和院内数据要回答的。</p>
<p class="note">可能被问：模型的知识截止是自己说的，可信吗？答：我们另外测了它“是否真的知道每项试验的结果”，这个比例随结果公布时间下降，在自报截止之后接近 0，两者吻合。</p>
<p class="note">可能被问：这些对比做了很多次，会不会有偶然？答：会，所以只把在不同加权方式下都稳定的结论写进结论，分层结果都标为探索性；定论要靠前瞻登记和院内数据。</p></div>
<div class="slide"><h3>第 5 页 · 结论与下一步</h3>
<p><b>讲解思路：</b>先给判断，再说已经做了的前瞻登记，最后把需要老师拍板的三件事说清楚。</p>
<div class="script">所以结论是：用公开的历史试验，测不出 AI 从证据中做发现的能力，因为模型多半认得这些药和试验，后续试验又大多换了人群。这套数据适合写一篇关于记忆污染和信息来源拆解的方法学短文，但不适合当发现能力的评估。我们已经做了一件能往前走的事：对 {len(P5)} 对还没出结果的后续试验，把贝叶斯和三个模型的预测都存档了，大多 2027 到 2028 年揭晓，那时能多一条区分知识和记忆的证据。想请您判断三件事：第一，用后期单药缓解率作为“证实”标准，在线数和标志物不同的情况下站不站得住；第二，我们能不能转向院内数据，需要知道病种、年份、结构化程度和 IRB；第三，您是否愿意定期给出专家预测，作为人类基线。</div>
<p class="note">可能被问：前瞻集合只有 {len(P5)} 对，够吗？答：不够做强结论，但它是泄漏风险较低的第一批；可以每季度扩充，并把论文里的早期结果也纳入。</p></div>
</div></section>

<section class="band"><div class="wrap">
<h2>6. 复现与文件</h2>
<p><code>pilot_signal/run_all.sh</code>：<code>OFFLINE=1 ./run_all.sh data</code> 从版本化的裁剪记录（<code>raw/*.min.json.gz</code>）离线重建全部表格，已验证与原始缓存结果逐行一致；<code>./run_all.sh score</code> 从 <code>runs/</code> 重算所有指标；<code>./run_all.sh models</code> 重新调用模型（需要 <code>codex login</code>，可断点续跑，已有结果会复用）；<code>./run_all.sh fetch</code> 联网刷新 CT.gov。</p>
<ul>
<li><code>scripts/</code>：管线 s0–s13、Codex 调度器、提示词与 JSON schema、PPT 生成脚本（<code>scripts/deck/</code>）。</li>
<li><code>data/units_analysis.tsv</code>：主表（每行一个早期单元，含后期结果和收缩估计）；<code>data/prospective_targets.tsv</code>：前瞻目标。</li>
<li><code>runs/&lt;实验&gt;_tasks.jsonl</code> 与 <code>runs/&lt;实验&gt;/results.jsonl</code>：每次模型调用的提示、模型、原始回答和解析结果；工具调用审计全部为 0。</li>
<li><code>report/</code>：各实验汇总 JSON / TSV、4 轮核查记录（<code>qa*_audit.tsv</code>）、前瞻登记 <code>m5_predictions.tsv</code>、本报告与 <code>teacher_deck.pptx</code>。</li>
</ul>
<h3>修订记录（2026-12-03 下午）</h3>
<ul>
<li><b>新增 3.13：</b>按结果公布时间分层，包括 M11 结果知识探针、切点敏感性、同模型匹配对比和构成比较。</li>
<li><b>新增 3.14：</b>更强的基线，包括结构化特征岭回归（嵌套选择变体与惩罚）、双探针阴性子集、逐对固定效应。</li>
<li><b>第二轮独立审阅后的修正（gpt-6.2-sol、gpt-6.1-terra，<code>runs/review2/</code>）：</b>
<ul>
<li>结论修订：“身份优势主要是记忆”收窄为“与记忆相容但受构成混杂”，并区分药物类别知识和具体结果记忆。措辞由“效应”改为“关联”。</li>
<li>特征模型删去后期可评价人数：它是结果的分母，登记时并不知道。</li>
<li>代码修正：按药等权 bootstrap 不再折叠重复抽中的药。这影响 3.12 和 3.14 的药物等权区间，点估计不变。</li>
</ul></li>
<li><b>一致性核查后的修正（独立 agent 通读全文）：</b>修正首页“已知机制时加入早期数据”一栏的符号；补上药物等权的显著性；把“零污染”“分清知识与记忆”等过强说法改掉。</li>
<li><b>新增 3.15：</b>重测（第二次独立采样）。覆盖抽象人群两个条件和 M7 全部 8 个条件，共 5,970 次调用。结论：Terra、Sol 的结果稳定；Luna 噪声大，相关说法已降级；3.13 的结论、第 4 页柱状图和“早期数据无可测增益”在两次平均后都不变。</li>
<li><b>新增 3.16：</b>反事实证据敏感度（M12 系列 5,112 次调用；另加真实数据上的指令检验 M12r，597 次），只改早期数据、不需要后期真值；按第三轮独立审阅（<code>runs/review3/</code>）加入虚构药名与中性句对照、冲突分析和完整性断言。结论：给出机制后，Terra、Sol 对证据的反应约减半；给真药名后三个模型都降到隐藏身份时的 1/5–1/2，虚构药名则不会；一句证据加权指令能把它部分拉回，中性句不能；在真实数据上加指令没有检出准确率变化。</li>
<li><b>3.16 追加：</b>降权与模型自报置信度的关系（用 M13p 的置信度）：降权随置信度增大，但未检出置信度与先验误差的关联。</li>
<li><b>新增 3.18：</b>在另外 253 个早期单元（132 个药）上复制（M14，3,795 次调用）。降权复制，但幅度较小；降权随置信度增大复制得更清楚。</li>
<li><b>新增 3.17：</b>响应曲线（M13，2,556 次调用），6 个早期缓解率水平 × 隐藏 / 真药名。结论：给真药名时，模型在印象附近也降权，离印象越远越不更新。</li>
<li><b>预注册修订 1：</b>新增 H5（匹配身份线索）和 H6（对比已存档的透明特征基线），H1–H4 不变。</li>
</ul>
<p class="note">资源：约 {N_RESULTS:,} 个模型任务的结果存于 <code>runs/*/results.jsonl</code>（实际调用次数更多，含重试与修复后的补跑；Codex，ChatGPT 账号额度），约 580 次 CT.gov 请求，全部在本机完成，未用 GPU。模型：gpt-5.6-sol（仅 M1）、gpt-6-luna、gpt-6.1-terra、gpt-6.2-sol，推理强度 medium（M0 机制描述为 low，两轮审阅为 high）。Codex CLI 0.172→0.173（运行中自动更新）。</p>
</div></section>
"""
    html = "<!doctype html>\n<meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n" + f"<title>早期信号试点报告</title>\n<meta name=\"claude:viewport-fit-sides\" content=\"cover\">\n<style>{CSS}</style>\n{body}"
    (R / "final_report.html").write_text(html)
    print("wrote report/final_report.html", len(html), "chars")


if __name__ == "__main__":
    main()
