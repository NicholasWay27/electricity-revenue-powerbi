"""Optional source audit. Parse the published state rows, never sum utility detail."""

import csv
import hashlib
import sys
from decimal import Decimal as D
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
DIGEST = {
    2024: "bdcd1164b00dd70a09b83b753d45766ea2a92c5385feb30268217312c210379f",
    2025: "13d9656a782c107b9249dc9b2c97df72786986f45caf36b38ec8e7935cc2dff6",
}
REGIONS = {
    "Northeast": "CT ME MA NH RI VT NJ NY PA",
    "Midwest": "IN IL MI OH WI IA KS MN MO NE ND SD",
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID NM MT UT NV WY AK CA HI OR WA",
}
LOOKUP = {s: r for r, states in REGIONS.items() for s in states.split()}
FIELDS = ["State", "Region", "Month", "Revenue24", "MWh24", "Revenue25", "MWh25"]


def extract(path, year):
    if hashlib.sha256(path.read_bytes()).hexdigest() != DIGEST[year]:
        raise ValueError(
            "Different source vintage. Review changes before replacing this snapshot."
        )
    out = {}
    with ZipFile(path) as z:
        shared = [
            "".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml"))
        ]
        for _, row in ET.iterparse(z.open("xl/worksheets/sheet1.xml"), events=["end"]):
            if not row.tag.endswith("}row"):
                continue
            vals = {}
            for cell in row:
                col = cell.attrib["r"].rstrip("0123456789")
                if col in ("A", "B", "D", "E", "G", "K", "L"):
                    value = cell.findtext("{*}v")
                    vals[col] = shared[int(value)] if cell.get("t") == "s" else value
            row.clear()
            if vals.get("D") not in ("State Total", "US Total"):
                continue
            st, month = vals["E"], int(vals["B"])
            if (
                (st == "US") != (vals["D"] == "US Total")
                or int(vals["A"]) != year
                or vals["G"] != "Final"
            ):
                raise ValueError("Unexpected total or status")
            # K is commercial revenue in thousands of dollars. L is sales in MWh.
            dollars = (D(vals["K"]) * 1000).quantize(D(1))
            mwh = D(vals["L"]).quantize(D("0.001"))
            if (st, month) in out or min(dollars, mwh) <= 0:
                raise ValueError("Duplicate or invalid observation")
            out[st, month] = dollars, mwh
    if set(out) != {(st, m) for st in set(LOOKUP) | {"US"} for m in range(1, 13)}:
        raise ValueError("Invalid geographic or calendar coverage")
    for m in range(1, 13):
        for i in [0, 1]:
            if sum(out[st, m][i] for st in LOOKUP) != out["US", m][i]:
                raise ValueError("National total failed reconciliation")
    return out


def build(folder, dest):
    x, y = [extract(folder / f"{yr}.xlsx", yr) for yr in (2024, 2025)]
    dest.parent.mkdir(exist_ok=True, parents=True)
    with dest.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for st, region in sorted(LOOKUP.items()):
            for m in range(1, 13):
                writer.writerow([st, region, m, *x[st, m], *y[st, m]])
    print(
        "612 paired rows. Both years matched all 48 national revenue and sales totals."
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), ROOT / "data" / "commercial.csv")
