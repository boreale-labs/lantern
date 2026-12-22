"""Who runs a server (SPEC.md § 4.2, `about`) and one's own account (§ 5.8), on the reference server, a static
library and the suite; the icon's test vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import io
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

import lantern_client as client
import library
import run as conformance
from test_conformance import EVERY_SCOPE, USERS, Running, run_suite

from server import icon
from server import lantern_server as ls
from server import static

V1 = "/api/lantern/v1"
OWN = V1 + "/account"
CURRENT = OWN + "/devices/current"
APP = {"name": "ExampleShelf", "version": "2.7.0"}


def device(name, *scopes, **more):
    return {"schema": 1, "device": name, "scopes": list(scopes), **more}


def quietly(fn, *args):
    """(what `fn` gives, what it logged)."""
    with mock.patch.object(ls, "log") as said:
        return fn(*args), "\n".join(str(c.args[0]) for c in said.call_args_list)


class Case(unittest.TestCase):
    def running(self, users=USERS, **kw):
        srv = Running(users, **kw)
        self.addCleanup(srv.close)
        return srv

    def ok(self, answer, status=200):
        self.assertEqual(answer[0], status, answer[2])
        return json.loads(answer[2]) if answer[2] else None


class Icon(unittest.TestCase):
    def test_vectors(self):
        """L-4.2-15: what a client decides of each icon; L-4.2-13: the server's own reader refuses the same images."""
        cases = json.loads((ROOT / "vectors" / "server-icon.json").read_text(encoding="utf-8"))["cases"]
        seen = set()
        for c in cases:
            data = base64.b64decode(c["data"])
            self.assertEqual(client.icon_problem(data, c["icon"]), c["problem"], c["name"])
            seen.add(c["problem"])
            if c["problem"] is None:
                self.assertEqual(icon.describe(data), (c["icon"]["type"], c["icon"]["width"]), c["name"])
            elif c["name"] in ("An animated PNG", "Not square", "Smaller than 64 pixels", "Larger than 512 pixels",
                               "A GIF said to be a PNG", "An SVG said to be a PNG", "Cut short"):
                with self.assertRaises(ValueError, msg=c["name"]):
                    icon.describe(data)
        self.assertEqual(seen, {None, "size", "sha256", "type", "animated", "dimensions"})

    def test_a_damaged_image_is_refused(self):
        """L-4.2-13: whatever is cut from an image or changed in a chunk, the readers raise nothing but ValueError."""
        cases = json.loads((ROOT / "vectors" / "server-icon.json").read_text(encoding="utf-8"))["cases"]
        png, jpeg = (base64.b64decode(cases[i]["data"]) for i in (0, 2))
        for data in (png, jpeg):
            for n in range(len(data)):
                with self.assertRaises(ValueError):
                    icon.describe(data[:n])
                client.icon_shape(data[:n])
        with self.assertRaises(ValueError):
            icon.describe(png[:20] + b"\1" + png[21:])      # a CRC that no longer holds
        with self.assertRaises(ValueError):
            icon.describe(png + bytes(icon.SIZE_LIMIT))


