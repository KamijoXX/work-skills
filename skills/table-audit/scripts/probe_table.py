#!/usr/bin/env python3
"""
Zero-dependency, strictly read-only table probe for .xlsx, .xlsm, .csv, and .tsv.
Requires Python 3.8+.
"""

import argparse
import csv
import datetime
import json
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

LARGE_SHEET_XML_LIMIT = 20 * 1024 * 1024  # 20 MB
BUILTIN_DATE_FMT_IDS = {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}
FULLWIDTH_PUNCT = set("，。（）【】；：！？“”‘’")


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def attr_by_local(elem: ET.Element, name: str) -> Optional[str]:
    if name in elem.attrib:
        return elem.attrib[name]
    suffix = "}" + name
    for k, v in elem.attrib.items():
        if k.endswith(suffix):
            return v
    return None


def col_letters_to_idx(letters: str) -> int:
    idx = 0
    for ch in letters.upper():
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def idx_to_col_letters(idx: int) -> str:
    res = []
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res.append(chr(ord("A") + rem))
    return "".join(reversed(res))


def parse_cell_ref(ref: Optional[str], fallback_col: int) -> Tuple[int, Optional[int]]:
    if not ref:
        return fallback_col, None
    m = re.match(r"^([A-Za-z]+)(\d+)$", ref.strip())
    if not m:
        return fallback_col, None
    return col_letters_to_idx(m.group(1)), int(m.group(2))


def is_date_format_code(code: Optional[str]) -> bool:
    if not code:
        return False
    # Strip [...] tags (colors/locale), "..." literals, and \. escaped chars
    cleaned = re.sub(r"\[[^\]]*\]", "", code)
    cleaned = re.sub(r'"[^"]*"', "", cleaned)
    cleaned = re.sub(r"\\.", "", cleaned)
    return bool(re.search(r"[ymdhsYMDHS]", cleaned))


def excel_serial_to_iso(serial: float, date1904: bool) -> Optional[str]:
    try:
        if serial < 0 or serial > 2958465:
            return None
        base = datetime.datetime(1904, 1, 1) if date1904 else datetime.datetime(1899, 12, 30)
        dt = base + datetime.timedelta(days=serial)
        if abs(serial - round(serial)) < 1e-9:
            return dt.strftime("%Y-%m-%d")
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def normalize_zip_target(target: str) -> str:
    t = target.replace("\\", "/").lstrip("/")
    if not t.startswith("xl/"):
        t = posixpath.normpath(posixpath.join("xl", t))
    else:
        t = posixpath.normpath(t)
    return t


def parse_styles(zf: zipfile.ZipFile) -> Dict[int, bool]:
    """Return mapping of xf_index -> is_date_style."""
    if "xl/styles.xml" not in zf.namelist():
        return {}
    custom_num_fmts: Dict[int, str] = {}
    xf_is_date: Dict[int, bool] = {}
    in_cell_xfs = False
    xf_idx = 0
    with zf.open("xl/styles.xml", "r") as f:
        for event, elem in ET.iterparse(f, events=("start", "end")):
            tag = local_name(elem.tag)
            if event == "start":
                if tag == "cellXfs":
                    in_cell_xfs = True
            else:
                if tag == "numFmt":
                    fid = elem.attrib.get("numFmtId")
                    fcode = elem.attrib.get("formatCode", "")
                    if fid and fid.isdigit():
                        custom_num_fmts[int(fid)] = fcode
                elif tag == "xf" and in_cell_xfs:
                    fid_str = elem.attrib.get("numFmtId", "0")
                    fid = int(fid_str) if fid_str.isdigit() else 0
                    is_date = (fid in BUILTIN_DATE_FMT_IDS) or is_date_format_code(custom_num_fmts.get(fid))
                    xf_is_date[xf_idx] = is_date
                    xf_idx += 1
                elif tag == "cellXfs":
                    in_cell_xfs = False
                if tag in ("numFmt", "xf"):
                    elem.clear()
    return xf_is_date


