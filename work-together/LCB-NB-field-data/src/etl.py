#!/usr/bin/env python3
"""
Unified ETL pipeline for LCB-NB-field-data.
Reads monthly IFIR & RA raw CSVs + historical present-dataframe.xlsx,
reconciles metrics with 0-error parity, outputs:
  1. data/processed/field_data_<YYYYMM>.json  (Single Source of Truth)
  2. output/present-dataframe_<YYYYMM>.xlsx   (Non-destructive updated workbook + Audit_Summary)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import math
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import pandas as pd
import yaml

try:  # reuse the panel-attribute rules of src/build_pn_mapping.py (single source of truth)
    from build_pn_mapping import parse_pn_attributes
except ImportError:  # pragma: no cover - when etl.py is imported from outside src/
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build_pn_mapping import parse_pn_attributes

from build_history import NB_BUS, aggregate_export

IFIR_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RA_MONTHS = ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar"]

SEGMENTS = ["CONSUMER", "COMMERCIAL", "SMB"]
GEOS = ["PRC", "ROW"]
LCD_TECHS = ["LTPS", "a-Si", "Oxide"]
OLED_TECHS = ["OLED", "IJP OLED"]
ALL_TECHS = LCD_TECHS + OLED_TECHS

SEG_TO_SHEET_LABEL = {
    "CONSUMER": "LBG",
    "COMMERCIAL": "TBG",
    "SMB": "SMB",
}
SHEET_LABEL_TO_SEG = {
    "LBG": "CONSUMER",
    "CONSUMER": "CONSUMER",
    "TBG": "COMMERCIAL",
    "COMMERCIAL": "COMMERCIAL",
    "SMB": "SMB",
}


def safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    s = str(val).strip()
    if not s or s.startswith("#") or s in ("-", "None", "nan", "NaN"):
        return None
    try:
        v = float(s)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        return None


def calc_dppm(claim: Optional[float], denom: Optional[float]) -> Optional[float]:
    if claim is None or denom is None or denom <= 0:
        return None
    return round(claim / denom * 1_000_000.0, 2)


def month_str_to_idx(month_str: str, metric: str) -> Tuple[int, int]:
    """
    Convert 'YYYY-MM' to (fiscal_or_cal_year_2digit, 0-based column index in 12-month array).
    - IFIR: Calendar year Jan..Dec -> '2026-07' => (26, 6)
    - RA:   Fiscal year Apr..Mar   -> '2026-09' => (26, 5); '2027-01' => (26, 9)
    """
    y, m = [int(x) for x in month_str.split("-")]
    if metric == "IFIR":
        return y % 100, m - 1
    else:
        if m >= 4:
            return y % 100, m - 4
        else:
            return (y - 1) % 100, m + 8


def format_month_label(month_str: str) -> str:
    y, m = [int(x) for x in month_str.split("-")]
    return f"{IFIR_MONTHS[m - 1]} {y}"


def find_rawdata_files(rawdata_dir: Path, report_month: Optional[str]) -> Tuple[str, Path, Path]:
    ifir_files = sorted(rawdata_dir.glob("IFIR_*.csv"))
    ra_files = sorted(rawdata_dir.glob("RA_*.csv"))
    if not ifir_files or not ra_files:
        raise FileNotFoundError(f"Missing IFIR_*.csv or RA_*.csv in {rawdata_dir}")

    def extract_ym(p: Path) -> str:
        m = re.search(r"_(\d{6})_", p.name)
        return m.group(1) if m else "000000"

    if report_month:
        ifir_match = [p for p in ifir_files if extract_ym(p) == report_month]
        ra_match = [p for p in ra_files if extract_ym(p) == report_month]
        if not ifir_match or not ra_match:
            raise FileNotFoundError(f"Cannot find rawdata CSVs for month {report_month}")
        return report_month, ifir_match[-1], ra_match[-1]

    # Auto-pick latest common month
    ifir_by_ym = {extract_ym(p): p for p in ifir_files}
    ra_by_ym = {extract_ym(p): p for p in ra_files}
    common = sorted(set(ifir_by_ym) & set(ra_by_ym))
    if not common:
        raise FileNotFoundError("No matching report month between IFIR and RA CSV files")
    latest = common[-1]
    return latest, ifir_by_ym[latest], ra_by_ym[latest]


def classify_panel_tech(pn: str, desc: str, cfg: Dict[str, Any]) -> Tuple[str, str]:
    """Classify current and historical rows with the PN mapping rules."""
    attrs = parse_pn_attributes(str(pn).strip(), str(desc).strip(), cfg)
    return attrs["Tech"], attrs["Notes"] or attrs["Match_Source"]


def suggest_tech_for_unclassified(desc: str) -> str:
    s = str(desc).upper()
    if "HKC" in s or "BOE" in s or "INX" in s or "AUO" in s:
        return "EXCLUDE (非CSOT备件/竞品噪声)"
    m = re.search(r"(?:MN|PN)[A-Z0-9]{4}([A-Z])([A-Z])\d", s)
    if m:
        return f"新型号编码 {m.group(1)}{m.group(2)}，请确认面板技术"
    return "待人工确认技术归属"


def parse_excel_blocks(wb_val: openpyxl.Workbook) -> Dict[str, Dict[str, Any]]:
    """
    Parse every metric block from present-dataframe.xlsx into structured dicts keyed by canonical block key.
    Also record exact row numbers for non-destructive write-back.
    """
    sheet_specs = [
        ("MIX", "MIX"),
        ("IFIR", "LCD_IFIR"),
        ("RA", "LCD_RA"),
        ("LTPS IFIR", "LTPS_IFIR"),
        ("LTPS RA", "LTPS_RA"),
        ("A-Si IFIR ", "a-Si_IFIR"),
        ("A-Si RA", "a-Si_RA"),
        ("Oxide IFIR", "Oxide_IFIR"),
        ("Oxide RA", "Oxide_RA"),
        ("OLED IFIR", "OLED_IFIR"),
        ("OLED RA", "OLED_RA"),
    ]

    blocks: Dict[str, Dict[str, Any]] = {}

    for sname, kind in sheet_specs:
        if sname not in wb_val.sheetnames:
            continue
        ws = wb_val[sname]
        r = 1
        while r <= ws.max_row:
            a = ws.cell(r, 1).value
            if a is not None:
                a_str = str(a).strip()
                is_header = (
                    not any(a_str.startswith(p) for p in ("Y22", "Y23", "Y24", "Y25", "Y26", "Lenovo", "CSOT"))
                    and any(k in a_str.upper() for k in ("IFIR", "RA"))
                )
                if is_header:
                    canonical = map_block_title_to_key(a_str, kind)
                    if canonical:
                        metric = "IFIR" if canonical.endswith("|IFIR") or "|IFIR|" in canonical else "RA"
                        months = IFIR_MONTHS if metric == "IFIR" else RA_MONTHS
                        block = {
                            "key": canonical,
                            "title": a_str,
                            "sheet": sname,
                            "header_row": r,
                            "metric": metric,
                            "months": months,
                            "rows": {},  # row_label -> row_index
                            "y24": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
                            "y25": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
                            "y26": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
                            "excel_target": None,
                        }
                        # Scan rows until next header or blank gap of >= 2 rows after data
                        rr = r + 1
                        while rr <= ws.max_row:
                            lbl = ws.cell(rr, 1).value
                            if lbl is not None:
                                lbl_s = str(lbl).strip()
                                # Stop if next block header
                                if (
                                    not any(lbl_s.startswith(p) for p in ("Y22", "Y23", "Y24", "Y25", "Y26", "Lenovo", "CSOT"))
                                    and any(k in lbl_s.upper() for k in ("IFIR", "RA"))
                                ):
                                    break
                                block["rows"][lbl_s] = rr
                                vals = [safe_float(ws.cell(rr, c).value) for c in range(2, 14)]
                                for yk in ("y24", "y25", "y26"):
                                    yp = yk.upper()
                                    if lbl_s == f"{yp} Volume":
                                        block[yk]["vol"] = vals
                                    elif lbl_s == f"{yp} failed Qty":
                                        block[yk]["claim"] = vals
                                    elif lbl_s == f"{yp} DPPM":
                                        block[yk]["dppm"] = vals
                                if lbl_s in ("Y26 target", "Lenovo Target"):
                                    t = next((v for v in vals if v is not None), None)
                                    if t is not None:
                                        block["excel_target"] = t
                                elif lbl_s == "Y25 target" and block["excel_target"] is None:
                                    t = next((v for v in vals if v is not None), None)
                                    if t is not None:
                                        block["excel_target"] = t
                            rr += 1
                        # Recompute DPPM cleanly from vol & claim where possible
                        for yk in ("y24", "y25", "y26"):
                            for i in range(12):
                                v = block[yk]["vol"][i]
                                cl = block[yk]["claim"][i]
                                if v is not None and cl is not None and v > 0:
                                    block[yk]["dppm"][i] = calc_dppm(cl, v)
                                elif v == 0:
                                    block[yk]["dppm"][i] = None
                        blocks[canonical] = block
                        r = rr - 1
            r += 1
    return blocks


def map_block_title_to_key(title: str, kind: str) -> Optional[str]:
    t = " ".join(title.strip().split())
    tu = t.upper()
    if "CHROMEBOOK" in tu:
        return None
    if kind == "MIX":
        if tu == "MIX IFIR":
            return "MIX|IFIR"
        if tu == "MIX RA":
            return "MIX|RA"
        if tu == "LTPS MIX IFIR":
            return "LTPS_MIX|IFIR"
        if tu == "LTPS MIX RA":
            return "LTPS_MIX|RA"
        if tu == "A-SI MIX IFIR":
            return "a-Si_MIX|IFIR"
        if tu == "A-SI MIX RA":
            return "a-Si_MIX|RA"
        if tu == "OXIDE MIX IFIR":
            return "Oxide_MIX|IFIR"
        if tu == "OXIDE MIX RA":
            return "Oxide_MIX|RA"
        if tu == "OLED MIX IFIR":
            return "OLED_MIX|IFIR"
        if tu == "OLED MIX RA":
            return "OLED_MIX|RA"
        return None

    tech, metric = kind.split("_", 1)
    seg = None
    for k, v in SHEET_LABEL_TO_SEG.items():
        if re.search(rf"\b{k}\b", tu):
            seg = v
            break
    geo = "PRC" if re.search(r"\bPRC\b", tu) else ("ROW" if re.search(r"\bROW\b", tu) else None)
    if seg and geo:
        return f"{tech}|{metric}|{seg}|{geo}"
    return None


def get_target_for_key(key: str, targets_cfg: Dict[str, Any]) -> Optional[float]:
    parts = key.split("|")
    if parts[0] in ("IJP OLED", "IJP OLED_MIX"):
        return None  # No IJP target supplied. Do not inherit LCD or OLED targets.
    if parts[0] in ("MIX", "LTPS_MIX", "a-Si_MIX", "OLED_MIX"):
        return float(targets_cfg["MIX"][parts[1]])
    if parts[0] == "Oxide_MIX":
        return float(targets_cfg["Oxide_MIX"][parts[1]])
    if len(parts) == 4:
        tech, metric, seg, geo = parts
        bucket = "OLED" if tech == "OLED" else "LCD"
        return float(targets_cfg[bucket][metric][seg][geo])
    return None


def make_empty_block(key: str, target: Optional[float]) -> Dict[str, Any]:
    parts = key.split("|")
    metric = parts[1]
    return {
        "key": key,
        "title": key.replace("|", " "),
        "sheet": None,
        "header_row": None,
        "metric": metric,
        "months": IFIR_MONTHS if metric == "IFIR" else RA_MONTHS,
        "rows": {},
        "y24": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
        "y25": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
        "y26": {"vol": [None] * 12, "claim": [None] * 12, "dppm": [None] * 12},
        "excel_target": target,
    }


def compute_kpi_stats(block: Dict[str, Any], target: Optional[float], fixed_idx: Optional[int]) -> Dict[str, Any]:
    y26_v = block["y26"]["vol"]
    y26_c = block["y26"]["claim"]
    y25_v = block["y25"]["vol"]
    y25_c = block["y25"]["claim"]

    # Determine active indices in Y26 up to fixed_idx (or last non-null)
    valid_indices = [i for i in range(12) if y26_v[i] is not None and y26_v[i] > 0]
    if fixed_idx is not None:
        valid_indices = [i for i in valid_indices if i <= fixed_idx]

    ytd_vol = sum(y26_v[i] for i in valid_indices) if valid_indices else 0.0
    ytd_claim = sum((y26_c[i] or 0.0) for i in valid_indices) if valid_indices else 0.0
    ytd_dppm = calc_dppm(ytd_claim, ytd_vol)

    # Compare full periods from Jan (IFIR) or Apr (RA) to the same fixed cutoff.
    # A rebuilt empty slice is known to be empty. A missing baseline is unknown.
    end = fixed_idx if fixed_idx is not None else max(valid_indices, default=-1)
    window = range(end + 1)
    y25_same_dppm = None
    if valid_indices and all(
        y25_v[i] is not None and y25_c[i] is not None
        and (i in block.get("rebuilt", ()) or (y26_v[i] is not None and y26_c[i] is not None))
        for i in window
    ):
        y25_same_dppm = calc_dppm(sum(y25_c[i] for i in window), sum(y25_v[i] for i in window))

    # YTY: positive = improvement (DPPM decreased), negative = deterioration (DPPM increased)
    yty_pct: Optional[float] = None
    if y25_same_dppm is not None and y25_same_dppm > 0 and ytd_dppm is not None:
        yty_pct = round((y25_same_dppm - ytd_dppm) / y25_same_dppm, 4)

    # Latest fixed month stats
    use_idx = fixed_idx if (fixed_idx is not None and y26_v[fixed_idx] is not None) else (valid_indices[-1] if valid_indices else None)
    fixed_vol = y26_v[use_idx] if use_idx is not None else None
    fixed_claim = y26_c[use_idx] if use_idx is not None else None
    fixed_dppm = calc_dppm(fixed_claim, fixed_vol)
    fixed_month_label = block["months"][use_idx] if use_idx is not None else None

    # MoM vs previous month
    mom_pct: Optional[float] = None
    if use_idx is not None and use_idx > 0 and fixed_dppm is not None:
        prev_dppm = calc_dppm(y26_c[use_idx - 1], y26_v[use_idx - 1])
        if prev_dppm is not None and prev_dppm > 0:
            mom_pct = round((prev_dppm - fixed_dppm) / prev_dppm, 4)

    status = "NO_TARGET" if fixed_dppm is not None else "NO_DATA"
    if fixed_dppm is not None and target is not None:
        status = "PASS" if fixed_dppm <= target else "FAIL"
    ytd_status = "NO_TARGET" if ytd_dppm is not None else "NO_DATA"
    if ytd_dppm is not None and target is not None:
        ytd_status = "PASS" if ytd_dppm <= target else "FAIL"

    return {
        "target": target,
        "ytd_vol": round(ytd_vol, 2) if valid_indices else None,
        "ytd_claim": round(ytd_claim, 2) if valid_indices else None,
        "ytd_dppm": ytd_dppm,
        "y25_same_dppm": y25_same_dppm,
        "yty_pct": yty_pct,
        "fixed_idx": use_idx,
        "fixed_month_name": fixed_month_label,
        "fixed_vol": round(fixed_vol, 2) if fixed_vol is not None else None,
        "fixed_claim": round(fixed_claim, 2) if fixed_claim is not None else None,
        "fixed_dppm": fixed_dppm,
        "mom_pct": mom_pct,
        "status": status,
        "ytd_status": ytd_status,
        "months_closed": len(valid_indices),
    }


def parse_internal_benchmark(wb_val: openpyxl.Workbook) -> List[Dict[str, Any]]:
    if "内规" not in wb_val.sheetnames:
        return []
    ws = wb_val["内规"]
    out = []
    for r in range(2, 6):
        cust = ws.cell(r, 2).value
        if not cust:
            continue
        out.append({
            "bu": str(ws.cell(r, 1).value or "NB"),
            "item": str(cust).strip(),
            "y25_csot": ws.cell(r, 3).value,
            "y26_csot_target": ws.cell(r, 4).value,
            "y26_csot_est": ws.cell(r, 5).value,
            "y27_csot_target": ws.cell(r, 6).value,
            "y26_best_competitor": ws.cell(r, 7).value,
            "y26_best_competitor_est": ws.cell(r, 8).value,
        })
    return out


PN_ATTR_FIELDS = [
    "PN_Type",
    "CSOT_Model",
    "CSOT_Family",
    "Size_Inch",
    "Resolution",
    "Resolution_Group",
    "Resolution_Conflict",
    "Tech",
    "Match_Source",
    "Part_Desc",
    "Notes",
]


def load_pn_attributes(
    root_dir: Path,
    cfg: Dict[str, Any],
    dfs: List[pd.DataFrame],
) -> Tuple[Dict[str, Dict[str, str]], Dict[str, Any]]:
    """
    Load per-PN panel attributes required by the SPEC section 3 drilldown contract
    (pn_type / csot_model / csot_family / size_inch / resolution).

    Source of truth is config/pn_csot_mapping.csv (built by src/build_pn_mapping.py,
    MANUAL rows preserved). PNs present in rawdata but missing from the CSV are parsed
    on the fly with the same rules (most frequent Part_Desc); the CSV is never written here.
    """
    map_rel = cfg["paths"].get("pn_mapping_csv", "config/pn_csot_mapping.csv")
    csv_path = root_dir / map_rel
    attrs: Dict[str, Dict[str, str]] = {}
    csv_loaded = 0
    if csv_path.exists():
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                pn = (row.get("PN") or "").strip()
                if not pn:
                    continue
                attrs[pn] = {k: (row.get(k) or "").strip() for k in PN_ATTR_FIELDS}
                csv_loaded += 1

    fallback: List[str] = []
    frames = [d[["PN_clean", "Part_Desc"]] for d in dfs if d is not None and not d.empty]
    if frames:
        combined = pd.concat(frames, ignore_index=True)
        for pn, g in combined.groupby("PN_clean", dropna=False):
            pn_s = str(pn).strip()
            if not pn_s or pn_s in attrs:
                continue
            desc = str(g["Part_Desc"].value_counts().index[0])
            parsed = parse_pn_attributes(pn_s, desc, cfg)
            rec = {k: str(parsed.get(k, "") or "").strip() for k in PN_ATTR_FIELDS}
            rec["Part_Desc"] = desc
            attrs[pn_s] = rec
            fallback.append(pn_s)

    info = {
        "csv": map_rel,
        "csv_loaded": csv_loaded,
        "fallback_parsed": sorted(fallback),
    }
    return attrs, info


def _pick_attr(pn_attrs: Dict[str, Dict[str, str]], pns: List[str], field: str) -> str:
    """Most frequent non-empty attribute across the PNs of one CSOT model (deterministic)."""
    vals = [(pn_attrs.get(p) or {}).get(field, "") for p in pns]
    vals = [v for v in vals if v]
    if not vals:
        return ""
    return sorted(set(vals), key=lambda v: (-vals.count(v), v))[0]


def build_csot_model_drilldown(
    df_nb: pd.DataFrame,
    denom_col: str,
    pn_attrs: Dict[str, Dict[str, str]],
) -> List[Dict[str, Any]]:
    """
    Aggregate PN rows to CSOT panel-model level (SPEC section 3 drilldown.*_csot_model).
    Only classified techs (LTPS / a-Si / Oxide / OLED / IJP OLED) carrying a known CSOT model code are
    aggregated; UNCLASSIFIED PNs and legacy PNs without a model code are never merged in.
    """
    valid = df_nb[df_nb["Tech"].isin(ALL_TECHS)].copy()
    if valid.empty:
        return []
    valid["_model"] = valid["PN_clean"].map(lambda x: (pn_attrs.get(str(x).strip()) or {}).get("CSOT_Model", ""))
    valid["_pn_type"] = valid["PN_clean"].map(lambda x: (pn_attrs.get(str(x).strip()) or {}).get("PN_Type", ""))
    sub = valid[valid["_model"] != ""]

    out: List[Dict[str, Any]] = []
    for model, g in sub.groupby("_model", dropna=False):
        claim = float(g["Claim#"].sum())
        denom = float(g[denom_col].sum())
        main_claim = float(g.loc[g["_pn_type"] == "MAIN", "Claim#"].sum())
        fru_claim = float(g.loc[g["_pn_type"] == "FRU", "Claim#"].sum())
        pns = sorted({str(x).strip() for x in g["PN_clean"].unique()})
        out.append({
            "csot_model": str(model),
            "csot_family": _pick_attr(pn_attrs, pns, "CSOT_Family"),
            "resolution": _pick_attr(pn_attrs, pns, "Resolution"),
            "resolution_group": _pick_attr(pn_attrs, pns, "Resolution_Group"),
            "size_inch": _pick_attr(pn_attrs, pns, "Size_Inch"),
            "pn_count": len(pns),
            "pns": pns,
            "main_claim": int(round(main_claim)),
            "fru_claim": int(round(fru_claim)),
            "claim": int(round(claim)),
            "denom": int(round(denom)),
            "dppm": calc_dppm(claim, denom),
        })
    # Fully deterministic order (claim desc, denom desc, model asc) so reruns are byte-stable
    out.sort(key=lambda x: (-x["claim"], -x["denom"], x["csot_model"]))
    return out


def build_resolution_conflicts(
    pn_attrs: Dict[str, Dict[str, str]],
    metric_dfs: List[Tuple[str, pd.DataFrame]],
) -> List[Dict[str, Any]]:
    """
    Surface PNs whose code-derived resolution disagrees with the Part_Desc text
    (SPEC section 3 quality_guard.resolution_conflicts).
    """
    present: Dict[str, List[str]] = {}
    for metric, df in metric_dfs:
        for pn in df["PN_clean"].dropna().unique():
            pn_s = str(pn).strip()
            if not pn_s:
                continue
            metrics = present.setdefault(pn_s, [])
            if metric not in metrics:
                metrics.append(metric)

    out: List[Dict[str, Any]] = []
    for pn in sorted(present):
        a = pn_attrs.get(pn) or {}
        conflict = a.get("Resolution_Conflict", "")
        if not conflict:
            continue
        out.append({
            "pn": pn,
            "csot_model": a.get("CSOT_Model", ""),
            "tech": a.get("Tech", ""),
            "resolution": a.get("Resolution", ""),
            "conflict": conflict,
            "match_source": a.get("Match_Source", ""),
            "part_desc": a.get("Part_Desc", ""),
            "metrics": present[pn],
        })
    return out

def build_pn_drilldown(
    df_nb: pd.DataFrame,
    metric: str,
    denom_col: str,
    targets_cfg: Dict[str, Any],
    pn_attrs: Dict[str, Dict[str, str]],
) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    rows_out: List[Dict[str, Any]] = []
    top_offenders: Dict[str, List[Dict[str, Any]]] = {}

    valid = df_nb[df_nb["Tech"].isin(ALL_TECHS)].copy()
    # Group by tech, segment, geo2, pn, part_desc
    grp_cols = ["Tech", "SEGMENT2", "GEO2", "PN_clean", "Part_Desc"]
    for keys, g in valid.groupby(grp_cols, dropna=False):
        tech, seg, geo, pn, desc = keys
        claim = float(g["Claim#"].sum())
        denom = float(g[denom_col].sum())
        overclaim = float(g["Overclaim#"].sum()) if "Overclaim#" in g.columns else 0.0
        # Identify primary model, series, plant driving claims (or volume if claim==0)
        weight_col = "Claim#" if claim > 0 else denom_col
        # kind="stable": groupby 已按名称升序，稳定排序让并列项固定按名称升序兜底（重跑可复现）
        by_model = g.groupby("MODEL", dropna=False)[weight_col].sum().sort_values(ascending=False, kind="stable")
        top_model = str(by_model.index[0]) if len(by_model) else ""
        by_series = g.groupby("SERIES", dropna=False)[weight_col].sum().sort_values(ascending=False, kind="stable")
        top_series = str(by_series.index[0]) if len(by_series) else ""
        by_plant = g.groupby("PLANT", dropna=False)[weight_col].sum().sort_values(ascending=False, kind="stable")
        top_plant = str(by_plant.index[0]) if len(by_plant) else ""

        tgt = get_target_for_key(f"{tech}|{metric}|{seg}|{geo}", targets_cfg)
        dppm = calc_dppm(claim, denom)
        attr = pn_attrs.get(str(pn).strip()) or {}
        rows_out.append({
            "metric": metric,
            "tech": str(tech),
            "segment": str(seg),
            "geo2": str(geo),
            "pn": str(pn),
            "pn_type": attr.get("PN_Type", ""),
            "csot_model": attr.get("CSOT_Model", ""),
            "csot_family": attr.get("CSOT_Family", ""),
            "size_inch": attr.get("Size_Inch", ""),
            "resolution": attr.get("Resolution", ""),
            "resolution_group": attr.get("Resolution_Group", ""),
            "part_desc": str(desc),
            "top_model": top_model,
            "top_series": top_series,
            "top_plant": top_plant,
            "claim": round(claim, 2),
            "denom": round(denom, 2),
            "dppm": dppm,
            "overclaim": round(overclaim, 2),
            "target": tgt,
            "exceeds_target": bool(dppm is not None and tgt is not None and tgt > 0 and dppm > tgt),
        })

    rows_out.sort(key=lambda x: (x["claim"], x["dppm"] or 0), reverse=True)

    # Compute exact (PN, MODEL) top offenders per slice for both individual techs and LCD aggregate
    for scope in ["LCD"] + ALL_TECHS:
        sub_scope = valid[valid["Tech"].isin(LCD_TECHS)] if scope == "LCD" else valid[valid["Tech"] == scope]
        for seg in SEGMENTS:
            for geo in GEOS:
                sl = sub_scope[(sub_scope["SEGMENT2"] == seg) & (sub_scope["GEO2"] == geo)]
                key = f"{scope}|{metric}|{seg}|{geo}"
                if sl.empty:
                    top_offenders[key] = []
                    continue
                pm = (
                    sl.groupby(["PN_clean", "Part_Desc", "MODEL", "SERIES"], dropna=False)
                    .agg(claim=("Claim#", "sum"), denom=(denom_col, "sum"))
                    .reset_index()
                )
                pm = pm[pm["claim"] > 0].copy()
                pm["dppm"] = pm.apply(lambda r: calc_dppm(r["claim"], r["denom"]), axis=1)
                pm = pm.sort_values(by=["claim", "denom"], ascending=[False, True], kind="stable").head(5)
                top_offenders[key] = [
                    {
                        "pn": str(r["PN_clean"]),
                        "part_desc": str(r["Part_Desc"]),
                        "model": str(r["MODEL"]),
                        "series": str(r["SERIES"]),
                        "claim": int(round(r["claim"])),
                        "denom": int(round(r["denom"])),
                        "dppm": safe_float(r["dppm"]),
                    }
                    for _, r in pm.iterrows()
                ]
    return rows_out, top_offenders


def build_dim_summary(df_nb: pd.DataFrame, dim_col: str, denom_col: str) -> List[Dict[str, Any]]:
    sub = df_nb[df_nb["Tech"].isin(LCD_TECHS)].copy()
    g = (
        sub.groupby(dim_col, dropna=False)
        .agg(claim=("Claim#", "sum"), denom=(denom_col, "sum"), pns=("PN_clean", "nunique"))
        .reset_index()
    )
    g["dppm"] = g.apply(lambda r: calc_dppm(r["claim"], r["denom"]), axis=1)
    g = g.sort_values(by=["claim", "denom"], ascending=[False, False], kind="stable")
    return [
        {
            "name": str(r[dim_col]),
            "claim": int(round(r["claim"])),
            "denom": int(round(r["denom"])),
            "dppm": safe_float(r["dppm"]),
            "pns": int(r["pns"]),
        }
        for _, r in g.iterrows()
    ]


def apply_approved_history(
    path: Path, report_month: str, blocks: Dict[str, Dict[str, Any]]
) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """Carry earlier decisions into history. This month's rows still need a fresh comparison."""
    current = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = sorted(csv.DictReader(f), key=lambda r: r["report_month"])
    for row in rows:
        source, key, month = row["report_month"], row["key"], row["month"]
        if source > report_month:
            continue
        identity = (source, key, month)
        if identity in seen:
            raise ValueError(f"Duplicate approved correction: {identity}")
        seen.add(identity)
        old = (int(row["old_vol"]), int(row["old_claim"]))
        new = (int(row["new_vol"]), int(row["new_claim"]))
        approved_on = dt.date.fromisoformat(row["approved_on"]).isoformat()
        if source == report_month:
            current[key, month] = dict(old=old, new=new, approved_on=approved_on)
            continue

        # Load before MIX and YTD are calculated. Never change the original workbook.
        block = blocks[key]
        year, idx = month_str_to_idx(month, block["metric"])
        series = block[f"y{year:02d}"]
        existing = (series["vol"][idx], series["claim"][idx])
        if existing not in (old, new):
            raise ValueError(f"Conflicting historical values for {key} {month}: {existing}")
        series["vol"][idx], series["claim"][idx] = new
        series["dppm"][idx] = calc_dppm(new[1], new[0])
    return current


