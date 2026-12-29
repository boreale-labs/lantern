"""What a server asks for (SPEC.md § 5.10) and where a pairing stands (§ 5.2), on the reference server, with the
suite, which fails the servers that get it wrong; and their vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_account import Case, device
from test_conformance import run_suite
from test_telemetry import APP, CONSOLE, PEOPLE, ROUTE, V1, document

from server import lantern_server as ls
from server import telemetry

USES = ("view", "statistics", "history")
REQUIRED, PROPOSED = ["system", "view"], ["play", "statistics"]
SWITCH = device("Lea's Switch", "library", "account")
LATER = datetime(2027, 1, 12, tzinfo=timezone.utc)


class Asks(Case):
    def start(self, required=REQUIRED, proposed=PROPOSED, **options):
        self.srv = self.running(PEOPLE, telemetry={"uses": USES, "required": required, "proposed": proposed, **options})
        self.kept = self.srv.server.telemetry

    def pair(self, agreed=("system", "view"), doc=SWITCH):
        return self.srv.pair("lea", {**doc, "agreed": list(agreed)})

    def at(self, moment):
        return mock.patch.object(telemetry.Telemetry, "now", staticmethod(lambda: moment))

    def send(self, token, doc=None, homebrew=APP):
        return self.srv.request(f"{ROUTE}/{CONSOLE}/{homebrew}", token, method="PUT",
                                data=json.dumps(doc or document(uses=["view"])).encode(),
                                headers={"Content-Type": "application/json", "Lantern-Platform": "switch"})

    def refused(self, answer):
        problem = json.loads(answer[2])
        self.assertEqual((answer[0], problem["code"]), (403, "agreement_required"), answer[2])
        self.assertEqual(problem["asks"], self.kept.asks())
        return problem

    def test_said_to_every_caller(self):
        """L-4.2-19, L-5.10-65, L-5.10-66: before any token, and what an account reads of telemetry."""
        self.start(history_days=90)
        anonymous = self.ok(self.srv.get("/.well-known/lantern"))
        self.assertEqual(anonymous["asks"], {"telemetry": {
            "sections": list(telemetry.SECTIONS), "uses": list(USES), "required": REQUIRED, "proposed": PROPOSED,
            "history_days": 90}})
        self.assertNotIn("telemetry", anonymous)
        mine = self.ok(self.srv.get("/.well-known/lantern", self.pair()))
        self.assertEqual(mine["asks"], anonymous["asks"])
        self.assertEqual((mine["telemetry"]["sections"], mine["telemetry"]["uses"], mine["limits"]["telemetry_history_days"]),
                         (anonymous["asks"]["telemetry"]["sections"], list(USES), 90))

    def test_nothing_until_its_owner_says_so(self):
        """L-5.10-67: every choice is optional by default, and the handshake has no asks."""
        self.srv = self.running(PEOPLE, telemetry={"uses": USES})
        self.assertNotIn("asks", self.ok(self.srv.get("/.well-known/lantern")))
        self.srv.pair("lea", SWITCH)

    def test_what_an_owner_cannot_set(self):
        """L-5.10-68, and a choice that is not offered, or in both lists."""
        for required, proposed in ((["system"], []), (["view", "rankings"], []), (["view"], ["view"]), ([], ["controllers"])):
            with self.assertRaises(ValueError, msg=(required, proposed)):
                telemetry.chosen(required, proposed, telemetry.SECTIONS, USES)
        self.assertEqual(telemetry.chosen(["view", "system"], ["play"], telemetry.SECTIONS, USES),
                         (["system", "view"], ["play"]))

    def test_a_pairing_without_what_is_required(self):
        """L-5.10-73, L-5.10-74: 403 without a required use, an invitation's too, which is not spent; never for a
        section."""
        self.start(required=["system", "view", "history"])
        route = V1 + "/pairing"
        for agreed in (None, [], ["system", "view"]):
            self.refused(self.srv.request(route, data={**SWITCH, **({} if agreed is None else {"agreed": agreed})}))
        for malformed in ("view", [7]):
            self.assertEqual(self.srv.request(route, data={**SWITCH, "agreed": malformed})[0], 400)
        _, invitation = self.srv.server.invitations.create("lea", ["library", "account"], ls.now_utc(600), 1)
        self.refused(self.srv.request(route, data={**SWITCH, "invitation": invitation["code"]}))
        self.ok(self.srv.request(route, data={**SWITCH, "invitation": invitation["code"], "agreed": ["view", "history"]}))

    def test_who_approves_sees_it(self):
        """§ 5.7: `agreed` in the pairings that wait, only what is required."""
        self.start()
        self.srv.start_pairing({**SWITCH, "agreed": ["view", "system", "play"]})
        admin = self.srv.pair("mila", device("Mila's phone", "admin", agreed=["view"]))
        [waiting] = self.ok(self.srv.get(V1 + "/admin/pairings", admin))["items"]
        self.assertEqual(waiting["agreed"], ["system", "view"])

    def test_held_and_freed(self):
        """L-5.10-75 to L-5.10-77: a day to send, then 403 everywhere but the handshake, the account and telemetry,
        until the device meets what is required again; nothing is erased or revoked."""
        self.start()
        token = self.pair()
        paired = datetime.now(timezone.utc)
        apps, account = V1 + "/apps", V1 + "/account"
        self.ok(self.srv.get(apps, token))
        with self.at(paired + timedelta(days=2)):
            self.refused(self.srv.get(apps, token))
            for path in ("/.well-known/lantern", account, ROUTE):
                self.ok(self.srv.get(path, token))
            self.ok(self.send(token), 201)
            self.ok(self.srv.get(apps, token))
            self.assertEqual(self.srv.request(f"{ROUTE}/{CONSOLE}/{APP}/system", token, method="DELETE")[0], 204)
            self.refused(self.srv.get(apps, token))
            self.assertEqual(len(self.ok(self.srv.get(ROUTE, token))["items"]), 1)
            self.ok(self.send(token, document(uses=["view"], consent="b8NwYf6JrD1uEo5SaHi7Mg")))
            self.ok(self.srv.get(apps, token))
            self.ok(self.send(token, document(uses=["statistics"]), "org.example.frostline-notes"), 201)
            self.refused(self.srv.get(apps, token))      # each app of the console has its own entry

    def test_not_held_for_what_is_proposed(self):
        """L-5.10-77: a proposed choice holds no one."""
        self.start(required=["view"], proposed=["system", "play", "statistics"])
        token = self.pair(["view"])
        with self.at(datetime.now(timezone.utc) + timedelta(days=2)):
            self.ok(self.send(token, document(uses=["view"], system=None, play=None, refused=["system", "play"])), 201)
            self.ok(self.srv.get(V1 + "/apps", token))

    def test_held_from(self):
        """L-5.10-78, L-5.10-82: a device paired before is held only from then."""
        self.start(held_from=LATER)
        self.assertEqual(self.ok(self.srv.get("/.well-known/lantern"))["asks"]["telemetry"]["held_from"], "2027-01-12T00:00:00Z")
        token = self.pair()
        with mock.patch.dict(self.srv.server.tokens.table()[ls.token_hash(token)], {"created": "2026-12-20T10:00:00Z"}):
            with self.at(LATER - timedelta(seconds=1)):
                self.ok(self.srv.get(V1 + "/apps", token))
            with self.at(LATER):
                self.refused(self.srv.get(V1 + "/apps", token))

    def test_without_the_scope_account(self):
        """L-5.10-83: a device that can send nothing is not held."""
        self.start()
        token = self.pair(doc=device("Lea's Switch", "library"))
        with self.at(datetime.now(timezone.utc) + timedelta(days=30)):
            self.ok(self.srv.get(V1 + "/apps", token))


class State(Case):
    def test_where_it_stands(self):
        """L-5.2-19, L-5.2-20: waiting, seen once the code was given, and how it ended."""
        srv = self.running(PEOPLE)
        desk = srv.server.pairing
        desk.interval = 0
        code = srv.start_pairing(SWITCH)
        status, _, body = srv.get(code["poll"])
        self.assertEqual((status, json.loads(body)["state"]), (202, "waiting"))
        self.assertTrue(0 < json.loads(body)["expires"] <= code["expires"])
        desk.prepare(desk.by_code(code["code"]), {"name": "lea"})
        state = self.ok(srv.get(code["poll"]), 202)
        self.assertEqual((state["state"], sorted(state)), ("seen", ["expires", "schema", "state"]))
        desk.refuse(desk.by_code(code["code"]))
        for _ in range(2):
            gone = self.ok(srv.get(code["poll"]), 410)
            self.assertEqual((gone["code"], gone["pairing"]), ("gone", "refused"))
        self.assertNotIn("pairing", self.ok(srv.get(V1 + "/pairing/p_unknown"), 410))

    def test_expired(self):
        """L-5.2-20: a code that expired says so; one that was collected does not."""
        srv = self.running(PEOPLE)
        desk = srv.server.pairing
        desk.interval = 0
        code = srv.start_pairing(SWITCH)
        done = srv.start_pairing(SWITCH)
        desk.approve(desk.by_code(done["code"]), "lea")
        self.ok(srv.get(done["poll"]))
        for entry in desk.pending.values():
            entry["until"] = 0
        self.assertEqual(self.ok(srv.get(code["poll"]), 410)["pairing"], "expired")
        self.assertNotIn("pairing", self.ok(srv.get(done["poll"]), 410))


class Suite(Case):
    def running_asks(self, **options):
        srv = self.running(PEOPLE, telemetry={"uses": USES, "required": REQUIRED, "proposed": PROPOSED, **options})
        return srv, srv.pair("lea", {**SWITCH, "agreed": ["system", "view"]})

    def test_passes_against_the_reference(self):
        srv, token = self.running_asks()
        code, report = run_suite(srv.url, "--token", token)
        self.assertEqual(code, 0, report)
        for cid in ("handshake.asks", "pairing.state", "pairing.agreement"):
            self.assertRegex(report, rf"PASS  § \S+\s+{cid} ")

    def fails(self, cid):
        srv, token = self.running_asks()
        code, report = run_suite(srv.url, "--token", token)
        self.assertEqual(code, 1, report)
        self.assertRegex(report, rf"FAIL  § \S+\s+{cid} ")

    def test_a_server_that_pairs_anyway(self):
        with mock.patch.object(telemetry, "lacking", lambda required, agreed: []):
            self.fails("pairing.agreement")

    def test_a_server_that_refuses_for_a_section(self):
        with mock.patch.object(telemetry, "lacking", lambda required, agreed: [c for c in required if c not in (agreed or [])]):
            srv = self.running(PEOPLE, telemetry={"uses": USES, "required": REQUIRED})
            token = srv.pair("lea", {**SWITCH, "agreed": ["system", "view"]})
            code, report = run_suite(srv.url, "--token", token)
            self.assertEqual(code, 1, report)
            self.assertRegex(report, r"FAIL  § \S+\s+pairing\.agreement ")

    def test_a_state_that_says_who(self):
        real = ls.Pairing.poll

        def chatty(desk, pid):
            doc = real(desk, pid)
            return doc if "token" in doc else {**doc, "user": "lea"}
        with mock.patch.object(ls.Pairing, "poll", chatty):
            self.fails("pairing.state")


class Vectors(unittest.TestCase):
    """vectors/asks.json against conformance/lantern_client.py and server/telemetry.py."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((ROOT / "vectors" / "asks.json").read_text(encoding="utf-8"))

    def test_pairings(self):
        for case in self.doc["pairings"]:
            got = client.pairing_plan(case["asks"], case["reads"], case["answer"])
            self.assertEqual(got, {k: case[k] for k in got}, case["name"])

    def test_requests(self):
        for case in self.doc["requests"]:
            self.assertEqual(telemetry.lacking(case["required"], case["agreed"]), case["lacks"], case["name"])

    def test_devices(self):
        def moment(text):
            return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None
        for case in self.doc["devices"]:
            self.assertEqual(telemetry.meets(case["required"], case["entries"]), case["meets"], case["name"])
            self.assertEqual(telemetry.held(case["required"], case["entries"], moment(case["paired"]), moment(case["now"]),
                                            moment(case["held_from"]), case["account"]), case["held"], case["name"])

    def test_polls(self):
        for case in self.doc["polls"]:
            got = client.pairing_state(case["status"], case["body"], case["counted"])
            self.assertEqual(got, {k: case[k] for k in got}, case["name"])


if __name__ == "__main__":
    unittest.main()
