#!/usr/bin/env python3
"""Build a self-contained customer dashboard from one processed report snapshot."""
from __future__ import annotations

import argparse
import base64
import json
import re
from pathlib import Path
from typing import Optional

ASSETS = Path(__file__).resolve().parent / "dashboard"
# Customer dashboard hides the standard OLED section and the specific WPE model.
PANEL_TECHS = ("LTPS", "a-Si", "Oxide", "IJP OLED")
HIDDEN_MODELS = {"WPE009Z21-1"}
SEGMENTS = ("CONSUMER", "COMMERCIAL", "SMB")
GEOS = ("PRC", "ROW")
METRICS = ("IFIR", "RA")


def _pick(record: dict, fields: str) -> dict:
    return {key: record[key] for key in fields.split()}


def dashboard_data(data: dict) -> dict:
    """Allow only displayed/exported fields, including within each nested record."""
    meta = data["meta"]
    month_fields = [f"{m.lower()}_{g}" for m in METRICS for g in ("prc", "row", "mix")]
    result = {
        "meta": {
            "report_month": meta["report_month"],
            "fixed_months": _pick(meta["fixed_months"], " ".join(month_fields)),
        },
        "series": {},
        "drilldown": {"top_offenders": {}},
        "plant_geo": {},
    }
    drill = data["drilldown"]
    for metric in METRICS:
        prefix = metric.lower()
        pn_key = f"{prefix}_pn"
        rows = [
            _pick(row, "metric tech segment geo2 pn csot_model part_desc top_model top_series "
                       "top_plant claim denom dppm target overclaim exceeds_target")
            for row in drill[pn_key]
            if (row["tech"] in PANEL_TECHS and row.get("csot_model") not in HIDDEN_MODELS
                and row["segment"] in SEGMENTS and row["geo2"] in GEOS)
        ]
        result["drilldown"][pn_key] = rows
        models = {r["pn"]: r["csot_model"] for r in rows}

        # The top five are PN × Lenovo MODEL, distinct from the full PN search data.
        keys = [
            f"{tech}|{metric}|{seg}|{geo}"
            for tech in ("LCD", *PANEL_TECHS) for seg in SEGMENTS for geo in GEOS
        ]
        for key in keys:
            result["drilldown"]["top_offenders"][key] = [
                {**_pick(row, "pn part_desc model claim denom dppm"), "csot_model": models[row["pn"]]}
                for row in drill["top_offenders"][key] if row["pn"] in models
            ]
        for key in [f"MIX|{metric}", *keys]:
            series = data["series"][key]
            result["series"][key] = {
                **_pick(series, "metric months target"),
                "y24": _pick(series["y24"], "dppm"),
                "y25": _pick(series["y25"], "vol claim dppm"),
                "y26": _pick(series["y26"], "vol claim dppm"),
                "kpi": _pick(series["kpi"], "fixed_vol fixed_claim fixed_dppm ytd_dppm "
                                            "y25_same_dppm yty_pct status"),
            }
        for dimension in ("plant", "geo", "region"):
            key = f"{prefix}_{dimension}"
            result["plant_geo"][key] = [
                _pick(row, "name claim denom dppm pns") for row in data["plant_geo"][key]
            ]
    return result


def find_latest_json(processed_dir: Path, report_month: Optional[str]) -> Path:
    if report_month:
        p = processed_dir / f"field_data_{report_month}.json"
        if not p.exists():
            raise FileNotFoundError(f"Processed JSON not found: {p}")
        return p
    files = sorted(processed_dir.glob("field_data_*.json"))
    if not files:
        raise FileNotFoundError(f"No field_data_*.json in {processed_dir}. Run src/etl.py first.")
    return files[-1]


def dashboard_layout() -> str:
    """Expand the shared control lists before bundling the standalone page."""
    def buttons(kind, labels):
        return "\n".join(
            f'<button data-{kind}="{value}" aria-pressed="{str(i == 0).lower()}">{label}</button>'
            for i, (value, label) in enumerate(labels.items())
        )

    def options(title, labels):
        return "\n".join(f'<option value="{key}">{label}</option>'
                         for key, label in {"ALL": title, **labels}.items())

    techs = {"LCD": "LCD 汇总", **{t: t for t in PANEL_TECHS}}
    segments = {"CONSUMER": "Consumer", "COMMERCIAL": "Commercial", "SMB": "SMB"}
    return ((ASSETS / "index.html").read_text(encoding="utf-8")
            .replace("__TECH_BUTTONS__", buttons("tech", techs))
            .replace("__METRIC_BUTTONS__", buttons("metric", {m: m for m in METRICS}))
            .replace("__TECH_OPTIONS__", options("全部技术", techs))
            .replace("__SEG_OPTIONS__", options("全部业务", segments))
            .replace("__GEO_OPTIONS__", options("全部区域", {g: g for g in GEOS})))


def build_html(root_dir: Path, report_month: Optional[str] = None) -> Path:
    json_path = find_latest_json(root_dir / "data" / "processed", report_month)
    data = dashboard_data(json.loads(json_path.read_text(encoding="utf-8")))
    ym = data["meta"]["report_month"]
    if not re.fullmatch(r"[0-9]{4}(0[1-9]|1[0-2])", ym) or (report_month and ym != report_month):
        raise ValueError(f"Invalid or mismatched report month: {ym}")

    def asset(name: str) -> str:
        return (ASSETS / name).read_text(encoding="utf-8")

    font = base64.b64encode((ASSETS / "ibm-plex-sans-latin.woff2").read_bytes()).decode("ascii")
    styles = asset("dashboard.css").replace("__IBM_PLEX_SANS__", font)
    # Keep the license readable in every copy of the standalone document.
    styles = f'/*\n{asset("OFL.txt")}\n*/\n{styles}'
    # Escape every '<' (including HTML comments and script end tags) before embedding.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    html = (dashboard_layout()
            .replace("__REPORT_MONTH__", f"{ym[:4]}-{ym[4:]}")
            .replace("__STYLES__", styles)
            .replace("__CHARTS__", asset("charts.js"))
            .replace("__DASHBOARD__", asset("dashboard.js"))
            .replace("__DATA_JSON__", payload.replace("<", r"\u003c")))

    out_dir = root_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"LCB_NB_Field_Data_Monitor_{ym}.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[HTML] Generated : {out_path} ({out_path.stat().st_size:,} bytes)")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a standalone NB field quality report")
    parser.add_argument("--month", default=None, help="Report month YYYYMM")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    build_html(args.root, args.month)


if __name__ == "__main__":
    main()
