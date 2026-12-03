# Early-signal pilot：AI 的判断来自证据还是记忆

**问题。** 早期（I 期 / I-II 期）单药肿瘤试验里，某个癌种的客观缓解信号，后来在同药同癌种的单药试验里能不能站住？LLM 预测这件事时，本事有多少来自早期人体数据，有多少来自它对药物的已有认识（包括记住的结果）？

**主要结果（数据快照 2026-12-02，v4 管线）**

- 4 轮独立核查后，得到 71 个干净的“早期单元 → 后期单药缓解率”配对，覆盖 38 个药。最终残余错误：早期单元 4/30，后续配对 2/40。
- 早期信号会回归：后期对早期原始缓解率的斜率为 0.60（0.30–0.83）。早期数据本身有信息：贝叶斯收缩的 MAE 为 12.6 个百分点，常数基线为 16.8。
- 身份 × 证据因子拆解（GPT-6 Luna / 6.1 Terra / 6.2 Sol）：
  - 只给机制、不给数据时 MAE 为 9.7–10.9；
  - 再加入早期数据，误差变化 +0.3 到 +1.1，CI 含 0；
  - 身份隐藏、只给数据时 MAE 为 12.5–13.3，与贝叶斯收缩相当。
- 记忆：只给药名、癌种和年份，模型能报出 28–68% 的具体后续单药试验编号。
- 人群可比性：两个模型判读加 20 对复核估计，215 对“早期队列 → 后期单药试验”中只有约 17%（8–40%）人群可比。后续试验大多换了线数、标志物或治疗场景，所以这里的“后期结果”主要反映药物之后在新人群里的表现。
- 前瞻登记：为 61 对尚未在 CT.gov 公布结果的后续试验存档了预测，见 `report/m5_predictions.tsv`；本目录的 git 提交时间即预测时间戳。

完整说明、每页 PPT 的讲稿：`report/final_report.html`。汇报用 PPT：`report/teacher_deck.pptx`。

## 复现

```sh
pip install -r requirements.txt            # Python 3.11
OFFLINE=1 ./run_all.sh all                 # 从 raw/*.min.json.gz 离线重建所有表格并重算全部指标（不调模型）
./run_all.sh models                        # 重新调用模型：需要 Codex CLI 且 `codex login`（ChatGPT 账号）；可断点续跑
./run_all.sh fetch                         # 联网刷新 CT.gov 记录（约 1 请求/秒），会改变快照
```

- 离线重建结果与原始完整缓存的结果已逐行比对，完全一致。
- 模型输出不是确定性的，`runs/` 中保存了本次实际使用的全部提示词和回答。
- 第一阶段数据（`trial_results.tsv.gz`、`verified_history.tsv.gz`）读取自仓库根目录的 `data/`。

## 目录

| 路径 | 内容 |
| --- | --- |
| `scripts/s0_*`–`s4_*` | 抓取 / 裁剪记录 → 早期单元 → 后续试验 → 关联 → 回归与申办方分析 |
| `scripts/response.py`, `units.py`, `taxonomy.py` | 缓解数抽取、臂级单药判定、癌种分类（4 轮核查后的 v4） |
| `scripts/s5_*`, `s10_*`, `prompts.py`, `codex_runner.py`, `sysprompt.txt`, `schemas/` | 模型任务、提示词与调度。调度器关闭联网、换掉系统提示，并逐次审计工具调用 |
| `scripts/s6_*`, `s8_*`, `s11_*`, `s12_*`, `m1a_*` | 评分：M1–M5、选择性分析、分层与混合、前瞻登记表 |
| `scripts/s13_report.py`, `scripts/deck/` | 从结果文件生成 HTML 报告与 PPT |
| `data/units_analysis.tsv` | 主表：每行一个早期单元，含后续跟进、后期单药缓解与收缩估计 |
| `data/prospective_targets.tsv` | 前瞻目标（`tier=prospective` 为主要完成日期 ≥2027 或仍在招募） |
| `raw/*.min.json.gz` | 裁剪后的 CT.gov 记录快照：只保留管线读取的字段 |
| `runs/<exp>_tasks.jsonl`, `runs/<exp>/results.jsonl` | 每次模型调用的提示词、模型、原始回答、解析结果、审计标记 |
| `report/` | 各实验汇总、4 轮核查记录 `qa*_audit.tsv`、案例卡、最终报告与 PPT |

实验代号说明：
- M0：生成机制描述；
- M1：记忆探针（A 为 20 对已核实配对，B 为可比单元）；
- M2：预测（显示或隐藏药名）；
- M3：样本量与对调扰动；
- M4：身份 × 证据拆解；
- M5：前瞻预测；
- M6：人群可比性判读。

## 影响结论的局限

- 后续试验大多换了人群（估计只有约 17% 的配对可比）；人群判断以模型为主，仅 20 对经过复核。
- “只给机制”的提示仍可能暴露药物身份。
- 样本只有 71 个单元，其中血液肿瘤 14 个。
- 只测了 OpenAI 一家的模型，经 Codex 调用，推理强度为 medium。

数据仅来自 ClinicalTrials.gov 的公开汇总结果，不含个体数据，适用其[使用条款](https://clinicaltrials.gov/about-site/terms-conditions)。
