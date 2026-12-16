#!/usr/bin/env python3
"""Build the customer bi-weekly PPTX from the canonical JSON snapshot.

The source deck is a fixed 9-slide 16:9 template.  This builder keeps all
slides, shapes, tables, charts and chart formatting intact and only rewrites
the data-bearing XML:

* all 52 native charts keep their bar/line structure, series order and
  formatting; the visible series caches/formulas are updated from ``series``;
* each chart gets a standalone ``ppt/embeddings/chartN.xlsx`` workbook and the
  template's broken external workbook links are removed;
* slide 1's three summary tables and the nine conclusion placeholders are
  refreshed;
* target series labels such as the stale ``Y25 target`` are normalised to the
  current target year (``Y26 target`` for the 202611 report).

For the six-grid slides (2-7), any BU x region cell that is over target or has
a worsening YTY now also receives its top impact model and that model's DPPM
contribution.  The contribution uses the fixed-month reporting slice used by
``top_offenders``: model claims / the same slice's fixed-month denominator
times 1,000,000.

The embedded workbook layout follows the native-chart convention of the
reference project in ``github-src/ppt-master``: sheet ``Sheet1`` with months in
column A and one series per column B.. (see
``skills/ppt-master/scripts/svg_to_pptx/native_objects/workbook.py``).

No python-pptx or lxml dependency is required.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import io
import json
import math
import os
import posixpath
import re
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.etree import ElementTree as ET

import openpyxl
import yaml


C_NS = "http://schemas.openxmlformats.org/drawingml/2006/chart"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
XML_NS = "http://www.w3.org/XML/1998/namespace"

C = f"{{{C_NS}}}"
A = f"{{{A_NS}}}"
P = f"{{{P_NS}}}"
R = f"{{{R_NS}}}"
REL = f"{{{REL_NS}}}"
CT = f"{{{CT_NS}}}"
XML_SPACE = f"{{{XML_NS}}}space"

PACKAGE_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/package"
XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

FILL_GREEN = "00B050"
FILL_YELLOW = "FFFF00"
FILL_RED = "FF0000"
FILL_BLUE = "0000FF"

IFIR_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEGMENTS: List[Tuple[str, str]] = [
    ("CONSUMER", "Consumer"),
    ("COMMERCIAL", "Commercial"),
    ("SMB", "SMB"),
]
GEOS = ["PRC", "ROW"]

SLIDE_SPECS: List[Dict[str, Any]] = [
    {"title": "IFIR & RA Data Analysis", "kind": "mix"},
    {"title": "IFIR & RA Data Analysis-IFIR", "kind": "tech", "tech": "LCD", "metric": "IFIR"},
    {"title": "IFIR & RA Data Analysis-RA", "kind": "tech", "tech": "LCD", "metric": "RA"},
    {"title": "IFIR & RA Data Analysis-LTPS IFIR", "kind": "tech", "tech": "LTPS", "metric": "IFIR"},
    {"title": "IFIR & RA Data Analysis-LTPS RA", "kind": "tech", "tech": "LTPS", "metric": "RA"},
    {"title": "IFIR & RA Data Analysis-a-Si IFIR", "kind": "tech", "tech": "a-Si", "metric": "IFIR"},
    {"title": "IFIR & RA Data Analysis-a-Si RA", "kind": "tech", "tech": "a-Si", "metric": "RA"},
    {"title": "IFIR & RA Data Analysis-Oxide IFIR", "kind": "oxide", "tech": "Oxide", "metric": "IFIR"},
    {"title": "IFIR & RA Data Analysis-Oxide RA", "kind": "oxide", "tech": "Oxide", "metric": "RA"},
]

ACTUAL_SERIES_FIELDS: Dict[str, Tuple[str, str]] = {
    "Y25 Volume": ("y25", "vol"),
    "Y26 Volume": ("y26", "vol"),
    "Y25 failed Qty": ("y25", "claim"),
    "Y26 failed Qty": ("y26", "claim"),
    "Y25 DPPM": ("y25", "dppm"),
    "Y26 DPPM": ("y26", "dppm"),
}
TARGET_YEAR_RE = re.compile(r"^Y\d{2} target$")
CJK_RE = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]")
XMLNS_PREFIX_RE = re.compile(r'xmlns:([A-Za-z0-9_.-]+)="([^"]*)"')
XMLNS_DEFAULT_RE = re.compile(r'(?<!:)\bxmlns="([^"]*)"')

CHART_TITLE_RE_TECH_SEG = re.compile(
    r"(LTPS|a-Si|Oxide) (Consumer|Commercial|SMB) (PRC|ROW) (IFIR|RA)"
)
CHART_TITLE_RE_SEG = re.compile(r"(Consumer|Commercial|SMB) (PRC|ROW) (IFIR|RA)")
CHART_TITLE_RE_TECH_MIX = re.compile(r"(LTPS|a-Si|Oxide) MIX (IFIR|RA)")
CHART_TITLE_RE_MIX = re.compile(r"MIX (IFIR|RA)")


# ---------------------------------------------------------------------------
# small XML / formatting helpers
# ---------------------------------------------------------------------------


def _register_namespaces(text: str) -> None:
    """Register the prefixes used in one part before re-serialising it."""
    for prefix, uri in XMLNS_PREFIX_RE.findall(text):
        if prefix == "xml":
            continue
        try:
            ET.register_namespace(prefix, uri)
        except ValueError:
            pass
    m = XMLNS_DEFAULT_RE.search(text)
    if m:
        try:
            ET.register_namespace("", m.group(1))
        except ValueError:
            pass


def _parse_raw(raw: bytes) -> ET.Element:
    return ET.fromstring(raw)


def _parse_for_edit(raw: bytes) -> ET.Element:
    _register_namespaces(raw.decode("utf-8"))
    return ET.fromstring(raw)


def _xml_declaration(raw: bytes) -> str:
    text = raw.decode("utf-8")
    m = re.match(r"\s*(<\?xml[^?]*\?>)", text)
    return m.group(1) if m else XML_DECL


def _serialize_xml(root: ET.Element, declaration: str) -> bytes:
    body = ET.tostring(root, encoding="unicode")
    return (declaration + "\n" + body).encode("utf-8")


def _rels_part_for(part: str) -> str:
    directory, filename = posixpath.split(part)
    return posixpath.join(directory, "_rels", filename + ".rels")


def _resolve_target(source_part: str, target: str) -> str:
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def _relationship_map(rels_root: ET.Element) -> Dict[str, ET.Element]:
    return {rel.get("Id", ""): rel for rel in rels_root.findall(REL + "Relationship")}


def _normalise_text(text: str) -> str:
    return " ".join(str(text).split())


def _element_text(element: Optional[ET.Element]) -> str:
    if element is None:
        return ""
    return "".join(t.text or "" for t in element.iter(A + "t"))


def _has_cjk(text: str) -> bool:
    return bool(CJK_RE.search(text or ""))


def _finite_number(value: Any, context: str) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Non-numeric value in {context}: {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Non-finite value in {context}: {value!r}")
    return number


def _fmt_count(value: Any) -> str:
    number = _finite_number(value, "count")
    return "—" if number is None else str(int(round(number)))


def _fmt_dppm(value: Any) -> str:
    number = _finite_number(value, "DPPM")
    return "—" if number is None else str(int(round(number)))


def _fmt_pct(value: Any) -> str:
    number = _finite_number(value, "percent")
    return "—" if number is None else f"{int(round(number * 100))}%"


def _fmt_cache(value: Any, kind: str) -> Optional[str]:
    number = _finite_number(value, f"chart {kind}")
    if number is None:
        return None
    if kind in ("count", "target"):
        return str(int(round(number)))
    if abs(number) < 0.005:
        number = 0.0
    return f"{number:.2f}"


def _numeric_cell_value(value: Any, kind: str) -> Optional[float | int]:
    number = _finite_number(value, f"workbook {kind}")
    if number is None:
        return None
    if kind in ("count", "target"):
        return int(round(number))
    return round(number, 2)


def _month_label_from_iso(month_str: str) -> str:
    year, month = [int(x) for x in str(month_str).split("-")]
    return f"{IFIR_MONTHS[month - 1]} {year}"


def _target_year_label(report_month: str, metric: str) -> str:
    year = int(report_month[:4])
    month = int(report_month[4:6])
    if metric == "IFIR":
        target_year = year
    else:
        target_year = year if month >= 4 else year - 1
    return f"Y{target_year % 100:02d} target"


def _column_letter(column_index: int) -> str:
    letters = ""
    while column_index:
        column_index, remainder = divmod(column_index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _chart_number(chart_part: str) -> int:
    match = re.search(r"chart(\d+)\.xml$", chart_part)
    if not match:
        raise ValueError(f"Unexpected chart part name: {chart_part}")
    return int(match.group(1))


def _is_target_series_name(name: str) -> bool:
    return name in ("Lenovo Target", "CSOT Target") or bool(TARGET_YEAR_RE.fullmatch(name))


def _is_known_series_name(name: str) -> bool:
    return name in ACTUAL_SERIES_FIELDS or _is_target_series_name(name)


# ---------------------------------------------------------------------------
# chart helpers
# ---------------------------------------------------------------------------


def chart_title_to_key(title: str) -> Optional[str]:
    """Map a chart title from the template to its JSON ``series`` key."""
    title = _normalise_text(title)
    if title == "MIX IFIR":
        return "MIX|IFIR"
    if title == "MIX RA":
        return "MIX|RA"
    match = CHART_TITLE_RE_TECH_MIX.fullmatch(title)
    if match:
        return f"{match.group(1)}_MIX|{match.group(2)}"
    match = CHART_TITLE_RE_TECH_SEG.fullmatch(title)
    if match:
        tech, seg_label, geo, metric = match.groups()
        seg = {"Consumer": "CONSUMER", "Commercial": "COMMERCIAL", "SMB": "SMB"}[seg_label]
        return f"{tech}|{metric}|{seg}|{geo}"
    match = CHART_TITLE_RE_SEG.fullmatch(title)
    if match:
        seg_label, geo, metric = match.groups()
        seg = {"Consumer": "CONSUMER", "Commercial": "COMMERCIAL", "SMB": "SMB"}[seg_label]
        return f"LCD|{metric}|{seg}|{geo}"
    return None


def _chart_title(root: ET.Element) -> str:
    title = root.find(C + "chart/" + C + "title")
    if title is None:
        return ""
    text = _normalise_text("".join(t.text or "" for t in title.iter(A + "t")))
    if text:
        return text
    for ref_name in ("strRef", "strLit"):
        value = title.find(
            f"{C}tx/{C}{ref_name}/{C}strCache/{C}pt/{C}v"
        )
        if value is None:
            value = title.find(f"{C}tx/{C}{ref_name}/{C}pt/{C}v")
        if value is not None and value.text:
            return _normalise_text(value.text)
    return ""


def _series_name(series: ET.Element) -> str:
    tx = series.find(C + "tx")
    if tx is None:
        return ""
    value = tx.find(f"{C}strRef/{C}strCache/{C}pt/{C}v")
    if value is None:
        value = tx.find(f"{C}strLit/{C}pt/{C}v")
    if value is None:
        value = tx.find(f"{C}v")
    return _normalise_text(value.text) if value is not None and value.text else ""


def _visible_series(root: ET.Element) -> List[ET.Element]:
    plot_area = root.find(C + "chart/" + C + "plotArea")
    if plot_area is None:
        raise ValueError("Chart has no plotArea")
    series: List[ET.Element] = []
    for child in list(plot_area):
        local = child.tag.rsplit("}", 1)[-1]
        if local.endswith("Chart") and local not in ("chartSpace",):
            series.extend(child.findall(C + "ser"))
    return series


def _slide_parts(parts: Dict[str, bytes]) -> List[str]:
    presentation_part = "ppt/presentation.xml"
    presentation = _parse_raw(parts[presentation_part])
    rels_part = _rels_part_for(presentation_part)
    rels = _relationship_map(_parse_raw(parts[rels_part]))
    slide_list = presentation.find(P + "sldIdLst")
    if slide_list is None:
        raise ValueError("Presentation has no slide list")
    result: List[str] = []
    for slide_id in slide_list.findall(P + "sldId"):
        rel_id = slide_id.get(R + "id")
        if not rel_id or rel_id not in rels:
            raise ValueError("Slide relationship is missing from presentation.xml")
        result.append(_resolve_target(presentation_part, rels[rel_id].get("Target", "")))
    return result


def _slide_chart_parts(parts: Dict[str, bytes], slide_part: str) -> List[str]:
    rels = _relationship_map(_parse_raw(parts[_rels_part_for(slide_part)]))
    result: List[str] = []
    for rel in rels.values():
        rel_type = rel.get("Type", "")
        if rel_type.endswith("/chart"):
            result.append(_resolve_target(slide_part, rel.get("Target", "")))
    return result


def _slide_title(slide_root: ET.Element) -> str:
    for shape in slide_root.findall(".//" + P + "sp"):
        ph = shape.find(P + "nvSpPr/" + P + "nvPr/" + P + "ph")
        if ph is not None and ph.get("type") == "title":
            return _normalise_text(_element_text(shape.find(P + "txBody")))
    return ""


def _body_placeholder(slide_root: ET.Element) -> Tuple[ET.Element, ET.Element]:
    for shape in slide_root.findall(".//" + P + "sp"):
        ph = shape.find(P + "nvSpPr/" + P + "nvPr/" + P + "ph")
        if ph is None or ph.get("type") == "title":
            continue
        tx_body = shape.find(P + "txBody")
        if tx_body is not None:
            return shape, tx_body
    raise ValueError("Slide body placeholder was not found")


def _expected_chart_keys(spec: Dict[str, Any]) -> set[str]:
    if spec["kind"] == "mix":
        return {"MIX|IFIR", "MIX|RA"}
    metric = spec["metric"]
    if spec["kind"] == "oxide":
        keys = {
            f"Oxide|{metric}|{seg}|{geo}"
            for seg, _ in SEGMENTS
            for geo in GEOS
        }
        keys.add(f"Oxide_MIX|{metric}")
        return keys
    tech = spec["tech"]
    return {
        f"{tech}|{metric}|{seg}|{geo}"
        for seg, _ in SEGMENTS
        for geo in GEOS
    }


def _validate_slide_structure(
    slide_parts: List[str],
    parts: Dict[str, bytes],
) -> Dict[str, List[str]]:
    if len(slide_parts) != len(SLIDE_SPECS):
        raise ValueError(
            f"Template must have {len(SLIDE_SPECS)} slides, found {len(slide_parts)}"
        )
    per_slide: Dict[str, List[str]] = {}
    for index, (spec, slide_part) in enumerate(zip(SLIDE_SPECS, slide_parts), 1):
        slide_root = _parse_raw(parts[slide_part])
        title = _slide_title(slide_root)
        if title != spec["title"]:
            raise ValueError(
                f"Slide {index} title changed: expected {spec['title']!r}, found {title!r}"
            )
        chart_parts = _slide_chart_parts(parts, slide_part)
        per_slide[slide_part] = chart_parts
        if len(chart_parts) != len(_expected_chart_keys(spec)):
            raise ValueError(
                f"Slide {index} expected {len(_expected_chart_keys(spec))} charts, "
                f"found {len(chart_parts)}"
            )
    return per_slide


def _validate_chart_topology(
    slide_parts: List[str],
    slide_charts: Dict[str, List[str]],
    parts: Dict[str, bytes],
    data: Dict[str, Any],
) -> Dict[str, str]:
    chart_parts = sorted(
        (name for name in parts if re.fullmatch(r"ppt/charts/chart\d+\.xml", name)),
        key=_chart_number,
    )
    referenced = sorted(
        {name for names in slide_charts.values() for name in names},
        key=_chart_number,
    )
    if len(chart_parts) != 52:
        raise ValueError(f"Template must have 52 chart parts, found {len(chart_parts)}")
    if chart_parts != referenced:
        raise ValueError("Chart parts and slide chart references do not match")

    chart_keys: Dict[str, str] = {}
    seen_keys: set[str] = set()
    for index, (spec, slide_part) in enumerate(zip(SLIDE_SPECS, slide_parts), 1):
        actual_keys = set()
        for chart_part in slide_charts[slide_part]:
            chart_root = _parse_raw(parts[chart_part])
            title = _chart_title(chart_root)
            key = chart_title_to_key(title)
            if key is None:
                raise ValueError(
                    f"Cannot map chart {chart_part} title {title!r} to a JSON series key"
                )
            if key not in data["series"]:
                raise ValueError(f"JSON series missing for chart {chart_part}: {key}")
            seen = _visible_series(chart_root)
            if not seen:
                raise ValueError(f"Chart {chart_part} has no visible series")
            for series in seen:
                name = _series_name(series)
                if not _is_known_series_name(name):
                    raise ValueError(
                        f"Unsupported series name {name!r} in chart {chart_part}"
                    )
            actual_keys.add(key)
            chart_keys[chart_part] = key
        expected = _expected_chart_keys(spec)
        if actual_keys != expected:
            raise ValueError(
                f"Slide {index} chart keys mismatch: missing={sorted(expected - actual_keys)}, "
                f"unexpected={sorted(actual_keys - expected)}"
            )
        seen_keys.update(actual_keys)
    if len(seen_keys) != 52:
        raise ValueError(f"Expected 52 unique chart series keys, found {len(seen_keys)}")
    return chart_keys


@dataclass
class SeriesUpdate:
    name: str
    values: List[Optional[float]]
    kind: str


def _series_updates_for_chart(
    root: ET.Element,
    key: str,
    series_data: Dict[str, Any],
    target_label: str,
) -> Tuple[List[SeriesUpdate], List[str], int]:
    series = _visible_series(root)
    names = [_series_name(item) for item in series]
    if any(not name for name in names):
        raise ValueError(f"Chart for {key} has an unnamed series")
    if any(not _is_known_series_name(name) for name in names):
        raise ValueError(f"Chart for {key} has unsupported series names: {names}")

    months = [str(month) for month in series_data.get("months", [])]
    if len(months) != 12:
        raise ValueError(f"Series {key} must have 12 months, found {len(months)}")

    has_data = False
    for name in names:
        if name not in ACTUAL_SERIES_FIELDS:
            continue
        year, field = ACTUAL_SERIES_FIELDS[name]
        values = series_data.get(year, {}).get(field)
        if values is None or len(values) != len(months):
            raise ValueError(f"Series {key} has an invalid {name} data array")
        if any(_finite_number(value, f"{key} {name}") is not None for value in values):
            has_data = True

    target = _finite_number(series_data.get("target"), f"{key} target")
    csot_target = series_data.get("csot_target")
    updates: List[SeriesUpdate] = []
    renamed_targets = 0

    for name in names:
        if name in ACTUAL_SERIES_FIELDS:
            year, field = ACTUAL_SERIES_FIELDS[name]
            values = [
                _finite_number(value, f"{key} {name} {idx}")
                for idx, value in enumerate(series_data[year][field])
            ]
            kind = "dppm" if field == "dppm" else "count"
            updates.append(SeriesUpdate(name=name, values=values, kind=kind))
            continue

        if name == "CSOT Target":
            values: List[Optional[float]] = []
            if has_data and csot_target is not None:
                if isinstance(csot_target, list):
                    if len(csot_target) != len(months):
                        raise ValueError(f"Series {key} has an invalid csot_target array")
                    values = [_finite_number(value, f"{key} csot_target") for value in csot_target]
                else:
                    values = [None] * len(months)
            else:
                values = [None] * len(months)
            updates.append(SeriesUpdate(name=name, values=values, kind="target"))
            continue

        if _is_target_series_name(name):
            new_name = target_label if TARGET_YEAR_RE.fullmatch(name) else name
            if new_name != name:
                renamed_targets += 1
            values = (
                [target] * len(months)
                if has_data and target is not None
                else [None] * len(months)
            )
            updates.append(SeriesUpdate(name=new_name, values=values, kind="target"))
            continue

        raise ValueError(f"Unsupported series name {name!r} in chart for {key}")

    return updates, months, renamed_targets


def _replace_cache(
    ref: ET.Element,
    values: Sequence[Optional[str]],
    numeric: bool,
) -> None:
    """Replace a ``strCache`` / ``numCache`` while preserving point formats."""
    cache_tag = C + ("numCache" if numeric else "strCache")
    cache = ref.find(cache_tag)
    if cache is None:
        cache = ET.SubElement(ref, cache_tag)

    old_points = {
        int(point.get("idx", "-1")): point
        for point in cache.findall(C + "pt")
        if point.get("idx") is not None
    }
    format_code = cache.find(C + "formatCode") if numeric else None
    ext_list = cache.find(C + "extLst")

    for child in list(cache):
        cache.remove(child)

    if numeric:
        if format_code is None:
            format_code = ET.Element(C + "formatCode")
            format_code.text = "General"
        cache.append(format_code)

    point_count = ET.SubElement(cache, C + "ptCount")
    point_count.set("val", str(len(values)))
    for idx, value in enumerate(values):
        if value is None:
            continue
        attributes = dict(old_points[idx].attrib) if idx in old_points else {}
        attributes["idx"] = str(idx)
        point = ET.SubElement(cache, C + "pt", attributes)
        ET.SubElement(point, C + "v").text = value

    if ext_list is not None:
        cache.append(ext_list)


def _set_formula(ref: ET.Element, formula: str) -> None:
    node = ref.find(C + "f")
    if node is None:
        node = ET.Element(C + "f")
        ref.insert(0, node)
    node.text = formula


def _set_series_name_in_cache(series: ET.Element, name: str) -> None:
    tx = series.find(C + "tx")
    if tx is None:
        raise ValueError("Chart series is missing c:tx")
    value = tx.find(f"{C}strRef/{C}strCache/{C}pt/{C}v")
    if value is None:
        value = tx.find(f"{C}strLit/{C}pt/{C}v")
    if value is None:
        value = tx.find(C + "v")
    if value is None:
        raise ValueError("Chart series has no name cache")
    value.text = name


def _update_category_ref(
    series: ET.Element,
    formula: str,
    months: Sequence[str],
) -> None:
    """Update the category reference, creating one for the a-Si Commercial chart.

    One template chart (``a-Si Commercial PRC IFIR``) was saved without any
    ``c:cat`` nodes and PowerPoint therefore displays 1..12 on the category
    axis.  Add a normal string reference in that case.
    """
    cat = series.find(C + "cat")
    if cat is None:
        cat = ET.Element(C + "cat")
        ref = ET.SubElement(cat, C + "strRef")
        _set_formula(ref, formula)
        _replace_cache(ref, months, numeric=False)
        value = series.find(C + "val")
        insert_at = list(series).index(value) if value is not None else len(series)
        series.insert(insert_at, cat)
        return

    str_ref = cat.find(C + "strRef")
    if str_ref is None:
        raise ValueError("Chart series categories are not a strRef")
    _set_formula(str_ref, formula)
    _replace_cache(str_ref, months, numeric=False)


def _update_chart_xml(
    root: ET.Element,
    updates: Sequence[SeriesUpdate],
    months: Sequence[str],
) -> None:
    series = _visible_series(root)
    if len(series) != len(updates):
        raise ValueError("Visible chart series changed while updating")
    last_row = len(months) + 1
    category_formula = f"Sheet1!$A$2:$A${last_row}"

    for index, (series_el, update) in enumerate(zip(series, updates)):
        column = _column_letter(index + 2)
        expected = len(months)
        if len(update.values) != expected:
            raise ValueError(
                f"Series {update.name!r} has {len(update.values)} values, expected {expected}"
            )

        tx = series_el.find(C + "tx")
        if tx is None:
            raise ValueError("Chart series is missing c:tx")
        name_ref = tx.find(C + "strRef")
        if name_ref is None:
            raise ValueError("Chart series name is not a strRef")
        _set_formula(name_ref, f"Sheet1!${column}$1")
        _set_series_name_in_cache(series_el, update.name)

        _update_category_ref(series_el, category_formula, months)

        val = series_el.find(C + "val")
        if val is None:
            raise ValueError("Chart series is missing c:val")
        val_ref = val.find(C + "numRef")
        if val_ref is None:
            raise ValueError("Chart series values are not a numRef")
        _set_formula(val_ref, f"Sheet1!${column}$2:${column}${last_row}")
        value_texts = [_fmt_cache(value, update.kind) for value in update.values]
        _replace_cache(val_ref, value_texts, numeric=True)


def _update_chart_relationship(
    rels_raw: bytes,
    chart_part: str,
    chart_number: int,
    chart_root: ET.Element,
) -> bytes:
    rels_root = _parse_for_edit(rels_raw)
    external_data = chart_root.find(C + "externalData")
    if external_data is None:
        raise ValueError(f"Chart {chart_part} is missing c:externalData")
    rel_id = external_data.get(R + "id")
    if not rel_id:
        raise ValueError(f"Chart {chart_part} c:externalData has no relationship id")

    rel_map = _relationship_map(rels_root)
    rel = rel_map.get(rel_id)
    if rel is None:
        raise ValueError(f"Chart {chart_part} relationship {rel_id} is missing")
    rel.set("Type", PACKAGE_REL_TYPE)
    rel.set("Target", f"../embeddings/chart{chart_number}.xlsx")
    rel.attrib.pop("TargetMode", None)
    return _serialize_xml(rels_root, _xml_declaration(rels_raw))


# ---------------------------------------------------------------------------
# embedded workbook helpers
# ---------------------------------------------------------------------------


def _stabilise_xlsx(raw: bytes, stamp: dt.datetime) -> bytes:
    """Normalise openpyxl's save-time modified timestamp and zip metadata."""
    source = io.BytesIO(raw)
    target = io.BytesIO()
    stamp_text = stamp.strftime("%Y-%m-%dT%H:%M:%SZ")
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(
        target, "w", compression=zipfile.ZIP_DEFLATED
    ) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "docProps/core.xml":
                text = data.decode("utf-8")
                text = re.sub(
                    r"(<dcterms:modified\b[^>]*>)[^<]*(</dcterms:modified>)",
                    rf"\g<1>{stamp_text}\g<2>",
                    text,
                    count=1,
                )
                data = text.encode("utf-8")
            fixed = zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0))
            fixed.compress_type = zipfile.ZIP_DEFLATED
            fixed.external_attr = info.external_attr
            fixed.create_system = info.create_system
            zout.writestr(fixed, data)
    return target.getvalue()