def load_fixed_history(root, cfg, report_month, cutoffs, blocks):
    """Replace each covered Y26 region/month once, before calculating any MIX series."""
    with (root / cfg["paths"]["history_csv"]).open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    # Subsequent months also need the PRC portion of the previous report's IFIR.
    raw_dir = root / cfg["paths"]["rawdata_dir"]
    for metric in ("IFIR", "RA"):
        files = {}
        for path in sorted(raw_dir.glob(f"{metric}_*.csv")):
            match = re.search(r"_(\d{6})_", path.name)
            if match and max(cfg["history_sources"]) < match[1] < report_month:
                files[match[1]] = path
        for source, path in files.items():
            records.extend(aggregate_export(path, source, metric))

    totals = defaultdict(lambda: [0, 0])
    excluded = defaultdict(lambda: [0, 0])
    sources = {}
    seen = set()
    for row in records:
        metric, month, geo = row["metric"], row["month"], row["geo"]
        source, seg = row["source_report"], row["segment"]
        if source >= report_month or month >= cutoffs[metric, geo]:
            continue
        year, _ = month_str_to_idx(month, metric)
        if year != 26:
            continue
        group = (metric, month, geo)
        if seg not in SEGMENTS or sources.setdefault(group, source) != source:
            raise ValueError(f"Invalid segment or overlapping history: {group}, {source}, {seg}")
        identity = (group, seg, row["pn"], row["part_desc"])
        if identity in seen:
            raise ValueError(f"Duplicate historical PN group: {identity}")
        seen.add(identity)
        tech, _ = classify_panel_tech(row["pn"], row["part_desc"], cfg)
        if tech in ALL_TECHS:
            pair = totals[group, seg, tech]
        else:
            pair = excluded[metric, row["pn"], tech]
        pair[0] += int(row["denom"])
        pair[1] += int(row["claim"])

    for group in sources:
        metric, month, geo = group
        idx = month_str_to_idx(month, metric)[1]
        for seg in SEGMENTS:
            for tech in ALL_TECHS + ["LCD"]:
                scope = LCD_TECHS if tech == "LCD" else [tech]
                v, c = map(sum, zip(*(totals[group, seg, t] for t in scope)))
                block = blocks[f"{tech}|{metric}|{seg}|{geo}"]
                set_month(block, idx, v, c)
    exclusions = [dict(metric=m, pn=pn, tech=t, denom=v, claim=c)
                  for (m, pn, t), (v, c) in sorted(excluded.items())]
    return sources, exclusions


