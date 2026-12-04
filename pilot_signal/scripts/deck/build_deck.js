// Build the 5-slide teacher deck (no template). Usage: NODE_PATH=<dir with pptxgenjs> APPLY_THEME_JS=<apply_theme.js> node build_deck.js ../../report/teacher_deck.pptx
// bins.json is written by a small pandas snippet (see report: early-ORR bins of the 71 comparable units). Numbers come from pilot_signal/report/*.json (v4 pipeline).
const pptxgen = require("pptxgenjs");
const path = require("path");
// apply_theme.js ships with the Claude pptx skill (not vendored here): export APPLY_THEME_JS=/path/to/pptx/scripts/apply_theme.js
const { applyTheme } = require(process.env.APPLY_THEME_JS || "./apply_theme.js");
const fs = require("fs");

const R = path.join(__dirname, "../../report/");
const A = JSON.parse(fs.readFileSync(R + "a_summary.json"));
const M = JSON.parse(fs.readFileSync(R + "m_summary.json"));
const X = JSON.parse(fs.readFileSync(R + "s11_extra.json"));
const M6 = JSON.parse(fs.readFileSync(R + "m6_population.json"));
const M7 = JSON.parse(fs.readFileSync(R + "m7_population_forecast.json"));
const M8 = JSON.parse(fs.readFileSync(R + "m8_recognition.json"));
const M10 = JSON.parse(fs.readFileSync(R + "m10_leak_summary.json"));
const S22 = JSON.parse(fs.readFileSync(R + "s22_temporal.json"));
const OUT = process.argv[2] || "deck.pptx";

const THEME = {
  name: "Early Signal Pilot",
  headFontFace: process.env.DECK_FONT || "PingFang SC",
  bodyFontFace: process.env.DECK_FONT || "PingFang SC",
  colors: { dk1: "1B1F24", lt1: "FFFFFF", dk2: "2B3A46", lt2: "F1F3F5", accent1: "C8102E", accent2: "5B6B78", accent3: "A7B1B9", accent4: "2E7D6B", accent5: "D9DEE2", accent6: "7A1C2B", hlink: "0B5CAD", folHlink: "6B4C9A" },
};
const HEX = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "早期信号可行性试点";
const C = pres.SchemeColor;

pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.0, w: 11.9, h: 1.7, fontSize: 38, bold: true, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 2.75, w: 11.9, h: 0.9, fontSize: 18, color: C.accent3, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.4, w: 11.9, h: 1.1, fontSize: 30, bold: true, color: C.text1, valign: "top", align: "left", margin: 0 }, text: "" } },
    { text: { text: "早期信号试点 · 2026-12", options: { x: 0.7, y: 7.0, w: 6, h: 0.3, fontSize: 10, color: C.accent2, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: HEX.accent2 },
});

const T = (slide, text, o) => slide.addText(text, { isTextBox: true, margin: 0, fontFace: THEME.bodyFontFace, ...o });
const stat = (slide, x, y, w, num, label, red, dark) => {
  T(slide, num, { x, y, w, h: 0.8, fontSize: 40, bold: true, color: red ? C.accent1 : (dark ? C.background1 : C.text1), objectName: "stat " + num });
  T(slide, label, { x, y: y + 0.82, w, h: 0.75, fontSize: 13, color: dark ? C.accent3 : C.accent2, valign: "top", objectName: "stat label " + num });
};
const avg = (arr) => arr.reduce((a, b) => a + b, 0) / arr.length;
const cell = (m, v) => M.m4.cells[`${m}|${v}`].mae * 100;
const MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"];
const pp = (x) => x.toFixed(1);

