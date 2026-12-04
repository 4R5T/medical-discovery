// Build the 5-slide teacher deck (no template). Usage: NODE_PATH=<dir with pptxgenjs> APPLY_THEME_JS=<apply_theme.js> node build_deck.js ../../report/teacher_deck.pptx
// Numbers come from pilot_signal/report/*.json (v4 pipeline).
const pptxgen = require("pptxgenjs");
const path = require("path");
// apply_theme.js ships with the Claude pptx skill (not vendored here): export APPLY_THEME_JS=/path/to/pptx/scripts/apply_theme.js
const { applyTheme } = require(process.env.APPLY_THEME_JS || "./apply_theme.js");
const fs = require("fs");

const R = path.join(__dirname, "../../report/");
const A = JSON.parse(fs.readFileSync(R + "a_summary.json"));
const M = JSON.parse(fs.readFileSync(R + "m_summary.json"));
const M6 = JSON.parse(fs.readFileSync(R + "m6_population.json"));
const M7 = JSON.parse(fs.readFileSync(R + "m7_population_forecast.json"));
const M8 = JSON.parse(fs.readFileSync(R + "m8_recognition.json"));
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
stat(s, 0.7, 5.1, 3.6, `${A.a1.n_units}`, `个干净的“早期信号→后期结果”单元（${A.a1.n_drugs} 个药）`, false, true);
// error change when early data is ADDED to the mechanism-only prompt = MAE(mech+data) - MAE(mech only) = -contrast
const eg = MODELS.map((m) => -M.m4.contrasts[m].evidence_given_mechanism[0] * 100);
const sgn = (x) => (x > 0 ? "+" : "") + pp(x);
stat(s, 4.8, 5.1, 3.6, "≈0", `已知机制时早期数据的增益：加入后误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点`, true, true);
const M12s = JSON.parse(fs.readFileSync(R + "m12_evidence_sensitivity.json"));
const rr = MODELS.map((m) => M12s.name_identity.cells[m].name_n10.sensitivity[0] / M12s.cells[m].blind_n10.sensitivity[0]);
stat(s, 8.9, 5.1, 3.7, `${Math.round(Math.min(...rr) * 100)}–${Math.round(Math.max(...rr) * 100)}%`, "知道真药名后，预测对早期数据的反应只剩隐藏身份时的这一比例（反事实实验，知名药物；冷门药物约 60%）", false, true);
s.addNotes("一句话：历史试验上，模型的准来自认识药物，早期数据没有可测增益；只改早期数据的反事实实验显示，知道真药名后模型对证据的反应只剩隐藏身份时的 18–52%（知名药物）。");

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
  ["信息拆解", "身份（药名 / 机制 / 隐藏）× 早期数据（给 / 不给）× 后期人群描述（给 / 不给）"],
  ["反事实实验", "只改早期数据（缓解率 10% vs 50%）；比较隐藏、虚构药名、机制、真药名；不需要后期真值"],
  ["数据质量", "独立 agent 逐条核对原始记录；残余错误：早期单元 13%，后续配对 5%"],
];
methods.forEach(([k, v], i) => {
  const y = 3.6 + i * 0.62;
  T(s, k, { x: 0.7, y, w: 1.6, h: 0.5, fontSize: 15, bold: true, color: C.accent1 });
  T(s, v, { x: 2.35, y, w: 10.3, h: 0.5, fontSize: 15, color: C.text1 });
});
s.addNotes("数据只用 CT.gov 结构化结果；单元 = 一个药在一个癌种上的早期缓解人数/可评价人数。后期结果只取经臂级核对的单药组。");

