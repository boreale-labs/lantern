"""Messages between an account and the server's administrators (SPEC.md § 5.9), on the reference server, with the
suite, which fails the servers that get them wrong.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import itertools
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

import library
from test_account import Case, device
from test_conformance import EVERY_SCOPE, USERS, run_suite

from server import lantern_server as ls

V1 = "/api/lantern/v1"
OWN = V1 + "/messages"
ADMIN = V1 + "/admin/messages"
READER = device("Lea's Switch", "library", "messages")
PEOPLE = {**USERS, "users": [{**u, "scopes": ["library", "saves", "messages"]} if u["name"] in ("lea", "ines") else u
                             for u in USERS["users"]]}
GAME = {"kind": "title", "platform": "switch", "title_id": "0100EFEF00020000"}      # Moss & Ember, PEGI 16
NOWHERE = {**GAME, "title_id": "0100FFFFFFFF0000"}
COUNT = itertools.count(1)


def draft(body="Hello", **more):
    return {"schema": 1, "client_id": f"client-id-{next(COUNT):08}", "body": body, **more}


class Messages(Case):
    def setUp(self):
        self.srv = self.running(PEOPLE)
        self.lea = self.srv.pair("lea", READER)
        self.admin = self.srv.pair("mila", EVERY_SCOPE)

    def post(self, token, doc, path=OWN, status=201):
        return self.ok(self.srv.request(path, token, data=doc), status)

    def tell(self, user="lea", status=201, **more):
        to = {"everyone": True} if user is None else {"user": user}
        return self.post(self.admin, draft(**{**to, **more}), ADMIN, status)

    def camille(self):
        """A device of an account made through the administration API, which can delete it (§ 5.7)."""
        self.ok(self.srv.request(V1 + "/admin/users", self.admin, data={
            "schema": 1, "name": "camille", "scopes": READER["scopes"]}), 201)
        return self.srv.pair("camille", READER)

    def view(self, token=None):
        return self.ok(self.srv.get(OWN, token or self.lea))

    def ids(self, token=None):
        return [m["id"] for m in self.view(token)["items"]]

    def read(self, up_to, token=None):
        return self.srv.request(OWN + "/read", token or self.lea, data={"schema": 1, "up_to": up_to})[0]

    def remove(self, mid, token=None):
        return self.srv.request(f"{OWN}/{mid}", token or self.lea, method="DELETE")[0]

    def test_who_is_offered_them(self):
        """L-5.9-18, L-4.2-7: the scope opens the family; an admin without it reads the limits all the same."""
        hello = self.ok(self.srv.get(V1 + "/", self.lea))
        self.assertEqual(hello["features"]["messages"], 1)
        limits = {"message_size": 2048, "messages_per_minute": 10, "messages_per_day": 100, "messages_kept": 500,
                  "message_days": 90}
        self.assertEqual({k: hello["limits"].get(k) for k in limits}, limits)
        for token, status in ((None, 401), (self.srv.pair("lea", device("Shelf", "library")), 403)):
            hello = self.ok(self.srv.get(V1 + "/", token))
            self.assertEqual((hello["features"]["messages"], "message_size" in hello["limits"]), (0, False))
            self.assertEqual(self.srv.get(OWN, token)[0], status)
            self.assertEqual(self.srv.get(ADMIN, token)[0], status)
        only_admin = self.ok(self.srv.get(V1 + "/", self.srv.pair("mila", device("Admin", "admin"))))
        self.assertEqual((only_admin["features"]["messages"], only_admin["limits"]["message_size"]), (0, 2048))
        public = self.running(None)
        self.assertEqual(public.get(OWN)[0], 404)

    def test_a_message_as_it_was_sent(self):
        """L-5.9-4, L-5.9-7, L-5.9-11: the text untouched, the device the server's, nothing of the administrators'."""
        body = "  é 日本 \u202e<b>x</b>\n"
        sent = self.post(self.lea, draft(body, language="fr", device="Another", level="important", author="X",
                                         expires="2020-01-01T00:00:00Z", announcement=True))
        self.assertEqual((sent["body"], sent["device"], sent["from"], sent["language"]),
                         (body, "Lea's Switch", "account", "fr"))
        self.assertFalse({"level", "author", "expires", "announcement", "read", "user"} & set(sent))
        self.assertEqual(self.view()["items"][0]["body"], body)

    def test_what_is_refused(self):
        """L-5.9-6: 400 for a blank text or a control character, 413 above the limit, counted in bytes."""
        for body in ("", " \n", "a\rb", "a\tb", "a\x7f", "a\x9b", None, 3):
            self.post(self.lea, draft(body), status=400)
        self.post(self.lea, draft("é" * 1024))
        self.post(self.lea, draft("é" * 1024 + "a"), status=413)
        for client_id in (None, 7, "short", "x" * 65, "sixteen letters!"):
            self.post(self.lea, {**draft(), "client_id": client_id}, status=400)
        self.post(self.lea, draft(reply_to="m_nowhere"), status=400)

    def test_sent_again(self):
        """L-5.9-9, L-5.9-10: the same client_id and content once, another content 409, per account."""
        doc = draft("Once", subject=GAME)
        first = self.post(self.lea, doc)
        self.assertEqual(self.post(self.lea, {**doc, "level": "important"}, status=200)["id"], first["id"])
        self.post(self.lea, {**doc, "body": "Twice"}, status=409)
        self.assertEqual(len(self.ids()), 1)
        self.assertNotEqual(self.post(self.srv.pair("ines", READER), doc)["id"], first["id"])
        told = draft("Told", user="lea")
        self.post(self.admin, told, ADMIN)
        self.post(self.admin, told, ADMIN, 200)
        self.post(self.admin, {**told, "user": "ines"}, ADMIN, 409)

    def test_too_many(self):
        """L-5.9-13: 429 with Retry-After, all the account's devices together; sent again, nothing is counted."""
        srv = self.running(PEOPLE, messages={"per_minute": 2, "per_day": 3})
        one, two = srv.pair("lea", READER), srv.pair("lea", READER)
        doc = draft()
        for token, data, status in ((one, doc, 201), (one, doc, 200), (two, doc, 200), (two, draft(), 201), (one, draft(), 429)):
            answer = srv.request(OWN, token, data=data)
            self.assertEqual(answer[0], status, answer[2])
        self.assertGreater(int(answer[1]["Retry-After"]), 0)
        self.assertEqual(srv.request(OWN, srv.pair("ines", READER), data=draft())[0], 201)

    def test_nobody_else_reads(self):
        """L-5.9-1, L-5.9-5: one conversation an account; the administrator's name is said only when given."""
        mine = self.post(self.lea, draft("Mine"))
        answer = self.tell(reply_to=mine["id"], language="en")
        self.assertEqual(self.ids(), [answer["id"], mine["id"]])
        self.assertEqual(self.ids(self.srv.pair("ines", READER)), [])
        self.assertEqual(self.ids(self.admin), [])                      # their own conversation, not lea's
        self.assertNotIn("author", self.view()["items"][0])
        self.assertNotIn("mila", json.dumps(self.view()))
        self.assertEqual(self.tell(author="Camille")["author"], "Camille")

    def test_read_and_unread(self):
        """L-5.9-14: up to a message, for every device, never back."""
        old, new = self.tell()["id"], self.tell()["id"]
        self.assertEqual(self.view()["unread"], 2)
        self.assertEqual((self.read(new), self.read(old), self.read("m_nowhere")), (204, 204, 404))
        view = self.view(self.srv.pair("lea", READER))
        self.assertEqual((view["unread"], [m["read"] for m in view["items"]]), (0, [True, True]))
        self.tell()
        self.assertEqual(self.view()["unread"], 1)
        totals = self.ok(self.srv.get(V1 + "/account", self.lea))["totals"]
        self.assertEqual((totals["messages"], totals["unread"]), (3, 1))

    def test_removed_from_one_view(self):
        """L-5.9-15: on all the account's devices; the administrators and the other accounts keep it."""
        ines = self.srv.pair("ines", READER)
        mine, told, every = self.post(self.lea, draft())["id"], self.tell()["id"], self.tell(None)["id"]
        for mid in (mine, told, every):
            self.assertEqual((self.remove(mid), self.remove(mid)), (204, 404))
        self.assertEqual(self.ids(self.srv.pair("lea", READER)), [])
        self.assertEqual(self.remove(mine, ines), 404)
        self.assertEqual(self.ids(ines), [every])
        self.assertEqual({m["id"] for m in self.ok(self.srv.get(ADMIN, self.admin))["items"]}, {mine, told, every})

    def test_the_administrators_side(self):
        """L-5.9-16: one recipient, who exists; a time to come; an answer within the conversation."""
        mine = self.post(self.lea, draft())["id"]
        for more in ({}, {"user": "lea", "everyone": True}, {"everyone": False}, {"user": "nobody"},
                     {"user": "lea", "expires": "2020-01-01T00:00:00Z"}, {"user": "lea", "expires": "soon"},
                     {"user": "ines", "reply_to": mine}, {"everyone": True, "reply_to": mine},
                     {"user": "lea", "level": "loud"}, {"user": "lea", "author": "a\nb"}):
            self.post(self.admin, draft(**more), ADMIN, 400)
        self.tell(reply_to=mine)
        every = self.tell(None)
        listed = self.ok(self.srv.get(ADMIN + "?user=lea", self.admin))["items"]
        self.assertEqual([m["user"] for m in listed], ["lea", "lea"])
        self.assertFalse(any("read" in m for m in listed))
        self.assertNotIn("user", every)
        self.assertEqual(self.ok(self.srv.get(ADMIN + "?user=nobody", self.admin))["items"], [])

    def test_an_announcement(self):
        """L-5.9-17: every account of its day, not one made later, even with a deleted one's name."""
        token = self.camille()
        self.tell(None)
        self.assertEqual((len(self.ids(token)), self.view(token)["unread"]), (1, 1))
        self.ok(self.srv.request(V1 + "/admin/users/camille?confirm=camille", self.admin, method="DELETE"), 204)
        view = self.view(self.camille())
        self.assertEqual((view["items"], view["unread"]), ([], 0))

    def test_erased_with_the_account(self):
        """L-5.7-6: nothing of the conversation is left, in the administrators' view or in the file."""
        self.post(self.camille(), draft("A secret of the reef"))
        self.ok(self.srv.request(V1 + "/admin/users/camille?confirm=camille", self.admin, method="DELETE"), 204)
        self.assertEqual(self.ok(self.srv.get(ADMIN, self.admin))["items"], [])
        self.assertNotIn("secret of the reef", self.srv.state.read_text(encoding="utf-8"))

    def test_what_is_erased(self):
        """L-5.9-19: past its days, past its expires, beyond the number kept; the file forgets it too."""
        srv = self.srv
        kept, short = self.tell()["id"], self.tell(expires="2099-01-01T00:00:00Z")["id"]
        self.assertEqual(self.ids(), [short, kept])
        table = srv.server.messages.table()["items"]
        table[1]["expires"] = "2020-01-01T00:00:00Z"
        self.assertEqual(self.ids(), [kept])
        table[0]["created"] = ls.now_utc(-91 * 86400)
        self.assertEqual((self.ids(), self.view()["unread"]), ([], 0))
        srv.server.messages.purged = None
        srv.server.messages.purge()
        self.assertEqual(srv.server.messages.table()["items"], [])
        few = self.running(PEOPLE, messages={"kept": 2})
        token, admin = few.pair("lea", READER), few.pair("mila", EVERY_SCOPE)
        self.ok(few.request(ADMIN, admin, data=draft("Every", everyone=True)), 201)
        for n in range(3):
            self.ok(few.request(OWN, token, data=draft(str(n))), 201)
        self.assertEqual([m["body"] for m in self.ok(few.get(OWN, token))["items"]], ["2", "1", "Every"])

    def test_kept_across_a_restart(self):
        self.tell()
        self.post(self.lea, draft("Kept"))
        again = ls.Messages(ls.Library(self.srv.root, self.srv.state))
        self.assertEqual([m["body"] for m in again.of("lea")], ["Hello", "Kept"])

    def test_a_subject_under_a_cap(self):
        """L-5.9-20: left out when that game is hidden and when nobody has it, alike; the text stays."""
        self.tell(subject=GAME)
        self.tell(subject=NOWHERE)
        self.tell(subject={"kind": "homebrew", "platform": "switch", "homebrew": library.PAPERLAMP})
        names = [m["subject"].get("name") for m in self.view()["items"]]
        self.assertEqual(names, ["Paper Lamp", None, "Moss & Ember"])
        token, seed, _ = self.srv.pair_keyed("lea", READER, rating_cap={"age": 3})
        items = self.ok(self.srv.signed(OWN, token, seed))["items"]
        self.assertEqual([("subject" in m, m["body"]) for m in items], [(False, "Hello")] * 3)

    def test_a_subject_tells_nothing(self):
        """L-5.9-3, L-5.9-12: one the library lacks is taken; a token without `library` never learns which; one of
        an unknown kind is left out."""
        blind = self.srv.pair("lea", device("Shelf", "messages"))
        for subject in (GAME, NOWHERE):
            self.assertEqual(self.post(blind, draft(subject=subject))["subject"], subject)
        self.assertEqual(self.post(self.lea, draft(subject=GAME))["subject"]["name"], "Moss & Ember")
        self.assertNotIn("subject", self.post(self.lea, draft(subject={"kind": "cheat", "id": "x"})))

    def changes(self, token, since=None):
        doc = self.ok(self.srv.get(V1 + "/changes" + (f"?since={since}&wait=0" if since else ""), token))
        return doc["since"], [e["data"] for e in doc.get("events", []) if e["event"] == "message"]

    def test_the_event(self):
        """L-18.2-3: an id, who wrote and each account's own count; never the text."""
        ines = self.srv.pair("ines", READER)
        others = self.srv.pair("lea", device("Shelf", "library"))
        start = {t: self.changes(t)[0] for t in (self.lea, ines, others, self.admin)}
        m = self.tell(body="Not in the event", author="Camille", subject=GAME)
        self.read(m["id"])
        _, mine = self.changes(self.lea, start[self.lea])
        self.assertEqual([(e.get("id"), e.get("from"), e["unread"]) for e in mine], [(m["id"], "server", 1), (None, None, 0)])
        self.assertFalse({"body", "author", "subject"} & set().union(*mine))
        self.assertEqual((self.changes(ines, start[ines])[1], self.changes(others, start[others])[1]), ([], []))
        written = self.post(self.lea, draft())
        self.assertIn((written["id"], "lea"), [(e.get("id"), e.get("user")) for e in self.changes(self.admin, start[self.admin])[1]])


