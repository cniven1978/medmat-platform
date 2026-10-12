# T004 标准 PDF 参数抽取样例

- 建议执行者：DeepSeek（通过 Cline / Aider 等编码工具在仓库中工作）
- 审查者：Codex（代码审查）、Claude（验收）
- 依赖：操作人提供 2–3 份标准 PDF 样例（建议含 1 份文字版、1 份扫描版，并至少 1 份与镍钛合金相关）

## 背景

技术参数库的第一层数据来自标准 PDF。第一版在系统外用脚本抽取，再人工复核后导入。本任务先用少量样例验证抽取方案的准确率，决定后续批量处理方式。

样例 PDF 放在本地 `tools/param_extract/input/`（已加入 `.gitignore`，**不得提交**）。

## 要做的事

1. 在 `tools/param_extract/` 下编写 Python 3.11 脚本 `extract.py`：
   - 用 pdfplumber 提取文字；若某页几乎无文字，标记为“需 OCR”并跳过（OCR 不在本任务范围）。
   - 按章节标题切块，记录每块的条款号和页码。
   - 对每块调用 DeepSeek API（模型名、API Key 从环境变量读取），要求以 JSON 返回参数列表，字段与 `docs/data-model.md` 中 `standard_param` 一致：`param_key`、`name_zh`、`name_en`、`requirement_type`、`value_min`、`value_max`、`value_text`、`unit`、`test_method`、`clause`、`condition_note`，并附原文引用片段 `source_quote`。
   - 校验 JSON 结构，不合格的块重试 1 次，仍失败则记入错误清单。
   - 输出 `output/<标准编号>.xlsx`，每行一个参数，末尾留“复核结果”“复核人”两列给人工填写。
2. 提示词放在 `tools/param_extract/prompts/` 下的独立文件中，便于调整。
3. 记录每份 PDF 的调用次数、输入输出 token 数和估算费用。
4. `tools/param_extract/README.md`：运行方法、环境变量、已知限制。
5. 用虚构文本编写 pytest 测试（模拟 API 返回，不真实调用）。

## 不做的事

- 不做 OCR。
- 不写入数据库。
- 不生成应用指标模板或客户要求单。

## 验收标准

- [ ] `pytest tools/param_extract` 通过，测试中不发生真实网络调用。
- [ ] 对文字版样例，操作人或研发人员抽查 20 条参数：数值、单位、出处条款正确率记录在合并请求描述中（目标 ≥ 90%）。
- [ ] 每条参数都带 `source_quote`，能在 PDF 原文中找到。
- [ ] 费用统计输出正确。
- [ ] 仓库中没有 PDF 原文、输出文件和 API Key。

## 交付物

一个合并请求：`[T004] 标准 PDF 参数抽取样例`；准确率和费用的统计结果（写在合并请求描述中），用于决定第 3–4 周的批量抽取方案。
