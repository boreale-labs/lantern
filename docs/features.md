# What each draft adds

The protocol's features, version by version, moved out of the README. [SPEC.md](../SPEC.md) is the text; its "Changes" says what each version settled. Draft numbers here are history, not the current version.

- **[The specification](../SPEC.md)**: REST and JSON, versioned by path (`/v1/`)
  and by a `schema` in every document, so a client and a server of
  different ages keep working together.
- **Every platform Aurore runs on**: Nintendo Switch, New 3DS, PS Vita,
  PS4, Android, iOS and tvOS, Windows, macOS, Linux and the browser. A core
  that knows no platform, and a profile per platform in Annex A: the
  Switch's complete, the 3DS's, the Vita's, the PS4's, Android's and
  Linux's (one platform for computers and handhelds alike) as drafts to be
  reviewed, the others open.
- **What 0.3 adds**, each family optional and declared:
  - **game data** (`titles`): genres, players, age ratings, a localized
    summary and images, read a hundred at a time;
  - **homebrew**, game ports included: packages with a manifest that says
    where each file goes, nothing written elsewhere without the user's
    consent, an optional author signature pinned per homebrew, a package
    per architecture, shelves by kind and genre, and requirements (C
    library, graphics, memory, screen) a client checks before offering a
    package; a port names the files the user supplies from their own copy
    of the game, which Lantern never serves;
  - **save backups**, resumable, checked by SHA-256 when they arrive;
  - **cheats**, several sets per game version, in each platform's format.
- **A protocol of its own**, compatible with no earlier one by design:
  nothing in it is kept for the sake of the protocols in use before it.
- **What 0.4 adds**:
  - **tokens bound to the device**: a key made at pairing, and every request
    signed with it (RFC 9421), so that a token copied off a console works
    nowhere else; pairing by **QR code**;
  - **invitations** (a link or a code, for a few devices, for a while) and
    a small **administration API** under the `admin` scope, to approve a
    console from a phone; a **rating cap** carried by a token, which hides
    what is rated above it everywhere, as a parental control on the server;
  - an **id for every requirement** (`L-5.2-3`), which the suite's checks
    name, a **threat model**, **conformance levels** (`Lantern Core`,
    `+titles`, `+homebrew`, `+saves`, `+cheats`, `+requests`, `+admin`) and
    the "Lantern compatible" badge, `Deprecation` and `Sunset` and how the
    text changes, **test vectors** for libraries ([`vectors/`](../vectors/)),
    and guidelines for clients (Annex B);
  - errors and the server's message in the client's language, compressed
    JSON, Atlas ids, installed sizes, and withdrawing one's own request.
- **What 0.5 adds**, four optional families, each declared:
  - **events**: what changes, pushed as Server-Sent Events whose ids are
    `changes` tokens, so that `Last-Event-ID` resumes where `changes?since=`
    would, each caller seeing only what it may read; long polling for a
    console that sleeps; made for a console in the background and a home
    automation integration;
  - **sharing on the LAN**: a file is its SHA-256, so a mirror the server
    names, or a paired console that holds it (a **peer**), may serve it;
    a peer serves only to the holders of a **grant** its server signed, and
    the client checks every byte as it does the server's;
  - **sync** of a user's wishes and of what each console has installed,
    only with their consent, merged item by item, and deleted at once;
  - **end-to-end encrypted save backups**: XChaCha20-Poly1305 in chunks,
    resumable, a key the server never sees, carried by a recovery phrase or
    a QR code;
  - **static libraries**: the read routes as plain files, for GitHub Pages,
    a NAS or a USB key, which the reference server exports;
  - deleting an account, DNS-SD on the reference server, the ids of every
    profile in the schemas, and what 1.0 waits for (Annex C).
- **What 0.6 settles and adds**, to ready the text for 1.0:
  - **a core with no open question**: I-JSON documents, times in UTC with
    `Z`, lower-case digests, names compared by Unicode's caseless match,
    empty pages; paths without redirects, each query parameter once, empty
    values absent, unknown ones ignored, `HEAD` on every `GET` route;
    `If-Range` and `If-None-Match` as HTTP says; each settled point in
    SPEC.md's Changes, and Annex C's list of open questions empty for the
    core;
  - **requests decided**: an admin declines one, with a reason its
    requester reads, or marks it done; their states as a table, and an
    event at each change;
  - **a released, attested text**: each version a release of SPEC.md, the
    schemas, examples, vectors, `openapi.yaml` and the suite, with SHA-256
    sums and build provenance attestations (below);
  - a suite that reads the mirrors' bytes (`--fetch-mirrors`) and fills a
    peer's slots, and unit tests that run in a few minutes.
