# 调研报告转导入表（T003）

把《医疗器械上游材料供应链调研完整报告》Markdown 转成材料库、供应商库的批量导入 Excel。确定性解析，不调用大模型，不写数据库。

## 运行

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r tools/requirements.txt

# 1. 把报告放到 tools/research_import/input/（该目录和 output/ 均已加入 .gitignore，不得提交）
# 2. 运行
python3 tools/research_import/convert.py
#    或指定路径：--input <报告.md> --output-dir <输出目录>

# 测试（使用虚构样例）
pytest tools/research_import
```

## 输出（`output/`）

| 文件 | 内容 |
| --- | --- |
| `materials.xlsx` | 四个工作表：`material`、`device_product`、`material_device`、`material_supplier`，列名与 `docs/data-model.md` 一致 |
| `organizations.xlsx` | 工作表 `organization`，`type = supplier`，`region` 为“国内 / 国际”，`country` 国内填“中国”、国际取括号内国别并写全称（美 → 美国） |
| `unparsed.txt` | 无法解析的行：`行号 ⇥ 原因 ⇥ 原文`，每行都有原因 |

## 解析规则

- 只解析“第三章”下含“核心原材料”列的表（按领域小节标题归入心血管 / 神经介入 / 骨科 / 其他耗材）和“附录一”的供应商名录；按表头列名取列，不依赖列顺序。
- **材料去重键**：(核心原材料, 材料规格/等级)。同名但牌号不同（如 L-605 与 MP35N）是两种材料。材料名括号内是纯英文时拆为 `name_en`。
- `device_product.name_zh` 取“产品类型”，“产品名称示例”和序号写入 `material_device.role_note`。
- **数值列**：`market_size_wan_cny`、`growth_3y`、`forecast_3y` 仅当该材料只出现在一行时填写；区间取中点，增速以百分数填写（`5` 表示 5%）。多行合并的材料、或文本里有多余数字 / 无数字时留空。所有原文（垄断标记、年需求量、市场规模、增速、预测）按行保留在 `notes`。
- `monopoly_flag`、`category`、`code`、`code_class` 不猜，留空（垄断标记原文在 `notes`），由人工或导入功能补充。
- 供应商按“、”切分（括号内不切）；括号里的国别写入 `country`，其他括号内容（如“分销”“在研”、份额）写入 `material_supplier.note` / 供应商备注。纯英文名同时填 `name_zh` 和 `name_en`。
- `organizations.xlsx` 包含附录一和矩阵表中出现的全部供应商（按名称不区分大小写去重），保证 `material_supplier` 引用的企业都有对应记录。
- “少量研发”“尚无量产”这类不是企业名称的内容写入 `unparsed.txt`。
- `material_device`、`material_supplier` 用名称列（材料名 + 牌号、企业名）关联，导入功能按这些名称匹配主键。
