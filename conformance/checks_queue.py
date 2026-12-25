"""The conformance suite's checks of the line for files (SPEC.md § 25). A mixin of run.py's Suite, as checks_v05.py to
checks_v11.py are.

The suite cannot fill a line, nor wait in one for hours: it asks where it stands, asks for one byte of a file as a client
that can wait and as one that cannot, and gives its place back. It uses no pass. What takes several devices, or time, is
on run.py's list of what the suite cannot see.
"""
# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None
CAN_WAIT = {"Lantern-Queue": "?1"}


def bind(**names):
    globals().update(names)


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


class Queue:
    """§ 25's checks."""

    def place(self):
        r, doc = self.get_json(self.api("/v1/queue"), "queue")
        expect("no-store" in (r.header("Cache-Control") or "").lower(), f"{r}: Cache-Control {r.header('Cache-Control')!r}, "
               "expected no-store")
        return doc

    def first_byte(self, method="GET", headers=None):
        if not self.sample or not self.sample["size"]:
            raise Skip("no app whose file to ask for")
        return self.http.request(method, self.file_path(self.sample["file"]), headers={"Range": "bytes=0-0", **(headers or {})},
                                 limit=self.sample["size"], raw=method == "GET")

    def c_queue_look(self):
        first = self.place()
        if first["state"] in ("free", "full"):
            again = self.place()["state"]
            expect(again in ("free", "full"), f"asking where it stands gave the device a place: {again}")
        return first["state"]

    def c_queue_file(self):
        r = self.first_byte(headers=CAN_WAIT)
        if r.status in (200, 206):
            return "sent at once"
        self.expect_problem(r, [503], {"queued"})
        doc = r.json()
        self.validate(doc, "problem", str(r))
        expect(r.header("Retry-After") == str(doc["queue"]["retry"]),
               f"{r}: Retry-After {r.header('Retry-After')!r}, and queue.retry {doc['queue']['retry']}")
        expect(self.place()["state"] in ("waiting", "turn"), "a device told to wait has no place")
        return f"waits, place {doc['queue'].get('position', 'not said')}"

    def c_queue_older(self):
        for method in ("GET", "HEAD"):
            r = self.first_byte(method)
            if r.status == 503 and method == "GET" and r.is_json:
                expect(r.json().get("code") != "queued", f"{r}: queued, to a client that did not send Lantern-Queue")
                raise Warn(f"{r}: refused rather than slowed")
            expect(r.status in (200, 206), f"{r} for a {method} without Lantern-Queue" + problem_detail(r))

    def c_queue_leave(self):
        for _ in range(2):
            r = self.http.request("DELETE", self.api("/v1/queue"))
            expect(r.status == 204, f"{r}, expected 204" + problem_detail(r))
        state = self.place()["state"]
        expect(state in ("free", "full"), f"after its place was given back: {state}")
        r = self.http.request("PUT", self.api("/v1/queue/pass"))
        self.expect_problem(r, [409], {"conflict"})
