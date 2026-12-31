"""Telemetry (SPEC.md § 5.10) for the reference server: what a document may hold, and what is kept of it.

Kept in one file (schema 1), apart from the state: {"entries": [...], "ended": [{"user", "console", "homebrew",
"consent"}], "count", "rankings"}. A file of a newer schema, or unreadable, makes the family unavailable, and is never written
over. Standard library only.
"""
import json
import re
import threading
from datetime import date, datetime, timedelta, timezone

SECTIONS = ("system", "apps", "homebrew", "play", "transfers")
USES = ("view", "statistics", "messages", "rankings", "downloads", "history")
MAIN = ("view", "statistics", "messages", "rankings")       # `downloads` and `history` only add to these
RANKED = ("play", "apps")       # all that `rankings` reads of a document (L-5.10-44)
RANKINGS = ("most-played", "rising", "most-installed", "most-downloaded")       # the kinds of § 6.5
ACCOUNTS = 5            # limits.rankings_accounts (1 or more)
PLAYED = 30             # minutes over the period from which an account counts for a game
PERIOD = 4              # weeks of a ranking's period
RANKING_APPS = (3, 20)  # of a ranking, as a caller gets it
SIZE = 1 << 20          # limits.telemetry_size (64 KiB to 4 MiB)
DAYS = 180              # limits.telemetry_days (30 to 366)
WEEKS = 12              # that `play` covers at most
TRANSFER_WEEKS = 4      # that `transfers` does
LINKS, STORAGES = ("wifi", "wired"), ("internal", "card")
CAUSES = ("network", "limited", "busy", "cold", "processing", "storage")        # what slows a download
ENTRIES = 64            # kept per account: 413 beyond, none dropped for it
CONSENT = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
CONSOLE = re.compile(r"^[A-Za-z0-9_-]{22,64}$")
WORD = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
TOKEN = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
HOMEBREW = re.compile(r"^(?=.{1,128}$)[a-z][a-z0-9_-]*(?:\.[a-z0-9][a-z0-9_-]*)+$")
WEEK = re.compile(r"^(\d{4})-W(\d{2})$")
INT_LIMIT = (1 << 53) - 1
WEEK_MINUTES = 7 * 24 * 60
DAYS_MOST = 730_000     # of a history, that a date can go back: about two thousand years


class Refused(Exception):
    """An answer other than the entry: its status, its code (SPEC.md § 12) and why."""

    def __init__(self, status, code, detail):
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail


def bad(detail):
    return Refused(400, "bad_request", detail)


# --- A document -----------------------------------------------------------

def integer(value, top=INT_LIMIT):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= top


def text(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value.encode()) <= limit \
        and not any(ord(c) < 32 or 127 <= ord(c) < 160 for c in value)


def matches(pattern):
    return lambda v: isinstance(v, str) and pattern.match(v) is not None


def version(value):
    return text(value, 64)


def name(value):
    return text(value, 512)


def fields(value, what, required, optional):
    """The members of `value` this text defines, checked; the others are dropped (L-5.10-21)."""
    if not isinstance(value, dict):
        raise bad(f"{what} is an object.")
    out = {}
    for key, good in {**required, **optional}.items():
        if key not in value:
            if key in required:
                raise bad(f"{what} needs {key}.")
        elif not good(value[key]):
            raise bad(f"{what}: {key} is not of the form of SPEC.md § 5.10.")
        else:
            out[key] = value[key]
    return out


def listed(value, what, limit=None):
    if not isinstance(value, list) or (limit is not None and len(value) > limit):
        raise bad(f"{what} is a list" + (f" of {limit} at most." if limit else "."))
    return value


def words(value, what):
    value = listed(value, what, 32)
    if not all(isinstance(w, str) and WORD.match(w) for w in value) or len(set(value)) != len(value):
        raise bad(f"{what} lists lower-case words, each once.")
    return value


