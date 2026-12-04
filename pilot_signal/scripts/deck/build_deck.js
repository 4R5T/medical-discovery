// Build the 5-slide teacher deck on plain white slides, in Chinese or English.
// Usage: NODE_PATH=<dir with pptxgenjs> APPLY_THEME_JS=<apply_theme.js> node build_deck.js zh|en <out.pptx>
// Numbers come from pilot_signal/report/*.json; all wording is in deck_text.js.
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");
// apply_theme.js ships with the Claude pptx skill (not vendored here): export APPLY_THEME_JS=/path/to/pptx/scripts/apply_theme.js
const { applyTheme } = require(process.env.APPLY_THEME_JS || "./apply_theme.js");
const TEXT = require("./deck_text.js");

const LANG = process.argv[2];
if (!TEXT[LANG]) throw new Error(`language must be one of ${Object.keys(TEXT).join(", ")}; got ${LANG}`);
const OUT = process.argv[3] || `teacher_deck_${LANG}.pptx`;

const R = path.join(__dirname, "../../report/");
const load = (f) => JSON.parse(fs.readFileSync(R + f));
const A = load("a_summary.json");
const M = load("m_summary.json");
const M6 = load("m6_population.json");
const M7 = load("m7_population_forecast.json");
const M8 = load("m8_recognition.json");
const M12 = load("m12_evidence_sensitivity.json");
const M13 = load("m13_response_function.json");
const M14 = load("m14_replication.json");
const MODELS = ["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"];
const SHORT = { "gpt-6-luna": "Luna", "gpt-6.1-terra": "Terra", "gpt-6.2-sol": "Sol" };
const EXAMPLE_MODEL = "gpt-6.2-sol";

// ---------- numbers shared by both languages
const avg = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;
const range = (xs, f) => `${f(Math.min(...xs))}–${f(Math.max(...xs))}`;
const pctR = (xs) => range(xs, (v) => Math.round(v * 100)) + "%";
const f2 = (x) => x.toFixed(2);
const sgn = (x) => (x > 0 ? "+" : "") + x.toFixed(1);
const SENS = { // slope of the forecast on early ORR (10% vs 50%), n = 10
  blind: (m) => M12.cells[m].blind_n10.sensitivity[0],
  fake: (m) => M12.controls.cells[m].fake_name_n10.sensitivity[0],
  mech: (m) => M12.cells[m].mech_n10.sensitivity[0],
  name: (m) => M12.name_identity.cells[m].name_n10.sensitivity[0],
  instr: (m) => M12.instruction.cells[m].name_instr_n10.sensitivity[0],
};
const exampleCell = { // mean forecast at early ORR 10% and 50%, per identity cue and early sample size
  blind: (n) => M12.cells[EXAMPLE_MODEL][`blind_n${n}`],
  fake: (n) => M12.controls.cells[EXAMPLE_MODEL][`fake_name_n${n}`],
  name: (n) => M12.name_identity.cells[EXAMPLE_MODEL][`name_n${n}`],
};
const arrow = (c) => `${Math.round(c.pred_lo * 100)}% → ${Math.round(c.pred_hi * 100)}%`;
const F = A.funnel;
const fval = (k) => F.find((r) => r.step.startsWith(k)).count;
const eg = MODELS.map((m) => -M.m4.contrasts[m].evidence_given_mechanism[0] * 100); // error change when early data are added
const N = {
  units: A.a1.n_units,
  drugs: A.a1.n_drugs,
  egLo: sgn(Math.min(...eg)),
  egHi: sgn(Math.max(...eg)),
  rr: pctR(MODELS.map((m) => SENS.name(m) / SENS.blind(m))),
  rr14: `${Math.round(avg(MODELS.map((m) => M14.models[m].name_slope[0] / M14.models[m].blind_slope[0])) * 100)}%`,
  m14drugs: M14.drugs,
  funnel: [fval("early trials with a response"), fval("early units"), fval("units with any later"), A.a1.n_units],
  recog: pctR(MODELS.map((m) => M8.recognition[m].drug_named)),
  changed: 100 - Math.round(M6.spotcheck.est_comparable_share * 100),
  pairs: M7.pairs,
  rho: range(MODELS.map((m) => M12.confidence_moderation[m].spearman_conf_drop_n10[0]).concat(MODELS.map((m) => M14.models[m].spearman_conf_drop[0])), f2),
  far: range(["gpt-6.1-terra", "gpt-6.2-sol"].map((m) => M13.same_format_prior.by_distance[m]["name|>20pp"].slope), f2), // prior elicited in the same format (M13p)
  ins: range(MODELS.map((m) => M12.instruction.contrasts[m].instr_minus_name_n60[0]), f2),
  nP: fs.readFileSync(R + "m5_predictions.tsv", "utf8").trim().split("\n").length - 1,
  ex: Object.fromEntries(Object.entries(exampleCell).map(([k, c]) => [k, { n10: arrow(c(10)), n60: arrow(c(60)) }])),
};
const S = TEXT[LANG](N);

