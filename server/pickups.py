"""Games left for a console (SPEC.md § 23): the store of the reference server. Standard library only."""
import hashlib
import json
import secrets
import time

ACCEPTS = ("none", "ask", "auto")
OPEN = ("waiting", "seen", "queued")
STEPS = {"waiting": ("seen", "queued", "installed", "declined", "failed"),
         "seen": ("queued", "installed", "declined", "failed"), "queued": ("installed", "declined", "failed")}
STATES = (*OPEN, "installed", "declined", "failed", "expired")
FAILURES = ("space", "incompatible", "gone", "download", "install", "other")
DAYS, PER_CONSOLE, PER_ACCOUNT = 30, 50, 200    # limits.pickup_days, .pickups_per_console, .pickups_per_account
TITLES, CONSOLES = 8, 32                        # in one request (SPEC.md § 13)
DAY = 86400


def step(state, to, reason=None):
    """What to do when the console of a pickup in `state` says `to`: "change", "same", "conflict" (409, L-23.3-1) or
    "bad" (400, L-23.3-2)."""
    if to not in STEPS["waiting"] or (reason not in FAILURES if to == "failed" else reason is not None):
        return "bad"
    if to == state:
        return "same"
    return "change" if to in STEPS.get(state, ()) else "conflict"


class Pickups:
    """The pickups, in the state file under "pickups": {"items": [{"id", "n" (its order), "user", "platform",
    "title_id", "name", "console", "state", "reason"?, "by"?, "created", "updated"}], "sent": {the account, the device
    and its client_id: {"content", "ids", "refused", "at"}}}. What a console accepts is in its token's record, under
    "pickups": {"platform", "accept"}, and goes with it (L-23.1-6)."""

    def __init__(self, store, tokens, utc, days=DAYS, per_console=PER_CONSOLE, per_account=PER_ACCOUNT):
        """`store`: the Library, for its state, lock and events; `tokens`: the Tokens; `utc(seconds from now)`."""
        self.store, self.tokens, self.utc = store, tokens, utc
        self.days, self.per_console, self.per_account, self.purged = days, per_console, per_account, None

    def limits(self):
        return {"pickup_days": self.days, "pickups_per_console": self.per_console,
                "pickups_per_account": self.per_account}

    def table(self):
        table = self.store.state.get("pickups")
        if not (isinstance(table, dict) and isinstance(table.get("items"), list) and isinstance(table.get("sent"), dict)
                and isinstance(table.get("next"), int)):
            table = self.store.state["pickups"] = {"next": 1, "items": [], "sent": {}}
        return table

    def tell(self, p, deleted=False):
        """The event `pickup` (L-23.3-8)."""
        self.store.emit("pickup", {"schema": 1, "id": p["id"], "console": p["console"], "platform": p["platform"],
                                   "title_id": p["title_id"], **({"deleted": True} if deleted else {"state": p["state"]})},
                        {"user": p["user"], "platform": p["platform"]})

    def purge(self, soon=False):
        """What time, and the devices gone, change: at every request of this family, once a minute otherwise."""
        now = time.monotonic()
        if not soon and self.purged is not None and now - self.purged < 60:
            return
        told = []
        with self.store.lock:
            self.purged, table, old = now, self.table(), self.utc(-self.days * DAY)
            if not table["items"] and not table["sent"]:
                return
            live, kept, sent = {did for did, _ in self.tokens.devices()}, [], len(table["sent"])
            for p in table["items"]:
                if p["console"] not in live:            # revoked, expired or signed out (L-23.1-6)
                    told.append((p, True))
                elif p["updated"] > old:
                    kept.append(p)
                elif p["state"] in OPEN:
                    p.update(state="expired", updated=self.utc(0))
                    kept.append(p)
                    told.append((p, False))
            changed, table["items"] = len(kept) != len(table["items"]) or bool(told), kept
            table["sent"] = {k: s for k, s in table["sent"].items() if s["at"] > old}
            if changed or len(table["sent"]) != sent:
                self.store.save_state()
        for p, deleted in told:
            self.tell(p, deleted)

    def consoles(self, user):
        """[(device id, its token's record, platform, accept)] of the account's consoles (L-23.1-4)."""
        out = []
        for did, r in self.tokens.devices():
            said = r.get("pickups")
            if r["user"] == user and isinstance(said, dict) and said.get("accept") in ACCEPTS:
                accept = "ask" if said["accept"] == "auto" and r.get("rating_cap") else said["accept"]
                out.append((did, r, said.get("platform"), accept))
        return out

    def accept(self, did, platform, accept):
        self.tokens.update(did, pickups={"platform": platform, "accept": accept})
        if accept != "none":
            return
        with self.store.lock:       # L-23.1-5
            told = [p for p in self.table()["items"] if p["console"] == did and p["state"] in ("waiting", "seen")]
            for p in told:
                p.update(state="declined", updated=self.utc(0))
            if told:
                self.store.save_state()
        for p in told:
            self.tell(p)

    def of(self, user):
        with self.store.lock:
            return sorted((dict(p) for p in self.table()["items"] if p["user"] == user), key=lambda p: -p["n"])

    def leave(self, user, did, client_id, platform, title_ids, consoles, name_of, hidden_from, by=None):
        """Leaves games for `consoles`, a list of ids or None for all that accept one. `name_of(title_id)`: the game's
        name for the caller, None when it has none; `hidden_from(record, title_id)`: whether a console's cap hides it.
        ([the pickups], [the refusals], whether something is new), or None when `client_id` had another content."""
        content = hashlib.sha256(json.dumps([platform, sorted(title_ids), consoles and sorted(consoles)]).encode()).hexdigest()
        mine = {c: (r, accept) for c, r, p, accept in self.consoles(user) if p == platform}
        key = json.dumps([user, did, client_id])
        with self.store.lock:
            table = self.table()
            before = table["sent"].get(key)
            if before:
                if before["content"] != content:
                    return None
                return [p for p in self.of(user) if p["id"] in before["ids"]], before["refused"], False
            live = [p for p in table["items"] if p["user"] == user and p["state"] in OPEN]
            made, refused = [], []
            if consoles is None:
                consoles = [c for c, (_, accept) in mine.items() if accept != "none"]
            for title_id in title_ids:
                name = name_of(title_id)
                for c in consoles:
                    record, accept = mine.get(c, (None, "none"))
                    there = [p for p in live if p["console"] == c]
                    why = "title" if name is None else "console" if accept == "none" else \
                        "rating_cap" if hidden_from(record, title_id) else \
                        "waiting" if any((p["platform"], p["title_id"]) == (platform, title_id) for p in there) else \
                        "full" if len(there) >= self.per_console or len(live) >= self.per_account else None
                    if why:
                        refused.append({"title_id": title_id, "console": c, "reason": why})
                        continue
                    now = self.utc(0)
                    p = {"id": "pk_" + secrets.token_urlsafe(12), "n": table["next"], "user": user, "platform": platform,
                         "title_id": title_id, "name": name, "console": c, "state": "waiting",
                         **({"by": by} if by else {}), "created": now, "updated": now}
                    table["next"] += 1
                    table["items"].append(p)
                    live.append(p)
                    made.append(p)
            if client_id:
                table["sent"][key] = {"content": content, "ids": [p["id"] for p in made], "refused": refused,
                                      "at": self.utc(0)}
            self.store.save_state()
        for p in made:
            self.tell(p)
        return [dict(p) for p in reversed(made)], refused, bool(made)

    def find(self, user, pid):
        return next((p for p in self.of(user) if p["id"] == pid), None)

    def change(self, pid, to, reason=None):
        """(what step() says, the pickup) once its console said `to`; None in its place when it went meanwhile."""
        with self.store.lock:
            p = next((p for p in self.table()["items"] if p["id"] == pid), None)
            what = step(p["state"], to, reason) if p else "bad"
            if what == "change":
                p.update(state=to, updated=self.utc(0), **({"reason": reason} if reason else {}))
                self.store.save_state()
            p = p and dict(p)
        if what == "change":
            self.tell(p)
        return what, p

    def withdraw(self, user, pid):
        with self.store.lock:
            table = self.table()
            p = next((p for p in table["items"] if p["id"] == pid and p["user"] == user), None)
            if p:
                table["items"].remove(p)
                self.store.save_state()
        if p:
            self.tell(p, deleted=True)

    def forget(self, user):
        """Erases a deleted account's (L-5.7-7)."""
        with self.store.lock:
            table = self.table()
            table["items"] = [p for p in table["items"] if p["user"] != user]
            table["sent"] = {k: s for k, s in table["sent"].items() if json.loads(k)[0] != user}
            self.store.save_state()
