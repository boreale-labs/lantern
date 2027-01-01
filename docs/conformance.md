# Conformance suite, reference server and test vectors

Moved out of the README. The suite and the server are the reference of the text (see [SPEC.md](../SPEC.md)).

## Conformance suite and reference server

The **[conformance suite](../conformance/run.py)** checks a server from
outside, against every requirement it can see, and prints the
[conformance levels](https://lantern.boreale.dev/conformance/?utm_source=github&utm_medium=readme)
it reaches: handshake and declared features,
documents against the schemas, the bearer token's challenge (and no Basic
one), pairing's codes, platforms and their filter, cursor pages, what a
device is missing, every app's SHA-256, ranges and `Repr-Digest` on every
file response, titles, homebrew manifests, packages, requirements, filters
and signatures, cheats, requests, resumable saves, errors, limits, signed requests (bad,
stale and replayed signatures refused), compression, languages, the cold
start's budget, and LAN discovery; with `admin`, the administration API,
invitations and their limits, rating caps, and deleting an account; event
streams and long polling, grants, mirrors and the sources of a grant (their bytes with `--fetch-mirrors`), sync,
encrypted backups, an app's own backups, DNS-SD (`--dns-sd`), a peer and its slots (`--peer`), a peer that takes permits (`--peer-offline`) and
still does once started again without its server (`--peer-restart`), requests
declined and done, who runs the server and its icon, one's own account (its devices,
its activity, signing out), messages with the administrators, the console a package says it is made
for, the values and routes every server shares (I-JSON, times, `HEAD`,
queries, redirects, `If-Range`, `If-None-Match`), and the rate limits of pairing,
last. Each check says PASS, FAIL,
WARN (a SHOULD) or SKIP, with its SPEC.md section and the requirement ids it
covers; the exit code is 1 when one fails. On a server that offers pairing
it asks for a few real pairing codes, which the server may show to its users
until they expire on their own. With a token, it writes only for a title id
of no game of the library, and deletes what it writes: save backups, an app's
backups for a homebrew id of its own, a cheat set, a request, sync items; with `admin`, it also pairs devices and makes
invitations, then revokes them, and with `--admin-writes` makes an account of
its own, which it then deletes; with `account` too, a device it paired renames
itself, reads a file and signs out; with `messages`, that account writes to the
administrators and is answered (never an announcement), with an image, a question and its answer, and its
views shared then erased, when the server announces them. Last, it asks for pairing codes until the
server answers 429, which leaves its address limited for a while. With
`--static`, it checks a static library instead, at an address or in a
folder, and prints `Lantern Static` when it passes.

```sh
pip install -r tools/requirements.txt   # jsonschema, for the schema checks
python3 conformance/run.py https://shelf.example.org/ [--token et_… --key device.key] [--discover 192.168.1.255] \
    [--pin <SPKI SHA-256>] [--dns-sd 192.168.1.10] [--peer http://192.168.1.20:47116/lantern] [--fetch-mirrors] \
    [--origin https://app.example.org] [--second https://north.example.org/ --second-token et_…]
python3 conformance/run.py --static https://lea.example.org/library/      # or a folder
```

The token is one a device got by pairing, and `--key` the file of the
device's private key (its 32-byte seed, base64) when the token is bound to
it; without them, the suite calls anonymously. A server at home with a self-signed certificate: `--cafile`
its certificate.

`--peer-restart URL` has the suite start the peer of `--peer-offline` again (§ 27.4, § 27.5): it sends `POST URL/up`, then
`POST URL/down`, to a small program of yours, which stops the peer, starts it from what it kept, at the same address, its
server within its reach or not, and answers `204` once the peer is back. The peer then serves on a permit as before, still
gives its card, and still refuses a device that the suite, with `admin`, paired and revoked.

`--second` compares two servers that hold some of the same files (§ 22.6): the same size and the same chunk index for
a file both list, and that file read from the two at once, a chunk from each in turn. The second is only read, with
its own token, key (`--second-key`) and pin (`--second-pin`), which the first never sees.