class About(Case):
    def test_the_same_for_every_caller(self):
        """L-4.2-11, L-4.2-14, L-14-5: with a token, without one, on a private server; its icon too."""
        srv = self.running(about="library")
        mine = self.ok(srv.get(V1 + "/", srv.pair("lea")))
        anon = self.ok(srv.get("/.well-known/lantern"))
        self.assertEqual(mine["about"], anon["about"])
        about = anon["about"]
        self.assertEqual((about["provider"], about["text"], anon["language"]),
                         ("Camille", "The family's game shelf.", "en"))
        self.assertEqual(about["website"], {"url": "https://games.example.org/", "external": True})
        status, headers, body = srv.get(about["icon"]["url"])
        self.assertEqual((status, headers["Content-Type"]), (200, "image/png"))
        self.assertIsNone(client.icon_problem(body, about["icon"]))
        self.assertIn("immutable", headers["Cache-Control"])
        self.assertEqual(srv.get(about["icon"]["url"], headers={"If-None-Match": headers["ETag"]})[0], 304)
        self.assertEqual(srv.request(about["icon"]["url"], method="HEAD")[2], b"")
        self.assertEqual(srv.get(about["icon"]["url"].replace(".png", ".jpg"))[0], 404)

    def test_its_text_follows_the_language(self):
        """L-4.2-11: only the text changes with Accept-Language, and says its language with the message's."""
        srv = self.running(about="library")
        doc = self.ok(srv.get(V1 + "/", headers={"Accept-Language": "fr-CA, fr;q=0.8"}))
        self.assertEqual((doc["about"]["text"], doc["language"]), ("L’étagère de jeux de la famille.", "fr"))
        srv.server.motd = {"en": "Closed on Monday."}       # one language for both: the message's
        doc = self.ok(srv.get(V1 + "/", headers={"Accept-Language": "fr"}))
        self.assertEqual((doc["about"]["text"], doc["language"]), ("The family's game shelf.", "en"))

    def test_nothing_unless_the_owner_says_it(self):
        """L-4.2-12."""
        srv = self.running()
        self.assertNotIn("about", self.ok(srv.get(V1 + "/")))
        self.assertEqual(srv.get(V1 + "/server/icon/" + "0" * 64 + ".png")[0], 404)

    def test_what_a_file_may_not_say_is_left_out(self):
        """L-4.2-13: a wide logo, plain HTTP pages; a file of a newer schema says nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            path = library.about(tmp)
            (Path(tmp) / "logo.png").write_bytes(library.png(128, 64))
            doc = json.loads(path.read_text(encoding="utf-8"))
            path.write_text(json.dumps({**doc, "website": "http://games.example.org/"}), encoding="utf-8")
            about, said = quietly(ls.read_about, path)
            self.assertEqual(sorted(about), ["account_url", "provider", "text"])
            self.assertIn("icon", said)
            self.assertIn("website", said)
            path.write_text(json.dumps({**doc, "schema": 2}), encoding="utf-8")
            self.assertEqual(quietly(ls.read_about, path)[0], {})

    def test_a_static_library_says_it_too(self):
        """L-21.2-1: `about` with its icon as a file, no account_url, account at 0; the suite checks it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = library.make(Path(tmp) / "library")
            lib, _ = quietly(ls.Library, root, Path(tmp) / "state.json")
            out = Path(tmp) / "out"
            static.export(ls, lib, out, about=ls.read_about(library.about(Path(tmp) / "about")))
            hello = json.loads((out / "lantern.json").read_text(encoding="utf-8"))
            self.assertEqual(hello["features"]["account"], 0)
            self.assertNotIn("account_url", hello["about"])
            self.assertEqual(hello["about"]["icon"]["url"], "v1/blobs/sha256/" + hello["about"]["icon"]["sha256"])
            report = io.StringIO()
            self.assertEqual(conformance.main(["--static", str(out)], out=report), 0, report.getvalue())
            (out / hello["about"]["icon"]["url"]).write_bytes(library.png(64, 64))
            report = io.StringIO()
            self.assertEqual(conformance.main(["--static", str(out)], out=report), 1)
            self.assertIn("about.icon", report.getvalue())


class Pairing(Case):
    def test_an_unknown_scope_is_ignored(self):
        """L-5.2-16."""
        srv = self.running()
        self.ok(srv.request(V1 + "/pairing", data=device("Shelf", "library", "later.scope")))
        self.assertEqual(srv.request(V1 + "/pairing", data=device("Shelf", "later.scope"))[0], 400)

    def test_the_client_says_its_name(self):
        """L-5.2-18: `app` is shown where devices are, on /pair as text, and gives nothing."""
        srv = self.running()
        admin = srv.pair("mila", EVERY_SCOPE)
        code = srv.start_pairing(device("Shelf", "library", app={"name": "<b>Shelf</b>", "version": "3"}))
        waiting = self.ok(srv.get(V1 + "/admin/pairings", admin))["items"]
        self.assertEqual(waiting[0]["app"], {"name": "<b>Shelf</b>", "version": "3"})
        _, _, page = srv.form({"name": "lea", "password": "frost-lantern", "code": code["code"]})
        self.assertIn(b"&lt;b&gt;Shelf&lt;/b&gt; 3", page)
        self.assertNotIn(b"<b>Shelf", page)
        srv.pair("lea", device("Shelf", "library", app=APP))
        listed = self.ok(srv.get(V1 + "/admin/devices?user=lea", admin))["items"]
        self.assertEqual(listed[0]["app"], APP)
        for bad in ("Shelf", {"name": "Shelf"}, {"name": "", "version": "1"}, {"name": "a\nb", "version": "1"}):
            self.assertEqual(srv.request(V1 + "/pairing", data=device("Shelf", "library", app=bad))[0], 400, bad)


