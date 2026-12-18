"""Signoff report aggregation must not use another mode's evidence."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

SRC = Path(__file__).resolve().parents[1] / "python"


class EvaluateStatusTests(unittest.TestCase):
    def evaluate(self, summary, setup=""):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scripts = root / "python"
            scripts.mkdir()
            for name in ("evaluate_status.py", "report_utils.py"):
                shutil.copyfile(SRC / name, scripts / name)
            signoff = root / "reports" / "signoff"
            signoff.mkdir(parents=True)
            (signoff / "summary.rpt").write_text(summary)
            if setup:
                (signoff / "setup.rpt").write_text(setup)
            subprocess.run([sys.executable, str(scripts / "evaluate_status.py")],
                           check=True, capture_output=True)
            return tuple(dict(line.split("=", 1) for line in
                              (root / "reports" / "status" / f"{stage}.status").read_text().splitlines())
                         for stage in ("setup_sta", "hold_sta"))

    def test_hold_only_report_cannot_pass_setup(self):
        setup, hold = self.evaluate("Hold WNS: 0.125\nHold TNS: 0.0\n")
        self.assertEqual(setup["status"], "UNKNOWN")
        self.assertEqual(hold["status"], "PASS")

    def test_setup_wns_with_only_hold_tns_stays_unknown(self):
        setup, hold = self.evaluate("Hold WNS: 0.125\nHold TNS: 0.0\n",
                                    "slack (MET) 0.50\n")
        self.assertEqual(setup["status"], "UNKNOWN")
        self.assertIn("TNS=None", setup["detail"])
        self.assertEqual(hold["status"], "PASS")

    def test_explicit_setup_and_hold_evidence_stays_independent(self):
        setup, hold = self.evaluate("Hold WNS: -0.125\nHold TNS: -0.25\n"
                                    "Setup WNS: 0.25\nSetup TNS: 0.0\n")
        self.assertEqual((setup["status"], hold["status"]), ("PASS", "FAIL"))

    def test_unqualified_setup_summary_remains_compatible(self):
        setup, hold = self.evaluate("  WNS: 0.125\n  TNS: 0.0\n")
        self.assertEqual((setup["status"], hold["status"]), ("PASS", "UNKNOWN"))


if __name__ == "__main__":
    unittest.main()
