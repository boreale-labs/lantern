#!/usr/bin/env python3
"""Lantern reference server: a folder of packages, served by the protocol.

    python3 -m server --library DIR [--port 8080] [--users users.json]
    server/lantern_server.py --library DIR ...

A reference, not a product: it shows what SPEC.md asks of a server in
standard-library Python, and passes conformance/run.py.

Apps (SPEC.md § 6): every package below DIR (dot folders, homebrew/ and
cheats/ skipped). A Switch package (.nsp, .nsz, .xci, .xcz, .nup) is identified by
DIR/library.json when it lists the file, otherwise by the `[0100ABCD00010000]`
and `[v196608]` in its name; its title id and type follow from the app id.
A package of another platform (.cia, .vpk, .pkg, .apk: SPEC.md Annex A) is
served only when library.json gives its identity. library.json:

    {"schema": 1, "apps": [
      {"file": "Frostline Tales [0100ABCD00010000][v0].nsp",
       "title_id": "0100ABCD00010000", "app_id": "0100ABCD00010000",
       "type": "base", "version_code": 0, "version_name": "1.0.0",
       "name": "Frostline Tales", "release": "2025-03-14",
       "developer": "Fjord Works", "genres": ["adventure"], "players": {"min": 1, "max": 4},
       "summary": {"en": "Guide a lantern-bearer…", "fr": "Guidez un porteur de lanterne…"}},
      {"file": "android/frostline.apk", "platform": "android",
       "title_id": "org.example.frostlinetales", "version_code": 12, "name": "Frostline Tales"}]}

An .nsz whose NCZ files carry the magic NCZSECT2 or NCZSECT3 (server/ncz.py) says
`requires` `ncz-sparse` or `ncz-lz4`; an entry's own `requires` replaces that.
An .nsp whose name holds `[LZ4]` (any case) is a package stored with the
firmware's compression layer: its app says `requires` `fs-compression` and
`sigpatch` (SPEC.md Annex A.1). A .nup is placed, not installed: its app always
says `requires` `sd-launcher`, in addition to what an entry gives (Annex A.1,
L-A.1-1). An entry may also give `requires` (tokens) and
`includes` ([{"app_id", "version_code"}]) itself, which replace that; the same
game may be listed in several variants (SPEC.md § 6.1).

An entry's other fields (publisher, developer, genres, tags, players,
ratings, languages, summary, description, icon, banner, screenshots, video)
make its title's sheet (feature `titles`, SPEC.md § 7); summary and
description may be one text or one per language; `scores`, `popularity`,
`similar`, `also_on` and `credits` are as § 7.1 writes them.

Homebrew (SPEC.md § 8): every .nro, .ovl, .3dsx, .zip, .apk, .vpk, .pkg and .cia
below DIR/homebrew/. An .nro's name, author and version come from its NACP
(server/nro.py); a homebrew.json next to a package gives the rest:

    {"schema": 1, "id": "org.example.frostline", "build": 10400, "kind": "tool",
     "license": "MIT", "source": "https://code.example.org/noor/frostline",
     "genres": ["puzzle"], "tags": ["journal"], "summary": "…",
     "requires": {"text": "…", "min": {"atmosphere": "1.7.0"}},
     "system_id": "…", "arch": ["aarch64", "armhf"], "signer_sha256": "…",
     "signature": {"alg": "ed25519", "public_key": "…", "value": "…"}}

`kind` is app, game, port, emulator, tool, overlay, sysmodule or theme (an
unknown one is read as app). `genres` come from the titles' list (an entry
with another is not served), `tags` are free words. `requires` (SPEC.md
§ 8.7) is served as given once its known conditions are of their form
(`min.glibc` dotted, `min.ram_mb` an integer, `min.screen` "640x480", `gpu`
a list of gles2, gles3, gl, vulkan): the keys this server does not know are
kept. `arch` is a list (aarch64, armhf, x86, x86_64, riscv64;
none on a Switch, a 3DS, a Vita or a PS4, which have one architecture), `signer_sha256` the
platform's own signing certificate's SHA-256 (Android), `assets_license` an
SPDX expression, `system_id` the platform's own id of the homebrew where it
has one, and
`requires.homebrew` the homebrew it needs: [{"id", "min_build"}]. The NACP
has no integer version: `build` comes from homebrew.json (without one, this
server derives its own from the version, 1.4.2 giving 1004002).

An entry with a package per architecture lists its files under `packages`,
the first one being its `package`, each with its own `arch`, and its own
`signature` when the entry is signed (by the same key):

    {"schema": 1, "id": "org.example.harborlights", "platform": "linux", "build": 20100,
     "packages": [{"file": "harbor-arm.zip", "arch": ["aarch64", "armhf"], "signature": {…}},
                  {"file": "harbor-x86_64.zip", "arch": ["x86_64"], "signature": {…}}]}

The console a Switch homebrew was built for (SPEC.md § 6.1, Annex A.1) is read
in its .nro, its .ovl or its .zip's (server/nro.py): homebrew.json does not
say it. An entry with a build per console lists the others under
`console_packages`, the first one, for the first console, being the entry's
own `file`:

    {"schema": 1, "id": "org.example.lumen", "file": "lumen.nro", "build": 200,
     "console_packages": [{"file": "lumen-switch2.nro"}]}

Linux homebrew (Annex A.6) are zips, `"platform": "linux"` in homebrew.json;
their paths are in the folder the client chose ("/"). A port
groups the rest under `port`:

    {"schema": 1, "id": "org.example.frostline-port", "kind": "port", "build": 300,
     "port": {
       "original": {"name": "Frostline Tales", "year": 2004, "developer": "Fjord Works",
                    "stores": [{"store": "example", "id": "frostline", "url": "https://store.example.org/frostline"}]},
       "engine": {"name": "Lanternlight", "version": "0.3.0", "license": "GPL-2.0-or-later"},
       "data_root": "/switch/frostline/",
       "assets": "user_owned",
       "requires_data": [
         {"path": "frost.pak", "size": 896,
          "accept": [{"label": "1.0", "sha256": "<hex>"}, {"label": "1.1", "md5": "<hex>"}],
          "hint": {"en": "frost.pak, in the folder the game is installed in."}},
         {"one_of": [[{"path": "music.pak", "hint": "…"}], [{"path": "music-demo.pak", "hint": "…"}]],
          "optional": true}]}}

`data_root` is the folder the port expects its data in, under the profile's
areas (/switch/ or /config/ on a Switch); each requires_data path is
relative to it, exact, case included, with its `hint` (required); an
unknown `assets` is served as user_owned. The server never serves those files: a
package that holds one of them, by path or by sha256, is not served.

A .zip's manifest is its files, each at "/" + its name in the archive; one
whose paths break SPEC.md § 8.2 or leave the platform's roots is not
served. A signature is served as given, never made here, and only when it
verifies (server/ed25519.py): a package whose signature does not verify is
not served. Without an id, a homebrew gets `local.<its file's name>`. A
homebrew.json of a newer schema is treated as absent: the packages next to
it are not served, since what it says of them is unknown.

Cheats (SPEC.md § 10): DIR/cheats/[<platform>/]<title id>/<build id>/<source>.txt,
one set per file (the Switch when no platform is named); on a 3DS or a Vita,
whose cheats have no build (Annex A.2, A.3), DIR/cheats/<platform>/<title
id>/<source>.txt, and a set's document has no build_id. With the scope
cheats.write, POST /v1/cheats writes a set there (its source the file's
name, "_" for a space), PUT replaces its text and note, DELETE removes it;
notes are kept in DIR/cheats/index.json. A set is for a build, 1 MiB at
most, and on a Switch or a 3DS holds only [names] and words of 8 hex digits.

Requests (SPEC.md § 11): each account's, kept in the state file; an account
withdraws its own with DELETE. A request is done when its title arrives in
the library; an admin lists every account's (/v1/admin/requests), declines
one with a reason its requester reads, or marks it done; done and declined
are final.

Save backups (SPEC.md § 9): kept under --saves (default DIR/.lantern-saves/),
an index.json and the archives, sent in one request or by resumable upload;
a backup encrypted on the device (§ 9.4) is kept as sent, its first bytes
checked against its scheme's header and key id, never read.

An app's own backups (SPEC.md § 9.5): only with --app-backups open, for the
accounts that hold the scope app_backups; with --app-backups closed, those
kept are read and erased, and no new one is taken. Kept in app-backups/ of the saves'
folder, an index.json and the encrypted bytes as sent; one that does not
begin with its scheme's header and key id is refused, never kept. 10 per
homebrew, platform and device, 8 MiB each and 256 MiB per account at most.

Telemetry (SPEC.md § 5.10): only with --telemetry and the uses its owner
makes of it, for the devices with the scope account; kept in
<library>/.lantern-telemetry.json (telemetry.py), --telemetry-days days
without news (180 by default), and its history --telemetry-history-days (365;
0 without a limit). This server has no page, neither for its owner, who reads
the file, nor for a person to read their history: a real one has both.
Without --telemetry, what was kept is still read and erased, until none is left.
--service-required and --service-proposed name the services (app_backups,
saves) that its owner requires or proposes (SPEC.md § 5.12, none by default),
said in `asks.services`; a pairing that asks the scope of a required one without
naming it in agreed_services gets 403 agreement_required. --saves-closed takes
no new save. --groups relays what an account's devices seal for each
other (SPEC.md § 28), kept in the saves' folder; without it, what was kept is
erased.
--telemetry-required and --telemetry-proposed name the sections and uses that
its owner requires or proposes (none by default): the handshake says them to
every caller in `asks`, a pairing that lacks a required use gets 403
agreement_required, and a device that no longer meets what is required gets it
everywhere but on the handshake, its account and telemetry
(--telemetry-held-from gives the devices paired before a time until then).
With the use rankings, /v1/sections gives the week's rankings (SPEC.md § 6.5), of
the games that --rankings-accounts accounts or more (5) play, have or
downloaded, to the devices of an account.

With --rate-limit, files are sent more slowly, never refused, and what a limit
slows says so (Lantern-Pace, SPEC.md § 6.7): the whole server's to everyone, an
account's to that account alone.

With --queue, so many devices are sent files at a time, and the others wait in
a line that tells each its place (SPEC.md § 25, server/line.py); one that does
not say it can wait gets its bytes slowly. The line is lost with the server.

With --companions, the devices of an account learn of the other servers that the
owner names, and get an invitation there when they ask (SPEC.md § 26,
server/companions.py): the account of the same name must exist there. Revoking a
device here says in the log that it is to be revoked there too.

For when it is away, the server signs permits in advance (SPEC.md § 27, server/offline.py), good for --offline-days days,
which mirrors take, and with --offline-peers the consoles that share. What a device may no longer read is withdrawn at
the next request of that family, whoever makes it.

With --maintenance, the server says that it is in maintenance, or soon will be
(SPEC.md § 4.4): its handshake and its events go on, a file that was under way
does for a while, the scope admin keeps everything, and the rest answers 503.

Events (SPEC.md § 18): /v1/events streams them (Server-Sent Events), and
/v1/changes?since=&wait= long-polls them, from a journal kept in memory,
whose ids are /v1/changes's tokens: a library changed (at a scan), a request
made, done (its title arrived in the library) or withdrawn, a pairing
waiting, a backup kept, a sync collection changed, and shutdown when the
server stops. Each caller gets only what its token may read (a request's
change goes to the scope admin too, with whose it is); a heartbeat every 15
seconds (--heartbeat, 5 to 60), 2 streams per token. --test-heartbeat, for
tests only, writes heartbeats more often than the handshake announces, so
that a test run need not wait for one.

Grants (SPEC.md § 19.3): the server's own Ed25519 key, kept in the state
file ("grant_seed"), signs them; server/peer.py is a reference peer that
takes them. library.json's entries and homebrew.json's packages may give
`mirrors` ([{"url"}], HTTPS, or HTTP on a private network). --source
URL[#SPKI] (again for more, 8 at most) names a mirror that holds the whole
library and asks for a grant (§ 19.7), by its base: each grant's answer
gives the file's address there, a private one only to a caller of a private
network. server/peer.py stands in for one on such a network.

Sync (SPEC.md § 20): each account's wishes and installed items, in
--sync-file (default DIR/.lantern-sync.json), merged by § 20.4's rule,
deletions kept 30 days.

Static libraries (SPEC.md § 21): --export DIR writes the library as files
(server/static.py), then exits.

Differential updates (SPEC.md § 22): every app and homebrew package of 128
KiB to --deltas-max bytes (64 MiB by default; 0 turns the family off) is
cut into chunks by lantern-cdc-1 (server/cdc.py) at the scan that finds it,
once per SHA-256, and carries `chunks`; its index, in canonical JSON, is at
/v1/chunks/sha256/<hex>, and the export holds it. A larger file is cut by
lantern-fixed-1 (§ 22.4) into chunks of 4 MiB, for a client to check it as
it comes.

Browsers (SPEC.md § 2.5): --cors-origin ORIGIN (again for more, or *)
names the origins whose pages may read the server: their requests get
Access-Control-Allow-Origin and the headers a page reads, their preflights
204. None by default. No cookie is ever set or read.

Images (SPEC.md § 7.1): a library.json entry's icon, banner or screenshots
may be a path in the library's folder (media/frostline.png), served on this
server's origin at /v1/media/<sha256>.<ext> for a year; or an HTTPS address
elsewhere, served as external.

Each file is hashed once (SHA-256); the hashes are kept with the server's
uid and secret in a state file (--state, default DIR/.lantern-state.json).
Every file this server reads or writes has a `schema`: one newer than it
knows is treated as absent and never written over, and the keys it does
not know are kept.

Families offered: library, titles, changes, homebrew, cheats, saves,
encrypted_saves, requests, admin, events, peers, sync, deltas and messages (to an account
with the scope), app_backups (likewise, with --app-backups), pickups (likewise, unless --no-pickups), queue (with --queue), companions (with --companions, to a token bound to a device key), offline (likewise, unless --offline-days 0), telemetry (with --telemetry), account (to every device paired), and pairing and signatures
when there are accounts.
Sections stay at 0 without the rankings of telemetry: their routes answer 404.

library.json's and homebrew.json's entries may also give `atlas` (the
game's Atlas id, a Wikidata item such as "Q900001", SPEC.md § 6.1),
`installed_size` (an app's bytes once installed), `min_system` ({"version": "18.1.0", "exact": true}, the
system version the package asks, SPEC.md § 6.1), `consoles` (["switch2"], the consoles the package itself
says it is made for: this server cannot read a package's encrypted meta) and, for a homebrew,
`ratings` ([{"system": "PEGI", "rating": "3"}]), which rating caps read.

Deleting an account (SPEC.md § 5.7): only one the administration API made;
one of users.json gives 409 (remove it there). Its tokens, invitations,
pairings waiting, backups, its apps' too, requests, sync data, activity, messages and
telemetry go with it.

One's own account (SPEC.md § 5.8): /v1/account and its routes, for every
device paired; its devices and activity need the scope account, which an
account has when users.json or the administration API gives it. The activity
(devices signed in and out, downloads, backups, requests) is kept in the
state file ("activity"), --activity-days days (30 by default, 90 at most, 0
for none) and 1,000 items per account at most. A token's last use is kept to
the minute; --revoke, another process, leaves no item.

Messages (SPEC.md § 5.9): between an account with the scope messages and the
accounts with the scope admin, and from these to everyone, through
/v1/messages and /v1/admin/messages; this server has no page to write them
on. Kept as given in the state file ("messages"), --message-days days (90 by
default) and 500 per conversation at most. What an administrator's message may
hold beyond a text (parts.py) is announced and taken, but for what
--message-parts leaves out: quiet, display, rich, image, actions, views. Images
are kept in <library>/.lantern-message-images. Choosing by telemetry whom to
write to is LanternServer.tell_chosen(), which no route calls: that is the work
of a product's page.

Games left for a console (SPEC.md § 23): for an account with the scopes pickups
and library; kept in the state file ("pickups", server/pickups.py), 30 days.
--no-pickups turns them off.

No library (SPEC.md § 6): --no-library offers no game, nor changes, sections,
titles, requests or pickups; homebrew, saves and the rest go on.

Links from a web site (SPEC.md § 24): with accounts, /.well-known/lantern-title
shows a game, and leaves it for the consoles that its user ticks; with
--share-origin ORIGIN (again for more), /.well-known/lantern-share sends the
list of their games to that site, on a press. Without a session here, each asks
for a name and a password (server/links.py).

What the server says of itself (SPEC.md § 4.2): --about FILE, shown to
whoever reaches the server, every field optional:

    {"schema": 1, "provider": "Camille", "text": {"en": "…", "fr": "…"},
     "icon": "logo.png", "website": "https://games.example.org/",
     "account_url": "https://shelf.example.org/account"}

`icon` is a file next to it: a square PNG or JPEG of 64 to 512 pixels a side
and 256 KiB at most (server/icon.py), served at /v1/server/icon/<sha256>.<ext>
without a token. A field that is not as § 4.2 asks is left out, and logged.

Accounts (SPEC.md § 5): without --users, the server is public, every caller
reads the library anonymously, and nobody pairs. With --users FILE:

    {"schema": 1, "public": false, "users": [
      {"name": "lea", "password": "scrypt$131072$8$1$<salt>$<hash>",
       "scopes": ["library", "saves", "cheats"], "state": "active"}]}

`python3 -m server --hash-password` prints a password's hash (scrypt, the
strongest memory-hard function the standard library has; a production server
would use Argon2id). A `pbkdf2-sha256$…` hash from an older version still
verifies, and the server logs that it should be made again: it only reads
this file, so it cannot replace it itself. `state` is
`active` or `frozen`. A password is only ever typed on the server's own
page, /pair: a console gets a token by pairing (SPEC.md § 5.2), which the
user approves there, signed in, with the code the console shows (or that
`verify_complete`, a QR code on the console, fills in), choosing a rating
cap if they want one (§ 5.6). An account with the scope admin may also
approve pairings, list and revoke devices, freeze accounts, make accounts
without a password and invitations, through the administration API
(SPEC.md § 5.5, § 5.7); what it changes is kept in the state file
("accounts", "invitations"), never in users.json. Tokens are kept hashed in
the state file ("tokens"), with the device's public key when it sent one at
pairing, which binds the token: its requests are then signed (SPEC.md
§ 5.4, server/signatures.py). `--bound-only` issues and takes only bound
tokens. `--tokens` lists them and `--revoke ID` revokes one, even while the
server runs. `--token-days N` makes new tokens expire after N days.

Languages (SPEC.md § 2.2): errors' titles and details in the fifteen
languages of Boréale's sites (server/texts.py), as Accept-Language asks; `--motd FILE` gives the handshake's message,
{"schema": 1, "motd": {"en": "…", "fr": "…"}} (or one text). JSON is sent
compressed when the client asks: zstd from Python 3.14 (compression.zstd),
gzip only below it, never br; the suite then warns (SHOULD L-2.1-1). Files
never are (SPEC.md § 2.1).

TLS: give --tls-cert and --tls-key; /pair then shows the short fingerprint
of the key (SPEC.md § 5.3). Without them the server speaks plain HTTP, and
only on a loopback address (127.0.0.0/8, ::1), for testing: SPEC.md § 2.

LAN discovery (SPEC.md § 4.1): --discovery answers Lantern's discovery
datagram on UDP 47115 (--discovery-port to change it), from local addresses
only (not global ones), a few times a second per address. --dns-sd
advertises _lantern._tcp over multicast DNS (server/mdns.py, the standard
library alone), with the TXT keys uid, path and v.
"""
import argparse
import base64
import getpass
import gzip
import hashlib
import hmac
import html
import ipaddress
import json
import math
import os
import random
import re
import secrets
import select
import socket
import ssl
import sys
import threading
import time
import traceback
import unicodedata
import uuid
import zipfile
import zlib
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

try:
    from server import cdc, companions, ed25519, groups, icon, line, links, mdns, ncz, nro, offline, parts, pickups, signatures, telemetry, texts
except ImportError:     # run as server/lantern_server.py
    import cdc
    import companions
    import ed25519
    import groups
    import icon
    import line
    import links
    import mdns
    import ncz
    import nro
    import offline
    import parts
    import pickups
    import signatures
    import telemetry
    import texts

try:                    # Python 3.14 and later: zstd in the standard library (SPEC.md § 2.1)
    from compression import zstd
except ImportError:
    zstd = None

VERSION = "0.12.0"
BASE = "/api/lantern"
FAMILIES = ("library", "titles", "changes", "sections", "homebrew", "saves", "cheats", "requests", "pairing",
            "signatures", "admin", "events", "peers", "sync", "encrypted_saves", "deltas", "account", "messages",
            "app_backups", "telemetry", "pickups", "queue", "companions", "offline", "groups")
OFFERED = {"library": 1, "titles": 1, "changes": 1, "homebrew": 1, "saves": 1, "cheats": 1,
           "requests": 1, "admin": 1, "events": 1, "peers": 1, "sync": 1, "encrypted_saves": 1,
           "deltas": 1, "account": 1, "messages": 1, "app_backups": 1, "telemetry": 1,
           "sections": 1, "pickups": 1, "queue": 1, "companions": 1, "offline": 1, "groups": 1}  # the schema written
# The families that a server with no library offers to nobody (--no-library): a server must do so for the first
# three (SPEC.md § 6); this one knows no title, takes no request and keeps no pickup without a game.
OF_GAMES = ("library", "changes", "sections", "titles", "requests", "pickups")
SCOPE_OF = {"files": "library", "library": "library", "titles": "library", "changes": "library", "homebrew": "library",
            "deltas": "library",
            "saves": "saves", "cheats": "cheats", "cheats.write": "cheats.write", "requests": "requests",
            "admin": "admin", "peers": "library", "sync": "sync.read", "sync.write": "sync.write",
            "encrypted_saves": "saves", "account.read": "account", "messages": "messages",
            "app_backups": "app_backups", "telemetry": "account", "sections": "library",
            "pickups": "pickups", "queue": "library", "companions": "library", "offline": "library",
            "groups": "groups"}
# The family of features (SPEC.md § 4.2) whose routes a finer name stands for in ROUTES.
FAMILY_OF = {"files": "library", "cheats.write": "cheats", "sync.write": "sync", "account.read": "account"}
# Events (SPEC.md § 18): who may read each event, by the scope it needs; ready, maintenance and
# shutdown go to every stream.
EVENT_SCOPES = {"library": "library", "request": "requests", "save": "saves", "pairing": "admin", "sync": "sync.read",
                "message": "messages", "pickup": "pickups", "turn": "library"}
HEARTBEAT = 15          # limits.heartbeat: seconds between two heartbeats at most (5 to 60)
EVENT_STREAMS = 2       # limits.event_streams: streams a token (or an anonymous address) holds at once
WAIT_LIMIT = 60         # limits.wait: the longest wait of a long poll (30 to 300)
STREAM_MAX = 3600       # a stream ends after an hour; its client connects again with Last-Event-ID
RETRY_MS = 5000         # the stream's retry field
EVENTS_LIMIT = 10000    # events kept for Last-Event-ID and long polls; older ids are gone
# Peers (SPEC.md § 19): a grant's lifetime, at most 900 seconds; mirrors per file.
GRANT_LIFETIME = 600
# One's own account (SPEC.md § 5.8).
ACTIVITY_DAYS = 30      # limits.activity_days: days an item is kept (0 to 90)
ACTIVITY_LIMIT = 1000   # items kept per account; the oldest go first
# Messages (SPEC.md § 5.9), in the limits of the handshake.
MESSAGE_SIZE = 2048     # bytes of UTF-8 in a body (512 to 4096)
MESSAGES_PER_MINUTE = 10
MESSAGES_PER_DAY = 100
MESSAGES_KEPT = 500     # per conversation; the announcements apart
MESSAGE_DAYS = 90       # 1 to 365
MESSAGE_PARTS = ("quiet", "display", "rich", "image", "actions", "views")    # beyond a text; each can be turned off
SEEN_AT_ONCE = 100
IMAGE_WAIT = 86400      # seconds an image that no message holds is kept (L-5.9-36)
SHA256 = re.compile(r"^[0-9a-f]{64}$")
CLIENT_ID = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
LANGUAGE_TAG = re.compile(r"^(?=.{2,35}$)[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*$")
MIRRORS_LIMIT = 8
PRIVATE_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7",
                                                  "fe80::/10")]
LINK_NETS = [ipaddress.ip_network("169.254.0.0/16")]   # a link between two devices: HTTPS alone (SPEC.md § 19.8)
# Differential updates (SPEC.md § 22): the files this server cuts into chunks, by size; a smaller one gains
# nothing, a larger one takes this pure Python too long at a scan (its clients then read it whole).
DELTAS_MIN = 128 << 10
DELTAS_MAX = 64 << 20
# Browsers (SPEC.md § 2.5): what a preflight may ask for, and what a page may read of an answer.
CORS_METHODS = "GET, HEAD, POST, PUT, PATCH, DELETE"
CORS_HEADERS = ("Authorization", "Content-Type", "Content-Digest", "Signature", "Signature-Input", "Accept-Schema",
                "Lantern-Platform", "Lantern-Save-Kind", "Lantern-Save-Slot", "Lantern-Game-Version",
                "Lantern-Profile", "Lantern-Note", "Lantern-Save-Encryption",
                "Lantern-Save-Parents", "Lantern-Save-Sealed", "Lantern-App-Backup-Parts",
                "Lantern-App-Version", "Upload-Offset", "If-Match",
                "If-None-Match", "If-Range", "Range", "Last-Event-ID", "Lantern-Queue")
MAINTENANCE_LONGEST = 86400     # seconds of a maintenance without an end (SPEC.md § 4.4)
MAINTENANCE_GRACE = 900         # seconds for which the files begun before it go on
MAINTENANCE_FRESH = 600         # a file read that long before it was not under way any more
MAINTENANCE_SPREAD = 60         # seconds over which the clients come back
MAINTENANCE_TEXT = 512          # bytes of its text (SPEC.md § 13)
MAINTENANCE_READS = 4096        # files under way that are remembered
QUEUE_SLOW = 64 << 10    # bytes per second to a device that waits and cannot say it (L-25.1-5)
PACE_FRESH = 10         # seconds for which a limit that held bytes back is said to (SPEC.md § 6.7)
CORS_EXPOSED = ("Date", "ETag", "Content-Range", "Accept-Ranges", "Repr-Digest", "Retry-After", "WWW-Authenticate",
                "Accept-Signature", "Upload-Offset", "Upload-Length", "Lantern-Chunk-Size", "Allow", "Deprecation", "Sunset", "Link",
                "Lantern-Pace")
CORS_MAX_AGE = 600
ORIGIN = re.compile(r"^https?://[A-Za-z0-9.-]+(?::[0-9]{1,5})?$|^https?://\[[0-9A-Fa-f:.]+\](?::[0-9]{1,5})?$")
# Images on this server's origin (SPEC.md § 7.1): content-addressed, served for a year.
IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
IMAGE_LIMIT = 4 << 20
IMAGE_CACHE = "max-age=31536000, immutable"
ICON_EXT = {"image/png": "png", "image/jpeg": "jpg"}    # the server's own icon (SPEC.md § 4.2)
HSTS_AGE = 31536000     # a year; SPEC.md § 2 asks for six months at least
# Sync (SPEC.md § 20).
SYNC_COLLECTIONS = ("wishes", "installed")
SYNC_ITEMS = 10000      # limits.sync_items
SYNC_WRITE = 1000       # items in one write (SPEC.md § 13)
TOMBSTONE_DAYS = 30     # deletions kept at least this long (SPEC.md § 20.5)
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")   # until (SPEC.md § 5.11)
UPDATED = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(\.\d{1,3})?Z$")
# End-to-end encrypted saves (SPEC.md § 9.4).
E2E_SCHEME = "lantern-save-e2e-1"
E2E_MAGIC = b"LTNE2E01"
KEY_ID = re.compile(r"^[0-9a-f]{16}$")
# An app's own backups (SPEC.md § 9.5).
APP_E2E_SCHEME = "lantern-app-e2e-1"
APP_E2E_MAGIC = b"LTNAPP01"
APP_BACKUP_LEAST = 104          # a header, and an empty chunk's tag
APP_BACKUP_PARTS = ("optional", "proposed", "required")    # limits.app_backup_parts; None: none is taken
APP_PART_ID = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
APP_VERSION = re.compile(r"[!-~](?:[ -~]{0,62}[!-~])?\Z")
APP_BACKUP_SIZE = 8 << 20       # limits.app_backup_size (1 to 64 MiB)
APP_BACKUPS_KEPT = 10           # limits.app_backups_kept: per homebrew, platform and device
APP_BACKUPS_TOTAL = 256 << 20   # bytes kept per account: 413 beyond, nothing dropped for it
RANKING_TITLES = {"most-played": "Most played", "rising": "Rising", "most-installed": "Most installed",
                  "most-downloaded": "Most downloaded"}
TELEMETRY_TITLES = {400: "Bad request", 403: "Forbidden", 410: "Stopped", 413: "Too large"}
PAGE_LIMIT = 500        # limits.page_size
PAGE_DEFAULT = 100
BODY_LIMIT = 1 << 20    # a request document, well under SPEC.md § 13's 32 MiB
DEPTH_LIMIT = 16        # a request document's nesting (SPEC.md § 13)
DRAIN_LIMIT = 4 << 20   # a body left unread is read and dropped up to this, else the connection is closed
JOURNAL_LIMIT = 10000   # changes kept for /v1/changes and /v1/titles/changes; older tokens are gone
CURSOR_LIMIT = 10000    # cursors kept; older ones are gone
TITLES_AT_ONCE = 100    # SPEC.md § 7.2
Q_LIMIT = 256           # a listing's q, in bytes (SPEC.md § 6.2)
CHEAT_LIMIT = 1 << 20   # SPEC.md § 10
CHEAT_BODY = 3 << 20    # a cheat set's document: its text, escaped in JSON
CHEAT_SOURCE = re.compile(r"^[^\W_](?:[^\W_]|[ .'()-]){0,63}(?<! )$")   # a source, a file's name: no "_", "/" or "."-first
HEX_DIGITS = frozenset("0123456789abcdefABCDEF")
B64URL_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
def cheat_line_ok(line):
    """A line of a cheat set (Annex A): empty, a [name] or {name} of 255 characters at most, or words of 8 hex digits.
    Plain string tests rather than one regular expression: a line is user data."""
    line = line.strip()
    if not line:
        return True
    for opening, closing in ("[]", "{}"):
        if line[0] == opening:
            return line[-1] == closing and len(line) <= 257 and closing not in line[1:-1]
    return all(len(word) == 8 and HEX_DIGITS.issuperset(word) for word in line.split())


CHEAT_HEX = ("switch", "3ds")   # Atmosphère's and Luma3DS's formats: names in brackets, hex words (Annex A)
REQUESTS_OPEN = 1000    # open requests per account
MANIFEST_LIMIT = 4096   # SPEC.md § 8.2
SAVE_BODY = 8 << 20     # limits.save_body
SAVE_SIZE = 1 << 30     # limits.save_size
SAVE_CHUNK = 1 << 20    # an upload's chunk_size
SAVES_KEPT = 10         # limits.saves_kept_per_title
SAVES_TOTAL = 2 << 30   # limits.saves_total_size: what an account's save backups take in all (SPEC.md § 9.6)
SEAL_MAGIC = b"LTNSEAL1"
SEALED_CHARS, SEALED_LEAST = 1536, 104      # a sealed block in Base64 at most, decoded at least
UPLOAD_HOURS = 24       # an upload not finished by then is gone
ID16 = re.compile(r"^[0-9A-F]{16}$")
PLATFORM = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")         # SPEC.md § 4.3
CORE_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")            # SPEC.md § 6.1
WORD = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
HOMEBREW_ID = re.compile(r"^(?=.{1,128}$)[a-z][a-z0-9_-]*(?:\.[a-z0-9][a-z0-9_-]*)+$")
BUILD_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
DOTTED = re.compile(r"^[0-9]+(?:\.[0-9]+){0,3}$")
TID_IN_NAME = re.compile(r"\[([0-9A-Fa-f]{16})\]")
VERSION_IN_NAME = re.compile(r"\[v(\d+)\]")
LZ4_IN_NAME = re.compile(r"\[LZ4\]", re.IGNORECASE)    # a plain .nsp stored with the firmware's compression layer
FORMAT_WORD = re.compile(r"^[a-z0-9]{1,16}$")            # a package format (SPEC.md § 6.1)
REQUIRES_TOKEN = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")  # a token of an app's requires (SPEC.md § 6.1)
REQUIRES_MAX, INCLUDES_MAX, ARRAY_MAX = 8, 16, 16        # requires, includes (§ 6.1); formats, satisfies (§ 6.3)
SWITCH_LZ4 = ["fs-compression", "sigpatch"]             # what a [LZ4] .nsp takes (SPEC.md Annex A.1)
# The profiles of SPEC.md's Annex A, as far as this server needs them: the
# id's form, the types and formats of apps, whether a newer base replaces the
# old one (§ 6.3), and for homebrew, each format's place (a single file's
# path, None for an archive and its manifest, "system" for a package the
# platform's installer installs), the roots a manifest may write to, and the
# areas a port's data_root may lie in (which the user approves once).
PROFILES = {
    "switch": {"id": ID16, "title": re.compile(r"^[0-9A-F]{12}[02468ACE]000$"), "types": ("base", "update", "dlc"), "formats": ("nsp", "nsz", "xci", "xcz", "nup"),
               "build_id": re.compile(r"^[0-9A-F]{1,64}$"), "homebrew": {"nro": "/switch/{id}/{id}.nro", "ovl": "/switch/.overlays/{file}", "zip": None},
               "roots": ("/switch/{id}/", "/config/{id}/", "/atmosphere/", "/switch/.overlays/"),
               "areas": ("/switch/", "/config/")},
    "3ds": {"id": re.compile(r"^0004(0000|0002|000E|008C)[0-9A-F]{8}$"), "title": re.compile(r"^0004000[02][0-9A-F]{8}$"),
            "types": ("base", "update", "dlc"), "formats": ("cia",), "build_id": None,
            "homebrew": {"3dsx": "/3ds/{id}/{id}.3dsx", "zip": None, "cia": "system"}, "roots": ("/3ds/{id}/", "/luma/", "/boot.firm", "/boot.3dsx", "/gm9/"),
            "areas": ("/3ds/",)},
    "vita": {"id": re.compile(r"^[A-Z0-9]{9}$|^[A-Z]{2}[0-9]{4}-[A-Z0-9]{9}_[0-9]{2}-[A-Z0-9]{16}$"),
             "title": re.compile(r"^[A-Z0-9]{9}$"), "types": ("base", "update", "dlc"), "formats": ("vpk",),
             "build_id": None,
             "homebrew": {"vpk": "system"}, "roots": ()},
    "ps4": {"id": re.compile(r"^[A-Z]{4}[0-9]{5}$|^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_[0-9]{2}-[A-Z0-9]{16}$"),
            "title": re.compile(r"^[A-Z]{4}[0-9]{5}$"), "types": ("base", "update", "dlc"), "formats": ("pkg",),
            "homebrew": {"pkg": "system"}, "roots": ()},
    "android": {"id": re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$"), "types": ("base",),
                "formats": ("apk",), "replaces": True, "homebrew": {"apk": "system"}, "roots": (), "cheats": False},
    # Linux (Annex A.6): homebrew only; apps follow the core's rules, as on an
    # open platform. "/" is the folder the client chose: "/<id>/" needs no
    # consent, the rest of it does; a port's data lies anywhere in it.
    "linux": {"id": None, "types": None, "formats": None, "homebrew": {"zip": None}, "roots": ("/",),
              "areas": ("/",), "cheats": False},
}
NO_BUILD = tuple(p for p, prof in PROFILES.items() if "build_id" in prof and prof["build_id"] is None)  # cheats per game
APP_EXT = {f: p for p, prof in PROFILES.items() for f in prof["formats"] or ()}   # nsp -> switch, apk -> android…
HOMEBREW_EXT = {"nro": "switch", "ovl": "switch", "zip": "switch", "3dsx": "3ds", "cia": "3ds", "vpk": "vita", "pkg": "ps4",
                "apk": "android"}
GENRES = ("action", "adventure", "rpg", "strategy", "simulation", "sports", "racing", "puzzle", "platformer",
          "shooter", "fighting", "music", "party", "education", "other")
GPU = ("gles2", "gles3", "gl", "vulkan")    # requires.gpu (SPEC.md § 8.7)
SCREEN = re.compile(r"^[1-9][0-9]{0,5}x[1-9][0-9]{0,5}$")
REQUIRES_KEYS = ("text", "min", "gpu", "homebrew")     # requires' keys this server reads; others are kept as given
TAGS_LIMIT = 32         # SPEC.md § 13
DOTTED_KEYS = ("glibc", "firmware", "atmosphere", "luma", "goldhen", "sdk")    # requires.min's dotted versions
KINDS = ("app", "game", "port", "emulator", "tool", "overlay", "sysmodule", "theme")   # unknown: app
ARCH = re.compile(r"^[a-z0-9_]{1,32}$")     # aarch64, armhf, x86, x86_64, or a later one (SPEC.md § 8.2)
ONE_ARCH = ("switch", "3ds", "vita", "ps4")  # profiles of one architecture: no arch (Annex A)
PACKAGES_LIMIT = 16     # a homebrew's packages (SPEC.md § 13)
CONSOLES = {"switch": ("switch1", "switch2")}   # the profiles that name several consoles (Annex A)
CONSOLE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
CONSOLES_LIMIT = 8      # an app's or a package's consoles, a homebrew's console_packages (SPEC.md § 13)
ASSETS = ("included", "demo_included", "free_external", "user_owned")    # unknown: user_owned (§ 8.6)
DATA_LIMIT = 256        # files a port's requires_data names, alternatives included (SPEC.md § 13)
ACCEPT_LIMIT = 32       # accepted versions of one data file (SPEC.md § 13)
SLOT = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
HASH_FORMS = {"sha256": 64, "sha1": 40, "md5": 32}  # an accepted version's hashes, lower-case hex
SPDX = re.compile(r"^[A-Za-z0-9.+:() -]{1,256}$")
SAVE_KINDS = ("account", "device", "bcat", "cache", "other")
RATING_SYSTEM = re.compile(r"^[A-Z][A-Z0-9-]{1,15}$")
CHUNK = 1 << 20
SCOPES = ("library", "saves", "cheats", "cheats.write", "requests", "admin", "sync.read", "sync.write", "account",
          "messages", "app_backups", "pickups", "groups")
DISCOVERY_PORT = 47115
DATAGRAM_LIMIT = 1200   # SPEC.md § 4.1, § 13
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # 5 bits a symbol; no 0, O, 1 or I
CODE_SYMBOLS = 8        # 40 bits
PAIR_EXPIRES = 600      # seconds a code lives (SPEC.md § 5.2: 10 minutes at most)
PAIR_INTERVAL = 5       # seconds between polls
PAIR_RATE = (30, 60.0)          # pairing requests per address, per window
PAIR_ATTEMPTS = (10, 600.0)     # failed sign-ins or codes on /pair per address, per window
PENDING_LIMIT = 1000            # pairings waiting at once
INVITATION_SYMBOLS = 16         # 80 bits (SPEC.md § 5.5)
INVITATION_DAYS = 30            # an invitation lives 30 days at most
INVITATIONS_LIMIT = 1000        # invitations kept at once
ACCOUNT_NAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
ATLAS = re.compile(r"^Q[1-9][0-9]{0,15}$")     # an Atlas id: a Wikidata item (SPEC.md § 6.1)
# Rating caps (SPEC.md § 5.6): each system's ratings, and the age each one means.
RATING_AGES = {
    "PEGI": {"3": 3, "7": 7, "12": 12, "16": 16, "18": 18},
    "ESRB": {"EC": 3, "E": 6, "E10+": 10, "T": 13, "M": 17, "AO": 18},
    "CERO": {"A": 0, "B": 12, "C": 15, "D": 17, "Z": 18},
    "USK": {"0": 0, "6": 6, "12": 12, "16": 16, "18": 18},
    "ACB": {"G": 0, "PG": 8, "M": 15, "MA15+": 15, "R18+": 18, "X18+": 18},
    "CLASSIND": {"L": 0, "10": 10, "12": 12, "14": 14, "16": 16, "18": 18},
    "GRAC": {"ALL": 0, "12": 12, "15": 15, "18": 18},
}
# check_password() against this when the name is unknown, so that it takes as long.
NO_USER = "scrypt$131072$8$1$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


def log(msg):
    print(f"lantern: {msg}", file=sys.stderr, flush=True)


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64url(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def clip(text, limit=512):
    """A string cut to `limit` UTF-8 bytes on a character boundary (SPEC.md § 13)."""
    return text.encode()[:limit].decode(errors="ignore")


def fold(text):
    """Text as SPEC.md § 2.3 compares names: Unicode's canonical caseless match (NFD, default case folding,
    NFD), so that "É" and "é", "ß" and "ss" are the same."""
    return unicodedata.normalize("NFD", unicodedata.normalize("NFD", text).casefold())


def plain(value, limit=512):
    """A string from a file this server reads, without control characters and cut to `limit`; None otherwise."""
    if not isinstance(value, str):
        return None
    value = "".join(c for c in value if ord(c) >= 32 and ord(c) != 127 or c == "\n").strip()
    return clip(value, limit) or None


def utc(ns):
    return datetime.fromtimestamp(ns / 1e9, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_utc(offset=0.0):
    return utc(time.time_ns() + int(offset * 1e9))


def is_int(value, top=1 << 64):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < top


# A local network address (SPEC.md § 2.6): where a server may answer in plain HTTP, when its owner says so.
LAN_NETS = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "::1/128", "10.0.0.0/8", "172.16.0.0/12",
                                              "192.168.0.0/16", "100.64.0.0/10", "fc00::/7", "fe80::/10")]


def is_local_address(address):
    """True for a local network address (SPEC.md § 2.6); False for any other, and for a name."""
    try:
        ip = ipaddress.ip_address(str(address).split("%")[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return any(ip.version == net.version and ip in net for net in LAN_NETS)


def is_loopback(host):
    """True for 127.0.0.0/8, ::1 and names that resolve only to them."""
    host = host.strip("[]")
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
    except (OSError, UnicodeError):
        return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_loopback for i in infos)


def der(data, pos):
    """(content start, content end, tag) of the DER element at `pos`."""
    tag, length, pos = data[pos], data[pos + 1], pos + 2
    if length & 0x80:
        n = length & 0x7F
        length, pos = int.from_bytes(data[pos:pos + n], "big"), pos + n
    return pos, pos + length, tag


def spki_sha256(cert_pem):
    """The SHA-256 of a certificate's SubjectPublicKeyInfo (SPEC.md § 5.3), hex."""
    first = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", cert_pem, re.DOTALL)
    data = ssl.PEM_cert_to_DER_cert(first.group(0))
    start, _, _ = der(data, 0)              # Certificate
    pos, end, _ = der(data, start)          # TBSCertificate
    fields = []
    while pos < end:
        _, after, tag = der(data, pos)
        fields.append((pos, after, tag))
        pos = after
    if fields[0][2] == 0xA0:                # [0] version
        fields = fields[1:]
    begin, after, _ = fields[5]             # serial, signature, issuer, validity, subject, SPKI
    return hashlib.sha256(data[begin:after]).hexdigest()


def short_fingerprint(sha256_hex):
    """The first 16 hex digits, upper-case, in groups of 4 (SPEC.md § 5.3)."""
    return " ".join(sha256_hex[i:i + 4].upper() for i in range(0, 16, 4))


class Limiter:
    """At most `count` events per `window` seconds for each key (an address)."""

    def __init__(self, count, window):
        self.count, self.window, self.events, self.lock = count, window, {}, threading.Lock()

    def wait(self, key):
        """Seconds to wait before the next event, 0 when it may happen now."""
        now = time.monotonic()
        with self.lock:
            kept = [t for t in self.events.get(key, ()) if now - t < self.window]
            self.events[key] = kept
            if len(self.events) > 10000:
                self.events = {k: v for k, v in self.events.items() if v and now - v[-1] < self.window}
            return max(1, math.ceil(self.window - (now - kept[0]))) if len(kept) >= self.count else 0

    def record(self, key):
        with self.lock:
            self.events.setdefault(key, []).append(time.monotonic())

    def hit(self, key):
        wait = self.wait(key)
        if not wait:
            self.record(key)
        return wait


def slow_down(wait, detail):
    return Problem(429, "slow_down", "Slow down", detail, {"Retry-After": str(int(wait))})


def derive(app_id):
    """(title_id, type) of a Switch app id: base ...000, update ...800, add-on otherwise; a Switch 2 Edition's
    program id (04..., its lowest 13 bits 1 to 7FF) is the base of the first Switch game 01... (SPEC.md Annex A.1)."""
    n = int(app_id, 16)
    low = n & 0x1FFF
    if n >> 56 == 0x04 and 0 < low < 0x800:
        return f"{(n & ~0x1FFF) - (0x03 << 56):016X}", "base"
    kind = "base" if low == 0 else "update" if low == 0x800 else "dlc"
    return f"{n & ~0x1FFF:016X}", kind


def title_id_ok(platform, title_id):
    """A title id of the core's form (SPEC.md § 6.1) and of its profile's, when there is one
    (on a Switch, a base game's id: Annex A.1). None on the web, which has nothing to install (Annex A.7)."""
    if platform == "web":
        return False
    profile = PROFILES.get(platform)
    pattern = profile and (profile.get("title") or profile["id"])
    return isinstance(title_id, str) and bool(CORE_ID.fullmatch(title_id)) and (
        pattern is None or bool(pattern.fullmatch(title_id)))


def app_id_ok(platform, app_id):
    """An app id of the core's form and of its profile's (Annex A)."""
    pattern = (PROFILES.get(platform) or {}).get("id")
    return isinstance(app_id, str) and bool(CORE_ID.match(app_id)) and (pattern is None or bool(pattern.match(app_id)))


def device_path_ok(path):
    """A path on the device as SPEC.md § 8.2 wants it."""
    if not isinstance(path, str) or not path.startswith("/") or len(path.encode()) > 1024:
        return False
    parts = path[1:].split("/")
    return all(p and p not in (".", "..") and len(p.encode()) <= 255
               and not any(c in '\\:"' or ord(c) < 32 or ord(c) == 127 for c in p) for p in parts)


def manifest_digest(manifest):
    """The SHA-256 of a manifest's canonical form (SPEC.md § 8.2)."""
    entries = sorted(manifest, key=lambda e: e["path"].encode())
    canonical = "[" + ",".join('{"path":%s,"sha256":"%s","size":%d}' % (  # noqa: UP031 - the canonical bytes, spelled out
        json.dumps(e["path"], ensure_ascii=False), e["sha256"], e["size"]) for e in entries) + "]"
    return hashlib.sha256(canonical.encode()).hexdigest()


def hex_of(value, length):
    return isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value)


def https_url(value):
    """An absolute HTTPS URL; a malformed one (an unclosed IPv6 bracket…) is none, never an error."""
    if not (isinstance(value, str) and len(value) <= 4096):
        return False
    try:
        u = urlsplit(value)
    except ValueError:
        return False
    return u.scheme == "https" and bool(u.netloc)


def data_file_problem(d, root):
    """Why one file of a port's requires_data breaks SPEC.md § 8.1, or None:
    {path, size?, accept?: [{sha256?, sha1?, md5?, label}], hint?, optional?},
    the path relative to data_root, exact, case included."""
    if not isinstance(d, dict):
        return "a data file is not an object"
    path = d.get("path")
    if not isinstance(path, str) or path.startswith("/") or not device_path_ok(root + path):
        return f"{str(path)[:80]!r} is not a path relative to data_root (SPEC.md § 8.2)"
    accept = d.get("accept", [])
    if not isinstance(accept, list) or len(accept) > ACCEPT_LIMIT:
        return f"{path[:80]!r}: accept is a list of {ACCEPT_LIMIT} versions at most"
    for a in accept:
        if not (isinstance(a, dict) and plain(a.get("label"), 120)):
            return f"{path[:80]!r}: each accepted version has its label"
        hashes = [k for k in HASH_FORMS if k in a]
        if not hashes or not all(hex_of(a[k], HASH_FORMS[k]) for k in hashes):
            return f"{path[:80]!r}: an accepted version gives sha256, sha1 or md5, in lower-case hex"
    if "size" in d and not is_int(d["size"]):
        return f"{path[:80]!r}: size is an integer"
    if "optional" in d and not isinstance(d["optional"], bool):
        return f"{path[:80]!r}: optional is true or false"
    if localizable(d.get("hint")) is None:
        return f"{path[:80]!r}: hint, where the user finds it, is a text, or one per language"
    return None


def clean(value, key=None):
    """A copy of a document from a file, its texts without control characters
    and within SPEC.md § 13's limits; paths, urls and hashes kept exact."""
    if isinstance(value, dict):
        return {k: clean(v, k) for k, v in value.items() if isinstance(k, str)}
    if isinstance(value, list):
        return [clean(v, key) for v in value]
    if isinstance(value, str) and key not in ("path", "data_root", "url", "source", "sha256", "sha1", "md5"):
        return plain(value, 512 if key == "name" else 120 if key == "label" else 4096) or ""
    return value


def data_files(items):
    """Every file a requires_data names, those of each alternative included."""
    for d in items:
        if isinstance(d, dict) and "one_of" in d:
            for option in d["one_of"]:
                yield from option
        else:
            yield d


def port_problem(port, areas):
    """Why a port's object breaks SPEC.md § 8.1, or None."""
    if not isinstance(port, dict):
        return "no port object"
    original, engine = port.get("original"), port.get("engine")
    if not (isinstance(original, dict) and plain(original.get("name"))):
        return "original names the game"
    if "year" in original and not (is_int(original["year"]) and 1950 <= original["year"] <= 2200):
        return "original.year is a year"
    stores = original.get("stores", [])
    if not (isinstance(stores, list) and len(stores) <= 32 and all(
            isinstance(x, dict) and isinstance(x.get("store"), str) and PLATFORM.match(x["store"])
            and https_url(x.get("url")) and ("id" not in x or plain(x["id"], 128)) for x in stores)):
        return "original.stores is a list of {store, id?, url}, an HTTPS url each"
    title = original.get("title")
    if title is not None and not (isinstance(title, dict) and PLATFORM.match(str(title.get("platform", "")))
                                  and title_id_ok(title["platform"], title.get("title_id"))):
        return "original.title is {platform, title_id}, of that platform's form"
    if not (isinstance(engine, dict) and plain(engine.get("name"))):
        return "engine names the engine"
    if "source" in engine and not https_url(engine["source"]):
        return "engine.source is an HTTPS url"
    if "license" in engine and not (isinstance(engine["license"], str) and SPDX.match(engine["license"])):
        return "engine.license is an SPDX expression"
    root = port.get("data_root")
    if not (isinstance(root, str) and root.endswith("/") and device_path_ok(root[:-1])):
        return f"data_root {str(root)[:80]!r} is not a folder's path (SPEC.md § 8.2)"
    if not any(root.startswith(a) and root != a for a in areas):
        return f"data_root {root[:80]!r} is not under " + (", ".join(areas) or "an area of this platform")
    items = port.get("requires_data", [])
    if not isinstance(items, list):
        return "requires_data is not a list"
    count = 0
    for d in items:
        if isinstance(d, dict) and "one_of" in d:
            options = d["one_of"]
            if not (isinstance(options, list) and 2 <= len(options) <= 16
                    and all(isinstance(o, list) and 1 <= len(o) <= 64 for o in options)):
                return "one_of is a list of 2 to 16 alternatives, each a list of 1 to 64 files"
            if "optional" in d and not isinstance(d["optional"], bool):
                return "a group's optional is true or false"
            files = [f for o in options for f in o]
            if any(isinstance(f, dict) and "one_of" in f for f in files):
                return "one_of does not nest"
        else:
            files = [d]
        for f in files:
            problem = data_file_problem(f, root)
            if problem:
                return problem
        count += len(files)
    if count > DATA_LIMIT:
        return f"{count} data files, above {DATA_LIMIT}"
    plain_paths = [d["path"] for d in items if "one_of" not in d]
    groups = [plain_paths] + [plain_paths + [f["path"] for f in o] for d in items if "one_of" in d for o in d["one_of"]]
    for paths in groups:
        if len(set(paths)) != len(paths):
            return "a data path twice"
    return None


def signed_bytes(doc, package=None):
    """The bytes an author signs (SPEC.md § 8.4), over the entry's package or another of its packages."""
    p = package or doc["package"]
    return ('{"build":%d,"id":"%s","manifest_sha256":"%s","platform":"%s","purpose":"lantern-homebrew-1",'  # noqa: UP031 - the canonical bytes, spelled out
            '"sha256":"%s"}' % (doc["build"], doc["id"], p["manifest_sha256"], doc["platform"], p["sha256"])).encode()


def packages_of(doc):
    """Every package of a homebrew: its own, those for other architectures, those for other consoles (§ 8.2)."""
    return [doc["package"], *doc.get("packages", []), *doc.get("console_packages", [])]


def build_of(version):
    """This server's own `build` for a homebrew that gives none: 1.4.2 is 1004002 (SPEC.md § 8.1)."""
    parts = re.findall(r"\d+", version or "")[:3]
    parts = [min(int(p), 999) for p in parts] + [0] * (3 - len(parts))
    return parts[0] * 1000000 + parts[1] * 1000 + parts[2]


def languages(header):
    """The tags of an Accept-Language, best first."""
    prefs = []
    for i, part in enumerate((header or "").split(",")):
        tag, _, params = part.strip().partition(";")
        q = 1.0
        m = re.search(r"q\s*=\s*([0-9.]+)", params)
        if m:
            try:
                q = float(m.group(1))
            except ValueError:
                q = 0.0
        if tag and tag != "*" and q > 0:
            prefs.append((-q, i, tag.lower()))
    return [t for _, _, t in sorted(prefs)]


def localized(value, prefs):
    """(text, language) of a text given once or per language, for the client's languages."""
    if isinstance(value, str):
        return value, None
    if not value:
        return None, None
    by_tag = {k.lower(): k for k in value}
    for tag in prefs + ["en"]:
        if tag in by_tag:
            return value[by_tag[tag]], by_tag[tag]
        primary = tag.split("-")[0]
        found = next((k for t, k in by_tag.items() if t.split("-")[0] == primary), None)
        if found:
            return value[found], found
    first = next(iter(value))
    return value[first], first


def localizable(value, limit=4096):
    """A text from a file: one string, or one per language; None when neither."""
    if isinstance(value, str):
        return plain(value, limit)
    if isinstance(value, dict):
        out = {k: plain(v, limit) for k, v in value.items() if isinstance(k, str) and 0 < len(k) <= 35}
        return {k: v for k, v in out.items() if v} or None
    return None


def image(value):
    """An image from a file: an absolute URL elsewhere, served as `external` (SPEC.md § 7.1)."""
    if https_url(value):
        return {"url": value, "external": True}
    return None


def device_name(value):
    """A device's name as its user gives it (SPEC.md § 5.2, § 5.8), or a 400."""
    if not (isinstance(value, str) and value.strip() and len(value.encode()) <= 512
            and not any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise bad_request("device is the device's name, 512 bytes at most, without control characters.")
    return value.strip()


def client_app(value):
    """What a client says of itself, {"name", "version"} (SPEC.md § 5.2); None without it, or a 400."""
    if value is None:
        return None
    names = [value.get(k) for k in ("name", "version")] if isinstance(value, dict) else [None]
    if not all(isinstance(v, str) and v.strip() and len(v.encode()) <= 512
               and not any(ord(c) < 32 or ord(c) == 127 for c in v) for v in names):
        raise bad_request("app is {name, version}, two texts of 512 bytes at most, without control characters.")
    return {"name": names[0].strip(), "version": names[1].strip()}


def read_about(path):
    """What --about's file says of the server (SPEC.md § 4.2): {"provider"?, "text"?, "website"?, "account_url"?,
    "icon"? (its bytes and what describes them)}, without the fields it may not carry."""
    doc = read_versioned(path, "about file") or {}
    about = {"provider": plain(doc.get("provider")), "text": localizable(doc.get("text"), 4096)}
    for k in ("website", "account_url"):
        about[k] = doc.get(k) if https_url(doc.get(k)) else None
    if isinstance(doc.get("icon"), str):
        try:
            data = (path.parent / doc["icon"]).read_bytes()
            kind, side = icon.describe(data)
            about["icon"] = {"data": data, "sha256": hashlib.sha256(data).hexdigest(), "type": kind, "width": side}
        except (OSError, ValueError) as e:
            log(f"{path}: icon {doc['icon']}: {e}; none shown")
    for k in ("provider", "text", "website", "account_url"):
        if doc.get(k) is not None and about[k] is None:
            log(f"{path}: {k} is not as SPEC.md § 4.2 asks, left out")
    return {k: v for k, v in about.items() if v}


def best_language(prefs):
    """The language of this server's own texts for the client's languages (SPEC.md § 2.2): one of the fifteen
    of server/texts.py, else English."""
    return texts.best(prefs)


class Problem(Exception):
    """An error answered as application/problem+json (SPEC.md § 12)."""

    def __init__(self, status, code, title, detail=None, headers=None, more=None):
        """`more`: members of its own beside those of § 12, a maintenance's (§ 4.4)."""
        super().__init__(title)
        self.status, self.code, self.title, self.detail = status, code, title, detail
        self.headers, self.more = headers or {}, more or {}

    def document(self, language="en"):
        """The problem in `language` (SPEC.md § 2.2): English, or one of server/texts.py's languages."""
        title, detail = self.title, self.detail
        translated = texts.error(self.code, language)
        if translated:
            title, generic = translated
            detail = generic if detail else None
        else:
            language = "en"
        doc = {"schema": 1, "type": f"https://lantern.boreale.dev/errors/{self.code.replace('_', '-')}",
               "title": title, "status": self.status, "code": self.code, "language": language}
        if detail:
            doc["detail"] = clip(detail, 4096)
        return {**doc, **self.more}


def bad_request(detail):
    return Problem(400, "bad_request", "Bad request", detail)


def not_found(detail="Not here."):
    return Problem(404, "not_found", "Not found", detail)


def digest_mismatch(detail):
    return Problem(422, "digest_mismatch", "Digest mismatch", detail)


# --- State and library ----------------------------------------------------

def read_versioned(path, what):
    """A JSON file with a `schema`: None when absent, unreadable or newer than schema 1."""
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        log(f"{path}: unreadable ({e}), ignored")
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("schema"), int):
        log(f"{path}: no schema, ignored")
        return None
    if doc["schema"] > 1:
        log(f"{path}: {what} of schema {doc['schema']}, newer than this server: treated as absent")
        return None
    return doc


def write_json(path, doc):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def grant_payload(uid, sha256, size, exp):
    """A grant's payload (SPEC.md § 19.3): these keys in this order, no space."""
    return ('{"exp":%d,"purpose":"lantern-grant-1","sha256":"%s","size":%d,"uid":"%s"}'  # noqa: UP031 - the canonical bytes
            % (exp, sha256, size, uid)).encode()


def make_grant(seed, uid, sha256, size, exp):
    payload = grant_payload(uid, sha256, size, exp)
    return b64url(payload) + "." + b64url(ed25519.sign(seed, payload))


def read_grant(grant, keys, now=None):
    """The payload of a grant that verifies by the key of the server it names, among `keys` ({uid: the public
    key's 32 bytes}), and is not expired (SPEC.md § 19.4); None otherwise."""
    if not (isinstance(grant, str) and len(grant) <= 1024 and grant.count(".") == 1):
        return None
    payload_b64, sig_b64 = grant.split(".")
    if not (payload_b64 and len(sig_b64) == 86 and B64URL_CHARS.issuperset(payload_b64 + sig_b64)):
        return None
    try:
        payload, signature = unb64url(payload_b64), unb64url(sig_b64)
        doc = json.loads(payload.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not (isinstance(doc, dict) and doc.get("purpose") == "lantern-grant-1" and isinstance(doc.get("uid"), str)
            and isinstance(doc.get("sha256"), str) and is_int(doc.get("exp")) and is_int(doc.get("size"))):
        return None
    key = keys.get(doc["uid"])
    if key is None or payload != grant_payload(doc["uid"], doc["sha256"], doc["size"], doc["exp"]):
        return None
    if doc["exp"] < (time.time() if now is None else now) or not ed25519.verify(key, payload, signature):
        return None
    return doc


def homebrew_view(entry, full, prefs):
    """A homebrew entry as served (SPEC.md § 8.1): its texts in the client's language, and without its manifests
    in a listing (`full` False)."""
    doc = dict(entry["doc"])
    if not full:
        doc["package"] = {k: v for k, v in doc["package"].items() if k != "manifest"}
        for more in ("packages", "console_packages"):
            if more in doc:
                doc[more] = [{k: v for k, v in p.items() if k != "manifest"} for p in doc[more]]
    language = None
    for k, value in entry["texts"].items():
        doc[k], lang = localized(value, prefs)
        language = language or lang
    if language:
        doc["language"] = language
    if "port" in doc:
        doc["port"] = json.loads(json.dumps(doc["port"]))
        for f in data_files(doc["port"].get("requires_data", [])):
            if "hint" in f:
                f["hint"] = localized(localizable(f["hint"]), prefs)[0]
    return doc


def request_event(r):
    """A request's event (SPEC.md § 18.2): its status; `user` is added for a caller with the scope admin."""
    return {"schema": 1, **{k: r[k] for k in ("id", "platform", "title_id", "status") if k in r}}


REQUEST_DECISIONS = {"decline": "declined", "done": "done"}    # an admin's decision, and the status it gives (§ 11)
REASON_LIMIT = 512      # a request's reason, in bytes (SPEC.md § 13)


def mirrors_of(value):
    """A file's mirrors from library.json or homebrew.json (SPEC.md § 19.2): [{"url"}], each an HTTPS URL, or
    an HTTP one at an address of a private network; None when absent, False when not of that form."""
    if value is None:
        return None
    if not (isinstance(value, list) and len(value) <= MIRRORS_LIMIT and all(
            isinstance(m, dict) and mirror_url_ok(m.get("url")) for m in value)):
        return False
    return [{"url": m["url"]} for m in value]


def mirror_url_ok(url):
    if https_url(url):
        return True
    if not (isinstance(url, str) and len(url) <= 4096):
        return False
    try:
        u = urlsplit(url)
        ip = ipaddress.ip_address((u.hostname or "").split("%")[0])
    except ValueError:
        return False
    return u.scheme == "http" and (ip.is_loopback or any(ip in net for net in PRIVATE_NETS))    # loopback: § 2


def source_of(text):
    """A mirror that asks for a grant (SPEC.md § 19.7) from --source's URL[#SPKI]: {"url": its base, "spki"}; None
    when not of that form."""
    base, _, spki = text.partition("#")
    base = base.rstrip("/")
    if not mirror_url_ok(base) or "?" in base or (spki and not (SHA256.match(spki) and base.startswith("https://"))):
        return None
    return {"url": base, **({"spki": spki} if spki else {})}


def sources_for(sources, sha256, caller):
    """The `sources` of a grant for the caller at the address `caller` (SPEC.md § 19.7): each mirror's address of
    the file."""
    return [{**s, "url": f"{s['url']}/v1/blobs/sha256/{sha256}"} for s in mirrors_near(sources, caller)]


def mirrors_near(sources, caller):
    """The mirrors to name to the caller at the address `caller`: one of a private network only for a caller of one, one
    of loopback only for a caller on it (L-19.7-4)."""
    def network(address):
        try:
            ip = ipaddress.ip_address((address or "").split("%")[0])
        except ValueError:
            return "elsewhere"      # a name
        return "loopback" if ip.is_loopback else "private" if any(ip in net for net in PRIVATE_NETS) else "elsewhere"
    near = {"loopback": ("loopback", "private", "elsewhere"), "private": ("private", "elsewhere")}
    return [dict(s) for s in sources if network(urlsplit(s["url"]).hostname) in near.get(network(caller), ("elsewhere",))][:MIRRORS_LIMIT]


def ratings_of(items):
    """Age ratings from a file, checked (SPEC.md § 7.1): [{"system", "rating"}]."""
    return [{"system": r["system"], "rating": plain(r["rating"], 16)} for r in items
            if isinstance(r, dict) and isinstance(r.get("system"), str)
            and RATING_SYSTEM.match(r["system"]) and plain(r.get("rating"), 16)]


def rating_cap_problem(cap):
    """Why a rating cap breaks SPEC.md § 5.6, or None."""
    if not isinstance(cap, dict) or set(cap) - {"age", "system", "rating", "unrated"}:
        return "rating_cap is {age} or {system, rating}, and unrated"
    if cap.get("unrated", "show") not in ("show", "hide"):
        return "rating_cap.unrated is show or hide"
    if "age" in cap:
        if "system" in cap or "rating" in cap or not (is_int(cap["age"]) and cap["age"] <= 99):
            return "rating_cap.age is an age, 0 to 99, alone"
        return None
    if not (isinstance(cap.get("system"), str) and RATING_SYSTEM.match(cap["system"])
            and isinstance(cap.get("rating"), str) and 0 < len(cap["rating"]) <= 16):
        return "rating_cap is {age} or {system, rating}"
    if RATING_AGES.get(cap["system"], {}).get(cap["rating"]) is None:
        return f"{cap['system']} {cap['rating']}: a rating SPEC.md § 5.6's table does not read"
    return None


def rating_age(ratings, cap):
    """The age SPEC.md § 5.6 reads in `ratings` for `cap`; None when unrated."""
    def age(r):
        system, rating = r.get("system"), r.get("rating")
        return RATING_AGES.get(system, {}).get(rating) if isinstance(system, str) and isinstance(rating, str) else None
    if "system" in cap:
        own = [a for a in (age(r) for r in ratings if r.get("system") == cap["system"]) if a is not None]
        if own:
            return max(own)
    ages = [a for a in map(age, ratings) if a is not None]
    return max(ages) if ages else None


def above_cap(ratings, cap):
    """Whether a token of `cap` must not see what has these `ratings` (SPEC.md § 5.6)."""
    if not cap:
        return False
    limit = cap["age"] if "age" in cap else RATING_AGES.get(cap.get("system"), {}).get(cap.get("rating"))
    age = rating_age(ratings or [], cap)
    if age is None:
        return cap.get("unrated") == "hide"
    return limit is None or age > limit


def title_metadata(entry, local=None):
    """The title's sheet (SPEC.md § 7.1) from a library.json entry's fields, checked. `local(path)`: an image of
    the library's folder, served on this server's origin, or None."""
    meta = {}

    def image_of(value):
        return image(value) or (local(value) if local and isinstance(value, str) else None)
    for key in ("publisher", "developer"):
        if plain(entry.get(key)):
            meta[key] = plain(entry[key])
    if isinstance(entry.get("genres"), list):
        genres = [g for g in dict.fromkeys(entry["genres"]) if g in GENRES]
        meta["genres"] = genres
    if isinstance(entry.get("tags"), list):
        meta["tags"] = [t for t in (plain(x, 64) for x in entry["tags"][:32]) if t]
    players = entry.get("players")
    if isinstance(players, dict):
        p = {k: players[k] for k in ("min", "max", "online_max") if is_int(players.get(k), 1 << 16) and players[k] >= 1}
        if isinstance(players.get("online"), bool):
            p["online"] = players["online"]
        meta["players"] = p
    if isinstance(entry.get("ratings"), list):
        meta["ratings"] = ratings_of(entry["ratings"])
    if isinstance(entry.get("atlas"), str) and ATLAS.match(entry["atlas"]):
        meta["atlas"] = entry["atlas"]
    if isinstance(entry.get("languages"), list):
        meta["languages"] = [x for x in entry["languages"] if isinstance(x, str) and 0 < len(x) <= 35]
    for key in ("summary", "description"):
        if localizable(entry.get(key)):
            meta[key] = localizable(entry[key])
    for key in ("icon", "banner"):
        if image_of(entry.get(key)):
            meta[key] = image_of(entry[key])
    if isinstance(entry.get("screenshots"), list):
        meta["screenshots"] = [i for i in map(image_of, entry["screenshots"][:16]) if i]
    if image(entry.get("video")):
        meta["video"] = image(entry["video"])
    meta.update(extra_metadata(entry))
    return meta


def extra_metadata(entry):
    """The fuller sheet of SPEC.md § 7.1: scores, popularity, similar titles, other stores and credits."""
    def items(key, top):
        return [i for i in entry[key][:top] if isinstance(i, dict)] if isinstance(entry.get(key), list) else []

    def word(value):
        return value if isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", value) else None

    def link(item):
        url = item.get("url")
        return {"url": url} if https_url(url) and url.startswith("https://") else {}

    meta = {}
    scores = []
    for i in items("scores", 8):
        source, by, score = plain(i.get("source"), 32), word(i.get("by")), i.get("score")
        if source and by and is_int(score, 101):
            count = {"count": i["count"]} if is_int(i.get("count"), 1 << 53) else {}
            scores.append({"source": source, "by": by, "score": score, **count})
    popularity = entry.get("popularity")
    if isinstance(popularity, dict) and is_int(popularity.get("score"), 101) and popularity["score"] >= 1:
        trend = popularity.get("trend")
        kept = isinstance(trend, int) and not isinstance(trend, bool) and -100 <= trend < 1 << 31
        meta["popularity"] = {"score": popularity["score"], **({"trend": trend} if kept else {})}
    similar = entry.get("similar")
    if isinstance(similar, list):
        meta["similar"] = [i for i in dict.fromkeys(x for x in similar if isinstance(x, str)) if CORE_ID.match(i)][:16]
    stores = [{"store": word(i.get("store")), "name": plain(i.get("name"), 64), **link(i)} for i in items("also_on", 16)]
    credits = [{"about": word(i.get("about")), "source": plain(i.get("source"), 64), **link(i),
                **({"license": plain(i.get("license"), 64)} if plain(i.get("license"), 64) else {})}
               for i in items("credits", 16)]
    meta.update({key: value for key, value in (
        ("scores", scores), ("also_on", [s for s in stores if s["store"] and s["name"]]),
        ("credits", [c for c in credits if c["about"] and c["source"]])) if value})
    return meta


class Library:
    """Everything the server serves from its folder: apps, titles, homebrew and cheats."""

    cut_before = {}     # a file's SHA-256 -> its chunk index, for every library of this process: made once

    def __init__(self, root, state_path, deltas=(DELTAS_MIN, DELTAS_MAX), games=True):
        """`deltas`: (min, max), the sizes of the files cut into chunks (SPEC.md § 22); max 0 for none. `games`:
        False for a server with no library (SPEC.md § 6), which reads no app of its folder."""
        self.games = games
        self.root = Path(root).resolve()
        self.state_path = Path(state_path)
        self.lock = threading.RLock()
        state = read_versioned(self.state_path, "state")
        # A state of a newer schema is never written over (it stays in memory only).
        self.writable = state is not None or not self.state_path.exists()
        self.state = state or {"schema": 1}
        self.state.setdefault("uid", str(uuid.uuid4()))
        self.state.setdefault("secret", secrets.token_hex(32))
        self.state.setdefault("hashes", {})
        if not isinstance(self.state.get("titles"), dict):
            self.state["titles"] = {}
        # The grant key (SPEC.md § 19.3): the server's own, for grants and what § 27 signs; its seed stays in the state file.
        if not (isinstance(self.state.get("grant_seed"), str) and re.fullmatch(r"[0-9a-f]{64}", self.state["grant_seed"])):
            self.state["grant_seed"] = secrets.token_hex(32)
        self.grant_seed = bytes.fromhex(self.state["grant_seed"])
        self.grant_public = ed25519.public_key(self.grant_seed)
        self.secret = bytes.fromhex(self.state["secret"])
        self.epoch = secrets.token_hex(4)   # since tokens do not outlive the process
        self.seq = 0
        self.journal = []                   # (seq, kind, ref, platform): kind added | removed | title | untitled
        self.events = []                    # SPEC.md § 18: {seq, event, data, audience, items}, in order
        self.changed = threading.Condition(self.lock)   # notified at each event
        self.floor = 0                      # tokens below it are gone
        self.apps, self.files, self.titles, self.homebrew, self.cheats = {}, {}, {}, {}, {}
        self.manifests = {}                 # (rel, size, mtime) -> a zip's manifest, or None when refused
        self.media, self.media_next = {}, {}    # sha256 -> an image of the folder: {path, type, size, titles}
        self.images = {}                    # (rel, size, mtime) -> (sha256, width, height), hashed once
        self.indexes = {}                   # a file's sha256 -> its chunk index's canonical bytes (SPEC.md § 22)
        self.deltas = tuple(deltas)         # the sizes of the files cut into chunks
        self.signatures = {}                # (signed bytes, key, value) -> whether it verifies
        self.cursors = OrderedDict()
        self.skipped = set()                # files not served, reported once
        self.scanned = None
        self.files_seen = None              # fingerprint() at the last scan
        self.state_mtime = None
        self.dirty = False
        self.scan(initial=True)
        self.state_mtime = self.mtime()

    @property
    def uid(self):
        return self.state["uid"]

    def readable(self, platform=None, cap=None):
        """The SHA-256 of every app's file and homebrew's package of `platform` (every one without) within the rating cap
        `cap` (SPEC.md § 5.6), as visible_file() gives them."""
        out = set()
        with self.lock:
            for entry in self.files.values():
                kind, p, ref = entry.get("owner", (None, None, None))
                if kind not in ("app", "homebrew") or (platform and p != platform):
                    continue
                if cap:
                    ratings = (self.titles.get(f"{p}/{ref}") or {}).get("meta", {}).get("ratings", []) if kind == "app" else \
                        (self.homebrew.get((p, ref)) or {}).get("doc", {}).get("ratings", [])
                    if above_cap(ratings, cap):
                        continue
                out.add(entry["sha256"])
        return out

    def mtime(self):
        try:
            return self.state_path.stat().st_mtime_ns
        except OSError:
            return None

    def save_state(self):
        if not self.writable:
            return
        try:
            write_json(self.state_path, self.state)
            self.state_mtime = self.mtime()
        except OSError as e:
            log(f"{self.state_path}: not written ({e}); kept in memory")
            self.writable = False

    def reload_tokens(self):
        """The tokens again, when another process (--revoke) changed the state file."""
        with self.lock:
            mtime = self.mtime()
            if not self.writable or mtime is None or mtime == self.state_mtime:
                return
            self.state_mtime = mtime
            doc = read_versioned(self.state_path, "state")
            if doc is not None:
                tokens = doc.get("tokens")
                self.state["tokens"] = tokens if isinstance(tokens, dict) else {}

    def skip(self, rel, why):
        if rel not in self.skipped:
            log(f"{rel}: {why}, skipped")
            self.skipped.add(rel)

    def metadata(self):
        doc = read_versioned(self.root / "library.json", "library.json")
        entries = doc.get("apps") if doc else None
        if not isinstance(entries, list):
            return {}
        return {e["file"]: e for e in entries if isinstance(e, dict) and isinstance(e.get("file"), str)}

    def hashed(self, rel, path, st, seen):
        """A file's SHA-256, from the state's hashes while the file does not change."""
        hashes = self.state["hashes"]
        seen.add(rel)
        known = hashes.get(rel)
        if not (isinstance(known, dict) and known.get("size") == st.st_size
                and known.get("mtime_ns") == st.st_mtime_ns and isinstance(known.get("sha256"), str)):
            known = {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": sha256_file(path)}
            hashes[rel], self.dirty = known, True
        return known["sha256"]

    def file_id(self, key):
        return "f_" + b64url(hmac.new(self.secret, b"file\0" + key, "sha256").digest()[:18])

    def identify(self, rel, entry):
        """An app's identity from its library.json entry, else (a Switch package) from its file name."""
        name, ext = Path(rel).name, Path(rel).suffix.lower()[1:]
        entry = entry or {}
        platform = entry.get("platform") if PLATFORM.match(str(entry.get("platform", ""))) else APP_EXT.get(ext)
        profile = PROFILES.get(platform)
        if profile and profile["formats"] is not None and ext not in profile["formats"]:
            return None
        version = entry.get("version_code", entry.get("version"))
        if platform == "switch":
            found = TID_IN_NAME.search(name)
            app_id = entry.get("app_id") if ID16.match(str(entry.get("app_id", ""))) else None
            app_id = app_id or (found.group(1).upper() if found else None)
            if not app_id:
                return None
            title_id, kind = derive(app_id)
            if ID16.match(str(entry.get("title_id", ""))):
                title_id = entry["title_id"]
            if not is_int(version, 1 << 32):
                v = VERSION_IN_NAME.search(name)
                version = int(v.group(1)) if v and int(v.group(1)) < 1 << 32 else 0
        else:
            title_id = entry.get("title_id")
            if not title_id_ok(platform, title_id):
                return None
            app_id = entry.get("app_id") if app_id_ok(platform, entry.get("app_id")) else title_id
            kind = "base"
            version = version if is_int(version) else 0
        types = profile["types"] if profile else None
        if isinstance(entry.get("type"), str) and WORD.match(entry["type"]) and (types is None or entry["type"] in types):
            kind = entry["type"]
        title = entry.get("name") if isinstance(entry.get("name"), str) else \
            name.split("[")[0] if "[" in name else Path(name).stem
        app = {"platform": platform, "title_id": title_id, "app_id": app_id, "type": kind, "version_code": version,
               "name": clip(title.strip() or app_id)}
        version_name = plain(entry.get("version_name", entry.get("display_version")))
        if version_name:
            app["version_name"] = version_name
        if is_int(entry.get("installed_size")):
            app["installed_size"] = entry["installed_size"]
        low = entry.get("min_system")
        if isinstance(low, dict) and isinstance(low.get("version"), str) and DOTTED.fullmatch(low["version"]) \
                and isinstance(low.get("exact"), bool):
            app["min_system"] = {"version": low["version"], "exact": low["exact"]}
        consoles = entry.get("consoles")
        if consoles is not None:
            if platform in CONSOLES and isinstance(consoles, list) and 1 <= len(consoles) <= CONSOLES_LIMIT and all(
                    c in CONSOLES[platform] for c in consoles) and len(set(consoles)) == len(consoles):
                app["consoles"] = list(consoles)
            else:
                self.skip(rel + " (consoles)", "consoles is 1 to 8 names of the platform's consoles (SPEC.md § 6.1)")
        if isinstance(entry.get("atlas"), str) and ATLAS.match(entry["atlas"]):
            app["atlas"] = entry["atlas"]
        requires = entry.get("requires") if "requires" in entry else \
            SWITCH_LZ4 if platform == "switch" and ext == "nsp" and LZ4_IN_NAME.search(name) else \
            ncz.requires(self.root / rel) if platform == "switch" and ext == "nsz" else None
        if requires is not None:
            if isinstance(requires, list) and len(requires) <= REQUIRES_MAX and all(
                    isinstance(t, str) and REQUIRES_TOKEN.fullmatch(t) for t in requires):
                if requires:
                    app["requires"] = list(dict.fromkeys(requires))
            else:
                self.skip(rel + " (requires)", f"requires is at most {REQUIRES_MAX} tokens of a-z, 0-9 and - (SPEC.md § 6.1)")
        if platform == "switch" and ext == "nup":    # a package a launcher runs, never installed (Annex A.1, L-A.1-1)
            app["requires"] = list(dict.fromkeys(list(app.get("requires", [])) + ["sd-launcher"]))[:REQUIRES_MAX]
            if "sd-launcher" not in app["requires"]:
                app["requires"][-1] = "sd-launcher"
        includes = entry.get("includes")
        if includes is not None:
            if isinstance(includes, list) and len(includes) <= INCLUDES_MAX and all(
                    isinstance(i, dict) and CORE_ID.match(str(i.get("app_id", ""))) and is_int(i.get("version_code"))
                    for i in includes):
                if includes:
                    app["includes"] = [{"app_id": i["app_id"], "version_code": i["version_code"]} for i in includes]
            else:
                self.skip(rel + " (includes)", f"includes is at most {INCLUDES_MAX} of {{app_id, version_code}} (SPEC.md § 6.1)")
        mirrors = mirrors_of(entry.get("mirrors"))
        if mirrors is False:
            self.skip(rel + " (mirrors)", "mirrors are [{url}], HTTPS, or HTTP on a private network (SPEC.md § 19.2)")
        elif mirrors:
            app["mirrors"] = mirrors
        try:
            release = date.fromisoformat(entry["release"]) if isinstance(entry.get("release"), str) else None
        except ValueError:
            release = None
        return app, release, ext

    def scan(self, initial=False):
        with self.lock:
            self.files_seen = self.fingerprint()    # before reading: a change made meanwhile is seen next time
            meta, seen, files = self.metadata(), set(), {}
            self.dirty = False
            self.media_next = {}
            apps, entries = {}, {}
            for path in sorted(self.root.rglob("*")) if self.games else ():
                rel = path.relative_to(self.root).as_posix()
                parts = Path(rel).parts
                if path.suffix.lower()[1:] not in APP_EXT or any(p.startswith(".") for p in parts) \
                        or parts[0] in ("homebrew", "cheats") or not path.is_file():
                    continue
                found = self.identify(rel, meta.get(rel))
                if not found:
                    self.skip(rel, "no identity in library.json nor in its name")
                    continue
                app, release, fmt = found
                st = path.stat()
                sha = self.hashed(rel, path, st, seen)
                app_key = hmac.new(self.secret, f"app\0{rel}\0{st.st_size}\0{st.st_mtime_ns}".encode(),
                                   "sha256").digest()
                aid = "a_" + b64url(app_key[:12])
                fid = self.file_id(app_key)
                app = {"id": aid, **app, "size": st.st_size, "format": fmt, "sha256": sha,
                       "added": utc(st.st_mtime_ns), "file": f"{BASE}/v1/files/{fid}"}
                chunks = self.chunks(path, st.st_size, sha)
                if chunks:
                    app["chunks"] = chunks
                apps[aid] = {"doc": app, "path": path, "keys": {
                    "name": (fold(app["name"]), aid),
                    "added": (-st.st_mtime_ns, aid),
                    "release": (release is None, -(release.toordinal() if release else 0), aid)},
                    "release": release}
                entries[aid] = meta.get(rel) or {}
                files[fid] = {"path": path, "size": st.st_size, "sha256": sha,
                              "owner": ("app", app["platform"], app["title_id"])}
            mark = self.seq
            titles = self.scan_titles(apps, entries, initial)
            homebrew = self.scan_homebrew(seen, files)
            cheats = self.scan_cheats(seen)
            hashes = self.state["hashes"]
            for rel in [r for r in hashes if r not in seen]:
                del hashes[rel]
                self.dirty = True
            if not initial:
                for aid in apps.keys() - self.apps.keys():
                    self.journal.append((self.next_seq(), "added", aid, apps[aid]["doc"]["platform"]))
                for aid in self.apps.keys() - apps.keys():
                    self.journal.append((self.next_seq(), "removed", aid, self.apps[aid]["doc"]["platform"]))
                if len(self.journal) > JOURNAL_LIMIT:
                    self.floor = self.journal[-JOURNAL_LIMIT - 1][0]
                    del self.journal[:-JOURNAL_LIMIT]
            if not initial:
                items = self.library_changes(mark, apps, homebrew, cheats)
                if items:
                    self.emit("library", items=items)
            arrived = set(titles) - set(self.titles)
            self.apps, self.files, self.titles, self.homebrew, self.cheats = apps, files, titles, homebrew, cheats
            self.media = self.media_next
            live = {a["doc"]["sha256"] for a in apps.values()} | {f["sha256"] for f in files.values()}
            self.indexes = {k: v for k, v in self.indexes.items() if k in live}
            if not initial:
                self.requests_done(arrived)
            self.scanned = time.monotonic()
            if self.dirty:
                self.save_state()

    def library_changes(self, mark, apps, homebrew, cheats):
        """What a scan changed (SPEC.md § 18.2's event library): (family, platform, how, ref) for each app,
        title, homebrew and cheat set added, removed or changed, `how` saying how a rating cap reads it: by its
        title's ratings ("title", the title id) or by its own ("ratings", them as JSON)."""
        items = set()
        for seq, kind, ref, platform in self.journal:
            if seq <= mark:
                continue
            if kind in ("added", "removed"):
                doc = (apps.get(ref) or self.apps.get(ref) or {}).get("doc", {})
                items.add(("apps", platform, "title", doc.get("title_id", "")))
            elif kind in ("title", "untitled"):
                items.add(("titles", platform, "title", ref.split("/", 1)[1]))
        old = self.homebrew
        for key in old.keys() | homebrew.keys():
            a, b = (old.get(key) or {}).get("doc"), (homebrew.get(key) or {}).get("doc")
            if a != b:
                ratings = json.dumps((b or a).get("ratings", []), sort_keys=True)
                items.add(("homebrew", key[0], "ratings", ratings))
        for cid in self.cheats.keys() | cheats.keys():
            a, b = (self.cheats.get(cid) or {}).get("doc"), (cheats.get(cid) or {}).get("doc")
            if a != b:
                doc = b or a
                items.add(("cheats", doc["platform"], "title", doc["title_id"]))
        return sorted(items)

    def emit(self, event, data=None, audience=None, items=None):
        """Records an event (SPEC.md § 18), its id the next token of /v1/changes, and wakes the streams and
        long polls. `audience`: {"user"?, "platform"?} beside the event's scope; `items`: a library event's."""
        with self.lock:
            seq = self.next_seq()
            self.events.append({"seq": seq, "event": event, "data": data or {"schema": 1},
                                "audience": audience or {}, "items": items or []})
            if len(self.events) > EVENTS_LIMIT:
                self.floor = max(self.floor, self.events[-EVENTS_LIMIT - 1]["seq"])
                del self.events[:-EVENTS_LIMIT]
            self.changed.notify_all()
            return seq

    def token(self, seq):
        """The token of /v1/changes (and an event's id) at `seq` (SPEC.md § 6.4, § 18.1)."""
        return f"s_{self.epoch}_{seq}"

    def requests_done(self, arrived):
        """An open request whose title just arrived in the library (`arrived`, keys of titles a scan found new) is
        done (SPEC.md § 11), and its event sent (§ 18.2)."""
        for r in self.requests():
            if isinstance(r, dict) and r.get("status") == "open" and f"{r.get('platform')}/{r.get('title_id')}" in arrived:
                r["status"], r["updated"] = "done", now_utc()
                self.dirty = True
                self.emit("request", request_event(r), {"user": r.get("user"), "platform": r.get("platform")})

    def next_seq(self):
        self.seq += 1
        return self.seq

    def scan_titles(self, apps, entries, initial):
        """The titles of the apps (SPEC.md § 7): a name, a release, the entries' metadata, and when it changed."""
        groups = {}
        for e in apps.values():
            groups.setdefault((e["doc"]["platform"], e["doc"]["title_id"]), []).append(e)
        known, titles = self.state["titles"], {}
        for (platform, title_id), mine in groups.items():
            mine.sort(key=lambda e: (e["doc"]["type"] != "base", e["keys"]["name"]))
            meta = {}
            for e in reversed(mine):      # the base's fields last, so they win
                meta.update(title_metadata(entries[e["doc"]["id"]], lambda rel, k=(platform, title_id):
                                           self.local_image(rel, k)))
            release = min((e["release"] for e in mine if e["release"]), default=None)
            name = mine[0]["doc"]["name"]
            digest = hashlib.sha256(json.dumps([name, str(release), meta], sort_keys=True).encode()).hexdigest()
            key = f"{platform}/{title_id}"
            record = known.get(key)
            if not (isinstance(record, dict) and record.get("digest") == digest and isinstance(record.get("updated"), str)):
                record = {"digest": digest, "updated": now_utc()}
                known[key], self.dirty = record, True
                if not initial:
                    self.journal.append((self.next_seq(), "title", key, platform))
            titles[key] = {"platform": platform, "title_id": title_id, "name": name, "release": release,
                           "meta": meta, "updated": record["updated"]}
        for key in [k for k in known if k not in titles]:
            del known[key]
            self.dirty = True
            if not initial:
                self.journal.append((self.next_seq(), "untitled", key, key.split("/", 1)[0]))
        return titles

    # Homebrew (SPEC.md § 8).

    def scan_homebrew(self, seen, files):
        root = self.root / "homebrew"
        out = {}
        if not root.is_dir():
            return out
        folders = {}
        for path in sorted(root.rglob("*")):
            rel = path.relative_to(self.root)
            if any(p.startswith(".") for p in rel.parts) or not path.is_file():
                continue
            if path.suffix.lower()[1:] in HOMEBREW_EXT:
                folders.setdefault(path.parent, []).append(path)
        for folder, packages in folders.items():
            meta = read_versioned(folder / "homebrew.json", "homebrew.json")
            if meta is None and (folder / "homebrew.json").exists():
                for path in packages:   # a homebrew.json it cannot read says nothing it may serve
                    self.skip(path.relative_to(self.root).as_posix(), "its homebrew.json is newer or unreadable")
                continue
            if meta is not None and "packages" in meta:
                # One entry, a package per architecture (SPEC.md § 8.2): homebrew.json names each file.
                found = self.listed_packages(folder, packages, meta["packages"])
                groups = [(found, meta)] if found else []
            elif meta is not None and "console_packages" in meta:
                # One entry, a package per console: the entry's own `file`, then console_packages'.
                more = meta["console_packages"] if isinstance(meta["console_packages"], list) else []
                found = self.listed_packages(folder, packages, [{"file": meta.get("file")}, *more], "console_packages",
                                             CONSOLES_LIMIT)
                groups = [(found, meta)] if found else []
            else:
                groups = [([path], meta if meta and (meta.get("file") == path.name
                                                     or (not meta.get("file") and len(packages) == 1)) else {})
                          for path in packages]
            for paths, mine in groups:
                entry = self.homebrew_entry(paths, mine, seen, files)
                if entry is None:
                    continue
                key = (entry["doc"]["platform"], entry["doc"]["id"])
                if key in out:
                    self.skip(paths[0].relative_to(self.root).as_posix(), f"a second homebrew {key[1]} on {key[0]}")
                    continue
                out[key] = entry
        return out

    def listed_packages(self, folder, packages, listed, key="packages", limit=PACKAGES_LIMIT):
        """The files homebrew.json's `packages` (or `console_packages`) names, in its order; None (and every file skipped) when it
        names a file twice, one that is not there, more than the limit, or leaves one of the folder out."""
        by_name = {p.name: p for p in packages}
        names = [i.get("file") if isinstance(i, dict) else None for i in listed] if isinstance(listed, list) else []
        why = None
        if not names or len(names) > 1 + limit:
            why = f"homebrew.json's {key} lists 1 to {1 + limit} files"
        elif len(set(names)) != len(names) or any(n not in by_name for n in names):
            why = f"homebrew.json's {key} names a file twice, or one that is not in its folder"
        if why:
            for path in packages:
                self.skip(path.relative_to(self.root).as_posix(), why)
            return None
        for path in packages:
            if path.name not in names:
                self.skip(path.relative_to(self.root).as_posix(), f"not one of homebrew.json's {key}")
        return [by_name[n] for n in names]

    def homebrew_package(self, path, item, platform, profile, hid, seen):
        """One package of an entry (SPEC.md § 8.2): (package, its manifest, its file id), or None when refused."""
        rel = path.relative_to(self.root).as_posix()
        ext = path.suffix.lower()[1:]
        if ext not in profile["homebrew"]:
            self.skip(rel, f"no {ext} homebrew on {platform}")
            return None
        st = path.stat()
        sha = self.hashed(rel, path, st, seen)
        key = hmac.new(self.secret, f"homebrew\0{rel}\0{st.st_size}\0{st.st_mtime_ns}".encode(), "sha256").digest()
        fid = self.file_id(key)
        package = {"format": ext, "file": f"{BASE}/v1/files/{fid}", "size": st.st_size, "sha256": sha}
        chunks = self.chunks(path, st.st_size, sha)
        if chunks:
            package["chunks"] = chunks
        place = profile["homebrew"][ext]
        if place == "system":
            manifest = package["manifest"] = []     # the platform's installer installs it (SPEC.md § 8.2)
        elif place is None:
            manifest = self.zip_manifest(path, rel, st)
            if manifest is None:
                return None
            package["manifest"] = manifest
        else:
            target = item.get("path") if device_path_ok(item.get("path")) else place.format(id=hid, file=path.name)
            if not device_path_ok(target):
                self.skip(rel, f"no place for it on the device ({target})")
                return None
            package["path"] = target
            manifest = [{"path": target, "size": st.st_size, "sha256": sha}]
        roots = [r.format(id=hid) for r in profile["roots"]]
        outside = [m["path"] for m in manifest if not any(m["path"].startswith(r) for r in roots)]
        if outside:
            self.skip(rel, f"writes outside {platform}'s roots ({outside[0]})")
            return None
        package["manifest_sha256"] = manifest_digest(manifest)
        if platform in CONSOLES:    # what the programs themselves state, and nothing else (L-6.1-10, L-8.2-10)
            console = nro.console_of_zip(path) if ext == "zip" else nro.console_of(path)
            if console:
                package["consoles"] = [console]
        if place != "system":
            package["installed_size"] = sum(m["size"] for m in manifest)
        arch = item.get("arch")
        if arch is not None:
            if platform in ONE_ARCH:
                self.skip(rel, f"{platform} has one architecture: no arch (Annex A)")
                return None
            if not (isinstance(arch, list) and 1 <= len(arch) <= 8 and len(set(arch)) == len(arch)
                    and all(isinstance(a, str) and ARCH.match(a) for a in arch)):
                self.skip(rel, f"arch is a list of architectures, such as aarch64 ({str(arch)[:40]})")
                return None
            package["arch"] = arch
        if item.get("signer_sha256") is not None:
            if not (isinstance(item["signer_sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", item["signer_sha256"])):
                self.skip(rel, "signer_sha256 is a lower-case hex SHA-256")
                return None
            package["signer_sha256"] = item["signer_sha256"]
        mirrors = mirrors_of(item.get("mirrors"))
        if mirrors is False:
            self.skip(rel, "mirrors are [{url}], HTTPS, or HTTP on a private network (SPEC.md § 19.2)")
            return None
        if mirrors:
            package["mirrors"] = mirrors
        return package, manifest, {"fid": fid, "path": path, "size": st.st_size, "sha256": sha, "mtime": st.st_mtime_ns}

    def homebrew_requires(self, requires, rel):
        """requires as served (SPEC.md § 8.7): the conditions this server reads checked for their form (an
        entry with a malformed one is not served, rather than served without it), the others kept as given;
        None when it is not served at all (no text), False when the entry is refused."""
        if not (isinstance(requires, dict) and plain(requires.get("text"), 4096)):
            return None
        out = {k: clean(v) for k, v in requires.items() if isinstance(k, str) and k not in REQUIRES_KEYS}
        out["text"] = plain(requires["text"], 4096)
        if "min" in requires:
            low = requires["min"]
            if not isinstance(low, dict) or not all(isinstance(k, str) and WORD.match(k) for k in low):
                self.skip(rel, "requires.min is an object of lower-case keys")
                return False
            for k, v in low.items():
                ok = (is_int(v) and 1 <= v <= 1 << 24) if k == "ram_mb" else \
                    (isinstance(v, str) and SCREEN.match(v)) if k == "screen" else \
                    (isinstance(v, str) and DOTTED.match(v)) if k in DOTTED_KEYS else \
                    (isinstance(v, str) and 1 <= len(v) <= 64) or is_int(v)
                if not ok:
                    self.skip(rel, f"requires.min.{k}: {str(v)[:40]!r} is not of its form (SPEC.md § 8.7)")
                    return False
            out["min"] = dict(low)
        if "gpu" in requires:
            gpu = requires["gpu"]
            if not (isinstance(gpu, list) and 1 <= len(gpu) <= 8 and len(set(map(str, gpu))) == len(gpu)
                    and all(g in GPU for g in gpu)):
                self.skip(rel, "requires.gpu lists " + ", ".join(GPU) + " (SPEC.md § 8.7)")
                return False
            out["gpu"] = list(gpu)
        if isinstance(requires.get("homebrew"), list):
            out["homebrew"] = [{"id": h["id"], "min_build": h["min_build"]} for h in requires["homebrew"]
                               if isinstance(h, dict) and HOMEBREW_ID.match(str(h.get("id", ""))) and is_int(h.get("min_build"))]
        return out

    def homebrew_entry(self, paths, meta, seen, files):
        first = paths[0]
        rel = first.relative_to(self.root).as_posix()
        ext = first.suffix.lower()[1:]
        platform = meta.get("platform") if PLATFORM.match(str(meta.get("platform", ""))) else HOMEBREW_EXT[ext]
        profile = PROFILES.get(platform)
        if profile is None:
            self.skip(rel, f"no homebrew on {platform}, which has no profile")
            return None
        info = {}
        if ext == "nro":
            with first.open("rb") as f:
                info = nro.read_nro(f, first.stat().st_size) or {}
        hid = meta.get("id") if HOMEBREW_ID.match(str(meta.get("id", ""))) else \
            "local." + (re.sub(r"[^a-z0-9]+", "-", first.stem.lower()).strip("-") or "homebrew")
        name = plain(meta.get("name")) or info.get("name") or first.stem
        version = plain(meta.get("version")) or info.get("version") or "0"
        build = meta["build"] if is_int(meta.get("build")) else build_of(version)
        own = {k: meta.get(k) for k in ("arch", "signature", "signer_sha256", "path", "mirrors")}
        per_console = "packages" not in meta and len(paths) > 1
        items = list(meta["packages"]) if "packages" in meta else \
            [own, *meta["console_packages"]] if per_console else [own]
        if len(items) > 1 and not per_console and platform in ONE_ARCH:
            self.skip(rel, f"{platform} has one architecture: one package (Annex A)")
            return None
        built = [self.homebrew_package(path, item, platform, profile, hid, seen) for path, item in zip(paths, items)]
        if None in built:
            return None
        if per_console:
            named = [c for package, _, _ in built for c in package.get("consoles", [])]
            if any("consoles" not in package for package, _, _ in built[1:]) or len(set(named)) != len(named):
                self.skip(rel, "each of console_packages states its console, and no two packages the same (SPEC.md § 8.2)")
                return None
        elif any("arch" not in package for package, _, _ in built[1:]):
            self.skip(rel, "each package after the first names its arch (SPEC.md § 8.2)")
            return None
        doc = {"id": hid, "platform": platform, "name": name, "version": version, "build": build}
        author = plain(meta.get("author")) or info.get("author")
        if author:
            doc["author"] = author
        for k, limit in (("license", 256), ("source", 4096)):
            if plain(meta.get(k), limit):
                doc[k] = plain(meta[k], limit)
        if image(meta.get("icon")):
            doc["icon"] = image(meta["icon"])
        if isinstance(meta.get("screenshots"), list):
            doc["screenshots"] = [i for i in map(image, meta["screenshots"][:16]) if i]
        genres = meta.get("genres")
        if genres is not None:
            if not (isinstance(genres, list) and all(g in GENRES for g in genres)):
                self.skip(rel, "genres lists " + ", ".join(GENRES) + " (SPEC.md § 7.1)")
                return None
            doc["genres"] = list(dict.fromkeys(genres))
        if isinstance(meta.get("tags"), list):
            doc["tags"] = [t for t in (plain(x, 64) for x in meta["tags"][:TAGS_LIMIT]) if t]
        if isinstance(meta.get("ratings"), list):
            doc["ratings"] = ratings_of(meta["ratings"])
        if isinstance(meta.get("atlas"), str) and ATLAS.match(meta["atlas"]):
            doc["atlas"] = meta["atlas"]
        requires = self.homebrew_requires(meta.get("requires"), rel)
        if requires is False:
            return None
        if requires:
            doc["requires"] = requires
        kind = meta.get("kind")
        doc["kind"] = kind if kind in KINDS else "app"     # SPEC.md § 8.1: an unknown kind is an app
        if meta.get("assets_license") is not None:
            if not (isinstance(meta["assets_license"], str) and SPDX.match(meta["assets_license"])):
                self.skip(rel, "assets_license is an SPDX expression")
                return None
            doc["assets_license"] = meta["assets_license"]
        if meta.get("system_id") is not None:
            if not (isinstance(meta["system_id"], str) and CORE_ID.match(meta["system_id"])):
                self.skip(rel, "system_id is an id of the platform's form")
                return None
            doc["system_id"] = meta["system_id"]
        if doc["kind"] == "port":
            port = meta.get("port")
            problem = port_problem(port, profile.get("areas", ()))
            if problem:
                self.skip(rel, f"port: {problem}")
                return None
            shipped = {m["path"] for _, manifest, _ in built for m in manifest}
            served = {f["sha256"] for _, _, f in built} | {m["sha256"] for _, manifest, _ in built for m in manifest}
            for f in data_files(port.get("requires_data", [])):
                if port["data_root"] + f["path"] in shipped or any(a.get("sha256") in served for a in f.get("accept", [])):
                    self.skip(rel, "it holds a file the user brings from their own copy (requires_data)")
                    return None
            doc["port"] = clean(port)       # a copy; its hints are localized when served
            if doc["port"]["assets"] not in ASSETS:
                doc["port"]["assets"] = "user_owned"    # SPEC.md § 8.6: an unknown one reads so
        mtimes = [f["mtime"] for _, _, f in built]
        try:
            mtimes.append((first.parent / "homebrew.json").stat().st_mtime_ns)
        except OSError:
            pass
        doc["updated"] = utc(max(mtimes))
        signatures = []
        for (package, _, _), item in zip(built, items):
            signature = item.get("signature")
            if isinstance(signature, dict) and signature.get("alg") == "ed25519" \
                    and re.fullmatch(r"[A-Za-z0-9+/]{43}=", str(signature.get("public_key", ""))) \
                    and re.fullmatch(r"[A-Za-z0-9+/]{86}==", str(signature.get("value", ""))):
                signature = {"alg": "ed25519", "public_key": signature["public_key"], "value": signature["value"]}
                if not self.verified(signed_bytes(doc, package), signature):
                    self.skip(rel, "its signature does not verify (SPEC.md § 8.4)")
                    return None
                signatures.append(signature)
            elif signature is not None:
                self.skip(rel, "its signature is not an ed25519 one")
                return None
            else:
                signatures.append(None)
        if any(signatures) and (None in signatures or len({s["public_key"] for s in signatures}) > 1):
            self.skip(rel, "a signed entry has every package signed, by the same key (SPEC.md § 8.4)")
            return None
        doc["package"] = built[0][0]
        if len(built) > 1:
            more = doc["console_packages" if per_console else "packages"] = [package for package, _, _ in built[1:]]
            for package, signature in zip(more, signatures[1:]):
                if signature:
                    package["signature"] = signature
        if signatures[0]:
            doc["signature"] = signatures[0]
        texts = {k: localizable(meta.get(k)) for k in ("summary", "description") if localizable(meta.get(k))}
        for _, _, f in built:
            files[f["fid"]] = {"path": f["path"], "size": f["size"], "sha256": f["sha256"],
                               "owner": ("homebrew", platform, hid)}
        return {"doc": doc, "texts": texts, "keys": {"name": (fold(name), platform, hid)}}

    def chunks(self, path, size, sha256):
        """A file's `chunks` (SPEC.md § 22.1): its index made once, by its SHA-256, kept in memory; None for a file
        this server does not cut (too small to gain, or past the chunker's limits). By lantern-cdc-1 up to the
        family's largest size, by lantern-fixed-1 above, which costs no more than the file's SHA-256."""
        if not self.deltas[1] or size < self.deltas[0]:
            return None
        raw = self.indexes.get(sha256) or Library.cut_before.get(sha256)
        if raw is None:
            try:
                if size <= self.deltas[1] and cdc.size_for(size) is not None:
                    made = cdc.index(Path(path).read_bytes())
                else:
                    with Path(path).open("rb") as f:
                        made = cdc.fixed_index(f)
            except OSError:
                return None
            if made is None or made[0]["sha256"] != sha256:
                return None     # past the limits, or it changed meanwhile: the next scan sees it
            raw = made[1]
            Library.cut_before[sha256] = raw
            while len(Library.cut_before) > 64:
                Library.cut_before.pop(next(iter(Library.cut_before)))
        self.indexes[sha256] = raw
        return {"url": f"{BASE}/v1/chunks/sha256/{sha256}", "size": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest()}

    def local_image(self, rel, title):
        """An image of the library's folder for the title `title` ((platform, title_id)), served on this server's
        origin at <base>/v1/media/<sha256>.<ext>, content-addressed (SPEC.md § 7.1); None when it is not one."""
        if not (isinstance(rel, str) and 0 < len(rel) <= 1024) or "\\" in rel or rel.startswith("/"):
            return None
        parts = rel.split("/")
        ext = parts[-1].rsplit(".", 1)[-1].lower() if "." in parts[-1] else ""
        if any(x in ("", ".", "..") or x.startswith(".") for x in parts) or ext not in IMAGE_TYPES:
            return None
        path = self.root / rel
        try:
            st = path.stat()
        except OSError:
            return None
        if not path.is_file() or st.st_size > IMAGE_LIMIT or not path.resolve().is_relative_to(self.root):
            return None
        memo = (rel, st.st_size, st.st_mtime_ns)
        if memo not in self.images:
            data = path.read_bytes()
            width = height = None
            if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
                width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
            self.images = {k: v for k, v in self.images.items() if k[0] != rel}
            self.images[memo] = (hashlib.sha256(data).hexdigest(), width, height)
        sha, width, height = self.images[memo]
        entry = self.media_next.setdefault(sha, {"path": path, "type": IMAGE_TYPES[ext], "ext": ext,
                                                 "size": st.st_size, "titles": set()})
        entry["titles"].add(title)
        out = {"url": f"{BASE}/v1/media/{sha}.{entry['ext']}", "sha256": sha}
        if width and height:
            out.update(width=width, height=height)
        return out

    def verified(self, message, signature):
        """Whether an author's signature verifies, remembered (SPEC.md § 8.4)."""
        memo = (message, signature["public_key"], signature["value"])
        if memo not in self.signatures:
            public, value = base64.b64decode(signature["public_key"]), base64.b64decode(signature["value"])
            self.signatures[memo] = ed25519.verify(public, message, value)
            if len(self.signatures) > 10000:
                self.signatures.pop(next(iter(self.signatures)))
        return self.signatures[memo]

    def zip_manifest(self, path, rel, st):
        """A zip's manifest: every file in it, at "/" + its name; None when one breaks SPEC.md § 8.2."""
        memo = (rel, st.st_size, st.st_mtime_ns)
        if memo in self.manifests:
            return self.manifests[memo]
        manifest = None
        try:
            with zipfile.ZipFile(path) as z:
                members = [i for i in z.infolist() if not i.is_dir()]
                links = [i.filename for i in members if (i.external_attr >> 16) & 0o170000 == 0o120000]
                bad = next((i.filename for i in members if not device_path_ok("/" + i.filename)), None)
                lower = [fold("/" + i.filename) for i in members]
                if len(members) > MANIFEST_LIMIT:
                    self.skip(rel, f"{len(members)} files, above {MANIFEST_LIMIT}")
                elif links:
                    self.skip(rel, f"a link, where a client writes only files ({links[0]!r})")
                elif bad is not None:
                    self.skip(rel, f"a path SPEC.md § 8.2 refuses ({bad!r})")
                elif len(set(lower)) != len(lower):
                    self.skip(rel, "two paths that differ only by case")
                else:
                    manifest = []
                    for i in members:
                        h, size = hashlib.sha256(), 0
                        with z.open(i) as f:
                            while chunk := f.read(CHUNK):
                                h.update(chunk)
                                size += len(chunk)
                        manifest.append({"path": "/" + i.filename, "size": size, "sha256": h.hexdigest()})
                    manifest.sort(key=lambda e: e["path"].encode())
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError, RuntimeError, EOFError, zlib.error) as e:
            self.skip(rel, f"not a zip this server can read ({e})")
        self.manifests = {k: v for k, v in self.manifests.items() if k[0] != rel}
        self.manifests[memo] = manifest
        return manifest

    # Cheats (SPEC.md § 10).

    def cheat_index(self):
        """cheats/index.json: the notes of the sets written through the API ({"schema":1, "notes":{path: note}}),
        None when it is of a newer schema (then it is never written over, and no set is written)."""
        path = self.root / "cheats" / "index.json"
        doc = read_versioned(path, "cheats/index.json")
        if doc is None:
            return None if path.exists() else {"schema": 1, "notes": {}}
        if not isinstance(doc.get("notes"), dict):
            doc["notes"] = {}
        return doc

    def scan_cheats(self, seen):
        root = self.root / "cheats"
        out = {}
        if not root.is_dir():
            return out
        notes = (self.cheat_index() or {}).get("notes", {})
        for path in sorted(root.rglob("*.txt")):
            parts = path.relative_to(root).parts
            rel = path.relative_to(self.root).as_posix()
            if any(p.startswith(".") for p in parts) or not path.is_file():
                continue
            if len(parts) == 3 and parts[0] in NO_BUILD:     # one set per game, no build (Annex A.2, A.3)
                platform, title_id, build_id = parts[0], parts[1], None
            elif len(parts) == 4 and PLATFORM.match(parts[0]) and parts[0] not in NO_BUILD:
                platform, title_id, build_id = parts[:3]
            elif len(parts) == 3:
                platform, (title_id, build_id) = "switch", parts[:2]
            else:
                self.skip(rel, "not cheats/[<platform>/]<title id>/<build id>/<source>.txt")
                continue
            profile = PROFILES.get(platform)
            pattern = (profile or {}).get("build_id", BUILD_ID)
            if not title_id_ok(platform, title_id) or (build_id is not None and not pattern.match(build_id)):
                self.skip(rel, "not a title id and a build id of its platform")
                continue
            st = path.stat()
            if st.st_size > CHEAT_LIMIT:
                self.skip(rel, f"above {CHEAT_LIMIT} bytes")
                continue
            cid = "cs_" + b64url(hmac.new(self.secret, b"cheat\0" + rel.encode(), "sha256").digest()[:12])
            out[cid] = {"path": path, "doc": {
                "id": cid, "platform": platform, "title_id": title_id,
                **({"build_id": build_id} if build_id is not None else {}), "source": clip(path.stem.replace("_", " ")), "updated": utc(st.st_mtime_ns),
                "size": st.st_size, "sha256": self.hashed(rel, path, st, seen)}}
            note = plain(notes.get(path.relative_to(root).as_posix()), 120)
            if note:
                out[cid]["doc"]["note"] = note
        return out

    def write_cheat(self, fields, replacing=None):
        """Writes a cheat set (SPEC.md § 10) to cheats/<platform>/<title id>/<build id>/<source>.txt, its note
        to cheats/index.json, and rescans; the new set's document. `replacing`: the set a PUT replaces."""
        root = self.root / "cheats"
        with self.lock:
            index = self.cheat_index()
            if index is None:
                raise Problem(503, "unavailable", "Unavailable", "cheats/index.json is of a newer schema than this "
                              "server: it writes no cheat set.", {"Retry-After": "3600"})
            rel = "/".join(p for p in (fields["platform"], fields["title_id"], fields.get("build_id"),
                                       fields["source"].replace(" ", "_") + ".txt") if p is not None)
            target = root / rel
            if replacing is None:
                twins = [target] + ([root / rel.split("/", 1)[1]] if fields["platform"] == "switch" else [])
                if any(t.exists() for t in twins):
                    raise Problem(409, "conflict", "Conflict", "A set of this source exists for this build: "
                                  "PUT replaces it.")
            elif replacing["path"] != target:
                raise bad_request("PUT replaces a set's text and note; its platform, title_id, build_id and "
                                  "source stay those of the set.")
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            tmp.write_text(fields["text"], encoding="utf-8")
            tmp.replace(target)
            key = target.relative_to(root).as_posix()
            if fields.get("note"):
                index["notes"][key] = fields["note"]
            else:
                index["notes"].pop(key, None)
            write_json(root / "index.json", index)
            self.scan()
            return next(e["doc"] for e in self.cheats.values() if e["path"] == target)

    def delete_cheat(self, entry):
        root = self.root / "cheats"
        with self.lock:
            index = self.cheat_index()
            if index is None:
                raise Problem(503, "unavailable", "Unavailable", "cheats/index.json is of a newer schema than this "
                              "server: it deletes no cheat set.", {"Retry-After": "3600"})
            path = entry["path"]
            path.unlink(missing_ok=True)
            if index["notes"].pop(path.relative_to(root).as_posix(), None) is not None:
                write_json(root / "index.json", index)
            folder = path.parent
            while folder != root and folder.is_dir() and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent
            self.scan()

    # Requests (SPEC.md § 11), kept in the state file.

    def requests(self):
        if not isinstance(self.state.get("requests"), list):
            self.state["requests"] = []
        return self.state["requests"]

    def request(self, user, platform, title_id):
        """(201 or 200, the request): a new one, or the account's open one for the same title."""
        with self.lock:
            mine = [r for r in self.requests() if isinstance(r, dict) and r.get("user") == user]
            same = next((r for r in mine if r.get("status") == "open" and r.get("platform") == platform
                         and r.get("title_id") == title_id), None)
            if same is not None:
                return 200, same
            if sum(r.get("status") == "open" for r in mine) >= REQUESTS_OPEN:
                raise slow_down(3600, f"At most {REQUESTS_OPEN} open requests per account.")
            entry = {"id": "r_" + secrets.token_urlsafe(9), "user": user, "platform": platform,
                     "title_id": title_id, "status": "open", "created": now_utc()}
            entry["updated"] = entry["created"]
            title = next((t for t in self.titles.values() if t.get("platform") == platform
                          and t.get("title_id") == title_id), None)
            if title and title.get("name"):
                entry["name"] = title["name"]
            self.requests().append(entry)
            self.save_state()
            self.emit("request", request_event(entry), {"user": user, "platform": platform})
            return 201, entry

    def decide(self, rid, decision, reason=None):
        """An admin's decision on the open request `rid` (SPEC.md § 11): (200, the request) once its status
        changed; 404 for an unknown one, 409 for one no longer open (done and declined are final)."""
        with self.lock:
            entry = next((r for r in self.requests() if isinstance(r, dict) and r.get("id") == rid), None)
            if entry is None:
                raise not_found("No such request.")
            if entry.get("status") != "open":
                raise Problem(409, "conflict", "Conflict", f"This request is {entry.get('status')} already: only an "
                              "open one changes (SPEC.md § 11).")
            entry["status"], entry["updated"] = REQUEST_DECISIONS[decision], now_utc()
            entry.pop("reason", None)
            if reason:
                entry["reason"] = reason
            self.save_state()
            self.emit("request", request_event(entry), {"user": entry.get("user"), "platform": entry.get("platform")})
            return entry

    def withdraw(self, user, rid):
        """Removes the account's own request `rid` (SPEC.md § 11); False when it has none of that id."""
        with self.lock:
            kept = [r for r in self.requests() if not (isinstance(r, dict) and r.get("user") == user
                                                       and r.get("id") == rid)]
            if len(kept) == len(self.requests()):
                return False
            gone = next(r for r in self.requests() if isinstance(r, dict) and r.get("user") == user and r.get("id") == rid)
            self.state["requests"] = kept
            self.save_state()
            self.emit("request", {"schema": 1, "id": rid, "platform": gone.get("platform"),
                                  "title_id": gone.get("title_id"), "deleted": True},
                      {"user": user, "platform": gone.get("platform")})
            return True

    def platforms(self):
        with self.lock:
            return sorted({e["doc"]["platform"] for e in self.apps.values()} | {p for p, _ in self.homebrew}
                          | {e["doc"]["platform"] for e in self.cheats.values()})

    def refresh(self, every):
        if time.monotonic() - self.scanned >= every:
            if self.fingerprint() == self.files_seen:
                self.scanned = time.monotonic()     # nothing a scan reads changed
            else:
                self.scan()

    def fingerprint(self):
        """What a scan reads, cheaply: each file below the root (dot ones and those in dot folders aside, as the
        scan skips them), its size and its time of change."""
        out = []
        for folder, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in names:
                if name.startswith("."):
                    continue
                path = os.path.join(folder, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                out.append((path, st.st_size, st.st_mtime_ns))
        out.sort()
        return out

    # Pages (SPEC.md § 6.2): sorted by key, ties broken by id; a cursor keeps
    # the last key read, so a page after a change neither skips nor repeats.

    def page(self, entries, sort, size, cursor, scope, view=lambda e: e["doc"]):
        with self.lock:
            if cursor:
                if not cursor.startswith("c_"):
                    raise bad_request("Unknown cursor.")
                kept = self.cursors.get(cursor)
                if kept is None:
                    raise Problem(410, "gone", "Cursor expired", "Read the list again from its start.")
                if kept[0] != (sort, scope):
                    raise bad_request("This cursor belongs to another listing.")
                after = kept[1]
            ordered = sorted(entries, key=lambda e: e["keys"][sort])
            if cursor:
                ordered = [e for e in ordered if e["keys"][sort] > after]
            items, more = ordered[:size], len(ordered) > size
            nxt = None
            if more:
                # The same page always gives the same cursor, so a page keeps its ETag.
                last = items[-1]["keys"][sort]
                nxt = "c_" + b64url(hmac.new(self.secret, json.dumps([sort, scope, last]).encode(), "sha256").digest()[:12])
                self.cursors[nxt] = ((sort, scope), last)
                self.cursors.move_to_end(nxt)
                while len(self.cursors) > CURSOR_LIMIT:
                    self.cursors.popitem(last=False)
            total = len(entries)
        return {"schema": 1, "items": [view(e) for e in items], "total": total, "next": nxt}

    def missing(self, platform, installed, want, formats=None, satisfies=None):
        """SPEC.md § 6.3, on one platform, from the console's installed apps. `formats` and `satisfies`, when not
        None, leave out the apps the device cannot install (L-6.3-3)."""
        with self.lock:
            apps = [e for e in self.apps.values() if e["doc"]["platform"] == platform]
            # An installed app that is one of ours also installs what it includes (L-6.3-4).
            installed = list(installed)
            for item in list(installed):
                for e in apps:
                    doc = e["doc"]
                    if doc["app_id"] == item["app_id"] and doc["version_code"] == item["version_code"]:
                        installed += doc.get("includes", [])
            replaces = PROFILES.get(platform, {}).get("replaces", False)
            by_app = {e["doc"]["app_id"]: e["doc"] for e in apps}
            have = {}
            for item in installed:
                known = by_app.get(item["app_id"])
                if known:
                    title, kind = known["title_id"], known["type"]
                elif platform == "switch" and ID16.match(item["app_id"]):
                    title, kind = derive(item["app_id"])
                else:
                    continue    # a game this server does not know
                if kind in ("base", "update"):
                    have[title] = max(have.get(title, -1), item["version_code"])
            ids = {i["app_id"] for i in installed}
            out = []
            for title, version in have.items():
                mine = [e for e in apps if e["doc"]["title_id"] == title]
                if replaces:
                    updates = [e for e in mine if e["doc"]["type"] == "base" and e["doc"]["app_id"] in ids]
                else:
                    updates = [e for e in mine if e["doc"]["type"] == "update"]
                newest = max((e["doc"]["version_code"] for e in updates), default=-1)
                if "update" in want and newest > version:
                    out += [e for e in updates if e["doc"]["version_code"] == newest]
                if "dlc" in want:
                    out += [e for e in mine if e["doc"]["type"] == "dlc" and e["doc"]["app_id"] not in ids]
            if "base" in want:
                out += [e for e in apps if e["doc"]["type"] == "base" and e["doc"]["title_id"] not in have]
            if formats is not None:
                out = [e for e in out if e["doc"]["format"] in formats]
            if satisfies is not None:
                out = [e for e in out if set(e["doc"].get("requires", ())) <= satisfies]
            return out

    def since(self, prefix, since):
        """The journal's entries after a `since` token of /v1/changes (s_) or /v1/titles/changes (t_)."""
        current = f"{prefix}_{self.epoch}_{self.seq}"
        if since is None:
            return None, current
        m = re.fullmatch(prefix + r"_([0-9a-f]{8})_(\d+)", since)
        if not m:
            raise bad_request("Unknown since token.")
        seq = int(m.group(2))
        if m.group(1) != self.epoch or seq < self.floor or seq > self.seq:
            raise Problem(410, "gone", "Token too old", "Read them all again.")
        return [j for j in self.journal if j[0] > seq], current

    def changes(self, since, platform):
        with self.lock:
            journal, current = self.since("s", since)
            if journal is None:
                return {"schema": 1, "added": [], "removed": [], "since": current}
            added, removed = set(), set()
            for _, kind, aid, p in journal:
                if kind in ("added", "removed") and (platform is None or p == platform):
                    (added if kind == "added" else removed).add(aid)
            docs = sorted((self.apps[a] for a in added if a in self.apps), key=lambda e: e["keys"]["name"])
            return {"schema": 1, "added": [e["doc"] for e in docs],
                    "removed": sorted(a for a in removed if a not in self.apps), "since": current}

    def title_changes(self, since, platform, prefs):
        with self.lock:
            journal, current = self.since("t", since)
            doc = {"schema": 1, "titles": [], "removed": [], "since": current, "more": False}
            if journal is None:
                return doc
            keys = {key for _, kind, key, p in journal
                    if kind in ("title", "untitled") and (platform is None or p == platform)}
            doc["titles"] = [self.title_doc(k, prefs) for k in sorted(keys) if k in self.titles]
            doc["removed"] = [dict(zip(("platform", "title_id"), k.split("/", 1))) for k in sorted(keys)
                              if k not in self.titles]
            return doc

    def title_doc(self, key, prefs):
        t = self.titles[key]
        doc = {"platform": t["platform"], "title_id": t["title_id"], "name": t["name"], "updated": t["updated"]}
        if t["release"]:
            doc["release"] = t["release"].isoformat()
        meta = t["meta"]
        for k in ("atlas", "publisher", "developer", "genres", "tags", "players", "ratings", "languages", "icon",
                  "banner", "screenshots", "video", "scores", "popularity", "similar", "also_on", "credits"):
            if k in meta:
                doc[k] = meta[k]
        for k in ("summary", "description"):
            if k in meta:
                text, language = localized(meta[k], prefs)
                doc[k] = text
                if language and "language" not in doc:
                    doc["language"] = language
        return doc

    def find(self, table, ident, platform):
        """The one entry of `table` (keyed (platform, id)) named `ident`; 400 when several platforms have it."""
        with self.lock:
            found = [v for (p, i), v in table.items() if i == ident and (platform is None or p == platform)]
        if not found:
            raise not_found("Not on this server" + (f" for {platform}." if platform else "."))
        if len(found) > 1:
            raise bad_request("Several platforms have it: name one (Lantern-Platform).")
        return found[0]


# --- Save backups -----------------------------------------------------------

class Saves:
    """Save backups (SPEC.md § 9) in a folder: index.json (schema 1: every
    backup and open upload, with the account it belongs to), archives/ and
    uploads/. An index of a newer schema, or one this server cannot read,
    makes the family unavailable, and is never written over."""

    PUBLIC = ("platform", "title_id", "save_id", "created", "size", "sha256", "kind", "game_version_code",
              "profile", "slot", "note", "device", "encryption", "parents", "sealed")

    def __init__(self, folder, body=SAVE_BODY, size=SAVE_SIZE, chunk=SAVE_CHUNK, kept=SAVES_KEPT,
                 hours=UPLOAD_HOURS, total=SAVES_TOTAL, new=True):
        self.folder, self.new = Path(folder), new      # new False: closed to new ones (SPEC.md § 9.1)
        self.body, self.size, self.chunk, self.kept, self.hours = body, size, chunk, kept, hours
        self.total = max(total, size)
        self.lock = threading.RLock()
        self.path = self.folder / "index.json"
        doc = read_versioned(self.path, "saves index")
        self.available = doc is not None or not self.path.exists()
        self.index = doc or {"schema": 1}
        if not isinstance(self.index.get("saves"), list):
            self.index["saves"] = []
        if not isinstance(self.index.get("uploads"), dict):
            self.index["uploads"] = {}

    def write(self):
        if not self.available:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json(self.path, self.index)

    def archive(self, save_id):
        return self.folder / "archives" / f"{save_id}.zip"

    def part(self, upload_id):
        return self.folder / "uploads" / f"{upload_id}.part"

    @classmethod
    def public(cls, entry):
        return {k: entry[k] for k in cls.PUBLIC if k in entry}

    def mine(self, user):
        return [e for e in self.index["saves"] if isinstance(e, dict) and e.get("user") == user
                and isinstance(e.get("save_id"), str) and isinstance(e.get("created"), str)]

    def list(self, user, platform=None, title_id=None):
        with self.lock:
            found = [e for e in self.mine(user) if (platform is None or e.get("platform") == platform)
                     and (title_id is None or e.get("title_id") == title_id)]
            order = {id(e): i for i, e in enumerate(self.index["saves"])}
            found.sort(key=lambda e: (e.get("platform", ""), e.get("title_id", ""), e["created"], order[id(e)]))
            # Newest first per title.
            out, group = [], []
            for e in found:
                if group and (group[-1].get("platform"), group[-1].get("title_id")) != (e.get("platform"), e.get("title_id")):
                    out += reversed(group)
                    group = []
                group.append(e)
            return [self.public(e) for e in out + list(reversed(group))]

    def find(self, user, title_id, save_id, platform):
        """The backup `save_id` of `title_id`; None when there is none. Its id is
        the server's own, so it never names backups on two platforms."""
        with self.lock:
            return next((e for e in self.mine(user) if e["save_id"] == save_id and e.get("title_id") == title_id
                         and (platform is None or e.get("platform") == platform)), None)

    def beyond(self, user, entry):
        """What `entry`, not yet kept, would have dropped: the oldest of its title beyond `kept`, but for the
        heads (backups with parents that no other names) and each device's newest (SPEC.md § 9.6)."""
        same = [e for e in self.mine(user) if e.get("platform") == entry["platform"]
                and e.get("title_id") == entry["title_id"]] + [entry]
        named = {p for e in same for p in e.get("parents") or ()}
        newest = {e["device_id"]: e for e in same if e.get("device_id")}
        spare = [e for e in same if not ("parents" in e and e.get("save_id") not in named)
                 and e is not entry and not any(e is n for n in newest.values())]
        return spare[:max(0, len(same) - self.kept)]

    def room(self, user, size, going=()):
        """413 when the account would hold more than `total` bytes (SPEC.md § 9.6): nothing is dropped for it."""
        held = sum(e.get("size", 0) for e in self.mine(user) if not any(e is g for g in going))
        if held + size > self.total:
            raise Problem(413, "too_large", "Too large", f"This account keeps {self.total} bytes of save backups "
                          "at most here: erase some.")

    def check_room(self, user, fields, size):
        with self.lock:
            self.room(user, size, self.beyond(user, fields))

    def add(self, user, source, sha256, size, fields):
        """Keeps the archive at `source` as a new backup, then drops what beyond() says."""
        with self.lock:
            going = self.beyond(user, fields)
            self.room(user, size, going)
            save_id = "s_" + secrets.token_urlsafe(9)
            target = self.archive(save_id)
            target.parent.mkdir(parents=True, exist_ok=True)
            source.replace(target)
            entry = {"user": user, **fields, "save_id": save_id, "created": now_utc(), "size": size, "sha256": sha256}
            self.index["saves"].append(entry)
            for old in going:
                self.drop(old)
            self.write()
            return self.public(entry)

    def drop(self, entry):
        with self.lock:
            self.index["saves"] = [e for e in self.index["saves"] if e is not entry]
            try:
                self.archive(entry["save_id"]).unlink()
            except OSError:
                pass

    def delete(self, entry):
        with self.lock:
            self.drop(entry)
            self.write()

    # Resumable uploads (SPEC.md § 9.3).

    def purge(self):
        now = datetime.now(timezone.utc)
        for uid, s in list(self.index["uploads"].items()):
            try:
                gone = datetime.fromisoformat(str(s.get("expires")).replace("Z", "+00:00")) <= now
            except ValueError:
                gone = True
            if gone:
                self.abandon(uid, write=False)

    def open(self, user, fields, size, sha256):
        with self.lock:
            self.purge()
            self.check_room(user, fields, size)
            uid = "u_" + secrets.token_urlsafe(18)
            expires = (datetime.now(timezone.utc) + timedelta(hours=self.hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.index["uploads"][uid] = {"user": user, **fields, "size": size, "sha256": sha256,
                                          "expires": expires}
            part = self.part(uid)
            part.parent.mkdir(parents=True, exist_ok=True)
            part.write_bytes(b"")
            self.write()
            return uid, expires

    def session(self, uid, user):
        with self.lock:
            self.purge()
            s = self.index["uploads"].get(uid)
            return s if isinstance(s, dict) and s.get("user") == user else None

    def offset(self, uid):
        try:
            return self.part(uid).stat().st_size
        except OSError:
            return 0

    def append(self, uid, offset, data):
        """The new offset; a Problem when `offset` is not the server's (409) or goes past the size."""
        with self.lock:
            s = self.index["uploads"][uid]
            have = self.offset(uid)
            if offset != have:
                raise Problem(409, "conflict", "Wrong offset", f"This upload is at {have}.",
                              {"Upload-Offset": str(have)})
            if have + len(data) > s["size"]:
                raise bad_request(f"This chunk goes past the upload's size, {s['size']} bytes.")
            with self.part(uid).open("ab") as f:
                f.write(data)
            return have + len(data)

    def finish(self, uid):
        """The save entry once the whole archive is in and matches its sha256; 422 otherwise."""
        with self.lock:
            s = self.index["uploads"].pop(uid)
            part = self.part(uid)
            try:
                if sha256_file(part) != s["sha256"]:
                    raise digest_mismatch("The archive's SHA-256 is not the one announced; it was discarded.")
                with part.open("rb") as f:
                    archive_check(f.read(16), part, s.get("encryption"))
                fields = {k: s[k] for k in (*self.PUBLIC, "device_id") if k in s and k not in ("size", "sha256")}
                return self.add(s["user"], part, s["sha256"], s["size"], fields)
            finally:
                if part.exists():
                    part.unlink()
                self.write()

    def delete_user(self, user):
        """Erases every backup and upload of an account (SPEC.md § 5.7)."""
        with self.lock:
            for entry in self.mine(user):
                self.drop(entry)
            for uid, sess in list(self.index["uploads"].items()):
                if isinstance(sess, dict) and sess.get("user") == user:
                    self.abandon(uid, write=False)
            self.write()

    def abandon(self, uid, write=True):
        with self.lock:
            self.index["uploads"].pop(uid, None)
            try:
                self.part(uid).unlink()
            except OSError:
                pass
            if write:
                self.write()


class AppBackups:
    """The apps' own backups (SPEC.md § 9.5) in a folder: index.json (schema 1: every backup, with the account it
    belongs to) and data/, the bytes as sent. An index of a newer schema, or one this server cannot read, makes
    the family unavailable, and is never written over."""

    PUBLIC = ("platform", "homebrew", "backup_id", "created", "size", "sha256", "device", "device_id", "encryption",
              "parts", "app_version")

    def __init__(self, folder, size=APP_BACKUP_SIZE, kept=APP_BACKUPS_KEPT, total=APP_BACKUPS_TOTAL, new=True, parts=None):
        self.folder = Path(folder)
        self.size, self.kept, self.total, self.new, self.parts = size, kept, total, new, parts
        self.lock = threading.RLock()
        self.path = self.folder / "index.json"
        doc = read_versioned(self.path, "apps' backups index")
        self.available = doc is not None or not self.path.exists()
        self.index = doc or {"schema": 1}
        if not isinstance(self.index.get("backups"), list):
            self.index["backups"] = []

    def write(self):
        if self.available:
            self.folder.mkdir(parents=True, exist_ok=True)
            write_json(self.path, self.index)

    def limits(self):
        return {"app_backup_size": self.size, "app_backups_kept": self.kept,
                **({} if self.new else {"app_backups_new": False}),
                **({"app_backup_parts": self.parts} if self.parts else {})}

    def forget_parts(self):
        """A server that asks no more what backups hold erases what it was told (SPEC.md § 9.5)."""
        with self.lock:
            told = [e for e in self.index["backups"] if isinstance(e, dict) and ("parts" in e or "app_version" in e)]
            for e in told:
                e.pop("parts", None)
                e.pop("app_version", None)
            if told:
                self.write()

    def data(self, backup_id):
        return self.folder / "data" / f"{backup_id}.bin"

    @classmethod
    def public(cls, entry):
        return {k: entry[k] for k in cls.PUBLIC if k in entry}

    def of(self, user, homebrew=None, platform=None):
        """The account's, as they came: the oldest first."""
        with self.lock:
            return [e for e in self.index["backups"] if isinstance(e, dict) and e.get("user") == user
                    and isinstance(e.get("backup_id"), str) and is_int(e.get("n"))
                    and homebrew in (None, e.get("homebrew"))
                    and platform in (None, e.get("platform"))]

    def add(self, user, data, fields):
        """(the entry, whether it is new): the one kept already when this device sends the same bytes again."""
        sha = hashlib.sha256(data).hexdigest()
        with self.lock:
            same = [e for e in self.of(user, fields["homebrew"], fields["platform"])
                    if e.get("device_id") == fields["device_id"]]
            again = next((e for e in same if e.get("sha256") == sha), None)
            if again is not None:
                return self.public(again), False
            going = same[:max(0, len(same) + 1 - self.kept)]
            held = sum(e["size"] for e in self.of(user) if not any(e is g for g in going))
            if held + len(data) > self.total:
                raise Problem(413, "too_large", "Too large", f"This account keeps {self.total} bytes of apps' backups "
                              "at most here: erase some.")
            n = self.index["count"] = int(self.index.get("count") or 0) + 1     # its place in a listing, for good
            entry = {"user": user, "n": n, **fields, "backup_id": "b_" + secrets.token_urlsafe(9), "created": now_utc(),
                     "size": len(data), "sha256": sha}
            target = self.data(entry["backup_id"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            self.index["backups"].append(entry)
            if not self.drop(going):
                self.write()
            return self.public(entry), True

    def drop(self, entries):
        """Erases backups, their bytes with them; whether there were any."""
        if not entries:
            return False
        with self.lock:
            self.index["backups"] = [e for e in self.index["backups"] if not any(e is g for g in entries)]
            self.write()
            for e in entries:
                self.data(e["backup_id"]).unlink(missing_ok=True)
        return True


def archive_check(start, path, encryption):
    """A backup's bytes as SPEC.md § 9 and § 9.4 want them: a zip in clear; encrypted, the header of
    lantern-save-e2e-1 with the key id of its metadata. 400 otherwise."""
    if encryption:
        if start[:8] != E2E_MAGIC or start[8:16].hex() != encryption["key_id"]:
            raise bad_request("An encrypted backup begins with LTNE2E01 and its key id (SPEC.md § 9.4); this one "
                              "was discarded.")
    elif not zipfile.is_zipfile(path):
        raise bad_request("A save is a zip archive; this one was discarded.")


def save_lineage(parents, sealed, encryption):
    """{"parents", "sealed"} of a backup (SPEC.md § 9.6), those given; 400 for another form."""
    out = {}
    if parents is not None:
        if not (isinstance(parents, list) and len(parents) <= 8
                and all(isinstance(p, str) and CORE_ID.match(p) for p in parents) and len(set(parents)) == len(parents)):
            raise bad_request("parents is 8 save_ids at most, each once (SPEC.md § 9.6).")
        out["parents"] = parents
    if sealed is not None:
        try:
            raw = base64.b64decode(sealed, validate=True) if len(sealed) <= SEALED_CHARS else b""
        except (TypeError, ValueError):
            raw = b""
        if not encryption or len(raw) < SEALED_LEAST or raw[:16] != SEAL_MAGIC + bytes.fromhex(encryption["key_id"]):
            raise bad_request("sealed goes with an encrypted backup, and begins with LTNSEAL1 and its key id "
                              "(SPEC.md § 9.6).")
        out["sealed"] = sealed
    return out


def app_parts_headers(parts, version):
    """{"parts", "app_version"} of Lantern-App-Backup-Parts and Lantern-App-Version (SPEC.md § 9.5), {} without
    them; 400 for one without the other, or of another form."""
    if parts is None and version is None:
        return {}
    ids = [p.strip(" \t") for p in (parts or "").split(",")]
    if (version is None or not APP_VERSION.match(version) or not 1 <= len(ids) <= 32 or len(set(ids)) != len(ids)
            or not all(APP_PART_ID.match(p) for p in ids)):
        raise bad_request("Lantern-App-Backup-Parts is 1 to 32 ids, each once, and goes with Lantern-App-Version, "
                          "1 to 64 printable characters (SPEC.md § 9.5).")
    return {"parts": ids, "app_version": version}


def encryption_of(value, wanted=E2E_SCHEME):
    """A backup's encryption (SPEC.md § 9.4, § 9.5): {"scheme", "key_id"} of the scheme wanted; 400 otherwise."""
    if not (isinstance(value, dict) and value.get("scheme") == wanted and isinstance(value.get("key_id"), str)
            and KEY_ID.match(value["key_id"])):
        raise bad_request(f"encryption is {{scheme: {wanted}, key_id: 16 hex digits}} (SPEC.md § 9.4, § 9.5).")
    return {"scheme": wanted, "key_id": value["key_id"]}


def encryption_header(header, wanted=E2E_SCHEME):
    """Lantern-Save-Encryption: <the scheme wanted>; key_id=<16 hex> (SPEC.md § 9.4), as encryption_of() reads it."""
    scheme, _, params = header.partition(";")
    fields = dict(p.strip().partition("=")[::2] for p in params.split(";") if p.strip())
    return encryption_of({"scheme": scheme.strip(), "key_id": fields.get("key_id")}, wanted)


# --- Accounts -----------------------------------------------------------

SCRYPT_N = 2 ** 17      # OWASP's scrypt setting: 128 MiB, about a quarter of a second


def _scrypt(password, salt, n, r, p):
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=256 * 1024 * 1024 + 128 * n * r)


def hash_password(password, n=SCRYPT_N):
    salt = secrets.token_bytes(16)
    return f"scrypt${n}${8}${1}${b64url(salt)}${b64url(_scrypt(password, salt, n, 8, 1))}"


def check_password(password, stored):
    """True when `password` is the one `stored` hashes: `scrypt$n$r$p$salt$hash`, or the `pbkdf2-sha256$…` of
    older versions (read only, until the file is made again with --hash-password)."""
    try:
        parts = stored.split("$")
        if parts[0] == "scrypt":
            _, n, r, p, salt, digest = parts
            n, r, p = int(n), int(r), int(p)
            if not (2 <= n <= 2 ** 20 and n & (n - 1) == 0 and 1 <= r <= 16 and 1 <= p <= 16):
                return False
            got = _scrypt(password, unb64url(salt), n, r, p)
        else:
            algo, iterations, salt, digest = parts
            assert algo == "pbkdf2-sha256"
            got = hashlib.pbkdf2_hmac("sha256", password.encode(), unb64url(salt), int(iterations))
        return hmac.compare_digest(got, unb64url(digest))
    except (ValueError, AssertionError):
        return False


def unauthorized(challenge, detail):
    return Problem(401, "unauthorized", "Unauthorized", detail, {"WWW-Authenticate": challenge})


CHALLENGE = 'Bearer realm="lantern"'


class Accounts:
    """users.json (SPEC.md § 5): who may sign in on /pair, and with which scopes;
    and what the administration API changed or made (SPEC.md § 5.7), kept in
    the state file under "accounts": {name: {"scopes"?, "state"?, "created"?}},
    which overrides users.json's scopes and state, and holds the accounts made
    without a password."""

    def __init__(self, path):
        self.public, self.users, self.store = True, {}, None
        self.pairing = path is not None     # a server with accounts pairs (a private one MUST)
        if path is None:
            return
        doc = read_versioned(Path(path), "users file")
        self.public = bool(doc and doc.get("public"))   # unreadable or newer: private, nobody signs in
        for u in (doc or {}).get("users", []):
            if isinstance(u, dict) and isinstance(u.get("name"), str) and isinstance(u.get("password"), str):
                self.users[u["name"]] = u

    def attach(self, store):
        """The Library whose state keeps the administration's changes."""
        self.store = store

    def changes(self):
        if self.store is None:
            return {}
        table = self.store.state.get("accounts")
        if not isinstance(table, dict):
            table = self.store.state["accounts"] = {}
        return table

    def get(self, name):
        """The account `name`, users.json's with the administration's changes; None when there is none."""
        if not isinstance(name, str):
            return None
        base, extra = self.users.get(name), self.changes().get(name)
        if base is None and not isinstance(extra, dict):
            return None
        user = dict(base or {"name": name, "scopes": [], "state": "active"})
        if isinstance(extra, dict):
            user.update({k: extra[k] for k in ("scopes", "state", "created", "suspension") if k in extra})
        return user

    def names(self):
        return sorted(set(self.users) | {n for n, v in self.changes().items() if isinstance(v, dict)})

    def anonymous(self):
        return {"state": "anonymous", "scopes": ["library"] if self.public else []}

    def scopes(self, user):
        return [s for s in user.get("scopes", []) if s in SCOPES]

    def sign_in(self, name, password):
        """The user, when the password is theirs; None otherwise."""
        user = self.users.get(name)
        ok = check_password(password, user["password"] if user else NO_USER)
        if ok and user and user["password"].startswith("pbkdf2-"):
            log(f"the hash of {name} is an old pbkdf2 one: make it again with --hash-password")
        return self.get(name) if ok and user else None

    def create(self, name, scopes, state="active"):
        """A new account, without a password (SPEC.md § 5.7); 409 when the name is taken."""
        with self.store.lock:
            if self.get(name) is not None:
                raise Problem(409, "conflict", "Conflict", f"An account named {name} exists already.")
            self.changes()[name] = {"scopes": list(scopes), "state": state, "created": now_utc()}
            self.store.save_state()
        return self.get(name)

    def update(self, name, state=None, scopes=None, suspension=None):
        with self.store.lock:
            if self.get(name) is None:
                raise not_found("No such account.")
            entry = self.changes().setdefault(name, {})
            if state is not None:
                entry["state"] = state
                if state == "frozen":
                    entry["suspension"] = dict(suspension or {})
                else:
                    entry.pop("suspension", None)       # its reason with it (L-5.11-13)
            if scopes is not None:
                entry["scopes"] = list(scopes)
            self.store.save_state()
        return self.get(name)

    def delete(self, name):
        """Removes an account the administration API made (SPEC.md § 5.7); 409 for one users.json defines, which
        this server only reads. What belongs to the account is erased by LanternServer.delete_account()."""
        with self.store.lock:
            if name in self.users:
                raise Problem(409, "conflict", "Conflict", f"The account {name} is defined in the server's users "
                              "file, which it only reads: remove it there.")
            self.changes().pop(name, None)
            self.store.save_state()

    def resolve(self, header, tokens):
        """(the caller's account, its token's record) from its bearer token, or a 401 Problem (SPEC.md § 5.1)."""
        if not header:
            return self.anonymous(), None
        scheme, _, value = header.strip().partition(" ")
        if scheme.lower() != "bearer" or not value.strip():
            raise unauthorized(CHALLENGE, "Send a token from pairing: Authorization: Bearer <token>.")
        record = tokens.find(value.strip())
        user = self.get(record["user"]) if record else None
        if user is None:
            raise unauthorized(CHALLENGE + ', error="invalid_token"', "Unknown, revoked or expired token.")
        mine = self.scopes(user)
        scopes = [s for s in record.get("scopes", []) if s in mine]
        state = "frozen" if frozen(user) else "active"
        account = {"name": clip(user["name"]), "state": state, "scopes": scopes, "bound": bool(record.get("key"))}
        if state == "frozen":
            account["suspension"] = suspension_of(user)
        if isinstance(record.get("rating_cap"), dict):
            account["rating_cap"] = record["rating_cap"]
        return account, record


# --- Suspension (SPEC.md § 5.11) ---------------------------------------------

REASON_SIZE = 512


def frozen(user):
    """Whether the account is suspended now: a suspension with an `until` ends by itself (L-5.11-4)."""
    if user.get("state") != "frozen":
        return False
    until = (user.get("suspension") or {}).get("until")
    return not (isinstance(until, str) and until <= now_utc())


def suspension_of(user):
    """`account.suspension` of a suspended account: what its operator wrote for it to read, and no more."""
    kept = user.get("suspension") or {}
    return {"of": "account", **{k: kept[k] for k in ("reason", "language", "until") if kept.get(k)}}


def messages_open(user):
    """Whether a suspended account keeps its messages: yes, unless its operator closed them (L-5.11-8)."""
    return (user.get("suspension") or {}).get("messages") is not False


def suspension_field(value):
    """The `suspension` an administrator gives with `state: frozen`; 400 on another form (L-5.11-3)."""
    if not isinstance(value, dict):
        raise bad_request("suspension is an object (SPEC.md § 5.11).")
    out = {}
    reason = value.get("reason")
    if reason is not None:
        if not (isinstance(reason, str) and reason.strip() and len(reason.encode()) <= REASON_SIZE
                and not any(c != "\n" and unicodedata.category(c) == "Cc" for c in reason)):
            raise bad_request(f"reason is a text of 1 to {REASON_SIZE} bytes, a line feed its only control character.")
        out["reason"] = reason
    language = value.get("language")
    if language is not None:
        if not (isinstance(language, str) and LANGUAGE_TAG.match(language)):
            raise bad_request("language is a language tag.")
        out["language"] = language
    until = value.get("until")
    if until is not None:
        if not (isinstance(until, str) and UTC_TIME.match(until) and until > now_utc()):
            raise bad_request("until is a time to come, 2026-12-07T00:00:00Z.")
        out["until"] = until
    if value.get("messages") is not None:
        if not isinstance(value["messages"], bool):
            raise bad_request("messages is true or false.")
        out["messages"] = value["messages"]
    return out


# --- Sync (SPEC.md § 20) ------------------------------------------------------

def sync_time(text, now, skew):
    """An item's `updated`, to the millisecond (2026-10-30T09:12:03.250Z), one more than `skew` seconds ahead of
    `now` (a datetime) taken as `now` (SPEC.md § 20.4); None when it is not such a time."""
    m = UPDATED.match(text) if isinstance(text, str) else None
    if not m:
        return None
    try:
        when = datetime.fromisoformat(m.group(1) + (m.group(2) or ".0").ljust(4, "0") + "+00:00")
    except ValueError:
        return None
    if when > now + timedelta(seconds=skew):
        when = now
    # The year on 4 digits whatever the C library's strftime does with one before 1000 (it writes "26").
    return f"{when.year:04d}-" + when.strftime("%m-%dT%H:%M:%S.") + f"{when.microsecond // 1000:03d}Z"


def canonical(value):
    """A value's canonical JSON (SPEC.md § 2.3, § 20.4): RFC 8785's, numbers as ECMAScript writes them."""
    return cdc.canonical(value)


def sync_wins(sent, have):
    """Whether the item sent replaces the one kept (SPEC.md § 20.4's merge rule): the later `updated`; on the same,
    a deletion; between two values, the greater canonical JSON. An item whose canonical JSON is the same as the one
    kept does not: the server keeps its own."""
    if have is None:
        return True
    if sent["updated"] != have["updated"]:
        return sent["updated"] > have["updated"]
    deleted, kept_deleted = bool(sent.get("deleted")), bool(have.get("deleted"))
    if deleted != kept_deleted:
        return deleted
    return not deleted and canonical(sent["value"]) > canonical(have["value"])


class Sync:
    """Sync data (SPEC.md § 20) in a file (schema 1): {"accounts": {name: {"generation", "collections":
    {collection: {"rev", "floor", "items": {key: item}}}}}}, an item {"key", "value" or "deleted", "updated",
    "rev", "kept"}, `kept` the server's time when it took it, for a deletion's retention, `floor` the revision
    below which deletions were dropped. A file of a newer schema, or unreadable, makes the family unavailable,
    and is never written over; its unknown keys are kept."""

    def __init__(self, path, limit=SYNC_ITEMS, skew=signatures.SKEW):
        self.path, self.limit, self.skew = Path(path), limit, skew
        self.lock = threading.RLock()
        doc = read_versioned(self.path, "sync file")
        self.available = doc is not None or not self.path.exists()
        self.doc = doc or {"schema": 1}
        if not isinstance(self.doc.get("accounts"), dict):
            self.doc["accounts"] = {}

    def write(self):
        if self.available:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            write_json(self.path, self.doc)

    def account(self, user):
        acc = self.doc["accounts"].get(user)
        if not (isinstance(acc, dict) and isinstance(acc.get("generation"), str)):
            acc = self.doc["accounts"][user] = {"generation": "g_" + secrets.token_urlsafe(9), "collections": {}}
        if not isinstance(acc.get("collections"), dict):
            acc["collections"] = {}
        return acc

    def collection(self, user, name):
        acc = self.account(user)
        col = acc["collections"].get(name)
        if not (isinstance(col, dict) and is_int(col.get("rev")) and isinstance(col.get("items"), dict)):
            col = acc["collections"][name] = {"rev": 0, "floor": 0, "items": {}}
        self.purge(col)
        return acc, col

    @staticmethod
    def purge(col):
        """Drops the deletions kept longer than TOMBSTONE_DAYS (SPEC.md § 20.5), and raises the floor."""
        limit = (datetime.now(timezone.utc) - timedelta(days=TOMBSTONE_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for key, item in list(col["items"].items()):
            if isinstance(item, dict) and item.get("deleted") and str(item.get("kept", "")) < limit:
                col["floor"] = max(col.get("floor", 0), item.get("rev", 0))
                del col["items"][key]

    @staticmethod
    def public(item):
        return {k: item[k] for k in ("key", "value", "deleted", "updated", "rev") if k in item}

    def overview(self, user):
        with self.lock:
            acc = self.account(user)
            out = {}
            for name in SYNC_COLLECTIONS:
                _, col = self.collection(user, name)
                out[name] = {"rev": col["rev"], "items": sum(1 for i in col["items"].values() if not i.get("deleted"))}
            self.write()
            return acc["generation"], out

    def read(self, user, name, since):
        """(generation, rev, items): with `since`, every item changed after it, deletions included; without,
        every live item. 410 when the deletions that far back are gone, 400 for a revision never given."""
        with self.lock:
            acc, col = self.collection(user, name)
            if since is None:
                items = [i for i in col["items"].values() if not i.get("deleted")]
            else:
                if since > col["rev"]:
                    raise bad_request("This revision was never given: read the collection whole.")
                if since < col.get("floor", 0):
                    raise Problem(410, "gone", "Revision too old", "Its deletions are gone: read the collection whole.")
                items = [i for i in col["items"].values() if i.get("rev", 0) > since]
            return acc["generation"], col["rev"], [self.public(i) for i in items]

    def merge(self, user, name, generation, items, if_match=None):
        """Merges items sent (SPEC.md § 20.4): (generation, rev, each item as kept, changed or not)."""
        now = datetime.now(timezone.utc)
        with self.lock:
            acc, col = self.collection(user, name)
            if generation != acc["generation"]:
                raise Problem(409, "conflict", "Conflict", "This sync data was deleted since: ask the user again "
                              "before sending anything (SPEC.md § 20.3).")
            if if_match is not None and if_match != f'"{acc["generation"]}-{col["rev"]}"':
                raise Problem(412, "precondition_failed", "Precondition failed", "The collection changed since it "
                              "was read: read it again.")
            fresh = sum(1 for i in items if i["key"] not in col["items"])
            if len(col["items"]) + fresh > self.limit:
                raise Problem(413, "too_large", "Too large", f"A collection holds {self.limit} items at most here.")
            out = []
            for sent in items:
                sent = dict(sent, updated=sync_time(sent["updated"], now, self.skew))
                have = col["items"].get(sent["key"])
                if sync_wins(sent, have):
                    col["rev"] += 1
                    kept = {"key": sent["key"], "updated": sent["updated"], "rev": col["rev"],
                            "kept": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
                    if sent.get("deleted"):
                        kept["deleted"] = True
                    else:
                        kept["value"] = sent["value"]
                    col["items"][sent["key"]] = have = kept
                out.append(self.public(have))
            self.write()
            return acc["generation"], col["rev"], out

    def erase(self, user, name=None):
        """Erases a collection of the account, or all its sync data (SPEC.md § 20.5): a new generation."""
        with self.lock:
            acc = self.account(user)
            if name is None:
                acc["collections"] = {}
            else:
                acc["collections"].pop(name, None)
            acc["generation"] = "g_" + secrets.token_urlsafe(9)
            self.write()
            return acc["generation"]

    def forget(self, user):
        """Erases an account's sync data, the account being deleted (SPEC.md § 5.7, § 20.5)."""
        with self.lock:
            if self.doc["accounts"].pop(user, None) is not None:
                self.write()


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def device_id(key):
    """A device's id for the administration API (SPEC.md § 5.7): from its token's hash, never the token."""
    return "d_" + key[:16]


class Tokens:
    """Device tokens (SPEC.md § 5.1), hashed, in the state file under "tokens":
    {sha256 of the token: {"user", "device", "scopes", "created", "expires"?,
    "key"? (the device's public key, base64: SPEC.md § 5.4), "rating_cap"?,
    "invitation"?, "app"? (what its client says of itself), "last_used"?}}."""

    def __init__(self, store):
        self.store = store      # the Library: its state, lock and state file

    def table(self):
        tokens = self.store.state.get("tokens")
        if not isinstance(tokens, dict):
            tokens = self.store.state["tokens"] = {}
        return tokens

    def issue(self, user, device, scopes, lifetime=None, key=None, rating_cap=None, invitation=None, app=None):
        token = "et_" + secrets.token_urlsafe(32)   # 256 bits
        record = {"user": user, "device": device, "scopes": list(scopes), "created": now_utc()}
        if lifetime:
            record["expires"] = now_utc(lifetime)
        if key:
            record["key"] = base64.b64encode(key).decode()
        if rating_cap:
            record["rating_cap"] = dict(rating_cap)
        if invitation:
            record["invitation"] = invitation
        if app:
            record["app"] = dict(app)
        with self.store.lock:
            self.store.reload_tokens()
            self.table()[token_hash(token)] = record
            self.store.save_state()
        return token

    @staticmethod
    def live(record):
        if not isinstance(record, dict) or not isinstance(record.get("user"), str):
            return False
        expires = record.get("expires")
        if expires is not None:
            try:
                if datetime.fromisoformat(str(expires).replace("Z", "+00:00")) <= datetime.now(timezone.utc):
                    return False
            except ValueError:
                return False     # an expiry it cannot read: not trusted
        return True

    def find(self, token):
        self.store.reload_tokens()
        with self.store.lock:
            record = self.table().get(token_hash(token))
        return record if self.live(record) else None

    def devices(self):
        """(device id, record) of every live token."""
        self.store.reload_tokens()
        with self.store.lock:
            return [(device_id(k), r) for k, r in self.table().items() if self.live(r)]

    def known(self):
        """The ids of the devices that have a token, expired ones too: not revoked."""
        self.store.reload_tokens()
        with self.store.lock:
            return {device_id(k) for k in self.table()}

    def update(self, did, **fields):
        """Changes fields of device `did`'s record; the record, or None when its token is gone."""
        with self.store.lock:
            self.store.reload_tokens()
            record = next((r for k, r in self.table().items() if device_id(k) == did), None)
            if record is not None and any(record.get(k) != v for k, v in fields.items()):
                record.update(fields)
                self.store.save_state()
            return record

    def reading(self, accounts, library, did, thumbprint, platform):
        """The files that device `did` may read now (SPEC.md § 27.1); None when it is revoked, has another key, or its account
        may read nothing."""
        with self.store.lock:
            record = next((r for k, r in self.table().items() if device_id(k) == did), None)
        user = accounts.get(record["user"]) if self.live(record) else None
        if not user or user.get("state", "active") != "active" or "library" not in accounts.scopes(user) \
                or "library" not in record["scopes"] \
                or not record.get("key") or signatures.thumbprint(base64.b64decode(record["key"])) != thumbprint:
            return None
        return library.readable(platform, record.get("rating_cap"))

    def used(self, did):
        """Notes that a request came with device `did`'s token: to the minute, so written once a minute at most
        (SPEC.md § 5.8)."""
        return self.update(did, last_used=now_utc()[:-3] + "00Z")

    def revoke_user(self, user):
        """Revokes every token of an account (SPEC.md § 5.7, an account deleted)."""
        with self.store.lock:
            self.store.reload_tokens()
            found = [k for k, r in self.table().items() if isinstance(r, dict) and r.get("user") == user]
            for k in found:
                del self.table()[k]
            if found:
                self.store.save_state()

    def revoke(self, did):
        """Revokes the token of device `did` (SPEC.md § 5.7, § 5.8): its record, or None when there is none."""
        with self.store.lock:
            self.store.reload_tokens()
            found = [self.table().pop(k) for k in list(self.table()) if device_id(k) == did]
            if found:
                self.store.save_state()
        return found[0] if found else None


class Activity:
    """What the accounts' devices did (SPEC.md § 5.8), in the state file under "activity": {account: [{"id", "n"
    (its order), "kind", "time", "device", "did" (the device's id), "platform"?, "title_id"? or "homebrew"?,
    "name"?}]}. Kept `days` days, 0 for nothing."""

    PUBLIC = ("id", "kind", "time", "device", "platform", "title_id", "homebrew", "name")

    def __init__(self, store, days=ACTIVITY_DAYS):
        self.store, self.days, self.purged = store, days, None
        self.purge()

    def table(self):
        table = self.store.state.get("activity")
        if not isinstance(table, dict):
            table = self.store.state["activity"] = {}
        return table

    @staticmethod
    def newer(item, seconds):
        """Whether `item` is less than `seconds` old; times of one form compare as texts."""
        return isinstance(item, dict) and str(item.get("time", "")) > now_utc(-seconds)

    def purge(self):
        """Erases what is older than `days`, of every account (L-5.8-12); looked at once a minute at most."""
        now = time.monotonic()
        if self.purged is not None and now - self.purged < 60:
            return
        with self.store.lock:
            self.purged, table = now, self.table()
            kept = {u: [i for i in items if self.newer(i, self.days * 86400)] for u, items in table.items()
                    if isinstance(items, list)}
            kept = {u: items for u, items in kept.items() if items}
            if kept != table:
                self.store.state["activity"] = kept
                self.store.save_state()

    def add(self, user, did, device, kind, **what):
        """Keeps one item; a download already noted within a day for this device and title is the same one,
        however many requests it takes (L-5.8-11)."""
        if not self.days:
            return
        what = {k: v for k, v in what.items() if v}
        with self.store.lock:
            items = self.table().setdefault(user, [])
            about = {"did": did, "kind": kind, **{k: what.get(k) for k in ("platform", "title_id", "homebrew")}}
            if kind == "download" and any(self.newer(i, 86400) and all(i.get(k) == v for k, v in about.items())
                                          for i in reversed(items)):
                return
            items.append({"id": "a_" + secrets.token_urlsafe(9), "n": items[-1]["n"] + 1 if items else 1,
                          "kind": kind, "time": now_utc(), "device": device, "did": did, **what})
            del items[:-ACTIVITY_LIMIT]
            self.store.save_state()

    def of(self, user):
        with self.store.lock:
            return [i for i in self.table().get(user, []) if self.newer(i, self.days * 86400)]

    def erase(self, user):
        with self.store.lock:
            if self.table().pop(user, None):
                self.store.save_state()


class Messages:
    """The conversations between the accounts and the administrators (SPEC.md § 5.9), in the state file under
    "messages": {"next": n, "read": {account: n}, "items": [{"id", "n" (its order), "from", "user" (whose
    conversation) or "to" (an announcement: the accounts it went to; "removed", those that took it out of their
    view), "by" (the account that wrote it), "client_id", "created", "body", "hidden"? (its account removed it),
    "answers"? and "seen"? (by account), …}], "views": [the accounts that say what they saw], "images": {sha256:
    {"type", "width", "height", "size", "added", "used"}}}. An announcement keeps the accounts
    of its day, so that one made later, even of a deleted one's name, does not see it (L-5.9-17)."""

    # What a sender gives, and what makes two of a client_id the same message (L-5.9-9).
    CONTENT = ("body", "language", "reply_to", "subject", "level", "expires", "author", "display", "rich", "image",
               "actions")

    def __init__(self, store, days=MESSAGE_DAYS, size=MESSAGE_SIZE, per_minute=MESSAGES_PER_MINUTE,
                 per_day=MESSAGES_PER_DAY, kept=MESSAGES_KEPT, offered=MESSAGE_PARTS, folder=None):
        """`offered`: the parts of a message beyond its text that the owner left on (L-5.9-24). `sharing(user)`, set
        by the server: the consoles whose telemetry may choose that account."""
        self.store, self.days, self.size, self.kept, self.purged = store, days, size, kept, None
        self.offered, self.sharing = frozenset(offered), lambda user: set()
        self.folder = folder or store.root / ".lantern-message-images"
        self.levels = parts.LEVELS if "quiet" in self.offered else parts.LEVELS[1:]
        self.per_minute, self.per_day = per_minute, per_day
        self.minute, self.day = Limiter(per_minute, 60.0), Limiter(per_day, 86400.0)
        self.purge()

    def limits(self):
        return {"message_size": self.size, "messages_per_minute": self.per_minute, "messages_per_day": self.per_day,
                "messages_kept": self.kept, "message_days": self.days,
                **{key: value for key, part, value in (
                    ("message_levels", "quiet", list(self.levels)), ("message_displays", "display", list(parts.DISPLAYS)),
                    ("message_actions", "actions", list(parts.KINDS)), ("message_rich", "rich", parts.BLOCKS),
                    ("message_image", "image", parts.IMAGE_SIZE), ("message_views", "views", True)) if part in self.offered}}

    def table(self):
        table = self.store.state.get("messages")
        if not (isinstance(table, dict) and isinstance(table.get("items"), list) and isinstance(table.get("read"), dict)
                and is_int(table.get("next"))):
            table = self.store.state["messages"] = {"next": 1, "read": {}, "items": []}
        table.setdefault("views", [])
        table.setdefault("images", {})
        return table

    def live(self, m):
        now = now_utc()
        return m["created"] > now_utc(-self.days * 86400) and not (m.get("expires") and m["expires"] <= now)

    def purge(self):
        """Erases what is too old or past its `expires` (L-5.9-19); looked at once a minute at most, and never shown
        meanwhile: the lists below keep to live()."""
        now = time.monotonic()
        if self.purged is not None and now - self.purged < 60:
            return
        with self.store.lock:
            self.purged, table = now, self.table()
            kept = [m for m in table["items"] if self.live(m)]
            changed = len(kept) != len(table["items"])
            table["items"] = kept
            if "views" not in self.offered and (table["views"] or any("seen" in m for m in kept)):
                changed, table["views"] = True, []      # its owner turned them off (L-5.9-58)
                for m in kept:
                    m.pop("seen", None)
            if self.sweep_images() or changed:
                self.store.save_state()
            chosen = {m["user"] for m in kept if m.get("targets")}
        for user in chosen:
            self.untarget(user)

    def sweep_images(self):
        """Erases the images whose last message is gone, and those no message took within a day (L-5.9-36)."""
        table = self.table()
        held, old = {m["image"] for m in table["items"] if "image" in m}, now_utc(-IMAGE_WAIT)
        gone = [sha for sha, i in table["images"].items() if sha not in held and (i.get("used") or i["added"] < old)]
        for sha in gone:
            del table["images"][sha]
            (self.folder / sha).unlink(missing_ok=True)
        return bool(gone)

    def untarget(self, user):
        """Takes out of an account's messages the consoles that stopped being chosen by (L-5.9-51)."""
        live = self.sharing(user)       # telemetry has a lock of its own, and takes this one inside it: never the reverse
        with self.store.lock:
            changed = False
            for m in self.table()["items"]:
                if m.get("user") == user and m.get("targets"):
                    left = [t for t in m["targets"] if t["console"] in live]
                    changed, m["targets"] = changed or left != m["targets"], left
            if changed:
                self.store.save_state()

    def of(self, user):
        """What an account sees, the oldest first."""
        with self.store.lock:
            return [m for m in self.table()["items"] if self.live(m) and (
                user in m["to"] and user not in m.get("removed", ()) if "to" in m
                else m["user"] == user and not m.get("hidden"))]

    def every(self, user=None):
        """What the administrators see: everything, or one account's conversation."""
        with self.store.lock:
            return [m for m in self.table()["items"] if self.live(m) and (user is None or m.get("user") == user)]

    def is_read(self, user, m):
        return m["n"] <= self.table()["read"].get(user, 0)

    def unread(self, user):
        with self.store.lock:
            return sum(1 for m in self.of(user) if m["from"] == "server" and not self.is_read(user, m))

    def unread_quiet(self, user):
        """How many of the unread ones are of the level quiet; None when this server has no such level."""
        if "quiet" not in self.offered:
            return None
        with self.store.lock:
            return sum(1 for m in self.of(user) if m.get("level") == "quiet" and not self.is_read(user, m))

    def post(self, sender, by, client_id, content, user=None, to=None, device=None, targets=None):
        """(the message, whether it is new): `sender` is account or server, `by` the account that writes; `user`
        whose conversation, or `to` everyone's names; `targets`: the consoles it was chosen for by telemetry. 409 for a client_id of another message (L-5.9-10), 429
        beyond an account's limits (L-5.9-13)."""
        content = {k: v for k, v in content.items() if v is not None}
        with self.store.lock:
            table = self.table()
            old = next((m for m in table["items"] if self.live(m) and m["client_id"] == client_id
                        and (m["from"], m["by"]) == (sender, by)), None)
            if old is not None:
                if {k: old[k] for k in self.CONTENT if k in old} != content or old.get("user") != user:
                    raise Problem(409, "conflict", "Conflict", "This client_id is another message's (SPEC.md § 5.9).")
                return old, False
            if content.get("reply_to") is not None and not any(
                    m["id"] == content["reply_to"] for m in (self.of(user) if sender == "account" else self.every(user))):
                raise bad_request("reply_to is a message of this conversation (SPEC.md § 5.9).")
            if content.get("image") is not None and content["image"] not in table["images"]:
                raise bad_request("image names an image sent before: PUT it first (SPEC.md § 5.9).")
            if sender == "account":
                wait = max(self.minute.wait(by), self.day.wait(by))
                if wait:
                    raise slow_down(wait, f"At most {self.per_minute} messages a minute and {self.per_day} a day "
                                          "(SPEC.md § 5.9).")
                self.minute.record(by)
                self.day.record(by)
            m = {"id": "m_" + secrets.token_urlsafe(9), "n": table["next"], "from": sender, "by": by,
                 "client_id": client_id, "created": now_utc(), **content}
            if to is not None:
                m["to"] = list(to)
            else:
                m["user"] = user
            if device:
                m["device"] = device
            if targets is not None:
                m["targets"] = targets
            if "image" in m:
                table["images"][m["image"]]["used"] = True
            table["next"] += 1
            table["items"].append(m)
            same = [x for x in table["items"] if x.get("user") == m.get("user")]    # None: the announcements
            for x in same[:-self.kept]:
                table["items"].remove(x)
            self.sweep_images()
            self.store.save_state()
            return m, True

    def find(self, user, mid):
        m = next((m for m in self.of(user) if m["id"] == mid), None)
        if m is None:
            raise not_found("No such message.")
        return m

    def mark_read(self, user, mid):
        """Read up to `mid`, never back (L-5.9-14); whether something changed."""
        with self.store.lock:
            n, read = self.find(user, mid)["n"], self.table()["read"]
            if n <= read.get(user, 0):
                return False
            read[user] = n
            self.store.save_state()
            return True

    def remove(self, user, mid):
        """Out of the account's view alone (L-5.9-15)."""
        with self.store.lock:
            m = self.find(user, mid)
            if "to" in m:
                m.setdefault("removed", []).append(user)
            else:
                m["hidden"] = True
            self.store.save_state()

    # Answers, views and images (SPEC.md § 5.9).

    def answer(self, user, mid, choice):
        """Keeps the account's answer, the last one (L-5.9-46); whether it changed."""
        with self.store.lock:
            m = self.find(user, mid)
            asked = next((a for a in m.get("actions", ()) if a["kind"] == "answer"), None) \
                if "actions" in self.offered else None
            if asked is None:
                raise bad_request("This message asks for no answer.")
            if choice not in [c["id"] for c in asked["choices"]]:
                raise bad_request("choice is the id of one of the message's choices.")
            answers = m.setdefault("answers", {})
            if user in answers and answers[user]["choice"] == choice:
                return False
            answers[user] = {"choice": choice, "time": now_utc()[:17] + "00Z"}
            self.store.save_state()
            return True

    def shares_views(self, user):
        return "views" in self.offered and user in self.table()["views"]

    def share_views(self, user, share):
        """The account agrees to say which messages it saw, or stops, which erases what it said (L-5.9-58)."""
        with self.store.lock:
            views = self.table()["views"]
            if share == (user in views):
                return
            if share:
                views.append(user)
            else:
                views.remove(user)
                for m in self.table()["items"]:
                    m.get("seen", {}).pop(user, None)
            self.store.save_state()

    def saw(self, user, ids):
        """The first time each was seen, by this server's clock, to the minute; nothing for an account that does not
        share it (L-5.9-57)."""
        with self.store.lock:
            if not self.shares_views(user):
                return
            for m in self.of(user):
                if m["id"] in ids and m["from"] == "server":
                    m.setdefault("seen", {}).setdefault(user, now_utc()[:17] + "00Z")
            self.store.save_state()

    def recipients(self, mid, exists):
        """Whom a message of the server went to, of the accounts that still exist."""
        with self.store.lock:
            m = next((m for m in self.every() if m["id"] == mid and m["from"] == "server"), None)
            if m is None:
                raise not_found("No such message of the server.")
            out = []
            for user in sorted(m["to"] if "to" in m else [m["user"]]):
                if not exists(user):
                    continue
                doc = {"user": user}
                if "views" in self.offered:
                    doc["views"] = self.shares_views(user)      # and never "not seen" for who does not (L-5.9-59)
                    if doc["views"] and user in m.get("seen", {}):
                        doc["seen"] = m["seen"][user]
                if user in m.get("answers", {}):
                    doc["answer"] = dict(m["answers"][user])
                out.append(doc)
            return out

    def keep_image(self, sha, data):
        try:
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("these bytes have another SHA-256")
            kind, width, height = parts.describe_image(data)
        except ValueError as e:
            raise bad_request(f"Not an image a message may hold: {e}.") from None
        with self.store.lock:
            images = self.table()["images"]
            if sha not in images:
                self.folder.mkdir(parents=True, exist_ok=True)
                temporary = self.folder / (sha + ".tmp")
                temporary.write_bytes(data)
                temporary.replace(self.folder / sha)
                images[sha] = {"type": kind, "width": width, "height": height, "size": len(data)}
            images[sha]["added"] = now_utc()
            self.store.save_state()

    def image_for(self, sha, user=None):
        """What is kept of an image: for an account, one of a message of its view (L-5.9-37)."""
        with self.store.lock:
            if "image" not in self.offered or user is not None and not any(m.get("image") == sha for m in self.of(user)):
                return None
            return self.table()["images"].get(sha)

    def forget(self, user):
        """Erases a deleted account's conversation, and its place in the announcements (L-5.7-7)."""
        with self.store.lock:
            table = self.table()
            table["items"] = [m for m in table["items"] if m.get("user") != user]
            table["read"].pop(user, None)
            table["views"] = [u for u in table["views"] if u != user]
            for m in table["items"]:
                for key in ("to", "removed"):
                    if user in m.get(key, ()):
                        m[key].remove(user)
                for key in ("answers", "seen"):
                    m.get(key, {}).pop(user, None)
            self.sweep_images()
            self.store.save_state()


class Invitations:
    """Invitations (SPEC.md § 5.5), in the state file under "invitations":
    {id: {"code", "user", "scopes", "expires", "devices", "used", "created",
    "rating_cap"?, "note"?}}. A revoked one is removed."""

    def __init__(self, store):
        self.store = store

    def table(self):
        table = self.store.state.get("invitations")
        if not isinstance(table, dict):
            table = self.store.state["invitations"] = {}
        return table

    @staticmethod
    def redeemable(inv):
        try:
            alive = datetime.fromisoformat(str(inv.get("expires")).replace("Z", "+00:00")) > datetime.now(timezone.utc)
        except ValueError:
            alive = False
        return alive and is_int(inv.get("used")) and is_int(inv.get("devices")) and inv["used"] < inv["devices"]

    def create(self, user, scopes, expires, devices, rating_cap=None, note=None):
        with self.store.lock:
            table = self.table()
            for iid in [i for i, v in table.items() if not (isinstance(v, dict) and self.redeemable(v))]:
                del table[iid]
            if len(table) >= INVITATIONS_LIMIT:
                raise slow_down(3600, f"At most {INVITATIONS_LIMIT} invitations at once.")
            codes = {v.get("code") for v in table.values()}
            while (code := "".join(secrets.choice(CODE_ALPHABET) for _ in range(INVITATION_SYMBOLS))) in codes:
                pass
            iid = "i_" + secrets.token_urlsafe(9)
            inv = {"code": code, "user": user, "scopes": list(scopes), "expires": expires, "devices": devices,
                   "used": 0, "created": now_utc()}
            if rating_cap:
                inv["rating_cap"] = dict(rating_cap)
            if note:
                inv["note"] = note
            table[iid] = inv
            self.store.save_state()
            return iid, dict(inv)

    def listed(self):
        with self.store.lock:
            return [(i, dict(v)) for i, v in self.table().items() if isinstance(v, dict) and self.redeemable(v)]

    def revoke_user(self, user):
        with self.store.lock:
            for iid in [i for i, v in self.table().items() if isinstance(v, dict) and v.get("user") == user]:
                del self.table()[iid]
            self.store.save_state()

    def revoke(self, iid):
        with self.store.lock:
            if iid not in self.table():
                return False
            del self.table()[iid]
            self.store.save_state()
            return True

    def redeem(self, typed):
        """(id, invitation) whose code is `typed`, its use counted (SPEC.md § 5.5); None when it is unknown,
        expired, revoked or used up. Counted under the lock: two devices at once never go past `devices`."""
        code = re.sub(r"[\s-]", "", typed or "").upper()
        with self.store.lock:
            for iid, inv in self.table().items():
                if isinstance(inv, dict) and isinstance(inv.get("code"), str) and hmac.compare_digest(inv["code"], code):
                    if not self.redeemable(inv):
                        return None
                    inv["used"] += 1
                    self.store.save_state()
                    return iid, dict(inv)
        return None


class Pairing:
    """Pairings waiting for the user (SPEC.md § 5.2), in memory: a code lives
    PAIR_EXPIRES seconds, a token is collected once. Each has a poll address
    (the secret), and an id for the administration API, which is not."""

    def __init__(self, tokens, accounts, interval=PAIR_INTERVAL, expires=PAIR_EXPIRES, lifetime=None, announce=None,
                 activity=None):
        self.tokens, self.accounts, self.announce = tokens, accounts, announce   # announce(entry): the event
        self.activity = activity
        self.interval, self.expires, self.lifetime = interval, expires, lifetime
        self.pending, self.lock = {}, threading.Lock()
        self.ended = {}     # poll address: (how it ended, until when that is remembered), for the 410 (L-5.2-20)

    def purge(self):
        now = time.monotonic()
        for pid in [p for p, e in self.pending.items() if e["until"] <= now]:
            if self.pending.pop(pid)["state"] != "approved":
                self.end(pid, "expired")
        for pid in [p for p, (_, until) in self.ended.items() if until <= now]:
            del self.ended[pid]

    def end(self, pid, how):
        if len(self.ended) < PENDING_LIMIT:
            self.ended[pid] = (how, time.monotonic() + self.expires)

    def start(self, device, scopes, key=None, waiting=True, app=None, agreed=None, agreed_services=None):
        """A pairing waiting for its user; `waiting` False for one an invitation approves at once."""
        with self.lock:
            self.purge()
            if len(self.pending) >= PENDING_LIMIT:
                raise slow_down(self.interval, "Too many pairings are waiting; try again later.")
            codes = {e["code"] for e in self.pending.values()}
            while (code := "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_SYMBOLS))) in codes:
                pass
            pid = "p_" + secrets.token_urlsafe(24)  # 192 bits: whoever has it collects the token
            entry = {"pid": pid, "id": "pr_" + secrets.token_urlsafe(9), "code": code, "device": device,
                     "scopes": scopes, "key": key, "app": app, "agreed": agreed, "agreed_services": agreed_services,
                     "state": "pending", "until": time.monotonic() + self.expires,
                     "created": now_utc(), "expires": now_utc(self.expires), "polled": None,
                     "interval": self.interval}
            self.pending[pid] = entry
        if waiting and self.announce:
            self.announce(entry)
        return entry

    @staticmethod
    def shown(code):
        return "-".join(code[i:i + 4] for i in range(0, len(code), 4))

    def by_code(self, typed):
        code = re.sub(r"[\s-]", "", typed or "").upper()
        with self.lock:
            self.purge()
            return next((e for e in self.pending.values()
                         if e["state"] == "pending" and hmac.compare_digest(e["code"], code)), None)

    def by_nonce(self, nonce):
        with self.lock:
            self.purge()
            return next((e for e in self.pending.values() if e["state"] == "pending" and e.get("nonce")
                         and hmac.compare_digest(e["nonce"], nonce or "")), None)

    def by_id(self, rid):
        with self.lock:
            self.purge()
            return next((e for e in self.pending.values() if e["state"] == "pending" and e["id"] == rid), None)

    def waiting(self):
        with self.lock:
            self.purge()
            return [e for e in self.pending.values() if e["state"] == "pending"]

    def peek(self, pid):
        with self.lock:
            self.purge()
            return self.pending.get(pid)

    def grant(self, entry, user, scopes=None):
        """The scopes an approval gives: those asked for (or `scopes`, among them) that the account has
        (SPEC.md § 5.2, § 5.7)."""
        mine = self.accounts.scopes(user)
        wanted = entry["scopes"] if scopes is None else [s for s in entry["scopes"] if s in scopes]
        return [s for s in wanted if s in mine]

    def prepare(self, entry, user):
        """Ties the code to the signed-in user until they approve or refuse it on /pair."""
        with self.lock:
            entry["user"], entry["nonce"] = user["name"], secrets.token_urlsafe(24)
            return entry["nonce"]

    def approve(self, entry, user_name, scopes=None, rating_cap=None, invitation=None):
        user = self.accounts.get(user_name)
        granted = self.grant(entry, user, scopes)
        token = self.tokens.issue(user_name, entry["device"], granted, self.lifetime, key=entry.get("key"),
                                  rating_cap=rating_cap, invitation=invitation, app=entry.get("app"))
        if self.activity:
            self.activity.add(user_name, device_id(token_hash(token)), entry["device"], "signed_in")
        with self.lock:
            entry.update(state="approved", token=token, granted=granted, nonce=None, rating_cap=rating_cap,
                         user=user_name)

    def refuse(self, entry):
        with self.lock:
            entry.update(state="refused", nonce=None)

    def forget_user(self, user):
        """Refuses the pairings an account's user was approving, and drops its tokens not yet collected."""
        with self.lock:
            for pid, entry in list(self.pending.items()):
                if entry.get("user") == user:
                    if entry["state"] == "approved":
                        del self.pending[pid]
                    else:
                        entry.update(state="refused", nonce=None)

    def poll(self, pid):
        """The token document once approved, the state while waiting; 410 or 429 as a Problem."""
        with self.lock:
            self.purge()
            entry = self.pending.get(pid)
            if entry is None:
                how = self.ended.get(pid)
                raise Problem(410, "gone", "Pairing gone", "Refused, expired, already collected or unknown.",
                              more={"pairing": how[0]} if how else None)
            now = time.monotonic()
            # interval counts from the last poll answered, never from one refused (SPEC.md § 5.2): a client that
            # waits Retry-After, the time left until then, is answered.
            if entry["polled"] is not None and now - entry["polled"] < entry["interval"] * 0.8:
                left = entry["interval"] * 0.8 - (now - entry["polled"])
                raise slow_down(max(1, math.ceil(left)), f"Poll every {entry['interval']} seconds.")
            entry["polled"] = now
            if entry["state"] == "refused":
                del self.pending[pid]
                self.end(pid, "refused")
                raise Problem(410, "gone", "Pairing refused", "The user refused this device.",
                              more={"pairing": "refused"})
            if entry["state"] != "approved":
                # Where it stands, and the seconds left to the code (L-5.2-19): never who gave the code.
                return {"schema": 1, "state": "seen" if entry.get("nonce") else "waiting",
                        "expires": max(0, min(int(self.expires), math.ceil(entry["until"] - now)))}
            del self.pending[pid]
        doc = {"schema": 1, "token": entry["token"], "scopes": entry["granted"], "bound": bool(entry.get("key"))}
        if self.lifetime:
            doc["expires"] = int(self.lifetime)
        if entry.get("rating_cap"):
            doc["rating_cap"] = entry["rating_cap"]
        return doc


# --- HTTP ---------------------------------------------------------------

def content_digest(header):
    """The SHA-256 a Content-Digest (RFC 9530) gives, as bytes; None without one."""
    m = re.search(r"(?:^|,)\s*sha-256\s*=\s*:([A-Za-z0-9+/=]*):", header or "")
    if not m:
        return None
    try:
        raw = base64.b64decode(m.group(1), validate=True)
    except ValueError:
        raw = b""
    if len(raw) != 32:
        raise bad_request("Content-Digest's sha-256 is not a SHA-256.")
    return raw


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = f"LanternReference/{VERSION}"

    def version_string(self):
        return self.server_version

    def setup(self):
        super().setup()
        try:    # a response goes out as soon as it is written, not after the client's delayed ACK (Nagle)
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    def log_message(self, fmt, *args):
        if not self.server.quiet:
            super().log_message(fmt, *args)

    # Dispatch. Every route's family decides who may call it.

    def handle_any(self, method):
        self.method, self.head, self.began = method, method == "HEAD", False
        self.cors = self.cors_origin()
        self.authenticated = bool(self.headers.get("Authorization"))
        self.length, self.body_read, self.body_data = 0, False, b""
        self.account, self.record, self.signed_digest = None, None, None
        try:
            self.length = self.content_length()
            try:
                url = urlsplit(self.path)
            except ValueError:
                raise bad_request("Not a request target this server can read.") from None
            path = unquote(url.path)
            # Plain HTTP on a local network (SPEC.md § 2.6): from a local address alone, and never one that a proxy
            # reports, as this server trusts none.
            if self.server.plain_lan and (not is_local_address(self.client_address[0])
                                          or self.headers.get("Forwarded") or self.headers.get("X-Forwarded-For")):
                raise Problem(403, "https_required", "HTTPS required",
                              "This server takes plain HTTP only from a device of its local network (SPEC.md § 2.6).")
            if method == "OPTIONS":
                return self.preflight()
            # The two pages read theirs by rules of their own, and answer with a page (server/links.py).
            query = {} if path in (links.TITLE, links.SHARE) else read_query(url.query)
            self.server.library.refresh(self.server.rescan)
            self.server.follow()
            self.route(method, path, query)
        except Problem as p:
            self.send_doc(p.status, p.document(self.language()), p.headers, problem=True)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # noqa: BLE001 - any bug of this server answers 500
            # A bug of this server: logged, answered as SPEC.md § 12 wants,
            # unless the reply had already begun.
            self.log_error("%s", traceback.format_exc())
            self.close_connection = True
            if not self.began:
                problem = Problem(500, "internal", "Internal error", "The server failed; try again later.")
                self.send_doc(500, problem.document(self.language()), problem=True)
        if self.length and not self.body_read and not self.close_connection:
            # A body nobody read: dropped, so the connection can serve the next request.
            if self.length <= DRAIN_LIMIT:
                try:
                    self.rfile.read(self.length)
                except OSError:
                    self.close_connection = True
            else:
                self.close_connection = True

    def do_GET(self):
        self.handle_any("GET")

    def do_HEAD(self):
        self.handle_any("HEAD")

    def do_POST(self):
        self.handle_any("POST")

    def do_PUT(self):
        self.handle_any("PUT")

    def do_DELETE(self):
        self.handle_any("DELETE")

    def do_PATCH(self):
        self.handle_any("PATCH")

    def do_OPTIONS(self):
        self.handle_any("OPTIONS")

    # Browsers (SPEC.md § 2.5).

    def cors_origin(self):
        """The Access-Control-Allow-Origin of this request: "*" or its Origin when the server allows it, None when
        it does not (or the request has none, or it is not to one of this text's routes)."""
        allowed = self.server.cors_origins
        origin = (self.headers.get("Origin") or "").strip()
        path = urlsplit(self.path).path if self.path.startswith("/") else ""
        if not allowed or not origin or not (path == "/.well-known/lantern" or path.startswith(BASE + "/")):
            return None
        if "*" in allowed:
            return "*"
        return origin if origin in allowed else None

    def preflight(self):
        """A browser's preflight (SPEC.md § 2.5): 204 with what the page may send, without a token; an OPTIONS that
        is not one, or of an origin not allowed, is a method no route takes."""
        if self.cors is None or not self.headers.get("Access-Control-Request-Method"):
            raise Problem(405, "bad_request", "Method not allowed", None,
                          {"Allow": "GET, HEAD, POST, PUT, PATCH, DELETE"})
        asked = [h.strip() for h in (self.headers.get("Access-Control-Request-Headers") or "").split(",") if h.strip()]
        known = {h.lower(): h for h in CORS_HEADERS}
        allowed = [known[h.lower()] for h in asked if h.lower() in known] or list(CORS_HEADERS)
        headers = {"Access-Control-Allow-Methods": CORS_METHODS, "Access-Control-Allow-Headers": ", ".join(allowed),
                   "Access-Control-Max-Age": str(CORS_MAX_AGE), "Cache-Control": "no-store"}
        if (self.headers.get("Access-Control-Request-Private-Network") or "").strip().lower() == "true":
            headers["Access-Control-Allow-Private-Network"] = "true"
        self.send_head(204, None, headers)

    def content_length(self):
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            raise bad_request("Send a Content-Length, not a chunked body.")
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length < 0:
                raise ValueError
        except ValueError:
            self.close_connection = True
            raise bad_request("Bad Content-Length.") from None
        return length

    def body(self, limit=BODY_LIMIT):
        """The request's body, read once, at most `limit` bytes (413 above)."""
        if self.body_read:
            return self.body_data
        if self.length > limit:
            self.close_connection = self.length > DRAIN_LIMIT
            raise Problem(413, "too_large", "Too large", f"At most {limit} bytes here.")
        data = self.rfile.read(self.length) if self.length else b""
        self.body_read, self.body_data = True, data
        if len(data) < self.length:     # the connection was cut: nothing of it is kept
            self.close_connection = True
            raise ConnectionResetError("the body was cut")
        if self.signed_digest is not None and not hmac.compare_digest(hashlib.sha256(data).digest(), self.signed_digest):
            raise digest_mismatch("The body's SHA-256 is not the one its signed Content-Digest gives (SPEC.md § 5.4).")
        return data

    # Routes: the path below <base>/v1/, "{}" one segment; the first match wins.
    ROUTES = (
        ("pairing", ("POST",), "pairing", "pair_start"),
        ("pairing/{}", ("GET",), "pairing", "pair_poll"),
        ("apps", ("GET", "HEAD"), "library", "apps"),
        ("apps/missing", ("POST",), "library", "missing"),
        ("changes", ("GET", "HEAD"), None, "changes"),     # changes, or events with wait: chosen within
        ("events", ("GET",), "events", "events"),
        ("grants/sha256/{}", ("GET", "HEAD"), "peers", "grant"),
        ("chunks/sha256/{}", ("GET", "HEAD"), "deltas", "chunk_index"),
        ("media/{}", ("GET", "HEAD"), "titles", "media"),
        ("sync", ("GET", "HEAD"), "sync", "sync_overview"),
        ("sync", ("DELETE",), "sync.write", "sync_erase"),
        ("sync/{}", ("GET", "HEAD"), "sync", "sync_read"),
        ("sync/{}", ("PATCH", "DELETE"), "sync.write", "sync_write"),
        ("sections", ("GET", "HEAD"), "sections", "sections"),
        ("titles", ("GET", "HEAD"), "titles", "titles"),
        ("titles/changes", ("GET", "HEAD"), "titles", "title_changes"),
        ("titles/{}", ("GET", "HEAD"), "titles", "title"),
        ("homebrew", ("GET", "HEAD"), "homebrew", "homebrew_list"),
        ("homebrew/updates", ("POST",), "homebrew", "homebrew_updates"),
        ("homebrew/{}", ("GET", "HEAD"), "homebrew", "homebrew_entry"),
        ("saves", ("GET", "HEAD"), "saves", "saves_list"),
        ("saves/{}", ("POST",), "saves", "save_post"),
        ("saves/{}/uploads", ("POST",), "saves", "upload_open"),
        ("saves/{}/{}", ("GET", "HEAD", "DELETE"), "saves", "save_one"),
        ("uploads/{}", ("HEAD", "PATCH", "DELETE"), "saves", "upload"),
        ("app-backups", ("GET", "HEAD"), "app_backups", "app_backups_list"),
        ("app-backups/{}", ("POST", "DELETE"), "app_backups", "app_backups_of"),
        ("app-backups/{}/{}", ("GET", "HEAD", "DELETE"), "app_backups", "app_backup_one"),
        ("groups/{}", ("POST", "DELETE"), "groups", "group_exchange"),
        ("groups/{}/devices/current", ("DELETE",), "groups", "group_leave"),
        ("pickups", ("GET", "HEAD", "POST"), "pickups", "pickups"),
        ("pickups/consoles", ("GET", "HEAD"), "pickups", "pickup_consoles"),
        ("pickups/consoles/current", ("PUT",), "pickups", "pickup_accept"),
        ("pickups/{}", ("DELETE",), "pickups", "pickup_withdraw"),
        ("pickups/{}/state", ("PUT",), "pickups", "pickup_state"),
        ("cheats", ("GET", "HEAD"), "cheats", "cheats_list"),
        ("cheats", ("POST",), "cheats.write", "cheat_post"),
        ("cheats/{}", ("GET", "HEAD"), "cheats", "cheat_text"),
        ("cheats/{}", ("PUT", "DELETE"), "cheats.write", "cheat_write"),
        ("requests", ("GET", "HEAD"), "requests", "requests_list"),
        ("requests", ("POST",), "requests", "request_post"),
        ("requests/{}", ("DELETE",), "requests", "request_delete"),
        ("files/{}", ("GET", "HEAD"), "files", "file"),     # homebrew's too, with no library
        ("queue", ("GET", "HEAD", "DELETE"), "queue", "queue"),
        ("queue/pass", ("PUT",), "queue", "queue_pass"),
        ("companions", ("GET", "HEAD"), "companions", "companions_list"),
        ("companions/{}/invitation", ("POST",), "companions", "companion_invitation"),
        ("offline", ("GET", "HEAD"), "offline", "offline_permit"),
        ("offline/files/{}", ("GET", "HEAD"), "offline", "offline_files"),
        ("offline/withdrawn", ("GET", "HEAD"), "offline", "offline_withdrawn"),
        ("offline/card", ("PUT", "DELETE"), "offline", "offline_card"),
        ("server/icon/{}", ("GET", "HEAD"), None, "server_icon"),
        ("account", ("GET", "HEAD"), "account", "account_view"),
        ("account", ("PATCH",), "messages", "account_update"),       # `views`, which is the messages' (SPEC.md § 5.9)
        ("account/devices", ("GET", "HEAD"), "account.read", "account_devices"),
        ("account/devices/current", ("PATCH",), "account", "account_rename"),
        ("account/devices/current", ("DELETE",), None, "account_sign_out"),     # a frozen account's too (L-5.8-7)
        ("account/activity", ("GET", "HEAD", "DELETE"), "account.read", "account_activity"),
        ("telemetry", ("GET", "HEAD", "DELETE"), "telemetry", "telemetry_list"),
        ("telemetry/{}/{}", ("GET", "HEAD", "PUT", "DELETE"), "telemetry", "telemetry_one"),
        ("telemetry/{}/{}/{}", ("DELETE",), "telemetry", "telemetry_choice"),
        ("messages", ("GET", "HEAD", "POST"), "messages", "messages"),
        ("messages/read", ("POST",), "messages", "messages_read"),
        ("messages/{}", ("DELETE",), "messages", "message_delete"),
        ("messages/{}/answer", ("PUT",), "messages", "message_answer"),
        ("messages/images/{}", ("GET", "HEAD"), None, "message_image"),     # the scope messages or admin
        ("admin/messages", ("GET", "HEAD", "POST"), "admin", "admin_messages"),
        ("admin/messages/{}/recipients", ("GET", "HEAD"), "admin", "admin_message_recipients"),
        ("admin/messages/images/{}", ("PUT",), "admin", "admin_message_image"),
        ("admin/users", ("GET", "HEAD", "POST"), "admin", "admin_users"),
        ("admin/users/{}", ("PATCH", "DELETE"), "admin", "admin_user"),
        ("admin/devices", ("GET", "HEAD"), "admin", "admin_devices"),
        ("admin/devices/{}", ("DELETE",), "admin", "admin_device"),
        ("admin/pairings", ("GET", "HEAD"), "admin", "admin_pairings"),
        ("admin/pairings/{}", ("POST",), "admin", "admin_pairing"),
        ("admin/invitations", ("GET", "HEAD", "POST"), "admin", "admin_invitations"),
        ("admin/invitations/{}", ("DELETE",), "admin", "admin_invitation"),
        ("admin/requests", ("GET", "HEAD"), "admin", "admin_requests"),
        ("admin/requests/{}", ("POST",), "admin", "admin_request"),
    )

    def route(self, method, path, query):
        v1 = BASE + "/v1"
        if path in ("/.well-known/lantern", v1, v1 + "/"):
            return self.call(method, ("GET", "HEAD"), None, self.handshake, (), query)
        if path == "/pair":
            return self.pair_page(method, query)
        if path in (links.TITLE, links.SHARE) and path.rpartition("-")[2] in self.server.pages:
            return self.link_page(method, path)
        if path.startswith(v1 + "/"):
            segments = path[len(v1) + 1:].split("/")
            found = []      # a path may have a route per method (GET for the cheats, POST to write one)
            for pattern, methods, family, name in self.ROUTES:
                wanted = pattern.split("/")
                if len(wanted) == len(segments) and all(w == s or (w == "{}" and s) for w, s in zip(wanted, segments)):
                    args = tuple(s for w, s in zip(wanted, segments) if w == "{}")
                    found.append((wanted.count("{}"), methods, family, name, args))
            if found:
                # The most literal pattern answers, whatever its methods: GET homebrew/updates is a 405 with
                # Allow: POST, not an id "updates" of homebrew/{} that is unknown (SPEC.md § 2.4).
                found = [f for f in found if f[0] == min(w for w, *_ in found)]
                for _, methods, family, name, args in found:
                    if method in methods:
                        return self.call(method, methods, family, getattr(self, name), args, query)
                every = tuple(m for _, methods, *_ in found for m in methods)
                _, _, family, name, args = found[0]
                return self.call(method, every, family, getattr(self, name), args, query)
        raise not_found("No such route on this server.")

    def call(self, method, methods, family, fn, args, query):
        self.account, self.record = self.server.accounts.resolve(self.headers.get("Authorization"),
                                                                 self.server.tokens)
        self.check_signature()
        self.server.activity.purge()
        self.server.messages.purge()
        self.server.pickups.purge(soon=family == "pickups")
        if self.record is not None:
            self.record = self.server.tokens.used(self.device()) or self.record
        if method not in methods:
            raise Problem(405, "bad_request", "Method not allowed", None, {"Allow": ", ".join(methods)})
        if family:
            self.allow(self.account, family)
        self.closed(family, fn.__name__, query, args)
        self.hold(family, fn.__name__)
        fn(query, *args)

    # Maintenance (SPEC.md § 4.4).

    def maintenance(self, prefs):
        """(`maintenance` as this caller reads it, its text's language), None when there is nothing to say: to who is
        offered nothing here, only that one is under way (L-4.4-6)."""
        m = self.server.maintenance
        doc = m.document()
        if doc is None:
            return None, None
        features = self.features(self.account)
        if not any(v for f, v in features.items() if f not in ("pairing", "signatures")):
            return ({"active": True, "retry": doc["retry"]}, None) if doc["active"] else (None, None)
        language = None
        if m.text:
            doc["text"], language = localized(m.text, prefs)
        if doc["active"]:
            doc["open"] = [f for f, v in features.items() if v and (f in m.open or self.may("admin"))]
        return doc, language

    def closed(self, family, name, query, args):
        """Raises the 503 of a maintenance under way (L-4.4-3) for a route it closes: all but the handshake, the
        server's icon, the families left open and the files that the caller had begun (L-4.4-10)."""
        m = self.server.maintenance
        if name in ("handshake", "server_icon"):
            return
        if name == "file" and m.begun(self.stream_key(), args[0]):
            return
        if not m.active():
            return
        if name == "changes" and "wait" in query:
            family = "events"
        self.server.line.rest()
        doc, language = self.maintenance(self.prefs())
        if family is not None and FAMILY_OF.get(family, family) in doc.get("open", ()):
            return
        if family is None and self.may("admin"):
            return
        problem = Problem(503, "maintenance", "Maintenance", "This server is in maintenance; try again later.",
                          {"Retry-After": str(doc["retry"])}, {"maintenance": doc})
        if "text" in doc:
            problem.more["detail"] = doc["text"]
            if language:
                problem.more["language"] = language
        raise problem

    # Signed requests (SPEC.md § 5.4).

    def target_uri(self):
        """@target-uri: as the client sent it, the host as in Host, in lower case, without the scheme's
        default port."""
        scheme = "https" if self.server.tls else "http"
        host = (self.headers.get("Host") or "").strip().lower()
        host = host.removesuffix(":443" if scheme == "https" else ":80")
        return f"{scheme}://{host}{self.path}"

    def signature_problem(self, code, detail, with_token, keyid=None):
        titles = {"signature_required": "Signature required", "signature_invalid": "Signature invalid",
                  "signature_expired": "Signature expired", "signature_replayed": "Signature replayed"}
        wanted = " ".join(f'"{c}"' for c in signatures.components(with_token, self.length > 0))
        accept = f"lantern=({wanted})" + (f';keyid="{keyid}"' if keyid else "") + ';alg="ed25519"'
        headers = {"Accept-Signature": accept}
        if with_token:
            headers["WWW-Authenticate"] = CHALLENGE + ', error="invalid_token"'
        else:
            headers["WWW-Authenticate"] = CHALLENGE
        return Problem(401, code, titles[code], detail, headers)

    def verify(self, public, with_token):
        """Checks the request's signature by the key `public` (SPEC.md § 5.4), or raises its 401."""
        try:
            signatures.check(self.method, self.target_uri(), self.headers, public, with_token, self.length,
                             self.server.nonces, self.server.skew)
        except signatures.Refused as e:
            raise self.signature_problem(e.code, e.detail, with_token, signatures.thumbprint(public)) from None
        if self.length:
            self.signed_digest = content_digest(self.headers.get("Content-Digest"))

    def check_signature(self):
        if self.record is None:
            return
        key = self.record.get("key")
        if key:
            self.verify(base64.b64decode(key), True)
        elif self.server.bound_only:
            raise self.signature_problem("signature_required", "This server takes only tokens bound to a device "
                                                               "key: pair this device again, with a key.", True)

    # Rating caps (SPEC.md § 5.6).

    def cap(self):
        return (self.record or {}).get("rating_cap") or None

    def title_hidden(self, platform, title_id):
        cap = self.cap()
        if not cap:
            return False
        title = self.server.library.titles.get(f"{platform}/{title_id}")
        return above_cap((title or {}).get("meta", {}).get("ratings", []), cap)

    def app_hidden(self, doc):
        return self.title_hidden(doc["platform"], doc["title_id"])

    def homebrew_hidden(self, doc):
        return bool(self.cap()) and above_cap(doc.get("ratings", []), self.cap())

    def allow(self, account, family):
        if family == "pairing":     # anyone may ask to pair (SPEC.md § 4.2, § 5.2)
            if not self.server.accounts.pairing:
                raise not_found("This server does not pair.")
            return
        if family in OF_GAMES and not self.server.library.games:       # SPEC.md § 6, L-6-2
            raise not_found("This server has no library.")
        if family in ("saves", "encrypted_saves") and not self.server.saves.available:
            raise not_found("Save backups are unavailable on this server for now.")
        if family == "deltas" and not self.server.library.deltas[1]:
            raise not_found("This server cuts no file into chunks.")
        if family in ("sync", "sync.write") and not self.server.sync.available:
            raise not_found("Sync is unavailable on this server for now.")
        if family == "app_backups" and (self.server.app_backups is None or not self.server.app_backups.available):
            raise not_found("This server keeps no app's backup.")       # until its owner turns it on (L-9.5-1)
        if family == "groups" and (self.server.groups is None or not self.server.groups.available
                                   or not self.server.saves.available):    # off until turned on (L-28-1, L-28-2)
            raise not_found("This server relays nothing between devices.")
        if family == "telemetry" and not self.server.telemetry.offered():
            raise not_found("This server takes no telemetry.")
        if family == "sections" and "rankings" not in self.server.telemetry.uses:
            raise not_found("This server has no section.")
        if family == "pickups" and not self.server.pickups_offered:
            raise not_found("This server keeps no game for a console.")     # its owner turned it off (L-23-1)
        if family == "queue" and self.server.line.slots is None:
            raise not_found("This server has no line.")
        if family == "companions" and account["state"] != "frozen" and not (
                account.get("bound") and self.server.companions.listed(account["name"], self.client_address[0])):
            raise not_found("This server names no companion to this device.")       # whether it has any or not (L-26-3)
        if family == "offline" and not (self.server.permits.lifetime and self.server.accounts.pairing):
            raise not_found("This server signs no permit.")
        if family in ("account", "account.read", "messages", "app_backups", "telemetry", "sections", "pickups", "groups") and not self.server.accounts.pairing:
            raise not_found("This server has no accounts.")
        if account["state"] == "anonymous" and (not self.server.accounts.public or family in (
                "admin", "sync", "sync.write", "account", "account.read", "messages", "app_backups", "telemetry",
                "sections", "pickups", "offline", "groups")):       # its rankings are the accounts' (L-5.10-55)
            raise unauthorized(CHALLENGE, "This server asks for a token: pair this device first.")
        if account["state"] == "frozen":
            user = self.server.accounts.get(account["name"]) or {}
            if not (family == "messages" and messages_open(user)):       # L-5.11-9
                why = account.get("suspension") or {}
                # The operator's own words, never replaced by a translation of the server's (L-5.11-7)
                said = {"detail": why["reason"]} if "reason" in why else {}
                if said and "language" in why:
                    said["language"] = why["language"]
                raise Problem(403, "account_frozen", "Account frozen", "This account may do nothing for now.",
                              more=said)
        if family == "events":      # SPEC.md § 18: offered to whoever may read one kind of event
            if not set(EVENT_SCOPES.values()) & set(account["scopes"]):
                raise Problem(403, "forbidden", "Forbidden", "This account may read no event.")
            return
        if family == "account":     # SPEC.md § 5.8: every device's own, whatever its scopes
            return
        if family == "pickups" and "library" not in account["scopes"]:      # SPEC.md § 23
            raise Problem(403, "forbidden", "Forbidden", "This account lacks the scope library.")
        if SCOPE_OF[family] not in account["scopes"]:
            raise Problem(403, "forbidden", "Forbidden", f"This account lacks the scope {SCOPE_OF[family]}.")
        if family == "groups" and not (self.record or {}).get("key"):      # never to a bearer-only token (L-28-2)
            raise Problem(403, "forbidden", "Forbidden", "Only a device whose token is bound to a key joins a group.")
        if family == "offline" and not (self.record or {}).get("key"):      # a permit is bound to a key (L-27-1)
            raise Problem(403, "forbidden", "Forbidden", "Only a device whose token is bound to a key has permits.")

    def features(self, account):
        def offered(family):
            try:
                self.allow(account, family)
                return OFFERED[family]
            except Problem:
                return 0
        features = {f: offered(f) if f in OFFERED else 0 for f in FAMILIES}
        # The same for every caller (SPEC.md § 4.2): whoever reaches the server may pair, with a key.
        features["pairing"] = features["signatures"] = 1 if self.server.accounts.pairing else 0
        return features

    def may(self, family):
        """Whether the caller may use `family` (allow() without the error)."""
        try:
            self.allow(self.account, family)
            return True
        except Problem:
            return False

    def platform(self, query, required=False):
        """The platform the client named (SPEC.md § 4.3): ?platform=, else Lantern-Platform; None for every one."""
        name = query.get("platform") or (self.headers.get("Lantern-Platform") or "").strip()
        if not name:
            if required:
                raise bad_request("Name a platform: Lantern-Platform or ?platform= (SPEC.md § 4.3).")
            return None
        if not PLATFORM.match(name):
            raise bad_request(f"{name[:40]!r} is not a platform's name.")
        return name

    def prefs(self):
        return languages(self.headers.get("Accept-Language"))

    def language(self):
        """The language of this server's own texts for this client (SPEC.md § 2.2)."""
        try:
            return best_language(self.prefs())
        except AttributeError:      # a request that failed before its headers were read
            return "en"

    # Routes.

    def handshake(self, query):
        lib, saves = self.server.library, self.server.saves
        doc = {"schema": 1, "uid": lib.uid, "name": self.server.name,
               "software": {"name": "Lantern reference server", "version": VERSION},
               "base": BASE, "versions": [1], "platforms": lib.platforms()}
        if self.server.motd:
            doc["motd"], doc["language"] = localized(self.server.motd, self.prefs())
            doc["language"] = doc["language"] or "en"
        about = self.about(doc.get("language"))
        if about:
            doc["about"], language = about
            if language:
                doc["language"] = language
        maintenance, language = self.maintenance([doc["language"].lower()] if "language" in doc else self.prefs())
        if maintenance:
            doc["maintenance"] = maintenance
            if language:
                doc["language"] = language
        doc.update({"account": self.account, "features": self.features(self.account),
                    "auth": {"bearer_only": not self.server.bound_only, "skew": self.server.skew},
                    "peers": {"key": base64.b64encode(lib.grant_public).decode(), "grant_lifetime": GRANT_LIFETIME},
                    "limits": {"page_size": PAGE_LIMIT, "save_body": saves.body, "save_size": saves.size,
                               "saves_kept_per_title": saves.kept, "save_lineage": True,
                               "saves_total_size": saves.total, "heartbeat": self.server.heartbeat,
                               "event_streams": self.server.event_streams, "wait": self.server.wait_limit,
                               "sync_items": self.server.sync.limit,
                               "activity_days": self.server.activity.days}})
        if self.may("messages") or self.may("admin"):
            doc["limits"].update(self.server.messages.limits())
        if self.may("app_backups"):
            doc["limits"].update(self.server.app_backups.limits())
        if self.may("groups") and not self.server.groups.new:
            doc["limits"]["groups_new"] = False
        if self.may("telemetry"):
            doc["limits"].update(self.server.telemetry.limits())
            doc["telemetry"] = self.server.telemetry.announce()
        if self.may("saves") and not saves.new:
            doc["limits"]["saves_new"] = False
        asks = self.server.asks() if self.server.accounts.pairing else None
        if asks:        # the same for every caller, before any token (L-4.2-19)
            doc["asks"] = asks
        if self.may("pickups"):
            doc["limits"].update(self.server.pickups.limits())
        if self.may("offline"):
            doc["offline"] = {"lifetime": self.server.permits.lifetime, "peers": self.server.permits.peers}
        if self.server.pages:       # the same for every caller (SPEC.md § 24)
            doc["pages"] = list(self.server.pages)
        self.send_doc(200, doc)

    def about(self, language=None):
        """(`about`, its text's language) as the handshake gives it (SPEC.md § 4.2), its text in the message's
        `language` when there is one; None when the owner said nothing. Never of the caller (L-4.2-11)."""
        kept = self.server.about
        if not kept:
            return None
        doc = {k: kept[k] for k in ("provider", "account_url") if k in kept}
        if "text" in kept:
            doc["text"], spoken = localized(kept["text"], [language.lower()] if language else self.prefs())
            language = language or spoken or "en"
        if "icon" in kept:
            i = kept["icon"]
            doc["icon"] = {"url": f"{BASE}/v1/server/icon/{i['sha256']}.{ICON_EXT[i['type']]}", "sha256": i["sha256"],
                           "type": i["type"], "width": i["width"], "size": len(i["data"])}
        if "website" in kept:
            doc["website"] = {"url": kept["website"], "external": True}
        return doc, language

    def server_icon(self, query, name):
        """The server's icon, for whoever reaches it (L-4.2-14): content-addressed, for a year (L-14-5)."""
        i = (self.server.about or {}).get("icon")
        if i is None or name != f"{i['sha256']}.{ICON_EXT[i['type']]}":
            raise not_found("No such image.")
        etag = f'"{i["sha256"][:32]}"'
        headers = {"ETag": etag, "Cache-Control": "public, " + IMAGE_CACHE}
        if etag in [t.strip().removeprefix("W/") for t in (self.headers.get("If-None-Match") or "").split(",")]:
            return self.send_head(304, 0, headers, encodings=False)
        self.send_head(200, len(i["data"]), {
            **headers, "Content-Type": i["type"],
            "Repr-Digest": f"sha-256=:{base64.b64encode(bytes.fromhex(i['sha256'])).decode()}:"}, encodings=False)
        if not self.head:
            self.wfile.write(i["data"])

    def listing_args(self, query, sorts=("name", "added", "release")):
        sort = query.get("sort") or "name"
        if sort not in sorts:
            raise bad_request("sort is " + ", ".join(sorts) + ".")
        size = query.get("page_size") or str(PAGE_DEFAULT)
        if not size.isdigit() or int(size) < 1:
            raise bad_request("page_size is a positive integer.")
        return sort, min(int(size), PAGE_LIMIT), query.get("cursor")

    def apps(self, query):
        platform = self.platform(query)
        kind, title_id, q = query.get("type"), query.get("title_id"), search(query)
        if kind is not None and not WORD.match(kind):
            raise bad_request("type is a lower-case word, such as base, update or dlc.")
        if title_id is not None and not CORE_ID.match(title_id):
            raise bad_request("title_id is 1 to 128 letters, digits, '.', '_' and '-'.")
        fmt = query.get("format")       # a format no app has gives an empty list, never an error (L-6.2-7)
        sort, size, cursor = self.listing_args(query)
        lib = self.server.library
        with lib.lock:
            entries = [e for e in lib.apps.values()
                       if (platform is None or e["doc"]["platform"] == platform)
                       and (kind is None or e["doc"]["type"] == kind)
                       and (title_id is None or e["doc"]["title_id"] == title_id)
                       and (fmt is None or e["doc"]["format"] == fmt)
                       and (not q or fold(q) in fold(e["doc"]["name"]))
                       and not self.app_hidden(e["doc"])]
            self.send_doc(200, lib.page(entries, sort, size, cursor, ("apps", platform, kind, fmt, title_id, q,
                                                                      json.dumps(self.cap()))))

    def missing(self, query):
        doc = self.request_document(self.body())
        platform = self.platform(query, required=True)
        installed, want = doc.get("installed"), doc.get("want")
        if not (isinstance(installed, list) and all(
                isinstance(i, dict) and CORE_ID.match(str(i.get("app_id", ""))) and is_int(i.get("version_code"))
                for i in installed)):
            raise bad_request("installed is a list of {app_id, version_code}.")
        if not (isinstance(want, list) and want and all(w in ("base", "update", "dlc") for w in want)):
            raise bad_request("want lists base, update or dlc.")
        formats, satisfies = (self.word_list(doc, name, pattern) for name, pattern in
                              (("formats", FORMAT_WORD), ("satisfies", REQUIRES_TOKEN)))
        sort, size, cursor = self.listing_args(query)
        lib = self.server.library
        scope = ("missing", platform, hashlib.sha256(json.dumps([installed, sorted(set(want)), None if formats is None else sorted(formats),
                                                                None if satisfies is None else sorted(satisfies), self.cap()],
                                                                sort_keys=True).encode()).hexdigest())
        with lib.lock:
            found = [e for e in lib.missing(platform, installed, set(want), formats, satisfies) if not self.app_hidden(e["doc"])]
            self.send_doc(200, lib.page(found, sort, size, cursor, scope))

    @staticmethod
    def word_list(doc, name, pattern):
        """The set of words of an optional array of a request (`formats`, `satisfies`: SPEC.md § 6.3), None when it
        is absent; 400 when it is not an array of at most 16 words of `pattern`."""
        if name not in doc:
            return None
        words = doc[name]
        if not (isinstance(words, list) and len(words) <= ARRAY_MAX
                and all(isinstance(w, str) and pattern.fullmatch(w) for w in words)):
            raise bad_request(f"{name} is an array of at most {ARRAY_MAX} words of the form {pattern.pattern}.")
        return set(words)

    def request_document(self, body):
        """A client's JSON document: 400 when malformed, 422 for a schema this server cannot read."""
        return read_document(body, self.headers.get("Content-Type"))

    def changes(self, query):
        """GET /v1/changes (SPEC.md § 6.4), and with wait, a long poll of events (§ 18.3)."""
        lib, platform = self.server.library, self.platform(query)
        self.events_platform = platform
        if "wait" not in query:
            self.allow(self.account, "changes")
            doc = lib.changes(query.get("since"), platform)
            doc["added"] = [a for a in doc["added"] if not self.app_hidden(a)]
            return self.send_doc(200, doc)
        wait, since = query["wait"], query.get("since")
        if not wait.isdigit() or since is None:
            raise bad_request("wait is a number of seconds, from 0, with since (SPEC.md § 18.3).")
        self.allow(self.account, "events")
        start = self.event_start(since)
        deadline = time.monotonic() + min(int(wait), self.server.wait_limit)
        # A waiting poll holds a place like a stream does, as many as a stream's, counted apart (§ 18.4).
        key = ("poll",) + self.stream_key()
        if not self.server.take_stream(key):
            raise slow_down(self.server.heartbeat, f"At most {self.server.event_streams} long polls at once for a "
                                                   "token (SPEC.md § 18.4).")
        try:
            while True:
                with lib.changed:
                    found = self.visible_events(start)
                    left = deadline - time.monotonic()
                    if found or left <= 0 or self.server.stopping.is_set():
                        if self.may("changes"):
                            doc = lib.changes(since, platform)
                            doc["added"] = [a for a in doc["added"] if not self.app_hidden(a)]
                        else:
                            doc = {"schema": 1, "added": [], "removed": [], "since": lib.token(lib.seq)}
                        doc["events"] = [{"id": lib.token(seq), "event": e["event"], "data": data}
                                         for seq, e, data in found]
                        break
                    lib.changed.wait(min(left, 1.0))
                lib.refresh(self.server.rescan)
                self.server.follow()
        finally:
            self.server.release_stream(key)
        self.send_doc(200, doc, {"Cache-Control": "no-store"})

    # Events (SPEC.md § 18).

    def event_start(self, since):
        """The sequence number a stream or a long poll starts after: `since`'s, or now's; 400 or 410 as § 18.1
        says."""
        lib = self.server.library
        if since is None:
            return lib.seq
        with lib.lock:
            lib.since("s", since)       # 400 for a token never given, 410 for one too old
            return int(since.rsplit("_", 1)[1])

    def visible_events(self, after):
        """[(seq, event, data)] of the events after `after` the caller may see (SPEC.md § 18.2)."""
        out = []
        for e in self.server.library.events:
            if e["seq"] > after:
                data = self.event_for(e)
                if data is not None and e["event"] != "shutdown":
                    out.append((e["seq"], e, data))
        return out

    def event_for(self, e):
        """The data of event `e` for this caller, or None when it may not see it (SPEC.md § 18.2): of its scopes,
        its account, its platform and within its rating cap."""
        kind, audience = e["event"], e["audience"]
        if kind in ("maintenance", "shutdown"):
            return e["data"]
        platform = self.events_platform
        if kind in ("request", "save") and self.title_hidden(audience.get("platform"), e["data"].get("title_id")):
            return None         # above the cap, whoever's it is, for an admin too
        if kind == "pickup" and not self.pickup_shown(e["data"]):
            return None
        if kind == "request" and self.may("admin"):
            # An admin sees every account's requests change (SPEC.md § 11, § 18.2), with whose they are.
            if platform is not None and audience.get("platform") not in (None, platform):
                return None
            return {**e["data"], "user": audience.get("user")}
        if kind == "message":       # the account's own, with its count; every account's to an admin (SPEC.md § 18.2)
            data, unread = None, audience["unread"].get(self.account.get("name"))
            if "id" in e["data"] and self.may("admin"):
                data = {**e["data"], **({"user": audience["user"]} if audience["user"] else {})}
            if unread is not None and self.may("messages"):
                data = {**(data or e["data"]), "unread": unread}
                quiet = audience["quiet"].get(self.account.get("name"))
                if quiet is not None:
                    data["unread_quiet"] = quiet
            return data
        scope = EVENT_SCOPES.get(kind)
        if scope is None or not self.may(scope if scope != "sync.read" else "sync"):
            return None
        if kind == "library":
            families, platforms = set(), set()
            for family, p, how, ref in e["items"]:
                if platform is not None and p != platform:
                    continue
                hidden = self.title_hidden(p, ref) if how == "title" else \
                    bool(self.cap()) and above_cap(json.loads(ref), self.cap())
                if not hidden:
                    families.add(family)
                    platforms.add(p)
            if not families:
                return None
            return {"schema": 1, "families": sorted(families), "platforms": sorted(platforms)}
        if "user" in audience and audience["user"] != self.account.get("name"):
            return None
        if "device" in audience and audience["device"] != self.stream_key():     # a turn is one device's (§ 25.2)
            return None
        if platform is not None and audience.get("platform") not in (None, platform):
            return None
        return e["data"]

    def stream_key(self):
        """Whose streams count together (SPEC.md § 18.4): the token's, or an anonymous caller's address."""
        header = (self.headers.get("Authorization") or "").partition(" ")[2].strip()
        return ("token", token_hash(header)) if self.record is not None else ("address", self.client_address[0])

    def still_allowed(self):
        """Whether the stream's token still holds (SPEC.md § 18.1): not revoked, its account not frozen nor gone."""
        try:
            account, _ = self.server.accounts.resolve(self.headers.get("Authorization"), self.server.tokens)
        except Problem:
            return False
        if account["state"] == "frozen":
            return False
        self.account = account
        return True

    def events(self, query):
        lib, server = self.server.library, self.server
        self.events_platform = self.platform(query)
        since = query.get("since") or (self.headers.get("Last-Event-ID") or "").strip() or None
        last = self.event_start(since)
        key = self.stream_key()
        if not server.take_stream(key):
            raise slow_down(server.heartbeat, f"At most {server.event_streams} event streams at once for a token "
                                              "(SPEC.md § 18.4).")
        try:
            self.began = True
            self.close_connection = True        # the stream ends with the connection
            self.send_response(200)
            for k, v in (("Content-Type", "text/event-stream; charset=utf-8"), ("Cache-Control", "no-store"),
                         ("Connection", "close"), ("X-Accel-Buffering", "no"),
                         ("Vary", "Authorization, Lantern-Platform")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(f"retry: {RETRY_MS}\n\n".encode())
            self.write_event(lib.token(last), "ready", {"schema": 1})
            ends, beat = time.monotonic() + server.stream_max, time.monotonic()
            while True:
                with lib.changed:
                    found = self.visible_events(last)
                    newest = lib.events[-1]["seq"] if lib.events else last
                    if not found and not server.stopping.is_set():
                        # A tenth of a second at most: a client that closed its stream frees its slot (§ 18.4) at once.
                        lib.changed.wait(max(0.05, min(0.1, server.beat - (time.monotonic() - beat))))
                        found = self.visible_events(last)
                        newest = lib.events[-1]["seq"] if lib.events else last
                if server.stopping.is_set():
                    self.write_event(lib.token(newest), "shutdown", {"schema": 1, "retry": max(1, RETRY_MS // 1000)})
                    return
                if not self.still_allowed() or self.client_gone():
                    return
                for seq, e, data in found:
                    self.write_event(lib.token(seq), e["event"], data)
                    last, beat = seq, time.monotonic()
                if time.monotonic() - beat >= server.beat:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
                    beat = time.monotonic()
                if time.monotonic() >= ends:
                    return
                lib.refresh(server.rescan)
                server.follow()
        except OSError:
            return              # the client went away
        finally:
            server.release_stream(key)

    def client_gone(self):
        """Whether the client closed its stream: its socket readable, and at its end (a client sends nothing on a
        stream), so that its slot of § 18.4 is free again within a second, not at the next heartbeat."""
        conn = self.connection
        try:
            readable, _, _ = select.select([conn], [], [], 0)
        except (OSError, ValueError):
            return True
        if not readable:
            return False
        try:
            conn.settimeout(0.05)
            data = conn.recv(1) if isinstance(conn, ssl.SSLSocket) else conn.recv(1, socket.MSG_PEEK)
        except (TimeoutError, ssl.SSLWantReadError, BlockingIOError, InterruptedError):
            return False
        except OSError:
            return True
        finally:
            try:
                conn.settimeout(None)
            except OSError:
                pass
        return not data

    def write_event(self, eid, event, data):
        line = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        self.wfile.write(f"id: {eid}\nevent: {event}\ndata: {line}\n\n".encode())
        self.wfile.flush()

    # Grants (SPEC.md § 19.3).

    def visible_file(self, query, hexdigest):
        """The app's or homebrew package's file of this SHA-256 that this caller may read (of its platform, within
        its rating cap: SPEC.md § 5.6), else 404 as for a file the server does not have."""
        if not re.fullmatch(r"[0-9a-f]{64}", hexdigest):
            raise not_found("A file is named by its SHA-256, lower-case hex.")
        lib, platform = self.server.library, self.platform(query)
        with lib.lock:
            for entry in lib.files.values():
                kind, p, ref = entry.get("owner", (None, None, None))
                if entry["sha256"] != hexdigest or kind not in ("app", "homebrew") or (platform and p != platform):
                    continue
                hidden = self.title_hidden(p, ref) if kind == "app" else \
                    self.homebrew_hidden((lib.homebrew.get((p, ref)) or {}).get("doc", {}))
                if not hidden:
                    return entry
        raise not_found("No such file for this caller.")

    def grant(self, query, hexdigest):
        lib, found = self.server.library, self.visible_file(query, hexdigest)
        exp = int(time.time()) + GRANT_LIFETIME
        doc = {"schema": 1, "sha256": hexdigest, "size": found["size"],
               "grant": make_grant(lib.grant_seed, lib.uid, hexdigest, found["size"], exp), "expires": utc(exp * 10 ** 9)}
        sources = sources_for(self.server.sources, hexdigest, self.client_address[0])
        if sources:
            doc["sources"] = sources
        self.send_doc(200, doc, {"Cache-Control": "no-store"})

    # Permits, for when the server is away (SPEC.md § 27).

    def permits(self):
        """The server's permits, once what changed since the last request was withdrawn (L-27.3-1)."""
        lib, tokens, accounts = self.server.library, self.server.tokens, self.server.accounts
        self.server.permits.sweep(lambda did, key, platform: tokens.reading(accounts, lib, did, key, platform), lib.readable())
        return self.server.permits

    def offline_permit(self, query):
        permits, platform = self.permits(), self.platform(query)
        files = self.server.library.readable(platform, self.cap())
        permit, doc = permits.issue(self.device(), base64.b64decode(self.record["key"]), self.record["user"], platform, files)
        out = {"schema": 1, "permit": permit, "expires": utc(doc["exp"] * 10 ** 9),
               "files": {"url": f"{BASE}/v1/offline/files/{doc['root']}", "count": doc["count"]}}
        mirrors = [m for m in mirrors_near(self.server.sources, self.client_address[0])
                   if m["url"].startswith("https:")]
        if mirrors:
            out["mirrors"] = mirrors
        self.send_doc(200, out, {"Cache-Control": "no-store"})

    def offline_files(self, query, root):
        files = sorted(self.server.library.readable(self.platform(query), self.cap()))[:offline.FILES_MAX]
        if root != offline.root(files):
            raise not_found("Not the list that a permit of this device would have now: ask for a new one.")
        self.send_doc(200, {"schema": 1, "files": files}, {"Cache-Control": "private, " + IMAGE_CACHE})

    def offline_withdrawn(self, query):
        self.send_doc(200, self.permits().withdrawn())

    def offline_card(self, query):
        if self.method == "DELETE":
            self.server.permits.drop_card(self.device())
            return self.send_head(204, None, {})
        if not self.server.permits.peers:
            raise Problem(403, "forbidden", "Forbidden", "This server does not let consoles give files.")
        doc = self.request_document(self.body())
        peer, spki = doc.get("peer"), doc.get("spki")
        if not (isinstance(peer, str) and offline.UID.fullmatch(peer) and isinstance(spki, str) and SHA256.match(spki)):
            raise bad_request("peer is a UUID in lower case, version 4 or 7, and spki 64 lower-case hex digits.")
        found = self.permits().card(self.device(), peer, spki)
        if found is None:
            raise Problem(409, "conflict", "Conflict", "Another device has a card with that uid.")
        self.send_doc(200, {"schema": 1, "card": found[0], "expires": utc(found[1] * 10 ** 9)}, {"Cache-Control": "no-store"})

    # Differential updates (SPEC.md § 22).

    def chunk_index(self, query, hexdigest):
        """The chunk index of a file this caller may read, its bytes as kept: those whose SHA-256 its app or
        package gives (§ 22.1)."""
        self.visible_file(query, hexdigest)
        raw = self.server.library.indexes.get(hexdigest)
        if raw is None:
            raise not_found("This file has no chunk index: read it whole.")
        self.kept_bytes = raw
        # What an address names by a SHA-256 never changes (SPEC.md § 14, L-14-5).
        cache = ("private, " if self.authenticated else "public, ") + IMAGE_CACHE
        self.send_doc(200, json.loads(raw), {"Cache-Control": cache})

    # Titles (SPEC.md § 7).

    def media(self, query, name):
        """An image of a title, on this server's origin: content-addressed, for a year (SPEC.md § 7.1)."""
        m = re.fullmatch(r"([0-9a-f]{64})\.([a-z]{3,4})", name)
        lib = self.server.library
        with lib.lock:
            entry = lib.media.get(m.group(1)) if m else None
        if entry is None or entry["ext"] != m.group(2) or all(self.title_hidden(*t) for t in entry["titles"]):
            raise not_found("No such image.")
        cache = ("private, " if self.authenticated else "public, ") + IMAGE_CACHE
        self.send_file(entry["path"], entry["size"], m.group(1), entry["type"], {"Cache-Control": cache})

    def titles(self, query):
        platform = self.platform(query)
        ids = [i for i in (query.get("ids") or "").split(",") if i]
        if not ids:
            raise bad_request("ids lists the title ids, comma-separated.")
        if len(ids) > TITLES_AT_ONCE:
            raise bad_request(f"At most {TITLES_AT_ONCE} ids at once.")
        if not all(CORE_ID.match(i) for i in ids):
            raise bad_request("A title id is 1 to 128 letters, digits, '.', '_' and '-'.")
        lib, prefs = self.server.library, self.prefs()
        with lib.lock:
            keys = [k for k, t in lib.titles.items() if t["title_id"] in ids and (platform is None or t["platform"] == platform)
                    and not self.title_hidden(t["platform"], t["title_id"])]
            known = {lib.titles[k]["title_id"] for k in keys}
            doc = {"schema": 1, "titles": [self.served_sheet(lib.title_doc(k, prefs)) for k in sorted(keys)],
                   "unknown": [i for i in dict.fromkeys(ids) if i not in known]}
        self.send_doc(200, doc)

    def served_sheet(self, doc):
        """`doc` with its similar titles cut to those this caller is served (SPEC.md § 7.1, L-7.1-6)."""
        platform, titles = doc["platform"], self.server.library.titles
        similar = [i for i in doc.pop("similar", []) if i != doc["title_id"] and f"{platform}/{i}" in titles
                   and not self.title_hidden(platform, i)]
        if similar:
            doc["similar"] = similar
        return doc

    def title_changes(self, query):
        lib = self.server.library
        doc = lib.title_changes(query.get("since"), self.platform(query), self.prefs())
        doc["titles"] = [self.served_sheet(t) for t in doc["titles"]
                         if not self.title_hidden(t["platform"], t["title_id"])]
        doc["removed"] = [t for t in doc["removed"] if not self.title_hidden(t["platform"], t["title_id"])]
        self.send_doc(200, doc)

    def title(self, query, title_id):
        lib = self.server.library
        table = {(t["platform"], t["title_id"]): k for k, t in lib.titles.items()}
        key = lib.find({k: v for k, v in table.items() if not self.title_hidden(*k)}, title_id, self.platform(query))
        self.send_doc(200, {"schema": 1, **self.served_sheet(lib.title_doc(key, self.prefs()))})

    # Homebrew (SPEC.md § 8).

    def homebrew_view(self, entry, full):
        return homebrew_view(entry, full, self.prefs())

    def homebrew_list(self, query):
        platform = self.platform(query)
        q, kind, genre = search(query), query.get("kind"), query.get("genre")
        if kind is not None and not WORD.match(kind):
            raise bad_request("kind is a lower-case word: " + ", ".join(KINDS) + ".")
        if genre is not None and not WORD.match(genre):
            raise bad_request("genre is a lower-case word: " + ", ".join(GENRES) + ".")
        _, size, cursor = self.listing_args(query, ("name",))
        lib = self.server.library
        with lib.lock:
            entries = [e for (p, _), e in lib.homebrew.items()
                       if (platform is None or p == platform) and (kind is None or e["doc"]["kind"] == kind)
                       and (genre is None or genre in e["doc"].get("genres", ()))
                       and (not q or fold(q) in fold(e["doc"]["name"]))
                       and not self.homebrew_hidden(e["doc"])]
            self.send_doc(200, lib.page(entries, "name", size, cursor, ("homebrew", platform, q, kind, genre,
                                                                        json.dumps(self.cap())),
                                        lambda e: self.homebrew_view(e, False)))

    def homebrew_entry(self, query, hid):
        lib = self.server.library
        visible = {k: e for k, e in lib.homebrew.items() if not self.homebrew_hidden(e["doc"])}
        entry = lib.find(visible, hid, self.platform(query))
        self.send_doc(200, {"schema": 1, **self.homebrew_view(entry, True)})

    def homebrew_updates(self, query):
        doc = self.request_document(self.body())
        platform = self.platform(query, required=True)
        installed = doc.get("installed")
        if not (isinstance(installed, list) and all(
                isinstance(i, dict) and HOMEBREW_ID.match(str(i.get("id", ""))) and is_int(i.get("build"))
                for i in installed)):
            raise bad_request("installed is a list of {id, build}.")
        _, size, cursor = self.listing_args(query, ("name",))
        builds = {}
        for i in installed:
            builds[i["id"]] = max(builds.get(i["id"], -1), i["build"])
        lib = self.server.library
        scope = ("updates", platform, hashlib.sha256(json.dumps([sorted(builds.items()), self.cap()]).encode())
                 .hexdigest())
        with lib.lock:
            newer = [e for (p, hid), e in lib.homebrew.items()
                     if p == platform and hid in builds and e["doc"]["build"] > builds[hid]
                     and not self.homebrew_hidden(e["doc"])]
            self.send_doc(200, lib.page(newer, "name", size, cursor, scope, lambda e: self.homebrew_view(e, False)))

    # Save backups (SPEC.md § 9).

    def save_target(self, query, title_id):
        platform = self.platform(query, required=True)
        if not title_id_ok(platform, title_id):
            raise bad_request(f"Not a title id of {platform}.")
        return platform

    def text_header(self, name, limit):
        raw = self.headers.get(name)
        if raw is None:
            return None
        try:
            value = unquote(raw, errors="strict")
        except UnicodeDecodeError:
            raise bad_request(f"{name} is UTF-8, percent-encoded.") from None
        if len(value.encode()) > limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise bad_request(f"{name}: {limit} bytes at most, without control characters.")
        return value or None

    def save_fields(self, platform, title_id, kind, version, profile, note, slot=None, encryption=None,
                    parents=None, sealed=None):
        if kind is not None and kind not in SAVE_KINDS:
            raise bad_request("kind is " + ", ".join(SAVE_KINDS) + ".")
        if version is not None and not is_int(version):
            raise bad_request("game_version_code is an integer.")
        if slot is not None and not (isinstance(slot, str) and SLOT.match(slot)):
            raise bad_request("slot is 1 to 64 letters, digits, '.', '_' and '-'.")
        for value, limit, what in ((profile, 64, "profile"), (note, 120, "note")):
            if value is not None and (not isinstance(value, str) or len(value.encode()) > limit
                                      or any(ord(c) < 32 or ord(c) == 127 for c in value)):
                raise bad_request(f"{what}: {limit} bytes at most, without control characters.")
        if encryption is not None and not self.may("encrypted_saves"):
            raise bad_request("This server keeps no encrypted backup (SPEC.md § 9.4).")
        fields = {"platform": platform, "title_id": title_id, "kind": kind, "game_version_code": version,
                  "profile": profile or None, "slot": slot or None, "note": note or None,
                  "device": (self.record or {}).get("device"), "device_id": self.device(), "encryption": encryption,
                  **save_lineage(parents, sealed, encryption)}
        return {k: v for k, v in fields.items() if v is not None}

    def saves_list(self, query):
        title_id = query.get("title_id")
        if title_id is not None and not CORE_ID.match(title_id):
            raise bad_request("title_id is 1 to 128 letters, digits, '.', '_' and '-'.")
        docs = self.server.saves.list(self.account["name"], self.platform(query), title_id)
        self.send_doc(200, {"schema": 1, "saves": docs})

    def saves_open(self):
        if not self.server.saves.new:
            raise Problem(403, "forbidden", "Forbidden", "This server takes no new save: those it has are still "
                          "listed, given and erased (SPEC.md § 9.1).")

    def save_post(self, query, title_id):
        platform = self.save_target(query, title_id)
        saves = self.server.saves
        self.saves_open()
        digest = content_digest(self.headers.get("Content-Digest"))
        if digest is None:
            raise bad_request("Content-Digest: sha-256=:<base64>: is required (SPEC.md § 9.2).")
        version = self.headers.get("Lantern-Game-Version")
        if version is not None and not version.isdigit():
            raise bad_request("Lantern-Game-Version is an integer.")
        encryption = self.headers.get("Lantern-Save-Encryption")
        parents = self.headers.get("Lantern-Save-Parents")
        if parents is not None:
            parents = [] if parents.strip() == "none" else [p.strip(" \t") for p in parents.split(",")]
        fields = self.save_fields(platform, title_id, self.headers.get("Lantern-Save-Kind"),
                                  int(version) if version is not None else None,
                                  self.text_header("Lantern-Profile", 64), self.text_header("Lantern-Note", 120),
                                  self.text_header("Lantern-Save-Slot", 64),
                                  None if encryption is None else encryption_header(encryption),
                                  parents, self.headers.get("Lantern-Save-Sealed"))
        data = self.body(saves.body)
        if not hmac.compare_digest(hashlib.sha256(data).digest(), digest):
            raise digest_mismatch("The body's SHA-256 is not the one Content-Digest gives.")
        saves.folder.mkdir(parents=True, exist_ok=True)
        tmp = saves.folder / f".post-{secrets.token_hex(8)}"
        tmp.write_bytes(data)
        try:
            archive_check(data[:16], tmp, fields.get("encryption"))
            entry = saves.add(self.account["name"], tmp, hashlib.sha256(data).hexdigest(), len(data), fields)
        finally:
            if tmp.exists():
                tmp.unlink()
        self.saved(entry)
        self.send_doc(201, {"schema": 1, **entry})

    def saved(self, entry):
        """The event of a backup kept (SPEC.md § 18.2)."""
        self.server.library.emit("save", {"schema": 1, **{k: entry[k] for k in ("platform", "title_id", "save_id",
                                                                               "created", "device") if k in entry}},
                                 {"user": self.account["name"], "platform": entry["platform"]})
        self.note_activity("save", entry["platform"], title_id=entry["title_id"])

    def upload_open(self, query, title_id):
        doc = self.request_document(self.body())
        platform = self.save_target(query, title_id)
        saves = self.server.saves
        self.saves_open()
        size, sha = doc.get("size"), doc.get("sha256")
        if not is_int(size) or not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise bad_request("size is an integer and sha256 a lower-case hex SHA-256.")
        if size > saves.size:
            raise Problem(413, "too_large", "Too large", f"A save is {saves.size} bytes at most here.")
        fields = self.save_fields(platform, title_id, doc.get("kind"), doc.get("game_version_code"),
                                  doc.get("profile"), doc.get("note"), doc.get("slot"),
                                  None if doc.get("encryption") is None else encryption_of(doc["encryption"]),
                                  doc.get("parents"), doc.get("sealed"))
        uid, expires = saves.open(self.account["name"], fields, size, sha)
        self.send_doc(201, {"schema": 1, "upload": f"{BASE}/v1/uploads/{uid}", "chunk_size": saves.chunk,
                            "offset": 0, "expires": expires}, {"Location": f"{BASE}/v1/uploads/{uid}"})

    def upload(self, query, uid):
        saves = self.server.saves
        s = saves.session(uid, self.account["name"])
        if s is None:
            raise not_found("No such upload: it finished, expired or was abandoned.")
        if self.method == "HEAD":
            return self.send_head(204, None, {"Upload-Offset": str(saves.offset(uid)),
                                              "Upload-Length": str(s["size"]), "Cache-Control": "no-store",
                                              "Lantern-Chunk-Size": str(saves.chunk)})    # SPEC.md § 9.3
        if self.method == "DELETE":
            saves.abandon(uid)
            return self.send_head(204, None, {})
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/offset+octet-stream":
            raise bad_request("A chunk is application/offset+octet-stream.")
        offset = self.headers.get("Upload-Offset") or ""
        if not offset.isdigit():
            raise bad_request("Upload-Offset is the chunk's offset, an integer.")
        digest = content_digest(self.headers.get("Content-Digest"))
        data = self.body(saves.chunk)
        if digest is not None and not hmac.compare_digest(hashlib.sha256(data).digest(), digest):
            raise digest_mismatch("The chunk's SHA-256 is not the one Content-Digest gives; it was not kept.")
        at = saves.append(uid, int(offset), data)
        if at < s["size"]:
            return self.send_head(204, None, {"Upload-Offset": str(at), "Cache-Control": "no-store"})
        entry = saves.finish(uid)
        self.saved(entry)
        self.send_doc(201, {"schema": 1, **entry}, {"Upload-Offset": str(at)})

    def save_one(self, query, title_id, save_id):
        saves = self.server.saves
        entry = saves.find(self.account["name"], title_id, save_id, self.platform(query))
        if entry is None:
            raise not_found("No such save backup.")
        if self.method == "DELETE":
            saves.delete(entry)
            return self.send_head(204, None, {})
        self.send_file(saves.archive(save_id), entry["size"], entry["sha256"], "application/zip")

    # An app's own backups (SPEC.md § 9.5).

    def app_backups_list(self, query):
        homebrew, platform = query.get("homebrew") or None, self.platform(query)
        if homebrew is not None and not HOMEBREW_ID.match(homebrew):
            raise bad_request("homebrew is a homebrew's id (SPEC.md § 8.1).")
        user = self.account["name"]
        entries = [{"doc": AppBackups.public(e), "keys": {"name": (-e["n"],)}}
                   for e in self.server.app_backups.of(user, homebrew, platform)]
        _, size, cursor = self.listing_args(query, ("name",))
        self.send_doc(200, self.server.library.page(entries, "name", size, cursor,
                                                    ("app-backups", user, homebrew, platform)))

    def app_backups_of(self, query, homebrew):
        """Sends one, or erases every one, of a homebrew."""
        if not HOMEBREW_ID.match(homebrew):
            raise bad_request("Not a homebrew's id (SPEC.md § 8.1).")
        backups = self.server.app_backups
        if self.method == "DELETE":
            backups.drop(backups.of(self.account["name"], homebrew, self.platform(query)))
            return self.send_head(204, None, {})
        if not backups.new:
            raise Problem(403, "forbidden", "Forbidden", "This server takes no new backup of an app; those it has can "
                          "be read and erased.")
        platform = self.platform(query, required=True)
        digest, header = content_digest(self.headers.get("Content-Digest")), self.headers.get("Lantern-Save-Encryption")
        if digest is None:
            raise bad_request("Content-Digest: sha-256=:<base64>: is required (SPEC.md § 9.5).")
        if header is None:
            raise bad_request("An app's backup is encrypted on the device: Lantern-Save-Encryption is required.")
        encryption = encryption_header(header, APP_E2E_SCHEME)
        told = {}
        if backups.parts:
            told = app_parts_headers(self.headers.get("Lantern-App-Backup-Parts"),
                                     self.headers.get("Lantern-App-Version"))
            if backups.parts == "required" and not told:
                raise Problem(403, "forbidden", "Forbidden", "This server keeps a backup of an app only when it is "
                              "told what kinds of data it holds: allow it in the app, or update the app.")
        data = self.body(backups.size)
        if not hmac.compare_digest(hashlib.sha256(data).digest(), digest):
            raise digest_mismatch("The body's SHA-256 is not the one Content-Digest gives.")
        if len(data) < APP_BACKUP_LEAST or data[:16] != APP_E2E_MAGIC + bytes.fromhex(encryption["key_id"]):
            raise bad_request("An app's backup begins with LTNAPP01 and its key id (SPEC.md § 9.5); this one was not "
                              "kept.")
        entry, new = backups.add(self.account["name"], data, {
            "platform": platform, "homebrew": homebrew, "device": self.record.get("device") or "?",
            "device_id": self.device(), "encryption": encryption, **told})
        self.send_doc(201 if new else 200, {"schema": 1, **entry})

    def app_backup_one(self, query, homebrew, backup_id):
        backups = self.server.app_backups
        entry = next((e for e in backups.of(self.account["name"], homebrew, self.platform(query))
                      if e["backup_id"] == backup_id), None)
        if entry is None:
            raise not_found("No such backup.")
        if self.method == "DELETE":
            backups.drop([entry])
            return self.send_head(204, None, {})
        self.send_file(backups.data(backup_id), entry["size"], entry["sha256"], "application/octet-stream")

    # One account's devices together (SPEC.md § 28).

    def group_exchange(self, query, homebrew):
        """One exchange, or with DELETE, what every device of the account keeps there."""
        if not HOMEBREW_ID.fullmatch(homebrew):
            raise bad_request("Not a homebrew's id (SPEC.md § 8.1).")
        kept = self.server.groups
        if self.method == "DELETE":
            kept.erase(self.account["name"], homebrew)
            return self.send_head(204, None, {})
        kept.sweep(self.server.tokens.known)      # a token revoked by --revoke, in another process (L-28-12)
        try:
            since, documents = groups.read_documents(self.request_document(self.body(groups.BODY)))
            doc = kept.exchange(self.account["name"], homebrew, self.device(), since, documents)
        except groups.Refused as e:
            raise Problem(e.status, e.code, "Refused", e.detail) from None
        self.send_doc(200, doc)

    def group_leave(self, query, homebrew):
        if not HOMEBREW_ID.fullmatch(homebrew):
            raise bad_request("Not a homebrew's id (SPEC.md § 8.1).")
        self.server.groups.erase(self.account["name"], homebrew, self.device())
        self.send_head(204, None, {})

    # Cheats (SPEC.md § 10).

    def cheats_list(self, query):
        platform = self.platform(query)
        title_id, build_id = query.get("title_id"), query.get("build_id")
        if title_id is not None and not CORE_ID.match(title_id):
            raise bad_request("title_id is 1 to 128 letters, digits, '.', '_' and '-'.")
        if build_id is not None and not BUILD_ID.match(build_id):
            raise bad_request("build_id is 1 to 64 letters, digits, '.', '_' and '-'.")
        lib = self.server.library
        with lib.lock:
            sets = [e["doc"] for e in lib.cheats.values()
                    if (platform is None or e["doc"]["platform"] == platform)
                    and (title_id is None or e["doc"]["title_id"] == title_id)
                    and (build_id is None or e["doc"].get("build_id") == build_id)
                    and not self.app_hidden(e["doc"])]
        sets.sort(key=lambda d: (d["platform"], d["title_id"], d.get("build_id", ""), fold(d["source"]), d["id"]))
        self.send_doc(200, {"schema": 1, "cheats": sets})

    def cheat_text(self, query, cid):
        platform = self.platform(query)
        lib = self.server.library
        with lib.lock:
            entry = lib.cheats.get(cid)
        if entry is None or (platform is not None and entry["doc"]["platform"] != platform) \
                or self.app_hidden(entry["doc"]):
            raise not_found("No such cheat set.")
        self.send_file(entry["path"], entry["doc"]["size"], entry["doc"]["sha256"], "text/plain; charset=utf-8")

    def cheat_fields(self, query):
        """A cheat set to write (SPEC.md § 10), checked: its place, size and format."""
        doc = self.request_document(self.body(CHEAT_BODY))
        platform = doc.get("platform") if doc.get("platform") is not None else self.platform(query, required=True)
        title_id, build_id, text = doc.get("title_id"), doc.get("build_id"), doc.get("text")
        source, note = doc.get("source", "Lantern"), doc.get("note")
        if not (isinstance(platform, str) and PLATFORM.match(platform)):
            raise bad_request("platform is a platform's name (SPEC.md § 4.3).")
        if (PROFILES.get(platform) or {}).get("cheats") is False:
            raise bad_request(f"{platform} has no cheats (Annex A).")
        if not title_id_ok(platform, title_id):
            raise bad_request(f"title_id is not a title id of {platform}.")
        pattern = (PROFILES.get(platform) or {}).get("build_id", BUILD_ID)
        if platform in NO_BUILD:
            if build_id is not None:
                raise bad_request(f"{platform}'s cheats have no build_id (Annex A).")
        elif not (isinstance(build_id, str) and pattern.match(build_id)):
            raise bad_request(f"build_id is the game's build, in {platform}'s form: this server keeps a set per build.")
        if not (isinstance(source, str) and CHEAT_SOURCE.match(source)):
            raise bad_request("source is 1 to 64 letters, digits, spaces and . ' ( ) -, a letter or a digit first.")
        if note is not None and not (isinstance(note, str) and plain(note, 120) == note and len(note.encode()) <= 120):
            raise bad_request("note: 120 bytes at most, without control characters.")
        if not isinstance(text, str):
            raise bad_request("text is the set's text.")
        if len(text.encode()) > CHEAT_LIMIT:
            raise Problem(413, "too_large", "Too large", f"A cheat set is {CHEAT_LIMIT} bytes at most.")
        if any(ord(c) < 32 and c not in "\t\r\n" or ord(c) == 127 for c in text):
            raise bad_request("text has a control character.")
        if platform in CHEAT_HEX:
            bad = next((n for n, line in enumerate(text.splitlines(), 1) if not cheat_line_ok(line)), None)
            if bad is not None:
                raise bad_request(f"line {bad} is neither a [name] nor words of 8 hex digits (Annex A).")
        fields = {"platform": platform, "title_id": title_id, "build_id": build_id, "source": source,
                  "note": note, "text": text}
        return {k: v for k, v in fields.items() if v is not None or k == "note"}

    def cheat_post(self, query):
        doc = self.server.library.write_cheat(self.cheat_fields(query))
        self.send_doc(201, {"schema": 1, **doc})

    def cheat_write(self, query, cid):
        platform = self.platform(query)
        lib = self.server.library
        with lib.lock:
            entry = lib.cheats.get(cid)
            if entry is None or (platform is not None and entry["doc"]["platform"] != platform):
                raise not_found("No such cheat set.")
            if self.method == "DELETE":
                lib.delete_cheat(entry)
            else:
                lib.write_cheat(self.cheat_fields(query), replacing=entry)
        self.send_head(204, None, {})

    # Requests (SPEC.md § 11).

    PUBLIC_REQUEST = ("id", "platform", "title_id", "name", "status", "created", "updated", "reason")

    def requests_list(self, query):
        platform = self.platform(query)
        self.send_doc(200, {"schema": 1, "requests": self.own_requests(platform)})

    def own_requests(self, platform=None):
        lib = self.server.library
        with lib.lock:
            mine = [{k: r[k] for k in self.PUBLIC_REQUEST if k in r} for r in lib.requests()
                    if isinstance(r, dict) and r.get("user") == self.account["name"]
                    and (platform is None or r.get("platform") == platform)]
        return sorted(mine, key=lambda r: (r.get("created", ""), r.get("id", "")), reverse=True)

    def request_post(self, query):
        doc = self.request_document(self.body())
        platform = doc.get("platform") if doc.get("platform") is not None else self.platform(query, required=True)
        if not (isinstance(platform, str) and PLATFORM.match(platform)):
            raise bad_request("platform is a platform's name (SPEC.md § 4.3).")
        if not title_id_ok(platform, doc.get("title_id")):
            raise bad_request(f"title_id is not a title id of {platform}.")
        status, entry = self.server.library.request(self.account["name"], platform, doc["title_id"])
        if status == 201:
            self.note_activity("request", platform, title_id=doc["title_id"])
        self.send_doc(status, {"schema": 1, **{k: entry[k] for k in self.PUBLIC_REQUEST if k in entry}})

    def request_delete(self, query, rid):
        if not self.server.library.withdraw(self.account["name"], rid):
            raise not_found("No such request of this account.")
        self.send_head(204, None, {})

    # Sync (SPEC.md § 20).

    def device(self):
        """The caller's device id (SPEC.md § 5.7), its key in the collection installed; None without a token."""
        header = (self.headers.get("Authorization") or "").partition(" ")[2].strip()
        return device_id(token_hash(header)) if self.record is not None else None

    @staticmethod
    def sync_collection(name):
        if name not in SYNC_COLLECTIONS:
            raise not_found("No such collection: " + ", ".join(SYNC_COLLECTIONS) + ".")
        return name

    def sync_event(self, name, rev):
        self.server.library.emit("sync", {"schema": 1, "collection": name, "rev": rev},
                                 {"user": self.account["name"]})

    def sync_overview(self, query):
        generation, collections = self.server.sync.overview(self.account["name"])
        doc = {"schema": 1, "generation": generation, "collections": collections}
        if self.device():
            doc["device"] = self.device()
        self.send_doc(200, doc)

    def sync_erase(self, query):
        self.server.sync.erase(self.account["name"])
        for name in SYNC_COLLECTIONS:
            self.sync_event(name, 0)
        self.send_head(204, None, {})

    def sync_read(self, query, name):
        name = self.sync_collection(name)
        since = query.get("since")
        if since is not None and not since.isdigit():
            raise bad_request("since is a revision, an integer.")
        generation, rev, items = self.server.sync.read(self.account["name"], name, None if since is None else int(since))
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": i, "keys": {"name": (i["rev"], i["key"]) if since is not None else (i["key"],)}}
                   for i in items]
        page = self.server.library.page(entries, "name", size, cursor,
                                        ("sync", self.account["name"], name, since, generation))
        self.send_doc(200, {"schema": 1, "collection": name, "generation": generation, "rev": rev,
                            "items": page["items"], "next": page["next"]})

    def sync_item(self, name, item):
        """An item sent, checked against its collection's form (SPEC.md § 20.2, § 20.4); 400 otherwise."""
        if not (isinstance(item, dict) and isinstance(item.get("key"), str) and isinstance(item.get("updated"), str)
                and sync_time(item["updated"], datetime.now(timezone.utc), self.server.skew) is not None):
            raise bad_request("An item is {key, value, updated} or {key, deleted: true, updated}, updated a UTC time "
                              "to the millisecond (SPEC.md § 20.2).")
        key = item["key"]
        if "deleted" in item and "value" in item:
            raise bad_request("An item has a value, or deleted: true, not both.")
        if item.get("deleted") is True:
            out = {"key": key, "deleted": True, "updated": item["updated"]}
        elif "value" in item and "deleted" not in item:
            out = {"key": key, "value": item["value"], "updated": item["updated"]}
        else:
            raise bad_request("An item has a value, or deleted: true.")
        value = out.get("value")
        if name == "wishes":
            platform, _, title_id = key.partition("/")
            if not (PLATFORM.match(platform) and title_id_ok(platform, title_id)):
                raise bad_request(f"{key[:80]!r}: a wish's key is <platform>/<title_id> (SPEC.md § 20.2).")
            if value is not None and not (
                    isinstance(value, dict) and value.get("platform") == platform and value.get("title_id") == title_id
                    and all(k not in value or (isinstance(value[k], str) and len(value[k].encode()) <= limit
                                               and plain(value[k], limit) == value[k])
                            for k, limit in (("name", 512), ("note", 120)))):
                raise bad_request("A wish is {platform, title_id, name?, note?}, those of its key.")
        else:
            if not re.fullmatch(r"d_[0-9a-f]{16}", key):
                raise bad_request("An item of installed is keyed by its device's id, d_….")
            if value is not None and not (
                    isinstance(value, dict) and isinstance(value.get("device"), str) and 0 < len(value["device"].encode()) <= 512
                    and PLATFORM.match(str(value.get("platform", "")))
                    and isinstance(value.get("apps", []), list) and len(value.get("apps", [])) <= SYNC_ITEMS
                    and all(isinstance(a, dict) and CORE_ID.match(str(a.get("app_id", ""))) and is_int(a.get("version_code"))
                            for a in value.get("apps", []))
                    and isinstance(value.get("homebrew", []), list) and len(value.get("homebrew", [])) <= SYNC_ITEMS
                    and all(isinstance(h, dict) and HOMEBREW_ID.match(str(h.get("id", ""))) and is_int(h.get("build"))
                            for h in value.get("homebrew", []))):
                raise bad_request("installed is {device, platform, apps: [{app_id, version_code}], "
                                  "homebrew: [{id, build}]} (SPEC.md § 20.2).")
            if key != self.device():
                raise Problem(403, "forbidden", "Forbidden", "A device writes its own item of installed only "
                              "(SPEC.md § 20.4).")
        return out

    def sync_write(self, query, name):
        name = self.sync_collection(name)
        sync, user = self.server.sync, self.account["name"]
        if self.method == "DELETE":
            sync.erase(user, name)
            self.sync_event(name, 0)
            return self.send_head(204, None, {})
        doc = self.request_document(self.body())
        generation, items = doc.get("generation"), doc.get("items")
        if not isinstance(generation, str):
            raise bad_request("generation is the one a read gave (SPEC.md § 20.4).")
        if not (isinstance(items, list) and 1 <= len(items) <= SYNC_WRITE):
            raise bad_request(f"items lists 1 to {SYNC_WRITE} items.")
        checked = [self.sync_item(name, i) for i in items]
        if len({i["key"] for i in checked}) != len(checked):
            raise bad_request("An item's key twice in one write.")
        before = sync.overview(user)[1][name]["rev"]
        generation, rev, out = sync.merge(user, name, generation, checked, self.headers.get("If-Match"))
        if rev != before:
            self.sync_event(name, rev)
        self.send_doc(200, {"schema": 1, "collection": name, "generation": generation, "rev": rev, "items": out})

    # Administration (SPEC.md § 5.7), scope admin. Never a token, a hash or a password in its documents.

    def admin_page(self, docs, query, scope, key):
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": d, "keys": {"name": key(d)}} for d in docs]
        self.send_doc(200, self.server.library.page(entries, "name", size, cursor, scope))

    def scopes_field(self, value, what="scopes"):
        if not (isinstance(value, list) and all(isinstance(x, str) and x in SCOPES for x in value)
                and len(set(value)) == len(value)):
            raise bad_request(f"{what} is a list of scopes: " + ", ".join(SCOPES) + ".")
        return [x for x in SCOPES if x in value]

    def user_doc(self, user):
        accounts = self.server.accounts
        devices = sum(1 for _, r in self.server.tokens.devices() if r.get("user") == user["name"])
        doc = {"name": user["name"], "state": "frozen" if frozen(user) else "active",
               "scopes": accounts.scopes(user), "devices": devices}
        if frozen(user):
            doc["suspension"] = {**suspension_of(user), "messages": messages_open(user)}
        if isinstance(user.get("created"), str):
            doc["created"] = user["created"]
        return doc

    def admin_users(self, query):
        accounts = self.server.accounts
        if self.method != "POST":
            docs = [self.user_doc(accounts.get(n)) for n in accounts.names()]
            return self.admin_page(docs, query, ("admin-users",), lambda d: (d["name"],))
        doc = self.request_document(self.body())
        name, state = doc.get("name"), doc.get("state", "active")
        if not (isinstance(name, str) and ACCOUNT_NAME.match(name)):
            raise bad_request("name is 1 to 64 letters, digits, '.', '_' and '-'.")
        if "password" in doc:
            raise bad_request("An account made here has no password (SPEC.md § 5.7).")
        if state not in ("active", "frozen"):
            raise bad_request("state is active or frozen.")
        user = accounts.create(name, self.scopes_field(doc.get("scopes")), state)
        self.send_doc(201, {"schema": 1, **self.user_doc(user)})

    def admin_user(self, query, name):
        if self.method == "DELETE":     # SPEC.md § 5.7: confirmed by the name, never the caller's own
            if self.server.accounts.get(name) is None:
                raise not_found("No such account.")
            if query.get("confirm") != name:
                raise bad_request("confirm repeats the account's name: ?confirm=<name> (SPEC.md § 5.7).")
            if name == self.account["name"]:
                raise Problem(409, "conflict", "Conflict", "An admin does not delete the account they use.")
            self.server.delete_account(name)
            return self.send_head(204, None, {})
        doc = self.request_document(self.body())
        state, scopes = doc.get("state"), doc.get("scopes")
        if state is None and scopes is None:
            raise bad_request("Give state (active or frozen), scopes, or both.")
        if state is not None and state not in ("active", "frozen"):
            raise bad_request("state is active or frozen.")
        suspension = doc.get("suspension")
        if suspension is not None:
            if state != "frozen":
                raise bad_request("suspension comes with state: frozen (SPEC.md § 5.11).")
            suspension = suspension_field(suspension)
        user = self.server.accounts.update(name, state, None if scopes is None else self.scopes_field(scopes),
                                           suspension)
        self.send_doc(200, {"schema": 1, **self.user_doc(user)})

    # One's own account (SPEC.md § 5.8).

    def note_activity(self, kind, platform, title_id=None, homebrew=None):
        """Notes in the account's activity what this device did."""
        if self.record is None:
            return
        lib = self.server.library
        with lib.lock:
            name = (lib.titles.get(f"{platform}/{title_id}") or {}).get("name") if title_id else \
                (lib.homebrew.get((platform, homebrew)) or {}).get("doc", {}).get("name")
        self.server.activity.add(self.record["user"], self.device(), self.record.get("device") or "?", kind,
                                 platform=platform, title_id=title_id, homebrew=homebrew, name=name)

    def own_device(self, did, record):
        """A device of the caller's account, for its user: no key, no address (L-5.8-4)."""
        mine = self.server.accounts.scopes(self.server.accounts.get(record["user"]))
        doc = {"id": did, "device": record.get("device") or "?",
               "scopes": [x for x in SCOPES if x in record.get("scopes", []) and x in mine],
               "bound": bool(record.get("key")), "created": record.get("created") or now_utc()}
        if did == self.device():
            doc["current"] = True
        doc.update({k: record[k] for k in ("app", "last_used", "expires", "rating_cap") if record.get(k)})
        return doc

    def own_devices(self):
        return [(did, r) for did, r in self.server.tokens.devices() if r["user"] == self.record["user"]]

    def account_view(self, query):
        user, name = self.server.accounts.get(self.record["user"]), self.account["name"]
        doc = {"schema": 1, "name": name, "state": self.account["state"]}
        if isinstance(user.get("created"), str):
            doc["created"] = user["created"]
        totals = {}     # what the token may list, and nothing else (L-5.8-2)
        if self.may("account.read"):
            doc["scopes"] = [x for x in SCOPES if x in self.server.accounts.scopes(user)]
            totals["devices"] = len(self.own_devices())
        if self.may("saves"):
            totals["saves"] = len(self.server.saves.list(name))
        if self.may("app_backups"):
            totals["app_backups"] = len(self.server.app_backups.of(name))
        if self.may("telemetry"):
            totals["telemetry"] = len(self.server.telemetry.of(name))
        if self.may("requests"):
            totals["requests"] = len(self.own_requests())
        if self.may("messages"):
            totals["messages"], totals["unread"] = len(self.server.messages.of(name)), self.server.messages.unread(name)
            totals.update(self.quiet_count(name))
            if "views" in self.server.messages.offered:
                doc["views"] = self.server.messages.shares_views(name)
        doc.update(device=self.own_device(self.device(), self.record), totals=totals)
        self.send_doc(200, doc)

    def account_update(self, query):
        """`views`: whether the account says which messages it saw (SPEC.md § 5.9)."""
        views = self.request_document(self.body()).get("views")
        if not isinstance(views, bool):
            raise bad_request("views is true or false.")
        if views and "views" not in self.server.messages.offered:
            raise Problem(403, "forbidden", "Forbidden", "This server does not keep which messages were seen.")
        self.server.messages.share_views(self.account["name"], views)
        self.account_view(query)

    def quiet_count(self, name):
        quiet = self.server.messages.unread_quiet(name)
        return {} if quiet is None else {"unread_quiet": quiet}

    def account_devices(self, query):
        # The last paired first: page() sorts upwards.
        self.admin_page([self.own_device(did, r) for did, r in self.own_devices()], query,
                        ("account-devices", self.record["user"]),
                        lambda d: (tuple(-ord(c) for c in d["created"]), d["id"]))

    def account_rename(self, query):
        doc = self.request_document(self.body())
        fields = {}
        if doc.get("device") is not None:
            fields["device"] = device_name(doc["device"])
        if doc.get("app") is not None:
            fields["app"] = client_app(doc["app"])
        if not fields:
            raise bad_request("Give device (the device's new name), app, or both.")
        record = self.server.tokens.update(self.device(), **fields)
        if record is None:
            raise unauthorized(CHALLENGE + ', error="invalid_token"', "Unknown, revoked or expired token.")
        self.send_doc(200, {"schema": 1, **self.own_device(self.device(), record)})

    def account_sign_out(self, query):
        """Revokes the caller's own token, its key's binding with it (L-5.8-6), a frozen account's too."""
        if self.record is None:
            if not self.server.accounts.pairing:
                raise not_found("This server has no accounts.")
            raise unauthorized(CHALLENGE, "Only a paired device signs out: send its token.")
        self.revoke(self.device())
        self.send_head(204, None, {})

    def revoke(self, did):
        """Revokes a device's token and notes it in its account's activity; False when there is none."""
        record = self.server.tokens.revoke(did)
        if record is None:
            return False
        self.server.activity.add(record["user"], did, record.get("device") or "?", "signed_out")
        self.server.messages.untarget(record["user"])       # its telemetry ended with it (L-5.10-33)
        self.server.telemetry.sweep()       # what this device sent goes with it (L-5.10-33)
        if self.server.groups is not None:
            self.server.groups.sweep(self.server.tokens.known)      # what it left for the others too (L-28-12)
        self.server.pickups.purge(soon=True)        # and what was left for it (L-23.1-6)
        there = ", ".join(c["name"] for c in self.server.companions.of(record["user"]))
        if there:
            log(f"{did} is revoked here alone: revoke {record.get('device') or 'it'} on {there} too, if it paired there")   # L-26.2-9
        with self.server.library.changed:
            self.server.library.changed.notify_all()    # its streams end at once (§ 18.1)
        return True

    def account_activity(self, query):
        activity, user, homebrew = self.server.activity, self.record["user"], self.server.library.homebrew
        if self.method == "DELETE":
            activity.erase(user)
            return self.send_head(204, None, {})
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": {k: i[k] for k in activity.PUBLIC if k in i}, "keys": {"name": (-i["n"],)}}
                   for i in activity.of(user)     # within the token's rating cap (L-5.8-13)
                   if not ("title_id" in i and self.title_hidden(i["platform"], i["title_id"])
                           or "homebrew" in i and self.homebrew_hidden(
                               (homebrew.get((i["platform"], i["homebrew"])) or {}).get("doc", {})))]
        self.send_doc(200, self.server.library.page(entries, "name", size, cursor, ("account-activity", user)))

    # Telemetry (SPEC.md § 5.10).

    def sections(self, query):
        """The week's rankings, of what this caller may see (SPEC.md § 6.5)."""
        platform, (least, most) = self.platform(query), telemetry.RANKING_APPS
        kept, bases = self.server.rankings()
        out = []
        for kind, games in kept["kinds"].items():
            docs = [bases[tuple(g)] for g in games if tuple(g) in bases]
            apps = [d["id"] for d in docs if platform in (None, d["platform"]) and not self.app_hidden(d)][:most]
            if len(apps) >= least:
                out.append({"id": kind, "title": RANKING_TITLES[kind], "kind": kind, "calculated": kept["calculated"],
                            **({"period": dict(zip(("first_week", "last_week"), kept["period"], strict=True))}
                               if kind != "most-installed" else {}), "apps": apps})
        self.send_doc(200, {"schema": 1, "sections": out})

    def telemetry_list(self, query):
        kept, user = self.server.telemetry, self.account["name"]
        if self.method == "DELETE":
            kept.stop(user)
            self.server.messages.untarget(user)
            return self.send_head(204, None, {})
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": kept.public(e), "keys": {"name": (-e["n"],)}} for e in kept.of(user)]
        self.send_doc(200, self.server.library.page(entries, "name", size, cursor, ("telemetry", user)))

    def telemetry_one(self, query, console, homebrew):
        self.telemetry_ids(console, homebrew)
        kept, user = self.server.telemetry, self.account["name"]
        if self.method == "DELETE":
            kept.stop(user, console, homebrew)
            self.server.messages.untarget(user)
            return self.send_head(204, None, {})
        if self.method == "PUT":
            platform = self.platform(query, required=True)
            doc = self.request_document(self.body(kept.size))
            try:
                entry, new = kept.put(user, console, homebrew, platform, self.record.get("device") or "?",
                                      self.device(), telemetry.read(doc))
            except telemetry.Refused as e:
                raise Problem(e.status, e.code, TELEMETRY_TITLES[e.status], e.detail) from None
            self.server.messages.untarget(user)     # a document without the use `messages` stops it
            return self.send_doc(201 if new else 200, {"schema": 1, **entry})
        entry = kept.find(user, console, homebrew)
        if entry is None:
            raise not_found("Nothing is kept of this console for this app.")
        doc = kept.document(entry)
        if self.cap():      # as the account's activity (L-5.10-26)
            platform = entry["platform"]
            if "apps" in doc:
                doc["apps"] = [a for a in doc["apps"] if not self.title_hidden(platform, a["title_id"])]
            if "play" in doc:
                doc["play"] = {**doc["play"], "titles": [t for t in doc["play"]["titles"]
                                                         if not self.title_hidden(platform, t["title_id"])]}
        self.send_doc(200, {"schema": 1, **kept.public(entry), "telemetry": doc})

    def telemetry_choice(self, query, console, homebrew, choice):
        self.telemetry_ids(console, homebrew)
        if choice not in telemetry.USES + telemetry.SECTIONS:
            raise not_found("Neither a use nor a section of telemetry.")
        if not self.server.telemetry.stop_choice(self.account["name"], console, homebrew, choice):
            raise not_found("Nothing is kept of this console for this app.")
        self.server.messages.untarget(self.account["name"])
        self.send_head(204, None, {})

    @staticmethod
    def telemetry_ids(console, homebrew):
        if not (telemetry.CONSOLE.match(console) and HOMEBREW_ID.match(homebrew)):
            raise bad_request("A console's id is 22 to 64 letters, digits, _ and -, and an app's is a homebrew's "
                              "(SPEC.md § 5.10).")

    # Messages (SPEC.md § 5.9).

    def message_doc(self, m, admin=False):
        """A message as its account sees it, or, `admin`, as the administrators do."""
        doc = {"id": m["id"], "from": m["from"], "created": m["created"], "body": m["body"]}
        doc.update({k: m[k] for k in ("author", "language", "reply_to", "expires", "device") if k in m})
        if "to" in m:
            doc["announcement"] = True
        elif admin:
            doc["user"] = m["user"]
        if m["from"] == "server":
            doc["level"] = m.get("level", "info") if m.get("level") in self.server.messages.levels else "info"
            if not admin:
                doc["read"] = self.server.messages.is_read(self.account["name"], m)
            doc.update(self.message_parts(m, admin))
        subject = self.subject_doc(m.get("subject"))
        if subject:
            doc["subject"] = subject
        return doc

    def message_parts(self, m, admin):
        """What a message holds beyond its text, of what this server announces (L-5.9-25)."""
        messages, out = self.server.messages, {}
        for part in ("display", "rich"):
            if part in m and part in messages.offered:
                out[part] = m[part]
        image = messages.image_for(m["image"]) if "image" in m else None
        if image:
            out["image"] = {"url": f"{BASE}/v1/messages/images/{m['image']}", "sha256": m["image"],
                            **{k: image[k] for k in ("type", "width", "height", "size")}}
        actions = [] if "actions" not in messages.offered else [
            a for a in (self.action_doc(a, m, admin) for a in m.get("actions", ())) if a]
        if self.account["state"] == "frozen":      # a suspended device opens and gets nothing (L-5.11-10)
            actions = [a for a in actions if a["kind"] in ("answer", "link")]
        if actions:
            out["actions"] = actions
        if "targets" in m:
            live = messages.sharing(m["user"])
            out["targeted"], left = True, [t for t in m["targets"] if t["console"] in live]
            if left:
                out["targets"] = left
        return out

    def action_doc(self, action, m, admin):
        """A button as this caller gets it, or None when a rating cap hides what it opens (L-5.9-20)."""
        kind = action["kind"]
        if kind == "answer" and not admin and self.account["name"] in m.get("answers", {}):
            return {**action, "chosen": m["answers"][self.account["name"]]["choice"]}
        key = {"open_title": "title_id", "get_title": "title_id", "open_homebrew": "homebrew"}.get(kind)
        if key is None:
            return action
        found = self.subject_doc({"kind": "homebrew" if key == "homebrew" else "title", "platform": action["platform"],
                                  key: action[key]})
        return found and {**action, **({"name": found["name"]} if "name" in found else {})}

    def subject_doc(self, subject):
        """A subject with its name when the library has it; None when a rating cap would hide it, or would if the
        library had it: the two look the same to a capped token (L-5.9-20)."""
        if not subject:
            return None
        lib, platform = self.server.library, subject["platform"]
        with lib.lock:
            if subject["kind"] == "title":
                found = lib.titles.get(f"{platform}/{subject['title_id']}")
                hidden, name = self.title_hidden(platform, subject["title_id"]), (found or {}).get("name")
            else:
                found = (lib.homebrew.get((platform, subject["homebrew"])) or {}).get("doc")
                hidden, name = self.homebrew_hidden(found or {}), (found or {}).get("name")
        if self.cap() and (hidden or found is None):
            return None
        return {**subject, "name": name} if name and self.may("library") else dict(subject)     # L-5.9-12

    @staticmethod
    def subject_field(value):
        """The subject a message is given: its form alone is checked, never whether the library has it (L-5.9-12)."""
        if value is None:
            return None
        kind, platform = (value.get("kind"), value.get("platform")) if isinstance(value, dict) else (None, None)
        if isinstance(platform, str) and PLATFORM.match(platform):
            if kind == "title" and isinstance(value.get("title_id"), str) and title_id_ok(platform, value["title_id"]):
                return {"kind": kind, "platform": platform, "title_id": value["title_id"]}
            if kind == "homebrew" and isinstance(value.get("homebrew"), str) and HOMEBREW_ID.match(value["homebrew"]):
                return {"kind": kind, "platform": platform, "homebrew": value["homebrew"]}
        if isinstance(kind, str) and WORD.match(kind) and kind not in ("title", "homebrew"):
            return None         # a later version's: left out, the message goes (SPEC.md § 5.9)
        raise bad_request("subject is {kind: title, platform, title_id} or {kind: homebrew, platform, homebrew} "
                          "(SPEC.md § 5.9).")

    def message_fields(self, doc):
        """(client_id, content) of a message posted, by anyone (SPEC.md § 5.9)."""
        client_id, body, language = doc.get("client_id"), doc.get("body"), doc.get("language")
        if not (isinstance(client_id, str) and CLIENT_ID.match(client_id)):
            raise bad_request("client_id is 16 to 64 letters, digits, _ and -, drawn for this message.")
        if not (isinstance(body, str) and body.strip()) or any(
                unicodedata.category(c) == "Cc" and c != "\n" for c in body):
            raise bad_request("body is a plain text, not blank, its only control character the line feed.")
        if len(body.encode()) > self.server.messages.size:
            raise Problem(413, "too_large", "Too large", f"A message is {self.server.messages.size} bytes of UTF-8 at most.")
        if language is not None and not (isinstance(language, str) and LANGUAGE_TAG.match(language)):
            raise bad_request("language is a language tag, such as fr or pt-BR.")
        reply_to = doc.get("reply_to")
        if reply_to is not None and not isinstance(reply_to, str):
            raise bad_request("reply_to is a message's id.")
        return client_id, {"body": body, "language": language, "reply_to": reply_to,
                           "subject": self.subject_field(doc.get("subject"))}

    def parts_fields(self, doc, body):
        """What an administrator's message holds beyond its text: 400 for a part this server does not announce
        (L-5.9-26), so that nothing is lost in silence."""
        offered, out = self.server.messages.offered, {}
        for part in ("display", "rich", "image", "actions"):
            out[part] = value = doc.get(part)
            if value is None:
                continue
            if part not in offered:
                raise bad_request(f"This server takes no {part} in a message (SPEC.md § 5.9).")
            try:
                if part == "display" and value not in parts.DISPLAYS:
                    raise ValueError("display is " + ", ".join(parts.DISPLAYS) + ".")
                if part == "rich":
                    out[part] = parts.read_rich(value, parts.BLOCKS, body)
                if part == "actions":
                    out[part] = parts.read_actions(
                        value, parts.KINDS, lambda p, i: self.names(p, i) and title_id_ok(p, i),
                        lambda p, i: self.names(p, i) and app_id_ok(p, i),
                        lambda p, i: self.names(p, i) and HOMEBREW_ID.match(i))
                if part == "image":
                    out[part] = value.get("sha256") if isinstance(value, dict) else None
                    if not (isinstance(out[part], str) and SHA256.match(out[part])):
                        raise ValueError("image is the sha256 of an image sent before.")
            except ValueError as e:
                raise bad_request(f"{e} (SPEC.md § 5.9)") from None
        return out

    @staticmethod
    def names(platform, value):
        return isinstance(platform, str) and PLATFORM.match(platform) and isinstance(value, str)

    def announce_message(self, users, m=None):
        """The event of a new message `m`, or of what is read or removed alone (SPEC.md § 18.2), with each account's
        own count."""
        messages = self.server.messages
        data = {"schema": 1, **({"id": m["id"], "from": m["from"]} if m else {})}
        if m and m["from"] == "server":
            data["level"] = m.get("level", "info")
        self.server.library.emit("message", data, {"user": m.get("user") if m else None, "unread": {
            u: messages.unread(u) for u in users}, "quiet": {u: messages.unread_quiet(u) for u in users}})

    # Games left for a console (SPEC.md § 23), and the pages a web site links to (§ 24).

    def pickup_shown(self, p):
        """Whether this token may see a pickup: with a rating cap, only one of a game it gets (L-23.3-6)."""
        return not self.cap() or f"{p['platform']}/{p['title_id']}" in self.server.library.titles \
            and not self.title_hidden(p["platform"], p["title_id"])

    def own_pickups(self):
        return [p for p in self.server.pickups.of(self.account["name"]) if self.pickup_shown(p)]

    def pickup_doc(self, p):
        doc = {k: p[k] for k in ("id", "platform", "title_id", "name", "console", "state", "reason", "by", "created",
                                 "updated") if p.get(k)}
        if p["state"] in pickups.OPEN:
            last = datetime.fromisoformat(p["updated"].replace("Z", "+00:00"))
            doc["expires"] = (last + timedelta(days=self.server.pickups.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return doc

    def pickup_console(self, did, record, platform, accept):
        return {"id": did, "device": record.get("device") or "?", "platform": platform, "accept": accept,
                **({"current": True} if did == self.device() else {}),
                **({"last_used": record["last_used"]} if record.get("last_used") else {})}

    def pickup_consoles(self, query):
        platform = self.platform(query)
        docs = [self.pickup_console(*c) for c in self.server.pickups.consoles(self.account["name"])
                if platform in (None, c[2])]
        self.admin_page(docs, query, ("pickup-consoles", self.account["name"], platform), lambda d: (fold(d["device"]), d["id"]))

    def pickup_accept(self, query):
        platform = self.platform(query, required=True)
        accept = self.request_document(self.body()).get("accept")
        if accept not in pickups.ACCEPTS:
            raise bad_request("accept is none, ask or auto.")
        if platform == "web":
            raise bad_request("Nothing is installed on the web.")
        if accept == "auto" and self.cap():
            raise Problem(403, "forbidden", "Forbidden", "A device with a rating cap asks before each game.")
        self.server.pickups.accept(self.device(), platform, accept)
        self.send_doc(200, {"schema": 1, **next(self.pickup_console(*c) for c in
                                                self.server.pickups.consoles(self.account["name"]) if c[0] == self.device())})

    def pickups(self, query):
        platform, name = self.platform(query), self.account["name"]
        if self.method != "POST":
            console, state = query.get("console"), query.get("state")
            if state not in (None, "open", *pickups.STATES):
                raise bad_request("state is open, or a state of SPEC.md § 23.3.")
            wanted = self.device() if console == "current" else console
            docs = [(p["n"], self.pickup_doc(p)) for p in self.own_pickups()
                    if platform in (None, p["platform"]) and wanted in (None, p["console"])
                    and (state in (None, p["state"]) or state == "open" and p["state"] in pickups.OPEN)]
            _, size, cursor = self.listing_args(query, ("name",))
            return self.send_doc(200, self.server.library.page(
                [{"doc": d, "keys": {"name": (-n,)}} for n, d in docs], "name", size, cursor,
                ("pickups", name, wanted, state, platform)))
        doc = self.request_document(self.body())
        client_id, title_ids, consoles, all_ = (doc.get(k) for k in ("client_id", "title_ids", "consoles", "all"))
        platform = doc.get("platform")
        if not (isinstance(client_id, str) and CLIENT_ID.match(client_id)):
            raise bad_request("client_id is 16 to 64 letters, digits, _ or -, drawn at random.")
        if not (isinstance(platform, str) and PLATFORM.match(platform)):
            raise bad_request("platform is the games'.")
        if not (isinstance(title_ids, list) and 0 < len(title_ids) <= pickups.TITLES
                and all(title_id_ok(platform, t) for t in title_ids) and len(set(title_ids)) == len(title_ids)):
            raise bad_request(f"title_ids lists 1 to {pickups.TITLES} games of the platform, each once.")
        if all_ is not None and all_ is not True or (all_ is None) == (consoles is None):
            raise bad_request("Give consoles, or all: true, and not both.")
        if consoles is not None and not (isinstance(consoles, list) and 0 < len(consoles) <= pickups.CONSOLES
                                         and all(isinstance(c, str) and 0 < len(c) <= 512 for c in consoles)
                                         and len(set(consoles)) == len(consoles)):
            raise bad_request(f"consoles lists 1 to {pickups.CONSOLES} ids of consoles, each once.")
        left = self.server.pickups.leave(name, self.device(), client_id, platform, title_ids, consoles,
                                         lambda t: self.title_name(platform, t),
                                         lambda record, t: self.capped(record, platform, t), self.record.get("device"))
        if left is None:
            raise Problem(409, "conflict", "Conflict", "This client_id was sent with another content.")
        items, refused, new = left
        self.send_doc(201 if new else 200, {"schema": 1, "items": [self.pickup_doc(p) for p in items if self.pickup_shown(p)],
                                            "refused": refused})

    def title_name(self, platform, title_id):
        """The library's name of a game, or None when this caller gets none of that id (L-23.2-3)."""
        title = self.server.library.titles.get(f"{platform}/{title_id}")
        return title["name"] if title and not self.title_hidden(platform, title_id) else None

    def capped(self, record, platform, title_id):
        """Whether the rating cap of a device's record hides a game."""
        cap = record.get("rating_cap")
        title = self.server.library.titles.get(f"{platform}/{title_id}") or {}
        return bool(cap) and above_cap(title.get("meta", {}).get("ratings", []), cap)

    def own_pickup(self, pid):
        p = self.server.pickups.find(self.account["name"], pid)
        if p is None or not self.pickup_shown(p):
            raise not_found("No such pickup.")
        return p

    def pickup_state(self, query, pid):
        if self.own_pickup(pid)["console"] != self.device():
            raise Problem(403, "forbidden", "Forbidden", "Only the console it was left for says what became of it.")
        doc = self.request_document(self.body())
        what, p = self.server.pickups.change(pid, doc.get("state"), doc.get("reason"))
        if p is None:
            raise not_found("No such pickup.")
        if what == "bad":
            raise bad_request("state is seen, queued, installed or declined, or failed with a reason of SPEC.md § 23.3.")
        if what == "conflict":
            raise Problem(409, "conflict", "Conflict", f"This one is {p['state']}.")
        self.send_doc(200, {"schema": 1, **self.pickup_doc(p)})

    def pickup_withdraw(self, query, pid):
        self.own_pickup(pid)
        self.server.pickups.withdraw(self.account["name"], pid)
        self.send_head(204, None, {})

    def link_page(self, method, path):
        """/.well-known/lantern-title and lantern-share (server/links.py). A GET answers the same whatever the ids and
        changes nothing (L-24.1-2, L-24.1-5); the rest goes by a POST of this origin (L-24.1-3)."""
        if method not in ("GET", "HEAD", "POST"):
            raise Problem(405, "bad_request", "Method not allowed", None, {"Allow": "GET, HEAD, POST"})
        share = path == links.SHARE
        heading = "Share your list of games" if share else "A game for your consoles"

        def page(status, content, script=None, headers=None):
            self.send_page(status, content, headers, heading=heading, script=script, referrer="same-origin")
        if self.server.maintenance.active():        # SPEC.md § 4.4
            return page(503, "<p>This server is in maintenance; try again later.</p>",
                        headers={"Retry-After": str(self.server.maintenance.document()["retry"])})
        asked = (links.read_share if share else lambda q: links.read_title(q, title_id_ok))(urlsplit(self.path).query)
        if method != "POST":
            return self.link_open(share, asked, page)
        if not self.server.tls and not is_loopback(self.client_address[0]):
            return page(403, "<p>Sign in only over HTTPS.</p>")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if self.headers.get("Origin") != self.origin() or ctype != "application/x-www-form-urlencoded":
            return page(403, "<p>This form did not come from this server's own page. Open the link again.</p>")
        form = parse_qs(self.body().decode("utf-8", "replace"), keep_blank_values=True)
        if "form" in form:
            what = self.server.forms.take(form["form"][-1])
            if what is None:
                return page(410, "<p>This page is too old, or was used already. Open the link again.</p>")
            return self.link_leave(what, form.get("console") or [], page)
        if asked is None or share and asked[1] not in self.server.share_origins:
            return self.link_open(share, asked, page)
        ip, field = self.client_address[0], lambda name: (form.get(name) or [""])[-1]
        wait = self.server.attempts.wait(ip)
        if wait:
            return page(429, "<p>Too many attempts; try again later.</p>", headers={"Retry-After": str(wait)})
        user = self.server.accounts.sign_in(field("name"), field("password"))
        held = user is not None and frozen(user)
        if user is None:
            self.server.attempts.record(ip)
        if user is None or held or "library" not in self.server.accounts.scopes(user):
            return page(403, links.sign_in("Wrong name or password." if user is None else "This account is frozen."
                                           if held else "This account has no games here."))
        return (self.link_share if share else self.link_title)(asked, user, page)

    def link_open(self, share, asked, page):
        if asked is None:
            return page(400, "<p>This link is not one that this server can read.</p>")
        if not share:
            return page(200, links.sign_in())
        origin = html.escape(asked[1])
        if asked[1] not in self.server.share_origins:       # L-24.2-1
            return page(403, f"<p>This server does not share its list with <strong>{origin}</strong>.</p>")
        return page(200, f"<p><strong>{origin}</strong> asks for the list of the games you have here.</p>\n" + links.sign_in())

    def link_title(self, asked, user, page):
        (platform, ids), store = asked, self.server.pickups
        names = [(t, self.title_name(platform, t)) for t in ids]    # signed in here, with no token: no cap
        found = [(t, name) for t, name in names if name is not None]
        if not found:
            return page(200, "<p>This library does not have that game.</p>")
        listed = "".join(f"<li>{html.escape(name)}</li>" for _, name in found)
        store.purge(soon=True)
        consoles = [c for c in store.consoles(user["name"]) if c[2] == platform and c[3] != "none"]
        if not self.server.pickups_offered or "pickups" not in self.server.accounts.scopes(user) or not consoles:
            return page(200, f"<p>This library has:</p><ul>{listed}</ul>"
                             "<p>No console of yours takes a game left here: open the library on your console.</p>")
        boxes = "".join(
            f'<p><label><input type="checkbox" name="console" value="{html.escape(did)}"> {html.escape(r.get("device") or "?")}'
            f'</label>, last seen {html.escape((r.get("last_used") or "never").replace("T", " ").replace(":00Z", " UTC"))}</p>\n' for did, r, _, _ in consoles)
        form = self.server.forms.make(user=user["name"], platform=platform, ids=[t for t, _ in found])
        page(200, f"""<p>Leave this for a console:</p><ul>{listed}</ul>
<form method="post" action="{links.TITLE}">
<input type="hidden" name="form" value="{form}">
{boxes}<p>A console finds it the next time it visits this server.</p>
<p><button data-wait>Leave it</button></p>
</form>""", links.WAIT)

    def link_leave(self, what, consoles, page):
        user = self.server.accounts.get(what["user"])
        if user is None or frozen(user) or not self.server.pickups_offered \
                or not {"library", "pickups"} <= set(self.server.accounts.scopes(user)):
            return page(403, "<p>This account may not leave a game.</p>")
        consoles = list(dict.fromkeys(consoles))
        if not 0 < len(consoles) <= pickups.CONSOLES:
            return page(400, "<p>Choose a console. Open the link again.</p>")
        platform = what["platform"]
        made, refused, _ = self.server.pickups.leave(
            user["name"], None, None, platform, what["ids"], consoles, lambda t: self.title_name(platform, t),
            lambda record, t: self.capped(record, platform, t))
        says = {"title": "the library no longer has it", "console": "that console takes none",
                "rating_cap": "that console's rating cap hides it", "waiting": "it is already waiting there",
                "full": "too many games are waiting"}
        names = {t: self.title_name(platform, t) or t for t in what["ids"]}
        lines = [f"{names[p['title_id']]}: left." for p in made] + \
            [f"{names[x['title_id']]}: not left, {says[x['reason']]}." for x in refused]
        page(200, "<ul>" + "".join(f"<li>{html.escape(line)}</li>" for line in lines) + "</ul>")

    def link_share(self, asked, user, page):
        (platform, origin, state), lib = asked, self.server.library
        with lib.lock:
            added = {}
            for e in lib.apps.values():
                if e["doc"]["platform"] == platform:
                    t = e["doc"]["title_id"]
                    added[t] = max(added.get(t, ""), e["doc"].get("added") or "")
        ids = sorted(added, key=lambda t: (added[t], t), reverse=True)
        doc = {"origin": origin, "message": links.shared(platform, state, ids)}
        page(200, f"""<p>Send to <strong>{html.escape(origin)}</strong> which games you have here for
{html.escape(platform)}: {len(ids)}. It gets their ids, and neither your name nor this server's.</p>
<p><button id="share" type="button" data-wait>Share the list</button></p>
<p id="done" hidden>Sent. You can close this page.</p>
{links.data(doc)}""", links.SEND + links.WAIT)

    def message_page(self, items, query, scope, admin=False):
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": self.message_doc(m, admin), "keys": {"name": (-m["n"],)}} for m in items]
        return self.server.library.page(entries, "name", size, cursor, scope)

    def messages(self, query):
        messages, name = self.server.messages, self.account["name"]
        if self.method != "POST":
            doc = self.message_page(messages.of(name), query, ("messages", name))
            return self.send_doc(200, {**doc, "unread": messages.unread(name), **self.quiet_count(name)})
        # level, expires, author, announcement, device and the parts beyond a text are not the account's to give:
        # ignored (L-5.9-4, L-5.9-11).
        client_id, content = self.message_fields(self.request_document(self.body()))
        m, new = messages.post("account", name, client_id, content, user=name, device=self.record.get("device"))
        if new:
            self.announce_message([name], m)
        self.send_doc(201 if new else 200, {"schema": 1, **self.message_doc(m)})

    def messages_read(self, query):
        doc, name = self.request_document(self.body()), self.account["name"]
        up_to, seen = doc.get("up_to"), doc.get("seen")
        if not (isinstance(up_to, str) or up_to is None and seen is not None):
            raise bad_request("up_to is the id of the last message read.")
        if seen is not None and not (isinstance(seen, list) and 0 < len(seen) <= SEEN_AT_ONCE
                                     and all(isinstance(i, str) for i in seen)):
            raise bad_request(f"seen lists 1 to {SEEN_AT_ONCE} ids of messages.")
        if up_to is not None and self.server.messages.mark_read(name, up_to):
            self.announce_message([name])
        if seen is not None:
            self.server.messages.saw(name, set(seen))
        self.send_head(204, None, {})

    def message_answer(self, query, mid):
        choice = self.request_document(self.body()).get("choice")
        if self.server.messages.answer(self.account["name"], mid, choice):
            self.announce_message([self.account["name"]])       # `chosen` changed for its other devices
        self.send_head(204, None, {})

    def message_image(self, query, sha):
        """A message's image, for an account that sees one with it and for an admin (L-5.9-37). It is no view, and
        nothing is kept of its reading (L-5.9-39)."""
        admin = self.may("admin")
        if not admin:
            self.allow(self.account, "messages")
        image = self.server.messages.image_for(sha, None if admin else self.account["name"])
        if image is None:
            raise not_found("No such image.")
        self.send_file(self.server.messages.folder / sha, image["size"], sha, image["type"],
                       {"Cache-Control": "private, " + IMAGE_CACHE})

    def admin_message_image(self, query, sha):
        if "image" not in self.server.messages.offered or not SHA256.match(sha):
            raise not_found("No such route on this server." if SHA256.match(sha) else "Not a SHA-256.")
        self.server.messages.keep_image(sha, self.body(parts.IMAGE_SIZE))
        self.send_head(204, None, {})

    def admin_message_recipients(self, query, mid):
        accounts = self.server.accounts
        self.admin_page(self.server.messages.recipients(mid, lambda u: accounts.get(u) is not None), query,
                        ("admin-message-recipients", mid), lambda d: (d["user"],))

    def message_delete(self, query, mid):
        self.server.messages.remove(self.account["name"], mid)
        self.announce_message([self.account["name"]])
        self.send_head(204, None, {})

    def admin_messages(self, query):
        messages, accounts = self.server.messages, self.server.accounts
        if self.method != "POST":
            user = query.get("user")
            return self.send_doc(200, self.message_page(messages.every(user), query, ("admin-messages", user), admin=True))
        doc = self.request_document(self.body())
        client_id, content = self.message_fields(doc)
        user, everyone, level, expires = doc.get("user"), doc.get("everyone"), doc.get("level", "info"), doc.get("expires")
        if everyone not in (None, True) or (user is None) != (everyone is True):
            raise bad_request("Give user, an account's name, or everyone: true, and not both (SPEC.md § 5.9).")
        if user is not None and (not isinstance(user, str) or accounts.get(user) is None):
            raise bad_request(f"No account named {str(user)[:64]}.")
        if everyone and content["reply_to"] is not None:
            raise bad_request("An announcement answers no one: no reply_to with everyone (SPEC.md § 5.9).")
        if level not in messages.levels:
            raise bad_request("level is one of " + ", ".join(messages.levels) + ".")
        if "targeted" in doc or "targets" in doc:
            raise bad_request("A message says that telemetry chose it when this server chose by it (SPEC.md § 5.9).")
        if expires is not None:
            try:
                when = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
                if when.tzinfo is None or when <= datetime.now(timezone.utc):
                    raise ValueError
            except ValueError:
                raise bad_request("expires is an RFC 3339 time in the future.") from None
            expires = when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        author = doc.get("author")
        if author is not None and not (isinstance(author, str) and author.strip() and plain(author) == author.strip() and "\n" not in author):
            raise bad_request("author is the name to sign with, 512 bytes at most, without control characters.")
        author = author and author.strip()
        content.update(level=level, expires=expires, author=author, **self.parts_fields(doc, content["body"]))
        if content["display"] in parts.ENDED and expires is None:
            raise bad_request("A banner or a poster needs expires (SPEC.md § 5.9).")
        if level == "quiet" and content["display"] not in (None, "list"):
            raise bad_request("A quiet message stays in the list (SPEC.md § 5.9).")
        m, new = messages.post("server", self.account["name"], client_id, content, user=user,
                               to=accounts.names() if everyone else None)
        if new:
            self.announce_message(m["to"] if everyone else [user], m)
        self.send_doc(201 if new else 200, {"schema": 1, **self.message_doc(m, admin=True)})

    @staticmethod
    def device_doc(did, record):
        doc = {"id": did, "user": record["user"], "device": record.get("device") or "?",
               "scopes": [x for x in record.get("scopes", []) if x in SCOPES],
               "created": record.get("created") or now_utc(), "bound": bool(record.get("key"))}
        if record.get("key"):
            doc["key"] = signatures.short_fingerprint(base64.b64decode(record["key"]))
        for k in ("expires", "invitation", "rating_cap", "app", "last_used"):
            if record.get(k):
                doc[k] = record[k]
        return doc

    def admin_devices(self, query):
        user = query.get("user")
        docs = [self.device_doc(did, r) for did, r in self.server.tokens.devices()
                if user is None or r.get("user") == user]
        self.admin_page(docs, query, ("admin-devices", user), lambda d: (d["user"], d["created"], d["id"]))

    def admin_device(self, query, did):
        if not self.revoke(did):
            raise not_found("No such device.")
        self.send_head(204, None, {})

    def admin_pairings(self, query):
        docs = []
        for e in self.server.pairing.waiting():
            doc = {"id": e["id"], "code": Pairing.shown(e["code"]), "device": e["device"], "scopes": e["scopes"],
                   "created": e["created"], "expires": e["expires"]}
            if e.get("key"):
                doc["key"] = signatures.short_fingerprint(e["key"])
            if e.get("app"):
                doc["app"] = e["app"]
            if e.get("agreed"):
                doc["agreed"] = e["agreed"]
            if e.get("agreed_services"):
                doc["agreed_services"] = e["agreed_services"]
            docs.append(doc)
        self.admin_page(docs, query, ("admin-pairings",), lambda d: (d["created"], d["id"]))

    def cap_field(self, value):
        if value is None:
            return None
        problem = rating_cap_problem(value)
        if problem:
            raise bad_request(problem + " (SPEC.md § 5.6).")
        return dict(value)

    def admin_pairing(self, query, rid):
        doc = self.request_document(self.body())
        pairing = self.server.pairing
        entry = pairing.by_id(rid)
        if entry is None:
            raise not_found("No such pairing waiting: approved, refused or expired.")
        decision = doc.get("decision")
        if decision == "refuse":
            pairing.refuse(entry)
            return self.send_head(204, None, {})
        if decision != "approve":
            raise bad_request("decision is approve or refuse.")
        name = doc.get("user", self.account["name"])
        user = self.server.accounts.get(name)
        if user is None:
            raise bad_request(f"No account named {str(name)[:64]}.")
        scopes = None if doc.get("scopes") is None else self.scopes_field(doc["scopes"])
        pairing.approve(entry, name, scopes, self.cap_field(doc.get("rating_cap")))
        self.send_head(204, None, {})

    def admin_requests(self, query):
        """Every account's requests (SPEC.md § 11, § 5.7), newest first, filtered by status, user and platform."""
        status, user, platform = query.get("status"), query.get("user"), self.platform(query)
        if status is not None and status not in ("open", "done", "declined"):
            raise bad_request("status is open, done or declined.")
        with self.server.library.lock:
            docs = [{**{k: r[k] for k in self.PUBLIC_REQUEST if k in r}, "user": r.get("user")}
                    for r in self.server.library.requests() if isinstance(r, dict)
                    and (status is None or r.get("status") == status) and (user is None or r.get("user") == user)
                    and (platform is None or r.get("platform") == platform)]
        _, size, cursor = self.listing_args(query, ("name",))
        entries = [{"doc": d, "keys": {"name": (tuple(-ord(c) for c in d.get("created", "")), d["id"])}} for d in docs]
        self.send_doc(200, self.server.library.page(entries, "name", size, cursor,
                                                    ("admin-requests", status, user, platform)))

    def admin_request(self, query, rid):
        doc = self.request_document(self.body())
        decision, reason = doc.get("decision"), doc.get("reason")
        if decision not in REQUEST_DECISIONS:
            raise bad_request("decision is decline or done.")
        if reason is not None and (decision != "decline" or not isinstance(reason, str) or not reason.strip()
                                   or len(reason.encode()) > REASON_LIMIT):
            raise bad_request(f"reason goes with decline only: a text of {REASON_LIMIT} bytes at most.")
        entry = self.server.library.decide(rid, decision, plain(reason, REASON_LIMIT) if reason else None)
        self.send_doc(200, {"schema": 1, **{k: entry[k] for k in self.PUBLIC_REQUEST if k in entry},
                            "user": entry.get("user")})

    def invitation_doc(self, iid, inv):
        query = f"invitation={Pairing.shown(inv['code'])}"
        if self.server.spki:
            query += f"&spki={self.server.spki}"
        doc = {"id": iid, "code": Pairing.shown(inv["code"]), "link": f"{self.origin()}/pair?{query}"}
        doc.update({k: inv[k] for k in ("user", "scopes", "expires", "devices", "used", "rating_cap", "note", "created")
                    if k in inv})
        return doc

    def admin_invitations(self, query):
        invitations = self.server.invitations
        if self.method != "POST":
            docs = [self.invitation_doc(i, v) for i, v in invitations.listed()]
            return self.admin_page(docs, query, ("admin-invitations",), lambda d: (d["created"], d["id"]))
        doc = self.request_document(self.body())
        user = self.server.accounts.get(doc.get("user"))
        if user is None:
            raise bad_request("user is the account the devices join, which exists.")
        scopes = self.scopes_field(doc.get("scopes"))
        if not scopes or any(x not in self.server.accounts.scopes(user) for x in scopes):
            raise bad_request("scopes are some of the account's own (SPEC.md § 5.5).")
        try:
            expires = datetime.fromisoformat(str(doc.get("expires")).replace("Z", "+00:00"))
            if expires.tzinfo is None:
                raise ValueError
        except ValueError:
            raise bad_request("expires is an RFC 3339 time.") from None
        now = datetime.now(timezone.utc)
        if not now < expires <= now + timedelta(days=INVITATION_DAYS):
            raise bad_request(f"expires is in the next {INVITATION_DAYS} days (SPEC.md § 5.5).")
        devices = doc.get("devices")
        if not (is_int(devices) and 1 <= devices <= 100):
            raise bad_request("devices is how many devices may redeem it, 1 to 100.")
        note = doc.get("note")
        if note is not None and not (isinstance(note, str) and plain(note, 120) == note and len(note.encode()) <= 120):
            raise bad_request("note: 120 bytes at most, without control characters.")
        iid, inv = invitations.create(user["name"], scopes, expires.astimezone(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"), devices, self.cap_field(doc.get("rating_cap")), note)
        self.send_doc(201, {"schema": 1, **self.invitation_doc(iid, inv)})

    def admin_invitation(self, query, iid):
        if not self.server.invitations.revoke(iid):
            raise not_found("No such invitation.")
        self.send_head(204, None, {})

    # Companions (SPEC.md § 26).

    def companions_list(self, query):
        self.send_doc(200, {"schema": 1, "items": self.server.companions.listed(self.account["name"], self.client_address[0])})

    def companion_invitation(self, query, uid):
        named = {c["uid"] for c in self.server.companions.listed(self.account["name"], self.client_address[0])}
        companion = next((c for c in self.server.companions.of(self.account["name"]) if c["uid"] == uid and uid in named), None)
        if companion is None:
            raise not_found("No such companion.")
        wait = self.server.companion_limiter.hit(self.device())
        if wait:
            raise slow_down(wait, f"At most {companions.PER_HOUR} invitations an hour for a device.")
        try:
            made = self.server.companions.invite(companion, self.account["name"],
                                                 companions.may_open(self.account["scopes"], self.account.get("rating_cap")))
        except companions.Unavailable as e:
            log(f"{companion['name']}: no invitation: {e}")
            raise Problem(503, "unavailable", "Unavailable", "This companion gives no invitation for now.",
                          {"Retry-After": str(companions.RETRY)}) from None
        self.send_doc(201, {"schema": 1, "uid": uid, **made}, {"Cache-Control": "no-store"})

    # Pairing (SPEC.md § 5.2).

    def origin(self):
        host = self.headers.get("Host") or ""
        if not re.fullmatch(r"[A-Za-z0-9.\-]+(:\d+)?|\[[0-9A-Fa-f:.]+\](:\d+)?", host):
            host = f"{self.server.server_address[0]}:{self.server.server_address[1]}"
        return f"{'https' if self.server.tls else 'http'}://{host}"

    def pair_start(self, query):
        doc = self.request_document(self.body())
        device, scopes = device_name(doc.get("device")), doc.get("scopes")
        if not (isinstance(scopes, list) and all(isinstance(x, str) for x in scopes)):
            raise bad_request("scopes is a list of scopes.")
        known = [x for x in SCOPES if x in scopes]     # the ones this server knows, without repeats (L-5.2-16)
        if not known:
            raise bad_request("scopes names none of " + ", ".join(SCOPES) + ".")
        key, app = self.device_key(doc.get("key")), client_app(doc.get("app"))
        if key is None and self.server.bound_only:
            raise Problem(400, "key_required", "Device key required", "This server binds every token to a device "
                          "key: send one (key: {alg: ed25519, public_key}, SPEC.md § 5.4).")
        ip = self.client_address[0]
        wait = self.server.pair_limiter.hit(ip)
        if wait:
            raise slow_down(wait, "Too many pairing requests from this address.")
        agreed, required = doc.get("agreed"), self.server.telemetry.required
        if agreed is not None and not (isinstance(agreed, list) and all(isinstance(x, str) for x in agreed)):
            raise bad_request("agreed is a list of sections and uses.")
        if telemetry.lacking(required, agreed):         # before an invitation is spent (L-5.10-73)
            raise self.agreement_required("This server only pairs a device whose user agreed to what it requires.")
        agreed = [c for c in required if c in (agreed or [])] or None
        agreed_services, required = doc.get("agreed_services"), self.server.services_required
        if agreed_services is not None and not (isinstance(agreed_services, list)
                                                and all(isinstance(x, str) for x in agreed_services)):
            raise bad_request("agreed_services is a list of services.")
        if telemetry.services_lacking(required, known, agreed_services):     # before an invitation is spent too
            raise self.agreement_required("This server only pairs a device whose user agreed to the services it "
                                          "requires.")
        agreed_services = [s for s in required if s in (agreed_services or [])] or None
        invitation = None
        if doc.get("invitation") is not None:
            wait = self.server.attempts.wait(ip)
            if wait:
                raise slow_down(wait, "Too many attempts at invitations from this address.")
            invitation = self.server.invitations.redeem(doc["invitation"] if isinstance(doc["invitation"], str) else "")
            if invitation is None:
                self.server.attempts.record(ip)
                raise Problem(410, "gone", "Invitation gone", "This invitation is unknown, expired, revoked or used "
                              "up (SPEC.md § 5.5).")
        pairing = self.server.pairing
        entry = pairing.start(device, known, key, waiting=invitation is None, app=app, agreed=agreed,
                              agreed_services=agreed_services)
        if invitation is not None:      # approved at once, as the invitation says (SPEC.md § 5.5)
            iid, inv = invitation
            pairing.approve(entry, inv["user"], inv["scopes"], inv.get("rating_cap"), iid)
        code = Pairing.shown(entry["code"])
        verify = self.origin() + "/pair"
        self.send_doc(200, {"schema": 1, "code": code, "verify": verify, "verify_complete": f"{verify}?code={code}",
                            "poll": f"{BASE}/v1/pairing/{entry['pid']}", "interval": entry["interval"],
                            "expires": int(pairing.expires)}, {"Cache-Control": "no-store"})

    def agreement_required(self, detail):
        return Problem(403, "agreement_required", "Agreement required", detail + " An app that does not ask for it "
                       "is older than this server: update it (SPEC.md § 5.10, § 5.12).", more={"asks": self.server.asks()})

    def hold(self, family, name):
        """Raises the 403 of a device that no longer meets what the server requires (L-5.10-75), for every route
        but the handshake, the account's and telemetry's: there its user sees, agrees again, erases or signs out."""
        if self.record is None or name in ("handshake", "server_icon") or \
                family in ("pairing", "account", "account.read", "telemetry"):
            return
        paired = datetime.fromisoformat(self.record["created"].replace("Z", "+00:00"))
        if self.server.telemetry.holds(self.record["user"], self.device(), paired, "account" in self.record["scopes"]):
            raise self.agreement_required("This device no longer shares what this server requires.")

    @staticmethod
    def device_key(value):
        """A device's public key from a pairing request (SPEC.md § 5.4): its 32 bytes, None without one; 400
        when it is not an Ed25519 key."""
        if value is None:
            return None
        ok = isinstance(value, dict) and value.get("alg") == "ed25519" \
            and re.fullmatch(r"[A-Za-z0-9+/]{43}=", str(value.get("public_key", "")))
        public = base64.b64decode(value["public_key"]) if ok else b""
        point = ed25519.decode(public) if ok else None
        # A point of small order ([8]P is the identity) is no key: forgeries would verify for it (SPEC.md § 5.4).
        if point is None or ed25519.small_order(point):
            raise bad_request("key is {alg: ed25519, public_key: the 32 bytes of an Ed25519 key, base64}.")
        return public

    def pair_poll(self, query, pid):
        entry = self.server.pairing.peek(pid)
        if entry is not None and entry.get("key"):     # a pairing with a key polls signed by it (SPEC.md § 5.4)
            self.verify(entry["key"], False)
        doc = self.server.pairing.poll(pid)
        self.send_doc(200 if "token" in doc else 202, doc, {"Cache-Control": "no-store"})

    def pair_page(self, method, query=None):
        """/pair: where a user signs in, enters the console's code and approves it.
        A password is typed here only, never on the console (SPEC.md § 5.2).
        ?code= fills the code in (verify_complete, a QR code: § 5.2): it approves nothing by itself.
        ?invitation= is an invitation's link (§ 5.5), for an app to open, not a browser."""
        if not self.server.accounts.pairing:
            raise not_found("This server does not pair.")
        if method not in ("GET", "HEAD", "POST"):
            raise Problem(405, "bad_request", "Method not allowed", None, {"Allow": "GET, HEAD, POST"})
        query = query or {}
        if method != "POST":
            if query.get("invitation"):
                return self.send_page(200, "<p>This is an invitation to pair a device with this server. Open this "
                                           "link in your Lantern app, on the device to pair, or type its code "
                                           "there.</p>")
            code = re.sub(r"[^2-9A-HJ-NP-Za-hj-np-z-]", "", query.get("code") or "")[:40].upper()
            return self.send_page(200, self.pair_form(code=code))
        if not self.server.tls and not is_loopback(self.client_address[0]):
            return self.send_page(403, "<p>Sign in only over HTTPS.</p>")
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/x-www-form-urlencoded":
            return self.send_page(400, self.pair_form("The form was not sent as a form."))
        body = self.body()
        form = {k: v[-1] for k, v in parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True).items()}
        pairing = self.server.pairing
        if "nonce" in form:
            entry = pairing.by_nonce(form["nonce"])
            if entry is None:
                return self.send_page(410, self.pair_form("This pairing expired; ask the console for a new code."))
            if form.get("decision") == "approve":
                cap = None
                if (form.get("cap") or "").isdigit():
                    cap = {"age": int(form["cap"])}
                    if form.get("unrated") == "hide":
                        cap["unrated"] = "hide"
                    if rating_cap_problem(cap):
                        return self.send_page(400, self.pair_form("That is not a rating cap."))
                pairing.approve(entry, entry["user"], rating_cap=cap)
                return self.send_page(200, f"<p>{html.escape(entry['device'])} is paired. "
                                           "The console finishes on its own.</p>")
            pairing.refuse(entry)
            return self.send_page(200, f"<p>{html.escape(entry['device'])} was refused.</p>")
        ip = self.client_address[0]
        wait = self.server.attempts.wait(ip)
        if wait:
            return self.send_page(429, self.pair_form("Too many attempts; try again later."),
                                  {"Retry-After": str(wait)})
        user = self.server.accounts.sign_in(form.get("name", ""), form.get("password", ""))
        if user is None:
            self.server.attempts.record(ip)
            return self.send_page(403, self.pair_form("Wrong name or password."))
        if frozen(user):
            return self.send_page(403, self.pair_form("This account is frozen."))
        entry = pairing.by_code(form.get("code", ""))
        if entry is None:
            self.server.attempts.record(ip)
            return self.send_page(400, self.pair_form("No such code, or it expired."))
        nonce = pairing.prepare(entry, user)
        scopes = ", ".join(pairing.grant(entry, user)) or "none"
        key = (f"<p>The device's own key: <code>{signatures.short_fingerprint(entry['key'])}</code> "
               "(its token will be bound to it).</p>") if entry.get("key") else \
            "<p>The device sent no key: its token works for whoever holds it.</p>"
        app = "<p>It says it is {name} {version}.</p>".format(
            **{k: html.escape(v) for k, v in entry["app"].items()}) if entry.get("app") else ""
        ages = "".join(f'<option value="{a}">{a}</option>' for a in (3, 7, 12, 16, 18))
        if entry.get("agreed_services"):
            app += ("<p>Its user agreed to the services this server requires: "
                    f"{html.escape(', '.join(entry['agreed_services']))}.</p>")
        if entry.get("agreed"):
            app += f"<p>Its user agreed to share what this server requires: {html.escape(', '.join(entry['agreed']))}.</p>"
        return self.send_page(200, f"""<p>Pair <strong>{html.escape(entry['device'])}</strong> with
<strong>{html.escape(user['name'])}</strong>'s account, for: {html.escape(scopes)}?</p>
{app}
{self.fingerprint()}
{key}
<form method="post" action="/pair">
<input type="hidden" name="nonce" value="{html.escape(nonce)}">
<p><label>Rating cap <select name="cap"><option value="">None</option>{ages}</select></label>
<label><input type="checkbox" name="unrated" value="hide"> and hide what has no rating</label></p>
<button name="decision" value="approve">Approve</button> <button name="decision" value="refuse">Refuse</button>
</form>""")

    def fingerprint(self):
        if not self.server.spki:
            return "<p>Plain HTTP: the server has no key to compare. Compare the device's own key.</p>"
        return (f"<p>This server's key: <code>{short_fingerprint(self.server.spki)}</code>. "
                "The console shows the same next to its code: approve only if they match.</p>")

    def pair_form(self, error=None, code=""):
        note = f'<p class="error">{html.escape(error)}</p>' if error else ""
        value = f' value="{html.escape(code)}"' if code else ""
        return f"""{note}<p>Sign in, then enter the code your console shows.</p>
{self.fingerprint()}
<form method="post" action="/pair">
<p><label>Name <input name="name" autocomplete="username" required></label></p>
<p><label>Password <input name="password" type="password" autocomplete="current-password" required></label></p>
<p><label>Code <input name="code" autocomplete="off" autocapitalize="characters" required{value}></label></p>
<p><button>Continue</button></p>
</form>"""

    def send_page(self, status, content, headers=None, heading="Pair a device", script=None, referrer="no-referrer"):
        """`script`: the page's own, which alone runs there."""
        title = html.escape(self.server.name)
        nonce = secrets.token_urlsafe(16)
        content += f'\n<script nonce="{nonce}">{script}</script>' if script else ""
        body = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="{referrer}"><title>{heading} · {title}</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:2rem auto;padding:0 1rem}}
code{{font-size:1.1em}}.error{{color:#b00020}}input{{font:inherit}}</style></head>
<body><h1>{heading}</h1><p>{title}</p>
{content}
</body></html>
""".encode()
        self.send_head(status, len(body), {
            **(headers or {}), "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                       "frame-ancestors 'none'; base-uri 'none'"
                                       + (f"; script-src 'nonce-{nonce}'" if script else ""),
            "X-Frame-Options": "DENY", "Referrer-Policy": referrer})
        if not self.head:
            self.wfile.write(body)

    # Files (SPEC.md § 6.6): packages, homebrew, save backups and cheat sets alike.

    def file(self, query, fid):
        lib = self.server.library
        with lib.lock:
            entry = lib.files.get(fid)
        owner = (entry or {}).get("owner", ())
        if entry is None or (owner[:1] == ("app",) and self.title_hidden(*owner[1:])) \
                or (owner[:1] == ("homebrew",) and self.homebrew_hidden(
                    (lib.homebrew.get(owner[1:]) or {}).get("doc", {}))):
            raise not_found("No such file; read the app again.")
        waits = not self.head and owner[:1] in (("app",), ("homebrew",)) and self.may("queue")
        self.in_turn = False
        slow = waits and not self.take_turn()
        if not self.head and owner[:1] in (("app",), ("homebrew",)):
            self.note_activity("download", owner[1], **{"title_id" if owner[0] == "app" else "homebrew": owner[2]})
        try:
            self.send_file(entry["path"], entry["size"], entry["sha256"], "application/octet-stream", slow=slow)
        finally:
            if self.in_turn:
                self.server.line.sent(self.stream_key())

    # The line for files (SPEC.md § 25).

    def take_turn(self):
        """Raises `queued` when it is not this device's turn; False for one that did not say that it can wait, which gets
        its bytes slowly meanwhile (L-25.1-5)."""
        doc = self.server.line.ask(self.stream_key(), self.account.get("name"))
        self.in_turn = doc is None
        if self.in_turn or (self.headers.get("Lantern-Queue") or "").strip() != "?1":
            return self.in_turn
        raise Problem(503, "queued", "Waiting for its turn", "Others are served first; it begins by itself.",
                      {"Retry-After": str(doc["retry"]), "Lantern-Pace": "busy", "Cache-Control": "no-store"}, {"queue": doc})

    def slowly(self, size):
        """Whether the bytes are still to be slowed, after the time that `size` of them take."""
        time.sleep(size / QUEUE_SLOW)
        self.in_turn = self.server.line.ask(self.stream_key(), self.account.get("name")) is None
        return not self.in_turn

    def queue(self, query):
        key = self.stream_key()
        if self.method == "DELETE":
            self.server.line.leave(key)
            return self.send_head(204, None, {"Cache-Control": "no-store"})
        self.send_doc(200, {"schema": 1, **self.server.line.look(key, self.account.get("name"))}, {"Cache-Control": "no-store"})

    def queue_pass(self, query):
        key, name = self.stream_key(), self.account.get("name")
        if not self.server.line.use_pass(key, name):
            raise Problem(409, "conflict", "Conflict", "This device waits for nothing, or no pass is left.")
        self.send_doc(200, {"schema": 1, **self.server.line.look(key, name)}, {"Cache-Control": "no-store"})

    def send_file(self, path, size, sha256, ctype, extra=None, slow=False):
        etag = f'"{sha256[:32]}"'
        start, end = 0, size - 1
        status = 200
        rng = self.headers.get("Range")
        if_range = self.headers.get("If-Range")
        if rng and (if_range is None or if_range == etag):
            parsed = parse_range(rng, size)
            if parsed == "unsatisfiable":
                raise Problem(416, "bad_request", "Range not satisfiable", f"The file is {size} bytes.",
                              {"Content-Range": f"bytes */{size}"})
            if parsed:
                start, end = parsed
                status = 206
        headers = {"Content-Type": ctype, "Accept-Ranges": "bytes", "ETag": etag,
                   "Repr-Digest": f"sha-256=:{base64.b64encode(bytes.fromhex(sha256)).decode()}:", **(extra or {})}
        account = self.account.get("name") if self.authenticated else None
        pace = None if self.head else "busy" if slow else self.pace(account)
        if pace:
            headers["Lantern-Pace"] = pace
        if status == 206:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        length = end - start + 1 if size else 0
        self.send_head(status, length, headers, encodings=False)
        if self.head or not length:
            return
        with Path(path).open("rb") as f:
            f.seek(start)
            while length > 0:
                chunk = f.read(min(CHUNK, length, self.server.rates.step(account), QUEUE_SLOW // 4 if slow else CHUNK))
                if not chunk:  # the file shrank under us: cut the connection rather than lie
                    self.close_connection = True
                    return
                self.server.rates.take(len(chunk), account)
                self.wfile.write(chunk)
                length -= len(chunk)
                slow = slow and length > 0 and self.slowly(len(chunk))

    def pace(self, account):
        """What this server says of itself when it is what slows the bytes (SPEC.md § 6.7), None for nothing."""
        return self.server.rates.pace(account)

    # Responses.

    def send_head(self, status, length, headers, encodings=True):
        """`encodings`: whether the response may vary on Accept-Encoding (JSON); a file never does."""
        self.began = True
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        if isinstance(self.connection, ssl.SSLSocket):    # SPEC.md § 2 (L-2-11); a browser ignores it for an IP address
            self.send_header("Strict-Transport-Security", f"max-age={HSTS_AGE}")
        if length is not None:
            self.send_header("Content-Length", str(length))
        cors = getattr(self, "cors", None)
        if cors is not None:    # SPEC.md § 2.5: on every answer to an origin the server allows, errors included
            self.send_header("Access-Control-Allow-Origin", cors)
            if status != 204 or self.method != "OPTIONS":
                self.send_header("Access-Control-Expose-Headers", ", ".join(CORS_EXPOSED))
        varies = self.server.cors_origins and "*" not in self.server.cors_origins
        self.send_header("Vary", "Authorization, Lantern-Platform, Accept-Language"
                         + (", Accept-Encoding" if encodings else "") + (", Origin" if varies else ""))
        if "Cache-Control" not in headers:
            self.send_header("Cache-Control", "private" if self.authenticated else "no-cache")
        self.end_headers()

    def coding(self):
        return accepted_coding(self.headers.get("Accept-Encoding"))

    def send_doc(self, status, doc, headers=None, problem=False):
        kept, self.kept_bytes = getattr(self, "kept_bytes", None), None
        if kept is not None and json.loads(kept) == doc:
            body = kept     # the document's bytes as kept: a chunk index's (SPEC.md § 22.1)
        else:
            body = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
        headers = dict(headers or {})
        headers["Content-Type"] = "application/problem+json" if problem else "application/json"
        spoken = {doc.get("language")} | {i.get("language") for k in ("items", "titles") for i in doc.get(k, ())
                                          if isinstance(i, dict)}
        spoken = sorted(x for x in spoken if isinstance(x, str))
        if spoken:
            headers["Content-Language"] = ", ".join(spoken)
        coding = self.coding() if len(body) > 64 else None
        tag = hashlib.sha256(body).hexdigest()[:32]
        if coding:
            body = zstd.compress(body) if coding == "zstd" else gzip.compress(body, mtime=0)
            headers["Content-Encoding"] = coding
            tag += "-" + coding         # each representation its own ETag (SPEC.md § 2.1)
        if status == 200 and self.method in ("GET", "HEAD"):
            etag = f'"{tag}"'
            headers["ETag"] = etag
            wanted = [t.strip().removeprefix("W/") for t in (self.headers.get("If-None-Match") or "").split(",")]
            if etag in wanted or "*" in wanted:     # weak comparison (RFC 9110 § 13.1.2; SPEC.md § 14)
                self.send_head(304, 0, {"ETag": etag})
                return
        self.send_head(status, len(body), headers)
        if not self.head:
            self.wfile.write(body)


def read_query(text):
    """A request's query (SPEC.md § 2.4): {name: value}, a parameter with an empty value left out as absent; 400
    for one given twice."""
    try:
        pairs = parse_qs(text, keep_blank_values=True, strict_parsing=False, max_num_fields=256)
    except ValueError:
        raise bad_request("A query of 256 parameters at most.") from None
    twice = sorted(k for k, v in pairs.items() if len(v) > 1)
    if twice:
        raise bad_request(f"{twice[0][:40]!r} is given twice: each parameter once (SPEC.md § 2.4).")
    return {k: v[0] for k, v in pairs.items() if v[0] != ""}


def search(query):
    """A listing's q (SPEC.md § 6.2, § 8.5): 256 bytes at most, else 400."""
    q = query.get("q")
    if q is not None and len(q.encode()) > Q_LIMIT:
        raise bad_request(f"q is {Q_LIMIT} bytes at most (SPEC.md § 6.2).")
    return q


INT_LIMIT = (1 << 53) - 1       # I-JSON's integers (RFC 7493 § 2.2; SPEC.md § 2.3)


def no_duplicates(pairs):
    names = [k for k, _ in pairs]
    if len(set(names)) != len(names):
        raise ValueError("a member name twice")
    return dict(pairs)


def i_json_problem(doc):
    """Why `doc` is not I-JSON (SPEC.md § 2.3): an integer out of range or an unpaired surrogate; None when it
    is."""
    stack = [doc]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            stack += list(x.keys()) + list(x.values())
        elif isinstance(x, list):
            stack += x
        elif isinstance(x, int) and not isinstance(x, bool) and not -INT_LIMIT <= x <= INT_LIMIT:
            return "an integer beyond 2^53 - 1"
        elif isinstance(x, float) and not math.isfinite(x):
            return "a number JSON does not have"
        elif isinstance(x, str) and any(0xD800 <= ord(c) <= 0xDFFF for c in x):
            return "an unpaired surrogate"
    return None


def read_document(body, content_type):
    """A client's JSON document (SPEC.md § 3.2, § 13): 400 when it is not an object of JSON with an integer
    schema, or nests too deep; 422 for a schema this server cannot read. It never fails otherwise, whatever
    the bytes."""
    if (content_type or "").split(";")[0].strip().lower() != "application/json":
        raise bad_request("The body is application/json.")
    if nesting(body) > DEPTH_LIMIT:
        raise bad_request(f"The body nests deeper than {DEPTH_LIMIT} (SPEC.md § 13).")
    try:
        doc = json.loads(body.decode("utf-8"), object_pairs_hook=no_duplicates)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise bad_request("The body is not I-JSON: UTF-8 without a byte order mark, each member name once in "
                          "an object (SPEC.md § 2.3).") from None
    why = i_json_problem(doc)
    if why:
        raise bad_request(f"The body is not I-JSON: {why} (SPEC.md § 2.3).")
    if too_deep(doc):
        raise bad_request(f"The body nests deeper than {DEPTH_LIMIT} (SPEC.md § 13).")
    if not isinstance(doc, dict) or not isinstance(doc.get("schema"), int) or isinstance(doc["schema"], bool) \
            or doc["schema"] < 1:
        raise bad_request("The body is an object with an integer schema.")
    if doc["schema"] > 1:
        raise Problem(422, "unsupported_schema", "Unsupported schema",
                      f"This server reads schema 1 here, not {doc['schema']}.")
    return doc


def accepted_coding(header):
    """The Content-Encoding to send JSON with (SPEC.md § 2.1): zstd where Python has it, else gzip, as an
    Accept-Encoding allows; None for none."""
    accepted = {}
    for part in (header or "").split(","):
        name, _, params = part.strip().lower().partition(";")
        m = re.search(r"q\s*=\s*([0-9.]+)", params)
        try:
            accepted[name.strip()] = float(m.group(1)) if m else 1.0
        except ValueError:
            accepted[name.strip()] = 0.0
    for coding in ("zstd", "gzip"):
        if coding == "zstd" and zstd is None:
            continue
        q = accepted[coding] if coding in accepted else accepted.get("*", 0.0)
        if q > 0:
            return coding
    return None


def nesting(body):
    """The deepest nesting of brackets in a JSON body, outside its strings: read before parsing it, so that a
    document nested too deep is refused rather than parsed (SPEC.md § 13)."""
    depth = deepest = 0
    in_string = escaped = False
    for byte in body:
        if in_string:
            if escaped:
                escaped = False
            elif byte == 0x5C:
                escaped = True
            elif byte == 0x22:
                in_string = False
        elif byte == 0x22:
            in_string = True
        elif byte in (0x5B, 0x7B):
            depth += 1
            deepest = max(deepest, depth)
        elif byte in (0x5D, 0x7D):
            depth -= 1
    return deepest


def too_deep(doc, depth=1):
    if depth > DEPTH_LIMIT:
        return True
    if isinstance(doc, dict):
        return any(too_deep(v, depth + 1) for v in doc.values())
    if isinstance(doc, list):
        return any(too_deep(v, depth + 1) for v in doc)
    return False


def parse_range(header, size):
    """(start, end) of a single byte range, "unsatisfiable", or None to ignore it (RFC 9110 § 14)."""
    unit, equals, spec = header.partition("=")
    first, dash, last = spec.partition("-")
    first, last = first.strip(), last.strip()
    if (unit.strip() != "bytes" or not equals or not dash or len(first) > 1000 or len(last) > 1000
            or not (first.isascii() and last.isascii() and (first or last))
            or not (first == "" or first.isdigit()) or not (last == "" or last.isdigit())):
        return None  # another unit, several ranges or nonsense: the whole file
    if first == "":
        n = int(last)
        return (max(0, size - n), size - 1) if n and size else "unsatisfiable"
    start = int(first)
    end = int(last) if last else size - 1
    if last and end < start:
        return None  # invalid: ignored
    if start >= size:
        return "unsatisfiable"
    return start, min(end, size - 1)


class Rates:
    """The limits a server's owner sets on the bytes of files: {account, or None for the whole server: bytes per
    second}. The bytes are slowed, never refused (SPEC.md § 6.7)."""

    def __init__(self, limits=None):
        self.limits, self.lock = dict(limits or {}), threading.Lock()
        self.free, self.reached = {}, {}        # by limit: when its next byte may go, and when it last held one back

    def take(self, size, account):
        """Waits until `size` bytes may go to `account` (None: a caller without a token)."""
        now, until = time.monotonic(), 0
        with self.lock:
            for key in {None, account} & set(self.limits):
                start = max(now, self.free.get(key, 0))
                self.free[key] = start + size / self.limits[key]
                if start > now:
                    self.reached[key] = now
                until = max(until, start)
        if until > now:
            time.sleep(until - now)

    def step(self, account):
        """How many bytes to send at once, so that some keep coming (L-6.7-5): a quarter of a second's."""
        return max(1, min((self.limits[k] for k in {None, account} & set(self.limits)), default=4 * CHUNK) // 4)

    def pace(self, account):
        """The header Lantern-Pace for `account`: a limit that held bytes back lately, its own before the server's,
        and never another's (L-6.7-2, L-6.7-3); None without one."""
        now = time.monotonic()
        with self.lock:
            held = {key for key in {None, account} & set(self.limits)
                    if self.free.get(key, 0) > now or now - self.reached.get(key, -math.inf) < PACE_FRESH}
            if held == {None, account} and account is not None:      # both: the lower is what slows
                held = {min(held, key=lambda k: self.limits[k])}
        if not held:
            return None
        return "limited" if None in held else "limited;on=account"


class Maintenance:
    """A maintenance that the server's owner plans, starts and ends (SPEC.md § 4.4). It ends by itself: at its `end`, or
    after `longest` seconds without one (L-4.4-11)."""

    def __init__(self, tell=None, longest=MAINTENANCE_LONGEST):
        self.tell, self.longest, self.lock = tell or (lambda active: None), longest, threading.Lock()
        self.start = self.end = self.text = None
        self.open, self.grace, self.told, self.reads = frozenset(), 0, None, {}

    def plan(self, start=None, end=None, text=None, open=("events",), grace=MAINTENANCE_GRACE):  # noqa: A002
        """From `start` (now without one) to `end`, Unix seconds; `text`: one text, or one per language; `open`: the
        families that go on; `grace`: for how many seconds the files begun before it still do."""
        start = time.time() if start is None else start
        if end is not None and end <= start:
            raise ValueError("a maintenance ends after its start")
        with self.lock:
            self.start, self.end, self.text = start, end, text
            self.open, self.grace, self.told = frozenset(open), grace, None
        self.follow()

    def stop(self):
        """It is over, or called off."""
        with self.lock:
            self.start = None
        self.follow()

    def state(self, now):
        """True while it lasts, False when it is planned, None without one."""
        if self.start is None or now >= (self.end or self.start + self.longest):
            return None
        return now >= self.start

    def active(self):
        return bool(self.state(time.time()))

    def follow(self):
        """Tells what began, ended or changed since it was last told (L-4.4-13)."""
        with self.lock:
            now = (self.state(time.time()), self.start, self.end)
            if now[0] is None:
                now = None
            if now == self.told:
                return
            self.told = now
        self.tell(bool(now and now[0]))

    def document(self):
        """`maintenance`, without its text and what is open, for one answer: `retry` is drawn for it (L-4.4-9)."""
        now = time.time()
        state = self.state(now)
        if state is None:
            return None
        doc = {"active": state, "start": utc(int(self.start) * 10 ** 9)}
        if self.end and int(self.end) > max(now, int(self.start)):
            doc["end"] = utc(int(self.end) * 10 ** 9)
        if state:
            left = (self.end or math.inf) - now
            doc["retry"] = random.randint(300, 900) if left > 900 else math.ceil(left) + random.randint(1, MAINTENANCE_SPREAD)
        return doc

    def begun(self, caller, file):
        """Whether `caller` may read `file` as one it had begun, within the grace; outside of a maintenance, notes
        that it reads it."""
        now = time.time()
        with self.lock:
            if not self.state(now):
                self.reads[caller, file] = now
                if len(self.reads) > MAINTENANCE_READS:
                    del self.reads[min(self.reads, key=self.reads.get)]
                return True
            last = self.reads.get((caller, file))
            return last is not None and self.start - last < MAINTENANCE_FRESH and now < self.start + self.grace


class LanternServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, library, accounts, name="Lantern reference server", rescan=30.0,
                 quiet=False, handler=Handler, tls=None, spki=None, token_lifetime=None, saves=None,
                 bound_only=False, motd=None, skew=signatures.SKEW, sync=None, heartbeat=HEARTBEAT,
                 event_streams=EVENT_STREAMS, wait_limit=WAIT_LIMIT, stream_max=STREAM_MAX, beat=None,
                 cors_origins=(), about=None, activity_days=ACTIVITY_DAYS, messages=None, app_backups=None,
                 telemetry_options=None, sources=(), rates=None, pickups_offered=True, pickup_limits=None,
                 share_origins=(), queue=None, companion_servers=(), offline_options=None, plain_lan=False,
                 services=None, groups_new=None):
        """`tls`: an ssl.SSLContext; without it, only a loopback address (SPEC.md § 2).
        `spki`: the SHA-256 of the certificate's key, for /pair (SPEC.md § 5.3).
        `saves`: a Saves, by default in the library's .lantern-saves/.
        `groups_new`: None, the devices' groups are off (SPEC.md § 28); True, on; False, closed to new devices.
        `bound_only`: issue and take only tokens bound to a device key (SPEC.md § 5.4).
        `motd`: the handshake's message, a text or one per language (SPEC.md § 4.2, § 2.2).
        `sync`: a Sync, by default in the library's .lantern-sync.json (SPEC.md § 20).
        `heartbeat`, `event_streams`, `wait_limit`: limits.heartbeat, .event_streams and .wait (SPEC.md § 18.4);
        `stream_max`: the seconds a stream lasts at most. `beat`: for tests only, the seconds between two
        heartbeats actually written, below `heartbeat` (which the handshake still announces), so that a test
        need not wait for one. `cors_origins`: the origins whose pages may read this server (SPEC.md § 2.5), "*"
        for every one; none by default. `about`: what read_about() gives (SPEC.md § 4.2). `activity_days`:
        limits.activity_days, 0 to 90 (SPEC.md § 5.8). `messages`: what Messages takes beside the library, its
        limits (SPEC.md § 5.9). `app_backups`: an AppBackups, for a server whose owner turned them on; none by
        default (SPEC.md § 9.5). `telemetry_options`: what telemetry.Telemetry takes beside its file, its uses first:
        none by default, so that it is off (SPEC.md § 5.10). `sources`: the mirrors that hold the library and ask
        for a grant (SPEC.md § 19.7), each {"url": its base, "spki"}; none by default. `rates`: the limits of its
        owner, in bytes per second, by account, None for the whole server; none by default. `pickups_offered`,
        `pickup_limits`: whether it takes games left for a console, and what pickups.Pickups takes beside its stores
        (SPEC.md § 23). `share_origins`: the sites that its list of games may be shared with (SPEC.md § 24.2).
        `queue`: what line.Line takes, its `slots` first (SPEC.md § 25); no line by default. `companion_servers`: the
        servers it names to its devices, as companions.read() gives them (SPEC.md § 26); none by default. `offline_options`: what offline.Permits
        takes beside the library, its `lifetime` and its `peers` (SPEC.md § 27)."""
        if tls is None and not plain_lan and not is_loopback(address[0]):
            raise ValueError(f"plain HTTP only on a loopback address, not {address[0] or 'every address'}: "
                             "give --tls-cert and --tls-key, or --plain-http-lan (SPEC.md § 2)")
        if ":" in address[0]:
            self.address_family = socket.AF_INET6
        super().__init__(address, handler)
        if tls is not None:
            # The handshake happens in the request's thread, not in the accepting one.
            self.socket = tls.wrap_socket(self.socket, server_side=True, do_handshake_on_connect=False)
        self.tls, self.spki = tls is not None, spki
        # Plain HTTP on a local network (SPEC.md § 2.6); `plain_lan` changes nothing to a server with TLS.
        self.plain_lan = plain_lan and tls is None
        self.library, self.accounts, self.name = library, accounts, name
        self.sources, self.rates = list(sources), Rates(rates)
        self.maintenance = Maintenance(lambda active: library.emit("maintenance", {
            "schema": 1, "active": active, "spread": MAINTENANCE_SPREAD}))
        self.line = line.Line(tell=lambda device, hold: library.emit("turn", {"schema": 1, "hold": hold}, {"device": device}),
                              **(queue or {}))
        self.companions = companions.Companions(companion_servers, library.uid, spki_sha256, PRIVATE_NETS)
        self.companion_limiter = Limiter(companions.PER_HOUR, 3600)
        self.saves = saves if saves is not None else Saves(library.root / ".lantern-saves")
        self.app_backups = app_backups
        if app_backups is not None and not app_backups.parts:
            app_backups.forget_parts()
        self.rescan, self.quiet = rescan, quiet
        self.tokens = Tokens(library)
        self.telemetry = telemetry.Telemetry(library.root / ".lantern-telemetry.json",
                                             lambda path: read_versioned(path, "telemetry file"), write_json,
                                             **(telemetry_options or {}))
        self.telemetry.devices = self.tokens.known
        services = services or {}      # what the owner requires and proposes of asks.services (SPEC.md § 5.12)
        self.services_required = list(services.get("required", ()))
        self.services_proposed = list(services.get("proposed", ()))
        self.groups = None
        if groups_new is not None:
            self.groups = groups.Groups(self.saves.folder / "groups", read_versioned, write_json, now_utc, groups_new)
        elif (self.saves.folder / "groups" / "index.json").exists():      # turned off: nothing is kept (L-28-12)
            groups.Groups(self.saves.folder / "groups", read_versioned, write_json, now_utc).forget_all()
        accounts.attach(library)
        self.invitations = Invitations(library)
        self.permits = offline.Permits(library, **(offline_options or {}))
        self.about, self.activity = about, Activity(library, activity_days)
        self.messages = Messages(library, **(messages or {}))
        self.messages.sharing = lambda user: {e["console"] for e in self.telemetry.of(user) if "messages" in e["uses"]}
        self.pickups_offered = pickups_offered
        self.pickups = pickups.Pickups(library, self.tokens, now_utc, **(pickup_limits or {}))
        self.share_origins, self.forms = tuple(share_origins), links.Forms()
        # A person signs in there: nothing without accounts.
        self.pages = tuple(p for p in links.PAGES if accounts.pairing and (p == "title" or self.share_origins))
        self.pairing = Pairing(self.tokens, accounts, lifetime=token_lifetime, announce=self.announce_pairing,
                               activity=self.activity)
        self.bound_only, self.motd, self.skew = bound_only or self.plain_lan, motd, skew
        self.sync = sync if sync is not None else Sync(library.root / ".lantern-sync.json", skew=skew)
        self.heartbeat, self.event_streams, self.wait_limit = heartbeat, event_streams, wait_limit
        self.stream_max = stream_max
        self.beat = min(beat, heartbeat) if beat else heartbeat
        self.cors_origins = frozenset(cors_origins or ())
        self.stopping = threading.Event()
        self.streams, self.streams_lock = {}, threading.Lock()
        self.nonces = signatures.Nonces(2 * skew)
        self.pair_limiter = Limiter(*PAIR_RATE)
        self.attempts = Limiter(*PAIR_ATTEMPTS)

    def asks(self):
        """The handshake's `asks`, for every caller; None while its owner proposes and requires nothing."""
        said = self.telemetry.asks() or {}
        if self.services_required or self.services_proposed:
            said["services"] = {"required": list(self.services_required), "proposed": list(self.services_proposed)}
        return said or None

    def handle_error(self, request, client_address):
        """A client that went away (it read what it wanted of a file, then closed) is not an error of this
        server: only the others are logged. Nor is a client that offers no protocol of TLS 1.2 or later
        (SPEC.md § 2, L-2-10): it is refused, as the text asks."""
        if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError, ssl.SSLError)):
            return
        super().handle_error(request, client_address)

    def follow(self):
        """Tells the maintenance that began or ended, and the turns that came, since the last call."""
        self.maintenance.follow()
        (self.line.rest if self.maintenance.active() else self.line.follow)()

    def announce_pairing(self, entry):
        """The event of a pairing waiting (SPEC.md § 18.2), as § 5.7 lists it."""
        data = {"schema": 1, "id": entry["id"], "code": Pairing.shown(entry["code"]), "device": entry["device"],
                "expires": entry["expires"]}
        if entry.get("key"):
            data["key"] = signatures.short_fingerprint(entry["key"])
        self.library.emit("pairing", data)

    def take_stream(self, key):
        with self.streams_lock:
            if self.streams.get(key, 0) >= self.event_streams:
                return False
            self.streams[key] = self.streams.get(key, 0) + 1
            return True

    def release_stream(self, key):
        with self.streams_lock:
            self.streams[key] -= 1
            if not self.streams[key]:
                del self.streams[key]

    def shutdown(self):
        """Stops serving: every stream first gets the event shutdown (SPEC.md § 18.2)."""
        self.stopping.set()
        with self.library.changed:
            self.library.changed.notify_all()
        deadline = time.monotonic() + 2
        while self.streams and time.monotonic() < deadline:
            time.sleep(0.02)
        ThreadingHTTPServer.shutdown(self)

    def tell_chosen(self, by, chosen, content):
        """Writes `content` to the accounts that telemetry chose, `chosen`: {account: [its consoles]}, once each and
        only for the consoles whose use `messages` is in effect now (L-5.9-48, L-5.10-22); the messages. For the page
        of a product: this server has none, and no route does it."""
        out = []
        for user, consoles in chosen.items():
            targets = {}
            for e in self.telemetry.of(user):       # the last received first: it names the console
                if e["console"] in consoles and "messages" in e["uses"]:
                    targets.setdefault(e["console"], {"console": e["console"], "device": e["device"]})
            if targets and self.accounts.get(user) is not None:
                out.append(self.messages.post("server", by, secrets.token_hex(16), content, user=user,
                                              targets=list(targets.values()))[0])
        return out

    def rankings(self):
        """(the week's rankings, as Telemetry.ranked() gives them; {(platform, title_id): the newest base app})."""
        lib, bases = self.library, {}
        with lib.lock:
            for e in lib.apps.values():
                d = e["doc"]
                old = bases.get((d["platform"], d["title_id"]))
                if d["type"] == "base" and (old is None or d["version_code"] > old["version_code"]):
                    bases[d["platform"], d["title_id"]] = d

        def downloads(first):
            """Those of the activity since `first`, or None when it does not reach back that far."""
            start = datetime.combine(first, datetime.min.time(), timezone.utc)
            if self.telemetry.now() - start > timedelta(days=self.activity.days):
                return None
            with lib.lock:
                return [{"account": user, "device_id": i.get("did"), "day": i["time"][:10], "platform": i["platform"],
                         "title_id": i["title_id"]} for user, items in self.activity.table().items() for i in items
                        if i.get("kind") == "download" and "title_id" in i]
        return self.telemetry.ranked({g: d["name"] for g, d in bases.items()}, downloads), bases

    def delete_account(self, name):
        """Deletes an account and what is its (SPEC.md § 5.7): tokens, invitations, pairings waiting, save backups,
        requests, sync data, activity, messages, pickups and telemetry, at once."""
        self.accounts.delete(name)      # 409 for an account of users.json
        self.tokens.revoke_user(name)
        self.invitations.revoke_user(name)
        self.pairing.forget_user(name)
        self.saves.delete_user(name)
        # Those kept while the family was on too, had its owner turned it off since (SPEC.md § 9.5).
        apps = self.app_backups or AppBackups(self.saves.folder / "app-backups")
        apps.drop(apps.of(name))
        lib = self.library
        with lib.lock:
            lib.state["requests"] = [r for r in lib.requests() if not (isinstance(r, dict) and r.get("user") == name)]
            lib.save_state()
        self.sync.forget(name)
        kept = self.groups or groups.Groups(self.saves.folder / "groups", read_versioned, write_json, now_utc)
        kept.forget(name)
        self.activity.erase(name)
        self.messages.forget(name)
        self.pickups.forget(name)
        self.line.forget(name)
        self.telemetry.forget(name)
        with lib.changed:
            lib.changed.notify_all()    # its streams end at once


def discovery(server, port, http_port):
    """Answer Lantern's discovery datagram on UDP (SPEC.md § 4.1)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", port))
    limiter = Limiter(5, 1.0)

    def loop():
        while True:
            try:
                data, peer = sock.recvfrom(DATAGRAM_LIMIT + 1)
            except OSError:
                return  # closed
            reply = discovery_reply(server, http_port, data, peer[0], limiter)
            if reply:
                try:
                    sock.sendto(reply, peer)
                except OSError:
                    pass

    threading.Thread(target=loop, daemon=True).start()
    return sock


def discovery_reply(server, http_port, data, address, limiter):
    """The reply to one datagram, or None to stay silent."""
    if len(data) > DATAGRAM_LIMIT:
        return None
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return None
    if ip.is_global:
        return None     # not from a local network
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not (isinstance(doc, dict) and type(doc.get("schema")) is int and doc["schema"] == 1
            and doc.get("lantern") == "discover"):
        return None     # not a request this server can read (SPEC.md § 3.2)
    if limiter.hit(address):
        return None
    reply = {"schema": 1, "lantern": "server", "uid": server.library.uid, "name": clip(server.name),
             "port": http_port, "base": BASE, "versions": [1]}
    return json.dumps(reply, ensure_ascii=False, separators=(",", ":")).encode()


def advertise(server, http_port, port=mdns.PORT, address=None):
    """DNS-SD over multicast DNS (SPEC.md § 4.1): _lantern._tcp, with the TXT keys uid, path and v; None when
    the port cannot be bound."""
    try:
        return mdns.Responder("_lantern._tcp", server.name, http_port,
                              {"uid": server.library.uid, "path": BASE, "v": "1"},
                              "lantern-" + server.library.uid[:8], address, port).serve()
    except OSError as e:
        log(f"DNS-SD: UDP {port} not available ({e}); discovery's datagram still works")
        return None


def tokens_command(state_path, revoke):
    """--tokens and --revoke: the state file's tokens, listed or one revoked."""
    doc = read_versioned(Path(state_path), "state")
    if doc is None:
        sys.exit(f"{state_path}: no state this server can write (absent, unreadable or newer)")
    tokens = doc.get("tokens") if isinstance(doc.get("tokens"), dict) else {}
    if revoke is None:
        for key, t in sorted(tokens.items(), key=lambda kv: str(kv[1].get("created", ""))):
            print(f"{device_id(key)}  {t.get('user')}  {t.get('device')!r}  {', '.join(t.get('scopes', []))}  "
                  + ("bound  " if t.get("key") else "bearer-only  ") +
                  f"created {t.get('created')}" + (f", expires {t['expires']}" if t.get("expires") else ""))
        return 0
    wanted = revoke.removeprefix("d_")     # a device id (SPEC.md § 5.7) or a hash's start
    found = [k for k in tokens if len(wanted) >= 8 and k.startswith(wanted.lower())]
    if len(found) != 1:
        sys.exit(f"--revoke {revoke}: {'no' if not found else 'more than one'} token with this id")
    del tokens[found[0]]
    doc["tokens"] = tokens
    write_json(Path(state_path), doc)
    print(f"revoked {found[0][:12]}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="python3 -m server", description="Lantern reference server.")
    p.add_argument("--library", help="the folder of packages")
    p.add_argument("--host", default="127.0.0.1",
                   help="address to listen on (default 127.0.0.1; any other needs --tls-cert and --tls-key, or "
                        "--plain-http-lan)")
    p.add_argument("--plain-http-lan", action="store_true", help="without TLS, also answer in plain HTTP on the local "
                   "network, with tokens bound to a device key only (SPEC.md § 2.6); what passes can be read and changed")
    p.add_argument("--port", type=int, default=8080, help="TCP port (default 8080; 0: any)")
    p.add_argument("--name", default="Lantern reference server", help="the name the handshake shows")
    p.add_argument("--users", help="accounts file; without it the server is public and does not pair")
    p.add_argument("--state", help="state file (default <library>/.lantern-state.json)")
    p.add_argument("--saves", help="where save backups are kept (default <library>/.lantern-saves/)")
    p.add_argument("--app-backups", choices=("open", "closed"),
                   help="keep the backups that apps make of their own data, encrypted on the device, for the accounts "
                        "with the scope app_backups (SPEC.md § 9.5); closed: only read and erase those kept; "
                        "off by default")
    p.add_argument("--groups", choices=("open", "closed"),
                   help="relay what an account's devices seal for each other, for the accounts with the scope groups "
                        "(SPEC.md § 28); closed: only the devices already there; off by default, and off erases "
                        "what was kept")
    p.add_argument("--saves-closed", action="store_true",
                   help="take no new save backup: those kept are still listed, given and erased (SPEC.md § 9.1)")
    p.add_argument("--service-required", metavar="SERVICES", default="",
                   help=f"the services ({', '.join(telemetry.REQUIRABLE)}) without which no device that offers them "
                        "pairs (SPEC.md § 5.12). None by default")
    p.add_argument("--service-proposed", metavar="SERVICES", default="",
                   help="those a client may show as already chosen, saying that this server proposes them (groups "
                        "too). None by default")
    p.add_argument("--app-backup-parts", choices=APP_BACKUP_PARTS,
                   help="ask what kinds of data an app's backup holds and the app's version, when its user agrees "
                        "(SPEC.md § 9.5); off by default, and what was kept is then erased")
    p.add_argument("--telemetry", metavar="USES",
                   help="take what consoles tell about themselves once their user agreed (SPEC.md § 5.10), for these "
                        f"uses, comma-separated: {', '.join(telemetry.USES)}. Off by default")
    p.add_argument("--telemetry-days", type=int, default=telemetry.DAYS, metavar="N",
                   help=f"days without news after which it is erased, 30 to 366 (default {telemetry.DAYS})")
    p.add_argument("--telemetry-history-days", type=int, default=365, metavar="N",
                   help="days a console's history is kept, for the use history (default 365; 0: without a limit)")
    p.add_argument("--rankings-accounts", type=int, default=telemetry.ACCOUNTS, metavar="N",
                   help="accounts a game needs to be in a ranking, for the use rankings: 1 or more (default "
                        f"{telemetry.ACCOUNTS})")
    p.add_argument("--telemetry-required", metavar="CHOICES", default="",
                   help="the sections and uses of telemetry, comma-separated, without which no device uses this "
                        "server (SPEC.md § 5.10): a pairing that lacks one is refused. None by default")
    p.add_argument("--telemetry-proposed", metavar="CHOICES", default="",
                   help="those a client may show as already chosen, saying that this server proposes them. None by "
                        "default")
    p.add_argument("--telemetry-held-from", metavar="TIME",
                   help="the devices paired by this time (2027-01-12T00:00:00Z) are held to what is required only "
                        "from then")
    p.add_argument("--rate-limit", action="append", default=[], metavar="[ACCOUNT=]KIB",
                   help="send files at so many KiB per second at most, in all or to that account; each answer it slows "
                        "says so (SPEC.md § 6.7). May be given several times; none by default")
    p.add_argument("--no-library", action="store_true",
                   help="offer no game (SPEC.md § 6): no library, nor its changes, sections, titles, requests and pickups; "
                        "homebrew, saves and the rest go on")
    p.add_argument("--no-pickups", action="store_true",
                   help="take no game left for a console (SPEC.md § 23), which the accounts with the scope pickups may do "
                        "by default")
    p.add_argument("--share-origin", action="append", default=[], metavar="ORIGIN",
                   help="a web site that a person may send the list of their games to, from this server's page "
                        "(https://games.example.org); again for more (SPEC.md § 24.2). None by default")
    p.add_argument("--queue", type=int, metavar="N",
                   help="send files to N devices at a time, the others waiting in a line (SPEC.md § 25); no line by default")
    p.add_argument("--queue-passes", type=int, default=0, metavar="N",
                   help="with --queue, how many times a week each account may go first (default: 0)")
    p.add_argument("--companions", metavar="FILE",
                   help="name other servers to the paired devices, with an invitation for each that asks (SPEC.md § 26): "
                        '{"schema": 1, "companions": [{"name": "…", "uid": "…", "urls": ["https://…"], "spki": "…", '
                        '"accounts": ["lea"], "token": "et_…", "key": "device.key"}]}; the token is one of the scope admin there')
    p.add_argument("--offline-days", type=float, default=offline.LIFETIME / 86400, metavar="N",
                   help="for how many days a permit is good while this server is away, 30 at most, 0 for no permit "
                        "(SPEC.md § 27; default: %(default)g)")
    p.add_argument("--offline-peers", action="store_true",
                   help="let consoles give files to each other on such a permit (SPEC.md § 27.5)")
    p.add_argument("--maintenance", metavar="TEXT",
                   help="be in maintenance, with these words for people (SPEC.md § 4.4); the handshake, the events and "
                        "the scope admin go on, the rest answers 503")
    p.add_argument("--maintenance-start", metavar="TIME", help="when it starts, such as 2026-12-28T21:00:00Z (default: now)")
    p.add_argument("--maintenance-end", metavar="TIME", help="when it ends, by itself (default: a day after its start)")
    p.add_argument("--rescan", type=float, default=30.0, help="seconds between library scans (0: every request)")
    p.add_argument("--tls-cert", help="certificate chain (PEM); with --tls-key, HTTPS")
    p.add_argument("--tls-key", help="private key (PEM)")
    p.add_argument("--token-days", type=float, help="new tokens expire after this many days (default: never)")
    p.add_argument("--bound-only", action="store_true",
                   help="issue and take only tokens bound to a device key (SPEC.md § 5.4)")
    p.add_argument("--motd", metavar="FILE", help='the handshake\'s message: {"schema": 1, "motd": {"en": "…"}}')
    p.add_argument("--about", metavar="FILE", help='who runs the server, for the handshake (SPEC.md § 4.2): '
                                                   '{"schema": 1, "provider": "…", "text": {"en": "…"}, '
                                                   '"icon": "logo.png", "website": "https://…", "account_url": "https://…"}')
    p.add_argument("--activity-days", type=int, default=ACTIVITY_DAYS, metavar="N",
                   help=f"days an account's activity is kept, 0 to 90 (default {ACTIVITY_DAYS}; 0: none is; "
                        "SPEC.md § 5.8)")
    p.add_argument("--message-days", type=int, default=MESSAGE_DAYS, metavar="N",
                   help=f"days a message is kept, 1 to 365 (default {MESSAGE_DAYS}; SPEC.md § 5.9)")
    p.add_argument("--message-parts", default=",".join(MESSAGE_PARTS), metavar="PARTS",
                   help="what an administrator's message may hold beyond a text, comma-separated, or none (default "
                        f"{','.join(MESSAGE_PARTS)}; SPEC.md § 5.9)")
    p.add_argument("--tokens", action="store_true", help="list the paired devices' tokens, then exit")
    p.add_argument("--revoke", metavar="ID", help="revoke a token (its id from --tokens), then exit")
    p.add_argument("--discovery", action="store_true", help="answer LAN discovery on UDP")
    p.add_argument("--discovery-port", type=int, default=DISCOVERY_PORT)
    p.add_argument("--dns-sd", action="store_true", help="advertise _lantern._tcp with multicast DNS (SPEC.md § 4.1)")
    p.add_argument("--dns-sd-port", type=int, default=mdns.PORT, help=argparse.SUPPRESS)
    p.add_argument("--heartbeat", type=int, default=HEARTBEAT,
                   help=f"limits.heartbeat: seconds between two heartbeats of an event stream at most, 5 to 60 "
                        f"(default {HEARTBEAT}; SPEC.md § 18.4)")
    p.add_argument("--test-heartbeat", type=float, metavar="SECONDS",
                   help="for tests only: write a stream's heartbeats this often, below --heartbeat, which the "
                        "handshake still announces, so that a test run need not wait for one")
    p.add_argument("--sync-file", help="where sync data is kept (default <library>/.lantern-sync.json)")
    p.add_argument("--cors-origin", action="append", default=[], metavar="ORIGIN",
                   help="an origin whose pages may read this server (https://app.example.org), or * for every one; "
                        "again for more (SPEC.md § 2.5). None by default")
    p.add_argument("--deltas-max", type=int, default=DELTAS_MAX, metavar="BYTES",
                   help=f"cut files of {DELTAS_MIN} to this many bytes into chunks, for differential updates, and "
                        "larger ones into chunks of 4 MiB, to check them as they come "
                        f"(SPEC.md § 22; default {DELTAS_MAX}, 0: none, and the family deltas is not offered)")
    p.add_argument("--source", action="append", default=[], metavar="URL[#SPKI]",
                   help="a mirror that holds the library and asks for a grant (SPEC.md § 19.7), by its base "
                        "(https://north.example.org/lantern), with its certificate's SPKI SHA-256 when no authority "
                        f"vouches for it; again for more, {MIRRORS_LIMIT} at most")
    p.add_argument("--export", metavar="DIR", help="write the library as a static library into DIR (SPEC.md § 21), "
                                                   "then exit")
    p.add_argument("--page-size", type=int, default=100, help="--export: items per page (1 to 1000)")
    p.add_argument("--language", default="en", help="--export: the language of its texts")
    p.add_argument("--quiet", action="store_true", help="no request log")
    p.add_argument("--hash-password", action="store_true", help="print a password's hash for --users")
    args = p.parse_args(argv)
    if args.hash_password:
        password = getpass.getpass("Password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
        print(hash_password(password))
        return 0
    if args.tokens or args.revoke:
        if not (args.state or args.library):
            p.error("--tokens and --revoke need --state or --library")
        return tokens_command(args.state or Path(args.library) / ".lantern-state.json", args.revoke)
    if not args.library or not Path(args.library).is_dir():
        p.error("--library DIR: a folder of packages")
    if not 5 <= args.heartbeat <= 60:
        p.error("--heartbeat is 5 to 60 seconds (SPEC.md § 18.4)")
    if args.test_heartbeat is not None and not 0 < args.test_heartbeat <= args.heartbeat:
        p.error("--test-heartbeat is above 0 and at most --heartbeat")
    if not 0 <= args.activity_days <= 90:
        p.error("--activity-days is 0 to 90 (SPEC.md § 5.8)")
    if not 1 <= args.message_days <= 365:
        p.error("--message-days is 1 to 365 (SPEC.md § 5.9)")
    message_parts = [x.strip() for x in args.message_parts.split(",") if x.strip() not in ("", "none")]
    if not set(message_parts) <= set(MESSAGE_PARTS):
        p.error(f"--message-parts lists parts among {', '.join(MESSAGE_PARTS)}, or none (SPEC.md § 5.9)")
    uses = [u.strip() for u in (args.telemetry or "").split(",") if u.strip()]
    if args.telemetry is not None and (not set(uses) <= set(telemetry.USES) or not telemetry.in_effect(uses, uses)):
        p.error(f"--telemetry lists uses among {', '.join(telemetry.USES)}, one of "
                f"{', '.join(telemetry.MAIN)} at least (SPEC.md § 5.10)")
    def choices(text):
        return [c.strip() for c in text.split(",") if c.strip()]
    held_from = None
    if args.telemetry_held_from:
        try:
            held_from = datetime.strptime(args.telemetry_held_from, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            p.error("--telemetry-held-from is a time in UTC, 2027-01-12T00:00:00Z (SPEC.md § 2.3)")
    if (args.telemetry_required or args.telemetry_proposed) and not uses:
        p.error("--telemetry-required and --telemetry-proposed need --telemetry (SPEC.md § 5.10)")
    if not 30 <= args.telemetry_days <= 366 or args.telemetry_history_days < 0:
        p.error("--telemetry-days is 30 to 366, and --telemetry-history-days 0 or more (SPEC.md § 5.10)")
    if args.rankings_accounts < 1:
        p.error("--rankings-accounts is 1 or more (SPEC.md § 5.10)")
    if args.plain_http_lan and (args.tls_cert or args.discovery or args.dns_sd):
        p.error("--plain-http-lan goes without --tls-cert, --discovery and --dns-sd: they are HTTPS's (SPEC.md § 2.6)")
    if bool(args.tls_cert) != bool(args.tls_key):
        p.error("--tls-cert and --tls-key go together")
    tls = spki = None
    if args.tls_cert:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(args.tls_cert, args.tls_key)
        spki = spki_sha256(Path(args.tls_cert).read_text(encoding="ascii"))
    bad = [o for o in args.cors_origin if o != "*" and not ORIGIN.match(o)]
    if bad:
        p.error(f"--cors-origin {bad[0]}: an origin is a scheme, a host and a port, without a path "
                "(https://app.example.org), or *")
    bad = [o for o in args.share_origin if not links.site_ok(o)]
    if bad:
        p.error(f"--share-origin {bad[0]}: an https origin as a browser writes it, in lower case, without a path "
                "(https://games.example.org)")
    sources = [source_of(s) for s in args.source]
    if None in sources or len(sources) > MIRRORS_LIMIT:
        p.error(f"--source is https://…, or http:// at an address of a private network, then #<64 hex digits> with "
                f"https only; {MIRRORS_LIMIT} at most (SPEC.md § 19.7)")
    rates = {}
    for limit in args.rate_limit:
        account, _, kib = limit.rpartition("=")
        if not (kib.isascii() and kib.isdigit() and 0 < int(kib) < 1 << 30):
            p.error("--rate-limit is a number of KiB per second, 1 or more, or ACCOUNT=KIB")
        rates[account or None] = int(kib) << 10
    if args.queue is not None and args.queue < 1 or not 0 <= args.queue_passes <= 1000:
        p.error("--queue is a number of devices, 1 or more, and --queue-passes a number up to 1000")
    try:
        companion_servers = companions.read(args.companions) if args.companions else ()
    except (OSError, ValueError) as e:
        p.error(f"--companions {args.companions}: {e}")
    offline_lifetime = int(args.offline_days * 86400)
    if offline_lifetime and not offline.LEAST <= offline_lifetime <= offline.LONGEST:
        p.error("--offline-days is 0, or an hour (0.042) to 30 days")
    if args.deltas_max < 0:
        p.error("--deltas-max is 0 or more")
    library = Library(args.library, args.state or Path(args.library) / ".lantern-state.json",
                      deltas=(DELTAS_MIN, args.deltas_max), games=not args.no_library)
    if args.export:
        if args.no_library:
            p.error("--export writes a library: not with --no-library")
        if not 1 <= args.page_size <= 1000:
            p.error("--page-size is 1 to 1000")
        try:
            from server import static
        except ImportError:
            import static
        done = static.export(sys.modules[__name__], library, args.export, args.page_size, args.language, args.name,
                             read_about(Path(args.about)) if args.about else None)
        log(f"exported {done['documents']} document(s) and {done['files']} file(s) to {args.export} "
            f"({', '.join(done['platforms']) or 'no platform'})")
        return 0
    saves = Saves(args.saves or Path(args.library) / ".lantern-saves", new=not args.saves_closed)
    if not saves.available:
        log(f"{saves.path}: save backups unavailable (an index this server cannot read or write)")
    app_backups = AppBackups(saves.folder / "app-backups", new=args.app_backups == "open",
                             parts=args.app_backup_parts) \
        if args.app_backups else None
    if app_backups is not None and not app_backups.available:
        log(f"{app_backups.path}: apps' backups unavailable (an index this server cannot read or write)")
    lifetime = args.token_days * 86400 if args.token_days else None
    offered = [name for name, open_ in (("app_backups", app_backups is not None and app_backups.available
                                         and app_backups.new), ("saves", saves.available and saves.new),
                                        ("groups", args.groups == "open" and saves.available)) if open_]
    try:
        services = telemetry.services_chosen(choices(args.service_required), choices(args.service_proposed), offered)
    except ValueError as e:
        p.error(f"--service-required and --service-proposed: {e} (SPEC.md § 5.12)")
    motd = None
    if args.motd:
        doc = read_versioned(Path(args.motd), "motd file")
        motd = localizable((doc or {}).get("motd"), 4096)
        if motd is None:
            log(f"{args.motd}: no motd this server can read, none shown")
    try:
        server = LanternServer((args.host, args.port), library, Accounts(args.users), args.name, args.rescan,
                               args.quiet, tls=tls, spki=spki, token_lifetime=lifetime, saves=saves,
                               bound_only=args.bound_only, motd=motd, heartbeat=args.heartbeat,
                               beat=args.test_heartbeat, cors_origins=args.cors_origin, sources=sources, rates=rates,
                               about=read_about(Path(args.about)) if args.about else None,
                               activity_days=args.activity_days, messages={"days": args.message_days, "offered": message_parts},
                               app_backups=app_backups, pickups_offered=not args.no_pickups,
                               groups_new=None if args.groups is None else args.groups == "open",
                               queue={"slots": args.queue, "passes": args.queue_passes},
                               share_origins=args.share_origin, companion_servers=companion_servers,
                               offline_options={"lifetime": offline_lifetime or None, "peers": args.offline_peers},
                               plain_lan=args.plain_http_lan,
                               telemetry_options={"uses": telemetry.in_effect(uses, uses), "days": args.telemetry_days,
                                                  "history_days": args.telemetry_history_days or None,
                                                  "rankings_accounts": args.rankings_accounts,
                                                  "required": choices(args.telemetry_required),
                                                  "proposed": choices(args.telemetry_proposed),
                                                  "held_from": held_from},
                               services={"required": services[0], "proposed": services[1]},
                               sync=Sync(args.sync_file or Path(args.library) / ".lantern-sync.json"))
    except ValueError as e:
        p.error(str(e))
    if args.maintenance is not None:
        try:
            start, end = (datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() if t else None
                          for t in (args.maintenance_start, args.maintenance_end))
            server.maintenance.plan(start, end, plain(args.maintenance, MAINTENANCE_TEXT))
        except ValueError as e:
            p.error(f"--maintenance: {e}")
    elif args.maintenance_start or args.maintenance_end:
        p.error("--maintenance-start and --maintenance-end go with --maintenance TEXT")
    port = server.server_address[1]
    if args.discovery:
        discovery(server, args.discovery_port, port)
    if args.dns_sd:
        advertise(server, port, args.dns_sd_port, None if args.host in ("0.0.0.0", "::", "") else args.host)
    log(f"{len(library.apps)} app(s), {len(library.homebrew)} homebrew, {len(library.cheats)} cheat set(s) "
        f"from {library.root}, {'public' if server.accounts.public else 'private'}, uid {library.uid}")
    scheme = "https" if tls else "http"
    if tls:
        log(f"key {short_fingerprint(spki)} (SPKI SHA-256 {spki})")
    elif server.plain_lan:
        log("plain HTTP on the local network: what passes can be read and changed on the way (SPEC.md § 2.6)")
    else:
        log("plain HTTP on loopback: for local testing only (SPEC.md § 2)")
    if server.accounts.pairing:
        log(f"pairing: approve devices at {scheme}://{args.host}:{port}/pair")
    log(f"listening on {scheme}://{args.host}:{port}{BASE}/v1/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.stopping.set()       # the streams get shutdown (SPEC.md § 18.2) before the process ends
        with library.changed:
            library.changed.notify_all()
        time.sleep(0.5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
