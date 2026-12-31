"""End-to-end encrypted backups, of saves (SPEC.md § 9.4), scheme
`lantern-save-e2e-1`, and of an app's own data (§ 9.5), scheme
`lantern-app-e2e-1`, as a small reference in pure Python (standard library
only), for client authors to read, for the test vectors
(tools/make_vectors.py) and for the conformance suite, which encrypts the
backups it sends.

- hkdf_sha256(): RFC 5869;
- chacha20_block(), hchacha20(), poly1305(): RFC 8439 and
  draft-irtf-cfrg-xchacha-03;
- xchacha20poly1305_seal() and _open(): the AEAD, a 24-byte nonce;
- key_id() and wrapping_key(): what comes of a save key;
- seal(), unseal(), read_block(), content_sha256() and conclude(): what a
  save backup says of itself between consoles (§ 9.6);
- encrypt() and decrypt(): a backup, its 88-byte header (the wrapped file
  key) and its chunks of 64 KiB, each sealed with its counter and whether it
  is the last (age's STREAM, with XChaCha20-Poly1305); with `homebrew`, an
  app's own backup, whose first bytes and wrapping key are its own;
- phrase() and key_from_phrase(), qr_text() and key_from_qr(): the save key
  as a recovery phrase in the pairing alphabet, with a 24-bit check, or as a
  QR code's text.

Slow (pure Python: a few hundred KiB a second), not constant-time: a
reference to read and to test against, not for a device's real work, which
uses its system's or libsodium's XChaCha20-Poly1305.
"""
import hashlib
import hmac
import json
import re
import struct

SCHEME = "lantern-save-e2e-1"
MAGIC = b"LTNE2E01"
APP_SCHEME = "lantern-app-e2e-1"     # an app's own backup (SPEC.md § 9.5)
APP_MAGIC = b"LTNAPP01"
SEAL_SCHEME = "lantern-save-seal-1"  # what a save backup says of itself (SPEC.md § 9.6)
SEAL_MAGIC = b"LTNSEAL1"
HEADER = 88                 # magic 8, key id 8, wrap nonce 24, wrapped file key 32 + 16
CHUNK = 65536
TAG = 16
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"     # the pairing alphabet (SPEC.md § 5.2)
QR_PREFIX = "LANTERN-SAVE-KEY-1:"
GROUP_MAGIC = b"LTNGRP01"


class Refused(Exception):
    """An encrypted backup, a phrase or a QR code a reader must refuse; its message says why."""


# HKDF (RFC 5869).

