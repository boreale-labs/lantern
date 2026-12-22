"""Telemetry (SPEC.md § 5.10), on the reference server, with the suite, which fails the servers that get it wrong; and
its vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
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
from test_conformance import EVERY_SCOPE, USERS, run_suite
from test_messages import GAME as MOSS_EMBER

from server import telemetry

V1 = "/api/lantern/v1"
ROUTE = V1 + "/telemetry"
APP, NOTES = "org.example.exampleshelf", "org.example.frostline-notes"
CONSOLE, OTHER = "k7Xc2Rj9TqLw4VbZs81NfA", "Hq3mUe5YpB0dWt6KoGx9Cr"
PEOPLE = {**USERS, "users": [{**u, "scopes": ["library", "account"]} if u["name"] in ("lea", "ines") else u
                             for u in USERS["users"]]}
SWITCH = device("Lea's Switch", "library", "account")
GAME = "0100ABCD00010000"
FIRST, SECOND = "Zk3vQ0s1T9bXhR7mWc2LpA", "b8NwYf6JrD1uEo5SaHi7Mg"
MONDAY = datetime(2026, 12, 21, 9, 30, 12, tzinfo=timezone.utc)      # of 2026-W52


def document(**more):
    doc = {"schema": 1, "consent": FIRST, "uses": ["view", "messages"], "refused": [],
           "app": {"name": "ExampleShelf", "version": "2.7.0"}, "system": {"model": "switch-oled", "version": "23.0.1"},
           "apps": [{"title_id": GAME, "app_id": GAME, "type": "base", "version_code": 0}],
           "play": {"first_week": "2026-W51", "last_week": "2026-W52", "partial": ["2026-W52"],
                    "titles": [{"title_id": GAME, "weeks": {"2026-W51": 340, "2026-W52": 20}}]}, **more}
    return {k: v for k, v in doc.items() if v is not None or k == "history_days"}


HISTORY = {"uses": ["view", "history"], "history_days": 365}


class Telemetry(Case):
    def start(self, uses=telemetry.USES, **options):
        self.srv = self.running(PEOPLE, telemetry={"uses": uses, **options})
        self.kept = self.srv.server.telemetry
        self.lea = self.srv.pair("lea", SWITCH)

    def at(self, moment):
        return mock.patch.object(telemetry.Telemetry, "now", staticmethod(lambda: moment))

    def send(self, doc=None, token=None, console=CONSOLE, homebrew=APP, platform="switch"):
        return self.srv.request(f"{ROUTE}/{console}/{homebrew}", token or self.lea, method="PUT",
                                data=json.dumps(doc or document()).encode(),
                                headers={"Content-Type": "application/json",
                                         **({"Lantern-Platform": platform} if platform else {})})

    def refused(self, answer, status, code):
        self.assertEqual((answer[0], json.loads(answer[2])["code"]), (status, code), answer[2])

    def listed(self, token=None):
        return self.ok(self.srv.get(ROUTE, token or self.lea))["items"]

    def read(self, console=CONSOLE, homebrew=APP):
        return self.ok(self.srv.get(f"{ROUTE}/{console}/{homebrew}", self.lea))

    def erase(self, path="", token=None):
        return self.srv.request(ROUTE + path, token or self.lea, method="DELETE")[0]

    def hello(self, token=None):
        return self.ok(self.srv.get(V1, token or self.lea))

    def test_off_until_its_owner_turns_it_on(self):
        """L-5.10-1: at 0, no limits, 404 on every route."""
        self.srv = self.running(PEOPLE)
        self.lea = self.srv.pair("lea", SWITCH)
        hello = self.hello()
        self.assertEqual(hello["features"]["telemetry"], 0)
        self.assertNotIn("telemetry", hello)
        self.assertNotIn("telemetry_size", hello["limits"])
        self.assertEqual((self.srv.get(ROUTE, self.lea)[0], self.send()[0], self.erase()), (404, 404, 404))

    def test_announced(self):
        """L-5.10-1, L-5.10-34: its sections, its uses and its limits; no limit to the history, none said."""
        self.start(uses=("view", "history"), days=90, history_days=None)
        hello = self.hello()
        self.assertEqual(hello["telemetry"], {"sections": list(telemetry.SECTIONS), "uses": ["view", "history"]})
        self.assertEqual(hello["limits"]["telemetry_days"], 90)
        self.assertNotIn("telemetry_history_days", hello["limits"])

    def test_the_scope_account(self):
        """L-5.10-25: the account's own, with the scope that already reads it; nobody without a token."""
        self.start()
        self.ok(self.send(), 201)
        plain = self.srv.pair("lea", device("Lea's Deck", "library"))
        self.assertEqual(self.hello(plain)["features"]["telemetry"], 0)
        self.assertEqual((self.srv.get(ROUTE, plain)[0], self.srv.get(ROUTE)[0]), (403, 401))
        self.assertEqual(self.ok(self.srv.get(V1 + "/account", self.lea))["totals"]["telemetry"], 1)
        for token in (self.srv.pair("ines", SWITCH), self.srv.pair("mila", EVERY_SCOPE)):
            self.assertEqual(self.listed(token), [])
            self.assertEqual(self.srv.get(f"{ROUTE}/{CONSOLE}/{APP}", token)[0], 404)
            self.assertEqual((self.erase(f"/{CONSOLE}/{APP}/view", token), self.erase(f"/{CONSOLE}/{APP}", token),
                              self.erase(token=token)), (404, 204, 204))
        self.assertEqual(len(self.listed()), 1)

    def test_kept_without_what_is_not_defined(self):
        """L-5.10-16, L-5.10-21, L-5.10-22: whole, in place of the last; the time to the minute."""
        self.start(uses=("view",))
        with self.at(MONDAY):
            entry = self.ok(self.send(document(serial="fictional")), 201)
        self.assertEqual((entry["uses"], entry["sections"], entry["device"], entry["received"]),
                         (["view"], ["system", "apps", "play"], "Lea's Switch", "2026-12-21T09:30:00Z"))
        kept = self.read()["telemetry"]
        self.assertNotIn("serial", json.dumps(self.kept.doc))
        self.assertEqual((kept["play"], kept["uses"]), (document()["play"], ["view"]))
        entry = self.ok(self.send(document(play=None, apps=[])))
        self.assertEqual((entry["sections"], self.read()["telemetry"]["apps"]), (["system", "apps"], []))
        self.assertEqual(len(self.listed()), 1)

    def test_one_per_console_and_app(self):
        """L-5.10-25: the last received first; no more than the server's own bound, and none dropped for it."""
        self.start()
        for console, homebrew in ((CONSOLE, APP), (OTHER, APP), (CONSOLE, NOTES)):
            self.ok(self.send(console=console, homebrew=homebrew), 201)
        self.ok(self.send())
        self.assertEqual([(i["console"], i["homebrew"]) for i in self.listed()],
                         [(CONSOLE, APP), (CONSOLE, NOTES), (OTHER, APP)])
        page = self.ok(self.srv.get(ROUTE + "?page_size=2", self.lea))
        rest = self.ok(self.srv.get(ROUTE + "?page_size=2&cursor=" + page["next"], self.lea))
        self.assertEqual((len(page["items"]), len(rest["items"]), rest["next"]), (2, 1, None))
        with mock.patch.object(telemetry, "ENTRIES", 3):
            self.refused(self.send(console=OTHER, homebrew=NOTES), 413, "too_large")
            self.ok(self.send())
        self.assertEqual((self.erase(), self.listed()), (204, []))

    def test_what_is_not_taken(self):
        """L-5.10-20, L-5.10-23: refused whole, what was kept stays."""
        self.start(uses=("view", "history"), size=65536)
        self.ok(self.send(document(uses=["view"])), 201)
        before = json.dumps(self.kept.doc)
        self.refused(self.send(platform=None), 400, "bad_request")
        self.refused(self.send(document(consent="short")), 400, "bad_request")
        self.refused(self.send(document(uses=["messages"])), 403, "forbidden")
        self.refused(self.send(document(homebrew=[{"name": "x" * 200}] * 400)), 413, "too_large")
        self.refused(self.send(console="short"), 400, "bad_request")
        self.assertEqual(json.dumps(self.kept.doc), before)

    def test_a_cap_hides_its_games(self):
        """L-5.10-26: a capped token reads the document without the games above its cap."""
        self.start()
        ember, other = MOSS_EMBER["title_id"], "0100FFFFFFFF0000"      # the library lacks the second
        doc = document(apps=[{"title_id": t, "app_id": t, "type": "base", "version_code": 0} for t in (ember, other)],
                       play={**document()["play"], "titles": [{"title_id": t, "weeks": {}} for t in (ember, other)]})
        self.ok(self.send(doc), 201)
        token, seed, _ = self.srv.pair_keyed("lea", SWITCH, rating_cap={"age": 3})
        for kept, games in ((self.read(), {ember, other}),
                            (self.ok(self.srv.signed(f"{ROUTE}/{CONSOLE}/{APP}", token, seed)), {other})):
            self.assertEqual({a["title_id"] for a in kept["telemetry"]["apps"]}, games)
            self.assertEqual({t["title_id"] for t in kept["telemetry"]["play"]["titles"]}, games)

    def test_a_choice_stopped(self):
        """L-5.10-28, L-5.10-30: at once, and for as long as the agreement is the same."""
        self.start()
        path = f"/{CONSOLE}/{APP}"
        self.ok(self.send(), 201)
        self.assertEqual((self.erase(path + "/messages"), self.erase(path + "/play")), (204, 204))
        self.assertNotIn("340", json.dumps(self.kept.doc["entries"]))
        for _ in range(2):
            entry = self.read()
            self.assertEqual((entry["uses"], entry["sections"], sorted(entry["stopped"])),
                             (["view"], ["system", "apps"], ["messages", "play"]))
            self.ok(self.send())
        entry = self.ok(self.send(document(consent=SECOND)))
        self.assertEqual((entry["stopped"], entry["uses"]), ([], ["view", "messages"]))
        self.assertEqual((self.erase(path + "/unknown_choice"), self.erase(f"/{OTHER}/{APP}/view")), (404, 404))

    def test_the_last_use_stopped_is_all_of_it(self):
        """L-5.10-29, L-5.10-31: erased, and 410 until its user agrees again."""
        self.start()
        self.ok(self.send(document(uses=["view", "downloads"])), 201)
        self.assertEqual(self.erase(f"/{CONSOLE}/{APP}/view"), 204)
        self.assertEqual(self.listed(), [])
        self.refused(self.send(), 410, "gone")
        self.assertEqual(self.listed(), [])
        self.ok(self.send(document(consent=SECOND)), 201)

    def test_a_device_gone_takes_its_telemetry(self):
        """L-5.10-33: signed out or revoked; another device's stays; an account deleted leaves nothing."""
        self.start()
        other = self.srv.pair("lea", {**SWITCH, "device": "Lea's other Switch"})
        self.ok(self.send(), 201)
        self.ok(self.send(token=other, console=OTHER), 201)
        self.assertEqual(self.srv.request(V1 + "/account/devices/current", self.lea, method="DELETE")[0], 204)
        self.assertEqual([i["console"] for i in self.listed(other)], [OTHER])
        self.refused(self.send(token=other), 410, "gone")

    def test_turned_off_still_erased(self):
        """L-5.10-5, L-5.10-42: no use left, 403 for a document, what is kept is read and erased; then 0."""
        self.start()
        self.ok(self.send(), 201)
        self.kept.uses = ("view",)
        self.assertEqual(self.read()["uses"], ["view"])
        self.kept.uses = ()
        hello = self.hello()
        self.assertEqual((hello["features"]["telemetry"], hello["telemetry"]["uses"]), (1, []))
        entry = self.read()
        self.assertEqual((entry["uses"], entry["telemetry"]["uses"], entry["telemetry"]["app"]), ([], [], document()["app"]))
        self.assertEqual(entry["sections"], ["system", "apps", "play"])
        code, report = run_suite(self.srv.url, "--token", self.lea)
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § \S+\s+telemetry\.list [^\n]*\n\s+1 entries, 1 without a use in effect")
        self.refused(self.send(), 403, "forbidden")
        self.assertEqual(self.erase(f"/{CONSOLE}/{APP}/play"), 204)
        self.assertEqual(self.read()["sections"], ["system", "apps"])
        self.assertEqual(self.erase(), 204)
        self.assertEqual(self.hello()["features"]["telemetry"], 0)
        self.assertEqual(self.srv.get(ROUTE, self.lea)[0], 404)

    def test_no_use_left_while_others_are_made(self):
        """L-5.10-42, L-5.10-43: the entry is still given, its document without what was kept for the uses that ended."""
        self.start(uses=("view", "messages"))
        self.ok(self.send(document(uses=["view"])), 201)
        self.kept.uses = ("messages",)
        entry = self.read()
        self.assertEqual((entry["uses"], entry["sections"]), ([], []))
        self.assertEqual(entry["telemetry"], {"consent": document()["consent"], "uses": [], "refused": [],
                                              "app": document()["app"]})
        code, report = run_suite(self.srv.url, "--token", self.lea)
        self.assertEqual(code, 0, report)

    def test_more_days_than_a_calendar_holds(self):
        """L-5.10-15, L-5.10-36: any number of days is taken, and given back as it was told."""
        self.start(history_days=None)
        for days in (800_000, (1 << 53) - 1):
            entry = self.ok(self.send(document(**{**HISTORY, "history_days": days})), 201 if days == 800_000 else 200)
            self.assertEqual(entry["history"]["days"], days)
            self.assertEqual(self.read()["telemetry"]["history_days"], days)
        code, report = run_suite(self.srv.url, "--token", self.lea)
        self.assertEqual(code, 0, report)

    def test_the_history(self):
        """L-5.10-36 to L-5.10-38: what changed, by the day it came, and whole weeks of play."""
        self.start(history_days=None)
        with self.at(MONDAY):
            entry = self.ok(self.send(document(**HISTORY)), 201)
            self.assertEqual(entry["history"], {"since": "2026-12-21", "days": 365})
        newer = document(**HISTORY, system={"model": "switch-oled", "version": "23.1.0"}, apps=[])
        with self.at(MONDAY + timedelta(days=1)):
            self.ok(self.send(newer))
            history = self.kept.doc["entries"][0]["history"]
            self.assertEqual([c for c in history["changes"] if c["day"] == "2026-12-22"], [
                {"day": "2026-12-22", "part": "system", "before": document()["system"], "after": newer["system"]},
                {"day": "2026-12-22", "part": "apps", "before": document()["apps"][0]}])
            self.assertEqual(history["play"], {"2026-W51": {GAME: 340}})
            self.assertEqual(self.erase(f"/{CONSOLE}/{APP}/play"), 204)
            self.assertEqual(self.kept.doc["entries"][0]["history"]["play"], {})
        with self.at(MONDAY + timedelta(days=2)):
            self.assertNotIn("history", self.ok(self.send(document(uses=["view"]))))
            self.assertNotIn("before", json.dumps(self.kept.doc))
            self.assertEqual(self.ok(self.send(document(**HISTORY)))["history"]["since"], "2026-12-23")

    # Rankings.

    def play(self, *games, minutes=60):
        """A play section of ten weeks, whole but the last, its games played in the week before."""
        return {"first_week": "2026-W43", "last_week": "2026-W52", "partial": ["2026-W52"],
                "titles": [{"title_id": g, "weeks": {"2026-W51": minutes}} for g in games]}

    def ranks(self, *games, accounts=1, uses=("rankings",), **more):
        return document(uses=list(uses), rankings_accounts=accounts, play=self.play(*games),
                        apps=[{"title_id": g, "app_id": g, "type": "base", "version_code": 0} for g in games], **more)

    def shelves(self, token=None, query=""):
        doc = self.ok(self.srv.get(V1 + "/sections" + query, token or self.lea))
        names = {a["id"]: a["title_id"] for a in self.ok(self.srv.get(V1 + "/apps", self.lea))["items"]}
        return {s["kind"]: [names[a] for a in s["apps"]] for s in doc["sections"]}, doc["sections"]

    def test_rankings_alone(self):
        """L-5.10-44, L-5.10-46: the number announced; only play and apps kept, in the history too."""
        self.start()
        self.assertEqual(self.hello()["limits"]["rankings_accounts"], 5)
        self.assertEqual(self.ok(self.send(document(uses=["view", "rankings", "history"], history_days=30,
                                                    rankings_accounts=5)), 201)["sections"], ["system", "apps", "play"])
        self.assertEqual(self.erase(f"/{CONSOLE}/{APP}/view"), 204)
        entry = self.read()
        self.assertEqual((entry["uses"], entry["sections"]), (["rankings", "history"], ["apps", "play"]))
        self.assertEqual(entry["telemetry"]["rankings_accounts"], 5)
        entry = self.ok(self.send(document(uses=["rankings", "history"], history_days=30, rankings_accounts=5)))
        self.assertEqual(entry["sections"], ["apps", "play"])
        self.assertNotIn("switch-oled", json.dumps(self.kept.doc))

    def test_a_lower_number_is_another_agreement(self):
        """L-5.10-49: not in effect below what its user was told, and in effect again once they agreed."""
        self.start(rankings_accounts=5)
        self.ok(self.send(self.ranks(GAME, accounts=5, uses=("view", "rankings"))), 201)
        self.kept.rankings_accounts = 3
        self.assertEqual((self.read()["uses"], self.read()["telemetry"]["uses"]), (["view"], ["view"]))
        self.assertNotIn("rankings_accounts", self.read()["telemetry"])
        self.refused(self.send(self.ranks(GAME, accounts=5), console=OTHER), 403, "forbidden")
        self.assertEqual(self.ok(self.send(self.ranks(GAME, accounts=3, consent=SECOND)))["uses"], ["rankings"])
        self.kept.rankings_accounts = 10
        self.assertEqual(self.read()["uses"], ["rankings"])

    def test_the_rankings_of_a_week(self):
        """L-5.10-51 to L-5.10-56, L-6.5-3: to an account alone, once a week, gone with the use; within a rating cap."""
        self.start(rankings_accounts=1)
        ines, plain = self.srv.pair("ines", SWITCH), self.srv.pair("lea", device("Lea's Deck", "library"))
        token, seed, _ = self.srv.pair_keyed("lea", SWITCH, rating_cap={"age": 3})
        orchard, tide, ember, comets = "0100E5F600050000", "0100C3D400040000", MOSS_EMBER["title_id"], "0100A1B200030000"
        with self.at(MONDAY):
            self.assertEqual(self.shelves()[1], [])
        self.kept.doc.pop("rankings")       # counted before anyone agreed
        with self.at(MONDAY):
            self.ok(self.send(self.ranks(orchard, tide, ember, GAME)), 201)
            self.ok(self.send(self.ranks(tide, ember, GAME), token=ines, console=OTHER), 201)
            by_kind, sections = self.shelves()
            order = [GAME, ember, tide, orchard]
            self.assertEqual(by_kind, {"most-played": order, "rising": order, "most-installed": order})
            self.assertEqual({k: v for k, v in sections[0].items() if k != "apps"}, {
                "id": "most-played", "title": "Most played", "kind": "most-played", "calculated": "2026-12-21",
                "period": {"first_week": "2026-W48", "last_week": "2026-W51"}})
            self.assertNotIn("period", sections[2])
            code, report = run_suite(self.srv.url, "--token", self.lea)
            self.assertEqual(code, 0, report)
            self.assertRegex(report, r"PASS  § \S+\s+sections\.rankings ")
            self.assertEqual((self.hello(plain)["features"]["sections"], self.srv.get(V1 + "/sections")[0]), (1, 401))
            self.assertEqual(self.shelves(query="?platform=android")[1], [])
            capped = self.ok(self.srv.signed(V1 + "/sections", token, seed))["sections"]
            hidden = {a["id"] for a in self.ok(self.srv.get(V1 + "/apps", self.lea))["items"]} - {
                a["id"] for a in self.ok(self.srv.signed(V1 + "/apps", token, seed))["items"]}
            self.assertTrue(hidden)
            self.assertFalse(hidden & {a for s in capped for a in s["apps"]})
            # What is stopped or sent since waits for the next count.
            self.assertEqual(self.erase(token=ines), 204)
            self.ok(self.send(self.ranks(orchard, tide, ember, GAME, comets)))
            self.assertEqual(self.shelves()[0]["most-played"], order)
        with self.at(MONDAY + timedelta(days=7)):
            self.assertEqual(self.shelves()[0]["most-installed"], [GAME, ember, comets, orchard, tide])
            self.kept.rankings_accounts = 2     # raised: counted again at once
            self.assertEqual(self.shelves()[1], [])
        self.kept.uses = ("view",)
        self.listed()
        self.assertNotIn("rankings", self.kept.doc)
        self.assertEqual((self.hello()["features"]["sections"], self.srv.get(V1 + "/sections", self.lea)[0]), (0, 404))

    def test_the_most_downloaded(self):
        """L-5.10-41: by the devices for which `downloads` is in effect; none where the activity is too short."""
        self.start(rankings_accounts=1)
        games = {}
        for a in self.ok(self.srv.get(V1 + "/apps?type=base&platform=switch", self.lea))["items"]:
            games.setdefault(a["title_id"], a)
        with self.at(datetime.now(timezone.utc)):
            self.ok(self.send(self.ranks(uses=("rankings", "downloads"))), 201)
        for title in list(games)[:3]:
            self.srv.server.activity.add("lea", self.kept.doc["entries"][0]["device_id"], "Lea's Switch", "download",
                                         platform="switch", title_id=title)
        week = datetime.now(timezone.utc) + timedelta(days=7)
        monday = (week - timedelta(days=week.weekday())).replace(hour=1)
        with self.at(monday):
            self.assertEqual(sorted(self.shelves()[0].get("most-downloaded", [])), sorted(list(games)[:3]))
        self.kept.doc.pop("rankings")
        self.srv.server.activity.days = 28
        with self.at(monday):
            self.assertNotIn("most-downloaded", self.kept.doc.get("rankings", self.srv.server.rankings()[0])["kinds"])

    def test_the_suite_sees_rankings_that_are_wrong(self):
        """The suite fails a server that counts who was told more accounts, and one that keeps for rankings what they
        do not read."""
        self.start(rankings_accounts=2)

        def fails():
            code, report = run_suite(self.srv.url, "--token", self.lea)
            self.assertEqual(code, 1, report)
            self.assertRegex(report, r"FAIL  § \S+\s+telemetry\.rankings ")
        with mock.patch.object(telemetry, "needed", lambda uses: telemetry.SECTIONS):
            fails()
        with mock.patch.object(telemetry, "in_effect", lambda uses, offered, *_: [u for u in uses if u in offered]):
            fails()

    def test_what_is_too_old(self):
        """L-5.10-34, L-5.10-36: a console silent for too long goes, unless its history has no limit on both sides."""
        self.start(days=30, history_days=None)
        with self.at(MONDAY):
            self.ok(self.send(), 201)
            self.ok(self.send(document(uses=["view", "history"], history_days=None), console=OTHER), 201)
        with self.at(MONDAY + timedelta(days=29)):
            self.assertEqual(len(self.listed()), 2)
        with self.at(MONDAY + timedelta(days=31)):
            self.assertEqual([i["console"] for i in self.listed()], [OTHER])
            self.kept.history_days = 10     # the server's own goes down
            self.assertEqual(self.listed(), [])

    def test_a_file_of_a_newer_schema(self):
        """Never written over: the family is not offered."""
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()), \
                contextlib.redirect_stdout(io.StringIO()):
            path = Path(tmp) / "telemetry.json"
            path.write_text('{"schema": 2, "entries": {}}')
            kept = telemetry.Telemetry(path, lambda p: None, lambda p, d: self.fail("written over"), uses=("view",))
            kept.write()
            self.assertFalse(kept.offered())

    def test_the_suite_sees_a_server_that_gets_it_wrong(self):
        """The suite fails one that puts back what was stopped, one that keeps what is not defined, and one that keeps
        a history its user no longer wants."""
        self.start()
        token = self.srv.pair("lea", SWITCH)

        def fails(cid):
            code, report = run_suite(self.srv.url, "--token", token)
            self.assertEqual(code, 1, report)
            self.assertRegex(report, rf"FAIL  § \S+\s+{cid} ")

        def forgetful(kept, e):
            kept.doc["entries"].remove(e)
        with mock.patch.object(telemetry.Telemetry, "end", forgetful):
            fails("telemetry.end")
        with mock.patch.object(telemetry, "fields", lambda value, what, required, optional: dict(value)):
            fails("telemetry.cycle")


