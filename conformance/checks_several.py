"""The conformance suite's checks of two servers at once, with --second (SPEC.md § 22.6): that they agree on the files
both list, by their SHA-256, and that a client can read one file from the two, chunk by chunk. A mixin of run.py's
Suite, which gives it http, apps, chunked(), check() and the rest, as checks_v05.py to checks_v11.py are.

The second server is only read, with its own token and key, which never go to the first, nor the first's to it. It
gets no level: run the suite on it too for that.
"""
import argparse
import hashlib
from urllib.parse import quote, urlsplit

import lantern_client as client

# run.py's own (bind() sets them).
Fail = Skip = Blind = Warn = problem_detail = None
PAGE = 200


def expect(cond, msg):
    if not cond:
        raise Fail(msg)


def bind(**names):
    globals().update(names)


class Second:
    """The other server: its handshake and the files it lists to this caller."""

    def __init__(self, suite):
        a = suite.args
        self.suite = suite
        self.http = suite.client_of(argparse.Namespace(**{**vars(a), "url": a.second, "token": a.second_token,
                                                          "key": a.second_key, "pin": a.second_pin}))
        hello = self.read("/.well-known/lantern")
        self.hello = hello
        self.base = hello["base"].rstrip("/")
        self.files = {}         # sha256 -> [(where, document, platform)]
        for a in self.walk("/v1/apps"):
            self.add(f"app {a['id']}", a, a.get("platform"))
        if hello.get("features", {}).get("homebrew"):
            for e in self.walk("/v1/homebrew"):
                for p in client.packages_of({"package": {}, **e}):
                    self.add(f"homebrew {e.get('platform')}/{e.get('id')}", p, e.get("platform"))

    def add(self, where, doc, platform):
        if doc.get("sha256") and doc.get("file"):
            self.files.setdefault(doc["sha256"], []).append((where, doc, platform))

    def read(self, path):
        r = self.http.request("GET", path)
        expect(r.status == 200, f"the second server: {r}, expected 200" + problem_detail(r))
        return r.json()

    def walk(self, path):
        size = min(PAGE, self.hello.get("limits", {}).get("page_size", PAGE))
        cursor, count = None, 0
        while True:
            doc = self.read(f"{self.base}{path}?page_size={size}" + (f"&cursor={quote(cursor, safe='')}" if cursor else ""))
            yield from doc["items"]
            count += len(doc["items"])
            cursor = doc.get("next")
            if cursor is None or count >= self.suite.args.max_items:
                return


def path_of(url):
    return url if url.startswith("/") else urlsplit(url).path


def index_of(http, doc, platform):
    """The bytes of a file's index at its server, None when it gives none; Fail when a client cannot use it."""
    if not isinstance(doc.get("chunks"), dict):
        return None
    r = http.request("GET", path_of(doc["chunks"]["url"]), platform=platform, limit=client.INDEX_LIMIT)
    expect(r.status == 200, f"{r}, expected 200" + problem_detail(r))
    try:
        client.read_chunk_index(r.body, doc["chunks"], doc["sha256"], doc["size"])
    except client.Unusable as e:
        raise Fail(f"{r}: an index a client cannot use: {e}") from None
    return r.body


class Several:
    """The checks of --second."""

    def second(self):
        if getattr(self, "_second", None) is None:
            self._second = Second(self)
        return self._second

    def common(self):
        """[(sha256, (where, document, platform) here, the same there)] of the files both servers list."""
        mine = [(f"app {a['id']}", a, a.get("platform")) for a in (self.apps or ([self.sample] if self.sample else []))]
        for e in self.homebrew or []:
            for p in client.packages_of({"package": {}, **e}):
                mine.append((f"homebrew {e.get('platform')}/{e.get('id')}", p, e.get("platform")))
        there, out, seen = self.second().files, [], set()
        for f in mine:
            sha = f[1].get("sha256")
            if sha in there and f[1].get("file") and sha not in seen:
                seen.add(sha)
                out.append((sha, f, there[sha][0]))
        if not out:
            raise Skip("no file that both servers list")
        return out

    def c_several_files(self):
        other = self.second()
        expect(other.hello["uid"] != self.hello["uid"], "--second is the same server: the same uid (§ 22.6)")
        files = self.common()
        bad = [f"{mine[0]} is {mine[1]['size']} bytes here, {theirs[1]['size']} there" for _, mine, theirs in files
               if not client.same_file(mine[1], theirs[1])]
        expect(not bad, "the same SHA-256 and another size: " + "; ".join(bad[:3]))
        return f"{len(files)} file(s) that both list"

    def c_several_indexes(self):
        same = apart = 0
        for _, (where, mine, here), (_, theirs, there) in self.common():
            a, b = index_of(self.http, mine, here), index_of(self.second().http, theirs, there)
            if a is None or b is None:
                continue
            held, by = client.shared_index([{"uid": "a", "file": mine, "index": a}, {"uid": "b", "file": theirs, "index": b}])
            expect(by is not None, f"{where}: the two servers cut it alike and give different indexes: one of them is wrong "
                                   f"(deltas.cut, on each, says which)")
            same, apart = same + (a == b), apart + (a != b)
        if not same + apart:
            raise Skip("no file for which both give chunks")
        return f"{same} index(es) the same on both" + (f", {apart} cut in another way" if apart else "")

    def c_several_read(self):
        """A file read from the two at once, a chunk from each in turn, by the index of one."""
        done = []
        for _, (where, mine, here), (_, theirs, there) in sorted(self.common(), key=lambda f: f[1][1]["size"]):
            if mine["size"] > self.args.max_download or len(done) >= self.args.max_files:
                break
            sides = [(self.http, mine, here), (self.second().http, theirs, there)]
            servers = [{"uid": str(i), "file": doc, "index": index_of(http, doc, platform)}
                       for i, (http, doc, platform) in enumerate(sides)]
            held, by = client.shared_index(servers)
            if by is None or len(held) < 2:
                continue
            index = client.read_chunk_index(servers[by]["index"], servers[by]["file"]["chunks"], mine["sha256"], mine["size"])
            if len(index["chunks"]) < 2:
                continue

            def reader(http, doc, platform):
                def read(start, end):
                    r = http.request("GET", path_of(doc["file"]), platform=platform, raw=True, limit=end - start + 1,
                                     headers={"Range": f"bytes={start}-{end}"})
                    return r.body if r.status == 206 else None
                return read
            got = client.take_shared(index, [reader(*side) for side in sides])
            names = ("this server", "the second server")
            expect(not got["wrong"], f"{where}: a chunk from {' and '.join(names[i] for i in got['wrong'])} does not match "
                                     f"the index of {names[by]}")
            expect(not got["away"], f"{where}: {' and '.join(names[i] for i in got['away'])} did not answer 206 to a range")
            expect(got["data"] is not None and hashlib.sha256(got["data"]).hexdigest() == mine["sha256"],
                   f"{where}: each chunk matches, not the whole file: the index of {names[by]} is not this file's")
            done.append((len(index["chunks"]), len(got["data"])))
        if not done:
            raise Skip("no file of two chunks or more on both, with an index, within --max-download")
        return f"{len(done)} file(s) read from the two, {sum(n for n, _ in done)} chunks, {sum(n for _, n in done)} bytes"
