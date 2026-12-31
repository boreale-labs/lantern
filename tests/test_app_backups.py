"""An app's own backups (SPEC.md § 9.5), on the reference server, with the suite, which fails the servers that get
them wrong; and the scheme's vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import contextlib
import hashlib
import io
import json
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_e2e as e2e
from test_account import Case, device
from test_conformance import EVERY_SCOPE, USERS, run_suite

from server import lantern_server as ls

V1 = "/api/lantern/v1"
ROUTE = V1 + "/app-backups"
APP, NOTES = "org.example.frostline", "org.example.frostline-notes"
PEOPLE = {**USERS, "users": [{**u, "scopes": ["library", "saves", "app_backups"]} if u["name"] in ("lea", "ines") else u
                             for u in USERS["users"]]}
CONSOLE = device("Lea's Switch", "library", "saves", "app_backups")
KEY = hashlib.sha256(b"a fictional save key").digest()


def sealed(content=b"{}", homebrew=APP, key=KEY):
    return e2e.encrypt(key, content, secrets.token_bytes(32), secrets.token_bytes(24), homebrew)


class AppBackups(Case):
    def start(self, **options):
        self.srv = self.running(PEOPLE, app_backups=options or True)
        self.lea = self.srv.pair("lea", CONSOLE)

    def send(self, data, token=None, homebrew=APP, platform="switch", **headers):
        sent = {"Content-Type": "application/octet-stream",
                "Content-Digest": f"sha-256=:{base64.b64encode(hashlib.sha256(data).digest()).decode()}:",
                "Lantern-Save-Encryption": f"{e2e.APP_SCHEME}; key_id={e2e.key_id(KEY)}",
                **{k.replace("_", "-"): v for k, v in headers.items()}}
        if platform:
            sent["Lantern-Platform"] = platform
        return self.srv.request(f"{ROUTE}/{homebrew}", token or self.lea, method="POST", data=data,
                                headers={k: v for k, v in sent.items() if v is not None})

    def listed(self, token=None, query=""):
        return self.ok(self.srv.get(ROUTE + query, token or self.lea))["items"]

    def erase(self, path, token=None):
        return self.srv.request(ROUTE + path, token or self.lea, method="DELETE")[0]

    def hello(self, token=None):
        return self.ok(self.srv.get(V1, token or self.lea))

    def test_off_until_its_owner_turns_it_on(self):
        """L-9.5-1, L-9.5-2: at 0, no limits, 404 on every route."""
        self.srv = self.running(PEOPLE)
        self.lea = self.srv.pair("lea", CONSOLE)
        hello = self.hello()
        self.assertEqual(hello["features"]["app_backups"], 0)
        self.assertNotIn("app_backup_size", hello["limits"])
        self.assertEqual(self.srv.get(ROUTE, self.lea)[0], 404)
        self.assertEqual(self.send(sealed())[0], 404)

    def test_its_own_scope(self):
        """L-9.5-1: `saves` does not give it; nobody has it without a token."""
        self.start()
        self.assertEqual(self.hello()["features"]["app_backups"], 1)
        saves = self.srv.pair("lea", device("Lea's Deck", "library", "saves"))
        self.assertEqual(self.hello(saves)["features"]["app_backups"], 0)
        self.assertEqual(self.srv.get(ROUTE, saves)[0], 403)
        self.assertEqual(self.srv.get(ROUTE)[0], 401)

    def test_kept_as_sent(self):
        """L-9.5-8, L-9.5-9, L-9.5-11"""
        self.start()
        data = sealed(b"a play history")
        entry = self.ok(self.send(data), 201)
        self.assertEqual(self.ok(self.send(data))["backup_id"], entry["backup_id"])
        self.assertEqual(entry["device"], "Lea's Switch")
        self.assertEqual([i["backup_id"] for i in self.listed()], [entry["backup_id"]])
        path = f"/{APP}/{entry['backup_id']}"
        self.assertEqual(self.srv.get(ROUTE + path, self.lea)[2], data)
        self.assertEqual(self.ok(self.srv.get(V1 + "/account", self.lea))["totals"]["app_backups"], 1)
        self.assertEqual((self.erase(path), self.srv.get(ROUTE + path, self.lea)[0], self.erase(path)), (204, 404, 404))
        self.assertEqual(list((self.srv.server.app_backups.folder / "data").iterdir()), [])

    def test_a_part_read_by_ranges(self):
        """L-9.5-24: the header and the last chunk, by ranges, open."""
        self.start()
        data = sealed(bytes(70000))
        path = f"{ROUTE}/{APP}/{self.ok(self.send(data), 201)['backup_id']}"
        head = self.srv.get(path, self.lea, headers={"Range": f"bytes=0-{e2e.HEADER - 1}"})
        start, end = e2e.chunk_range(len(data), 1)
        last = self.srv.get(path, self.lea, headers={"Range": f"bytes={start}-{end}"})
        self.assertEqual((head[0], last[0]), (206, 206))
        self.assertEqual(len(e2e.open_chunks(KEY, head[2], len(data), {1: last[2]}, APP)[1]), 70000 - e2e.CHUNK)

    def test_what_it_holds(self):
        """L-9.5-32, L-9.5-33, L-9.5-35, L-9.5-36, L-9.5-37: asked or not, and erased when asked no more."""
        told = {"Lantern_App_Backup_Parts": "activity, settings", "Lantern_App_Version": "1.5.0"}
        for level in (None, "optional", "proposed", "required"):
            with self.subTest(level):
                self.start(parts=level)
                self.assertEqual(self.hello()["limits"].get("app_backup_parts"), level)
                bare = self.send(sealed())[0]
                self.assertEqual(bare, 403 if level == "required" else 201)
                entry = self.ok(self.send(sealed(), **told), 201)
                self.assertEqual(entry.get("parts"), ["activity", "settings"] if level else None)
                self.assertEqual(entry.get("app_version"), "1.5.0" if level else None)
                self.assertEqual(self.send(sealed(), Lantern_App_Version="1.5.0")[0],
                                 400 if level else 201)
                self.assertEqual(self.erase(f"/{APP}/{entry['backup_id']}"), 204)
                code, report = run_suite(self.srv.url, "--token", self.lea)
                self.assertEqual(code, 0, report)
                self.assertRegex(report, r"PASS  § \S+\s+app-backups.parts ")
        backups = self.srv.server.app_backups
        entry = self.ok(self.send(sealed(), **told), 201)
        backups.parts = None
        backups.forget_parts()
        kept = next(i for i in self.listed() if i["backup_id"] == entry["backup_id"])
        self.assertNotIn("parts", kept)
        self.assertNotIn("app_version", kept)

    def test_each_account_its_own(self):
        """L-9.5-4: not another's, nor an administrator's to see."""
        self.start()
        entry = self.ok(self.send(sealed()), 201)
        ines, admin = self.srv.pair("ines", CONSOLE), self.srv.pair("mila", EVERY_SCOPE)
        for token in (ines, admin):
            self.assertEqual(self.listed(token), [])
            self.assertEqual(self.srv.get(f"{ROUTE}/{APP}/{entry['backup_id']}", token)[0], 404)
            self.assertEqual(self.erase(f"/{APP}/{entry['backup_id']}", token), 404)
            self.assertEqual(self.erase(f"/{APP}", token), 204)
        self.assertEqual(len(self.listed()), 1)

    def test_the_oldest_of_its_own_goes(self):
        """L-9.5-7, L-9.5-10: neither another device's, homebrew's nor platform's."""
        self.start(kept=2)
        other = self.srv.pair("lea", {**CONSOLE, "device": "Lea's other Switch"})
        others = [self.ok(self.send(sealed(), other), 201), self.ok(self.send(sealed(), homebrew=NOTES), 201),
                  self.ok(self.send(sealed(), platform="switch2"), 201)]
        mine = [self.ok(self.send(sealed()), 201) for _ in range(3)]
        self.assertEqual([i["backup_id"] for i in self.listed()],
                         [i["backup_id"] for i in (mine[2], mine[1], others[2], others[1], others[0])])
        self.assertEqual(len(self.listed(query=f"?homebrew={APP}")), 4)
        self.assertEqual(self.erase(f"/{APP}"), 204)
        self.assertEqual([i["homebrew"] for i in self.listed()], [NOTES])

    def test_pages(self):
        """L-9.5-4: a page at a time, none twice nor missed while others come."""
        self.start()
        ids = [self.ok(self.send(sealed()), 201)["backup_id"] for _ in range(5)][::-1]
        page = self.ok(self.srv.get(ROUTE + "?page_size=2", self.lea))
        seen = [i["backup_id"] for i in page["items"]]
        self.ok(self.send(sealed()), 201)
        while page["next"]:
            page = self.ok(self.srv.get(f"{ROUTE}?page_size=2&cursor={page['next']}", self.lea))
            seen += [i["backup_id"] for i in page["items"]]
        self.assertEqual(seen, ids)

    def test_an_account_full(self):
        """L-9.5-10: 413, and nothing dropped."""
        self.start(total=300)
        self.ok(self.send(sealed()), 201)
        self.ok(self.send(sealed()), 201)
        self.assertEqual(self.send(sealed())[0], 413)
        self.assertEqual(len(self.listed()), 2)

    def test_refused(self):
        """L-9.5-5, L-9.5-6: nothing of it kept."""
        self.start()
        data = sealed()
        save = e2e.encrypt(KEY, b"{}", bytes(32), bytes(24))
        for status, sent, more in ((400, b"in clear" * 20, {}), (400, save, {}), (400, data[:103], {}),
                                   (400, data, {"Lantern_Save_Encryption": None}), (400, data, {"Content_Digest": None}),
                                   (400, data, {"Lantern_Save_Encryption": f"{e2e.SCHEME}; key_id={e2e.key_id(KEY)}"}),
                                   (400, data, {"platform": None}), (400, data, {"homebrew": "frostline"}),
                                   (422, data, {"Content_Digest": f"sha-256=:{base64.b64encode(bytes(32)).decode()}:"})):
            with self.subTest(more=more, size=len(sent)):
                self.assertEqual(self.send(sent, **more)[0], status)
        self.assertEqual(self.listed(), [])

    def test_closed_to_new_ones(self):
        """L-9.5-22: 403 to a new one; those kept are listed, given and erased. The suite agrees."""
        self.start()
        data = sealed()
        entry = self.ok(self.send(data), 201)
        self.srv.server.app_backups.new = False
        self.assertIs(self.hello()["limits"]["app_backups_new"], False)
        self.assertEqual((self.send(sealed())[0], self.send(data)[0]), (403, 403))
        self.assertEqual(self.srv.get(f"{ROUTE}/{APP}/{entry['backup_id']}", self.lea)[2], data)
        code, report = run_suite(self.srv.url, "--token", self.lea)
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"PASS  § \S+\s+app-backups.closed ")
        self.assertRegex(report, r"SKIP  § \S+\s+app-backups.cycle ")
        self.assertEqual([i["backup_id"] for i in self.listed()], [entry["backup_id"]])
        self.assertEqual(self.erase(f"/{APP}"), 204)
        self.assertEqual(self.listed(), [])

    def test_an_account_deleted(self):
        """L-5.7-7: its backups go with it, those kept before the family was turned off too."""
        self.start()
        admin, on = self.srv.pair("mila", EVERY_SCOPE), self.srv.server.app_backups
        for name, now in (("camille", on), ("robin", None)):
            self.srv.server.app_backups = on
            self.ok(self.srv.request(V1 + "/admin/users", admin, data={
                "schema": 1, "name": name, "scopes": CONSOLE["scopes"]}), 201)
            self.ok(self.send(sealed(), self.srv.pair(name, CONSOLE)), 201)
            self.srv.server.app_backups = now
            self.ok(self.srv.request(f"{V1}/admin/users/{name}?confirm={name}", admin, method="DELETE"), 204)
            self.assertEqual(json.loads(on.path.read_text())["backups"], [])
            self.assertEqual(list((on.folder / "data").iterdir()), [])

    def test_a_newer_index_is_left_alone(self):
        """The family is off, and the file as it was."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index.json"
            path.write_text('{"schema": 2, "backups": {}}')
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                kept = ls.AppBackups(tmp)
            kept.write()
            self.assertFalse(kept.available)
            self.assertEqual(path.read_text(), '{"schema": 2, "backups": {}}')

    def test_the_suite_sees_a_server_that_gets_it_wrong(self):
        """The suite fails one that keeps what is not encrypted, and one that keeps the same bytes twice."""
        self.start()
        token = self.srv.pair("lea", CONSOLE)

        def fails(cid):
            code, report = run_suite(self.srv.url, "--token", token)
            self.assertEqual(code, 1, report)
            self.assertRegex(report, rf"FAIL  § \S+\s+{cid} ")
        with mock.patch.object(ls, "APP_E2E_MAGIC", ls.E2E_MAGIC):
            fails("app-backups.refused")
        add = ls.AppBackups.add

        def twice(backups, user, data, fields):
            entry, _ = add(backups, user, data, fields)
            backups.index["backups"][-1]["sha256"] = "0" * 64       # not recognized the next time
            return entry, True
        with mock.patch.object(ls.AppBackups, "add", twice):
            fails("app-backups.cycle")


class Vectors(unittest.TestCase):
    """vectors/app-backups.json against conformance/lantern_e2e.py (SPEC.md § 9.5)."""

    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((ROOT / "vectors" / "app-backups.json").read_text(encoding="utf-8"))

    def test_wrapping_keys(self):
        for w in self.doc["wrapping"]:
            key = bytes.fromhex(w["save_key"])
            self.assertEqual((e2e.key_id(key), e2e.wrapping_key(key, w["homebrew"]).hex()),
                             (w["key_id"], w["wrapping_key"]))

    def test_backups(self):
        for b in self.doc["backups"]:
            with self.subTest(b["name"]):
                key, c = bytes.fromhex(b["save_key"]), b["content"]
                content = bytes.fromhex(c) if isinstance(c, str) else bytes(i % 251 for i in range(c["size"]))
                data = e2e.encrypt(key, content, bytes.fromhex(b["file_key"]), bytes.fromhex(b["wrap_nonce"]),
                                   b["homebrew"])
                self.assertEqual((len(data), hashlib.sha256(data).hexdigest()), (b["size"], b["sha256"]))
                self.assertEqual(e2e.decrypt(key, data, b["homebrew"]), content)

    def test_partial(self):
        by_name = {b["name"]: b for b in self.doc["backups"]}
        for p in self.doc["partial"]:
            with self.subTest(p["name"]):
                b = by_name[p["backup"]]
                key = bytes.fromhex(b["save_key"])
                data = e2e.encrypt(key, bytes(i % 251 for i in range(b["content"]["size"])),
                                   bytes.fromhex(b["file_key"]), bytes.fromhex(b["wrap_nonce"]), b["homebrew"])
                if p["name"] == "A chunk given for another":
                    one = e2e.chunk_range(len(data), 0)[1] + 1
                    data = data[:e2e.HEADER] + data[one:].ljust(one - e2e.HEADER, b"\0") + data[one:]
                elif p["size"] > len(data):
                    data += bytes(p["size"] - len(data))
                chunks = {int(i): data[a:z + 1] for i, (a, z) in p["ranges"].items()}
                if p["opens"]:
                    opened = e2e.open_chunks(key, data[:e2e.HEADER], p["size"], chunks, b["homebrew"])
                    self.assertEqual({str(i): hashlib.sha256(c).hexdigest() for i, c in opened.items()}, p["sha256"])
                else:
                    with self.assertRaises(e2e.Refused):
                        e2e.open_chunks(key, data[:e2e.HEADER], p["size"], chunks, b["homebrew"])

    def test_refused(self):
        for r in self.doc["refused"]:
            with self.subTest(r["name"]), self.assertRaises(e2e.Refused):
                e2e.decrypt(bytes.fromhex(r["save_key"]), bytes.fromhex(r["data"]), r["homebrew"])


if __name__ == "__main__":
    unittest.main()
