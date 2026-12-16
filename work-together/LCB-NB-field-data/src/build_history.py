"""Rebuild the portable Y26 NB history from the original monthly exports."""
import argparse
import csv
import datetime as dt
from collections import defaultdict
from pathlib import Path

import openpyxl
import yaml

FIELDS = ("source_report", "metric", "month", "geo", "segment", "pn", "part_desc", "denom", "claim")
NB_BUS = {"CONSUMER NB": "CONSUMER", "COMMERCIAL NB": "COMMERCIAL", "SMB NB": "SMB"}


def monthly_export(path):
    if path.suffix == ".xlsx":
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            rows = book["Export"].values  # Other tabs are copies or subsets.
            header = next(rows)
            for values in rows:
                yield dict(zip(header, values))
        finally:
            book.close()
    else:
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)


def normalize_month(value):
    if isinstance(value, dt.date):
        return value.strftime("%Y-%m")
    for fmt in ("%Y-%m", "%y-%b", "%b-%y"):
        try:
            return dt.datetime.strptime(value, fmt).strftime("%Y-%m")
        except ValueError:
            pass
    raise ValueError(f"Unrecognized fixed month: {value!r}")


def aggregate_export(path, source, metric):
    month_col, denom_col = ("DELIVERY_MONTH", "Volume") if metric == "IFIR" else ("Claim_Month", "MM")
    totals = defaultdict(lambda: [0, 0])
    for row in monthly_export(path):
        seg = NB_BUS.get(row["BU"])
        if row["MARK"] != "Fixed" or not seg or row["PRODUCT_LINE"] != "NB":
            continue
        if row["GEO2"] not in ("PRC", "ROW") or row.get("SEGMENT2", seg) != seg:
            raise ValueError(f"Unexpected geography or segment in {path}: {row['PN']}")
        v, c = row[denom_col], row["Claim#"]
        if v in (None, "") and c in (None, ""):
            continue  # Some Excel rows contain only a target.
        v, c = (float(str(x).replace(",", "")) for x in (v, c))
        if not (v.is_integer() and c.is_integer()):
            raise ValueError(f"Non-integral counts in {path}: {row['PN']}")
        if not v and not c:
            continue
        key = (source, metric, normalize_month(row[month_col]), row["GEO2"], seg,
               str(row["PN"]).strip(), str(row["Part_Desc"] or "").strip())
        totals[key][0] += int(v)
        totals[key][1] += int(c)
    for key, quantities in sorted(totals.items()):
        yield dict(zip(FIELDS, (*key, *quantities)))


def build_history(root, archive):
    cfg = yaml.safe_load((root / "config/rules.yaml").read_text(encoding="utf-8"))
    out = root / cfg["paths"]["history_csv"]
    records = []
    for report, sources in cfg["history_sources"].items():
        for metric, name in sources.items():
            rows = list(aggregate_export(archive / report / name, report, metric))
            if not rows:
                raise ValueError(f"No fixed NB records: {name}")
            records.extend(rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(f"[History] {len(records)} PN groups from fixed NB rows -> {out}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=root.parent / "IFIR")
    args = parser.parse_args()
    build_history(root, args.archive)
