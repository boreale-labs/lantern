"""The services a server requires and proposes (SPEC.md § 5.12) and saves closed to new ones (§ 9.1), on the
reference server, with the suite; and their vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_account import Case, device
from test_conformance import run_suite
from test_telemetry import PEOPLE, V1

from server import lantern_server as ls
from server import telemetry

SWITCH = device("Lea's Switch", "library", "saves")
SAVERS = {**PEOPLE, "users": [{**u, "scopes": ["library", "saves", "account"]} if u["name"] == "lea" else u
                              for u in PEOPLE["users"]]}


class Services(Case):
    def start(self, required=(), proposed=(), **options):
        self.srv = self.running(SAVERS, services={"required": list(required), "proposed": list(proposed)}, **options)

    def test_said_to_every_caller(self):
        """L-4.2-19, L-5.12-1: before any token; nothing while the owner sets nothing."""
        self.start()
        self.assertNotIn("asks", self.ok(self.srv.get("/.well-known/lantern")))
        self.start(required=["saves"])
        said = self.ok(self.srv.get("/.well-known/lantern"))["asks"]
        self.assertEqual(said, {"services": {"required": ["saves"], "proposed": []}})

    def test_what_an_owner_cannot_set(self):
        """L-5.12-1: a service not offered or admitting no level, or in both lists."""
        for required, proposed in ((["app_backups"], []), (["messages"], []), ([], ["telemetry"]), (["saves"], ["saves"])):
            with self.assertRaises(ValueError, msg=(required, proposed)):
                telemetry.services_chosen(required, proposed, ["saves", "messages", "telemetry"])

    def test_a_pairing_without_a_required_service(self):
        """L-5.12-9: 403 when the scope is asked and agreed_services lacks it; not when it is not asked."""
        self.start(required=["saves"])
        for agreed in (None, [], ["app_backups"]):
            answer = self.srv.request(V1 + "/pairing",
                                      data={**SWITCH, **({} if agreed is None else {"agreed_services": agreed})})
            problem = json.loads(answer[2])
            self.assertEqual((answer[0], problem["code"]), (403, "agreement_required"), answer[2])
            self.assertEqual(problem["asks"]["services"]["required"], ["saves"])
        self.assertEqual(self.srv.request(V1 + "/pairing", data={**SWITCH, "agreed_services": "saves"})[0], 400)
        self.srv.pair("lea", {**SWITCH, "agreed_services": ["saves"]})
        self.srv.pair("lea", device("Lea's Switch", "library"))

    def test_the_suite(self):
        """L-5.12-1, L-5.12-9: the suite passes the reference server that requires a service."""
        self.start(required=["saves"])
        code, report = run_suite(self.srv.url)
        self.assertEqual((code, [x for x in report.splitlines() if x.startswith("FAIL")]), (0, []), report)
        self.assertRegex(report, r"PASS  § \S+\s+pairing.agreement ", report)

    def test_saves_closed_to_new_ones(self):
        """L-9.1-4: limits.saves_new false; no new save, in one request or by an upload; the list still answers."""
        self.start(saves=ls.Saves(self.folder(), new=False))
        token = self.srv.pair("lea", SWITCH)
        self.assertIs(self.ok(self.srv.get("/.well-known/lantern", token))["limits"]["saves_new"], False)
        headers = {"Lantern-Platform": "switch", "Content-Type": "application/json"}
        title = V1 + "/saves/0100ABCD00010000"
        for route, data in ((title, b"PK"), (title + "/uploads", json.dumps(
                {"schema": 1, "size": 2, "sha256": "0" * 64}).encode())):
            answer = self.srv.request(route, token, method="POST", data=data, headers=headers)
            self.assertEqual((answer[0], json.loads(answer[2])["code"]), (403, "forbidden"), answer[2])
        self.assertEqual(self.ok(self.srv.get(V1 + "/saves", token))["saves"], [])

    def folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)


class Vectors(unittest.TestCase):
    doc = json.loads((ROOT / "vectors" / "asks.json").read_text(encoding="utf-8"))

    def test_services(self):
        for case in self.doc["services"]:
            got = client.services_plan(case["asks"], case["offers"], case["answer"])
            self.assertEqual(got, {k: case[k] for k in got}, case["name"])

    def test_service_requests(self):
        for case in self.doc["service_requests"]:
            self.assertEqual(telemetry.services_lacking(case["required"], case["scopes"], case["agreed_services"]),
                             case["lacks"], case["name"])


if __name__ == "__main__":
    unittest.main()