The **[reference server](../server/lantern_server.py)** serves a folder of
packages and homebrew, for the platforms with a profile, with the families
`library`, `titles`, `changes`, `homebrew`, `cheats` (writing included),
`saves` and `encrypted_saves`, `requests` (declined or done by an admin),
`events`, `peers`, `sync` and `deltas`, and
`pairing`, `account`, `messages` and `admin` when it has accounts, and `app_backups` when
its owner asks for it (`--app-backups open`), and `telemetry` when they name its uses (`--telemetry`), with `sections` when `rankings` is among them. An account
with the scope `pickups` has that family, unless `--no-pickups` says otherwise; `queue` is there with `--queue`,
`companions` with `--companions`, and `offline` for a device with a key, unless `--offline-days 0`. Its
docstring says how it reads the folder. Standard library only; a
reference, not a product:

```sh
python3 -m server --library ~/games [--users users.json] \
    [--host 0.0.0.0 --tls-cert cert.pem --tls-key key.pem] [--discovery] [--dns-sd]
python3 -m server --library ~/games --export ~/static-library [--page-size 100]
python3 -m server.peer --folder ~/switch-sd --server https://shelf.example.org/ --token et_… --key device.key
```

- With `--users`, a device pairs: it asks for a code, and the user approves
  it on the server's page, `/pair` (or from an admin app, through the
  administration API), signed in with their name and password, after
  comparing the key's fingerprint the device shows. A device that sent a key
  gets a token bound to it; `--bound-only` refuses the others. Tokens are
  kept hashed in the state file; `--tokens` lists them, `--revoke ID`
  revokes one.
- Without `--tls-cert` and `--tls-key` it speaks plain HTTP, and only on a
  loopback address, for testing. With `--plain-http-lan`, it also answers in plain HTTP on the local network
  (SPEC.md § 2.6), with tokens bound to a device key only: what passes can be read and changed on the way. The
  suite holds a server reached so, from another address than loopback or with `--plain-lan`, to the rules of
  § 2.6.
- `--discovery` answers Lantern's discovery datagram on UDP 47115, and
  `--dns-sd` advertises `_lantern._tcp` over multicast DNS, with the
  standard library alone.
- `--about FILE` says who runs the server (SPEC.md § 4.2): a provider, a
  text, a logo, a website, an account page; `--activity-days N` sets how long
  an account's activity is kept (SPEC.md § 5.8; 30 days by default, 0 for
  none), and `--message-days N` how long messages are (§ 5.9; 90 by default).
- `--message-parts PARTS` names what an administrator's message may hold beyond a text (§ 5.9): `quiet`, `display`,
  `rich`, `image`, `actions`, `views`; all by default, `none` for texts alone. Choosing whom a message goes to by
  telemetry is a call of the server's own code (`tell_chosen`), for a product's page: no route does it.
- `--groups open` relays what an account's devices seal for each other (§ 28), for the accounts with the scope
  `groups`; off by default, and off erases what was kept. `--groups closed` takes no new device.
- `--app-backups open` keeps the backups that apps make of their own data, encrypted
  on the device (§ 9.5); it is off by default. `--app-backups closed` takes no
  new one, and still gives and erases those it has.
- `--no-pickups` turns off the games left for a console (§ 23). `--no-library` makes it a server with no library (§ 6): no game, no
  changes, sections, titles, requests or pickups; homebrew, saves and the rest go on. With accounts, the server has the page of a game that a web
  site may link to (§ 24.1); `--share-origin ORIGIN`, again for more, names a site that a person may send the list of
  their games to from its other page (§ 24.2). It has no session: each page asks for the name and the password.
- `--maintenance TEXT` puts it in maintenance (§ 4.4), from `--maintenance-start TIME` (now) to `--maintenance-end TIME` (a day
  later): the handshake, the events and the scope `admin` go on, the rest answers `503`. The suite then checks that alone,
  and gives no level.