// ---------- deck frame: white slides, no decoration
const THEME = {
  name: "Early Signal Pilot",
  headFontFace: process.env.DECK_FONT || S.meta.font,
  bodyFontFace: process.env.DECK_FONT || S.meta.font,
  colors: { dk1: "1B1F24", lt1: "FFFFFF", dk2: "2B3A46", lt2: "F1F3F5", accent1: "C8102E", accent2: "5B6B78", accent3: "A7B1B9", accent4: "2E7D6B", accent5: "D9DEE2", accent6: "7A1C2B", hlink: "0B5CAD", folHlink: "6B4C9A" },
};
const HEX = THEME.colors;
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = S.meta.title;
const C = pres.SchemeColor;
const BODY = S.meta.bodySize;

pres.defineSlideMaster({
  title: "COVER",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.9, w: 11.9, h: 1.8, fontSize: S.meta.coverSize, bold: true, color: C.text1, valign: "top", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.7, y: 2.8, w: 11.9, h: 0.6, fontSize: 18, color: C.accent2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.7, y: 0.4, w: 11.9, h: 1.05, fontSize: S.meta.titleSize, bold: true, color: C.text1, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: HEX.accent2 },
});

const T = (slide, text, o) => slide.addText(text, { isTextBox: true, margin: 0, fontFace: THEME.bodyFontFace, ...o });
const stat = (slide, x, y, w, num, label, red) => {
  T(slide, num, { x, y, w, h: 0.8, fontSize: 40, bold: true, color: red ? C.accent1 : C.text1, objectName: "stat " + num });
  T(slide, label, { x, y: y + 0.82, w, h: 0.9, fontSize: BODY, color: C.accent2, valign: "top", objectName: "stat label " + num });
};
const heading = (slide, text, x, y, w) => T(slide, text, { x, y, w, h: 0.38, fontSize: 15, bold: true, color: C.accent1 });
const para = (slide, text, x, y, w, h) => T(slide, text, { x, y, w, h, fontSize: BODY, color: C.text1, valign: "top" });
const chartText = { dataLabelFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt", legendFontFace: "+mn-lt" };
const [SEC_Q, SEC_M, SEC_F, SEC_C] = S.sections;

// ---------- 1. Question
pres.addSection({ title: SEC_Q });
let s = pres.addSlide({ masterName: "COVER", sectionTitle: SEC_Q });
s.addText(S.s1.title, { placeholder: "title" });
s.addText(S.s1.subtitle, { placeholder: "body" });
T(s, S.s1.motivation, { x: 0.7, y: 3.55, w: 11.9, h: 1.2, fontSize: 16, color: C.text1, valign: "top" });
S.s1.stats.forEach(([num, label], i) => stat(s, 0.7 + i * 4.1, 5.05, 3.7, num, label, i > 0));
s.addNotes(S.s1.notes);

// ---------- 2. Data and method
pres.addSection({ title: SEC_M });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: SEC_M });
s.addText(S.s2.title, { placeholder: "title" });
N.funnel.forEach((n, i) => {
  const x = 0.7 + i * 3.05;
  const last = i === N.funnel.length - 1;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.65, w: 2.7, h: 1.55, fill: { color: last ? HEX.accent1 : HEX.lt2 }, rectRadius: 0.08, line: { color: last ? HEX.accent1 : HEX.lt2 }, objectName: "funnel box " + i });
  T(s, n.toLocaleString("en-US"), { x: x + 0.2, y: 1.78, w: 2.3, h: 0.7, fontSize: 32, bold: true, color: last ? C.background1 : C.text1 });
  T(s, S.s2.funnel[i], { x: x + 0.2, y: 2.45, w: 2.3, h: 0.7, fontSize: 12, color: last ? C.background1 : C.accent2, valign: "top" });
  if (!last) T(s, "→", { x: x + 2.72, y: 2.1, w: 0.33, h: 0.5, fontSize: 22, color: C.accent3, align: "center" });
});
const kw = S.meta.keyW;
S.s2.methods.forEach(([k, v], i) => {
  const y = 3.6 + i * 0.62;
  T(s, k, { x: 0.7, y, w: kw, h: 0.5, fontSize: 15, bold: true, color: C.accent1 });
  T(s, v, { x: 0.7 + kw + 0.05, y, w: 11.9 - kw - 0.05, h: 0.5, fontSize: 15, color: C.text1 });
});
s.addNotes(S.s2.notes);

