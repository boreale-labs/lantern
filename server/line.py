"""The line for files (SPEC.md § 25): who waits, whose turn it is. In memory. Standard library only.

A device is any hashable key, and holds one place at most. Everything is decided in `_settle`, under the lock, from the
clock alone: a turn that nobody uses ends, a place nobody asks for is lost, and those who come next get what is free.
"""
import math
import threading
import time
from collections import deque
from dataclasses import dataclass, field

TURN = 1200     # seconds after which a turn ends, when others wait
IDLE = 15       # seconds without a file on its way after which a turn is over
HOLD = 60       # seconds a turn waits for its device
KEEP = 900      # `keep`: seconds a place waits for a device that does not ask
NEAR, FAR = 10, 30              # `retry`: for those who come next, and for the others
WEEK = 7 * 86400
MEASURED = 3    # turns that ended, before a wait is told


@dataclass(eq=False)
class Place:
    key: object
    account: str | None
    since: float
    heard: float
    priority: bool = False
    passed: float | None = None     # when a pass was used for it
    held: float | None = None       # until when a turn waits for it


@dataclass(eq=False)
class Turn:
    account: str | None
    began: float
    used: float
    open: int = 0                   # answers on their way


@dataclass(eq=False)
class Line:
    """`slots`: how many devices are served at once, None for as many as come: no line. `passes`: how many each account
    has a week; `first`: whether a place goes before the others anyway, by its account. `tell(key, hold)`: a turn has
    come."""

    slots: int | None = None
    passes: int = 0
    first: object = lambda account: False
    tell: object = lambda key, hold: None
    clock: object = time.time
    turn: float = TURN
    keep: int = KEEP
    places: dict = field(default_factory=dict)      # device -> Place, the oldest first
    turns: dict = field(default_factory=dict)       # device -> Turn
    spent: dict = field(default_factory=dict)       # account -> when it used its passes
    lasted: deque = field(default_factory=lambda: deque(maxlen=20))
    lock: object = field(default_factory=threading.Lock)
    ordinary: bool = False          # whether the next turn goes to a place without priority (L-25.4-4)

    def order(self):
        """The places, the next to be served first: one account after the other (L-25.3-3), and one place without
        priority after each that has it (L-25.4-4)."""
        rounds, lists = {}, ([], [])
        for t in self.turns.values():
            rounds[t.account] = rounds.get(t.account, 0) + (t.account is not None)
        for n, p in enumerate(self.places.values()):
            # Whose turn came while it was away is served next (L-25.3-5).
            mine = -1 if p.held is not None else rounds.get(p.account, 0)
            if p.account is not None and p.held is None:
                rounds[p.account] = mine + 1
            lists[0 if p.priority else 1].append((mine, n, p))
        first, others = ([p for *_, p in sorted(x, key=lambda e: e[:2])] for x in lists)
        out, i, k, ordinary = [], 0, 0, self.ordinary
        while i < len(first) or k < len(others):
            if i < len(first) and not (ordinary and k < len(others)):
                out.append(first[i])
                i, ordinary = i + 1, True
            else:
                out.append(others[k])
                k, ordinary = k + 1, False
        return out

    def _settle(self, now):
        """Brings all up to date; the devices whose turn has just come."""
        for key, t in list(self.turns.items()):
            if not t.open and now - t.used > IDLE or self.places and now - t.began > self.turn:
                self._over(key, now)
        for key, p in list(self.places.items()):
            if now - p.heard > self.keep:
                self._leave(key, now)
        came, room = [], self._room(now)
        for p in self.order() if self.places else ():
            if room <= 0:
                break
            if p.held is not None and p.heard <= p.held:
                continue        # it has its turn, or did not come for it: the next one does
            p.held, self.ordinary = now + HOLD, p.priority
            came.append(p.key)
            room -= 1
        return came

    def _room(self, now):
        """How many turns more there may be."""
        return math.inf if self.slots is None else \
            self.slots - len(self.turns) - sum(self._has_turn(p, now) for p in self.places.values())

    @staticmethod
    def _has_turn(p, now):
        """Whether a turn waits for this place's device."""
        return p.held is not None and now <= p.held

    def _over(self, key, now):
        self.lasted.append(max(1.0, now - self.turns.pop(key).began))

    def _leave(self, key, now):
        p = self.places.pop(key)
        if p.passed in self.spent.get(p.account, ()):       # it was of no use: given back (L-25.4-3)
            self.spent[p.account].remove(p.passed)

    def _tell(self, came):
        for key in came:
            self.tell(key, HOLD)

    def follow(self):
        """To be called now and then, so that turns come without anyone asking."""
        with self.lock:
            came = self._settle(self.clock()) if self.places or self.turns else []
        self._tell(came)

    def left(self, account):
        """How many passes this account has left this week."""
        if account is None or not self.passes:
            return 0
        self.spent[account] = [t for t in self.spent.get(account, ()) if self.clock() - t < WEEK]
        return max(0, self.passes - len(self.spent[account]))

    def _document(self, key, account, now):
        mine = self.places.get(key)
        waiting = [p for p in self.order() if not self._has_turn(p, now)]
        if key in self.turns or mine is not None and self._has_turn(mine, now):
            doc = {"state": "turn"}
        elif mine is not None:
            position = waiting.index(mine) + 1
            doc = {"state": "waiting", **self._told(position), "retry": NEAR if position <= self.slots else FAR,
                   "keep": self.keep, **({"priority": True} if mine.priority else {})}
        elif self._room(now) > 0:
            doc = {"state": "free"}
        else:
            doc = {"state": "full", **self._told(len(waiting) + 1)}
        if self.passes and account is not None:
            doc["passes"] = self.left(account)
        return doc

    def _told(self, position):
        if len(self.lasted) < MEASURED:
            return {"position": position}
        mean = sum(self.lasted) / len(self.lasted)
        return {"position": position, "wait": min(604800, math.ceil(mean * math.ceil(position / self.slots)))}

    def look(self, key, account):
        """Where a device stands (§ 25.2): it takes no place, and keeps the one it has."""
        with self.lock:
            now = self.clock()
            if key in self.places:
                self.places[key].heard = now
            came = self._settle(now)
            doc = self._document(key, account, now)
        self._tell(k for k in came if k != key)
        return doc

    def ask(self, key, account):
        """A device asks for the bytes of a file. None: they are sent, and `sent()` follows; else where it stands."""
        with self.lock:
            now = self.clock()
            if key not in self.turns:
                p = self.places.get(key)
                if p is None:
                    p = self.places[key] = Place(key, account, now, now, bool(self.first(account)))
                p.heard = now
            came = self._settle(now)
            p = self.places.get(key)
            if p is not None and self._has_turn(p, now):
                del self.places[key]
                self.turns[key] = Turn(account, now, now)
            t = self.turns.get(key)
            if t is not None:
                t.open += 1
                t.used = now
                doc = None
            else:
                doc = self._document(key, account, now)
        self._tell(k for k in came if k != key)
        return doc

    def sent(self, key):
        """An answer ended."""
        with self.lock:
            t = self.turns.get(key)
            if t is not None:
                t.open, t.used = max(0, t.open - 1), self.clock()

    def leave(self, key):
        """It gives its place or its turn back."""
        with self.lock:
            now = self.clock()
            if key in self.turns:
                self._over(key, now)
            if key in self.places:
                self._leave(key, now)
            came = self._settle(now)
        self._tell(came)

    def use_pass(self, key, account):
        """Whether the place has priority now: a pass was used, or it had it already (L-25.4-1, L-25.4-2)."""
        with self.lock:
            now, p = self.clock(), self.places.get(key)
            if p is None or self._has_turn(p, now):
                return False
            p.heard = now
            if not p.priority:
                if not self.left(account):
                    return False
                p.priority, p.passed = True, now
                self.spent[account].append(now)
            return True

    def rest(self):
        """Nothing is sent for now (a maintenance): no place is lost for it (L-25.3-6)."""
        with self.lock:
            now = self.clock()
            for p in self.places.values():
                p.heard = now
                if self._has_turn(p, now):
                    p.held = now + HOLD

    def forget(self, account):
        """An account was deleted."""
        with self.lock:
            for table in (self.places, self.turns):
                for key in [k for k, x in table.items() if x.account == account]:
                    del table[key]
            self.spent.pop(account, None)
