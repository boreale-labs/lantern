"""What a Lantern client checks before it installs a homebrew (SPEC.md § 8),
as a small reference: standard library only, for client authors to read and
for the conformance suite to apply to what a server serves.

- path_problem() and manifest_problems(): the paths of § 8.2;
- install_plan(): where a manifest writes, by the profile's roots (Annex A):
  the paths a client writes without asking, and those it shows the user
  first; a manifest with a path outside every root is refused whole;
- manifest_sha256() and signed_message(): the canonical bytes of § 8.2 and
  § 8.4;
- ed25519_verify(): RFC 8032's verification, in pure Python (slow, but a
  check per homebrew);
- key_change(): the pinning rule of § 8.4;
- kind_of(), arch_ok(): an entry's kind (an unknown one is an app) and
  whether a package's arch runs here (§ 8.1, § 8.2);
- port_problems(): a port's object as a server must serve it (its data_root
  under the profile's areas, its requires_data relative to it, never in the
  package), and launch_check(): what a client checks of that data before it
  starts the port, alternatives (one_of) and accepted hashes included
  (§ 8.1);
- requires_problems() and offer(): the shapes of an entry's requirements,
  and whether a device offers its package, with a warning, or refuses it
  (§ 8.7);
- signed requests (§ 5.4): ed25519_keypair() and ed25519_sign() (RFC 8032,
  in pure Python), key_thumbprint(), signature_base() and sign(), which
  give a request its Content-Digest, Signature-Input and Signature;
- rating caps (§ 5.6): rating_age() and above_cap(), what a server hides;
- a message (§ 5.9): message_shown(), what a client shows of it, plain_rich(), link_host() and
  message_image_problem();
- a server's icon (§ 4.2): icon_problem(), what a client checks before it
  decodes it;
- grants (§ 19.3): grant_payload() and read_grant(), what a peer checks
  before it serves a file, and mirror_ok(), the mirrors a client may read
  (§ 19.2);
- the sources of a grant (§ 19.7): usable_sources(), those a client may try;
  choose_source(), the one a client that measures reads;
  source_trusted(), whether it sends one the grant; after_source(), what it
  does of an answer;
- sync (§ 20.4): sync_time() and sync_wins(), the merge rule, and canonical(),
  the canonical JSON of § 2.3 (RFC 8785);
- differential updates (§ 22): cdc_cut(), lantern-cdc-1's chunks, and
  fixed_cut(), lantern-fixed-1's; checked_chunks(), a file as it comes
  (§ 22.5);
  chunk_index(), a file's index; read_chunk_index(), what a client checks of
  one before it uses it; delta_plan() and assemble(), a file put together
  from the chunks of what the client holds and ranges of the file, checked
  chunk by chunk, then whole;
- one file from several servers (§ 22.6): same_file(), shared_index(), which
  servers it may be read from at once and by which index, take_shared(), the
  file read from them, tells_of_others(), what a request must not carry,
  servers_to_ask(), each server's own limits, and may_finish(), the end of an
  installation (§ 22.5);
- telemetry (§ 5.10): telemetry_plan(), what a client asks its user and what it
  may send, and minutes_played(), which tells 0 from what is not known;
- what slows a download: read_pace(), what a server says of itself (§ 6.7);
  slowed_by(), a download's cause, and transfer_groups(), what the section
  `transfers` of telemetry says of many (§ 5.10);
- a server's maintenance (§ 4.4): read_maintenance(), what a client reads of it, and
  may_ask(), whether it may call a family for now;
- the line for files (§ 25): read_queue(), what a client reads of its place, and
  may_take(), whether it may ask for a file's bytes again;
- going on while the server is away (§ 27): files_root(), file_proof(), permit_problem(),
  permit_headers(), withdrawn_ok(), vouched_for(), without_server() and after_holder();
- static libraries (§ 21.3): find_library(), the server or the static
  library an address names;
- version codes (Annex A): version_code() and version_name() per profile;
- packages a device cannot use (§ 6.1): install_decision(), the format and
  `requires` tokens a client knows and meets, and included(), the update an
  installed app already contains; prefer_variant(), Annex B.15's choice;
- the console a package is made for (§ 6.1, § 8.2, Annex A.1):
  program_console(), what a Switch program states; consoles_of() and
  console_check(), what a client says before a download and after it;
  pick_for_console(), the package of a homebrew a console takes;
- packages placed for a launcher (Annex A.1): launcher_placeable() and launcher_files();
- placed packages (Annex A.1): nup_files(), where a client writes a `nup` and in
  which parts.

The roots are those of the Switch's profile, and of the draft Linux one
(Annex A.6). A client installs nothing of a platform it has no profile for
(§ 4.3).
"""
import base64
import hashlib
import json
import re
import struct
import unicodedata
from datetime import date, datetime

# Annex A: the roots a homebrew may write to, "{id}" its id, and the areas a
# port's data_root may lie in (the user approves that folder once).
ROOTS = {
    "switch": {"free": ("/switch/{id}/", "/config/{id}/"), "consent": ("/atmosphere/", "/switch/.overlays/"),
               "areas": ("/switch/", "/config/")},
    # "/" is the folder the client chose (a handheld's ports folder, $XDG_DATA_HOME on a computer).
    "linux": {"free": ("/{id}/",), "consent": ("/",), "areas": ("/",)},
}
# A package's arch: a list of these names, or later ones of the same form,
# which a client never takes for its own; a profile of one architecture has
# none (Annex A).
ARCH_NAMES = ("aarch64", "armhf", "x86", "x86_64", "riscv64")
ARCH = re.compile(r"^[a-z0-9_]{1,32}$")
ONE_ARCH = ("switch", "3ds", "vita", "ps4")
CONSOLES = {"switch": ("switch1", "switch2")}   # the profiles that name several consoles (Annex A)
CONSOLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
CONSOLES_LIMIT = 8          # a package's consoles, a homebrew's console_packages (§ 13)
PROGRAM_HEAD = 0x1000       # how much of an .nro or an .ovl says its console (Annex A.1)
GENRES = ("action", "adventure", "rpg", "strategy", "simulation", "sports", "racing", "puzzle", "platformer",
          "shooter", "fighting", "music", "party", "education", "other")
TAGS_LIMIT = 32
# Requirements (SPEC.md § 8.7): requires.min's keys this client reads, and requires.gpu's names.
DOTTED_KEYS = ("glibc", "firmware", "atmosphere", "luma", "goldhen", "sdk")
GPU = ("gles2", "gles3", "gl", "vulkan")
REQUIRES_KEYS = ("text", "min", "gpu", "homebrew")
DOTTED = re.compile(r"^[0-9]+(\.[0-9]+){0,3}$")
SCREEN = re.compile(r"^([1-9][0-9]{0,5})x([1-9][0-9]{0,5})$")
ASSETS = ("included", "demo_included", "free_external", "user_owned")
DATA_LIMIT, ACCEPT_LIMIT, PACKAGES_LIMIT = 256, 32, 16     # SPEC.md § 13
HASH_FORMS = {"sha256": 64, "sha1": 40, "md5": 32}
KINDS = ("app", "game", "port", "emulator", "tool", "overlay", "sysmodule", "theme")
MANIFEST_LIMIT = 4096


class Refused(Exception):
    """A homebrew a client must not install; its message says why."""