def parse_shared_strings(zf: zipfile.ZipFile) -> List[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    strings: List[str] = []
    with zf.open("xl/sharedStrings.xml", "r") as f:
        for _, elem in ET.iterparse(f, events=("end",)):
            if local_name(elem.tag) == "si":
                parts = [
                    node.text or ""
                    for node in elem.iter()
                    if local_name(node.tag) == "t"
                ]
                strings.append("".join(parts))
                elem.clear()
    return strings


def parse_workbook_sheets(zf: zipfile.ZipFile) -> Tuple[bool, List[Tuple[str, str]]]:
    """Return (date1904, [(sheet_name, zip_entry_path), ...])."""
    names = set(zf.namelist())
    rels_map: Dict[str, str] = {}
    if "xl/_rels/workbook.xml.rels" in names:
        with zf.open("xl/_rels/workbook.xml.rels", "r") as f:
            tree = ET.parse(f)
            for elem in tree.getroot().iter():
                if local_name(elem.tag) == "Relationship":
                    rid = elem.attrib.get("Id")
                    target = elem.attrib.get("Target")
                    if rid and target:
                        rels_map[rid] = normalize_zip_target(target)

    date1904 = False
    sheets: List[Tuple[str, str]] = []
    with zf.open("xl/workbook.xml", "r") as f:
        tree = ET.parse(f)
        for elem in tree.getroot().iter():
            tag = local_name(elem.tag)
            if tag == "workbookPr":
                val = elem.attrib.get("date1904", "").lower()
                date1904 = val in ("1", "true")
            elif tag == "sheet":
                name = elem.attrib.get("name", "Sheet")
                rid = attr_by_local(elem, "id")
                target = rels_map.get(rid or "", "")
                if not target:
                    sid = elem.attrib.get("sheetId", "")
                    candidate = f"xl/worksheets/sheet{sid}.xml"
                    if candidate in names:
                        target = candidate
                if target in names:
                    sheets.append((name, target))
    return date1904, sheets


def extract_inline_or_rich_text(elem: ET.Element) -> str:
    return "".join(node.text or "" for node in elem.iter() if local_name(node.tag) == "t")


def infer_type(val: Any) -> str:
    if val is None or val == "":
        return "empty"
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, int):
        return "int"
    if isinstance(val, float):
        return "float"
    s = str(val).strip()
    if re.fullmatch(r"-?\d+", s):
        return "int_str"
    if re.fullmatch(r"-?\d+\.\d+", s):
        return "float_str"
    return "str"