// ---------- 3. Finding 1: retrospective accuracy comes from recognition
pres.addSection({ title: "发现" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "发现" });
s.addText("历史数据里，模型的准来自认出药和试验，测不出它用不用证据", { placeholder: "title" });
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
  showTitle: true, title: `预测后期试验单药缓解率的平均绝对误差（越短越准；3 个模型平均，${M7.pairs} 对）`, titleFontSize: 12, titleColor: HEX.accent2, titleFontFace: "+mn-lt",
  objectName: "information chart",
});
const rf = MODELS.map((m) => M8.recognition[m].drug_named);
const pr = (xs) => `${Math.round(Math.min(...xs) * 100)}–${Math.round(Math.max(...xs) * 100)}%`;
const sc = M6.spotcheck, pct = (v) => Math.round(v * 100);
T(s, "认得药和试验", { x: 8.7, y: 1.65, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `药名遮蔽后，模型仍能从试验描述里认出 ${pr(rf)} 的药物；信息越接近“这是哪项试验”，误差越低。`, { x: 8.7, y: 2.05, w: 4, h: 1.2, fontSize: 13, color: C.text1, valign: "top" });
T(s, "早期数据没有增益", { x: 8.7, y: 3.4, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `已知机制时加入早期数据，误差变化 ${sgn(Math.min(...eg))} 到 ${sgn(Math.max(...eg))} 个百分点，置信区间都含 0。`, { x: 8.7, y: 3.8, w: 4, h: 1.0, fontSize: 13, color: C.text1, valign: "top" });
T(s, "没有同一人群的对照", { x: 8.7, y: 4.95, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `约 ${100 - pct(sc.est_comparable_share)}% 的后续单药试验换了线数、标志物或场景，历史数据里几乎找不到“同一人群复现”的检验。`, { x: 8.7, y: 5.35, w: 4, h: 1.2, fontSize: 13, color: C.text1, valign: "top" });
s.addNotes("历史试验上，模型的准主要来自认出药和试验；已知身份时早期数据测不出增益；后续试验大多换了人群。所以回顾性准确率回答不了“模型会不会利用新证据”。");

// ---------- 4. Finding 2: counterfactual evidence sensitivity
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "发现" });
s.addText("反事实实验：知道是哪个药，模型就少看证据", { placeholder: "title" });
const M12 = JSON.parse(fs.readFileSync(R + "m12_evidence_sensitivity.json"));
const M13 = JSON.parse(fs.readFileSync(R + "m13_response_function.json"));
const M14 = JSON.parse(fs.readFileSync(R + "m14_replication.json"));
const sens = {
  "隐藏身份": (m) => M12.cells[m].blind_n10.sensitivity[0],
  "虚构药名": (m) => M12.controls.cells[m].fake_name_n10.sensitivity[0],
  "机制描述": (m) => M12.cells[m].mech_n10.sensitivity[0],
  "真药名": (m) => M12.name_identity.cells[m].name_n10.sensitivity[0],
  "真药名 + 加权指令": (m) => M12.instruction.cells[m].name_instr_n10.sensitivity[0],
};
const labs = Object.keys(sens);
const SHORT = { "gpt-6-luna": "Luna", "gpt-6.1-terra": "Terra", "gpt-6.2-sol": "Sol" };
s.addChart(pres.charts.BAR, MODELS.map((m) => ({ name: SHORT[m], labels: labs, values: labs.map((k) => +sens[k](m).toFixed(2)) })), {
  x: 0.6, y: 1.55, w: 7.6, h: 5.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent2, HEX.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 10, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 0.7,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt",
  showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: HEX.accent2,
  showTitle: true, title: "只改早期数据时预测跟着动多少（斜率；早期缓解率 10% vs 50%，n=10，71 个单元）", titleFontSize: 12, titleColor: HEX.accent2, titleFontFace: "+mn-lt",
  objectName: "evidence sensitivity chart",
});
const rr10 = MODELS.map((m) => sens["真药名"](m) / sens["隐藏身份"](m));
const rr14 = MODELS.map((m) => M14.models[m].name_slope[0] / M14.models[m].blind_slope[0]);
const rho = MODELS.map((m) => M12.confidence_moderation[m].spearman_conf_drop_n10[0]).concat(MODELS.map((m) => M14.models[m].spearman_conf_drop[0]));
const far = ["gpt-6.1-terra", "gpt-6.2-sol"].map((m) => M13.by_distance[m]["name|>20pp"].slope[0]);
const ins = MODELS.map((m) => M12.instruction.contrasts[m].instr_minus_name_n60[0]);
const f2 = (x) => x.toFixed(2);
T(s, "知道真药名，反应大幅变小", { x: 8.7, y: 1.65, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `只剩隐藏身份时的 ${pr(rr10)}（知名药物）、约 ${Math.round(avg(rr14) * 100)}%（另 ${M14.drugs} 个冷门药）。虚构药名不会这样。`, { x: 8.7, y: 2.05, w: 4, h: 1.0, fontSize: 13, color: C.text1, valign: "top" });
T(s, "越有把握越不看，把握未检出校准", { x: 8.7, y: 3.2, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `降权与自报置信度的相关为 ${f2(Math.min(...rho))}–${f2(Math.max(...rho))}；但置信度与先验准不准未检出关联。离印象超过 20 个百分点的数据，斜率只剩 ${f2(Math.min(...far))}–${f2(Math.max(...far))}。`, { x: 8.7, y: 3.6, w: 4, h: 1.3, fontSize: 13, color: C.text1, valign: "top" });
T(s, "可以引导", { x: 8.7, y: 5.05, w: 4, h: 0.4, fontSize: 15, bold: true, color: C.accent1 });
T(s, `一句“按样本量更新”的指令让 n=60 时的斜率回升 ${f2(Math.min(...ins))}–${f2(Math.max(...ins))}；加一句无关的话几乎没有作用。`, { x: 8.7, y: 5.45, w: 4, h: 1.1, fontSize: 13, color: C.text1, valign: "top" });
s.addNotes("这一页不需要后期真值，所以不受答案泄漏影响。隐藏身份时模型按证据和样本量更新；给出真药名后反应大幅变小，虚构药名不会，说明来自对真实药物的知识。降权跟着模型的自信走，但未检出自信与准确度的关联；与印象冲突越大的证据越被忽略，这正是发现需要的证据。降权是否恰当，要用模型没见过的真值判断。");

// ---------- 5. Conclusion
pres.addSection({ title: "结论" });
s = pres.addSlide({ masterName: "DARK", sectionTitle: "结论" });
s.addText("历史试验测不出 AI 的发现能力；反事实实验能测，并发现它“知道药就少看证据”", { placeholder: "title" });
const P = fs.readFileSync(R + "m5_predictions.tsv", "utf8").trim().split("\n");
const nP = P.length - 1;
const cols = [
  ["结论", "历史试验上的准确率来自认出药和试验，测不出证据利用。反事实实验能测：知道药名后模型对证据的反应大幅降低，越自信降得越多，而这份自信未检出校准；与印象冲突的证据最容易被忽略。"],
  ["已经做了", `${nP} 对“早期单元 → 尚未出结果的后续试验”的预测已存档并预注册（多数 2027–2028 揭晓）；反事实证据敏感度可作为不受答案泄漏影响的评估指标。`],
  ["想请老师判断", "① 能否用院内数据检验“跨人群迁移”（病种、年份、IRB）；② 后期缓解率作“证实”标准是否站得住；③ 是否愿意给出专家预测作人类基线。"],
];
const big = [[pr(rr10), "知道药名后对证据的反应，相对隐藏身份"], [`${nP}`, "对已登记的前瞻预测"], ["3", "件事想请老师判断"]];
cols.forEach(([k, v], i) => {
  const x = 0.7 + i * 4.05;
  T(s, big[i][0], { x, y: 2.95, w: 3.75, h: 0.85, fontSize: 44, bold: true, color: i === 0 ? C.accent1 : C.background1, objectName: "closing stat " + i });
  T(s, big[i][1], { x, y: 3.8, w: 3.75, h: 0.4, fontSize: 13, color: C.accent3 });
  T(s, k, { x, y: 4.35, w: 3.75, h: 0.45, fontSize: 17, bold: true, color: i === 0 ? C.accent1 : C.background1 });
  T(s, v, { x, y: 4.85, w: 3.75, h: 2.2, fontSize: 15, color: C.background1, valign: "top" });
});
s.addNotes("结论：公开历史数据测不出发现能力；反事实证据敏感度能测，并显示被测模型知道药名后对证据大幅降权。下一步是用模型没见过的真值（前瞻登记、院内数据）判断这种降权是否恰当。");

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
