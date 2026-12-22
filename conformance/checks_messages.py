"""The conformance suite's checks of messages (SPEC.md § 5.9, feature `messages`): their limits, one's own, what a
server refuses, a conversation with the administrators, its event. A mixin of run.py's Suite, as
checks_account.py is.

The suite writes to nobody: with --admin-writes, the account it made (run.py's admin.users-write) writes and is
answered, and its messages go with it when it is deleted. It never sends an announcement, which every real account
would get.
"""
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None

LIMITS = {"message_size": (512, 4096), "messages_per_minute": (1, None), "messages_per_day": (1, None),
          "messages_kept": (1, None), "message_days": (1, 365)}
TEXT = "  Lantern conformance: é 日本 🏮\n<b>not bold</b> https://example.org/ \n"
RATE_PROBE = 30     # beyond this limit a minute, the suite does not try to reach it


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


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
        return ", ".join(f"{k} {limits[k]}" for k in LIMITS)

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
        return f"{len(items)} message(s), {unread} unread"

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
        expect(mine.get("from") == "server" and mine.get("unread") == 1, f"{mine}: from server, 1 unread expected")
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
