#!/usr/bin/env python3
"""Writes Lantern's test vectors (vectors/*.json), for client and server
libraries: the bytes SPEC.md spells out, case by case, with what a reader
decides.

    python3 tools/make_vectors.py           # writes vectors/
    python3 tools/make_vectors.py --check   # fails when vectors/ differs

- signatures.json: signed requests (SPEC.md § 5.4, RFC 9421): a test key,
  each request's signature base, Signature-Input and Signature, then
  requests a server refuses, with their code;
- homebrew-signatures.json: manifests' canonical bytes and digests
  (§ 8.2), and the bytes an author signs, with their signatures (§ 8.4);
- peer-pinning.json: a peer's pin, announcement and certificate, and the state a client puts it in (§ 19.6);
- peer-links.json: a peer's address, and whether a client speaks plain HTTP to it (§ 19.2, § 19.8);
- server-icon.json: a server's icon (§ 4.2) and what a client decides of it before it decodes it;
- spki.json: certificates and their SPKI fingerprints, whole and short
  (§ 5.3);
- paths.json: device paths accepted and refused (§ 8.2);
- version-codes.json: version_code and version_name per profile (Annex A);
- switch-ids.json: a Switch app_id, and the title_id and type it says (Annex A.1);
- requires.json: requirements and devices, and whether a client offers the
  package, warns or refuses (§ 8.7);
- app-requires.json: an app's `format`, `requires` and `includes` (SPEC.md
  § 6.1, § 6.3): whether a client installs it, and what a server leaves out
  of what is missing;
- min-system.json: the system version a package asks of the device (§ 6.1, Annex A.1): how the Switch's
  number reads, and what a client does with `min_system` on a device;
- consoles.json: the console a package is made for (§ 6.1, § 8.2, Annex A.1): what a program states, what a
  client says before the download and after it, and the package of a homebrew it takes;
- rating-caps.json: ratings and caps, and whether a server hides (§ 5.6);
- ed25519-refused.json: Ed25519 signatures a verifier refuses whatever the
  equation says (§ 8.4, § 5.4): keys and R of small order (each pair of the
  8, with S = 0, which the cofactorless equation accepts for about one
  message in 8), encodings that are not canonical, S >= L;
- encrypted-saves.json: end-to-end encrypted backups (§ 9.4): HKDF,
  HChaCha20 and XChaCha20-Poly1305 cases, save keys with their id, phrase
  and QR text, backups whole, and those a reader refuses;
- groups.json: one account's devices together (§ 28): keys, sealed documents, turns, away, answers, members.
- app-backups.json: an app's own backups (§ 9.5): the wrapping key of each
  homebrew, backups whole, and those a reader refuses, a save's and another
  homebrew's among them;
- save-lineage.json: saves between consoles (§ 9.6): the digest of what a
  save holds, a sealed block and those a reader ignores, and what a client
  concludes of a line of backups;
- messages.json: a message of the server (§ 5.9): what a client shows of it, the plain text of its
  blocks, the host of a link, and its image before it is decoded;
- asks.json: what a server asks for (§ 5.10): what a client does before it pairs, the pairing
  requests a server refuses, the devices it may hold; and where a pairing stands (§ 5.2);
- telemetry.json: telemetry (§ 5.10): the minutes of a week, 0 told from what is
  not known, what a client asks its user and may send, the documents a
  server takes or refuses, and the rankings it counts;
- maintenance.json: what a client reads of a server's maintenance, and when it asks
  again (§ 4.4);
- offline.json: what a server signs for when it is away (§ 27): permits, the tree over their list and its proofs, what
  a mirror or a peer decides of each request, what was withdrawn, cards, and what a client does;
- queue.json: what a client reads of its place in the line for files, and when it asks again (§ 25);
- companions.json: a server's companions (§ 26): the items of a list that a client reads and offers, when the code of
  an invitation may leave, what an invitation opens, and a server found again at another address;
- pickups.json: games left for a console: the steps a server takes from one state to another (§ 23.3), and what a
  console does with one it reads (§ 23.4);
- links.json: links from a web site (§ 24): what a server reads in the addresses of its two pages, the message it
  sends, the address that a site keeps of what a person types, and the messages it takes;
- transfers.json: what slows a download: the header Lantern-Pace a client reads
  (§ 6.7), a download's cause, the section `transfers` made of many, and the
  sections a server takes or refuses (§ 5.10);
- grants.json: grants (§ 19.3), and what a peer decides of each (§ 19.4);
- sources.json: the sources of a grant (§ 19.7): those a client may try, whether it sends one the grant, and
  what it does of an answer;
- launcher-placement.json: what a client places for a launcher instead of installing it, and where (Annex A.1);
- sync-merge.json: sync's merge rule (§ 20.4), item by item, numbers of
  several forms included;
- canonical-json.json: values and their canonical JSON (§ 2.3, RFC 8785),
  numbers as ECMAScript writes them;
- chunks.json: lantern-cdc-1 (§ 22.2): its gear table, files cut into
  chunks and their indexes' bytes, a newer version put together from an
  older one, and the indexes a client refuses (§ 22.3); under `fixed`, the
  same for lantern-fixed-1 (§ 22.4), and a file read as it comes (§ 22.5);
- several-servers.json: one file from several servers (§ 22.6): when their
  bytes may be mixed, what each chunk comes from, what a request says of
  another server, whose turn it is to wait, and how an installation ends;
- static-layout.json: each read route's file in a static library, and the
  paths a document may point at (§ 21.1).

Everything is computed by the reference (conformance/lantern_client.py and
server/), deterministically: the keys are RFC 8032's first test key and
seeds made of fixed bytes, the times and nonces fixed. The certificates of
spki.json were made once with openssl and are kept as they are; only their
fingerprints are computed again. tests/test_v04.py checks the vectors
against the reference, both ways. Standard library only.
"""
import base64
import hashlib
import io
import json
import struct
import subprocess
import sys
import tempfile
import threading
import types
import zlib
from email.message import Message
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "conformance"))
import lantern_client as client
import lantern_companions as companions
import lantern_e2e as e2e
import lantern_pickups as pickups

from server import cdc, parts
from server import companions as server_companions
from server import ed25519 as server_ed25519
from server import lantern_server as ls
from server import links, offline, static, telemetry
from server import pickups as server_pickups

OUT = ROOT / "vectors"
SEED = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")    # RFC 8032 § 7.1, test 1
AUTHOR = bytes(range(32))       # a homebrew author's fictional key
CREATED = 1793345400            # 2026-10-30T09:30:00Z
TOKEN = "et_c8V1nQ0xYbExampleVectorToken0000000000"
SKEW = 300                      # auth.skew, SPEC.md § 5.4
ABOUT = "Lantern test vectors (https://lantern.boreale.dev/spec/). Fictional keys, tokens and names; MIT."


def b64(raw):
    return base64.b64encode(raw).decode()


def doc(name, description, **body):
    return {"schema": 1, "about": ABOUT, "vectors": name, "description": description, **body}


def signed(method, uri, authorization, body, nonce, created=CREATED, seed=SEED):
    digest = client.content_digest(body) if body else None
    base, params = client.signature_base(method, uri, authorization, digest, created, nonce,
                                         client.key_thumbprint(client.ed25519_public(seed)))
    headers = {}
    if authorization is not None:
        headers["Authorization"] = authorization
    if digest:
        headers["Content-Digest"] = digest
    headers["Signature-Input"] = "lantern=" + params
    headers["Signature"] = "lantern=:" + b64(client.ed25519_sign(seed, base.encode())) + ":"
    return {"method": method, "uri": uri, "body": body.decode() if body else "", "headers": headers,
            "signature_base": base}


def signature_vectors():
    public = client.ed25519_public(SEED)
    bearer = "Bearer " + TOKEN
    body = json.dumps({"schema": 1, "installed": [{"app_id": "0100ABCD00010000", "version_code": 0}],
                       "want": ["update", "dlc"]}, separators=(",", ":")).encode()
    accepted = [
        {"name": "GET without a body", **signed("GET", "https://shelf.example.org/api/lantern/v1/apps?page_size=50",
                                                bearer, b"", "tQ0Vb3Yt7sXx2c1mZ8kq4A")},
        {"name": "POST with a JSON body: content-digest covered",
         **signed("POST", "https://shelf.example.org/api/lantern/v1/apps/missing?platform=switch", bearer, body,
                  "Wm9nZ2xlLWZyb3N0bGluZQ")},
        {"name": "A port other than the scheme's, and a query percent-encoded as sent",
         **signed("GET", "https://192.0.2.10:8443/api/lantern/v1/apps?q=Moss%20%26%20Ember&page_size=10", bearer,
                  b"", "bW9zcy1hbmQtZW1iZXItMDE")},
        {"name": "A DELETE without a body",
         **signed("DELETE", "https://shelf.example.org/api/lantern/v1/requests/r_Hk3", bearer, b"",
                  "ZGVsZXRlLXRoZS1yZXF1ZXN0")},
        {"name": "Polling a pairing made with a key: no authorization",
         **signed("GET", "https://shelf.example.org/api/lantern/v1/pairing/p_4Fh2Lm9Q", None, b"",
                  "cG9sbGluZy10aGUtcGFpcmluZw")},
    ]
    first = accepted[0]
    tampered = dict(first, method="DELETE")
    old = signed("GET", "https://shelf.example.org/api/lantern/v1/apps?page_size=50", bearer, b"",
                 "b2xkLXNpZ25hdHVyZS0wMDAx", created=CREATED - 301)
    reordered = {**first, "headers": {**first["headers"],
                                      "Signature-Input": 'lantern=("@target-uri" "@method" "authorization");'
                                                         f'created={CREATED};nonce="cmVvcmRlcmVkLWlucHV0LTAx";'
                                                         f'keyid="{client.key_thumbprint(public)}";alg="ed25519"'}}
    other_key = signed("GET", first["uri"], bearer, b"", "b3RoZXIta2V5LXNpZ25lZA", seed=bytes(32))
    without = {**first, "headers": {"Authorization": bearer}}
    no_digest = {**accepted[1], "headers": {k: v for k, v in accepted[1]["headers"].items() if k != "Content-Digest"}}
    refused = [
        {"name": "No signature", "request": without, "code": "signature_required"},
        {"name": "Another method than the one signed", "request": tampered, "code": "signature_invalid"},
        {"name": "Components in another order", "request": reordered, "code": "signature_invalid"},
        {"name": "Signed by another key (keyid is not the token's)", "request": other_key, "code": "signature_invalid"},
        {"name": "A body without its Content-Digest", "request": no_digest, "code": "signature_invalid"},
        {"name": "created 301 s before the server's clock", "request": old, "code": "signature_expired"},
        {"name": "The first request again: its nonce was taken", "request": first, "code": "signature_replayed",
         "after": ["GET without a body"]},
    ]
    return doc("signatures", "Signed requests (SPEC.md § 5.4, RFC 9421): each accepted request's signature base "
               "and headers, by the key below, at the server time below; then requests a server refuses, in "
               "order, each with the code it answers.",
               key={"seed": SEED.hex(), "public_key": b64(public), "keyid": client.key_thumbprint(public),
                    "short_fingerprint": client.key_fingerprint(b64(public)),
                    "note": "RFC 8032 § 7.1, test 1: a published test key, never a real one."},
               token=TOKEN, server_time=CREATED, skew=SKEW, accepted=accepted, refused=refused)


def homebrew_vectors():
    manifests = [
        [{"path": "/switch/org.example.frostline/frostline.nro", "size": 471040, "sha256": "1" * 64},
         {"path": "/config/org.example.frostline/settings.ini", "size": 96, "sha256": "2" * 64}],
        [{"path": "/switch/org.example.lanterne/données/carte.bin", "size": 12, "sha256": "3" * 64},
         {"path": "/switch/org.example.lanterne/Zeta.txt", "size": 1, "sha256": "4" * 64},
         {"path": "/switch/org.example.lanterne/alpha.txt", "size": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}],
        [],
    ]
    out = []
    for m in manifests:
        entries = sorted(m, key=lambda e: e["path"].encode())
        canonical = "[" + ",".join('{"path":%s,"sha256":"%s","size":%d}' % (  # noqa: UP031 - the canonical bytes
            json.dumps(e["path"], ensure_ascii=False), e["sha256"], e["size"]) for e in entries) + "]"
        out.append({"manifest": m, "canonical": canonical, "manifest_sha256": client.manifest_sha256(m)})
    public = client.ed25519_public(AUTHOR)
    entries = []
    for hid, platform, build, sha, man in (("org.example.frostline", "switch", 10400, "a" * 64, out[0]["manifest_sha256"]),
                                           ("org.example.harborlights", "linux", 20100, "b" * 64, out[1]["manifest_sha256"])):
        entry = {"id": hid, "platform": platform, "build": build,
                 "package": {"sha256": sha, "manifest_sha256": man}}
        message = client.signed_message(entry)
        sig = client.ed25519_sign(AUTHOR, message)
        entries.append({"entry": entry, "signed_bytes": message.decode(),
                        "signature": {"alg": "ed25519", "public_key": b64(public), "value": b64(sig)},
                        "key_short_fingerprint": client.key_fingerprint(b64(public)), "verifies": True})
    forged = json.loads(json.dumps(entries[0]))
    forged["entry"]["build"] += 1
    forged["signed_bytes"] = client.signed_message(forged["entry"]).decode()
    forged["verifies"] = False
    entries.append(forged)
    return doc("homebrew-signatures", "Manifests' canonical bytes and their manifest_sha256 (SPEC.md § 8.2), then "
               "the bytes an author signs and the signature (§ 8.4), by a fictional author's key; the last entry's "
               "build was changed after signing, and does not verify.",
               author_seed=AUTHOR.hex(), manifests=out, signed=entries)


def zeros(n):
    """`n` zero bytes as a zlib stream (RFC 1950), its deflate written by hand, so that every zlib gives the same
    vectors: one literal, then matches of 258 bytes at a distance of 1, then literals, in the fixed codes."""
    literal, match, end = "00110000", "11000101" + "00000", "0000000"
    runs, left = divmod(n - 1, 258)
    bits = "1" + "10" + literal + match * runs + literal * left + end     # the last block, of the fixed codes
    bits += "0" * (-len(bits) % 8)
    raw = bytes(int(bits[i:i + 8][::-1], 2) for i in range(0, len(bits), 8))
    return b"\x78\x01" + raw + struct.pack(">HH", n % 65521, 1)


