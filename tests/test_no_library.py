"""A server with no library (SPEC.md § 6), on the reference server, with the suite.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

from test_account import Case, device
from test_conformance import run_suite
from test_telemetry import PEOPLE, V1

SWITCH = device("Lea's Switch", "library", "saves", "account")
PLAYERS = {**PEOPLE, "users": [{**u, "scopes": ["library", "saves", "account"]} if u["name"] == "lea" else u
                              for u in PEOPLE["users"]]}


class NoLibrary(Case):
    def start(self):
        self.srv = self.running(PLAYERS, games=False)
        self.token, self.seed, self.key = self.srv.pair_keyed("lea", SWITCH)

    def signed(self, path, headers=None):
        return self.srv.signed(path, self.token, self.seed, headers=headers)

    def test_what_it_says(self):
        """L-6-1, L-6-3: the library and its parts at 0, the scope kept, the rest offered."""
        self.start()
        said = self.ok(self.signed("/.well-known/lantern"))
        self.assertEqual([said["features"][f] for f in ("library", "changes", "sections")], [0, 0, 0])
        self.assertIn("library", said["account"]["scopes"])
        self.assertEqual((said["features"]["homebrew"], said["features"]["saves"]), (1, 1))

    def test_its_routes(self):
        """L-6-2: 404 not_found, never 401 or 403, with a token or without."""
        self.start()
        for ask in (self.signed, self.srv.get):
            for path in ("/apps", "/changes"):
                answer = ask(V1 + path)
                self.assertEqual((answer[0], json.loads(answer[2])["code"]), (404, "not_found"), path)

    def test_homebrew_files(self):
        """L-6-4: a homebrew's files are served all the same."""
        self.start()
        headers = {"Lantern-Platform": "switch"}
        page = self.ok(self.signed(V1 + "/homebrew", headers))
        entry = self.ok(self.signed(V1 + f"/homebrew/{page['items'][0]['id']}", headers))
        package = entry["package"]
        answer = self.signed(package["file"], headers)
        self.assertEqual((answer[0], len(answer[2])), (200, package["size"]))

    def test_the_suite(self):
        """L-6-1, L-6-2: the suite passes such a server, which reaches Lantern Core."""
        self.start()
        code, report = run_suite(self.srv.url, "--token", self.token, "--key", self.key)
        self.assertEqual((code, [x for x in report.splitlines() if x.startswith("FAIL")]), (0, []), report)
        self.assertRegex(report, r"PASS  § \S+\s+features.no-library ", report)
        self.assertRegex(report, r"Levels reached[^\n]*Lantern Core", report)


if __name__ == "__main__":
    unittest.main()
