"""The conformance suite's checks of a server's maintenance (SPEC.md § 4.4): what its handshake says of one, planned or
under way, and to whom; and, when one closes the library to the caller, that the routes which wait answer 503 as the
text says. The suite then stops there, since nothing else can be checked. A mixin of run.py's Suite, as
checks_v05.py to checks_v11.py are.

What only its owner knows, or only time shows (how `retry` is drawn, what becomes of the files under way, that a
maintenance ends by itself), is on run.py's list of what the suite cannot see.
"""
from datetime import datetime, timedelta, timezone

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = PROBES = problem_detail = None


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


class Maintenance:
    """§ 4.4's checks."""

    def in_maintenance(self):
        """Whether the library, or all that is offered, waits for the end of a maintenance."""
        said = (self.hello or {}).get("maintenance")
        return isinstance(said, dict) and said.get("active") is True and "library" not in said.get("open", [])

    def server_now(self):
        return datetime.now(timezone.utc) + timedelta(seconds=self.http.offset)

    def c_maintenance_said(self):
        said = []
        for auth in ("token", "none") if self.args.token is not None else ("none",):
            _, doc = self.get_json(self.api("/v1/"), "handshake", auth=auth)
            m = doc.get("maintenance")
            if m is None:
                continue
            offered = [f for f, v in doc["features"].items() if v and f not in ("pairing", "signatures")]
            read = client.read_maintenance(m, self.server_now() - timedelta(seconds=5))     # the answer's way here
            expect(read is not None, f"maintenance {m!r}: a client reads it as absent")
            expect("end" not in m or "end" in read, f"end {m.get('end')!r}: past, or not after its start")
            expect("text" not in m or "text" in read, "text: above 512 bytes, or empty")
            if not offered:
                extra = sorted(set(m) - {"active", "retry"})
                expect(m["active"] and not extra, "told to a caller who is offered nothing: "
                       + (", ".join(extra) or "a planned maintenance"))
            said.append(("under way" if m["active"] else "planned") + (" (to anyone)" if auth == "none" else ""))
        if not said:
            raise Skip("no maintenance, planned or under way")
        return ", ".join(said)

    def c_maintenance_closed(self):
        """Every family offered and not left open: as usual, or 503 with its document."""
        still = self.hello["maintenance"].get("open", [])
        waits, usual = [], []
        for family, version in self.features(self.hello).items():
            method, path, *_ = PROBES.get(family, (None, ""))
            if not version or family in still or method != "GET" or "{" in path:
                continue
            r = self.http.request("GET", self.api(path))
            if r.status == 200:
                usual.append(family)
                continue
            self.expect_problem(r, [503], {"maintenance"})
            doc = r.json()
            self.validate(doc, "problem", str(r))
            after = r.header("Retry-After") or ""
            expect(after.isdigit() and int(after) == doc["maintenance"]["retry"],
                   f"{r}: Retry-After {after!r}, and maintenance.retry {doc['maintenance']['retry']}")
            waits.append(family)
        if not waits and not usual:
            raise Skip("no family offered to this caller to ask")
        return "503: " + (", ".join(waits) or "none") + (f"; as usual: {', '.join(usual)}" if usual else "")

    def c_maintenance_refusals(self):
        """Who has no token where one is needed gets 401, during a maintenance too."""
        if self.features(self.hello_anon)["library"]:
            raise Skip("the library is open to anyone")
        r = self.http.request("GET", self.api("/v1/apps?page_size=1"), auth="none")
        self.expect_problem(r, [401], {"unauthorized"})