class Own(Case):
    def test_who_is_offered_it(self):
        """L-5.8-1, L-4.2-7: every token of an active account; nobody else, and no server without accounts."""
        srv = self.running()
        for token, want, status in ((None, 0, 401), (srv.pair("lea"), 1, 200), (srv.pair("noor"), 0, 403)):
            self.assertEqual(self.ok(srv.get(V1 + "/", token))["features"]["account"], want)
            self.assertEqual(srv.get(OWN, token)[0], status)
        public = self.running(None)
        self.assertEqual(self.ok(public.get(V1 + "/"))["features"]["account"], 0)
        self.assertEqual(public.get(OWN)[0], 404)
        self.assertEqual(public.request(CURRENT, method="DELETE")[0], 404)

    def test_counts_and_scopes_only_with_the_scope(self):
        """L-5.8-2."""
        srv = self.running()
        doc = self.ok(srv.get(OWN, srv.pair("mila", device("Shelf", "library", "saves", app=APP))))
        self.assertEqual((doc["name"], doc["totals"]), ("mila", {"saves": 0}))
        self.assertNotIn("scopes", doc)
        self.assertEqual((doc["device"]["app"], doc["device"]["scopes"]), (APP, ["library", "saves"]))
        doc = self.ok(srv.get(OWN, srv.pair("mila", device("Tablet", "account", "requests"))))
        self.assertEqual(doc["totals"], {"devices": 2, "requests": 0})
        self.assertEqual(doc["scopes"], list(ls.SCOPES))

    def test_devices_are_the_account_s_alone_and_tell_little(self):
        """L-5.8-3, L-5.8-4: no key, address or token; last_used to the minute, from the requests that came."""
        srv = self.running()
        srv.pair("lea")
        first = srv.pair("mila", device("Shelf", "library"))
        token, seed, _ = srv.pair_keyed("mila", device("Tablet", "account"))
        with srv.lib.lock:      # paired an hour before
            srv.server.tokens.table()[ls.token_hash(first)]["created"] = ls.now_utc(-3600)
        items = self.ok(srv.signed(OWN + "/devices", token, seed))["items"]
        self.assertEqual([(d["device"], d.get("current")) for d in items], [("Tablet", True), ("Shelf", None)])
        self.assertTrue(items[0]["bound"])
        self.assertRegex(items[0]["last_used"], r":00Z$")
        self.assertNotIn("last_used", items[1])
        for d in items:
            self.assertLessEqual(set(d), {"id", "device", "current", "app", "scopes", "bound", "created", "last_used",
                                          "expires", "rating_cap"})
        self.assertEqual(srv.get(OWN + "/devices", first)[0], 403)
        page = self.ok(srv.signed(OWN + "/devices?page_size=1", token, seed))
        self.assertEqual((page["total"], [d["device"] for d in page["items"]]), (2, ["Tablet"]))
        page = self.ok(srv.signed(OWN + "/devices?page_size=1&cursor=" + page["next"], token, seed))
        self.assertEqual(([d["device"] for d in page["items"]], page["next"]), (["Shelf"], None))

    def test_a_forged_request_is_not_a_use(self):
        """L-5.8-4: last_used moves only for a request whose signature holds."""
        srv = self.running()
        token, _, _ = srv.pair_keyed("mila", device("Tablet", "account"))
        self.assertEqual(srv.get(OWN, token)[0], 401)
        self.assertNotIn("last_used", srv.server.tokens.devices()[0][1])

    def test_rename(self):
        """L-5.8-5: the id, the token and the scopes stay; nothing or a bad name gives 400."""
        srv = self.running()
        token = srv.pair("lea", device("Shelf", "library"))
        before = self.ok(srv.get(OWN, token))["device"]
        after = self.ok(srv.request(CURRENT, token, method="PATCH", data={"schema": 1, "device": " Living room "}))
        self.assertEqual({**before, "schema": 1, "device": "Living room"}, {**after, "last_used": before["last_used"]})
        after = self.ok(srv.request(CURRENT, token, method="PATCH", data={"schema": 1, "app": APP}))
        self.assertEqual((after["device"], after["app"]), ("Living room", APP))
        for bad in ({}, {"device": " "}, {"device": "a\tb"}, {"device": "é" * 257}, {"device": 4}, {"app": {"name": "x"}}):
            self.assertEqual(srv.request(CURRENT, token, method="PATCH", data={"schema": 1, **bad})[0], 400, bad)
        self.assertEqual(srv.request(CURRENT, token, method="PATCH", data={"schema": 2, "device": "x"})[0], 422)
        self.assertEqual(srv.request(CURRENT, method="PATCH", data={"schema": 1, "device": "x"})[0], 401)

    def test_signing_out(self):
        """L-5.8-6: the token is dead at once, in the state file too; the others, and what is the account's, stay."""
        srv = self.running()
        other, token = srv.pair("mila", device("Tablet", "account")), srv.pair("mila", device("Shelf", "requests"))
        self.ok(srv.request(V1 + "/requests", token, data={"schema": 1, "platform": "switch",
                                                           "title_id": "0500000000000000"}), 201)
        self.assertEqual(srv.request(CURRENT, token, method="DELETE")[0], 204)
        self.assertEqual(srv.get(OWN, token)[0], 401)
        self.assertEqual(srv.request(CURRENT, token, method="DELETE")[0], 401)
        self.assertEqual(srv.request(CURRENT, method="DELETE")[0], 401)
        self.assertEqual(len(json.loads(srv.state.read_text(encoding="utf-8"))["tokens"]), 1)
        self.assertEqual(self.ok(srv.get(OWN, other))["totals"], {"devices": 1})
        self.assertEqual(len(srv.lib.requests()), 1)
        kinds = [(i["kind"], i["device"]) for i in self.ok(srv.get(OWN + "/activity", other))["items"]]
        self.assertEqual(kinds, [("signed_out", "Shelf"), ("request", "Shelf"), ("signed_in", "Shelf"),
                                 ("signed_in", "Tablet")])

    def test_a_frozen_account_signs_out(self):
        """L-5.8-7."""
        srv = self.running()
        token = srv.pair("noor")
        self.assertEqual(srv.get(V1 + "/apps", token)[0], 403)
        self.assertEqual(srv.request(CURRENT, token, method="PATCH", data={"schema": 1, "device": "x"})[0], 403)
        self.assertEqual(srv.request(CURRENT, token, method="DELETE")[0], 204)
        self.assertEqual(srv.get(V1 + "/", token)[0], 401)

    def test_a_bound_token_signs_out_signed(self):
        """L-5.8-6, L-5.4-6: whoever copied a bound token cannot sign its device out."""
        srv = self.running()
        token, seed, _ = srv.pair_keyed("lea", device("Shelf", "library"))
        self.assertEqual(srv.request(CURRENT, token, method="DELETE")[0], 401)
        self.assertEqual(srv.signed(CURRENT, token, seed, method="DELETE")[0], 204)


