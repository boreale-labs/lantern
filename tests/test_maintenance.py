"""A server's maintenance (SPEC.md § 4.4), on the reference server, with the suite, and its vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_account import Case, device
from test_conformance import USERS, Running, run_suite

from server import lantern_server as ls

V1 = "/api/lantern/v1"
PEOPLE = {**USERS, "users": [{**u, "scopes": ["library", "admin"] if u["name"] == "lea" else ["library", "account"]}
                             if u["name"] in ("lea", "ines") else u for u in USERS["users"]]}
SWITCH, ADMIN = device("Ines's Switch", "library", "account"), device("Lea's Switch", "library", "admin")
WORDS = {"en": "The shelf moves.", "fr": "L’étagère déménage."}


class Server(Case):
    def private(self):
        self.srv = self.running(PEOPLE)
        self.m = self.srv.server.maintenance
        self.ines, self.lea = self.srv.pair("ines", SWITCH), self.srv.pair("lea", ADMIN)

    def said(self, token=None, **headers):
        return self.ok(self.srv.request(V1 + "/", token, headers))

    def closed(self, path, token=None, **more):
        status, headers, body = self.srv.request(V1 + path, token, **more)
        doc = json.loads(body)
        self.assertEqual((status, doc["code"]), (503, "maintenance"), doc)
        self.assertEqual(int(headers["Retry-After"]), doc["maintenance"]["retry"])
        return doc

    def test_planned(self):
        """L-4.4-1, L-4.4-6: said to the people of the server alone, and nothing is closed."""
        self.private()
        start = time.time() + 3600
        self.m.plan(start, start + 600, WORDS)
        self.assertEqual(self.said(self.ines)["maintenance"], {
            "active": False, "start": ls.utc(int(start) * 10 ** 9), "end": ls.utc(int(start + 600) * 10 ** 9),
            "text": WORDS["en"]})
        self.assertNotIn("maintenance", self.said())
        self.ok(self.srv.get(V1 + "/apps", self.ines))
        self.m.stop()
        self.assertNotIn("maintenance", self.said(self.ines))

    def test_under_way(self):
        """L-4.4-2 to L-4.4-4, L-4.4-6, L-4.4-8: the handshake goes on, its features unchanged; the rest is 503."""
        self.private()
        before = self.said(self.ines)
        self.m.plan(text=WORDS)
        doc = self.said(self.ines, **{"Accept-Language": "fr"})
        self.assertEqual({k: doc[k] for k in ("account", "features", "limits")},
                         {k: before[k] for k in ("account", "features", "limits")})
        self.assertEqual((doc["maintenance"]["text"], doc["language"], doc["maintenance"]["open"]),
                         (WORDS["fr"], "fr", ["events"]))
        self.assertNotIn("end", doc["maintenance"])
        self.assertEqual(self.closed("/apps", self.ines)["detail"], WORDS["en"])
        self.closed("/account", self.ines)
        self.closed("/changes", self.ines)
        self.assertEqual(self.srv.get(V1 + "/apps")[0], 401)
        self.assertEqual(self.srv.get(V1 + "/apps", "nobody's")[0], 401)
        self.assertEqual(set(self.said()["maintenance"]), {"active", "retry"})
        refused = self.closed("/pairing", method="POST", data={"schema": 1, "device": "A Switch", "scopes": ["library"]})
        self.assertEqual(set(refused["maintenance"]), {"active", "retry"})
        self.m.stop()
        self.ok(self.srv.get(V1 + "/apps", self.ines))

    def test_its_owner_keeps_everything(self):
        """L-4.4-12: the scope admin is served, and the handshake says so."""
        self.private()
        self.m.plan(text=WORDS)
        doc = self.said(self.lea)
        self.assertEqual(doc["maintenance"]["open"], [f for f, v in doc["features"].items() if v])
        for path in ("/apps", "/changes", "/admin/users"):
            self.ok(self.srv.get(V1 + path, self.lea))

    def test_it_ends_by_itself(self):
        """L-4.4-7, L-4.4-9, L-4.4-11: at its end, or after a day; `retry` falls after a near end."""
        told, clock = [], [1000.0]
        with mock.patch.object(ls.time, "time", lambda: clock[0]):
            m = ls.Maintenance(told.append)
            m.plan(2000, 3000)
            for now, state in ((1999, False), (2000, True), (2999, True), (3000, None)):
                clock[0] = now
                m.follow()
                m.follow()
                self.assertIs(m.state(now), state)
            self.assertEqual(told, [False, True, False])
            m.plan()
            for later, state in ((0, True), (ls.MAINTENANCE_LONGEST - 1, True), (ls.MAINTENANCE_LONGEST, None)):
                self.assertIs(m.state(3000 + later), state)
            m.plan(3000, 20000)
            self.assertTrue(all(300 <= m.document()["retry"] <= 900 for _ in range(200)))
            clock[0] = 19990
            drawn = {m.document()["retry"] for _ in range(500)}
            self.assertTrue(min(drawn) > 10 and max(drawn) <= 70 and len(drawn) > 20, drawn)
            with self.assertRaises(ValueError):
                m.plan(50, 50)

    def test_a_file_under_way(self):
        """L-4.4-10: its next ranges go on for the one who had begun it, until the grace ends."""
        self.private()
        path = self.ok(self.srv.get(V1 + "/apps", self.ines))["items"][0]["file"].partition("/v1")[2]
        part = {"Range": "bytes=0-9"}
        self.assertEqual(self.srv.request(V1 + path, self.ines, part)[0], 206)
        self.m.plan(grace=60)
        self.assertEqual(self.srv.request(V1 + path, self.ines, part)[0], 206)
        self.m.grace = 0
        self.closed(path, self.ines, headers=part)
        self.m.plan(grace=60)
        self.m.reads.clear()
        self.closed(path, self.ines, headers=part)

    def test_events(self):
        """L-4.4-13: a long poll, left open, hears that it begins and ends, without its words."""
        self.private()
        since = self.ok(self.srv.get(V1 + "/changes", self.ines))["since"]
        self.m.plan(text=WORDS)
        self.m.stop()
        got = self.ok(self.srv.get(V1 + f"/changes?since={since}&wait=0", self.ines))["events"]
        self.assertEqual([(e["event"], e["data"]) for e in got],
                         [("maintenance", {"schema": 1, "active": a, "spread": 60}) for a in (True, False)])

    def test_the_suite(self):
        """The suite passes the reference server in maintenance, gives it no level, and fails servers that get it wrong."""
        self.srv = Running()
        self.addCleanup(self.srv.close)
        m = self.srv.server.maintenance
        self.assertRegex(run_suite(self.srv.url)[1], r"SKIP  § 4\.4\s+maintenance\.said ")
        m.plan(time.time() + 3600, text=WORDS)
        code, report = run_suite(self.srv.url)
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § 4\.4\s+maintenance\.said ")
        self.assertIn("Lantern Core +titles", report)
        m.plan(text=WORDS)
        code, report = run_suite(self.srv.url)
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § 4\.4\s+maintenance\.closed ")
        self.assertIn("draft 0.11): none", report)
        right = ls.Maintenance.document
        for wrong in ({"end": "2020-01-01T00:00:00Z"}, {"retry": 0}):
            with mock.patch.object(ls.Maintenance, "document", lambda s, wrong=wrong: {**right(s), **wrong}):
                self.assertRegex(run_suite(self.srv.url)[1], r"FAIL  § 4\.(2|4)\s+(handshake|maintenance)\.")
        plain = ls.Problem(503, "unavailable", "Unavailable", None, {"Retry-After": "60"})
        with mock.patch.object(ls.Handler, "closed", mock.Mock(side_effect=lambda f, n, *a: (_ for _ in ()).throw(plain) if n == "apps" else None)):
            self.assertRegex(run_suite(self.srv.url)[1], r"FAIL  § 4\.4\s+maintenance\.closed ")

    def test_the_suite_on_a_private_server(self):
        """L-4.4-4, L-4.4-6, seen without a token; a planned maintenance told to anyone fails."""
        self.private()
        self.m.plan(text=WORDS)
        code, report = run_suite(self.srv.url)
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § 4\.4\s+maintenance\.refusals ")
        shown = {"active": False, "start": "2030-01-01T00:00:00Z"}
        with mock.patch.object(ls.Handler, "maintenance", lambda handler, prefs: (shown, None)):
            self.assertRegex(run_suite(self.srv.url)[1], r"FAIL  § 4\.4\s+maintenance\.said ")


class Client(unittest.TestCase):
    def test_vectors(self):
        """L-4.4-14, L-4.4-16: what a client reads, and when it may ask."""
        doc = json.loads((ROOT / "vectors" / "maintenance.json").read_text(encoding="utf-8"))
        now = datetime.fromisoformat(doc["now"].replace("Z", "+00:00"))
        for c in doc["cases"]:
            self.assertEqual(client.read_maintenance(c["maintenance"], now), c["reads"], c["name"])
        for c in doc["ask"]:
            read = client.read_maintenance(c["maintenance"], now)
            self.assertIs(client.may_ask(read, c["family"], c["waited"]), c["may"], c["name"])


if __name__ == "__main__":
    unittest.main()