def _chart_workbook_bytes(
    updates: Sequence[SeriesUpdate],
    months: Sequence[str],
    report_month: str,
) -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"

    for column, update in enumerate(updates, start=2):
        sheet.cell(row=1, column=column, value=update.name)
        for row, value in enumerate(update.values, start=2):
            numeric = _numeric_cell_value(value, update.kind)
            if numeric is not None:
                sheet.cell(row=row, column=column, value=numeric)

    for row, month in enumerate(months, start=2):
        sheet.cell(row=row, column=1, value=month)

    year = int(report_month[:4])
    month = int(report_month[4:6])
    stamp = dt.datetime(year, month, 1, 0, 0, 0)
    workbook.properties.creator = "LCB-NB-field-data"
    workbook.properties.lastModifiedBy = "LCB-NB-field-data"
    workbook.properties.created = stamp
    workbook.properties.modified = stamp

    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return _stabilise_xlsx(buffer.getvalue(), stamp)


# ---------------------------------------------------------------------------
# slide text helpers
# ---------------------------------------------------------------------------


@dataclass
class TextStyles:
    latin: ET.Element
    cjk: ET.Element


def _direct_fill(r_pr: ET.Element) -> bool:
    for tag in ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill"):
        if r_pr.find(A + tag) is not None:
            return True
    return False


