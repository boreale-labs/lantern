"""What slows a download (SPEC.md § 5.10, § 6.7), on the reference server, with the suite, which fails the servers that
get it wrong; and its vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from test_account import Case, device
from test_conformance import USERS, Running, run_suite

from server import lantern_server as ls
from server import telemetry

V1 = "/api/lantern/v1"
CONSOLE, APP = "k7Xc2Rj9TqLw4VbZs81NfA", "org.example.exampleshelf"
PEOPLE = {**USERS, "users": [{**u, "scopes": ["library", "account"]} if u["name"] in ("lea", "ines") else u
                             for u in USERS["users"]]}
SWITCH = device("Lea's Switch", "library", "account")
GROUP = {"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000, "slowed_by": {"network": 8}}
TRANSFERS = {"first_week": "2026-W51", "last_week": "2026-W52", "groups": [GROUP]}


class Pace(Case):
    def file(self, token):
        app = self.ok(self.srv.get(V1 + "/apps", token))["items"][0]
        return app["file"].replace("<base>", "/api/lantern")

    def pace(self, path, token, method="GET"):
        status, headers, _ = self.srv.request(path, token, method=method)
        self.assertEqual(status, 200)
        return headers.get("Lantern-Pace")

    def test_a_limit_is_told_to_its_account_alone(self):
        """L-6.7-1 to L-6.7-3: only once it held bytes back, never on a HEAD, never to another account."""
        self.srv = self.running(PEOPLE)
        lea, ines = self.srv.pair("lea", SWITCH), self.srv.pair("ines", SWITCH)
        path = self.file(lea)
        self.assertIsNone(self.pace(path, lea))
        self.srv.server.rates = ls.Rates({"lea": 1 << 40})
        self.assertIsNone(self.pace(path, lea), "a limit that is not reached slows nobody")
        self.srv.server.rates.reached["lea"] = time.monotonic()
        self.assertEqual(self.pace(path, lea), "limited;on=account")
        self.assertIsNone(self.pace(path, lea, "HEAD"))
        self.assertIsNone(self.pace(path, ines))

    def test_the_lower_limit_is_said(self):
        """L-6.7-2: of two limits that hold bytes back, the one that weighs; an old one is forgotten."""
        for limits, said in (({None: 100, "lea": 50}, "limited;on=account"), ({None: 50, "lea": 100}, "limited")):
            rates = ls.Rates(limits)
            rates.reached = dict.fromkeys(limits, time.monotonic())
            self.assertEqual((rates.pace("lea"), rates.pace("ines"), rates.pace(None)), (said, "limited", "limited"))
            rates.reached = dict.fromkeys(limits, time.monotonic() - ls.PACE_FRESH - 1)
            self.assertIsNone(rates.pace("lea"))

    def test_bytes_are_slowed(self):
        """L-6.7-5: slowed, a quarter of a second's at a time, and shared by the connections of one limit."""
        rates, slept = ls.Rates({None: 1000}), []
        self.assertEqual((rates.step(None), ls.Rates().step(None)), (250, ls.CHUNK))
        with mock.patch.object(ls.time, "sleep", slept.append), mock.patch.object(ls.time, "monotonic", lambda: 100.0):
            for account in ("lea", "ines", None):
                rates.take(250, account)
            self.assertEqual((slept, rates.pace("lea")), ([0.25, 0.5], "limited"))

    def test_the_suite(self):
        """The suite reads the header, and fails a server that tells an account's limit to nobody in particular."""
        self.srv = Running()
        self.addCleanup(self.srv.close)
        for said, line in (("limited;for=60", "PASS"), ("limited;on=account", "FAIL"), ("throttled", "WARN")):
            with mock.patch.object(ls.Handler, "pace", lambda handler, account, said=said: said):
                self.assertRegex(run_suite(self.srv.url)[1], rf"{line}  § 6\.7\s+files\.pace ")
        self.assertRegex(run_suite(self.srv.url)[1], r"SKIP  § 6\.7\s+files\.pace ")


