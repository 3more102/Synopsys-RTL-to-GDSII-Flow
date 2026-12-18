#!/usr/bin/env python3
"""Compare two ASIC runs at their latest stage with comparable QoR evidence."""
import argparse
import json
import math
from pathlib import Path

METRICS = ('WNS', 'TNS', 'Area', 'Power', 'Utilization', 'Cell Count', 'DRC')


def load(run):
    path = Path(run) / 'reports' / 'summary' / 'qor_summary.json'
    if not path.is_file():
        raise ValueError(f'Missing {path}')
    rows = json.loads(path.read_text())
    if not isinstance(rows, list):
        raise ValueError(f'{path}: expected a list of stage rows')
    stages = {}
    for row in rows:
        stage = row.get('Stage') if isinstance(row, dict) else None
        if not isinstance(stage, str) or not stage.strip() or stage in stages:
            raise ValueError(f'{path}: expected a unique stage name per row')
        stages[stage] = row
    return stages


def measured(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_a')
    parser.add_argument('run_b')
    args = parser.parse_args()
    try:
        run_a, run_b = load(args.run_a), load(args.run_b)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    # The summary writer lists stages in implementation order. Join by name,
    # and skip trailing stage placeholders where no actual delta is possible.
    for stage, left in reversed(run_a.items()):
        right = run_b.get(stage, {})
        if any(measured(left.get(key)) and measured(right.get(key)) for key in METRICS):
            break
    else:
        parser.error('No common stage with comparable QoR metrics')

    print(f'Stage: {stage}')
    print(f"{'Metric':<20}{'Run A':>15}{'Run B':>15}{'Difference':>15}")
    for key in METRICS:
        a, b = left.get(key), right.get(key)
        delta = b - a if measured(a) and measured(b) else 'N/A'
        print(f"{key:<20}{str(a):>15}{str(b):>15}{str(delta):>15}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
