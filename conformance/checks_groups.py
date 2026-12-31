"""The conformance suite's checks of one account's devices together (SPEC.md § 28, feature `groups`): an exchange,
an older turn given again, what a server refuses, what the device erases. A mixin of run.py's Suite.

The suite sends them for a homebrew of its own, HOMEBREW, sealed with a key it makes and forgets, and erases them.
It never touches another homebrew's.
"""
import base64
import secrets

import lantern_e2e as e2e

# run.py's own (bind() sets them).
Fail = Skip = problem_detail = None

HOMEBREW = "org.example.lantern-conformance"


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


class Groups:
    """One account's devices together (SPEC.md § 28)."""

    def group_document(self, key, device_id, seq, name="presence"):
        data = e2e.group_seal(key, b'{"schema":1,"member":"conformance","every":60}', secrets.token_bytes(24), HOMEBREW,
                              device_id, name, seq)
        return {"name": name, "seq": seq, "sealed": base64.b64encode(data).decode()}

    def group_send(self, documents, since=None):
        body = {"schema": 1, "documents": documents, **({} if since is None else {"since": since})}
        return self.http.request("POST", self.api(f"/v1/groups/{HOMEBREW}"), body=body)

    def group_exchange(self, documents, since=None):
        r = self.group_send(documents, since)
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        doc = r.json()
        self.validate(doc, "group-exchange", str(r))
        first = doc["devices"][0]
        expect(first["current"] is True and not any(d["current"] for d in doc["devices"][1:]),
               f"{r}: the calling device is not listed first, alone as current")
        return doc, {d["name"]: d["seq"] for d in first["documents"]}

    def c_groups_bound(self):
        expect(self.seed is not None, "features.groups is above 0 for a token that no key binds")
        expect(self.features(self.hello).get("encrypted_saves"), "features.groups without encrypted_saves")
        new = (self.hello.get("limits") or {}).get("groups_new", True)
        expect(isinstance(new, bool), f"limits.groups_new {new!r}: true or false")
        return "a bound token" + ("" if new else ", closed to new devices")

    def groups_open(self):
        if self.hello["limits"].get("groups_new") is False:
            raise Skip("limits.groups_new is false: the server takes no new device")

    def c_groups_closed(self):
        if self.hello["limits"].get("groups_new") is not False:
            raise Skip("the server takes new devices")
        doc, kept = self.group_exchange([])
        if kept:
            raise Skip("the suite's device takes part already")
        r = self.group_send([self.group_document(secrets.token_bytes(32), doc["devices"][0]["device_id"], 1)])
        self.expect_problem(r, [403], {"forbidden"})
        return "a first document gives 403"

    def c_groups_cycle(self):
        self.groups_open()
        key = secrets.token_bytes(32)
        device = self.group_exchange([])[0]["devices"][0]["device_id"]
        first = self.group_document(key, device, 1000)
        doc, kept = self.group_exchange([first])
        expect(kept == {"presence": 1000}, f"sent seq 1000, the server says it keeps {kept}")
        for again in (first, self.group_document(key, device, 999)):
            _, kept = self.group_exchange([again], doc["since"])
            expect(kept == {"presence": 1000}, f"an older or repeated turn changed what is kept: {kept}")
        _, kept = self.group_exchange([self.group_document(key, device, 1001)], "a since never given")
        expect(kept == {"presence": 1001}, f"sent seq 1001, the server says it keeps {kept}")
        return "kept by turn, an older one ignored"

    def c_groups_refused(self):
        self.groups_open()
        key = secrets.token_bytes(32)
        device = self.group_exchange([])[0]["devices"][0]["device_id"]
        good = self.group_document(key, device, 5000, "refused")
        clear = {**good, "sealed": base64.b64encode(b'{"schema":1,"member":"conformance","every":60}' + b" " * 20).decode()}
        for what, documents in (("in clear", [clear]), ("a name of another form", [{**good, "name": "Not/A name"}]),
                                ("seq 0", [{**good, "seq": 0}]), ("a name twice", [good, good])):
            r = self.group_send(documents)
            expect(r.status == 400, f"{what}: {r}, expected 400" + problem_detail(r))
        big = {**good, "sealed": base64.b64encode(b"LTNGRP01" + bytes(16384)).decode()}
        self.expect_problem(self.group_send([big]), [413], {"too_large"})
        _, kept = self.group_exchange([])
        expect("refused" not in kept, "a refused request left a document")
        return "400 in clear or of another form, 413 above 16,384 bytes, nothing kept"

    def c_groups_erase(self):
        r = self.http.request("DELETE", self.api(f"/v1/groups/{HOMEBREW}/devices/current"))
        expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        _, kept = self.group_exchange([])
        expect(not kept, f"still kept after the device erased it: {sorted(kept)}")
        return "204, nothing left of this device"
