"""A Switch package placed for a launcher by a client that cannot install it (SPEC.md Annex A.1).

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client

VECTOR = json.loads((ROOT / "vectors" / "launcher-placement.json").read_text(encoding="utf-8"))


class Placement(unittest.TestCase):
    def test_eligibility(self):
        """L-A.1-7: only a first Switch package with no requires, and only where nothing can be installed."""
        for c in VECTOR["eligibility"]:
            self.assertEqual(client.launcher_placeable(c["app"], c["can_install"]), c["place"], c["name"])

    def test_vectors(self):
        """L-A.1-9, L-A.1-11: the vectors' names and parts are what the reference gives."""
        for c in VECTOR["cases"]:
            got = client.launcher_files(c["folder"], c["title"], c["app_id"], c["version_code"], c["format"],
                                        c["size"], c["fat32"])
            self.assertEqual(got, c["files"], c["name"])

    def test_shape(self):
        """L-A.1-8, L-A.1-9, L-A.1-11: under the folder, names that leave room for .part, parts 00, 01… that add up."""
        for c in VECTOR["cases"]:
            files = c["files"]
            self.assertEqual(sum(f["size"] for f in files), c["size"], c["name"])
            names = {f["path"][len(c["folder"]):].split("/")[0] for f in files}
            self.assertEqual(len(names), 1, c["name"])
            self.assertLessEqual(len((names.pop() + ".part").encode()), 255, c["name"])
            for f in files:
                self.assertTrue(f["path"].startswith(c["folder"]), c["name"])
                self.assertIsNone(client.path_problem(f["path"]), c["name"])
                if c["fat32"]:
                    self.assertLessEqual(f["size"], client.NUP_PART, c["name"])
            if len(files) > 1:
                self.assertEqual([f["path"].rsplit("/", 1)[1] for f in files],
                                 [f"{i:02d}" for i in range(len(files))], c["name"])


if __name__ == "__main__":
    unittest.main()