def hkdf_sha256(ikm, info, length=32, salt=b""):
    prk = hmac.new(salt or bytes(32), ikm, "sha256").digest()
    out, block = b"", b""
    for i in range(1, -(-length // 32) + 1):
        block = hmac.new(prk, block + info + bytes([i]), "sha256").digest()
        out += block
    return out[:length]


def key_id(save_key):
    """The save key's id: 8 bytes, 16 lower-case hex digits (SPEC.md § 9.4)."""
    return hkdf_sha256(save_key, b"lantern-save-e2e-1 key id", 8).hex()


def wrapping_key(save_key, homebrew=None):
    """What wraps the file keys: of the backups of saves, or of the homebrew of that id (SPEC.md § 9.5)."""
    if homebrew is None:
        return hkdf_sha256(save_key, b"lantern-save-e2e-1 wrap")
    return hkdf_sha256(save_key, b"lantern-app-e2e-1 wrap " + homebrew.encode("ascii"))


# A group's documents (SPEC.md § 28).

def group_key(save_key, homebrew):
    """What seals the documents of one homebrew's group."""
    return hkdf_sha256(save_key, b"lantern-group-e2e-1 wrap " + homebrew.encode("ascii"))


def _group_aad(head, homebrew, device_id, name, seq):
    return head + "\n".join((homebrew, device_id, name, str(seq))).encode("ascii")


def group_seal(save_key, plaintext, nonce, homebrew, device_id, name, seq):
    """A sealed document, lantern-group-e2e-1."""
    head = GROUP_MAGIC + bytes.fromhex(key_id(save_key)) + nonce
    aad = _group_aad(head, homebrew, device_id, name, seq)
    return head + xchacha20poly1305_seal(group_key(save_key, homebrew), nonce, plaintext, aad)


def group_open(save_key, data, homebrew, device_id, name, seq):
    """Its plaintext; Refused for another key, place or turn, or a changed byte (L-28-18)."""
    if len(data) < 56 or data[:8] != GROUP_MAGIC:
        raise Refused("not a group's document")
    if data[8:16].hex() != key_id(save_key):
        raise Refused("sealed with another key")
    head = data[:40]
    out = xchacha20poly1305_open(group_key(save_key, homebrew), data[16:40], data[40:],
                                 _group_aad(head, homebrew, device_id, name, seq))
    if out is None:
        raise Refused("it does not open")
    return out


# ChaCha20, HChaCha20 and Poly1305 (RFC 8439, draft-irtf-cfrg-xchacha-03).

_MASK = 0xFFFFFFFF
_SIGMA = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)


def _rounds(state):
    x = list(state)

    def qr(a, b, c, d):
        x[a] = (x[a] + x[b]) & _MASK
        x[d] ^= x[a]
        x[d] = ((x[d] << 16) | (x[d] >> 16)) & _MASK
        x[c] = (x[c] + x[d]) & _MASK
        x[b] ^= x[c]
        x[b] = ((x[b] << 12) | (x[b] >> 20)) & _MASK
        x[a] = (x[a] + x[b]) & _MASK
        x[d] ^= x[a]
        x[d] = ((x[d] << 8) | (x[d] >> 24)) & _MASK
        x[c] = (x[c] + x[d]) & _MASK
        x[b] ^= x[c]
        x[b] = ((x[b] << 7) | (x[b] >> 25)) & _MASK

    for _ in range(10):
        qr(0, 4, 8, 12)
        qr(1, 5, 9, 13)
        qr(2, 6, 10, 14)
        qr(3, 7, 11, 15)
        qr(0, 5, 10, 15)
        qr(1, 6, 11, 12)
        qr(2, 7, 8, 13)
        qr(3, 4, 9, 14)
    return x


def chacha20_block(key, counter, nonce):
    """One 64-byte block of ChaCha20 (RFC 8439 § 2.3): a 32-byte key, a 32-bit counter, a 12-byte nonce."""
    state = (*_SIGMA, *struct.unpack("<8I", key), counter & _MASK, *struct.unpack("<3I", nonce))
    out = _rounds(state)
    return struct.pack("<16I", *((a + b) & _MASK for a, b in zip(out, state)))


def chacha20_xor(key, counter, nonce, data):
    out = bytearray(len(data))
    for i in range(0, len(data), 64):
        block = chacha20_block(key, counter + i // 64, nonce)
        chunk = data[i:i + 64]
        out[i:i + len(chunk)] = bytes(a ^ b for a, b in zip(chunk, block))
    return bytes(out)


def hchacha20(key, nonce16):
    """HChaCha20 (draft-irtf-cfrg-xchacha-03 § 2.2): a 32-byte subkey from a key and 16 bytes of nonce."""
    x = _rounds((*_SIGMA, *struct.unpack("<8I", key), *struct.unpack("<4I", nonce16)))
    return struct.pack("<8I", *x[0:4], *x[12:16])


def poly1305(key, message):
    """Poly1305 (RFC 8439 § 2.5): a 16-byte tag of `message` under a 32-byte one-time key."""
    r = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:], "little")
    p, acc = (1 << 130) - 5, 0
    for i in range(0, len(message), 16):
        n = int.from_bytes(message[i:i + 16] + b"\x01", "little")
        acc = (acc + n) * r % p
    return ((acc + s) & ((1 << 128) - 1)).to_bytes(16, "little")


def _pad16(data):
    return bytes(-len(data) % 16)


def _tag(key, nonce, aad, ciphertext):
    otk = chacha20_block(key, 0, nonce)[:32]
    mac = aad + _pad16(aad) + ciphertext + _pad16(ciphertext) + struct.pack("<QQ", len(aad), len(ciphertext))
    return poly1305(otk, mac)


def chacha20poly1305_seal(key, nonce, plaintext, aad=b""):
    """RFC 8439 § 2.8's AEAD: the ciphertext, then its 16-byte tag."""
    ciphertext = chacha20_xor(key, 1, nonce, plaintext)
    return ciphertext + _tag(key, nonce, aad, ciphertext)