class Suite(Case):
    CHECKS = ("features.messages", "messages.limits", "messages.list", "messages.refused", "messages.write",
              "messages.admin", "messages.event", "messages.rate-limit")

    def suite(self, handler=ls.Handler, scopes=EVERY_SCOPE):
        srv = self.running(handler=handler)
        token, _, key = srv.pair_keyed("mila", scopes)
        return (*run_suite(srv.url, "--token", token, "--key", key, "--admin-writes"), srv)

    def fails(self, handler, *cids):
        code, report, _ = self.suite(handler)
        self.assertEqual(code, 1, report)
        for cid in cids:
            self.assertRegex(report, rf"FAIL  § \S+\s+{re.escape(cid)} ", report)

    def test_leaves_nothing_behind(self):
        code, report, srv = self.suite()
        self.assertEqual(code, 0, report)
        for cid in self.CHECKS:
            self.assertRegex(report, rf"PASS  § \S+\s+{re.escape(cid)} ", report)
        self.assertEqual(srv.server.messages.table()["items"], [])

    def test_an_admin_without_the_scope(self):
        """The administrators' side is checked all the same; the level is not shown reached."""
        code, report, _ = self.suite(scopes=device("Admin", *(s for s in ls.SCOPES if s != "messages")))
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § \S+\s+messages\.admin ")
        self.assertIn("not +messages", report)

    def test_a_text_trimmed_and_an_answer_signed(self):
        """L-5.9-7, L-5.9-1."""
        class Tidy(ls.Handler):
            def message_doc(self, m, admin=False):
                doc = super().message_doc(m, admin)
                return {**doc, "body": doc["body"].strip()} if m["from"] == "account" else {**doc, "author": m.get("author", m["by"])}
        self.fails(Tidy, "messages.write")

    def test_the_administrator_named(self):
        """L-5.9-1."""
        class Signs(ls.Handler):
            def message_doc(self, m, admin=False):
                doc = super().message_doc(m, admin)
                return {**doc, "author": m.get("author", m["by"])} if m["from"] == "server" else doc
        self.fails(Signs, "messages.admin")

    def test_a_subject_under_a_cap(self):
        """L-5.9-20."""
        class Tells(ls.Handler):
            def subject_doc(self, subject):
                return dict(subject) if subject else None
        self.fails(Tells, "messages.admin")

    def test_the_text_in_the_event(self):
        """L-18.2-3."""
        class Loud(ls.Handler):
            def announce_message(self, users, m=None):
                emit = self.server.library.emit
                with mock.patch.object(self.server.library, "emit", lambda kind, data, more: emit(
                        kind, {**data, **({"body": m["body"]} if m else {})}, more)):
                    super().announce_message(users, m)
        self.fails(Loud, "messages.event")

    def test_a_limit_said_and_not_kept(self):
        """L-5.9-13."""
        class Patient(ls.Handler):
            def messages(self, query):
                self.server.messages.minute.events.clear()
                super().messages(query)
        self.fails(Patient, "messages.rate-limit")

    def test_every_conversation_shown(self):
        """L-5.9-5."""
        class Open(ls.Handler):
            def messages(self, query):
                if self.method == "POST":
                    return super().messages(query)
                every = self.server.messages.every()
                self.send_doc(200, {**self.message_page(every, query, ("messages",)), "unread": 0})
        self.fails(Open, "messages.write")


class CommandLine(unittest.TestCase):
    def test_days_out_of_range(self):
        """L-5.9-18: 1 to 365 days."""
        with tempfile.TemporaryDirectory() as tmp:
            for days in ("0", "366"):
                with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
                    ls.main(["--library", tmp, "--message-days", days])


if __name__ == "__main__":
    unittest.main()
