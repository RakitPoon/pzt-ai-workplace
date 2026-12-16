#!/usr/bin/env python3
"""One-command entry point for the monthly LCB NB field-data pipeline.

Runs, in order:
  1. ``etl.run_etl``   -> processed JSON + updated Excel
  2. ``build_html.build_html`` -> offline monitoring dashboard
  3. ``build_ppt.build_ppt``   -> customer bi-weekly PPTX with embedded chart data

The processed JSON produced by step 1 is the single source for the HTML and
PPTX stages.  The PN mapping CSV is configuration and is not rewritten here;
use ``python -B src/build_pn_mapping.py --month YYYYMM`` when a deliberate
mapping refresh is required.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Dict, Optional

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from build_html import build_html
from build_ppt import build_ppt
from etl import run_etl


def run_all(
    root_dir: Path,
    report_month: Optional[str] = None,
) -> Dict[str, str]:
    root_dir = Path(root_dir).resolve()
    started = time.perf_counter()

    print("[RUN] 1/3 ETL -> processed JSON + Excel")
    payload = run_etl(root_dir, report_month)
    month = str(payload["meta"]["report_month"])

    fallback = payload.get("meta", {}).get("pn_mapping", {}).get("fallback_parsed", [])
    if fallback:
        print(
            f"[RUN] WARNING: {len(fallback)} PN(s) used fallback parsing; "
            "review them and run src/build_pn_mapping.py deliberately."
        )

    print(f"[RUN] 2/3 HTML -> dashboard for {month}")
    html_path = build_html(root_dir, month)

    print(f"[RUN] 3/3 PPT -> {month} customer deck")
    ppt_path = build_ppt(root_dir, month)

    elapsed = time.perf_counter() - started
    excel_path = root_dir / "output" / f"present-dataframe_{month}.xlsx"
    print(f"[RUN] Completed in {elapsed:.2f}s")
    print(f"[RUN] HTML  : {html_path}")
    print(f"[RUN] PPTX  : {ppt_path}")
    print(f"[RUN] Excel : {excel_path}")
    return {
        "report_month": month,
        "html": str(html_path),
        "pptx": str(ppt_path),
        "excel": str(excel_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run ETL, HTML dashboard and customer PPTX generation"
    )
    parser.add_argument("--month", default=None, help="Report month YYYYMM")
    parser.add_argument("--root", default=None, help="Project root directory")
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    run_all(root, args.month)


if __name__ == "__main__":
    main()