def chacha20poly1305_open(key, nonce, sealed, aad=b""):
    """The plaintext; None when the tag does not match."""
    if len(sealed) < TAG:
        return None
    ciphertext, tag = sealed[:-TAG], sealed[-TAG:]
    if not hmac.compare_digest(_tag(key, nonce, aad, ciphertext), tag):
        return None
    return chacha20_xor(key, 1, nonce, ciphertext)


def xchacha20poly1305_seal(key, nonce24, plaintext, aad=b""):
    """XChaCha20-Poly1305 (draft-irtf-cfrg-xchacha-03 § 2.3): HChaCha20, then RFC 8439's AEAD."""
    return chacha20poly1305_seal(hchacha20(key, nonce24[:16]), bytes(4) + nonce24[16:], plaintext, aad)


def xchacha20poly1305_open(key, nonce24, sealed, aad=b""):
    return chacha20poly1305_open(hchacha20(key, nonce24[:16]), bytes(4) + nonce24[16:], sealed, aad)


# A backup (SPEC.md § 9.4).

def chunk_nonce(index, last):
    """Chunk `index`'s nonce: 16 zero bytes, the index on 7 bytes big-endian, 01 for the last chunk, 00 else."""
    return bytes(16) + index.to_bytes(7, "big") + (b"\x01" if last else b"\x00")


def header(save_key, file_key, wrap_nonce, homebrew=None):
    """The 88-byte header: magic, key id, the wrap's nonce, and the file key sealed by the wrapping key."""
    start = (MAGIC if homebrew is None else APP_MAGIC) + bytes.fromhex(key_id(save_key))
    return start + wrap_nonce + xchacha20poly1305_seal(wrapping_key(save_key, homebrew), wrap_nonce, file_key, start)