def black_png(width, height, animated=False):
    """A black PNG, one bit a pixel; `animated`: an APNG of one frame (its acTL and fcTL before the pixels)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    frames = chunk(b"acTL", struct.pack(">II", 1, 0)) + chunk(
        b"fcTL", struct.pack(">IIIIIHHBB", 0, width, height, 0, 0, 1, 10, 0, 0)) if animated else b""
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 1, 0, 0, 0, 0)) + frames
            + chunk(b"IDAT", zeros((width + 7) // 8 * height + height)) + chunk(b"IEND", b""))


def grey_jpeg(side):
    """A grey JPEG of `side` pixels (a multiple of 8), a baseline one of a single component: in each block, no DC
    difference and no AC coefficient, two bits at 0 with the two tables of one code it carries."""
    def segment(marker, data):
        return bytes([0xFF, marker]) + struct.pack(">H", len(data) + 2) + data
    one_code = bytes([1] + [0] * 15 + [0])      # one code, of one bit, for the value 0
    return (b"\xff\xd8" + segment(0xDB, b"\0" + b"\1" * 64)
            + segment(0xC0, struct.pack(">BHHB", 8, side, side, 1) + bytes([1, 0x11, 0]))
            + segment(0xC4, b"\x00" + one_code) + segment(0xC4, b"\x10" + one_code)
            + segment(0xDA, bytes([1, 1, 0, 0, 63, 0])) + bytes((side // 8) ** 2 * 2 // 8) + b"\xff\xd9")


def icon_vectors():
    png, jpeg = black_png(64, 64), grey_jpeg(64)
    gif = b"GIF89a" + struct.pack("<HHBBB", 64, 64, 0, 0, 0) + b";"
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"/>'
    cases = [       # (name, the bytes received, what about.icon says that they are not)
        ("A PNG of 64 pixels a side, the smallest", png, {}),
        ("A PNG of 512 pixels a side, the largest", black_png(512, 512), {"width": 512}),
        ("A JPEG", jpeg, {"type": "image/jpeg"}),
        ("Another image than the one described", black_png(64, 64), {"sha256": hashlib.sha256(jpeg).hexdigest()}),
        ("More bytes than its size", png + b"\0", {"size": len(png), "sha256": hashlib.sha256(png).hexdigest()}),
        ("Cut short", png[:-20], {"size": len(png), "sha256": hashlib.sha256(png).hexdigest()}),
        ("A JPEG said to be a PNG", jpeg, {}),
        ("A GIF said to be a PNG", gif, {}),
        ("An SVG said to be a PNG", svg, {}),
        ("An animated PNG", black_png(64, 64, animated=True), {}),
        ("Not square", black_png(64, 72), {}),
        ("Smaller than 64 pixels", black_png(32, 32), {"width": 32}),
        ("Larger than 512 pixels", black_png(1024, 1024), {"width": 1024}),
        ("Another side than its width says", black_png(128, 128), {}),
    ]
    out = []
    for name, data, said in cases:
        icon = {"type": "image/png", "width": 64, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), **said}
        out.append({"name": name, "icon": icon, "data": b64(data), "problem": client.icon_problem(data, icon)})
    return doc("server-icon", "A server's icon (SPEC.md § 4.2, L-4.2-13, L-4.2-15): `icon`, what the handshake's "
               "`about.icon` says of it, `data`, the bytes its address gave (base64), and the first thing a client finds "
               "wrong before it decodes anything, in this order: `size` (not `size` bytes, or above 256 KiB), `sha256`, "
               "`type` (not a PNG or a JPEG, or not the one said), `animated`, `dimensions` (not a square of `width` "
               "pixels, 64 to 512). With a `problem`, a client shows something of its own and no error; null: it may "
               "decode and show it. The PNGs and JPEGs are whole images any decoder reads.", cases=out)


def peer_pinning_vectors():
    certs = json.loads((OUT / "spki.json").read_text(encoding="utf-8"))["certificates"]
    a, b = certs[0]["spki_sha256"], certs[1]["spki_sha256"]
    tls_a, plain = {"mode": "tls", "spki": a}, {"mode": "plain"}
    cases = [
        ("No pin, HTTPS, the certificate is the announced one", None, True, a, a),
        ("A pin, the same certificate and announcement", tls_a, True, a, a),
        ("A pin, the same certificate, no announcement (not a change)", tls_a, True, None, a),
        ("No pin, HTTPS, no announcement (an older peer)", None, True, None, a),
        ("No pin, HTTPS, the certificate is not the announced one", None, True, a, b),
        ("A pin, another certificate, announced too (a renewed key)", tls_a, True, b, b),
        ("A pin, another certificate, the old fingerprint announced (an impostor)", tls_a, True, a, b),
        ("A pin, the same certificate, another fingerprint announced", tls_a, True, b, a),
        ("A pin, the peer now answers plain HTTP", tls_a, False, None, None),
        ("No pin, plain HTTP", None, False, None, None),
        ("A plain pin, plain HTTP", plain, False, None, None),
        ("A plain pin, the peer now speaks HTTPS and announces its certificate", plain, True, a, a),
        ("A plain pin, the peer now speaks HTTPS with no announcement", plain, True, None, a),
    ]
    out = []
    for name, pin, tls, announced, presented in cases:
        state = client.peer_state(pin, tls, announced, presented)
        out.append({"name": name, "pin": pin, "tls": tls, "announced_spki": announced, "presented_spki": presented,
                    "state": state, "asks": state in client.PEER_STATES_THAT_ASK,
                    "choices": ["trust-once", "pin", "refuse"] if state in client.PEER_STATES_THAT_ASK else [],
                    "default": "refuse" if state in client.PEER_STATES_THAT_ASK else None})
    u1, u2 = "0b6f1d4e-52a7-4c1b-9e30-7d2c8a41f6b3", "5e9a3c70-81d4-4f26-b7a5-3c0e9d12a8f4"
    ident = [
        ("DNS-SD: the TXT record gives the uid", "Lea's Switch", u1, None, u1),
        ("DNS-SD: the record and a reply from the address agree", "Lea's Switch", u1, u1, u1),
        ("DNS-SD: the record and a reply from the address differ", "Lea's Switch", u1, u2, None),
        ("DNS-SD: an older peer, no uid in the record (the instance name is no uid)", "Lea's Switch", None, None, None),
        ("DNS-SD: an older peer, the reply of its address gives the uid", "Lea's Switch", None, u2, u2),
        ("DNS-SD: the uid is not a UUID", "Lea's Switch", "lea-switch", None, None),
        ("DNS-SD: the instance name is a uid, the record gives none", u1, None, None, None),
    ]
    identity = [{"name": n, "instance": inst, "txt_uid": t, "reply_uid": r, "uid": uid} for n, inst, t, r, uid in ident]
    nouid = []
    for name, tls, announced, presented in (
            ("No uid, HTTPS, the certificate is the announced one (not First sight: nothing to pin)", True, a, a),
            ("No uid, HTTPS, no announcement", True, None, a),
            ("No uid, HTTPS, the certificate is not the announced one", True, a, b),
            ("No uid, plain HTTP", False, None, None)):
        state = client.peer_state_for(None, None, tls, announced, presented)
        nouid.append({"name": name, "pin": None, "tls": tls, "announced_spki": announced, "presented_spki": presented,
                      "state": state, "asks": True, "choices": client.peer_choices(None, state), "default": "refuse"})
    return doc("peer-pinning", "A peer's connection (SPEC.md § 19.6): what a client holds for the peer (`pin`), "
               "whether the peer answers HTTPS (`tls`), the `spki` its discovery reply announces and the "
               "fingerprint of the certificate of the connection, and the state that follows; four states ask the "
               "user (trust once, pin, refuse; refuse by default), the others never do. The fingerprints are those "
               "of vectors/spki.json (`ec-p256` is a, `ed25519` is b). `identity`: the `uid` of a peer found by DNS-SD "
               "(§ 19.5) from its record's `uid` and the `uid` of a reply from its address, never from the "
               "instance name; null when there is none or they differ. `no_uid`: a peer with no `uid` has no pin, "
               "always asks, and cannot be pinned (§ 19.6).", a=a, b=b, cases=out, identity=identity, no_uid=nouid)


def spki_vectors():
    old = OUT / "spki.json"
    certificates = json.loads(old.read_text(encoding="utf-8"))["certificates"] if old.exists() else make_certificates()
    for c in certificates:
        c["spki_sha256"] = ls.spki_sha256(c["pem"])
        c["short"] = ls.short_fingerprint(c["spki_sha256"])
    return doc("spki", "Self-signed certificates and the SHA-256 of their DER SubjectPublicKeyInfo, whole and "
               "short (SPEC.md § 5.3). Made once with openssl, kept as they are.", certificates=certificates)


def make_certificates():
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, args in (("ec-p256", ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256"]),
                           ("ed25519", ["-newkey", "ed25519"]), ("rsa-2048", ["-newkey", "rsa:2048"])):
            cert = Path(tmp) / f"{name}.pem"
            subprocess.run(["openssl", "req", "-x509", *args, "-nodes", "-keyout", str(Path(tmp) / "key.pem"),
                            "-out", str(cert), "-days", "3650", "-subj", "/CN=Lantern test vector",
                            "-addext", "subjectAltName=IP:192.0.2.10"], check=True, capture_output=True)
            out.append({"name": name, "pem": cert.read_text(encoding="ascii")})
    return out


def path_vectors():
    cases = [("/switch/org.example.frostline/frostline.nro", "a homebrew's file"),
             ("/config/org.example.frostline/données.ini", "UTF-8 beyond ASCII"),
             ("/a", "one part"),
             ("/" + "x" * 255, "a part of 255 bytes"),
             ("/" + "/".join(["y" * 200] * 5), "1004 bytes"),
             ("switch/frostline.nro", "relative"),
             ("/switch/../atmosphere/x", "a .. part"),
             ("/switch/./x", "a . part"),
             ("/switch//x", "an empty part"),
             ("/switch/", "ends with /: an empty last part"),
             ("/C:/x", "a drive letter"),
             ("/switch\\x", "a backslash"),
             ('/switch/"x"', "a double quote"),
             ("/switch/x\u0007", "a control character"),
             ("/switch/x\u0000y", "NUL"),
             ("/" + "x" * 256, "a part of 256 bytes"),
             ("/" + "/".join(["y" * 200] * 6), "above 1024 bytes"),
             ("/" + "é" * 128, "a part of 256 bytes in UTF-8")]
    out = [{"path": p, "accepted": client.path_problem(p) is None, "why": why} for p, why in cases]
    twice = [{"path": "/switch/x/Readme.txt", "size": 1, "sha256": "1" * 64},
             {"path": "/switch/x/README.txt", "size": 1, "sha256": "2" * 64}]
    return doc("paths", "Device paths (SPEC.md § 8.2): accepted or refused, each with why; then a manifest whose "
               "two paths differ only by case, which is refused.", paths=out,
               manifests=[{"manifest": twice, "accepted": not client.manifest_problems(twice),
                           "why": "two paths the same when case is ignored"}])


def version_vectors():
    cases = [("switch", 0), ("switch", 65536), ("switch", 196608), ("3ds", 0), ("3ds", 2069), ("3ds", 1024),
             ("3ds", 65535), ("vita", "01.00"), ("vita", "01.03"), ("vita", "02.10"), ("ps4", "01.03"), ("ps4", "10.50"),
             ("android", 12), ("android", 2147483647)]
    out = []
    for platform, version in cases:
        code = client.version_code(platform, version)
        out.append({"platform": platform, "version": version, "version_code": code,
                    "version_name": client.version_name(platform, code)})
    refused = []
    for platform, version in (("vita", "1.3"), ("ps4", "01.3"), ("3ds", 65536), ("switch", -1)):
        try:
            client.version_code(platform, version)
        except ValueError as e:
            refused.append({"platform": platform, "version": version, "why": str(e)})
    return doc("version-codes", "version_code from a platform's own version, and version_name where the profile "
               "derives it (SPEC.md Annex A: the 3DS's title version, the Vita's and the PS4's APP_VER); then "
               "versions that are none. A client compares version_code, never version_name.",
               cases=out, refused=refused)


def switch_id_vectors():
    cases = [("A first-Switch game", "01004D300C5AE000", "01004D300C5AE000", "base"),
             ("Its update", "01004D300C5AE800", "01004D300C5AE000", "update"),
             ("Its add-on", "01004D300C5AF001", "01004D300C5AE000", "dlc"),
             ("Its Switch 2 Edition", "04004D300C5AE001", "01004D300C5AE000", "base"),
             ("Another edition", "040015100B514001", "010015100B514000", "base"),
             ("A third", "0400E95004038001", "0100E95004038000", "base"),
             ("A game made for Switch 2", "0400C3F00006E000", "0400C3F00006E000", "base"),
             ("Its update", "0400C3F00006E800", "0400C3F00006E000", "update"),
             ("Its add-on", "0400C3F00006F001", "0400C3F00006E000", "dlc")]
    return doc("switch-ids", "A Switch app_id, and the title_id and type it says when nothing else does (SPEC.md "
               "Annex A.1): base, update, add-on, and the program of a Switch 2 Edition.",
               cases=[{"name": n, "app_id": a, "title_id": t, "type": k} for n, a, t, k in cases])


def requires_vectors():
    switch = {"firmware": "18.1.0", "atmosphere": "1.7.1"}
    handheld = {"glibc": "2.31", "ram_mb": 1024, "screen": "640x480", "gpu": ["gles2", "gles3"]}
    cases = [
        ("Atmosphère at least, met", {"text": "Atmosphère 1.7", "min": {"atmosphere": "1.7.0"}}, switch),
        ("A missing part is 0: 1.7 is 1.7.0", {"text": "Atmosphère 1.7", "min": {"atmosphere": "1.7"}}, switch),
        ("A firmware above the device's", {"text": "System 19", "min": {"firmware": "19.0.0"}}, switch),
        ("Parts compare as numbers: 2.31 is above 2.4", {"text": "glibc 2.4", "min": {"glibc": "2.4"}}, handheld),
        ("glibc above the device's", {"text": "glibc 2.35", "min": {"glibc": "2.35"}}, handheld),
        ("Memory and screen, met", {"text": "1 GiB, 640×480", "min": {"ram_mb": 1024, "screen": "640x480"}}, handheld),
        ("A screen too small in one way", {"text": "720p", "min": {"screen": "1280x480"}}, handheld),
        ("One of the GPU interfaces is enough", {"text": "GLES 3 or Vulkan", "gpu": ["gles3", "vulkan"]}, handheld),
        ("None of the GPU interfaces", {"text": "Vulkan", "gpu": ["vulkan"]}, handheld),
        ("A GPU name this text does not know", {"text": "Metal", "gpu": ["metal"]}, handheld),
        ("A key this text does not know: a warning", {"text": "A pump", "min": {"pump": "2"}}, handheld),
        ("Unknown to the device: a warning", {"text": "glibc 2.30", "min": {"glibc": "2.30"}}, {}),
        ("A vendor's key is ignored", {"text": "Nothing", "x-example-dock": True}, handheld),
        ("A failure wins over a warning", {"text": "Mixed", "min": {"glibc": "2.40", "pump": "1"}}, handheld),
        ("A key of requires this text does not list", {"text": "Network", "network": "lan"}, handheld),
    ]
    out = []
    for name, requires, device in cases:
        decision, reasons = client.offer({"requires": requires}, device)
        out.append({"name": name, "requires": requires, "device": device, "decision": decision,
                    "conditions": len(reasons)})
    return doc("requires", "Requirements (SPEC.md § 8.7) and what a client knows of its device: offer, warn (a "
               "condition it cannot read: it still offers, naming it) or refuse (a condition the device fails); "
               "conditions counts those it names.", cases=out)


def app_requires_vectors():
    def app(i, kind="base", version=0, fmt="nsp", requires=None, includes=None, size=100):
        base = {"base": "0100ABCD00010000", "update": "0100ABCD00010800"}[kind]
        a = {"id": i, "platform": "switch", "title_id": "0100ABCD00010000", "app_id": base, "type": kind,
             "version_code": version, "size": size, "format": fmt}
        if requires is not None:
            a["requires"] = requires
        if includes is not None:
            a["includes"] = includes
        return a

    known, provided = ["nsp", "nsz", "xci", "xcz"], ["fs-compression"]
    merged = [{"app_id": "0100ABCD00010800", "version_code": 196608}]
    plain, lz4 = app("a_plain"), app("a_lz4", version=65536, requires=["fs-compression", "sigpatch"], includes=merged)
    cases = [
        ("No requires: installs", plain, known, provided, []),
        ("A token the device provides", app("a_one", requires=["fs-compression"]), known, provided, []),
        ("A token the device lacks", app("a_two", requires=["fs-compression", "sigpatch"]), known, provided, []),
        ("A token the client does not know", app("a_new", requires=["ncz-future"]), known, [], []),
        ("A format the client does not know", app("a_fmt", fmt="zzz"), known, provided, []),
        ("An empty requires needs nothing", app("a_empty", requires=[]), known, [], []),
        ("An update that an installed app includes, at its version", app("a_up", "update", 196608), known, provided, [lz4]),
        ("An update below the version an installed app includes", app("a_old", "update", 131072), known, provided, [lz4]),
        ("An update above the version an installed app includes", app("a_new_up", "update", 262144), known, provided, [lz4]),
        ("Included, but by an app not installed", app("a_up2", "update", 196608), known, provided, [plain]),
        ("A base is never an included update", app("a_base", version=196608), known, provided, [lz4]),
        ("A nup, on a device that says it has a launcher", app("a_nup", fmt="nup", requires=["sd-launcher"]),
         known + ["nup"], provided + ["sd-launcher"], []),
        ("A nup, on a device with no launcher", app("a_nup2", fmt="nup", requires=["sd-launcher"]),
         known + ["nup"], provided, []),
        ("A nup, for a client that does not know the format", app("a_nup3", fmt="nup", requires=["sd-launcher"]),
         known, provided + ["sd-launcher"], []),
    ]
    install = []
    for name, a, formats, satisfies, installed in cases:
        decision, why = client.install_decision(a, formats, satisfies, installed)
        install.append({"name": name, "app": a, "formats": formats, "satisfies": satisfies, "installed": installed,
                        "decision": decision, "reasons": len(why)})
    variants = [app("a_big", fmt="nsz", size=900), app("a_req", requires=["sigpatch"], size=10),
                app("a_small", fmt="nsz", size=500), app("a_tie", fmt="xci", size=500),
                app("a_nup", fmt="nup", requires=["sd-launcher"], size=100)]
    chosen = client.prefer_variant(variants)["id"]
    # A server's side (SPEC.md § 6.3): the library, what the device has, what it can install, what is left.
    library = [app("b_base"), app("b_lz4", version=65536, requires=["fs-compression", "sigpatch"], includes=merged),
               app("b_up1", "update", 131072), app("b_up2", "update", 196608, fmt="nsz"),
               app("b_up2x", "update", 196608, fmt="xcz", requires=["ncz-lz4"])]
    installed_base = [{"app_id": "0100ABCD00010000", "version_code": 0}]
    installed_lz4 = [{"app_id": "0100ABCD00010000", "version_code": 65536}]
    asks = [
        ("A base game installed: its newest updates, every variant", installed_base, ["update"], None, None),
        ("The installed app includes the newest update: nothing to offer", installed_lz4, ["update"], None, None),
        ("Only the formats the device reads", installed_base, ["update"], ["nsz"], None),
        ("Only the tokens the device provides: no requires always passes", installed_base, ["update"], None, []),
        ("Both filters", installed_base, ["update"], ["nsz", "xcz"], ["ncz-lz4"]),
        ("An empty formats leaves out everything", installed_base, ["update"], [], None),
        ("Nothing installed: the base games, every variant", [], ["base"], None, None),
        ("Base games the device can install, without a token", [], ["base"], None, []),
    ]
    missing = []
    for name, have, want, formats, satisfies in asks:
        got = [a["id"] for a in server_missing(library, have, want, formats, satisfies)]
        entry = {"name": name, "installed": have, "want": want}
        if formats is not None:
            entry["formats"] = formats
        if satisfies is not None:
            entry["satisfies"] = satisfies
        missing.append({**entry, "missing": sorted(got)})
    return doc("app-requires", "An app's format, requires and includes (SPEC.md § 6.1): whether a client installs it "
               "(install: its decision, and how many reasons it gives), and which variant it prefers by default "
               "(Annex B.15, not a requirement); then what a server leaves out of what is missing when the request "
               "has formats or satisfies, and counts as installed through includes (§ 6.3). The library of the "
               "missing cases is `library`; each case lists the ids it gives.",
               install=install, variants={"apps": variants, "preferred": chosen}, library=library, missing=missing)


def nup_vectors():
    """Where a client writes a `nup`, and in which parts (SPEC.md Annex A.1, L-A.1-2, L-A.1-4)."""
    base, gib = "0100ABCD00010000", 1 << 30
    cases = [
        ("A plain title, one file", "Frostline Tales", base, 0, 6 * gib, False),
        ("A card that is not FAT32: one file whatever its size", "Frostline Tales", base, 65536, 9 * gib, False),
        ("FAT32, under the limit", "Frostline Tales", base, 0, 4 * gib - 1, True),
        ("FAT32, one byte over: two parts", "Frostline Tales", base, 0, 4 * gib, True),
        ("FAT32, three parts", "Frostline Tales", base, 196608, 9 * gib, True),
        ("Characters the file systems forbid are taken out", 'Dr. Who?: A "Game" <1>/2|3*', base, 0, 10, True),
        ("Spaces and dots at the ends are trimmed", "  ..Ember.. ", base, 0, 10, True),
        ("Nothing is left of the title", '??//::', base, 0, 10, True),
        ("A long title is cut under 255 bytes", "é" * 200, base, 0, 10, True),
        ("A long title, in parts, keeps room for .001", "x" * 300, base, 0, 5 * gib, True),
    ]
    out = []
    for name, title, app_id, version, size, fat32 in cases:
        files = client.nup_files(title, app_id, version, size, fat32)
        out.append({"name": name, "title": title, "app_id": app_id, "version_code": version, "size": size,
                    "fat32": fat32, "files": files})
    return doc("nup-placement", "Where a client writes a `nup` and in which parts (SPEC.md Annex A.1, L-A.1-2, "
               "L-A.1-4): `files` are the paths and sizes it writes, each first as `<path>.part` (L-A.1-3). A part "
               "holds 4 294 967 295 bytes at most; every file name stays under 255 bytes.", cases=out)


def launcher_vectors():
    """What a client may place for a launcher, and where (SPEC.md Annex A.1, L-A.1-7 to L-A.1-11)."""
    base, gib = "0100ABCD00010000", 1 << 30
    app = {"format": "nsp", "app_id": base}
    eligible = [
        ("A plain nsp, on a console that cannot install", app, False),
        ("The console can install: nothing is placed", app, True),
        ("A compressed package with no requires", {**app, "format": "nsz"}, False),
        ("A cartridge image", {**app, "format": "xci"}, False),
        ("A compressed cartridge image", {**app, "format": "xcz"}, False),
        ("A package that requires something", {**app, "requires": ["fs-compression"]}, False),
        ("A nup follows its own rule", {**app, "format": "nup", "requires": ["sd-launcher"]}, False),
        ("A game made for Switch 2", {**app, "app_id": "0400ABCD00010000"}, False),
        ("Made for Switch 2 alone", {**app, "consoles": ["switch2"]}, False),
        ("Made for both consoles", {**app, "consoles": ["switch1", "switch2"]}, False),
    ]
    eligibility = [{"name": name, "app": a, "can_install": can, "place": client.launcher_placeable(a, can)}
                   for name, a, can in eligible]
    folder = "/Launcher/games/"
    cases = [
        ("A base game", "Frostline Tales", base, 0, "nsp", 6 * gib, False, False),
        ("Its update, under the base game's name", "Frostline Tales", base[:-3] + "800", 65536, "nsz", gib, True, False),
        ("FAT32, under the limit: one file", "Frostline Tales", base, 0, "xci", 4 * gib - 1, True, True),
        ("FAT32, one byte over: numbered parts", "Frostline Tales", base, 0, "nsp", 4 * gib, True, False),
        ("FAT32, one byte over: a folder of parts", "Frostline Tales", base, 0, "nsp", 4 * gib, True, True),
        ("FAT32, three parts in a folder", "Frostline Tales", base, 0, "xci", 9 * gib, True, True),
        ("Characters the file systems forbid are taken out", 'Dr. Who?: A "Game" <1>/2|3*', base, 0, "nsp", 10, True,
         False),
        ("Nothing is left of the title", "??//::", base, 0, "nsp", 10, True, False),
        ("A long title keeps room for .001.part", "x" * 300, base, 0, "nsp", 5 * gib, True, False),
        ("A long title, in a folder, keeps room for .part", "x" * 300, base, 0, "nsp", 5 * gib, True, True),
    ]
    out = []
    for name, title, app_id, version, fmt, size, fat32, as_folder in cases:
        files = client.launcher_files(folder, title, app_id, version, fmt, size, fat32, as_folder)
        out.append({"name": name, "folder": folder, "title": title, "app_id": app_id, "version_code": version,
                    "format": fmt, "size": size, "fat32": fat32, "as_folder": as_folder, "files": files})
    nups = []
    for name, size in (("A nup for a launcher that reads a folder of parts", 9 * gib),
                       ("A nup under the limit stays one file", gib)):
        files = client.nup_files("Frostline Tales", base, 0, size, True, as_folder=True)
        nups.append({"name": name, "title": "Frostline Tales", "app_id": base, "version_code": 0, "size": size,
                     "fat32": True, "files": files})
    return doc("launcher-placement", "What a client that cannot install may place for a launcher, and where "
               "(SPEC.md Annex A.1, L-A.1-7 to L-A.1-11): `eligibility` says whether an app may be placed; `cases` "
               "give the paths and sizes written under the folder the user agreed to, in the form `as_folder` says, "
               "what is written keeping `.part` until the whole is checked; `nup_folder` gives a `nup`'s parts in the "
               "folder form (L-A.1-4).", eligibility=eligibility, cases=out, nup_folder=nups)


def min_system_vectors():
    """`RequiredSystemVersion` read as a dotted version, and what a client does with `min_system` (SPEC.md § 6.1,
    Annex A.1, L-6.1-8, L-6.1-9)."""
    packing = [(0, None), (1 << 26, "1.0.0"), (336592896, "5.1.0"), ((18 << 26) | (1 << 20), "18.1.0"),
               ((9 << 26) | (2 << 20) | (3 << 16) | 77, "9.2.3"), ((21 << 26) | (0 << 20), "21.0.0"),
               (65535, None), (1 << 32, None)]
    reads = [{"value": v, "version": client.system_version_name(v)} for v, _ in packing]
    assert [r["version"] for r in reads] == [w for _, w in packing]
    app = {"id": "a_sys", "platform": "switch", "title_id": "0100ABCD00010000", "app_id": "0100ABCD00010000",
           "type": "base", "version_code": 0, "size": 100, "format": "nsp"}
    cases = [
        ("No min_system: nothing to say", None, "17.0.0"),
        ("An exact version the device meets", {"version": "18.1.0", "exact": True}, "18.1.0"),
        ("An exact version above the device", {"version": "18.1.0", "exact": True}, "17.0.2"),
        ("A floor above the device: said, never refused", {"version": "18.1.0", "exact": False}, "17.0.2"),
        ("A floor the device meets", {"version": "18.1.0", "exact": False}, "20.5.0"),
        ("Parts are compared as numbers: 9 is below 18", {"version": "18.0.0", "exact": True}, "9.0.0"),
        ("A missing part is 0", {"version": "12", "exact": True}, "12.0.0"),
        ("The device's version is unknown: nothing is said", {"version": "18.1.0", "exact": True}, None),
        ("A version that is not dotted is ignored", {"version": "eighteen", "exact": True}, "9.0.0"),
        ("A flag that is not a boolean is ignored", {"version": "18.1.0", "exact": "yes"}, "9.0.0"),
    ]
    out = []
    for name, low, device in cases:
        a = dict(app) if low is None else {**app, "min_system": low}
        decision, said = client.system_check(a, device)
        out.append({"name": name, "app": a, "device": device, "decision": decision, "says": said})
    return doc("min-system", "The system version a package asks of the device (SPEC.md § 6.1, Annex A.1). `packing`: "
               "a Switch `RequiredSystemVersion` and the dotted version it reads as (null: none). `cases`: an app, the "
               "device's system version (null when the client cannot read it) and the decision: `ok` (nothing to "
               "say), `warn` (say so before the download; a floor, never refused) or `refusable` (say so; an exact "
               "version, which the client may refuse). `says` is the text of a reference client.",
               packing=reads, cases=out)


def program(platform=None, records=("LNY0", "LNY1", "LNY2"), mod0=0x80, magic=b"NRO0", cut=None):
    """The start of a Switch program: its header, MOD0 at `mod0`, its toolkit's records and, with `platform`, OUN0."""
    head = bytearray(mod0 + 0x1C)
    struct.pack_into("<I", head, 4, mod0)
    head[0x10:0x14], head[mod0:mod0 + 4] = magic, b"MOD0"
    for r in records:
        head += r.encode() + bytes(8)
    if platform is not None:
        head += b"OUN0" + struct.pack("<II", platform, 1)
    head += b"\x1f\x20\x03\xd5" * 4       # code
    return bytes(head[:cut])


def consoles_vectors():
    """The console a package is made for (SPEC.md § 6.1, § 8.2, Annex A.1)."""
    programs = [
        ("libounce, for the first Switch", program(1), "switch1"),
        ("libounce, for Switch 2", program(2), "switch2"),
        ("libnx: no OUN0, so nothing is stated, not switch1", program(), None),
        ("OUN0 without libnx's records before it", program(2, records=()), "switch2"),
        ("MOD0 further in the file", program(2, mod0=0x400), "switch2"),
        ("A number of a later toolkit: not known", program(3), None),
        ("Cut before the record", program(2, cut=0xC0), None),
        ("MOD0's offset beyond what was read", program(2)[:4] + b"\xff\xff\xff\x7f" + program(2)[8:], None),
        ("Not a program", program(2, magic=b"NSO0"), None),
    ]
    heads = [{"name": n, "head": b64(h), "console": client.program_console(h)} for n, h, _ in programs]
    assert [h["console"] for h in heads] == [w for _, _, w in programs]
    checks = [      # (name, the package's consoles, the device's console, what the file states, before, after)
        ("Absent: not known, nothing to say", None, "switch2", None, "unsaid", "unsaid"),
        ("Absent, and the file is for another console", None, "switch1", "switch2", "unsaid", "other"),
        ("One, the device's", ["switch2"], "switch2", "switch2", "listed", "listed"),
        ("One, another", ["switch2"], "switch1", "switch2", "other", "other"),
        ("Both", ["switch1", "switch2"], "switch1", None, "listed", "listed"),
        ("A name the client does not know: another console's", ["switch3"], "switch2", None, "other", "other"),
        ("A name the client does not know beside its own", ["switch2", "switch3"], "switch2", None, "listed", "listed"),
        ("The file says otherwise: the file holds, for the worse", ["switch1"], "switch1", "switch2", "listed", "other"),
        ("The file says otherwise: the file holds, for the better", ["switch1"], "switch2", "switch2", "other", "listed"),
        ("The file states nothing: the field stays", ["switch2"], "switch1", None, "other", "other"),
        ("The client cannot tell its own console", ["switch2"], None, "switch2", "unsaid", "unsaid"),
        ("Not a list: ignored", "switch2", "switch1", None, "unsaid", "unsaid"),
        ("An empty list: ignored", [], "switch1", None, "unsaid", "unsaid"),
    ]
    cases = []
    for name, consoles, device, stated, before, after in checks:
        package = {"format": "nro"} if consoles is None else {"format": "nro", "consoles": consoles}
        got = client.console_check(package, device), client.console_check(package, device, stated)
        assert got == (before, after), (name, got)
        cases.append({"name": name, "package": package, "device": device, "file": stated, "before": before, "after": after})
    one, two = {"sha256": "1" * 64, "consoles": ["switch1"]}, {"sha256": "2" * 64, "consoles": ["switch2"]}
    plain = {"sha256": "0" * 64}
    picks = []
    for name, entry, device in (
            ("Its own package", {"package": one, "console_packages": [two]}, "switch2"),
            ("The first one's own", {"package": one, "console_packages": [two]}, "switch1"),
            ("`package` says nothing: the first Switch takes it, not the other's", {"package": plain, "console_packages": [two]}, "switch1"),
            ("No package for this console: `package`, with a warning", {"package": two}, "switch1"),
            ("The client cannot tell its own console: `package`", {"package": one, "console_packages": [two]}, None)):
        taken = client.pick_for_console(entry, device)
        picks.append({"name": name, "entry": entry, "device": device, "takes": taken["sha256"],
                      "says": client.console_check(taken, device)})
    return doc("consoles", "The console a package is made for (SPEC.md § 6.1, § 8.2, Annex A.1). `programs`: the first "
               "bytes of a Switch program (base64) and the console it states, or null: it states none, and a server then "
               "gives no `consoles` for what the program says (its publisher may, § 8.2). `cases`: a package, the device's console (null when the client cannot tell), what the "
               "file received states (null: nothing) and what the client does `before` the download and `after` it: "
               "`unsaid` (nothing to say), `listed` (made for this console) or `other` (made for another: say so, then "
               "refuse or let the user choose). `picks`: a homebrew, the device's console, the package it takes (its "
               "`sha256`) and what it says of it.", programs=heads, cases=cases, picks=picks)


def server_missing(library, installed, want, formats, satisfies):
    """§ 6.3 as the reference server computes it, on `library` (a list of apps of the Switch)."""
    lib = types.SimpleNamespace(lock=threading.RLock(), apps={a["id"]: {"doc": a} for a in library})
    found = ls.Library.missing(lib, "switch", installed, set(want),
                                                  None if formats is None else set(formats),
                                                  None if satisfies is None else set(satisfies))
    return [e["doc"] for e in found]


