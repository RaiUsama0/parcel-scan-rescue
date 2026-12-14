"""Compare direct ZXing with the rescue pipeline on labeled mock photos."""
import argparse
import csv
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from fixtures import CONDITIONS, make_case
from scanner import decode, scan


def evaluate(base_seed: int, count: int, output: Path):
    cv2.setNumThreads(1)
    rows = []
    for index, condition in enumerate(CONDITIONS):
        for offset in range(count):
            seed = base_seed + 1000 * index + offset
            photo, expected = make_case(condition, seed)
            start = perf_counter()
            direct = decode(photo)
            baseline_ms = (perf_counter() - start) * 1000
            start = perf_counter()
            result = scan(photo)
            elapsed = (perf_counter() - start) * 1000
            rows.append({
                "condition": condition, "seed": seed, "expected": expected,
                "baseline": next(iter(direct)) if len(direct) == 1 else "",
                "result": result.value or "", "status": result.status,
                "baseline_ms": round(baseline_ms, 3), "pipeline_ms": round(elapsed, 3),
            })
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f'{"Condition":14} {"Direct":>8} {"Pipeline":>9} {"Wrong":>6} {"No read":>8}')
    for condition in (*CONDITIONS, "all"):
        batch = [row for row in rows if condition in ("all", row["condition"])]
        correct = lambda key: sum(row[key] == row["expected"] for row in batch)
        wrong = sum(bool(row["result"]) and row["result"] != row["expected"] for row in batch)
        no_read = sum(not row["result"] for row in batch)
        print(f"{condition:14} {correct('baseline'):>8} {correct('result'):>9} {wrong:>6} {no_read:>8}")
    for label, field in [("Baseline", "baseline_ms"), ("Pipeline", "pipeline_ms")]:
        times = [row[field] for row in rows]
        print(f"{label}: median {np.median(times):.1f} ms; p95 {np.percentile(times, 95):.1f} ms")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=50000)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--out", type=Path, default=Path("reports/results.csv"))
    args = parser.parse_args()
    if not (0 <= args.seed < 990000 and 1 <= args.count <= 999):
        parser.error("Seed must be 0–989999 and count must be 1–999.")
    evaluate(args.seed, args.count, args.out)