def set_month(block, idx, vol, claim):
    # Empty historical slices must also clear any stale template cells on export.
    series = block["y26"]
    series["vol"][idx] = round(vol, 2) if vol or claim else None
    series["claim"][idx] = round(claim, 2) if vol or claim else None
    series["dppm"][idx] = calc_dppm(claim, vol)
    block.setdefault("rebuilt", set()).add(idx)


def counts(block, idx):
    series = block["y26"]
    return (series["vol"][idx] or 0, series["claim"][idx] or 0)


def mix_key(tech, metric):
    return f"MIX|{metric}" if tech == "LCD" else f"{tech}_MIX|{metric}"


def rebuild_mix(blocks, metric, month, idx, update_current):
    """Reconcile quantities, never averages of rates, through both aggregation paths."""
    def read(tech, seg, geo):
        return counts(blocks[f"{tech}|{metric}|{seg}|{geo}"], idx)

    for seg in SEGMENTS:
        for geo in GEOS:
            tech_sum = tuple(map(sum, zip(*(read(t, seg, geo) for t in LCD_TECHS))))
            if read("LCD", seg, geo) != tech_sum:
                raise ValueError(f"LCD imbalance: {metric} {month} {seg} {geo}")

    for tech in ["LCD"] + ALL_TECHS:
        key = mix_key(tech, metric)
        parts = [read(tech, seg, geo) for seg in SEGMENTS for geo in GEOS]
        vol, claim = map(sum, zip(*parts))
        if update_current:
            update_current(key, month, metric, vol, claim)
        else:
            set_month(blocks[key], idx, vol, claim)

    lcd = counts(blocks[mix_key("LCD", metric)], idx)
    tech_mix = [counts(blocks[mix_key(t, metric)], idx) for t in LCD_TECHS]
    tech_sum = tuple(map(sum, zip(*tech_mix)))
    if lcd != tech_sum:
        raise ValueError(f"MIX imbalance: {metric} {month}")
    return lcd, tech_sum