- **Next (not numbered yet)**: a Switch client that cannot install may place an `nsp`, `nsz`, `xci` or `xcz`
  of the first Switch, with no `requires`, in the folder of a launcher its user chose (Annex A.1). Nothing changes
  for servers. Above 4 GiB on FAT32, its parts, like a `nup`'s, are `….001`, `….002`, or a folder of `00`, `01`,
  whichever the launcher reads.
- **Next (not numbered yet)**: the Switch's `nup`, a package that a launcher on the console runs from the SD
  card: the format `nup`, the `requires` token `sd-launcher`, and how a client places it (under `/Games/`, in parts
  under 4 GiB on FAT32) instead of installing it. A **Switch 2 Edition** (program id `04…001`) is listed as the
  first Switch game it upgrades. And **who runs a server, and one's own account**: `about` in the
  handshake (a provider, a text, an icon that a client checks before it decodes it, a website, an account page); the
  family `account`, by which a device signs out, renames itself, and shows its user their devices and what the server
  remembers of their activity, kept for a time they can read and erased when they ask; the name and version of the
  client in a list of devices. **Messages**: the family `messages`, by which a user and the server's administrators
  write to each other, with announcements to everyone, a count of what is unread and an event that never holds the
  text. An administrator's message may hold more, each part announced by the server and optional: a level, a wish for how
  it is shown, headings, bold and lists, one image kept by the server, up to three buttons of a closed list that act
  only when pressed, a question and its answer; whether it was seen, only once the user agrees; and, when telemetry
  chose it, a way to stop that. A client that knows none of it shows the text, which is whole.
  And **the console a package is made for**: `consoles` on an app and on a homebrew's package (`switch1`,
  `switch2`), and `console_packages`, one build of a homebrew per console. **An app's own backups**: the family
  `app_backups`, by which a homebrew keeps what it holds of its user (a history, settings, lists) on their server,
  encrypted with the key and the recovery phrase of their encrypted saves, and never in clear: off until the server's
  owner turns it on, and closed to new ones when they say so. **Telemetry**: the family `telemetry`, by which a
  console tells its server its system, its games and homebrew with their versions, and the minutes played each week,
  in clear, for the uses that the server names (see a console, statistics, choosing whom a message goes to, rankings,
  downloads, a history). Nothing leaves before its user agreed to each part, refusing is as easy, what is added is asked again,
  and stopping erases. A server's owner may propose a part, or require it: the handshake says so before any
  token (`asks`), a console asks its user before the code, asks for no code when they refuse, and a device that no
  longer shares what is required is held until it does. **Pairing that says where it stands**: while a console
  waits, the server tells whether the code was entered and how many seconds it still lives, and at the end whether
  it was refused or expired. **Rankings**: the games most played, rising, most installed and most downloaded on a server,
  as sections that its accounts see, counted once a week from those who agreed to it and never saying who or how many;
  the server's owner chooses how many accounts a game needs, from 1, the consent screen says it, and a lower number is
  asked again. **Mirrors that ask for a grant**: a server names in a grant's answer the mirrors that serve that
  file to its holder (`sources`), for a server whose own line is not enough; a client sends them the grant and
  nothing else, checks all they give, and comes back to its server when they fail. The server puts them in the
  best order for each caller and may say how busy each is; a client may measure the first ones and take a much
  faster one. **Files checked as they come**:
  `lantern-fixed-1`, an index of chunks of one size, made while a file is hashed, by which a client may install a
  file from a mirror before its end, each chunk checked first. **What slows a download**: a server that limits, is
  busy or fetches a file from a slower place says so with the file (`Lantern-Pace`), and tells a limit placed on an
  account to that account alone; and a section of telemetry, `transfers`, by which a console tells its server how
  fast its downloads go and what slows them (its link, its signal, its storage, the server), without a game, a
  network or a day, once its user agreed to it. **Maintenance**: a server says in its handshake that it is in
  maintenance, or soon will be, until when and in a few words, and answers `503` meanwhile; a client keeps the library
  it has, waits as long as it is told and goes on by itself. **Games left for a console**: the family `pickups`, by which
  a person leaves a game, from another device or from their server's page, for the console of their choice or for all of
  them; the console finds it at its next visit, asks unless told otherwise, and says what became of it. It gives no right and
  skips no check. And **links from a web site**: two pages of a server, a game's (`/.well-known/lantern-title`) and the one
  that sends the list of one's games to a site its owner allows (`/.well-known/lantern-share`), which stays in the browser;
  the site gets neither an account nor a token.
  **Waiting one's turn**: the family `queue`, by which a server that cannot serve everyone at a good speed has some devices
  wait, tells each its place and about how long, and sends it its file when its turn comes; accounts are served in turn, a
  place is kept while a console sleeps, and an account may go first a few times. A client that knows nothing of it gets its
  bytes more slowly.
  **A server's companions**: the family `companions`, by which a server names to its paired devices the other servers that
  its owner chose, and hands each device an invitation there, for no more than it may do already; its user says yes once, and
  the console goes on with one when the other stops. No directory of servers, no token passed from one to the other.
  **Going on while the server is away**: the family `offline`, by which a server signs in advance, for some days, what a device
  may read. While the server does not answer, a mirror, or a console nearby that its owner lets share, gives a file on that
  permit, to that device alone, and learns of the others only the one asked for. What is withdrawn meanwhile lasts, there, until
  the permit ends: § 27.7 says so plainly.
  **One file from several servers**: two servers that know nothing of each
  other and list the same SHA-256 hold the same file, so a client can go on with one when the other stops, or read both
  at once, each chunk checked by one index, each server getting its own credentials alone and never learning of the
  other. Additions only: `schema` stays 1.
