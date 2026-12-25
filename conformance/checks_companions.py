"""The conformance suite's checks of a server's companions (SPEC.md § 26). A mixin of run.py's Suite, as checks_v05.py to
checks_v11.py are.

It reads the list, and asks for one invitation, which it does not use, never shows, and leaves to expire within the hour.
It calls no companion: whether each owner agreed, and what the companion does with its invitation, is on run.py's list of
what the suite cannot see.
"""
import uuid
from datetime import datetime, timedelta, timezone

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


class Companions:
    """§ 26's checks."""

    def companions(self):
        return self.get_json(self.api("/v1/companions"), "companions")[1]["items"]

    def invitation_path(self, uid):
        return self.api(f"/v1/companions/{uid}/invitation")

    def c_companions_list(self):
        items = self.companions()
        uids = [i["uid"] for i in items]
        expect(len(set(uids)) == len(uids), "a uid twice")
        expect(self.hello.get("uid") not in uids, "the server names itself")
        if not items:
            raise Warn("features.companions is above 0, and the list is empty")
        return f"{len(items)} companion(s)"

    def c_companions_closed(self):
        _, hello = self.get_json(self.api("/v1/"), "handshake", auth="none")
        expect(not hello["features"].get("companions"), "features.companions is above 0 without a token")
        for method, path in (("GET", self.api("/v1/companions")), ("POST", self.invitation_path(uuid.uuid4()))):
            r = self.http.request(method, path, auth="none")
            self.expect_problem(r, [401, 403, 404])

    def c_companions_unknown(self):
        self.expect_problem(self.http.request("POST", self.invitation_path(uuid.uuid4())), [404], {"not_found"})

    def c_companions_invitation(self):
        items = self.companions()
        if not items:
            raise Skip("no companion")
        account, uid = self.hello["account"], items[0]["uid"]
        r = self.http.request("POST", self.invitation_path(uid))
        if r.status in (429, 503):
            self.expect_problem(r, [429, 503], {"slow_down", "unavailable"})
            expect(r.header("Retry-After"), f"{r}: without Retry-After")
            raise Skip(f"no invitation for now ({r.status})")
        expect(r.status == 201, f"{r}, expected 201" + problem_detail(r))
        doc = r.json()
        self.validate(doc, "companion-invitation", str(r))
        expect("no-store" in (r.header("Cache-Control") or "").lower(), f"{r}: Cache-Control without no-store")
        expect(doc["uid"] == uid, f"asked for {uid}, and got one for {doc['uid']}")
        more = set(doc["scopes"]) - (set(account["scopes"]) - {"admin"})
        expect(not more, f"it opens {', '.join(sorted(more))}, which this token does not")
        expect(doc.get("rating_cap") == account.get("rating_cap"), f"its rating cap is {doc.get('rating_cap')}, and this "
               f"token's {account.get('rating_cap')}")
        left = datetime.fromisoformat(doc["expires"].replace("Z", "+00:00")) - datetime.now(timezone.utc)
        expect(left <= timedelta(hours=1, minutes=5), f"it expires in {left}, more than an hour")      # clocks differ
        return f"for one device, {len(doc['scopes'])} scope(s)"
