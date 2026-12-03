# 响应数据抽取 QA 审计摘要

**审计对象。** 审计期间流水线被重跑过一次：23:15 改了 `units.py`，表从 422 行变成 412 行。所以本次审计用的是 23:17 的快照，`units_analysis.tsv` 的 md5 为 `c89de736…`，含 412 个早期单元和 769 个(单元, 后期试验)配对；写报告时已确认该文件没有再变。抽样用 `random_state=42`：任务 1 从 412 行里抽 30 个单元；任务 2 先把配对全部展开，再抽 30 对。逐条结论见 `qa_audit.tsv`。

## 错误率

| 任务 | 正确 | 小问题 | 错误 | 错误率 (95% Wilson CI) |
|---|---|---|---|---|
| 1 早期单元 (n=30) | 22 | 2 | 6 | **20%** (9.5–37%)；含小问题为 27% |
| 2 后期配对 (n=30) | 7 | 2 | 21 | **70%** (52–83%)；含小问题为 77% |

- **任务 2 错误的来源。** 21 个错误里：18 个其实是联合用药，包括联合放疗或放化疗；1 个把对照臂也加了进去；1 个药物认错了(durvalumab 被当成 avelumab)；1 个把"Non-Responders"当成了应答者。
- **独立性 (e)。** 30 对全部是独立研究，没有发现延伸研究或合并再报告。
- **全量扫描(启发式，样本外)。**
  - 我按臂和干预的对应关系写了一个联合用药检测，它在 769 对里标出 **56%**；在样本上的校准结果是敏感度 17/20，假阳性 2/10。
  - 被标出的配对贡献了全部后期可评估 N 的 **34%**。
  - 后期 N≥10 的 141 个单元里，有 55 个一半以上的后期 N 来自被标出的配对。
  - 另有 50 对(6.5%)的结局以 0–1 比例记录，被当成人数取整成 0 或 1。

## 反复出现的失败模式

1. **后期"单药组"过滤基本失效。** 这是最主要的问题。
   - 位置：`units.py:113-118`(`build_units` 的 `mono_aliases` 分支)，加上 `response.py:38 COMBO_GROUP`。
   - 机制：药物数大于 1 时，只要组文本里提到目标药、且没有 `+ / plus / combination` 字样就放行。`and`、逗号、`/`、多药括号臂名、放疗或手术都识别不了。
   - 对照臂：对照组的描述里只要提到"可交叉到 pembro"，也会通过 `mentions_drug`。
   - `s3_link.py:60` 计算后期 ORR 时遍历的是 `matched`，而不是 `mono_win`，所以 `is_mono_listing` 根本没被用上。
2. **早期单药判定只数登记了几个干预。**
   - 位置：`s1_build_early.py:41` 和 `units.drug_entities`。
   - 背景药没登记、标题写着"in combination with"的试验(E0073)也会进来。早期试验里有 21/253 个标题带联合措辞。
   - 干预名直接写成疾病名的，会产生"药物=follicular lymphoma"(E0024，样本外)，并由此生成 37 个虚假配对。
3. **组聚合与"+"误判。**
   - 位置：`units.py:111`、`121-133`。
   - 所有非 total 组直接求和，ITT 和 PP 两个重叠人群被重复计算(E0033)。
   - 研究分段写法"Parts C+F"被当成联合，导致最大的组被丢掉(E0082，KEYNOTE-001 漏了 287 人；NCT02407171 同理)。
4. **结局和应答类别的正则有漏洞。** 位置在 `response.py:7-35, 133-136`。
   - `RESP_TITLE` 会接受只算 CR 的结局、≥VGPR、临床 CR；全量有 17/412 个单元用的是只算 CR 的结局。
   - `non[- ]?respon` 匹配不到"Non- Responders"，而 `ORR_CLASS` 的 `responders?$` 却能匹配上，结果把非应答者当成应答者(NCT02705820)。
   - `unconfirmed` 会把 CRu 排除掉(E0009)。
   - "proportion of participants"会走计数分支(NCT01415882)。
5. **肿瘤标签过宽。**
   - 篮子试验或混合试验只因 conditions 里有一个具体瘤种，就被整体贴上该标签(E0238，以及样本外的 E0328)。位置：`units.py:67 single_trial_tumor`；`is_generic_solid` 写好了却从没被调用(`units.py:161`)。
   - 组名里的"or Other Solid Tumors""non-colorectal"没有被处理(E0253，样本外的 E0362)。
   - `taxonomy.py:100-103` 的 `_nos` 粗匹配和 tnbc/breast 嵌套规则，让 FL 能匹配到 DLBCL、TNBC 能匹配到 ER+。
6. **检索别名太泛。** `s2_fetch_later.py:17 GENERIC_ALIAS` 没排除"anti pd-l1"这类机制名，而后期记录又不复核药物身份。

## 修复建议

1. **单药判定改到臂级。** 把结果组按标题匹配到 `armGroups`，取出 `interventionNames`。要求所有活性干预(DRUG/BIOLOGICAL/RADIATION/GENETIC/COMBINATION_PRODUCT，排除 placebo 和 biomarker)都是目标药的别名；匹配不上就丢弃。`s3_link` 的后期 ORR 循环也要求通过这一检查。
2. **`mentions_drug` 只看组标题。** `PLACEBO_GROUP` 补上 `standard chemotherapy|SOC|physician'?s choice|EXTREME`。
3. **剥离研究分段写法。** 做联合检测前先去掉 `Parts? X\s*\+\s*Y`、`Arms 1A \+ 1B`；`COMBO_GROUP` 补上 `\band\b|,|/|\bwith\b|followed by`。
4. **早期单药判定。** 标题或摘要里出现 `in combination with|plus|\+` 的，剔除或人工复核；干预名如果命中 `taxonomy.labels`，就当作无效药名处理。
5. **结局与类别正则。**
   - 排除只算 CR、≥VGPR、clinical CR 的结局；AML/ALL 可另设白名单。
   - `NON_RESP_CLASS` 改成 `non[-\s]*respon`；CRu 算作应答。
   - 单位里有 proportion 且最大值不超过 1 时，按比例乘以 N 计算。
   - ITT、PP、evaluable 这类分析人群组只取一个，不要相加。
6. **肿瘤标签。**
   - 当 `is_generic_solid` 为真时，不使用 trial_tumor。
   - 组名里有 `or other|other solid|non-<瘤种>` 时不贴标签。
   - 后期链接要求细类一致，禁止 `_nos` 跨亚型匹配。
   - 补上 ALCL 等缺失标签。
7. **检索别名。** `GENERIC_ALIAS` 加入 `anti[- ]?pd-?l?1|anti[- ]?ctla-?4` 等机制名；后期记录用 `drug_entities` 复核药物身份。
8. **回归测试。** 把本次 60 条审计结论作为 golden set，接入回归测试。

## 能否信任聚合统计

**后期单药 ORR 不可信**：七成配对有错，三分之一的 N 来自被标出的配对。所以任何"早期对比后期"的结论现在都不能用。早期 ORR 有八成完全正确，用作粗略描述大致可以；但分瘤种或分药物的比较仍有 20% 的错误单元，有的错得很大(例如 KEYNOTE-001 的 N 少了一半)。按上面的建议修复后需要重新审计。
