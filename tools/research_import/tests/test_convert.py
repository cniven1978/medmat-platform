from pathlib import Path

import pytest
from openpyxl import load_workbook

import convert

FIXTURE = Path(__file__).parent / "fixtures" / "sample_report.md"


@pytest.fixture(scope="module")
def res():
    return convert.convert(FIXTURE.read_text(encoding="utf-8"))


def test_split_top_level_ignores_separators_inside_parens():
    assert convert.split_top_level("A(美/x、y)、B(德)") == ["A(美/x、y)", "B(德)"]


def test_parse_range():
    assert convert.parse_range("约8,000-10,000") == 9000
    assert convert.parse_range("约1,000") == 1000
    assert convert.parse_range("CAGR 5-7%", percent=True) == 6
    assert convert.parse_range("待定", percent=True) is None
    assert convert.parse_range("CAGR 5%/年，市占70-80%", percent=True) is None


def test_parse_org_country_and_notes():
    o = convert.parse_org("Beta Works(德/Premium(R))", domestic=False)
    assert (o.name_zh, o.name_en, o.country, o.note) == ("Beta Works", "Beta Works", "德国", "Premium(R)")
    o = convert.parse_org("南方乙金属(分销)", domestic=True)
    assert (o.name_zh, o.name_en, o.country, o.note) == ("南方乙金属", "", "中国", "分销")
    o = convert.parse_org("Gamma Poly(日)41.3%", domestic=False)
    assert o.country == "日本" and o.note == "41.3%"
    assert convert.parse_org("少量研发(无量产)", domestic=True) is None


def test_country_uses_full_names():
    for short, full in [("美", "美国"), ("荷", "荷兰"), ("比", "比利时"), ("瑞典", "瑞典")]:
        assert convert.parse_org(f"X Co({short})", domestic=False).country == full


def test_material_name_english_in_parens():
    assert convert.parse_material_name("虚构合金甲(AlloyA)") == ("虚构合金甲", "AlloyA")
    assert convert.parse_material_name("ePTFE(植入级)") == ("ePTFE(植入级)", "")


def test_only_chapter_three_matrix_parsed(res):
    # 序号 1、2、3、5 成功；4 列数不对、6 材料为空、7 领域未知
    assert res.matrix_row_count == 5  # 序号 1,2,3,5,6（6 解析到行但材料为空）
    assert all("附录二" not in o.name_zh and o.name_zh != "Zeta" for o in res.orgs.values())


def test_materials_deduplicated_by_name_and_grade(res):
    assert set(res.materials) == {
        ("虚构合金甲", "GRADE-1"), ("虚构合金甲", "GRADE-2"), ("虚构聚合物乙", "医用级"),
    }
    assert len(res.materials[("虚构聚合物乙", "医用级")]["rows"]) == 2


def test_unparsed_has_reason_for_each_line(res):
    reasons = "\n".join(res.unparsed)
    assert "第" in reasons and "列数" in reasons          # 序号 4
    assert "核心原材料为空" in reasons                      # 序号 6
    assert "无法判断领域" in reasons                        # 序号 7
    assert "少量研发" in reasons                            # 非企业名称
    assert all(line.count("\t") >= 2 for line in res.unparsed)


def test_outputs(res, tmp_path):
    convert.write_outputs(res, tmp_path)
    wb = load_workbook(tmp_path / "materials.xlsx")
    assert wb.sheetnames == ["material", "device_product", "material_device", "material_supplier"]
    mats = list(wb["material"].iter_rows(values_only=True))
    assert list(mats[0]) == convert.MATERIAL_COLUMNS
    assert len(mats) - 1 == 3
    by_name = {(r[2], r[5]): r for r in mats[1:]}
    # 单行材料填数值（区间取中点），多行合并材料数值留空、原文进 notes
    a = by_name[("虚构合金甲", "GRADE-1")]
    assert a[3] == "AlloyA" and (a[10], a[11], a[12]) == (9000, 5, 6)
    p = by_name[("虚构聚合物乙", "医用级")]
    assert p[10] is None and p[11] is None and "序号2" in p[13] and "序号3" in p[13]

    devices = list(wb["device_product"].iter_rows(values_only=True))[1:]
    assert {(d[0], d[1]) for d in devices} == {("心血管", "甲类支架"), ("心血管", "乙类导管"), ("神经介入", "丁类线圈")}

    sup = list(wb["material_supplier"].iter_rows(values_only=True))[1:]
    pairs = {(s[0], s[2], s[3]) for s in sup}
    assert ("虚构聚合物乙", "Gamma Poly", False) in pairs
    assert len([s for s in sup if s[0] == "虚构聚合物乙" and s[2] == "Gamma Poly"]) == 1

    orgs = list(load_workbook(tmp_path / "organizations.xlsx")["organization"].iter_rows(values_only=True))
    assert list(orgs[0]) == convert.ORG_COLUMNS
    names = [o[0] for o in orgs[1:]]
    assert len(names) == len(set(n.lower() for n in names))
    assert "北方戊科技" in names and "Epsilon GmbH" in names  # 来自附录一
    assert all(o[2] == "supplier" for o in orgs[1:])
    assert "尚无量产" in (tmp_path / "unparsed.txt").read_text(encoding="utf-8")


def test_cli(tmp_path):
    assert convert.main(["--input", str(FIXTURE), "--output-dir", str(tmp_path)]) == 0
    assert (tmp_path / "materials.xlsx").exists()