def _extract_styles(
    paragraphs: Sequence[ET.Element],
    *,
    allow_colored: bool = False,
) -> TextStyles:
    latin: Optional[ET.Element] = None
    cjk: Optional[ET.Element] = None
    fallback: Optional[ET.Element] = None

    for paragraph in paragraphs:
        for run in paragraph.findall(A + "r"):
            r_pr = run.find(A + "rPr")
            if r_pr is None:
                continue
            if fallback is None:
                fallback = copy.deepcopy(r_pr)
            if not allow_colored and _direct_fill(r_pr):
                continue
            text = _element_text(run)
            if not text.strip():
                continue
            if _has_cjk(text):
                if cjk is None:
                    cjk = copy.deepcopy(r_pr)
            elif latin is None:
                latin = copy.deepcopy(r_pr)
        if latin is not None and cjk is not None:
            break

    if fallback is None:
        raise ValueError("Text placeholder has no run properties to reuse")
    if allow_colored:
        latin = copy.deepcopy(fallback) if latin is None else latin
        cjk = copy.deepcopy(latin) if cjk is None else cjk
    else:
        latin = copy.deepcopy(latin if latin is not None else fallback)
        cjk = copy.deepcopy(cjk if cjk is not None else latin)
    return TextStyles(latin=latin, cjk=cjk)


