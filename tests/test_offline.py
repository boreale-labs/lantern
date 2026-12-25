"""What a server signs for when it is away (SPEC.md § 27): the vectors, the reference server, a holder that its server
leaves, and the suite.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import hashlib
import json
import ssl
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from email.message import Message
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_account import Case, device
from test_conformance import run_suite

from server import offline, peer, signatures

V1 = "/api/lantern/v1"
OFFLINE = V1 + "/offline"
LIBRARY = device("Lea's Switch", "library")
DAY = 86400


def as_headers(values):
    """A request's headers as a server reads them: their names in any case."""
    out = Message()
    for name, value in values.items():
        out[name] = value
    return out


class Vectors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = json.loads((ROOT / "vectors" / "offline.json").read_text(encoding="utf-8"))
        cls.key = base64.b64decode(cls.v["key"]["public_key"])

    def test_trees(self):
        """L-27.2-2, L-27.4-4: the server's tree and the client's are one, and each proof leads to its root."""
        for tree in self.v["trees"]:
            files = tree["files"]
            self.assertEqual((offline.root(files), client.files_root(files)), (tree["root"],) * 2)
            for i, (sha, proof) in enumerate(zip(files, tree["proofs"], strict=True)):
                self.assertEqual((offline.proof_text(files, sha), client.file_proof(files, sha)), (proof, proof))
                place, path = offline.read_proof(proof)
                self.assertEqual(place, i)
                self.assertTrue(offline.leads_to(sha, i, len(files), path, tree["root"]))
                self.assertFalse(offline.leads_to("0" * 64, i, len(files), path, tree["root"]))

    def test_a_long_list(self):
        files = sorted(format(i * 7919, "064x") for i in range(1000))
        root = offline.root(files)
        self.assertEqual(client.files_root(files), root)
        for i in (0, 1, 511, 512, 998, 999):
            self.assertTrue(offline.leads_to(files[i], i, 1000, offline.read_proof(client.file_proof(files, files[i]))[1], root))

    def test_permits(self):
        """L-27.2-2: what a client keeps."""
        for c in self.v["permits"]:
            self.assertEqual(client.permit_problem({"permit": c["permit"]}, c["files"], self.v["uid"], self.key, base64.b64decode(c["device_key"]),
                                                   self.v["lifetime"], self.v["time"]), c["problem"], c["name"])

    def test_requests(self):
        """L-27.4-1 to L-27.4-6: what a holder serves."""
        for c in self.v["requests"]:
            holder = offline.Holder(self.v["uid"], self.key, lambda c=c: (200, c["withdrawn"], c["server_time"]), account=c["account"], spki=c["holder_spki"], hosts=c["holder_names"],
                                    clock=lambda: self.v["time"])
            args = c["method"], c["uri"], as_headers(c["headers"]), c["sha256"]
            self.assertEqual(holder.why_not(*args) is None, c["serves"], c["name"])
            self.assertIsNotNone(holder.why_not(*args), "the same nonce twice")

    def test_visits(self):
        """L-27.4-5, L-27.4-6, L-27.4-7: when a holder asks its server, what it does of the answer; a restart changes nothing."""
        for restart in (False, True):
            for c in self.v["visits"]:
                now, answer, kept, holder = [0], [None], {}, None
                for step in c["steps"]:
                    now[0], answer[0] = step["after"], (step["status"], step["withdrawn"], self.v["time"] + step["after"])
                    if holder is None:
                        holder = offline.Holder(self.v["uid"], self.key, lambda answer=answer: answer[0], kept, kept.update, spki=c["holder_spki"],
                                                clock=lambda now=now: self.v["time"] + now[0], monotonic=lambda now=now: now[0])
                    self.assertEqual(holder.why_not("GET", c["uri"], as_headers(step["headers"]), c["sha256"]) is None, step["serves"],
                                     (c["name"], step["after"], restart))
                    if restart and step["status"] == 200 and step["after"] % 60 == 0:
                        holder.asked, last = None, holder.asked
                        holder = offline.Holder(self.v["uid"], self.key, holder.ask, json.loads(json.dumps(kept)), kept.update, spki=c["holder_spki"],
                                                clock=holder.clock, monotonic=holder.monotonic)
                        holder.asked = last

    def test_client(self):
        """L-27.5-7, L-27.5-8, L-27.6-1, L-27.6-2, L-27.6-5."""
        v = self.v
        for c in v["cards"]:
            self.assertEqual(client.vouched_for(c["card"], v["uid"], self.key, c["peer"], c["presented_spki"], v["time"]), c["vouched_for"], c["name"])
        for c in v["server"]:
            self.assertEqual(client.without_server(c["status"], c["code"]), c["does"], c)
        for c in v["holders"]:
            self.assertEqual(client.after_holder(c["status"], c["signed_at"], c["date"], c["again"]), c["does"], c)


