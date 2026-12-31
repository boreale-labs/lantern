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
                                        c["size"], c["fat32"], c["as_folder"])
            self.assertEqual(got, c["files"], c["name"])

    def test_shape(self):
        """L-A.1-8, L-A.1-9, L-A.1-11: directly in the folder, names that leave room for .part, parts in order."""
        for c in VECTOR["cases"]:
            files = c["files"]
            self.assertEqual(sum(f["size"] for f in files), c["size"], c["name"])
            for f in files:
                self.assertTrue(f["path"].startswith(c["folder"]), c["name"])
                self.assertIsNone(client.path_problem(f["path"]), c["name"])
                below = f["path"][len(c["folder"]):].split("/")
                self.assertEqual(len(below), 2 if c["as_folder"] and len(files) > 1 else 1, c["name"])
                for part in below:
                    self.assertLessEqual(len((part + ".part").encode()), 255, c["name"])
                if c["fat32"]:
                    self.assertLessEqual(f["size"], client.NUP_PART, c["name"])
            if len(files) > 1:
                ends = [f"{i:02d}" if c["as_folder"] else f".{i + 1:03d}" for i in range(len(files))]
                self.assertTrue(all(f["path"].endswith(e) for f, e in zip(files, ends)), c["name"])

    def test_nup_folder(self):
        """L-A.1-4: a nup's parts as a folder of 00, 01…"""
        for c in VECTOR["nup_folder"]:
            got = client.nup_files(c["title"], c["app_id"], c["version_code"], c["size"], c["fat32"], as_folder=True)
            self.assertEqual(got, c["files"], c["name"])
            self.assertEqual(sum(f["size"] for f in got), c["size"], c["name"])


if __name__ == "__main__":
    unittest.main()