class Activity(Case):
    def activity(self, srv, token):
        return self.ok(srv.get(OWN + "/activity", token))["items"]

    def app_file(self, srv, token):
        return next(a for a in self.ok(srv.get(V1 + "/apps", token))["items"] if a["size"] > 1000
                    and a["title_id"] == "0100ABCD00010000")

    def test_one_item_per_download(self):
        """L-5.8-11: ranges, a HEAD, the same file again; another device or another day is another item."""
        srv = self.running()
        token, other = (srv.pair("mila", device(n, "library", "account")) for n in ("Shelf", "Tablet"))
        app = self.app_file(srv, token)
        self.assertEqual(srv.request(app["file"], token, method="HEAD")[0], 200)
        self.assertEqual([i for i in self.activity(srv, token) if i["kind"] == "download"], [])
        for headers in ({"Range": "bytes=0-9"}, {"Range": "bytes=10-"}, {}):
            srv.get(app["file"], token, headers)
        got = [i for i in self.activity(srv, token) if i["kind"] == "download"]
        self.assertEqual(len(got), 1)
        self.assertEqual({k: got[0][k] for k in ("device", "platform", "title_id", "name")},
                         {"device": "Shelf", "platform": "switch", "title_id": app["title_id"],
                          "name": srv.lib.titles["switch/" + app["title_id"]]["name"]})
        srv.get(app["file"], other)
        with srv.lib.lock:
            for i in srv.server.activity.table()["mila"]:
                i["time"] = ls.now_utc(-90000)      # yesterday
        srv.get(app["file"], token)
        self.assertEqual([i["device"] for i in self.activity(srv, token) if i["kind"] == "download"],
                         ["Shelf", "Tablet", "Shelf"])

    def test_a_homebrew_and_a_backup(self):
        srv = self.running()
        token = srv.pair("mila", EVERY_SCOPE)
        entry = self.ok(srv.get(V1 + "/homebrew?platform=switch", token))["items"][0]
        srv.get(entry["package"]["file"], token)
        data = b"PK\x05\x06" + bytes(18)
        self.ok(srv.request(V1 + "/saves/0100ABCD00010000?platform=switch", token, method="POST", data=data, headers={
            "Content-Type": "application/zip", "Lantern-Platform": "switch", "Lantern-Save-Kind": "account",
            "Content-Digest": client.content_digest(data)}), 201)
        got = self.activity(srv, token)
        self.assertEqual([i["kind"] for i in got], ["save", "download", "signed_in"])
        self.assertEqual((got[1]["homebrew"], got[1]["name"]), (entry["id"], entry["name"]))
        self.assertNotIn("title_id", got[1])
        self.assertEqual(got[0]["title_id"], "0100ABCD00010000")

    def test_forgotten_in_time(self):
        """L-5.8-12: what is older is neither listed nor kept in the state file; at 0, nothing ever is."""
        srv = self.running(activity_days=2)
        token = srv.pair("mila", device("Shelf", "account"))
        self.assertEqual(self.ok(srv.get(V1 + "/", token))["limits"]["activity_days"], 2)
        with srv.lib.lock:
            srv.server.activity.table()["mila"][0]["time"] = ls.now_utc(-2 * 86400 - 5)
        self.assertEqual(self.activity(srv, token), [])
        srv.server.activity.purged = None       # a minute later
        srv.get(V1 + "/")
        self.assertEqual(json.loads(srv.state.read_text(encoding="utf-8"))["activity"], {})
        none = self.running(activity_days=0)
        self.assertEqual(self.activity(none, none.pair("mila", device("Shelf", "account"))), [])
        self.assertEqual(none.server.activity.table(), {})

    def test_the_account_s_alone_within_the_cap(self):
        """L-5.8-13: another account's never; what is about a title the token's cap hides neither."""
        srv = self.running()
        srv.get(self.app_file(srv, srv.pair("lea"))["file"], srv.pair("lea"))
        token = srv.pair("mila", device("Shelf", "library", "account"))
        srv.get(self.app_file(srv, token)["file"], token)
        self.assertEqual([i["kind"] for i in self.activity(srv, token)], ["download", "signed_in"])
        capped, seed, _ = srv.pair_keyed("mila", device("Tablet", "library", "account"),
                                         rating_cap={"age": 0, "unrated": "hide"})
        seen = self.ok(srv.signed(OWN + "/activity", capped, seed))
        self.assertEqual(({i["kind"] for i in seen["items"]}, seen["total"]), ({"signed_in"}, 2))

    def test_erased_when_asked_and_with_the_account(self):
        """L-5.8-14, L-5.7-7."""
        srv = self.running()
        admin, token = srv.pair("mila", EVERY_SCOPE), srv.pair("mila", device("Shelf", "account"))
        self.assertEqual(srv.request(OWN + "/activity", srv.pair("lea"), method="DELETE")[0], 403)
        self.assertEqual(srv.request(OWN + "/activity", token, method="DELETE")[0], 204)
        self.assertEqual(self.activity(srv, admin), [])
        self.ok(srv.request(V1 + "/admin/users", admin, data={"schema": 1, "name": "tove", "scopes": ["account"]}), 201)
        srv.pair("tove", device("Shelf", "account"))
        self.assertIn("tove", srv.server.activity.table())
        self.assertEqual(srv.request(V1 + "/admin/users/tove?confirm=tove", admin, method="DELETE")[0], 204)
        self.assertNotIn("tove", srv.server.activity.table())

    def test_bounded(self):
        """The oldest items go first, past ACTIVITY_LIMIT; a page's cursor holds when newer ones come."""
        srv = self.running()
        token = srv.pair("mila", device("Shelf", "account"))
        kept = srv.server.activity
        with srv.lib.lock:
            for n in range(2, ls.ACTIVITY_LIMIT + 1):
                kept.table()["mila"].append({**kept.table()["mila"][0], "id": f"a_{n}", "n": n})
        page = self.ok(srv.get(OWN + "/activity?page_size=2", token))
        self.assertEqual([i["id"] for i in page["items"]], [f"a_{ls.ACTIVITY_LIMIT}", f"a_{ls.ACTIVITY_LIMIT - 1}"])
        kept.add("mila", "d_1", "Tablet", "signed_in")
        self.assertEqual((len(kept.of("mila")), kept.of("mila")[0]["n"]), (ls.ACTIVITY_LIMIT, 2))
        page = self.ok(srv.get(OWN + "/activity?page_size=2&cursor=" + page["next"], token))
        self.assertEqual(page["items"][0]["id"], f"a_{ls.ACTIVITY_LIMIT - 2}")