def encrypted_size(size):
    """The bytes of an encrypted backup of an archive of `size` bytes."""
    chunks = max(1, -(-size // CHUNK))
    return HEADER + size + TAG * chunks


def encrypt(save_key, archive, file_key, wrap_nonce, homebrew=None):
    """The encrypted backup of `archive` (bytes). `file_key` (32 bytes) and `wrap_nonce` (24) are random, new
    for each backup (SPEC.md § 9.4): given here, so that the same ones give the same bytes (a resumed upload).
    `homebrew`: the id of the homebrew whose own backup it is (§ 9.5); None for a save's."""
    head = header(save_key, file_key, wrap_nonce, homebrew)
    pieces = [archive[i:i + CHUNK] for i in range(0, len(archive), CHUNK)] or [b""]
    out = [head]
    for i, piece in enumerate(pieces):
        out.append(xchacha20poly1305_seal(file_key, chunk_nonce(i, i == len(pieces) - 1), piece, head))
    return b"".join(out)


def read_header(data, app=False):
    """(key id, wrap nonce, wrapped file key) of an encrypted backup's header; Refused when it is not one."""
    scheme, magic = (APP_SCHEME, APP_MAGIC) if app else (SCHEME, MAGIC)
    if len(data) < HEADER or data[:8] != magic:
        raise Refused(f"not a {scheme} backup: no {magic.decode()} header")
    return data[8:16].hex(), data[16:40], data[40:88]


def chunk_count(size):
    """The chunks of an encrypted backup of `size` bytes; Refused when no backup has that size."""
    body = size - HEADER
    count = -(-body // (CHUNK + TAG))
    if body < TAG or body - (count - 1) * (CHUNK + TAG) < TAG:
        raise Refused(f"no backup is {size} bytes long")
    return count


def chunk_range(size, index):
    """(first byte, last byte) of chunk `index` of an encrypted backup of `size` bytes, as a Range asks."""
    start = HEADER + index * (CHUNK + TAG)
    return start, min(size, start + CHUNK + TAG) - 1


def open_chunks(save_key, head, size, chunks, homebrew):
    """{index: bytes} of an app's backup read in part (SPEC.md § 9.5): `head` its header, `size` its entry's,
    `chunks` {index: the bytes read}, the last chunk among them; Refused when one does not open."""
    kid, wrap_nonce, wrapped = read_header(head, True)
    if kid != key_id(save_key):
        raise Refused(f"a backup of the key {kid}, not of {key_id(save_key)}")
    head = head[:HEADER]
    file_key = xchacha20poly1305_open(wrapping_key(save_key, homebrew), wrap_nonce, wrapped, head[:16])
    if file_key is None:
        raise Refused("the file key does not open")
    count = chunk_count(size)
    if count - 1 not in chunks:
        raise Refused("the last chunk was not read: the backup may be cut")
    out = {}
    for index, sealed in chunks.items():
        start, end = chunk_range(size, index)
        if not 0 <= index < count or len(sealed) != end - start + 1:
            raise Refused(f"chunk {index} is not of its size")
        piece = xchacha20poly1305_open(file_key, chunk_nonce(index, index == count - 1), sealed, head)
        if piece is None:
            raise Refused(f"chunk {index} does not open")
        out[index] = piece
    return out


def decrypt(save_key, data, homebrew=None):
    """The archive of an encrypted backup; Refused when its key id is another key's, its header or a chunk does
    not open, its last chunk is not marked last, or it goes on after it (SPEC.md § 9.4); or, with
    `homebrew`, when it is not that homebrew's own backup (§ 9.5)."""
    kid, wrap_nonce, wrapped = read_header(data, homebrew is not None)
    if kid != key_id(save_key):
        raise Refused(f"a backup of the key {kid}, not of {key_id(save_key)}")
    head = data[:HEADER]
    file_key = xchacha20poly1305_open(wrapping_key(save_key, homebrew), wrap_nonce, wrapped, head[:16])
    if file_key is None:
        raise Refused("the file key does not open: another key, another homebrew's backup, or a header changed")
    body, out, index, pos = data[HEADER:], [], 0, 0
    while True:
        sealed = body[pos:pos + CHUNK + TAG]
        if len(sealed) < TAG:
            raise Refused(f"chunk {index} is cut, or missing: no last chunk")
        last = pos + len(sealed) >= len(body)
        piece = xchacha20poly1305_open(file_key, chunk_nonce(index, last), sealed, head)
        if piece is None:
            other = xchacha20poly1305_open(file_key, chunk_nonce(index, not last), sealed, head)
            if other is not None and last:
                raise Refused(f"chunk {index} ends the backup but is not marked last: chunks were dropped")
            if other is not None:
                raise Refused(f"chunk {index} is marked last, but more follows")
            raise Refused(f"chunk {index} does not open: changed, moved, or of another backup")
        if not last and len(piece) != CHUNK:
            raise Refused(f"chunk {index} is short but not the last")
        out.append(piece)
        pos += len(sealed)
        index += 1
        if last:
            return b"".join(out)


# Saves between consoles (SPEC.md § 9.6).

def seal_wrapping_key(save_key, platform, title_id):
    """What wraps the file key of a sealed block: bound to a platform's title."""
    return hkdf_sha256(save_key, f"lantern-save-seal-1 wrap {platform} {title_id}".encode("ascii"))


def seal(save_key, platform, title_id, block, file_key, wrap_nonce):
    """The sealed block of `block` (bytes, 1,024 at most): the header and the one chunk of § 9.4's construction,
    under its own magic and wrapping key. `file_key` and `wrap_nonce` are random, new for each block."""
    if len(block) > 1024:
        raise ValueError("a sealed block holds 1,024 bytes at most")
    start = SEAL_MAGIC + bytes.fromhex(key_id(save_key))
    head = start + wrap_nonce + xchacha20poly1305_seal(seal_wrapping_key(save_key, platform, title_id), wrap_nonce,
                                                       file_key, start)
    return head + xchacha20poly1305_seal(file_key, chunk_nonce(0, True), block, head)


def unseal(save_key, platform, title_id, data):
    """The block's bytes; Refused when it does not open with this key, for this title."""
    if not HEADER + TAG <= len(data) <= HEADER + 1024 + TAG or data[:8] != SEAL_MAGIC:
        raise Refused("not a lantern-save-seal-1 block")
    if data[8:16].hex() != key_id(save_key):
        raise Refused("a block of another key")
    head = data[:HEADER]
    file_key = xchacha20poly1305_open(seal_wrapping_key(save_key, platform, title_id), data[16:40], data[40:88],
                                      head[:16])
    block = None if file_key is None else xchacha20poly1305_open(file_key, chunk_nonce(0, True), data[HEADER:], head)
    if block is None:
        raise Refused("the block does not open: another key, another title, or a block changed")
    return block


def read_block(save_key, entry, data):
    """What an entry's sealed block says (a dict); None when a reader ignores it (SPEC.md § 9.6): it does not
    open, is of a higher schema, or its sha256 or parents are not the entry's."""
    try:
        block = json.loads(unseal(save_key, entry["platform"], entry["title_id"], data).decode("utf-8"))
    except (Refused, UnicodeDecodeError, ValueError):
        return None
    if not isinstance(block, dict) or block.get("schema") != 1:
        return None
    if block.get("sha256") != entry.get("sha256") or block.get("parents") != entry.get("parents"):
        return None
    return block


def copy_of(block):
    """The copy a sealed block names and the copies it was made from (SPEC.md § 9.6): (id or None, list or None).
    A field of another form is absent, and the rest of the block stays read."""
    def is_id(value):
        return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value) is not None

    copy, parents = block.get("copy"), block.get("copy_parents")
    if not (isinstance(parents, list) and len(parents) <= 8 and all(map(is_id, parents))):
        parents = None
    return copy if is_id(copy) else None, parents


def content_sha256(files):
    """The digest of what a save holds: `files` is {path from its root, names joined by '/': its bytes}."""
    out = hashlib.sha256()
    for path in sorted(files, key=lambda p: p.encode("utf-8")):
        data = files[path]
        out.update(path.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0" + hashlib.sha256(data).digest())
    return out.hexdigest()


def conclude(entries, base):
    """What a client concludes of one person's, kind's and slot's backups of a title, given the base (a save_id,
    or None) of the console's save: ("same", base), ("newer", its save_id) or ("ask", the heads, newest first).
    `entries` are newest first, as a server lists them."""
    by_id = {e["save_id"]: e for e in entries}
    named = {p for e in entries for p in e.get("parents") or ()}
    heads = [e["save_id"] for e in entries if e["save_id"] not in named]
    if len(heads) == 1 and base is not None:
        if heads[0] == base:
            return "same", base
        seen, todo = set(), [heads[0]]
        while todo:
            for parent in (by_id.get(todo.pop()) or {}).get("parents") or ():
                if parent == base:
                    return "newer", heads[0]
                if parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
    return "ask", heads


# Carrying the key (SPEC.md § 9.4).

def check_bytes(save_key):
    return hashlib.sha256(b"lantern-save-key" + save_key).digest()[:3]


def phrase(save_key):
    """The recovery phrase: 56 symbols of the pairing alphabet in 14 groups of 4, joined by '-'."""
    if len(save_key) != 32:
        raise ValueError("a save key is 32 bytes")
    n = int.from_bytes(save_key + check_bytes(save_key), "big")
    symbols = "".join(ALPHABET[(n >> (5 * (55 - i))) & 31] for i in range(56))
    return "-".join(symbols[i:i + 4] for i in range(0, 56, 4))


def key_from_phrase(text):
    """The save key a phrase gives, ignoring case, spaces and dashes; Refused when it is not 56 symbols of the
    alphabet or its check does not match."""
    symbols = "".join(c for c in str(text).upper() if c not in " -\t\r\n")
    if len(symbols) != 56 or any(c not in ALPHABET for c in symbols):
        raise Refused("a recovery phrase is 56 symbols of 23456789ABCDEFGHJKLMNPQRSTUVWXYZ")
    n = 0
    for c in symbols:
        n = n << 5 | ALPHABET.index(c)
    raw = n.to_bytes(35, "big")
    key, check = raw[:32], raw[32:]
    if not hmac.compare_digest(check, check_bytes(key)):
        raise Refused("the phrase's check does not match: a symbol is mistyped")
    return key


def qr_text(save_key):
    """The QR code's text: its alphanumeric mode holds it as it is."""
    return QR_PREFIX + phrase(save_key).replace("-", "")


def key_from_qr(text):
    if not str(text).startswith(QR_PREFIX):
        raise Refused(f"a save key's QR code begins with {QR_PREFIX}")
    return key_from_phrase(text[len(QR_PREFIX):])
