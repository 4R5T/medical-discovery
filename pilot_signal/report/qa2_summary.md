# 响应数据抽取 QA 第二轮审计（v2）

**审计对象。** v2 快照取于 12-03 00:03，`units_analysis.tsv` md5 为 `1c531da0…`，含 310 个早期单元、136 个(单元, 后期试验)配对，与协调方描述一致。抽样用 `random_state=7`：30 个早期单元，40 个配对(先展开再抽)。逐条结论见 `qa2_audit.tsv`。

**v2.1 漂移。** 审计期间(00:09)流水线又重跑了一次，生成 v2.1：`units.py` 的 `NOT_SPECIFIC_TUMOR` 有改动，单元变成 308 个，unit_id 也重新编号了。受影响的只有 4 个单元，其中两个(E0119、E0217)在本次配对样本里，但对应的后期配对计数没变，所以本轮结论同样适用于 v2.1。

## 错误率（95% Wilson CI）

| 任务 | 第 1 轮 (v1) | 第 2 轮 (v2) |
|---|---|---|
| 早期单元 | 22/2/6，错 **20%** (9.5–37%) | 25/4/1，错 **3.3%** (0.6–17%)；含小问题 17% (7–34%) |
| 后期配对 | 7/2/21，错 **70%** (52–83%) | 20/6/14，错 **35%** (22–50%)；含小问题 50% (35–65%) |

表中数字依次为正确/小问题/错误。

- **后期配对**：错误率显著下降(Fisher p=0.007)，但仍有三分之一是错的。
- **早期单元**：下降方向一致(p=0.10，样本量小)。
- **独立性 (e)**：40 对全部是独立研究。

## 指定旧错例的复查

| 旧错例 | 现状 |
|---|---|
| KEYNOTE-001 Parts C+F | 已修复，113/550 |
| durvalumab 误链到 avelumab | 已修复 |
| NCT01415882 比例按人数取整 | 已修复：按比例算得 11/32；联合臂也被正确排除 |
| NCT02705820 "Non-Responders" | 解析已修复(7/48)，但配对丢失 |
| NCT02991482 对照臂相加 | 对照臂已排除，但 pembro 臂(16/73)也一并丢失 |

最后两例丢失的原因相同，见下面第 3 条。

## 仍存在的失败模式

1. **以药名命名的组合干预仍被当成单药。**
   - 样本：7/40。
   - 全量：136 对里有 24 对(18%)来自这样的试验——含目标药的干预全都是组合命名。
   - 位置：`units.py:227` `group_is_mono` 的第一条规则。只要所有活性干预都"提到"目标药就直接返回 True，像"AMG820 and pembrolizumab""BO-112 plus pembrolizumab""Surufatinib and Tislelizumab"这样的组合干预名也会通过。
   - `drug_entities` 已经把这类名字标成 `combo`，但这里没有复用。
   - 没登记为干预的背景治疗也查不出来，例如 CheckMate-73L 中写在臂名里的 CCRT。
2. **`expand_aliases` 把别的药和非药物词加进了别名。**
   - 位置：`units.py:151-162`。只要某个干预名或 otherNames 里提到目标药，该干预的所有名字都会被加入别名。
   - 结果：137 个药里有 10 个被污染。pembrolizumab 的别名里有 cisplatin、nab-paclitaxel、nivolumab、concurrent chemoradiation；durvalumab 有放疗技术和 tremelimumab；brentuximab 有 mgcd0103(mocetinostat)和 placebo；decitabine 有 5-azacytidine。
   - 已造成样本外的错误配对：NCT02429375(mocetinostat 剂量组被当成 BV 单药)、NCT02752685(pembro+白蛋白紫杉醇)。
