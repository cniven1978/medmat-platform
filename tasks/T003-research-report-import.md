# T003 调研报告转导入表

- 建议执行者：DeepSeek（通过 Cline / Aider 等编码工具在仓库中工作）
- 审查者：Codex（代码审查）、Claude（验收）
- 依赖：无（可与 T001 同时进行）

## 背景

操作人已有一份《医疗器械上游材料供应链调研完整报告》（Markdown，约 55 KB），其中第三章是“产品-原材料-供应商矩阵”表格，附录一是“关键供应商名录”。需要把它们转成系统可批量导入的 Excel，作为材料库和供应商库的首批数据。

报告文件由操作人放到本地 `tools/research_import/input/`（该目录已加入 `.gitignore`，**不得提交**）。

## 要做的事

1. 在 `tools/research_import/` 下编写 Python 3.11 脚本 `convert.py`：
   - 读取报告 Markdown，解析第三章四个领域（心血管、神经介入、骨科含运动医学、其他耗材）的矩阵表格。
   - 输出 `output/materials.xlsx`，列与 `docs/data-model.md` 中 `material`、`device_product`、`material_device`、`material_supplier` 对应（每张表一个工作表）。
   - 解析附录一，输出 `output/organizations.xlsx`（`organization` 表字段，`type = supplier`，区分国内 / 国际）。
   - 同名材料、同名供应商去重；无法解析的行写入 `output/unparsed.txt` 并注明原因，不要猜。
   - 数值字段（市场规模、增速）保留原文到 `notes`，能解析成数字的再填数值列。
2. `tools/research_import/README.md`：运行方法。
3. 用一份**虚构的**小型 Markdown 样例（放在 `tools/research_import/tests/fixtures/`）编写 pytest 测试。
4. `tools/requirements.txt` 列出依赖（如 `pandas`、`openpyxl`、`pytest`）。

## 不做的事

- 不调用任何大模型接口；这是确定性的解析脚本。
- 不写入数据库（导入功能在后续任务中由系统实现）。

## 验收标准

- [ ] `pytest tools/research_import` 通过。
- [ ] 在真实报告上运行后，`materials.xlsx` 中材料数量与报告第三章表格行数一致（去重后），`unparsed.txt` 中的每一行都有原因。
- [ ] 操作人抽查 10 行，与报告原文一致。
- [ ] 仓库中没有报告原文或输出文件。

## 交付物

一个合并请求：`[T003] 调研报告转导入表`；操作人本地生成的两个 Excel 文件（不提交）。
