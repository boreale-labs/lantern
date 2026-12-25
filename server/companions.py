"""A server's companions (SPEC.md § 26): the other servers it names to its devices, and the invitations it gets from
them. Standard library only.

The reference makes no account on a companion and copies nothing: its owner gives it a device's token there, with the
scope `admin`, and it asks for each invitation as any admin app does (SPEC.md § 5.7), for the account of the same name.
"""
import base64
import hashlib
import http.client
import ipaddress
import json
import re
import ssl
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

try:
    from server import ed25519, signatures
except ImportError:     # run as server/lantern_server.py
    import ed25519
    import signatures

MOST, URLS = 16, 4      # companions of a list, addresses of each
LIFETIME = 600          # seconds an invitation lives: an hour at most (L-26.2-1)
PER_HOUR = 10           # invitations a device gets in an hour (L-26.2-5)
RETRY = 60              # Retry-After, when a companion gives none
TIMEOUT = 10
ANSWER_LIMIT = 1 << 20
ORIGIN = re.compile(r"https://(?:[a-z0-9](?:[a-z0-9.-]{0,252})|\[[0-9a-f:]{2,45}\])(?::[1-9][0-9]{0,4})?")
UID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
HEX64 = re.compile(r"[0-9a-f]{64}")


class Unavailable(Exception):
    """A companion that does not answer, is not the one named, or gives no invitation."""


def may_open(scopes, rating_cap=None):
    """What an invitation opens for a device whose token has these `scopes` and this cap (L-26.2-2, L-26.2-3)."""
    return {"scopes": [s for s in scopes if s != "admin"], **({"rating_cap": dict(rating_cap)} if rating_cap else {})}