- `--queue N` sends files to N devices at a time (§ 25): the others wait in a line that tells each its place, and a client that
  does not say it can wait gets its bytes slowly. `--queue-passes N` lets each account go first so many times a week. The line
  is kept in memory: it is lost with the server.
- `--companions FILE` names other servers to the devices paired with a key (§ 26), and gets each one that asks an
  invitation there, for the account of the same name: `{"schema": 1, "companions": [{"name", "uid", "urls", "spki"?,
  "accounts"?, "token", "key"}]}`, the token and the key being those of a device paired there with the scope `admin`. The
  suite asks for one invitation, uses none and shows none.
- `--offline-days N` signs, for the devices whose token a key binds, permits good for N days (7; 0 for none) that a mirror takes
  while the server is away (§ 27), and `--offline-peers` lets consoles take them too. What a device may no longer read is
  withdrawn at the next request of that family.
- `--rate-limit KIB` sends files at so many KiB per second at most, and `--rate-limit ACCOUNT=KIB` does so for one
  account. An answer that a limit slows says so in `Lantern-Pace` (§ 6.7), an account's to that account alone.
- `--telemetry USES` takes the telemetry that users agree to send (§ 5.10), for the uses named, such as
  `view,statistics,messages,rankings,downloads,history`; it is off by default, and what was kept before is still given and
  erased. `--telemetry-days N` erases what a console silent for so long sent (180), and `--telemetry-history-days N`
  bounds the history (365; 0 for no limit). With `rankings`, `/v1/sections` gives the week's rankings, of the games
  that `--rankings-accounts N` accounts or more (5) play, have or downloaded. The reference keeps it and applies every choice, but has no page that
  shows it: that is a product's work.
- `--export DIR` writes the library as a static library (SPEC.md § 21),
  with its chunk indexes.
- `--cors-origin ORIGIN` lets the pages of that origin read the server
  (SPEC.md § 2.5); `--deltas-max BYTES` bounds the files it cuts into chunks
  for differential updates (SPEC.md § 22); a larger file is cut into chunks of 4 MiB by `lantern-fixed-1`, for a
  client to check it as it comes.
- `--source URL[#SPKI]` names a mirror that holds the library and asks for a grant (SPEC.md § 19.7), by its base; again
  for more. `server/peer.py` stands in for one on a private network.
- JSON goes compressed when a client asks: with zstd from Python 3.14,
  whose standard library has it, and with **gzip only below 3.14** (never
  br): the suite then warns that a SHOULD (`L-2.1-1`) is not met, and the
  tests check both cases.
- `--heartbeat N` sets `limits.heartbeat` (5 to 60 seconds, 15 by default);
  `--test-heartbeat S`, for tests only, writes heartbeats more often than
  that, so that a run need not wait for one.
- [`server/peer.py`](../server/peer.py) is a reference peer: it shares the
  files of a folder that are its server's, by their SHA-256, with the
  holders of a grant. `--offline own`, `all` or `mirror` has it take permits as well, over HTTPS (§ 27.4): from its own
  account's devices, from all, or as a mirror; `--state FILE` lets it start again without its server.

`python3 -m unittest discover -s tests` runs the suite against it on a tiny
fictional library, over plain HTTP on loopback and over TLS, in a few
minutes, as the
`conformance` workflow does; the workflow then runs the suite against the
server twice, anonymously and with a token holding every scope, which
`tools/pair_for_ci.py` gets by pairing through `/pair` as a user would,
with a device key.

**[Test vectors](../vectors/)** give the bytes libraries must agree on:
signature bases and signatures of requests, homebrew signatures, SPKI
fingerprints, a server's icon, paths accepted and refused, `version_code` per profile,
requirements' decisions, an app's `requires` and `includes`, rating caps, encrypted backups and recovery
phrases, an app's own backups, grants and their sources, sync's merge rule, canonical JSON, the static layout,
chunks and their indexes, and one file from several servers;
`tools/make_vectors.py` writes them, and the tests check them against the
reference.
