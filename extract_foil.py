"""Extract the NYCHA FOIL LS-2025-1421613 PDF tables into CSV + Excel.

The PDFs have no ruled lines, so columns are set from the x-position of each
header label, and each record is anchored on its Work Order # (first column).
Wrapped cell text (above/below the anchor line) goes to the nearest anchor.
"""
import csv, re, sys
from pathlib import Path
import pdfplumber

leftovers = []

SET_COLS = ["Work Order #", "Borough", "Building #", "Work Type", "Job Plan", "Created On",
            "Development", "Failure Code", "Problem Code", "Probable Cause", "Resolution Code",
            "ZZSRNUM", "Restored On / Ticket Closed on", "# of Units in the Building",
            "Work Order Description"]
VENDOR_COLS = SET_COLS + ["PO#", "VENDOR", "Item#", "Item Description"]


def column_starts(words, vendor):
    zz_top = next(w["top"] for w in words if w["text"] == "ZZSRNUM")
    hdr = [w for w in words if w["top"] <= zz_top + 2]
    def xs(t, maxx=9999):
        return sorted(w["x0"] for w in hdr if w["text"] == t and w["x0"] < maxx)
    work = xs("Work")
    of = xs("of")[0]
    starts = [work[0], xs("Borough")[0], xs("Building")[0], work[1], xs("Job")[0],
              xs("Created")[0], xs("Development")[0], xs("Failure")[0], xs("Problem")[0],
              xs("Probable")[0], xs("Resolution")[0], xs("ZZSRNUM")[0], xs("Restored")[0],
              of - 8, work[2]]
    if vendor:
        starts += [xs("PO#")[0], xs("VENDOR")[0], xs("Item#")[0],
                   [x for x in xs("Item") if x > xs("Item#")[0]][0]]
    header_bottom = zz_top + 4
    return [s - 3 for s in starts], header_bottom


def extract(pdf_path):
    vendor = "Vendor" in pdf_path.name
    cols = VENDOR_COLS if vendor else SET_COLS
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        starts = header_bottom = None
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=1.5, y_tolerance=2)
            if any(w["text"] == "ZZSRNUM" for w in words):
                starts, header_bottom = column_starts(words, vendor)
            body = [w for w in words if w["top"] > header_bottom]
            anchors = [w for w in body if w["x0"] < starts[1] and re.fullmatch(r"\d{6,}", w["text"])]
            if not anchors:
                continue
            anchors.sort(key=lambda a: a["top"])
            recs = [{"top": a["top"], "cells": [[] for _ in cols]} for a in anchors]
            for w in body:
                # Cells are bottom-aligned on the work-order line; wrapped lines sit above it,
                # so each word belongs to the first record whose line is at or below it.
                below = [r for r in recs if r["top"] >= w["top"] - 3]
                if not below:
                    leftovers.append((pdf_path.name, page.page_number, w["text"]))
                    continue
                rec = below[0]
                ci = max(i for i, s in enumerate(starts) if w["x0"] >= s) if w["x0"] >= starts[0] else 0
                rec["cells"][ci].append(w)
            for r in recs:
                out = []
                for cell in r["cells"]:
                    cell.sort(key=lambda w: (round(w["top"]), w["x0"]))
                    out.append(" ".join(w["text"] for w in cell))
                # A Resolution Code with the ZZSRNUM glued on (no space in the PDF)
                ri, zi = cols.index("Resolution Code"), cols.index("ZZSRNUM")
                m = re.match(r"^(.*?)(1-\d{9,})$", out[ri])
                if m and not out[zi]:
                    out[ri], out[zi] = m.group(1).strip(), m.group(2)
                # A long Development name with the Failure Code glued on (no space in the PDF)
                di, fi = cols.index("Development"), cols.index("Failure Code")
                m = re.match(r"^(.*?)(HEATOUTAGE|WATER)$", out[di])
                if m and not out[fi]:
                    out[di], out[fi] = m.group(1).strip(), m.group(2)
                rows.append(out)
    return cols, rows


def main(src_dir, out_dir):
    src, out = Path(src_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    combined, summary = [], []
    for pdf_path in sorted(src.glob("*.pdf")):
        cols, rows = extract(pdf_path)
        with open(out / (pdf_path.stem + ".csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(cols); w.writerows(rows)
        if "Vendor" not in pdf_path.name:
            combined += [[pdf_path.stem] + r for r in rows]
        summary.append((pdf_path.name, len(rows)))
    with open(out / "ALL_SEASONS_heat_outages.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Source File"] + SET_COLS); w.writerows(combined)
    for name, n in summary:
        print(f"{n:6d} rows  {name}")
    print(f"{len(combined):6d} rows  ALL_SEASONS_heat_outages.csv")
    print("words below the last row of a page (not assigned):", leftovers[:20], len(leftovers))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
