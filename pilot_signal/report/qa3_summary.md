# 响应数据抽取 QA 第三轮审计（v3）

**审计对象。** v3 快照取于 12-03 00:25，md5 为 `59bf4200…`，含 371 个早期单元、277 个配对，其中后期 N≥10 的有 88 个。抽样用 `random_state=11`：30 个早期单元，40 个配对。逐条结论见 `qa3_audit.tsv`。

**快照后的漂移。** 00:36 流水线又重写了一次 `units_analysis.tsv`，taxonomy 新增了 kaposi 标签，加载函数也改了。但计数、肿瘤和配对相关列与快照完全一致(只有 `n_later_same_tumor` 和 `followup_ncts_6y` 不同)，所以本轮结论同样适用于当前文件。

## 三轮对比（95% Wilson CI）

| | 第1轮 v1 | 第2轮 v2 | 第3轮 v3 |
|---|---|---|---|
| 早期：正确/小/错 | 22/2/6 | 25/4/1 | 22/2/6 |
| 早期错误率 | 20% (9.5–37) | 3.3% (0.6–17) | **20% (9.5–37)** |
| 配对：正确/小/错 | 7/2/21 | 20/6/14 | 28/7/5 |
| 配对错误率 | 70% (52–83) | 35% (22–50) | **12.5% (5.5–26)** |
| 配对含小问题 | 77% | 50% | 30% (18–45) |
| 单元数 / 配对数 / 后期N≥10 | 412 / 769 / 141 | 310 / 136 / 60 | 371 / 277 / 88 |

- **配对**：持续改善。第2轮→第3轮 Fisher p=0.034，第1轮→第3轮 p<0.001。
- **早期**：反弹到 20%。第2轮→第3轮 p=0.10，有抽样波动的成分，但 6 个错误里有 3 个是 v3 新引入或复发的(E0296、E0136、E0041)。

## 第2轮错例复查

**已修复：**
- 以药名命名的组合干预(五个试验)：全量中为 0。
- pembrolizumab 等的别名污染：只剩"immunoglobulin g4"和"monomethyl auristatin e"这类描述性别名。
- NCT02429375、NCT02752685。
- FORT-1：现为 17/87。
- 第2轮丢失的 PROMISE-meso(16/73)和 SWIPE(7/48)两条单药配对恢复了。

**部分修复：** DESTINY-Gastric02 不再重复相加，但取的是第一次数据截止(30/79)，最新截止应为 33/79。

**未修复：** KEYNOTE-100 Cohort B(仍为 23/285)；同类问题 AMG 420(仍为 0/1)和 DREAMM-14(仍为 13/40)也没变。

**新问题(样本外)：** NCT02572843 不再误连 avelumab，但作为 durvalumab 配对回来了，所用 29/67 是"新辅助化疗后"的缓解。

## 仍存在的失败模式

1. **`is_generic_solid` 回退。** 位置：`units.py:110-112`。
   - v3 规则是"只要有一个 condition 带具体标签就不算泛实体瘤"，于是"Advanced Solid Tumors + 某一具体瘤种"的篮子或剂量递增试验，会被整体贴上该瘤种标签。
   - 样本：E0296、E0136。第1轮已修掉的 ALM201(E0305)和 afatinib(E0222)也回来了。
   - 全量：116 个 trial_tumor 单元里有 30 个来自含泛实体瘤 condition 或标题写"solid tumors"的试验，即最多约 8% 的早期单元可能贴错了标签。
2. **trial_tumor 回退逻辑有两个方向的问题。** 位置：`units.py:328-338`。
   - 一是只有当 trial_tumor 不在 explicit 里时才回退，所以 KEYNOTE-100 Cohort B 这类组仍被丢弃：全量 10 对，漏掉 870 例，相当于已计入 N 的 2.6%。
   - 二是回退会把别的亚型也贴上试验级标签，例如 FL 组被标为 hodgkin(E0041)。这和 `taxonomy.py` 里"有 hodgkin 就删 lymphoma_nos"的规则叠加起来，"Lymphoma, Non-Hodgkin"也被吞掉了。
3. **`group_is_mono` 在第 256 行提前返回。** 只要登记的活性干预全是目标药，就直接判为单药，不会走到 `ARM_COMBO` 检查，所以没登记的背景药漏检(NCT02684461 的白蛋白紫杉醇、NCT02572843 的新辅助化疗)。样本 2/40；启发式在全量中标出 33 对，这是上限。
4. **结局类型过滤有漏洞。** 位置：`response.py:17-25` 的 `EXCLUDE_TITLE`。
   - 匹配不到"(VGPR) or Better"(E0306)、"OR or Stable Disease"(E0309)、"CR/PR/SD AND Good Tolerance"(NCT02436408)。
   - 颅内 ORR(RANO-BM、CNS composite)也没有单独标记。
   - 全量：后期 8 对，早期 3 个单元。
5. **`_pick_context` 的 `_ctxmax`。** 位置：`response.py:123-139`。在多个语境中选总数最大的那个，系统性地偏向"未确认"缓解(DESTINY-Gastric01 计成 62，确认值为 51)；`CONTEXT_PRIORITY` 里没有"confirmed"。全量有 8 对用的是 ctxmax。
6. **其他。**
   - `taxonomy.py` 的 gastric 正则没有词边界，"Esophagogastric"被当成 gastric(KEYNOTE-180)。
   - 组描述只看前 200 字，导致漏组(E0341 SQ3370)。
   - `NOT_SPECIFIC_TUMOR` 识别不了"solid tumors or lymphoma"(E0316)。

## 修复建议

1. **`is_generic_solid`**：只要存在泛实体瘤 condition，或标题含 `solid tumou?rs|malignancies|advanced cancers`，就不给 trial_tumor，除非所有 condition 都是同一具体瘤种。这样才能同时避开第1轮和第2轮的两种错误。
2. **回退逻辑**：未贴标的组，只在其描述或标题不含其他瘤种词时才并入 trial_tumor 单元，并与 explicit 组合并(去掉 `trial_tumor not in explicit` 这个条件)。描述窗口扩大到全文。hodgkin 规则改为只在 condition 里没有"non-hodgkin"时才删除 lymphoma_nos。
3. **`group_is_mono`**：先检查组描述、臂名和臂描述是否命中 `ARM_COMBO` 和其他药名词表，通过后再走"全部活性干预都是目标药"这条捷径。
4. **结局过滤**：`EXCLUDE_TITLE` 补上 `vgpr\)?\s*or better|or stable|\bsd\b|tolerance`；把 RANO-BM、intracranial、CNS 标为 `kind="cns"`，默认不计入。
5. **`_pick_context`**：优先级加入 `confirmed`，排除 `unconfirmed`；同名结局取最晚的数据截止，不要取第一个。
6. **taxonomy**：gastric 改为 `\bgastric\b|stomach|gastro-?o?esophageal junction`，"esophagogastric junction"单独处理。
7. **回归测试**：把三轮共约 210 条审计结论(含 recheck)固化成 golden set，每次重跑都自动比对，防止已修的问题再次回来。

## 结论

- **后期单药 ORR**：已降到约 12.5% 错误，可以做粗略的汇总描述，但错误集中在少数可修的模式上，建议修完再用。
- **早期单元**：v3 出现回退(20%)，按瘤种分层的统计暂时不可信。先修第 1、2 条，再做一次针对早期单元的复查。