// ---------- 3. Finding 1: retrospective accuracy comes from recognition
pres.addSection({ title: SEC_F });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: SEC_F });
s.addText(S.s3.title, { placeholder: "title" });
const c7 = (c) => avg(MODELS.map((m) => (c === "abspop" ? M8.cells[m].blind_nodata_abspop : M7.cells[m][c]) * 100));
const condVals = [c7("blind_nodata_nopop"), c7("blind_data_nopop"), M7.mae_bayes_unit_estimate * 100, c7("mech_nodata_nopop"), c7("abspop"), c7("blind_nodata_pop")];
s.addChart(pres.charts.BAR, [{ name: "MAE (pp)", labels: S.s3.conds, values: condVals.map((v) => +v.toFixed(1)) }], {
  x: 0.6, y: 1.55, w: 7.6, h: 5.2, barDir: "bar", chartColors: [HEX.accent3, HEX.accent3, HEX.accent3, HEX.accent1, HEX.accent1, HEX.accent1],
  catAxisOrientation: "maxMin", showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 12, dataLabelColor: HEX.dk1,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 22,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, showLegend: false,
  showTitle: true, title: S.s3.chartTitle, titleFontSize: 12, titleColor: HEX.accent2, ...chartText, objectName: "information chart",
});
S.s3.boxes.forEach(([h, b], i) => {
  const y = 1.65 + i * 1.65;
  heading(s, h, 8.7, y, 4);
  para(s, b, 8.7, y + 0.42, 4, 1.15);
});
s.addNotes(S.s3.notes);

