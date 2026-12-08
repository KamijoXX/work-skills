#!/usr/bin/env python3
"""
Smoke test suite for probe_table.py covering all 11 OOXML and CSV edge fixtures.
"""

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PROBE = Path(__file__).resolve().parent.parent / "scripts" / "probe_table.py"


def run_probe(*args: str) -> dict:
    proc = subprocess.run(
        [sys.executable, str(PROBE), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def build_fixture_reordered_and_features(path: Path) -> None:
    """
    Covers:
    1. Reordered sheet mapping via workbook.xml.rels (SheetB -> sheet2.xml, SheetA -> sheet1.xml)
    2. Merged cell <mergeCells> at end of sheet XML
    3. Sparse column jump r="D5"
    4. Row jump + >50 consecutive empty rows break
    5. Rich text <si><r><t>
    6. Formula cached string t="str"
    7. Formula without cache [FORMULA_NO_CACHE]
    8. Excel error t="e" (#N/A -> [EXCEL_ERROR])
    9. Date serial in styles.xml + non-date custom format 0.0"m" not misclassified
    """
    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
</Types>"""
    workbook_xml = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
          xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <workbookPr date1904="0"/>
  <sheets>
    <sheet name="SheetB" sheetId="2" r:id="rId2"/>
    <sheet name="SheetA" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>"""
    workbook_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="/xl/worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
</Relationships>"""
    shared_strings = """<?xml version="1.0" encoding="UTF-8"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="4" uniqueCount="4">
  <si><t>id</t></si>
  <si><r><t>Rich</t></r><r><t>Text</t></r></si>
  <si><t>val_col</t></si>
  <si><t>tail_after_gap</t></si>
</sst>"""
    styles_xml = """<?xml version="1.0" encoding="UTF-8"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="1">
    <numFmt numFmtId="164" formatCode="0.0&quot;m&quot;"/>
  </numFmts>
  <cellXfs count="3">
    <xf numFmtId="0"/>
    <xf numFmtId="14"/>
    <xf numFmtId="164"/>
  </cellXfs>
</styleSheet>"""
    sheet2_xml = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1">
      <c r="A1" t="s"><v>0</v></c>
      <c r="B1" t="s"><v>1</v></c>
      <c r="C1" t="s"><v>2</v></c>
      <c r="D1" t="str"><f>"hdr"</f><v>extra</v></c>
    </row>
    <row r="2">
      <c r="A2"><v>101</v></c>
      <c r="B2" s="1"><v>45678</v></c>
      <c r="C2" s="2"><v>12.5</v></c>
      <c r="D2" t="e"><f>1/0</f><v>#N/A</v></c>
    </row>
    <row r="5">
      <c r="A5"><v>102</v></c>
      <c r="D5"><f>A2+1</f></c>
    </row>
    <row r="70">
      <c r="A70" t="s"><v>3</v></c>
    </row>
  </sheetData>
  <mergeCells count="1">
    <mergeCell ref="A1:B1"/>
  </mergeCells>
</worksheet>"""
    sheet1_xml = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1"><c r="A1" t="inlineStr"><is><t>from_sheet1</t></is></c></row>
  </sheetData>
</worksheet>"""

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/sharedStrings.xml", shared_strings)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml)


def build_fixture_no_sst_inlinestr(path: Path) -> None:
    """Covers .xlsx without sharedStrings.xml using inlineStr."""
    workbook_xml = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
          xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="InlineOnly" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>"""
    workbook_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
</Relationships>"""
    sheet1_xml = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1"><c r="A1" t="inlineStr"><is><t>col_a</t></is></c></row>
    <row r="2"><c r="A2" t="inlineStr"><is><r><t>hello</t></r><r><t>_world</t></r></is></c></row>
  </sheetData>
</worksheet>"""
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet1_xml)


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="table_audit_smoke_") as tmp:
        tmp_dir = Path(tmp)

        xlsx1 = tmp_dir / "reordered.xlsx"
        build_fixture_reordered_and_features(xlsx1)

        # Preview check
        prev = run_probe(str(xlsx1), "--mode", "preview", "--preview-rows", "5")
        assert prev["sheets"][0]["sheet_name"] == "SheetB", "1. Reordered sheet mapping failed"
        assert prev["sheets"][1]["sheet_name"] == "SheetA", "1. Reordered sheet2 mapping failed"
        s_b = prev["sheets"][0]
        assert "A1:B1" in s_b["merged_cells"], "2. MergeCells missing"
        r5 = [r for r in s_b["preview"] if r["row"] == 5][0]["cells"]
        assert len(r5) == 4 and r5[1] is None and r5[2] is None, f"3. Sparse jump D5 failed: {r5}"
        assert any("EMPTY_ROW_BREAK" in w for w in s_b["warnings"]), "4. Empty row break failed"
        r1 = [r for r in s_b["preview"] if r["row"] == 1][0]["cells"]
        assert r1[1] == "RichText", f"5. Rich text failed: {r1}"
        assert "extra" in str(r1[3]), f"6. Formula str failed: {r1}"

        # Profile check
        prof = run_probe(str(xlsx1), "--mode", "profile", "--header-row", "1", "--data-start-row", "2")
        cols = prof["sheets"][0]["columns"]
        assert prof["sheets"][0]["total_data_rows"] == 2, "4. Empty row break should stop before row 70"
        assert cols[1]["date_serial_samples"], "9. Date serial detection failed"
        assert not cols[2]["date_serial_samples"], "9. Custom 0.0\"m\" misclassified as date"
        assert cols[3]["formula_no_cache"] == 1, "7. FORMULA_NO_CACHE count failed"
        assert cols[3]["excel_errors"] == ["R2: #N/A"], f"8. EXCEL_ERROR failed: {cols[3]['excel_errors']}"

        # No sharedStrings inlineStr xlsx
        xlsx2 = tmp_dir / "inline.xlsx"
        build_fixture_no_sst_inlinestr(xlsx2)
        p2 = run_probe(str(xlsx2), "--mode", "profile", "--header-row", "1", "--data-start-row", "2")
        assert p2["sheets"][0]["columns"][0]["samples"] == ["hello_world"], "10. No-SST inlineStr failed"

        # GB18030 + UTF-8 BOM CSV with multiline + fullwidth comma
        csv_gbk = tmp_dir / "gbk.csv"
        csv_gbk.write_bytes('id,desc\r\n1,"line1\nline2，测试"\r\n'.encode("gb18030"))
        p_gbk = run_probe(str(csv_gbk), "--mode", "profile", "--header-row", "1", "--data-start-row", "2")
        assert p_gbk["encoding"] == "gb18030", f"11a. GB18030 detection failed: {p_gbk['encoding']}"
        assert p_gbk["columns"][1]["fullwidth_punct_hits"] == 1, "11b. Fullwidth punct hit failed"
        assert p_gbk["columns"][1]["newline_hits"] == 1, "11c. Multiline cell hit failed"

        csv_bom = tmp_dir / "bom.csv"
        csv_bom.write_bytes('\ufeffid,name\r\n1,ok\r\n'.encode("utf-8"))
        p_bom = run_probe(str(csv_bom), "--mode", "profile", "--header-row", "1", "--data-start-row", "2")
        assert p_bom["encoding"] == "utf-8-sig", f"11d. UTF-8 BOM failed: {p_bom['encoding']}"

    print("ALL_11_SMOKE_TESTS_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
