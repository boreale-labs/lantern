"""Games left for a console (SPEC.md § 23) and the pages a web site links to (§ 24), on the reference server; the test
vectors of both.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import re
import sys
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_pickups as pickups
from test_account import V1, Case, device
from test_conformance import USERS

from server import lantern_server as ls
from server import links
from server import pickups as store

P = V1 + "/pickups"
ME = P + "/consoles/current"
SWITCH = {"Lantern-Platform": "switch"}
TALES, EMBER = "0100ABCD00010000", "0100EFEF00020000"      # PEGI 7, PEGI 16
NONE = "0100ABCD0FFF0000"
SITE = "https://games.example.org"
STATE = "n5Yw0Kq2Zr8Tb1Lx7cVd3f"
NAMES = {"mila": "ember-tide", "tom": "slow-harbor"}
TWO = {**USERS, "users": [*USERS["users"], {"name": "tom", "password": ls.hash_password("slow-harbor", 16),
                                            "scopes": ["library", "pickups", "events"], "state": "active"}]}


def vectors(name):
    return json.loads((ROOT / "vectors" / f"{name}.json").read_text(encoding="utf-8"))


class Vectors(unittest.TestCase):
    def test_pickups(self):
        doc = vectors("pickups")
        for s in doc["steps"]:
            self.assertEqual(store.step(s["from"], s["to"], s.get("reason")), s["server"], s)
        for c in doc["cases"]:
            does = pickups.pickup_action(c["pickup"], c["console"], c["accept"], c["capped"], c["held"])
            self.assertEqual(does, c["does"], c["name"])

    def test_links(self):
        doc = vectors("links")
        for c in doc["title"]:
            got = links.read_title(c["query"], ls.title_id_ok)
            self.assertEqual(got and {"platform": got[0], "title_ids": got[1]}, c["reads"], c["name"])
        for c in doc["share"]:
            got = links.read_share(c["query"])
            self.assertEqual(got and dict(zip(("platform", "origin", "state"), got, strict=True)), c["reads"], c["name"])
        for c in doc["typed"]:
            self.assertEqual(pickups.server_address(c["typed"]), c["keeps"], c["typed"])
        for c in doc["messages"]:
            self.assertEqual(pickups.read_shared_list(c["data"], c["origin"], c["from_window"], doc["expected"]),
                             c["takes"], c["name"])

    def test_too_many(self):
        ids = [f"0100{i:09X}000"[:13] + "000" for i in range(0, 2 * (links.SHARED + 1), 2)]
        expected = {"server": SITE, "platform": "switch", "state": STATE}
        whole = links.shared("switch", STATE, ids)
        self.assertEqual((len(whole["title_ids"]), whole["complete"]), (links.SHARED, False))
        self.assertFalse(pickups.read_shared_list(whole, SITE, True, expected)["complete"])
        self.assertIsNone(pickups.read_shared_list({**whole, "title_ids": ids}, SITE, True, expected))      # L-24.3-5

    def test_the_same_forms(self):
        """The client's title ids, and the server's."""
        for platform, tid in (("switch", TALES), ("switch", "0100ABCD00010800"), ("3ds", "0004000000ABCD00"), ("3ds", "0004000E00ABCD00"),
                              ("vita", "ABCD00001"), ("vita", "abcd00001"), ("ps4", "ABCD00001"), ("ps4", "ABC000001"), ("wiiu", "x.y_z-1"),
                              ("wiiu", "x y"), ("web", "x"), ("android", "org.example"), ("android", "example"), ("wiiu", "x\n"), ("switch", TALES + "\n")):
            self.assertEqual(pickups.title_id_ok(platform, tid), ls.title_id_ok(platform, tid), (platform, tid))


class Consoles(Case):
    def console(self, srv, user="mila", name="Living room Switch", accept="ask", cap=None, scopes=("library", "pickups", "events")):
        """(token, device id) of a console that said what it accepts."""
        code = srv.start_pairing(device(name, *scopes))
        srv.server.pairing.approve(srv.server.pairing.by_code(code["code"]), user, rating_cap=cap)
        token = json.loads(srv.get(code["poll"])[2])["token"]
        did = ls.device_id(ls.token_hash(token))
        if accept:
            self.ok(srv.request(ME, token, SWITCH, "PUT", {"schema": 1, "accept": accept}))
        return token, did

    def leave(self, srv, token, ids, consoles=None, status=201, client_id=None, **more):
        body = {"schema": 1, "client_id": client_id or ls.secrets.token_urlsafe(16), "platform": "switch", "title_ids": ids,
                **({"consoles": consoles} if consoles else {"all": True}), **more}
        return self.ok(srv.request(P, token, method="POST", data=body), status)

    def items(self, srv, token, query=""):
        return self.ok(srv.get(P + query, token))["items"]

    def say(self, srv, token, pid, state, status=200, **more):
        return self.ok(srv.request(f"{P}/{pid}/state", token, method="PUT", data={"schema": 1, "state": state, **more}), status)

    def why(self, doc):
        return [(x["title_id"], x["console"], x["reason"]) for x in doc["refused"]]


class Left(Consoles):
    def test_offered(self):
        """L-23-1: off when its owner says; it needs the scopes pickups and library, and an account."""
        srv = self.running(pickups=False)
        token = srv.pair("mila", device("Phone", "library", "pickups"))
        hello = self.ok(srv.get(V1 + "/", token))
        self.assertEqual(hello["features"]["pickups"], 0)
        self.assertNotIn("pickup_days", hello["limits"])
        self.ok(srv.get(P, token), 404)
        srv = self.running(pickups={"days": 7})
        for scopes, status in ((("library",), 403), (("pickups",), 403), (("library", "pickups"), 200)):
            token = srv.pair("mila", device("Phone", *scopes))
            self.assertEqual(self.ok(srv.get(V1 + "/", token))["features"]["pickups"], int(status == 200))
            self.ok(srv.get(P, token), status)
        self.assertEqual(self.ok(srv.get(V1 + "/", token))["limits"]["pickup_days"], 7)
        self.ok(srv.get(P), 401)

    def test_two_consoles(self):
        """L-23.2-2, L-23.3-3: each on its own, and each console says its own."""
        srv = self.running(TWO)
        a, ida = self.console(srv)
        b, idb = self.console(srv, name="Lea's Switch", accept="none")
        phone, idp = self.console(srv, name="Mila's phone", accept=None)
        client_id = "n5Yw0Kq2Zr8Tb1Lx"
        doc = self.leave(srv, phone, [TALES, NONE], [ida, idb, idp], client_id=client_id)
        self.assertEqual([(p["title_id"], p["console"], p["by"], p["name"]) for p in doc["items"]],
                         [(TALES, ida, "Mila's phone", "Frostline Tales")])
        self.assertEqual(self.why(doc), [(TALES, idb, "console"), (TALES, idp, "console"),
                                         *((NONE, c, "title") for c in (ida, idb, idp))])
        pid = doc["items"][0]["id"]
        self.say(srv, b, pid, "queued", 403)
        self.say(srv, phone, pid, "queued", 403)
        other, _ = self.console(srv, "tom")
        self.say(srv, other, pid, "queued", 404)                # L-23.3-3
        self.ok(srv.request(f"{P}/{pid}", other, method="DELETE"), 404)
        self.assertEqual(self.items(srv, other), [])            # L-23-2
        self.assertEqual(self.why(self.leave(srv, other, [TALES], [ida], 200)), [(TALES, ida, "console")])
        self.say(srv, a, pid, "queued")
        again = self.leave(srv, phone, [TALES, NONE], [ida, idb, idp], 200, client_id=client_id)
        self.assertEqual([p["state"] for p in again["items"]], ["queued"])      # L-23.2-4: as it now is
        self.leave(srv, phone, [TALES], [ida], 409, client_id=client_id)        # L-23.2-5
        self.say(srv, a, pid, "failed", reason="space")
        self.assertEqual(self.items(srv, a, "?console=current&state=open"), [])
        self.assertNotIn("expires", self.items(srv, a)[0])
        self.assertEqual(self.items(srv, phone)[0]["reason"], "space")
        self.assertEqual(self.items(srv, phone, "?platform=vita"), [])
        self.ok(srv.get(P + "?state=eaten", phone), 400)

    def test_all(self):
        """`all`: the consoles of the platform that accept one, when the request comes (L-23.2-1)."""
        srv = self.running()
        phone, _ = self.console(srv, name="Phone", accept=None)
        self.assertEqual(self.leave(srv, phone, [TALES], status=200), {"schema": 1, "items": [], "refused": []})
        _, ida = self.console(srv, accept="auto")
        self.console(srv, name="Lea's Switch", accept="none")
        vita, _ = self.console(srv, name="Vita", accept=None)
        self.ok(srv.request(ME, vita, {"Lantern-Platform": "vita"}, "PUT", {"schema": 1, "accept": "ask"}))
        self.assertEqual([p["console"] for p in self.leave(srv, phone, [TALES])["items"]], [ida])
        self.console(srv, name="A later one")
        self.assertEqual(len(self.items(srv, phone)), 1)

    def test_rating_cap(self):
        """L-23.1-4, L-23.2-3, L-23.3-6: what a cap hides is not in the library, for who leaves and for who lists."""
        srv = self.running()
        capped, idc = self.console(srv, name="The children's", cap={"age": 7})
        _, ida = self.console(srv)
        phone, _ = self.console(srv, name="Phone", accept=None)
        shown, hidden = TALES, EMBER
        self.ok(srv.request(ME, capped, SWITCH, "PUT", {"schema": 1, "accept": "auto"}), 403)
        doc = self.leave(srv, phone, [hidden, shown], [idc, ida])
        self.assertEqual(self.why(doc), [(hidden, idc, "rating_cap")])
        secret = next(p["id"] for p in doc["items"] if p["title_id"] == hidden)
        self.assertEqual({p["title_id"] for p in self.items(srv, capped)}, {shown})
        self.ok(srv.request(f"{P}/{secret}", capped, method="DELETE"), 404)
        self.assertEqual(self.why(self.leave(srv, capped, [hidden, NONE], [ida], 200)), [(hidden, ida, "title"), (NONE, ida, "title")])
        events = self.ok(srv.get(V1 + "/changes?wait=1&since=" + self.start(srv), capped))["events"]
        self.assertNotIn(hidden, json.dumps(events))
        # A game that left the library is not told to a capped token either.
        with mock.patch.dict(srv.lib.titles, clear=True), mock.patch.object(srv.lib, "refresh"):
            self.assertEqual((self.items(srv, capped), len(self.items(srv, phone))), ([], 3))
        # A console capped since: auto is read, and applied, as ask.
        srv.server.tokens.update(ida, pickups={"platform": "switch", "accept": "auto"}, rating_cap={"age": 7})
        self.assertEqual(next(c[3] for c in srv.server.pickups.consoles("mila") if c[0] == ida), "ask")

    def start(self, srv):
        """The first token that this server's events still go back to."""
        return srv.lib.token(srv.lib.events[0]["seq"] - 1)

    def test_limits(self):
        """L-23.3-4: the open ones count, by console and by account."""
        srv = self.running(pickups={"per_console": 1, "per_account": 2})
        a, ida = self.console(srv)
        _, idb = self.console(srv, name="Second")
        _, idc = self.console(srv, name="Third")
        doc = self.leave(srv, a, [TALES, EMBER], [ida, idb, idc])
        self.assertEqual([x["reason"] for x in doc["refused"]], ["full"] * 4)
        self.assertEqual(self.why(self.leave(srv, a, [TALES], [ida], 200)), [(TALES, ida, "waiting")])
        self.say(srv, a, next(p["id"] for p in doc["items"] if p["console"] == ida), "installed")
        self.leave(srv, a, [TALES], [ida])

    def test_time(self):
        """L-23.3-1, L-23.3-5: an open one expires, a final one is erased, `pickup_days` after its last change."""
        srv = self.running(pickups={"days": 1})
        a, ida = self.console(srv)
        pid = self.leave(srv, a, [TALES], [ida])["items"][0]["id"]
        self.say(srv, a, pid, "queued")

        def age(days):
            for p in srv.server.pickups.table()["items"]:
                p["updated"] = ls.now_utc(-days * 86400)
        age(0.9)
        self.assertEqual(self.items(srv, a)[0]["state"], "queued")
        age(1.1)
        self.assertEqual(self.items(srv, a)[0]["state"], "expired")
        self.say(srv, a, pid, "installed", 409)
        self.assertEqual(srv.lib.events[-1]["data"]["state"], "expired")        # L-23.3-8
        age(1.1)
        self.assertEqual(self.items(srv, a), [])

    def test_gone(self):
        """L-23.1-6, L-5.7-7: with a console goes what was left for it, and with an account, everything."""
        srv = self.running()
        a, ida = self.console(srv)
        b, idb = self.console(srv, name="Second")
        self.leave(srv, b, [TALES], [ida, idb])
        self.ok(srv.request(V1 + "/account/devices/current", a, method="DELETE"), 204)
        self.assertEqual([p["console"] for p in self.items(srv, b)], [idb])
        self.assertEqual([c["id"] for c in self.ok(srv.get(P + "/consoles", b))["items"]], [idb])
        srv.server.tokens.update(idb, expires=ls.now_utc(-1))
        srv.server.pickups.purge(soon=True)
        self.assertEqual(srv.server.pickups.table()["items"], [])
        c, idc = self.console(srv, name="Third")
        self.leave(srv, c, [TALES], [idc])
        srv.server.pickups.forget("mila")
        self.assertEqual((srv.server.pickups.table()["items"], srv.server.pickups.table()["sent"]), ([], {}))

    def test_events(self):
        """L-23.3-8: to the account alone, without a name."""
        srv = self.running(TWO)
        a, ida = self.console(srv)
        other, _ = self.console(srv, "tom")
        pid = self.leave(srv, a, [TALES], [ida])["items"][0]["id"]
        self.ok(srv.request(ME, a, SWITCH, "PUT", {"schema": 1, "accept": "none"}))      # L-23.1-5
        self.ok(srv.request(f"{P}/{pid}", a, method="DELETE"), 204)
        since = self.start(srv)
        mine = [e["data"] for e in self.ok(srv.get(f"{V1}/changes?wait=1&since={since}", a))["events"] if e["event"] == "pickup"]
        self.assertEqual([(e["id"], e.get("state"), e.get("deleted")) for e in mine],
                         [(pid, "waiting", None), (pid, "declined", None), (pid, None, True)])
        self.assertNotIn("Frostline", json.dumps(mine))
        theirs = self.ok(srv.get(f"{V1}/changes?wait=1&since={since}", other))
        self.assertNotIn(pid, json.dumps(theirs))

    def test_kept(self):
        """In the state file: a server that starts again has them, and an older one's file gets none."""
        srv = self.running()
        a, ida = self.console(srv)
        self.leave(srv, a, [TALES], [ida])
        kept = json.loads(srv.state.read_text(encoding="utf-8"))
        self.assertEqual([p["title_id"] for p in kept["pickups"]["items"]], [TALES])
        self.assertNotIn(a, srv.state.read_text(encoding="utf-8"))


