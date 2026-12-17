#!/usr/bin/env python3
"""Build the style-preview dashboard without touching the formal pipeline.

Reuses the project's own field whitelist and layout expansion (so the data and
the page structure are identical to the delivered dashboard) while swapping the
stylesheet, the chart palette and the fonts for the preview ones in this folder.

It never calls build_html.build_html(), so `output/` is not written. Run with
`python -B demo/build_demo.py` from the project root.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent
PROJECT = DEMO.parent
REPORT_MONTH = "202611"

sys.path.insert(0, str(PROJECT / "src"))
import build_html as bh  # noqa: E402  (path must be set first)

# Point the shared layout/asset readers at this folder.
bh.ASSETS = DEMO


def asset(name: str) -> str:
    return (DEMO / name).read_text(encoding="utf-8")


def b64(name: str) -> str:
    return base64.b64encode((DEMO / name).read_bytes()).decode("ascii")


def main() -> None:
    json_path = bh.find_latest_json(PROJECT / "data" / "processed", REPORT_MONTH)
    data = bh.dashboard_data(json.loads(json_path.read_text(encoding="utf-8")))
    ym = data["meta"]["report_month"]

    styles = (asset("dashboard.css")
              .replace("__DM_SANS__", b64("dm-sans-latin.woff2"))
              .replace("__DM_MONO__", b64("dm-mono-latin-400.woff2")))
    # Keep both font licences readable inside the standalone document.
    styles = f'/*\n{asset("OFL-dm-sans.txt")}\n*/\n/*\n{asset("LICENSE-dm-mono.txt")}\n*/\n{styles}'

    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    html = (bh.dashboard_layout()
            .replace("__REPORT_MONTH__", f"{ym[:4]}-{ym[4:]}")
            .replace("__STYLES__", styles)
            .replace("__CHARTS__", asset("charts.js"))
            .replace("__DASHBOARD__", asset("dashboard.js"))
            .replace("__DATA_JSON__", payload.replace("<", r"\u003c")))

    out = DEMO / f"LCB_NB_Field_Data_Monitor_{ym}_DEMO.html"
    out.write_text(html, encoding="utf-8", newline="\n")
    print(f"[DEMO] Generated : {out} ({out.stat().st_size:,} bytes)")
    print(f"[DEMO] Source    : {json_path.name} ({json_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
