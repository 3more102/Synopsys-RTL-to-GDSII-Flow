"""CLI comparisons only pair measurements made at the same ASIC stage."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / 'python' / 'compare_runs.py'


class CompareRunsTests(unittest.TestCase):
    def compare(self, rows_a, rows_b, *args):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, rows in [('a', rows_a), ('b', rows_b)]:
                path = Path(folder) / name
                summary = path / 'reports' / 'summary' / 'qor_summary.json'
                summary.parent.mkdir(parents=True)
                summary.write_text(json.dumps(rows))
                paths.append(str(path))
            return subprocess.run([sys.executable, str(SCRIPT), *paths, *args],
                                  capture_output=True, text=True, check=False)

    def test_uses_latest_common_measurement_not_last_rows(self):
        result = self.compare(
            [{'Stage': 'Placement', 'WNS': -0.25},
             {'Stage': 'Route', 'WNS': 0.5},
             {'Stage': 'Signoff', 'WNS': None}],
            [{'Stage': 'Placement', 'WNS': -0.5},
             {'Stage': 'Route', 'WNS': None},
             {'Stage': 'Signoff', 'WNS': None}],
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('Stage: Placement', result.stdout)
        row = next(line.split() for line in result.stdout.splitlines()
                   if line.startswith('WNS'))
        self.assertEqual(row, ['WNS', '-0.25', '-0.5', '-0.25'])

    def test_disjoint_stages_do_not_produce_deltas(self):
        result = self.compare([{'Stage': 'Route', 'WNS': -0.5}],
                              [{'Stage': 'Synthesis', 'WNS': 1.5}])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('No common stage with comparable QoR metrics', result.stderr)
        self.assertNotIn('Difference', result.stdout)

    def test_same_completed_signoff_stage_keeps_comparison(self):
        result = self.compare([{'Stage': 'Signoff', 'WNS': 0.25}],
                              [{'Stage': 'Signoff', 'WNS': 0.5}])
        self.assertEqual(result.returncode, 0, result.stderr)
        row = next(line.split() for line in result.stdout.splitlines()
                   if line.startswith('WNS'))
        self.assertEqual(row, ['WNS', '0.25', '0.5', '0.25'])


if __name__ == '__main__':
    unittest.main()
