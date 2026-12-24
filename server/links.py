"""The two pages that a web site may link to (SPEC.md § 24): what this server takes from their addresses, the values that
make a form its own, and their HTML. lantern_server.py serves them. Standard library only.

A real server has the session of its own pages; this one has none, so each page asks for a name and a password, then
holds a value of one use, kept in memory for ten minutes, instead of a cookie."""
import html
import json
import re
import secrets
import time
from urllib.parse import parse_qsl

PAGES = ("title", "share")      # the handshake's `pages`
TITLE, SHARE = "/.well-known/lantern-title", "/.well-known/lantern-share"
TITLES = 8                      # title_ids in an address (SPEC.md § 13)
SHARED = 50000                  # title_ids in a list that is shared
LASTS = 600                     # seconds a form's value is good for
FORMS = 1000                    # values kept at once
PLATFORM = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
STATE = re.compile(r"[A-Za-z0-9_-]{22,64}")
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
SITE = re.compile(rf"(https?)://({LABEL}(?:\.{LABEL})*|\[[0-9a-f:.]+\])(?::([1-9][0-9]{{0,4}}))?", re.ASCII)
LOOPBACK = ("127.0.0.1", "localhost", "[::1]")

# A button waits for half a second in view (L-24.1-10): a click begun on another page does not end on it.
WAIT = """const buttons = document.querySelectorAll("button[data-wait]");
let timer = 0;
function arm() {
  clearTimeout(timer);
  for (const b of buttons) b.disabled = true;
  if (document.visibilityState === "visible" && document.hasFocus())
    timer = setTimeout(() => { for (const b of buttons) b.disabled = false; }, 500);
}
document.addEventListener("visibilitychange", arm);
window.addEventListener("focus", arm);
arm();
"""
# The one message, to the exact origin (L-24.2-2, L-24.2-3); this page listens to none (L-24.2-6).
SEND = """const sent = JSON.parse(document.getElementById("list").textContent);
const button = document.getElementById("share");
button.addEventListener("click", () => {
  if (window.opener) window.opener.postMessage(sent.message, sent.origin);
  button.remove();
  document.getElementById("done").hidden = false;
  window.close();
}, {once: true});
"""


def site_ok(origin):
    """A web origin as a browser writes it: https, or http on this machine, for tests."""
    m = SITE.fullmatch(origin)
    if not m or m[3] and (int(m[3]) > 65535 or m[3] == {"https": "443", "http": "80"}[m[1]]):
        return False
    return m[1] == "https" or m[2] in LOOPBACK


def fields(query):
    """{name: value} of a query as the browser sent it; None when a name comes twice or it cannot be read."""
    try:
        pairs = parse_qsl(query, keep_blank_values=True, errors="strict", max_num_fields=32)
    except ValueError:
        return None
    return dict(pairs) if len({k for k, _ in pairs}) == len(pairs) else None


def read_title(query, title_id_ok):
    """(platform, title_ids) of a link to a game's page, or None: a 400 (L-24.1-1)."""
    given = fields(query) or {}
    platform, ids = given.get("platform", ""), given.get("title_id", "").split(",")
    if not PLATFORM.fullmatch(platform) or len(ids) > TITLES or len(set(ids)) != len(ids) \
            or not all(title_id_ok(platform, i) for i in ids):
        return None
    return platform, ids


def read_share(query):
    """(platform, origin, state) of a link to the page that shares the list, or None: a 400."""
    given = fields(query) or {}
    platform, origin, state = given.get("platform", ""), given.get("origin", ""), given.get("state", "")
    if not PLATFORM.fullmatch(platform) or platform == "web" or not site_ok(origin) or not STATE.fullmatch(state):
        return None
    return platform, origin, state


def shared(platform, state, title_ids):
    """The message (L-24.2-4): `title_ids`, the last added first."""
    return {"schema": 1, "lantern": "titles", "state": state, "platform": platform, "title_ids": title_ids[:SHARED],
            "complete": len(title_ids) <= SHARED}


class Forms:
    """The values of the forms (L-24.1-3): each for one person and one thing, once, for ten minutes."""

    def __init__(self, lasts=LASTS):
        self.lasts, self.kept = lasts, {}

    def make(self, **what):
        now = time.monotonic()
        for k in [k for k, (until, _) in list(self.kept.items()) if until <= now]:
            self.kept.pop(k, None)
        while len(self.kept) >= FORMS:
            self.kept.pop(next(iter(self.kept)), None)
        value = secrets.token_urlsafe(32)
        self.kept[value] = (now + self.lasts, what)
        return value

    def take(self, value):
        until, what = self.kept.pop(value, (0, None))
        return what if until > time.monotonic() else None


def data(doc):
    """A document inside a <script> that is not run: nothing in it can end the element."""
    text = json.dumps(doc).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/json" id="list">{text}</script>'


def sign_in(error=None):
    """A form without an action goes back to the page's own address, its query included: nothing of it is repeated."""
    note = f'<p class="error">{html.escape(error)}</p>\n' if error else ""
    return f"""{note}<p>Sign in to go on.</p>
<form method="post">
<p><label>Name <input name="name" autocomplete="username" required></label></p>
<p><label>Password <input name="password" type="password" autocomplete="current-password" required></label></p>
<p><button>Sign in</button></p>
</form>"""