def _text_fill_insert_index(r_pr: ET.Element) -> int:
    before_fill = {"ln"}
    after_fill = {
        "effectLst", "effectDag", "highlight", "uLnTx", "uLn", "uFillTx",
        "uFill", "latin", "ea", "cs", "sym", "hlinkClick", "hlinkMouseOver",
        "rtl", "extLst",
    }
    index = 0
    for position, child in enumerate(list(r_pr)):
        local = child.tag.rsplit("}", 1)[-1]
        if local in before_fill:
            index = position + 1
        elif local in after_fill:
            break
    return index


def _set_text_fill(r_pr: ET.Element, color: Optional[str]) -> None:
    for tag in ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill"):
        for child in list(r_pr.findall(A + tag)):
            r_pr.remove(child)
    if color is None:
        return
    fill = ET.Element(A + "solidFill")
    ET.SubElement(fill, A + "srgbClr").set("val", color)
    r_pr.insert(_text_fill_insert_index(r_pr), fill)


def _clear_paragraph(paragraph: ET.Element) -> None:
    for child in list(paragraph):
        local = child.tag.rsplit("}", 1)[-1]
        if local in ("pPr", "endParaRPr"):
            continue
        paragraph.remove(child)


def _set_paragraph_runs(
    paragraph: ET.Element,
    tokens: Sequence[Tuple[str, Optional[str]]],
    styles: TextStyles,
) -> None:
    _clear_paragraph(paragraph)
    end = paragraph.find(A + "endParaRPr")
    insert_at = list(paragraph).index(end) if end is not None else len(paragraph)
    for text, color in tokens:
        if not text:
            continue
        base = styles.cjk if _has_cjk(text) else styles.latin
        r_pr = copy.deepcopy(base)
        if color is not None:
            _set_text_fill(r_pr, color)
        run = ET.Element(A + "r")
        run.append(r_pr)
        text_node = ET.SubElement(run, A + "t")
        if text[:1].isspace() or text[-1:].isspace():
            text_node.set(XML_SPACE, "preserve")
        text_node.text = text
        paragraph.insert(insert_at, run)
        insert_at += 1


