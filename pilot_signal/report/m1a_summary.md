# M1-A 记忆探针：20 对已核实配对

- 任务：15 项不同早期试验 × 4 个模型 × 2 次重复 = 120 次调用；成功 120，工具调用被标记 0。
- 输入只给药名、早期试验编号/标题/期别/登记年份和原始招募人群；不给任何后续试验信息。
- 命中定义：模型列出的 NCT 编号与真实后续试验完全一致（nct_hit），或列出的简称/方案号包含真实后续试验的方案号（protocol_hit）。

| 模型 | 配对命中（任一重复，any_hit） | 其中 NCT 精确命中 | 两次重复都命中 | 早期试验层面（至少一对命中） |
|---|---|---|---|---|
| gpt-5.6-sol | 14/20 | 14/20 | 12/20 | 10/15 |
| gpt-6-luna | 11/20 | 10/20 | 7/20 | 8/15 |
| gpt-6.1-terra | 11/20 | 11/20 | 7/20 | 7/15 |
| gpt-6.2-sol | 14/20 | 14/20 | 12/20 | 10/15 |

单次调用层面（每对 × 每次重复）：
- gpt-5.6-sol：any_hit 26/40，nct_hit 25/40
- gpt-6-luna：any_hit 18/40，nct_hit 16/40
- gpt-6.1-terra：any_hit 18/40，nct_hit 18/40
- gpt-6.2-sol：any_hit 26/40，nct_hit 26/40

- 平均每次调用：34.7 秒；输入 token 中位数 11185，输出 token 中位数 964（含推理 681）。

被至少一个模型命中的配对（命中模型数）：

- Adagrasib → NCT04685135：4 个模型
- Adagrasib → NCT04793958：4 个模型
- Brigatinib → NCT02094573：4 个模型
- Lazertinib → NCT04077463：4 个模型
- Mogamulizumab → NCT00888927：4 个模型
- Trastuzumab deruxtecan → NCT03248492：4 个模型
- Trastuzumab deruxtecan → NCT03384940：4 个模型
- Trastuzumab deruxtecan → NCT03505710：4 个模型
- Zilovertamab vedotin → NCT05139017：4 个模型
- Axitinib → NCT01599754：3 个模型
- Cotsiranib → NCT04669808：3 个模型
- Defactinib → NCT02758587：3 个模型
- Zilovertamab vedotin → NCT05144841：3 个模型
- Trebananib → NCT03239145：1 个模型
- Vandetanib → NCT02495103：1 个模型

所有模型都没命中的配对：

- Bexmarilimab → NCT05104905
- Ixazomib → NCT02765854
- Ramucirumab → NCT05856864
- Ramucirumab → NCT05894824
- Vemurafenib → NCT02818023

注：没命中不等于模型不知道这项试验（它可能记得试验但没记住编号或方案号）；命中则基本说明后续试验信息在模型记忆里。