def fold(text):
    """Text as SPEC.md § 2.3 compares names and paths: Unicode's canonical caseless match (NFD, default case
    folding, NFD)."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", text).casefold())

def path_problem(path):
    """Why `path` breaks SPEC.md § 8.2, or None."""
    if not isinstance(path, str):
        return "not a string"
    if not path.startswith("/"):
        return f"{path!r} is not absolute"
    if len(path.encode()) > 1024:
        return f"{path[:40]!r}…: above 1024 bytes"
    for part in path[1:].split("/"):
        if part in ("", ".", ".."):
            return f"{path!r} has an empty, . or .. part"
        if len(part.encode()) > 255:
            return f"{path!r} has a part above 255 bytes"
        if any(c in '\\:"' or ord(c) < 32 or ord(c) == 127 for c in part):
            return f"{path!r} has a \\, :, \" or control character"
    return None


def manifest_problems(manifest):
    """Every way `manifest` breaks SPEC.md § 8.2."""
    if not isinstance(manifest, list):
        return ["the manifest is not a list"]
    out = []
    if len(manifest) > MANIFEST_LIMIT:
        out.append(f"{len(manifest)} files, above {MANIFEST_LIMIT}")
    seen = set()
    for entry in manifest:
        if not isinstance(entry, dict):
            out.append("an entry is not an object")
            continue
        problem = path_problem(entry.get("path"))
        if problem:
            out.append(problem)
            continue
        folded = fold(entry["path"])
        if folded in seen:
            out.append(f"{entry['path']!r} twice, when case is ignored")
        seen.add(folded)
        if not isinstance(entry.get("size"), int) or not isinstance(entry.get("sha256"), str):
            out.append(f"{entry['path']!r} without its size and sha256")
    return out


def manifest_of(package):
    """A package's manifest: its own, a single file's, or none (the system's installer installs it)."""
    if "manifest" in package:
        return package["manifest"]
    if "path" in package:
        return [{"path": package["path"], "size": package["size"], "sha256": package["sha256"]}]
    return []


def install_plan(entry):
    """{"free": [...], "consent": [...]}: the paths a client writes without
    asking, and those it shows the user and writes only once they agree.
    Refused when the platform has no profile, or a path breaks § 8.2 or lies
    outside every root."""
    platform, hid = entry.get("platform"), entry.get("id")
    roots = ROOTS.get(platform)
    if roots is None:
        raise Refused(f"no profile for {platform!r}: nothing of it is installed")
    manifest = manifest_of(entry.get("package", {}))
    problems = manifest_problems(manifest)
    if problems:
        raise Refused("; ".join(problems[:3]))
    free = [r.format(id=hid) for r in roots["free"]]
    consent = [r.format(id=hid) for r in roots["consent"]]
    plan = {"free": [], "consent": []}
    for e in manifest:
        if any(e["path"].startswith(r) for r in free):
            plan["free"].append(e["path"])
        elif any(e["path"].startswith(r) for r in consent):
            plan["consent"].append(e["path"])
        else:
            raise Refused(f"{e['path']!r} is outside {platform}'s roots")
    return plan


def manifest_sha256(manifest):
    """The SHA-256 of the manifest's canonical form (SPEC.md § 8.2)."""
    entries = sorted(manifest, key=lambda e: e["path"].encode())
    canonical = "[" + ",".join('{"path":%s,"sha256":"%s","size":%d}' % (  # noqa: UP031 - the canonical bytes, spelled out
        json.dumps(e["path"], ensure_ascii=False), e["sha256"], e["size"]) for e in entries) + "]"
    return hashlib.sha256(canonical.encode()).hexdigest()


def signed_message(entry):
    """The bytes an author signs (SPEC.md § 8.4)."""
    p = entry["package"]
    return ('{"build":%d,"id":"%s","manifest_sha256":"%s","platform":"%s","purpose":"lantern-homebrew-1",'  # noqa: UP031 - the canonical bytes, spelled out
            '"sha256":"%s"}' % (entry["build"], entry["id"], p["manifest_sha256"], entry["platform"],
                                p["sha256"])).encode()


def verify_signature(entry):
    """True or False for a signed entry, None for an unsigned one."""
    sig = entry.get("signature")
    if sig is None:
        return None
    try:
        public, value = base64.b64decode(sig["public_key"], validate=True), base64.b64decode(sig["value"], validate=True)
    except (KeyError, TypeError, ValueError):
        return False
    return sig.get("alg") == "ed25519" and ed25519_verify(public, signed_message(entry), value)


def key_fingerprint(public_b64):
    """A key's short fingerprint, for people (SPEC.md § 8.4, in the form of § 5.3)."""
    digest = hashlib.sha256(base64.b64decode(public_b64)).hexdigest()
    return " ".join(digest[i:i + 4].upper() for i in range(0, 16, 4))


def key_change(pinned, entry):
    """SPEC.md § 8.4: "pin" on a first install (pinned is None), "same", or
    "changed": another key, or none after one; installed only if the user
    explicitly accepts it. `pinned` is "" for an id first installed unsigned."""
    offered = (entry.get("signature") or {}).get("public_key", "")
    if pinned is None:
        return "pin"
    return "same" if offered == pinned else "changed"


# Ed25519 verification (RFC 8032, § 5.1.7), after its reference code.

_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _x(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    if x2 % _P == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _I % _P
    if (x * x - x2) % _P:
        return None
    return _P - x if (x & 1) != sign else x


def _add(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    A, B = (y1 - x1) * (y2 - x2) % _P, (y1 + x1) * (y2 + x2) % _P
    C, D = 2 * t1 * t2 * _D % _P, 2 * z1 * z2 % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return E * F % _P, G * H % _P, F * G % _P, E * H % _P


def _mul(s, point):
    q = (0, 1, 1, 0)
    while s:
        if s & 1:
            q = _add(q, point)
        point, s = _add(point, point), s >> 1
    return q


def _point(raw):
    y = int.from_bytes(raw, "little")
    x = _x(y & ((1 << 255) - 1), y >> 255)
    return None if x is None else (x, y & ((1 << 255) - 1), 1, x * (y & ((1 << 255) - 1)) % _P)


def small_order(point):
    """Whether [8]P is the identity: one of the 8 points of small order."""
    q = _mul(8, point)
    return q[0] % _P == 0 and (q[1] - q[2]) % _P == 0


_GY = 4 * pow(5, _P - 2, _P) % _P
_G = (_x(_GY, 0), _GY, 1, _x(_GY, 0) * _GY % _P)


_TABLE = []         # _TABLE[i][j]: j * 16**i * G, made at the first use


def _base(s):
    """s * G, by windows of 4 bits over a table of G's multiples (the same point as _mul(s, _G), faster)."""
    if not _TABLE:
        point = _G
        for _ in range(64):
            row = [(0, 1, 1, 0), point]
            for _ in range(14):
                row.append(_add(row[-1], point))
            _TABLE.append(row)
            point = _add(row[-1], point)
    q, i = (0, 1, 1, 0), 0
    while s:
        if s & 15:
            q = _add(q, _TABLE[i][s & 15])
        s, i = s >> 4, i + 1
    return q


def ed25519_verify(public, message, signature):
    """Whether `signature` (64 bytes) is `public`'s (32 bytes) over `message`."""
    if len(public) != 32 or len(signature) != 64:
        return False
    a, r = _point(public), _point(signature[:32])
    s = int.from_bytes(signature[32:], "little")
    # A key or an R of small order, or not canonically encoded, is refused before the equation (SPEC.md
    # § 8.4): with S = 0 they satisfy it for about one message in 8.
    if a is None or r is None or s >= _L or small_order(a) or small_order(r):
        return False
    h = int.from_bytes(hashlib.sha512(signature[:32] + public + message).digest(), "little") % _L
    left, right = _base(s), _add(r, _mul(h, a))
    return (left[0] * right[2] - right[0] * left[2]) % _P == 0 and (left[1] * right[2] - right[1] * left[2]) % _P == 0


# Kinds, arches and ports (SPEC.md § 8.1, § 8.2).

def kind_of(entry):
    """An entry's kind, as a client reads it: one it does not know is an app."""
    kind = entry.get("kind")
    return kind if kind in KINDS else "app"


def arch_ok(package, platform, mine=None):
    """Whether a package may run here: without `mine`, whether its arch is
    well formed for the platform (none on a platform of one architecture, a
    list otherwise); with `mine` (the device's), whether the list holds it,
    or there is none. A client skips the packages that do not fit."""
    arch = package.get("arch")
    if arch is None:
        return True
    if platform in ONE_ARCH or not (isinstance(arch, list) and arch and all(
            isinstance(a, str) and ARCH.match(a) for a in arch)):
        return False
    return mine is None or mine in arch


def pick_package(entry, mine):
    """The package a device of arch `mine` installs (SPEC.md § 8.2): one whose
    arch lists it, or else one without arch; None when none fits."""
    packages = [entry.get("package") or {}] + list(entry.get("packages") or [])
    return next((p for p in packages if mine in (p.get("arch") or ())), None) or \
        next((p for p in packages if "arch" not in p), None)


def assets_of(entry):
    """A port's assets, as a client reads them: an unknown value is user_owned (SPEC.md § 8.6)."""
    assets = (entry.get("port") or {}).get("assets")
    return assets if assets in ASSETS else "user_owned"


def data_files(items):
    """Every file a requires_data names, those of each alternative (one_of) included."""
    for d in items if isinstance(items, list) else []:
        if isinstance(d, dict) and isinstance(d.get("one_of"), list):
            for option in d["one_of"]:
                yield from option if isinstance(option, list) else []
        else:
            yield d


def port_problems(entry):
    """Every way a port's `port` object breaks SPEC.md § 8.1: no original or
    engine, assets not of the list, a data_root outside the profile's areas,
    a data path that is not relative to it (absolute, `..`, a part § 8.2
    refuses), an alternative of one option, or a data file the package
    itself serves (its path in the manifest, or an accepted sha256 that is
    the package's or a manifest file's)."""
    port = entry.get("port")
    if not isinstance(port, dict):
        return ["no port object"]
    out = []
    original, engine = port.get("original"), port.get("engine")
    if not (isinstance(original, dict) and isinstance(original.get("name"), str) and original["name"]):
        out.append("original has no name")
    elif not isinstance(original.get("stores", []), list):
        out.append("original.stores is not a list")
    if not (isinstance(engine, dict) and isinstance(engine.get("name"), str) and engine["name"]):
        out.append("engine has no name")
    if not isinstance(port.get("assets"), str):
        out.append("no assets")
    root = port.get("data_root")
    if not (isinstance(root, str) and root.endswith("/") and path_problem(root[:-1]) is None):
        return out + [f"data_root {root!r} is not a folder's path"]
    areas = (ROOTS.get(entry.get("platform")) or {}).get("areas")
    if areas is not None and not any(root.startswith(a) and root != a for a in areas):
        out.append(f"data_root {root!r} is not under {', '.join(areas)}")
    items = port.get("requires_data", [])
    if not isinstance(items, list):
        return out + ["requires_data is not a list"]
    for d in items:
        if isinstance(d, dict) and "one_of" in d:
            options = d["one_of"]
            if not (isinstance(options, list) and len(options) >= 2 and all(isinstance(o, list) and o for o in options)):
                out.append("one_of has fewer than two alternatives, or an empty one")
    if len(list(data_files(items))) > DATA_LIMIT:
        out.append(f"more than {DATA_LIMIT} data files")
    def paths(files):
        return [f.get("path") for f in files if isinstance(f, dict)]
    single = paths([d for d in items if not (isinstance(d, dict) and "one_of" in d)])
    for group in [single] + [single + paths(o) for d in items if isinstance(d, dict) and isinstance(d.get("one_of"), list)
                             for o in d["one_of"] if isinstance(o, list)]:
        if len(set(map(str, group))) != len(group):
            out.append("a data path twice")
            break
    package = entry.get("package") or {}
    manifest = manifest_of(package) if isinstance(package, dict) else []
    shipped = {m.get("path") for m in manifest if isinstance(m, dict)}
    served = {package.get("sha256")} | {m.get("sha256") for m in manifest if isinstance(m, dict)}
    for f in data_files(items):
        if not isinstance(f, dict):
            out.append("a data file is not an object")
            continue
        path = f.get("path")
        if not isinstance(path, str) or path.startswith("/"):
            out.append(f"data path {path!r} is not relative to data_root")
            continue
        problem = path_problem(root + path)
        if problem:
            out.append(f"data path {path!r}: {problem}")
            continue
        if root + path in shipped:
            out.append(f"data {root + path!r} is in the package: Lantern never serves a port's data")
        if not isinstance(f.get("hint"), str) or not f["hint"]:
            out.append(f"data {path!r}: no hint saying where the user finds it")
        if "optional" in f and not isinstance(f["optional"], bool):
            out.append(f"data {path!r}: optional is not true or false")
        if "size" in f and not (isinstance(f["size"], int) and not isinstance(f["size"], bool) and f["size"] >= 0):
            out.append(f"data {path!r}: size is not an integer")
        accept = f.get("accept", [])
        if not isinstance(accept, list) or len(accept) > ACCEPT_LIMIT:
            out.append(f"data {path!r}: accept is not a list of {ACCEPT_LIMIT} versions at most")
            continue
        for a in accept:
            forms = [k for k in HASH_FORMS if isinstance(a, dict) and k in a]
            if not (isinstance(a, dict) and isinstance(a.get("label"), str) and forms and all(
                    isinstance(a[k], str) and len(a[k]) == HASH_FORMS[k]
                    and all(c in "0123456789abcdef" for c in a[k]) for k in forms)):
                out.append(f"data {path!r}: an accepted version without its label or a hash of a known form")
            elif a.get("sha256") in served:
                out.append(f"data {path!r}: the package serves a file of an accepted hash")
    return out


def file_hashes(data):
    """The hashes a client compares a data file's accepted versions with."""
    return {k: hashlib.new(k, data).hexdigest() for k in HASH_FORMS}


def accepted(f, hashes):
    """Whether a present file (its file_hashes) is one of `f`'s accepted versions; any, without a list."""
    return not f.get("accept") or any(all(a[k] == hashes.get(k) for k in HASH_FORMS if k in a) for a in f["accept"])


def launch_check(entry, present):
    """What a client checks before it starts a port (SPEC.md § 8.1). `present`
    maps a path relative to data_root (exact, case included) to file_hashes()
    of the file there. Returns {"missing", "wrong", "absent_optional",
    "choices"}: the port starts only when missing and wrong are both empty;
    for a one_of group none of whose alternatives is complete and right,
    "missing" names the group's first files, and "choices" every alternative,
    so that the client can guide the user."""
    out = {"missing": [], "wrong": [], "absent_optional": [], "choices": []}

    def check(files, into):
        for f in files:
            if f["path"] not in present:
                (into["absent_optional"] if f.get("optional") else into["missing"]).append(f["path"])
            elif not accepted(f, present[f["path"]]):
                into["wrong"].append(f["path"])

    for d in (entry.get("port") or {}).get("requires_data", []):
        if "one_of" in d:
            tries = []
            for option in d["one_of"]:
                result = {"missing": [], "wrong": [], "absent_optional": []}
                check(option, result)
                tries.append(result)
            if not any(not t["missing"] and not t["wrong"] for t in tries):
                if d.get("optional") and not any(t["wrong"] for t in tries):
                    out["absent_optional"] += [f["path"] for f in d["one_of"][0]]
                    continue
                out["missing"] += tries[0]["missing"] or [f["path"] for f in d["one_of"][0]]
                out["wrong"] += [w for t in tries for w in t["wrong"]]
                out["choices"].append([[f["path"] for f in o] for o in d["one_of"]])
        else:
            check([d], out)
    return out


# Requirements (SPEC.md § 8.7).

def requires_problems(entry):
    """Every way an entry's requires breaks SPEC.md § 8.7's shapes (the keys
    this client knows; the others are a later version's, or a vendor's)."""
    requires = entry.get("requires")
    if requires is None:
        return []
    if not isinstance(requires, dict):
        return ["requires is not an object"]
    out = []
    if not isinstance(requires.get("text"), str) or not requires["text"]:
        out.append("requires has no text")
    low = requires.get("min", {})
    if not isinstance(low, dict):
        out.append("requires.min is not an object")
        low = {}
    for k, v in low.items():
        if k == "ram_mb" and not (isinstance(v, int) and not isinstance(v, bool) and v >= 1):
            out.append(f"requires.min.ram_mb {v!r} is not a positive integer")
        elif k == "screen" and not (isinstance(v, str) and SCREEN.match(v)):
            out.append(f"requires.min.screen {v!r} is not <width>x<height>")
        elif k in DOTTED_KEYS and not (isinstance(v, str) and DOTTED.match(v)):
            out.append(f"requires.min.{k} {v!r} is not a dotted version")
    gpu = requires.get("gpu")
    if gpu is not None and not (isinstance(gpu, list) and gpu and all(isinstance(g, str) and g for g in gpu)):
        out.append("requires.gpu is not a list of names")
    return out


def _dotted(value):
    parts = [int(p) for p in value.split(".")]
    return parts + [0] * (4 - len(parts))


def install_decision(app, formats, satisfies, installed=()):
    """Whether a client installs an app (SPEC.md § 6.1): ("install", []) or ("unavailable", [why…]).
    `formats`: the package formats the client knows; `satisfies`: the `requires` tokens it knows and the device
    provides; `installed`: the apps the device has installed (documents of § 6.1). A format or a token the client
    does not know is refused as one it cannot satisfy (L-6.1-3, L-6.1-4), and so is an update that an installed
    app includes (L-6.1-5)."""
    why = []
    if app.get("format") not in formats:
        why.append(f"format {app.get('format')!r}")
    why += [f"requires {t!r}" for t in app.get("requires") or [] if t not in satisfies]
    if included(app, installed):
        why.append("already included by an installed app")
    return ("unavailable", why) if why else ("install", [])


def system_version_name(value):
    """The dotted system version of a Switch `RequiredSystemVersion` (SPEC.md Annex A.1), or None for a number below
    65536 (a release step alone) or that is not 32 bits: major in bits 26-31, minor in 20-25, micro in 16-19; the
    low 16 bits are not the version."""
    if not isinstance(value, int) or isinstance(value, bool) or not 1 << 16 <= value < 1 << 32:
        return None
    return f"{value >> 26}.{(value >> 20) & 0x3F}.{(value >> 16) & 0xF}"


def packages_of(entry):
    """Every package of a homebrew (SPEC.md § 8.2): `package`, those of other architectures, those of other consoles."""
    return [entry["package"], *(entry.get("packages") or []), *(entry.get("console_packages") or [])]


def program_console(head):
    """The console a Switch program states it was built for (Annex A.1), from its first PROGRAM_HEAD bytes: "switch1"
    or "switch2", or None when it states none: most first-Switch programs, and the oldest Switch 2 ones."""
    if len(head) < 0x80 or head[0x10:0x14] != b"NRO0":
        return None
    at = struct.unpack_from("<I", head, 4)[0]
    if head[at:at + 4] != b"MOD0":
        return None
    for at in range(at + 0x1C, at + 0x1C + 8 * 0x0C, 0x0C):
        record = head[at:at + 0x0C]
        if len(record) == 0x0C and record[:4] == b"OUN0":
            return {1: "switch1", 2: "switch2"}.get(struct.unpack_from("<I", record, 4)[0])
        if record[:3] != b"LNY":
            return None
    return None


def consoles_of(package):
    """The consoles an app or a homebrew's package gives (§ 6.1), or None when it gives none a client can read."""
    named = package.get("consoles")
    if isinstance(named, list) and 1 <= len(named) <= CONSOLES_LIMIT and all(
            isinstance(c, str) and CONSOLE.match(c) for c in named):
        return named
    return None


def console_check(package, mine, stated=None):
    """What a client on the console `mine` (None: it cannot tell) says of a package: "unsaid" (nothing to say),
    "listed" (made for this console) or "other" (made for another one: said before the download, or before the
    installation once the file is read; L-6.1-12 to L-6.1-15). `stated`: what the file received states, which holds
    over the field."""
    named = [stated] if stated else consoles_of(package)
    if mine is None or named is None:
        return "unsaid"
    return "listed" if mine in named else "other"


def pick_for_console(entry, mine):
    """The package of a homebrew a client on the console `mine` takes (§ 8.2, L-8.2-13): the one that lists it, else
    `package`."""
    packages = [entry["package"], *(entry.get("console_packages") or [])]
    return next((p for p in packages if mine is not None and mine in (consoles_of(p) or ())), packages[0])


def system_check(app, device):
    """What a client does with an app's `min_system` (SPEC.md § 6.1) on a device whose system version is `device`
    (a dotted version, or None when the client cannot read it): ("ok" | "warn" | "refusable", text). "warn" and
    "refusable" are both told to the user before the download (L-6.1-8); only an exact version may be refused
    (L-6.1-9), and a floor never is."""
    low = app.get("min_system")
    if not isinstance(low, dict) or not isinstance(low.get("version"), str) or not DOTTED.match(low["version"]) \
            or not isinstance(low.get("exact"), bool):
        return "ok", ""
    if not (isinstance(device, str) and DOTTED.match(device)) or _dotted(device) >= _dotted(low["version"]):
        return "ok", ""
    text = f"system {low['version']} or later; this device has {device}"
    return ("refusable" if low["exact"] else "warn"), text


def included(app, installed):
    """Whether an app of type `update` is one that an installed app `includes` at its version or above (L-6.1-5)."""
    if app.get("type") != "update":
        return False
    return any(i.get("app_id") == app.get("app_id") and isinstance(i.get("version_code"), int)
               and i["version_code"] >= app["version_code"]
               for a in installed for i in a.get("includes") or [])


NUP_FORBIDDEN = re.compile(r'[/\\:"*?<>|\x00-\x1f\x7f]')
NUP_PART = 4294967295       # a file on FAT32 holds 4 GiB - 1 bytes at most


def _folder_parts(base, size):
    count = (size + NUP_PART - 1) // NUP_PART
    return [{"path": f"{base}/{n:02d}", "size": min(NUP_PART, size - n * NUP_PART)} for n in range(count)]


def nup_files(title, app_id, version_code, size, fat32, as_folder=False):
    """Where a client writes a `nup` (SPEC.md Annex A.1, L-A.1-2, L-A.1-4): [{"path", "size"}], one file, or
    on FAT32 parts of NUP_PART bytes at most, `.001`, `.002`… in order. The file is written as `….part` first
    (L-A.1-3), which is not in this list. With `as_folder`, the parts are `00`, `01`… in a folder of that name,
    for a launcher that reads no `.001`."""
    suffix = f" [{app_id}][v{version_code}].nup"
    split = fat32 and size > NUP_PART
    budget = 255 - len(suffix.encode()) - (len(".part") if split and as_folder else 4 if split else 0)
    name = NUP_FORBIDDEN.sub("", title).strip(" .")
    while len(name.encode()) > budget:
        name = name[:-1]
    name = name.rstrip(" .") or "game"
    base = f"/Games/{name}{suffix}"
    if not fat32 or size <= NUP_PART:
        return [{"path": base, "size": size}]
    if as_folder:
        return _folder_parts(base, size)
    parts, left, n = [], size, 1
    while left > 0:
        take = min(left, NUP_PART)
        parts.append({"path": f"{base}.{n:03d}", "size": take})
        left, n = left - take, n + 1
    return parts


LAUNCHER_FORMATS = ("nsp", "nsz", "xci", "xcz")


def launcher_placeable(app, can_install):
    """Whether a client may place an app for a launcher instead of installing it (SPEC.md Annex A.1, L-A.1-7)."""
    return (not can_install and app["format"] in LAUNCHER_FORMATS and not app.get("requires")
            and app["app_id"].startswith("01") and "switch1" in (app.get("consoles") or ["switch1"]))


def launcher_files(folder, title, app_id, version_code, fmt, size, fat32, as_folder=False):
    """Where a client places a package for a launcher (SPEC.md Annex A.1, L-A.1-8 to L-A.1-11): [{"path", "size"}],
    one file, or on FAT32 above NUP_PART the parts, `.001`, `.002`… or, with `as_folder`, `00`, `01`… in a folder of
    that name, whichever the launcher reads. `title` is the base game's. What is written keeps `.part` until the
    whole is checked, which these paths do not show."""
    suffix = f" [{app_id}][v{version_code}].{fmt}"
    split = fat32 and size > NUP_PART
    extra = len(".part") + (len(".001") if split and not as_folder else 0)
    name = NUP_FORBIDDEN.sub("", title).strip(" .")
    while len(name.encode()) > 255 - len(suffix.encode()) - extra:
        name = name[:-1]
    name = name.rstrip(" .") or "game"
    base = f"{folder.rstrip('/')}/{name}{suffix}"
    if not split:
        return [{"path": base, "size": size}]
    if as_folder:
        return _folder_parts(base, size)
    count = (size + NUP_PART - 1) // NUP_PART
    return [{"path": f"{base}.{n + 1:03d}", "size": min(NUP_PART, size - n * NUP_PART)} for n in range(count)]


def prefer_variant(variants, console=None):
    """The variant a client on `console` installs by default among apps that share an app_id and a version_code
    (Annex B.15): made for it, then not said, then for another; the fewest `requires`, then the smallest `size`,
    then the smaller `id` so that two clients agree."""
    order = ("listed", "unsaid", "other")
    return min(variants, key=lambda a: (order.index(console_check(a, console)), len(a.get("requires") or []),
                                        a["size"], a["id"]))


def offer(entry, device):
    """Whether a client offers an entry's package on `device` (SPEC.md § 8.7):
    ("offer", []), ("warn", [conditions it cannot read]) or ("refuse",
    [conditions that fail, and why]). `device` says what the client knows of
    itself, each key absent when it does not know: {"glibc": "2.31",
    "ram_mb": 1024, "screen": "1280x720", "gpu": ["gles2", "gles3"], and the
    profile's keys, such as "firmware": "18.0.0"}. A refusal wins over a
    warning; requires.homebrew is not a condition (the client installs it
    first)."""
    requires = entry.get("requires") or {}
    if not isinstance(requires, dict):
        return "warn", ["requires is not an object"]
    fails, unknown = [], []
    low = requires.get("min") if isinstance(requires.get("min"), dict) else {}
    if "min" in requires and not isinstance(requires["min"], dict):
        unknown.append("min")
    for k, v in low.items():
        mine = device.get(k)
        if k == "ram_mb" and isinstance(v, int) and not isinstance(v, bool):
            if not isinstance(mine, int):
                unknown.append(f"ram_mb {v} (this device's memory is unknown)")
            elif mine < v:
                fails.append(f"ram_mb: {v} MiB or more; this device has {mine}")
        elif k == "screen" and isinstance(v, str) and SCREEN.match(v):
            want = tuple(map(int, SCREEN.match(v).groups()))
            have = SCREEN.match(mine) if isinstance(mine, str) else None
            if have is None:
                unknown.append(f"screen {v} (this device's screen is unknown)")
            elif any(h < w for h, w in zip(map(int, have.groups()), want)):
                fails.append(f"screen: {v} or larger; this device's is {mine}")
        elif k in DOTTED_KEYS and isinstance(v, str) and DOTTED.match(v):
            if not (isinstance(mine, str) and DOTTED.match(mine)):
                unknown.append(f"{k} {v} (this device's is unknown)")
            elif _dotted(mine) < _dotted(v):
                fails.append(f"{k}: {v} or later; this device has {mine}")
        else:
            unknown.append(f"min.{k} {v!r}")
    if "gpu" in requires:
        gpu = requires["gpu"] if isinstance(requires["gpu"], list) else []
        known = [g for g in gpu if g in GPU]
        mine = device.get("gpu")
        if not isinstance(mine, list):
            unknown.append("gpu " + ", ".join(map(str, gpu)) + " (this device's graphics are unknown)")
        elif not any(g in mine for g in known):
            if known and len(known) == len(gpu):
                fails.append("gpu: one of " + ", ".join(gpu) + "; this device has " + (", ".join(mine) or "none"))
            else:
                unknown.append("gpu " + ", ".join(str(g) for g in gpu if g not in GPU))
    for k in requires:
        if k not in REQUIRES_KEYS and not (isinstance(k, str) and k.startswith("x-")):
            unknown.append(k)
    if fails:
        return "refuse", fails
    return ("warn", unknown) if unknown else ("offer", [])


# Ed25519 signing (RFC 8032, § 5.1.5 and 5.1.6), for a client's device key
# (SPEC.md § 5.4). Pure Python: slow, but a request needs one signature.
# Not constant-time: a library on a device uses its platform's, or
# Monocypher's; this one is for the suite, the tests and the vectors.

def _encode(point):
    x, y, z, _ = point
    zi = pow(z, _P - 2, _P)
    x, y = x * zi % _P, y * zi % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _secret(seed):
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def ed25519_public(seed):
    """The 32-byte public key of a 32-byte seed (the private key)."""
    return _encode(_base(_secret(seed)[0]))


def ed25519_sign(seed, message):
    """The 64-byte Ed25519 signature of `message` by the key of `seed`."""
    a, prefix = _secret(seed)
    public = _encode(_base(a))
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(), "little") % _L
    big_r = _encode(_base(r))
    k = int.from_bytes(hashlib.sha512(big_r + public + message).digest(), "little") % _L
    return big_r + ((r + k * a) % _L).to_bytes(32, "little")


def ed25519_keypair():
    """(seed, public key): a new device key, from the system's randomness."""
    import secrets
    seed = secrets.token_bytes(32)
    return seed, ed25519_public(seed)


# Signed requests (SPEC.md § 5.4, RFC 9421).

LABEL = "lantern"


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def key_thumbprint(public):
    """keyid: the base64url, without padding, of the SHA-256 of the key's 32 bytes."""
    return b64url(hashlib.sha256(public).digest())


def content_digest(body):
    """Content-Digest (RFC 9530) of a request's body, sha-256."""
    return "sha-256=:" + base64.b64encode(hashlib.sha256(body).digest()).decode() + ":"


def target_uri(scheme, host, port, path_and_query):
    """@target-uri (RFC 9421 § 2.2.2) as SPEC.md § 5.4 gives it: the host in
    lower case, its port only when not the scheme's default, the path and
    query as sent."""
    default = {"https": 443, "http": 80}[scheme]
    authority = host.lower() + ("" if port in (None, default) else f":{port}")
    return f"{scheme}://{authority}{path_and_query}"


def signature_params(components, created, nonce, keyid):
    """The value of Signature-Input's lantern member, which is also @signature-params."""
    inner = " ".join(f'"{c}"' for c in components)
    return f'({inner});created={created};nonce="{nonce}";keyid="{keyid}";alg="ed25519"'


def signature_base(method, uri, authorization, digest, created, nonce, keyid, named=()):
    """(the signature base, the Signature-Input's lantern member) of a request
    (SPEC.md § 5.4). `authorization` None for a pairing's poll; `digest` the
    request's Content-Digest, None without a body; `named`: other headers it covers, [(name, value)] (§ 27.4)."""
    components, lines = ["@method", "@target-uri"], [f'"@method": {method.upper()}', f'"@target-uri": {uri}']
    for name, value in named:
        components.append(name)
        lines.append(f'"{name}": {value}')
    if authorization is not None:
        components.append("authorization")
        lines.append(f'"authorization": {authorization}')
    if digest is not None:
        components.append("content-digest")
        lines.append(f'"content-digest": {digest}')
    params = signature_params(components, created, nonce, keyid)
    lines.append(f'"@signature-params": {params}')
    return "\n".join(lines), params


def new_nonce():
    import secrets
    return b64url(secrets.token_bytes(16))


def sign(seed, method, uri, authorization=None, body=b"", created=None, nonce=None, named=()):
    """The headers a signed request adds (SPEC.md § 5.4): Content-Digest when
    it has a body, Signature-Input and Signature."""
    import time
    created = int(time.time()) if created is None else created
    nonce = new_nonce() if nonce is None else nonce
    digest = content_digest(body) if body else None
    base, params = signature_base(method, uri, authorization, digest, created, nonce,
                                  key_thumbprint(ed25519_public(seed)), named)
    value = base64.b64encode(ed25519_sign(seed, base.encode())).decode()
    headers = {"Signature-Input": f"{LABEL}={params}", "Signature": f"{LABEL}=:{value}:"}
    if digest:
        headers["Content-Digest"] = digest
    return headers


# A server's icon (SPEC.md § 4.2).

ICON_LIMIT = 256 * 1024
ICON_SIDES = (64, 512)


def icon_shape(data):
    """(type, width, height, animated) of an image, read from its first bytes and headers without decoding it;
    None when it is neither a PNG nor a JPEG."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[8:16] == b"\0\0\0\rIHDR":
        at, animated = 8, False
        while data[at + 4:at + 8] not in (b"", b"IDAT", b"IEND"):    # an APNG's acTL comes before its pixels
            animated = animated or data[at + 4:at + 8] == b"acTL"
            at += 12 + int.from_bytes(data[at:at + 4], "big")
        return "image/png", int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big"), animated
    if data[:3] == b"\xff\xd8\xff":
        at = 2
        while at + 9 <= len(data) and data[at] == 0xFF:
            if data[at + 1] == 0xFF:                    # a fill byte
                at += 1
                continue
            if 0xC0 <= data[at + 1] <= 0xCF and data[at + 1] not in (0xC4, 0xC8, 0xCC):    # the frame's header
                return ("image/jpeg", int.from_bytes(data[at + 7:at + 9], "big"),
                        int.from_bytes(data[at + 5:at + 7], "big"), False)
            at += 2 + int.from_bytes(data[at + 2:at + 4], "big")
    return None


def picture_problem(data, said, limit):
    """What is wrong with the bytes `data` of an image that a document describes, its dimensions apart: "size",
    "sha256", "type" or "animated"; and its (width, height) when nothing is."""
    if len(data) != said["size"] or len(data) > limit:
        return "size", None
    if hashlib.sha256(data).hexdigest() != said["sha256"]:
        return "sha256", None
    shape = icon_shape(data)
    if shape is None or shape[0] != said["type"]:
        return "type", None
    if shape[3]:
        return "animated", None
    return None, shape[1:3]


def icon_problem(data, icon):
    """What is wrong with the bytes `data` of a server's `icon` (about.icon, § 4.2): "size", "sha256", "type",
    "animated" or "dimensions"; None when a client may decode and show it. A client reads icon["size"] bytes and
    one more at most, 256 KiB at most: a longer answer has the wrong size already."""
    problem, size = picture_problem(data, icon, ICON_LIMIT)
    if problem is None and (not size[0] == size[1] == icon["width"] or not ICON_SIDES[0] <= size[0] <= ICON_SIDES[1]):
        return "dimensions"
    return problem


# A message (SPEC.md § 5.9).

MESSAGE_IMAGE_LIMIT = 512 * 1024
MESSAGE_IMAGE_SIDES = ((64, 1280), (64, 720))
MESSAGE_DISPLAYS = ("list", "brief", "banner", "poster")        # from the least to the most
MESSAGE_SCREENS = ("updates", "downloads", "requests", "account", "telemetry")
LINK = re.compile(r"https://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*|\[[0-9A-Fa-f:.]+\])(:[0-9]{1,5})?(?:[/?#][!-\[\]-~]*)?")


def message_image_problem(data, image):
    """What is wrong with the bytes `data` of a message's `image` (L-5.9-38), in icon_problem()'s words and order; None
    when a client may decode and show it."""
    problem, size = picture_problem(data, image, MESSAGE_IMAGE_LIMIT)
    if problem is None and (size != (image["width"], image["height"]) or not all(
            low <= side <= high for side, (low, high) in zip(size, MESSAGE_IMAGE_SIDES))):
        return "dimensions"
    return problem


def plain_rich(rich):
    """The plain text of a message's blocks (L-5.9-34); None when one is of a kind this client does not know, and
    body is shown in place of them all (L-5.9-35)."""
    def text(holder):
        return "".join(run["text"] for run in holder["runs"])
    out = []
    for block in rich:
        if block["kind"] in ("heading", "paragraph"):
            out.append(text(block))
        elif block["kind"] == "list":
            out.append("\n".join("- " + text(item) for item in block["items"]))
        else:
            return None
    return "\n\n".join(out)


def link_host(url):
    """The host of a message's link, as it is shown beside it (L-5.9-44), its port with it when it has one; None when a
    client shows no button for it (L-5.9-45)."""
    m = LINK.fullmatch(url) if isinstance(url, str) and len(url) <= 512 else None
    return m and m[1].lower() + (m[2] or "")


def message_shown(message, client):
    """What a client shows of a message of the server. `client`: {"actions": the kinds of buttons it has, "screens":
    those it has, "most": the most its user lets this server show, "opening": whether the app is opening, "playing":
    whether a game runs}. → {"level", "badge": whether it counts, "display", "text": "rich" or "body", "actions": the
    places of the buttons shown, "stop": whether it leads to stopping the choice by telemetry (L-5.9-50)}."""
    level = message.get("level") if message.get("level") in ("quiet", "important") else "info"
    unread = not message.get("read", False)
    rank = MESSAGE_DISPLAYS.index
    asked = message.get("display") if message.get("display") in MESSAGE_DISPLAYS else "brief"
    display = "list" if level == "quiet" or not unread or client["playing"] else min(asked, client["most"], key=rank)
    if display == "poster" and not client["opening"]:       # as the app opens only (§ 5.9)
        display = "banner"
    if rank(display) > rank("brief") and "expires" not in message:
        display = "brief"

    def usable(action):
        kind = action["kind"]
        if kind not in client["actions"]:
            return False
        if kind == "open_screen":
            return action["screen"] in MESSAGE_SCREENS and action["screen"] in client["screens"]
        return kind != "link" or link_host(action["url"]) is not None
    return {"level": level, "badge": unread and level != "quiet", "display": display,
            "text": "rich" if "rich" in message and plain_rich(message["rich"]) is not None else "body",
            "actions": [n for n, a in enumerate(message.get("actions", [])) if usable(a)],
            "stop": message.get("targeted") is True}


# Grants and mirrors (SPEC.md § 19).

PRIVATE_NETS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7", "fe80::/10")
LOOPBACK_NETS = ("127.0.0.0/8", "::1/128")     # plain HTTP for testing (SPEC.md § 2, § 19.2)
LINK_NETS = ("169.254.0.0/16",)                # a link between two devices: HTTPS alone (SPEC.md § 19.8)


def peer_address(address):
    """Where a peer's address stands (SPEC.md § 19.2, § 19.8): "loopback", "private", "link" (a link between two
    devices) or "elsewhere"; None when it is no address."""
    import ipaddress
    try:
        ip = ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return None
    for kind, nets in (("loopback", LOOPBACK_NETS), ("private", PRIVATE_NETS), ("link", LINK_NETS)):
        if any(ip.version == ipaddress.ip_network(n).version and ip in ipaddress.ip_network(n) for n in nets):
            return kind
    return "elsewhere"


# A local network address (SPEC.md § 2.6).
LOCAL_NETS = ("127.0.0.0/8", "::1/128", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fc00::/7",
              "fe80::/10")


def local_address(address):
    """Whether `address` is a local network address (SPEC.md § 2.6); None when it is no address."""
    import ipaddress
    try:
        ip = ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return None
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return any(ip.version == ipaddress.ip_network(n).version and ip in ipaddress.ip_network(n) for n in LOCAL_NETS)


def plain_server(address, source, chosen, signatures):
    """What a client does before it speaks plain HTTP to a server (SPEC.md § 2.6): "refuse", "ask" the person after the
    warning, or "connect". `address`: what it connects to; `source`: who gave the server's address ("typed",
    "discovery", "invitation", "companion", "document", "redirect"); `chosen`: what the person chose for this host and
    port (None, "once", "kept", or "other": a choice kept for another host or port); `signatures`: the handshake's."""
    if not local_address(address) or source != "typed" or not signatures:
        return "refuse"
    return "connect" if chosen in ("once", "kept") else "ask"


