"""The conformance suite's checks of who runs a server (SPEC.md § 4.2, `about` and its icon), of the scopes a server
does not know at pairing (§ 5.2), and of one's own account (§ 5.8, feature `account`): the account and its device, its
devices, its activity, signing out. A mixin of run.py's Suite, which gives it http, hello, keyed_pairing() and the
rest, as checks_v05.py to checks_v11.py are.

The suite never signs out the device whose token it was given, nor erases its account's activity: with the scope
`admin` it pairs a device of its own to rename and sign out, and with --admin-writes it uses the account it made
(run.py's admin.users-write) to erase an activity, and to sign out a device of a frozen account.
"""
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

import checks_v05
import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None

APP = {"name": "Lantern conformance", "version": "1"}
COUNTED = {"devices": "account", "saves": "saves", "requests": "requests", "messages": "messages",
           "unread": "messages", "app_backups": "app_backups", "telemetry": "account"}     # account's totals, by scope (§ 5.8)
BAD_UPDATES = ({}, {"device": ""}, {"device": "a\x07b"}, {"device": "x" * 513})


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


class Account:
    """Who runs the server, and one's own account."""

    # Who runs the server (SPEC.md § 4.2).

    def c_about(self):
        mine, anon = self.hello.get("about"), (self.hello_anon or {}).get("about")
        if mine is None and anon is None:
            raise Skip("the server says nothing of who runs it")
        shown = [{k: v if k != "text" else "…" for k, v in (a or {}).items()} for a in (mine, anon)]
        expect(shown[0] == shown[1], f"about differs with a token ({mine}) and without one ({anon})")
        icon, note = mine.get("icon"), "no icon"
        if icon:
            u = urlsplit(icon["url"])
            expect(not u.netloc or (u.scheme, u.netloc) == (self.origin.scheme, self.origin.netloc),
                   f"about.icon {icon['url']}: not on the server's origin")
            expect(icon["sha256"] in u.path, f"about.icon {icon['url']}: its address does not hold its SHA-256")
            r = self.http.request("GET", self.file_path(icon["url"]), auth="none", limit=client.ICON_LIMIT, raw=True)
            expect(r.status == 200, f"{r}: the icon without a token, expected 200" + problem_detail(r))
            problem = "size" if r.truncated else client.icon_problem(r.body, icon)
            expect(problem is None, f"{r}: a client refuses this icon for its {problem} (about.icon {icon})")
            expect(r.ctype == icon["type"], f"{r}: Content-Type {r.ctype or 'none'}, about.icon says {icon['type']}")
            note = f"its icon {icon['type']}, {icon['width']} pixels a side, {icon['size']} bytes"
        return f"{', '.join(sorted(mine))}; {note}"

    # A scope of a later version (SPEC.md § 5.2).

    def c_unknown_scope(self):
        later = "x-lantern-conformance"
        _, _, r = self.keyed_pairing(["library", later], app=APP)
        expect(r.status == 200, f"{r}: a scope unknown to the server beside library, expected 200" + problem_detail(r))
        _, _, r = self.keyed_pairing([later])
        self.expect_problem(r, [400], {"bad_request"})
        return "ignored beside library; alone, 400"

    # One's own account (SPEC.md § 5.8).

    def c_account_offered(self):
        anon = self.features(self.hello_anon)
        expect(not anon["account"], f"features.account {anon['account']} without a token, expected 0")
        if self.args.token is None or self.hello["account"]["state"] != "active":
            raise Skip("no token of an active account to see it with")
        if not self.features(self.hello)["account"]:
            raise Warn("the server issues tokens but does not offer account: a device cannot sign out")
        return f"features.account {self.features(self.hello)['account']}"

    def account_of(self, token=None, seed=None):
        """GET /v1/account by the suite's device, or by the one of `token`."""
        r = self.http.request("GET", self.api("/v1/account"), token=token, seed=seed)
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        self.validate(r.json(), "account", str(r))
        return r.json()

    def account_list(self, what, token=None, seed=None):
        """Every item of /v1/account/devices or /v1/account/activity."""
        items, cursor = [], None
        for _ in range(1000):
            path = self.api(f"/v1/account/{what}?page_size=100") + (f"&cursor={quote(cursor, safe='')}" if cursor else "")
            r = self.http.request("GET", path, token=token, seed=seed)
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            self.validate(r.json(), f"account-{what}", str(r))
            items += r.json()["items"]
            cursor = r.json()["next"]
            if cursor is None:
                ids = [i["id"] for i in items]
                expect(len(ids) == len(set(ids)), f"{what}: an item twice")
                return items
        raise Fail(f"/v1/account/{what}: still a next page after 1000")

    def c_account_view(self):
        doc, told = self.account_of(), self.hello["account"]
        expect(doc["name"] == told.get("name"), f"account {doc['name']}, the handshake says {told.get('name')}")
        device = doc["device"]
        expect(set(device["scopes"]) == self.scopes(), f"device.scopes {device['scopes']}, the handshake says "
                                                       f"{sorted(self.scopes())}")
        expect(device.get("rating_cap") == told.get("rating_cap"),
               f"device.rating_cap {device.get('rating_cap')}, the handshake says {told.get('rating_cap')}")
        beyond = [k for k, scope in COUNTED.items() if k in doc["totals"] and scope not in self.scopes()]
        beyond += ["scopes"] if "scopes" in doc and "account" not in self.scopes() else []
        expect(not beyond, f"given to a token without their scope: {', '.join(beyond)}")
        return f"{doc['name']}, on {device['device']}; counts {doc['totals']}"

    def needs_account_scope(self, what):
        if "account" not in self.scopes():
            r = self.http.request("GET", self.api(f"/v1/account/{what}"))
            self.expect_problem(r, [403], {"forbidden"})
            raise Blind("403 without it: the token lacks the scope account")

    def c_account_devices(self):
        self.needs_account_scope("devices")
        items = self.account_list("devices")
        here = [d for d in items if d.get("current")]
        expect(len(here) == 1, f"{len(here)} device(s) said current, expected the caller's alone")
        expect(here[0]["id"] == self.account_of()["device"]["id"], "the device said current is not GET /v1/account's")
        times = [stamp(d["created"]) for d in items]
        expect(times == sorted(times, reverse=True), "not the last paired first")
        if "admin" in self.scopes():
            name = self.hello["account"]["name"]
            told = self.admin_walk(self.api(f"/v1/admin/devices?user={quote(name, safe='')}"), "admin-devices")
            expect(sorted((d["device"], d["created"]) for d in items) == sorted((d["device"], d["created"]) for d in told),
                   f"{len(items)} device(s), not the {len(told)} the administration API lists for {name}")
        return f"{len(items)} device(s)"

    def c_account_activity(self):
        self.needs_account_scope("activity")
        days = self.hello["limits"]["activity_days"]
        items = self.account_list("activity")
        times = [stamp(i["time"]) for i in items]
        expect(times == sorted(times, reverse=True), "not the newest first")
        expect(days or not items, f"{len(items)} item(s), activity_days 0")
        # An hour of slack: a server may sweep what is too old now and then.
        old = datetime.now(timezone.utc) - timedelta(days=days, hours=1)
        expect(not items or times[-1] >= old, f"an item of {items[-1]['time'] if items else ''}, older than {days} days")
        return f"{len(items)} item(s), kept {days} days"

    def own_device(self, scopes, invitation=None):
        """(token, seed) of a device of the suite's own, approved through the administration API or by `invitation`."""
        seed, _, r = self.keyed_pairing(scopes, invitation, app=APP)
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        if not invitation:
            found = self.waiting(r.json()["code"])
            expect(found.get("app") in (None, APP), f"the waiting pairing's app {found.get('app')}, sent {APP}")
            d = self.http.request("POST", self.api(f"/v1/admin/pairings/{quote(found['id'], safe='')}"),
                                  body={"schema": 1, "decision": "approve"})
            expect(d.status == 204, f"{d}, expected 204" + problem_detail(d))
        return self.collect(r.json()["poll"], seed)["token"], seed

    def c_account_device(self):
        if not {"admin", "account", "library"} <= self.scopes():
            raise Skip("needs the scopes admin, account and library, to pair a device of the suite's own")
        token, seed = self.own_device(["library", "account"])
        self.guest = token, seed
        path = self.api("/v1/account/devices/current")
        before = self.account_of(token, seed)["device"]
        for fields in BAD_UPDATES:
            r = self.http.request("PATCH", path, token=token, seed=seed, body={"schema": 1, **fields})
            self.expect_problem(r, [400], {"bad_request"})
        name, app = before["device"] + " renamed", {**APP, "version": "2"}
        r = self.http.request("PATCH", path, token=token, seed=seed, body={"schema": 1, "device": name, "app": app})
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        self.validate(r.json(), "account-device", str(r))
        expect((r.json()["id"], r.json()["device"], r.json()["scopes"]) == (before["id"], name, before["scopes"]),
               f"{r}: {r.json()}, expected the same device and scopes, named {name}")
        listed = next((d for d in self.account_list("devices") if d["device"] == name), None)
        expect(listed is not None and not listed.get("current"), f"{name} is not among the account's other devices")
        return f"{before['device']} renamed; {len(BAD_UPDATES)} bad names refused (400)"

    def c_account_download(self):
        if getattr(self, "guest", None) is None:
            raise Skip("no device of the suite's own (account.device)")
        if not self.hello["limits"]["activity_days"]:
            raise Skip("activity_days 0: the server keeps none")
        (token, seed), apps = self.guest, [a for a in self.library() if 1 < a["size"] <= self.args.max_download]
        if not apps:
            raise Skip("no file to read within --max-download")
        app = min(apps, key=lambda a: a["size"])
        for part in ("bytes=0-0", f"bytes=1-{app['size'] - 1}", None):
            r = self.http.request("GET", self.file_path(app["file"]), token=token, seed=seed, limit=app["size"], raw=True,
                                  headers={"Range": part} if part else None)
            expect(r.status in (200, 206), f"{r}, expected the file" + problem_detail(r))
        name = self.account_of(token, seed)["device"]["device"]
        found = [i for i in self.account_list("activity", token, seed) if i["kind"] == "download" and i["device"] == name]
        expect(len(found) == 1 and found[0].get("title_id") == app["title_id"],
               f"{len(found)} download(s) kept for one file read in three requests by {name}, expected one, of "
               f"{app['title_id']}")
        return f"{app['id']} read in 3 requests: one item"

    def c_account_sign_out(self):
        path = self.api("/v1/account/devices/current")
        self.expect_problem(self.http.request("DELETE", path, auth="none"), [401], {"unauthorized"})
        if getattr(self, "guest", None) is None:
            raise Skip("401 without a token; no device of the suite's own to sign out (account.device)")
        token, seed = self.guest
        name = self.account_of(token, seed)["device"]["device"]
        stream = self.open_stream(token=token, seed=seed) if self.features(self.hello)["events"] else None
        try:
            r = self.http.request("DELETE", path, token=token, seed=seed)
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
            self.guest = None
            self.expect_problem(self.http.request("GET", self.api("/v1/"), token=token, seed=seed), [401], {"unauthorized"})
            expect(name not in {d["device"] for d in self.account_list("devices")}, f"{name} is still listed")
            if not isinstance(stream, checks_v05.Stream):
                return f"{name}: 204, then 401"
            beat, t0 = self.events_limits().get("heartbeat", 60), time.monotonic()
            stream.blocks(beat + 5, stop=lambda b: any("end" in x for x in b))
            expect(stream.closed, f"the stream of a device signed out still open {beat + 5} s later")
            return f"{name}: 204, then 401; its stream ended {time.monotonic() - t0:.1f} s later"
        finally:
            if isinstance(stream, checks_v05.Stream):
                stream.close()

    def c_account_own(self):
        """The account --admin-writes made: it sees itself alone, erases its activity, and signs out while frozen."""
        if not self.args.admin_writes:
            raise Skip("it uses an account of the suite's own: run with --admin-writes")
        name = getattr(self, "made_account", None)
        if name is None:
            raise Skip("no account of the suite's own (admin.users-write)")
        user = self.api(f"/v1/admin/users/{quote(name, safe='')}")
        had = next(u for u in self.admin_walk(self.api("/v1/admin/users"), "admin-users") if u["name"] == name)["scopes"]
        r = self.http.request("PATCH", user, body={"schema": 1, "scopes": sorted({*had, "library", "account"})})
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        expires = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = self.http.request("POST", self.api("/v1/admin/invitations"), body={
            "schema": 1, "user": name, "scopes": ["library", "account"], "expires": expires, "devices": 1,
            "note": "Lantern conformance"})
        expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
        token, seed = self.own_device(["library", "account"], r.json()["code"])
        me = self.account_of(token, seed)
        expect(me["name"] == name, f"account {me['name']}, the invitation is for {name}")
        devices = self.account_list("devices", token, seed)
        expect([d["id"] for d in devices] == [me["device"]["id"]],
               f"{len(devices)} device(s), the account has one: {', '.join(d['device'] for d in devices)}")
        other = {i["device"] for i in self.account_list("activity", token, seed)} - {me["device"]["device"]}
        expect(not other, f"the activity of a new account has devices that are not its own: {', '.join(sorted(other))}")
        r = self.http.request("DELETE", self.api("/v1/account/activity"), token=token, seed=seed)
        expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        left = self.account_list("activity", token, seed)
        expect(not left, f"{len(left)} item(s) left after DELETE")
        reason = "Lantern conformance"
        r = self.http.request("PATCH", user, body={"schema": 1, "state": "frozen", "suspension": {"reason": reason}})
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        self.expect_problem(self.http.request("GET", self.api("/v1/account"), token=token, seed=seed), [403],
                            {"account_frozen"})
        self.check_suspended(user, token, seed, reason)
        r = self.http.request("DELETE", self.api("/v1/account/devices/current"), token=token, seed=seed)
        expect(r.status == 204, f"{r}: a frozen account's device signing out, expected 204" + problem_detail(r))
        after = self.http.request("GET", self.api("/v1/"), token=token, seed=seed)
        self.expect_problem(after, [401], {"unauthorized"})
        r = self.http.request("PATCH", user, body={"schema": 1, "state": "active"})
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        return f"{name}: its device and activity alone, erased; frozen: 403, but signed out (204, then 401)"

    def check_suspended(self, user, token, seed, reason):
        """A suspended token's handshake (§ 5.11): its reason, and nothing open but messages."""
        hello = self.http.request("GET", self.api("/v1/"), token=token, seed=seed).json()
        expect(hello["account"]["state"] == "frozen", f"account.state {hello['account']['state']!r} once frozen")
        said = hello["account"].get("suspension")
        on = [f for f, v in self.features(hello).items() if v and f not in ("pairing", "signatures", "messages")]
        expect(not on, f"features offered to a suspended token: {', '.join(on)}")
        messages = self.http.request("GET", self.api("/v1/messages"), token=token, seed=seed)
        if self.features(hello)["messages"]:
            expect(messages.status == 200, f"{messages}, expected 200" + problem_detail(messages))
        else:
            self.expect_problem(messages, [403, 404], {"account_frozen", "forbidden", "not_found"})
        if said is None:        # `suspension` is the server's to give
            return
        expect(said.get("reason") == reason, f"suspension.reason {said.get('reason')!r}, {reason!r} was written")
        r = self.http.request("PATCH", user, body={"schema": 1, "state": "frozen", "suspension": {"reason": "x" * 513}})
        self.expect_problem(r, [400], {"bad_request"})