def write_monthly_balance(wb, balances, blocks):
    """Expose the fixed-month checks and the OLED rows absent from the template."""
    sheet = wb.create_sheet("Monthly_Balance")
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "C3"
    headers = ["指标", "固定月", "PRC 来源月", "ROW 来源月", "LCD 分母", "三技术分母", "分母差",
               "LCD 索赔", "三技术索赔", "索赔差", "LCD DPPM"]
    widths = [12, 15, 17, 17, 17, 17, 13, 15, 17, 13, 16]
    sections = {1: "来源", 5: "LCD 汇总核对"}
    for tech in OLED_TECHS:
        sections[len(headers) + 1] = f"{tech} 单列"
        headers.extend(["PRC 分母", "PRC 索赔", "ROW 分母", "ROW 索赔", "合计分母", "合计索赔", f"{tech} DPPM"])
        widths.extend([20, 14, 15, 14, 15, 14, 21])
    for col, (header, width) in enumerate(zip(headers, widths), 1):
        sheet.column_dimensions[openpyxl.utils.get_column_letter(col)].width = width
        color = "1E3A5F" if col < 5 else "195B68" if col < 12 else "44546A" if col < 19 else "55467D"
        for i, title in enumerate((sections.get(col), header), 1):
            cell = sheet.cell(i, col, title)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor=color)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            sheet.row_dimensions[i].height = 22
    for i, item in enumerate(balances, 3):
        metric, month = item["metric"], item["month"]
        idx = month_str_to_idx(month, metric)[1]
        row = [metric, month, item["sources"]["PRC"], item["sources"]["ROW"],
               item["vol"], item["tech_vol"], f"=E{i}-F{i}", item["claim"], item["tech_claim"],
               f"=H{i}-I{i}", item["dppm"]]
        for tech in OLED_TECHS:
            v1, c1, v2, c2, vol, claim = (
                f"{openpyxl.utils.get_column_letter(len(row) + j)}{i}" for j in range(1, 7)
            )
            row.extend(sum(counts(blocks[f"{tech}|{metric}|{s}|{geo}"], idx)[k] for s in SEGMENTS)
                       for geo in GEOS for k in (0, 1))
            row.extend([f"={v1}+{v2}", f"={c1}+{c2}", f'=IF({vol}>0,{claim}/{vol}*1000000,"")'])
        sheet.append(row)
        sheet.row_dimensions[i].height = 19
        for cell in sheet[i]:
            if cell.column > 4:
                cell.number_format = "#,##0.00" if cell.column in (11, 18, 25) else "#,##0"
            if i % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F1F5F9")
    sheet.auto_filter.ref = f"A2:Y{len(balances) + 2}"
    sheet.cell(len(balances) + 4, 1, "分母采用 IFIR 出货量或 RA 的 MM。三技术为 LTPS、a-Si 和 Oxide。差额均按 LCD 减去三技术合计计算。")


