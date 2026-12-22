"""What an administrator's message may hold beyond a text (SPEC.md § 5.9), for the reference server: its level and
display, its text in blocks, its image, its buttons. Each reader gives back what the text defines, without the rest,
or raises ValueError with why. Standard library only.
"""
import re
import unicodedata

if __package__:
    from server import icon
else:
    import icon

LEVELS = ("quiet", "info", "important")
DISPLAYS = ("list", "brief", "banner", "poster")
ENDED = ("banner", "poster")        # those that need an `expires` (L-5.9-33)
KINDS = ("open_title", "open_homebrew", "get_title", "open_screen", "answer", "link")
SCREENS = ("updates", "downloads", "requests", "account", "telemetry")
BLOCKS = 32                 # limits.message_rich (1 to 64)
IMAGE_SIZE = 512 * 1024     # limits.message_image (64 KiB to 512 KiB)
IMAGE_LEAST, IMAGE_MOST = (64, 64), (1280, 720)
BUTTONS, CHOICES, RUNS, ITEMS, LABEL, LINK = 3, (2, 4), 64, 32, 80, 512
CHOICE = re.compile(r"[a-z0-9_-]{1,32}")
# HTTPS, ASCII, no user or password, a host that is a name or an address (L-5.9-45).
URL = re.compile(r"https://(?:[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*|\[[0-9A-Fa-f:.]+\])(?::[0-9]{1,5})?(?:[/?#][!-\[\]-~]*)?")


def clean(value, lines=False):
    """Whether `value` is a text without a control character, but for line feeds with `lines`."""
    return isinstance(value, str) and not any(
        unicodedata.category(c) == "Cc" and not (lines and c == "\n") for c in value)


def listed(value, what, least, most):
    if not isinstance(value, list) or not least <= len(value) <= most:
        raise ValueError(f"{what} is a list of {least} to {most}.")
    if not all(isinstance(v, dict) for v in value):
        raise ValueError(f"{what} is a list of objects.")
    return value


def read_runs(holder, lines=False):
    out = []
    for run in listed(holder.get("runs"), "runs", 1, RUNS):
        if not (clean(run.get("text"), lines) and run["text"]):
            raise ValueError("A run has a text, not empty, without control characters; a line feed is for a paragraph.")
        if not isinstance(run.get("bold", False), bool):
            raise ValueError("bold is true or false.")
        out.append({"text": run["text"], **({"bold": True} if run.get("bold") else {})})
    if not "".join(r["text"] for r in out).strip():
        raise ValueError("The runs are blank together.")
    return out


def read_rich(value, blocks, body):
    """The blocks of `rich`, whose plain text is `body` (L-5.9-34)."""
    out = []
    for block in listed(value, "rich", 1, blocks):
        kind = block.get("kind")
        if kind in ("heading", "paragraph"):
            out.append({"kind": kind, "runs": read_runs(block, kind == "paragraph")})
        elif kind == "list":
            out.append({"kind": kind, "items": [{"runs": read_runs(i)} for i in listed(block.get("items"), "items", 1, ITEMS)]})
        else:
            raise ValueError("A block is a heading, a paragraph or a list.")
    if plain(out) != body:
        raise ValueError("The plain text of rich is not body.")
    return out


def plain(rich):
    """The plain text of blocks already read."""
    def text(holder):
        return "".join(r["text"] for r in holder["runs"])
    return "\n\n".join("\n".join("- " + text(i) for i in b["items"]) if b["kind"] == "list" else text(b) for b in rich)


def read_label(value):
    if not (clean(value) and value.strip() and len(value.encode()) <= LABEL):
        raise ValueError(f"A label is one line of {LABEL} bytes at most, not blank.")
    return value


def read_action(action, title, app, homebrew):
    """One button; `title`, `app` and `homebrew`, of a platform and an id: whether it is the id of such a thing."""
    kind, platform = action.get("kind"), action.get("platform")
    if kind in ("open_title", "get_title"):
        if not title(platform, action.get("title_id")):
            raise ValueError(f"{kind} needs a platform and a title_id.")
        out = {"kind": kind, "platform": platform, "title_id": action["title_id"]}
        if kind == "get_title" and action.get("app_id") is not None:
            if not app(platform, action["app_id"]):
                raise ValueError("app_id is an app's id.")
            out["app_id"] = action["app_id"]
        return out
    if kind == "open_homebrew":
        if not homebrew(platform, action.get("homebrew")):
            raise ValueError("open_homebrew needs a platform and a homebrew's id.")
        return {"kind": kind, "platform": platform, "homebrew": action["homebrew"]}
    if kind == "open_screen":
        if action.get("screen") not in SCREENS:
            raise ValueError("screen is " + ", ".join(SCREENS) + ".")
        return {"kind": kind, "screen": action["screen"]}
    if kind == "answer":
        choices = [{"id": c.get("id"), "label": read_label(c.get("label"))}
                   for c in listed(action.get("choices"), "choices", *CHOICES)]
        if not all(isinstance(c["id"], str) and CHOICE.fullmatch(c["id"]) for c in choices) \
                or len({c["id"] for c in choices}) != len(choices):
            raise ValueError("Each choice has an id of its own: 1 to 32 lower-case letters, digits, _ and -.")
        return {"kind": kind, "choices": choices}
    url = action.get("url")         # a link
    if not (isinstance(url, str) and len(url) <= LINK and URL.fullmatch(url)):
        raise ValueError(f"url is an HTTPS address, in ASCII, of {LINK} bytes at most, without a user or a password.")
    return {"kind": kind, "url": url, **({"label": read_label(action["label"])} if action.get("label") is not None else {})}


def read_actions(value, kinds, title, app, homebrew):
    out = []
    for action in listed(value, "actions", 1, BUTTONS):
        if action.get("kind") not in kinds:
            raise ValueError("This server takes these buttons: " + ", ".join(kinds) + ".")
        out.append(read_action(action, title, app, homebrew))
    if sum(a["kind"] == "answer" for a in out) > 1:
        raise ValueError("A message asks for one answer at most.")
    return out


def describe_image(data):
    """(type, width, height) of an image a message may hold (L-5.9-36)."""
    kind, (width, height) = icon.picture(data)
    if not (IMAGE_LEAST[0] <= width <= IMAGE_MOST[0] and IMAGE_LEAST[1] <= height <= IMAGE_MOST[1]):
        raise ValueError(f"{width}x{height}: a message's image is 64x64 to 1280x720 pixels")
    return kind, width, height
