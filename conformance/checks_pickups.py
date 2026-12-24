"""The conformance suite's checks of the games left for a console (SPEC.md § 23) and of the two pages that a web site may
link to (§ 24). A mixin of run.py's Suite, as checks_v05.py to checks_v11.py are.

It leaves games of the library for its own device alone, never for a console of the account's, says what became of
them, and withdraws them. It asks for the pages as a browser that is not signed in does, and sends no form. What only
a person signed in there sees is on run.py's list of what the suite cannot see.
"""
import re
import secrets
from urllib.parse import quote, urlsplit

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None
OPEN = ("waiting", "seen", "queued")
TITLE, SHARE = "/.well-known/lantern-title", "/.well-known/lantern-share"
IDS = {"switch": ("0100ABCD00010000", "0100ABCD00020000"), "3ds": ("0004000000ABCD00", "0004000000ABCE00"),
       "vita": ("ABCD00001", "ABCD00002"), "ps4": ("ABCD00001", "ABCD00002"),
       "android": ("org.example.one", "org.example.two")}


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def directives(r):
    """{name: value} of a Content-Security-Policy."""
    parts = [p.strip().split(None, 1) for p in (r.header("Content-Security-Policy") or "").split(";") if p.strip()]
    return {p[0].lower(): p[1].strip() if len(p) > 1 else "" for p in parts}


def still(body):
    """A page without what changes at each answer: the values drawn at random."""
    return re.sub(rb"[A-Za-z0-9_+/=-]{16,}", b"*", body)


