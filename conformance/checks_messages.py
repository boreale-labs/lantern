"""The conformance suite's checks of messages (SPEC.md § 5.9, feature `messages`): their limits, one's own, what a
server refuses, a conversation with the administrators, its event. A mixin of run.py's Suite, as
checks_account.py is.

The suite writes to nobody: with --admin-writes, the account it made (run.py's admin.users-write) writes and is
answered, and its messages go with it when it is deleted. It never sends an announcement, which every real account
would get.
"""
import hashlib
import secrets
import struct
import zlib
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None

LIMITS = {"message_size": (512, 4096), "messages_per_minute": (1, None), "messages_per_day": (1, None),
          "messages_kept": (1, None), "message_days": (1, 365)}
TEXT = "  Lantern conformance: é 日本 🏮\n<b>not bold</b> https://example.org/ \n"
LEVELS, DISPLAYS = ("quiet", "info", "important"), ("list", "brief", "banner", "poster")
KINDS = ("open_title", "open_homebrew", "get_title", "open_screen", "answer", "link")
RICH = [{"kind": "heading", "runs": [{"text": "Lantern conformance"}]},
        {"kind": "paragraph", "runs": [{"text": "One "}, {"text": "bold", "bold": True}, {"text": ",\ntwo lines."}]},
        {"kind": "list", "items": [{"runs": [{"text": "First"}]}, {"runs": [{"text": "Second"}]}]}]
