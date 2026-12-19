from argparse import Namespace
import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from forge import assess, execute, parse_report, verify_xml


HEADER = "CRAP Report\n===========\nMethod Class CC Cov% CRAP\n-------------------------\n"


class ForgeTest(unittest.TestCase):
    def test_old_score_requires_another_round(self):
        status, rows = assess(2, HEADER + "choose p.Sample 11 100.0% 11.0\n"
                              "CRAP threshold exceeded: 11.0 > 8.0\n")
        self.assertEqual("needs_work", status)
        self.assertEqual(11.0, rows[0]["crap"])

    def test_exact_threshold_advances_to_behavior_check(self):
        status, _ = assess(0, HEADER + "choose p.Sample 8 100.0% 8.0\n")
        self.assertEqual("threshold_met", status)

    def test_displayed_eight_can_be_above_threshold(self):
        # CC 8 and coverage 95% give 8.008. Upstream rounds both messages to one decimal.
        status, rows = assess(2, HEADER + "choose p.Sample 8 95.0% 8.0\n"
                              "CRAP threshold exceeded: 8.0 > 8.0\n")
        self.assertEqual(8.0, rows[0]["crap"])
        self.assertEqual("needs_work", status)

    def test_incomplete_or_contradictory_run_cannot_advance(self):
        ok = "choose p.Sample 8 100.0% 8.0\n"
        for name, code, output in [
                ("empty selection", 0, "No Java files to analyze.\n"),
                ("empty table", 0, HEADER),
                ("missing metric alongside a measured row", 0, HEADER + ok + "other p.Sample 1 N/A N/A\n"),
                ("upstream error", 1, HEADER + ok),
                ("success with an above-threshold score", 0, HEADER + "choose p.Sample 11 100.0% 11.0\n")]:
            with self.subTest(case=name), self.assertRaises(ValueError):
                assess(code, output)

    def test_xml_methods_must_match_report_rows_one_to_one(self):
        source = Path("Sample.java")
        xml = b"""<report><package name="p"><class name="p/Sample" sourcefilename="Sample.java">
            <method name="choose" desc="()I"><counter type="INSTRUCTION" covered="1" missed="2"/></method>
            <method name="size" desc="(I)I"><counter type="INSTRUCTION" covered="3" missed="0"/></method>
            </class></package></report>"""
        rows = parse_report(HEADER + "choose p.Sample 1 33.3% 1.3\nsize p.Sample 1 100.0% 1.0\n")
        verify_xml(xml, rows, source)
        for case, data, records in [
                ("omitted method", xml, rows[:1]),
                ("duplicate row", xml, rows + rows[:1]),
                ("ambiguous overload", xml.replace(b'name="size"', b'name="choose"'), rows),
                ("incorrect coverage", xml, [dict(rows[0], coveragePercent=66.7), rows[1]])]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                verify_xml(data, records, source)

    def test_failed_archive_is_preserved_on_retry(self):
        with TemporaryDirectory() as temp:
            work = Path(temp)
            (work / "pom.xml").write_text("<project/>")
            (work / "Sample.java").write_text("package p; class Sample {}")
            jar = work / "fixture.jar"
            jar.touch()
            args = Namespace(project=work, source=Path("Sample.java"), jar=jar, out=work/"round", java="java")

            def nominal_success(command, cwd, stdout, stderr):
                stdout.write((HEADER + "choose p.Sample 8 100.0% 8.0\n").encode())
                return CompletedProcess(command, 0)

            with patch("forge.subprocess.run", side_effect=nominal_success) as upstream:
                self.assertEqual(1, execute(args))  # Output claims success, but JaCoCo XML is absent.
                result = args.out / "result.json"
                saved = result.read_bytes()
                self.assertEqual("invalid", json.loads(saved)["status"])
                with self.assertRaises(FileExistsError):
                    execute(args)
                self.assertEqual(saved, result.read_bytes())
                upstream.assert_called_once()


if __name__ == "__main__":
    unittest.main()