def cap_vectors():
    t = [{"system": "PEGI", "rating": "12"}, {"system": "ESRB", "rating": "T"}]
    cases = [
        ("An age cap reads the highest age", t, {"age": 12}),
        ("ESRB T is 13", t, {"age": 13}),
        ("A cap of a system reads that system's rating", t, {"system": "PEGI", "rating": "12"}),
        ("A system the title has no rating of: the highest age", [{"system": "USK", "rating": "16"}], {"system": "PEGI", "rating": "12"}),
        ("Unrated, shown by default", [], {"age": 7}),
        ("Unrated, hidden when asked", [], {"age": 7, "unrated": "hide"}),
        ("A rating the table does not list is unrated", [{"system": "ESRB", "rating": "RP"}], {"age": 7, "unrated": "hide"}),
        ("A system the table does not list is unrated", [{"system": "OFLC", "rating": "M"}], {"age": 18}),
        ("At the cap is not above it", [{"system": "CERO", "rating": "B"}], {"age": 12}),
        ("ACB MA15+", [{"system": "ACB", "rating": "MA15+"}], {"system": "CLASSIND", "rating": "14"}),
        ("GRAC ALL", [{"system": "GRAC", "rating": "ALL"}], {"age": 0}),
    ]
    return doc("rating-caps", "Ratings and rating caps (SPEC.md § 5.6): whether a server hides the title (or the "
               "homebrew) from a token of that cap, and the age it reads.",
               ages=client.RATING_AGES,
               cases=[{"name": n, "ratings": r, "cap": c, "age": client.rating_age(r, c), "hidden": client.above_cap(r, c)}
                      for n, r, c in cases])


# The eight encodings of the points of small order: the identity, and the points of order 2, 4 and 8.
SMALL_ORDER = ["0100000000000000000000000000000000000000000000000000000000000000",
               "ecffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff7f",
               "0000000000000000000000000000000000000000000000000000000000000000",
               "0000000000000000000000000000000000000000000000000000000000000080",
               "26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc05",
               "26e8958fc2b227b045c3f489f2ef98f0d5dfac05d3c63339b13802886d53fc85",
               "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac037a",
               "c7176a703d4dd84fba3c0b760d10670f2a2053fa2c39ccc64ec7fd7792ac03fa"]
L = 2 ** 252 + 27742317777372353535851937790883648493


def ed25519_vectors():
    messages = [f"Frostline Tales {n}" for n in range(16)]
    public = client.ed25519_public(AUTHOR)
    good = client.ed25519_sign(AUTHOR, b"Lantern")
    s = int.from_bytes(good[32:], "little")
    p = 2 ** 255 - 19
    cases = [
        {"name": "A valid signature, for contrast", "public_key": public.hex(), "message": "Lantern",
         "signature": good.hex(), "verifies": True},
        {"name": "S + L: the same S, not reduced (S >= L)", "public_key": public.hex(), "message": "Lantern",
         "signature": good[:32].hex() + (s + L).to_bytes(32, "little").hex(), "verifies": False},
        {"name": "A key whose y is p (not canonical)", "public_key": p.to_bytes(32, "little").hex(),
         "message": "Lantern", "signature": good.hex(), "verifies": False},
        {"name": "A key whose y is p + 1, the identity not canonical", "public_key": (p + 1).to_bytes(32, "little").hex(),
         "message": "Lantern", "signature": bytes(64).hex(), "verifies": False},
        {"name": "The identity with its sign bit set (x = 0, not canonical)",
         "public_key": "0100000000000000000000000000000000000000000000000000000000000080",
         "message": "Lantern", "signature": bytes(64).hex(), "verifies": False},
        {"name": "A real key, R of small order, S = 0", "public_key": public.hex(), "message": "Lea",
         "signature": SMALL_ORDER[4] + "00" * 32, "verifies": False},
    ]
    for c in cases:
        got = client.ed25519_verify(bytes.fromhex(c["public_key"]), c["message"].encode(), bytes.fromhex(c["signature"]))
        assert got == c["verifies"], c["name"]
    return doc("ed25519-refused", "Ed25519 signatures a verifier MUST refuse whatever the verification equation says "
               "(SPEC.md § 8.4, § 5.4): every pair of the small-order encodings below as the key and as R, with S = 0, "
               "over each message, never verifies (the cofactorless equation alone accepts about one message in 8); "
               "then single cases, a valid one for contrast. Keys, R and signatures in hex; messages as UTF-8.",
               small_order=SMALL_ORDER, messages=messages, small_order_pairs_verify=False, cases=cases)


def pattern(size):
    """The bytes of a vector's archive given by its size: byte i is i % 251."""
    return bytes(i % 251 for i in range(size))