def _replace_paragraphs(
    tx_body: ET.Element,
    lines: Sequence[Sequence[Tuple[str, Optional[str]]]],
    styles: TextStyles,
) -> None:
    old_paragraphs = tx_body.findall(A + "p")
    if not old_paragraphs:
        raise ValueError("Text body has no paragraphs")

    for index, tokens in enumerate(lines):
        if index < len(old_paragraphs):
            paragraph = old_paragraphs[index]
        else:
            source = old_paragraphs[-1]
            paragraph = ET.Element(A + "p")
            source_ppr = source.find(A + "pPr")
            if source_ppr is not None:
                paragraph.append(copy.deepcopy(source_ppr))
            source_end = source.find(A + "endParaRPr")
            if source_end is not None:
                paragraph.append(copy.deepcopy(source_end))
            tx_body.append(paragraph)
        _set_paragraph_runs(paragraph, tokens, styles)

    for paragraph in old_paragraphs[len(lines):]:
        _set_paragraph_runs(paragraph, [], styles)


def _status_text(status: str) -> str:
    return {
        "PASS": "达标",
        "FAIL": "超标",
        "NO_DATA": "暂无数据",
        "NO_TARGET": "无目标",
    }.get(status, "暂无数据")


def _status_token(status: str) -> Tuple[str, Optional[str]]:
    return _status_text(status), (FILL_RED if status == "FAIL" else None)


def _impact_model(data: Dict[str, Any], key: str) -> Optional[str]:
    rows = data.get("drilldown", {}).get("top_offenders", {}).get(key)
    if not rows:
        return None
    row = rows[0]
    pn = str(row.get("pn") or "").strip()
    model = str(row.get("model") or "").strip()
    if pn and model:
        return f"{pn}/{model}"
    return pn or model or None


def _impact_contribution(data: Dict[str, Any], key: str) -> Optional[float]:
    """Top-offender claims divided by the fixed-month BU total, in DPPM."""
    rows = data.get("drilldown", {}).get("top_offenders", {}).get(key)
    if not rows:
        return None
    claim = _finite_number(rows[0].get("claim"), f"{key} top offender claim")
    kpi = _series_for(data, key).get("kpi", {})
    fixed_vol = _finite_number(kpi.get("fixed_vol"), f"{key} fixed_vol")
    if claim is None or fixed_vol is None or fixed_vol <= 0:
        return None
    return claim / fixed_vol * 1_000_000.0


def _append_impact_annotation(
    tokens: List[Tuple[str, Optional[str]]],
    data: Dict[str, Any],
    key: str,
    *,
    include_contribution: bool,
) -> None:
    model = _impact_model(data, key)
    if not model:
        return
    tokens.append(("（影响机种：", FILL_RED))
    tokens.append((model, FILL_RED))
    if include_contribution:
        contribution = _impact_contribution(data, key)
        if contribution is not None:
            tokens.append((f"，贡献 {contribution:.1f} DPPM", FILL_RED))
    tokens.append(("）", FILL_RED))


def _append_status_tokens(
    tokens: List[Tuple[str, Optional[str]]],
    data: Dict[str, Any],
    key: str,
    status: str,
    *,
    with_impact: bool,
    include_contribution: bool = False,
) -> None:
    tokens.append(_status_token(status))
    if with_impact and status == "FAIL":
        _append_impact_annotation(
            tokens,
            data,
            key,
            include_contribution=include_contribution,
        )