- **Next, not numbered yet**: a server may offer no library and still reach `Lantern Core` (§ 6), and an app lets
  its user turn off what else a server offers, server by server (§ 5.12). Additions only: `schema` stays 1.
- **What 0.12 adds**: a server at home may be reached in plain HTTP on the local network, off by default on the
  server and chosen by the person after a warning, never for a public address, with tokens bound to a device key
  only (§ 2.6).
- **What 0.11 added**: TLS 1.2 at least on both sides, `Strict-Transport-Security` for a server that browsers
  reach, a `uid` that is a random UUID of version 4 or 7 in lower case, and `immutable` for what an address names
  by its SHA-256; the suite checks them. Annex E says that no name is registered with IANA.
- **What 0.10 added**: nothing to the protocol; the text names the RFCs it relies on where it uses them, and
  Annex E lists them with what each is used for.
- **What 0.9 added**: `requires` and `includes` on an app (what a device must
  provide to install it, and the versions of the game its package already
  contains), variants of one game that share an `app_id` and a
  `version_code`, a `format` filter on the listing, and `formats` and
  `satisfies` in what is missing, so that a server leaves out what a device
  cannot install. Additions only: `schema` stays 1.
- **What 0.8 adds**: Annex D, a reading guide (what to read first for a static
  client, a client with accounts, a homebrew installer, a server, a peer…), a
  glossary and a checklist of the requirements that protect a client and a
  server; and Annex C's state of each part of the text. Nothing in the
  protocol changes.
- **What 0.7 adds**:
  - **differential updates** (`deltas`): a file cut into chunks by a
    content-defined chunker spelled out to the byte, an index per file in
    canonical JSON, and a client that takes from the version it holds the
    chunks that did not change and reads only the others, as ranges of the
    file, from its server, a mirror or a peer; each chunk checked, then the
    whole file; no patch format, nothing computed per request, and static
    libraries hold the indexes too;
  - **browser clients**: the CORS answers a server gives the origins its
    owner allows, a `web` profile (HTTPS only, servers the browser trusts,
    a non-extractable WebCrypto key, static libraries read with simple
    requests), and nothing to install for `web`;
  - canonical JSON as RFC 8785 says, numbers included; a pairing's poll that
    a fast client can no longer lock out; an upload's chunk size on `HEAD`;
    and the suite's `--origin`.
- **What makes it solid**: versioned twice (path and `schema`); a token per
  device, approved on the server, revocable, and no password ever on the
  device; HTTPS everywhere (plain HTTP only on a local network, when asked for), with the key of a server at home pinned at
  pairing; a SHA-256 for every file, sent with every download and checked
  before installing; features declared instead of guessed; cursor pages,
  errors with real status codes, and nothing hidden: no hardware
  identifier, no proprietary encryption, no server-driven change to the
  client; and a conformance suite.

- **[JSON Schemas](../schemas/v1/)** for every document, with
  [examples](../examples/v1/) and refused ones, and an **[OpenAPI
  description](../openapi.yaml)** of every route; `tools/check_schemas.py`
  checks them, in CI too.

[Pulka](https://pulka.boreale.dev/?utm_source=github&utm_medium=readme),
a homebrew package manager for the Nintendo Switch, will be the first
client.