def chunk_tags(data, size):
    """The 16-byte tag of each chunk of an encrypted backup of an archive of `size` bytes, hex."""
    tags, pos = [], e2e.HEADER
    for i in range(max(1, -(-size // e2e.CHUNK))):
        pos += min(e2e.CHUNK, size - i * e2e.CHUNK) + e2e.TAG
        tags.append(data[pos - e2e.TAG:pos].hex())
    return tags


def e2e_vectors():
    keys = [hashlib.sha256(b"Lea's fictional save key").digest(), bytes(range(32))]
    file_key, wrap_nonce = hashlib.sha256(b"a fictional file key").digest(), bytes(range(100, 124))
    primitives = {
        "hkdf_sha256": [{"ikm": keys[0].hex(), "salt": "", "info": "lantern-save-e2e-1 key id", "length": 8,
                         "okm": e2e.hkdf_sha256(keys[0], b"lantern-save-e2e-1 key id", 8).hex()}],
        "hchacha20": [{"key": keys[1].hex(), "nonce": bytes(range(16)).hex(),
                       "subkey": e2e.hchacha20(keys[1], bytes(range(16))).hex()}],
        "xchacha20poly1305": [
            {"key": keys[1].hex(), "nonce": wrap_nonce.hex(), "aad": "4c616e7465726e", "plaintext": b"Frostline".hex(),
             "sealed": e2e.xchacha20poly1305_seal(keys[1], wrap_nonce, b"Frostline", b"Lantern").hex()},
            {"key": file_key.hex(), "nonce": e2e.chunk_nonce(0, True).hex(), "aad": "", "plaintext": "",
             "sealed": e2e.xchacha20poly1305_seal(file_key, e2e.chunk_nonce(0, True), b"").hex()}]}
    key_docs = [{"save_key": k.hex(), "key_id": e2e.key_id(k), "wrapping_key": e2e.wrapping_key(k).hex(),
                 "phrase": e2e.phrase(k), "qr": e2e.qr_text(k)} for k in keys]
    empty_zip = b"PK\x05\x06" + bytes(18)
    cases = [("An empty zip: one chunk", empty_zip), ("An empty archive: one empty chunk", b""),
             ("Exactly one chunk of 65,536 bytes", pattern(65536)), ("Two chunks: 65,536 and 100 bytes", pattern(65636))]
    backups = []
    for name, archive in cases:
        data = e2e.encrypt(keys[0], archive, file_key, wrap_nonce)
        assert e2e.decrypt(keys[0], data) == archive and len(data) == e2e.encrypted_size(len(archive))
        case = {"name": name, "save_key": keys[0].hex(), "file_key": file_key.hex(), "wrap_nonce": wrap_nonce.hex(),
                "archive": archive.hex() if len(archive) <= 64 else {"size": len(archive), "byte_i": "i % 251"},
                "header": data[:e2e.HEADER].hex(), "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "chunk_tags": chunk_tags(data, len(archive))}
        if len(data) <= 256:
            case["encrypted"] = data.hex()
        backups.append(case)
    small = e2e.encrypt(keys[0], empty_zip, file_key, wrap_nonce)
    two = e2e.encrypt(keys[0], pattern(65636), file_key, wrap_nonce)

    def flip(data, at):
        return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:]

    refused = [
        ("A byte of the chunk changed", cases[0][0], "flip bit 0 of byte 90", flip(small, 90), keys[0]),
        ("A byte of the tag changed", cases[0][0], "flip bit 0 of the last byte", flip(small, len(small) - 1), keys[0]),
        ("The key id changed", cases[0][0], "flip bit 0 of byte 8", flip(small, 8), keys[0]),
        ("The wrapped file key changed", cases[0][0], "flip bit 0 of byte 40", flip(small, 40), keys[0]),
        ("Another save key", cases[0][0], "read with the second key", small, keys[1]),
        ("The last chunk cut short", cases[3][0], "drop the last byte", two[:-1], keys[0]),
        ("The last chunk dropped", cases[3][0], "keep the first 88 + 65552 bytes", two[:e2e.HEADER + e2e.CHUNK + e2e.TAG],
         keys[0]),
        ("Bytes after the last chunk", cases[0][0], "append 16 zero bytes", small + bytes(16), keys[0]),
        ("Chunks swapped", cases[3][0], "swap the two chunks",
         two[:e2e.HEADER] + two[e2e.HEADER + e2e.CHUNK + e2e.TAG:] + two[e2e.HEADER:e2e.HEADER + e2e.CHUNK + e2e.TAG], keys[0]),
        ("Not an encrypted backup", None, "a zip in clear", empty_zip, keys[0]),
    ]
    refused_docs = []
    for name, of, operation, data, key in refused:
        try:
            e2e.decrypt(key, data)
            raise AssertionError(name)
        except e2e.Refused:
            pass
        refused_docs.append({"name": name, "backup": of, "operation": operation, "save_key": key.hex(),
                             "sha256": hashlib.sha256(data).hexdigest(), "opens": False})
    good = key_docs[0]["phrase"]
    phrases = [("As shown", good, True), ("Lower case, spaces for dashes", good.lower().replace("-", " "), True),
               ("One symbol changed", ("3" if good[0] != "3" else "4") + good[1:], False),
               ("A symbol missing", good[:-1], False), ("An O, outside the alphabet", "O" + good[1:], False)]
    phrase_docs = []
    for name, text, ok in phrases:
        try:
            got = e2e.key_from_phrase(text) == keys[0]
        except e2e.Refused:
            got = False
        assert got == ok, name
        phrase_docs.append({"name": name, "phrase": text, "accepted": ok})
    return doc("encrypted-saves", "End-to-end encrypted backups, scheme lantern-save-e2e-1 (SPEC.md § 9.4): the "
               "primitives (HKDF-SHA-256, HChaCha20, XChaCha20-Poly1305), save keys with their id, wrapping key, "
               "recovery phrase and QR text, backups made with the file key and wrap nonce given (archive bytes in "
               "hex, or of the size given, byte i being i % 251), each chunk's tag, then backups a reader refuses "
               "(an operation on a backup above) and phrases. Fictional keys; hex.",
               chunk=e2e.CHUNK, header=e2e.HEADER, primitives=primitives, keys=key_docs, backups=backups,
               refused=refused_docs, phrases=phrase_docs)


def lineage_vectors():
    key = hashlib.sha256(b"Lea's fictional save key").digest()
    file_key, wrap_nonce = hashlib.sha256(b"a fictional file key of a block").digest(), bytes(range(200, 224))
    title = "0100ABCD00010000"
    entry = {"platform": "switch", "title_id": title, "sha256": hashlib.sha256(b"a fictional backup").hexdigest(),
             "parents": ["s_03"]}
    files = {"progress.dat": b"chapter 4", "slots/1.sav": b"Frostline " * 8, "slots/10.sav": b"",
             "Options.ini": b"lang=fr\n"}
    contents = [{"name": name, "files": {p: d.hex() for p, d in of.items()}, "content_sha256": e2e.content_sha256(of)}
                for name, of in (("A save without a file", {}), ("Paths in byte order, one file empty", files))]
    block = {"schema": 1, "sha256": entry["sha256"], "parents": ["s_03"], "person": "5f0c9a1e7b3d4c2a8e6f1b9d0a4c7e35",
             "name": "Lea", "content_sha256": contents[1]["content_sha256"]}

    def sealed_of(doc_, title_id=title):
        raw = json.dumps(doc_, separators=(",", ":")).encode()
        return raw, e2e.seal(key, "switch", title_id, raw, file_key, wrap_nonce)

    raw, sealed = sealed_of(block)
    assert e2e.read_block(key, entry, sealed) == block
    refused = []
    for name, of, data in (
            ("Of another title", entry, sealed_of(block, "0100EFEF00020000")[1]),
            ("Of another backup", {**entry, "sha256": "0" * 64}, sealed),
            ("The server changed the line", {**entry, "parents": ["s_02"]}, sealed),
            ("A byte changed", entry, sealed[:-1] + bytes([sealed[-1] ^ 1])),
            ("A higher schema", entry, sealed_of({**block, "schema": 2})[1])):
        assert e2e.read_block(key, of, data) is None, name
        refused.append({"name": name, "entry": of, "sealed": b64(data)})

    a, b = "9b1e4c07d2a85f36e0b7c1d94a6f2e58", "c04d8a1f6e3b297d5a0c8f4b1e7d2a96"
    copies = []
    for name, extra, expected in (
            ("A copy and the one it was made from", {"copy": a, "copy_parents": [b]}, (a, [b])),
            ("A field added later is ignored", {"copy": a, "copy_parents": [], "later": 1}, (a, [])),
            ("An identifier of another form is absent", {"copy": a.upper(), "copy_parents": [b]}, (None, [b])),
            ("A line of another form is absent", {"copy": a, "copy_parents": [b, 7]}, (a, None))):
        said, data = sealed_of({**block, **extra})
        assert e2e.copy_of(e2e.read_block(key, entry, data)) == expected, name
        copies.append({"name": name, "block": said.decode(), "sealed": b64(data),
                       "copy": expected[0], "copy_parents": expected[1]})

    def line(*pairs):
        return [{"save_id": i, **({} if p is None else {"parents": p})} for i, p in pairs]

    cases = []
    for name, entries, base, expected in (
            ("The head is the base", line(("s_2", ["s_1"]), ("s_1", [])), "s_2", ["same", "s_2"]),
            ("One newer backup, made from the base", line(("s_3", ["s_2"]), ("s_2", ["s_1"]), ("s_1", [])), "s_1",
             ["newer", "s_3"]),
            ("Two consoles went on from the same place", line(("s_3", ["s_1"]), ("s_2", ["s_1"]), ("s_1", [])), "s_2",
             ["ask", ["s_3", "s_2"]]),
            ("A choice settled: the backup after it names both", line(("s_4", ["s_3", "s_2"]), ("s_3", ["s_1"]),
                                                                      ("s_2", ["s_1"]), ("s_1", [])), "s_2",
             ["newer", "s_4"]),
            ("A console whose save was never seen", line(("s_2", ["s_1"]), ("s_1", [])), None, ["ask", ["s_2"]]),
            ("A link of the line was dropped", line(("s_5", ["s_4"]), ("s_1", [])), "s_1", ["ask", ["s_5", "s_1"]]),
            ("A backup of a client that says nothing of its line", line(("s_2", None), ("s_1", [])), "s_1",
             ["ask", ["s_2", "s_1"]])):
        got = e2e.conclude(entries, base)
        assert list(got) == expected, (name, got)
        cases.append({"name": name, "backups": entries, "base": base, "concludes": expected[0],
                      "of": expected[1]})
    return doc("save-lineage", "Saves between consoles (SPEC.md § 9.6). contents: the digest of a save's files "
               "(bytes in hex). sealed: a block of scheme lantern-save-seal-1 made with the key, file key and wrap "
               "nonce given, for the entry given; refused: blocks a reader ignores for the entry given (Base64). "
               "cases: what a client concludes of one person's backups, newest first, given its base: same, newer "
               "(of: the newer save_id) or ask (of: the heads). copies: blocks for sealed.entry, under the same keys, "
               "and the copy and copy_parents a reader takes from each, null when absent. Fictional keys and names.",
               save_key=key.hex(), contents=contents,
               sealed={"entry": entry, "block": raw.decode(), "file_key": file_key.hex(),
                       "wrap_nonce": wrap_nonce.hex(), "sealed": b64(sealed)},
               refused=refused, cases=cases, copies=copies)


def app_backup_vectors():
    key, other = hashlib.sha256(b"Lea's fictional save key").digest(), bytes(range(32))
    file_key, wrap_nonce = hashlib.sha256(b"a fictional file key of an app").digest(), bytes(range(150, 174))
    ids = ["org.example.frostline", "org.example.frostline-notes"]
    wraps = [{"save_key": k.hex(), "key_id": e2e.key_id(k), "homebrew": h, "info": f"lantern-app-e2e-1 wrap {h}",
              "wrapping_key": e2e.wrapping_key(k, h).hex()} for k in (key, other) for h in ids]
    small = b'{"schema":1,"made":"2026-12-22T19:30:00Z","console":"Living room Switch","entries":[]}'
    cases = [("A small document: one chunk", small), ("Nothing: one empty chunk, 104 bytes", b""),
             ("Two chunks: 65,536 and 100 bytes", pattern(65636))]
    backups = []
    for name, content in cases:
        data = e2e.encrypt(key, content, file_key, wrap_nonce, ids[0])
        assert e2e.decrypt(key, data, ids[0]) == content and len(data) == e2e.encrypted_size(len(content))
        case = {"name": name, "homebrew": ids[0], "save_key": key.hex(), "file_key": file_key.hex(),
                "wrap_nonce": wrap_nonce.hex(),
                "content": content.hex() if len(content) <= 256 else {"size": len(content), "byte_i": "i % 251"},
                "header": data[:e2e.HEADER].hex(), "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "chunk_tags": chunk_tags(data, len(content))}
        if len(data) <= 256:
            case["encrypted"] = data.hex()
        backups.append(case)
    good = e2e.encrypt(key, small, file_key, wrap_nonce, ids[0])
    save = e2e.encrypt(key, small, file_key, wrap_nonce)
    refused = [
        ("Another homebrew's backup", "read as org.example.frostline-notes's", good, key, ids[1]),
        ("A save's backup (§ 9.4) given for the app's", "the same content, sealed as lantern-save-e2e-1", save, key, ids[0]),
        ("A save's backup under the app's first bytes", "the same, its bytes 0-7 replaced by LTNAPP01",
         e2e.APP_MAGIC + save[8:], key, ids[0]),
        ("Another save key", "read with the second key", good, other, ids[0]),
        ("A byte of the wrapped file key changed", "flip bit 0 of byte 40",
         good[:40] + bytes([good[40] ^ 1]) + good[41:], key, ids[0]),
        ("A byte of the chunk changed", "flip bit 0 of byte 90", good[:90] + bytes([good[90] ^ 1]) + good[91:], key,
         ids[0]),
        ("Cut short", "drop the last byte", good[:-1], key, ids[0]),
        ("In clear", "the content itself", small, key, ids[0]),
    ]
    refused_docs = []
    for name, operation, data, k, homebrew in refused:
        try:
            e2e.decrypt(k, data, homebrew)
            raise AssertionError(name)
        except e2e.Refused:
            pass
        refused_docs.append({"name": name, "operation": operation, "save_key": k.hex(), "homebrew": homebrew,
                             "data": data.hex(), "opens": False})
    try:        # and the other way: an app's backup is no save's
        e2e.decrypt(key, good)
        raise AssertionError("an app's backup opened as a save's")
    except e2e.Refused:
        pass
    two = e2e.encrypt(key, pattern(65636), file_key, wrap_nonce, ids[0])
    one = len(two) - (100 + e2e.TAG)        # the header and the first chunk alone
    partial = []
    for name, size, read, data in [
            ("The last chunk alone", len(two), [1], two), ("Both chunks", len(two), [0, 1], two),
            ("The last chunk not read", len(two), [0], two), ("Said shorter, at a chunk's end", one, [0], two),
            ("Said longer", len(two) + 20, [1], two + bytes(20)),
            ("A chunk given for another", len(two), [0, 1],
             two[:e2e.HEADER] + two[-(100 + e2e.TAG):].ljust(one - e2e.HEADER, b"\0") + two[one:])]:
        chunks = {i: data[slice(*(lambda a, b: (a, b + 1))(*e2e.chunk_range(size, i)))] for i in read}
        try:
            opened = e2e.open_chunks(key, data[:e2e.HEADER], size, chunks, ids[0])
        except e2e.Refused:
            opened = None
        assert (opened is not None) == (name in ("The last chunk alone", "Both chunks")), name
        case = {"name": name, "backup": "Two chunks: 65,536 and 100 bytes", "size": size,
                "ranges": {str(i): list(e2e.chunk_range(size, i)) for i in read}, "opens": opened is not None}
        if opened is not None:
            case["sha256"] = {str(i): hashlib.sha256(piece).hexdigest() for i, piece in opened.items()}
        partial.append(case)
    return doc("app-backups", "An app's own backups, scheme lantern-app-e2e-1 (SPEC.md § 9.5): the wrapping key each "
               "homebrew's id gives (HKDF-SHA-256, empty salt, 32 bytes), with the key id, which is § 9.4's; backups "
               "made with the file key and wrap nonce given (content in hex, or of the size given, byte i being i % "
               "251), each chunk's tag; then bytes a reader refuses, made from the first backup by the operation said. "
               "The primitives, the recovery phrases and the QR texts are those of encrypted-saves.json. Fictional "
               "keys; hex. partial: a backup read in part (the header and the chunks of the ranges given, first and "
               "last byte, size being what the entry says), and whether it opens, with each chunk's SHA-256; a case "
               "that does not open is, said shorter or longer, the same file, or, for a chunk given for another, has "
               "the last chunk's bytes at the first's place, padded with zeros.", magic=e2e.APP_MAGIC.decode(),
               chunk=e2e.CHUNK, header=e2e.HEADER, wrapping=wraps, backups=backups, refused=refused_docs,
               partial=partial)


GRANT_SEED = hashlib.sha256(b"Lantern vectors' fictional grant key").digest()
GRANT_UID = "6f1c2a8e-4b7d-4e2a-9c31-8d5e2f0a7b14"


def group_vectors():
    key, other = hashlib.sha256(b"Lea's fictional save key").digest(), bytes(range(32))
    homebrew, device, nonce = "org.example.frostline", "d_4kP9", bytes(range(24))
    keys = [{"save_key": k.hex(), "key_id": e2e.key_id(k), "homebrew": h, "info": f"lantern-group-e2e-1 wrap {h}",
             "group_key": e2e.group_key(k, h).hex()} for k in (key, other) for h in (homebrew, homebrew + "-notes")]
    texts_ = [("A presence", "presence", 1799000120, b'{"schema":1,"member":"5a0c3e11","every":60}'),
              ("A document", "state", 1799000121,
               b'{"schema":1,"member":"5a0c3e11","doc":{"schema":1,"local_date":"2026-12-22","used_min":42}}'),
              ("A document withdrawn", "people", 1799000122, b'{"schema":1,"member":"5a0c3e11","doc":null}')]
    sealed = []
    for what, name, seq, text_ in texts_:
        data = e2e.group_seal(key, text_, nonce, homebrew, device, name, seq)
        assert e2e.group_open(key, data, homebrew, device, name, seq) == text_
        sealed.append({"name": what, "save_key": key.hex(), "homebrew": homebrew, "device_id": device,
                       "document": name, "seq": seq, "nonce": nonce.hex(), "plaintext": text_.decode(),
                       "sealed": b64(data)})
    good = e2e.group_seal(key, texts_[1][3], nonce, homebrew, device, "state", 1799000121)
    refused = []
    for what, k, data, h, d, name, seq in [
            ("Given for another device", key, good, homebrew, "d_9xQ2", "state", 1799000121),
            ("Given for another name", key, good, homebrew, device, "presence", 1799000121),
            ("Given for a later turn", key, good, homebrew, device, "state", 1799000122),
            ("Given for another homebrew", key, good, homebrew + "-notes", device, "state", 1799000121),
            ("Another save key", other, good, homebrew, device, "state", 1799000121),
            ("A byte changed", key, good[:50] + bytes([good[50] ^ 1]) + good[51:], homebrew, device, "state", 1799000121),
            ("Cut short", key, good[:-1], homebrew, device, "state", 1799000121),
            ("In clear", key, texts_[1][3], homebrew, device, "state", 1799000121)]:
        try:
            e2e.group_open(k, data, h, d, name, seq)
            raise AssertionError(what)
        except e2e.Refused:
            pass
        refused.append({"name": what, "save_key": k.hex(), "homebrew": h, "device_id": d, "document": name,
                        "seq": seq, "sealed": b64(data), "opens": False})
    takes = [{"name": n, "highest": h, "seq": q, "takes": client.group_takes(h, q)} for n, h, q in [
        ("The first", None, 1799000120), ("A later one", 1799000120, 1799000121),
        ("The same again", 1799000120, 1799000120), ("An older one given again", 1799000120, 1799000001)]]
    seqs = [{"name": n, "last": last, "now": now, "seq": client.group_next_seq(last, now)} for n, last, now in [
        ("No record", None, 1799000000), ("A clock ahead of the record", 1799000000, 1799000060),
        ("A clock set back", 1799000060, 1798000000), ("Twice in a second", 1799000060, 1799000060)]]
    aways = [{"name": n, "every": e, "quiet": q, "away": client.group_away(e, q)} for n, e, q in [
        ("In use, just seen", 60, 70), ("In use, three turns missed", 60, 180), ("At rest, one turn missed", 300, 600),
        ("At rest, three turns missed", 300, 900), ("Never under 180 seconds", 30, 179),
        ("Only a first exchange so far, whatever it gave", 60, None)]]
    resends = [{"name": n, "sent": s, "listed": x, "again": client.group_resends(s, x)} for n, s, x in [
        ("All kept", {"presence": 1799000120}, {"presence": 1799000120}),
        ("Lost by the server", {"day": 1799000000, "presence": 1799000120}, {"presence": 1799000120}),
        ("An older one kept", {"presence": 1799000120}, {"presence": 1799000060})]]
    answers = []
    for n, status, code, took, offered in [
            ("Taken", 200, None, True, None), ("No network", None, None, True, None),
            ("Suspended", 403, "account_frozen", True, None), ("A scope withdrawn", 403, "forbidden", True, None),
            ("Closed to new ones", 403, "forbidden", False, None), ("Access revoked", 401, "unauthorized", True, None),
            ("A wrong clock", 401, "signature_expired", True, None), ("Too often", 429, "slow_down", True, None),
            ("Maintenance", 503, "maintenance", True, None), ("Turned off", 200, None, True, 0)]:
        answers.append({"name": n, "status": status, "code": code, "took_part": took, "offered": offered,
                        "is": client.group_answer(status, code, took, offered)})
    members = [{"name": n, "confirmed": c, "devices": d, "own": "5a0c3e11", "member": m, "device_id": i,
                "does": client.group_member(c, d, "5a0c3e11", m, i)} for n, c, d, m, i in [
        ("A confirmed member", ["9b1f0c22"], {}, "9b1f0c22", "d_9xQ2"),
        ("From its own device", ["9b1f0c22"], {"9b1f0c22": "d_9xQ2"}, "9b1f0c22", "d_9xQ2"),
        ("From another device", ["9b1f0c22"], {"9b1f0c22": "d_9xQ2"}, "9b1f0c22", "d_7777"),
        ("Not confirmed", [], {}, "9b1f0c22", "d_9xQ2"),
        ("The reader's own member", ["5a0c3e11"], {}, "5a0c3e11", "d_9xQ2")]]
    minutes = [{"name": n, "taken": t, "told": told, "keeps": client.group_minutes(t, told)} for n, t, told in [
        ("Two channels, one behind", None, [40, 42]), ("An older one given again", 42, [30]),
        ("Never added", 42, [42, 42]), ("Nothing said", None, [None])]]
    return doc("groups", "One account's devices together (SPEC.md § 28). keys: the group key of a save key and a "
               "homebrew (HKDF-SHA-256, empty salt, 32 bytes), with the key id, which is § 9.4's. sealed: "
               "lantern-group-e2e-1 with the nonce given; refused: what does not open where it is said to be from. "
               "takes and seqs: the turns (L-28-21, L-28-22); aways: a member whose presence has been quiet "
               "(L-28-24), null when none higher came since the reader started; resends: what a sender sends again (L-28-40); answers: what an answer is to a client (L-28-33, L-28-34); members: whose document it "
               "applies (L-28-26 to L-28-28); minutes: a day's count of one member (L-28-31). Fictional keys; hex.",
               keys=keys, sealed=sealed, refused=refused, takes=takes, seqs=seqs, aways=aways, resends=resends, answers=answers,
               members=members, minutes=minutes)


def grant_vectors():
    public = server_ed25519.public_key(GRANT_SEED)
    sha, size, exp = "3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817", 734003200, CREATED + 600
    grant = ls.make_grant(GRANT_SEED, GRANT_UID, sha, size, exp)
    signature = grant.split(".")[1]
    forged = client.b64url(ls.grant_payload(GRANT_UID, sha, size + 1, exp)) + "." + signature
    other = ls.make_grant(bytes(32), GRANT_UID, sha, size, exp)
    keys = {GRANT_UID: public}
    cases = [("Valid, before exp", grant, sha, CREATED, keys, True),
             ("Expired", grant, sha, exp + 1, keys, False),
             ("For another file than the path's", grant, "0" * 64, CREATED, keys, False),
             ("The payload changed (size), the signature kept", forged, sha, CREATED, keys, False),
             ("Signed by another key", other, sha, CREATED, keys, False),
             ("A server the peer did not pair with", grant, sha, CREATED, {"00000000-0000-4000-8000-000000000000": public},
              False),
             ("Not a grant", "not-a-grant", sha, CREATED, keys, False)]
    out = []
    for name, g, path_sha, now, known, ok in cases:
        doc_ = ls.read_grant(g, known, now)
        got = doc_ is not None and doc_["sha256"] == path_sha
        assert got == ok, name
        out.append({"name": name, "grant": g, "path_sha256": path_sha, "peer_time": now,
                    "servers": {u: b64(k) for u, k in known.items()}, "serves": ok})
    return doc("grants", "Grants (SPEC.md § 19.3) and what a peer decides of each (§ 19.4): a grant is the base64url "
               "payload, a dot, and the base64url Ed25519 signature of the payload's bytes by the server's grant key.",
               key={"seed": GRANT_SEED.hex(), "public_key": b64(public)},
               payload=ls.grant_payload(GRANT_UID, sha, size, exp).decode(), grant=grant, cases=out)


def sync_vectors():
    server_now = "2026-10-30T09:30:00.000Z"
    now = ls.datetime.fromisoformat("2026-10-30T09:30:00+00:00")
    wish = {"platform": "switch", "title_id": "0100ABCD00010000"}
    noted = {**wish, "note": "For the holidays"}
    cases = [
        ("Nothing kept: the item sent is kept", None, {"value": wish, "updated": "2026-10-30T09:00:00.000Z"}),
        ("A later updated wins", {"value": wish, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": noted, "updated": "2026-10-30T09:00:00.001Z"}),
        ("An earlier updated loses", {"value": noted, "updated": "2026-10-30T09:10:00.000Z"},
         {"value": wish, "updated": "2026-10-30T09:05:00.000Z"}),
        ("The same updated: a deletion wins", {"value": wish, "updated": "2026-10-30T09:00:00.000Z"},
         {"deleted": True, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same updated: a value loses to the deletion kept", {"deleted": True, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": wish, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same updated: the greater canonical JSON wins", {"value": wish, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": noted, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same updated: the smaller canonical JSON loses", {"value": noted, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": wish, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same item again: nothing changes", {"value": wish, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": wish, "updated": "2026-10-30T09:00:00.000Z"}),
        ("A time without milliseconds reads as .000", {"value": wish, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": noted, "updated": "2026-10-30T09:00:01Z"}),
        ("An updated an hour ahead is the server's time", {"value": wish, "updated": "2026-10-30T09:29:00.000Z"},
         {"value": noted, "updated": "2026-10-30T10:30:00.000Z"}),
        # Numbers in canonical JSON (SPEC.md § 2.3): 1.0 and 1 are the same; then compared as bytes, 1e+21 is
        # greater than 100000000000000000000 and 0.5 than 0.25.
        ("The same updated: 1.0 and 1 are the same canonical JSON, and the server keeps its own",
         {"value": {**wish, "x-example-priority": 1}, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": {**wish, "x-example-priority": 1.0}, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same updated: 0.5 is written 0.5, greater than 0.25",
         {"value": {**wish, "x-example-priority": 0.25}, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": {**wish, "x-example-priority": 0.5}, "updated": "2026-10-30T09:00:00.000Z"}),
        ("The same updated: 1e21 is written 1e+21, greater than 1e20, written 100000000000000000000",
         {"value": {**wish, "x-example-priority": 1e21}, "updated": "2026-10-30T09:00:00.000Z"},
         {"value": {**wish, "x-example-priority": 1e20}, "updated": "2026-10-30T09:00:00.000Z"}),
    ]
    out = []
    for name, have, sent in cases:
        sent_n = dict(sent, key="switch/0100ABCD00010000")
        sent_n["updated"] = ls.sync_time(sent["updated"], now, SKEW)
        have_n = dict(have, key="switch/0100ABCD00010000") if have else None
        wins = ls.sync_wins(sent_n, have_n)
        kept = {k: v for k, v in (sent_n if wins else have_n).items() if k != "key"}
        case = {"name": name, "have": have, "sent": sent, "replaced": wins, "kept": kept}
        if have and "value" in have and "value" in sent:
            case["canonical"] = {"have": ls.canonical(have["value"]).decode(), "sent": ls.canonical(sent["value"]).decode()}
            assert case["canonical"]["have"] == client.canonical(have["value"]).decode()
            assert case["canonical"]["sent"] == client.canonical(sent["value"]).decode()
        out.append(case)
    return doc("sync-merge", "Sync's merge rule (SPEC.md § 20.4), item by item: the item a server keeps of the one "
               "it has (have) and the one sent, at the server's time below, with auth.skew 300 seconds; replaced "
               "says whether the item sent is the one kept (and takes the next rev). canonical gives both values' "
               "canonical JSON (SPEC.md § 2.3): a reader keeps the numbers of a value as the JSON writes them "
               "(1.0, 1e+21), and canonicalizes them as ECMAScript writes numbers.",
               server_time=server_now, skew=SKEW, cases=out)


def canonical_vectors():
    """Values, as JSON text (so that 1.0 stays 1.0), and their canonical JSON (SPEC.md § 2.3, RFC 8785)."""
    texts = [
        ("Members sorted, no space", '{ "title_id": "0100ABCD00010000", "platform": "switch" }'),
        ("Integers as they are; 1.0 is 1, -0.0 is 0", '{"a": 1.0, "b": -0.0, "c": 9007199254740991, "d": -42}'),
        ("Fractions in their shortest form", '{"a": 0.5, "b": 0.1, "c": 4.50, "d": 333333333.33333329}'),
        ("Exponents: 1e21 and above, below 1e-6", '{"a": 1e21, "b": 1E20, "c": 1e-7, "d": 0.000001, "e": 1.5e300, '
                                                  '"f": 5e-324}'),
        ("Strings: only what JSON must escape is escaped",
         '{"note": "Lea\\u0027s \\"save\\" \\u00e9t\\u00e9 \\t\\u0001 \\u2028 \\/ \\ud83c\\udfae"}'),
        ("Members by UTF-16 code units, not code points", '{"\\uffff": 1, "\\ud83c\\udfae": 2, "z": 3, "Z": 4, "\\u00e9": 5}'),
        ("Arrays keep their order; literals", '[3, 1, 2, true, false, null, {}, []]'),
    ]
    cases = []
    for name, value_text in texts:
        value = json.loads(value_text)
        canonical = client.canonical(value)
        assert canonical == cdc.canonical(value), name
        cases.append({"name": name, "json": value_text, "canonical": canonical.decode(),
                      "sha256": hashlib.sha256(canonical).hexdigest()})
    return doc("canonical-json", "Canonical JSON (SPEC.md § 2.3): RFC 8785's JSON Canonicalization Scheme. Each json "
               "is a value as a document holds it (read it with a JSON reader that keeps 1.0 a number of its own); "
               "canonical is the value's canonical JSON, and sha256 the SHA-256 of its UTF-8 bytes.", cases=cases)


def stream(seed, size):
    """The bytes of a vector's file: SHA-256(seed ‖ i, 8 bytes big-endian) for i = 0, 1, …, cut to `size`."""
    out = bytearray()
    i = 0
    while len(out) < size:
        out += hashlib.sha256(seed.encode() + i.to_bytes(8, "big")).digest()
        i += 1
    return bytes(out[:size])


def source_vectors():
    sha, spki, other = "3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817", "4a" * 32, "5b" * 32
    path = f"/lantern/v1/blobs/sha256/{sha}"
    north, near = f"https://north.example.org{path}", f"http://192.168.1.30:47117{path}"
    entries = [
        ("None given", None, []),
        ("An empty list", [], []),
        ("Not a list: as none", {"url": north}, []),
        ("Two, in the order to try them", [{"url": north, "spki": spki}, {"url": near}], [0, 1]),
        ("Plain HTTP at a name: skipped, the next one kept", [{"url": f"http://north.example.org{path}"}, {"url": north}], [1]),
        ("Plain HTTP at a public address", [{"url": f"http://203.0.113.9{path}"}], []),
        ("Plain HTTP on private networks, IPv6 included", [{"url": f"http://10.0.0.5{path}"}, {"url": f"http://[fd00::5]{path}"}],
         [0, 1]),
        ("Not an HTTP address, or no address", [{"url": f"ftp://north.example.org{path}"}, {"url": path}, {"spki": spki}, 7], []),
        ("An spki in upper case: skipped, not read as one without", [{"url": north, "spki": spki.upper()}], []),
        ("An spki that is null, too short or not a text", [{"url": north, "spki": x} for x in (None, spki[:16], 4)], []),
        ("An spki over plain HTTP, which has no certificate", [{"url": near, "spki": spki}], []),
        ("A field this text does not know: ignored", [{"url": north, "region": "north"}], [0]),
        ("How busy each is: the order stays the server's", [{"url": north, "load": "high"}, {"url": near, "load": "low"}], [0, 1]),
        ("A load this text does not know: as none, the source kept", [{"url": north, "load": "idle"}, {"url": near, "load": 3}],
         [0, 1]),
        ("More than 8: the first 8", [{"url": near}] * 9, list(range(8))),
    ]
    def kept_as(given, kept):
        return [{k: given[i][k] for k in ("url", "spki", "load") if k in given[i]
                 and (k != "load" or given[i][k] in ("low", "medium", "high"))} for i in kept]
    lists = []
    for name, given, kept in entries:
        assert client.usable_sources(given) == kept_as(given, kept), name
        lists.append({"name": name, **({} if given is None else {"sources": given}), "usable": kept})
    connections = [
        ("The spki given, a certificate no authority vouches for", {"url": north, "spki": spki}, spki, False, True),
        ("The spki given, expired or for another name: its key is what counts", {"url": north, "spki": spki}, spki, False, True),
        ("Another key, though an authority vouches for it", {"url": north, "spki": spki}, other, True, False),
        ("No spki, an authority vouches for it", {"url": north}, other, True, True),
        ("No spki, no authority: never asked about", {"url": north}, other, False, False),
        ("Plain HTTP on a private network: the server named it", {"url": near}, None, False, True),
    ]
    trusted = []
    for name, source, presented, vouched, sends in connections:
        assert client.source_trusted(source, presented, vouched) == sends, name
        trusted.append({"name": name, "source": source, "certificate_spki": presented, "ca_store_accepts": vouched,
                        "sends_grant": sends})
    answers = [
        ("The bytes asked for, whole or a range, which match", 200, True, "keep"), ("A range, which matches", 206, True, "keep"),
        ("Other bytes than the SHA-256 says", 206, False, "drop"),
        ("The whole file, which does not match", 200, False, "drop"),
        ("Forbidden: the grant may have expired", 403, None, "grant"),
        ("It does not hold the file, or no longer: no lie, it may serve another", 404, None, "next"), ("It asks to wait", 429, None, "next"),
        ("A redirect, never followed", 302, None, "next"), ("A redirect that keeps the method", 307, None, "next"),
        ("It fails", 500, None, "next"), ("It does not answer, or stops", None, None, "next"),
    ]
    after = []
    for name, status, intact, does in answers:
        assert client.after_source(status, intact) == does, name
        after.append({"name": name, "status": status, "matches": intact, "then": does})
    choices = [
        ("The first, when they do as well", [None, None, None], [40, 45, 38], 0),
        ("Another a little faster: the server's order holds", ["low", "low"], [40, 79], 0),
        ("Another twice as fast", ["low", "low"], [40, 80], 1),
        ("Two that are: the fastest", ["medium", "medium", "low"], [10, 30, 50], 2),
        ("Two as fast as each other: the first of them", [None, None, None], [10, 30, 30], 1),
        ("One much faster, but under a high load: left to those it was given to", ["low", "high"], [10, 90], 0),
        ("The fastest under a high load, another twice as fast", ["low", "high", "medium"], [10, 90, 25], 2),
        ("The first under a high load, and no other twice as fast: the server knew", ["high", "low"], [40, 50], 0),
        ("The first failed: the next one that answers", ["low", "low", "low"], [None, 20, 30], 1),
        ("The first failed, the next under a high load", ["low", "high", "low"], [None, 20, 30], 1),
        ("Only the first measured", ["low", "low"], [12], 0),
        ("None answered: the next sources, then the server", [None, None], [None, None], None),
    ]
    chosen = []
    for name, loads, rates, takes in choices:
        given = [{"url": f"https://m{i}.example.org{path}", **({"load": x} if x else {})} for i, x in enumerate(loads)]
        assert client.choose_source(given, rates) == takes, name
        chosen.append({"name": name, "sources": given, "rates": rates, "takes": takes})
    return doc("sources", "The sources of a grant (SPEC.md § 19.7): `lists`, a grant answer's sources and the places of "
               "those a client may try, in their order; `connections`, whether it sends the grant over a connection, by "
               "the certificate it shows; `answers`, what it does of an answer: keep the bytes, drop them and leave the "
               "source for this file, ask its server once for a new grant, or go on with the next source, the server last; "
               "`choices`, for a client that measures, the place of the source it takes by the rate of each of the "
               "first ones (null: it failed), null when none answered. A `load` that is not known is dropped.",
               lists=lists, connections=trusted, answers=after, choices=chosen)


def fixed_vectors():
    files = [
        ("An empty file: no chunk", b"", 65536, {"seed": "", "size": 0}),
        ("One byte: one chunk", stream("lantern-fixed-1 vector", 1), 65536, {"seed": "lantern-fixed-1 vector", "size": 1}),
        ("Twice the size: two chunks, no empty one after", stream("lantern-fixed-1 vector", 131072), 65536,
         {"seed": "lantern-fixed-1 vector", "size": 131072}),
        ("One byte more: a last chunk of 1 byte", stream("lantern-fixed-1 vector", 131073), 65536,
         {"seed": "lantern-fixed-1 vector", "size": 131073}),
        ("10,000,000 zero bytes, chunks of 4 MiB", bytes(10000000), 4194304, {"zeros": 10000000}),
    ]
    cases = []
    for name, data, size, made in files:
        index, raw = client.chunk_index(data, size, client.FIXED_ALG)
        assert raw == cdc.fixed_index(io.BytesIO(data), size)[1], name
        assert b"".join(client.checked_chunks(index, lambda a, b, d=data: d[a:b + 1], index["sha256"], len(data))) == data
        cases.append({"name": name, "file": made, "file_sha256": index["sha256"], "file_size": len(data),
                      "chunker": index["chunker"], "chunks": index["chunks"], "index": raw.decode(),
                      "index_size": len(raw), "index_sha256": hashlib.sha256(raw).hexdigest()})
    data = stream("lantern-fixed-1 vector", 131073)
    good, _ = client.chunk_index(data, 65536, client.FIXED_ALG)

    def pieces(*sizes):
        out, at = [], 0
        for n in sizes:
            out.append([n, hashlib.sha256(data[at:at + n]).hexdigest()])
            at += n
        return {**good, "chunks": out}
    refused = []
    for name, d in [("A first chunk shorter than the chunker's size", pieces(65535, 65536, 2)),
                    ("A chunk above the chunker's size", pieces(65537, 65536)),
                    ("A chunker's size that is not one of lantern-fixed-1's", {**good, "chunker": {"alg": client.FIXED_ALG, "size": 65535}}),
                    ("A last chunk left out", pieces(65536, 65536))]:
        raw = client.canonical(d)
        ref = {"url": "v1/chunks/sha256/" + good["sha256"] + ".json", "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        try:
            client.read_chunk_index(raw, ref, good["sha256"], len(data))
            raise AssertionError(f"accepted: {name}")
        except client.Unusable:
            pass
        refused.append({"name": name, "file_sha256": good["sha256"], "file_size": len(data), "chunks": ref,
                        "index": raw.decode(), "usable": False})
    last = client.chunk_index(data[:-1] + bytes([data[-1] ^ 1]), 65536, client.FIXED_ALG)[0]["chunks"]
    reads = [("Every chunk matches, and the file", good, None, 3, True),
             ("The second chunk has one bit changed: nothing of it is handed over", good, 70000, 1, False),
             ("Every chunk matches an index that is not the file's: found at the end, and undone",
              {**good, "chunks": last}, 131072, 3, False)]
    streamed = []
    for name, index, changed, handed, final in reads:
        served = bytearray(data)
        if changed is not None:
            served[changed] ^= 1
        got, ended = 0, False
        try:
            for _ in client.checked_chunks(index, lambda a, b, d=served: bytes(d[a:b + 1]), good["sha256"], len(data)):
                got += 1
            ended = True
        except client.Refused:
            pass
        assert (got, ended) == (handed, final), name
        streamed.append({"name": name, "chunks": index["chunks"], "changed_byte": changed, "handed_over": handed, "final": final})
    return {"cases": cases, "refused": refused,
            "streamed": {"file": {"seed": "lantern-fixed-1 vector", "size": 131073}, "file_sha256": good["sha256"],
                         "chunker": good["chunker"], "reads": streamed}}


def chunk_vectors():
    gear_bytes = b"".join(g.to_bytes(8, "big") for g in client.GEAR)
    assert client.GEAR == cdc.GEAR
    base = stream("lantern-cdc-1 vector", 1000000)
    edited = base[:300000] + stream("an insertion", 777) + base[300000:700000] + base[710000:]
    files = [
        ("An empty file: no chunk", b"", 65536, {"seed": "", "size": 0}),
        ("A file below the least chunk: one chunk", stream("lantern-cdc-1 vector", 1000), 65536,
         {"seed": "lantern-cdc-1 vector", "size": 1000}),
        ("1,000,000 bytes, a chunker of 64 KiB", base, 65536, {"seed": "lantern-cdc-1 vector", "size": 1000000}),
        ("The same bytes, a chunker of 128 KiB", base, 131072, {"seed": "lantern-cdc-1 vector", "size": 1000000}),
        ("Their newer version: 777 bytes inserted at 300,000, and 10,000 removed at 700,000", edited, 65536,
         {"edit": "the 1,000,000 bytes above; then stream('an insertion', 777) inserted at 300000, and bytes 700000 "
                  "to 709999 of the original removed"}),
        ("A million zero bytes: no cut but at the most, 262,144", bytes(1000000), 65536, {"zeros": 1000000}),
    ]
    cases = []
    for name, data, size, made in files:
        index, raw = client.chunk_index(data, size)
        assert raw == cdc.index(data, size)[1], name
        case = {"name": name, "file": made, "file_sha256": hashlib.sha256(data).hexdigest(), "file_size": len(data),
                "chunker": {"alg": client.CDC_ALG, "size": size},
                "cuts": [o for o, _ in client.cdc_cut(data, size)],
                "chunks": index["chunks"], "index_size": len(raw), "index_sha256": hashlib.sha256(raw).hexdigest()}
        if len(raw) <= 2048:
            case["index"] = raw.decode()
        cases.append(case)
    new_index, _ = client.chunk_index(edited, 65536)
    plan = client.delta_plan(new_index, [base])
    update = {"name": "The newer version from the older one: the chunks found in the older bytes, cut by the newer "
                      "index's chunker, and the ranges of the newer file to read",
              "seed": "the 1,000,000 bytes above", "index_sha256": cases[4]["index_sha256"],
              "plan": [{"offset": o, "size": n, "sha256": h, "from": f"seed at {src[1]}" if src else "read"}
                       for o, n, h, src in plan],
              "ranges": [f"bytes={a}-{b}" for a, b in client.ranges_of(plan)],
              "read": sum(n for _, n, _, src in plan if src is None)}
    small = stream("lantern-cdc-1 vector", 1000)
    good, good_raw = client.chunk_index(small, 65536)

    def ref(raw):
        return {"url": "v1/chunks/sha256/" + good["sha256"] + ".json", "size": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest()}
    bad_docs = [
        ("Its bytes are not those whose SHA-256 the document gives", good_raw + b" ", ref(good_raw)),
        ("A schema above 1: absent", client.canonical({**good, "schema": 2}), None),
        ("A chunker this client does not know", client.canonical({**good, "chunker": {"alg": "x-other-cdc", "size": 65536}}), None),
        ("A chunker's size that is not one of lantern-cdc-1's", client.canonical({**good, "chunker": {"alg": "lantern-cdc-1", "size": 65535}}), None),
        ("The index of another file", client.canonical({**good, "sha256": "0" * 64}), None),
        ("Chunks that add up to more than the file", client.canonical({**good, "chunks": good["chunks"] * 2}), None),
        ("A chunk of 0 bytes", client.canonical({**good, "chunks": [[0, "0" * 64]] + good["chunks"]}), None),
        ("A chunk above the chunker's most (4 times its size)",
         client.canonical({**good, "size": 262145, "chunks": [[262145, "0" * 64]]}), None),
        ("A chunk's SHA-256 in upper case", client.canonical({**good, "chunks": [[1000, good["chunks"][0][1].upper()]]}), None),
    ]
    refused = []
    for name, raw, given in bad_docs:
        given = given or ref(raw)
        try:
            client.read_chunk_index(raw, given, good["sha256"], len(small))
            raise AssertionError(f"accepted: {name}")
        except client.Unusable:
            pass
        refused.append({"name": name, "file_sha256": good["sha256"], "file_size": len(small), "chunks": given,
                        "index": raw.decode(), "usable": False})
    client.read_chunk_index(good_raw, ref(good_raw), good["sha256"], len(small))
    return doc("chunks", "Differential updates (SPEC.md § 22): lantern-cdc-1's gear table (each value the first 8 "
               "bytes, big-endian, of SHA-256('lantern-cdc-1' ‖ the byte)), files cut into chunks (each file's bytes "
               "are SHA-256(seed ‖ i, i on 8 bytes big-endian) for i = 0, 1, …, cut to its size, unless said "
               "otherwise), with each chunk's offset, size and SHA-256 and the index's canonical bytes (§ 22.1); a "
               "newer version put together from an older one; then indexes a client refuses, and so reads the file "
               "whole (§ 22.3). `fixed` has the same for lantern-fixed-1 (§ 22.4), and, under `streamed`, a file that "
               "a client hands to its installer as it comes (§ 22.5): how many chunks it hands over when the source "
               "changed the byte at `changed_byte` (its lowest bit), and whether the installation is made final.",
               gear={"first": [f"{g:016x}" for g in client.GEAR[:4]], "last": f"{client.GEAR[255]:016x}",
                     "sha256": hashlib.sha256(gear_bytes).hexdigest()},
               cases=cases, update=update, refused=refused, fixed=fixed_vectors())


def several_vectors():
    """One file from several servers (SPEC.md § 22.6)."""
    seed, size = "several servers vector", 200000
    data = stream(seed, size)
    other = stream("another file", size)
    uids = [f"{c * 8}-{c * 4}-4{c * 3}-8{c * 3}-{c * 12}" for c in "abc"]
    fixed, fixed_raw = client.chunk_index(data, 65536, client.FIXED_ALG)
    _, wide_raw = client.chunk_index(data, 131072, client.FIXED_ALG)
    _, cdc_raw = client.chunk_index(data, 65536)
    wrong = json.loads(fixed_raw)
    wrong["chunks"][1][1] = hashlib.sha256(b"other bytes").hexdigest()
    wrong_raw = client.canonical(wrong)
    sha, other_sha = hashlib.sha256(data).hexdigest(), hashlib.sha256(other).hexdigest()

    def server(uid, raw=None, sha256=sha, length=size, given=None):
        """`raw`: the index its document names; `given`: the bytes it serves there, when they are others."""
        file = {"sha256": sha256, "size": length}
        if raw is not None:
            file["chunks"] = client.chunks_ref(f"/api/lantern/v1/chunks/sha256/{sha256}", raw)
        served = given if given is not None else raw
        return {"uid": uid, "file": file, "index": None if served is None else served.decode()}
    a, b, c = uids
    mixes = []
    for name, servers, held, by in [
            ("Two servers, the same index", [server(a, fixed_raw), server(b, fixed_raw)], [0, 1], 0),
            ("Three servers", [server(a, fixed_raw), server(b, fixed_raw), server(c, fixed_raw)], [0, 1, 2], 0),
            ("Another SHA-256: another file, whatever its version", [server(a, fixed_raw), server(b, sha256=other_sha)], [0], 0),
            ("The same SHA-256 and another size", [server(a, fixed_raw), server(b, length=size + 1)], [0], 0),
            ("The second gives no index: the first's checks its chunks", [server(a, fixed_raw), server(b)], [0, 1], 0),
            ("The first gives none: the second's", [server(a), server(b, fixed_raw)], [0, 1], 1),
            ("Neither gives one: one server at a time", [server(a), server(b)], [0, 1], None),
            ("Two indexes of the same cut that differ: one is wrong, no mixing", [server(a, fixed_raw), server(b, wrong_raw)],
             [0, 1], None),
            ("Two sizes of chunks: both may be right", [server(a, fixed_raw), server(b, wide_raw)], [0, 1], 0),
            ("Two chunkers: both may be right", [server(a, cdc_raw), server(b, fixed_raw)], [0, 1], 0),
            ("The first's index is not the bytes its document names: unusable, the second's",
             [server(a, fixed_raw, given=wrong_raw), server(b, fixed_raw)], [0, 1], 1),
            ("The same server at two addresses: one", [server(a, fixed_raw), server(a, fixed_raw)], [0], 0),
            ("The same server at two addresses, and another", [server(a, fixed_raw), server(a, fixed_raw), server(b)], [0, 2], 0)]:
        read = [{**s, "index": None if s["index"] is None else s["index"].encode()} for s in servers]
        assert client.shared_index(read) == (held, by), (name, client.shared_index(read))
        mixes.append({"name": name, "servers": servers, "same_file": held, "index_of": by, "mix": by is not None and len(held) > 1})

    def reader(changed=None, stops=None):
        served = bytearray(data)
        for at in changed or []:
            served[at] ^= 1
        return lambda x, y: None if stops is not None and x >= stops else bytes(served[x:y + 1])
    reads = []
    for name, servers, came, bad, away, holds in [
            ("Both right: one chunk each in turn", [{}, {}], [0, 1, 0, 1], [], [], True),
            ("The second sends a wrong chunk: thrown away, taken from the first, and nothing more asked of the second",
             [{}, {"changed_bytes": [70000]}], [0, 0, 0, 0], [1], [], True),
            ("The second stops before its second chunk", [{}, {"stops_at": 196608}], [0, 1, 0, 0], [], [1], True),
            ("The first, whose index it is, goes away: the index still checks the second's",
             [{"stops_at": 131072}, {}], [0, 1, 1, 1], [], [0], True),
            ("Three servers, one wrong and one gone", [{"changed_bytes": [0]}, {"stops_at": 65536}, {}], [1, 2, 2, 2], [0], [1], True),
            ("The same chunk fails from two: the index is given up", [{}, {"changed_bytes": [70000]}, {"changed_bytes": [70001]}],
             [0], [1, 2], [], False),
            ("One wrong, then the other gone: the file waits", [{"changed_bytes": [0]}, {"stops_at": 65536}], [1], [0], [1], True)]:
        got = client.take_shared(fixed, [reader(s.get("changed_bytes"), s.get("stops_at")) for s in servers])
        assert (got["from"], got["wrong"], got["away"], got["index"]) == (came, bad, away, holds), (name, got)
        assert got["data"] in (None, data) and (got["data"] is not None) == (len(came) == len(fixed["chunks"])), name
        reads.append({"name": name, "servers": servers, "chunks_from": came, "wrong": bad, "away": away, "index_holds": holds,
                      "complete": got["data"] is not None})

    north = {"token": "et_north-example-token", "uid": a, "host": "north.example.org", "etag": '"north-5f0e"',
             "name": "North shelf", "file": "/api/lantern/v1/files/f_North7"}
    south = {"token": "et_south-example-token", "uid": b, "host": "south.example.org", "etag": '"south-91c2"',
             "name": "South shelf", "file": "/library/v1/files/f_South3"}
    own = {"Host": south["host"], "Authorization": "Bearer " + south["token"], "Range": "bytes=65536-131071"}
    requests = []
    for name, target, headers, body, told in [
            ("Its own token, its own ETag", south["file"], {**own, "If-Range": south["etag"]}, None, []),
            ("The other's token", south["file"], {**own, "Authorization": "Bearer " + north["token"]}, None, ["token"]),
            ("The other's ETag", south["file"], {**own, "If-Range": north["etag"]}, None, ["etag"]),
            ("The other's address of the file", north["file"], own, None, ["file"]),
            ("Where the user came from", south["file"], {**own, "Referer": "https://north.example.org/"}, None, ["host"]),
            ("A note in a game asked for", "/library/v1/requests", own,
             '{"schema":1,"platform":"switch","title_id":"0100ABCD00010000","note":"North shelf has it"}', ["name"]),
            ("The same without it", "/library/v1/requests", own,
             '{"schema":1,"platform":"switch","title_id":"0100ABCD00010000"}', [])]:
        request = {"target": target, "headers": headers, **({"body": body} if body else {})}
        assert client.tells_of_others(request, south, [north]) == told, name
        requests.append({"name": name, "request": request, "tells": told, "allowed": not told})

    limits = []
    for name, count, answers, now, ask in [
            ("The first asks to wait: the second goes on", 2, [{"server": 0, "at": 100, "status": 429, "retry_after": 30}], 110, [1]),
            ("Its wait is over", 2, [{"server": 0, "at": 100, "status": 429, "retry_after": 30}], 130, [0, 1]),
            ("A 503 with a wait", 2, [{"server": 1, "at": 100, "status": 503, "retry_after": 600}], 699, [0]),
            ("One in maintenance, which says when to ask again: the other goes on", 2,
             [{"server": 0, "at": 100, "status": 503, "code": "maintenance", "retry_after": 1800}], 1000, [1]),
            ("Both ask to wait, each its own time", 2, [{"server": 0, "at": 100, "status": 429, "retry_after": 60},
                                                       {"server": 1, "at": 105, "status": 503, "retry_after": 10}], 120, [1]),
            ("Both wait: nobody is asked", 2, [{"server": 0, "at": 100, "status": 429, "retry_after": 60},
                                              {"server": 1, "at": 105, "status": 503, "retry_after": 60}], 120, []),
            ("One no longer has it: the other's word stands", 2, [{"server": 0, "at": 100, "status": 404}], 9999, [1]),
            ("One refuses: that says nothing of the other", 2, [{"server": 1, "at": 100, "status": 403}], 9999, [0])]:
        assert client.servers_to_ask(answers, count, now) == ask, name
        limits.append({"name": name, "servers": count, "answers": answers, "now": now, "ask": ask})

    ends = []
    for name, digests, checked, whole, contents, final in [
            ("The whole file matches", True, True, True, [], True),
            ("The whole file does not, though each content does", True, True, False, [True, True], False),
            ("Read out of order: each content matches", True, True, None, [True, True], True),
            ("One content does not", True, True, None, [True, False], False),
            ("One content was not checked", True, True, None, [True, None], False),
            ("No content to check", True, True, None, [], False),
            ("A platform whose profile gives no digest", False, True, None, [True, True], False),
            ("The same, with the whole file", False, True, True, [None, None], True),
            ("A chunk was used unchecked", True, False, None, [True, True], False)]:
        assert client.may_finish(digests, checked, whole, contents) == final, name
        ends.append({"name": name, "profile_gives_digests": digests, "every_chunk_checked": checked, "whole_file": whole,
                     "contents": contents, "final": final})
    return doc("several-servers", "One file from several servers (SPEC.md § 22.6). `mixes`: servers that list a file, the "
               "one its user chose first, each with its `uid`, its document's fields and the bytes of its index (null: "
               "none); the places of those that hold the chosen one's file, one per uid, the place of the one whose index "
               "checks every chunk (null: none may), and whether their bytes may be mixed. `reads`: `file` (its bytes made as "
               "vectors/chunks.json says) read by `index`, the n-th chunk (from 0) asked of the (n modulo how many are "
               "left)-th server left, then of the next ones in turn; a server has the lowest bit of `changed_bytes` changed, or "
               "gives no answer to a range that begins at `stops_at` or after; the server each chunk came from, those that sent "
               "a wrong one, those that went away, whether the index still holds, and whether the file is complete. `requests`: "
               "a request to the server `to`, and what it tells of the server `other`, which must be nothing. `limits`: answers "
               "of the servers at a time in seconds, and those a client may ask for the file at `now`. `ends`: whether an "
               "installation made as the file came is made final (§ 22.5; null: not checked).",
               mixes=mixes, reads={"file": {"seed": seed, "size": size}, "index": fixed_raw.decode(), "cases": reads},
               requests={"to": south, "other": north, "cases": requests}, limits=limits, ends=ends)


def static_vectors():
    routes = [
        ("The handshake", "GET /.well-known/lantern", static.layout_path("handshake")),
        ("Apps of the Switch, page 1", "GET <base>/v1/apps?platform=switch", static.layout_path("apps", "switch", page=1)),
        ("Apps of the Switch, the page after cursor 2", "GET <base>/v1/apps?platform=switch&cursor=2",
         static.layout_path("apps", "switch", page=2)),
        ("A title", "GET <base>/v1/titles/0100ABCD00010000 (switch)", static.layout_path("title", "switch", "0100ABCD00010000")),
        ("Every title of Android, page 1", "titles of android", static.layout_path("titles", "android", page=1)),
        ("Homebrew of Linux, page 1", "GET <base>/v1/homebrew?platform=linux", static.layout_path("homebrew", "linux", page=1)),
        ("A homebrew entry", "GET <base>/v1/homebrew/org.example.frostline (switch)",
         static.layout_path("entry", "switch", "org.example.frostline")),
        ("A title's cheat sets", "GET <base>/v1/cheats?platform=switch&title_id=0100ABCD00010000",
         static.layout_path("cheats", "switch", "0100ABCD00010000")),
        ("A cheat set's text", "GET <base>/v1/cheats/cs_Jt3Vx0", static.layout_path("cheat", ident="cs_Jt3Vx0")),
        ("A file", "GET <file> of sha256 3a7b…", static.layout_path("blob", ident="3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817")),
        ("A file's chunk index", "GET <base>/v1/chunks/sha256/3a7b…",
         static.layout_path("chunks", ident="3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817")),
    ]
    paths = [("v1/blobs/sha256/3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817", True),
             ("media/icons/frostline.png", True), ("/v1/blobs/sha256/3a7b", False),
             ("https://lea.example.org/library/v1/blobs/sha256/3a7b", False), ("../library/v1/blobs/sha256/3a7b", False),
             ("v1/blobs/../../secrets", False), ("v1\\blobs\\3a7b", False), ("v1/blobs/sha256/3a7b?download=1", False),
             ("file:v1/blobs", False)]
    for p_, ok in paths:
        assert static.relative_ok(p_) == ok, p_
    return doc("static-layout", "A static library's layout (SPEC.md § 21.1): each read route's file, relative to the "
               "library's root, and the paths a document's file or image url may hold (relative: no scheme, no "
               "leading /, no .. part, no backslash, no query).",
               routes=[{"name": n, "route": r, "file": f} for n, r, f in routes],
               paths=[{"path": p_, "accepted": ok} for p_, ok in paths])


def message_vectors():
    def run(text, bold=False):
        return {"text": text, **({"bold": True} if bold else {})}
    heading = {"kind": "heading", "runs": [run("Frostline Tales 1.3.0")]}
    paragraph = {"kind": "paragraph", "runs": [run("It repairs "), run("the saves", True), run(".")]}
    items = {"kind": "list", "items": [{"runs": [run("One")]}, {"runs": [run("Two, "), run("bold", True)]}]}
    rich = []
    for name, blocks, code in (
            ("A heading, a paragraph and a list", [heading, paragraph, items], None),
            ("A paragraph of two lines", [{"kind": "paragraph", "runs": [run("One\nTwo")]}], None),
            ("Two lists: an empty line between them", [items, items], None),
            ("Markup is text", [{"kind": "paragraph", "runs": [run("<b>not bold</b> **nor this**")]}], None),
            ("A kind to come: body is shown in place of it all", [heading, {"kind": "table", "rows": []}], 400),
            ("A heading of two lines", [{"kind": "heading", "runs": [run("One\nTwo")]}], 400),
            ("A run without text", [{"kind": "paragraph", "runs": [run("One"), run("")]}], 400),
            ("Blank runs", [{"kind": "paragraph", "runs": [run(" "), run("\n")]}], 400),
            ("No block", [], 400), ("A list without items", [{"kind": "list", "items": []}], 400)):
        shown = client.plain_rich(blocks)
        try:
            parts.read_rich(blocks, 64, shown)
            assert code is None, name
        except ValueError:
            assert code == 400, name
        rich.append({"name": name, "rich": blocks, "plain": shown if code is None else None, "status": code or 201,
                     "readable": shown is not None})

    links = [{"name": n, "url": u, "host": client.link_host(u)} for n, u in (
        ("A name", "https://games.example.org/frostline?v=1.3#top"), ("Its port is shown", "https://games.example.org:8443/"),
        ("Upper case: shown in lower case", "https://Games.Example.org"), ("An address", "https://[2001:db8::1]/"),
        ("A name in another script, as it is written", "https://xn--gmes-0qa.example.org/"),
        ("An @ after the host", "https://games.example.org/@camille"),
        ("A user that looks like a host", "https://games.example.org@evil.example.net/"),
        ("A password", "https://lea:secret@games.example.org/"), ("Plain HTTP", "http://games.example.org/"),
        ("Another scheme", "javascript:alert(1)"), ("A letter that is not ASCII", "https://g\u0430mes.example.org/"),
        ("A backslash", "https://games.example.org\\@evil.example.net/"), ("A space", "https://games.example.org/a b"),
        ("A line feed", "https://games.example.org/\n"), ("No host", "https:///frostline"),
        ("513 bytes", "https://games.example.org/" + "a" * 487), ("512 bytes", "https://games.example.org/" + "a" * 486))]
    for link in links:
        assert (link["host"] is not None) == bool(parts.URL.fullmatch(link["url"]) and len(link["url"]) <= parts.LINK), link

    every = {"actions": list(parts.KINDS), "screens": list(parts.SCREENS), "most": "banner", "opening": False, "playing": False}
    opens = {**every, "most": "poster", "opening": True}
    guard = {**every, "actions": ["open_screen", "answer", "link"], "screens": ["account", "telemetry"]}
    m = {"id": "m_61", "from": "server", "created": "2026-12-22T18:00:00Z", "body": "Frostline Tales 1.3.0", "level": "info",
         "read": False}
    end = {"expires": "2027-01-05T18:00:00Z"}
    buttons = [{"kind": "get_title", "platform": "switch", "title_id": "0100ABCD00010000"},
               {"kind": "open_screen", "screen": "telemetry"}, {"kind": "link", "url": "https://games.example.org/"}]
    shown = [{"name": n, "message": d, "client": c, "shown": client.message_shown(d, c)} for n, d, c in (
        ("A text alone: as before", m, every),
        ("A level to come reads as info", {**m, "level": "urgent"}, every),
        ("quiet: the list, no badge, whatever is asked", {**m, **end, "level": "quiet", "display": "poster"}, opens),
        ("A banner, allowed", {**m, **end, "display": "banner"}, every),
        ("A banner, where its user lets this server show a notice at most", {**m, **end, "display": "banner"}, {**every, "most": "brief"}),
        ("important does not pass what its user allows", {**m, **end, "level": "important", "display": "banner"}, {**every, "most": "list"}),
        ("A poster, not allowed: a banner", {**m, **end, "display": "poster"}, {**every, "opening": True}),
        ("A poster, allowed, as the app opens", {**m, **end, "display": "poster"}, opens),
        ("A poster, once the app is open: a banner", {**m, **end, "display": "poster"}, {**opens, "opening": False}),
        ("Already read: the list", {**m, **end, "display": "poster", "read": True}, opens),
        ("While a game runs: the list", {**m, **end, "display": "poster"}, {**opens, "playing": True}),
        ("A banner without an end: a notice", {**m, "display": "banner"}, every),
        ("A display to come: a notice", {**m, **end, "display": "hologram"}, opens),
        ("Blocks", {**m, "rich": [heading]}, every),
        ("A block to come: body, whole", {**m, "rich": [heading, {"kind": "table", "rows": []}]}, every),
        ("Buttons", {**m, "actions": buttons}, every),
        ("An app that downloads nothing", {**m, "actions": buttons}, guard),
        ("A kind and a screen to come, and a link refused: none of them", {**m, "actions": [
            {"kind": "run", "command": "reboot"}, {"kind": "open_screen", "screen": "store"},
            {"kind": "link", "url": "http://games.example.org/"}]}, {**every, "screens": [*every["screens"], "store"]}),
        ("Chosen by telemetry: it says so and leads to stopping it", {**m, "targeted": True, "targets": [
            {"console": "Q7rT2mXv9KpLw4ZsB1nYcE", "device": "Living room Switch"}]}, every),
        ("Chosen by telemetry, its consoles gone since", {**m, "targeted": True}, every))]

    png, wide = black_png(128, 72), black_png(1280, 720)
    images = []
    for name, data, said in (
            ("A PNG", png, {}), ("The largest", wide, {"width": 1280, "height": 720}),
            ("A JPEG", grey_jpeg(64), {"type": "image/jpeg", "width": 64, "height": 64}),
            ("Another image than the one described", png, {"sha256": hashlib.sha256(wide).hexdigest()}),
            ("Cut short", png[:-20], {"size": len(png), "sha256": hashlib.sha256(png).hexdigest()}),
            ("A JPEG said to be a PNG", grey_jpeg(64), {"width": 64, "height": 64}),
            ("An animated PNG", black_png(128, 72, animated=True), {}),
            ("Wider than 1280 pixels", black_png(1288, 72), {"width": 1288}),
            ("Higher than 720 pixels", black_png(128, 728), {"height": 728}),
            ("Another height than it says", black_png(128, 80), {})):
        image = {"type": "image/png", "width": 128, "height": 72, "size": len(data),
                 "sha256": hashlib.sha256(data).hexdigest(), **said}
        images.append({"name": name, "image": image, "data": b64(data), "problem": client.message_image_problem(data, image)})
    return doc("messages", "A message of the server (SPEC.md § 5.9). `rich`: blocks, their plain text, what a server that "
               "takes them answers when it is `body` (`status`), and `readable` false where a client shows body in place of "
               "them all. `links`: the host a client shows beside a link's address, null when it shows no button and a server "
               "answers 400. `shown`: what a client does with a message, from the buttons and screens it has, the `most` its "
               "user lets this server show, whether the app is `opening` and whether a game is `playing`: the level read, "
               "whether it counts in a badge, the display, the text shown (`rich` or `body`), the places in `actions` of the "
               "buttons shown, and `stop`, whether it says that telemetry chose it and leads to stopping it. `images`: as "
               "server-icon.json's, by a message's bounds (512 KiB, 64 to 1280 pixels wide, 64 to 720 high).",
               rich=rich, links=links, shown=shown, images=images)


def telemetry_vectors():
    doc = {"schema": 1, "consent": "Zk3vQ0s1T9bXhR7mWc2LpA", "uses": ["view", "messages"], "refused": [],
           "app": {"name": "ExampleShelf", "version": "2.7.0"}, "system": {"model": "switch-oled", "version": "23.0.1"},
           "play": {"first_week": "2026-W50", "last_week": "2027-W01", "partial": ["2026-W50", "2027-W01"],
                    "titles": [{"title_id": "0100ABCD00010000", "weeks": {"2026-W51": 340, "2027-W01": 95}}]}}
    game, other = "0100ABCD00010000", "0100ABCD00020000"
    no_play = {k: v for k, v in doc.items() if k != "play"}
    minutes = []
    for name, sent, title, week in (
            ("Played that week", doc, game, "2026-W51"), ("Not played in a week covered: 0", doc, game, "2026-W52"),
            ("A week covered in part: at least this", doc, game, "2027-W01"),
            ("A week covered in part, no minute seen", doc, game, "2026-W50"),
            ("A game absent from titles: 0", doc, other, "2026-W51"), ("Before first_week: not known", doc, game, "2026-W49"),
            ("After last_week: not known", doc, game, "2027-W02"),
            ("2026 has 53 weeks: 2026-W53 is before 2027-W01", doc, game, "2026-W53"),
            ("2027 has 52 weeks: no such week", doc, game, "2027-W53"), ("Without play: not known", no_play, game, "2026-W51")):
        value, whole = client.minutes_played(sent, title, week)
        minutes.append({"name": name, "document": "play" if sent is doc else "no_play", "title_id": title, "week": week,
                        "minutes": value, "whole": whole})

    # What a client asks, and what it may send.
    two = {"sections": ["system", "apps"], "uses": ["view", "messages"]}
    more = {"sections": [*two["sections"], "play"], "uses": [*two["uses"], "history"]}
    yes = {"told": two, "sections": ["system"], "uses": ["view", "messages"]}
    kept = {"told": more, **more, "history_days": 30}
    ranked = {"sections": ["system", "apps", "play"], "uses": ["view", "rankings"]}
    five = {"told": ranked, **ranked, "rankings_accounts": 5}
    alone = {**five, "uses": ["rankings"]}
    plans = [{"name": n, "telemetry": t, "history_days": d, "rankings_accounts": next(iter(k), None), "agreed": a,
              **client.telemetry_plan(t, d, a, *k)} for n, t, d, a, *k in (
        ("Never asked: all of it, and nothing leaves", two, None, None),
        ("Answered, one section refused: not asked again, and not sent", two, None, yes),
        ("A section and a use were added: they alone are asked, the rest goes on", more, 365, yes),
        ("All refused: nothing to ask, nothing to send", two, None, {"told": two, "sections": [], "uses": []}),
        ("A use the server stopped offering: not sent", {**two, "uses": ["view"]}, None, yes),
        ("Only a use that adds to others is left: nothing is sent", more, 365,
         {"told": more, "sections": ["system"], "uses": ["history"], "history_days": 365}),
        ("The server takes nothing: nothing is asked", {**two, "uses": []}, None, None),
        ("A section and a use this client does not know: neither asked nor sent",
         {"sections": [*two["sections"], "future"], "uses": [*two["uses"], "future"]}, None, yes),
        ("A longer history than was told: asked again, the shorter goes on", more, 365, kept),
        ("A history without a limit, and one was told: asked again", more, None, kept),
        ("A shorter history: nothing to ask", more, 7, kept),
        ("No limit was told, and there is one now: nothing to ask", more, 365, {**kept, "history_days": None}),
        ("Rankings, never asked: the number of accounts is told", ranked, None, None, 5),
        ("Rankings without their number: read as 1", ranked, None, None),
        ("Rankings added to what was agreed: asked alone, the rest goes on", ranked, None,
         {"told": {**ranked, "uses": ["view"]}, "sections": ["system", "apps", "play"], "uses": ["view"]}, 5),
        ("The same number: nothing to ask", ranked, None, five, 5),
        ("Fewer accounts than were told: asked again, and not sent until then", ranked, None, five, 3),
        ("Their number is gone: read as 1, asked again", ranked, None, five),
        ("More accounts than were told: nothing to ask, the number told is sent", ranked, None, five, 10),
        ("Rankings alone: only play and apps are sent", ranked, None, alone, 5),
        ("Rankings alone, for fewer accounts: nothing is sent until the answer", ranked, None, alone, 1))]

    # What a server takes, and what it keeps.
    def of(**play):
        return {**doc, "play": {**doc["play"], **play}}
    apps = [{"title_id": game, "app_id": game, "type": "base", "version_code": 0}]
    documents = []
    for name, sent, code in (
            ("Whole", doc, None), ("Without play", no_play, None),
            ("Unknown fields: not kept", {**no_play, "serial": "fictional", "app": {**doc["app"], "language": "fr"}}, None),
            ("A use and a section to come: kept as names", {**no_play, "uses": ["view", "future"], "refused": ["later"]}, None),
            ("A history without a limit", {**no_play, "uses": ["view", "history"], "history_days": None}, None),
            ("A history of more days than a calendar holds",
             {**no_play, "uses": ["view", "history"], "history_days": (1 << 53) - 1}, None),
            ("A history, and no duration", {**no_play, "uses": ["view", "history"]}, 400),
            ("A history of 0 days", {**no_play, "uses": ["view", "history"], "history_days": 0}, 400),
            ("Rankings alone", {**doc, "uses": ["rankings"], "rankings_accounts": 5}, None),
            ("Rankings, and no number of accounts", {**doc, "uses": ["view", "rankings"]}, 400),
            ("Rankings of 0 accounts", {**doc, "uses": ["view", "rankings"], "rankings_accounts": 0}, 400),
            ("A number of accounts without rankings: not kept", {**no_play, "rankings_accounts": 5}, None),
            ("downloads alone", {**no_play, "uses": ["downloads"]}, 400), ("No use", {**no_play, "uses": []}, 400),
            ("No consent", {k: v for k, v in doc.items() if k != "consent"}, 400),
            ("A section sent and refused", {**doc, "refused": ["play"]}, 400),
            ("An app_id twice", {**no_play, "apps": apps * 2}, 400), ("A game of play twice", of(titles=doc["play"]["titles"] * 2), 400),
            ("13 weeks", of(first_week="2026-W42", partial=[]), 400), ("12 weeks", of(first_week="2026-W43", partial=[]), None),
            ("A week outside those covered", of(first_week="2026-W52", partial=[]), 400),
            ("A day in place of a week", of(titles=[{"title_id": game, "weeks": {"2026-12-15": 5}}]), 400),
            ("More minutes than a week has", of(titles=[{"title_id": game, "weeks": {"2026-W51": 10081}}]), 400)):
        try:
            result = {"kept": {"schema": 1, **telemetry.read(sent)}}
        except telemetry.Refused as e:
            result = {"status": e.status, "code": e.code}
        assert result.get("status") == code, (name, result)
        documents.append({"name": name, "document": sent, **result})

    # What a client reads: an entry none of whose uses is left is one like another.
    entry = {"schema": 1, "platform": "switch", "console": "Q7rT2mXv9KpLw4ZsB1nYcE", "homebrew": "org.example.shelf",
             "received": "2026-12-22T19:30:00Z", "device": "Living room Switch", "device_id": "d_4kP9"}
    entries = []
    for name, uses, sections in (("One use in effect", ["view"], ["system", "apps", "homebrew"]),
                                 ("Turned off: no use left, and what is kept is given", [], ["system", "apps", "homebrew"]),
                                 ("No use left where the server makes others: no section either", [], [])):
        kept = {k: v for k, v in no_play.items() if k in ("app", *sections)}
        size = len(json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode())
        entries.append({"name": name, "entry": {
            **entry, "size": size, "uses": uses, "sections": [s for s in sections if s in kept], "refused": [], "stopped": [],
            "telemetry": {"consent": no_play["consent"], "uses": uses, "refused": [], **kept}}})
    # What a server counts (L-5.10-44 to L-5.10-54), on Wednesday 2026-12-23: 2026-W48 to W51, against W44 to W47.
    day, library = date(2026, 12, 23), {"0100ABCD00010000": "Frostline Tales", "0100ABCD00020000": "Copper Harbor",
                                        "0100ABCD00030000": "Moss & Ember", "0100ABCD00040000": "Lantern Bay"}
    frost, copper, moss, bay = library
    absent = "0100ABCD00090000"

    def shared(account, console="a", uses=("rankings",), told=1, first="2026-W43", last="2026-W52", partial=("2026-W43", "2026-W52"),
               installed=(), homebrew="org.example.shelf", **weeks):
        """An entry; `weeks`: {the last digits of a game's id: {week: minutes}}."""
        out = {"account": account, "platform": "switch", "console": console, "homebrew": homebrew,
               "device_id": f"d_{account}_{console}", "uses": list(uses), "rankings_accounts": told}
        if weeks:
            out["play"] = {"first_week": first, "last_week": last, "partial": list(partial), "titles": [
                {"title_id": f"0100ABCD00{g[1:]}0000", "weeks": w} for g, w in weeks.items()]}
        if installed:
            out["apps"] = [{"title_id": t, "app_id": t, "type": "base", "version_code": 0} for t in installed]
        return out

    def got(account, title, on, console="a"):
        return {"account": account, "device_id": f"d_{account}_{console}", "platform": "switch", "title_id": title, "day": on}
    both, now, old = ("rankings", "downloads"), "2026-W50", "2026-W46"
    counted = []
    for name, accounts, shares, downloads in (
            ("In the order of accounts, not of minutes; equal, of names", 1, [
                shared("lea", _01={now: 6000}, _02={now: 45}, _03={now: 40}), shared("ines", _02={now: 60}, _03={now: 50}),
                shared("mila", _03={now: 30}, _04={now: 900})], []),
            ("Two accounts at least", 2, [
                shared("lea", told=2, _01={now: 60}, _02={now: 60}), shared("ines", told=2, _02={now: 60})], []),
            ("An account counts once, however many consoles", 2, [
                shared("lea", told=2, _01={now: 60}), shared("lea", "b", told=2, _01={now: 60})], []),
            ("Minutes under 30 in all: not counted; added up over weeks and consoles", 1, [
                shared("lea", _01={now: 29}, _02={now: 15, "2026-W51": 15}, _03={now: 15}), shared("lea", "b", _03={now: 15})], []),
            ("Two apps of one console tell the same minutes: not added up", 1, [
                shared("lea", _01={now: 20}), shared("lea", homebrew="org.example.frostline-notes", _01={now: 20})], []),
            ("The week that is not over, and those before the period, are not in it", 1, [
                shared("lea", _01={"2026-W52": 500}, _02={"2026-W47": 500}, _03={"2026-W48": 30}, _04={"2026-W51": 30})], []),
            ("Its user was told 5 accounts, and 1 is enough now: not counted", 1, [
                shared("lea", told=5, installed=[frost], _01={now: 60}), shared("ines", _02={now: 60})], []),
            ("Its user was told fewer accounts than are needed: counted", 1, [shared("lea", told=1, _01={now: 60})], []),
            ("Another use is not this one", 1, [shared("lea", uses=("view", "statistics"), installed=[frost], _01={now: 60})], []),
            ("A game that the library lacks", 1, [
                shared("lea", installed=[absent, frost], _09={now: 60})], []),
            ("Rising: against the four weeks before; what did not rise is not in it", 1, [
                shared("lea", _01={now: 60}, _02={now: 60, old: 60}, _03={old: 60}),
                shared("ines", _01={now: 60}, _02={now: 60}), shared("mila", _02={now: 60, old: 60}, _04={now: 60})], []),
            ("Rising: a console that does not cover both periods whole is not counted", 1, [
                shared("lea", first="2026-W47", _01={now: 60}), shared("ines", partial=["2026-W45"], _02={now: 60}),
                shared("mila", _03={now: 60})], []),
            ("Installed: the base game, by account, without play", 1, [
                shared("lea", installed=[frost, copper]), shared("ines", installed=[copper]),
                {**shared("mila"), "apps": [{"title_id": moss, "app_id": "0100ABCD00030800", "type": "update", "version_code": 65536}]}], []),
            ("Downloaded: with downloads too, by that device, within the period", 1, [
                shared("lea", uses=both), shared("ines", uses=both), shared("mila")], [
                got("lea", frost, "2026-11-23"), got("lea", copper, "2026-12-20"), got("ines", copper, "2026-12-01"),
                got("lea", moss, "2026-11-22"), got("ines", moss, "2026-12-21"), got("mila", bay, "2026-12-01"),
                got("lea", bay, "2026-12-01", "b")]),
            ("The activity does not reach back to the period's start: no such list", 1, [
                shared("lea", uses=both, installed=[frost])], None)):
        kinds = telemetry.rankings([{**e, "uses": telemetry.in_effect(e["uses"], telemetry.USES, e["rankings_accounts"], accounts)}
                                    for e in shares], accounts, day, {("switch", t): n for t, n in library.items()}, downloads)
        counted.append({"name": name, "accounts": accounts, "entries": shares, "downloads": downloads,
                        "rankings": {k: [t for _, t in games] for k, games in kinds.items()}})
    period = [telemetry.week_of(m) for m in telemetry.period_of(day)]
    rankings = {"calculated": day.isoformat(), "period": {"first_week": period[0], "last_week": period[-1]},
                "library": [{"platform": "switch", "title_id": t, "name": n} for t, n in library.items()], "cases": counted}
    return {"about": "Telemetry (SPEC.md § 5.10). `minutes`: the minutes of a game in a week, by the document named, one "
                     "of `sent`: null when they are not known, which is never 0, and `whole` false when the week is not "
                     "covered whole. `plans`: from the handshake's `telemetry`, limits.telemetry_history_days (null: no "
                     "limit), limits.rankings_accounts (null: absent, which is 1) and what its user answered before (null: never asked; `told`: what the screen named), what a "
                     "client asks and what it may send. `documents`: what a server that asks for every section answers, "
                     "and what it keeps, before it leaves out the uses it does not make. `entries`: answers to GET "
                     "/v1/telemetry/{console}/{homebrew}, each of which a client reads. `rankings`: counted on the day "
                     "`calculated` over `period`, of the games of `library`, each needing `accounts` accounts: from "
                     "`entries` (what consoles sent, each with its account and the uses its user accepted, all offered by "
                     "the server) and `downloads` (of the accounts' activity, by day; null: kept for less than the "
                     "period), every list in its order and whole, before the 3 to 20 apps that a section holds.",
            "sent": {"play": doc, "no_play": no_play}, "minutes": minutes, "plans": plans, "documents": documents,
            "entries": entries, "rankings": rankings}


def asks_vectors():
    """What a server asks for, and a pairing that says where it stands (SPEC.md § 5.10, § 5.2)."""
    sections, uses = ["system", "apps", "play"], ["view", "statistics", "history"]
    plain = {"sections": sections, "uses": uses, "required": [], "proposed": []}
    asked = {**plain, "required": ["system", "view"], "proposed": ["play", "statistics"], "history_days": 365}
    reads = ["system", "play"]      # an app that reads no list of games
    cases = (
        ("No asks: the client asks once paired, as before", None, reads, None),
        ("Nothing required, something proposed: likewise", {"telemetry": {**plain, "proposed": ["play"]}}, reads, None),
        ("Something required, no answer yet: the screen first, no code", {"telemetry": asked}, reads, None),
        ("Accepted: what is required goes in agreed, nothing else", {"telemetry": asked}, reads,
         ["system", "view", "play"]),
        ("Refused: no code is asked for", {"telemetry": asked}, reads, []),
        ("One required choice refused is a refusal", {"telemetry": asked}, reads, ["view", "play", "statistics"]),
        ("A required section that the app does not read is no refusal",
         {"telemetry": {**asked, "required": ["system", "apps", "view"]}}, reads, ["system", "view"]),
        ("The app reads none of the required sections: the use alone",
         {"telemetry": {**asked, "required": ["apps", "view"]}}, ["play"], ["view"]),
        ("History required: the screen says for how long", {"telemetry": {**asked, "required": ["view", "history"]}},
         reads, ["view", "history"]),
        ("History required, without a limit", {"telemetry": {**plain, "required": ["view", "history"]}}, reads,
         ["view", "history"]),
        ("Rankings required, the number absent: 1",
         {"telemetry": {"sections": ["play"], "uses": ["rankings"], "required": ["rankings"], "proposed": []}}, reads,
         ["rankings"]),
        ("A required choice of a later version: the app is older, no code",
         {"telemetry": {**asked, "sections": [*sections, "controllers"], "required": ["view", "controllers"]}}, reads,
         ["view"]),
        ("A proposed choice of a later version is skipped",
         {"telemetry": {**asked, "uses": [*uses, "research"], "proposed": ["research", "play"]}}, reads,
         ["system", "view"]),
        ("A later member that requires something: the app is older",
         {"telemetry": plain, "sync": {"required": ["wishes"], "proposed": []}}, reads, None),
        ("A later member that requires nothing is skipped", {"telemetry": asked, "sync": {"required": [], "proposed": ["wishes"]}},
         reads, ["system", "view"]),
    )
    pairings = [{"name": n, "asks": a, "reads": r, "answer": w, **client.pairing_plan(a, r, w)} for n, a, r, w in cases]
    asked_services = {"required": ["app_backups"], "proposed": ["saves"]}
    both = ["app_backups", "saves", "messages"]        # an app that has them
    services = [{"name": n, "asks": a, "offers": o, "answer": w, **client.services_plan(a, o, w)} for n, a, o, w in (
        ("No service named: each is optional", {"telemetry": asked}, both, None),
        ("Only proposed: the client asks for its code", {"services": {"required": [], "proposed": ["saves"]}}, both, None),
        ("Required, no answer yet: the screen first, no code", {"services": asked_services}, both, None),
        ("Accepted: what is required goes in agreed_services, nothing else", {"services": asked_services}, both,
         ["app_backups", "saves"]),
        ("Refused: no code is asked for", {"services": asked_services}, both, ["saves"]),
        ("A required service that the app does not offer is no refusal", {"services": asked_services}, ["saves"], None),
        ("A required service of a later version: the app is older", {"services": {"required": ["wishes"], "proposed": []}},
         both, None),
        ("A required service that admits no requirement: the app is older",
         {"services": {"required": ["messages"], "proposed": []}}, both, ["messages"]),
        ("A proposed service of a later version is skipped", {"services": {"required": [], "proposed": ["wishes"]}},
         both, None))]
    service_requests = [{"name": n, "required": q, "scopes": sc, "agreed_services": a,
                         "lacks": telemetry.services_lacking(q, sc, a),
                         "status": 403 if telemetry.services_lacking(q, sc, a) else 200} for n, q, sc, a in (
        ("All of it", ["app_backups"], ["library", "app_backups"], ["app_backups"]),
        ("Without it", ["app_backups"], ["library", "app_backups"], []),
        ("No agreed_services at all, as an older client sends", ["app_backups", "saves"], ["library", "saves"], None),
        ("Its scope is not asked: not refused", ["app_backups"], ["library", "saves"], None),
        ("Nothing is required, nothing is sent", [], ["library", "saves"], None))]
    required = ["system", "view", "history"]
    requests = [{"name": n, "required": q, "agreed": a, "lacks": telemetry.lacking(q, a),
                 "status": 403 if telemetry.lacking(q, a) else 200} for n, q, a in (
        ("All of it", required, ["system", "view", "history"]),
        ("Without the section, which the app may not read", required, ["view", "history"]),
        ("Without a use", required, ["system", "view"]),
        ("No agreed at all, as an older client sends", required, None),
        ("More than is required", required, ["view", "history", "play", "statistics"]),
        ("Nothing is required, nothing is sent", [], None))]
    paired, by = datetime(2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc), datetime(2027, 1, 12, tzinfo=timezone.utc)

    def entry(uses=("view", "history"), refused=(), stopped=()):
        return {"uses": list(uses), "refused": list(refused), "stopped": list(stopped)}

    def stamp(moment):
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None

    devices = [{"name": n, "required": required, "entries": e, "paired": stamp(paired), "now": stamp(now),
                "held_from": stamp(h), "account": k, "meets": telemetry.meets(required, e),
                "held": telemetry.held(required, e, paired, now, h, k)} for n, e, now, h, k in (
        ("No entry, an hour after pairing: a day is given", [], paired + timedelta(hours=1), None, True),
        ("No entry, a day later", [], paired + timedelta(days=1), None, True),
        ("An entry with all of it", [entry()], paired + timedelta(days=3), None, True),
        ("A section the app does not read is absent, not refused", [entry()], paired + timedelta(days=3), None, True),
        ("A required section refused", [entry(refused=["system"])], paired + timedelta(days=3), None, True),
        ("A required section stopped at the server", [entry(stopped=["system"])], paired + timedelta(days=3), None, True),
        ("A required use not in effect", [entry(uses=["view"])], paired + timedelta(hours=2), None, True),
        ("Two apps of the console, one of which lacks a use", [entry(), entry(uses=["view"])],
         paired + timedelta(days=3), None, True),
        ("Paired before held_from, which has not come", [entry(uses=["view"])], paired + timedelta(days=3), by, True),
        ("held_from is past", [entry(uses=["view"])], by + timedelta(seconds=1), by, True),
        ("A token without the scope account can send nothing: never held", [], paired + timedelta(days=30), None, False))]
    polls = [{"name": n, "status": s, "body": b, "counted": left, **client.pairing_state(s, b, left)} for n, s, b, left in (
        ("Waiting, as the server says it", 202, {"schema": 1, "state": "waiting", "expires": 412}, 500),
        ("Someone gave the code", 202, {"schema": 1, "state": "seen", "expires": 300}, 301),
        ("An older server: no body, the client counts alone", 202, None, 587),
        ("A state of a later version is waiting", 202, {"schema": 1, "state": "signing_in", "expires": 90}, 91),
        ("No time left by the client's own count", 202, None, 0),
        ("A time that cannot be: the client keeps its own", 202, {"schema": 1, "state": "waiting", "expires": 86400}, 120),
        ("Paired", 200, {"schema": 1, "token": "et_example", "scopes": ["library"], "bound": True}, 40),
        ("Refused on the server's side", 410, {"schema": 1, "status": 410, "code": "gone", "pairing": "refused"}, 40),
        ("Expired", 410, {"schema": 1, "status": 410, "code": "gone", "pairing": "expired"}, 0),
        ("Gone, the server does not say how", 410, {"schema": 1, "status": 410, "code": "gone"}, 40))]
    return doc("asks", "What a server asks for (SPEC.md § 5.10) and where a pairing stands (§ 5.2). `pairings`: from the "
               "handshake's `asks` (null: absent), the sections that the app `reads` and its user's `answer` on the "
               "screen (the choices accepted, an empty list when they refused, null before they answered), what a client "
               "does before it asks for a code: the `screen` it shows first (null where it asks once paired, as before; "
               "`unread`: the required sections that this app does not read, which are not asked and are no refusal), "
               "whether it asks for a code (`pair`), what it sends in `agreed` (null: nothing), and `why` it never will "
               "(`older`: the server requires a choice that this version does not know; `refused`). `requests`: the "
               "required uses that a pairing request's `agreed` `lacks`, and the status of its answer: 403 is the code "
               "`agreement_required`; a section never lacks. `services`: likewise for `asks.services` (§ 5.12), from the "
               "services that the app `offers` and its user's `answer`, with what it sends in `agreed_services`. "
               "`service_requests`: the required services that a pairing request with these `scopes` and "
               "`agreed_services` `lacks`, and the status of its answer. `devices`: whether a device `meets` what is `required`, by "
               "the entries that it sent last (their uses in effect, their sections refused and stopped), and whether a "
               "server may hold it (`held`) at `now`, paired at `paired`, with the handshake's `held_from` (null: "
               "none) and a token that has the scope `account` or not. `polls`: what a client shows from a poll's "
               "status, its body (null: none) and the seconds left by its own count, `counted`: `state` and `left` (null once "
               "it is over).", pairings=pairings, requests=requests, services=services, service_requests=service_requests, devices=devices, polls=polls)


def transfer_vectors():
    pace = [{"name": n, "value": v, "reads": client.read_pace(v)} for n, v in (
        ("Absent", None), ("Limited, and no more said", "limited"),
        ("A limit on the account, for three hours and a half", "limited;on=account;for=12600"),
        ("A limit on this device", "limited;on=device"), ("Spaces where RFC 9651 allows them", " limited;  on=account; for=60 "),
        ("Busy", "busy"), ("Cold", "cold"), ("A word to come: nothing said", "throttled;for=60"),
        ("Words are in lower case", "Limited"), ("A string is no word", '"limited"'), ("Empty", ""),
        ("Two words: not an Item", "cold, limited"), ("Not of the form", "limited;;for=60"),
        ("A space before a parameter's semicolon: not of the form", "limited ;for=60"),
        ("A parameter to come: left out, whatever its type", 'limited;why="evening; or so";rate=1.5;soft;for=60'),
        ("`on` of another word: left out", "limited;on=family;for=60"), ("`on` as a string: left out", 'limited;on="account"'),
        ("`for` of 0: left out", "limited;for=0"), ("`for` below 0: left out", "limited;for=-60"),
        ("`for` of a week", "limited;for=604800"), ("`for` of more than a week: left out", "limited;for=604801"),
        ("`for` that is no integer: left out", "limited;on=account;for=60.5"),
        ("A parameter twice: the last", "limited;for=60;for=90"), ("Parameters that go with limited alone", "busy;on=account;for=60"),
        ("256 bytes", "limited;x=" + "a" * 246), ("257 bytes: too long", "limited;x=" + "a" * 247))]

    def got(seconds=100, size=1_000_000_000, link="wifi", bars=None, onto="card", **spent):
        return {"bytes": size, "seconds": seconds, "spent": spent, **({"link": link} if link else {}),
                **({"bars": bars} if bars is not None else {}), **({"storage": onto} if onto else {})}
    causes = [{"name": n, "download": d, "cause": client.slowed_by(d)} for n, d in (
        ("70 % of the time: the network", got(network=70, processing=20, storage=10)),
        ("Just under: none", got(network=69, processing=21, storage=10)),
        ("The server said that it limits", got(network=10, limited=80, storage=10)),
        ("Waiting for two reasons, neither enough: none", got(network=40, limited=50, storage=10)),
        ("Busy", got(busy=90, storage=10)), ("Cold", got(cold=75, network=20)), ("The card", got(network=10, storage=85)),
        ("The console", got(processing=95)), ("Nothing measured: none", got()))]
    sections = [{"name": n, "downloads": d, "groups": client.transfer_groups(d)} for n, d in (
        ("None", []),
        ("Too small, too short, and just enough", [
            got(size=199_999_999, network=100), got(59, network=59), got(60, 200_000_000, network=60)]),
        ("One group, its medians the lower of the two in the middle", [
            got(100, 900_000_000, bars=3, network=90), got(100, 1_100_000_000, bars=1, network=90),
            got(100, 1_300_000_000, bars=2, storage=90), got(100, 1_500_000_000, bars=2, network=50, storage=40)]),
        ("By link and by storage", [
            got(bars=0, network=90), got(link="wired", onto="internal", processing=80), got(link="wired", limited=80),
            got(link="wired", onto="internal", network=10)]),
        ("A link and a storage that are not known, and bars that go with Wi-Fi alone", [
            got(link=None, onto=None, network=90), got(link="wired", bars=2, network=90)]),
        ("A rate of two digits, a half up", [got(1000, 9_450_000_000)]), ("A rate that gains a digit", [got(1000, 9_960_000_000)]),
        ("A slow one", [got(3_000_000, 200_000_000, busy=3_000_000)]))]

    group = {"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000, "slowed_by": {"network": 8, "limited": 2}}
    wired = {"link": "wired", "storage": "internal", "downloads": 1, "rate": 31000000, "slowed_by": {}}

    def of(*groups, **more):
        return {"first_week": "2026-W49", "last_week": "2026-W52", "groups": list(groups), **more}
    received = []
    for name, sent, code in (
            ("Two groups", of(group, wired), None), ("No download", of(), None),
            ("Neither link nor storage known", of({k: wired[k] for k in ("downloads", "rate", "slowed_by")}), None),
            ("4 weeks over the end of a year", of(group, first_week="2026-W51", last_week="2027-W01"), None),
            ("5 weeks", of(group, first_week="2026-W48"), 400), ("The weeks the wrong way round", of(first_week="2027-W01"), 400),
            ("Fields to come: not kept", of({**group, "band": "5"}, network="Example Wi-Fi"), None),
            ("A cause to come: left out", of({**group, "slowed_by": {"network": 8, "future": 3}}), None),
            ("A link to come: its group is left out", of({**wired, "link": "future"}, group), None),
            ("A storage to come: its group is left out", of(group, {**wired, "storage": "future"}), None),
            ("A group twice", of(wired, wired), 400), ("Bars by cable", of({**wired, "bars": 2}), 400),
            ("4 bars", of({**group, "bars": 4}), 400), ("More causes than downloads", of({**group, "slowed_by": {"network": 13}}), 400),
            ("As many causes as downloads", of({**group, "slowed_by": {"network": 6, "cold": 6}}), None),
            ("A cause of 0 downloads", of({**group, "slowed_by": {"network": 0}}), 400),
            ("A group of 0 downloads", of({**wired, "downloads": 0}), 400), ("Without a rate", of({k: v for k, v in group.items() if k != "rate"}), 400),
            ("Without its groups", {"first_week": "2026-W49", "last_week": "2026-W52"}, 400)):
        try:
            result = {"kept": telemetry.read_transfers(sent)}
        except telemetry.Refused as e:
            result = {"status": e.status, "code": e.code}
        assert result.get("status") == code, (name, result)
        received.append({"name": name, "transfers": sent, **result})
    return {"about": "What slows a download (SPEC.md § 5.10, § 6.7). `pace`: the value of the header Lantern-Pace (null: "
                     "absent) and what a client reads of it, null for nothing. `causes`: a download, with the seconds it "
                     "lasted and those `spent` on each cause, and the one that slowed it, null for none. `sections`: "
                     "downloads of the weeks covered, all from this server, and the `groups` of the section `transfers` made "
                     "of them, in the order of their first download, which has no meaning. `received`: a section `transfers` "
                     "sent, and what a server keeps of it, or the status and the code it answers.",
            "pace": pace, "causes": causes, "sections": sections, "received": received}


def maintenance_vectors():
    now = "2026-12-28T21:30:00Z"
    at = datetime.fromisoformat(now.replace("Z", "+00:00"))
    start, end = "2026-12-28T21:00:00Z", "2026-12-28T22:30:00Z"
    on, planned = {"active": True, "start": start, "retry": 412}, {"active": False, "start": "2026-12-29T21:00:00Z"}
    cases = [{"name": n, "maintenance": m, "reads": client.read_maintenance(m, at)} for n, m in (
        ("Absent", None), ("Under way, with everything", {**on, "end": end, "text": "The shelf moves to a larger disk.", "open": ["events", "peers"]}),
        ("Under way, and no more said", {"active": True, "retry": 60}), ("Planned", {**planned, "end": "2026-12-29T22:00:00Z", "text": "Tomorrow."}),
        ("Planned, without an end", planned), ("Planned without a start: absent", {"active": False, "end": end}),
        ("Planned, a start with an offset: absent", {"active": False, "start": "2026-12-29T22:00:00+01:00"}),
        ("Planned, a start on no day: absent", {"active": False, "start": "2026-02-30T21:00:00Z"}),
        ("Planned, its start past by a clock: still planned", {"active": False, "start": start}),
        ("Not an object: absent", True), ("Without active: absent", {"start": start, "retry": 412}),
        ("active is a number: absent", {**on, "active": 1}), ("Under way, a start that is no time: left out", {**on, "start": "tonight"}),
        ("An end that is past: left out", {**on, "end": "2026-12-28T21:29:59Z"}), ("An end that is now: left out", {**on, "end": now}),
        ("An end before its start: left out", {**planned, "end": end}), ("An end that is no time: left out", {**on, "end": 1798497000}),
        ("Times with a fraction of a second", {**on, "start": "2026-12-28T21:00:00.250Z", "end": "2026-12-28T22:30:00.5Z"}),
        ("Without retry: 600", {"active": True, "start": start}), ("A retry of 0: 600", {**on, "retry": 0}),
        ("A retry of an hour", {**on, "retry": 3600}), ("A retry of more than an hour: 600", {**on, "retry": 3601}),
        ("A retry that is a text: 600", {**on, "retry": "412"}), ("A retry that is true: 600", {**on, "retry": True}),
        ("A text of 512 bytes", {**on, "text": "é" * 256}), ("A text of 513 bytes: left out", {**on, "text": "é" * 256 + "."}),
        ("An empty text: left out", {**on, "text": ""}), ("A text that is a list: left out", {**on, "text": ["Soon"]}),
        ("A family to come in open: kept", {**on, "open": ["peers", "holograms"]}), ("open is a text: none", {**on, "open": "peers"}),
        ("open holds a number: none", {**on, "open": ["peers", 1]}), ("open of 33 families: none", {**on, "open": [f"family_{i}" for i in range(33)]}),
        ("open and retry go with one under way alone", {**planned, "open": ["peers"], "retry": 60}),
        ("A field to come: left out", {**on, "why": "disk"}))]
    ask = [{"name": n, "maintenance": m, "family": f, "waited": w, "may": client.may_ask(client.read_maintenance(m, at), f, w)}
           for n, m, f, w in (
        ("No maintenance", None, "library", 0), ("Planned", planned, "library", 0), ("Too soon", on, "library", 411),
        ("Once retry has passed", on, "library", 412), ("A family left open", {**on, "open": ["peers"]}, "peers", 0),
        ("Another one", {**on, "open": ["peers"]}, "library", 0))]
    return {"about": "A server's maintenance (SPEC.md § 4.4). `cases`: the handshake's `maintenance` (null: absent), and what a client "
                     "reads of it when the server's clock says `now` (null: nothing). `ask`: whether a client may call a route of "
                     "`family`, `waited` seconds after it read `maintenance`, without its user asking.",
            "now": now, "cases": cases, "ask": ask}


def queue_vectors():
    place = {"state": "waiting", "position": 4, "wait": 360, "retry": 30, "keep": 900}
    cases = [{"name": n, "queue": q, **({"retry_after": after[0]} if after else {}), "reads": client.read_queue(q, *after)} for n, q, *after in (
        ("Absent", None), ("Waiting, with everything", {**place, "priority": True, "passes": 2}), ("Waiting, and no more said", {"state": "waiting", "retry": 60, "keep": 900}),
        ("No place, and none to wait for", {"state": "free", "passes": 1}), ("No place, and the line is open", {"state": "full", "position": 12, "wait": 1500}),
        ("Its turn", {"state": "turn"}), ("A state to come: absent", {"state": "paused", "retry": 30}), ("Without a state: absent", {"position": 4}),
        ("Not an object: absent", 4), ("A place of 0: left out", {**place, "position": 0}), ("A place that is a text: left out", {**place, "position": "4"}),
        ("A place that is true: left out", {**place, "position": True}), ("A wait of 0", {**place, "wait": 0}), ("A wait of a week", {**place, "wait": 604800}),
        ("A wait of more than a week: left out", {**place, "wait": 604801}), ("A wait that is no whole number: left out", {**place, "wait": 359.5}),
        ("A retry of 5 minutes", {**place, "retry": 300}), ("A retry of more: 60", {**place, "retry": 301}), ("A retry of 0: 60", {**place, "retry": 0}),
        ("Without keep: twice retry", {"state": "waiting", "retry": 45}), ("A keep below a minute: twice retry", {**place, "keep": 59}),
        ("A priority that is 1: none", {**place, "priority": 1}), ("Passes below 0: left out", {**place, "passes": -1}),
        ("A place told with its turn: left out", {"state": "turn", "position": 1, "wait": 0, "retry": 5}),
        ("A field to come: left out", {**place, "why": "evening"}),
        ("In a 503 queued", place, 30), ("In a 503 queued, without retry: its Retry-After", {"state": "waiting", "position": 2, "keep": 900}, 45),
        ("A 503 queued without its member: a wait of its Retry-After", None, 45), ("Neither said: a minute", None, "soon"),
        ("A 503 queued whose member has a state to come: a wait of its Retry-After", {"state": "paused"}, 45),
        ("A 503 queued whose member says that it is its turn: a wait of its Retry-After", {"state": "turn"}, 45))]
    ask = [{"name": n, "queue": q, "waited": w, "told": told, "may": client.may_take(client.read_queue(q), w, told)} for n, q, w, told in (
        ("Nothing known of a line", None, 0, False), ("Too soon", place, 29, False), ("Once retry has passed", place, 30, False),
        ("Told by the event turn", place, 3, True), ("Its turn", {"state": "turn"}, 0, False), ("The line is open, and it has no place: it takes one", {"state": "full"}, 0, False))]
    return {"about": "The line for files (SPEC.md § 25). `cases`: the document of GET <base>/v1/queue or, with `retry_after`, the member "
                     "`queue` of a 503 `queued` whose Retry-After that is (null: absent), and what a client reads of it (null: nothing). "
                     "`ask`: whether a client may ask for a file's bytes `waited` seconds after it read `queue`, `told` whether the event "
                     "`turn` came since.",
            "cases": cases, "ask": ask}


def companion_vectors():
    home, far, other = "6f1c2a8e-4b7d-4e2a-9c31-8d5e2f0a7b14", "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f", "c3a1f0de-52b7-4d18-8f4e-6a9b1c2d3e4f"
    key, another = "4a5fd3e0c1b28796a5f4e3d2c1b0a9f8e7d6c5b4a39281706f5e4d3c2b1a0918", "3a7bd3e2b4c1f0a9e8d7c6b5a4938271605f4e3d2c1b0a9f8e7d6c5b4a392817"
    item = {"uid": far, "name": "Holiday house", "urls": ["https://holidays.example.org", "https://192.168.8.20:8443"], "spki": key}
    plain = {"uid": other, "name": "Data centre shelf", "urls": ["https://shelf.example.net"]}

    def without(k):
        return {n: v for n, v in item.items() if n != k}
    lists = [{"name": n, "document": d, "reads": companions.read_companions(d)} for n, d in (
        ("Two companions", {"schema": 1, "items": [item, plain]}), ("None", {"schema": 1, "items": []}), ("No list", {"schema": 1}),
        ("Not an object", [item]), ("An item that is a text: left out", {"schema": 1, "items": ["shelf", plain]}),
        *((f"Without {k}: left out", {"schema": 1, "items": [without(k), plain]}) for k in ("uid", "name", "urls")),
        ("Without spki: a CA vouches for it", {"schema": 1, "items": [without("spki")]}),
        *((f"{what}: left out, never read as one without", {"schema": 1, "items": [{**item, "spki": v}, plain]}) for what, v in (
            ("An spki in upper case", key.upper()), ("An spki too short", key[:32]), ("An spki that is null", None))),
        *((f"{what}: that address is left out", {"schema": 1, "items": [{**item, "urls": [u, "https://holidays.example.org"]}]}) for what, u in (
            ("Plain HTTP", "http://192.168.8.20:8080"), ("A path", "https://holidays.example.org/lantern"), ("A slash at the end", "https://holidays.example.org/"),
            ("A user", "https://lea@holidays.example.org"), ("A query", "https://holidays.example.org?a=1"), ("Port 0", "https://holidays.example.org:0"),
            ("A port above 65535", "https://holidays.example.org:65536"), ("Upper case", "https://Holidays.example.org"), ("Not a text", 4))),
        ("An IPv6 address", {"schema": 1, "items": [{**item, "urls": ["https://[2001:db8::20]:8443"]}]}),
        ("No address of the form: left out", {"schema": 1, "items": [{**item, "urls": ["http://192.168.8.20"]}]}),
        ("A uid of version 1: left out", {"schema": 1, "items": [{**item, "uid": "0b8e4c12-7a3d-1f65-9e21-5c7d8a9b0e3f"}]}),
        ("A uid twice: the first", {"schema": 1, "items": [item, {**plain, "uid": far}]}),
        ("A field to come: left out", {"schema": 1, "items": [{**plain, "country": "none"}]}))]
    items = [item, plain]
    offers = [{"name": n, "known": known, "refused": refused, "by_companion": by, "offers": companions.to_offer(items, known, refused, by)}
              for n, known, refused, by in (
        ("Neither known", [home], [], False), ("One known already, by any way", [home, far], [], False), ("One refused before", [home], [other], False),
        ("Both known", [home, far, other], [], False), ("Named by a server known only as a companion", [home], [], True))]
    redeem = [{"name": n, "companion": c, "uid": uid, "presented": presented, "vouched": vouched,
               "may": companions.may_redeem(c, uid, presented, vouched)} for n, c, uid, presented, vouched in (
        ("The key and the uid named", item, far, key, False), ("Another key", item, far, another, False),
        ("Another key, that a CA vouches for", item, far, another, True), ("The key named, and another uid", item, home, key, True),
        ("Without spki, and a CA vouches for it", plain, other, another, True), ("Without spki, and no CA does", plain, other, another, False),
        ("Without spki, and another uid", plain, far, another, True))]
    opens = [{"name": n, "token": t, "opens": server_companions.may_open(t["scopes"], t.get("rating_cap"))} for n, t in (
        ("The scopes of the token", {"scopes": ["library", "saves"]}), ("Never admin", {"scopes": ["library", "admin", "messages"]}),
        ("Its rating cap", {"scopes": ["library"], "rating_cap": {"age": 12, "unrated": "hide"}}),
        ("Its rating cap, of a system", {"scopes": ["library"], "rating_cap": {"system": "PEGI", "rating": "12"}}))]
    moved = [{"name": n, "pinned": pinned, "uid": home, "said": said, "presented": presented, "vouched": vouched,
              "does": companions.at_new_address(pinned, home, said, presented, vouched)} for n, pinned, said, presented, vouched in (
        ("The key pinned", key, home, key, False), ("Another key", key, home, another, False), ("Another key, that a CA vouches for", key, home, another, True),
        ("The key pinned, and another uid", key, far, key, False), ("None pinned, and a CA vouches for it", None, home, another, True),
        ("None pinned, and no CA does", None, home, another, False))]
    return {"about": "A server's companions (SPEC.md § 26). `lists`: the document of GET <base>/v1/companions, and the items a client reads of "
                     "it. `offers`: of `items`, the uids that a client offers its user, by the servers it knows, the uids refused, and whether "
                     "the server that names them is known only as a companion. `redeem`: whether the code of an invitation may go to a server "
                     "whose handshake says `uid` and whose connection has the key `presented`, `vouched` whether the CA store takes its "
                     "certificate. `opens`: what a server asks of a companion for a device, by its token. `moved`: what a client does at another "
                     "address of a server that it has: use it, ask its user, or stop; `pinned` is the key it kept, null without one.",
            "lists": lists, "items": items, "offers": offers, "redeem": redeem, "opens": opens, "moved": moved}


def as_headers(values):
    """A request's headers as a server reads them: their names in any case."""
    out = Message()
    for name, value in values.items():
        out[name] = value
    return out


def offline_vectors():
    now, day, other_uid = CREATED, 86400, "00000000-0000-4000-8000-000000000000"
    key, device, thief = server_ed25519.public_key(GRANT_SEED), client.ed25519_public(SEED), client.ed25519_public(AUTHOR)
    lists = {n: sorted(hashlib.sha256(b"Lantern vectors' file %d" % i).hexdigest() for i in range(n)) for n in (0, 1, 2, 3, 5, 8)}
    trees = [{"files": files, "root": client.files_root(files), "proofs": [client.file_proof(files, f) for f in files]}
             for files in lists.values()]
    files = lists[5]

    def permit(seed=GRANT_SEED, **more):
        return offline.make(seed, {"account": "a_7Qm2Zt9wK4", "count": len(files), "exp": now + 6 * day, "iat": now - day, "key": b64(device),
                                   "purpose": offline.PERMIT, "root": client.files_root(files), "uid": GRANT_UID, **more})
    good = permit()
    payload, signature = good.split(".")
    stretched = client.b64url(client.canonical({**json.loads(offline.unb64url(payload)), "exp": now + 60 * day})) + "." + signature

    reads = []
    for name, text, listed, bound, problem in (
            ("Kept", good, files, device, None),
            ("An exp put off, the signature kept", stretched, files, device, "the permit is not one that this server signed"),
            ("Signed by another key", permit(AUTHOR), files, device, "the permit is not one that this server signed"),
            ("Another server's", permit(uid=other_uid), files, device, "the permit is not one that this server signed"),
            ("A card given as a permit", permit(purpose=offline.CARD), files, device, "the permit is not one that this server signed"),
            ("Bound to another key", good, files, thief, "the permit is bound to another key"),
            ("Past", permit(exp=now - 1), files, device, "the permit is past its end, or longer than offline.lifetime"),
            ("Good for longer than offline.lifetime", permit(exp=now + 7 * day), files, device,
             "the permit is past its end, or longer than offline.lifetime"),
            ("A list out of order", good, files[::-1], device, "the list is not of SHA-256, each once, in order"),
            ("A list with one file less", good, files[:-1], device, "the list is not the permit's"),
            ("A list with another file", good, sorted([*files[1:], "f" * 64]), device, "the list is not the permit's")):
        assert client.permit_problem({"permit": text}, listed, GRANT_UID, key, bound, 7 * day, now) == problem, name
        reads.append({"name": name, "permit": text, "files": listed, "device_key": b64(bound), "problem": problem})

    def withdrew(iat=now - 60, keys=None, gone=None, seed=GRANT_SEED, uid=GRANT_UID):
        return offline.sign_withdrawn(seed, uid, iat, keys or {}, gone or {})
    uri = "https://north.example.org/lantern/v1/blobs/sha256/"
    mine, wanted = client.key_thumbprint(device), files[3]
    holds, north = [], "4a5fd3e0" * 8

    def request(name, why, sha=wanted, text=good, seed=SEED, created=now, named=None, withdrawn=None, time=None, nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A",
                proof=None, method="GET", asked=None, account=None, holder_spki=north, holder_names=(), signed_for=north):
        """One request at a holder: `sha`, the file of its path; `asked`, that of the address it was signed for."""
        headers = client.permit_headers(seed, text, files, sha if sha in files else wanted, method, uri + (asked or sha), signed_for, created, nonce)
        if named:       # signed over less than § 27.4 says
            headers.update(client.sign(seed, method, uri + sha, created=created, nonce=nonce, named=[(n, headers[h]) for n, h in named]))
        if proof is not None:
            headers.update(client.sign(seed, method, uri + sha, created=created, nonce=nonce,
                                       named=[("lantern-permit", text), ("lantern-proof", proof), ("lantern-holder", north)]), **{"Lantern-Proof": proof})
        list_ = withdrawn or withdrew()
        holder = offline.Holder(GRANT_UID, key, lambda: (200, list_, time or now), account=account, spki=holder_spki, hosts=holder_names,
                                clock=lambda: now, monotonic=lambda: 0)
        got = holder.why_not(method, uri + sha, as_headers(headers), sha)
        assert (got is None) == (why is None), f"{name}: {got}"
        holds.append({"name": name, "method": method, "uri": uri + sha, "sha256": sha, "headers": headers, "withdrawn": list_,
                      "server_time": time or now, "account": account, "holder_spki": holder_spki, "holder_names": list(holder_names), "serves": got is None, **({"why": why} if why else {})})
    request("Serves", None)
    request("A HEAD", None, method="HEAD")
    request("The first of the list", None, files[0])
    request("The last of the list", None, files[4])
    request("For the devices of its own account", None, account="a_7Qm2Zt9wK4")
    request("Of another account than the one it serves", "L-27.5-6", account="b_7Qm2Zt9wK4")
    request("In its last second", None, text=permit(exp=now))
    request("Past", "L-27.4-2", text=permit(exp=now - 1))
    request("Past by the server's last time, not by the holder's late clock", "L-27.4-2", text=permit(exp=now + 100), time=now + 200, created=now + 200)
    request("Signed by another key than its server's", "L-27.4-1", text=permit(AUTHOR))
    request("An exp put off, the signature kept", "L-27.4-1", text=stretched)
    request("Another server's", "L-27.4-1", text=permit(uid=other_uid))
    request("A payload with a key too many", "L-27.4-1", text=permit(admin="yes"))
    request("A statement of another purpose", "L-27.4-1", text=permit(purpose=offline.CARD))
    request("Not a permit", "L-27.4-1", text="not-a-permit")
    request("Copied: signed by a key that is not the permit's", "L-27.4-3", seed=AUTHOR)
    request("Signed 301 seconds ago", "L-27.4-3", created=now - 301)
    request("Signed 300 seconds ago", None, created=now - 300)
    request("Signed for another address", "L-27.4-3", asked=files[2])
    request("The permit left out of the signature", "L-27.4-3", named=[("lantern-proof", "Lantern-Proof"), ("lantern-holder", "Lantern-Holder")])
    request("The proof left out of the signature", "L-27.4-3", named=[("lantern-permit", "Lantern-Permit"), ("lantern-holder", "Lantern-Holder")])
    request("The holder left out of the signature", "L-27.4-3", named=[("lantern-permit", "Lantern-Permit"), ("lantern-proof", "Lantern-Proof")])
    request("Made for another holder, which sent it on", "L-27.4-11", signed_for="77ab01c4" * 8)
    request("Made over plain HTTP, sent on to a holder on HTTPS", "L-27.4-11", signed_for=None)
    request("A mirror that goes by its name, its certificate changed", None, signed_for="77ab01c4" * 8, holder_names=["north.example.org"])
    request("A mirror that goes by its name, asked by another", "L-27.4-11", signed_for="77ab01c4" * 8, holder_names=["south.example.org"])
    request("A file that is not in the list, with another's proof", "L-27.4-4", "0" * 64)
    request("Another place, the same path", "L-27.4-4", proof=client.file_proof(files, wanted).replace("3;", "2;"))
    request("A place beyond the list", "L-27.4-4", proof=client.file_proof(files, wanted).replace("3;", "7;"))
    request("A path cut short", "L-27.4-4", proof="3;path=::")
    request("A path that is no whole number of hashes", "L-27.4-4", proof=f"3;path=:{b64(bytes(33))}:")
    request("The device withdrawn since", "L-27.4-5", withdrawn=withdrew(keys={mine: now - 100}))
    request("The device withdrawn in the second of iat", "L-27.4-5", withdrawn=withdrew(keys={mine: now - day}))
    request("The device withdrawn before iat: paired again", None, withdrawn=withdrew(keys={mine: now - day - 1}))
    request("Another device withdrawn", None, withdrawn=withdrew(keys={client.key_thumbprint(thief): now - 100}))
    request("The file withdrawn since", "L-27.4-5", withdrawn=withdrew(gone={wanted: now - 100}))
    request("Another file withdrawn", None, withdrawn=withdrew(gone={files[2]: now - 100}))
    request("A list of what was withdrawn that another key signed", "L-27.4-6", withdrawn=withdrew(seed=AUTHOR))
    request("Another server's list of what was withdrawn", "L-27.4-6", withdrawn=withdrew(uid=other_uid))

    # Visits of a holder to its server, a request after each.
    revoked, clean = withdrew(now - 50, {mine: now - 50}), withdrew(now - 60)
    visits = []
    for name, steps in (
            ("The server stops: the last list holds", [(0, 200, clean, True), (61, None, None, True), (7200, None, None, True)]),
            ("It fails with a 5xx: the same", [(0, 200, clean, True), (61, 503, None, True)]),
            ("Never a list: nothing on a permit", [(0, None, None, False), (30, 200, clean, False), (60, 200, clean, True)]),
            ("Withdrawn: seen at the next visit, a minute later", [(0, 200, clean, True), (59, 200, revoked, True), (60, 200, revoked, False)]),
            ("An older list does not replace the one it has", [(0, 200, revoked, False), (60, 200, clean, False)]),
            ("Refused by the server: nothing on a permit, until it takes it again", [(0, 200, clean, True), (60, 401, None, False), (120, None, None, False), (180, 200, clean, True)])):
        at, answer = [0], [None]
        holder = offline.Holder(GRANT_UID, key, lambda answer=answer: answer[0], spki=north,
                                clock=lambda at=at: now + at[0], monotonic=lambda at=at: at[0])
        rows = []
        for i, (t, status, doc_, serves) in enumerate(steps):
            at[0], answer[0] = t, (status, doc_, now + t if status == 200 else None)
            headers = client.permit_headers(SEED, good, files, wanted, "GET", uri + wanted, north, now + t, f"the-visit-nonce-{i:06d}")
            got = holder.why_not("GET", uri + wanted, as_headers(headers), wanted)
            assert (got is None) == serves, f"{name}, {t}: {got}"
            rows.append({"after": t, "status": status, "withdrawn": doc_, "headers": headers, "serves": serves})
        visits.append({"name": name, "holder_spki": north, "uri": uri + wanted, "sha256": wanted, "steps": rows})

    peer, spki = "0d9b7c52-3e18-4f6a-8b21-5c7d9e0f1a23", "77ab01c4" * 8

    def card(seed=GRANT_SEED, **more):
        return offline.make(seed, {"exp": now + 6 * day, "iat": now - day, "peer": peer, "purpose": offline.CARD, "spki": spki,
                                   "uid": GRANT_UID, **more})
    cards = []
    for name, text, shown, ok in (
            ("Vouched for", card(), spki, True), ("Another certificate on the connection", card(), "0" * 64, False), ("Over plain HTTP", card(), None, False),
            ("Past", card(exp=now - 1), spki, False), ("Another peer's", card(peer=other_uid), spki, False), ("Another server's", card(uid=other_uid), spki, False),
            ("Signed by another key", card(AUTHOR), spki, False), ("A permit given as a card", good, spki, False), ("None", None, spki, False)):
        assert client.vouched_for(text, GRANT_UID, key, peer, shown, now) == ok, name
        cards.append({"name": name, "card": text, "peer": peer, "presented_spki": shown, "vouched_for": ok})
    server = [{"status": s, "code": c, "does": client.without_server(s, c)} for s, c in (
        (200, None), (None, None), (500, "internal"), (502, None), (503, "unavailable"), (503, "maintenance"), (503, "queued"), (401, "unauthorized"),
        (403, "account_frozen"), (403, "forbidden"), (404, "not_found"), (429, "slow_down"))]
    holders = [{"status": s, "signed_at": now, "date": d, "again": again, "does": client.after_holder(s, now, d, again)} for s, d, again in (
        (200, now, False), (206, now + 900, False), (403, now + 10, False), (403, now + 300, False), (403, now + 301, False), (403, now - 301, False),
        (403, now + 900, True), (403, None, False), (404, now + 900, False), (429, now, False), (503, now, False))]
    return doc("offline", "What a server signs for when it is away (SPEC.md § 27), at `time`. `trees`: lists of files, the root of each and "
               "Lantern-Proof for each file (§ 27.2, § 27.4). `permits`: what a client finds wrong with a permit and its list, null when it keeps "
               "them. `requests`: what a holder decides, its clock at `time`, its server having just answered with `withdrawn` at `server_time`; "
               "`account`: the only one that it serves, null for all; `holder_spki`: the fingerprint of its certificate; `holder_names`: the names that a mirror goes by instead, if any; `why`: the rule that a refusal follows, never told to the client. `visits`: a "
               "holder's questions to its server, `after` seconds after `time`: the answer that the server would give then, whether asked or not "
               "(status null: none), and whether it serves the request. `cards`: whether a client sends its permit to a peer (§ 27.5). `server` "
               "and `holders`: what a client does of an answer of its server, of a holder (§ 27.6).",
               time=now, uid=GRANT_UID, lifetime=7 * day, key={"seed": GRANT_SEED.hex(), "public_key": b64(key)},
               device={"seed": SEED.hex(), "public_key": b64(device), "keyid": mine},
               payload=offline.unb64url(payload).decode(), permit=good, trees=trees, permits=reads, requests=holds, visits=visits, cards=cards,
               server=server, holders=holders)


def pickup_vectors():
    steps = [{"from": a, "to": b, **({"reason": why} if why else {}), "server": server_pickups.step(a, b, why)}
             for a, b, why in [(a, b, "space" if b == "failed" else None) for a in server_pickups.STATES
                               for b in server_pickups.STATES]
             + [("queued", "failed", None), ("queued", "failed", "whim"), ("waiting", "seen", "space"),
                ("waiting", "eaten", None), ("queued", "failed", "other")]]
    one = {"id": "pk_81", "platform": "switch", "title_id": "0100ABCD00010000", "name": "Frostline Tales",
           "console": "d_4kP9", "state": "waiting"}
    me = {"console": "d_4kP9", "accept": "ask", "capped": False, "held": []}
    cases = [{"name": n, "pickup": p, **m, "does": pickups.pickup_action(p, m["console"], m["accept"], m["capped"], m["held"])}
             for n, p, m in (
        ("Asked", one, me), ("Seen, and not answered yet", {**one, "state": "seen"}, me),
        ("Put in the queue without asking", one, {**me, "accept": "auto"}),
        ("auto, with a rating cap: asked", one, {**me, "accept": "auto", "capped": True}),
        ("The console accepts none", one, {**me, "accept": "none"}), ("What it accepts is not known", one, {**me, "accept": "always"}),
        ("Already installed", one, {**me, "held": ["0100ABCD00010000"]}),
        ("Already installed, and none accepted", one, {**me, "accept": "none", "held": ["0100ABCD00010000"]}),
        ("Another console's", {**one, "console": "d_7mQ2"}, {**me, "accept": "auto"}),
        ("In the queue already", {**one, "state": "queued"}, me), ("Declined", {**one, "state": "declined"}, me),
        ("Expired", {**one, "state": "expired"}, me), ("In a state to come", {**one, "state": "paused"}, {**me, "accept": "auto"}),
        ("Without a title id", {k: v for k, v in one.items() if k != "title_id"}, me),
        ("An update's id", {**one, "title_id": "0100ABCD00010800"}, me), ("An id in lower case", {**one, "title_id": "0100abcd00010000"}, me),
        ("Of the web, which installs nothing", {**one, "platform": "web", "title_id": "x"}, me),
        ("Of a platform without a profile", {**one, "platform": "wiiu", "title_id": "00050000101C9400"}, me),
        ("Not an object", "pk_81", me), ("A field to come", {**one, "launch": True}, me))]
    return {"about": "Games left for a console (SPEC.md § 23). `steps`: what a server does when the console of a pickup in the state "
                     "`from` says `to`: change, same (200, nothing changed), conflict (409) or bad (400). `cases`: what a client on "
                     "`console` does with a pickup it reads: `accept` is its user's choice there, `capped` whether its token has a "
                     "rating cap, `held` the title ids installed; skip (nothing), decline, installed (say so), ask or queue.",
            "steps": steps, "cases": cases}


def link_vectors():
    a, b, state = "0100ABCD00010000", "0100ABCD00020000", "n5Yw0Kq2Zr8Tb1Lx7cVd3f"

    def title(query):
        got = links.read_title(query, ls.title_id_ok)
        return got and {"platform": got[0], "title_ids": got[1]}

    def share(query):
        got = links.read_share(query)
        return got and dict(zip(("platform", "origin", "state"), got, strict=True))
    titles = [{"name": n, "query": q, "reads": title(q)} for n, q in (
        ("One game", f"platform=switch&title_id={a}"), ("Two regions", f"platform=switch&title_id={a},{b}"),
        ("Two, the comma escaped", f"title_id={a}%2C{b}&platform=switch"),
        ("Another parameter: ignored", f"platform=switch&title_id={a}&utm_source=x&next=https://games.example.org"),
        ("An Android app", "platform=android&title_id=org.example.frostlinetales"), ("A platform without a profile", "platform=wiiu&title_id=00050000101C9400"),
        ("Without a platform", f"title_id={a}"), ("Without a title", "platform=switch"), ("An empty title", "platform=switch&title_id="),
        ("The platform twice", f"platform=switch&platform=switch&title_id={a}"), ("The title twice", f"platform=switch&title_id={a}&title_id={b}"),
        ("The same id twice", f"platform=switch&title_id={a},{a}"), ("A comma too many", f"platform=switch&title_id={a},"),
        ("An update's id", "platform=switch&title_id=0100ABCD00010800"), ("In lower case", "platform=switch&title_id=0100abcd00010000"),
        ("A platform in capitals", f"platform=Switch&title_id={a}"), ("The web", "platform=web&title_id=x"),
        ("Markup", "platform=wiiu&title_id=%3Cimg%20src%3Dx%3E"), ("Not UTF-8", "platform=wiiu&title_id=%FF"),
        ("Eight", "platform=wiiu&title_id=" + ",".join(f"x{i}" for i in range(8))),
        ("Nine", "platform=wiiu&title_id=" + ",".join(f"x{i}" for i in range(9))), ("Nothing", ""))]
    good = f"platform=switch&origin=https%3A%2F%2Fgames.example.org&state={state}"
    shares = [{"name": n, "query": q, "reads": share(q)} for n, q in (
        ("A site", good), ("A site on a port", good.replace("example.org", "example.org%3A8443")), ("Not escaped", good.replace("%3A%2F%2F", "://")),
        ("A path", good.replace("example.org", "example.org%2F")), ("http", good.replace("https", "http")),
        ("The default port", good.replace("example.org", "example.org%3A443")), ("Capitals", good.replace("games", "Games")),
        ("A user", good.replace("games.", "shelf%40games.")), ("null", good.replace("https%3A%2F%2Fgames.example.org", "null")),
        ("Any", good.replace("https%3A%2F%2Fgames.example.org", "*")), ("Two origins", good + "&origin=https%3A%2F%2Fother.example.org"),
        ("Without a state", good.replace(state, "")), ("A short state", good.replace(state, state[:21])),
        ("A long state", good.replace(state, "a" * 65)), ("A state with markup", good.replace(state, state + "%3C")), ("The web", good.replace("switch", "web")))]
    typed = [{"typed": t, "keeps": pickups.server_address(t)} for t in (
        "shelf.example.org", " Shelf.Example.org ", "https://shelf.example.org/", "https://shelf.example.org:8443", "shelf.example.org:8443",
        "https://shelf.example.org:443", "HTTPS://shelf.example.org", "https://192.0.2.7:8443", "https://[2001:db8::7]:8443",
        "http://shelf.example.org", "ftp://shelf.example.org", "javascript:alert(1)", "https://lea@shelf.example.org",
        "https://lea:pass@shelf.example.org", "https://shelf.example.org/lantern", "https://shelf.example.org?x=1", "https://shelf.example.org#x",
        "https://shelf.example.org\\@other.example.org", "shelf.example.org:0", "shelf.example.org:65536", "https://", "", "shelf example.org",
        "-shelf.example.org", "shelf..example.org")]
    expected = {"server": "https://shelf.example.org", "platform": "switch", "state": state}
    sent = links.shared("switch", state, [a, b])

    def case(name, data, origin=expected["server"], from_window=True):
        return {"name": name, "origin": origin, "from_window": from_window, "data": data,
                "takes": pickups.read_shared_list(data, origin, from_window, expected)}
    messages = [
        case("The list", sent), case("An empty one", {**sent, "title_ids": []}), case("Not complete", {**sent, "complete": False}),
        case("A field to come: ignored", {**sent, "more": 1}), case("From another origin", sent, "https://other.example.org"),
        case("From the same host, over http", sent, "http://shelf.example.org"), case("From another window", sent, from_window=False),
        case("Another state", {**sent, "state": state[::-1]}), case("Without a state", {k: v for k, v in sent.items() if k != "state"}),
        case("Another platform", {**sent, "platform": "vita"}), case("A newer schema", {**sent, "schema": 2}), case("schema is true", {**sent, "schema": True}),
        case("Another message", {**sent, "lantern": "saves"}), case("complete is a number", {**sent, "complete": 1}),
        case("An id with markup: the whole is dropped", {**sent, "title_ids": [a, "<img src=x>"]}), case("An id twice", {**sent, "title_ids": [a, a]}),
        case("An id that is a number", {**sent, "title_ids": [1]}), case("title_ids is a text", {**sent, "title_ids": a}),
        case("Not an object", json.dumps(sent)), case("Nothing", None)]
    return {"about": "Links from a web site (SPEC.md § 24). `title` and `share`: what a server reads in the query of "
                     "/.well-known/lantern-title and /.well-known/lantern-share, null for a 400 (whether it shares with that origin is its "
                     "owner's list). `typed`: the origin that a site keeps of what a person types, null when it refuses it. `messages`: "
                     "what a site that opened `expected` takes of a window's message, null when it drops it; more than 50,000 ids are "
                     "dropped too.",
            "title": titles, "share": shares, "typed": typed, "expected": expected, "messages": messages,
            "title_link": pickups.title_link(expected["server"], "switch", [a, b]),
            "share_link": pickups.share_link(expected["server"], "switch", "https://games.example.org", state)}


def server_address_vectors():
    """Plain HTTP on a local network (SPEC.md § 2.6)."""
    addresses = [
        ("A home's network, 192.168/16", "192.168.1.20"), ("10/8", "10.0.0.7"), ("The last of 172.16/12", "172.31.255.254"),
        ("Just past 172.16/12", "172.32.0.1"), ("The first of 100.64/10", "100.64.0.1"), ("The last of it", "100.127.255.254"),
        ("Just past it", "100.128.0.1"), ("Loopback", "127.0.0.1"), ("IPv6 loopback", "::1"),
        ("IPv6 unique local", "fd12:3456:789a::1"), ("IPv6 link-local, with a zone", "fe80::1%wlan0"),
        ("A private IPv4 address mapped in IPv6", "::ffff:192.168.1.20"), ("A public one mapped in IPv6", "::ffff:203.0.113.9"),
        ("A link between two devices", "169.254.12.34"), ("A documentation address, public", "203.0.113.9"),
        ("An IPv6 documentation address", "2001:db8::1"), ("Unspecified", "0.0.0.0"), ("IPv6 unspecified", "::"),
        ("Multicast", "224.0.0.251"), ("Broadcast", "255.255.255.255"), ("A name in .local proves nothing", "shelf.local"),
    ]
    out = [{"name": n, "address": a, "local": client.local_address(a)} for n, a in addresses]
    asks = [
        ("Typed, a local address, nothing chosen yet", "192.168.1.20", "typed", None, True),
        ("Chosen for this time", "192.168.1.20", "typed", "once", True),
        ("Kept for this host and port", "192.168.1.20", "typed", "kept", True),
        ("Kept for another port: asks again", "192.168.1.20", "typed", "other", True),
        ("A public name that resolves to a local address: the address counts", "10.0.0.7", "typed", "kept", True),
        ("A kept choice, but the name now resolves to a public address", "203.0.113.9", "typed", "kept", True),
        ("A public address: nothing to choose", "203.0.113.9", "typed", None, True),
        ("A link between two devices", "169.254.12.34", "typed", None, True),
        ("From discovery", "192.168.1.20", "discovery", None, True),
        ("From an invitation's link", "192.168.1.20", "invitation", None, True),
        ("From a companion", "192.168.1.20", "companion", None, True),
        ("From a document", "192.168.1.20", "document", None, True),
        ("From a redirect", "192.168.1.20", "redirect", "kept", True),
        ("A server that binds no token to a key", "192.168.1.20", "typed", "kept", False),
    ]
    decisions = [{"name": n, "address": a, "source": s, "chosen": c, "signatures": g,
                  "do": client.plain_server(a, s, c, g)} for n, a, s, c, g in asks]
    return doc("server-addresses", "Plain HTTP on a local network (SPEC.md § 2.6). `cases`: whether `local` an address "
               "is, null when the text is no address (a name: it is judged on what it resolves to). `decisions`: what a "
               "client does of a server in plain HTTP, `do` being `refuse`, `ask` (the person, after the warning) or "
               "`connect`; `chosen` is `once` or `kept` for this host and port, `other` for a choice kept for another, "
               "or null.", cases=out, decisions=decisions)


def everything():
    return {"signatures": signature_vectors(), "homebrew-signatures": homebrew_vectors(), "spki": spki_vectors(), "peer-pinning": peer_pinning_vectors(), "peer-links": peer_link_vectors(),
            "server-addresses": server_address_vectors(),
            "server-icon": icon_vectors(),
            "paths": path_vectors(), "version-codes": version_vectors(), "switch-ids": switch_id_vectors(), "requires": requires_vectors(),
            "app-requires": app_requires_vectors(), "min-system": min_system_vectors(),
            "consoles": consoles_vectors(), "nup-placement": nup_vectors(), "launcher-placement": launcher_vectors(), "rating-caps": cap_vectors(), "ed25519-refused": ed25519_vectors(), "encrypted-saves": e2e_vectors(), "app-backups": app_backup_vectors(), "groups": group_vectors(), "save-lineage": lineage_vectors(),
            "messages": message_vectors(), "telemetry": telemetry_vectors(), "asks": asks_vectors(), "transfers": transfer_vectors(), "maintenance": maintenance_vectors(),
            "queue": queue_vectors(), "companions": companion_vectors(), "offline": offline_vectors(),
            "pickups": pickup_vectors(), "links": link_vectors(),
            "grants": grant_vectors(), "sources": source_vectors(), "sync-merge": sync_vectors(), "static-layout": static_vectors(),
            "canonical-json": canonical_vectors(), "chunks": chunk_vectors(),
            "several-servers": several_vectors()}


def peer_link_vectors():
    """A peer's address and what a client does there (SPEC.md § 19.8)."""
    addresses = [
        ("A home's network", "192.168.1.20"), ("A home's network, 10/8", "10.0.0.7"),
        ("The last address of 172.16/12", "172.31.255.254"), ("Just past 172.16/12", "172.32.0.1"),
        ("A link between two devices", "169.254.12.34"), ("The first address of the link's range", "169.254.0.1"),
        ("The last one", "169.254.255.254"), ("Just before the range", "169.253.255.255"), ("Just past it", "169.255.0.1"),
        ("Loopback, for testing", "127.0.0.1"), ("IPv6 loopback", "::1"), ("IPv6 link-local, with a zone", "fe80::1%wlan0"),
        ("An IPv6 unique local address", "fd12:3456:789a::1"), ("A documentation address, global", "192.0.2.10"),
        ("An IPv6 documentation address", "2001:db8::1"), ("Not an address", "console.example.org"),
    ]
    out = []
    for name, address in addresses:
        kind = client.peer_address(address)
        out.append({"name": name, "address": address, "kind": kind,
                    "plain_http": kind in ("loopback", "private"),
                    "over_plain_http": client.peer_over_link(address, False),
                    "over_https": client.peer_over_link(address, True)})
    return doc("peer-links", "A peer's address (SPEC.md § 19.2, § 19.8): `kind` is `loopback`, `private` (a private "
               "network of § 19.2), `link` (a link between two devices, 169.254.0.0/16) or `elsewhere`, null when it is "
               "no address. `plain_http`: whether a client may speak plain HTTP there at all (`L-19.4-6`, `L-19.8-2`). "
               "`over_plain_http` and `over_https`: what a client does of a peer that answers so, before § 19.6's "
               "states: `refuse`, with no question to its user and no pin kept, or `states`, § 19.6 and § 27.5 as they "
               "are. Only a peer that answers plain HTTP on a link is refused here; elsewhere `states` still asks, or "
               "refuses, as § 19.6 says.", cases=out)


def text(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv):
    vectors = everything()
    if "--check" in argv:
        bad = [n for n, d in vectors.items() if not (OUT / f"{n}.json").exists()
               or (OUT / f"{n}.json").read_text(encoding="utf-8") != text(d)]
        for n in bad:
            print(f"make_vectors: vectors/{n}.json is not what the reference gives (run tools/make_vectors.py)")
        return 1 if bad else 0
    OUT.mkdir(exist_ok=True)
    for name, d in vectors.items():
        (OUT / f"{name}.json").write_text(text(d), encoding="utf-8")
    print(f"make_vectors: {len(vectors)} files in {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