class Transfers(Case):
    def send(self, transfers, **more):
        doc = {"schema": 1, "consent": "Zk3vQ0s1T9bXhR7mWc2LpA", "uses": ["view", "history"], "history_days": 30, "refused": [],
               "app": {"name": "ExampleShelf", "version": "2.7.0"}, "transfers": transfers, **more}
        return self.srv.request(f"{V1}/telemetry/{CONSOLE}/{APP}?platform=switch", self.lea, method="PUT", data=doc)

    def start(self, **options):
        self.srv = self.running(PEOPLE, telemetry={"uses": telemetry.USES, **options})
        self.lea = self.srv.pair("lea", SWITCH)

    def test_kept_and_never_in_the_history(self):
        """L-5.10-64: the document alone holds it; and stopping the section erases it (L-5.10-28)."""
        self.start()
        self.ok(self.send(TRANSFERS), 201)
        entry = self.ok(self.send({**TRANSFERS, "groups": [{**GROUP, "downloads": 13}]}))
        self.assertEqual(entry["sections"], ["transfers"])
        kept = self.srv.server.telemetry.doc["entries"][0]
        self.assertEqual(kept["document"]["transfers"]["groups"][0]["downloads"], 13)
        self.assertNotIn("9400000", json.dumps(kept["history"]))
        path = f"{V1}/telemetry/{CONSOLE}/{APP}"
        self.assertEqual(self.srv.request(path + "/transfers", self.lea, method="DELETE")[0], 204)
        self.assertNotIn("transfers", self.ok(self.srv.get(path, self.lea))["telemetry"])

    def test_not_for_rankings_alone(self):
        """L-5.10-44: rankings read play and apps."""
        self.start()
        entry = self.ok(self.send(TRANSFERS, uses=["rankings"], rankings_accounts=5), 201)
        self.assertEqual(entry["sections"], [])

    def test_a_server_that_does_not_ask_for_it(self):
        """L-5.10-21, L-5.10-4: an older server keeps nothing of it, and a client asks nothing."""
        self.start(sections=("system", "apps", "homebrew", "play"))
        self.assertEqual(self.ok(self.send(TRANSFERS), 201)["sections"], [])
        said = self.ok(self.srv.get(V1, self.lea))["telemetry"]
        self.assertNotIn("transfers", client.telemetry_plan(said, 30)["ask"]["sections"])

    def test_added_it_is_asked_alone(self):
        """L-5.10-10: who agreed to the other sections is asked for this one, and it is not sent until then."""
        before = {"sections": ["system", "play"], "uses": ["view"]}
        plan = client.telemetry_plan({**before, "sections": [*before["sections"], "transfers"]}, None, {"told": before, **before})
        self.assertEqual(plan, {"ask": {"sections": ["transfers"], "uses": []}, "send": before})


class Vectors(unittest.TestCase):
    """vectors/transfers.json against conformance/lantern_client.py, server/telemetry.py and the schemas."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((ROOT / "vectors" / "transfers.json").read_text(encoding="utf-8"))
        schemas = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "schemas" / "v1").glob("*.json")]
        registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas)
        cls.schema = Draft202012Validator(
            {"$ref": "https://lantern.boreale.dev/schemas/v1/common.json#/$defs/telemetry_transfers"}, registry=registry)

    def test_pace(self):
        """L-6.7-7."""
        for p in self.doc["pace"]:
            with self.subTest(p["name"]):
                self.assertEqual(client.read_pace(p["value"]), p["reads"])

    def test_made(self):
        """L-5.10-60 to L-5.10-62; and a server takes what is made."""
        for c in self.doc["causes"]:
            with self.subTest(c["name"]):
                self.assertEqual(client.slowed_by(c["download"]), c["cause"])
        for s in self.doc["sections"]:
            with self.subTest(s["name"]):
                self.assertEqual(client.transfer_groups(s["downloads"]), s["groups"])
                sent = {**TRANSFERS, "groups": s["groups"]}
                self.assertEqual(telemetry.read_transfers(sent), sent)
                self.schema.validate(sent)

    def test_received(self):
        """L-5.10-20, L-5.10-63."""
        for r in self.doc["received"]:
            with self.subTest(r["name"]):
                if "kept" in r:
                    self.assertEqual(telemetry.read_transfers(r["transfers"]), r["kept"])
                    self.schema.validate(r["kept"])
                else:
                    with self.assertRaises(telemetry.Refused) as e:
                        telemetry.read_transfers(r["transfers"])
                    self.assertEqual((e.exception.status, e.exception.code), (r["status"], r["code"]))


if __name__ == "__main__":
    unittest.main()