def _append_yty_tokens(
    tokens: List[Tuple[str, Optional[str]]],
    yty_pct: Optional[float],
    *,
    blue_improvement: bool,
    space_after_label: bool,
) -> None:
    if yty_pct is None:
        return
    number = _finite_number(yty_pct, "YTY")
    if number is None:
        return
    magnitude = f"{int(round(abs(number) * 100))}%"
    if number > 0:
        value = "↓" + magnitude
        color = FILL_BLUE if blue_improvement else None
    elif number < 0:
        value = "↑" + magnitude
        color = FILL_RED
    else:
        value = "→" + magnitude
        color = None
    tokens.append(("，", None))
    tokens.append(("YTY " if space_after_label else "YTY", None))
    tokens.append((value, color))


def _series_for(data: Dict[str, Any], key: str) -> Dict[str, Any]:
    try:
        return data["series"][key]
    except KeyError as exc:
        raise ValueError(f"JSON series missing: {key}") from exc


def _series_status(data: Dict[str, Any], key: str) -> str:
    return str(_series_for(data, key).get("kpi", {}).get("status", "NO_DATA"))


def _overview_lines(data: Dict[str, Any]) -> List[List[Tuple[str, Optional[str]]]]:
    tokens: List[Tuple[str, Optional[str]]] = []
    for index, metric in enumerate(("IFIR", "RA")):
        if index:
            tokens.append(("；", None))
        key = f"MIX|{metric}"
        series = _series_for(data, key)
        kpi = series.get("kpi", {})
        tokens.append((f"MIX {metric}", None))
        tokens.append(_status_token(str(kpi.get("status", "NO_DATA"))))
        _append_yty_tokens(
            tokens,
            kpi.get("yty_pct"),
            blue_improvement=True,
            space_after_label=True,
        )
    return [tokens]


def _tech_lines(
    spec: Dict[str, Any],
    data: Dict[str, Any],
) -> List[List[Tuple[str, Optional[str]]]]:
    metric = spec["metric"]
    tech = spec["tech"]
    lines: List[List[Tuple[str, Optional[str]]]] = []
    for seg, label in SEGMENTS:
        keys = [f"{tech}|{metric}|{seg}|{geo}" for geo in GEOS]
        if all(_series_status(data, key) == "NO_DATA" for key in keys):
            continue
        tokens: List[Tuple[str, Optional[str]]] = []
        if spec["kind"] == "oxide":
            for geo_index, (geo, key) in enumerate(zip(GEOS, keys)):
                series = _series_for(data, key)
                kpi = series.get("kpi", {})
                status = str(kpi.get("status", "NO_DATA"))
                if geo_index:
                    tokens.append(("，", None))
                if geo_index == 0:
                    tokens.append((f"Oxide {label} PRC {metric} ", None))
                else:
                    tokens.append((f"ROW {metric} ", None))
                _append_status_tokens(
                    tokens,
                    data,
                    key,
                    status,
                    with_impact=True,
                )
                _append_yty_tokens(
                    tokens,
                    kpi.get("yty_pct"),
                    blue_improvement=False,
                    space_after_label=False,
                )
        else:
            prefix = "" if tech == "LCD" else f"{tech} "
            for geo_index, (geo, key) in enumerate(zip(GEOS, keys)):
                series = _series_for(data, key)
                kpi = series.get("kpi", {})
                status = str(kpi.get("status", "NO_DATA"))
                yty = kpi.get("yty_pct")
                if geo_index:
                    tokens.append(("；", None))
                tokens.append((f"{prefix}{label} PRC" if geo_index == 0 else "ROW", None))
                _append_status_tokens(
                    tokens,
                    data,
                    key,
                    status,
                    with_impact=True,
                    include_contribution=True,
                )
                _append_yty_tokens(
                    tokens,
                    yty,
                    blue_improvement=False,
                    space_after_label=False,
                )
                if status != "FAIL" and yty is not None:
                    number = _finite_number(yty, "YTY")
                    if number is not None and number < 0:
                        _append_impact_annotation(
                            tokens,
                            data,
                            key,
                            include_contribution=True,
                        )
        lines.append(tokens)
    if not lines:
        lines = [[("暂无数据", None)]]
    return lines


def _update_conclusion_text(
    slide_root: ET.Element,
    spec: Dict[str, Any],
    data: Dict[str, Any],
) -> None:
    _, tx_body = _body_placeholder(slide_root)
    paragraphs = tx_body.findall(A + "p")
    styles = _extract_styles(paragraphs)
    lines = _overview_lines(data) if spec["kind"] == "mix" else _tech_lines(spec, data)
    _replace_paragraphs(tx_body, lines, styles)


def _find_text_shape_starting(
    slide_root: ET.Element,
    prefix: str,
) -> ET.Element:
    for shape in slide_root.findall(".//" + P + "sp"):
        tx_body = shape.find(P + "txBody")
        if tx_body is not None and _element_text(tx_body).strip().startswith(prefix):
            return shape
    raise ValueError(f"Text shape starting with {prefix!r} was not found")


def _fixed_month_lines(data: Dict[str, Any]) -> List[str]:
    meta = data.get("meta", {})
    labels = meta.get("fixed_month_labels") or {}
    fixed = meta.get("fixed_months") or {}

    def label(key: str, month_key: str) -> str:
        if labels.get(key):
            return str(labels[key])
        if fixed.get(month_key):
            return _month_label_from_iso(str(fixed[month_key]))
        return "N/A"

    ifir_prc = label("ifir_prc", "ifir_prc")
    ifir_row = label("ifir_row", "ifir_row")
    ra_prc = label("ra_prc", "ra_prc")
    ra_row = label("ra_row", "ra_row")
    ra_line = (
        f"RA fixed month : {ra_prc}"
        if ra_prc == ra_row
        else f"RA fixed month : PRC {ra_prc}, ROW {ra_row}"
    )
    return [
        f"IFIR fixed month : PRC {ifir_prc}, ROW {ifir_row}",
        ra_line,
    ]


def _update_fixed_month_text(slide_root: ET.Element, data: Dict[str, Any]) -> None:
    shape = _find_text_shape_starting(slide_root, "IFIR fixed month")
    tx_body = shape.find(P + "txBody")
    paragraphs = tx_body.findall(A + "p")
    styles = _extract_styles(paragraphs, allow_colored=True)
    lines = [[(line, None)] for line in _fixed_month_lines(data)]
    _replace_paragraphs(tx_body, lines, styles)


# ---------------------------------------------------------------------------
# table helpers
# ---------------------------------------------------------------------------


TABLE_SEGMENT_MAP = {
    "Consumer(NB)": "CONSUMER",
    "Commercial(NB)": "COMMERCIAL",
    "SMB(NB)": "SMB",
}
TABLE_COLUMN_MAP = {
    "PRC IFIR": "PRC_IFIR",
    "ROW IFIR": "ROW_IFIR",
    "PRC RA": "PRC_RA",
    "ROW RA": "ROW_RA",
}


def _cell_text(tc: ET.Element) -> str:
    tx_body = tc.find(A + "txBody")
    return _normalise_text(_element_text(tx_body))


