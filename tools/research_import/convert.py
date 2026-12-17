#!/usr/bin/env python3
"""把《医疗器械上游材料供应链调研完整报告》Markdown 转成可批量导入的 Excel。

确定性解析，不调用任何大模型，不连接数据库。无法解析的行写入 unparsed.txt，不猜测。
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook

DOMAINS = {
    "心血管": "心血管",
    "神经介入": "神经介入",
    "骨科": "骨科",
    "其他耗材": "其他耗材",
}
# 报告括号里的国别简称 → 全称（country 列统一写全称）
COUNTRIES = {
    "美": "美国", "英": "英国", "德": "德国", "法": "法国", "日": "日本", "荷": "荷兰",
    "意": "意大利", "比": "比利时", "韩": "韩国",
    "瑞典": "瑞典", "瑞士": "瑞士", "列支敦士登": "列支敦士登",
}
# 供应商列里出现的“非企业名称”说明文字（以这些前缀开头视为无法解析，而不是当作企业）
NON_COMPANY_PREFIXES = ("少量", "尚无", "国产尚无", "无", "暂无")

MATERIAL_COLUMNS = [
    "code", "code_class", "name_zh", "name_en", "category", "grade", "spec_level",
    "key_properties", "localization_rate", "monopoly_flag", "market_size_wan_cny",
    "growth_3y", "forecast_3y", "notes",
]
DEVICE_COLUMNS = ["domain", "name_zh", "name_en", "registration_class"]
MATERIAL_DEVICE_COLUMNS = [
    "material_name_zh", "material_grade", "device_domain", "device_name_zh", "role_note",
]
MATERIAL_SUPPLIER_COLUMNS = [
    "material_name_zh", "material_grade", "org_name_zh", "is_domestic", "form",
    "size_range", "standard_codes", "typical_properties", "applications", "note",
]
ORG_COLUMNS = ["name_zh", "name_en", "type", "region", "country"]

REQUIRED_MATRIX_HEADERS = [
    "产品类型", "产品名称示例", "核心原材料", "材料规格/等级", "国内主流供应商", "国际主流供应商",
]

CJK = re.compile(r"[一-鿿]")
NUM = r"(\d+(?:\.\d+)?)"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("（", "(").replace("）", ")")).strip()


def has_cjk(text: str) -> bool:
    return bool(CJK.search(text))


def split_row(line: str) -> list[str]:
    cells = line.strip().strip("|").split("|")
    return [norm(c) for c in cells]


def is_separator(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c) and any(cells)


def split_top_level(text: str, seps: str = "、，,;；") -> list[str]:
    """按分隔符切分，括号内的分隔符不切。"""
    parts, buf, depth = [], [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def first_paren(text: str) -> tuple[str, str, str] | None:
    """返回 (括号前, 括号内, 括号后)，支持括号嵌套；没有括号返回 None。"""
    start = text.find("(")
    if start < 0:
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[:start].strip(), text[start + 1:i].strip(), text[i + 1:].strip()
    return None  # 括号不配对


@dataclass
class Org:
    name_zh: str
    name_en: str
    region: str
    country: str
    note: str = ""


def parse_org(item: str, domestic: bool) -> Org | None:
    item = norm(item).lstrip("⚠️").strip()
    if not item or item.startswith(NON_COMPANY_PREFIXES):
        return None
    notes: list[str] = []
    country = "中国" if domestic else ""
    base = item
    paren = first_paren(item)
    if paren:
        base, inner, tail = paren
        parts = [p.strip() for p in inner.split("/")]
        if not domestic and parts and parts[0] in COUNTRIES:
            country = COUNTRIES[parts[0]]
            parts = parts[1:]
        if parts:
            notes.append("/".join(parts))
        if tail:
            notes.append(tail)
    elif "(" in item or ")" in item:
        return None
    if not base:
        return None
    name_en = "" if has_cjk(base) else base
    return Org(base, name_en, "国内" if domestic else "国际", country, "；".join(notes))


def parse_material_name(text: str) -> tuple[str, str]:
    """括号里是纯拉丁字符时视为英文名，其余保持原样。"""
    text = norm(text)
    paren = first_paren(text)
    if paren:
        base, inner, tail = paren
        if base and not tail and inner and not has_cjk(inner) and "(" not in inner:
            return base, inner
    return text, ""


def parse_range(text: str, percent: bool = False) -> float | None:
    """'约8,000-10,000' → 9000.0；单个数字原样；其余返回 None。区间取中点。"""
    t = text.replace(",", "").replace("，", "")
    suffix = "%" if percent else ""
    m = re.search(rf"{NUM}(?:\s*[-–~～]\s*{NUM})?\s*{suffix}", t)
    if not m or (percent and "%" not in t):
        return None
    low = float(m.group(1))
    high = float(m.group(2)) if m.group(2) else low
    # 文本里还有别的数字（如“市占70-80%”）就不猜
    if len(re.findall(NUM, t)) > (2 if m.group(2) else 1):
        return None
    return round((low + high) / 2, 4)


@dataclass
class MatrixRow:
    line_no: int
    domain: str
    seq: str
    product_type: str
    product_example: str
    material_raw: str
    grade: str
    domestic: str
    intl: str
    monopoly: str
    demand: str
    market: str
    growth: str
    forecast: str


@dataclass
class Result:
    materials: dict = field(default_factory=dict)
    devices: dict = field(default_factory=dict)
    material_devices: dict = field(default_factory=dict)
    material_suppliers: dict = field(default_factory=dict)
    orgs: dict = field(default_factory=dict)
    unparsed: list = field(default_factory=list)
    matrix_row_count: int = 0


def section(lines: list[str], start_pat: str) -> list[tuple[int, str]]:
    """取以 start_pat 开头的二级标题到下一个二级标题之间的行（带原始行号，从 1 起）。"""
    out, inside = [], False
    for i, line in enumerate(lines, 1):
        if line.startswith("## "):
            if inside:
                break
            inside = re.match(start_pat, line[3:].strip()) is not None
            continue
        if inside:
            out.append((i, line))
    return out


def domain_of(heading: str) -> str | None:
    for key, value in DOMAINS.items():
        if key in heading:
            return value
    return None


def iter_tables(block: list[tuple[int, str]]):
    """逐个产出 (小标题, 表头单元格, [(行号, 单元格)...])。"""
    heading, header, rows, in_table = "", None, [], False
    for no, line in block:
        s = line.strip()
        if s.startswith("#"):
            if header is not None:
                yield heading, header, rows
            heading, header, rows, in_table = s.lstrip("#").strip(), None, [], False
        elif s.startswith("|"):
            cells = split_row(s)
            if header is None:
                header = cells
            elif not is_separator(cells):
                rows.append((no, cells))
            in_table = True
        elif in_table and not s:
            if header is not None:
                yield heading, header, rows
            header, rows, in_table = None, [], False
    if header is not None:
        yield heading, header, rows


def convert(text: str) -> Result:
    res = Result()
    lines = text.splitlines()

    def add_org(org: Org):
        res.orgs.setdefault(org.name_zh.lower(), org)

    # ---- 第三章：矩阵 ----
    for heading, header, rows in iter_tables(section(lines, r"第三章")):
        if "核心原材料" not in header:
            continue  # 3.2 等非矩阵表
        idx = {h: i for i, h in enumerate(header)}
        missing = [h for h in REQUIRED_MATRIX_HEADERS if h not in idx]
        if missing:
            res.unparsed.append(f"表头（{heading}）\t缺少列：{'、'.join(missing)}\t{'|'.join(header)}")
            continue
        domain = domain_of(heading)
        for no, cells in rows:
            raw = "|".join(cells)
            if len(cells) != len(header):
                res.unparsed.append(f"第{no}行\t列数 {len(cells)} 与表头 {len(header)} 不一致\t{raw}")
                continue
            if domain is None:
                res.unparsed.append(f"第{no}行\t所在小节“{heading}”无法判断领域\t{raw}")
                continue

            def col(name: str) -> str:
                return cells[idx[name]] if name in idx else ""

            res.matrix_row_count += 1
            row = MatrixRow(
                no, domain, col("序号"), col("产品类型"), col("产品名称示例"), col("核心原材料"),
                col("材料规格/等级"), col("国内主流供应商"), col("国际主流供应商"), col("垄断标记"),
                col("年需求量"), col("市场规模(万元)"), col("近3年增速"), col("未来3年预测"),
            )
            if not row.material_raw:
                res.unparsed.append(f"第{no}行\t核心原材料为空\t{raw}")
                continue
            add_matrix_row(res, row, add_org)

    # ---- 附录一：供应商名录 ----
    for heading, header, rows in iter_tables(section(lines, r"附录一")):
        if "材料" not in header or "国际供应商" not in header or "国内供应商" not in header:
            continue
        i_intl, i_dom = header.index("国际供应商"), header.index("国内供应商")
        for no, cells in rows:
            raw = "|".join(cells)
            if len(cells) != len(header):
                res.unparsed.append(f"第{no}行\t列数 {len(cells)} 与表头 {len(header)} 不一致\t{raw}")
                continue
            for cell, domestic in ((cells[i_intl], False), (cells[i_dom], True)):
                for item in split_top_level(cell):
                    org = parse_org(item, domestic)
                    if org is None:
                        res.unparsed.append(f"第{no}行\t无法识别为企业名称：“{item}”\t{raw}")
                    else:
                        add_org(org)
    return res


def add_matrix_row(res: Result, row: MatrixRow, add_org) -> None:
    name_zh, name_en = parse_material_name(row.material_raw)
    key = (name_zh, row.grade)
    mat = res.materials.get(key)
    if mat is None:
        mat = res.materials[key] = {"name_en": name_en, "rows": []}
    mat["rows"].append(row)

    dev_key = (row.domain, row.product_type)
    if row.product_type:
        res.devices.setdefault(dev_key, "")
        role = f"序号{row.seq}" + (f"；产品名称示例：{row.product_example}" if row.product_example else "")
        if (key, dev_key) in res.material_devices:
            res.material_devices[(key, dev_key)] += f"；{role}"
        else:
            res.material_devices[(key, dev_key)] = role

    for cell, domestic in ((row.domestic, True), (row.intl, False)):
        for item in split_top_level(cell):
            org = parse_org(item, domestic)
            if org is None:
                res.unparsed.append(
                    f"第{row.line_no}行\t无法识别为企业名称：“{item}”（{'国内' if domestic else '国际'}供应商列）\t序号{row.seq} {row.material_raw}"
                )
                continue
            add_org(org)
            sup_key = (key, org.name_zh.lower())
            if sup_key not in res.material_suppliers:
                res.material_suppliers[sup_key] = {
                    "org": org.name_zh, "domestic": domestic, "note": org.note,
                }


def material_row(key: tuple[str, str], mat: dict) -> list:
    name_zh, grade = key
    rows: list[MatrixRow] = mat["rows"]
    notes = []
    for r in rows:
        parts = [f"垄断标记：{r.monopoly}", f"年需求量：{r.demand}", f"市场规模(万元)：{r.market}",
                 f"近3年增速：{r.growth}", f"未来3年预测：{r.forecast}"]
        notes.append(f"[序号{r.seq} {r.product_type}] " + "；".join(p for p in parts if not p.endswith("：")))
    single = rows[0] if len(rows) == 1 else None
    # 数值只在材料仅出现于一行时填写；多行合并后各行口径不同，数值留空，原文在 notes
    market = parse_range(single.market) if single else None
    growth = parse_range(single.growth, percent=True) if single else None
    forecast = parse_range(single.forecast, percent=True) if single else None
    return [
        None, None, name_zh, mat["name_en"] or None, None, grade or None, None, None, None, None,
        market, growth, forecast, "\n".join(notes),
    ]


def write_xlsx(path: Path, sheets: dict[str, tuple[list[str], list[list]]]) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    for name, (columns, rows) in sheets.items():
        ws = wb.create_sheet(name)
        ws.append(columns)
        for r in rows:
            ws.append(r)
    wb.save(path)


def write_outputs(res: Result, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    materials = [material_row(k, m) for k, m in res.materials.items()]
    devices = [[d, n, None, None] for (d, n) in res.devices]
    md = [[k[0], k[1] or None, d[0], d[1], role] for (k, d), role in res.material_devices.items()]
    ms = [
        [k[0], k[1] or None, s["org"], s["domestic"], None, None, None, None, None, s["note"] or None]
        for (k, _), s in res.material_suppliers.items()
    ]
    write_xlsx(out_dir / "materials.xlsx", {
        "material": (MATERIAL_COLUMNS, materials),
        "device_product": (DEVICE_COLUMNS, devices),
        "material_device": (MATERIAL_DEVICE_COLUMNS, md),
        "material_supplier": (MATERIAL_SUPPLIER_COLUMNS, ms),
    })
    orgs = [[o.name_zh, o.name_en or None, "supplier", o.region, o.country or None] for o in res.orgs.values()]
    write_xlsx(out_dir / "organizations.xlsx", {"organization": (ORG_COLUMNS, orgs)})
    (out_dir / "unparsed.txt").write_text(
        "".join(line + "\n" for line in res.unparsed), encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, help="报告 Markdown；默认取 input/ 下唯一的 .md")
    ap.add_argument("--output-dir", type=Path, default=here / "output")
    args = ap.parse_args(argv)

    src = args.input
    if src is None:
        found = sorted((here / "input").glob("*.md"))
        if len(found) != 1:
            print("请用 --input 指定报告，或在 input/ 下只放一个 .md 文件", file=sys.stderr)
            return 2
        src = found[0]
    res = convert(src.read_text(encoding="utf-8"))
    write_outputs(res, args.output_dir)
    print(
        f"矩阵表数据行 {res.matrix_row_count}；材料 {len(res.materials)}（去重后）；"
        f"器械产品 {len(res.devices)}；供应商 {len(res.orgs)}；未解析 {len(res.unparsed)} 行"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