class Suite(Case):
    CHECKS = ("handshake.about", "pairing.unknown-scope", "account.offered", "account.view", "account.devices",
              "account.activity", "account.device", "account.download", "account.sign-out", "account.own")

    def suite(self, about="library", scopes=EVERY_SCOPE, handler=ls.Handler):
        srv = self.running(handler=handler, about=about)
        token, _, key = srv.pair_keyed("mila", scopes)
        return run_suite(srv.url, "--token", token, "--key", key, "--admin-writes")

    def test_passes_against_the_reference(self):
        code, report = self.suite()
        self.assertEqual(code, 0, report)
        for cid in self.CHECKS:
            self.assertRegex(report, rf"PASS  § \S+\s+{re.escape(cid)} ", report)

    def test_without_the_scope(self):
        """The level is not shown reached by a token that cannot see the devices and the activity."""
        code, report = self.suite(None, device("Shelf", "library"))
        self.assertEqual(code, 0, report)
        self.assertIn("not +account: checks left out for want of a token, a key or a scope", report)

    def fails(self, handler, *cids):
        code, report = self.suite(handler=handler)
        self.assertEqual(code, 1, report)
        for cid in cids:
            self.assertRegex(report, rf"FAIL  § \S+\s+{re.escape(cid)} ", report)

    def test_an_icon_that_is_not_as_said(self):
        class Wrong(ls.Handler):
            def about(self, language=None):
                doc, language = super().about(language)
                doc["icon"] = {**doc["icon"], "width": 256}
                return doc, language
        self.fails(Wrong, "handshake.about")

    def test_about_that_names_the_caller(self):
        class Tells(ls.Handler):
            def about(self, language=None):
                doc, language = super().about(language)
                return {**doc, "provider": self.account.get("name", doc["provider"])}, language
        self.fails(Tells, "handshake.about")

    def test_a_sign_out_that_revokes_nothing(self):
        class Polite(ls.Handler):
            def account_sign_out(self, query):
                self.send_head(204, None, {})
        self.fails(Polite, "account.sign-out", "account.own")

    def test_a_frozen_account_kept_in(self):
        class Strict(ls.Handler):
            def account_sign_out(self, query):
                self.allow(self.account, "account")
                super().account_sign_out(query)
        self.fails(Strict, "account.own")

    def test_devices_of_every_account(self):
        class Open(ls.Handler):
            def own_devices(self):
                return self.server.tokens.devices()
        self.fails(Open, "account.own")

    def test_an_item_per_request(self):
        class Verbose(ls.Handler):
            def note_activity(self, kind, platform, title_id=None, homebrew=None):
                with self.server.library.lock:
                    for i in self.server.activity.table().get(self.record["user"], []):
                        i["did"] = None         # no longer recognized as the same download
                super().note_activity(kind, platform, title_id, homebrew)
        self.fails(Verbose, "account.download")


if __name__ == "__main__":
    unittest.main()