def _set_cell_text(tc: ET.Element, text: str) -> None:
    tx_body = tc.find(A + "txBody")
    if tx_body is None:
        raise ValueError("Table cell has no text body")
    paragraph = tx_body.find(A + "p")
    if paragraph is None:
        raise ValueError("Table cell has no paragraph")
    runs = paragraph.findall(A + "r")
    if not runs:
        run = ET.SubElement(paragraph, A + "r")
        text_node = ET.SubElement(run, A + "t")
    else:
        run = runs[0]
        text_node = run.find(A + "t")
        if text_node is None:
            text_node = ET.SubElement(run, A + "t")
        for extra in runs[1:]:
            paragraph.remove(extra)
    text_node.text = text


def _set_cell_fill(tc: ET.Element, color: Optional[str]) -> None:
    tc_pr = tc.find(A + "tcPr")
    if tc_pr is None:
        return
    for tag in ("noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill"):
        for child in list(tc_pr.findall(A + tag)):
            tc_pr.remove(child)
    if color is None:
        return
    fill = ET.Element(A + "solidFill")
    ET.SubElement(fill, A + "srgbClr").set("val", color)
    insert_at = 0
    for position, child in enumerate(list(tc_pr)):
        local = child.tag.rsplit("}", 1)[-1]
        if local in ("lnL", "lnR", "lnT", "lnB", "lnTlToBr", "lnBlToTr", "cell3D"):
            insert_at = position + 1
        elif local in (
            "noFill", "solidFill", "gradFill", "blipFill", "pattFill", "grpFill",
            "headers", "extLst",
        ):
            break
    tc_pr.insert(insert_at, fill)


def _status_fill(status: str) -> Optional[str]:
    return {
        "PASS": FILL_GREEN,
        "FAIL": FILL_YELLOW,
    }.get(status)


def _update_summary_tables(slide_root: ET.Element, data: Dict[str, Any]) -> int:
    summary = data.get("summary_tables", {})
    count = 0
    for table in slide_root.iter(A + "tbl"):
        rows = table.findall(A + "tr")
        if len(rows) < 6:
            continue
        first_row = rows[0].findall(A + "tc")
        if not first_row:
            continue
        segment = TABLE_SEGMENT_MAP.get(_cell_text(first_row[0]))
        if segment is None:
            continue
        header_cells = rows[1].findall(A + "tc")
        column_keys: Dict[int, str] = {}
        for column_index in range(1, min(len(header_cells), 5)):
            header = _cell_text(header_cells[column_index])
            if header in TABLE_COLUMN_MAP:
                column_keys[column_index] = TABLE_COLUMN_MAP[header]
        if len(column_keys) != 4:
            raise ValueError(f"Unexpected summary table header for {segment}")

        row_lookup: Dict[str, int] = {}
        for row_index, row in enumerate(rows):
            cells = row.findall(A + "tc")
            if not cells:
                continue
            label = _cell_text(cells[0])
            upper = label.upper()
            if "LCD TARGET" in upper:
                row_lookup["target"] = row_index
            elif "YTD" in upper:
                row_lookup["ytd"] = row_index
            elif "FIXED MONTH" in upper:
                row_lookup["fixed"] = row_index
            elif upper == "YTY":
                row_lookup["yty"] = row_index
        if set(row_lookup) != {"target", "ytd", "fixed", "yty"}:
            raise ValueError(f"Unexpected summary table rows for {segment}: {row_lookup}")

        segment_data = summary.get(segment)
        if not isinstance(segment_data, dict):
            raise ValueError(f"JSON summary_tables missing segment {segment}")

        for column_index, key in column_keys.items():
            cell_data = segment_data.get(key)
            if not isinstance(cell_data, dict):
                raise ValueError(f"JSON summary_tables missing {segment}.{key}")
            for row_name in ("target", "ytd", "fixed", "yty"):
                row = rows[row_lookup[row_name]]
                cells = row.findall(A + "tc")
                if column_index >= len(cells):
                    raise ValueError("Summary table row has too few cells")
                tc = cells[column_index]
                if row_name == "target":
                    _set_cell_text(tc, _fmt_count(cell_data.get("target")))
                    _set_cell_fill(tc, None)
                elif row_name == "ytd":
                    _set_cell_text(tc, _fmt_dppm(cell_data.get("ytd_dppm")))
                    _set_cell_fill(tc, _status_fill(str(cell_data.get("ytd_status", ""))))
                elif row_name == "fixed":
                    _set_cell_text(tc, _fmt_dppm(cell_data.get("fixed_dppm")))
                    _set_cell_fill(tc, _status_fill(str(cell_data.get("status", ""))))
                else:
                    yty = cell_data.get("yty_pct")
                    _set_cell_text(tc, _fmt_pct(yty))
                    _set_cell_fill(
                        tc,
                        None if yty is None else (FILL_GREEN if _finite_number(yty, "YTY") >= 0 else FILL_YELLOW),
                    )
        count += 1
    if count != 3:
        raise ValueError(f"Expected 3 summary tables, found {count}")
    return count


# ---------------------------------------------------------------------------
# package helpers
# ---------------------------------------------------------------------------


def _ensure_xlsx_content_type(parts: Dict[str, bytes]) -> bytes:
    raw = parts["[Content_Types].xml"]
    root = _parse_for_edit(raw)
    for child in root.findall(CT + "Default"):
        if (child.get("Extension") or "").lower() == "xlsx":
            if child.get("ContentType") != XLSX_CONTENT_TYPE:
                child.set("ContentType", XLSX_CONTENT_TYPE)
            return _serialize_xml(root, _xml_declaration(raw))
    ET.SubElement(
        root,
        CT + "Default",
        {"Extension": "xlsx", "ContentType": XLSX_CONTENT_TYPE},
    )
    return _serialize_xml(root, _xml_declaration(raw))


def _validate_external_links(parts: Dict[str, bytes]) -> None:
    for name, raw in parts.items():
        if not name.endswith(".rels"):
            continue
        root = _parse_raw(raw)
        for rel in root.findall(REL + "Relationship"):
            if rel.get("TargetMode") == "External":
                raise ValueError(
                    f"External relationship remains in {name}: {rel.get('Target')}"
                )


def _compose_package(
    original_infos: Sequence[zipfile.ZipInfo],
    original_parts: Dict[str, bytes],
    replacements: Dict[str, bytes],
    additions: Dict[str, bytes],
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for info in original_infos:
            data = replacements.get(info.filename, original_parts[info.filename])
            zip_info = copy.copy(info)
            zout.writestr(zip_info, data)
        for name in sorted(additions):
            if name in original_parts:
                raise ValueError(f"New package part already exists: {name}")
            zip_info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zip_info.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zip_info, additions[name])
    return buffer.getvalue()


def _write_output(out_path: Path, package_bytes: bytes) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = out_path.with_name(out_path.name + ".tmp")
    temporary.write_bytes(package_bytes)
    os.replace(temporary, out_path)


