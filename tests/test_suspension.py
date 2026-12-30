"""Suspension (SPEC.md § 5.11) on the reference server: its reason, the messages it keeps, what stays shut.

    python3 -m unittest tests.test_suspension

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import unittest

from test_account import V1, Case, device
from test_conformance import USERS

from server import lantern_server as ls

ADMIN = V1 + "/admin/users/lea"
WHO = {**USERS, "users": [{**u, "scopes": ["library", "messages"]} if u["name"] == "lea" else u for u in USERS["users"]]}


class Suspension(Case):
    def suspended(self, **suspension):
        """A running server, a device of lea's with `messages`, and lea suspended with `suspension`."""
        srv = self.running(WHO)
        boss = srv.pair("mila", device("Phone", "admin"))
        token = srv.pair("lea", device("Shelf", "library", "messages"))
        answer = srv.request(ADMIN, boss, method="PATCH",
                             data={"schema": 1, "state": "frozen", "suspension": suspension})
        return srv, boss, token, answer

    def hello(self, srv, token):
        return self.ok(srv.get(V1 + "/", token))

    def test_reason_and_messages(self):
        """L-5.11-1, L-5.11-7, L-5.11-8, L-5.11-9."""
        srv, _, token, answer = self.suspended(reason="Back on Monday.", language="en")
        self.assertEqual(answer[0], 200, answer[2])
        hello = self.hello(srv, token)
        self.assertEqual(hello["account"]["suspension"], {"of": "account", "reason": "Back on Monday.", "language": "en"})
        self.assertEqual({f for f, v in hello["features"].items() if v}, {"pairing", "signatures", "messages"})
        self.assertIn("message_size", hello["limits"])
        self.ok(srv.get(V1 + "/messages", token))
        self.ok(srv.request(V1 + "/messages", token, method="POST",
                            data={"schema": 1, "client_id": "suspension-test-01", "body": "Why?"}), 201)
        status, _, body = srv.get(V1 + "/apps", token, {"Accept-Language": "fr"})
        self.assertEqual((status, json.loads(body)["detail"]), (403, "Back on Monday."))

    def test_messages_closed_by_the_operator(self):
        """L-5.11-8."""
        srv, _, token, answer = self.suspended(messages=False)
        self.assertEqual(answer[0], 200, answer[2])
        self.assertEqual(self.hello(srv, token)["features"]["messages"], 0)
        self.assertEqual(srv.get(V1 + "/messages", token)[0], 403)

    def test_lifting_erases_it(self):
        """L-5.11-13."""
        srv, boss, token, _ = self.suspended(reason="Back on Monday.")
        lifted = self.ok(srv.request(ADMIN, boss, method="PATCH", data={"schema": 1, "state": "active"}))
        self.assertNotIn("suspension", lifted)
        self.assertNotIn("suspension", self.hello(srv, token)["account"])
        self.assertNotIn("Back on Monday.", srv.state.read_text(encoding="utf-8"))

    def test_until_ends_it(self):
        """L-5.11-4."""
        user = {"state": "frozen", "suspension": {"until": "2000-01-01T00:00:00Z"}}
        self.assertFalse(ls.frozen(user))
        user["suspension"]["until"] = "2999-01-01T00:00:00Z"
        self.assertTrue(ls.frozen(user))

    def test_what_is_refused(self):
        """L-5.11-3."""
        srv, boss, _, _ = self.suspended()
        for suspension in ({"reason": "x" * 513}, {"reason": "a\tb"}, {"reason": " "}, {"until": "2000-01-01T00:00:00Z"},
                           {"messages": "no"}, "text"):
            status = srv.request(ADMIN, boss, method="PATCH",
                                 data={"schema": 1, "state": "frozen", "suspension": suspension})[0]
            self.assertEqual(status, 400, suspension)
        self.assertEqual(srv.request(ADMIN, boss, method="PATCH",
                                     data={"schema": 1, "state": "active", "suspension": {}})[0], 400)


if __name__ == "__main__":
    unittest.main()