def monday(week):
    """The first day of an ISO 8601 week, 2026-W52; None when there is no such week."""
    m = WEEK.match(week) if isinstance(week, str) else None
    try:
        return date.fromisocalendar(int(m[1]), int(m[2]), 1) if m else None
    except ValueError:
        return None


def read_system(value):
    out = fields(value, "system", {}, {"model": matches(TOKEN), "version": version,
                                       "custom": lambda v: isinstance(v, dict), "modules": lambda v: isinstance(v, list)})
    if "custom" in out:
        out["custom"] = fields(out["custom"], "system.custom", {"name": matches(TOKEN)}, {"version": version})
    if "modules" in out:
        out["modules"] = [fields(m, "a module", {"name": name}, {"id": matches(HOMEBREW), "version": version})
                          for m in listed(out["modules"], "system.modules", 64)]
    return out


def read_apps(value):
    out = [fields(a, "an app", {"title_id": matches(ID), "app_id": matches(ID), "type": matches(WORD),
                                "version_code": integer}, {"version_name": version}) for a in listed(value, "apps")]
    if len({a["app_id"] for a in out}) != len(out):
        raise bad("apps names an app_id twice.")
    return out


def read_homebrew(value):
    out = []
    for h in listed(value, "homebrew"):
        h = fields(h, "a homebrew", {}, {"id": matches(HOMEBREW), "name": name, "version": version, "build": integer,
                                         "source": lambda v: v in ("server", "manual")})
        if not ("id" in h or "name" in h):
            raise bad("A homebrew has its id or, without one, its name.")
        out.append(h)
    return out


def read_play(value):
    def week(v):
        return monday(v) is not None
    out = fields(value, "play", {"first_week": week, "last_week": week, "titles": lambda v: isinstance(v, list)},
                 {"partial": lambda v: isinstance(v, list)})
    first, last = monday(out["first_week"]), monday(out["last_week"])
    if not timedelta(0) <= last - first < timedelta(weeks=WEEKS):
        raise bad(f"play covers 1 to {WEEKS} weeks, first_week to last_week.")

    def covered(v):
        return week(v) and first <= monday(v) <= last
    partial = out.get("partial", [])
    if not all(covered(w) for w in partial) or len(set(partial)) != len(partial):
        raise bad("play.partial lists weeks that play covers, each once.")
    titles = []
    for t in out["titles"]:
        t = fields(t, "a game of play", {"title_id": matches(ID), "weeks": lambda v: isinstance(v, dict)}, {})
        if not all(covered(w) and integer(n, WEEK_MINUTES) for w, n in t["weeks"].items()):
            raise bad("weeks gives minutes, 10080 at most, by week that play covers.")
        titles.append({"title_id": t["title_id"], "weeks": dict(t["weeks"])})
    if len({t["title_id"] for t in titles}) != len(titles):
        raise bad("play names a title_id twice.")
    return {**out, "titles": titles}


def read_transfers(value):
    """The groups and the causes whose words this server does not know are left out, and the rest taken (L-5.10-63)."""
    def week(v):
        return monday(v) is not None

    def some(v):
        return integer(v) and v > 0
    out = fields(value, "transfers", {"first_week": week, "last_week": week, "groups": lambda v: isinstance(v, list)}, {})
    if not timedelta(0) <= monday(out["last_week"]) - monday(out["first_week"]) < timedelta(weeks=TRANSFER_WEEKS):
        raise bad(f"transfers covers 1 to {TRANSFER_WEEKS} weeks, first_week to last_week.")
    groups = []
    for g in out["groups"]:
        g = fields(g, "a group of transfers", {"downloads": some, "rate": some, "slowed_by": lambda v: isinstance(v, dict)},
                   {"link": matches(WORD), "storage": matches(WORD), "bars": lambda v: integer(v, 3)})
        if g.get("link", LINKS[0]) not in LINKS or g.get("storage", STORAGES[0]) not in STORAGES:
            continue
        if "bars" in g and g.get("link") != "wifi":
            raise bad("bars goes with the link wifi alone.")
        if not all(WORD.match(cause) and some(n) for cause, n in g["slowed_by"].items()):
            raise bad("slowed_by gives a number of downloads, 1 or more, by cause.")
        g["slowed_by"] = {cause: n for cause, n in g["slowed_by"].items() if cause in CAUSES}
        if sum(g["slowed_by"].values()) > g["downloads"]:
            raise bad("slowed_by counts more downloads than the group has.")
        groups.append(g)
    if len({(g.get("link"), g.get("storage")) for g in groups}) != len(groups):
        raise bad("transfers has a group of one link and storage twice.")
    return {**out, "groups": groups}


