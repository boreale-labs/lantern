"""The conformance suite's checks of an app's own backups (SPEC.md § 9.5, feature `app_backups`): their limits, the
list, one sent, sent again, read back and erased, how many are kept, what a server refuses. A mixin of run.py's
Suite, as checks_messages.py is.

The suite sends them for a homebrew of its own, HOMEBREW, encrypted with a key it makes and forgets, and erases them.
It never touches another homebrew's.
"""
import base64
import hashlib
import secrets
from datetime import datetime
from urllib.parse import quote

import lantern_e2e as e2e

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None

HOMEBREW = "org.example.lantern-conformance"
OTHER = HOMEBREW + "-other"
LIMITS = {"app_backup_size": (1 << 20, 64 << 20), "app_backups_kept": (1, None)}
KEPT_PROBE = 20         # beyond this limit, the suite does not send enough to reach it
SIZE_PROBE = 16 << 20   # beyond this limit, nor a backup too large


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class AppBackups:
    """An app's own backups (SPEC.md § 9.5)."""

    APP_TOLD = {"Lantern-App-Backup-Parts": "activity, settings", "Lantern-App-Version": "1.0.0"}

    def c_app_backups_limits(self):
        limits = self.hello.get("limits") or {}
        for key, (low, high) in LIMITS.items():
            n = limits.get(key)
            expect(isinstance(n, int) and not isinstance(n, bool) and n >= low and (high is None or n <= high),
                   f"limits.{key} {n!r}: an integer from {low}" + (f" to {high}" if high else ""))
        new = limits.get("app_backups_new", True)
        expect(isinstance(new, bool), f"limits.app_backups_new {new!r}: true or false")
        parts = limits.get("app_backup_parts")
        expect(parts is None or parts in ("optional", "proposed", "required"),
               f"limits.app_backup_parts {parts!r}: optional, proposed or required, or absent")
        return ", ".join(f"{k} {limits[k]}" for k in LIMITS) + ("" if new else ", closed to new ones") \
            + (f", parts {parts}" if parts else "")

    def app_backups_open(self):
        """Skips a check that sends one, on a server that takes none."""
        if self.hello["limits"].get("app_backups_new") is False:
            raise Skip("limits.app_backups_new is false: the server takes no new one")

    def c_app_backups_closed(self):
        if self.hello["limits"].get("app_backups_new") is not False:
            raise Skip("the server takes new ones")
        data, key, _ = self.app_backup()
        self.expect_problem(self.app_backup_send(data, e2e.key_id(key)), [403], {"forbidden"})
        return "one sent gives 403; the list is still given"

    def app_backup_list(self, homebrew=None, platform=None):
        """Every backup of the account, or of one homebrew."""
        items, cursor = [], None
        for _ in range(1000):
            path = self.api("/v1/app-backups?page_size=100") + (f"&homebrew={homebrew}" if homebrew else "") \
                + (f"&cursor={quote(cursor, safe='')}" if cursor else "")
            r = self.http.request("GET", path, platform=platform)
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            doc = r.json()
            self.validate(doc, "app-backups", str(r))
            items += doc["items"]
            cursor = doc["next"]
            if cursor is None:
                ids = [i["backup_id"] for i in items]
                expect(len(ids) == len(set(ids)), "a backup twice")
                times = [stamp(i["created"]) for i in items]
                expect(times == sorted(times, reverse=True), "not the newest first")
                return items
        raise Fail("/v1/app-backups: still a next page after 1000")

    def c_app_backups_list(self):
        items = self.app_backup_list()
        some = {i["homebrew"] for i in items}
        for homebrew in sorted(some)[:3]:
            mine = [i["backup_id"] for i in self.app_backup_list(homebrew)]
            expect(mine == [i["backup_id"] for i in items if i["homebrew"] == homebrew],
                   f"?homebrew={homebrew} does not keep that homebrew's alone")
        return f"{len(items)} backup(s) of {len(some)} homebrew"

    def app_backup(self, key=None, content=None):
        """(an encrypted backup, its key, what it holds), all made here."""
        key, content = key or secrets.token_bytes(32), content or secrets.token_bytes(500)
        return e2e.encrypt(key, content, secrets.token_bytes(32), secrets.token_bytes(24), HOMEBREW), key, content

    def app_backup_send(self, data, key_id, homebrew=HOMEBREW, platform=True, scheme=e2e.APP_SCHEME, of=None,
                        **headers):
        """POSTs one, with the digest of the bytes `of`; a header given as None is left out."""
        of = data if of is None else of
        digest = base64.b64encode(hashlib.sha256(of).digest()).decode()
        told = self.APP_TOLD if self.hello["limits"].get("app_backup_parts") == "required" else {}
        sent = {"Content-Type": "application/octet-stream", "Content-Digest": f"sha-256=:{digest}:",
                "Lantern-Save-Encryption": f"{scheme}; key_id={key_id}", **told,
                **{k.replace("_", "-"): v for k, v in headers.items()}}
        path, sign = self.api(f"/v1/app-backups/{homebrew}"), True
        if self.seed is not None and (of is not data or sent["Content-Digest"] is None):
            # Signed, a body carries its digest (SPEC.md § 5.4): another's, or none, is signed here.
            signed, sign = self.http.signed(self.seed, "POST", path, "Bearer " + self.args.token, of), False
            sent = {**signed, **sent}
        r = self.http.request("POST", path, body=data, sign=sign,
                              headers={k: v for k, v in sent.items() if v is not None},
                              platform=self.sample_platform() if platform else None)
        if r.status in (200, 201):
            self.app_backups_sent = True
        return r

    def c_app_backups_refused(self):
        self.app_backups_open()
        data, key, content = self.app_backup()
        kid, save = e2e.key_id(key), e2e.encrypt(key, content, secrets.token_bytes(32), secrets.token_bytes(24))
        cases = {
            "without Lantern-Save-Encryption": (data, kid, {"Lantern_Save_Encryption": None}),
            "in clear, said to be encrypted": (content, kid, {}),
            "a save's scheme": (save, kid, {"scheme": e2e.SCHEME}),
            "a save's bytes": (save, kid, {}),
            "another key id than its bytes'": (data, "0" * 16, {}),
            "shorter than a header and a tag": (data[:103], kid, {}),
            "without Content-Digest": (data, kid, {"Content_Digest": None}),
            "without a platform": (data, kid, {"platform": False}),
            "a homebrew's id that is none": (data, kid, {"homebrew": "Lantern"}),
        }
        for what, (body, key_id, more) in cases.items():
            r = self.app_backup_send(body, key_id, **more)
            unsigned = self.seed is not None and "Content_Digest" in more      # its signature is refused first
            expect(r.status == 400 or (unsigned and r.status == 401), f"{r}: a backup {what}, expected 400")
            self.expect_problem(r, [400, 401], {"bad_request", "signature_invalid"})
        self.expect_problem(self.app_backup_send(data, kid, of=data + b"!"), [422], {"digest_mismatch"})
        note, size = "", self.hello["limits"]["app_backup_size"]
        if size <= SIZE_PROBE:
            head = e2e.APP_MAGIC + bytes.fromhex(kid)
            try:
                r = self.app_backup_send(head + bytes(size + 1 - len(head)), kid)
                self.expect_problem(r, [413], {"too_large"})
                note = ", one above limits.app_backup_size with 413"
            except ConnectionError:     # answered before the end, and closed: the answer may be lost
                note = ", one above limits.app_backup_size cut short"
        expect(not self.app_backup_list(HOMEBREW), "one that was refused is listed")
        return f"{len(cases)} refused with 400, a wrong digest with 422{note}; nothing kept"

    def c_app_backups_cycle(self):
        self.app_backups_open()
        data, key, content = self.app_backup()
        kid, platform = e2e.key_id(key), self.sample_platform()
        r = self.app_backup_send(data, kid)
        expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
        entry = {k: v for k, v in r.json().items() if k != "schema"}
        self.validate(r.json(), "app-backup", str(r))
        told = (entry["platform"], entry["homebrew"], entry["size"], entry["sha256"], entry["encryption"])
        expect(told == (platform, HOMEBREW, len(data), hashlib.sha256(data).hexdigest(),
                        {"scheme": e2e.APP_SCHEME, "key_id": kid}), f"{r}: {entry} is not what was sent")
        again = self.app_backup_send(data, kid)
        expect(again.status == 200 and again.json()["backup_id"] == entry["backup_id"],
               f"{again}: the same bytes again, expected 200 and the same entry")
        expect(self.app_backup_list(HOMEBREW) == [entry], "listed otherwise than answered, or twice")
        expect(not self.app_backup_list(OTHER), f"listed for {OTHER} too")
        path = self.api(f"/v1/app-backups/{HOMEBREW}/{quote(entry['backup_id'], safe='')}")
        back = self.http.request("GET", path, raw=True, limit=len(data) + 1)
        expect(back.status == 200 and back.body == data, f"{back}: not the bytes sent")
        expect(back.ctype == "application/octet-stream", f"{back}: Content-Type {back.ctype}")
        expect(e2e.decrypt(key, back.body, HOMEBREW) == content, "the bytes read back do not open")
        for start, end in ((0, e2e.HEADER - 1), (e2e.HEADER, len(data) - 1)):    # the header, then the last chunk
            part = self.http.request("GET", path, raw=True, limit=len(data) + 1,
                                     headers={"Range": f"bytes={start}-{end}"})
            expect(part.status == 206 and part.body == data[start:end + 1], f"{part}: not the bytes {start}-{end}")
        other = self.http.request("GET", self.api(f"/v1/app-backups/{OTHER}/{quote(entry['backup_id'], safe='')}"))
        self.expect_problem(other, [404], {"not_found"})
        r = self.http.request("DELETE", path)
        expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        self.expect_problem(self.http.request("GET", path), [404], {"not_found"})
        self.expect_problem(self.http.request("DELETE", path), [404], {"not_found"})
        return f"key {kid}: sent, sent again and kept once, listed, read back, opened, erased"

    def c_app_backups_parts(self):
        self.app_backups_open()
        level, key = self.hello["limits"].get("app_backup_parts"), secrets.token_bytes(32)
        kid, told = e2e.key_id(key), {k.replace("-", "_"): v for k, v in self.APP_TOLD.items()}
        parts, version = "Lantern_App_Backup_Parts", "Lantern_App_Version"
        if level:
            for what, more in (("one header without the other", {**told, version: None}),
                               ("an id that is none", {**told, parts: "Activity"}),
                               ("an id twice", {**told, parts: "activity, activity"})):
                r = self.app_backup_send(self.app_backup(key)[0], kid, **more)
                expect(r.status == 400, f"{r}: {what}, expected 400")
        if level == "required":
            r = self.app_backup_send(self.app_backup(key)[0], kid, **{parts: None, version: None})
            self.expect_problem(r, [403], {"forbidden"})
        expect(not self.app_backup_list(HOMEBREW) or not level, "one that was refused is listed")
        r = self.app_backup_send(self.app_backup(key)[0], kid, **told)
        expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
        self.validate(r.json(), "app-backup", str(r))
        entry = {k: v for k, v in r.json().items() if k != "schema"}
        got = (entry.get("parts"), entry.get("app_version"))
        wanted = (["activity", "settings"], "1.0.0") if level else (None, None)
        expect(got == wanted, f"{r}: parts and app_version {got}, expected {wanted}")
        expect(entry in self.app_backup_list(HOMEBREW), "listed otherwise than answered")
        path = self.api(f"/v1/app-backups/{HOMEBREW}/{quote(entry['backup_id'], safe='')}")
        r = self.http.request("DELETE", path)
        expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        return f"{level}: kept and given back" if level else "not asked: ignored"

    def c_app_backups_kept(self):
        self.app_backups_open()
        kept = self.hello["limits"]["app_backups_kept"]
        if kept > KEPT_PROBE:
            raise Skip(f"{kept} kept: too many to send")
        key, sent = secrets.token_bytes(32), []
        for _ in range(kept + 1):
            r = self.app_backup_send(self.app_backup(key)[0], e2e.key_id(key))
            expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
            sent.append(r.json()["backup_id"])
        listed = [i["backup_id"] for i in self.app_backup_list(HOMEBREW)]
        expect(listed == sent[:0:-1], f"{len(listed)} listed after {len(sent)}: the {kept} newest expected, newest first")
        return f"{len(sent)} sent, the {kept} newest kept"

    def c_app_backups_erase(self):
        """Erases what the suite sent, whatever failed before."""
        if not getattr(self, "app_backups_sent", False):
            raise Skip("nothing was kept")
        before = [i["backup_id"] for i in self.app_backup_list() if i["homebrew"] != HOMEBREW]
        for _ in range(2):      # the second has nothing left to erase
            r = self.http.request("DELETE", self.api(f"/v1/app-backups/{HOMEBREW}"), platform=self.sample_platform())
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        expect([i["backup_id"] for i in self.app_backup_list()] == before, "some are left, or another homebrew's are gone")
        return "every backup of the suite's homebrew, and no other"