def write_same_period_yty(ws, block):
    """Update only template comparisons of Y26 with Y25. Keep prior-year totals."""
    rows = block["rows"]
    dppm_row = rows.get("Y26 DPPM")
    if not dppm_row or not block.get("rebuilt"):
        return
    cell = ws.cell(dppm_row + 1, 14)
    if cell.data_type != "f" or not re.search(rf"-N{dppm_row}\b", cell.value):
        return
    months = max(block["rebuilt"]) + 1
    last = openpyxl.utils.get_column_letter(months + 1)

    def span(label):
        row = rows[label]
        return f"B{row}:{last}{row}"

    def rate(year):
        claims, volume = span(f"{year} failed Qty"), span(f"{year} Volume")
        return f"ROUND(SUM({claims})/SUM({volume})*1000000,2)"

    count = f'COUNT({span("Y25 Volume")},{span("Y25 failed Qty")})'
    cell.value = (f'=IFERROR(IF({count}={2 * months},'
                  f'ROUND(1-{rate("Y26")}/{rate("Y25")},4),""),"")')


def write_updated_excel(
    template_path: Path,
    out_path: Path,
    blocks: Dict[str, Dict[str, Any]],
    summary_tables: Dict[str, Any],
    audit_diffs: List[Dict[str, Any]],
    report_month: str,
    balances: List[Dict[str, Any]],
) -> None:
    shutil.copy2(template_path, out_path)
    wb = openpyxl.load_workbook(out_path)

    # Update Y26 vol & claim cells in existing blocks where row mapping exists
    for key, b in blocks.items():
        sname = b.get("sheet")
        if not sname or sname not in wb.sheetnames:
            continue
        ws = wb[sname]
        rows = b.get("rows", {})
        vol_r = rows.get("Y26 Volume")
        clm_r = rows.get("Y26 failed Qty")
        dppm_r = rows.get("Y26 DPPM")
        if vol_r and clm_r:
            for idx in range(12):
                v = b["y26"]["vol"][idx]
                c = b["y26"]["claim"][idx]
                col = idx + 2
                col_l = openpyxl.utils.get_column_letter(col)
                if idx in b.get("rebuilt", ()) and (v is None or v <= 0):
                    ws.cell(vol_r, col).value = v
                    ws.cell(clm_r, col).value = c
                    if dppm_r:
                        ws.cell(dppm_r, col).value = None
                    continue
                if v is not None:
                    ws.cell(vol_r, col).value = round(v)
                if c is not None:
                    ws.cell(clm_r, col).value = round(c)
                if dppm_r and v is not None and v > 0:
                    ws.cell(dppm_r, col).value = f"={col_l}{clm_r}/{col_l}{vol_r}*1000000"
            write_same_period_yty(ws, b)

    # Update 'for PPT' sheet values directly for crisp reference
    if "for PPT" in wb.sheetnames:
        ws_ppt = wb["for PPT"]
        seg_col_start = {"CONSUMER": 2, "COMMERCIAL": 8, "SMB": 14}
        cols_order = ["PRC_IFIR", "ROW_IFIR", "PRC_RA", "ROW_RA"]
        for seg, c0 in seg_col_start.items():
            for offset, ck in enumerate(cols_order):
                cell_data = summary_tables[seg][ck]
                c = c0 + offset
                ws_ppt.cell(3, c).value = round(cell_data["target"]) if cell_data["target"] is not None else None
                ws_ppt.cell(4, c).value = round(cell_data["ytd_dppm"], 2) if cell_data["ytd_dppm"] is not None else None
                ws_ppt.cell(5, c).value = round(cell_data["fixed_dppm"]) if cell_data["fixed_dppm"] is not None else None
                ws_ppt.cell(6, c).value = cell_data["yty_pct"]

    write_monthly_balance(wb, balances, blocks)

    # Add/replace Audit_Summary sheet
    if "Audit_Summary" in wb.sheetnames:
        del wb["Audit_Summary"]
    ws_aud = wb.create_sheet("Audit_Summary")
    headers = [
        "Report_Month", "Slice_Key", "Fixed_Month",
        "Old_Excel_Vol", "New_Raw_Vol", "Vol_Diff",
        "Old_Excel_Claim", "New_Raw_Claim", "Claim_Diff",
        "Old_Excel_DPPM", "New_Raw_DPPM", "Audit_Status", "新值采纳日期",
        "复核状态", "上次确认 DPPM", "上次分母", "上次索赔", "上次确认日期",
    ]
    ws_aud.append(headers)
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(color="FFFFFF", bold=True)
    for col_i in range(1, len(headers) + 1):
        cell = ws_aud.cell(1, col_i)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center")

    warn_fill = PatternFill("solid", fgColor="FEF3C7")
    ok_fill = PatternFill("solid", fgColor="DCFCE7")
    for item in audit_diffs:
        approved_on = item.get("approved_on")
        previous = item.get("previous_approval", {})
        review = ""
        if item["status"] == "CORRECTED_FROM_RAW":
            review = "已采纳新值" if approved_on else "待复核"
        ws_aud.append([
            report_month,
            item["key"],
            item["month"],
            item["old_vol"],
            item["new_vol"],
            item["vol_diff"],
            item["old_claim"],
            item["new_claim"],
            item["claim_diff"],
            item["old_dppm"],
            item["new_dppm"],
            item["status"],
            dt.date.fromisoformat(approved_on) if approved_on else None,
            review, previous.get("dppm"), previous.get("vol"), previous.get("claim"),
            dt.date.fromisoformat(previous["approved_on"]) if previous else None,
        ])
        r_idx = ws_aud.max_row
        fill = ok_fill if item["status"] == "EXACT_MATCH" or approved_on else warn_fill
        ws_aud.cell(r_idx, 12).fill = fill
        if approved_on:
            ws_aud.cell(r_idx, 13).number_format = "yyyy-mm-dd"
        if review:
            ws_aud.cell(r_idx, 14).fill = fill
        if previous:
            ws_aud.cell(r_idx, 18).number_format = "yyyy-mm-dd"
            for col in (11, 15):
                ws_aud.cell(r_idx, col).number_format = "0.00"

    ws_aud.auto_filter.ref = ws_aud.dimensions
    ws_aud.freeze_panes = "D2"
    for col_i, w in enumerate([20, 36, 18, 20, 20, 15, 23, 23, 16, 23, 23, 30, 19, 16, 21, 16, 16, 19], 1):
        ws_aud.column_dimensions[openpyxl.utils.get_column_letter(col_i)].width = w

    wb.save(out_path)


