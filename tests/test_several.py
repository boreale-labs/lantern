"""One file from several servers (SPEC.md § 22.6): its vectors, and the suite's --second against two reference servers,
with the servers it must catch.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_conformance import USERS, Running, run_suite
from test_v07 import stream

from server import lantern_server as ls

VECTORS = json.loads((ROOT / "vectors" / "several-servers.json").read_text(encoding="utf-8"))


class Vectors(unittest.TestCase):
    def test_mixes(self):
        """L-22.6-1, L-22.6-2, L-22.6-4, L-22.6-15: whose bytes may go in one file, and by which index."""
        for case in VECTORS["mixes"]:
            servers = [{**s, "index": None if s["index"] is None else s["index"].encode()} for s in case["servers"]]
            self.assertEqual(client.shared_index(servers), (case["same_file"], case["index_of"]), case["name"])

    def test_reads(self):
        """L-22.6-2, L-22.6-6, L-22.6-8: which server each chunk comes from, and what a wrong one leads to."""
        v = VECTORS["reads"]
        data, index = stream(v["file"]["seed"], v["file"]["size"]), json.loads(v["index"])
        self.assertEqual(hashlib.sha256(data).hexdigest(), index["sha256"])
        for case in v["cases"]:
            asked = [[] for _ in case["servers"]]

            def reader(i, s, asked=asked):
                served = bytearray(data)
                for at in s.get("changed_bytes", []):
                    served[at] ^= 1

                def read(start, end):
                    asked[i].append(start)
                    return None if start >= s.get("stops_at", len(data)) else bytes(served[start:end + 1])
                return read
            got = client.take_shared(index, [reader(i, s) for i, s in enumerate(case["servers"])])
            self.assertEqual((got["from"], got["wrong"], got["away"], got["index"], got["data"] == data),
                             (case["chunks_from"], case["wrong"], case["away"], case["index_holds"], case["complete"]),
                             case["name"])
            for i in got["wrong"]:      # nothing more is asked of a server after its wrong chunk
                self.assertEqual(asked[i].index(asked[i][-1]), len(asked[i]) - 1, case["name"])
                self.assertEqual(asked[i][-1] // 65536, min(b // 65536 for b in case["servers"][i]["changed_bytes"]))

    def test_requests(self):
        """L-22.6-10, L-22.6-11: what a request to one server says of another."""
        v = VECTORS["requests"]
        for case in v["cases"]:
            told = client.tells_of_others(case["request"], v["to"], [v["other"]])
            self.assertEqual((told, not told), (case["tells"], case["allowed"]), case["name"])

    def test_limits(self):
        """L-22.6-14: a wait or a refusal holds for the server that gave it."""
        for case in VECTORS["limits"]:
            self.assertEqual(client.servers_to_ask(case["answers"], case["servers"], case["now"]), case["ask"], case["name"])

    def test_ends(self):
        """L-22.5-3: when an installation made as the file came is final."""
        for case in VECTORS["ends"]:
            self.assertEqual(client.may_finish(case["profile_gives_digests"], case["every_chunk_checked"],
                                               case["whole_file"], case["contents"]), case["final"], case["name"])


class Liar(ls.Handler):
    """A server that changes the first byte of each range of a file."""

    def send_file(self, *args, **kw):
        if not self.headers.get("Range"):
            return super().send_file(*args, **kw)
        out, held = self.wfile, bytearray()

        class Changed:
            def write(self, data):
                held.extend(data)
                return len(data)

            def __getattr__(self, name):
                return getattr(out, name)
        self.wfile = Changed()
        try:
            return super().send_file(*args, **kw)
        finally:
            self.wfile = out
            at = held.find(b"\r\n\r\n") + 4
            if at < len(held):
                held[at] ^= 1
            out.write(held)


class Suite(unittest.TestCase):
    """conformance/run.py's --second."""

    def running(self, **options):
        srv = Running(**options)
        self.addCleanup(srv.close)
        return srv

    def outcome(self, report, cid):
        found = re.search(rf"^(\w+) +§ \S+ +{re.escape(cid)} ", report, re.M)
        return found and found.group(1)

    def test_two_servers(self):
        """L-22.1-1, L-22.6-10: two servers of the same files; each gets its own token alone."""
        first, second = self.running(), self.running(users=USERS)
        code, report = run_suite(first.url, "--second", second.url, "--second-token", self.token(second))
        self.assertEqual(code, 0, report)
        for cid in ("several.files", "several.indexes", "several.read"):
            self.assertEqual(self.outcome(report, cid), "PASS", report)
        self.assertRegex(report, r"[1-9]\d* file\(s\) read from the two")

    def token(self, srv):
        return srv.pair("lea")

    def test_the_same_server_twice(self):
        """L-22.6-15."""
        srv = self.running()
        code, report = run_suite(srv.url, "--second", srv.url)
        self.assertEqual((code, self.outcome(report, "several.files")), (1, "FAIL"), report)

    def test_a_second_that_sends_other_bytes(self):
        """L-22.6-6: the suite says which one did."""
        first, second = self.running(), self.running(handler=Liar)
        code, report = run_suite(first.url, "--second", second.url)
        self.assertEqual((code, self.outcome(report, "several.read")), (1, "FAIL"), report)
        self.assertIn("a chunk from the second server does not match", report)

    def test_two_indexes_that_differ(self):
        """L-22.6-4: the same cut, another chunk: one of the two is wrong."""
        first, second = self.running(), self.running()
        for sha, raw in list(second.lib.indexes.items()):
            index = json.loads(raw)
            index["chunks"][0][1] = "0" * 64
            second.lib.indexes[sha] = client.canonical(index)
        second.lib.scan()
        code, report = run_suite(first.url, "--second", second.url)
        self.assertEqual((code, self.outcome(report, "several.indexes")), (1, "FAIL"), report)

    def test_chunks_of_another_size(self):
        """L-22.4-2: a warning, since a client can still use the index."""
        srv = self.running()
        app = next(a for a in json.loads(srv.get("/api/lantern/v1/apps?page_size=500")[2])["items"] if a.get("chunks"))
        data = srv.get(app["file"])[2]
        srv.lib.indexes[app["sha256"]] = client.chunk_index(data, 65536, client.FIXED_ALG)[1]
        srv.lib.scan()
        code, report = run_suite(srv.url)
        self.assertEqual((code, self.outcome(report, "deltas.fixed-size")), (0, "WARN"), report)


if __name__ == "__main__":
    unittest.main()
