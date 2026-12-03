# 案例卡（自动抽取，待人工核对）
说明：缓解 = 完全缓解 + 部分缓解（肿瘤消失或明显缩小）。“收缩后”是经验贝叶斯 beta-binomial 估计：把小样本结果往同类（实体瘤 / 血液肿瘤）平均拉。所有数字来自 ClinicalTrials.gov 当前记录的结构化结果，组名与癌种由规则自动匹配，可能有误；“后续试验”是同药名 + 同癌种的登记，未区分适应症线数和生物标志物。

## 真信号被跟进（符合条件 22 个单元，展示 3 个）

筛选规则：早期信号稳（收缩后 P(≥20%) ≥ 0.8），之后有同癌种试验，后期单药缓解率 ≥ 20%

**ldk378 · non-small cell lung cancer**（早期试验 [NCT01283516](https://clinicaltrials.gov/study/NCT01283516)，2011 年登记，PHASE1）
- 早期结果：134/246 缓解（原始 54%；收缩后 54%；P(真实缓解率≥20%) = 1.00）。原文组名：NSCLC With Prior ALKi (Arms 1A + 1B) | NSCLC ALKi Naive (Arm 2)
- 6 年内同药同癌种后续试验：[NCT01685060](https://clinicaltrials.gov/study/NCT01685060)、[NCT01685138](https://clinicaltrials.gov/study/NCT01685138)、[NCT01772797](https://clinicaltrials.gov/study/NCT01772797)、[NCT01828099](https://clinicaltrials.gov/study/NCT01828099)、[NCT01828112](https://clinicaltrials.gov/study/NCT01828112) 等 14 项
- 后期单药缓解：198/413（48%），来自 [NCT01685060](https://clinicaltrials.gov/study/NCT01685060)、[NCT02450903](https://clinicaltrials.gov/study/NCT02450903)、[NCT01685138](https://clinicaltrials.gov/study/NCT01685138)、[NCT02040870](https://clinicaltrials.gov/study/NCT02040870)

**azd9291 · non-small cell lung cancer**（早期试验 [NCT01802632](https://clinicaltrials.gov/study/NCT01802632)，2013 年登记，PHASE1|PHASE2）
- 早期结果：143/201 缓解（原始 71%；收缩后 70%；P(真实缓解率≥20%) = 1.00）。原文组名：80mg AZD9291 Extension
- 6 年内同药同癌种后续试验：[NCT02094261](https://clinicaltrials.gov/study/NCT02094261)、[NCT02143466](https://clinicaltrials.gov/study/NCT02143466)、[NCT02151981](https://clinicaltrials.gov/study/NCT02151981)、[NCT02157883](https://clinicaltrials.gov/study/NCT02157883)、[NCT02163733](https://clinicaltrials.gov/study/NCT02163733) 等 15 项
- 后期单药缓解：2340/3873（60%），来自 [NCT02841579](https://clinicaltrials.gov/study/NCT02841579)、[NCT02474355](https://clinicaltrials.gov/study/NCT02474355)、[NCT02856893](https://clinicaltrials.gov/study/NCT02856893)、[NCT02094261](https://clinicaltrials.gov/study/NCT02094261)

**ds-8201a · breast cancer**（早期试验 [NCT02564900](https://clinicaltrials.gov/study/NCT02564900)，2015 年登记，PHASE1）
- 早期结果：82/172 缓解（原始 48%；收缩后 47%；P(真实缓解率≥20%) = 1.00）。原文组名：Dose Expansion: HER2-positive Breast Cancer, 5.4 mg/kg | Dose Expansion: HER2-positive Breast Cancer, 6.4 mg/kg | Dose E
- 6 年内同药同癌种后续试验：[NCT03248492](https://clinicaltrials.gov/study/NCT03248492)、[NCT03366428](https://clinicaltrials.gov/study/NCT03366428)、[NCT03368196](https://clinicaltrials.gov/study/NCT03368196)、[NCT03523585](https://clinicaltrials.gov/study/NCT03523585)、[NCT03529110](https://clinicaltrials.gov/study/NCT03529110) 等 15 项
- 后期单药缓解：171/249（69%），来自 [NCT03248492](https://clinicaltrials.gov/study/NCT03248492)

## 早期偏高、后期没撑住（符合条件 6 个单元，展示 3 个）

筛选规则：早期原始缓解率 ≥ 30%，后期单药缓解率 < 20%

**guadecitabine · acute myeloid leukemia**（早期试验 [NCT01261312](https://clinicaltrials.gov/study/NCT01261312)，2010 年登记，PHASE1|PHASE2）
- 早期结果：79/206 缓解（原始 38%；收缩后 38%；P(真实缓解率≥20%) = 1.00）。原文组名：Dose Expansion: r/r AML Guadecitabine 60 mg/m^2 (5-Day) | Dose Expansion: r/r AML Guadecitabine 90 mg/m^2 (5-Day) | Dose
- 6 年内同药同癌种后续试验：[NCT02096055](https://clinicaltrials.gov/study/NCT02096055)、[NCT02197676](https://clinicaltrials.gov/study/NCT02197676)、[NCT02293993](https://clinicaltrials.gov/study/NCT02293993)、[NCT02348489](https://clinicaltrials.gov/study/NCT02348489)、[NCT02684162](https://clinicaltrials.gov/study/NCT02684162) 等 9 项
- 后期单药缓解：114/578（20%），来自 [NCT02348489](https://clinicaltrials.gov/study/NCT02348489)、[NCT02920008](https://clinicaltrials.gov/study/NCT02920008)、[NCT02096055](https://clinicaltrials.gov/study/NCT02096055)

**ro5185426 · melanoma**（早期试验 [NCT01107418](https://clinicaltrials.gov/study/NCT01107418)，2010 年登记，PHASE1）
- 早期结果：24/49 缓解（原始 49%；收缩后 45%；P(真实缓解率≥20%) = 1.00）。原文组名：Vemurafenib - All Cohorts
- 6 年内同药同癌种后续试验：[NCT01164891](https://clinicaltrials.gov/study/NCT01164891)、[NCT01248936](https://clinicaltrials.gov/study/NCT01248936)、[NCT01253564](https://clinicaltrials.gov/study/NCT01253564)、[NCT01264380](https://clinicaltrials.gov/study/NCT01264380)、[NCT01307397](https://clinicaltrials.gov/study/NCT01307397) 等 15 项
- 后期单药缓解：26/241（11%），来自 [NCT01248936](https://clinicaltrials.gov/study/NCT01248936)

**neratinib · breast cancer**（早期试验 [NCT00146172](https://clinicaltrials.gov/study/NCT00146172)，2005 年登记，PHASE1）
- 早期结果：8/25 缓解（原始 32%；收缩后 29%；P(真实缓解率≥20%) = 0.87）。原文组名：Breast Cancer
- 6 年内同药同癌种后续试验：[NCT00300781](https://clinicaltrials.gov/study/NCT00300781)、[NCT00398567](https://clinicaltrials.gov/study/NCT00398567)、[NCT00445458](https://clinicaltrials.gov/study/NCT00445458)、[NCT00706030](https://clinicaltrials.gov/study/NCT00706030)、[NCT00708903](https://clinicaltrials.gov/study/NCT00708903) 等 11 项
- 后期单药缓解：38/192（20%），来自 [NCT00777101](https://clinicaltrials.gov/study/NCT00777101)、[NCT01494662](https://clinicaltrials.gov/study/NCT01494662)、[NCT03289039](https://clinicaltrials.gov/study/NCT03289039)、[NCT02673398](https://clinicaltrials.gov/study/NCT02673398)

## 小样本高信号（符合条件 9 个单元，展示 3 个）

筛选规则：早期原始缓解率 ≥ 30% 但可评价人数 < 10；看申办方有没有追、后来怎样

**ceritinib · T-cell lymphoma**（早期试验 [NCT01742286](https://clinicaltrials.gov/study/NCT01742286)，2012 年登记，PHASE1）
- 早期结果：6/8 缓解（原始 75%；收缩后 66%；P(真实缓解率≥20%) = 1.00）。原文组名：ALK-activated Anaplastic Large Cell Lymphoma (ALCL)
- 6 年内同药同癌种后续试验：[NCT02465528](https://clinicaltrials.gov/study/NCT02465528)、[NCT02729961](https://clinicaltrials.gov/study/NCT02729961)
- 后期单药缓解：1/1（100%）（N<10，不计入可比集），来自 [NCT02465528](https://clinicaltrials.gov/study/NCT02465528)

**hmpl-523 · chronic lymphocytic leukemia**（早期试验 [NCT03779113](https://clinicaltrials.gov/study/NCT03779113)，2018 年登记，PHASE1）
- 早期结果：3/8 缓解（原始 38%；收缩后 36%；P(真实缓解率≥20%) = 0.87）。原文组名：Dose Expansion Stage: CLL | Dose Expansion Stage: CLL-post BTK
- 6 年内同药同癌种后续试验：无
- 后期单药缓解：无可比的后期单药缓解数据

**tazemetostat · non-Hodgkin lymphoma**（早期试验 [NCT03009344](https://clinicaltrials.gov/study/NCT03009344)，2017 年登记，PHASE1）
- 早期结果：4/7 缓解（原始 57%；收缩后 51%；P(真实缓解率≥20%) = 0.98）。原文组名：Tazemetostat 800 mg
- 6 年内同药同癌种后续试验：[NCT03155620](https://clinicaltrials.gov/study/NCT03155620)、[NCT03213665](https://clinicaltrials.gov/study/NCT03213665)、[NCT03217253](https://clinicaltrials.gov/study/NCT03217253)、[NCT03456726](https://clinicaltrials.gov/study/NCT03456726)
- 后期单药缓解：无可比的后期单药缓解数据

## 稳信号却 6 年内没有同癌种后续（符合条件 8 个单元，展示 3 个）

筛选规则：收缩后 P(≥20%) ≥ 0.8，6 年内没有同药同癌种后续试验登记（只看 2020-12 之前登记、6 年窗口已满的早期试验）

**givinostat · myeloproliferative neoplasm**（早期试验 [NCT01901432](https://clinicaltrials.gov/study/NCT01901432)，2013 年登记，PHASE1|PHASE2）
- 早期结果：25/31 缓解（原始 81%；收缩后 77%；P(真实缓解率≥20%) = 1.00）。原文组名：Givinostat at MTD (100 mg b.i.d.) (Part B)
- 6 年内同药同癌种后续试验：无
- 后期单药缓解：无可比的后期单药缓解数据

**gsk biologicals recombinant wt1 antigen-specific cancer immunotherapeutic gsk2130579a · acute myeloid leukemia**（早期试验 [NCT01051063](https://clinicaltrials.gov/study/NCT01051063)，2010 年登记，PHASE1）
- 早期结果：8/17 缓解（原始 47%；收缩后 45%；P(真实缓解率≥20%) = 0.99）。原文组名：Complete Remission Group | Partial Remission Group
- 6 年内同药同癌种后续试验：无
- 后期单药缓解：无可比的后期单药缓解数据

**medi-551 · follicular lymphoma**（早期试验 [NCT01957579](https://clinicaltrials.gov/study/NCT01957579)，2013 年登记，PHASE1）
- 早期结果：9/11 缓解（原始 82%；收缩后 73%；P(真实缓解率≥20%) = 1.00）。原文组名：2 mg/kg (FL) | 4 mg/kg (FL) | 8 mg/kg (FL) | 12 mg/kg (FL)
- 6 年内同药同癌种后续试验：无
- 后期单药缓解：无可比的后期单药缓解数据
