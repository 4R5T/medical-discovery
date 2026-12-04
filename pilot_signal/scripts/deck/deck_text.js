// All slide text for the teacher deck, per language. build_deck.js computes the numbers (N) from report/*.json;
// this file only turns them into words, so the two language versions share one layout and one set of numbers.

const zh = (N) => ({
  meta: { title: "早期信号可行性试点", font: "PingFang SC", titleSize: 30, coverSize: 38, keyW: 1.6, bodySize: 13 },
  sections: ["问题", "方法", "发现", "结论"],
  s1: {
    title: "AI 判断早期肿瘤信号，靠的是证据还是“认识这个药”？",
    subtitle: "可行性试点 · ClinicalTrials.gov 公开数据 · Codex 上的 GPT-6 系列模型",
    motivation: "如果 AI 要做医学发现，它必须能从新的人体数据里学到东西。我们检验：模型预测“早期试验里某癌种的疗效信号，后来会不会在专门的单药试验中站住”时，有多少本事来自早期数据本身。",
    stats: [
      [`${N.units}`, `个干净的“早期信号→后期结果”单元（${N.drugs} 个药）`],
      ["≈0", `已知机制时早期数据的增益：加入后误差变化 ${N.egLo} 到 ${N.egHi} 个百分点`],
      [N.rr, `知道真药名后，预测对早期数据的反应只剩隐藏身份时的这一比例（反事实实验，知名药物；冷门药物约 ${N.rr14}）`],
    ],
    notes: `郭老师，这次我们问的是一个“发现”的前提：AI 能不能从新的人体数据里学到东西。具体任务是，早期试验里某个癌种看起来有效，后来在专门的单药试验里能不能站住。我们关心的不只是模型准不准，而是它的判断有多少来自早期数据本身。三个数字先放在这：我们拿到 ${N.units} 个核查过的单元；知道药是什么时，加入早期数据的增益约等于 0；在一个不需要答案的反事实实验里，告诉模型真实药名后，它对早期数据的反应只剩隐藏身份时的 ${N.rr}。`,
  },
  s2: {
    title: "把早期信号与后来结果配对，再拆开模型的信息来源",
    funnel: ["早期肿瘤试验\n有缓解类结果", "单药 × 癌种\n早期单元", "之后有同药\n同癌种试验", "后期有可比的\n单药缓解率"],
    methods: [
      ["参照", "经验贝叶斯收缩：把小样本缓解率按实体瘤 / 血液肿瘤分别往平均拉"],
      ["模型", "GPT-6 Luna、6.1 Terra、6.2 Sol（Codex，关闭联网与工具，逐次审计）"],
      ["信息拆解", "身份（药名 / 机制 / 隐藏）× 早期数据（给 / 不给）× 后期人群描述（给 / 不给）"],
      ["反事实实验", "只改早期数据（缓解率 10% vs 50%）；比较隐藏、虚构药名、机制、真药名；不需要后期真值"],
      ["数据质量", "独立 agent 逐条核对原始记录；残余错误：早期单元 13%，后续配对 5%"],
    ],
    notes: `数据来自 ClinicalTrials.gov 的结构化结果。${N.funnel[0].toLocaleString("en-US")} 项有缓解类结果的早期试验，按单药和癌种拆成单元，最后有可比后期单药缓解率的是 ${N.units} 个。参照是贝叶斯收缩。我们做了两类实验。第一类是信息拆解：分别给或不给药名、机制、早期数据、后期人群描述，看误差怎么变。第二类是反事实实验：其他都不变，只把早期缓解率换成 10% 或 50%，看预测跟着动多少。第二类不需要后期真值，所以模型记得答案也没用。`,
  },
  s3: {
    title: "历史数据里，模型的准来自认出药和试验，测不出它用不用证据",
    conds: ["什么都不给", "只给早期数据（身份隐藏）", "贝叶斯收缩（早期数据）", "只给机制", "只给后期人群（抽象属性）", "只给后期人群（试验描述全文）"],
    chartTitle: `预测后期试验单药缓解率的平均绝对误差（越短越准；3 个模型平均，${N.pairs} 对）`,
    boxes: [
      ["认得药和试验", `药名遮蔽后，模型仍能从试验描述里认出 ${N.recog} 的药物；信息越接近“这是哪项试验”，误差越低。`],
      ["早期数据没有增益", `已知机制时加入早期数据，误差变化 ${N.egLo} 到 ${N.egHi} 个百分点，置信区间都含 0。`],
      ["没有同一人群的对照", `约 ${N.changed}% 的后续单药试验换了线数、标志物或场景，历史数据里几乎找不到“同一人群复现”的检验。`],
    ],
    notes: `柱图是预测后期缓解率的误差，越短越准。什么都不给最差；只给早期数据和贝叶斯差不多；给机制更好；给后期试验的人群描述最好。但这有个问题：人群描述会暴露身份，药名遮掉以后，模型仍能认出 ${N.recog} 的药。已知机制时再加早期数据，误差没有改善。另外，约 ${N.changed}% 的后续试验换了人群，历史数据里几乎没有同一人群的对照。所以在历史数据上，我们测不出模型会不会用证据。`,
  },
  s4: {
    title: "反事实实验：知道是哪个药，模型就少看证据",
    exHeader: "例子：只改早期结果，问同一个问题",
    prompt: [
      ["药物：", "［隐藏 / 虚构药名 / 真药名］"],
      ["早期试验：", "60 名［某癌种］患者单用此药，6 人有效（10%）"],
      ["问题：", "之后另一项单用此药、同一癌种的试验，有效率是多少？"],
    ],
    askAgain: "再问一次，只把 6/60 换成 30/60（50%），其他不变。",
    tableHead: ["告诉模型的身份", "10 人：1 vs 5 有效", "60 人：6 vs 30 有效"],
    rowLabels: ["隐藏（“药物 X”）", "虚构药名", "真药名"],
    caption: `Sol 在 ${N.units} 个单元上的平均预测。不需要真值：只看数据变了，回答变不变。`,
    condLabels: ["隐藏身份", "虚构药名", "机制描述", "真药名", "真药名 + 指令"],
    chartTitle: `斜率 = 预测变化 ÷ 早期数据变化（10%→50%，n=10，${N.units} 个单元）`,
    boxes: [
      ["知道真药名，反应大幅变小", `只剩隐藏身份时的 ${N.rr}（知名药物）、约 ${N.rr14}（另 ${N.m14drugs} 个冷门药）。虚构药名不会这样。`],
      ["越有把握越不看，把握未检出校准", `降权与自报置信度的相关为 ${N.rho}；置信度与先验准不准未检出关联。离印象超过 20 个百分点的数据，斜率只剩 ${N.far}。`],
      ["可以引导", `一句“按样本量更新”的指令让 n=60 时的斜率回升 ${N.ins}；加一句无关的话几乎没有作用。`],
    ],
    notes: `这一页不需要答案。先看左边的例子：同一个问题问两次，只把早期结果从“60 人里 6 人有效”换成“30 人有效”，其他完全不变。不告诉是什么药时，Sol 的预测是 ${N.ex.blind.n60}，跟着数据走；编一个假药名也一样，${N.ex.fake.n60}；告诉它真实药名，只有 ${N.ex.name.n60}，不管数据好坏，都停在它对这个药的印象附近。右边柱图把这个比较推广到三个模型和五种身份线索，柱子越高说明越跟着数据走。隐藏身份时，三个模型都会跟着数据走，样本越大走得越多；告诉真实药名，反应只剩隐藏时的 ${N.rr}；换成虚构药名就不会，说明是因为它认识这个药。再细看两点：一是它越有把握越不看数据，但它的把握和它判断准不准看不出关系；二是数据离它的印象越远，越被忽略，差距超过 20 个百分点时，最强的模型几乎完全不动。这对“发现”是个障碍，因为发现恰恰是证据和印象不一样的时候。好消息是，提示里加一句“按样本量更新”，就能拉回一部分；加一句无关的话几乎没有作用。所以这是 agent 设计里可以控制的。`,
  },
  s5: {
    title: "历史试验测不出 AI 的发现能力；反事实实验能测，并发现它“知道药就少看证据”",
    big: [[N.rr, "知道药名后对证据的反应，相对隐藏身份"], [`${N.nP}`, "对已登记的前瞻预测"], ["3", "件事想请老师判断"]],
    cols: [
      ["结论", "历史试验上的准确率来自认出药和试验，测不出证据利用。反事实实验能测：知道药名后模型对证据的反应大幅降低，越自信降得越多，而这份自信未检出校准；与印象冲突的证据最容易被忽略。"],
      ["已经做了", `${N.nP} 对“早期单元 → 尚未出结果的后续试验”的预测已存档并预注册（多数 2027–2028 揭晓）；反事实证据敏感度可作为不受答案泄漏影响的评估指标。`],
      ["想请老师判断", "① 能否用院内数据检验“跨人群迁移”（病种、年份、IRB）\n② 后期缓解率作“证实”标准是否站得住\n③ 是否愿意给出专家预测作人类基线"],
    ],
    notes: `结论是：用公开的历史试验，测不出 AI 的发现能力，因为模型的准来自认出药和试验。但不需要答案的反事实实验能测，而且测出了一个具体问题：知道药名后，模型对证据的反应大幅降低，越自信降得越多，而这份自信和判断准不准看不出关系。我们已经为 ${N.nP} 对还没出结果的后续试验存档了预测，规则已预注册，大多 2027 到 2028 年揭晓。想请您判断三件事：第一，能不能用院内数据检验“跨人群迁移”，需要知道病种、年份和 IRB；第二，用后期单药缓解率作为“证实”标准站不站得住；第三，您是否愿意给出专家预测，作为人类基线。`,
  },
});

