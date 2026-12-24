"""What a client decides of the games left for a console (SPEC.md § 23), and what a web site does with a server's
address and with the list it is sent (§ 24.3). Standard library only, as lantern_client.py is; vectors/pickups.json and
vectors/links.json hold its cases. What a server decides is in server/pickups.py and server/links.py.

- title_id_ok(), the form of a title's id on its platform (Annex A);
- pickup_action(), what a console does with a pickup that it reads;
- server_address(), what a site keeps of the address a person types; title_link() and share_link(), what it opens;
- read_shared_list(), what a site takes from a window's message.
"""
import re
from urllib.parse import quote, urlsplit

SHARED = 50000          # ids of a shared list

CORE_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
TITLE_FORMS = {"switch": re.compile(r"[0-9A-F]{12}[02468ACE]000"), "3ds": re.compile(r"0004000[02][0-9A-F]{8}"),
               "vita": re.compile(r"[A-Z0-9]{9}"), "ps4": re.compile(r"[A-Z]{4}[0-9]{5}"),
               "android": re.compile(r"[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+")}
HOST = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*|\[[0-9a-f:.]+\]"
ORIGIN = re.compile(rf"https://(?:{HOST})(?::([1-9][0-9]{{0,4}}))?", re.ASCII)


def title_id_ok(platform, title_id):
    """An id of the core's form, and of its platform's; none on the web, which has nothing to install (Annex A.7)."""
    form = TITLE_FORMS.get(platform)
    return isinstance(title_id, str) and platform != "web" and bool(CORE_ID.fullmatch(title_id)) \
        and (form is None or bool(form.fullmatch(title_id)))


# § 23: a pickup.

def pickup_action(pickup, console, accept, capped=False, held=()):
    """What a client on `console` does with a pickup it reads (§ 23.4): "skip", "decline", "installed" (it has the game
    already), "ask", or "queue". `accept`, what its user chose there; `capped`, whether its token has a rating cap;
    `held`, the title ids installed."""
    if not isinstance(pickup, dict) or not isinstance(pickup.get("platform"), str) \
            or not title_id_ok(pickup["platform"], pickup.get("title_id")):
        return "skip"
    if pickup.get("console") != console or pickup.get("state") not in ("waiting", "seen"):
        return "skip"
    if accept not in ("ask", "auto"):
        return "decline"
    if pickup["title_id"] in held:
        return "installed"
    return "queue" if accept == "auto" and not capped else "ask"


# § 24: the links.

def origin_ok(text):
    """An https origin as a browser writes it."""
    m = ORIGIN.fullmatch(text) if isinstance(text, str) else None
    return bool(m) and not (m[1] and (m[1] == "443" or int(m[1]) > 65535))


def server_address(typed):
    """The origin a site keeps of the address a person types (L-24.3-2), or None. A browser's own URL parser does it
    there; a name of other letters than ASCII's is for it to turn into xn--…"""
    if not isinstance(typed, str):
        return None
    text = typed.strip()
    if "://" not in text:
        text = "https://" + text
    m = re.fullmatch(r"([A-Za-z]+)://([^/?#\\@\s]+)/?", text, re.ASCII)
    if not m or m[1].lower() != "https":
        return None
    host = m[2].lower()
    if host.endswith(":443"):
        host = host[:-4]
    return "https://" + host if origin_ok("https://" + host) else None


def title_link(server, platform, title_ids):
    return f"{server}/.well-known/lantern-title?platform={quote(platform, safe='')}&title_id=" + ",".join(title_ids)


def share_link(server, platform, origin, state):
    return f"{server}/.well-known/lantern-share?platform={quote(platform, safe='')}&origin={quote(origin, safe='')}&state={state}"


def read_shared_list(data, origin, from_window, expected):
    """{"title_ids", "complete"} of a message that a site gets, or None when it drops it (L-24.3-4, L-24.3-5).
    `origin`, the message's; `from_window`, whether its source is the window that the site opened; `expected`:
    {"server", "platform", "state"}."""
    if not from_window or origin != expected["server"] or not isinstance(data, dict):
        return None
    ids = data.get("title_ids")
    if type(data.get("schema")) is not int or data["schema"] != 1 or data.get("lantern") != "titles" \
            or data.get("state") != expected["state"] or data.get("platform") != expected["platform"] \
            or not isinstance(data.get("complete"), bool) or not isinstance(ids, list) or len(ids) > SHARED \
            or not all(title_id_ok(expected["platform"], i) for i in ids) or len(set(ids)) != len(ids):
        return None
    return {"title_ids": ids, "complete": data["complete"]}


def origin_of(address):
    """The origin of an http(s) address, as a browser writes it."""
    u = urlsplit(address)
    port = f":{u.port}" if u.port and u.port != {"https": 443, "http": 80}.get(u.scheme) else ""
    host = f"[{u.hostname}]" if ":" in (u.hostname or "") else u.hostname
    return f"{u.scheme}://{host}{port}"