def read(path):
    """The file of --companions: {"schema": 1, "companions": [{"name", "uid", "urls", "spki"?, "accounts"? (who has a
    place there; everyone without it), "token", "key" (the file of the token's device key)}]}. ValueError when it is not."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != 1 or not isinstance(doc.get("companions"), list):
        raise ValueError("not a file of companions of schema 1")
    out = []
    for c in doc["companions"]:
        if not isinstance(c, dict):
            raise ValueError("a companion is an object")
        urls, accounts = c.get("urls"), c.get("accounts")
        if not (isinstance(c.get("name"), str) and 0 < len(c["name"].encode()) <= 512):
            raise ValueError("a companion has a name, of 512 bytes at most")
        if not (isinstance(c.get("uid"), str) and UID.fullmatch(c["uid"])):
            raise ValueError(f"{c['name']}: uid is the one of its handshake")
        if not (isinstance(urls, list) and 0 < len(urls) <= URLS and len(set(map(str, urls))) == len(urls)
                and all(isinstance(u, str) and ORIGIN.fullmatch(u) for u in urls)):
            raise ValueError(f"{c['name']}: urls lists 1 to {URLS} origins, such as https://shelf.example.org")
        if "spki" in c and not (isinstance(c["spki"], str) and HEX64.fullmatch(c["spki"])):
            raise ValueError(f"{c['name']}: spki is 64 digits of lower-case hex")
        if accounts is not None and not (isinstance(accounts, list) and all(isinstance(a, str) for a in accounts)):
            raise ValueError(f"{c['name']}: accounts is a list of names")
        if not (isinstance(c.get("token"), str) and isinstance(c.get("key"), str)):
            raise ValueError(f"{c['name']}: token and key are those of a device paired there, with the scope admin")
        seed = base64.b64decode((Path(path).parent / c["key"]).read_text(encoding="ascii").strip(), validate=True)
        if len(seed) != 32:
            raise ValueError(f"{c['name']}: {c['key']} does not hold a device key")
        out.append({**{k: c[k] for k in ("name", "uid", "urls", "spki", "accounts", "token") if k in c}, "seed": seed})
    if len(out) > MOST or len({c["uid"] for c in out}) < len(out):
        raise ValueError(f"{MOST} companions at most, each once")
    return out


class Companions:
    """The companions of a server, `items` as read() gives them; `uid`: the server's own, never listed (L-26.1-1);
    `fingerprint(a certificate in PEM)`: the SHA-256 of its key; `nets`: the private networks."""

    def __init__(self, items, uid, fingerprint, nets):
        self.items = [c for c in items if c["uid"] != uid]
        self.fingerprint, self.nets = fingerprint, nets

    def private(self, host):
        """Whether `host` is an address of a private network, or this machine's."""
        try:
            ip = ipaddress.ip_address(host.split("%")[0])
        except ValueError:
            return False
        return ip.is_loopback or any(ip in net for net in self.nets)

    def of(self, account):
        """Those where `account` has a place (L-26.1-2)."""
        return [c for c in self.items if c.get("accounts") is None or account in c["accounts"]]

    def listed(self, account, caller):
        """The items of the list, for a `caller` at that address: one of a private network is named to those on one
        (L-26.1-5). A companion left without an address is left out."""
        docs, near = [], self.private(caller)
        for c in self.of(account):
            urls = [u for u in c["urls"] if near or not self.private(urlsplit(u).hostname)]
            if urls:
                docs.append({"uid": c["uid"], "name": c["name"], "urls": urls, **({"spki": c["spki"]} if "spki" in c else {})})
        return docs

    def invite(self, companion, user, opens):
        """An invitation of `companion` for one device of `user`: {"code", "scopes", "expires", "rating_cap"?}."""
        expires = (datetime.now(timezone.utc) + timedelta(seconds=LIFETIME)).strftime("%Y-%m-%dT%H:%M:%SZ")
        asked = {"schema": 1, "user": user, "devices": 1, "expires": expires, **opens}
        why = "no address"
        for url in companion["urls"]:
            try:
                made = self.ask(companion, url, asked)
            except (OSError, http.client.HTTPException, ValueError, Unavailable) as e:
                why = f"{url}: {e}"
                continue
            return {"code": made["code"], **opens, "expires": expires}
        raise Unavailable(why)

    def ask(self, companion, url, asked):
        """Asks one address, over one connection whose key is checked first, as its `uid` is (L-26.1-3)."""
        u, context = urlsplit(url), ssl.create_default_context()
        if "spki" in companion:         # its key, instead of an authority's word
            context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        link = http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=TIMEOUT, context=context)

        def send(method, path, body=b"", token=None):
            headers = {"Accept": "application/json"}
            if body:
                digest = f"sha-256=:{base64.b64encode(hashlib.sha256(body).digest()).decode()}:"
                headers.update({"Content-Type": "application/json", "Content-Digest": digest})
            if token:
                headers["Authorization"] = "Bearer " + token
                headers.update(signatures.sign(companion["seed"], ed25519.public_key(companion["seed"]), method, url + path,
                                               headers["Authorization"], digest if body else None))
            link.request(method, path, body or None, headers)
            r = link.getresponse()
            raw = r.read(ANSWER_LIMIT + 1)
            if len(raw) > ANSWER_LIMIT:
                raise Unavailable("an answer too long")
            return r.status, raw

        try:
            link.connect()
            if "spki" in companion and self.fingerprint(
                    ssl.DER_cert_to_PEM_cert(link.sock.getpeercert(True))) != companion["spki"]:
                raise Unavailable("another key than the one kept")
            link.auto_open = 0          # never another connection, whose key would not be checked
            status, raw = send("GET", "/.well-known/lantern")
            hello = json.loads(raw) if status == 200 else {}
            if hello.get("uid") != companion["uid"]:
                raise Unavailable("not the server named")
            base = hello.get("base")
            if not (isinstance(base, str) and re.fullmatch(r"(/[A-Za-z0-9._~-]+)*", base)):
                raise Unavailable("a base that is not a path")
            status, raw = send("POST", base + "/v1/admin/invitations", json.dumps(asked).encode(), companion["token"])
            made = json.loads(raw) if status == 201 else {}
            if not isinstance(made.get("code"), str):
                raise Unavailable(f"no invitation ({status})")
            return made
        finally:
            link.close()
