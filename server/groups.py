"""One account's devices together (SPEC.md § 28): the letterbox of the reference server.

It keeps, for each account, homebrew, device and name, the last sealed document taken, as sent, in index.json
(schema 1). It has no key and reads none. An index of a newer schema, or one this server cannot read, makes the
family unavailable, and is never written over.
"""
import base64
import binascii
import re
import threading
from pathlib import Path

MAGIC = b"LTNGRP01"
NAME = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
LEAST = 56                  # the first bytes, the key id, the nonce and the tag (L-28-9)
MOST = 16384                # a sealed document, decoded (L-28-10)
NAMES = 16                  # per device and homebrew; also the documents of one request
HOMEBREWS = 8               # per device
BODY = 512 * 1024           # one request: 16 documents in base64, and room


class Refused(Exception):
    """A request this store does not take: its HTTP status, its code and why."""

    def __init__(self, status, code, detail):
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail


def read_documents(body):
    """(since, the documents) of an exchange's body: `documents`, 0 to 16, each {name, seq, sealed}."""
    since, documents = body.get("since"), body.get("documents")
    bad = Refused(400, "bad_request", "documents is 0 to 16 of {name, seq, sealed}, each name once (SPEC.md § 28).")
    if since is not None and not isinstance(since, str):
        raise Refused(400, "bad_request", "since is a string (SPEC.md § 28).")
    if not isinstance(documents, list) or len(documents) > NAMES:
        raise bad
    out = []
    for d in documents:
        if not isinstance(d, dict):
            raise bad
        name, seq, sealed = d.get("name"), d.get("seq"), d.get("sealed")
        if not (isinstance(name, str) and NAME.fullmatch(name) and isinstance(seq, int) and not isinstance(seq, bool)
                and 1 <= seq < 2 ** 53 and isinstance(sealed, str)):
            raise bad
        if len(sealed) > (MOST + 2) // 3 * 4:
            raise Refused(413, "too_large", f"A sealed document is {MOST} bytes at most (SPEC.md § 28).")
        try:
            raw = base64.b64decode(sealed, validate=True)
        except (binascii.Error, ValueError):
            raise bad from None
        if len(raw) > MOST:
            raise Refused(413, "too_large", f"A sealed document is {MOST} bytes at most (SPEC.md § 28).")
        if len(raw) < LEAST or raw[:8] != MAGIC:       # what is sent in clear by mistake is not kept (L-28-9)
            raise Refused(400, "bad_request", "A group's document begins with LTNGRP01 (SPEC.md § 28).")
        out.append({"name": name, "seq": seq, "sealed": sealed})
    if len({d["name"] for d in out}) != len(out):
        raise bad
    return since, out


class Groups:
    """`new` False: closed to devices that keep nothing yet (L-28-5). `read` and `write` are the server's own."""

    def __init__(self, folder, read, write, now, new=True):
        self.folder, self.new, self.write_json, self.now = Path(folder), new, write, now
        self.lock = threading.RLock()
        self.path = self.folder / "index.json"
        doc = read(self.path, "groups index")
        self.available = doc is not None or not self.path.exists()
        self.index = doc or {"schema": 1}
        if not isinstance(self.index.get("documents"), list):
            self.index["documents"] = []
        if not isinstance(self.index.get("seen"), dict):
            self.index["seen"] = {}

    def write(self):
        if self.available:
            self.folder.mkdir(parents=True, exist_ok=True)
            self.write_json(self.path, self.index)

    def _docs(self, user, homebrew=None, device=None):
        return [d for d in self.index["documents"] if d["user"] == user and homebrew in (None, d["homebrew"])
                and device in (None, d["device"])]

    def exchange(self, user, homebrew, device, since, documents):
        """Takes what a device sends and gives it what the others left (L-28-6, L-28-7)."""
        with self.lock:
            count = int(self.index.get("count") or 0)
            after = since[2:] if since and since.startswith("g_") else ""
            after = int(after) if after.isdigit() and int(after) <= count else 0     # unknown: everything
            mine = {d["name"]: d for d in self._docs(user, homebrew, device)}
            if documents:
                if not mine and not self.new:
                    raise Refused(403, "forbidden", "This server takes no new device in a group (SPEC.md § 28).")
                others = {d["homebrew"] for d in self._docs(user, device=device)} - {homebrew}
                if len(others) >= HOMEBREWS:
                    raise Refused(413, "too_large", f"A device takes part in {HOMEBREWS} homebrews' groups at most.")
                if len(set(mine) | {d["name"] for d in documents}) > NAMES:
                    raise Refused(413, "too_large", f"A device keeps {NAMES} names for one homebrew at most.")
            changed = False
            for d in documents:
                kept = mine.get(d["name"])
                if kept is not None and d["seq"] <= kept["seq"]:       # sent again, or older: ignored (L-28-7)
                    continue
                count += 1
                entry = {"user": user, "homebrew": homebrew, "device": device, "n": count, **d}
                if kept is not None:
                    self.index["documents"].remove(kept)
                self.index["documents"].append(entry)
                mine[d["name"]], changed = entry, True
            seen = self.now()[:17] + "00Z"       # to the minute
            if mine and self.index["seen"].get(device) != seen:
                self.index["seen"][device], changed = seen, True
            self.index["count"] = count
            if changed:
                self.write()
            devices = [{"device_id": device, "current": True,
                        "documents": [{"name": n, "seq": d["seq"]} for n, d in sorted(mine.items())]}]
            for other in sorted({d["device"] for d in self._docs(user, homebrew)} - {device}):
                seen = self.index["seen"].get(other)
                devices.append({"device_id": other, "current": False, **({"seen": seen} if seen else {}),
                                "documents": [{k: d[k] for k in ("name", "seq", "sealed")}
                                              for d in self._docs(user, homebrew, other) if d["n"] > after]})
            return {"schema": 1, "since": f"g_{count}", "devices": devices}

    def _drop(self, gone):
        """Erases the documents that `gone(document)` names (L-28-12)."""
        with self.lock:
            kept = [d for d in self.index["documents"] if not gone(d)]
            if len(kept) == len(self.index["documents"]):
                return
            self.index["documents"] = kept
            still = {d["device"] for d in kept}
            self.index["seen"] = {k: v for k, v in self.index["seen"].items() if k in still}
            self.write()

    def erase(self, user, homebrew, device=None):
        self._drop(lambda d: d["user"] == user and d["homebrew"] == homebrew and device in (None, d["device"]))

    def forget(self, user):
        self._drop(lambda d: d["user"] == user)

    def sweep(self, devices):
        """Keeps what the devices that still have an access left. `devices()` gives their ids, asked under the lock:
        a device paired meanwhile cannot lose what it has just left."""
        with self.lock:
            known = devices()
            self._drop(lambda d: d["device"] not in known)

    def forget_all(self):
        """Its owner turned the family off."""
        self._drop(lambda d: True)