// ---------- 4. Finding 2: counterfactual evidence sensitivity, with a worked example
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: SEC_F });
s.addText(S.s4.title, { placeholder: "title" });
const LX = 0.7, LW = 5.9;
heading(s, S.s4.exHeader, LX, 1.6, LW);
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: LX, y: 2.02, w: LW, h: 1.12, fill: { color: HEX.lt2 }, line: { color: HEX.lt2 }, rectRadius: 0.06, objectName: "example prompt box" });
const promptRuns = S.s4.prompt.flatMap(([k, v], i) => [
  { text: k, options: { bold: true } },
  { text: v, options: { breakLine: i < S.s4.prompt.length - 1 } },
]);
T(s, promptRuns, { x: LX + 0.15, y: 2.08, w: LW - 0.3, h: 1.0, fontSize: 12, color: C.text1, valign: "middle", paraSpaceAfter: 3, objectName: "example prompt" });
T(s, S.s4.askAgain, { x: LX, y: 3.25, w: LW, h: 0.3, fontSize: 12, italic: true, color: C.accent2, objectName: "example second run" });
const cellOpt = (o) => ({ fontSize: 12, color: C.text1, valign: "middle", ...o });
const exRows = ["blind", "fake", "name"].map((k, i) => {
  const hi = k === "name";
  const o = cellOpt(hi ? { bold: true, color: C.accent1 } : {});
  return [{ text: S.s4.rowLabels[i], options: o }, { text: N.ex[k].n10, options: { ...o, align: "center" } }, { text: N.ex[k].n60, options: { ...o, align: "center" } }];
});
const head = S.s4.tableHead.map((t, i) => ({ text: t, options: cellOpt({ bold: true, color: C.accent2, fill: { color: HEX.lt2 }, align: i ? "center" : "left" }) }));
s.addTable([head, ...exRows], {
  x: LX, y: 3.65, w: LW, colW: [1.7, 2.1, 2.1], rowH: 0.36, fontFace: THEME.bodyFontFace, margin: [0, 0.08, 0, 0.08],
  border: { type: "solid", pt: 0.75, color: HEX.accent5 }, objectName: "example table",
});
T(s, S.s4.caption, { x: LX, y: 5.2, w: LW, h: 0.5, fontSize: 11, color: C.accent2, valign: "top", objectName: "example caption" });
const condKeys = ["blind", "fake", "mech", "name", "instr"];
s.addChart(pres.charts.BAR, MODELS.map((m) => ({ name: SHORT[m], labels: S.s4.condLabels, values: condKeys.map((k) => +SENS[k](m).toFixed(2)) })), {
  x: 6.85, y: 1.55, w: 5.9, h: 4.2, barDir: "col", barGrouping: "clustered", chartColors: [HEX.accent3, HEX.accent2, HEX.accent1],
  showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 9, dataLabelColor: HEX.dk1,
  valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 0.7,
  catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 11,
  showLegend: true, legendPos: "t", legendFontSize: 11, legendColor: HEX.accent2,
  showTitle: true, title: S.s4.chartTitle, titleFontSize: 12, titleColor: HEX.accent2, ...chartText, objectName: "evidence sensitivity chart",
});
S.s4.boxes.forEach(([h, b], i) => {
  const x = 0.7 + i * 4.05;
  heading(s, h, x, 5.85, 3.8);
  T(s, b, { x, y: 6.23, w: 3.8, h: 0.72, fontSize: 12, color: C.text1, valign: "top" });
});
s.addNotes(S.s4.notes);

// ---------- 5. Conclusion
pres.addSection({ title: SEC_C });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: SEC_C });
s.addText(S.s5.title, { placeholder: "title" });
S.s5.cols.forEach(([k, v], i) => {
  const x = 0.7 + i * 4.05;
  T(s, S.s5.big[i][0], { x, y: 1.9, w: 3.75, h: 0.85, fontSize: 44, bold: true, color: i === 0 ? C.accent1 : C.text1, objectName: "closing stat " + i });
  T(s, S.s5.big[i][1], { x, y: 2.75, w: 3.75, h: 0.4, fontSize: BODY, color: C.accent2 });
  T(s, k, { x, y: 3.4, w: 3.75, h: 0.45, fontSize: 17, bold: true, color: i === 0 ? C.accent1 : C.text1 });
  T(s, v, { x, y: 3.9, w: 3.75, h: 2.9, fontSize: 14, color: C.text1, valign: "top", paraSpaceAfter: 6 });
});
s.addNotes(S.s5.notes);

// Slide titles and talk scripts, read by s13_report.py so the HTML walkthrough matches the deck.
const SIDECAR = OUT.replace(/\.pptx$/, "") + ".notes.json";
const sidecar = { lang: LANG, slides: ["s1", "s2", "s3", "s4", "s5"].map((k) => ({ title: S[k].title, notes: S[k].notes })) };

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  fs.writeFileSync(SIDECAR, JSON.stringify(sidecar, null, 1) + "\n");
  console.log("wrote", OUT, "and", SIDECAR);
})().catch((e) => {
  console.error("deck build failed:", e);
  process.exit(1);
});