def run_etl(root_dir: Path, report_month: Optional[str] = None) -> Dict[str, Any]:
    cfg_path = root_dir / "config" / "rules.yaml"
    with open(cfg_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    raw_dir = root_dir / cfg["paths"]["rawdata_dir"]
    excel_tpl = root_dir / cfg["paths"]["excel_template"]
    proc_dir = root_dir / cfg["paths"]["processed_dir"]
    out_dir = root_dir / cfg["paths"]["output_dir"]
    proc_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    ym, ifir_path, ra_path = find_rawdata_files(raw_dir, report_month)

    df_ifir = pd.read_csv(ifir_path, low_memory=False)
    df_ra = pd.read_csv(ra_path, low_memory=False)

    # Drop provisional data before both the fixed-month selection and aggregation.
    df_ifir = df_ifir[df_ifir["MARK"] == "Fixed"].copy()
    df_ra = df_ra[df_ra["MARK"] == "Fixed"].copy()
    # Extract fixed months directly from CSV data
    ifir_prc_m = str(df_ifir[df_ifir["GEO2"] == "PRC"]["DELIVERY_MONTH"].dropna().iloc[0])
    ifir_row_m = str(df_ifir[df_ifir["GEO2"] == "ROW"]["DELIVERY_MONTH"].dropna().iloc[0])
    ra_prc_m = str(df_ra[df_ra["GEO2"] == "PRC"]["Claim_Month"].dropna().iloc[0])
    ra_row_m = str(df_ra[df_ra["GEO2"] == "ROW"]["Claim_Month"].dropna().iloc[0])
    ifir_mix_m = min(ifir_prc_m, ifir_row_m)
    ra_mix_m = min(ra_prc_m, ra_row_m)

    # Clean & classify
    exclude_bus = set(cfg.get("exclude_bu", ["CHROMEBOOK"]))
    for df in (df_ifir, df_ra):
        df["PN_clean"] = df["PN"].astype(str).str.strip()
        classified = [classify_panel_tech(p, d, cfg) for p, d in zip(df["PN_clean"], df["Part_Desc"])]
        df["Tech"] = [x[0] for x in classified]
        df["Tech_Rule"] = [x[1] for x in classified]

    # Panel attributes for the SPEC drilldown contract (pn_type / csot_model / ...)
    pn_attrs, pn_map_info = load_pn_attributes(root_dir, cfg, [df_ifir, df_ra])

    ifir_cb = df_ifir[df_ifir["BU"].isin(exclude_bus)].copy()
    ra_cb = df_ra[df_ra["BU"].isin(exclude_bus)].copy()
    ifir_nb = df_ifir[df_ifir["BU"].isin(set(NB_BUS) - exclude_bus)].copy()
    ra_nb = df_ra[df_ra["BU"].isin(set(NB_BUS) - exclude_bus)].copy()

    # Load historical workbook
    wb_val = openpyxl.load_workbook(excel_tpl, data_only=True)
    blocks = parse_excel_blocks(wb_val)
    internal_benchmark = parse_internal_benchmark(wb_val)
    targets_cfg = cfg["targets"]

    # Ensure every expected slice exists in blocks
    for tech in ["LCD"] + ALL_TECHS:
        for metric in ("IFIR", "RA"):
            for seg in SEGMENTS:
                for geo in GEOS:
                    k = f"{tech}|{metric}|{seg}|{geo}"
                    if k not in blocks:
                        blocks[k] = make_empty_block(k, get_target_for_key(k, targets_cfg))
    for tech in ["LCD"] + ALL_TECHS:
        for metric in ("IFIR", "RA"):
            k = mix_key(tech, metric)
            if k not in blocks:
                blocks[k] = make_empty_block(k, get_target_for_key(k, targets_cfg))

    approved = apply_approved_history(root_dir / cfg["paths"]["approved_corrections_csv"], ym, blocks)

    cutoffs = {("IFIR", "PRC"): ifir_prc_m, ("IFIR", "ROW"): ifir_row_m,
               ("RA", "PRC"): ra_prc_m, ("RA", "ROW"): ra_row_m}
    history, history_exclusions = load_fixed_history(root_dir, cfg, ym, cutoffs, blocks)

    # Reconcile rawdata into Y26 slots & build audit_diffs
    audit_diffs: List[Dict[str, Any]] = []

    def update_slice(key: str, m_str: str, metric: str, vol: float, claim: float) -> None:
        _, idx = month_str_to_idx(m_str, metric)
        b = blocks[key]
        old_v = b["y26"]["vol"][idx]
        old_c = b["y26"]["claim"][idx]
        old_d = calc_dppm(old_c, old_v)
        new_d = calc_dppm(claim, vol)

        v_diff = round(vol - (old_v or 0.0), 2) if old_v is not None else None
        c_diff = round(claim - (old_c or 0.0), 2) if old_c is not None else None
        if old_v is None and vol == 0:
            status = "NO_DATA"
        elif old_v is None:
            status = "NEW_MONTH_ADDED"
        elif abs(vol - old_v) < 1e-6 and abs(claim - (old_c or 0.0)) < 1e-6:
            status = "EXACT_MATCH"
        else:
            status = "CORRECTED_FROM_RAW"

        if vol > 0 or (old_v is not None and old_v > 0):
            audit_diffs.append({
                "key": key,
                "month": m_str,
                "old_vol": round(old_v) if old_v is not None else None,
                "new_vol": round(vol),
                "vol_diff": round(v_diff) if v_diff is not None else None,
                "old_claim": round(old_c) if old_c is not None else None,
                "new_claim": round(claim),
                "claim_diff": round(c_diff) if c_diff is not None else None,
                "old_dppm": old_d,
                "new_dppm": new_d,
                "status": status,
            })
            decision = approved.get((key, m_str))
            if decision and status == "CORRECTED_FROM_RAW":
                if decision["old"] == (old_v, old_c) and decision["new"] == (vol, claim):
                    audit_diffs[-1]["approved_on"] = decision["approved_on"]
                else:
                    v, c = decision["new"]
                    audit_diffs[-1]["previous_approval"] = dict(
                        vol=v, claim=c, dppm=calc_dppm(c, v), approved_on=decision["approved_on"])

        set_month(b, idx, vol, claim)

    # Update individual tech slices from rawdata
    for metric, df_nb, denom_col, m_prc, m_row in [
        ("IFIR", ifir_nb, "Volume", ifir_prc_m, ifir_row_m),
        ("RA", ra_nb, "MM", ra_prc_m, ra_row_m),
    ]:
        for tech in ALL_TECHS:
            sub_t = df_nb[df_nb["Tech"] == tech]
            for seg in SEGMENTS:
                for geo in GEOS:
                    m_str = m_prc if geo == "PRC" else m_row
                    sl = sub_t[(sub_t["SEGMENT2"] == seg) & (sub_t["GEO2"] == geo)]
                    vol = float(sl[denom_col].sum())
                    clm = float(sl["Claim#"].sum())
                    update_slice(f"{tech}|{metric}|{seg}|{geo}", m_str, metric, vol, clm)

        # Update LCD = LTPS + a-Si + Oxide for each (seg, geo)
        sub_lcd = df_nb[df_nb["Tech"].isin(LCD_TECHS)]
        for seg in SEGMENTS:
            for geo in GEOS:
                m_str = m_prc if geo == "PRC" else m_row
                sl = sub_lcd[(sub_lcd["SEGMENT2"] == seg) & (sub_lcd["GEO2"] == geo)]
                vol = float(sl[denom_col].sum())
                clm = float(sl["Claim#"].sum())
                update_slice(f"LCD|{metric}|{seg}|{geo}", m_str, metric, vol, clm)

    # Rebuild only periods for which PRC and ROW are both closed. The PRC-only
    # IFIR month must not leak into MIX or be treated as a zero from ROW.
    _, ifir_mix_idx = month_str_to_idx(ifir_mix_m, "IFIR")
    _, ra_mix_idx = month_str_to_idx(ra_mix_m, "RA")
    mix_start = len(audit_diffs)
    balances = []
    for metric, last, offset in [("IFIR", ifir_mix_idx, 1), ("RA", ra_mix_idx, 4)]:
        for idx in range(last + 1):
            month = f"{2026 + (idx + offset - 1) // 12}-{(idx + offset - 1) % 12 + 1:02d}"
            sources = {geo: ym if cutoffs[metric, geo] == month else history.get((metric, month, geo))
                       for geo in GEOS}
            if not all(sources.values()):
                if ym > max(cfg["history_sources"]):
                    raise ValueError(f"Missing fixed NB source for {metric} {month}: {sources}")
                if idx != last:
                    continue
            old_v, old_c = counts(blocks[mix_key("LCD", metric)], idx)
            (v, c), (tv, tc) = rebuild_mix(blocks, metric, month, idx, update_slice if idx == last else None)
            balances.append(dict(metric=metric, month=month, sources=sources,
                                 old_vol=old_v, old_claim=old_c, vol=v, claim=c, dppm=calc_dppm(c, v),
                                 tech_vol=tv, tech_claim=tc))

    # Keep the existing IFIR/RA pairs in Audit_Summary for each technology.
    mix_order = [mix_key(t, m) for t in ["LCD"] + ALL_TECHS for m in ("IFIR", "RA")]
    audit_diffs[mix_start:] = sorted(audit_diffs[mix_start:], key=lambda r: mix_order.index(r["key"]))

    # Append the new technology after existing audit references used during review.
    audit_diffs.sort(key=lambda r: r["key"].split("|")[0] in ("IJP OLED", "IJP OLED_MIX"))

    # Compute KPI stats for every block
    _, ifir_prc_idx = month_str_to_idx(ifir_prc_m, "IFIR")
    _, ifir_row_idx = month_str_to_idx(ifir_row_m, "IFIR")
    _, ra_prc_idx = month_str_to_idx(ra_prc_m, "RA")
    _, ra_row_idx = month_str_to_idx(ra_row_m, "RA")

    series_out: Dict[str, Any] = {}
    for key, b in blocks.items():
        tgt = get_target_for_key(key, targets_cfg)
        parts = key.split("|")
        if len(parts) == 2:
            f_idx = ifir_mix_idx if parts[1] == "IFIR" else ra_mix_idx
        else:
            _, metric, _, geo = parts
            if metric == "IFIR":
                f_idx = ifir_prc_idx if geo == "PRC" else ifir_row_idx
            else:
                f_idx = ra_prc_idx if geo == "PRC" else ra_row_idx

        kpi = compute_kpi_stats(b, tgt, f_idx)
        series_out[key] = {
            "key": key,
            "title": b["title"],
            "metric": b["metric"],
            "months": b["months"],
            "target": tgt,
            "y24": b["y24"],
            "y25": b["y25"],
            "y26": b["y26"],
            "kpi": kpi,
        }

    # Build Slide 1 Summary Tables (LCD)
    summary_tables: Dict[str, Dict[str, Any]] = {}
    for seg in SEGMENTS:
        summary_tables[seg] = {
            "PRC_IFIR": series_out[f"LCD|IFIR|{seg}|PRC"]["kpi"],
            "ROW_IFIR": series_out[f"LCD|IFIR|{seg}|ROW"]["kpi"],
            "PRC_RA": series_out[f"LCD|RA|{seg}|PRC"]["kpi"],
            "ROW_RA": series_out[f"LCD|RA|{seg}|ROW"]["kpi"],
        }

    # Build Drilldowns & Top Offenders
    ifir_pn, ifir_offenders = build_pn_drilldown(ifir_nb, "IFIR", "Volume", targets_cfg, pn_attrs)
    ra_pn, ra_offenders = build_pn_drilldown(ra_nb, "RA", "MM", targets_cfg, pn_attrs)
    top_offenders = {**ifir_offenders, **ra_offenders}

    # CSOT panel-model level aggregation + resolution conflicts (SPEC section 3)
    ifir_csot_model = build_csot_model_drilldown(ifir_nb, "Volume", pn_attrs)
    ra_csot_model = build_csot_model_drilldown(ra_nb, "MM", pn_attrs)
    resolution_conflicts = build_resolution_conflicts(pn_attrs, [("IFIR", df_ifir), ("RA", df_ra)])

    # Build Plant / GEO / Region breakdown
    plant_geo = {
        "ifir_plant": build_dim_summary(ifir_nb, "PLANT", "Volume"),
        "ra_plant": build_dim_summary(ra_nb, "PLANT", "MM"),
        "ifir_geo": build_dim_summary(ifir_nb, "GEO", "Volume"),
        "ra_geo": build_dim_summary(ra_nb, "GEO", "MM"),
        "ifir_region": build_dim_summary(ifir_nb, "REGION", "Volume"),
        "ra_region": build_dim_summary(ra_nb, "REGION", "MM"),
    }

    # Build Data Quality Guard
    market_exclusions = []
    unclassified_list = []
    for metric, df_nb, denom_col in [("IFIR", ifir_nb, "Volume"), ("RA", ra_nb, "MM")]:
        excluded = df_nb[df_nb["Tech"].isin(["TOUCH", "PENDING"])]
        for (pn, tech, desc), g in excluded.groupby(["PN_clean", "Tech", "Part_Desc"], dropna=False):
            market_exclusions.append({
                "metric": metric, "pn": str(pn), "tech": tech, "part_desc": str(desc),
                "claim": int(g["Claim#"].sum()), "denom": int(g[denom_col].sum()),
            })
        unm = df_nb[df_nb["Tech"] == "UNCLASSIFIED"]
        if len(unm):
            for (pn, desc, rule), g in unm.groupby(["PN_clean", "Part_Desc", "Tech_Rule"], dropna=False):
                unclassified_list.append({
                    "metric": metric,
                    "pn": str(pn),
                    "part_desc": str(desc),
                    "rule": str(rule),
                    "claim": int(round(g["Claim#"].sum())),
                    "denom": int(round(g[denom_col].sum())),
                    "rows": int(len(g)),
                    "suggestion": suggest_tech_for_unclassified(str(desc)),
                })

    zero_denom_claims = []
    for metric, df_nb, denom_col in [("IFIR", ifir_nb, "Volume"), ("RA", ra_nb, "MM")]:
        valid = df_nb[df_nb["Tech"].isin(ALL_TECHS)]
        g_pn = valid.groupby(["PN_clean", "Part_Desc", "Tech"], dropna=False).agg(
            claim=("Claim#", "sum"), denom=(denom_col, "sum")
        ).reset_index()
        z = g_pn[(g_pn["claim"] > 0) & (g_pn["denom"] <= 0)].sort_values("claim", ascending=False, kind="stable")
        for _, r in z.iterrows():
            zero_denom_claims.append({
                "metric": metric,
                "pn": str(r["PN_clean"]),
                "part_desc": str(r["Part_Desc"]),
                "tech": str(r["Tech"]),
                "claim": int(round(r["claim"])),
                "denom": int(round(r["denom"])),
            })

    chromebook_summary = []
    for metric, df_cb, denom_col in [("IFIR", ifir_cb, "Volume"), ("RA", ra_cb, "MM")]:
        if len(df_cb):
            for (seg, geo), g in df_cb.groupby(["SEGMENT2", "GEO2"], dropna=False):
                cl = float(g["Claim#"].sum())
                dn = float(g[denom_col].sum())
                chromebook_summary.append({
                    "metric": metric,
                    "segment": str(seg),
                    "geo2": str(geo),
                    "claim": int(round(cl)),
                    "denom": int(round(dn)),
                    "dppm": calc_dppm(cl, dn),
                    "pns": int(g["PN_clean"].nunique()),
                })

    low_vol_alerts = []
    al_cfg = cfg.get("alerts", {})
    ifir_lv = float(al_cfg.get("ifir_low_volume_threshold", 500))
    ra_lv = float(al_cfg.get("ra_low_mm_threshold", 5000))
    mult = float(al_cfg.get("high_dppm_multiplier", 2.0))
    for item in ifir_pn:
        if item["claim"] > 0 and 0 < item["denom"] < ifir_lv and item["dppm"] and item["target"] and item["dppm"] > item["target"] * mult:
            low_vol_alerts.append(item)
    for item in ra_pn:
        if item["claim"] > 0 and 0 < item["denom"] < ra_lv and item["dppm"] and item["target"] and item["dppm"] > item["target"] * mult:
            low_vol_alerts.append(item)
    low_vol_alerts.sort(key=lambda x: x["dppm"] or 0, reverse=True)

    payload = {
        "meta": {
            "report_month": ym,
            "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
            "ifir_file": ifir_path.name,
            "ra_file": ra_path.name,
            "ifir_rows": int(len(df_ifir)),
            "ra_rows": int(len(df_ra)),
            "fixed_months": {
                "ifir_prc": ifir_prc_m,
                "ifir_row": ifir_row_m,
                "ifir_mix": ifir_mix_m,
                "ra_prc": ra_prc_m,
                "ra_row": ra_row_m,
                "ra_mix": ra_mix_m,
            },
            "fixed_month_labels": {
                "ifir_prc": format_month_label(ifir_prc_m),
                "ifir_row": format_month_label(ifir_row_m),
                "ifir_mix": format_month_label(ifir_mix_m),
                "ra_prc": format_month_label(ra_prc_m),
                "ra_row": format_month_label(ra_row_m),
                "ra_mix": format_month_label(ra_mix_m),
            },
            "pn_mapping": pn_map_info,
        },
        "targets": targets_cfg,
        "internal_benchmark": internal_benchmark,
        "series": series_out,
        "summary_tables": summary_tables,
        "drilldown": {
            "ifir_pn": ifir_pn,
            "ra_pn": ra_pn,
            "ifir_csot_model": ifir_csot_model,
            "ra_csot_model": ra_csot_model,
            "top_offenders": top_offenders,
        },
        "plant_geo": plant_geo,
        "quality_guard": {
            "unclassified": unclassified_list,
            "zero_denom_claims": zero_denom_claims,
            "chromebook_summary": chromebook_summary,
            "low_volume_alerts": low_vol_alerts[:30],
            "resolution_conflicts": resolution_conflicts,
            "excel_audit_diffs": audit_diffs,
            "monthly_balance": balances,
            "market_exclusions": market_exclusions,
            "history_exclusions": history_exclusions,
        },
    }

    json_path = proc_dir / f"field_data_{ym}.json"
    # Serialize before opening the destination. An invalid number must not truncate a valid snapshot.
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")

    excel_out = out_dir / f"present-dataframe_{ym}.xlsx"
    write_updated_excel(excel_tpl, excel_out, blocks, summary_tables, audit_diffs, ym, balances)

    print(f"[ETL] Report month: {ym}")
    print(f"[ETL] JSON saved  : {json_path} ({json_path.stat().st_size:,} bytes)")
    print(f"[ETL] PN mapping  : csv={pn_map_info['csv']} loaded={pn_map_info['csv_loaded']} fallback={len(pn_map_info['fallback_parsed'])}")
    print(f"[ETL] CSOT models : ifir={len(ifir_csot_model)} ra={len(ra_csot_model)} | resolution_conflicts={len(resolution_conflicts)}")
    print(f"[ETL] Excel saved : {excel_out} ({excel_out.stat().st_size:,} bytes)")
    exact = sum(1 for x in audit_diffs if x["status"] == "EXACT_MATCH")
    corr = sum(1 for x in audit_diffs if x["status"] == "CORRECTED_FROM_RAW")
    newm = sum(1 for x in audit_diffs if x["status"] == "NEW_MONTH_ADDED")
    accepted = sum(1 for x in audit_diffs if x.get("approved_on"))
    print(f"[ETL] Audit diffs : total={len(audit_diffs)}, EXACT_MATCH={exact}, CORRECTED_FROM_RAW={corr}, NEW_MONTH_ADDED={newm}")
    print(f"[ETL] Corrections : approved={accepted}, pending={corr - accepted}")
    for d in audit_diffs:
        if d["status"] == "CORRECTED_FROM_RAW" and not d.get("approved_on"):
            print(f"      DIFF {d['key']} ({d['month']}): old={d['old_vol']}/{d['old_claim']} ({d['old_dppm']}) -> raw={d['new_vol']}/{d['new_claim']} ({d['new_dppm']})")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="LCB-NB-field-data Unified ETL")
    parser.add_argument("--month", default=None, help="Report month YYYYMM (auto-detect latest if omitted)")
    parser.add_argument("--root", default=None, help="Project root directory")
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    run_etl(root, args.month)


if __name__ == "__main__":
    main()
