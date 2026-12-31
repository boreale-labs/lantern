"""One account's devices together (SPEC.md § 28) on the reference server, with the suite; and its vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
import lantern_e2e as e2e
from test_account import Case, device
from test_conformance import run_suite
from test_telemetry import PEOPLE, V1

from server import groups as store
from server import lantern_server as ls

HOMEBREW = "org.example.frostline"
ROUTE = V1 + "/groups/" + HOMEBREW
FAMILY = {**PEOPLE, "users": [{**u, "scopes": ["library", "saves", "account", "groups"]} if u["name"] == "lea" else u
                              for u in PEOPLE["users"]]}


class Vectors(unittest.TestCase):
    doc = json.loads((ROOT / "vectors" / "groups.json").read_text(encoding="utf-8"))

    def test_keys_and_sealed(self):
        """L-28-14, L-28-18."""
        for k in self.doc["keys"]:
            self.assertEqual(e2e.group_key(bytes.fromhex(k["save_key"]), k["homebrew"]).hex(), k["group_key"])
        for c in self.doc["sealed"]:
            got = e2e.group_open(bytes.fromhex(c["save_key"]), base64.b64decode(c["sealed"]), c["homebrew"],
                                 c["device_id"], c["document"], c["seq"])
            self.assertEqual(got.decode(), c["plaintext"], c["name"])
        for c in self.doc["refused"]:
            with self.assertRaises(e2e.Refused, msg=c["name"]):
                e2e.group_open(bytes.fromhex(c["save_key"]), base64.b64decode(c["sealed"]), c["homebrew"],
                               c["device_id"], c["document"], c["seq"])

    def test_what_a_reader_concludes(self):
        """L-28-21, L-28-22, L-28-24, L-28-26 to L-28-28, L-28-31, L-28-33, L-28-34, L-28-40."""
        for c in self.doc["takes"]:
            self.assertEqual(client.group_takes(c["highest"], c["seq"]), c["takes"], c["name"])
        for c in self.doc["seqs"]:
            self.assertEqual(client.group_next_seq(c["last"], c["now"]), c["seq"], c["name"])
        for c in self.doc["aways"]:
            self.assertEqual(client.group_away(c["every"], c["quiet"]), c["away"], c["name"])
        for c in self.doc["resends"]:
            self.assertEqual(client.group_resends(c["sent"], c["listed"]), c["again"], c["name"])
        for c in self.doc["answers"]:
            self.assertEqual(client.group_answer(c["status"], c["code"], c["took_part"], c["offered"]), c["is"], c["name"])
        for c in self.doc["members"]:
            got = client.group_member(c["confirmed"], c["devices"], c["own"], c["member"], c["device_id"])
            self.assertEqual(got, c["does"], c["name"])
        for c in self.doc["minutes"]:
            self.assertEqual(client.group_minutes(c["taken"], c["told"]), c["keeps"], c["name"])


class Devices(Case):
    def start(self, groups=True, **options):
        self.srv = self.running(FAMILY, groups=groups, **options)

    def paired(self, name, *scopes):
        """(token, its key's seed): a device bound to a key, its exchanges signed."""
        token, seed, _ = self.srv.pair_keyed("lea", device(name, *(scopes or ("library", "saves", "groups"))))
        return token, seed

    def send(self, who, documents, since=None, route=ROUTE, method="POST"):
        body = None if documents is None else json.dumps(
            {"schema": 1, "documents": documents, **({"since": since} if since else {})}).encode()
        return self.srv.signed(route, who[0], who[1], method=method, data=body,
                               headers={"Content-Type": "application/json"} if body else None)

    def sealed(self, seq, name="presence", size=0):
        data = store.MAGIC + bytes(48 + size)
        return {"name": name, "seq": seq, "sealed": base64.b64encode(data).decode()}

    def exchange(self, who, documents=(), since=None):
        return self.ok(self.send(who, list(documents), since))

    def test_off_until_turned_on(self):
        """L-28-1, L-28-2: 0 and 404 while off; never a bearer-only token."""
        self.start(groups=None)
        one = self.paired("Lea's Switch")
        self.assertEqual(self.ok(self.srv.signed("/.well-known/lantern", *one))["features"]["groups"], 0)
        self.assertEqual(self.send(one, [])[0], 404)
        self.start()
        bare = self.srv.pair("lea", device("Lea's Switch", "library", "groups"))
        self.assertEqual(self.ok(self.srv.get("/.well-known/lantern", bare))["features"]["groups"], 0)
        self.assertEqual(self.srv.request(ROUTE, bare, data={"schema": 1, "documents": []})[0], 403)

    def test_two_devices(self):
        """L-28-6, L-28-7, L-28-12: the latest of each, given to the others once; erased when asked or revoked."""
        self.start()
        one, two = self.paired("Lea's Switch"), self.paired("Living room Switch")
        first = self.exchange(one, [self.sealed(100)])
        mine = first["devices"][0]["device_id"]
        self.assertEqual(first["devices"], [{"device_id": mine, "current": True,
                                             "documents": [{"name": "presence", "seq": 100}]}])
        seen = self.exchange(two)
        self.assertEqual([d["current"] for d in seen["devices"]], [True, False])
        self.assertEqual(seen["devices"][1]["documents"], [self.sealed(100)])
        self.exchange(one, [self.sealed(99, size=1)])        # older: ignored
        again = self.exchange(two, since=seen["since"])
        self.assertEqual((again["devices"][1]["device_id"], again["devices"][1]["documents"]), (mine, []))
        self.exchange(one, [self.sealed(101)])
        self.assertEqual(self.exchange(two, since=seen["since"])["devices"][1]["documents"], [self.sealed(101)])
        self.assertEqual(self.send(one, None, route=ROUTE + "/devices/current", method="DELETE")[0], 204)
        self.assertEqual(len(self.exchange(two)["devices"]), 1)
        self.exchange(one, [self.sealed(102)])
        self.assertEqual(self.send(one, None, route=V1 + "/account/devices/current", method="DELETE")[0], 204)
        self.assertEqual(len(self.exchange(two)["devices"]), 1)

    def test_closed_to_new_devices(self):
        """L-28-5: those there go on; a first document gives 403."""
        self.start()
        one = self.paired("Lea's Switch")
        self.exchange(one, [self.sealed(1)])
        self.srv.server.groups.new = False
        two = self.paired("Living room Switch")
        self.assertIs(self.ok(self.srv.signed("/.well-known/lantern", *two))["limits"]["groups_new"], False)
        answer = self.send(two, [self.sealed(1)])
        self.assertEqual((answer[0], json.loads(answer[2])["code"]), (403, "forbidden"), answer[2])
        self.assertEqual(len(self.exchange(two)["devices"]), 2)
        self.exchange(one, [self.sealed(2)])

    def test_limits(self):
        """L-28-9, L-28-10."""
        self.start()
        one = self.paired("Lea's Switch")
        self.assertEqual(self.send(one, [self.sealed(1, "presence\n")])[0], 400)       # not a name: the line feed
        self.assertEqual(self.send(one, [self.sealed(1, size=store.MOST)])[0], 413)
        self.exchange(one, [self.sealed(1, f"n{i}") for i in range(store.NAMES)])
        self.assertEqual(self.send(one, [self.sealed(1, "one_more")])[0], 413)
        for i in range(store.HOMEBREWS - 1):
            self.ok(self.send(one, [self.sealed(1)], route=f"{ROUTE}-{i}"))
        self.assertEqual(self.send(one, [self.sealed(1)], route=ROUTE + "-more")[0], 413)

    def test_turned_off_erases(self):
        """L-28-12."""
        with tempfile.TemporaryDirectory() as folder:
            kept = store.Groups(Path(folder) / "groups", ls.read_versioned, ls.write_json, ls.now_utc)
            kept.exchange("lea", HOMEBREW, "d_1", None, [self.sealed(1)])
            self.start(groups=None, saves=ls.Saves(folder))
            self.assertEqual(json.loads((Path(folder) / "groups" / "index.json").read_text())["documents"], [])

    def test_the_suite(self):
        """L-28-2, L-28-6, L-28-9: the suite passes the reference server that relays."""
        self.start()
        token = self.srv.pair_keyed("lea", device("Suite", "library", "saves", "groups"))
        code, report = run_suite(self.srv.url, "--token", token[0], "--key", token[2])
        self.assertEqual((code, [x for x in report.splitlines() if x.startswith("FAIL")]), (0, []), report)
        for check in ("groups.bound", "groups.cycle", "groups.refused", "groups.erase"):
            self.assertRegex(report, rf"PASS  § \S+\s+{check} ", report)


if __name__ == "__main__":
    unittest.main()