def _validate_output_package(
    package_bytes: bytes,
    expected_charts: int = 52,
    expected_slides: int = 9,
) -> None:
    with zipfile.ZipFile(io.BytesIO(package_bytes)) as package:
        names = package.namelist()
        slide_parts = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        chart_parts = [n for n in names if re.fullmatch(r"ppt/charts/chart\d+\.xml", n)]
        embedded = [n for n in names if re.fullmatch(r"ppt/embeddings/chart\d+\.xlsx", n)]
        if len(slide_parts) != expected_slides:
            raise ValueError(f"Output has {len(slide_parts)} slides; expected {expected_slides}")
        if len(chart_parts) != expected_charts:
            raise ValueError(f"Output has {len(chart_parts)} charts; expected {expected_charts}")
        if len(embedded) != expected_charts:
            raise ValueError(
                f"Output has {len(embedded)} embedded chart workbooks; expected {expected_charts}"
            )
        if "xlsx" not in {
            (child.get("Extension") or "").lower()
            for child in _parse_raw(package.read("[Content_Types].xml")).findall(CT + "Default")
        }:
            raise ValueError("Output xlsx default content type is missing")
        for name in names:
            if not name.endswith(".rels"):
                continue
            root = _parse_raw(package.read(name))
            for rel in root.findall(REL + "Relationship"):
                if rel.get("TargetMode") == "External":
                    raise ValueError(f"Output external relationship remains in {name}")
                rel_type = rel.get("Type", "")
                if rel_type == PACKAGE_REL_TYPE and rel.get("Target", "").startswith("../embeddings/chart"):
                    chart_part = name
                    target = _resolve_target(
                        chart_part.replace("/_rels/", "/").removesuffix(".rels"),
                        rel.get("Target", ""),
                    )
                    if target not in names:
                        raise ValueError(f"Chart workbook target missing: {target}")


# ---------------------------------------------------------------------------
# main build
# ---------------------------------------------------------------------------


def _find_latest_json(processed_dir: Path, report_month: Optional[str]) -> Path:
    if report_month:
        path = processed_dir / f"field_data_{report_month}.json"
        if not path.exists():
            raise FileNotFoundError(f"Processed JSON not found: {path}")
        return path
    paths = sorted(processed_dir.glob("field_data_*.json"))
    if not paths:
        raise FileNotFoundError(f"No field_data_*.json in {processed_dir}. Run src/etl.py first.")
    return paths[-1]


def _reject_constant(value: str) -> Any:
    raise ValueError(f"Non-finite JSON number: {value}")


def build_ppt(
    root_dir: Path,
    report_month: Optional[str] = None,
    out_path: Optional[Path] = None,
) -> Path:
    started = time.perf_counter()
    root_dir = Path(root_dir).resolve()
    config_path = root_dir / "config" / "rules.yaml"
    with open(config_path, "r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle)

    processed_dir = root_dir / config["paths"]["processed_dir"]
    json_path = _find_latest_json(processed_dir, report_month)
    data = json.loads(json_path.read_text(encoding="utf-8"), parse_constant=_reject_constant)
    ym = str(data.get("meta", {}).get("report_month", ""))
    if not re.fullmatch(r"\d{6}", ym):
        raise ValueError(f"Invalid report month in JSON: {ym!r}")
    if report_month and report_month != ym:
        raise ValueError(
            f"Requested month {report_month} does not match JSON report month {ym}"
        )

    template_path = root_dir / config["paths"]["ppt_template"]
    if not template_path.exists():
        raise FileNotFoundError(f"PPT template not found: {template_path}")
    if out_path is None:
        output_dir = root_dir / config["paths"]["output_dir"]
        out_path = output_dir / f"{template_path.stem}_{ym}.pptx"
    else:
        out_path = Path(out_path)
    if out_path.resolve() == template_path.resolve():
        raise ValueError("Refusing to overwrite the read-only PPT template")

    with zipfile.ZipFile(template_path) as source:
        infos = source.infolist()
        original_parts = {info.filename: source.read(info.filename) for info in infos}

    replacement: Dict[str, bytes] = {}
    additions: Dict[str, bytes] = {}

    slide_parts = _slide_parts(original_parts)
    slide_charts = _validate_slide_structure(slide_parts, original_parts)
    chart_keys = _validate_chart_topology(
        slide_parts, slide_charts, original_parts, data
    )
    if len(chart_keys) != 52:
        raise ValueError("Chart topology validation did not find 52 chart parts")

    chart_parts = sorted(chart_keys, key=_chart_number)
    embedded_count = 0
    renamed_target_series = 0
    for chart_part in chart_parts:
        chart_raw = original_parts[chart_part]
        chart_root = _parse_for_edit(chart_raw)
        key = chart_keys[chart_part]
        series_data = _series_for(data, key)
        metric = key.split("|")[1]
        target_label = _target_year_label(ym, metric)
        updates, months, renamed = _series_updates_for_chart(
            chart_root, key, series_data, target_label
        )
        renamed_target_series += renamed
        _update_chart_xml(chart_root, updates, months)
        replacement[chart_part] = _serialize_xml(chart_root, _xml_declaration(chart_raw))

        rels_part = _rels_part_for(chart_part)
        replacement[rels_part] = _update_chart_relationship(
            original_parts[rels_part],
            chart_part,
            _chart_number(chart_part),
            chart_root,
        )
        additions[f"ppt/embeddings/chart{_chart_number(chart_part)}.xlsx"] = (
            _chart_workbook_bytes(updates, months, ym)
        )
        embedded_count += 1

    for index, (spec, slide_part) in enumerate(zip(SLIDE_SPECS, slide_parts), 1):
        slide_raw = original_parts[slide_part]
        slide_root = _parse_for_edit(slide_raw)
        _update_conclusion_text(slide_root, spec, data)
        if index == 1:
            _update_fixed_month_text(slide_root, data)
            _update_summary_tables(slide_root, data)
        replacement[slide_part] = _serialize_xml(slide_root, _xml_declaration(slide_raw))

    replacement["[Content_Types].xml"] = _ensure_xlsx_content_type(original_parts)
    # content types + modified slides/charts/rels are the complete replacement set
    combined = dict(original_parts)
    combined.update(replacement)
    combined.update(additions)
    _validate_external_links(combined)

    package_bytes = _compose_package(infos, original_parts, replacement, additions)
    _validate_output_package(package_bytes)
    _write_output(out_path, package_bytes)
    elapsed = time.perf_counter() - started
    print(f"[PPT] Report month  : {ym}")
    print(f"[PPT] Template      : {template_path}")
    print(f"[PPT] Charts        : {len(chart_parts)}")
    print(f"[PPT] Embedded xlsx : {embedded_count} (chartN.xlsx)")
    print(f"[PPT] Target labels : {renamed_target_series} normalised series labels")
    print(f"[PPT] Output        : {out_path} ({out_path.stat().st_size:,} bytes)")
    print(f"[PPT] Elapsed       : {elapsed:.2f}s (external links: 0)")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Update the customer bi-weekly PPTX from the processed JSON"
    )
    parser.add_argument("--month", default=None, help="Report month YYYYMM")
    parser.add_argument("--root", default=None, help="Project root directory")
    parser.add_argument("--out", default=None, help="Optional output .pptx path")
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    build_ppt(root, args.month, Path(args.out) if args.out else None)


if __name__ == "__main__":
    main()