READERS = {"system": read_system, "apps": read_apps, "homebrew": read_homebrew, "play": read_play,
           "transfers": read_transfers}


def read(doc):
    """What a telemetry document says, checked, without what SPEC.md § 5.10 does not define; Refused otherwise."""
    out = fields(doc, "telemetry", {"consent": matches(CONSENT), "uses": lambda v: isinstance(v, list),
                                    "app": lambda v: isinstance(v, dict)}, {"refused": lambda v: isinstance(v, list)})
    out["uses"] = words(out["uses"], "uses")
    if not set(MAIN) & set(out["uses"]):
        raise bad("uses holds one of view, statistics, messages and rankings at least.")
    if "history" in out["uses"]:
        days = doc.get("history_days", 0)
        if not (days is None or integer(days) and days):
            raise bad("history needs history_days: the days its user was told, or null without a limit.")
        out["history_days"] = days
    if "rankings" in out["uses"]:
        accounts = doc.get("rankings_accounts")
        if not (integer(accounts) and accounts):
            raise bad("rankings needs rankings_accounts: the number of accounts its user was told.")
        out["rankings_accounts"] = accounts
    out["refused"] = words(out.get("refused", []), "refused")
    out["app"] = fields(out["app"], "app", {"name": name, "version": name}, {})
    for section, reader in READERS.items():
        if section in doc:
            if section in out["refused"]:
                raise bad(f"{section} is both sent and refused.")
            out[section] = reader(doc[section])
    return out


# --- What is kept ---------------------------------------------------------

def shorter(a, b):
    """The fewer of two durations in days, None being no limit."""
    return b if a is None else a if b is None else min(a, b)


def in_effect(uses, offered, told=1, accounts=1):
    """The uses that hold, in the text's order: none without one of MAIN. `rankings` does not where its user was
    `told` a number of accounts above the server's own, `accounts` (L-5.10-49)."""
    kept = [u for u in USES if u in uses and u in offered and (u != "rankings" or (told or 1) <= accounts)]
    return kept if set(kept) & set(MAIN) else []


def needed(uses):
    """The sections that these uses read: `rankings` alone, two of them (L-5.10-44)."""
    return RANKED if set(uses) & set(MAIN) == {"rankings"} else SECTIONS


# --- What a server asks for -----------------------------------------------

GRACE = timedelta(days=1)       # that a device has to send its first entry before it may be held (L-5.10-77)


def chosen(required, proposed, sections, uses):
    """(`required`, `proposed`) as `asks` gives them, in the text's order; ValueError when the owner's choices do
    not stand: one that the server does not offer, one in both, or a `required` without one of MAIN (L-5.10-68)."""
    offered = [c for c in SECTIONS + USES if c in sections or c in uses]
    required, proposed = list(required), list(proposed)
    if not set(required) | set(proposed) <= set(offered):
        raise ValueError("a choice that the server does not offer")
    if set(required) & set(proposed):
        raise ValueError("a choice both required and proposed")
    if required and not set(required) & set(MAIN):
        raise ValueError("required without one of " + ", ".join(MAIN))
    return [c for c in offered if c in required], [c for c in offered if c in proposed]


