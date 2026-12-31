# SPDX-License-Identifier: MIT
"""Plain HTTP on a local network (SPEC.md § 2.6): the vectors, the reference server and the suite."""
import json
import unittest

from conformance import lantern_client as client
from server import lantern_server as ls
from tests.test_conformance import Running, run_suite

VECTORS = json.loads((ls.Path(__file__).resolve().parent.parent / "vectors" / "server-addresses.json").read_text())


class Vectors(unittest.TestCase):
    def test_addresses(self):
        for c in VECTORS["cases"]:
            self.assertEqual(client.local_address(c["address"]), c["local"], c["name"])
            self.assertEqual(ls.is_local_address(c["address"]), bool(c["local"]), c["name"])

    def test_decisions(self):
        for c in VECTORS["decisions"]:
            got = client.plain_server(c["address"], c["source"], c["chosen"], c["signatures"])
            self.assertEqual(got, c["do"], c["name"])


class Server(unittest.TestCase):
    def setUp(self):
        self.srv = Running({"schema": 1, "users": []})
        self.addCleanup(self.srv.close)

    def turn_on(self):
        self.srv.server.plain_lan = self.srv.server.bound_only = True

    def refused(self, path, headers=None, data=None):
        status, _, body = self.srv.request(path, headers=headers, data=data)
        return status, json.loads(body)["code"]

    def test_forwarded_and_keyless(self):
        self.turn_on()
        for header in ("X-Forwarded-For", "Forwarded"):
            self.assertEqual(self.refused("/.well-known/lantern", {header: "203.0.113.9"}), (403, "https_required"))
        pairing = {"schema": 1, "device": "Lea's Switch", "scopes": ["library"]}
        self.assertEqual(self.refused("/api/lantern/v1/pairing", data=pairing), (400, "key_required"))

    def test_off_and_on(self):
        with self.assertRaises(ValueError):
            ls.LanternServer(("0.0.0.0", 0), self.srv.lib, ls.Accounts(None))
        server = ls.LanternServer(("0.0.0.0", 0), self.srv.lib, ls.Accounts(None), plain_lan=True)
        self.addCleanup(server.server_close)
        self.assertTrue(server.plain_lan and server.bound_only)

    def test_suite(self):
        self.turn_on()
        code, report = run_suite(self.srv.url, "--plain-lan")
        fails = [line for line in report.splitlines() if line.startswith("FAIL")]
        self.assertEqual((code, fails), (0, []), report)
        for check in ("transport.plain-forwarded", "transport.plain-bound", "transport.plain-key", "pairing.waiting"):
            self.assertRegex(report, rf"(PASS|WARN)  § \S+\s+{check}\b")


if __name__ == "__main__":
    unittest.main()
