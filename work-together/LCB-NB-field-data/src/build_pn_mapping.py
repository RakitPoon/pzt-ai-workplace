#!/usr/bin/env python3
"""
Builds and incrementally syncs config/pn_csot_mapping.csv from rawdata IFIR & RA CSVs.
- Preserves any rows whose Match_Source == 'MANUAL' (human-curated overrides).
- Extracts CSOT panel model code (MN*/PN*/WP*), panel family, size, resolution,
  resolution conflict flag, PN_Type (MAIN/FRU/MECH_ASM), and Tech classification.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import yaml

CSOT_CODE_PAT = re.compile(r"((?:MN|PN|WP)([A-Z0-9]{2})([A-Z0-9]{2})([A-Z])([A-Z0-9])\d(?:-[A-Z0-9]+)?)")

SIZE_CODE_MAP = {
    "80": "8.0",
    "88": "8.8",
    "A9": "10.95",
    "B6": "11.6",
    "D0": "13.0",
    "D3": "13.3",
    "D5": "13.5",
    "E0": "14.0",
    "E5": "14.5",
    "F3": "15.3",
    "F6": "15.6",
    "G0": "16.0",
    "H3": "17.3",
}

DESC_RES_RULES: List[Tuple[str, str]] = [
    (r"WQUXGA|WQUX", "WQUXGA"),
    (r"WQXGA\+|WQX\+", "WQXGA+"),
    (r"3\.2K", "3.2K"),
    (r"2\.8K", "2.8K"),
    (r"(?<![.\d])3K(?![A-Z0-9])", "3K"),
    (r"WQXGA|WQXI|WQX|2\.5K", "WQXGA"),
    (r"WQHD|QHDI|QHD", "WQHD"),
    (r"WUXGA|WUX", "WUXGA"),
    (r"UHDI|UHD|4K", "UHD"),
    (r"FHD", "FHD"),
    (r"(?<![.\d])2K(?![A-Z0-9])", "2K"),
    (r"(?<![A-Z])HD(?![A-Z])", "HD"),
]

CSV_FIELDS = [
    "PN",
    "PN_Type",
    "CSOT_Model",
    "CSOT_Family",
    "Size_Inch",
    "Resolution",
    "Resolution_Group",
    "Resolution_Conflict",
    "Tech",
    "Match_Source",
    "IFIR_Vol",
    "IFIR_Claim",
    "RA_MM",
    "RA_Claim",
    "BUs",
    "Part_Desc",
    "Notes",
]


def detect_pn_type(pn: str, desc: str) -> str:
    p = pn.upper()
    du = desc.upper()
    if p.startswith(("5M", "SM")) or "MECH_ASM" in du:
        return "MECH_ASM"
    if p.startswith("5D") or "FRU" in du:
        return "FRU"
    return "MAIN"


def extract_desc_resolution(desc: str) -> str:
    du = desc.upper()
    for pat, norm in DESC_RES_RULES:
        if re.search(pat, du):
            return norm
    return ""


def extract_desc_size(desc: str) -> str:
    m = re.search(r'(?<!\d)(8\.0|8\.8|10\.95|11\.6|12\.2|13\.0|13\.3|13\.5|14\.0|14\.5|15\.3|15\.6|16\.0|17\.3)(?=["\sA-Z]|$)', desc.upper())
    if m:
        return m.group(1)
    m2 = re.search(r'(?<!\d)(13|14|15|16)(?=["\s])', desc.upper())
    return f"{m2.group(1)}.0" if m2 else ""


def is_touch_product(pn_type: str, description: str, rules: dict) -> bool:
    """Match the supplier independently of FRU status, and touch only on service parts."""
    vendor = rules.get("touch_vendor_pattern")
    if vendor and re.search(vendor, description):
        return True
    is_fru = pn_type == "FRU" or re.search(r"(?<![A-Z])FRU(?![A-Z])", description)
    text = re.sub(r"\bNON[\s-]*TOUCH", "", description)
    return bool(is_fru and re.search(r"(?<![A-Z])TOUCH(?:PANEL|SCREEN|MODULE)?(?![A-Z])", text))


def parse_pn_attributes(pn: str, desc: str, cfg: Dict[str, Any]) -> Dict[str, str]:
    tc = cfg["tech_classification"]
    pn = pn.strip().upper()
    overrides = tc.get("pn_overrides") or {}
    letter_tech = tc.get("code_letter_map") or {}
    letter_res = tc.get("resolution_letter_map") or {
        "L": "HD", "B": "FHD", "C": "WQHD", "E": "UHD",
        "Q": "WUXGA", "J": "WUXGA", "D": "WQXGA",
    }

    desc = str(desc or "")
    du = desc.upper()
    pn_type = detect_pn_type(pn, desc)
    desc_res = extract_desc_resolution(desc)

    confirmed = (tc.get("model_overrides") or {}).get(pn)
    if confirmed is not None:
        m = CSOT_CODE_PAT.fullmatch(str(confirmed).strip().upper())
        if not m:
            raise ValueError(f"Invalid confirmed CSOT model for {pn}: {confirmed}")
    else:
        m = CSOT_CODE_PAT.search(du)
    csot_model = ""
    csot_family = ""
    size_inch = ""
    resolution = ""
    resolution_group = ""
    res_conflict = ""
    tech = ""
    match_source = ""
    notes = ""

    if m:
        csot_model = m.group(1)
        csot_family = csot_model.split("-")[0]
        prefix = csot_model[:2]
        sz_code = m.group(2)
        l1 = m.group(4)
        l2 = m.group(5)
        size_inch = SIZE_CODE_MAP.get(sz_code, "") or extract_desc_size(desc)
        match_source = "MODEL_OVERRIDE" if confirmed is not None else "AUTO_CODE"

        # Resolution from letter 1 + Part_Desc cross-check
        if l1 in tc.get("high_res_codes", ["H", "Z"]):
            resolution_group = "Custom/High-Res"
            resolution = desc_res or resolution_group
        elif l1 in letter_res:
            resolution = str(letter_res[l1])
            if desc_res and desc_res != resolution:
                res_conflict = f"code:{l1}->{resolution} vs desc:{desc_res}"
        else:
            resolution = desc_res if desc_res else f"UNKNOWN_{l1}"

        # Tech classification
        if pn in overrides:
            tech = str(overrides[pn])
            notes = "pn_overrides"
        elif letter_tech.get(l2) == "IJP OLED":
            tech = "IJP OLED"
        elif prefix == "WP" or "OLED" in du:
            tech = "OLED"
        elif l2 in letter_tech:
            tech = str(letter_tech[l2])
        else:
            tech = "UNCLASSIFIED"
            notes = f"unknown_tech_code_{l1}{l2}"

        if "-" not in csot_model:
            notes = (notes + "; " if notes else "") + "truncated_no_rev_suffix"
    else:
        size_inch = extract_desc_size(desc)
        resolution = desc_res if desc_res else "UNKNOWN"
        if pn in overrides:
            tech = str(overrides[pn])
            match_source = "MANUAL_OVERRIDE"
        elif pn.startswith(tuple(tc.get("require_product_prefixes", ()))):
            # A supplier, size, resolution or generic LCD label alone does not identify the panel.
            explicit = re.search(r"(?<![A-Z])(?:IJP[\s-]*OLED|OLED|LTPS|A[- ]SI|OXIDE)(?![A-Z])", du)
            if re.search(r"\b(?:HKC|BOE|INX)\b", du):
                tech, match_source, notes = "UNCLASSIFIED", "UNMATCHED", "non_csot_or_unknown"
            elif explicit:
                value = re.sub(r"[\s-]", "", explicit.group())
                tech = {"IJPOLED": "IJP OLED", "ASI": "a-Si", "OXIDE": "Oxide"}.get(value, value)
                match_source, notes = "EXPLICIT_TECH", "description_technology"
            else:
                tech, match_source, notes = "PENDING", "PENDING_PRODUCT", "confirm_panel_model_or_technology"
        elif re.search(r"\bWP[A-Z0-9]{4}", du) or "OLED" in du:
            tech = "OLED"
            match_source = "AUTO_OLED"
        elif "CSOT" in du or "CSO" in du:
            tech = str(tc.get("legacy_csot_default", "LTPS"))
            match_source = "AUTO_LEGACY"
            notes = "no_csot_code_in_desc"
        else:
            tech = "UNCLASSIFIED"
            match_source = "UNMATCHED"
            notes = "non_csot_or_unknown"

    # An assembly may mention a real panel model. The assembly still stays out of market counts.
    if is_touch_product(pn_type, du, tc) or tech == "TOUCH":
        tech = "TOUCH"
        match_source = "MANUAL_OVERRIDE" if overrides.get(pn) == "TOUCH" else "AUTO_TOUCH"
        notes = "touch_assembly"

    return {
        "PN": pn,
        "PN_Type": pn_type,
        "CSOT_Model": csot_model,
        "CSOT_Family": csot_family,
        "Size_Inch": size_inch,
        "Resolution": resolution,
        "Resolution_Group": resolution_group or resolution,
        "Resolution_Conflict": res_conflict,
        "Tech": tech,
        "Match_Source": match_source,
        "Notes": notes,
    }


def load_existing_mapping(csv_path: Path) -> Dict[str, Dict[str, str]]:
    if not csv_path.exists():
        return {}
    out: Dict[str, Dict[str, str]] = {}
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pn = (row.get("PN") or "").strip()
            if pn:
                out[pn] = row
    return out


def sync_pn_mapping(root_dir: Path, cfg: Dict[str, Any], report_month: Optional[str] = None) -> Dict[str, Dict[str, str]]:
    raw_dir = root_dir / cfg["paths"]["rawdata_dir"]
    map_rel = cfg["paths"].get("pn_mapping_csv", "config/pn_csot_mapping.csv")
    csv_path = root_dir / map_rel
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    ifir_files = sorted(raw_dir.glob("IFIR_*.csv"))
    ra_files = sorted(raw_dir.glob("RA_*.csv"))
    if report_month:
        ifir_files = [p for p in ifir_files if f"_{report_month}_" in p.name] or ifir_files
        ra_files = [p for p in ra_files if f"_{report_month}_" in p.name] or ra_files

    dfs = []
    for p in ifir_files:
        d = pd.read_csv(p, low_memory=False)[["PN", "Part_Desc", "BU", "Claim#", "Volume"]].copy()
        d["Src"] = "IFIR"
        d.rename(columns={"Volume": "Denom"}, inplace=True)
        dfs.append(d)
    for p in ra_files:
        d = pd.read_csv(p, low_memory=False)[["PN", "Part_Desc", "BU", "Claim#", "MM"]].copy()
        d["Src"] = "RA"
        d.rename(columns={"MM": "Denom"}, inplace=True)
        dfs.append(d)

    all_df = pd.concat(dfs, ignore_index=True)
    all_df["PN"] = all_df["PN"].astype(str).str.strip()
    all_df["Part_Desc"] = all_df["Part_Desc"].astype(str).str.strip()

    existing = load_existing_mapping(csv_path)
    records: Dict[str, Dict[str, str]] = {}

    for pn, g in all_df.groupby("PN"):
        # Pick most frequent Part_Desc for this PN
        desc = str(g["Part_Desc"].value_counts().index[0])
        ifir_g = g[g["Src"] == "IFIR"]
        ra_g = g[g["Src"] == "RA"]
        ifir_vol = int(round(ifir_g["Denom"].sum()))
        ifir_clm = int(round(ifir_g["Claim#"].sum()))
        ra_mm = int(round(ra_g["Denom"].sum()))
        ra_clm = int(round(ra_g["Claim#"].sum()))
        bus = ";".join(sorted(str(x) for x in g["BU"].dropna().unique()))

        prev = existing.get(pn)
        if prev and (prev.get("Match_Source") or "").strip().upper() == "MANUAL":
            rec = {k: prev.get(k, "") for k in CSV_FIELDS}
            rec["IFIR_Vol"] = str(ifir_vol)
            rec["IFIR_Claim"] = str(ifir_clm)
            rec["RA_MM"] = str(ra_mm)
            rec["RA_Claim"] = str(ra_clm)
            rec["BUs"] = bus
            rec["Part_Desc"] = desc
        else:
            rec = parse_pn_attributes(pn, desc, cfg)
            rec["IFIR_Vol"] = str(ifir_vol)
            rec["IFIR_Claim"] = str(ifir_clm)
            rec["RA_MM"] = str(ra_mm)
            rec["RA_Claim"] = str(ra_clm)
            rec["BUs"] = bus
            rec["Part_Desc"] = desc
        records[pn] = rec

    # Keep any historical MANUAL rows not present in current rawdata
    for pn, prev in existing.items():
        if pn not in records and (prev.get("Match_Source") or "").strip().upper() == "MANUAL":
            records[pn] = {k: prev.get(k, "") for k in CSV_FIELDS}

    rows_sorted = sorted(
        records.values(),
        key=lambda r: (
            0 if r["Match_Source"] == "AUTO_CODE" else (1 if r["Match_Source"] == "MANUAL" else 2),
            -(int(r["RA_MM"] or 0) + int(r["IFIR_Vol"] or 0)),
            r["PN"],
        ),
    )

    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows_sorted)

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Build/sync config/pn_csot_mapping.csv")
    parser.add_argument("--month", default=None, help="Optional report month YYYYMM")
    parser.add_argument("--root", default=None, help="Project root directory")
    args = parser.parse_args()
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    with open(root / "config" / "rules.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    recs = sync_pn_mapping(root, cfg, args.month)
    out_csv = root / cfg["paths"].get("pn_mapping_csv", "config/pn_csot_mapping.csv")
    by_src: Dict[str, int] = {}
    conflicts = 0
    for r in recs.values():
        by_src[r["Match_Source"]] = by_src.get(r["Match_Source"], 0) + 1
        if r.get("Resolution_Conflict"):
            conflicts += 1
    print(f"[PN-MAP] Saved: {out_csv} ({out_csv.stat().st_size:,} bytes) | total_pns={len(recs)} | by_source={by_src} | res_conflicts={conflicts}")


if __name__ == "__main__":
    main()