def lacking(required, agreed):
    """The required uses that a pairing request's `agreed` lacks (L-5.10-73); a section never is (L-5.10-74)."""
    agreed = agreed if isinstance(agreed, list) else []
    return [u for u in USES if u in required and u not in agreed]


def meets(required, entries):
    """Whether a device meets what its server requires, by the entries that it sent last, as kept ("uses" in
    effect, "refused", "stopped"): one at least, each with every required use and no required section refused or
    stopped."""
    uses, sections = [c for c in required if c in USES], [c for c in required if c in SECTIONS]
    return bool(entries) and all(set(uses) <= set(e["uses"]) and not set(sections) & (set(e["refused"]) | set(e["stopped"]))
                                 for e in entries)


def held(required, entries, paired, now, held_from=None, account=True):
    """Whether a server may hold a device (L-5.10-77, L-5.10-82, L-5.10-83): never one that meets what is required,
    one whose token has not the scope `account`, one paired by `held_from` before that time, nor one without an
    entry within a day of its pairing."""
    if not required or not account or meets(required, entries):
        return False
    if held_from is not None and paired <= held_from and now < held_from:
        return False
    return bool(entries) or now - paired >= GRACE


# --- Services (SPEC.md § 5.12) ---------------------------------------------

REQUIRABLE = ("app_backups", "saves")       # the services that may be required in asks.services
PROPOSABLE = (*REQUIRABLE, "groups")        # and those that may be proposed there


def services_chosen(required, proposed, offered):
    """(`required`, `proposed`) as `asks.services` gives them; ValueError when the owner's choices do not stand: a
    service that admits no level or is not offered (with new ones taken), or one in both (L-5.12-1)."""
    required, proposed = list(required), list(proposed)
    if not (set(required) <= set(offered) & set(REQUIRABLE) and set(proposed) <= set(offered) & set(PROPOSABLE)):
        raise ValueError("a service that the server does not offer, or that admits no level")
    if set(required) & set(proposed):
        raise ValueError("a service both required and proposed")
    return [s for s in REQUIRABLE if s in required], [s for s in PROPOSABLE if s in proposed]


def services_lacking(required, scopes, agreed):
    """The required services whose scope a pairing request asks and its `agreed_services` lacks (L-5.12-9)."""
    agreed = agreed if isinstance(agreed, list) else []
    return [s for s in required if s in scopes and s not in agreed]


# --- Rankings -------------------------------------------------------------

def week_of(day):
    return "{}-W{:02}".format(*day.isocalendar())


def period_of(day):
    """The mondays of a ranking's period, when it is counted on `day`: weeks that are over."""
    this = day - timedelta(days=day.weekday())
    return [this - timedelta(weeks=n) for n in range(PERIOD, 0, -1)]


