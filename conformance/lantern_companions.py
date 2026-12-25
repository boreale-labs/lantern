"""What a client decides of a server's companions (SPEC.md § 26.3). Standard library only, as lantern_client.py is;
vectors/companions.json holds its cases. What a server decides is in server/companions.py.

- read_companions(document): the items of a list that a client can use;
- to_offer(items, known, refused, by_companion): those it may offer to its user;
- may_redeem(item, uid, presented, vouched): whether the code may go to the server that answered;
- at_new_address(pinned, uid, said, presented, vouched): what it does of another address of a server it has.
"""
import re

MOST, URLS = 16, 4
UID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
ORIGIN = re.compile(r"https://(?:[a-z0-9][a-z0-9.-]{0,252}|\[[0-9a-f:]{2,45}\])(?::([1-9][0-9]{0,4}))?")
HEX64 = re.compile(r"[0-9a-f]{64}")


def origin_ok(url):
    m = ORIGIN.fullmatch(url) if isinstance(url, str) else None
    return bool(m) and int(m.group(1) or 443) < 65536


def read_companions(document):
    """The usable items, in their order (L-26.3-1): one without a uid, a name or an address is left out, and one whose
    `spki` is wrong, never read as one without; an address of another form is left out alone. A uid twice: the first."""
    items = document.get("items") if isinstance(document, dict) else None
    out, seen = [], set()
    for i in items[:MOST] if isinstance(items, list) else []:
        if not isinstance(i, dict) or not isinstance(i.get("uid"), str) or not UID.fullmatch(i["uid"]) or i["uid"] in seen:
            continue
        name, urls = i.get("name"), i.get("urls")
        urls = [u for u in urls[:URLS] if origin_ok(u)] if isinstance(urls, list) else []
        if not isinstance(name, str) or not name.strip() or not urls:
            continue
        if "spki" in i and not (isinstance(i["spki"], str) and HEX64.fullmatch(i["spki"])):
            continue
        seen.add(i["uid"])
        out.append({"uid": i["uid"], "name": name, "urls": urls, **({"spki": i["spki"]} if "spki" in i else {})})
    return out


def to_offer(items, known, refused=(), by_companion=False):
    """The uids to offer (L-26.3-2, L-26.3-4): `known`, those of the servers the device has, the one that names them
    included; `refused`, those its user said no to; `by_companion`, whether the server that names them is itself known
    only as a companion."""
    return [] if by_companion else [i["uid"] for i in items if i["uid"] not in known and i["uid"] not in refused]


def trusted(spki, presented, vouched):
    """Whether a connection is to the server meant: its key is `spki` or, without one, the CA store vouches for it."""
    return presented == spki if spki is not None else vouched


def may_redeem(item, uid, presented, vouched):
    """Whether the invitation's code may be sent (L-26.3-5): `uid`, the handshake's there; `presented`, the SPKI SHA-256
    of the connection's certificate; `vouched`, whether the CA store takes it."""
    return uid == item["uid"] and trusted(item.get("spki"), presented, vouched)


def at_new_address(pinned, uid, said, presented, vouched):
    """What a client does of another address for the server `uid` it has, where the handshake says `said`: "use" it, "ask"
    its user, or "stop" (L-26.3-9, L-26.3-10). `pinned`: the key kept for that uid, None without one."""
    if uid != said or not trusted(pinned, presented, vouched):
        return "stop"
    return "use" if pinned is not None else "ask"
