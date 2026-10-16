# T004 标准与客户质量标准 PDF 参数抽取样例

- 建议执行者：Claude 执行线程（Sonnet 5.5）
- 审查者：Codex（GitHub 自动审查）、Claude（验收）
- 依赖：操作人提供以下样例 PDF（均为文字版）：
  - 标准：ASTM F2063（镍钛合金化学成分与性能）、ASTM F2516（镍钛超弹材料拉伸试验），可再加 GB 24627
  - 客户质量标准：客户 A 的《长期植入用镍钛丝质量标准及用量》《导管用编织丝质量标准及用量》（代号与真实客户的对照只保存在操作人本地）

## 背景

技术参数库的第一层数据来自标准 PDF，第三层（客户要求单）大多来自客户发来的质量标准 PDF。第一版在系统外用脚本抽取，再人工复核后导入。本任务先用少量样例验证两类文件的抽取准确率，决定后续批量处理方式。

客户质量标准的特点（见 `docs/data-model.md` 3.3 节）：一份文件含多个客户物料号；检验项目（外观、包装、耐腐蚀等）全部物料号共用，尺寸、力学性能、相变温度按物料号分列在附录表格里；每个项目带检测器具和抽样方案（AQL）；尺寸单位英寸与毫米混用。

样例 PDF 放在本地 `tools/param_extract/input/`（已加入 `.gitignore`，**不得提交**）。

## 要做的事

第一版不接入外部大模型服务：语义抽取这一步由执行线程本身完成，脚本负责确定性的部分，并留出可替换的模型接口，第二版接入国内模型服务时只换实现。

1. 在 `tools/param_extract/` 下编写 Python 3.11 脚本 `extract.py`，分三个子命令：
   - `chunk`：用 pdfplumber 提取文字；若某页几乎无文字，标记为“需 OCR”并跳过（OCR 不在本任务范围）。按章节标题切块，记录每块的条款号和页码，输出 `output/<文件名>/chunks.jsonl`。
   - `extract`：对每块调用模型接口 `ModelClient`，要求以 JSON 返回参数列表，结果写入 `output/<文件名>/raw/<块编号>.json`。本任务的真实样例由执行线程按 `prompts/` 中的提示词逐块阅读并写出这些 JSON（等同于一次“模型调用”）；脚本里提供 `ModelClient` 抽象类和一个按环境变量（接口地址、模型名、API Key）配置的通用 HTTP 实现，本任务只用模拟返回测试，不做真实调用。
   - `assemble`：读取 `raw/` 下的 JSON，校验结构，不合格的块记入错误清单（接口方式运行时先重试 1 次）；输出 Excel。
   - 参数字段与 `docs/data-model.md` 中 `standard_param` 一致：`param_key`、`name_zh`、`name_en`、`requirement_type`、`value_min`、`value_max`、`value_text`、`unit_raw`、`unit`、`test_method`、`clause`、`condition_note`，并附原文引用片段 `source_quote`。
   - 标准文件输出 `output/<标准编号>.xlsx`，每行一个参数，末尾留“复核结果”“复核人”两列给人工填写。
   - 用参数 `--kind customer_spec` 处理客户质量标准时，输出 `output/<文件名>.xlsx` 三个工作表：
     - `variants`：客户物料号、名称、形状、加工状态、年用量、年用量单位；
     - `items`：字段与 `customer_spec_item` 一致（含 `variant_no`（空表示共用）、`category`、`part`、`inspection_equipment`、`sampling_plan`、`source_quote`）；
     - `errors`：无法解析的内容及原因。
   - 附录里的“物料号 × 参数”矩阵表格要拆成每个物料号一行条目。
   - 单位：原文写法写入 `unit_raw`（如 `″`、`mm`、`MPa`）；`assemble` 按 `tools/param_extract/units.csv`（规范代码与别名，与 `docs/data-model.md` 的 `unit` 表一致）映射出规范代码写入 `unit`，映射不到的条目写入错误清单。数值保持原文，不做换算（`_base` 由系统导入时计算）。
2. 提示词放在 `tools/param_extract/prompts/` 下的独立文件中，执行线程和将来的接口实现用同一份提示词。
3. 统计每份 PDF 的块数、字符数和抽出的参数条数；接口方式运行时另记调用次数和输入输出 token 数。
4. `tools/param_extract/README.md`：运行方法、环境变量、已知限制，以及第二版接入模型服务时要实现的接口。
5. 用虚构文本编写 pytest 测试（`ModelClient` 用模拟实现，不发生网络调用）。

## 不做的事

- 不做 OCR。
- 不写入数据库。
- 不生成应用指标模板或客户要求单。

## 验收标准

- [ ] `pytest tools/param_extract` 通过，测试中不发生真实网络调用。
- [ ] 对标准样例，操作人或研发人员抽查 20 条参数：数值、单位、出处条款正确率记录在合并请求描述中（目标 ≥ 90%）。
- [ ] 对客户 A 两份质量标准：`variants` 表物料号数量与原文一致（长期植入用 4 个、导管编织用 5 个）；抽查 20 条条目，数值、单位、物料号归属正确率 ≥ 90%；抽样方案全部抽出。
- [ ] 每条参数都带 `source_quote`，能在 PDF 原文中找到。
- [ ] 统计输出（块数、字符数、参数条数）正确。
- [ ] 仓库中没有 PDF 原文、输出文件和 API Key。
- [ ] 第一版不调用任何外部大模型服务。

## 交付物

一个合并请求：`[T004] 标准与客户质量标准 PDF 参数抽取样例`；准确率和统计结果（写在合并请求描述中），用于决定第 3–4 周的批量抽取方案。