def stream_xlsx_sheet(
    zf: zipfile.ZipFile,
    sheet_path: str,
    shared_strings: List[str],
    xf_is_date: Dict[int, bool],
    date1904: bool,
    mode: str,
    preview_rows: int,
    empty_row_limit: int,
    header_row: Optional[int],
    data_start_row: Optional[int],
    comment_prefix: str,
) -> Dict[str, Any]:
    info = zf.getinfo(sheet_path)
    xml_size = info.file_size
    warnings: List[str] = []
    merges: List[str] = []
    preview_data: List[Dict[str, Any]] = []

    col_stats: Dict[int, Dict[str, Any]] = {}
    last_nonempty_row = 0
    max_col_seen = 0
    total_data_rows = 0
    skipped_comment_rows = 0
    truncated_by_empty = False
    stop_row_reading = False
    prev_row_num = 0
    cur_row_cells: Dict[int, Any] = {}
    prev_col_idx = -1

    def ensure_col(cidx: int) -> Dict[str, Any]:
        if cidx not in col_stats:
            col_stats[cidx] = {
                "samples": [],
                "distinct": Counter(),
                "distinct_overflow": False,
                "types": Counter(),
                "null_count": 0,
                "fullwidth_punct_hits": 0,
                "newline_hits": 0,
                "formula_cells": 0,
                "formula_no_cache": 0,
                "excel_errors": [],
                "date_serial_samples": [],
            }
        return col_stats[cidx]

    header_names: Dict[int, str] = {}

    with zf.open(sheet_path, "r") as f:
        for _, elem in ET.iterparse(f, events=("end",)):
            tag = local_name(elem.tag)
            if tag == "c":
                if not stop_row_reading:
                    cidx, _ = parse_cell_ref(elem.attrib.get("r"), prev_col_idx + 1)
                    prev_col_idx = cidx
                    ctype = elem.attrib.get("t", "")
                    s_attr = elem.attrib.get("s")
                    style_idx = int(s_attr) if s_attr and s_attr.isdigit() else -1
                    is_date_style = xf_is_date.get(style_idx, False)

                    f_node = None
                    v_node = None
                    is_node = None
                    for child in elem:
                        ctag = local_name(child.tag)
                        if ctag == "f":
                            f_node = child
                        elif ctag == "v":
                            v_node = child
                        elif ctag == "is":
                            is_node = child

                    has_formula = f_node is not None
                    raw_v = v_node.text if v_node is not None else None
                    val: Any = None
                    cell_flags: List[str] = []

                    if ctype == "s":
                        if raw_v is not None and raw_v.isdigit():
                            sidx = int(raw_v)
                            val = shared_strings[sidx] if sidx < len(shared_strings) else f"[MISSING_SST:{sidx}]"
                    elif ctype == "inlineStr":
                        val = extract_inline_or_rich_text(is_node) if is_node is not None else ""
                    elif ctype == "str":
                        val = raw_v or ""
                    elif ctype == "b":
                        val = (raw_v == "1") if raw_v is not None else None
                    elif ctype == "e":
                        val = raw_v or "#ERR"
                        cell_flags.append("EXCEL_ERROR")
                    else:
                        if raw_v is not None:
                            try:
                                num = float(raw_v)
                                val = int(num) if num.is_integer() and "." not in raw_v else num
                                if is_date_style:
                                    iso = excel_serial_to_iso(num, date1904)
                                    cell_flags.append(f"DATE_SERIAL:{iso}" if iso else "DATE_SERIAL")
                            except ValueError:
                                val = raw_v

                    if has_formula:
                        cell_flags.append("FORMULA")
                        if raw_v is None and ctype != "inlineStr":
                            cell_flags.append("FORMULA_NO_CACHE")

                    if val is not None or cell_flags:
                        cur_row_cells[cidx] = (val, cell_flags)
                elem.clear()

            elif tag == "row":
                if not stop_row_reading:
                    r_attr = elem.attrib.get("r")
                    cur_row = int(r_attr) if r_attr and r_attr.isdigit() else (prev_row_num + 1)
                    prev_row_num = cur_row

                    row_nonempty = any(
                        (v is not None and str(v) != "") or bool(flags)
                        for v, flags in cur_row_cells.values()
                    )
                    if row_nonempty:
                        if last_nonempty_row > 0 and (cur_row - last_nonempty_row - 1) >= empty_row_limit:
                            truncated_by_empty = True
                            stop_row_reading = True
                        else:
                            last_nonempty_row = cur_row
                            if cur_row_cells:
                                max_col_seen = max(max_col_seen, max(cur_row_cells.keys()) + 1)

                            if mode == "preview" and cur_row <= preview_rows:
                                row_list = []
                                max_c = max(cur_row_cells.keys()) + 1 if cur_row_cells else 0
                                for i in range(max_c):
                                    if i in cur_row_cells:
                                        v, fl = cur_row_cells[i]
                                        if fl:
                                            tag_str = ",".join(fl)
                                            row_list.append(f"{v if v is not None else ''} [{tag_str}]".strip())
                                        else:
                                            row_list.append(v)
                                    else:
                                        row_list.append(None)
                                preview_data.append({"row": cur_row, "cells": row_list})
                            elif mode == "preview" and cur_row > preview_rows:
                                stop_row_reading = True

                            if mode == "profile":
                                if header_row and cur_row == header_row:
                                    for cidx, (v, _) in cur_row_cells.items():
                                        if v is not None and str(v).strip():
                                            header_names[cidx] = str(v).strip()
                                elif data_start_row and cur_row >= data_start_row:
                                    first_val = cur_row_cells.get(0, (None, []))[0]
                                    if comment_prefix and first_val is not None and str(first_val).lstrip().startswith(comment_prefix):
                                        skipped_comment_rows += 1
                                    else:
                                        total_data_rows += 1
                                        for cidx in range(max_col_seen):
                                            st = ensure_col(cidx)
                                            v, fl = cur_row_cells.get(cidx, (None, []))
                                            if "FORMULA" in fl:
                                                st["formula_cells"] += 1
                                            if "FORMULA_NO_CACHE" in fl:
                                                st["formula_no_cache"] += 1
                                            if "EXCEL_ERROR" in fl:
                                                if len(st["excel_errors"]) < 5:
                                                    st["excel_errors"].append(f"R{cur_row}: {v}")
                                            for flag in fl:
                                                if flag.startswith("DATE_SERIAL"):
                                                    if len(st["date_serial_samples"]) < 3:
                                                        st["date_serial_samples"].append(f"{v} ({flag})")
                                            if v is None or v == "":
                                                st["null_count"] += 1
                                                st["types"]["empty"] += 1
                                            else:
                                                sval = str(v)
                                                st["types"][infer_type(v)] += 1
                                                if len(st["samples"]) < 3 and sval not in st["samples"]:
                                                    st["samples"].append(sval[:80])
                                                if any(ch in FULLWIDTH_PUNCT for ch in sval):
                                                    st["fullwidth_punct_hits"] += 1
                                                if "\n" in sval or "\r" in sval:
                                                    st["newline_hits"] += 1
                                                if not st["distinct_overflow"]:
                                                    st["distinct"][sval] += 1
                                                    if len(st["distinct"]) > 10:
                                                        st["distinct_overflow"] = True
                                                        st["distinct"].clear()
                    else:
                        if last_nonempty_row > 0 and (cur_row - last_nonempty_row) >= empty_row_limit:
                            truncated_by_empty = True
                            stop_row_reading = True

                    cur_row_cells = {}
                    prev_col_idx = -1
                    if stop_row_reading and xml_size > LARGE_SHEET_XML_LIMIT:
                        warnings.append("[MERGE_CELLS_SKIPPED_LARGE_SHEET]")
                        elem.clear()
                        break
                elem.clear()

            elif tag == "mergeCell":
                ref = elem.attrib.get("ref")
                if ref:
                    merges.append(ref)
                elem.clear()

    if truncated_by_empty:
        warnings.append(f"[EMPTY_ROW_BREAK_AT_ROW>{last_nonempty_row}]")

    result: Dict[str, Any] = {
        "sheet_path": sheet_path,
        "xml_bytes": xml_size,
        "last_nonempty_row": last_nonempty_row,
        "max_col": max_col_seen,
        "merged_cells": merges,
        "warnings": warnings,
    }
    if mode == "preview":
        result["preview"] = preview_data
    else:
        columns_out = []
        for cidx in sorted(col_stats.keys()):
            st = col_stats[cidx]
            col_entry = {
                "col_index": cidx,
                "col_letter": idx_to_col_letters(cidx),
                "header": header_names.get(cidx, f"COL_{idx_to_col_letters(cidx)}"),
                "samples": st["samples"],
                "types": dict(st["types"]),
                "null_count": st["null_count"],
                "fullwidth_punct_hits": st["fullwidth_punct_hits"],
                "newline_hits": st["newline_hits"],
                "formula_cells": st["formula_cells"],
                "formula_no_cache": st["formula_no_cache"],
                "excel_errors": st["excel_errors"],
                "date_serial_samples": st["date_serial_samples"],
            }
            if not st["distinct_overflow"]:
                col_entry["distinct_values"] = dict(st["distinct"])
            else:
                col_entry["distinct_values"] = ">10_distinct"
            columns_out.append(col_entry)
        result["total_data_rows"] = total_data_rows
        result["skipped_comment_rows"] = skipped_comment_rows
        result["columns"] = columns_out
    return result


