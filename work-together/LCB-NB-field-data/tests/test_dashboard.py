"""Dashboard-only tests using the processed 202611 snapshot, with no ETL or workbook access."""
import base64
import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_html


def embedded(html):
    def invalid(value):
        raise ValueError(value)

    payload = html.split("const DATA = ", 1)[1].split(";\n", 1)[0]
    return json.loads(payload, parse_constant=invalid)


class Dashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = ROOT / "data/processed/field_data_202611.json"
        cls.source = json.loads(snapshot.read_text(encoding="utf-8"))
        cls.html = cls.render(cls.source)
        cls.data = embedded(cls.html)

    @staticmethod
    def render(data):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            path = root / "data/processed/field_data_202611.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            return build_html.build_html(root, "202611").read_text(encoding="utf-8")

    def test_standalone_artifact(self):
        output = ROOT / "output/LCB_NB_Field_Data_Monitor_202611.html"
        self.assertEqual(self.html, output.read_text(encoding="utf-8"))
        font = (build_html.ASSETS / "ibm-plex-sans-latin.woff2").read_bytes()
        self.assertIn("data:font/woff2;base64," + base64.b64encode(font).decode("ascii"), self.html)
        self.assertIn("IBM Corp.", self.html)
        self.assertIn("SIL OPEN FONT LICENSE", self.html)
        self.assertNotRegex(self.html, r'(?i)<(?:script|link|img)\b[^>]*(?:src|href)=|@import\s')
        self.assertNotRegex(self.html, r"__[A-Z_]+__")
        self.assertEqual(self.html.count('data-tech="IJP OLED"'), 2)

    def test_release_fields_only(self):
        self.assertEqual(set(self.data), {"meta", "series", "drilldown", "plant_geo"})
        self.assertEqual(set(self.data["meta"]), {"report_month", "fixed_months"})
        for term in ("数据质量守卫", "未分类", "内部", "内规", "竞手", "待复核", "对账",
                     "quality_guard", "internal_benchmark", "history_exclusions",
                     "unclassified", "approved_on", "pn_mapping", "5D11F52371",
                     "SPEC.md", ".xlsx", self.source["meta"]["ifir_file"], self.source["meta"]["ra_file"]):
            self.assertNotIn(term.lower(), self.html.lower())
        data = copy.deepcopy(self.source)
        key = "LCD|IFIR|CONSUMER|PRC"
        for record in (data, data["meta"], data["meta"]["fixed_months"], data["series"][key],
                       data["series"][key]["kpi"], data["series"][key]["y26"],
                       data["drilldown"]["ra_pn"][0], data["drilldown"]["top_offenders"][key][0],
                       data["plant_geo"]["ra_plant"][0]):
            record["private_notes"] = "not for release"
        data["drilldown"]["ra_pn"].append(dict(data["drilldown"]["ra_pn"][0], tech="UNCLASSIFIED"))
        self.assertEqual(self.render(data), self.html)

    def test_data_fidelity(self):
        self.assertEqual(len(self.data["series"]), 62)
        fails = []
        for key, row in self.data["series"].items():
            original = self.source["series"][key]
            for field in ("metric", "months", "target", "y25", "y26"):
                self.assertEqual(row[field], original[field], key)
            self.assertEqual(row["y24"]["dppm"], original["y24"]["dppm"])
            for name, value in row["kpi"].items():
                self.assertEqual(value, original["kpi"][name], (key, name))
            if key.count("|") == 3 and row["kpi"]["status"] == "FAIL":
                fails.append(key)
        self.assertEqual(len(fails), 5)
        self.assertTrue(all("|RA|" in key for key in fails))
        self.assertEqual(self.data["meta"]["fixed_months"], self.source["meta"]["fixed_months"])

    def test_full_model_coverage_and_top_five(self):
        drill = self.data["drilldown"]
        original = self.source["drilldown"]
        visible_techs = {"LTPS", "a-Si", "Oxide", "IJP OLED"}
        for metric, total in (("ifir", 76), ("ra", 108)):
            rows = drill[metric + "_pn"]
            expected_rows = [r for r in original[metric + "_pn"]
                             if r["tech"] in visible_techs and r["csot_model"] != "WPE009Z21-1"]
            self.assertEqual(len(rows), len(expected_rows))
            self.assertTrue(all(r["tech"] in visible_techs for r in rows))
            self.assertFalse(any(r["csot_model"] == "WPE009Z21-1" for r in rows))
            codes = {r["csot_model"] for r in rows if r["csot_model"]}
            self.assertEqual(codes, {r["csot_model"] for r in original[metric + "_csot_model"]}
                             - {"WPE009Z21-1"})
            self.assertEqual(len(codes), total)
            self.assertTrue(any(not r["claim"] and r["csot_model"] for r in rows))
            models = {r["pn"]: r["csot_model"] for r in original[metric + "_pn"]}
            for key, top in original["top_offenders"].items():
                if key.split("|")[1].lower() != metric or key.startswith("OLED|"):
                    continue
                displayed = drill["top_offenders"][key]
                self.assertEqual(len(displayed), len(top), key)
                for row, src in zip(displayed, top):
                    self.assertEqual(row["csot_model"], models[src["pn"]])
                    for field in ("pn", "model", "part_desc", "claim", "denom", "dppm"):
                        self.assertEqual(row[field], src[field])
        self.assertFalse(any(k.startswith("OLED|") for k in drill["top_offenders"]))

    def test_hidden_oled_and_terminology(self):
        self.assertNotIn("WPE009Z21-1", self.html)
        self.assertNotIn('data-tech="OLED"', self.html)
        self.assertFalse(any(k.startswith("OLED|") for k in self.data["series"]))
        self.assertIn("IJP OLED", self.html)
        self.assertIn("当月华星机种失效", self.html)
        for term in ("定稿", "索赔", "出货量"):
            self.assertNotIn(term, self.html)
        self.assertNotIn("外场质量月报", self.html)
        self.assertIn("市场数据", self.html)

    def test_safe_embedded_json(self):
        data = copy.deepcopy(self.source)
        text = '</script><script>alert("x")</script><!--'
        row = data["drilldown"]["ra_pn"][0]
        row["part_desc"] = text
        html = self.render(data)
        self.assertNotIn(text, html)
        self.assertEqual(embedded(html)["drilldown"]["ra_pn"][0]["part_desc"], text)
        row["dppm"] = float("nan")
        with self.assertRaises(ValueError):
            self.render(data)


if __name__ == "__main__":
    unittest.main()
