"""Permits, for when the server is away (SPEC.md § 27): what the server signs in advance (Permits), and what a mirror or a
peer checks before it serves a file on one (Holder).

A permit, a card and the list of what was withdrawn are signed by the server's grant key (§ 19.3), each with its own
`purpose`. A permit names the device's key and the root of a Merkle tree (RFC 9162 § 2.1) over the files that it may
read. Standard library only; a reference, not a product.
"""
import base64
import bisect
import hashlib
import hmac
import json
import re
import threading
import time
from urllib.parse import urlsplit

try:
    from server import ed25519, signatures
except ImportError:     # run from server/
    import ed25519
    import signatures

LIFETIME = 7 * 86400            # offline.lifetime, by default
LONGEST = 30 * 86400            # and at most
LEAST = 3600
FILES_MAX = 100000              # files of a permit
WITHDRAWN_MAX = 50000           # entries of each list of what was withdrawn
TEXT_MAX = 1024                 # a permit, a card, Lantern-Proof (SPEC.md § 13)
ASK_EVERY = 60                  # seconds between two questions of a holder to its server (L-27.4-5)
SKEW = 300
NAMED = ("lantern-permit", "lantern-proof", "lantern-holder")
PERMIT, CARD, WITHDRAWN = "lantern-permit-1", "lantern-card-1", "lantern-withdrawn-1"
HEX = re.compile(r"[0-9a-f]{64}")
UID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
STATEMENT = re.compile(r"([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]{86})")
PROOF = re.compile(r"(0|[1-9][0-9]{0,5});path=:([A-Za-z0-9+/]*={0,2}):")
FORMS = {PERMIT: {"account": re.compile(r"[A-Za-z0-9_-]{8,64}"), "count": int, "exp": int, "iat": int,
                  "key": re.compile(r"[A-Za-z0-9+/]{43}="), "purpose": re.compile(PERMIT), "root": HEX, "uid": str},
         CARD: {"exp": int, "iat": int, "peer": str, "purpose": re.compile(CARD), "spki": HEX, "uid": str}}


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64url(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def canonical(doc):
    """Canonical JSON (SPEC.md § 2.3) of what this module signs: ASCII texts and integers."""
    return json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()


# The tree (SPEC.md § 27.2).

def leaf(sha256):
    return hashlib.sha256(b"\0" + bytes.fromhex(sha256)).digest()


def node(left, right):
    return hashlib.sha256(b"\1" + left + right).digest()


def levels(files):
    """The tree of `files`, from its leaves to its root: at each level the last hash, when it has no neighbour, goes up
    as it is, which is RFC 9162's tree."""
    row = [leaf(f) for f in files]
    out = [row]
    while len(row) > 1:
        row = [node(row[i], row[i + 1]) if i + 1 < len(row) else row[i] for i in range(0, len(row), 2)]
        out.append(row)
    return out


def root(files):
    return (levels(files)[-1][0] if files else hashlib.sha256(b"").digest()).hex()


def audit_path(files, place):
    """The hashes that lead from the file at `place` to the root, the nearest first."""
    out = []
    for row in levels(files)[:-1]:
        if place ^ 1 < len(row):
            out.append(row[place ^ 1])
        place >>= 1
    return out


def leads_to(sha256, place, count, path, wanted):
    """Whether `path` leads from this file, at `place` of `count`, to the root `wanted` (RFC 9162 § 2.1.3.2)."""
    if not 0 <= place < count:
        return False
    f, s, r = place, count - 1, leaf(sha256)
    for p in path:
        if s == 0:
            return False
        if f & 1 or f == s:
            r = node(p, r)
            while f and not f & 1:
                f, s = f >> 1, s >> 1
        else:
            r = node(r, p)
        f, s = f >> 1, s >> 1
    return s == 0 and hmac.compare_digest(r.hex(), wanted)


def proof_text(files, sha256):
    """The header Lantern-Proof for one of `files`, in ascending order."""
    place = bisect.bisect_left(files, sha256)
    return f"{place};path=:{base64.b64encode(b''.join(audit_path(files, place))).decode()}:"


def read_proof(text):
    """(the place, the hashes) of a Lantern-Proof, or None."""
    m = PROOF.fullmatch(text.strip()) if isinstance(text, str) and len(text) <= TEXT_MAX else None
    try:
        raw = base64.b64decode(m.group(2), validate=True) if m else b"?"
    except ValueError:
        return None
    return (int(m.group(1)), [raw[i:i + 32] for i in range(0, len(raw), 32)]) if m and len(raw) % 32 == 0 else None


# Statements.

def make(seed, doc):
    """A permit or a card, signed: its payload is the canonical JSON of `doc`."""
    payload = canonical(doc)
    return b64url(payload) + "." + b64url(ed25519.sign(seed, payload))


def read(text, purpose, uid, key, now):
    """The payload of a permit or a card (`purpose`) of the server `uid`, whose grant key is `key`, not past at `now`;
    None otherwise (L-27.4-1, L-27.5-7)."""
    m = STATEMENT.fullmatch(text) if isinstance(text, str) and len(text) <= TEXT_MAX else None
    if m is None:
        return None
    try:
        payload, signature = unb64url(m.group(1)), unb64url(m.group(2))
        doc = json.loads(payload.decode("ascii"))
    except (ValueError, RecursionError):
        return None
    form = FORMS[purpose]
    if not isinstance(doc, dict) or doc.keys() != form.keys():
        return None
    for name, kind in form.items():
        value = doc[name]
        if kind is int and not (type(value) is int and 0 <= value < 1 << 53) \
                or kind is not int and not (isinstance(value, str) and (kind is str or kind.fullmatch(value))):
            return None
    if doc["uid"] != uid or payload != canonical(doc) or not ed25519.verify(key, payload, signature):
        return None
    return doc if doc["exp"] >= now else None


def sign_withdrawn(seed, uid, iat, keys, files):
    """The document of GET <base>/v1/offline/withdrawn (SPEC.md § 27.3)."""
    doc = {"schema": 1, "purpose": WITHDRAWN, "uid": uid, "iat": iat, "keys": sorted(map(list, keys.items())),
           "files": sorted(map(list, files.items()))}
    return {**doc, "signature": base64.b64encode(ed25519.sign(seed, canonical(doc))).decode()}


def read_withdrawn(doc, uid, key):
    """{"iat", "keys", "files"} of what the server `uid` withdrew, or None when the document is not one it signed
    (L-27.4-6)."""
    if not isinstance(doc, dict) or type(doc.get("schema")) is not int or doc["schema"] != 1:
        return None
    body = {k: v for k, v in doc.items() if k != "signature"}
    try:
        signature = base64.b64decode(doc.get("signature"), validate=True)
        if body.get("purpose") != WITHDRAWN or body.get("uid") != uid or type(body.get("iat")) is not int \
                or not ed25519.verify(key, canonical(body), signature):
            return None
        return {"iat": body["iat"], "keys": {k: at for k, at in body["keys"]}, "files": {f: at for f, at in body["files"]}}
    except (TypeError, ValueError, KeyError):
        return None


class Permits:
    """What a server signs in advance (SPEC.md § 27.1 to § 27.3, § 27.5). It remembers what each permit lists, in the
    library's state file under "offline", and compares it with what the device may read now: whatever took a right away
    (a device revoked, an account frozen, a file hidden or removed), what changed is withdrawn."""

    def __init__(self, store, lifetime=LIFETIME, peers=False, clock=time.time):
        """`lifetime`: offline.lifetime, None for no permit; `peers`: whether consoles take them (offline.peers)."""
        self.store, self.lifetime, self.peers, self.clock = store, lifetime, peers, clock

    def state(self):
        state = self.store.state.get("offline")
        if not (isinstance(state, dict) and all(isinstance(state.get(k), dict) for k in ("issued", "keys", "files", "cards"))):
            state = self.store.state["offline"] = {"at": 0, "issued": {}, "keys": {}, "files": {}, "cards": {}}
        return state

    def account(self, user):
        """An account's value in a permit: made with the server's secret, of no use elsewhere (L-27.1-4)."""
        return b64url(hmac.new(self.store.secret, b"offline account\0" + user.encode(), "sha256").digest()[:18])

    def sweep(self, may_read, held):
        """Withdraws what is no longer allowed (L-27.3-1). `may_read(did, thumbprint, platform)`: the files that this
        device may read now, or None when it is no longer one; `held`: those that the server serves to someone."""
        with self.store.lock:
            state, now = self.state(), int(self.clock())
            changed = False
            for name, permit in list(state["issued"].items()):
                if permit["exp"] < now:
                    del state["issued"][name]
                    changed = True
                    continue
                allowed = may_read(permit["did"], permit["key"], permit["platform"])
                gone = set(permit["files"]) - (allowed or set()) if allowed is not None else None
                if gone == set():
                    continue
                changed = True
                at = max(now, permit["iat"])
                if gone is None or gone & held or len(state["files"]) + len(gone) > WITHDRAWN_MAX:
                    state["keys"][permit["key"]] = at
                    del state["issued"][name]
                else:
                    state["files"].update(dict.fromkeys(gone, at))
                    permit["files"] = sorted(set(permit["files"]) - gone)
                state["at"] = max(state["at"] + 1, now)
            for table in ("keys", "files"):     # an entry stays until every permit that it ends has expired (L-27.3-2)
                for name in [k for k, at in state[table].items() if at + LONGEST < now]:
                    del state[table][name]
                    state["at"], changed = max(state["at"] + 1, now), True
            for did in [d for d, c in state["cards"].items() if c["exp"] < now]:
                del state["cards"][did]
                changed = True
            if changed:
                self.store.save_state()

    def issue(self, did, public, user, platform, files):
        """(a permit for this device, its payload): `files`, what it may read now, after sweep()."""
        files = sorted(files)[:FILES_MAX]
        thumbprint = signatures.thumbprint(public)
        with self.store.lock:
            state = self.state()
            iat = max([int(self.clock()), state["keys"].get(thumbprint, -1) + 1]        # later than what ended others (L-27.3-3)
                      + [state["files"][f] + 1 for f in files if f in state["files"]])
            doc = {"account": self.account(user), "count": len(files), "exp": iat + self.lifetime, "iat": iat,
                   "key": base64.b64encode(public).decode(), "purpose": PERMIT, "root": root(files), "uid": self.store.uid}
            state["issued"][f"{did} {platform or ''}"] = {"did": did, "key": thumbprint, "platform": platform, "iat": iat,
                                                         "exp": doc["exp"], "files": files}
            self.store.save_state()
        return make(self.store.grant_seed, doc), doc

    def withdrawn(self):
        with self.store.lock:
            state = self.state()
            return sign_withdrawn(self.store.grant_seed, self.store.uid, state["at"], state["keys"], state["files"])

    def card(self, did, peer, spki):
        """(a card for the console `did`, when it ends), or None when `peer` is another device's (L-27.5-2)."""
        with self.store.lock:
            state, now = self.state(), int(self.clock())
            if any(c["peer"] == peer and d != did and c["exp"] >= now for d, c in state["cards"].items()):
                return None
            state["cards"][did] = {"peer": peer, "exp": now + self.lifetime}
            self.store.save_state()
        return make(self.store.grant_seed, {"exp": now + self.lifetime, "iat": now, "peer": peer, "purpose": CARD,
                                            "spki": spki, "uid": self.store.uid}), now + self.lifetime

    def drop_card(self, did):
        with self.store.lock:
            if self.state()["cards"].pop(did, None):
                self.store.save_state()


class Holder:
    """What a mirror or a peer checks of a permit (SPEC.md § 27.4). `ask()` asks its server for what was withdrawn: (the
    answer's status, None when the server did not answer; the document; the time of its Date, or None). `kept`: what
    keep() gave before a restart; `save(kept)`, called when it changed; `account`: the only one served, or None; `spki`:
    its certificate's fingerprint, None over plain HTTP; `hosts`: a mirror's own names, enough without the fingerprint."""

    def __init__(self, uid, key, ask, kept=None, save=None, account=None, spki=None, hosts=(), clock=time.time, monotonic=time.monotonic):
        self.uid, self.key, self.ask, self.save, self.account = uid, key, ask, save, account
        self.spki, self.hosts = spki, hosts
        self.clock, self.monotonic = clock, monotonic
        kept = kept if isinstance(kept, dict) else {}
        self.document = kept.get("withdrawn")
        self.withdrawn = read_withdrawn(self.document, uid, key)
        self.time = max(kept["time"] if type(kept.get("time")) is int else 0, (self.withdrawn or {"iat": 0})["iat"])
        self.asked, self.refused = None, False
        self.nonces, self.lock = signatures.Nonces(2 * SKEW), threading.Lock()

    def keep(self):
        return {"time": self.time, "withdrawn": self.document}

    def now(self):
        """The time it goes by, which its answers' Date gives: its clock, never before its server's last (L-27.4-2)."""
        return max(int(self.clock()), self.time)

    def follow(self):
        """Asks the server again when a minute has passed (L-27.4-5); whether it may serve on permits."""
        with self.lock:
            if self.asked is None or self.monotonic() - self.asked >= ASK_EVERY:
                self.asked = self.monotonic()
                status, doc, date = self.ask()
                if status == 200:
                    new = read_withdrawn(doc, self.uid, self.key)
                    self.refused = new is None
                    if new and (self.withdrawn is None or new["iat"] >= self.withdrawn["iat"]):    # never an older one (L-27.4-6)
                        self.withdrawn, self.document = new, doc
                    if new:
                        self.time = max(self.time, int(date or 0), new["iat"])
                elif status is not None and status < 500:
                    self.refused = True
                if self.save:
                    self.save(self.keep())
            return self.withdrawn is not None and not self.refused

    def why_not(self, method, uri, headers, sha256):
        """None when the request may have the file `sha256`; else why not, for the holder's own log: the answer is the
        same 403 for every reason (L-27.4-8)."""
        if not self.follow():
            return "server"
        now = self.now()
        text, proof = headers.get("Lantern-Permit"), read_proof(headers.get("Lantern-Proof"))
        permit = read(text, PERMIT, self.uid, self.key, now)
        if permit is None:
            return "permit"
        if self.account is not None and permit["account"] != self.account:
            return "account"
        if headers.get("Lantern-Holder") != (self.spki or "none") and urlsplit(uri).netloc not in self.hosts:
            return "holder"         # a request made for another holder (L-27.4-11)
        public = base64.b64decode(permit["key"])
        try:
            signatures.check(method, uri, headers, public, False, 0, self.nonces, SKEW, now, NAMED)
        except signatures.Refused as e:
            return e.code
        if proof is None or not leads_to(sha256, proof[0], permit["count"], proof[1], permit["root"]):
            return "proof"
        if self.withdrawn["keys"].get(signatures.thumbprint(public), -1) >= permit["iat"] \
                or self.withdrawn["files"].get(sha256, -1) >= permit["iat"]:
            return "withdrawn"
        return None