def probe_csv(
    path: Path,
    delimiter: str,
    mode: str,
    preview_rows: int,
    empty_row_limit: int,
    header_row: Optional[int],
    data_start_row: Optional[int],
    comment_prefix: str,
) -> Dict[str, Any]:
    detected_enc = None
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with path.open("r", encoding=enc, newline="") as f:
                for _ in range(200):
                    line = f.readline()
                    if not line:
                        break
            detected_enc = enc
            break
        except UnicodeDecodeError:
            continue
    if detected_enc is None:
        detected_enc = "gb18030"

    preview_data: List[Dict[str, Any]] = []
    col_stats: Dict[int, Dict[str, Any]] = {}
    header_names: Dict[int, str] = {}
    last_nonempty_row = 0
    max_col_seen = 0
    total_data_rows = 0
    skipped_comment_rows = 0
    consecutive_empty = 0
    warnings: List[str] = []

    def ensure_col(cidx: int) -> Dict[str, Any]:
        if cidx not in col_stats:
            col_stats[cidx] = {
                "samples": [],
                "distinct": Counter(),
                "distinct_overflow": False,
                "types": Counter(),
                "null_count": 0,
                "fullwidth_punct_hits": 0,
                "newline_hits": 0,
            }
        return col_stats[cidx]

    with path.open("r", encoding=detected_enc, errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        for cur_row, row in enumerate(reader, start=1):
            row_nonempty = any(cell != "" for cell in row)
            if not row_nonempty:
                consecutive_empty += 1
                if last_nonempty_row > 0 and consecutive_empty >= empty_row_limit:
                    warnings.append(f"[EMPTY_ROW_BREAK_AT_ROW>{last_nonempty_row}]")
                    break
                continue
            consecutive_empty = 0
            last_nonempty_row = cur_row
            max_col_seen = max(max_col_seen, len(row))

            if mode == "preview":
                if cur_row <= preview_rows:
                    preview_data.append({"row": cur_row, "cells": row})
                else:
                    break
            else:
                if header_row and cur_row == header_row:
                    for cidx, val in enumerate(row):
                        if val.strip():
                            header_names[cidx] = val.strip()
                elif data_start_row and cur_row >= data_start_row:
                    first_val = row[0] if row else ""
                    if comment_prefix and first_val.lstrip().startswith(comment_prefix):
                        skipped_comment_rows += 1
                        continue
                    total_data_rows += 1
                    for cidx in range(max_col_seen):
                        st = ensure_col(cidx)
                        val = row[cidx] if cidx < len(row) else ""
                        if val == "":
                            st["null_count"] += 1
                            st["types"]["empty"] += 1
                        else:
                            st["types"][infer_type(val)] += 1
                            if len(st["samples"]) < 3 and val not in st["samples"]:
                                st["samples"].append(val[:80])
                            if any(ch in FULLWIDTH_PUNCT for ch in val):
                                st["fullwidth_punct_hits"] += 1
                            if "\n" in val or "\r" in val:
                                st["newline_hits"] += 1
                            if not st["distinct_overflow"]:
                                st["distinct"][val] += 1
                                if len(st["distinct"]) > 10:
                                    st["distinct_overflow"] = True
                                    st["distinct"].clear()

    out: Dict[str, Any] = {
        "file": str(path),
        "format": path.suffix.lower().lstrip("."),
        "encoding": detected_enc,
        "last_nonempty_row": last_nonempty_row,
        "max_col": max_col_seen,
        "warnings": warnings,
    }
    if mode == "preview":
        out["preview"] = preview_data
    else:
        cols_out = []
        for cidx in sorted(col_stats.keys()):
            st = col_stats[cidx]
            entry = {
                "col_index": cidx,
                "col_letter": idx_to_col_letters(cidx),
                "header": header_names.get(cidx, f"COL_{idx_to_col_letters(cidx)}"),
                "samples": st["samples"],
                "types": dict(st["types"]),
                "null_count": st["null_count"],
                "fullwidth_punct_hits": st["fullwidth_punct_hits"],
                "newline_hits": st["newline_hits"],
            }
            entry["distinct_values"] = dict(st["distinct"]) if not st["distinct_overflow"] else ">10_distinct"
            cols_out.append(entry)
        out["total_data_rows"] = total_data_rows
        out["skipped_comment_rows"] = skipped_comment_rows
        out["columns"] = cols_out
    return out


def main() -> int:
    configure_stdio()
    parser = argparse.ArgumentParser(description="Read-only table probe for xlsx/xlsm/csv/tsv.")
    parser.add_argument("file", help="Path to table file")
    parser.add_argument("--mode", choices=["preview", "profile"], default="preview")
    parser.add_argument("--sheet", help="Specific sheet name to inspect")
    parser.add_argument("--preview-rows", type=int, default=10)
    parser.add_argument("--max-sheets-detail", type=int, default=20)
    parser.add_argument("--header-row", type=int, default=1)
    parser.add_argument("--data-start-row", type=int, default=2)
    parser.add_argument("--comment-prefix", default="")
    parser.add_argument("--empty-row-limit", type=int, default=50)
    args = parser.parse_args()

    path = Path(args.file)
    if not path.is_file():
        print(json.dumps({"error": f"File not found: {path}"}, ensure_ascii=False), file=sys.stderr)
        return 1

    ext = path.suffix.lower()
    if ext == ".xls":
        print(
            json.dumps(
                {
                    "error": "Legacy .xls binary format is not supported by zero-dependency probe. "
                    "Please save as .xlsx or .csv first (or use xlrd if installed)."
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2

    if ext in (".csv", ".tsv"):
        delim = "\t" if ext == ".tsv" else ","
        res = probe_csv(
            path=path,
            delimiter=delim,
            mode=args.mode,
            preview_rows=args.preview_rows,
            empty_row_limit=args.empty_row_limit,
            header_row=args.header_row,
            data_start_row=args.data_start_row,
            comment_prefix=args.comment_prefix,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if ext in (".xlsx", ".xlsm"):
        with zipfile.ZipFile(path, "r") as zf:
            date1904, sheets = parse_workbook_sheets(zf)
            if args.sheet:
                sheets = [(n, p) for n, p in sheets if n == args.sheet]
                if not sheets:
                    print(json.dumps({"error": f"Sheet not found: {args.sheet}"}, ensure_ascii=False), file=sys.stderr)
                    return 1
            shared_strings = parse_shared_strings(zf)
            xf_is_date = parse_styles(zf)

            many_sheets = len(sheets) > args.max_sheets_detail and not args.sheet
            effective_preview = 3 if many_sheets and args.mode == "preview" else args.preview_rows
            sheets_out: List[Dict[str, Any]] = []
            for sname, spath in sheets:
                sres = stream_xlsx_sheet(
                    zf=zf,
                    sheet_path=spath,
                    shared_strings=shared_strings,
                    xf_is_date=xf_is_date,
                    date1904=date1904,
                    mode=args.mode,
                    preview_rows=effective_preview,
                    empty_row_limit=args.empty_row_limit,
                    header_row=args.header_row,
                    data_start_row=args.data_start_row,
                    comment_prefix=args.comment_prefix,
                )
                sres["sheet_name"] = sname
                sheets_out.append(sres)

            out = {
                "file": str(path),
                "format": ext.lstrip("."),
                "date1904": date1904,
                "sheet_count": len(sheets_out),
                "summary_mode": many_sheets,
                "sheets": sheets_out,
            }
            print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0

    print(json.dumps({"error": f"Unsupported file extension: {ext}"}, ensure_ascii=False), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
