"""Regression checks for the Y26 fixed-month rebuild and strict snapshot."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import openpyxl
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import etl
import build_html
import build_pn_mapping


def reject_number(value):
    raise ValueError(f"Non-finite number: {value}")


class MonthlyReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        root = Path(work.name)
        for directory in ("config", "rawdata", "data/history"):
            shutil.copytree(ROOT / directory, root / directory)
        shutil.copyfile(ROOT / "present-dataframe.xlsx", root / "present-dataframe.xlsx")
        cls.cfg = yaml.safe_load((root / "config/rules.yaml").read_text(encoding="utf-8"))
        cls.mapping = build_pn_mapping.sync_pn_mapping(root, cls.cfg, "202611")
        with contextlib.redirect_stdout(io.StringIO()):
            etl.run_etl(root, "202611")
            html = build_html.build_html(root, "202611")
        raw = (root / "data/processed/field_data_202611.json").read_text(encoding="utf-8")
        cls.data = json.loads(raw, parse_constant=reject_number)
        cls.html = html.read_text(encoding="utf-8")
        cls.book = openpyxl.load_workbook(root / "output/present-dataframe_202611.xlsx", read_only=True)
        cls.addClassCleanup(cls.book.close)

    def test_closed_month_totals(self):
        series = self.data["series"]
        self.assertEqual(len(self.data["quality_guard"]["monthly_balance"]), 12)
        for metric in ("IFIR", "RA"):
            for field in ("vol", "claim"):
                for idx in range(6):
                    def value(key):
                        return series[key]["y26"][field][idx] or 0
                    sums = {}
                    for tech in ["LCD", "LTPS", "a-Si", "Oxide", "OLED", "IJP OLED"]:
                        sums[tech] = sum(value(f"{tech}|{metric}|{s}|{g}")
                                         for s in etl.SEGMENTS for g in etl.GEOS)
                        prefix = "MIX" if tech == "LCD" else tech + "_MIX"
                        self.assertEqual(sums[tech], value(f"{prefix}|{metric}"))
                    self.assertEqual(sums["LCD"], sums["LTPS"] + sums["a-Si"] + sums["Oxide"])
        self.assertEqual(series["MIX|IFIR"]["y26"]["vol"][5:7], [699969, None])
        self.assertEqual(series["MIX|IFIR"]["y26"]["claim"][5:7], [299, None])
        self.assertEqual(series["MIX|IFIR"]["kpi"]["ytd_dppm"], 438.01)
        self.assertEqual(series["MIX|RA"]["kpi"]["ytd_dppm"], 144.25)

    def test_confirmed_touch_parts_excluded_from_panel_totals(self):
        # PN overrides take precedence over both legacy CSOT and model code detection.
        for pn in ("5T51U36693", "5D10S40168"):
            for desc in ("DISPLAY LCD MODULE Lab+CSOT", "DISPLAY CSO MNE007JA1-1"):
                self.assertEqual(etl.classify_panel_tech(pn, desc, self.cfg)[0], "TOUCH")
        for pn, desc in {
            "5D10S39795": 'DISPLAY LCD MODULE W 82RA LB+CSOT 2.5K',
            "5M11C41109": 'MECH_ASM 14"WUXGA,AG,MIPI,CV,GY,LBO/CSOT',
            "5M11P35312": 'MECH_ASM 14.0WUXGA,AG MT LP,FHD,Lbo+CSOT',
            "5M11L17673": 'MECH_ASM FRU12.2WU MT 50%NTSC Laibao+CSO',
            "5M11S29872": 'MECH_ASM FRU ASM TM 5MIR CSOT+Lab,Abby',
        }.items():
            self.assertEqual(etl.classify_panel_tech(pn, desc, self.cfg)[0], "TOUCH")
            self.assertEqual(self.mapping[pn]["Tech"], "TOUCH")
        self.assertEqual(etl.classify_panel_tech(
            "5D10S39979", "DISPLAY LCD module L83BY touch CSO", self.cfg)[0], "TOUCH")
        self.assertFalse(build_pn_mapping.is_touch_product(
            "MECH_ASM", "MECH_ASM 14 LABEL CSOT", self.cfg["tech_classification"]))
        self.assertEqual(etl.classify_panel_tech("SD10Q67023", "DISPLAY CSOT", self.cfg)[0], "LTPS")
        excluded = self.data["quality_guard"]["history_exclusions"]
        self.assertEqual({(r["metric"], r["pn"]): (r["claim"], r["denom"])
                          for r in excluded if r["tech"] == "TOUCH"}, {
            ("IFIR", "5M11P35312"): (0, 5),
            ("IFIR", "5M11R91395"): (1, 0),
            ("IFIR", "5M11S29872"): (15, 0),
            ("IFIR", "5M11S53580"): (1, 2),
            ("RA", "5T51U36693"): (25, 292),
            ("RA", "5D10S40168"): (4, 0),
            ("IFIR", "5T51U36693"): (3, 13),
            ("RA", "5D10S39895"): (1, 0),
            ("RA", "5D10S39979"): (1, 0),
            ("RA", "5M11B60020"): (0, 54),
            ("RA", "5M11C41109"): (0, 23),
            ("RA", "5M11H44112"): (0, 16),
            ("RA", "5M11L17673"): (3, 58),
            ("RA", "5M11P35310"): (0, 22),
            ("RA", "5M11P35312"): (1, 340),
            ("RA", "5M11Q32459"): (0, 6),
            ("RA", "5M11S29872"): (26, 0),
            ("RA", "5M11S53580"): (1, 10),
        })
        market = self.data["quality_guard"]["market_exclusions"]
        self.assertEqual(len(market), 17)
        self.assertEqual({r["pn"] for r in market if r["tech"] == "TOUCH"}, {
            "5D10S39795", "5M11C41109", "5M11L17673", "5M11P35312", "5M11S29872"})
        self.assertEqual((sum(r["claim"] for r in market if r["tech"] == "TOUCH"),
                          sum(r["denom"] for r in market if r["tech"] == "TOUCH")), (1, 3))
        series = self.data["series"]
        ra = series["LTPS|RA|SMB|ROW"]
        self.assertEqual(ra["y26"]["claim"][:3], [9, 5, 15])
        self.assertEqual(ra["y26"]["vol"][:3], [69361, 83179, 89141])
        self.assertEqual(ra["y26"]["dppm"][:3], [129.76, 60.11, 168.27])
        self.assertEqual(ra["kpi"]["ytd_dppm"], 168.87)
        self.assertEqual(series["LTPS|IFIR|SMB|ROW"]["kpi"]["ytd_dppm"], 411.20)
        self.assertEqual(series["LCD|RA|SMB|ROW"]["kpi"]["ytd_dppm"], 98.02)
        self.assertEqual(series["LCD|IFIR|SMB|ROW"]["kpi"]["ytd_dppm"], 287.70)

    def test_position_specific_panel_rules(self):
        def parse(model):
            return build_pn_mapping.parse_pn_attributes("test", model, self.cfg)

        for letter in "JQ":
            self.assertEqual(parse(f"MNE007{letter}A1-1")["Resolution"], "WUXGA")
        for letter in "HZ":
            row = parse(f"MNE007{letter}A1-1 2.8K")
            self.assertEqual((row["Resolution_Group"], row["Resolution"], row["Tech"]),
                             ("Custom/High-Res", "2.8K", "LTPS"))
            self.assertEqual(parse(f"MNE007{letter}A1-1")["Resolution"], "Custom/High-Res")
        self.assertEqual(parse("MNG001DZ1-1 OLED")["Tech"], "IJP OLED")
        self.assertEqual(parse("WPE009Z21-1")["Tech"], "OLED")
        self.assertEqual(self.mapping["SD11V24541"]["Resolution"], "WQXGA")
        self.assertEqual(self.mapping["SD10Q67046"]["CSOT_Model"], "MNE007JA1-1")
        self.assertFalse(self.mapping["SD10Q67037"]["CSOT_Model"])
        models = {r["csot_model"]: r for r in self.data["drilldown"]["ra_csot_model"]}
        self.assertEqual(models["MNE007JA1-1"]["pns"], ["SD10Q67046"])

    def test_ijp_separate_from_lcd_and_oled(self):
        series = self.data["series"]["IJP OLED_MIX|RA"]
        self.assertEqual(series["y26"]["vol"][3:6], [399, 1, 362])
        self.assertEqual(series["kpi"]["ytd_vol"], 762)
        self.assertEqual(series["kpi"]["ytd_dppm"], 0)
        self.assertIsNone(series["target"])
        self.assertEqual(series["kpi"]["status"], "NO_TARGET")
        self.assertEqual(self.data["series"]["OLED_MIX|RA"]["kpi"]["fixed_vol"], 12624)
        self.assertEqual(self.data["series"]["MIX|RA"]["kpi"]["fixed_vol"], 9831161)
        self.assertEqual(self.book["Monthly_Balance"]["S14"].value, 362)
        self.assertEqual(self.book["Monthly_Balance"]["W14"].value, "=S14+U14")
        self.assertEqual(self.html.count('data-tech="IJP OLED"'), 2)

    def test_yty_same_period(self):
        block = etl.make_empty_block("MIX|RA", None)
        for year, claim in [("y25", 2), ("y26", 1)]:
            block[year]["vol"][:3] = [100, 100, 100]
            block[year]["claim"][:3] = [claim, 0, 80]
        self.assertEqual(etl.compute_kpi_stats(block, None, 1)["yty_pct"], 0.5)
        block["y25"]["claim"][1] = None
        self.assertIsNone(etl.compute_kpi_stats(block, None, 1)["yty_pct"])
        self.assertIsNone(self.data["series"]["OLED_MIX|RA"]["kpi"]["yty_pct"])
        self.assertIn("COUNT(B13:G13,B14:G14)=12", self.book["RA"]["N19"].value)
        self.assertEqual(self.book["for PPT"]["D6"].value,
                         self.data["series"]["LCD|RA|CONSUMER|PRC"]["kpi"]["yty_pct"])

    def test_prior_decisions_and_workbook(self):
        audit = self.data["quality_guard"]["excel_audit_diffs"]
        changed = {r["key"]: (r["previous_approval"]["dppm"], r["new_dppm"])
                   for r in audit if r.get("previous_approval")}
        self.assertEqual(changed, {
            "LTPS|RA|COMMERCIAL|ROW": (162.07, 161.01),
            "LCD|RA|CONSUMER|PRC": (137.81, 137.38),
            "LCD|RA|CONSUMER|ROW": (175.57, 175.57),
            "LCD|RA|COMMERCIAL|ROW": (147.73, 147.37),
            "MIX|IFIR": (425.01, 427.16),
            "MIX|RA": (161.73, 161.53),
            "LTPS_MIX|IFIR": (578.74, 576.47),
            "LTPS_MIX|RA": (177.57, 177.14),
            "a-Si_MIX|IFIR": (306.21, 306.20),
        })
        self.assertEqual(sum("approved_on" in r for r in audit), 18)
        sheet = self.book["Audit_Summary"]
        self.assertEqual({r[1]: (r[14], r[10]) for r in list(sheet.values)[1:] if r[13] == "待复核"}, changed)
        self.assertEqual(self.book["MIX"]["G15"].value, 699969)
        self.assertEqual(self.book["MIX"]["G16"].value, 299)
        monthly = self.book["Monthly_Balance"]
        for i, row in enumerate(list(monthly.values)[2:14], 3):
            self.assertEqual(row[4], row[5])
            self.assertEqual(row[7], row[8])
            self.assertEqual(row[6], f"=E{i}-F{i}")
            self.assertEqual(row[9], f"=H{i}-I{i}")
        self.assertEqual(monthly["L8"].value + monthly["N8"].value, 595)

    def test_null_and_zero_are_distinct(self):
        self.assertEqual(etl.calc_dppm(0, 100), 0)
        self.assertIsNone(etl.calc_dppm(1, 0))
        groups = list(self.data["drilldown"]["top_offenders"].values())
        groups.extend(self.data["plant_geo"].values())
        missing = [r for group in groups for r in group if not r["denom"]]
        self.assertEqual(len(missing), 9)
        self.assertTrue(all(r["dppm"] is None for r in missing))
        embedded = self.html.split("const DATA = ", 1)[1].split(";\n", 1)[0]
        exported = json.loads(embedded, parse_constant=reject_number)
        self.assertEqual(exported, build_html.dashboard_data(self.data))
        self.assertNotIn("quality_guard", exported)
        self.assertNotIn("internal_benchmark", exported)
        self.assertEqual(exported["series"]["MIX|IFIR"]["y26"], self.data["series"]["MIX|IFIR"]["y26"])


if __name__ == "__main__":
    unittest.main()