class Pages(Consoles):
    """§ 24, as a browser asks."""

    def open(self, srv, path, method="GET", form=None, sender=None, **query):
        headers = {"Content-Type": "application/x-www-form-urlencoded"} if form is not None else {}
        sender = srv.url.rstrip("/") if sender is None and form is not None else sender
        if sender:
            headers["Origin"] = sender
        status, got, body = srv.request(path + ("?" + urllib.parse.urlencode(query) if query else ""), headers=headers, method=method,
                                        data=urllib.parse.urlencode(form, doseq=True).encode() if form is not None else None)
        return status, got, body.decode()

    def test_which(self):
        """`pages` in the handshake, the same for every caller; an older server's 404 without them."""
        srv = self.running()
        self.assertEqual(self.ok(srv.get(V1 + "/"))["pages"], ["title"])
        self.assertEqual(self.open(srv, links.SHARE, platform="switch", origin=SITE, state=STATE)[0], 404)
        self.assertEqual(self.ok(self.running(share=[SITE]).get(V1 + "/"))["pages"], ["title", "share"])
        srv = self.running(None)
        self.assertNotIn("pages", self.ok(srv.get(V1 + "/")))
        self.assertEqual(self.open(srv, links.TITLE, platform="switch", title_id=TALES)[0], 404)

    def test_title(self):
        """L-24.1-2 to L-24.1-9: signed in, a form of one use, of this origin."""
        srv = self.running(cors=("*",))
        _, ida = self.console(srv)
        self.console(srv, name="<b>Second</b>", accept="none")
        has = self.open(srv, links.TITLE, sender=SITE, platform="switch", title_id=TALES)
        self.assertEqual(has[2], self.open(srv, links.TITLE, platform="switch", title_id=NONE)[2])      # L-24.1-5
        self.assertIsNone(has[1]["Access-Control-Allow-Origin"])
        self.assertIn("frame-ancestors 'none'", has[1]["Content-Security-Policy"])
        self.assertEqual((has[1]["Referrer-Policy"], has[1]["Cache-Control"]), ("same-origin", "no-store"))
        who, ask = {"name": "mila", "password": NAMES["mila"]}, {"platform": "switch", "title_id": f"{TALES},{NONE}"}
        for origin in (SITE, "null", False):
            self.assertEqual(self.open(srv, links.TITLE, "POST", who, origin, **ask)[0], 403)
        self.assertEqual(self.open(srv, links.TITLE, "POST", {**who, "password": "x"}, **ask)[0], 403)
        self.assertIn("does not have that game", self.open(srv, links.TITLE, "POST", who, platform="switch", title_id=NONE)[2])
        status, _, page = self.open(srv, links.TITLE, "POST", who, **ask)
        self.assertEqual((status, NONE in page, "Second" in page), (200, False, False))
        self.assertIn("Frostline Tales", page)
        self.assertEqual(srv.server.pickups.of("mila"), [])     # nothing left yet (L-24.1-2)
        value = re.search(r'name="form" value="([^"]+)"', page)[1]
        self.assertEqual(self.open(srv, links.TITLE, "POST", {"form": value, "console": ida}, SITE)[0], 403)
        status, _, page = self.open(srv, links.TITLE, "POST", {"form": value, "console": ida})
        self.assertEqual((status, "Frostline Tales: left." in page), (200, True))
        self.assertEqual([(p["title_id"], p["console"], "by" in p) for p in srv.server.pickups.of("mila")], [(TALES, ida, False)])
        self.assertEqual(self.open(srv, links.TITLE, "POST", {"form": value, "console": ida})[0], 410)

    def test_title_refused(self):
        """L-24.1-1, by the vectors: a page, which repeats nothing."""
        srv = self.running()
        for c in vectors("links")["title"]:
            status, headers, body = srv.request(links.TITLE + "?" + c["query"])
            self.assertEqual(status, 200 if c["reads"] else 400, c["name"])
            self.assertTrue(headers["Content-Type"].startswith("text/html"), c["name"])
            self.assertNotIn(b"<img", body)

    def test_share(self):
        """L-24.2-1 to L-24.2-7: one message, to a site of the owner's list, holding ids alone."""
        srv = self.running(share=[SITE])
        ask = {"platform": "switch", "origin": SITE, "state": STATE}
        self.assertEqual(self.open(srv, links.SHARE, **{**ask, "state": "short"})[0], 400)
        for method, form in (("GET", None), ("POST", {"name": "mila", "password": NAMES["mila"]})):
            status, _, page = self.open(srv, links.SHARE, method, form, **{**ask, "origin": "https://other.example.org"})
            self.assertEqual((status, "<button" in page, "https://other.example.org" in page), (403, False, True))
        status, headers, page = self.open(srv, links.SHARE, **ask)
        self.assertEqual((status, TALES in page, "postMessage" in page, headers["Cross-Origin-Opener-Policy"]), (200, False, False, None))
        status, headers, page = self.open(srv, links.SHARE, "POST", {"name": "mila", "password": NAMES["mila"]}, **ask)
        self.assertEqual((status, SITE in page), (200, True))
        doc = json.loads(re.search(r'id="list">(.*?)</script>', page)[1])
        self.assertEqual((doc["origin"], doc["message"]["state"], doc["message"]["complete"]), (SITE, STATE, True))
        self.assertIn(TALES, doc["message"]["title_ids"])
        self.assertNotIn(srv.lib.uid, page)
        self.assertNotIn("Frostline", page)
        self.assertNotIn("addEventListener(\"message\"", page)
        self.assertEqual(pickups.read_shared_list(doc["message"], srv.url.rstrip("/"), True,
                                                  {"server": srv.url.rstrip("/"), "platform": "switch", "state": STATE})["title_ids"],
                         doc["message"]["title_ids"])

    def test_forms(self):
        forms = links.Forms(lasts=0)
        self.assertIsNone(forms.take(forms.make(user="mila")))
        forms = links.Forms()
        self.assertIsNone(forms.take("x"))
        self.assertEqual(forms.take(forms.make(user="mila")), {"user": "mila"})


if __name__ == "__main__":
    unittest.main()