class Vectors(unittest.TestCase):
    """vectors/telemetry.json against conformance/lantern_client.py and server/telemetry.py."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((ROOT / "vectors" / "telemetry.json").read_text(encoding="utf-8"))

    def test_minutes(self):
        """L-5.10-17"""
        for m in self.doc["minutes"]:
            with self.subTest(m["name"]):
                self.assertEqual(client.minutes_played(self.doc["sent"][m["document"]], m["title_id"], m["week"]),
                                 (m["minutes"], m["whole"]))

    def test_plans(self):
        """L-5.10-4, L-5.10-6, L-5.10-10, L-5.10-45, L-5.10-47, L-5.10-50"""
        for p in self.doc["plans"]:
            with self.subTest(p["name"]):
                self.assertEqual(client.telemetry_plan(p["telemetry"], p["history_days"], p["agreed"], p["rankings_accounts"]),
                                 {"ask": p["ask"], "send": p["send"]})

    def test_documents(self):
        """L-5.10-15, L-5.10-20, L-5.10-21"""
        for d in self.doc["documents"]:
            with self.subTest(d["name"]):
                if "kept" in d:
                    self.assertEqual({"schema": 1, **telemetry.read(d["document"])}, d["kept"])
                else:
                    with self.assertRaises(telemetry.Refused) as e:
                        telemetry.read(d["document"])
                    self.assertEqual((e.exception.status, e.exception.code), (d["status"], d["code"]))

    def test_rankings(self):
        """L-5.10-49, L-5.10-51, L-5.10-52, L-5.10-54: what a server counts."""
        r = self.doc["rankings"]
        day, names = date.fromisoformat(r["calculated"]), {(g["platform"], g["title_id"]): g["name"] for g in r["library"]}
        weeks = telemetry.period_of(day)
        self.assertEqual({"first_week": telemetry.week_of(weeks[0]), "last_week": telemetry.week_of(weeks[-1])}, r["period"])
        for c in r["cases"]:
            with self.subTest(c["name"]):
                entries = [{**e, "uses": telemetry.in_effect(e["uses"], telemetry.USES, e["rankings_accounts"], c["accounts"])}
                           for e in c["entries"]]
                got = telemetry.rankings(entries, c["accounts"], day, names, c["downloads"])
                self.assertEqual({k: [t for _, t in games] for k, games in got.items()}, c["rankings"])

    def test_entries(self):
        """L-5.10-43: each is a valid answer, the ones without a use too; what is sent needs one."""
        schemas = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "schemas" / "v1").glob("*.json")]
        registry = Registry().with_resources((s["$id"], Resource.from_contents(s)) for s in schemas)
        answer, sent = (Draft202012Validator({"$ref": f"https://lantern.boreale.dev/schemas/v1/{name}.json"}, registry=registry)
                        for name in ("telemetry-entry", "telemetry"))
        for e in self.doc["entries"]:
            with self.subTest(e["name"]):
                self.assertEqual([x.message for x in answer.iter_errors(e["entry"])], [])
                self.assertEqual(sent.is_valid({"schema": 1, **e["entry"]["telemetry"]}), bool(e["entry"]["uses"]))


if __name__ == "__main__":
    unittest.main()