def rankings(entries, accounts, day, names, downloads=()):
    """{kind: [(platform, title_id), …]} counted on `day` (SPEC.md § 5.10), each list in its order.

    `entries`: what consoles sent, {"account", "platform", "console", "device_id", "uses" (those in effect), "play"?,
    "apps"?}; `accounts`: how many a game needs; `names`: {(platform, title_id): its name}, the library's games, the
    only ones ranked; `downloads`: {"account", "device_id", "day", "platform", "title_id"} of the accounts' activity,
    None when it does not reach back to the period's start: then there is no `most-downloaded`."""
    now = [week_of(m) for m in period_of(day)]
    past = [week_of(m - timedelta(weeks=PERIOD)) for m in period_of(day)]
    entries = [e for e in entries if "rankings" in e["uses"]]
    minutes, whole, installed = {}, set(), {}
    for e in entries:
        play, console = e.get("play"), (e["account"], e["platform"], e["console"])
        if play:
            covered = {week_of(monday(play["first_week"]) + timedelta(weeks=n)) for n in range(WEEKS)
                       if monday(play["first_week"]) + timedelta(weeks=n) <= monday(play["last_week"])}
            if {*now, *past} <= covered - set(play.get("partial", [])):
                whole.add(console)
            for t in play["titles"]:
                for week, n in t["weeks"].items():      # two apps of one console tell the same minutes: the greater
                    key = (*console, t["title_id"], week)
                    minutes[key] = max(minutes.get(key, 0), n)
        for a in e.get("apps", []):
            if a["type"] == "base":
                installed.setdefault((e["platform"], a["title_id"]), set()).add(e["account"])

    def players(weeks, consoles=None):
        """{game: the accounts that played it for PLAYED minutes or more in `weeks`, on `consoles` (None: all)}."""
        sums = {}
        for (account, platform, console, title, week), n in minutes.items():
            if week in weeks and (consoles is None or (account, platform, console) in consoles):
                key = (account, platform, title)
                sums[key] = sums.get(key, 0) + n
        out = {}
        for (account, platform, title), n in sums.items():
            if n >= PLAYED:
                out.setdefault((platform, title), set()).add(account)
        return out

    def ordered(counted, by=len):
        return sorted((g for g, who in counted.items() if g in names and len(who) >= accounts),
                      key=lambda g: (-by(counted[g]), names[g].casefold(), g))
    out = {"most-played": ordered(players(now))}
    then, before = players(now, whole), players(past, whole)
    risen = {g: len(who) - len(before.get(g, ())) for g, who in then.items()}
    out["rising"] = sorted((g for g in ordered(then) if risen[g] > 0), key=lambda g: -risen[g])
    out["most-installed"] = ordered(installed)
    if downloads is not None:
        agreed = {(e["account"], e["device_id"]) for e in entries if "downloads" in e["uses"]}
        first, last = period_of(day)[0].isoformat(), (period_of(day)[-1] + timedelta(days=6)).isoformat()
        got = {}
        for d in downloads:
            if (d["account"], d["device_id"]) in agreed and first <= d["day"] <= last:
                got.setdefault((d["platform"], d["title_id"]), set()).add(d["account"])
        out["most-downloaded"] = ordered(got)
    return out