def peer_over_link(address, tls):
    """What a client does of a peer at `address` before § 19.6's states (SPEC.md § 19.8): "refuse", with no question and
    no pin kept, one that answers plain HTTP on a link between two devices; "states" otherwise, § 19.6 or § 27.5 as they
    are. A `plain` pin changes nothing to it: none is used there, and none is kept."""
    return "refuse" if peer_address(address) == "link" and not tls else "states"


def grant_payload(uid, sha256, size, exp):
    """A grant's payload (SPEC.md § 19.3): these keys in this order, no space."""
    return (f'{{"exp":{exp},"purpose":"lantern-grant-1","sha256":"{sha256}","size":{size},"uid":"{uid}"}}').encode()


PEER_STATES_THAT_ASK = ("unpinnable", "changed", "downgraded", "unprotected")


def peer_state(pin, tls, announced, presented):
    """The state of a peer's connection (SPEC.md § 19.6). `pin` is None, {"mode": "plain"} or {"mode": "tls",
    "spki": hex}; `tls` whether the peer answers HTTPS; `announced` the `spki` of its reply (or None);
    `presented` the fingerprint of the certificate of the connection (None over plain HTTP)."""
    if not tls:
        if pin is None:
            return "unprotected"
        return "known" if pin["mode"] == "plain" else "downgraded"
    if pin is not None and pin["mode"] == "tls":
        if presented != pin["spki"] or announced not in (None, pin["spki"]):
            return "changed"
        return "known"
    if announced is None or presented != announced:
        return "unpinnable"
    return "first sight"