class Server(Case):
    def permit(self, srv, token, seed, path=OFFLINE):
        """(the payload of a new permit, its list, its text)."""
        doc = self.ok(srv.signed(path, token, seed))
        files = self.ok(srv.signed(doc["files"]["url"] + path[len(OFFLINE):], token, seed))["files"]
        hello = self.ok(srv.signed("/.well-known/lantern", token, seed))
        self.assertIsNone(client.permit_problem(doc, files, hello["uid"], srv.server.library.grant_public, client.ed25519_public(seed),
                                                hello["offline"]["lifetime"], time.time()))
        return client.permit_payload(doc["permit"]), files, doc["permit"]

    def withdrawn(self, srv, token, seed):
        doc = self.ok(srv.signed(OFFLINE + "/withdrawn", token, seed))
        self.assertTrue(client.withdrawn_ok(doc, srv.server.library.uid, srv.server.library.grant_public))
        return doc

    def test_who_has_it(self):
        """L-27-1, L-27.1-2: not without a token, nor with one that no key binds."""
        srv = self.running()
        self.assertEqual(self.ok(srv.request("/.well-known/lantern"))["features"]["offline"], 0)
        token, seed, _ = srv.pair_keyed("lea", LIBRARY)
        self.assertEqual(self.ok(srv.signed("/.well-known/lantern", token, seed))["offline"], {"lifetime": 7 * DAY, "peers": False})
        free = srv.pair("lea", LIBRARY)
        free = free[0] if isinstance(free, tuple) else free
        self.assertEqual(self.ok(srv.request("/.well-known/lantern", free))["features"]["offline"], 0)
        self.assertEqual(srv.request(OFFLINE, free)[0], 403)
        self.assertEqual(srv.request(OFFLINE)[0], 401)
        off = self.running(offline={"lifetime": None})
        token, seed, _ = off.pair_keyed("lea", LIBRARY)
        hello = self.ok(off.signed("/.well-known/lantern", token, seed))
        self.assertEqual((hello["features"]["offline"], "offline" in hello), (0, False))

    def test_only_what_it_may_read(self):
        """L-27.1-1, L-27.1-4, L-27.1-7, L-27.2-1: by its rating cap and its platform; one value of account for an account's devices."""
        srv = self.running()
        lea, child, mila = (srv.pair_keyed(user, LIBRARY, rating_cap=cap)[:2] for user, cap in (("lea", None), ("lea", {"age": 7}), ("mila", None)))
        whole, files, _ = self.permit(srv, *lea)
        capped, fewer, _ = self.permit(srv, *child)
        self.assertLess(set(fewer), set(files))
        for sha in files:
            self.assertEqual(srv.signed(f"{V1}/grants/sha256/{sha}", *child)[0], 200 if sha in fewer else 404)
        self.assertLess(set(self.permit(srv, *lea, OFFLINE + "?platform=switch")[1]), set(files))
        self.assertEqual(srv.signed(f"{OFFLINE}/files/{whole['root']}", *child)[0], 404)
        self.assertEqual(whole["account"], capped["account"])
        self.assertNotEqual(whole["account"], self.permit(srv, *mila)[0]["account"])
        self.assertNotIn("lea", whole["account"])

    def test_a_device_revoked(self):
        """L-27.3-1 to L-27.3-4: withdrawn at the next request, kept through a restart, dropped once its permits ended."""
        srv = self.running()
        lea, other = srv.pair_keyed("lea", LIBRARY)[:2], srv.pair_keyed("mila", LIBRARY)[:2]
        payload = self.permit(srv, *lea)[0]
        before = self.withdrawn(srv, *other)
        self.assertEqual((before["keys"], before["files"]), ([], []))
        self.assertEqual(srv.signed(V1 + "/account/devices/current", *lea, method="DELETE")[0], 204)
        doc = self.withdrawn(srv, *other)
        thumbprint = client.key_thumbprint(client.ed25519_public(lea[1]))
        self.assertEqual([k for k, _ in doc["keys"]], [thumbprint])
        self.assertGreaterEqual(doc["keys"][0][1], payload["iat"])
        self.assertGreater(doc["iat"], before["iat"])
        self.assertEqual(self.withdrawn(srv, *other), doc)
        kept = json.loads(srv.server.library.state_path.read_text(encoding="utf-8"))["offline"]
        self.assertEqual(kept["keys"], dict(doc["keys"]))
        permits = srv.server.permits
        for days, left in ((29, 1), (31, 0)):
            permits.clock = lambda days=days: time.time() + days * DAY
            permits.sweep(lambda *a: None, set())
            self.assertEqual(len(permits.state()["keys"]), left)

    def test_a_file_hidden_or_removed(self):
        """L-27.3-1, L-27.3-3: a file that leaves the library is withdrawn; one that a device alone lost withdraws its permits,
        and the next permit is later."""
        srv = self.running()
        lea, other = srv.pair_keyed("lea", LIBRARY)[:2], srv.pair_keyed("mila", LIBRARY)[:2]
        library, readable = srv.server.library, srv.server.library.readable
        first, files, _ = self.permit(srv, *lea)
        gone = files[0]
        with mock.patch.object(library, "readable", lambda *a: readable(*a) - {gone}):
            doc = self.withdrawn(srv, *other)
            self.assertEqual(([f for f, _ in doc["files"]], doc["keys"]), ([gone], []))
        again, _, _ = self.permit(srv, *lea)            # it came back
        self.assertGreater(again["iat"], dict(doc["files"])[gone])
        with mock.patch.object(library, "readable", lambda platform=None, cap=None: readable(platform, cap) - ({files[1]} if cap else set())), \
                mock.patch.dict(next(r for r in srv.server.tokens.table().values() if r["user"] == "lea"), rating_cap={"age": 18}):
            doc = self.withdrawn(srv, *other)
        thumbprint = client.key_thumbprint(client.ed25519_public(lea[1]))
        self.assertGreaterEqual(dict(doc["keys"])[thumbprint], again["iat"])
        self.assertGreater(self.permit(srv, *lea)[0]["iat"], dict(doc["keys"])[thumbprint])

    def test_cards(self):
        """L-27.5-1 to L-27.5-3."""
        body = {"schema": 1, "peer": "0d9b7c52-3e18-4f6a-8b21-5c7d9e0f1a23", "spki": "77ab01c4" * 8}
        srv = self.running(offline={"peers": True})
        lea, other = srv.pair_keyed("lea", LIBRARY)[:2], srv.pair_keyed("mila", LIBRARY)[:2]
        card = OFFLINE + "/card"
        for _ in range(2):
            doc = self.ok(srv.signed(card, *lea, method="PUT", data=dict(body)))
            self.assertTrue(client.vouched_for(doc["card"], srv.server.library.uid, srv.server.library.grant_public, body["peer"], body["spki"], time.time()))
        self.assertEqual(srv.signed(card, *other, method="PUT", data=dict(body))[0], 409)
        self.assertEqual(srv.signed(card, *lea, method="PUT", data={**body, "peer": "me"})[0], 400)
        for who in (lea, lea, other):
            self.assertEqual(srv.signed(card, *who, method="DELETE")[0], 204)
        self.assertEqual(srv.signed(card, *other, method="PUT", data=dict(body))[0], 200)
        srv.server.permits.peers = False
        self.assertEqual(srv.signed(card, *lea, method="PUT", data=dict(body))[0], 403)

    def test_mirrors(self):
        """L-27.1-5: over HTTPS alone."""
        srv = self.running()
        lea = srv.pair_keyed("lea", LIBRARY)[:2]
        srv.server.sources = [peer.ls.source_of("http://127.0.0.1:9/lantern"), peer.ls.source_of("https://north.example.org/lantern")]
        self.assertEqual([m["url"] for m in self.ok(srv.signed(OFFLINE, *lea))["mirrors"]], ["https://north.example.org/lantern"])