class Telemetry:
    """The entries, one per account, console and app. `devices()` gives the ids of the devices that still have a
    token: what another sent goes when it signs out or is revoked (L-5.10-33). `today` is for the tests."""

    PUBLIC = ("platform", "console", "homebrew", "received", "device", "device_id", "refused", "stopped")

    def __init__(self, path, load, save, sections=SECTIONS, uses=(), size=SIZE, days=DAYS, history_days=365,
                 rankings_accounts=ACCOUNTS, required=(), proposed=(), held_from=None):
        """`load(path)` and `save(path, document)`: the server's own, for a file with a schema. Without `uses`, the
        owner has turned telemetry off: what is kept is still read and erased, and nothing more is taken.
        `required` and `proposed`: the choices its owner set so, none by default (L-5.10-67); `held_from`, a
        datetime: the devices paired by then are held to what is required only from then."""
        self.path, self.save = path, save
        self.required, self.proposed = chosen(required, proposed, sections, uses) if uses else ([], [])
        self.held_from = held_from
        self.sections, self.uses, self.size, self.days = tuple(sections), tuple(uses), size, days
        self.history_days, self.devices, self.rankings_accounts = history_days, None, rankings_accounts
        self.lock = threading.RLock()
        doc = load(path)
        self.available = doc is not None or not path.exists()
        self.doc = doc or {"schema": 1}
        for key in ("entries", "ended"):
            if not isinstance(self.doc.get(key), list):
                self.doc[key] = []

    @staticmethod
    def now():
        return datetime.now(timezone.utc)

    def write(self):
        if self.available:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.save(self.path, self.doc)

    def offered(self):
        """Whether the family is above 0: turned off, it stays there while something is kept (L-5.10-5)."""
        if not self.available:
            return False
        if not self.uses:
            self.sweep()
        return bool(self.uses or self.doc["entries"])

    def announce(self):
        return {"sections": list(self.sections), "uses": list(self.uses)}

    def limits(self):
        return {"telemetry_size": self.size, "telemetry_days": self.days,
                **({"telemetry_history_days": self.history_days}
                   if "history" in self.uses and self.history_days is not None else {}),
                **({"rankings_accounts": self.rankings_accounts} if "rankings" in self.uses else {})}

    def asks(self):
        """The handshake's `asks`, for every caller; None while its owner proposes and requires nothing."""
        if not (self.required or self.proposed):
            return None
        limits = self.limits()
        said = {**self.announce(), "required": list(self.required), "proposed": list(self.proposed)}
        for key, limit in (("history_days", "telemetry_history_days"), ("rankings_accounts", "rankings_accounts")):
            if limit in limits:
                said[key] = limits[limit]
        if self.held_from is not None:
            said["held_from"] = self.held_from.strftime("%Y-%m-%dT%H:%M:%SZ")
        return {"telemetry": said}

    def holds(self, user, device_id, paired, account=True):
        """Whether the device is held to what the server requires (L-5.10-75): `paired`, when it was."""
        if not self.required:
            return False
        entries = [e for e in self.of(user) if e["device_id"] == device_id]
        return held(self.required, entries, paired, self.now(), self.held_from, account)

    # What goes by itself.

    def endless(self, e):
        """Whether an entry's history has no limit, on both sides (L-5.10-34)."""
        return "history" in e["uses"] and "history" in e and shorter(e["history"]["days"], self.history_days) is None

    def sweep(self):
        """Erases what is too old, what a device that is gone sent, and what the owner no longer offers."""
        with self.lock:
            before, known = json.dumps(self.doc), self.devices() if self.devices else None
            limit = (self.now() - timedelta(days=self.days)).strftime("%Y-%m-%dT%H:%M:00Z")
            for e in list(self.doc["entries"]):
                e["uses"] = in_effect(e["uses"], self.uses, e.get("rankings_accounts"), self.rankings_accounts)
                unused = bool(self.uses) and not e["uses"]      # kept for uses that ended alone (L-5.10-42)
                for section in SECTIONS:
                    if unused or section not in self.sections:
                        e["document"].pop(section, None)
                if self.uses:
                    self.forget_unread(e)
                if "history" not in e["uses"]:
                    e.pop("history", None)
                if known is not None and e["device_id"] not in known:
                    self.end(e)
                elif e["received"] < limit and not self.endless(e):
                    self.doc["entries"].remove(e)
                elif "history" in e:
                    self.trim(e["history"])
            if "rankings" not in self.uses:
                self.doc.pop("rankings", None)      # at once (L-5.10-56)
            if json.dumps(self.doc) != before:
                self.write()

    def trim(self, history):
        days = shorter(history["days"], self.history_days)
        if days is None:
            return
        first = self.now().date() - timedelta(days=min(days, DAYS_MOST))
        history["changes"] = [c for c in history["changes"] if c["day"] >= first.isoformat()]
        history["play"] = {w: v for w, v in history["play"].items() if monday(w) >= first}
        history["since"] = max(history["since"], first.isoformat())

    # Reading.

    def of(self, user):
        """The account's entries, the last received first."""
        self.sweep()
        with self.lock:
            return sorted((e for e in self.doc["entries"] if e["user"] == user), key=lambda e: -e["n"])

    def find(self, user, console, homebrew):
        return next((e for e in self.of(user) if (e["console"], e["homebrew"]) == (console, homebrew)), None)

    def public(self, e):
        out = {k: e[k] for k in self.PUBLIC}
        out.update(uses=e["uses"], sections=[s for s in SECTIONS if s in e["document"]],
                   size=len(json.dumps(e["document"], ensure_ascii=False, separators=(",", ":")).encode()))
        if "history" in e:
            out["history"] = {"since": e["history"]["since"],
                              "days": shorter(e["history"]["days"], self.history_days)}
        return out

    @staticmethod
    def document(e):
        """The document kept, as it would be sent: its uses are those in effect."""
        out = {"consent": e["consent"], "uses": e["uses"], "refused": e["refused"], **e["document"]}
        if "history" in e:
            out["history_days"] = e["history"]["days"]
        if "rankings" in e["uses"]:
            out["rankings_accounts"] = e["rankings_accounts"]
        return out

    def ranked(self, names, downloads):
        """{"calculated", "period": [first week, last week], "accounts", "kinds": {kind: [[platform, title_id], …]}}:
        the rankings of the week, counted once and kept (L-5.10-54), or again when the owner changed the number of
        accounts. `names`: the library's games; `downloads(first)`: those since that day, or None (rankings())."""
        with self.lock:
            self.sweep()
            today, kept = self.now().date(), self.doc.get("rankings")
            weeks = period_of(today)
            period = [week_of(weeks[0]), week_of(weeks[-1])]
            if not (isinstance(kept, dict) and kept.get("period") == period
                    and kept.get("accounts") == self.rankings_accounts):
                entries = [{**{k: e[k] for k in ("platform", "console", "device_id", "uses")}, "account": e["user"],
                            **{s: e["document"][s] for s in RANKED if s in e["document"]}} for e in self.doc["entries"]]
                kinds = rankings(entries, self.rankings_accounts, today, names, downloads(weeks[0]))
                kept = self.doc["rankings"] = {"calculated": today.isoformat(), "period": period,
                                               "accounts": self.rankings_accounts,
                                               "kinds": {k: [list(g) for g in games] for k, games in kinds.items()}}
                self.write()
            return kept

    # Writing.

    def put(self, user, console, homebrew, platform, device, device_id, doc):
        """(the entry, whether it is the first) of a document that read() gave."""
        with self.lock:
            old = self.find(user, console, homebrew)
            key = {"user": user, "console": console, "homebrew": homebrew}
            if {**key, "consent": doc["consent"]} in self.doc["ended"]:
                raise Refused(410, "gone", "Its user stopped this telemetry: nothing more is taken until they agree again.")
            stopped = list(old["stopped"]) if old and old["consent"] == doc["consent"] else []
            uses = in_effect([u for u in doc["uses"] if u not in stopped], self.uses, doc.get("rankings_accounts"),
                             self.rankings_accounts)
            if not uses:
                raise Refused(403, "forbidden", "This server makes none of these uses of telemetry.")
            kept = {"app": doc["app"], **{s: doc[s] for s in self.sections
                                           if s in doc and s not in stopped and s in needed(uses)}}
            if old is None and len(self.of(user)) >= ENTRIES:
                raise Refused(413, "too_large", f"This account has {ENTRIES} entries of telemetry here: stop one first.")
            n = self.doc["count"] = int(self.doc.get("count") or 0) + 1
            entry = {**key, "n": n, "platform": platform, "consent": doc["consent"],
                     "received": self.now().strftime("%Y-%m-%dT%H:%M:00Z"), "device": device, "device_id": device_id,
                     "uses": uses, "refused": [s for s in doc["refused"] if s in self.sections], "stopped": stopped,
                     "document": kept, **({"rankings_accounts": doc["rankings_accounts"]} if "rankings" in uses else {})}
            if "history" in uses:
                for section in {*entry["refused"], *SECTIONS} - {s for s in needed(uses) if s not in entry["refused"]}:
                    # Refused, or read by no use left, a section goes from the history too.
                    if old is not None:
                        self.forget_section(old, section)
                entry["history"] = self.history(old, kept, doc["history_days"])
            self.doc["entries"] = [e for e in self.doc["entries"] if e is not old] + [entry]
            self.doc["ended"] = [x for x in self.doc["ended"] if {k: x.get(k) for k in key} != key]
            self.write()
            return self.public(entry), old is None

    def history(self, old, kept, days):
        """What changed since the last document, dated by the day it came (L-5.10-38); never `transfers` (L-5.10-64)."""
        today = self.now().date().isoformat()
        had = old.get("history") if old else None
        history = {**had, "days": days} if had else {"since": today, "days": days, "changes": [], "play": {}}
        before = old["document"] if had else {}
        for part in ("app", "system", "apps", "homebrew"):
            if part not in kept:        # not known is no change (L-5.10-16)
                if part in before:
                    history["changes"].append({"day": today, "part": part, "known": False})
                continue
            was, now = items(part, before.get(part)), items(part, kept[part])
            for key in sorted({*was, *now}):
                if was.get(key) != now.get(key):
                    history["changes"].append({"day": today, "part": part, **(
                        {"before": was[key]} if key in was else {}), **({"after": now[key]} if key in now else {})})
        play = kept.get("play")
        if play:
            week = monday(play["first_week"])
            while week <= monday(play["last_week"]):
                w = "{}-W{:02}".format(*week.isocalendar())
                if w not in play.get("partial", []):
                    history["play"][w] = {t["title_id"]: t["weeks"][w] for t in play["titles"] if t["weeks"].get(w)}
                week += timedelta(weeks=1)
        self.trim(history)
        return history

    # Stopping.

    def end(self, e):
        """Erases an entry and remembers the agreement that ended, so that a console asleep does not put it back."""
        with self.lock:
            self.doc["entries"] = [x for x in self.doc["entries"] if x is not e]
            key = {k: e[k] for k in ("user", "console", "homebrew")}
            self.doc["ended"] = [x for x in self.doc["ended"] if {k: x.get(k) for k in key} != key] \
                + [{**key, "consent": e["consent"]}]

    def stop(self, user, console=None, homebrew=None):
        """Stops one entry, or all of the account's."""
        with self.lock:
            for e in self.of(user):
                if console is None or (e["console"], e["homebrew"]) == (console, homebrew):
                    self.end(e)
            self.write()

    def stop_choice(self, user, console, homebrew, choice):
        """Stops a use or a section; False without such an entry."""
        with self.lock:
            e = self.find(user, console, homebrew)
            if e is None:
                return False
            if choice not in e["stopped"]:
                e["stopped"].append(choice)
            e["uses"] = in_effect([u for u in e["uses"] if u != choice], self.uses, e.get("rankings_accounts"),
                                  self.rankings_accounts)
            if choice in SECTIONS:
                self.forget_section(e, choice)
            if self.uses:
                self.forget_unread(e)
            if "history" not in e["uses"]:
                e.pop("history", None)
            if choice in USES and not e["uses"] and self.uses:
                self.end(e)
            self.write()
            return True

    def forget_unread(self, e):
        """What no use in effect reads (L-5.10-44)."""
        for section in SECTIONS:
            if section not in needed(e["uses"]):
                self.forget_section(e, section)

    @staticmethod
    def forget_section(e, section):
        """The section, in the document and in the history."""
        e["document"].pop(section, None)
        if "history" in e:
            e["history"]["changes"] = [c for c in e["history"]["changes"] if c["part"] != section]
            if section == "play":
                e["history"]["play"] = {}

    def forget(self, user):
        """An account deleted (SPEC.md § 5.7): even what it stopped."""
        with self.lock:
            for key in ("entries", "ended"):
                self.doc[key] = [e for e in self.doc[key] if e.get("user") != user]
            self.write()


def items(part, value):
    """A part of a document by what tells its items apart."""
    if value is None:
        return {}
    if part in ("app", "system"):
        return {part: value}
    if part == "apps":
        return {a["app_id"]: a for a in value}
    return {h.get("id") or "name:" + h["name"]: h for h in value}
