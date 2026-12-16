"""Regression checks for the PPTX builder (structure, data and determinism)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_ppt  # noqa: E402


def _reject_number(value):
    raise ValueError(f"Non-finite JSON number: {value}")


class PptBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._temp.cleanup)
        cls.tmp = Path(cls._temp.name)
        cls.json_path = ROOT / "data" / "processed" / "field_data_202611.json"
        cls.data = json.loads(
            cls.json_path.read_text(encoding="utf-8"), parse_constant=_reject_number
        )
        cls.out1 = cls.tmp / "deck-1.pptx"
        cls.out2 = cls.tmp / "deck-2.pptx"
        with contextlib.redirect_stdout(io.StringIO()):
            build_ppt.build_ppt(ROOT, "202611", out_path=cls.out1)
            build_ppt.build_ppt(ROOT, "202611", out_path=cls.out2)
        cls.zip = zipfile.ZipFile(cls.out1)
        cls.addClassCleanup(cls.zip.close)

    def test_deterministic_output(self):
        self.assertEqual(
            hashlib.sha256(self.out1.read_bytes()).hexdigest(),
            hashlib.sha256(self.out2.read_bytes()).hexdigest(),
        )

    def test_package_counts_and_no_external_links(self):
        names = self.zip.namelist()
        slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        charts = [n for n in names if re.fullmatch(r"ppt/charts/chart\d+\.xml", n)]
        embedded = [n for n in names if re.fullmatch(r"ppt/embeddings/chart\d+\.xlsx", n)]
        self.assertEqual(len(slides), 9)
        self.assertEqual(len(charts), 52)
        self.assertEqual(len(embedded), 52)
        for name in names:
            if not name.endswith(".rels"):
                continue
            root = ET.fromstring(self.zip.read(name))
            self.assertFalse(
                any(rel.get("TargetMode") == "External" for rel in root),
                msg=f"external relationship remains in {name}",
            )

    def test_all_visible_chart_data_matches_json(self):
        seen = set()
        for name in sorted(
            (n for n in self.zip.namelist() if re.fullmatch(r"ppt/charts/chart\d+\.xml", n)),
            key=build_ppt._chart_number,
        ):
            root = ET.fromstring(self.zip.read(name))
            key = build_ppt.chart_title_to_key(build_ppt._chart_title(root))
            self.assertIsNotNone(key)
            self.assertIn(key, self.data["series"])
            series_data = self.data["series"][key]
            updates, months, _ = build_ppt._series_updates_for_chart(
                root,
                key,
                series_data,
                build_ppt._target_year_label("202611", key.split("|")[1]),
            )
            visible = build_ppt._visible_series(root)
            self.assertEqual(len(visible), len(updates))
            seen.add(key)
            for series_el, update in zip(visible, updates):
                self.assertEqual(build_ppt._series_name(series_el), update.name)
                self.assertFalse(update.name.startswith("Y25 target"))
                cat = series_el.find(build_ppt.C + "cat")
                self.assertIsNotNone(cat, msg=f"missing category reference in {name}")
                cats = [
                    point.findtext(build_ppt.C + "v")
                    for point in cat.findall(
                        ".//" + build_ppt.C + "strCache/" + build_ppt.C + "pt"
                    )
                ]
                self.assertEqual(cats, months)
                cache = {
                    int(point.get("idx")): point.findtext(build_ppt.C + "v")
                    for point in series_el.findall(
                        ".//" + build_ppt.C + "numCache/" + build_ppt.C + "pt"
                    )
                }
                expected = {
                    index: build_ppt._fmt_cache(value, update.kind)
                    for index, value in enumerate(update.values)
                    if value is not None
                }
                self.assertEqual(cache, expected, msg=f"{name} {update.name}")
        self.assertEqual(len(seen), 52)

    def test_embedded_workbooks_match_visible_series(self):
        for chart_number in range(1, 53):
            chart = ET.fromstring(self.zip.read(f"ppt/charts/chart{chart_number}.xml"))
            names = [build_ppt._series_name(series) for series in build_ppt._visible_series(chart)]
            workbook = openpyxl.load_workbook(
                io.BytesIO(self.zip.read(f"ppt/embeddings/chart{chart_number}.xlsx")),
                read_only=True,
            )
            self.assertIn("Sheet1", workbook.sheetnames)
            sheet = workbook["Sheet1"]
            self.assertEqual(sheet.max_row, 13)
            self.assertEqual(sheet.max_column, len(names) + 1)
            self.assertEqual(
                [sheet.cell(1, column).value for column in range(2, len(names) + 2)],
                names,
            )
            self.assertEqual(
                [sheet.cell(row, 1).value for row in range(2, 14)],
                self.data["series"]
                [build_ppt.chart_title_to_key(build_ppt._chart_title(chart))]["months"],
            )
            workbook.close()

    def test_target_series_use_current_target(self):
        renamed = 0
        for name in self.zip.namelist():
            if not re.fullmatch(r"ppt/charts/chart\d+\.xml", name):
                continue
            root = ET.fromstring(self.zip.read(name))
            key = build_ppt.chart_title_to_key(build_ppt._chart_title(root))
            series_data = self.data["series"][key]
            target = series_data.get("target")
            visible = build_ppt._visible_series(root)
            has_data = any(
                any(
                    value is not None
                    for value in series_data[year][field]
                )
                for series_el in visible
                for series_name in [build_ppt._series_name(series_el)]
                for year, field in [build_ppt.ACTUAL_SERIES_FIELDS.get(series_name, (None, None))]
                if year is not None
            )
            for series_el in visible:
                series_name = build_ppt._series_name(series_el)
                if not build_ppt._is_target_series_name(series_name):
                    continue
                values = [
                    point.findtext(build_ppt.C + "v")
                    for point in series_el.findall(
                        ".//" + build_ppt.C + "numCache/" + build_ppt.C + "pt"
                    )
                ]
                if series_name == "CSOT Target" or not has_data or target is None:
                    self.assertEqual(values, [], msg=f"{name} {series_name}")
                    continue
                self.assertEqual(
                    values, [build_ppt._fmt_cache(target, "target")] * 12,
                    msg=f"{name} {series_name}",
                )
                if series_name == "Y26 target":
                    renamed += 1
        self.assertGreater(renamed, 0)

    def test_six_grid_impact_model_and_contribution(self):
        annotated = 0
        yty_only = 0
        for slide_number, spec in enumerate(build_ppt.SLIDE_SPECS[1:7], start=2):
            slide = ET.fromstring(self.zip.read(f"ppt/slides/slide{slide_number}.xml"))
            _, body = build_ppt._body_placeholder(slide)
            lines = [
                build_ppt._element_text(paragraph)
                for paragraph in body.findall(build_ppt.A + "p")
            ]
            lines = [line for line in lines if line.strip()]
            self.assertEqual(len(lines), 3)
            for (segment, _), line in zip(build_ppt.SEGMENTS, lines):
                expected_annotations = 0
                for geo in build_ppt.GEOS:
                    key = f"{spec['tech']}|{spec['metric']}|{segment}|{geo}"
                    kpi = self.data["series"][key]["kpi"]
                    yty = kpi.get("yty_pct")
                    annotate = kpi["status"] == "FAIL" or (
                        yty is not None and yty < 0
                    )
                    if not annotate:
                        continue
                    top_row = self.data["drilldown"]["top_offenders"][key][0]
                    pn = str(top_row.get("pn") or "").strip()
                    model_name = str(top_row.get("model") or "").strip()
                    model = f"{pn}/{model_name}" if pn and model_name else pn or model_name
                    self.assertTrue(model)
                    self.assertGreater(kpi["fixed_vol"], 0)
                    contribution = top_row["claim"] / kpi["fixed_vol"] * 1_000_000
                    self.assertIn(
                        f"（影响机种：{model}，贡献 {contribution:.1f} DPPM）",
                        line,
                        msg=f"missing attribution for {key}",
                    )
                    expected_annotations += 1
                    annotated += 1
                    if kpi["status"] != "FAIL" and yty is not None and yty < 0:
                        yty_only += 1
                self.assertEqual(line.count("影响机种："), expected_annotations)
        self.assertGreater(annotated, 0)
        self.assertGreater(yty_only, 0)

    def test_summary_tables_and_slide_texts(self):
        slide1 = ET.fromstring(self.zip.read("ppt/slides/slide1.xml"))
        tables = list(slide1.iter(build_ppt.A + "tbl"))
        self.assertEqual(len(tables), 3)
        for table in tables:
            rows = table.findall(build_ppt.A + "tr")
            segment = build_ppt.TABLE_SEGMENT_MAP[build_ppt._cell_text(rows[0].findall(build_ppt.A + "tc")[0])]
            headers = {
                build_ppt._cell_text(cell): index
                for index, cell in enumerate(rows[1].findall(build_ppt.A + "tc"))
                if index
            }
            for header, column in headers.items():
                series_key = build_ppt.TABLE_COLUMN_MAP[header]
                info = self.data["summary_tables"][segment][series_key]
                self.assertEqual(
                    build_ppt._cell_text(rows[2].findall(build_ppt.A + "tc")[column]),
                    build_ppt._fmt_count(info["target"]),
                )
                self.assertEqual(
                    build_ppt._cell_text(rows[3].findall(build_ppt.A + "tc")[column]),
                    build_ppt._fmt_dppm(info["ytd_dppm"]),
                )
                self.assertEqual(
                    build_ppt._cell_text(rows[4].findall(build_ppt.A + "tc")[column]),
                    build_ppt._fmt_dppm(info["fixed_dppm"]),
                )
                self.assertEqual(
                    build_ppt._cell_text(rows[5].findall(build_ppt.A + "tc")[column]),
                    build_ppt._fmt_pct(info["yty_pct"]),
                )

        _, body = build_ppt._body_placeholder(slide1)
        overview = build_ppt._element_text(body)
        self.assertIn("MIX IFIR", overview)
        self.assertIn("MIX RA", overview)
        fixed = build_ppt._find_text_shape_starting(slide1, "IFIR fixed month")
        self.assertIn("PRC", build_ppt._element_text(fixed))
        self.assertIn("RA fixed month", build_ppt._element_text(fixed))

        slide9 = ET.fromstring(self.zip.read("ppt/slides/slide9.xml"))
        _, body9 = build_ppt._body_placeholder(slide9)
        text9 = build_ppt._element_text(body9)
        oxide_key = "Oxide|RA|CONSUMER|PRC"
        if self.data["series"][oxide_key]["kpi"]["status"] == "FAIL":
            impact = build_ppt._impact_model(self.data, oxide_key)
            self.assertIn("影响机种", text9)
            self.assertIn(impact, text9)


if __name__ == "__main__":
    unittest.main()
