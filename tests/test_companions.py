"""A server's companions (SPEC.md § 26): two reference servers, one naming the other, the suite, and the vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import io
import json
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
import lantern_companions as rules
from test_account import Case, device
from test_conformance import EVERY_SCOPE, run_suite

from server import companions
from server import lantern_server as ls

V1 = "/api/lantern/v1"
LIST = V1 + "/companions"
FAR = "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f"


class Two(Case):
    """`home` names `far`, over TLS with a certificate of its own."""

    def setUp(self):
        self.far = self.running(tls=True)
        token, seed, self.far_key = self.far.pair_keyed("mila", EVERY_SCOPE)
        self.item = {"name": "Holiday house", "uid": self.far.lib.uid, "urls": [self.far.url.rstrip("/")],
                     "spki": self.far.server.spki, "token": token, "seed": seed}

    def home(self, **more):
        self.srv = self.running(companions=[{**self.item, **more}])
        return self.srv

    def pair(self, user="lea", **kw):
        self.token, self.seed, self.key = self.srv.pair_keyed(user, device(f"{user}'s Switch", "library", "saves"), **kw)

    def call(self, path=LIST, method="GET"):
        return self.srv.signed(path, self.token, self.seed, method)

    def invite(self, uid=None):
        return self.call(f"{LIST}/{uid or self.far.lib.uid}/invitation", "POST")

    def test_from_one_to_the_other(self):
        """L-26.1-4, L-26.2-1 to L-26.2-3, L-26.2-6, L-26.3-5: named, invited, and paired there with no more than it had."""
        self.home()
        self.pair("mila", rating_cap={"age": 12})
        listed = self.ok(self.call())
        self.assertEqual(listed["items"], [{k: self.item[k] for k in ("uid", "name", "urls", "spki")}])
        [item] = rules.read_companions(listed)
        self.assertEqual(rules.to_offer([item], [self.srv.lib.uid]), [self.far.lib.uid])
        status, headers, body = self.invite()
        self.assertEqual((status, headers["Cache-Control"]), (201, "no-store"), body)
        invitation = json.loads(body)
        self.assertEqual((invitation["scopes"], invitation["rating_cap"]), (["library", "saves"], {"age": 12}))
        hello = self.ok(self.far.get("/.well-known/lantern"))
        self.assertTrue(rules.may_redeem(item, hello["uid"], self.far.server.spki, False))
        seed, public = client.ed25519_keypair()
        asked = {**device("Mila's Switch", "library", "saves", "messages"), "invitation": invitation["code"],
                 "key": {"alg": "ed25519", "public_key": base64.b64encode(public).decode()}}
        code = self.far.start_pairing(asked)
        got = self.ok(self.far.signed(code["poll"], None, seed))
        self.assertEqual((got["scopes"], got["rating_cap"]), (["library", "saves"], {"age": 12}))
        self.assertEqual(self.far.request(V1 + "/pairing", data=asked)[0], 410)      # for one device

    def test_never_admin(self):
        """L-26.2-2."""
        self.home()
        self.token, self.seed, _ = self.srv.pair_keyed("mila", EVERY_SCOPE)
        self.assertNotIn("admin", self.ok(self.invite(), 201)["scopes"])

    def test_who_sees_them(self):
        """L-26-3, L-26.1-2, L-26.2-7: a bound token of an account that has a place there; the others get no word."""
        self.home(accounts=["mila"])
        self.pair()
        bearer = self.srv.pair("mila")
        for features, answers in (
                (self.ok(self.call(V1 + "/")), (self.call(), self.invite())),
                (self.ok(self.srv.get(V1 + "/", bearer)), (self.srv.get(LIST, bearer),)),
                (self.ok(self.srv.get(V1 + "/")), (self.srv.get(LIST), self.srv.request(f"{LIST}/{FAR}/invitation", method="POST")))):
            self.assertEqual(features["features"]["companions"], 0)
            for status, _, body in answers:
                self.assertEqual(status, 404)
                self.assertNotIn(b"Holiday", body)
        self.token, self.seed, _ = self.srv.pair_keyed("mila", EVERY_SCOPE)
        self.assertEqual(self.ok(self.call(V1 + "/"))["features"]["companions"], 1)
        self.assertEqual(self.invite(FAR)[0], 404)

    def test_an_address_of_a_private_network(self):
        """L-26.1-5."""
        c = companions.Companions([{**self.item, "urls": ["https://holidays.example.org", "https://192.168.8.20"]}], None, None,
                                  ls.PRIVATE_NETS)
        self.assertEqual(c.listed("lea", "192.168.1.4")[0]["urls"], ["https://holidays.example.org", "https://192.168.8.20"])
        self.assertEqual(c.listed("lea", "203.0.113.4")[0]["urls"], ["https://holidays.example.org"])

    def test_never_itself(self):
        """L-26.1-1."""
        self.assertEqual(companions.Companions([self.item], self.item["uid"], None, []).items, [])

    def test_another_server_answers(self):
        """L-26.1-3, L-26.2-8: neither another key nor another uid gets the admin's token, and the device is told to wait."""
        for wrong in ({"spki": "0" * 64}, {"uid": FAR}, {"urls": ["https://127.0.0.1:9"]}):
            with self.subTest(wrong), mock.patch.object(ls, "log") as said:
                self.home(**wrong)
                self.pair()
                status, headers, body = self.invite(wrong.get("uid"))
                self.assertEqual((status, json.loads(body)["code"], headers["Retry-After"]), (503, "unavailable", "60"))
                self.assertIn("no invitation", said.call_args[0][0])
        self.assertEqual(self.far.server.invitations.listed(), [])

    def test_its_second_address(self):
        """§ 26.1: the addresses are tried in their order."""
        self.home(urls=["https://127.0.0.1:9", self.item["urls"][0]])
        self.pair()
        self.ok(self.invite(), 201)

    def test_ten_in_an_hour(self):
        """L-26.2-5."""
        self.home()
        self.pair()
        for _ in range(companions.PER_HOUR):
            self.ok(self.invite(), 201)
        status, headers, _ = self.invite()
        self.assertEqual(status, 429)
        self.assertGreater(int(headers["Retry-After"]), 3000)

    def test_revoked_here(self):
        """L-26.2-9: whoever runs the server is told that it remains to be done there."""
        self.home()
        self.pair()
        with mock.patch.object(ls, "log") as said:
            self.assertEqual(self.call(V1 + "/account/devices/current", "DELETE")[0], 204)
        self.assertIn("Holiday house", said.call_args[0][0])

    def test_the_suite(self):
        """The suite's checks pass, and its invitation is of the calling token."""
        self.home()
        self.pair(rating_cap={"age": 12})
        code, report = run_suite(self.srv.url, "--token", self.token, "--key", self.key)
        self.assertEqual([x for x in report.splitlines() if x.startswith("FAIL")], [], report)
        self.assertEqual(code, 0)
        for check in ("list", "closed", "unknown", "invitation"):
            self.assertRegex(report, rf"PASS  § 26\S*\s+companions.{check} ")
        for _, invitation in self.far.server.invitations.listed():
            self.assertNotIn(invitation["code"], report)


