import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sdc_audit import audit


POLICY = {
    "schema_version": 1,
    "fail_severities": ["ERROR"],
    "require_primary_clock": True,
    "broad_collection_commands": ["get_ports", "get_pins", "get_cells", "get_nets", "get_clocks"],
    "risky_commands": ["set_false_path", "set_multicycle_path", "set_disable_timing", "set_clock_groups", "set_max_delay", "set_min_delay"],
    "ignore_codes": []
}


class SDCAuditTests(unittest.TestCase):
    def write(self, text):
        td = tempfile.TemporaryDirectory()
        p = Path(td.name)
        (p / "top.sdc").write_text(text)
        return td, p

    def test_clean_clock_passes(self):
        td, p = self.write("create_clock -period 10 [get_ports clk]\n")
        try:
            r = audit(p, POLICY)
            self.assertEqual(r["status"], "PASS")
            self.assertEqual(r["counts"]["ERROR"], 0)
        finally:
            td.cleanup()

    def test_global_false_path_fails(self):
        td, p = self.write("create_clock -period 10 [get_ports clk]\nset_false_path\n")
        try:
            r = audit(p, POLICY)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("GLOBAL_FALSE_PATH", [f["code"] for f in r["findings"]])
        finally:
            td.cleanup()

    def test_broad_wildcard_exception_fails(self):
        td, p = self.write("create_clock -period 10 [get_ports clk]\nset_false_path -from [get_pins *] -to [get_ports out]\n")
        try:
            r = audit(p, POLICY)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("BROAD_WILDCARD_EXCEPTION", [f["code"] for f in r["findings"]])
        finally:
            td.cleanup()

    def test_missing_clock_fails(self):
        td, p = self.write("set_input_delay 1.0 -clock clk [all_inputs]\n")
        try:
            r = audit(p, POLICY)
            self.assertEqual(r["status"], "FAIL")
            self.assertIn("NO_CREATE_CLOCK", [f["code"] for f in r["findings"]])
        finally:
            td.cleanup()

    def audit_cli(self, text):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            (work / "top.sdc").write_text(text)
            policy = work / "policy.json"
            policy.write_text(json.dumps(POLICY))
            report = work / "report.json"
            script = Path(__file__).resolve().parents[1] / "python" / "sdc_audit.py"
            result = subprocess.run(
                [sys.executable, str(script), "--constraints", str(work / "top.sdc"),
                 "--policy", str(policy), "--json", str(report),
                 "--markdown", str(work / "report.md"), "--check"],
                check=False, capture_output=True, text=True,
            )
            return result.returncode, json.loads(report.read_text())

    def test_false_path_after_same_line_clock_fails_cli(self):
        rc, report = self.audit_cli(
            "create_clock -period 10 [get_ports clk]; set_false_path\n")
        self.assertEqual(rc, 1)
        self.assertEqual(report["active_create_clock_count"], 1)
        findings = report["findings"]
        self.assertEqual([(f["code"], f["line"], f["command"]) for f in findings],
                         [("GLOBAL_FALSE_PATH", 1, "set_false_path")])

    def test_clock_after_same_line_assignment_counts_in_cli(self):
        rc, report = self.audit_cli(
            "set note {contains; set_false_path}; "
            "create_clock -period 10 [get_ports clk]; # set_false_path\n")
        self.assertEqual(rc, 0)
        self.assertEqual(report["active_create_clock_count"], 1)
        self.assertEqual(report["findings"], [])

    def test_semicolon_quoted_braced_nested_and_escaped_are_not_separators(self):
        for prefix in (
            'set note "text; set_false_path"',
            'set note {text; set_false_path}',
            'set note [list text; list set_false_path]',
            r'set note text\;set_false_path',
        ):
            with self.subTest(prefix=prefix):
                rc, report = self.audit_cli(
                    f"create_clock -period 10 [get_ports clk]\n{prefix}; "
                    "set_case_analysis 0 [get_ports test_mode]\n"
                )
                self.assertEqual(rc, 0)
                self.assertEqual([(f["code"], f["line"]) for f in report["findings"]],
                                 [("CASE_ANALYSIS_PRESENT", 2)])

    def test_multicycle_missing_hold_warns(self):
        td, p = self.write("create_clock -period 10 [get_ports clk]\nset_multicycle_path 2 -setup -from [get_cells A] -to [get_cells B]\n")
        try:
            r = audit(p, POLICY)
            self.assertEqual(r["status"], "PASS")
            self.assertIn("MULTICYCLE_HOLD_PAIR_MISSING", [f["code"] for f in r["findings"]])
        finally:
            td.cleanup()


if __name__ == "__main__":
    unittest.main()