3. **`is_generic_solid` 误伤范围太大。**
   - 位置：`units.py:110-117`，以及 `taxonomy.py:59` 的 `GENERIC_SOLID`。
   - `cancer$|carcinoma$|malignan|metasta|neoplasm|tumors$` 会命中"Breast Cancer""Stomach Neoplasms""Metastatic NSCLC"等具体病名。
   - 后果：早期 721 个单瘤种试验中有 405 个(56%)、后期 2017 个中有 1097 个(54%)拿不到试验级肿瘤标签。组名里没写瘤种的单臂试验就整条丢失，这是配对从 769 降到 136 的主要原因之一。
   - 这不会制造错值，但会造成严重的选择偏倚：剩下的单元偏向多队列篮子试验和随机对照臂。
4. **组级肿瘤标签只看描述前 200 字，导致单药组被漏掉。** 位置：`units.py:124-130` 和 `291-296`。
   - 机制：同一结局里只要有一个组拿到了标签，其余没标签的组就被丢弃，不会回退到 trial_tumor。
   - 样本：3/40，包括 KEYNOTE-100 Cohort B、AMG 420 的两个剂量组、DREAMM-14 的四个臂。
   - 全量：116 个单瘤种配对里有 12 个漏组，共漏掉 693 例可评估患者，相当于已计入 N 的 6%。
5. **重叠或重复的人群被相加。**
   - 同名结局(不同数据截止)被合并：`units.py:268` 用 `outcome_title` 作分组键，DESTINY-Gastric02 因此被计成 63/158。
   - 总体人群与亚组相加：FORT-1 的"_Overall Population"加上"_WT Population"。"_Overall"前面紧跟下划线，`TOTAL_GROUP` 的 `\boverall\b` 匹配不到，而 `_single_population` 只识别 ITT/PP 这类分析人群。
6. **肿瘤与终点的细节问题。**
   - `lymphoma_nos` 之间严格细类匹配会把 sALCL 和 PMLBCL 配在一起。新的 ALCL 正则用 `\balcl\b`，识别不了"sALCL"。
   - "laryn"把良性的呼吸道乳头状瘤病标成了 HNSCC。
   - 早期组只按标题过滤联合用药，组描述里的联合会漏掉：idelalisib 101-07/08(E0057)，样本外还有 TK216+长春新碱扩展组(E0205)。
   - 平局时不优先 RECIST 而用了 irRC(E0122)；单时间点缓解、未确认 BOR 也会被采用。这些都属于小问题。

## 修复建议

1. **`group_is_mono`**：任何含目标药、但名字带 `and|plus|+|,|with|/` 的干预，都按联合处理(直接复用 `drug_entities` 的 combo 标记)；同时检查臂名和臂描述里的 `+|plus|CCRT|chemoradi|followed by`。
2. **`expand_aliases`**：只吸收与已知别名同属一个干预条目、且本身不是其他已知药名的名字。用全部早期药名和常见化疗/放疗词表做黑名单，并排除 placebo。
3. **`is_generic_solid`**：改为 `any(GENERIC_SOLID.search(c) and not labels(c) for c in conds)`，并且只有在没有任何具体肿瘤标签时才视为泛实体瘤。
4. **组肿瘤**：组拿不到标签时，如果试验是单瘤种，就回退到 trial_tumor；不要因为别的组有标签就丢弃。
5. **结局分组键**改为结局序号；同名结局只保留最晚的数据截止。`TOTAL_GROUP` 改成 `(^|[\s_:(])overall\b`；对标题带 `population|subgroup|wt|mutant` 的组做重叠检测，求和后的 N 不得超过试验入组数。
6. **其他**：ALCL 正则改为 `s?alcl`，`papillomatosis` 不贴肿瘤标签；早期组描述里出现 `with|plus|in combination with <药>` 时剔除；平局时优先 RECIST、确认的 BOR 和最佳总缓解。

## 结论

- **早期 ORR**：v2 已基本可用(错误率约 3%)，可以用来做描述性汇总。
- **后期单药 ORR**：仍不可信(错误率 35%，另有 15% 是小问题)。
- **覆盖面**：配对从 769 降到 136(减少 82%)。其中一部分是有意剔除联合用药，但相当一部分来自第 3 条的误伤，并带来选择偏倚。修复第 1–5 条后需要重跑并做第三轮审计。
