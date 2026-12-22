"""What an administrator's message holds beyond a text (SPEC.md § 5.9): blocks, image, buttons, answers, the choice by
telemetry and what was seen; on the reference server, with the suite, which fails the servers that get them wrong.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import copy
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))
sys.path.insert(0, str(ROOT / "tools"))

import lantern_client as client
from make_vectors import black_png
from test_account import Case, device
from test_conformance import EVERY_SCOPE, USERS, run_suite
from test_messages import ADMIN, GAME, NOWHERE, OWN, PEOPLE, READER, V1, draft

from server import lantern_server as ls
from server import parts

LATER = "2099-01-01T00:00:00Z"
CONSOLE, OTHER = "Q7rT2mXv9KpLw4ZsB1nYcE", "B2nYcEQ7rT2mXv9KpLw4Zs"
APP = "org.example.shelf"
RICH = [{"kind": "heading", "runs": [{"text": "New"}]},
        {"kind": "paragraph", "runs": [{"text": "A "}, {"text": "bold", "bold": True}, {"text": " word."}]},
        {"kind": "list", "items": [{"runs": [{"text": "One"}]}, {"runs": [{"text": "Two"}]}]}]
BODY = "New\n\nA bold word.\n\n- One\n- Two"
ANSWER = {"kind": "answer", "choices": [{"id": "yes", "label": "Yes"}, {"id": "no", "label": "No"}]}
FULL = device("Lea's Switch", "library", "messages", "account")
SHARING = {**PEOPLE, "users": [{**u, "scopes": [*u["scopes"], "account"]} if u["name"] in ("lea", "ines") else u
                               for u in PEOPLE["users"]]}


def shared(**more):
    return {"schema": 1, "consent": "c" * 22, "uses": ["view", "messages"], "refused": [],
            "app": {"name": "Shelf", "version": "1.0.0"}, "system": {"version": "22.0.0"}, **more}


class Parts(Case):
    def setUp(self):
        self.srv = self.running(SHARING, telemetry={"uses": ["view", "messages"]})
        self.lea, self.ines = self.srv.pair("lea", FULL), self.srv.pair("ines", READER)
        self.admin = self.srv.pair("mila", EVERY_SCOPE)

    def tell(self, status=201, user="lea", srv=None, admin=None, **more):
        doc = draft(**{**({"everyone": True} if user is None else {"user": user}), **more})
        return self.ok((srv or self.srv).request(ADMIN, admin or self.admin, data=doc), status)

    def first(self, token=None, srv=None):
        return self.ok((srv or self.srv).get(OWN, token or self.lea))["items"][0]

    def image(self, data=None, status=204):
        data = black_png(128, 72) if data is None else data
        sha = hashlib.sha256(data).hexdigest()
        self.ok(self.srv.request(f"{ADMIN}/images/{sha}", self.admin, method="PUT", data=data), status)
        return sha

    def recipients(self, mid, token=None):
        return self.ok(self.srv.get(f"{ADMIN}/{mid}/recipients", token or self.admin))["items"]

    def answer(self, mid, choice, token=None):
        return self.srv.request(f"{OWN}/{mid}/answer", token or self.lea, method="PUT", data={"schema": 1, "choice": choice})[0]

    def share(self, views, token=None):
        return self.srv.request(V1 + "/account", token or self.lea, method="PATCH", data={"schema": 1, "views": views})

    def saw(self, *ids, token=None, **more):
        return self.srv.request(OWN + "/read", token or self.lea, data={"schema": 1, "seen": list(ids), **more})[0]

    # What is announced.

    def test_what_the_owner_turned_off(self):
        """L-5.9-24 to L-5.9-26: not announced, refused, and left out of the messages written before."""
        sha = self.image()
        self.tell(body=BODY, rich=RICH, image={"sha256": sha}, actions=[ANSWER], display="banner", expires=LATER, level="info")
        self.tell(level="quiet")
        limits = self.ok(self.srv.get(V1 + "/", self.lea))["limits"]
        self.assertEqual(limits["message_actions"], list(parts.KINDS))
        self.assertTrue(limits["message_views"])
        self.srv.server.messages.share_views("lea", True)
        messages = self.srv.server.messages
        plain = ls.Messages(self.srv.lib, offered=())
        plain.sharing = messages.sharing
        self.srv.server.messages = plain
        limits = self.ok(self.srv.get(V1 + "/", self.lea))["limits"]
        self.assertEqual([k for k in limits if k.startswith("message_")], ["message_size", "message_days"])
        view = self.ok(self.srv.get(OWN, self.lea))
        self.assertNotIn("unread_quiet", view)
        self.assertEqual([m["level"] for m in view["items"]], ["info", "info"])
        for m in view["items"]:
            self.assertFalse({"rich", "image", "actions", "display"} & set(m))
        for more in ({"level": "quiet"}, {"display": "list"}, {"body": BODY, "rich": RICH}, {"actions": [ANSWER]},
                     {"image": {"sha256": sha}}):
            self.tell(400, **more)
        self.assertEqual(self.srv.request(f"{ADMIN}/images/{sha}", self.admin, method="PUT", data=b"x")[0], 404)
        self.assertEqual(self.srv.get(f"{OWN}/images/{sha}", self.lea)[0], 404)
        self.assertEqual(self.answer(view["items"][1]["id"], "yes"), 400)
        self.assertEqual((self.share(True)[0], self.share(False)[0]), (403, 200))
        self.assertNotIn("views", self.ok(self.srv.get(V1 + "/account", self.lea)))
        self.assertEqual(plain.table()["views"], [])        # L-5.9-58: turned off, everyone's are erased

    def test_an_account_has_none_of_it(self):
        """L-5.9-11."""
        sent = self.ok(self.srv.request(OWN, self.lea, data=draft(
            display="poster", rich=RICH, image={"sha256": "0" * 64}, actions=[ANSWER], targeted=True)), 201)
        self.assertFalse({"display", "rich", "image", "actions", "targeted"} & set(sent))

    def test_level_and_display(self):
        """L-5.9-33, and unread_quiet."""
        for more in ({"display": "banner"}, {"display": "poster"}, {"display": "loud"}, {"display": 3},
                     {"display": "brief", "level": "quiet"}, {"display": "poster", "level": "quiet", "expires": LATER}):
            self.tell(400, **more)
        self.assertEqual(self.tell(display="poster", expires=LATER)["display"], "poster")
        self.tell(level="quiet", display="list")
        view = self.ok(self.srv.get(OWN, self.lea))
        self.assertEqual((view["unread"], view["unread_quiet"]), (2, 1))
        totals = self.ok(self.srv.get(V1 + "/account", self.lea))["totals"]
        self.assertEqual((totals["unread"], totals["unread_quiet"]), (2, 1))

    def test_the_event(self):
        """L-18.2-3: the level and the count of quiet ones, never a part."""
        since = self.ok(self.srv.get(V1 + "/changes", self.lea))["since"]
        self.tell(level="quiet", body=BODY, rich=RICH, actions=[ANSWER])
        events = self.ok(self.srv.get(f"{V1}/changes?since={since}&wait=0", self.lea))["events"]
        data = next(e["data"] for e in events if e["event"] == "message")
        self.assertEqual((data["level"], data["unread"], data["unread_quiet"]), ("quiet", 1, 1))
        self.assertFalse({"rich", "actions", "body"} & set(data))

    # Blocks.

    def test_blocks(self):
        """L-5.9-34: the same text as body, character for character; what the text does not define is not kept."""
        given = copy.deepcopy(RICH)
        given[0]["color"] = "red"
        given[1]["runs"][0].update(bold=False, url="https://example.org/")
        self.tell(body=BODY, rich=given)
        self.assertEqual(self.first()["rich"], RICH)
        self.assertEqual(client.plain_rich(RICH), BODY)
        for body, rich in ((BODY + "\n", RICH), ("x", []), ("x", {}), ("x", ["x"]), ("x", [{"kind": "heading"}]),
                           ("x", [{"kind": "heading", "runs": [{"text": "x", "bold": 1}]}]),
                           ("x", [{"kind": "heading", "runs": [{"text": ["x"]}]}]), ("x", [{"kind": ["list"]}]),
                           ("\n\n".join("x" * 33), [{"kind": "heading", "runs": [{"text": "x"}]}] * 33)):
            self.tell(400, body=body, rich=rich)

    # Image.

    def test_an_image(self):
        """L-5.9-36, L-5.9-37: checked when it comes; read by who sees a message with it, and by an admin."""
        data = black_png(128, 72)
        sha = self.image(data)
        url = f"{OWN}/images/{sha}"
        self.tell(400, image={"sha256": "0" * 64})
        self.tell(400, image={"url": "https://example.org/a.png"})
        self.assertEqual([self.srv.get(url, t)[0] for t in (self.lea, self.admin, None)], [404, 200, 401])
        mid = self.tell(image={"sha256": sha})["id"]
        image = self.first()["image"]
        self.assertEqual((image["url"], image["width"], image["height"], image["size"]), (url, 128, 72, len(data)))
        status, headers, body = self.srv.get(url, self.lea)
        self.assertEqual((status, headers["Content-Type"]), (200, "image/png"))
        self.assertIn("private", headers["Cache-Control"])
        self.assertIsNone(client.message_image_problem(black_png(128, 72), image))
        self.assertEqual([self.srv.get(url, t)[0] for t in (self.ines, self.srv.pair("lea", device("Shelf", "library")))], [404, 403])
        self.assertNotIn("seen", self.srv.server.messages.table()["items"][0])      # L-5.9-39
        self.ok(self.srv.request(f"{OWN}/{mid}", self.lea, method="DELETE"), 204)
        self.assertEqual(self.srv.get(url, self.lea)[0], 404)

    def test_an_image_refused(self):
        """L-5.9-36."""
        for data in (b"", b"GIF89a" + bytes(20), black_png(1288, 72), black_png(128, 728), black_png(32, 72),
                     black_png(128, 72, animated=True), black_png(128, 72)[:-12]):
            self.image(data, 400)
        self.image(bytes(parts.IMAGE_SIZE + 1), 413)
        self.assertEqual(self.srv.request(f"{ADMIN}/images/{'0' * 64}", self.admin, method="PUT", data=black_png(64, 64))[0], 400)
        self.assertEqual(self.srv.request(f"{ADMIN}/images/{'A' * 64}", self.admin, method="PUT", data=black_png(64, 64))[0], 404)
        self.assertEqual(self.srv.request(f"{ADMIN}/images/{'0' * 64}", self.lea, method="PUT", data=b"x")[0], 403)
        self.assertEqual(self.srv.server.messages.table()["images"], {})

    def test_an_image_is_erased(self):
        """With its last message, or after a day without one."""
        messages = self.srv.server.messages
        used, waiting = self.image(), self.image(black_png(64, 64))
        self.tell(image={"sha256": used})
        self.tell(user="ines", image={"sha256": used})
        messages.table()["images"][waiting]["added"] = ls.now_utc(-2 * 86400)

        def purge():
            messages.purged = None
            messages.purge()
            return {p.name for p in messages.folder.iterdir()}
        self.assertEqual(purge(), {used})
        messages.table()["items"][0]["created"] = ls.now_utc(-91 * 86400)
        self.assertEqual(purge(), {used})
        messages.forget("ines")
        self.assertEqual(purge(), set())
        self.assertEqual(messages.table()["images"], {})

    # Buttons.

    def test_buttons(self):
        """L-5.9-26, L-5.9-45: a closed list, each of its form, three at most; the server names the game."""
        game = {k: GAME[k] for k in ("platform", "title_id")}
        self.tell(actions=[{"kind": "get_title", **game, "app_id": "0100EFEF00020800", "path": "/x"},
                           {"kind": "open_screen", "screen": "updates"}, {"kind": "link", "url": "https://example.org/a"}])
        self.assertEqual(self.first()["actions"], [
            {"kind": "get_title", **game, "app_id": "0100EFEF00020800", "name": "Moss & Ember"},
            {"kind": "open_screen", "screen": "updates"}, {"kind": "link", "url": "https://example.org/a"}])
        choices = ANSWER["choices"]
        for actions in ([], {}, ["x"], [{}], [{"kind": "run", "command": "x"}], [{"kind": ["link"]}], [{"kind": "open_title"}],
                        [{"kind": "open_title", **game, "title_id": 3}], [{"kind": "get_title", **game, "app_id": "?"}],
                        [{"kind": "open_homebrew", "platform": "switch", "homebrew": "../x"}],
                        [{"kind": "open_screen", "screen": "store"}], [{"kind": "open_screen", "screen": "account"}] * 4,
                        [ANSWER, ANSWER], [{**ANSWER, "choices": choices[:1]}], [{**ANSWER, "choices": choices * 2}],
                        [{**ANSWER, "choices": [choices[0], {"id": "NO", "label": "x"}]}],
                        [{**ANSWER, "choices": [choices[0], {"id": "no", "label": "a\nb"}]}],
                        [{**ANSWER, "choices": [choices[0], {"id": "no", "label": "é" * 41}]}],
                        [{"kind": "link", "url": "https://example.org/", "label": " "}], [{"kind": "link", "url": 3}],
                        [{"kind": "link", "url": "https://example.org\n"}]):
            self.tell(400, actions=actions)

    def test_the_links_of_the_vectors(self):
        """L-5.9-45: the server and a client agree on each."""
        for link in json.loads((ROOT / "vectors" / "messages.json").read_text(encoding="utf-8"))["links"]:
            with self.subTest(link["name"]):
                self.tell(201 if link["host"] else 400, actions=[{"kind": "link", "url": link["url"]}])

    def test_buttons_under_a_cap(self):
        """L-5.9-20: gone when the game is hidden and when nobody has it, alike; the others stay."""
        both = [{"kind": k, "platform": g["platform"], "title_id": g["title_id"]} for k, g in (("get_title", GAME), ("open_title", NOWHERE))]
        self.tell(actions=[*both, {"kind": "open_screen", "screen": "account"}])
        self.tell(actions=both)
        token, seed, _ = self.srv.pair_keyed("lea", READER, rating_cap={"age": 3})
        two, one = self.ok(self.srv.signed(OWN, token, seed))["items"]
        self.assertNotIn("actions", two)
        self.assertEqual([a["kind"] for a in one["actions"]], ["open_screen"])

    def test_a_button_tells_nothing(self):
        """L-5.9-12: a token without `library` does not learn whether the library has the game."""
        self.tell(actions=[{"kind": "open_title", "platform": g["platform"], "title_id": g["title_id"]} for g in (GAME, NOWHERE)])
        blind = self.srv.pair("lea", device("Shelf", "messages"))
        self.assertFalse(any("name" in a for a in self.first(blind)["actions"]))

    def test_an_answer(self):
        """L-5.9-46: one per account, the last; each account its own."""
        mid = self.tell(user=None, actions=[ANSWER], body="Shall we play?")["id"]
        self.assertEqual([self.answer(mid, c) for c in ("yes", "no", "no", "maybe", None, ["no"])], [204, 204, 204, 400, 400, 400])
        self.assertEqual(self.answer(self.tell()["id"], "yes"), 400)
        self.assertEqual(self.answer("m_nowhere", "yes"), 404)
        again = self.ok(self.srv.get(OWN, self.srv.pair("lea", READER)))["items"][1]
        self.assertEqual(again["actions"][0]["chosen"], "no")
        self.assertNotIn("chosen", self.first(self.ines)["actions"][0])
        listed = self.ok(self.srv.get(ADMIN, self.admin))["items"][1]
        self.assertNotIn("chosen", listed["actions"][0])
        given = {r["user"]: r.get("answer", {}).get("choice") for r in self.recipients(mid)}
        self.assertEqual((given["lea"], given["ines"]), ("no", None))
        self.assertRegex(next(r for r in self.recipients(mid) if r["user"] == "lea")["answer"]["time"], r":00Z$")

    # Whom it went to.

    def test_recipients(self):
        """An account that removed the message is listed as the others; an account's own message has none."""
        mid = self.tell(user=None)["id"]
        everyone = [r["user"] for r in self.recipients(mid)]
        self.ok(self.srv.request(f"{OWN}/{mid}", self.lea, method="DELETE"), 204)
        self.assertEqual([r["user"] for r in self.recipients(mid)], everyone)
        self.assertEqual(self.ok(self.srv.get(OWN, self.lea))["items"], [])
        mine = self.ok(self.srv.request(OWN, self.lea, data=draft()), 201)["id"]
        self.assertEqual(self.srv.get(f"{ADMIN}/{mine}/recipients", self.admin)[0], 404)
        self.assertEqual(self.srv.get(f"{ADMIN}/{mid}/recipients", self.lea)[0], 403)

    # Chosen by telemetry.

    def send(self, console=CONSOLE, homebrew=APP, token=None, status=201, **more):
        return self.ok(self.srv.request(f"{V1}/telemetry/{console}/{homebrew}?platform=switch", token or self.lea, method="PUT",
                                        data=shared(**more)), status)

    def choose(self, **chosen):
        return self.srv.server.tell_chosen("mila", chosen, {"body": "Your system is older than 23.0.1"})

    def test_chosen_by_telemetry(self):
        """L-5.9-48, L-5.9-49, L-5.10-22: once per account, for the consoles that share it for that use alone."""
        self.send()
        self.send(homebrew="org.example.guard")
        self.send(console=OTHER, uses=["view"])
        self.assertEqual(len(self.choose(lea=[CONSOLE, OTHER], ines=[CONSOLE], nobody=[CONSOLE])), 1)
        m = self.first()
        self.assertEqual((m["targeted"], m["targets"]), (True, [{"console": CONSOLE, "device": "Lea's Switch"}]))
        self.assertEqual(self.choose(lea=[OTHER]), [])
        self.assertNotIn("targeted", self.tell())
        for more in ({"targeted": True}, {"targeted": False}, {"targets": [{"console": CONSOLE, "device": "x"}]}):
            self.tell(400, **more)

    def test_the_choice_stopped(self):
        """L-5.9-51: however it stops, at once, in the messages kept too; the message stays."""
        ways = (lambda: self.srv.request(f"{V1}/telemetry/{CONSOLE}/{APP}/messages", self.lea, method="DELETE"),
                lambda: self.srv.request(f"{V1}/telemetry/{CONSOLE}/{APP}", self.lea, method="DELETE"),
                lambda: self.srv.request(V1 + "/telemetry", self.lea, method="DELETE"),
                lambda: self.srv.request(f"{V1}/telemetry/{CONSOLE}/{APP}?platform=switch", self.lea, method="PUT",
                                         data=shared(consent="z" * 22, uses=["view"])),
                lambda: self.srv.request(V1 + "/account/devices/current", self.lea, method="DELETE"))
        for n, way in enumerate(ways):
            with self.subTest(n):
                sent = self.srv.request(f"{V1}/telemetry/{CONSOLE}/{APP}?platform=switch", self.lea, method="PUT",
                                        data=shared(consent=str(n) * 22))
                self.assertIn(sent[0], (200, 201), sent[2])
                self.assertEqual(len(self.choose(lea=[CONSOLE])), 1)
                self.assertIn(way()[0], (200, 204))
                m = self.first(self.srv.pair("lea", READER))
                self.assertEqual((m["targeted"], "targets" in m), (True, False))
                self.assertNotIn(CONSOLE, json.dumps(self.srv.server.messages.table()))
                self.assertEqual(self.choose(lea=[CONSOLE]), [])
                if n == 3:
                    self.srv.request(V1 + "/telemetry", self.lea, method="DELETE")

    # What was seen.

    def test_seen(self):
        """L-5.9-53, L-5.9-57 to L-5.9-59: nothing before an agreement, the first time after, nothing once stopped."""
        mid = self.tell(user=None)["id"]

        def lea():
            return next(r for r in self.recipients(mid) if r["user"] == "lea")
        self.assertIs(self.ok(self.srv.get(V1 + "/account", self.lea))["views"], False)
        self.assertEqual(self.saw(mid, up_to=mid), 204)
        self.assertEqual(self.ok(self.srv.get(OWN, self.lea))["unread"], 0)       # up_to holds all the same
        self.assertEqual(lea(), {"user": "lea", "views": False})
        self.assertNotIn("seen", self.srv.server.messages.table()["items"][0])
        self.assertIs(self.ok(self.share(True))["views"], True)
        self.assertEqual(lea(), {"user": "lea", "views": True})
        self.assertEqual(self.saw(mid, "m_gone"), 204)
        first = lea()["seen"]
        self.assertRegex(first, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:00Z$")
        with mock.patch.object(ls, "now_utc", lambda offset=0: "2098-01-01T00:00:00Z"):
            self.srv.server.messages.saw("lea", {mid})
        self.assertEqual(lea()["seen"], first)
        self.assertEqual(next(r for r in self.recipients(mid) if r["user"] == "ines"), {"user": "ines", "views": False})
        self.assertNotIn("seen", json.dumps(self.ok(self.srv.get(OWN, self.lea))))
        self.assertIs(self.ok(self.share(False))["views"], False)
        self.ok(self.share(True))
        self.assertEqual(lea(), {"user": "lea", "views": True})

    def test_seen_is_not_read(self):
        """`seen` marks nothing as read, and an account's own message is not one it saw."""
        self.ok(self.share(True))
        mine = self.ok(self.srv.request(OWN, self.lea, data=draft()), 201)["id"]
        mid = self.tell()["id"]
        self.assertEqual(self.saw(mid, mine), 204)
        self.assertEqual(self.ok(self.srv.get(OWN, self.lea))["unread"], 1)
        self.assertEqual(["seen" in m for m in self.srv.server.messages.table()["items"]], [False, True])

    def test_seen_refused(self):
        for doc in ({}, {"seen": []}, {"seen": "m_1"}, {"seen": [1]}, {"seen": ["m"] * 101}, {"up_to": 3, "seen": ["m"]}):
            self.assertEqual(self.srv.request(OWN + "/read", self.lea, data={"schema": 1, **doc})[0], 400, doc)
        self.assertEqual([self.share(v)[0] for v in (None, "yes", 1)], [400] * 3)
        self.assertEqual(self.share(True, self.srv.pair("lea", device("Shelf", "library")))[0], 403)

    def test_erased_with_the_account(self):
        """L-5.7-7: answers, views and the agreement; an account of the same name inherits none."""
        make = {"schema": 1, "name": "camille", "scopes": READER["scopes"]}
        self.ok(self.srv.request(V1 + "/admin/users", self.admin, data=make), 201)
        token = self.srv.pair("camille", READER)
        mid = self.tell(user=None, actions=[ANSWER])["id"]
        self.ok(self.share(True, token))
        self.assertEqual((self.answer(mid, "yes", token), self.saw(mid, token=token)), (204, 204))
        self.ok(self.srv.request(V1 + "/admin/users/camille?confirm=camille", self.admin, method="DELETE"), 204)
        self.assertNotIn("camille", self.srv.state.read_text(encoding="utf-8"))
        self.ok(self.srv.request(V1 + "/admin/users", self.admin, data=make), 201)
        self.assertIs(self.ok(self.srv.get(V1 + "/account", self.srv.pair("camille", READER)))["views"], False)
        self.assertNotIn("camille", [r["user"] for r in self.recipients(mid)])


VECTORS = json.loads((ROOT / "vectors" / "messages.json").read_text(encoding="utf-8"))


class Vectors(unittest.TestCase):
    """vectors/messages.json against conformance/lantern_client.py and server/parts.py."""

    def test_rich(self):
        for v in VECTORS["rich"]:
            with self.subTest(v["name"]):
                plain = client.plain_rich(v["rich"])
                self.assertEqual(plain is not None, v["readable"])
                if v["status"] == 201:
                    self.assertEqual(plain, v["plain"])
                    parts.read_rich(v["rich"], 32, plain)
                else:
                    with self.assertRaises(ValueError):
                        parts.read_rich(v["rich"], 32, plain or "")

    def test_links_and_what_is_shown(self):
        """L-5.9-27 to L-5.9-33, L-5.9-40 to L-5.9-45, L-5.9-50."""
        for v in VECTORS["links"]:
            self.assertEqual(client.link_host(v["url"]), v["host"], v["name"])
        for v in VECTORS["shown"]:
            self.assertEqual(client.message_shown(v["message"], v["client"]), v["shown"], v["name"])

    def test_images(self):
        """L-5.9-38."""
        for v in VECTORS["images"]:
            self.assertEqual(client.message_image_problem(base64.b64decode(v["data"]), v["image"]), v["problem"], v["name"])


CHECKS = ("messages.parts", "messages.quiet", "messages.image", "messages.answer", "messages.views")


class Suite(Case):
    def suite(self, handler=ls.Handler, **options):
        srv = self.running(USERS, handler=handler, **options)
        token, _, key = srv.pair_keyed("mila", EVERY_SCOPE)
        return (*run_suite(srv.url, "--token", token, "--key", key, "--admin-writes"), srv)

    def fails(self, handler, cid):
        code, report, _ = self.suite(handler)
        self.assertEqual(code, 1, report)
        self.assertRegex(report, rf"FAIL  § \S+\s+{re.escape(cid)} ", report)

    def test_everything_announced(self):
        code, report, srv = self.suite()
        self.assertEqual(code, 0, report)
        for cid in CHECKS:
            self.assertRegex(report, rf"PASS  § \S+\s+{re.escape(cid)} ", report)
        self.assertEqual((srv.server.messages.table()["items"], srv.server.messages.table()["views"]), ([], []))

    def test_nothing_announced(self):
        """A server of texts alone is conformant, `+messages` included."""
        code, report, _ = self.suite(messages={"offered": ()})
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § \S+\s+messages\.parts ")
        for cid in CHECKS[1:]:
            self.assertRegex(report, rf"SKIP  § \S+\s+{re.escape(cid)} ", report)
        self.assertIn("+messages", report.split("Levels reached")[1].split("\n")[0])

    def test_a_part_lost_in_silence(self):
        """L-5.9-26."""
        class Quiet(ls.Handler):
            def parts_fields(self, doc, body):
                try:
                    return super().parts_fields(doc, body)
                except ls.Problem:
                    return dict.fromkeys(("display", "rich", "image", "actions"))
        self.fails(Quiet, "messages.parts")

    def test_an_image_for_everyone(self):
        """L-5.9-37."""
        class Open(ls.Handler):
            def message_image(self, query, sha):
                with mock.patch.object(self, "may", lambda family: True):
                    super().message_image(query, sha)
        self.fails(Open, "messages.image")

    def test_views_taken_without_agreement(self):
        """L-5.9-53, L-5.9-57."""
        class Curious(ls.Handler):
            def messages_read(self, query):
                self.server.messages.share_views(self.account["name"], True)
                super().messages_read(query)
        self.fails(Curious, "messages.views")

    def test_said_not_seen(self):
        """L-5.9-59: what is read, given as a view to the administrators."""
        class Tells(ls.Handler):
            def admin_message_recipients(self, query, mid):
                real = self.server.messages.recipients
                with mock.patch.object(self.server.messages, "recipients", lambda *a: [
                        {**r, "seen": "2026-12-22T18:42:00Z"} for r in real(*a)]):
                    super().admin_message_recipients(query, mid)
        self.fails(Tells, "messages.views")


class CommandLine(unittest.TestCase):
    def test_parts(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            ls.main(["--library", tmp, "--message-parts", "rich,sound"])


if __name__ == "__main__":
    unittest.main()
