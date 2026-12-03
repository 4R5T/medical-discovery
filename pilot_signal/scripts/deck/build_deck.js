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
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 1.0, w: 11.9, h: 1.7, fontSize: 38, bold: true, color: C.background1, valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 2.75, w: 11.9, h: 0.9, fontSize: 18, color: C.accent3, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.4, w: 11.9, h: 1.1, fontSize: 30, bold: true, color: C.text1, valign: "top", margin: 0 }, text: "" } },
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
stat(s, 4.8, 5.1, 3.6, "≈0", `早期数据带来的增益：加入后误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点`, true, true);
stat(s, 8.9, 5.1, 3.7, `${Math.round(Math.max(...r1) * 100)}%`, "只给药名，记忆最强的模型能报出后续单药试验编号的比例", false, true);
s.addNotes("一句话：被测模型对早期信号能否被证实的判断，几乎全部来自它对药物的已有认识；早期人体数据在此之上没有可测的增益。");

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
s.addText("模型更准，靠的是认识这个药；早期数据没有额外增益", { placeholder: "title" });
const conds = [
  ["常数基线（全体平均）", X.a1_slope_robustness.constant_baseline_mae * 100],
  ["贝叶斯收缩（只用早期数据）", a1.mae_shrunk[0] * 100],
  ["模型：只给早期数据（身份隐藏）", avg(MODELS.map((m) => cell(m, "blind_data")))],
  ["模型：机制 + 早期数据", avg(MODELS.map((m) => cell(m, "masked")))],
  ["模型：只给机制，不给数据", avg(MODELS.map((m) => cell(m, "mech_nodata")))],
  ["模型：药名 + 早期数据", avg(MODELS.map((m) => cell(m, "named")))],
  ["模型：只给药名，不给数据", avg(MODELS.map((m) => cell(m, "name_nodata")))],
];
s.addChart(pres.charts.BAR, [{ name: "平均绝对误差（百分点）", labels: conds.map((c) => c[0]), values: conds.map((c) => +c[1].toFixed(1)) }], {
  x: 0.6, y: 1.55, w: 7.6, h: 5.2, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent1, HEX.accent1, HEX.accent1, HEX.accent1],
  invertedColors: [HEX.accent3], catAxisOrientation: "maxMin",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 12, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 19,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", showLegend: false,
  showTitle: true, title: `预测后期单药缓解率的平均绝对误差（越短越准；3 个模型平均，${a1.n_units} 个单元）`, titleFontSize: 12, titleColor: HEX.accent2, titleFontFace: "+mn-lt",
  objectName: "decomposition chart",
});
const st = X.stratified_by_recall;
const nr = MODELS.map((m) => -st[`${m}|recall=False`].data_gain_given_mech[0] * 100);
T(s, "加入早期数据", { x: 8.7, y: 1.65, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `在已知机制的基础上再给早期数据，误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点（略变差），置信区间都包含 0；模型“认不出”后续试验的单元上也一样（${sgn(Math.min(...nr))} 到 ${sgn(Math.max(...nr))}）。`, { x: 8.7, y: 2.05, w: 4, h: 1.5, fontSize: 13, color: C.text1, valign: "top" });
T(s, "身份隐藏时", { x: 8.7, y: 3.65, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, "只给数据的模型与贝叶斯收缩一样准。扰动实验里它对样本量的反应与贝叶斯方向一致（相关 0.62–0.72）：会用证据，只是在这里证据没增加信息。", { x: 8.7, y: 4.05, w: 4, h: 1.4, fontSize: 13, color: C.text1, valign: "top" });
T(s, "无法区分", { x: 8.7, y: 5.5, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
const TS = X.temporal_split;
T(s, `“机制知识”还是“记得答案”，回顾性数据分不开。时间切分提示记忆占一部分：结果 2023 年后才公布的 ${TS.cells["recent=True"].units} 个单元上，召回下降、身份优势缩小。定论要靠前瞻预测。`, { x: 8.7, y: 5.9, w: 4, h: 1.0, fontSize: 13, color: C.text1, valign: "top" });
s.addNotes("这是全场最重要的一页：信息来源拆解。用药名或机制时误差约 10 个百分点，只给数据约 12.6；把数据叠加上去没有改进，显式贝叶斯混合的最优权重也是忽略数据。");

// ---------- 5. Conclusion
pres.addSection({ title: "结论" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "结论" });
s.addText("公开历史试验测不出“AI 从证据中发现”；需要模型没见过答案的测试场", { placeholder: "title" });
s.addText("结论与下一步", { placeholder: "body" });
const P = fs.readFileSync(R + "m5_predictions.tsv", "utf8").trim().split("\n");
const nP = P.length - 1;
const cols = [
  ["结论", "答案大多已在模型里，后续试验又大多换了人群：基于身份的预测比早期数据准，叠加数据无增益。这套数据适合做记忆污染与元研究，不适合评估发现能力。"],
  ["已经做了", `前瞻预测登记：${nP} 对“早期单元→尚未出结果的单药后续试验”（多数 2027–2028 完成），贝叶斯与 3 个模型的预测已存档并用 git 提交时间做时间戳。`],
  ["想请老师判断", "① 后期单药缓解率作“证实”标准是否站得住（线数 / 标志物）；② 是否转向院内数据：病种、年份、结构化程度、IRB；③ 愿否定期给出专家预测作人类基线。"],
];
cols.forEach(([k, v], i) => {
  const x = 0.7 + i * 4.05;
  T(s, k, { x, y: 3.9, w: 3.75, h: 0.45, fontSize: 17, bold: true, color: i === 0 ? C.accent1 : C.background1 });
  T(s, v, { x, y: 4.4, w: 3.75, h: 2.6, fontSize: 15, color: C.background1, valign: "top" });
});
s.addNotes("结论先说：方向 A（AI 是否被小样本骗）没有空间；公开数据只能支撑小型元研究和污染警示。真正的下一步是前瞻预测与院内数据。");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