_UID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def peer_uid(txt_uid, reply_uid=None):
    """The `uid` of a peer found by DNS-SD (SPEC.md § 19.5): the TXT key `uid`, or that of a reply from the same
    address, never the instance name. None when there is none, it is not a UUID of § 4.2's form, or the two
    differ: the peer cannot be identified and has no pin."""
    known = [u for u in (txt_uid, reply_uid) if u is not None]
    if not known or any(not isinstance(u, str) or not _UID_RE.fullmatch(u) for u in known) or len(set(known)) > 1:
        return None
    return known[0]


def peer_choices(uid, state):
    """What a client offers its user in `state` (SPEC.md § 19.6): trust once, pin, refuse (refuse by default);
    a peer with no `uid` cannot be pinned, and is in a state that asks."""
    if uid is None:
        return ["trust-once", "refuse"]
    return ["trust-once", "pin", "refuse"] if state in PEER_STATES_THAT_ASK else []


def peer_state_for(uid, pin, tls, announced, presented):
    """peer_state() for a peer that may have no `uid`: without one there is no pin, and a peer that would be in
    First sight is Unpinnable (SPEC.md § 19.6, L-19.6-10)."""
    if uid is None:
        state = peer_state(None, tls, announced, presented)
        return "unpinnable" if state == "first sight" else state
    return peer_state(pin, tls, announced, presented)