// ---------- 1. Title + motivation
pres.addSection({ title: "问题" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "问题" });
s.addText("AI 判断早期肿瘤信号，靠的是证据还是“认识这个药”？", { placeholder: "title" });
s.addText("可行性试点 · ClinicalTrials.gov 公开数据 · Codex 上的 GPT-6 系列模型", { placeholder: "body" });
T(s, "如果 AI 要做医学发现，它必须能从新的人体数据里学到东西。我们检验：模型预测“早期试验里某癌种的疗效信号，后来会不会在专门的单药试验中站住”时，有多少本事来自早期数据本身。", { x: 0.7, y: 3.75, w: 11.9, h: 1.1, fontSize: 16, color: C.background1, valign: "top" });
const r1 = M.m1b.per_model.map((r) => r.nct_recall);
stat(s, 0.7, 5.1, 3.6, `${A.a1.n_units}`, `个干净的“早期信号→后期结果”单元（${A.a1.n_drugs} 个药）`, false, true);
// error change when early data is ADDED to the mechanism-only prompt = MAE(mech+data) - MAE(mech only) = -contrast
const eg = MODELS.map((m) => -M.m4.contrasts[m].evidence_given_mechanism[0] * 100);
const sgn = (x) => (x > 0 ? "+" : "") + pp(x);
stat(s, 4.8, 5.1, 3.6, "≈0", `已知机制时早期数据的增益：加入后误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点`, true, true);
const M12s = JSON.parse(fs.readFileSync(R + "m12_evidence_sensitivity.json"));
const rr = MODELS.map((m) => M12s.name_identity.cells[m].name_n10.sensitivity[0] / M12s.cells[m].blind_n10.sensitivity[0]);
stat(s, 8.9, 5.1, 3.7, `${Math.round(Math.min(...rr) * 100)}–${Math.round(Math.max(...rr) * 100)}%`, "知道真药名后，预测对早期数据的反应只剩隐藏身份时的这一比例（反事实实验，知名药物；冷门药物约 60%）", false, true);
s.addNotes("一句话：被测模型对早期信号能否被证实的判断，几乎全部来自它对药物的已有认识；早期人体数据在此之上没有可测的增益。反事实实验显示，知道真药名后它对早期数据的反应只剩隐藏身份时的 18–52%。");

// ---------- 2. Data and method
pres.addSection({ title: "方法" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "方法" });
s.addText("把早期信号与后来结果配对，再拆开模型的信息来源", { placeholder: "title" });
const F = A.funnel;
const fval = (k) => F.find((r) => r.step.startsWith(k)).count;
const steps = [
  [fval("early trials with a response"), "早期肿瘤试验\n有缓解类结果"],
  [fval("early units"), "单药 × 癌种\n早期单元"],
  [fval("units with any later"), "之后有同药\n同癌种试验"],
  [A.a1.n_units, "后期有可比的\n单药缓解率"],
];
steps.forEach(([n, lab], i) => {
  const x = 0.7 + i * 3.05;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.65, w: 2.7, h: 1.55, fill: { color: i === 3 ? HEX.accent1 : HEX.lt2 }, rectRadius: 0.08, line: { color: i === 3 ? HEX.accent1 : HEX.lt2 }, objectName: "funnel box " + i });
  T(s, n.toLocaleString("en-US"), { x: x + 0.2, y: 1.78, w: 2.3, h: 0.7, fontSize: 32, bold: true, color: i === 3 ? C.background1 : C.text1 });
  T(s, lab, { x: x + 0.2, y: 2.45, w: 2.3, h: 0.7, fontSize: 13, color: i === 3 ? C.background1 : C.accent2, valign: "top" });
  if (i < 3) T(s, "→", { x: x + 2.72, y: 2.1, w: 0.33, h: 0.5, fontSize: 22, color: C.accent3, align: "center" });
});
const methods = [
  ["参照", "经验贝叶斯收缩：把小样本缓解率按实体瘤 / 血液肿瘤分别往平均拉"],
  ["模型", "GPT-6 Luna、6.1 Terra、6.2 Sol（Codex，关闭联网与工具，逐次审计）"],
  ["因子拆解", "身份（药名 / 只给机制 / 完全隐藏）× 证据（给 / 不给早期数据）"],
  ["对照实验", "记忆探针；只改样本量或对调癌种的扰动；与申办方实际选择比较"],
  ["数据质量", "独立 agent 4 轮逐条核对原始记录；最终残余错误：早期单元 13%，后续配对 5%"],
];
methods.forEach(([k, v], i) => {
  const y = 3.6 + i * 0.62;
  T(s, k, { x: 0.7, y, w: 1.6, h: 0.5, fontSize: 15, bold: true, color: C.accent1 });
  T(s, v, { x: 2.35, y, w: 10.3, h: 0.5, fontSize: 15, color: C.text1 });
});
s.addNotes("数据只用 CT.gov 结构化结果；单元 = 一个药在一个癌种上的早期缓解人数/可评价人数。后期结果只取经臂级核对的单药组。");

