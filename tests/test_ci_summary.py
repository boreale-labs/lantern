"""The CI's job summaries (tools/ci_summary.py): the verdict first, from what
the run left behind, and a step that stopped is never a pass."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ci_summary  # noqa: E402

JUNIT = """<testsuites><testsuite time="61.5">
<testcase classname="test_a.A" name="test_fine" time="60"/>
<testcase classname="test_a.A" name="test_skip" time="0"><skipped message="needs zstd"/></testcase>
{}
</testsuite></testsuites>"""
BROKEN = '<testcase classname="test_a.A" name="test_broken" time="1"><failure message="1 != 2&#10;more"/></testcase>'


class Summaries(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def file(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")
        return str(self.root / name)

    def test_all_passed(self):
        run = self.file("run.txt", "PASS  § 1  a\n12 passed, 0 failed, 1 warning(s), 3 skipped; 40 requests.\n")
        out = ci_summary.tests_summary(self.file("junit.xml", JUNIT.format("")), [("public", run)])
        self.assertTrue(out.startswith("## ✅ Tests: 1 passed"), out)
        self.assertIn("| public | 12 | 3 |", out)
        self.assertIn("1 conformance warning:", out)
        self.assertIn("1 skipped · 1 min 02 s", out)

    def test_failures_first(self):
        run = self.file("run.txt", "FAIL  § 2.5   cors.headers   said\n11 passed, 1 failed, 0 warning(s), 3 skipped.\n")
        out = ci_summary.tests_summary(self.file("junit.xml", JUNIT.format(BROKEN)), [("public", run)])
        self.assertTrue(out.startswith("## ❌ Tests: 1 unit test and 1 conformance check failed"), out)
        self.assertIn("- `test_a.A.test_broken` · `1 != 2`", out)
        self.assertIn("- `§ 2.5 cors.headers said`", out)

    def test_a_step_that_stopped(self):
        out = ci_summary.tests_summary(self.file("junit.xml", JUNIT.format("")), [("private", str(self.root / "none.txt"))])
        self.assertTrue(out.startswith("## ❌ Tests: private did not finish"), out)
        self.assertTrue(ci_summary.tests_summary(str(self.root / "none.xml"), []).startswith("## ❌ Tests: the unit tests"))

    def test_the_run(self):
        out = ci_summary.run_summary("ok changes: success, expected success\nok site: skipped, expected skipped\n")
        self.assertTrue(out.startswith("## ✅ CI"), out)
        self.assertIn("nothing to check: site", out)
        out = ci_summary.run_summary("FAILED suite: failure, expected success\n")
        self.assertTrue(out.startswith("## ❌ CI: suite did not pass"), out)
        self.assertTrue(ci_summary.run_summary("").startswith("## ❌"))


if __name__ == "__main__":
    unittest.main()