def _unb64url(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def read_grant(grant, keys, now):
    """The payload of a grant a peer takes (SPEC.md § 19.4): it verifies by the grant key of the server it names,
    among `keys` ({uid: the key's 32 bytes}), and `exp` is not before `now`; None otherwise."""
    if not (isinstance(grant, str) and len(grant) <= 1024 and re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{86}", grant)):
        return None
    payload_b64, sig_b64 = grant.split(".")
    try:
        payload, signature = _unb64url(payload_b64), _unb64url(sig_b64)
        doc = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not (isinstance(doc, dict) and doc.get("purpose") == "lantern-grant-1" and isinstance(doc.get("uid"), str)
            and isinstance(doc.get("sha256"), str) and isinstance(doc.get("exp"), int)
            and isinstance(doc.get("size"), int)):
        return None
    key = keys.get(doc["uid"])
    if key is None or payload != grant_payload(doc["uid"], doc["sha256"], doc["size"], doc["exp"]):
        return None
    if doc["exp"] < now or not ed25519_verify(key, payload, signature):
        return None
    return doc


def mirror_ok(url):
    """Whether a client may read a mirror (SPEC.md § 19.2): HTTPS, or plain HTTP at an address of a private
    network, or of loopback for testing (§ 2)."""
    import ipaddress
    from urllib.parse import urlsplit
    if not isinstance(url, str):
        return False
    try:
        u = urlsplit(url)
    except ValueError:
        return False
    if u.scheme == "https" and u.netloc:
        return True
    try:
        ip = ipaddress.ip_address((u.hostname or "").split("%")[0])
    except ValueError:
        return False
    return u.scheme == "http" and any(ip in ipaddress.ip_network(n) for n in PRIVATE_NETS + LOOPBACK_NETS)


SOURCES_LIMIT = 8


def usable_sources(sources):
    """Of a grant answer's `sources` (SPEC.md § 19.7), those a client may try, in their order: an address of a
    mirror's form, an `spki`, when there is one, of 64 digits of lower-case hex and with https. The others are
    skipped, one with a wrong `spki` never read as one without; [] for anything that is not a list. A `load` is
    kept when it is one this text knows."""
    out = []
    for s in sources[:SOURCES_LIMIT] if isinstance(sources, list) else []:
        if not (isinstance(s, dict) and mirror_ok(s.get("url"))):
            continue
        load = {"load": s["load"]} if s.get("load") in ("low", "medium", "high") else {}
        if "spki" not in s:
            out.append({"url": s["url"], **load})
        elif isinstance(s["spki"], str) and re.fullmatch(r"[0-9a-f]{64}", s["spki"]) and s["url"].startswith("https:"):
            out.append({"url": s["url"], "spki": s["spki"], **load})
    return out


def choose_source(sources, rates):
    """The place of the source a client that measures reads from (SPEC.md § 19.7): `rates`, bytes per second from
    each of the first of the usable `sources` (three at most), None for one that failed. The first that answers,
    unless others are at least twice as fast and not under a high load: then the fastest. None when all failed."""
    answered = [i for i, rate in enumerate(rates[:3]) if rate is not None]
    if not answered:
        return None
    first = answered[0]
    faster = [i for i in answered[1:] if rates[i] >= 2 * rates[first] and sources[i].get("load") != "high"]
    return max(faster, key=lambda i: rates[i], default=first)


def source_trusted(source, presented, vouched):
    """Whether a client sends its grant over this connection to a usable `source` (SPEC.md § 19.7): `presented`
    the fingerprint of the certificate it shows (None over plain HTTP), `vouched` whether the CA store accepts it
    for that name. An `spki` stands in for the CA store; without one, the store alone decides."""
    if source["url"].startswith("http:"):
        return True
    return presented == source["spki"] if "spki" in source else bool(vouched)


def after_source(status, intact=None):
    """What a client does of a source's answer (SPEC.md § 19.7): "keep" the bytes; "drop" them and the source; ask
    for a new "grant" (once: it may have expired); or go on with the "next" one, the server last. `status` is None
    when the source did not answer or stopped, `intact` whether the chunk or the file matched its SHA-256."""
    if status in (200, 206):
        return "keep" if intact else "drop"
    return "grant" if status == 403 else "next"


# Going on while the server is away (SPEC.md § 27).

_PERMIT_KEYS = {"account", "count", "exp", "iat", "key", "purpose", "root", "uid"}
_CARD_KEYS = {"exp", "iat", "peer", "purpose", "spki", "uid"}


def files_root(files):
    """The root of the tree over a permit's list (SPEC.md § 27.2), as RFC 9162 § 2.1.1 defines it."""
    if not files:
        return hashlib.sha256(b"").hexdigest()

    def tree(part):
        if len(part) == 1:
            return hashlib.sha256(b"\0" + bytes.fromhex(part[0])).digest()
        k = 1 << ((len(part) - 1).bit_length() - 1)
        return hashlib.sha256(b"\1" + tree(part[:k]) + tree(part[k:])).digest()
    return tree(files).hex()


def file_proof(files, sha256):
    """Lantern-Proof for a file of the list (SPEC.md § 27.4): its place, and the audit path of RFC 9162 § 2.1.3.1."""
    def path(place, part):
        if len(part) == 1:
            return b""
        k = 1 << ((len(part) - 1).bit_length() - 1)
        near, far, place = (part[:k], part[k:], place) if place < k else (part[k:], part[:k], place - k)
        return path(place, near) + bytes.fromhex(files_root(far))
    place = files.index(sha256)
    return f"{place};path=:{base64.b64encode(path(place, files)).decode()}:"


def _statement(text, purpose, names, uid, key):
    """The payload of a permit or a card that verifies, None otherwise."""
    if not (isinstance(text, str) and len(text) <= 1024 and re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{86}", text)):
        return None
    try:
        payload, signature = (_unb64url(part) for part in text.split("."))
        doc = json.loads(payload.decode("ascii"))
    except (ValueError, RecursionError):
        return None
    if not isinstance(doc, dict) or doc.keys() != names or doc["purpose"] != purpose or doc["uid"] != uid \
            or any(type(doc[n]) is not int for n in ("exp", "iat")) or payload != canonical(doc) \
            or not ed25519_verify(key, payload, signature):
        return None
    return doc


def permit_payload(text):
    """What a permit says, unchecked: for the device whose own it is."""
    return json.loads(_unb64url(text.split(".")[0]))


def withdrawn_ok(doc, uid, key):
    """Whether the document of GET <base>/v1/offline/withdrawn is one that the server `uid` signed (SPEC.md § 27.3)."""
    try:
        return doc["purpose"] == "lantern-withdrawn-1" and doc["uid"] == uid and ed25519_verify(
            key, canonical({k: v for k, v in doc.items() if k != "signature"}), base64.b64decode(doc["signature"], validate=True))
    except (KeyError, TypeError, ValueError):
        return False


def permit_problem(answer, files, uid, key, device_key, lifetime, now):
    """What is wrong with the answer of GET <base>/v1/offline and its list `files` (SPEC.md § 27.1, § 27.2), for the device
    whose public key is `device_key`; None when a client keeps them."""
    doc = _statement(answer.get("permit"), "lantern-permit-1", _PERMIT_KEYS, uid, key)
    if doc is None:
        return "the permit is not one that this server signed"
    if doc["key"] != base64.b64encode(device_key).decode():
        return "the permit is bound to another key"
    if not now < doc["exp"] <= doc["iat"] + lifetime:
        return "the permit is past its end, or longer than offline.lifetime"
    if not isinstance(files, list) or any(not (isinstance(f, str) and re.fullmatch(r"[0-9a-f]{64}", f)) for f in files) \
            or files != sorted(set(files)):
        return "the list is not of SHA-256, each once, in order"
    if len(files) != doc["count"] or files_root(files) != doc["root"]:
        return "the list is not the permit's"
    return None


def permit_headers(seed, permit, files, sha256, method, uri, presented=None, created=None, nonce=None):
    """The headers that ask a holder for a file on a permit (SPEC.md § 27.4); `presented`: the fingerprint of the
    certificate of the connection, None over plain HTTP."""
    named = {"Lantern-Permit": permit, "Lantern-Proof": file_proof(files, sha256), "Lantern-Holder": presented or "none"}
    return {**named, **sign(seed, method, uri, created=created, nonce=nonce, named=[(k.lower(), v) for k, v in named.items()])}


def vouched_for(card, uid, key, peer, presented, now):
    """Whether a client sends its permit to the peer `peer` (SPEC.md § 27.5): `card`, what it gave for the server `uid`
    whose grant key is `key`; `presented`, the fingerprint of the certificate of the connection, None over plain HTTP."""
    doc = _statement(card, "lantern-card-1", _CARD_KEYS, uid, key)
    return bool(doc and peer and presented and doc["exp"] >= now and doc["peer"] == peer and doc["spki"] == presented)


def without_server(status, code=None):
    """What a client does of its server's answer (SPEC.md § 27.6), `status` None when none came for 10 seconds: go on with
    the "server", use the "permit", or "erase" it."""
    if status == 401 or status == 403 and code == "account_frozen":
        return "erase"
    return "permit" if status is None or status >= 500 and code != "queued" else "server"


def after_holder(status, signed_at, date, again=False):
    """What a client does of a holder's answer (SPEC.md § 27.6): "keep" what it checks, "sign" once more with the holder's
    time, or go on with the "next". `signed_at`: the `created` it signed with; `date`: the answer's Date; in seconds."""
    if status in (200, 206):
        return "keep"
    return "sign" if status == 403 and not again and date is not None and abs(date - signed_at) > 300 else "next"


# Sync (SPEC.md § 20.4).

def sync_time(text, now, skew):
    """An item's updated (UTC, to the millisecond) as a server keeps it: one more than `skew` seconds ahead of
    `now` (a datetime) is `now`; None when it is not such a time."""
    from datetime import datetime, timedelta
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d{1,3})?Z", text or "")
    if not m:
        return None
    try:
        when = datetime.fromisoformat(m.group(1) + (m.group(2) or ".0").ljust(4, "0") + "+00:00")
    except ValueError:
        return None
    when = now if when > now + timedelta(seconds=skew) else when
    return f"{when.year:04d}-" + when.strftime("%m-%dT%H:%M:%S.") + f"{when.microsecond // 1000:03d}Z"


def es_number(x):
    """A JSON number as ECMAScript writes it (RFC 8785 § 3.2.2.3): an integer without a fraction or an exponent
    (1.0 is 1), the others in their shortest form that reads back the same (0.5, 1e+21, 1e-7)."""
    from decimal import Decimal
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise TypeError("not a number")
    if isinstance(x, int):
        try:
            x = float(x) if abs(x) > (1 << 53) - 1 else x
        except OverflowError:
            raise ValueError("a number beyond a double's range is not I-JSON") from None
        if isinstance(x, int):
            return str(x)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("JSON has no NaN nor infinity")
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    t = Decimal(repr(abs(x))).as_tuple()     # repr: the shortest digits that read back the same
    digits = "".join(map(str, t.digits)).rstrip("0") or "0"
    n = len("".join(map(str, t.digits))) + t.exponent     # the value is 0.<digits> x 10^n
    k = len(digits)
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * -n + digits
    else:
        e = n - 1
        body = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + body


def canonical_text(value):
    """`value`'s canonical JSON (SPEC.md § 2.3): RFC 8785's scheme. No space; an object's members sorted by their
    names as UTF-16 code units; strings with only what JSON must escape escaped (the short escapes, the other
    control characters as \\u00xx), the rest as it is; numbers as ECMAScript writes them."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return es_number(value)
    if isinstance(value, list):
        return "[" + ",".join(canonical_text(v) for v in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda k: k.encode("utf-16-be", "surrogatepass"))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical_text(value[k]) for k in keys) + "}"
    raise TypeError(f"not JSON: {type(value).__name__}")


def canonical(value):
    """A value's canonical JSON (SPEC.md § 2.3), as UTF-8 bytes: what sync's merge rule compares (§ 20.4) and a
    chunk index is written in (§ 22.1)."""
    return canonical_text(value).encode("utf-8")


def sync_wins(sent, have):
    """Whether the item sent replaces the one kept (SPEC.md § 20.4)."""
    if have is None:
        return True
    if sent["updated"] != have["updated"]:
        return sent["updated"] > have["updated"]
    if bool(sent.get("deleted")) != bool(have.get("deleted")):
        return bool(sent.get("deleted"))
    return not sent.get("deleted") and canonical(sent["value"]) > canonical(have["value"])  # the same: kept


# Differential updates (SPEC.md § 22): chunk indexes and the chunker.

CDC_ALG = "lantern-cdc-1"
FIXED_ALG = "lantern-fixed-1"
FIXED_SIZE = 4 << 20        # the size a server gives its chunks (SPEC.md § 22.4)
CDC_SIZES = tuple(1 << b for b in range(16, 23))     # a chunker's size: 64 KiB to 4 MiB
CHUNKS_LIMIT = 100000       # chunks in an index (SPEC.md § 13)
INDEX_LIMIT = 8 << 20       # an index's bytes (SPEC.md § 13)
_MASK64 = (1 << 64) - 1
GEAR = tuple(int.from_bytes(hashlib.sha256(CDC_ALG.encode() + bytes([i])).digest()[:8], "big") for i in range(256))


def cdc_bounds(size):
    """(min, max, mask) of lantern-cdc-1 for a chunker of `size` (SPEC.md § 22.2)."""
    if size not in CDC_SIZES:
        raise ValueError(f"a chunker's size is a power of two from 65536 to 4194304, not {size}")
    bits = size.bit_length() - 1
    return size >> 2, size << 2, ((1 << bits) - 1) << (64 - bits)


def cdc_cut(data, size):
    """lantern-cdc-1 (SPEC.md § 22.2): the (offset, length) of each chunk of `data`. A chunk ends at the end of the
    data, or after the first byte from its min-th on whose gear hash has its top bits clear, or at its max-th."""
    low, high, mask = cdc_bounds(size)
    gear, out, start, n = GEAR, [], 0, len(data)
    view = memoryview(data)
    while start < n:
        if n - start <= low:
            out.append((start, n - start))
            break
        end = min(start + high, n)
        cut, h, i = end, 0, start + low
        for byte in view[start + low:end]:
            h = ((h << 1) + gear[byte]) & _MASK64
            i += 1
            if not h & mask:
                cut = i
                break
        out.append((start, cut - start))
        start = cut
    return out


def fixed_cut(data, size):
    """lantern-fixed-1 (SPEC.md § 22.4): the (offset, length) of each chunk of `data`, `size` bytes each but the last."""
    if size not in CDC_SIZES:
        raise ValueError(f"a chunker's size is a power of two from 65536 to 4194304, not {size}")
    return [(o, min(size, len(data) - o)) for o in range(0, len(data), size)]


CHUNKERS = {CDC_ALG: cdc_cut, FIXED_ALG: fixed_cut}


def chunk_size_for(length):
    """The chunker's size a server may choose for a file of `length` bytes: the smallest from 64 KiB whose chunks
    stay about 16,384 and, whatever the bytes, within the limit of 100,000; None for a file too large for any."""
    for size in CDC_SIZES:
        low = size >> 2
        if length // (low + 1) + 1 <= CHUNKS_LIMIT and length <= size * 16384:
            return size
    size = CDC_SIZES[-1]
    return size if length // ((size >> 2) + 1) + 1 <= CHUNKS_LIMIT else None


def chunk_index(data, size=None, alg=CDC_ALG):
    """The chunk index of a file (SPEC.md § 22.1): (its document, its canonical bytes). `size`: the chunker's,
    by default chunk_size_for()'s; `alg`: which one."""
    size = size or chunk_size_for(len(data))
    if size is None:
        raise ValueError("a file too large for a chunk index")
    chunks = [[length, hashlib.sha256(data[o:o + length]).hexdigest()] for o, length in CHUNKERS[alg](data, size)]
    doc = {"schema": 1, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
           "chunker": {"alg": alg, "size": size}, "chunks": chunks}
    return doc, canonical(doc)


def chunks_ref(url, index_bytes):
    """An app's or a package's `chunks` (SPEC.md § 22.1): where its index is, and the index's size and SHA-256."""
    return {"url": url, "size": len(index_bytes), "sha256": hashlib.sha256(index_bytes).hexdigest()}


class Unusable(Exception):
    """A chunk index a client cannot use: it takes the whole file instead (SPEC.md § 22.3)."""


def read_chunk_index(raw, ref, sha256, size):
    """The index a client may use for the file of `sha256` and `size`, from the bytes `raw` it read at
    `ref["url"]` (SPEC.md § 22.3): their size and SHA-256 those of `ref`, a document of schema 1 that names that
    file, a chunker it knows, chunks of 1 byte to the chunker's max whose sizes add up to the file's, 100,000 at
    most. Raises Unusable otherwise; a schema above 1 is unusable too, as absent (§ 3.2)."""
    if not (isinstance(ref, dict) and isinstance(ref.get("sha256"), str) and isinstance(ref.get("size"), int)):
        raise Unusable("no chunk index to compare it with")
    if len(raw) != ref["size"] or len(raw) > INDEX_LIMIT:
        raise Unusable(f"{len(raw)} bytes, not the {ref['size']} the document gives (or above {INDEX_LIMIT})")
    if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
        raise Unusable("its SHA-256 is not the one the document gives")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Unusable("not JSON") from None
    if not isinstance(doc, dict) or type(doc.get("schema")) is not int:
        raise Unusable("not a document")
    if doc["schema"] != 1:
        raise Unusable(f"schema {doc['schema']}, which this client does not read")
    chunker = doc.get("chunker")
    if not (isinstance(chunker, dict) and chunker.get("alg") in tuple(CHUNKERS) and chunker.get("size") in CDC_SIZES
            and type(chunker.get("size")) is int):
        raise Unusable("a chunker this client does not know")
    if doc.get("sha256") != sha256 or doc.get("size") != size or type(doc.get("size")) is not int:
        raise Unusable("the index of another file")
    chunks = doc.get("chunks")
    _, high, _ = cdc_bounds(chunker["size"])
    if not isinstance(chunks, list) or len(chunks) > CHUNKS_LIMIT:
        raise Unusable(f"chunks: a list of {CHUNKS_LIMIT} at most")
    total = 0
    for c in chunks:
        if not (isinstance(c, list) and len(c) == 2 and type(c[0]) is int and 1 <= c[0] <= high
                and isinstance(c[1], str) and re.fullmatch(r"[0-9a-f]{64}", c[1])):
            raise Unusable(f"a chunk of another form: {str(c)[:80]}")
        total += c[0]
    if total != size:
        raise Unusable(f"its chunks add up to {total} bytes, not the file's {size}")
    if chunker["alg"] == FIXED_ALG and any(c[0] != chunker["size"] for c in chunks[:-1]) or (
            chunker["alg"] == FIXED_ALG and chunks and chunks[-1][0] > chunker["size"]):
        raise Unusable("chunks of other sizes than lantern-fixed-1's")
    return doc


def seed_chunks(seed, size, alg=CDC_ALG):
    """{sha256: (offset, length)} of the chunks of `seed`, bytes the client holds (an older package, say), cut by
    the chunker of the index it reads (SPEC.md § 22.3)."""
    out = {}
    for o, length in CHUNKERS[alg](seed, size):
        out.setdefault(hashlib.sha256(seed[o:o + length]).hexdigest(), (o, length))
    return out


def delta_plan(index, seeds):
    """What a client takes from where (SPEC.md § 22.3): [(offset, length, sha256, source)] for each chunk of the
    index, `source` (n, offset) for the n-th seed's bytes at that offset, or None for a range of the file to
    read. Adjacent chunks to read are kept apart here; a client may ask for them in one range."""
    found = [seed_chunks(s, index["chunker"]["size"], index["chunker"]["alg"]) for s in seeds]
    plan, offset = [], 0
    for length, digest in index["chunks"]:
        source = next(((n, f[digest][0]) for n, f in enumerate(found)
                       if digest in f and f[digest][1] == length), None)
        plan.append((offset, length, digest, source))
        offset += length
    return plan


def ranges_of(plan, gap=0):
    """The ranges a client asks for, (start, end) inclusive, chunks to read merged when at most `gap` bytes apart."""
    out = []
    for offset, length, _, source in plan:
        if source is not None:
            continue
        if out and offset - out[-1][1] - 1 <= gap:
            out[-1] = (out[-1][0], offset + length - 1)
        else:
            out.append((offset, offset + length - 1))
    return out


def checked_chunks(index, read_range, sha256, size):
    """A file as it comes, for an installer that does not wait for its end (SPEC.md § 22.5): yields each chunk of a
    usable `index` once its bytes, read by `read_range(start, end)`, match its size and SHA-256. Raises Refused at
    the first chunk that does not, of which nothing is yielded, and at the end when the whole file is not the
    document's: the installation is final only when this ends without raising."""
    whole, offset = hashlib.sha256(), 0
    for length, digest in index["chunks"]:
        piece = read_range(offset, offset + length - 1)
        if len(piece) != length or hashlib.sha256(piece).hexdigest() != digest:
            raise Refused(f"the chunk at {offset} does not match its size and SHA-256")
        whole.update(piece)
        offset += length
        yield piece
    if offset != size or whole.hexdigest() != sha256:
        raise Refused("the whole file does not match its document's size and SHA-256")


def assemble(index, seeds, read_range, sha256, size):
    """The file an index describes (SPEC.md § 22.3): each chunk from a seed or read by `read_range(start, end)`
    (the file's bytes from start to end, inclusive), checked by its SHA-256 as it comes, then the whole file by
    the document's `sha256` and `size`, before anything of it is used. Raises Refused when a chunk or the file
    does not match: the client then reads the whole file (§ 6.6)."""
    plan = delta_plan(index, seeds)
    out = bytearray()
    fetched = {}
    for start, end in ranges_of(plan):
        data = read_range(start, end)
        if len(data) != end - start + 1:
            raise Refused(f"the range {start}-{end} gave {len(data)} bytes")
        fetched[start] = data
    pending = sorted(fetched)
    for offset, length, digest, source in plan:
        if source is not None:
            n, at = source
            piece = bytes(seeds[n][at:at + length])
        else:
            base = max(s for s in pending if s <= offset)
            piece = fetched[base][offset - base:offset - base + length]
        if hashlib.sha256(piece).hexdigest() != digest:
            raise Refused(f"the chunk at {offset} does not match its SHA-256")
        out += piece
    if len(out) != size or hashlib.sha256(out).hexdigest() != sha256:
        raise Refused("the file put together does not match its sha256: read it whole")
    return bytes(out)


# One file from several servers (SPEC.md § 22.6).

def same_file(a, b):
    """Whether two documents (an app's, a package's) are of the same file: their `sha256` and `size`, and nothing else."""
    return (a["sha256"], a["size"]) == (b["sha256"], b["size"])


def shared_index(servers):
    """What a client does of a file that several servers list: `servers`, the one its user chose first, each
    {"uid", "file": its document, "index": the bytes read at its chunks.url, or None}. Gives (the places of the
    servers that hold the chosen one's file, one per uid; the place of the one whose index checks every chunk).
    The second is None when their bytes must not be mixed: no usable index, or two that contradict each other."""
    held, seen = [], set()
    for i, s in enumerate(servers):
        if s["uid"] not in seen and same_file(s["file"], servers[0]["file"]):
            held.append(i)
            seen.add(s["uid"])
    usable, by_cut = [], {}
    for i in held:
        f, raw = servers[i]["file"], servers[i].get("index")
        if raw is None or "chunks" not in f:
            continue
        try:
            doc = read_chunk_index(raw, f["chunks"], f["sha256"], f["size"])
        except Unusable:
            continue
        usable.append(i)
        by_cut.setdefault((doc["chunker"]["alg"], doc["chunker"]["size"]), set()).add(raw)
    if not usable or any(len(raws) > 1 for raws in by_cut.values()):
        return held, None
    return held, usable[0]


def take_shared(index, servers):
    """A file read from several `servers` at once, each a function read(start, end) that gives the bytes, or None
    when it does not answer: the n-th chunk is asked of the (n modulo how many are left)-th of those left, then of the
    others in turn. Gives {"data": the file or None, "from": the server of each chunk, "wrong": those that sent a
    chunk that does not match, "away": those that did not answer, "index": whether the index still holds}. A server
    of either list is asked nothing more of this file. The index is given up when a chunk fails from two."""
    out = {"data": None, "from": [], "wrong": [], "away": [], "index": True}
    left, data, offset = list(range(len(servers))), bytearray(), 0
    for n, (length, digest) in enumerate(index["chunks"]):
        turn = n % len(left) if left else 0
        failed = 0
        for i in left[turn:] + left[:turn]:
            piece = servers[i](offset, offset + length - 1)
            if piece is None:
                out["away"].append(i)
                left.remove(i)
                continue
            if len(piece) == length and hashlib.sha256(piece).hexdigest() == digest:
                break
            out["wrong"].append(i)
            left.remove(i)
            failed += 1
            if failed == 2:
                out["index"] = False
                return out
        else:
            return out
        data += piece
        out["from"].append(i)
        offset += length
    out["data"] = bytes(data)
    return out


def tells_of_others(request, own, others):
    """What a `request` ({"target", "headers", "body"}, the last a text or absent) says of a server that is not the one
    it goes to: the names of the values of `others` (each {name: value}: its token, uid, host, an ETag…) found in it,
    sorted. A value that is also the server's `own` tells nothing."""
    said = "\n".join([request["target"], *request.get("headers", {}).values(), request.get("body") or ""])
    return sorted({name for o in others for name, value in o.items() if value in said and value not in own.values()})


def servers_to_ask(answers, count, now):
    """The places of the servers, of `count`, that a client may ask for a file at `now` (seconds), after `answers`:
    [{"server", "at", "status", "retry_after" (seconds, optional)}] in their order. Each answer holds for its server
    alone: a wait it asks for, or a refusal, which leaves it out for this file."""
    until, out = [0] * count, set()
    for a in answers:
        if a["status"] in (401, 403, 404, 410):
            out.add(a["server"])
        elif "retry_after" in a:
            until[a["server"]] = a["at"] + a["retry_after"]
    return [i for i in range(count) if i not in out and now >= until[i]]


def may_finish(profile_digests, chunks_checked, whole, contents):
    """Whether an installation made as the file came is made final (SPEC.md § 22.5): by the `whole` file (whether its
    size and SHA-256 match, None when not computed), or else by each of the installed `contents` (True: its digest matches,
    False: it does not, None: not checked), where the platform's profile gives their digests and every byte used is
    of a checked chunk. One that failed decides, whatever the others say."""
    if not chunks_checked or whole is False or False in contents:
        return False
    return whole is True or (profile_digests and bool(contents) and None not in contents)


# Static libraries (SPEC.md § 21.3).

def find_library(address, read):
    """Where a client given an address finds its library (SPEC.md § 21.3): ("server", handshake) when the origin's
    /.well-known/lantern answers a server's handshake, else ("static", handshake, root) when <address>lantern.json
    is a static library's, else None. `read(url)` gives a document's bytes, or None when it has none (an error, a
    folder without the file). A document this client cannot read (not JSON, a schema above 1) is passed over, and
    a static library's handshake at /.well-known/lantern never makes the origin's root a library."""
    from urllib.parse import urlsplit

    def handshake(url):
        raw = read(url)
        try:
            doc = json.loads(raw.decode("utf-8")) if raw is not None else None
        except (UnicodeDecodeError, ValueError):
            return None
        return doc if isinstance(doc, dict) and doc.get("schema") == 1 and type(doc["schema"]) is int else None

    u = urlsplit(address)
    if u.scheme in ("http", "https"):
        hello = handshake(f"{u.scheme}://{u.netloc}/.well-known/lantern")
        if hello is not None and "static" not in hello:
            return ("server", hello)
    root = address if address.endswith("/") else address + "/"
    hello = handshake(root + "lantern.json")
    if hello is not None and isinstance(hello.get("static"), dict):
        return ("static", hello, root)
    return None


# Rating caps (SPEC.md § 5.6).

RATING_AGES = {
    "PEGI": {"3": 3, "7": 7, "12": 12, "16": 16, "18": 18},
    "ESRB": {"EC": 3, "E": 6, "E10+": 10, "T": 13, "M": 17, "AO": 18},
    "CERO": {"A": 0, "B": 12, "C": 15, "D": 17, "Z": 18},
    "USK": {"0": 0, "6": 6, "12": 12, "16": 16, "18": 18},
    "ACB": {"G": 0, "PG": 8, "M": 15, "MA15+": 15, "R18+": 18, "X18+": 18},
    "CLASSIND": {"L": 0, "10": 10, "12": 12, "14": 14, "16": 16, "18": 18},
    "GRAC": {"ALL": 0, "12": 12, "15": 15, "18": 18},
}


def cap_age(cap):
    """The age a cap allows: its age, or its rating's in the table; None when the table cannot read it."""
    if "age" in cap:
        return cap["age"]
    return RATING_AGES.get(cap.get("system"), {}).get(cap.get("rating"))


def rating_age(ratings, cap):
    """The age of a title or homebrew of these `ratings` for `cap`: its
    rating of the cap's system when it has one, else the highest age the
    table reads; None when unrated."""
    ratings = [r for r in ratings or [] if isinstance(r, dict) and isinstance(r.get("system"), str)
               and isinstance(r.get("rating"), str)]
    if "system" in cap:
        own = [RATING_AGES.get(r.get("system"), {}).get(r.get("rating")) for r in ratings if r.get("system") == cap["system"]]
        own = [a for a in own if a is not None]
        if own:
            return max(own)
    ages = [RATING_AGES.get(r.get("system"), {}).get(r.get("rating")) for r in ratings]
    ages = [a for a in ages if a is not None]
    return max(ages) if ages else None


def above_cap(ratings, cap):
    """Whether a capped token must not see what has these ratings (SPEC.md § 5.6)."""
    if not cap:
        return False
    limit, age = cap_age(cap), rating_age(ratings, cap)
    if age is None:
        return cap.get("unrated") == "hide"
    return limit is None or age > limit


# Version codes (SPEC.md Annex A).

def version_code(platform, version):
    """`version_code` from a platform's own version: an integer (Switch, 3DS,
    Android) as it is, an APP_VER "XX.YY" (Vita, PS4) as XX*100+YY."""
    if platform in ("vita", "ps4"):
        m = re.fullmatch(r"([0-9]{2})\.([0-9]{2})", version)
        if not m:
            raise ValueError(f"{version!r} is not an APP_VER XX.YY")
        return int(m.group(1)) * 100 + int(m.group(2))
    if isinstance(version, int) and not isinstance(version, bool) and version >= 0:
        if platform == "3ds" and version >= 1 << 16:
            raise ValueError("a 3DS title version is 16 bits")
        return version
    raise ValueError(f"{version!r} is not a version of {platform}")


def version_name(platform, code):
    """The version people read, where the profile derives it from version_code (the 3DS's)."""
    if platform == "3ds":
        return f"{code >> 10}.{(code >> 4) & 0x3F}.{code & 0xF}"
    if platform in ("vita", "ps4"):
        return f"{code // 100:02d}.{code % 100:02d}"
    return None


# --- Telemetry (SPEC.md § 5.10) --------------------------------------------

TELEMETRY_SECTIONS = ("system", "apps", "homebrew", "play", "transfers")
TELEMETRY_USES = ("view", "statistics", "messages", "rankings", "downloads", "history")
TELEMETRY_MAIN = ("view", "statistics", "messages", "rankings")      # `downloads` and `history` only add to these
TELEMETRY_RANKED = ("play", "apps")     # all that leaves for `rankings` alone (L-5.10-45)
RANKINGS = ("most-played", "rising", "most-installed", "most-downloaded")       # the kinds of a section (§ 6.5)


def week_start(week):
    """The Monday of an ISO 8601 week such as 2026-W52; None when there is no such week."""
    m = re.fullmatch(r"([0-9]{4})-W([0-9]{2})", week) if isinstance(week, str) else None
    try:
        return date.fromisocalendar(int(m[1]), int(m[2]), 1) if m else None
    except ValueError:
        return None


def minutes_played(document, title_id, week):
    """(minutes of a game in a week, whether the week is covered whole) by a telemetry document; (None, False) when
    it is not known, which is never 0 (L-5.10-17)."""
    play, day = document.get("play"), week_start(week)
    if not play or day is None or not week_start(play["first_week"]) <= day <= week_start(play["last_week"]):
        return None, False
    found = next((t["weeks"] for t in play["titles"] if t["title_id"] == title_id), {})
    return found.get(week, 0), week not in play.get("partial", [])


PACES = ("limited", "busy", "cold")         # the words of Lantern-Pace (SPEC.md § 6.7)
PACE_LIMIT = 256                            # bytes of that header
PACE_LONGEST = 604800                       # seconds `for` gives at most, a week
TRANSFER_BYTES, TRANSFER_SECONDS = 200_000_000, 60      # of a download that counts, at least (L-5.10-60)
TRANSFER_CAUSES = ("network", *PACES, "processing", "storage")
# An Item of RFC 9651 that is a token, with its parameters.
_KEY = r"[a-z*][a-z0-9_.*-]*"
_TOKEN = r"[A-Za-z*][A-Za-z0-9!#$%&'*+.^_`|~:/-]*"
_BARE = (rf"(?:-?[0-9]{{1,12}}\.[0-9]{{1,3}}|-?[0-9]{{1,15}}|{_TOKEN}|\"(?:[ !#-\[\]-~]|\\[\"\\])*\"|:[A-Za-z0-9+/=]*:"
         r"|\?[01]|@-?[0-9]{1,15}|%\"(?:[ !#$&-~]|%[0-9a-f]{2})*\")")
_PARAMETER = rf";[ ]*({_KEY})(?:=({_BARE}))?"
PACE = re.compile(rf"[ ]*({_TOKEN})((?:{_PARAMETER})*)[ ]*")


def read_pace(value):
    """What a client reads of the header Lantern-Pace (SPEC.md § 6.7), {"word", "on"?, "for"?}; None when it is
    absent, not of its form, too long or of a word that this text does not know (L-6.7-7)."""
    if not isinstance(value, str) or len(value.encode()) > PACE_LIMIT:
        return None
    m = PACE.fullmatch(value)
    if not m or m[1] not in PACES:
        return None
    out = {"word": m[1]}
    if m[1] == "limited":
        given = {k: v for k, v in re.findall(_PARAMETER, m[2])}     # the last of a key given twice (RFC 9651)
        if given.get("on") in ("account", "device"):
            out["on"] = given["on"]
        if re.fullmatch(r"[0-9]{1,15}", given.get("for", "")) and 1 <= int(given["for"]) <= PACE_LONGEST:
            out["for"] = int(given["for"])
    return out


MAINTENANCE_RETRY = 600         # seconds a client waits when an active maintenance does not say (SPEC.md § 4.4)
MAINTENANCE_LONGEST = 3600
MAINTENANCE_TEXT = 512          # bytes of its text (§ 13)
MAINTENANCE_OPEN = 32           # families of its `open`


def read_maintenance(value, now):
    """What a client reads of `maintenance` (SPEC.md § 4.4), {"active", "start"?, "end"?, "text"?, "open", "retry"?};
    None when it is absent or not of its form (L-4.4-14). `now`: the server's time (Annex B.9), a datetime."""
    def moment(name):
        text = value.get(name)
        m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d{1,9})?Z", text, re.ASCII) if isinstance(text, str) else None
        try:
            return datetime.fromisoformat(m[1] + "+00:00") if m else None
        except ValueError:
            return None
    if not isinstance(value, dict) or not isinstance(value.get("active"), bool):
        return None
    out, start, end = {"active": value["active"]}, moment("start"), moment("end")
    if start:
        out["start"] = value["start"]
    elif not out["active"]:
        return None
    if end and end > now and not (start and end <= start):
        out["end"] = value["end"]
    text = value.get("text")
    if isinstance(text, str) and 0 < len(text.encode("utf-8", "replace")) <= MAINTENANCE_TEXT:
        out["text"] = text
    if out["active"]:
        families, retry = value.get("open"), value.get("retry")
        whole = isinstance(families, list) and len(families) <= MAINTENANCE_OPEN and all(isinstance(f, str) for f in families)
        out["open"] = families if whole else []
        out["retry"] = retry if type(retry) is int and 1 <= retry <= MAINTENANCE_LONGEST else MAINTENANCE_RETRY
    return out


def may_ask(maintenance, family, waited):
    """Whether a client may call a route of `family`, `waited` seconds after it read `maintenance`, what
    read_maintenance() gave (L-4.4-16)."""
    return not (maintenance and maintenance["active"]) or family in maintenance["open"] or waited >= maintenance["retry"]


QUEUE_STATES = ("free", "full", "waiting", "turn")
QUEUE_RETRY = 60                # seconds a client waits when a queued answer does not say (SPEC.md § 25.5)
QUEUE_BOUNDS = {"position": (1, 1000000), "wait": (0, 604800), "retry": (1, 300), "keep": (60, 86400), "passes": (0, 1000)}


def read_queue(value, retry_after=None):
    """What a client reads of its place in the line (SPEC.md § 25): the document of GET <base>/v1/queue, or the member
    `queue` of a 503 `queued`, whose Retry-After is `retry_after`; None when it is absent or of no form (L-25.5-5)."""
    waits = {"state": "waiting"} if retry_after is not None else None
    if not isinstance(value, dict) or value.get("state") not in QUEUE_STATES or waits and value["state"] != "waiting":
        if waits is None:
            return None
        value = waits
    state = value["state"]
    out = {"state": state}
    for name, (least, most) in QUEUE_BOUNDS.items():
        if name in ("position", "wait") and state not in ("full", "waiting") or name in ("retry", "keep") and state != "waiting":
            continue
        n = value.get(name)
        if type(n) is int and least <= n <= most:
            out[name] = n
    if state == "waiting":
        out.setdefault("retry", retry_after if type(retry_after) is int and retry_after >= 1 else QUEUE_RETRY)
        out.setdefault("keep", 2 * out["retry"])
        out["priority"] = value.get("priority") is True
    return out


def may_take(place, waited, told=False):
    """Whether a client may ask for a file's bytes, `waited` seconds after it read `place`, what read_queue() gave; `told`:
    the event `turn` came since (L-25.5-2)."""
    return place is None or place["state"] != "waiting" or told or waited >= place["retry"]


def slowed_by(download):
    """The cause that slowed a download (L-5.10-62): the one of TRANSFER_CAUSES that took 70 % of its `seconds` or
    more, from {cause: seconds} in `spent`; None without one."""
    return next((c for c in TRANSFER_CAUSES if 10 * download["spent"].get(c, 0) >= 7 * download["seconds"]), None)


def two_digits(n):
    """An integer rounded to two significant digits, a half up (L-5.10-61)."""
    unit = 10 ** max(0, len(str(n)) - 2)
    return (n + unit // 2) // unit * unit


def transfer_groups(downloads):
    """The `groups` of the section `transfers` (SPEC.md § 5.10) for these downloads, each {"bytes", "seconds",
    "spent": {cause: seconds}, "link"?, "bars"?, "storage"?}, in the order of their first download."""
    def median(values):
        return sorted(values)[(len(values) - 1) // 2]
    groups = {}
    for d in downloads:
        if d["bytes"] >= TRANSFER_BYTES and d["seconds"] >= TRANSFER_SECONDS:
            groups.setdefault((d.get("link"), d.get("storage")), []).append(d)
    out = []
    for (link, storage), of in groups.items():
        bars = [d["bars"] for d in of if link == "wifi" and "bars" in d]
        causes = [slowed_by(d) for d in of]
        out.append({**({"link": link} if link else {}), **({"bars": median(bars)} if bars else {}),
                    **({"storage": storage} if storage else {}), "downloads": len(of),
                    "rate": two_digits(median([d["bytes"] // d["seconds"] for d in of])),
                    "slowed_by": {c: causes.count(c) for c in TRANSFER_CAUSES if c in causes}})
    return out


def longer(a, b):
    """Whether a history of `a` days is longer than one of `b`, None being no limit."""
    return b is not None and (a is None or a > b)


def telemetry_plan(telemetry, history_days, agreed=None, rankings_accounts=None):
    """What a client asks its user and what it may send (L-5.10-4, L-5.10-6, L-5.10-10, L-5.10-50), from the
    handshake's `telemetry`, limits.telemetry_history_days and limits.rankings_accounts (None when they are absent),
    and from what it kept of the last answer: {"told": {"sections", "uses"}, "sections", "uses", "history_days"?,
    "rankings_accounts"?}, None before the first one.
    → {"ask": {"sections", "uses", "history_days"?, "rankings_accounts"?}, or None; "send": the same, or None}."""
    accounts = rankings_accounts or 1       # absent, 1: never a safer number (L-5.10-47)
    wanted = [s for s in TELEMETRY_SECTIONS if s in telemetry["sections"]]
    offered = [u for u in TELEMETRY_USES if u in telemetry["uses"]]
    if not set(offered) & set(TELEMETRY_MAIN):
        return {"ask": None, "send": None}
    agreed = agreed or {"told": {"sections": [], "uses": []}, "sections": [], "uses": []}
    ask = {"sections": [s for s in wanted if s not in agreed["told"]["sections"]],
           "uses": [u for u in offered if u not in agreed["told"]["uses"]]}
    if "history" in offered and "history" in agreed["uses"] and longer(history_days, agreed["history_days"]):
        ask["uses"].append("history")
    if "history" in ask["uses"]:
        ask["history_days"] = history_days
    fewer = "rankings" in offered and "rankings" in agreed["uses"] and accounts < agreed["rankings_accounts"]
    if fewer:
        ask["uses"].append("rankings")
    if "rankings" in ask["uses"]:
        ask["rankings_accounts"] = accounts
    send = {"sections": [s for s in wanted if s in agreed["sections"]],
            "uses": [u for u in offered if u in agreed["uses"] and not (u == "rankings" and fewer)]}
    if "history" in send["uses"]:
        send["history_days"] = agreed["history_days"]
    if "rankings" in send["uses"]:
        send["rankings_accounts"] = agreed["rankings_accounts"]
    if set(send["uses"]) & set(TELEMETRY_MAIN) == {"rankings"}:
        send["sections"] = [s for s in send["sections"] if s in TELEMETRY_RANKED]
    return {"ask": ask if ask["sections"] or ask["uses"] else None,
            "send": send if set(send["uses"]) & set(TELEMETRY_MAIN) else None}


# What a server asks for (SPEC.md § 5.10).

def asks_read(asks):
    """What a client reads of the handshake's `asks`, None where the server gives none: the choices of telemetry
    that it requires and those it proposes, among the ones this version knows, and `older`: whether it requires one
    that this version does not know, in telemetry or in a member that came later (L-5.10-71).
    → {"required", "proposed", "older"}."""
    out = {"required": [], "proposed": [], "older": False}
    if not isinstance(asks, dict):
        return out
    known = TELEMETRY_SECTIONS + TELEMETRY_USES
    for member, said in asks.items():
        if member == "services":        # read by services_plan (SPEC.md § 5.12)
            continue
        required = said.get("required") if isinstance(said, dict) else None
        if member != "telemetry":
            out["older"] = out["older"] or bool(required)
            continue
        required = required if isinstance(required, list) else []
        proposed = said.get("proposed") if isinstance(said.get("proposed"), list) else []
        offered = [c for c in known if c in (said.get("sections") or []) + (said.get("uses") or [])]
        out["older"] = out["older"] or any(c not in known for c in required)
        out["required"] = [c for c in offered if c in required]
        out["proposed"] = [c for c in offered if c in proposed and c not in required]
    return out


def pairing_plan(asks, reads, answer=None):
    """What a client does before it asks for a code (L-5.10-69 to L-5.10-72), from the handshake's `asks` (None:
    absent), the sections its app reads, and its user's answer on the screen: the choices they accepted, an empty
    list when they refused, None while they have not answered.
    → {"screen": what to ask before the code, None where the server requires nothing and the client asks once
    paired, as before: {"required", "unread" (the required sections this app does not read: not asked, no
    refusal), "proposed", "optional", "history_days"?, "rankings_accounts"?}; "pair": whether it asks for a code
    now; "agreed": what it sends with it, None for nothing; "why": "older" or "refused" when it never will}."""
    said = asks_read(asks)
    if said["older"]:
        return {"screen": None, "pair": False, "agreed": None, "why": "older"}
    if not said["required"]:
        return {"screen": None, "pair": True, "agreed": None, "why": None}
    telemetry = asks["telemetry"]
    mine = [c for c in TELEMETRY_SECTIONS + TELEMETRY_USES
            if (c in telemetry.get("sections", []) and c in reads) or c in telemetry.get("uses", [])]
    needed = [c for c in said["required"] if c in mine]
    screen = {"required": needed, "unread": [c for c in said["required"] if c not in mine],
              "proposed": [c for c in said["proposed"] if c in mine],
              "optional": [c for c in mine if c not in said["required"] and c not in said["proposed"]]}
    if "history" in mine:
        screen["history_days"] = telemetry.get("history_days")      # None: without a limit, which the screen says
    if "rankings" in mine:
        screen["rankings_accounts"] = telemetry.get("rankings_accounts") or 1       # absent, 1 (L-5.10-47)
    if answer is None:
        return {"screen": screen, "pair": False, "agreed": None, "why": None}
    if not set(needed) <= set(answer):
        return {"screen": screen, "pair": False, "agreed": None, "why": "refused"}
    return {"screen": screen, "pair": True, "agreed": needed, "why": None}


SERVICES = ("app_backups", "saves", "telemetry", "messages", "groups")
SERVICES_REQUIRABLE = ("app_backups", "saves")      # telemetry says its own in asks.telemetry
SERVICES_PROPOSABLE = (*SERVICES_REQUIRABLE, "groups")


def services_plan(asks, offers, answer=None):
    """What a client does of the handshake's `asks.services` before it asks for a code (L-5.12-6 to L-5.12-8):
    `offers`, the services its app offers, and `answer`, those its user accepted on the screen: an empty list when
    they refused, None while they have not answered.
    → {"screen": None where nothing it offers is required, else {"required", "proposed", "optional"}; "pair":
    whether it asks for a code now; "agreed_services": what it sends with it, None for nothing; "why": "older" or
    "refused" when it never will}. A client asks for a code when this and pairing_plan both say so."""
    said = asks.get("services") if isinstance(asks, dict) else None
    said = said if isinstance(said, dict) else {}
    required = said.get("required") if isinstance(said.get("required"), list) else []
    proposed = said.get("proposed") if isinstance(said.get("proposed"), list) else []
    if any(s not in SERVICES_REQUIRABLE for s in required):
        return {"screen": None, "pair": False, "agreed_services": None, "why": "older"}
    needed = [s for s in SERVICES_REQUIRABLE if s in required and s in offers]
    if not needed:
        return {"screen": None, "pair": True, "agreed_services": None, "why": None}
    mine = [s for s in SERVICES_PROPOSABLE if s in offers]
    screen = {"required": needed, "proposed": [s for s in mine if s in proposed and s not in needed],
              "optional": [s for s in mine if s not in needed and s not in proposed]}
    if answer is None:
        return {"screen": screen, "pair": False, "agreed_services": None, "why": None}
    if not set(needed) <= set(answer):
        return {"screen": screen, "pair": False, "agreed_services": None, "why": "refused"}
    return {"screen": screen, "pair": True, "agreed_services": needed, "why": None}


# --- One account's devices together (SPEC.md § 28) ----------------------------

def group_takes(highest, seq):
    """Whether a reader takes a document: never one at or below the highest it has taken for that member and name
    (L-28-22); `highest` is None where it has taken none."""
    return highest is None or seq > highest


def group_next_seq(last, now):
    """A sender's next seq for a name (L-28-21): `last`, the highest it knows it sent, None without a record, and
    `now`, its clock's Unix time in seconds."""
    return now if last is None else max(now, last + 1)


def group_away(every, quiet):
    """Whether a member is away (L-28-24): `quiet`, the seconds of the reader's own clock since its `presence` last
    took a higher seq than one an earlier exchange gave, None where it has not since the reader started."""
    return quiet is None or quiet >= max(180, 3 * every)


def group_resends(sent, listed):
    """The names a client sends again (L-28-40): `sent`, {name: the seq it last sent}; `listed`, {name: seq} of its
    own entry in an answer."""
    return sorted(n for n, seq in sent.items() if listed.get(n, 0) < seq)


def group_answer(status, code=None, took_part=True, offered=None):
    """What an authenticated answer is to a client (L-28-33, L-28-34): "ok", "withdrawn" or "unreachable". `status`
    None where nothing answered; `offered`, the handshake's features.groups, where that was asked."""
    if offered == 0 and status == 200:
        return "withdrawn"
    if status == 200 or status == 204:
        return "ok"
    if status == 401 and code == "unauthorized":
        return "withdrawn"
    if status == 403 and code in ("forbidden", "account_frozen"):
        return "withdrawn" if took_part or code == "account_frozen" else "ok"
    return "unreachable"


def group_member(confirmed, devices, own, member, device_id):
    """What a client does of a document that names `member`, sent by `device_id` (L-28-26 to L-28-28): "take",
    "ask" (only what asks for confirmation), "ignore" or "changed". `confirmed`, the members its user confirmed;
    `devices`, the device_id first taken for each."""
    if member == own:
        return "ignore"
    if member not in confirmed:
        return "ask"
    return "take" if devices.get(member, device_id) == device_id else "changed"


def group_minutes(taken, told):
    """The minutes played in a period that a client keeps of a member (L-28-31): the largest of those taken by any
    channel; None where none says."""
    said = [n for n in (taken, *told) if n is not None]
    return max(said) if said else None


def pairing_state(status, doc, left=None):
    """What a client shows while it polls (L-5.2-19 to L-5.2-21), from a poll's status and its body, None without
    one, and `left`, the seconds it counts itself since the last `expires` it read.
    → {"state": "waiting", "seen", "paired", "refused", "expired" or "ended"; "left": seconds, None once over}."""
    doc = doc if isinstance(doc, dict) else {}
    if status == 200:
        return {"state": "paired", "left": None}
    if status == 410:
        how = doc.get("pairing")
        return {"state": how if how in ("refused", "expired") else "ended", "left": None}
    seconds = doc.get("expires")
    if isinstance(seconds, int) and not isinstance(seconds, bool) and 0 <= seconds <= 600:
        left = seconds
    if left is not None and left <= 0:
        return {"state": "expired", "left": None}
    return {"state": "seen" if doc.get("state") == "seen" else "waiting", "left": left}