class Pickups:
    """§ 23's checks, then § 24's."""

    def pickup_call(self, method, path, body=None, statuses=(200,), schema=None, platform=None):
        r = self.http.request(method, self.api("/v1/pickups" + path), body=body, platform=platform)
        expect(r.status in statuses, f"{r}, expected {' or '.join(map(str, statuses))}" + problem_detail(r))
        doc = r.json() if r.status != 204 else None
        if schema:
            self.validate(doc, schema, str(r))
        return r, doc

    def pickup_list(self, path, schema):
        items, cursor = [], None
        for _ in range(1000):
            more = f"&cursor={quote(cursor, safe='')}" if cursor else ""
            _, doc = self.pickup_call("GET", path + more, schema=schema)
            items += doc["items"]
            cursor = doc["next"]
            if cursor is None:
                ids = [i["id"] for i in items]
                expect(len(ids) == len(set(ids)), f"{path}: an item twice")
                return items
        raise Fail(f"/v1/pickups{path}: still a next page after 1000")

    def pickup_me(self):
        return next((c for c in self.pickup_list("/consoles?page_size=100", "pickup-consoles") if c.get("current")), None)

    def pickup_says(self, accept, statuses=(200,)):
        """The suite's own device says what it does with a pickup, as one of the platform of the sample."""
        return self.pickup_call("PUT", "/consoles/current", {"schema": 1, "accept": accept}, statuses,
                                "pickup-console" if statuses == (200,) else None, self.sample_platform())[1]

    def pickup_new(self, title_ids, statuses=(200, 201), **more):
        body = {"schema": 1, "client_id": secrets.token_urlsafe(16), "platform": self.sample["platform"],
                "title_ids": title_ids, **more}
        if statuses == (400,) or statuses == (409,):
            return self.pickup_call("POST", "", {k: v for k, v in body.items() if v is not None}, statuses), body
        r, doc = self.pickup_call("POST", "", body, statuses, "pickup-created")
        for i in doc["items"]:
            self.pickups_left.append(i["id"])
        expect(r.status == (201 if doc["items"] else 200) or more.get("client_id"), f"{r}: {len(doc['items'])} left")
        return doc, body

    def pickup_sample(self):
        """A title of the library that the suite's own device takes, once what it accepts is set."""
        if not self.sample or self.sample["platform"] == "web":
            raise Skip("the library has no app to leave for a console")
        self.pickups_left = getattr(self, "pickups_left", [])
        self.pickup_says("ask")
        me = self.pickup_me()
        expect(me is not None and me["accept"] == "ask", "the device that just said ask is not in the list as current")
        for i in self.pickup_list("?console=current&state=open&page_size=100", "pickups"):
            if i["title_id"] == self.sample["title_id"]:
                raise Skip("this device already has that game waiting")
        return self.sample["title_id"], me

    def c_pickups_limits(self):
        limits = self.hello["limits"]
        for name, top in (("pickup_days", 30), ("pickups_per_console", 100), ("pickups_per_account", 1000)):
            v = limits.get(name)
            expect(type(v) is int and 1 <= v <= top, f"limits.{name} {v!r}, expected 1 to {top}")
        return ", ".join(f"{k} {limits[k]}" for k in ("pickup_days", "pickups_per_console", "pickups_per_account"))

    def c_pickups_list(self):
        items = self.pickup_list("?page_size=100", "pickups")
        times = [i["created"] for i in items]
        expect(times == sorted(times, reverse=True), "not the newest first")
        live = self.pickup_list("?state=open&page_size=100", "pickups")
        expect(all(i["state"] in OPEN for i in live), "?state=open lists one that is not")
        consoles = {c["id"] for c in self.pickup_list("/consoles?page_size=100", "pickup-consoles")}
        gone = {i["console"] for i in live} - consoles
        expect(not gone, f"open for a console that is not in the list: {sorted(gone)[:3]}")
        return f"{len(items)}, {len(live)} open, for {len(consoles)} console(s)"

    def c_pickups_consoles(self):
        before = self.pickup_me()
        self.pickup_was = before["accept"] if before else "none"
        self.expect_problem(self.http.request("PUT", self.api("/v1/pickups/consoles/current"),
                                              body={"schema": 1, "accept": "ask"}), [400], {"bad_request"})
        self.pickup_says("always", (400,))
        doc = self.pickup_says("ask")
        expect(doc["accept"] == "ask" and doc.get("current") is True, f"ask said, {doc} answered")
        me = self.pickup_me()
        expect(me is not None and me["id"] == doc["id"] and me["accept"] == "ask", f"ask said, {me} listed")
        r = self.http.request("GET", self.api("/v1/account"))
        cap = r.status == 200 and r.json().get("device", {}).get("rating_cap")
        if cap:
            self.expect_problem(self.http.request("PUT", self.api("/v1/pickups/consoles/current"),
                                                  body={"schema": 1, "accept": "auto"}, platform=self.sample_platform()),
                                [403], {"forbidden"})
        return "none, ask or auto alone, with a platform; listed at once" + ("; auto refused with a rating cap" if cap else "")

    def c_pickups_refused(self):
        tid, me = self.pickup_sample()
        mine, some = [me["id"]], self.other_title(tid)
        for what, title_ids, more in (
                ("consoles and all", [tid], {"consoles": mine, "all": True}), ("neither", [tid], {}),
                ("no game", [], {"consoles": mine}), ("a game twice", [tid, tid], {"consoles": mine}),
                ("nine games", [f"x-{i}" for i in range(9)], {"consoles": mine}),
                ("an id of no form", ["not a title id"], {"consoles": mine}),
                ("33 consoles", [tid], {"consoles": [f"d_x{i}" for i in range(33)]}),
                ("without client_id", [tid], {"consoles": mine, "client_id": None})):
            try:
                self.pickup_new(title_ids, (400,), **more)
            except Fail as e:
                raise Fail(f"{what}: {e}") from None
        doc, _ = self.pickup_new([some], consoles=mine)
        expect(not doc["items"] and doc["refused"] == [{"title_id": some, "console": me["id"], "reason": "title"}],
               f"a game that the library does not have: {doc}")
        doc, _ = self.pickup_new([tid], consoles=["d_lantern-conformance"])
        expect(not doc["items"] and [x["reason"] for x in doc["refused"]] == ["console"], f"a console that is none: {doc}")
        self.pickup_says("none")
        doc, _ = self.pickup_new([tid], consoles=mine)
        expect(not doc["items"] and [x["reason"] for x in doc["refused"]] == ["console"], f"a console that accepts none: {doc}")
        self.pickup_says("ask")
        return "8 malformed with 400; title and console, each with its reason"

    def other_title(self, tid):
        """An id of the platform's form that the library does not have."""
        platform = self.sample["platform"]
        have = {a["title_id"] for a in self.apps or [self.sample]}
        other = next((i for i in IDS.get(platform, ("x-lantern-conformance",)) if i not in have), None)
        if other is None or platform == "switch":
            other = next(i for i in (f"010000{n:06X}E000" for n in range(0xFACADE, 0xFACADF + len(have))) if i not in have)
        return other

    def c_pickups_cycle(self):
        tid, me = self.pickup_sample()
        platform, mine = self.sample["platform"], [me["id"]]
        doc, sent = self.pickup_new([tid], (201,), consoles=mine)
        expect(len(doc["items"]) == 1 and not doc["refused"], f"one game for one console: {doc}")
        p = doc["items"][0]
        expect((p["platform"], p["title_id"], p["console"], p["state"]) == (platform, tid, me["id"], "waiting"),
               f"{p} is not what was left")
        r, again = self.pickup_call("POST", "", sent, (200,), "pickup-created")
        expect(again["items"] == doc["items"], f"{r}: sent again, {again['items']}")
        self.expect_problem(self.http.request("POST", self.api("/v1/pickups"), body={**sent, "title_ids": [self.other_title(tid)]}),
                            [409], {"conflict"})
        more, _ = self.pickup_new([tid], consoles=mine)
        expect([x["reason"] for x in more["refused"]] == ["waiting"], f"left twice: {more}")
        listed = self.pickup_list("?console=current&state=open&page_size=100", "pickups")
        expect(p in listed, "not in ?console=current&state=open")
        path = f"/{quote(p['id'], safe='')}/state"
        for body in ({"state": "waiting"}, {"state": "expired"}, {"state": "lost"}, {"state": "failed"},
                     {"state": "failed", "reason": "whim"}, {"state": "seen", "reason": "space"}):
            r = self.http.request("PUT", self.api("/v1/pickups" + path), body={"schema": 1, **body})
            self.expect_problem(r, [400], {"bad_request"})
        for state in ("seen", "seen", "queued", "installed", "installed"):
            _, now = self.pickup_call("PUT", path, {"schema": 1, "state": state}, schema="pickup")
            expect(now["id"] == p["id"] and now["state"] == state, f"{state} said, {now['state']} answered")
        for state in ("seen", "declined"):
            self.expect_problem(self.http.request("PUT", self.api("/v1/pickups" + path), body={"schema": 1, "state": state}),
                                [409], {"conflict"})
        listed = self.pickup_list("?state=installed&page_size=100", "pickups")
        expect(any(i["id"] == p["id"] for i in listed), "not in ?state=installed")
        self.pickup_call("DELETE", f"/{quote(p['id'], safe='')}", statuses=(204,))
        self.expect_problem(self.http.request("PUT", self.api("/v1/pickups" + path), body={"schema": 1, "state": "seen"}),
                            [404], {"not_found"})
        return "left once however often it is sent; seen, queued, installed, then nothing else; withdrawn"

    def c_pickups_none(self):
        tid, me = self.pickup_sample()
        doc, _ = self.pickup_new([tid], (201,), consoles=[me["id"]])
        self.pickup_says("none")
        now = [i for i in self.pickup_list("?console=current&page_size=100", "pickups") if i["id"] == doc["items"][0]["id"]]
        expect(now and now[0]["state"] == "declined", f"none said, and it is {now}")
        return "what waited is declined"

    def c_pickups_event(self):
        if not self.features(self.hello)["events"]:
            raise Skip("the server offers no events")
        tid, me = self.pickup_sample()
        _, token = self.get_json(self.api("/v1/changes"), "changes")
        doc, _ = self.pickup_new([tid], (201,), consoles=[me["id"]])
        pid = doc["items"][0]["id"]
        self.pickup_call("PUT", f"/{quote(pid, safe='')}/state", {"schema": 1, "state": "declined"})
        self.pickup_call("DELETE", f"/{quote(pid, safe='')}", statuses=(204,))
        r = self.http.request("GET", self.api(f"/v1/changes?since={quote(token['since'], safe='')}&wait=5"))
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        mine = [e for e in r.json().get("events", []) if e["event"] == "pickup" and e["data"].get("id") == pid]
        for e in mine:
            self.validate(e, "event", "the event pickup")
        said = [e["data"].get("state") or "deleted" for e in mine]
        expect(said == ["waiting", "declined", "deleted"], f"left, declined and withdrawn, and the events say {said}")
        return ", ".join(said)

    def c_pickups_cleanup(self):
        for pid in getattr(self, "pickups_left", []):
            r = self.http.request("DELETE", self.api(f"/v1/pickups/{quote(pid, safe='')}"))
            expect(r.status in (204, 404), f"{r}, expected 204 or 404" + problem_detail(r))
        if self.sample and self.sample["platform"] != "web":
            self.pickup_says(getattr(self, "pickup_was", "none"))
        return "withdrawn, and this device accepts what it did"

    # § 24: the two pages.

    def link_send(self, method, path, query, headers=None, body=None):
        """A page's answer, kept out of the log: what every route owes (errors, redirects, cookies) is not a page's."""
        r = self.http.request(method, path + "?" + query, auth="none", raw=True, limit=1 << 20, body=body,
                              headers={"Accept": "text/html", **(headers or {})})
        self.http.log = [x for x in self.http.log if x is not r]
        return r

    def link_get(self, path, query, headers=None):
        r = self.link_send("GET", path, query, headers)
        if 300 <= r.status < 400:       # a sign-in of the server's own
            to, own = urlsplit(r.header("Location") or ""), self.http.origin
            expect(not to.netloc or (to.scheme or own.scheme, to.netloc.lower()) == (own.scheme, own.netloc.lower()),
                   f"{path}: leads to another origin, {r.header('Location')!r}")
        return r

    def link_guard(self, r, headers=True):
        expect(directives(r).get("frame-ancestors") == "'none'", f"{r}: Content-Security-Policy without frame-ancestors 'none'")
        expect(r.header("Access-Control-Allow-Origin") is None, f"{r}: Access-Control-Allow-Origin on a page")
        if headers and "no-store" not in (r.header("Cache-Control") or ""):
            raise Warn(f"{r}: Cache-Control without no-store")
        if headers and (r.header("Referrer-Policy") or "").strip().lower() != "same-origin":
            raise Warn(f"{r}: Referrer-Policy {r.header('Referrer-Policy')!r}, expected same-origin")

    def pages(self):
        said = self.hello.get("pages", [])
        return said if isinstance(said, list) else []

    def c_links_said(self):
        _, doc = self.get_json(self.api("/v1/"), "handshake", auth="none")
        expect(doc.get("pages") == self.hello.get("pages"), "pages: not the same without a token")
        if not self.pages():
            raise Skip("no page that a site may link to")
        return ", ".join(self.pages())

    def link_sample(self):
        """(a platform, an id the library has when the suite knows one, another)."""
        platform = self.sample["platform"] if self.sample and self.sample["platform"] in IDS else "switch"
        if self.sample and self.sample["platform"] == platform:
            return platform, self.sample["title_id"], self.other_title(self.sample["title_id"])
        return platform, *IDS[platform]

    def c_links_title(self):
        if "title" not in self.pages():
            raise Skip("not in pages")
        platform, has, other = self.link_sample()
        r = self.link_get(TITLE, f"platform={platform}&title_id={has}", {"Origin": "https://games.example.org"})
        expect(200 <= r.status < 400, f"{r}: a link that is well formed")
        name = (self.sample or {}).get("name")
        if self.anonymous_library():
            note = "the library is open to everyone"
        else:
            expect(not name or name.encode() not in r.body, f"{r}: names the game to whoever asks")
            b = self.link_get(TITLE, f"platform={platform}&title_id={other}", {"Origin": "https://games.example.org"})
            same = still(r.body.replace(has.encode(), b"*")) == still(b.body.replace(other.encode(), b"*"))
            expect(r.status == b.status and same, "not the same page for a game that the library has and one it has not")
            note = "the same whatever the ids"
        self.link_guard(r)
        return note + ", not to be framed"

    def anonymous_library(self):
        r = self.http.request("GET", self.api("/v1/apps?page_size=1"), auth="none")
        return r.status == 200

    def c_links_title_bad(self):
        if "title" not in self.pages():
            raise Skip("not in pages")
        platform, tid, other = self.link_sample()
        mark = "lantern" + secrets.token_hex(6)
        cases = (f"title_id={tid}", f"platform={platform}", f"platform={platform}&title_id=",
                 f"platform={platform}&platform=vita&title_id={tid}", f"platform={platform}&title_id={tid}&title_id={other}",
                 f"platform={platform}&title_id=%3Cb%3E{mark}", f"platform=%3Cb%3E{mark}&title_id={tid}",
                 f"platform={platform}&title_id=" + ",".join(f"x{i}" for i in range(9)))
        for query in cases:
            r = self.link_get(TITLE, query)
            expect(r.status == 400, f"{r}, expected 400")
            expect(mark.encode() not in r.body, f"{r}: the page repeats what the link says")
            self.link_guard(r, headers=False)
        return f"{len(cases)} with 400, and nothing repeated"

    def c_links_form(self):
        """A form from another site, which holds none of the server's values."""
        platform, tid, _ = self.link_sample()
        if "title" not in self.pages():
            raise Skip("not in pages")
        r = self.link_send("POST", TITLE, f"platform={platform}&title_id={tid}",
                           {"Origin": "https://games.example.org", "Content-Type": "application/x-www-form-urlencoded"},
                           b"console=d_lantern-conformance")
        expect(400 <= r.status < 500, f"{r}: a form of another origin, expected to be refused")
        return f"refused with {r.status}"

    def c_links_share(self):
        if "share" not in self.pages():
            raise Skip("not in pages")
        platform, origin = self.link_sample()[0], f"https://{secrets.token_hex(8)}.example.org"
        r = self.link_get(SHARE, f"platform={platform}&origin={quote(origin, safe='')}&state={secrets.token_urlsafe(16)}")
        expect(r.status < 500, f"{r}: a link that is well formed")
        expect(b"postMessage" not in r.body and not re.search(rb"<button[^>]*>(?!\s*Sign in)", r.body) or r.status in range(300, 400),
               f"{r}: a site that the server's owner never allowed has a button")
        coop = (r.header("Cross-Origin-Opener-Policy") or "unsafe-none").split(";")[0].strip().lower()
        expect(coop == "unsafe-none", f"{r}: Cross-Origin-Opener-Policy {coop!r} cuts the page from the site that opened it")
        self.link_guard(r)
        return "no button for a site its owner did not allow; not to be framed, and not cut from its opener"