class File(unittest.TestCase):
    def read(self, **more):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "device.key").write_text(base64.b64encode(bytes(32)).decode(), encoding="ascii")
            c = {"name": "Holiday house", "uid": FAR, "urls": ["https://holidays.example.org"], "token": "et_x", "key": "device.key",
                 **more}
            path = Path(tmp) / "companions.json"
            path.write_text(json.dumps({"schema": 1, "companions": [{k: v for k, v in c.items() if v is not None}]}), encoding="utf-8")
            return companions.read(path)

    def test_a_file(self):
        self.assertEqual(self.read()[0]["seed"], bytes(32))
        for wrong in ({"name": ""}, {"uid": "home"}, {"urls": []}, {"urls": ["http://192.168.8.20"]}, {"spki": "4a5f"},
                      {"accounts": "lea"}, {"token": None}, {"urls": ["https://holidays.example.org/x"]}):
            with self.subTest(wrong), self.assertRaises(ValueError):
                self.read(**wrong)

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("sys.stderr", io.StringIO()) as said, self.assertRaises(SystemExit):
            (Path(tmp) / "companions.json").write_text('{"schema": 2}', encoding="utf-8")
            ls.main(["--library", tmp, "--companions", str(Path(tmp) / "companions.json")])
        self.assertIn("--companions", said.getvalue())


class Vectors(unittest.TestCase):
    def test_vectors(self):
        """L-26.3-1, L-26.3-2, L-26.3-4, L-26.3-5, L-26.3-9, L-26.3-10; L-26.2-2, L-26.2-3."""
        doc = json.loads((ROOT / "vectors" / "companions.json").read_text(encoding="utf-8"))
        for c in doc["lists"]:
            self.assertEqual(rules.read_companions(c["document"]), c["reads"], c["name"])
        for c in doc["offers"]:
            self.assertEqual(rules.to_offer(doc["items"], c["known"], c["refused"], c["by_companion"]), c["offers"], c["name"])
        for c in doc["redeem"]:
            self.assertEqual(rules.may_redeem(c["companion"], c["uid"], c["presented"], c["vouched"]), c["may"], c["name"])
        for c in doc["opens"]:
            self.assertEqual(companions.may_open(c["token"]["scopes"], c["token"].get("rating_cap")), c["opens"], c["name"])
        for c in doc["moved"]:
            self.assertEqual(rules.at_new_address(c["pinned"], c["uid"], c["said"], c["presented"], c["vouched"]), c["does"], c["name"])


if __name__ == "__main__":
    unittest.main()