// ---------- 3. Finding 1: early signals regress
pres.addSection({ title: "发现" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "发现" });
s.addText("早期信号会回落但有信息；后续试验大多换了人群", { placeholder: "title" });
const BIN = JSON.parse(fs.readFileSync(path.join(__dirname, "bins.json")));
s.addChart(pres.charts.BAR, [
  { name: "早期原始缓解率", labels: BIN.labels, values: BIN.raw },
  { name: "后期单药缓解率", labels: BIN.labels, values: BIN.later },
], {
  x: 0.6, y: 1.55, w: 7.2, h: 5.1, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0%", dataLabelFontSize: 12, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMaxVal: 0.75, valAxisMinVal: 0,
  catAxisLabelColor: HEX.accent2, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt",
  showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: HEX.accent2,
  showTitle: true, title: "按早期原始缓解率分组（单元数见横轴）", titleFontSize: 13, titleColor: HEX.accent2, titleFontFace: "+mn-lt",
  objectName: "regression chart",
});
const a1 = A.a1, a2 = A.a2;
stat(s, 8.3, 1.7, 4.3, a1.slope_later_on_raw[0].toFixed(2), `回归斜率（95% CI ${a1.slope_later_on_raw[1].toFixed(2)}–${a1.slope_later_on_raw[2].toFixed(2)}）：早期高的会落，低的会升`, true);
stat(s, 8.3, 3.4, 4.3, a1.auc_confirm.p_orr_ge20.toFixed(2), `早期数据预测“后期 ≥20%”的 AUC；常数基线误差 ${pp(X.a1_slope_robustness.constant_baseline_mae * 100)}，贝叶斯 ${pp(a1.mae_shrunk[0] * 100)} 个百分点`);
const hi = a2.high_raw_ge30_by_n;
const sc = M6.spotcheck, pct = (v) => Math.round(v * 100);
stat(s, 8.3, 5.1, 4.3, `约 ${100 - pct(sc.est_comparable_share)}%`, `后期单药试验换了人群（线数、标志物或场景）的配对比例；模型判读 + 20 对复核，区间 ${100 - pct(sc.est_comparable_share_ci[1])}–${100 - pct(sc.est_comparable_share_ci[0])}%`, true);
s.addNotes(`早期数据本身有信息（比常数好），回落是统计规律。后续单药试验大多换了人群，所以“证实”主要是药在新人群里的表现。申办方跟进主要看原始值和样本量：早期 ≥30% 的单元，n=5–9 跟进 ${Math.round(hi[0].followed_any * 100)}%，n≥20 跟进 ${Math.round(hi[2].followed_any * 100)}%。`);