const en = (N) => ({
  meta: { title: "Early-Signal Feasibility Pilot", font: "Calibri", titleSize: 28, coverSize: 36, keyW: 2.3, bodySize: 13 },
  sections: ["Question", "Method", "Findings", "Conclusion"],
  s1: {
    title: "Does AI judge early cancer-trial signals by the evidence, or by recognizing the drug?",
    subtitle: "Feasibility pilot · public ClinicalTrials.gov data · GPT-6 family models via Codex",
    motivation: "To make medical discoveries, an AI must learn from new human data. We ask: when a model forecasts whether an early-trial response signal in a tumor type holds up in a later single-agent trial, how much of its skill comes from the early data themselves?",
    stats: [
      [`${N.units}`, `clean “early signal → later result” units (${N.drugs} drugs)`],
      ["≈0", `gain from early data once the mechanism is known: adding them changes error by ${N.egLo} to ${N.egHi} pp`],
      [N.rr, `of the model's response to early data remains once it sees the real drug name (counterfactual test, well-known drugs; ~${N.rr14} for less-known drugs)`],
    ],
    notes: `This pilot asks a precondition for discovery: can an AI learn from new human data? The task: an early trial shows a response signal in one tumor type; does it hold up in a later single-agent trial? We care less about accuracy than about how much of the forecast comes from the early data. Three numbers preview the answer: ${N.units} checked units; once the model knows the mechanism, adding the early data gives no measurable gain; and in a counterfactual test that needs no answer key, telling the model the real drug name cuts its response to the early data to ${N.rr} of the hidden-identity response.`,
  },
  s2: {
    title: "Pair early signals with later results, then separate the model's information sources",
    funnel: ["Early oncology trials\nwith response results", "Drug × tumor\nearly units", "Later trial of the same\ndrug in the same tumor", "Comparable later\nsingle-agent response"],
    methods: [
      ["Reference", "Empirical-Bayes shrinkage: small-sample response rates pulled toward the mean (solid vs blood cancers)"],
      ["Models", "GPT-6 Luna, GPT-6.1 Terra, GPT-6.2 Sol (via Codex; web and tools off; every call audited)"],
      ["Information split", "Identity (name / mechanism / hidden) × early data (shown / not) × later-trial population (shown / not)"],
      ["Counterfactual test", "Change only the early data (10% vs 50% response); compare hidden, made-up name, mechanism, real name; no answer key"],
      ["Data quality", "Independent agents re-checked every record against the source; residual error 13% (early units), 5% (later pairs)"],
    ],
    notes: `Data come from ClinicalTrials.gov structured results. ${N.funnel[0].toLocaleString("en-US")} early oncology trials with response results are split into drug × tumor units; ${N.units} units have a comparable later single-agent response rate. The statistical reference is empirical-Bayes shrinkage. Two kinds of experiment: first, an information split that gives or withholds the drug name, mechanism, early data and later-trial population and watches the error; second, a counterfactual test that changes only the early response rate (10% vs 50%) and watches how far the forecast moves. The second needs no later ground truth, so a memorized answer cannot help.`,
  },
  s3: {
    title: "On historical data, accuracy comes from recognizing the drug and trial, so evidence use cannot be measured",
    conds: ["Nothing given", "Early data only (identity hidden)", "Bayes shrinkage (early data)", "Mechanism only", "Later population (abstract attributes)", "Later population (full trial text)"],
    chartTitle: `Mean absolute error forecasting the later single-agent response rate (pp; shorter = better; mean of 3 models, ${N.pairs} pairs)`,
    boxes: [
      ["Models recognize drugs and trials", `With drug names masked, models still identify ${N.recog} of drugs from the trial description; the closer the input is to “which trial is this”, the lower the error.`],
      ["Early data add no measurable gain", `Adding early data when the mechanism is known changes error by ${N.egLo} to ${N.egHi} pp; all confidence intervals include 0.`],
      ["No same-population replication", `About ${N.changed}% of later single-agent trials changed line of therapy, biomarker or setting, so history offers almost no “same patients, tested again” check.`],
    ],
    notes: `The bars are forecast errors, shorter is better. Giving nothing is worst; early data alone is about as good as Bayes shrinkage; the mechanism helps more; the later trial's population description helps most. But that description reveals identity: with names masked, the models still recognize ${N.recog} of drugs. Once the mechanism is known, adding early data does not reduce error. And about ${N.changed}% of later trials enrolled a different population. So historical accuracy cannot tell us whether the model uses evidence.`,
  },
  s4: {
    title: "Counterfactual test: once the model knows the drug, it weighs the evidence much less",
    exHeader: "Example: same question, only the early result changes",
    prompt: [
      ["Agent: ", "[hidden | made-up name | real name]"],
      ["Early trial: ", "6 of 60 patients with [tumor] responded to this drug alone (10%)"],
      ["Question: ", "response rate in a later, separate trial of this drug alone in this tumor?"],
    ],
    askAgain: "Ask again with 30 of 60 (50%). Nothing else changes.",
    tableHead: ["Drug shown as", "1 vs 5 of 10 respond", "6 vs 30 of 60 respond"],
    rowLabels: ["Hidden (“Agent X”)", "Made-up name", "Real name"],
    caption: `Sol's mean forecast over ${N.units} drug–tumor units. No answer key needed: we only check whether the answer moves with the data.`,
    condLabels: ["Hidden", "Made-up name", "Mechanism", "Real name", "Real name + instruction"],
    chartTitle: `Slope = forecast change ÷ early-data change (10%→50%, n=10, ${N.units} units)`,
    boxes: [
      ["Real name: much smaller response", `${N.rr} of the hidden-identity slope (well-known drugs); ~${N.rr14} on ${N.m14drugs} less-known drugs. A made-up name has no such effect.`],
      ["More confident, less weight on data", `Down-weighting rises with confidence (Spearman ${N.rho}); confidence showed no detectable link to accuracy. Data >20 pp from its prior: slope ${N.far}.`],
      ["Steerable", `An instruction to update by sample size raises n=60 slopes by ${N.ins}; an extra neutral sentence has almost no effect.`],
    ],
    notes: `This slide needs no answer key. Start with the example on the left: we ask the same question twice and change only the early result, 6 of 60 versus 30 of 60 responders. With the identity hidden, Sol's forecast goes ${N.ex.blind.n60}, following the data; with a made-up name it moves the same way, ${N.ex.fake.n60}. With the real drug name it goes only ${N.ex.name.n60}: whatever the data say, it stays near its impression of the drug. The chart generalizes this to three models and five identity cues; taller bars mean the forecast follows the data more. With the identity hidden, all three models follow the data, and more so with more patients. With the real name the slope falls to ${N.rr} of that; a made-up name does not do this, so the cause is knowing the actual drug. Two further points: the more confident the model is, the less it moves, yet its confidence showed no detectable link to how accurate it is; and data far from its impression are ignored most: beyond 20 points from its prior, the strongest models barely move. That is an obstacle for discovery, because discovery is exactly when evidence and impression disagree. The good news: one instruction to update by sample size restores part of the response, while a neutral extra sentence does almost nothing, so this is controllable in agent design.`,
  },
  s5: {
    title: "Historical accuracy cannot show evidence use; a counterfactual test can, and finds models discount evidence for drugs they know",
    big: [[N.rr, "response to evidence with the real name, relative to hidden"], [`${N.nP}`, "pre-registered forecasts of later trials"], ["3", "questions for your judgment"]],
    cols: [
      ["Conclusion", "Accuracy on historical trials comes from recognizing drugs and trials, so it cannot measure evidence use. The counterfactual test can: with the real name, models respond much less to evidence, more so when more confident, and that confidence showed no detectable link to accuracy. Evidence that conflicts with the model's impression is ignored most."],
      ["Done so far", `${N.nP} forecasts for later trials without results yet are archived and pre-registered (most report in 2027–2028). Counterfactual evidence sensitivity can serve as an evaluation metric immune to answer leakage.`],
      ["Questions for you", "① Could hospital data test transfer across patient populations (tumor types, years, IRB)?\n② Is the later single-agent response rate a sound “confirmation” standard?\n③ Would you give expert forecasts as a human baseline?"],
    ],
    notes: `Conclusion: public historical trials cannot measure an AI's discovery ability, because its accuracy comes from recognizing drugs and trials. A counterfactual test that needs no answer key can, and it found a concrete problem: with the real drug name, models respond much less to evidence, more so when more confident, and that confidence showed no detectable link to accuracy. We have archived forecasts for ${N.nP} later trials without results yet, under pre-registered rules; most report in 2027–2028. Three questions: could hospital data test transfer across patient populations; is the later single-agent response rate a sound confirmation standard; and would you give expert forecasts as a human baseline?`,
  },
});

module.exports = { zh, en };