class Holder(Server):
    """A peer whose server stops, as a process of its own."""

    def start(self, srv, who, *more, port="0", url=None):
        process = subprocess.Popen([sys.executable, "-m", "server.peer", "--folder", str(srv.root), "--server", url or srv.url, "--token", who[0],
                                    "--key", who[2], "--port", port, "--state", str(Path(srv.tmp.name) / "peer.json"), *more],
                                   cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(process.stderr.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        for line in process.stderr:
            if "shared, on " in line:
                threading.Thread(target=process.stderr.read, daemon=True).start()
                return process, line.split("shared, on ")[1].split("/v1/")[0]
        raise AssertionError("the peer did not start")

    def ask(self, base, text, files, seed, sha, kind="blobs", context=None, presented=None, **more):
        url = f"{base}/v1/{kind}/sha256/{sha}"
        headers = client.permit_headers(seed, text, files, sha if sha in files else files[0], "GET", url, presented, **more)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), context=context) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read())["code"]

    def test_the_server_stops(self):
        """L-27.4-5, L-27.4-7, L-27.4-8, L-27.5-6: a console goes on with its account's own, through a restart; a stranger does not."""
        srv = self.running(offline={"peers": True})
        shares, lea, mila = srv.pair_keyed("lea", LIBRARY), srv.pair_keyed("lea", LIBRARY)[:2], srv.pair_keyed("mila", LIBRARY)[:2]
        _, files, text = self.permit(srv, *lea)
        _, theirs, stranger = self.permit(srv, *mila)
        process, base = self.start(srv, shares, "--offline", "own")
        srv.server.shutdown()
        srv.server.server_close()
        for restarted in (False, True):
            if restarted:
                process.kill()
                process.wait()
                process, base = self.start(srv, shares, "--offline", "own")
            status, body = self.ask(base, text, files, lea[1], files[0])
            self.assertEqual((status, hashlib.sha256(body).hexdigest()), (200, files[0]))
            self.assertEqual(self.ask(base, stranger, theirs, mila[1], theirs[0]), (403, "forbidden"))
            self.assertEqual(self.ask(base, text, files, mila[1], files[0]), (403, "forbidden"))        # a permit copied
            self.assertEqual(self.ask(base, text, files, lea[1], "0" * 64), (403, "forbidden"))
            self.assertEqual(self.ask(base, text, files, lea[1], files[0], created=int(time.time()) - 900), (403, "forbidden"))
            self.assertEqual(self.ask(base, text, files, lea[1], files[0], "chunks"), (404, "not_found"))

    def test_a_mirror_and_a_console_over_tls(self):
        """L-27.5-7, L-27.5-9, L-27.4-9, L-27.4-11: a card that vouches for the certificate, none once the server refuses it."""
        secure = self.running(tls=True)
        cert = ("--tls-cert", secure.cafile, "--tls-key", str(Path(secure.cafile).with_name("key.pem")))
        srv = self.running(offline={"peers": True})
        shares, lea = srv.pair_keyed("mila", LIBRARY), srv.pair_keyed("lea", LIBRARY)[:2]
        _, files, text = self.permit(srv, *lea)
        context = ssl.create_default_context()
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        library = srv.server.library

        def card(base):
            try:
                with urllib.request.urlopen(f"{base}/v1/offline/cards/{library.uid}", context=context) as r:
                    return json.loads(r.read())["card"]
            except urllib.error.HTTPError as e:
                e.close()
                return None
        process, base = self.start(srv, shares, "--offline", "all", *cert)
        uid = client.permit_payload(card(base))["peer"]
        self.assertTrue(client.vouched_for(card(base), library.uid, library.grant_public, uid, secure.server.spki, time.time()))
        self.assertEqual(self.ask(base, text, files, lea[1], files[0], context=context, presented=secure.server.spki)[0], 200)
        self.assertEqual(self.ask(base, text, files, lea[1], files[0], context=context, presented="0" * 64), (403, "forbidden"))
        process.kill()
        process.wait()
        srv.server.permits.peers = False                # its owner changed their mind
        process, base = self.start(srv, shares, "--offline", "all", *cert)
        self.assertIsNone(card(base))
        self.assertEqual(self.ask(base, text, files, lea[1], files[0], context=context, presented=secure.server.spki), (403, "forbidden"))
        process.kill()
        process.wait()
        process, base = self.start(srv, shares, "--offline", "mirror", *cert)       # which mirrors do not need
        self.assertIsNone(card(base))
        self.assertEqual(self.ask(base, text, files, lea[1], files[0], context=context, presented=secure.server.spki)[0], 200)

    def test_a_chunk_index(self):
        """§ 27.4: a holder gives the index of a file on the same permit, the very bytes that it kept."""
        srv = self.running()
        lea = srv.pair_keyed("lea", LIBRARY)[:2]
        library = srv.server.library
        _, files, text = self.permit(srv, *lea)
        sha = next(iter(library.indexes))
        doc = self.ok(srv.signed(OFFLINE + "/withdrawn", *lea))
        p = peer.Peer(("127.0.0.1", 0), {}, {}, indexes=dict(library.indexes),
                      holder=offline.Holder(library.uid, library.grant_public, lambda: (200, doc, time.time())))
        threading.Thread(target=p.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(p.server_close)
        self.addCleanup(p.shutdown)
        base = f"http://127.0.0.1:{p.server_address[1]}/lantern"
        self.assertEqual(self.ask(base, text, files, lea[1], sha, "chunks"), (200, library.indexes[sha]))
        self.assertEqual(self.ask(base, text, files, lea[1], sha), (404, "not_found"))

    def suite(self, forgets=()):
        """The suite's report on a console over HTTPS that it starts again, and that then lost what `forgets` names of its state."""
        secure = self.running(tls=True)
        cert = ("--tls-cert", secure.cafile, "--tls-key", str(Path(secure.cafile).with_name("key.pem")))
        srv = self.running(offline={"peers": True})
        shares, (token, _, key) = srv.pair_keyed("mila", LIBRARY), srv.pair_keyed("mila", device("Mila's Lite", "library", "admin"))
        running = [*self.start(srv, shares, "--offline", "own", *cert)]
        port, state = running[1].split(":")[2].split("/")[0], Path(srv.tmp.name) / "peer.json"

        class Restart(BaseHTTPRequestHandler):
            def do_POST(handler):
                running[0].kill()
                running[0].wait()
                away = handler.path == "/down"
                if away:
                    kept = json.loads(state.read_text(encoding="utf-8"))
                    state.write_text(json.dumps({k: v for k, v in kept.items() if k not in forgets}), encoding="utf-8")
                running[0] = self.start(srv, shares, "--offline", "own", *cert, port=port, url="http://127.0.0.1:9/" if away else None)[0]
                handler.send_response(204)
                handler.end_headers()

            def log_message(self, *args):
                pass
        again = HTTPServer(("127.0.0.1", 0), Restart)
        threading.Thread(target=again.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(again.server_close)
        self.addCleanup(again.shutdown)
        return run_suite(srv.url, "--token", token, "--key", key, "--peer", running[1], "--peer-offline",
                         "--peer-restart", f"http://127.0.0.1:{again.server_port}")

    def test_suite_with_a_holder(self):
        """L-27.3-1, L-27.4-7, L-27.5-10: it goes on once started again without its server, and so does what it refuses."""
        code, report = self.suite()
        self.assertEqual(code, 0, report)
        for check in ("holder", "restart", "restart-withdrawn", "restart-card"):
            self.assertRegex(report, rf"(?m)^PASS\s+§ \S+\s+offline\.{check}\s")

    def test_suite_with_a_holder_that_forgets(self):
        code, report = self.suite({"card"})
        self.assertEqual(code, 0, report)
        self.assertRegex(report, r"(?m)^WARN\s+§ \S+\s+offline\.restart-card\s")
        code, report = self.suite({"withdrawn"})
        self.assertEqual(code, 1, report)
        self.assertRegex(report, r"(?m)^FAIL\s+§ \S+\s+offline\.restart\s")
        self.assertRegex(report, r"PASS  § 27.4\s+offline.holder ")


class Signatures(unittest.TestCase):
    def test_what_is_covered(self):
        """L-27.4-3: a request that covers no more than § 5.4's own components is no request for a permit."""
        seed = bytes(range(32))
        public = client.ed25519_public(seed)
        headers = as_headers({**client.sign(seed, "GET", "https://x.example.org/f"), "Lantern-Permit": "a", "Lantern-Proof": "b", "Lantern-Holder": "none"})
        with self.assertRaises(signatures.Refused):
            signatures.check("GET", "https://x.example.org/f", headers, public, False, 0, signatures.Nonces(), named=offline.NAMED)


if __name__ == "__main__":
    unittest.main()
