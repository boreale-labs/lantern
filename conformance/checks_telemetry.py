"""The conformance suite's checks of telemetry (SPEC.md § 5.10, feature `telemetry`): what the server says of it, the
entries, a document sent, replaced, refused, stopped in part and whole, and never put back; and the rankings that
come of it (§ 6.5). A mixin of run.py's
Suite, as checks_messages.py is.

The suite sends the telemetry of a console that does not exist, whose id it draws, for an app of its own, HOMEBREW,
with a made-up game that no library has, so that no ranking holds it, and erases it. It never touches another entry. It asks for the uses the server announces, so
that for the time of the run an administrator may see that console.
"""
import copy
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None

HOMEBREW = "org.example.lantern-conformance"
GAME = "0100C0FFEE000000"
LIMITS = {"telemetry_size": (64 << 10, 4 << 20), "telemetry_days": (30, 366)}
MAIN, SECTIONS = client.TELEMETRY_MAIN, client.TELEMETRY_SECTIONS
EXTRA = "lantern_conformance_extra"     # a field this text does not define


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def stamp(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def drawn():
    return secrets.token_urlsafe(24)


class Telemetry:
    """Telemetry (SPEC.md § 5.10)."""

    def telemetry_uses(self):
        """The uses the server announces and this suite knows; a check that sends is skipped where it takes none."""
        uses = [u for u in client.TELEMETRY_USES if u in self.hello["telemetry"]["uses"]]
        if not set(uses) & set(MAIN):
            raise Skip("telemetry.uses names no use the suite knows: the server takes no document")
        return uses

    def telemetry_sections(self):
        return [s for s in SECTIONS if s in self.hello["telemetry"]["sections"]]

    def c_telemetry_limits(self):
        limits, said = self.hello.get("limits") or {}, self.hello.get("telemetry")
        expect(isinstance(said, dict), "the handshake has no `telemetry`")
        for key, (low, high) in LIMITS.items():
            n = limits.get(key)
            expect(isinstance(n, int) and not isinstance(n, bool) and low <= n <= high,
                   f"limits.{key} {n!r}: an integer from {low} to {high}")
        days, note = limits.get("telemetry_history_days"), ""
        if "history" in said["uses"]:
            expect(days is None or isinstance(days, int) and not isinstance(days, bool) and days >= 1,
                   f"limits.telemetry_history_days {days!r}: 1 at least, or absent for no limit")
            note = f"; a history of {days} days" if days else "; a history without a limit"
        if "rankings" in said["uses"]:
            n = limits.get("rankings_accounts")
            expect(isinstance(n, int) and not isinstance(n, bool) and n >= 1,
                   f"limits.rankings_accounts {n!r}: 1 at least, with the use rankings")
            expect(set(said["sections"]) & set(client.TELEMETRY_RANKED), "rankings, and neither play nor apps is wanted")
            note += f"; rankings from {n} account{'s' * (n > 1)}"
        return f"uses {', '.join(said['uses']) or 'none'}; sections {', '.join(said['sections'])}{note}"

    def telemetry_list(self):
        """Every entry of the account."""
        items, cursor = [], None
        for _ in range(1000):
            r = self.http.request("GET", self.api("/v1/telemetry?page_size=100")
                                  + (f"&cursor={quote(cursor, safe='')}" if cursor else ""))
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            self.validate(r.json(), "telemetry-entries", str(r))
            items += r.json()["items"]
            cursor = r.json()["next"]
            if cursor is None:
                keys = [(i["console"], i["homebrew"]) for i in items]
                expect(len(keys) == len(set(keys)), "a console and app twice")
                times = [stamp(i["received"]) for i in items]
                expect(times == sorted(times, reverse=True), "not the last received first")
                return items
        raise Fail("/v1/telemetry: still a next page after 1000")

    def c_telemetry_list(self):
        items = self.telemetry_list()
        days = self.hello["limits"]["telemetry_days"]
        # A day of slack: a server may sweep what is too old now and then.
        limit = datetime.now(timezone.utc) - timedelta(days=days + 1)
        old = [i for i in items if stamp(i["received"]) < limit
               and (i.get("history", {}).get("days", 0) is not None or "telemetry_history_days" in self.hello["limits"])]
        expect(not old, f"{len(old)} entries without news for more than {days} days")
        # Its uses may all have ended at the server: it is given all the same.
        bare = [i for i in items if not i["uses"]]
        for i in bare[:1]:
            r = self.http.request("GET", self.api(f"/v1/telemetry/{i['console']}/{i['homebrew']}"))
            expect(r.status == 200, f"{r}, expected 200 for an entry without a use in effect" + problem_detail(r))
            self.validate(r.json(), "telemetry-entry", str(r))
            expect((r.json().get("telemetry") or {}).get("uses") == [],
                   f"{r}: no use in effect, and its document has some, or is not there")
        return f"{len(items)} entries" + (f", {len(bare)} without a use in effect" if bare else "")

    def telemetry_document(self, uses=None, **more):
        """A document of every section, for the uses announced."""
        uses = self.telemetry_uses() if uses is None else uses
        weeks = [(datetime.now(timezone.utc) - timedelta(weeks=n)).date().isocalendar() for n in (2, 1, 0)]
        first, middle, last = ("{}-W{:02}".format(*w) for w in weeks)
        limit = self.hello["limits"].get("telemetry_history_days")
        return {"schema": 1, "consent": secrets.token_urlsafe(18), "uses": uses, "refused": [],
                **({"history_days": limit} if "history" in uses else {}),
                **({"rankings_accounts": self.hello["limits"].get("rankings_accounts", 1)} if "rankings" in uses else {}),
                "app": {"name": "Lantern conformance", "version": "1"},
                "system": {"model": "conformance", "version": "1.2.3"},
                "apps": [{"title_id": GAME, "app_id": GAME, "type": "base", "version_code": 0, "version_name": "1.0.0"}],
                "homebrew": [],
                "play": {"first_week": first, "last_week": last, "partial": [last],
                         "titles": [{"title_id": GAME, "weeks": {middle: 75}}]},
                "transfers": {"first_week": first, "last_week": last, "groups": [
                    {"link": "wifi", "bars": 1, "storage": "card", "downloads": 3, "rate": 9400000,
                     "slowed_by": {"network": 2}}]}, **more}

    def telemetry_path(self, console, *more):
        return self.api("/v1/telemetry/" + "/".join((console, HOMEBREW, *more)))

    def telemetry_put(self, console, doc, platform=True):
        self.telemetry_sent = {*getattr(self, "telemetry_sent", ()), console}
        return self.http.request("PUT", self.telemetry_path(console), body=doc,
                                 platform=self.sample_platform() if platform else None)

    def telemetry_ok(self, console, doc, status):
        r = self.telemetry_put(console, doc)
        expect(r.status == status, f"{r}, expected {status}" + problem_detail(r))
        self.validate(r.json(), "telemetry-entry", str(r))
        return r.json()

    def telemetry_read(self, console):
        r = self.http.request("GET", self.telemetry_path(console))
        expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
        self.validate(r.json(), "telemetry-entry", str(r))
        expect("telemetry" in r.json(), f"{r}: no document in `telemetry`")
        return r.json()

    def telemetry_gone(self, console):
        self.expect_problem(self.http.request("GET", self.telemetry_path(console)), [404], {"not_found"})
        expect(console not in {i["console"] for i in self.telemetry_list()}, "erased, and still listed")

    def c_telemetry_closed(self):
        if set(self.hello["telemetry"]["uses"]) & set(MAIN):
            raise Skip("the server takes telemetry")
        self.expect_problem(self.telemetry_put(drawn(), self.telemetry_document(["view"])), [403], {"forbidden"})
        return "a document gives 403; the entries are still given"

    def c_telemetry_refused(self):
        console, good = drawn(), self.telemetry_document()
        kept = self.telemetry_ok(console, good, 201)

        def without(key):
            return {k: v for k, v in good.items() if k != key}

        def play(**more):
            return {**good, "play": {**good["play"], **more}}
        first = good["play"]["first_week"]
        cases = {
            "without consent": without("consent"),
            "without uses": without("uses"),
            "for no use but what adds to others": {**good, "uses": ["downloads"]},
            "with a history, without history_days": {**without("history_days"), "uses": [*MAIN, "history"]},
            "with rankings, without rankings_accounts": {**without("rankings_accounts"), "uses": [*MAIN]},
            "with rankings of 0 accounts": {**good, "uses": [*MAIN], "rankings_accounts": 0},
            "with a section both sent and refused": {**good, "refused": ["system"]},
            "with an app_id twice": {**good, "apps": good["apps"] * 2},
            "with a game of play twice": play(titles=good["play"]["titles"] * 2),
            "of more than 12 weeks": play(first_week="{}-W{:02}".format(
                *(client.week_start(good["play"]["last_week"]) - timedelta(weeks=12)).isocalendar())),
            "with a week it does not cover": play(titles=[{"title_id": GAME, "weeks": {"2001-W01": 5}}]),
            "with a day for a week": play(titles=[{"title_id": GAME, "weeks": {
                client.week_start(first).isoformat(): 5}}]),
            "with a version_code that is a text": {**good, "apps": [{**good["apps"][0], "version_code": "0"}]},
        }
        if "transfers" in self.telemetry_sections():
            sent = good["transfers"]
            group = sent["groups"][0]
            cases.update({f"with {what}": {**good, "transfers": {**sent, **wrong}} for what, wrong in {
                "a group of transfers twice": {"groups": [group, group]},
                "transfers of more than 4 weeks": {"first_week": "{}-W{:02}".format(
                    *(client.week_start(sent["last_week"]) - timedelta(weeks=4)).isocalendar())},
                "more causes than downloads": {"groups": [{**group, "slowed_by": {"network": 4}}]},
                "bars by cable": {"groups": [{**group, "link": "wired"}]}}.items()})
        for what, doc in cases.items():
            r = self.telemetry_put(console, doc)
            expect(r.status == 400, f"{r}: a document {what}, expected 400")
            self.expect_problem(r, [400], {"bad_request"})
        self.expect_problem(self.telemetry_put(console, good, platform=False), [400], {"bad_request"})
        size = self.hello["limits"]["telemetry_size"]
        big = {**good, "homebrew": [{"name": "Padding " + "x" * 200} for _ in range(size // 200)]}
        try:
            self.expect_problem(self.telemetry_put(console, big), [413], {"too_large"})
        except ConnectionError:     # answered before the end, and closed: the answer may be lost
            pass
        now = {k: v for k, v in self.telemetry_read(console).items() if k != "telemetry"}
        expect(now == kept, "a document refused changed what was kept")
        return f"{len(cases)} documents and one without a platform refused with 400, one too large with 413; the one kept stays"

    def c_telemetry_cycle(self):
        console, uses, sections = drawn(), self.telemetry_uses(), self.telemetry_sections()
        doc = self.telemetry_document()
        sent = copy.deepcopy(doc)
        sent[EXTRA] = sent["app"][EXTRA] = sent["system"][EXTRA] = "nobody asked for it"
        entry = self.telemetry_ok(console, sent, 201)
        told = (entry["console"], entry["homebrew"], entry["platform"], sorted(entry["uses"]), sorted(entry["sections"]))
        expect(told == (console, HOMEBREW, self.sample_platform(), sorted(uses), sorted(sections)),
               f"{entry} is not what was sent")
        expect(not entry["stopped"] and not entry["refused"], f"stopped {entry['stopped']}, refused {entry['refused']}")
        back = self.telemetry_read(console)["telemetry"]
        expect(EXTRA not in repr(back), "a field SPEC.md § 5.10 does not define was kept")
        for section in SECTIONS:
            wanted = doc[section] if section in sections else None
            expect(back.get(section) == wanted, f"{section} reads {back.get(section)!r}, expected {wanted!r}")
        expect(back["app"] == doc["app"] and back["consent"] == doc["consent"], "app or consent is not the one sent")
        listed = [i for i in self.telemetry_list() if i["console"] == console]
        expect(listed == [{k: v for k, v in entry.items() if k != "schema"}], "listed otherwise than answered")
        # In its place, whole: a section refused, another that is not known.
        less = {k: v for k, v in doc.items() if k not in ("play", "apps")}
        entry = self.telemetry_ok(console, {**less, "refused": ["play"]}, 200)
        expect(set(entry["sections"]) == set(sections) - {"play", "apps"},
               f"sections {entry['sections']} after a document without play and apps")
        expect(entry["refused"] == [s for s in ("play",) if s in sections], f"refused {entry['refused']}, sent ['play']")
        return f"sent, read back without what is not defined, replaced whole; for {', '.join(uses)}"

    def c_telemetry_transfers(self):
        """Words to come, in `transfers`: left out, and the rest kept (L-5.10-63)."""
        self.telemetry_uses()
        if "transfers" not in self.telemetry_sections():
            raise Skip("the server does not ask for the section transfers")
        console, doc = drawn(), self.telemetry_document()
        group = doc["transfers"]["groups"][0]
        later = {**doc["transfers"], "network": "Example Wi-Fi", "groups": [
            {**group, "slowed_by": {**group["slowed_by"], EXTRA: 1}}, {**group, "storage": EXTRA},
            {"link": EXTRA, "downloads": 1, "rate": 1200000, "slowed_by": {}}]}
        self.telemetry_ok(console, {**doc, "transfers": later}, 201)
        kept = self.telemetry_read(console)["telemetry"].get("transfers")
        expect(kept == doc["transfers"], f"transfers reads {kept!r}, expected {doc['transfers']!r}")
        self.telemetry_ok(console, {**doc, "transfers": {**doc["transfers"], "groups": []}}, 200)
        kept = self.telemetry_read(console)["telemetry"].get("transfers")
        expect(kept == {**doc["transfers"], "groups": []}, f"transfers without a download reads {kept!r}")
        return "a link, a storage and a cause that no text defines are left out, the rest is kept"

    def c_telemetry_uses(self):
        """A use that the server does not announce is not in effect."""
        announced = self.telemetry_uses()
        missing = [u for u in client.TELEMETRY_USES if u not in announced]
        doc = self.telemetry_document(uses=list(client.TELEMETRY_USES), history_days=30)
        entry = self.telemetry_ok(drawn(), doc, 201)
        expect(set(entry["uses"]) == set(announced), f"uses {entry['uses']} in effect, announced {announced}")
        only = [u for u in MAIN if u in missing]
        if only:
            console = drawn()
            r = self.telemetry_put(console, self.telemetry_document(uses=only[:1]))
            self.expect_problem(r, [403], {"forbidden"})
            self.telemetry_gone(console)
        return f"all sent, {', '.join(entry['uses'])} in effect" + (f"; {only[0]} alone gives 403" if only else "")

    def c_telemetry_stop(self):
        """One use, then one section, stopped at the server: not put back by the same agreement."""
        console, uses, sections = drawn(), self.telemetry_uses(), self.telemetry_sections()
        doc = self.telemetry_document()
        self.telemetry_ok(console, doc, 201)
        extra = [u for u in uses if u not in MAIN]
        main = [u for u in uses if u in MAIN]
        stop = [*(extra[-1:] or (main[-1:] if len(main) > 1 else [])), *sections[-1:]]
        if not stop:
            raise Skip("one use and no section: stopping it is stopping all")
        for choice in stop:
            r = self.http.request("DELETE", self.telemetry_path(console, choice))
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        for when, entry in (("stopped", self.telemetry_read(console)),
                            ("sent again", self.telemetry_ok(console, doc, 200)), ("read again", self.telemetry_read(console))):
            expect(set(entry["stopped"]) == set(stop), f"{when}: stopped {entry['stopped']}, expected {stop}")
            expect(not set(stop) & {*entry["uses"], *entry["sections"], *entry.get("telemetry", {})},
                   f"{when}: {', '.join(stop)} still there")
        entry = self.telemetry_ok(console, {**doc, "consent": secrets.token_urlsafe(18)}, 200)
        expect(not entry["stopped"] and set(stop) <= {*entry["uses"], *entry["sections"]},
               f"another agreement: stopped {entry['stopped']}, uses {entry['uses']}, sections {entry['sections']}")
        self.expect_problem(self.http.request("DELETE", self.telemetry_path(drawn(), stop[0])), [404], {"not_found"})
        return f"{', '.join(stop)}: erased, not put back; there again after another agreement"

    def c_telemetry_end(self):
        """All of it stopped: erased, 410 for the same agreement, taken for another."""
        console, doc = drawn(), self.telemetry_document()
        self.telemetry_ok(console, doc, 201)
        for _ in range(2):      # the second has nothing left to erase
            r = self.http.request("DELETE", self.telemetry_path(console))
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
            self.telemetry_gone(console)
        self.expect_problem(self.telemetry_put(console, doc), [410], {"gone"})
        self.telemetry_gone(console)
        self.telemetry_ok(console, {**doc, "consent": secrets.token_urlsafe(18)}, 201)
        return "erased; 410 for the agreement that ended, 201 for another"

    def c_telemetry_history(self):
        uses, limit = self.telemetry_uses(), self.hello["limits"].get("telemetry_history_days")
        if "history" not in uses:
            raise Skip("the server keeps no history")
        console, doc = drawn(), self.telemetry_document()
        huge = (1 << 53) - 1        # the largest integer a document may hold (§ 2.3): more days than a calendar
        for sent, kept in ((1, 1), (huge, huge if limit is None else limit), (None, limit), (limit, limit)):
            entry = self.telemetry_ok(console, {**doc, "history_days": sent}, 201 if sent == 1 else 200)
            days = entry["history"]["days"]
            expect(days == kept, f"history_days {sent}, limits.telemetry_history_days {limit}: kept {days} days, "
                                 f"expected {kept}")
        less = {k: v for k, v in doc.items() if k != "history_days"}
        entry = self.telemetry_ok(console, {**less, "uses": [u for u in uses if u != "history"]}, 200)
        expect("history" not in entry and "history" not in entry["uses"], "a history after a document without it")
        return "the fewer of the days agreed and the server's; erased when a document comes without it"

    def c_telemetry_rankings(self):
        """The number of accounts agreed to, and what is kept for that use alone."""
        uses, sections = self.telemetry_uses(), self.telemetry_sections()
        if "rankings" not in uses:
            raise Skip("the server makes no ranking")
        n, console = self.hello["limits"]["rankings_accounts"], drawn()
        alone = self.telemetry_document(uses=["rankings"])
        entry = self.telemetry_ok(console, alone, 201)
        read = [s for s in sections if s in client.TELEMETRY_RANKED]
        expect(entry["uses"] == ["rankings"] and set(entry["sections"]) == set(read),
               f"for rankings alone: uses {entry['uses']}, sections {entry['sections']}, expected {read}")
        kept = self.telemetry_read(console)["telemetry"]
        expect(not set(kept) & (set(SECTIONS) - set(read)), "for rankings alone, another section was kept")
        expect(kept.get("rankings_accounts") == n, f"rankings_accounts reads {kept.get('rankings_accounts')!r}, sent {n}")
        if n > 1:       # told a lower number than the server's: it holds
            entry = self.telemetry_ok(console, {**alone, "rankings_accounts": 1}, 200)
            expect(entry["uses"] == ["rankings"], f"told 1 account, for {n}: uses {entry['uses']}")
        safer = drawn()
        self.expect_problem(self.telemetry_put(safer, {**alone, "rankings_accounts": n + 1}), [403], {"forbidden"})
        self.telemetry_gone(safer)
        other = next((u for u in uses if u in MAIN and u != "rankings"), None)
        if other:
            entry = self.telemetry_ok(safer, {**alone, "uses": [other, "rankings"], "rankings_accounts": n + 1}, 201)
            expect(entry["uses"] == [other], f"told {n + 1} accounts, for {n}: uses {entry['uses']}, expected {other} alone")
        return f"in effect from {n} account{'s' * (n > 1)}, never for who was told more"

    def c_sections_rankings(self):
        """The rankings among the sections (§ 6.5, § 5.10)."""
        def ranked(hello, auth):
            if hello is None or not self.features(hello)["sections"]:
                return []
            r = self.http.request("GET", self.api("/v1/sections"), auth=auth)
            expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
            self.validate(r.json(), "sections", str(r))
            return [s for s in r.json()["sections"] if s.get("kind") in client.RANKINGS]
        mine = ranked(self.hello, "token")
        for s in ranked(self.hello_anon, "none"):
            raise Fail(f"{s['kind']} is given without a token")
        kinds = [s["kind"] for s in mine]
        expect(len(kinds) == len(set(kinds)), f"a kind twice: {kinds}")
        said = self.hello.get("telemetry")
        expect(not mine or said is None or "rankings" in said["uses"], f"{kinds}, and telemetry.uses lacks rankings")
        games = {a["id"]: (a["platform"], a["title_id"]) for a in self.apps or []}
        for s in mine:
            apps, what = s["apps"], s["kind"]
            expect(3 <= len(apps) <= 20, f"{what}: {len(apps)} apps, expected 3 to 20")
            if games:
                expect(set(apps) <= set(games), f"{what}: an app that /v1/apps does not list")
                expect(len({games[a] for a in apps}) == len(apps), f"{what}: a game twice")
            if what == "most-installed":
                continue
            first, last = (client.week_start(s["period"][k]) for k in ("first_week", "last_week"))
            expect(first is not None and last is not None and last - first == timedelta(weeks=3),
                   f"{what}: period {s['period']}, expected 4 weeks")
            expect(last + timedelta(days=7) <= datetime.fromisoformat(s["calculated"]).date(),
                   f"{what}: counted on {s['calculated']}, before {s['period']['last_week']} was over")
        if not mine:
            raise Skip("no ranking to read: the server makes none, or too few games have enough accounts")
        return f"{', '.join(kinds)}"

    def c_telemetry_erase(self):
        """Erases what the suite sent, whatever failed before."""
        sent = getattr(self, "telemetry_sent", set())
        if not sent:
            raise Skip("nothing was sent")
        for console in sorted(sent):
            r = self.http.request("DELETE", self.telemetry_path(console))
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        left = [i for i in self.telemetry_list() if i["console"] in sent]
        expect(not left, f"{len(left)} of the suite's consoles are left")
        return f"{len(sent)} consoles of the suite's own"