// ---------- 4. Finding 2: decomposition
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "发现" });
s.addText("模型的准主要来自认出药和试验；知道药后对新证据反应小得多", { placeholder: "title" });
const c7 = (c) => avg(MODELS.map((m) => (c === "abspop" ? M8.cells[m].blind_nodata_abspop : M7.cells[m][c]) * 100));
const conds = [
  ["什么都不给", c7("blind_nodata_nopop")],
  ["只给早期数据（身份隐藏）", c7("blind_data_nopop")],
  ["贝叶斯收缩（早期数据）", M7.mae_bayes_unit_estimate * 100],
  ["只给机制", c7("mech_nodata_nopop")],
  ["只给后期人群（抽象属性）", c7("abspop")],
  ["只给后期人群（试验描述全文）", c7("blind_nodata_pop")],
];
s.addChart(pres.charts.BAR, [{ name: "平均绝对误差（百分点）", labels: conds.map((c) => c[0]), values: conds.map((c) => +c[1].toFixed(1)) }], {
  x: 0.6, y: 1.55, w: 7.6, h: 5.2, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent1, HEX.accent1, HEX.accent1],
  catAxisOrientation: "maxMin", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 12, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 22,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", showLegend: false,
  showTitle: true, title: `预测具体后期试验单药缓解率的平均绝对误差（越短越准；3 个模型平均，${M7.pairs} 对）`, titleFontSize: 12, titleColor: HEX.accent2, titleFontFace: "+mn-lt",
  objectName: "information chart",
});
const rf = MODELS.map((m) => M8.recognition[m].drug_named), ra = MODELS.map((m) => M8.recognition_from_abstract[m].drug_named);
const un = MODELS.map((m) => M8.by_abstract_recognition[`${m}|recognised=False`].abs_pop_plus_data_vs_bayes[0] * 100);
const ug = MODELS.map((m) => M8.by_abstract_recognition[`${m}|recognised=False`].evidence_gain_given_abs_pop[0] * 100);
const pr = (xs) => `${Math.round(Math.min(...xs) * 100)}–${Math.round(Math.max(...xs) * 100)}%`;
T(s, "会被认出；记得结果时更准", { x: 8.7, y: 1.65, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
const KF = JSON.parse(fs.readFileSync(R + "s23_strong_baseline.json")).knowledge_within_pair_fe;
const kf = ["mech_nodata_pop", "blind_nodata_pop", "blind_data_pop", "mech_data_pop"].map((c) => KF[c][0] * 100);
T(s, `药名遮蔽后仍能认出 ${pr(rf)} 的药物。同一配对上，记得该试验结果的模型在给出后期人群描述时准 ${pp(Math.min(...kf))}–${pp(Math.max(...kf))} 个百分点；只给机制时检测不到。`, { x: 8.7, y: 2.05, w: 4, h: 1.3, fontSize: 13, color: C.text1, valign: "top" });
T(s, "已知身份时", { x: 8.7, y: 3.45, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
const M12 = JSON.parse(fs.readFileSync(R + "m12_evidence_sensitivity.json"));
const sb10 = ["gpt-6.1-terra", "gpt-6.2-sol"].map((m) => M12.cells[m].blind_n10.sensitivity[0]), sm10 = ["gpt-6.1-terra", "gpt-6.2-sol"].map((m) => M12.cells[m].mech_n10.sensitivity[0]);
const sn10 = ["gpt-6.1-terra", "gpt-6.2-sol"].map((m) => M12.name_identity.cells[m].name_n10.sensitivity[0]);
const f2 = (x) => x.toFixed(2);
T(s, `给机制时加入早期数据，误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点，区间都含 0。反事实实验只改早期数据：Terra、Sol 对数据的反应在隐藏身份时为 ${f2(Math.min(...sb10))}–${f2(Math.max(...sb10))}，给机制 ${f2(Math.min(...sm10))}–${f2(Math.max(...sm10))}，给药名 ${f2(Math.min(...sn10))}–${f2(Math.max(...sn10))}。`, { x: 8.7, y: 3.85, w: 4, h: 1.3, fontSize: 13, color: C.text1, valign: "top" });
const S23 = JSON.parse(fs.readFileSync(R + "s23_strong_baseline.json"));
const dc = MODELS.map((m) => S23.llm_vs_feature[m].doubly_clean);
const lb = dc.map((d) => d.llm_better_than_bayes[0] * 100);
const lf = MODELS.flatMap((m) => Object.values(S23.llm_minus_each_variant[m].doubly_clean).map((v) => v[0] * 100));
const lbSig = dc.filter((d) => d.llm_better_than_bayes[1] > 0).length;
const lbSigDw = dc.filter((d) => d.llm_better_than_bayes_drug_weighted[1] > 0).length;
const S25 = JSON.parse(fs.readFileSync(R + "s25_retest.json"));
const lbSigDwAvg = MODELS.filter((m) => S25.results[m].pred_avg.double_negative.llm_vs_bayes_drug_weighted[1] > 0).length;
T(s, "不给身份时", { x: 8.7, y: 5.25, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `在两种探针都阴性的配对上，“抽象人群 + 早期数据”比贝叶斯准 ${pp(Math.min(...lb))}–${pp(Math.max(...lb))} 个百分点（配对等权 ${lbSig}/3 显著，药物等权 ${lbSigDw}/3，重测平均 ${lbSigDwAvg}/3）；相对同等信息的透明统计模型多 ${Math.round(Math.min(...lf))}–${Math.round(Math.max(...lf))} 个百分点，显著与否取决于统计模型的设定。`, { x: 8.7, y: 5.65, w: 4, h: 1.3, fontSize: 13, color: C.text1, valign: "top" });
s.addNotes("全场最重要的一页。信息越接近“这是哪项试验”，误差越低；但认出试验不是推理。早期数据单独有信息，已知身份时检测不到增益；“认不出时证据更有用”经直接交互检验不成立，已撤回。记得具体结果与更准的预测相关（逐对关联，非因果）。");

// ---------- 5. Conclusion
pres.addSection({ title: "结论" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "结论" });
s.addText("公开历史试验测不出“AI 从证据中发现”；需要模型没见过答案的测试场", { placeholder: "title" });
const P = fs.readFileSync(R + "m5_predictions.tsv", "utf8").trim().split("\n");
const nP = P.length - 1;
const cols = [
  ["结论", "公开历史试验里，模型的准主要来自认出药和试验，后续试验又大多换了人群；已知身份时早期证据测不出增益；反事实实验显示，知道药名后模型越自信越不看新证据。这套数据测不出发现能力，但指向了下一个问题：跨人群迁移。"],
  ["已经做了", `前瞻预测登记：${nP} 对“早期单元→尚未出结果的单药后续试验”（多数 2027–2028 完成），其中 ${M10.clean_pairs} 对经探针未见已发表结果；贝叶斯、透明统计基线与 3 个模型的预测（含因子条件）已存档，分析规则已预注册。`],
  ["想请老师判断", "① 用院内数据检验“跨人群迁移”：在模型没见过的本院亚人群上预测疗效，可行吗（病种、年份、IRB）；② 后期缓解率作“证实”标准是否站得住；③ 愿否定期给出专家预测作人类基线。"],
];
const big = [[`${pr(rf)}`, "药名遮蔽后仍能认出药物的试验比例"], [`${nP}`, "对已登记的前瞻预测"], ["3", "件事想请老师判断"]];
cols.forEach(([k, v], i) => {
  const x = 0.7 + i * 4.05;
  T(s, big[i][0], { x, y: 2.95, w: 3.75, h: 0.85, fontSize: 44, bold: true, color: i === 0 ? C.accent1 : C.background1, objectName: "closing stat " + i });
  T(s, big[i][1], { x, y: 3.8, w: 3.75, h: 0.4, fontSize: 13, color: C.accent3 });
  T(s, k, { x, y: 4.35, w: 3.75, h: 0.45, fontSize: 17, bold: true, color: i === 0 ? C.accent1 : C.background1 });
  T(s, v, { x, y: 4.85, w: 3.75, h: 2.2, fontSize: 16, color: C.background1, valign: "top" });
});
s.addNotes("结论先说：公开历史数据测不出模型对证据的利用，因为答案和人群信息已在模型里。已做的是有泄漏标记的前瞻登记；下一步是在院内数据上检验跨人群迁移。");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
