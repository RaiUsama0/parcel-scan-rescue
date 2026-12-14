"""Evaluate the unchanged v1 scanner on a small, documented external subset."""
import argparse
import csv
import json
from pathlib import Path
from time import perf_counter

import cv2
import zxingcpp

from scanner import decode, load_photo, scan

FILES = (
    "barcodes-in-low-lights-1.jpg",
    "multiple-symbologies-multiple-barcodes-11.jpg",
    "barcode-with-shadow-1.jpg",
    "single-symbology-multiple-barcodes-8.jpg",
)


def score(value, expected, gs1_initial_marker=False):
    if not value:
        return "no_read"
    if value == expected:
        return "exact"
    if gs1_initial_marker and expected.startswith("{GS}") and value == expected[4:]:
        return "same_payload_gs1_marker_differs"
    return "mismatch"


def evaluate(folder):
    cv2.setNumThreads(1)
    info = {item["file"]: item for item in json.loads(
        (folder / "annotations.json").read_text(encoding="utf-8"))["images"]}
    for name in FILES:
        codes = [b["text"] for b in info[name]["barcodes"]
                 if b["format"].replace("_", "").lower() == "code128"]
        if len(codes) != 1 or not codes[0]:
            raise ValueError(f"Expected a single annotated Code 128 value: {name}")
        expected = codes[0]
        image = load_photo((folder / name).read_bytes())
        start = perf_counter()
        direct = decode(image)
        baseline_ms = (perf_counter() - start) * 1000
        start = perf_counter()
        result = scan(image)
        pipeline_ms = (perf_counter() - start) * 1000
        value = next(iter(direct)) if len(direct) == 1 else None
        # Treat a leading {GS} as metadata only when ZXing confirms ]C1.
        marker = expected.startswith("{GS}") and bool(value) and any(
            b.valid and b.text == value and b.symbology_identifier == "]C1"
            for b in zxingcpp.read_barcodes(image, formats=zxingcpp.BarcodeFormat.Code128)
        )
        yield {
            "image": name, "baseline": score(value, expected, marker),
            "pipeline": score(result.value, expected, marker and result.status == "direct"),
            "stage": result.status, "baseline_ms": round(baseline_ms, 2),
            "pipeline_ms": round(pipeline_ms, 2),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, help="Local copy of Dynamsoft challenging-images")
    parser.add_argument("--out", type=Path, default=Path("reports/external-photo-pilot.csv"))
    args = parser.parse_args()
    rows = list(evaluate(args.folder))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as out:
        report = csv.DictWriter(out, fieldnames=list(rows[0]))
        report.writeheader()
        report.writerows(rows)
    print(json.dumps(rows, indent=2))