ASKED = {"kind": "answer", "choices": [{"id": "yes", "label": "Yes"}, {"id": "no", "label": "No"}]}
RATE_PROBE = 30     # beyond this limit a minute, the suite does not try to reach it


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def picture(width=128, height=72):
    """A black PNG of its own each time, by a comment in it: a server that keeps an image keeps none of another run."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 1, 0, 0, 0, 0))
            + chunk(b"tEXt", b"Comment\0" + secrets.token_hex(8).encode())
            + chunk(b"IDAT", zlib.compress(bytes((width + 7) // 8 * height + height))) + chunk(b"IEND", b""))


def draft(body=TEXT, **more):
    return {"schema": 1, "client_id": secrets.token_hex(16), "body": body, **more}


class Messages:
    """Messages (SPEC.md § 5.9)."""

    def has_messages(self):
        """Whether the server has messages, for an admin that may not hold their scope (§ 4.2, § 5.9)."""
        return "admin" in self.scopes() and "message_size" in (self.hello.get("limits") or {})

    def c_messages_limits(self):
        limits = self.hello.get("limits") or {}
        for key, (low, high) in LIMITS.items():
            n = limits.get(key)
            expect(isinstance(n, int) and not isinstance(n, bool) and n >= low and (high is None or n <= high),
                   f"limits.{key} {n!r}: an integer from {low}" + (f" to {high}" if high else ""))
        parts = [k for k in ("message_levels", "message_displays", "message_actions", "message_rich", "message_image",
                             "message_views") if k in limits]
        return ", ".join(f"{k} {limits[k]}" for k in LIMITS) + "; beyond a text: " + (
            ", ".join(p.removeprefix("message_") for p in parts) or "nothing")

    def message_list(self, token=None, seed=None):
        """(every message of the account's view, its unread)."""
        items, cursor = [], None
        for _ in range(1000):
            path = self.api("/v1/messages?page_size=100") + (f"&cursor={quote(cursor, safe='')}" if cursor else "")
            r = self.http.request("GET", path, token=token, seed=seed)
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            doc = r.json()
            self.validate(doc, "messages", str(r))
            items += doc["items"]
            cursor = doc["next"]
            if cursor is None:
                ids = [i["id"] for i in items]
                expect(len(ids) == len(set(ids)), "a message twice")
                return items, doc["unread"]
        raise Fail("/v1/messages: still a next page after 1000")

    def c_messages_list(self):
        items, unread = self.message_list()
        times = [stamp(i["created"]) for i in items]
        expect(times == sorted(times, reverse=True), "not the newest first")
        now, days = datetime.now(timezone.utc), self.hello["limits"]["message_days"]
        # An hour of slack: a server may sweep what is too old now and then.
        expect(not items or times[-1] >= now - timedelta(days=days, hours=1),
               f"a message of {items[-1]['created'] if items else ''}, older than {days} days")
        late = [i["id"] for i in items if "expires" in i and stamp(i["expires"]) < now - timedelta(hours=1)]
        expect(not late, f"past their expires, still listed: {', '.join(late[:3])}")
        mine = sum(1 for i in items if i["from"] == "server" and not i["read"])
        expect(mine == unread, f"unread {unread}, {mine} message(s) of the server listed unread")
        self.only_announced(items)
        self.chosen_consoles(items)
        return f"{len(items)} message(s), {unread} unread"

    def only_announced(self, items):
        """A message holds no part that `limits` does not announce (L-5.9-25)."""
        limits = self.hello["limits"]
        for i in items:
            extra = [k for k, limit in (("display", "message_displays"), ("rich", "message_rich"), ("image", "message_image"),
                                        ("actions", "message_actions")) if k in i and limit not in limits]
            if i.get("level", "info") not in limits.get("message_levels", LEVELS[1:]):
                extra.append("level " + i["level"])
            extra += [f"a button {a['kind']}" for a in i.get("actions", []) if a["kind"] not in limits.get("message_actions", [])]
            expect(not extra, f"{i['id']} holds {', '.join(extra)}, which limits does not announce")
            if "rich" in i:
                plain = client.plain_rich(i["rich"])
                expect(plain in (None, i["body"]), f"{i['id']}: the plain text of rich is not body")

    def chosen_consoles(self, items):
        """The consoles a message was chosen for are among those whose telemetry may choose (L-5.9-51)."""
        targets = {t["console"] for i in items for t in i.get("targets", [])}
        if not targets or not self.features(self.hello).get("telemetry"):
            return
        r = self.http.request("GET", self.api("/v1/telemetry?page_size=1000"))
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        live = {e["console"] for e in r.json()["items"] if "messages" in e["uses"]}
        expect(targets <= live, f"targets names {', '.join(sorted(targets - live)[:3])}, whose use messages is not in effect")

    def c_messages_refused(self):
        size, path = self.hello["limits"]["message_size"], self.api("/v1/messages")
        bad = [("", 400), (" \n ", 400), ("a\tb", 400), ("a\x1b[31m", 400), ("a\x85b", 400), (None, 400),
               ("a" * (size + 1), 413), ("é" * (size // 2 + 1), 413)]
        for body, status in bad:
            r = self.http.request("POST", path, body=draft(body))
            self.expect_problem(r, [status], {"bad_request"} if status == 400 else {"too_large"})
        for client_id in (None, "short", "a" * 65, "not a client id at all"):
            r = self.http.request("POST", path, body={**draft(), "client_id": client_id})
            self.expect_problem(r, [400], {"bad_request"})
        r = self.http.request("POST", path, body=draft(reply_to="m_lantern-conformance"))
        self.expect_problem(r, [400], {"bad_request"})
        r = self.http.request("POST", self.api("/v1/messages/read"), body={"schema": 1, "up_to": "m_lantern-conformance"})
        self.expect_problem(r, [404], {"not_found"})
        self.expect_problem(self.http.request("DELETE", self.api("/v1/messages/m_lantern-conformance")), [404],
                            {"not_found"})
        return f"{len(bad)} bodies and 4 client_ids refused; an unknown message 404"

    # With the account --admin-writes made.

    def post(self, body, status, token=None, seed=None, admin=False):
        r = self.http.request("POST", self.api("/v1/admin/messages" if admin else "/v1/messages"), body=body,
                              token=token, seed=seed)
        expect(r.status == status, f"{r}, expected {status}" + problem_detail(r))
        self.validate(r.json(), "message", str(r))
        return r.json()

    def writer(self, cap=None):
        """(token, seed) of a device of the suite's own account, with the scopes library and messages."""
        name = self.made_account
        r = self.http.request("POST", self.api("/v1/admin/invitations"), body={
            "schema": 1, "user": name, "scopes": ["library", "messages"], "devices": 1, "note": "Lantern conformance",
            "expires": (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            **({"rating_cap": cap} if cap else {})})
        expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
        return self.own_device(["library", "messages"], r.json()["code"])

    def c_messages_write(self):
        if not self.args.admin_writes:
            raise Skip("it writes from an account of the suite's own: run with --admin-writes")
        name = getattr(self, "made_account", None)
        if name is None:
            raise Skip("no account of the suite's own (admin.users-write)")
        user = self.api(f"/v1/admin/users/{quote(name, safe='')}")
        had = next(u for u in self.admin_walk(self.api("/v1/admin/users"), "admin-users") if u["name"] == name)["scopes"]
        r = self.http.request("PATCH", user, body={"schema": 1, "scopes": sorted({*had, "library", "messages"})})
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        token, seed = self.writer()
        sent = draft(language="en", level="important", author="Someone", device="Another device",
                     expires="2020-01-01T00:00:00Z", announcement=True)
        first = self.post(sent, 201, token, seed)
        expect(first["body"] == TEXT, f"the text came back changed: {first['body']!r}, sent {TEXT!r}")
        expect(first["from"] == "account" and first.get("device") != "Another device", f"{first}: an account's message, its "
               "device the one the server knows")
        expect(self.post(sent, 200, token, seed)["id"] == first["id"], "the same client_id again: another message")
        r = self.http.request("POST", self.api("/v1/messages"), body={**sent, "body": "Something else"}, token=token,
                              seed=seed)
        self.expect_problem(r, [409], {"conflict"})
        platform, unknown = self.own_title(self.sample_platform())
        about = {"kind": "title", "platform": platform, "title_id": unknown}
        self.post(draft(subject=about), 201, token, seed)       # nothing says that the library lacks it (L-5.9-12)
        items, unread = self.message_list(token, seed)
        expect((len(items), unread) == (2, 0), f"{len(items)} message(s) and {unread} unread, expected 2 and 0")
        ids = {i["id"] for i in items}
        if "messages" in self.scopes():
            other = {i["id"] for i in self.message_list()[0]}
            expect(not ids & other, f"another account lists the messages of {name}")
        told = self.admin_walk(self.api(f"/v1/admin/messages?user={quote(name, safe='')}"), "admin-messages")
        expect({i["id"] for i in told} == ids and all(i.get("user") == name for i in told),
               f"{len(told)} message(s) of {name} for an admin, expected its {len(ids)}, with its name")
        self.wrote = {"token": token, "seed": seed, "first": first["id"], "sent": 2, "about": about}
        return f"{name}: 2 messages, one sent twice kept once; 409 for its client_id with another text"

    def c_messages_admin(self):
        wrote, name = getattr(self, "wrote", None), getattr(self, "made_account", None)
        if wrote is None:
            raise Skip("no message of the suite's own (messages.write)")
        token, seed = wrote["token"], wrote["seed"]
        soon = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for more in ({}, {"user": name, "everyone": True}, {"user": name + "x"}, {"user": name, "expires": "2020-01-01T00:00:00Z"},
                     {"user": name, "reply_to": "m_lantern-conformance"}, {"everyone": True, "reply_to": wrote["first"]}):
            r = self.http.request("POST", self.api("/v1/admin/messages"), body=draft(**more))
            self.expect_problem(r, [400], {"bad_request"})
        titles = [a for a in self.library() if a["platform"] == wrote["about"]["platform"]]
        known = {**wrote["about"], "title_id": titles[0]["title_id"]} if titles else wrote["about"]
        one = self.post(draft(user=name, reply_to=wrote["first"], level="important", expires=soon, subject=known), 201,
                        admin=True)
        expect("author" not in one, f"author {one.get('author')!r}: the administrator gave none")
        two = self.post(draft(user=name, author="Lantern conformance", subject=wrote["about"]), 201, admin=True)
        items, unread = self.message_list(token, seed)
        shown = {i["id"]: i for i in items}
        expect(unread == 2 and [i["id"] for i in items[:2]] == [two["id"], one["id"]],
               f"{unread} unread after two answers, the newest first expected")
        expect((shown[one["id"]].get("level"), shown[two["id"]].get("author")) == ("important", "Lantern conformance"),
               "the level or the author given is not the one shown")
        for up_to in (two["id"], one["id"]):        # the second names an older one: nothing goes back
            r = self.http.request("POST", self.api("/v1/messages/read"), body={"schema": 1, "up_to": up_to}, token=token,
                                  seed=seed)
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        other = self.writer({"age": 0, "unrated": "hide"})      # another device of the account, which may see no rated game
        items, unread = self.message_list(*other)
        expect(unread == 0, f"{unread} unread on another device of the account, all read on the first")
        ages = [client.rating_age(r, {"age": 0}) for (p, t), r in self.sheets().items()
                if (p, t) == (known["platform"], known["title_id"])]
        if not (ages and ages[0] == 0):
            about = [i["id"] for i in items if "subject" in i]
            expect(not about, f"a rating cap that hides the game leaves its subject in {', '.join(about[:3])}")
        r = self.http.request("DELETE", self.api(f"/v1/messages/{quote(one['id'], safe='')}"), token=token, seed=seed)
        expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        expect(one["id"] not in {i["id"] for i in self.message_list(*other)[0]}, "removed on a device, still on the other")
        told = self.admin_walk(self.api(f"/v1/admin/messages?user={quote(name, safe='')}"), "admin-messages")
        expect(one["id"] in {i["id"] for i in told}, "removed from the account's view, gone from the administrators'")
        return "2 answers, read up to the newest for every device, one removed from the account's view alone"

    # What a message holds beyond its text, and what comes back.

    def told(self, token, seed, mid):
        """A message as the suite's own account sees it."""
        found = next((i for i in self.message_list(token, seed)[0] if i["id"] == mid), None)
        expect(found is not None, f"{mid} is not in the account's view")
        return found

    def refused(self, more, why):
        r = self.http.request("POST", self.api("/v1/admin/messages"), body=draft(**{"user": self.made_account, **more}))
        expect(r.status != 201, f"{r}: {why}, expected 400")
        self.expect_problem(r, [400], {"bad_request"})

    def recipient(self, mid, name=None):
        name = name or self.made_account
        docs = self.admin_walk(self.api(f"/v1/admin/messages/{quote(mid, safe='')}/recipients"), "admin-message-recipients")
        found = next((d for d in docs if d["user"] == name), None)
        expect(found is not None, f"{name} is not among the recipients of {mid}")
        return found

    def need(self, *limits):
        """(token, seed) of the suite's own account; skips where a part is not announced."""
        wrote = getattr(self, "wrote", None)
        if wrote is None:
            raise Skip("no message of the suite's own (messages.write)")
        missing = [x for x in limits if x not in self.hello["limits"]]
        if missing:
            raise Skip(f"the server does not announce {', '.join(missing)}")
        return wrote["token"], wrote["seed"]

    def c_messages_parts(self):
        token, seed = self.need()
        limits, name = self.hello["limits"], self.made_account
        soon = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        body = client.plain_rich(RICH)
        kinds, displays = limits.get("message_actions", []), limits.get("message_displays", [])
        levels, blocks = limits.get("message_levels", LEVELS[1:]), limits.get("message_rich", 0)
        about = self.wrote["about"]
        buttons = {"open_title": {"kind": "open_title", **{k: about[k] for k in ("platform", "title_id")}},
                   "get_title": {"kind": "get_title", **{k: about[k] for k in ("platform", "title_id")}},
                   "open_homebrew": {"kind": "open_homebrew", "platform": about["platform"], "homebrew": "org.example.conformance"},
                   "open_screen": {"kind": "open_screen", "screen": "account"}, "answer": ASKED,
                   "link": {"kind": "link", "url": "https://example.org/conformance", "label": "Conformance"}}
        # What the server does not announce, and what no server takes.
        self.refused({"targeted": True}, "a message said to be chosen by telemetry")
        for level in LEVELS:
            if level not in levels:
                self.refused({"level": level}, f"the level {level}, not in limits.message_levels")
        for display in (*DISPLAYS, "hologram"):
            if display not in displays:
                self.refused({"display": display, "expires": soon}, f"the display {display}, not in limits.message_displays")
        for kind, button in {**buttons, "run": {"kind": "run", "command": "reboot"}}.items():
            if kind not in kinds:
                self.refused({"actions": [button]}, f"a button {kind}, not in limits.message_actions")
        for display in ("banner", "poster"):
            if display in displays:
                self.refused({"display": display}, f"a {display} without expires")
                if "quiet" in levels:
                    self.refused({"display": display, "expires": soon, "level": "quiet"}, f"a quiet {display}")
        if blocks < len(RICH):
            self.refused({"body": body, "rich": RICH}, f"{len(RICH)} blocks, limits.message_rich {blocks or 'absent'}")
        else:
            self.refused({"body": body + " and more", "rich": RICH}, "a rich whose plain text is not body")
            self.refused({"body": "x", "rich": [{"kind": "table", "runs": [{"text": "x"}]}]}, "a block of an unknown kind")
        if "link" in kinds:
            for url in ("http://example.org/", "https://example.org@example.net/", "javascript:alert(1)", "https://example.org/\n"):
                self.refused({"actions": [{"kind": "link", "url": url}]}, f"a link to {url!r}")
        if "answer" in kinds:
            self.refused({"actions": [{**ASKED, "choices": ASKED["choices"][:1]}]}, "an answer with one choice")
            self.refused({"actions": [ASKED, ASKED]}, "two answers")
        if "open_screen" in kinds:
            self.refused({"actions": [buttons["open_screen"]] * 4}, "four buttons")
        # What it announces comes back as sent.
        sent = {"user": name, "body": body if blocks >= len(RICH) else TEXT, "level": "important", "expires": soon,
                **({"rich": RICH} if blocks >= len(RICH) else {}), **({"display": displays[-1]} if displays else {})}
        some = [buttons[k] for k in kinds if k in buttons]
        for n in range(0, max(len(some), 1), 3):
            one = {**sent, **({"actions": some[n:n + 3]} if some else {})}
            got = self.told(token, seed, self.post(draft(**one), 201, admin=True)["id"])
            for key in ("body", "level", "display", "rich"):
                expect(got.get(key) == one.get(key), f"{key} came back {got.get(key)!r}, sent {one.get(key)!r}")
            back = [{k: v for k, v in a.items() if k != "name"} for a in got.get("actions", [])]
            expect(back == one.get("actions", []), f"the buttons came back {back}, sent {one.get('actions', [])}")
            expect("targeted" not in got, "targeted, and telemetry did not choose it")
        # An account's own message holds none of it (L-5.9-11): its fields are ignored.
        if self.wrote["sent"] < min(limits["messages_per_minute"], limits["messages_per_day"]):
            own = self.post(draft(display="poster", rich=RICH, actions=[ASKED], image={"sha256": "0" * 64}), 201, token, seed)
            self.wrote["sent"] += 1
            expect(not {"display", "rich", "actions", "image"} & set(own), "an account's message with an administrator's parts")
        return f"{len(some)} kind(s) of buttons, displays {', '.join(displays) or 'none'}, {blocks} block(s) at most"

    def c_messages_quiet(self):
        token, seed = self.need("message_levels")
        if "quiet" not in self.hello["limits"]["message_levels"]:
            raise Skip("the server has no level quiet")

        def count():
            r = self.http.request("GET", self.api("/v1/messages?page_size=1"), token=token, seed=seed)
            doc = r.json()
            self.validate(doc, "messages", str(r))
            expect("unread_quiet" in doc, f"{r}: no unread_quiet, with the level quiet announced")
            return doc["unread"], doc["unread_quiet"]
        before = count()
        self.post(draft(user=self.made_account, level="quiet"), 201, admin=True)
        after = count()
        expect(after == (before[0] + 1, before[1] + 1), f"unread, unread_quiet {after} after a quiet message, {before} before")
        return f"{after[0]} unread, {after[1]} of them quiet"

    def c_messages_image(self):
        token, seed = self.need("message_image")
        data = picture()
        sha, most = hashlib.sha256(data).hexdigest(), self.hello["limits"]["message_image"]

        def put(sha, data, status):
            r = self.http.request("PUT", self.api(f"/v1/admin/messages/images/{sha}"), body=data)
            if status == 204:
                expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
            else:
                self.expect_problem(r, [status], {"bad_request"} if status == 400 else {"too_large"})
        self.refused({"image": {"sha256": sha}}, "an image the server does not have")
        put("0" * 64, data, 400)
        for bad in (b"GIF89a" + bytes(32), picture(1288, 72), picture(128, 728), data[:-20]):
            put(hashlib.sha256(bad).hexdigest(), bad, 400)
        put(hashlib.sha256(bytes(most + 1)).hexdigest(), bytes(most + 1), 413)
        put(sha, data, 204)
        put(sha, data, 204)
        address = self.api(f"/v1/messages/images/{sha}")
        self.expect_problem(self.http.request("GET", address, token=token, seed=seed), [404], {"not_found"})
        mid = self.post(draft(user=self.made_account, image={"sha256": sha}), 201, admin=True)["id"]
        image = self.told(token, seed, mid).get("image")
        expect(image is not None and image["sha256"] == sha, f"{mid}: image {image}, sent {sha}")
        path = self.file_path(image["url"])
        r = self.http.request("GET", path, token=token, seed=seed, raw=True, limit=most)
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        problem = client.message_image_problem(r.body, image)
        expect(problem is None, f"{r}: a client refuses this image for its {problem} ({image})")
        expect(r.ctype == image["type"], f"{r}: Content-Type {r.ctype or 'none'}, the message says {image['type']}")
        r = self.http.request("GET", path, auth="none")
        expect(r.status in (401, 404), f"{r}: a message's image without a token, expected 401")
        return f"{image['width']}x{image['height']}, {image['size']} bytes, for who sees the message"

    def c_messages_answer(self):
        token, seed = self.need("message_actions")
        if "answer" not in self.hello["limits"]["message_actions"]:
            raise Skip("the server takes no answer")
        mid = self.post(draft(user=self.made_account, actions=[ASKED]), 201, admin=True)["id"]
        plain = self.post(draft(user=self.made_account), 201, admin=True)["id"]

        def answer(mid, choice):
            return self.http.request("PUT", self.api(f"/v1/messages/{quote(mid, safe='')}/answer"),
                                     body={"schema": 1, "choice": choice}, token=token, seed=seed)
        self.expect_problem(answer(mid, "maybe"), [400], {"bad_request"})
        self.expect_problem(answer(plain, "yes"), [400], {"bad_request"})
        self.expect_problem(answer("m_lantern-conformance", "yes"), [404], {"not_found"})
        expect("answer" not in self.recipient(mid), "an answer before any was given")
        for choice in ("yes", "no"):        # the last one holds
            r = answer(mid, choice)
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        chosen = self.told(*self.writer(), mid)["actions"][0].get("chosen")
        expect(chosen == "no", f"chosen {chosen!r} on another device of the account, answered no")
        given = self.recipient(mid).get("answer") or {}
        expect(given.get("choice") == "no", f"the administrators read {given}, answered no")
        expect("seen" not in self.recipient(mid), "an answer taken for a view")
        return "answered, changed, on every device and for the administrators"

    def c_messages_views(self):
        token, seed = self.need("message_views")

        def share(views, status=200):
            r = self.http.request("PATCH", self.api("/v1/account"), body={"schema": 1, "views": views}, token=token, seed=seed)
            expect(r.status == status, f"{r}, expected {status}" + problem_detail(r))
            if status == 200:
                self.validate(r.json(), "account", str(r))
                expect(r.json().get("views") is views, f"{r}: views {r.json().get('views')}, asked {views}")

        def saw(*ids, **more):
            r = self.http.request("POST", self.api("/v1/messages/read"), body={"schema": 1, "seen": list(ids), **more},
                                  token=token, seed=seed)
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        r = self.http.request("GET", self.api("/v1/account"), token=token, seed=seed)
        expect(r.status == 200 and r.json().get("views") is False, f"{r}: views {r.json().get('views')} before anyone agreed, "
               "expected false")
        mid = self.post(draft(user=self.made_account), 201, admin=True)["id"]
        saw(mid, up_to=mid)
        first = self.recipient(mid)
        expect(first.get("views") is False and "seen" not in first, f"{first}: the account does not share its views")
        share("yes", 400)
        share(True)
        expect("seen" not in self.recipient(mid), "a view from before the agreement")
        saw(mid, "m_lantern-conformance")
        shared = self.recipient(mid)
        expect(shared.get("views") is True and "seen" in shared, f"{shared}: seen, and the account shares it")
        share(False)
        stopped = self.recipient(mid)
        expect(stopped.get("views") is False and "seen" not in stopped, f"{stopped}: the account stopped sharing its views")
        share(True)
        expect("seen" not in self.recipient(mid), "a view that came back once stopped")
        share(False)
        return "off until agreed to, then seen, erased when stopped"

    def c_messages_event(self):
        wrote = getattr(self, "wrote", None)
        if wrote is None:
            raise Skip("no message of the suite's own (messages.write)")
        if not self.features(self.hello)["events"]:
            raise Skip("the server offers no events")
        token, seed = wrote["token"], wrote["seed"]
        r = self.http.request("GET", self.api("/v1/changes"), token=token, seed=seed)
        if r.status != 200:
            raise Skip(f"{r}: no token to wait from")
        since = r.json()["since"]
        m = self.post(draft(user=self.made_account), 201, admin=True)
        r = self.http.request("GET", self.api(f"/v1/changes?since={quote(since, safe='')}&wait=5"), token=token, seed=seed)
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        self.validate(r.json(), "changes", str(r))
        found = [e for e in r.json().get("events", []) if e["event"] == "message"]
        for e in found:
            self.validate(e, "event", "the event message")
        mine = next((e["data"] for e in found if e["data"].get("id") == m["id"]), None)
        expect(mine is not None, f"no event message for {m['id']} within 5 s")
        count = self.message_list(token, seed)[1]
        expect(mine.get("from") == "server" and mine.get("unread") == count, f"{mine}: from server, {count} unread expected")
        expect(TEXT.strip() not in r.body.decode(errors="replace") and not {"body", "author", "subject"} & set(mine),
               "the event holds the message's text")
        return "an id, who wrote and the count of unread; no text"

    def c_messages_rate(self):
        wrote, limits = getattr(self, "wrote", None), self.hello["limits"]
        if wrote is None:
            raise Skip("no message of the suite's own (messages.write)")
        most = min(limits["messages_per_minute"], limits["messages_per_day"])
        if most > RATE_PROBE:
            raise Skip(f"{most} messages a minute: too many to write")
        for n in range(most + 1):
            r = self.http.request("POST", self.api("/v1/messages"), body=draft(f"Lantern conformance {n}"),
                                  token=wrote["token"], seed=wrote["seed"])
            if r.status == 429:
                self.expect_problem(r, [429], {"slow_down"})
                after = (r.header("Retry-After") or "").strip()
                expect(after.isdigit(), f"{r}: Retry-After {after or 'none'}")
                expect(n + wrote["sent"] >= most, f"429 after {n + wrote['sent']} messages, limits say {most}")
                return f"429 after {n + wrote['sent']} messages, Retry-After {after}"
            expect(r.status == 201, f"{r}, expected 201 or 429" + problem_detail(r))
        raise Fail(f"{most + 1 + wrote['sent']} messages in a minute, no 429")
