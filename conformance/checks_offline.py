"""The conformance suite's checks of what a server signs for when it is away (SPEC.md § 27). A mixin of run.py's Suite, as
checks_v05.py to checks_v11.py are.

The suite asks for a permit and its list, reads what was withdrawn, and asks for a card that it gives back. With --peer
and --peer-offline it asks that peer for a file on its permit; with --peer-restart it has the peer started again, its server
away, and asks once more. With the scope `admin` it then pairs a device of its own, and revokes it before the restart. It stops
no server: what takes that is on run.py's list of what the suite cannot see.
"""
import base64
import hashlib
import secrets
import time
import urllib.request
import uuid
from urllib.parse import quote, urlsplit

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


class Offline:
    """§ 27's checks."""

    def c_offline_handshake(self):
        mine, anon = self.hello.get("offline"), self.features(self.hello_anon)["offline"]
        expect(isinstance(mine, dict) and type(mine.get("lifetime")) is int and 3600 <= mine["lifetime"] <= 2592000,
               f"offline {mine!r}: no lifetime of an hour to 30 days")
        expect(not anon, "features.offline is not 0 without a token")
        expect(self.features(self.hello)["peers"], "features.offline without peers, whose key signs a permit")
        expect(self.args.key, "features.offline for a token that no key binds: give its key with --key")
        return f"permits of {mine['lifetime']} s, " + ("from consoles too" if mine.get("peers") is True else "from mirrors alone")

    def permit_answer(self):
        r, doc = self.get_json(self.api("/v1/offline"), "offline")
        expect("no-store" in (r.header("Cache-Control") or "").lower(), f"{r}: Cache-Control {r.header('Cache-Control')!r}, "
               "expected no-store")
        return doc

    def c_offline_permit(self):
        for _ in range(2):      # once more, when the library changed between the two (L-27.2-2)
            doc = self.permit_answer()
            r = self.http.request("GET", self.file_path(doc["files"]["url"]), limit=16 << 20)
            if r.status != 404:
                break
        expect(r.status == 200, f"{r}, expected the list of the permit" + problem_detail(r))
        listed = r.json()
        self.validate(listed, "offline-files", str(r))
        listed = listed["files"]
        wrong = client.permit_problem(doc, listed, self.hello["uid"], self.grant_key(), client.ed25519_public(self.http.seed),
                                      self.hello["offline"]["lifetime"], int(time.time() + self.http.offset))
        expect(wrong is None, f"{r}: {wrong}")
        payload = client.permit_payload(doc["permit"])
        expect((self.hello.get("account") or {}).get("name") != payload["account"], "account is the account's name")
        expect(len(listed) == doc["files"]["count"], f"files.count {doc['files']['count']}, and a list of {len(listed)}")
        for m in doc.get("mirrors", []):
            token = self.args.token or "\0"
            expect(client.mirror_ok(m["url"]) and m["url"].startswith("https://") and token not in m["url"],
                   f"a mirror that is not of § 27.1's form, or holds the token: {m['url']}")
        known = {sha for sha, _, _ in self.files_of_library()}
        missing = known - set(listed)
        expect(not missing or len(listed) == 100000, f"{len(missing)} file(s) of the library are not in the list")
        self.permit = (doc["permit"], listed)
        return f"{len(listed)} file(s), {len(doc.get('mirrors', []))} mirror(s)"

    def c_offline_files(self):
        r = self.http.request("GET", self.api("/v1/offline/files/" + secrets.token_hex(32)))
        self.expect_problem(r, [404], {"not_found"})

    def c_offline_withdrawn(self):
        r, doc = self.get_json(self.api("/v1/offline/withdrawn"), "offline-withdrawn")
        expect(client.withdrawn_ok(doc, self.hello["uid"], self.grant_key()), f"{r}: not signed by peers.key, for this server's uid")
        for name in ("keys", "files"):
            first = [entry[0] for entry in doc[name]]
            expect(first == sorted(set(first)), f"{r}: {name} is not in order, each once")
        if getattr(self, "permit", None):
            payload = client.permit_payload(self.permit[0])
            keyid = client.key_thumbprint(client.ed25519_public(self.http.seed))
            expect(dict(doc["keys"]).get(keyid, -1) < payload["iat"], f"{r}: it withdraws the permit just given")
        return f"{len(doc['keys'])} device(s), {len(doc['files'])} file(s)"

    def c_offline_card(self):
        peer, spki = str(uuid.uuid4()), secrets.token_hex(32)
        body = {"schema": 1, "peer": peer, "spki": spki}
        r = self.http.request("PUT", self.api("/v1/offline/card"), body=body)
        if self.hello["offline"].get("peers") is not True:
            self.expect_problem(r, [403], {"forbidden"})
            said = "403: consoles give no file here"
        else:
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            doc = r.json()
            self.validate(doc, "offline-card", str(r))
            now = int(time.time() + self.http.offset)
            expect(client.vouched_for(doc["card"], self.hello["uid"], self.grant_key(), peer, spki, now),
                   f"{r}: the card does not verify by peers.key, for this peer and its certificate")
            expect(not client.vouched_for(doc["card"], self.hello["uid"], self.grant_key(), peer, spki,
                                          now + self.hello["offline"]["lifetime"] + 60), f"{r}: a card for longer than offline.lifetime")
            said = "a card that verifies"
        for _ in range(2):
            r = self.http.request("DELETE", self.api("/v1/offline/card"))
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        return said

    def holder_spki(self, path):
        """The fingerprint of the certificate that --peer shows, None over plain HTTP."""
        if urlsplit(self.args.peer).scheme == "https" and not self.peer_client().peer_spki:
            self.peer_client().request("GET", path, auth="none", raw=True)
        return self.peer_client().peer_spki

    def ask_holder(self, sha, permit=None, proof=None, headers=None, created=None, holder=None, device=None):
        """(the answer of --peer for the file `sha` on the suite's permit); `proof`: another file's; `device`: another
        device's (seed, permit, list)."""
        seed, text, listed = device or (self.http.seed, *self.permit)
        path = self.peer_path(sha)
        u = urlsplit(self.args.peer)
        if headers is None:
            headers = client.permit_headers(seed, permit or text, listed, proof or sha, "GET", f"{u.scheme}://{u.netloc}{path}",
                                            holder or self.holder_spki(path), created)
        for _ in range(3):      # peer.rate just asked it for too much
            r = self.peer_client().request("GET", path, auth="none", raw=True, headers=headers, limit=self.args.max_download)
            if r.status != 429:
                break
            time.sleep(min(int(r.header("Retry-After") or 1), 30))
        return r, headers

    def c_offline_holder(self):
        self.peer_client()
        if not self.args.peer_offline:
            raise Skip("no --peer-offline: whether this peer takes permits is not known")
        if not getattr(self, "permit", None):
            raise Skip("no permit (offline.permit)")
        served = None
        for sha, size, _ in self.files_of_library():
            if size > self.args.max_download or sha not in self.permit[1]:
                continue
            r, headers = self.ask_holder(sha)
            if r.status == 404:
                continue
            expect(r.status == 200, f"{r} on a permit, expected 200 or 404" + problem_detail(r))
            expect(len(r.body) == size and hashlib.sha256(r.body).hexdigest() == sha, f"{r}: not the bytes of the file asked for")
            served = sha
            break
        if served is None:
            raise Skip("the peer holds none of the permit's files")
        self.held = (served, size)
        payload, signature = self.permit[0].split(".")
        others = [f for f in self.permit[1] if f != served]
        now = int(time.time())
        tries = {"the same nonce": self.ask_holder(served, headers=headers)[0],
                 "a signature changed": self.ask_holder(served, permit=payload + "." + ("A" if signature[0] != "A" else "B") + signature[1:])[0],
                 "a time an hour ago": self.ask_holder(served, created=now - 3600)[0],
                 "another holder's fingerprint": self.ask_holder(served, holder="0" * 64)[0],
                 "no signature": self.ask_holder(served, headers={k: v for k, v in headers.items() if not k.startswith("Signature")})[0],
                 "a file that is not in the list": self.ask_holder(secrets.token_hex(32), proof=served)[0]}
        if others:
            tries["another file's proof"] = self.ask_holder(served, proof=others[0])[0]
        for what, r in tries.items():
            expect(r.status == 403, f"{r} with {what}, expected 403")
            self.expect_problem(r, [403], {"forbidden"})
            expect(not r.header("WWW-Authenticate"), f"{r}: a holder asks for no token, yet WWW-Authenticate")
        return "served on the permit; refused with " + ", ".join(tries)

    # A peer started again while its server is away (--peer-restart).

    def peer_card(self):
        """The card that --peer gives, None when it gives none (§ 27.5)."""
        r = self.peer_client().request("GET", f"{urlsplit(self.args.peer).path.rstrip('/')}/v1/offline/cards/{self.hello['uid']}",
                                       auth="none", raw=True)
        if r.status == 404:
            return None
        expect(r.status == 200, f"{r}, expected a card or 404" + problem_detail(r))
        return r.json().get("card")

    def start_again(self, server):
        """Has --peer started again, its `server` "up" or "down"."""
        url = f"{self.args.peer_restart.rstrip('/')}/{server}"
        with urllib.request.urlopen(urllib.request.Request(url, data=b"", method="POST"), timeout=self.args.timeout):
            self._peer = None       # its connections ended with it

    def revoked_device(self):
        """A device of the suite's own that --peer serves, then that is revoked: (seed, permit, list)."""
        seed, public, r = self.keyed_pairing(["library"])
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        found = self.waiting(r.json()["code"])
        d = self.http.request("POST", self.api(f"/v1/admin/pairings/{quote(found['id'], safe='')}"),
                              body={"schema": 1, "decision": "approve", "scopes": ["library"]})
        expect(d.status == 204, f"{d}, expected 204" + problem_detail(d))
        token = self.collect(r.json()["poll"], seed)["token"]
        fingerprint = client.key_fingerprint(base64.b64encode(public).decode())
        mine = next((x for x in self.admin_walk(self.api("/v1/admin/devices"), "admin-devices") if x.get("key") == fingerprint), None)
        expect(mine is not None, "the device paired is not listed")
        try:
            r = self.http.request("GET", self.api("/v1/offline"), token=token, seed=seed)
            expect(r.status == 200, f"{r}, expected a permit" + problem_detail(r))
            permit = r.json()
            r = self.http.request("GET", self.file_path(permit["files"]["url"]), token=token, seed=seed, limit=16 << 20)
            expect(r.status == 200, f"{r}, expected the list of the permit" + problem_detail(r))
            device = (seed, permit["permit"], r.json()["files"])
            r, _ = self.ask_holder(self.held[0], device=device)
            expect(r.status == 200, f"{r} to a device just paired, on its permit, expected 200" + problem_detail(r))
        finally:
            gone = self.http.request("DELETE", self.api(f"/v1/admin/devices/{quote(mine['id'], safe='')}"))
        expect(gone.status == 204, f"{gone}, expected 204")
        return device

    def c_offline_restart(self):
        self.peer_client()
        if not (self.args.peer_offline and self.args.peer_restart):
            raise Skip("no --peer-restart: the suite cannot start this peer again")
        if not getattr(self, "held", None):
            raise Skip("no file served on a permit (offline.holder)")
        card, device = self.peer_card(), None
        if "admin" in self.scopes() and self.features(self.hello)["admin"]:
            device = self.revoked_device()
            self.start_again("up")      # it hears of the device: what it kept is not only what it had at first
        self.start_again("down")
        self.restarted = (card, device)
        sha, size = self.held
        r, headers = self.ask_holder(sha)
        expect(r.status == 200, f"{r} on a permit, once started again without its server, expected 200" + problem_detail(r))
        expect(len(r.body) == size and hashlib.sha256(r.body).hexdigest() == sha, f"{r}: not the bytes of the file asked for")
        r, _ = self.ask_holder(sha, headers={k: v for k, v in headers.items() if not k.startswith("Signature")})
        self.expect_problem(r, [403], {"forbidden"})
        return "served on the permit; refused without a signature"

    def after_restart(self):
        if getattr(self, "restarted", None) is None:
            raise Skip("the peer was not started again (offline.restart)")
        return self.restarted

    def c_offline_restart_withdrawn(self):
        _, device = self.after_restart()
        if device is None:
            raise Skip("needs the scope admin, to revoke a device of the suite's own")
        _, doc = self.get_json(self.api("/v1/offline/withdrawn"), "offline-withdrawn")
        keyid = client.key_thumbprint(client.ed25519_public(device[0]))
        expect(dict(doc["keys"]).get(keyid, -1) >= client.permit_payload(device[1])["iat"], "the server does not withdraw the permit of a device revoked")
        r, _ = self.ask_holder(self.held[0], device=device)
        expect(r.status == 403, f"{r} to a device revoked before the restart, expected 403")
        self.expect_problem(r, [403], {"forbidden"})
        return "403 to the device revoked"

    def c_offline_restart_card(self):
        before, _ = self.after_restart()
        if before is None:
            raise Skip("this peer gave no card before: a mirror, or a console that does not share over HTTPS")
        after = self.peer_card()
        expect(after is not None, "no card once started again: no client sends it a permit")
        was, now = client.permit_payload(before), client.permit_payload(after)
        presented = self.holder_spki(self.peer_path(self.held[0])) or was["spki"]
        expect(client.vouched_for(after, self.hello["uid"], self.grant_key(), was["peer"], presented, int(time.time())),
               f"a card that does not vouch for it any more: peer {now['peer']}, {was['peer']} before; spki {now['spki']}, {presented} shown")
        return "the same peer and certificate, vouched for"
