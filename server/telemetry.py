"""Telemetry (SPEC.md § 5.10) for the reference server: what a document may hold, and what is kept of it.

Kept in one file (schema 1), apart from the state: {"entries": [...], "ended": [{"user", "console", "homebrew",
"consent"}], "count"}. A file of a newer schema, or unreadable, makes the family unavailable, and is never written
over. Standard library only.
"""
import json
import re
import threading
from datetime import date, datetime, timedelta, timezone

SECTIONS = ("system", "apps", "homebrew", "play")
USES = ("view", "statistics", "messages", "downloads", "history")
MAIN = ("view", "statistics", "messages")       # `downloads` and `history` only add to these
SIZE = 1 << 20          # limits.telemetry_size (64 KiB to 4 MiB)
DAYS = 180              # limits.telemetry_days (30 to 366)
WEEKS = 12              # that a document covers at most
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


READERS = {"system": read_system, "apps": read_apps, "homebrew": read_homebrew, "play": read_play}


def read(doc):
    """What a telemetry document says, checked, without what SPEC.md § 5.10 does not define; Refused otherwise."""
    out = fields(doc, "telemetry", {"consent": matches(CONSENT), "uses": lambda v: isinstance(v, list),
                                    "app": lambda v: isinstance(v, dict)}, {"refused": lambda v: isinstance(v, list)})
    out["uses"] = words(out["uses"], "uses")
    if not set(MAIN) & set(out["uses"]):
        raise bad("uses holds one of view, statistics and messages at least.")
    if "history" in out["uses"]:
        days = doc.get("history_days", 0)
        if not (days is None or integer(days) and days):
            raise bad("history needs history_days: the days its user was told, or null without a limit.")
        out["history_days"] = days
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


def in_effect(uses, offered):
    """The uses that hold, in the text's order: none without one of MAIN."""
    kept = [u for u in USES if u in uses and u in offered]
    return kept if set(kept) & set(MAIN) else []


class Telemetry:
    """The entries, one per account, console and app. `devices()` gives the ids of the devices that still have a
    token: what another sent goes when it signs out or is revoked (L-5.10-33). `today` is for the tests."""

    PUBLIC = ("platform", "console", "homebrew", "received", "device", "device_id", "refused", "stopped")

    def __init__(self, path, load, save, sections=SECTIONS, uses=(), size=SIZE, days=DAYS, history_days=365):
        """`load(path)` and `save(path, document)`: the server's own, for a file with a schema. Without `uses`, the
        owner has turned telemetry off: what is kept is still read and erased, and nothing more is taken."""
        self.path, self.save = path, save
        self.sections, self.uses, self.size, self.days = tuple(sections), tuple(uses), size, days
        self.history_days, self.devices = history_days, None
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
                   if "history" in self.uses and self.history_days is not None else {})}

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
                e["uses"] = in_effect(e["uses"], self.uses)
                unused = bool(self.uses) and not e["uses"]      # kept for uses that ended alone (L-5.10-42)
                for section in SECTIONS:
                    if unused or section not in self.sections:
                        e["document"].pop(section, None)
                if "history" not in e["uses"]:
                    e.pop("history", None)
                if known is not None and e["device_id"] not in known:
                    self.end(e)
                elif e["received"] < limit and not self.endless(e):
                    self.doc["entries"].remove(e)
                elif "history" in e:
                    self.trim(e["history"])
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
        return out

    # Writing.

    def put(self, user, console, homebrew, platform, device, device_id, doc):
        """(the entry, whether it is the first) of a document that read() gave."""
        with self.lock:
            old = self.find(user, console, homebrew)
            key = {"user": user, "console": console, "homebrew": homebrew}
            if {**key, "consent": doc["consent"]} in self.doc["ended"]:
                raise Refused(410, "gone", "Its user stopped this telemetry: nothing more is taken until they agree again.")
            stopped = list(old["stopped"]) if old and old["consent"] == doc["consent"] else []
            uses = in_effect([u for u in doc["uses"] if u not in stopped], self.uses)
            if not uses:
                raise Refused(403, "forbidden", "This server makes none of these uses of telemetry.")
            kept = {"app": doc["app"], **{s: doc[s] for s in self.sections if s in doc and s not in stopped}}
            if old is None and len(self.of(user)) >= ENTRIES:
                raise Refused(413, "too_large", f"This account has {ENTRIES} entries of telemetry here: stop one first.")
            n = self.doc["count"] = int(self.doc.get("count") or 0) + 1
            entry = {**key, "n": n, "platform": platform, "consent": doc["consent"],
                     "received": self.now().strftime("%Y-%m-%dT%H:%M:00Z"), "device": device, "device_id": device_id,
                     "uses": uses, "refused": [s for s in doc["refused"] if s in self.sections], "stopped": stopped,
                     "document": kept}
            if "history" in uses:
                for section in entry["refused"]:        # refused, a section goes from the history too
                    if old is not None:
                        self.forget_section(old, section)
                entry["history"] = self.history(old, kept, doc["history_days"])
            self.doc["entries"] = [e for e in self.doc["entries"] if e is not old] + [entry]
            self.doc["ended"] = [x for x in self.doc["ended"] if {k: x.get(k) for k in key} != key]
            self.write()
            return self.public(entry), old is None

    def history(self, old, kept, days):
        """What changed since the last document, dated by the day it came (L-5.10-38)."""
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
            e["uses"] = in_effect([u for u in e["uses"] if u != choice], self.uses)
            if choice in SECTIONS:
                self.forget_section(e, choice)
            if "history" not in e["uses"]:
                e.pop("history", None)
            if choice in USES and not e["uses"] and self.uses:
                self.end(e)
            self.write()
            return True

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
