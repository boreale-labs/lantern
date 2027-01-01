# Lantern — an open protocol for game library servers

Draft 0.12, 2026-12-31. Status: **draft**, open to change until 1.0 (Annex C says what it
waits for).
This text is licensed under [CC BY 4.0](LICENSES/CC-BY-4.0.txt).

Lantern lets a client (a homebrew on a console, or an app on a phone, a
computer or in a browser) browse a library server the user runs for their
own games, download games and homebrew from it with integrity checks, read
what it knows about each game, and keep save backups and cheats there. It
is a small REST/JSON contract, versioned so that a client and a server of
different ages keep working together. Its read routes also work as plain
files (§ 21), on a web host or a USB key. It is a protocol of its own: it owes
nothing to the protocols in use before it and keeps nothing for their sake.

Its core knows no platform: listing, downloads, pairing and errors work the
same for a Nintendo Switch, a phone or a computer. What differs from one
platform to another (the form of a game's id, its package formats, where
cheats, saves and homebrew go) is in that platform's profile, in Annex A.

The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT and MAY are used
as in RFC 2119 and RFC 8174, in capitals only. Each requirement has a stable
id written next to it in brackets, such as `[L-5.2-3]`: § 3.5 says how ids are
kept, and the conformance suite (§ 17) names the ones each of its checks
covers. Annex B is advice to client authors, without requirements; Annex D is a reading guide, a glossary and a checklist, and Annex E the list of the documents relied on, also without requirements.

## 1. Principles

1. **Small and fixed.** Few routes, fixed shapes, no query language. A server
   fits in a weekend; a client in a few hundred lines of C++.
2. **Versioned twice.** A major protocol version in the path (`/v1/`) for
   breaking changes; an integer `schema` in every document for the rest
   (§ 3).
3. **Declared, never guessed.** The server says what it offers (`features`)
   and for which platforms; the client says who it is (`User-Agent`) and
   which platform it runs on (`Lantern-Platform`). No header sniffing.
4. **A neutral core, a profile per platform.** Every app says its
   `platform`; its ids, versions and formats follow that platform's profile
   (Annex A). Nothing else in the core depends on a platform.
5. **Structured identity, verified content.** Every package has its title
   id, app id, type, integer version, size, format and SHA-256, and every
   download is checked against it. File names carry no meaning.
6. **Secure by default.** HTTPS everywhere (plain HTTP only on a local
   network, when the person asks for it, § 2.6), a key pinned at pairing on the
   LAN, a revocable token per device, bound to a key the device made. No
   password ever goes through the device. A homebrew writes only where its
   manifest says and the user allows.
7. **HTTP as it is.** Real status codes, `application/problem+json` errors,
   ranges, `ETag`, `Repr-Digest`, `Content-Digest`, HTTP Message Signatures.
8. **Nothing hidden, nothing intrusive.** No hardware identifier, no
   proprietary encryption, no server-driven change to the client's settings.

## 2. Transport

- HTTPS (RFC 9110 § 4.2.2). TLS 1.2 and 1.3 (RFC 8446) are the versions in use, the older ones being
  retired (RFC 8996), and RFC 9325 says how to set them up. A client MUST verify the certificate against its CA store, or
  against the key it pinned at pairing (§ 5.3), or, for a mirror its server names, against the fingerprint that server gives (§ 19.7). [L-2-1]
- Plain HTTP is for loopback addresses (`127.0.0.0/8`, `::1`), for testing, and for a server on a local
  network that its owner and the person using the client both chose to reach so (§ 2.6). A client MUST NOT speak
  plain HTTP to any other address than loopback, but to a server as § 2.6 allows, or to fetch a file by its
  SHA-256 from a mirror or a peer on a private network, as § 19 allows. [L-2-2] A server MUST NOT serve Lantern
  in plain HTTP on any other address than loopback, but as § 2.6 allows. [L-2-3]
- A client MUST NOT offer a protocol older than TLS 1.2, [L-2-9] and a server MUST NOT negotiate one (RFC 8996). [L-2-10]
- A client and a server SHOULD NOT narrow the key exchange groups of their TLS library, or its minimum
  version, so far that a hybrid post-quantum exchange (`X25519MLKEM768`, ML-KEM of FIPS 203 with X25519,
  `draft-ietf-tls-ecdhe-mlkem`) cannot be negotiated when the library offers it: an attacker who records the traffic today
  could read it if a quantum computer comes. [L-2-12] This text names no group: the library's defaults are
  the setting, and a client whose library has no such exchange says so in its documentation (not a
  failure of this text). Pinning a key (§ 5.3) authenticates the server, it does not keep the
  exchange secret: the two are not the same protection.
- A server that browsers reach in HTTPS from the internet SHOULD send `Strict-Transport-Security` (RFC 6797) with a
  `max-age` of 15552000 seconds (six months) or more, so that a browser never tries it in plain HTTP. [L-2-11]
- All routes live under a base path the server chooses (default
  `/api/lantern`), announced by discovery (§ 4.1) and the handshake (§ 4.2).
  Below, paths are relative to `<base>`.
- JSON bodies (RFC 8259) MUST be UTF-8 (RFC 3629), sent with `Content-Type: application/json`
  (errors: `application/problem+json`, § 12). [L-2-4]
- The client MUST send `User-Agent: <Name>/<version>`, but a client in a
  browser, whose browser writes it (Annex A.7). [L-2-5] It SHOULD send
  `Accept-Language` (§ 2.2). [L-2-6] It SHOULD send `Lantern-Platform`
  (§ 4.3), but a client in a browser, which names the platform it shows
  in the query instead (Annex A.7). [L-2-7]
- A client MUST send its token (§ 5) and its signatures only to the
  server's origin (scheme, host, port), never to another host a document
  points at. [L-2-8]

### 2.1 Compression and HTTP versions

- A server SHOULD offer `Content-Encoding` on its JSON responses, as the
  client's `Accept-Encoding` asks: `zstd` (RFC 8878) or `br` (RFC 7932),
  and `gzip`. [L-2.1-1] A client MAY ask for them; one that does not ask
  gets JSON as it is.
- A server MUST NOT apply a `Content-Encoding` to a file response (§ 6.6),
  whatever `Accept-Encoding` says: packages are compressed by their own
  formats already, and ranges and `Repr-Digest` are about the bytes as
  stored. [L-2.1-2]
- A response a server compresses MUST carry `Vary: Accept-Encoding`, and an
  `ETag` other than the uncompressed one's (RFC 9110 § 8.8.3). [L-2.1-3]
- A client sends its request bodies without `Content-Encoding`. The limits
  of § 13 apply to a document once decompressed.
- Lantern works the same over HTTP/1.1, HTTP/2 (RFC 9113) and HTTP/3 (RFC 9114); nothing in it
  depends on the version. A server MAY offer HTTP/2 through ALPN and a
  client MAY use it: one connection then carries a page, its titles and
  their images at once, and its header compression makes the headers every
  request repeats (`Authorization`, `Signature-Input`, `Lantern-Platform`)
  cheap. A signature covers `@target-uri` (§ 5.4), which HTTP/2's
  pseudo-headers give as HTTP/1.1's request line does.

### 2.2 Languages

The client's `Accept-Language` (RFC 9110 § 12.5.4) chooses the language of
the texts a server writes for people: a title's and a homebrew's `summary`,
`description` and `hint`s (§ 7.1, § 8), an error's `title` and `detail`
(§ 12), and the handshake's `motd` (§ 4.2).

- A server SHOULD answer in the best language it has for `Accept-Language`,
  and in English when it has none of them. [L-2.2-1]
- A document with such texts MUST say their language in its `language`
  (a title's, a homebrew's, a problem's, the handshake's). [L-2.2-2] Its
  response SHOULD also carry `Content-Language`. [L-2.2-3]
- Codes, field names and listed values (`code`, `kind`, `genres`, `state`)
  never change with the language.

### 2.3 Values

The forms every document and every route share, so that two readers never
read one value two ways:

- **JSON.** Every document is I-JSON (RFC 7493): UTF-8 without a byte order
  mark, no member name twice in one object, no unpaired surrogate, and
  every integer between −(2^53 − 1) and 2^53 − 1, written without a
  fraction or an exponent (`size` and `version_code` included). A server
  MUST write only such documents, and answer `400` to a request document
  that is not one. [L-2.3-1]
- **Times.** A time is RFC 3339's `date-time` in UTC, with `Z` and no
  offset: `2026-10-30T09:12:03Z`, or with a fraction of a second,
  `2026-10-30T09:12:03.250Z`. A date, such as a title's `release`, is
  `2026-03-14`. A server MUST write every time and date of its documents in
  these forms. [L-2.3-2] A reader MUST read a fraction of 1 to 9 digits
  where this text does not bound it (a sync item's `updated` has 3 at
  most, § 20.2). [L-2.3-3]
- **Digests in hex** are lower-case: `sha256`, `manifest_sha256`,
  `signer_sha256`, a save key's id, and the `{hex}` of a path (§ 19.3,
  § 19.4, § 21.1). A server MUST write them in lower case, and answer
  `404` to a route whose path holds a SHA-256 that is not 64 lower-case
  hex digits. [L-2.3-4] A reader compares them as they are, case included.
  A short fingerprint (§ 5.3), for people, is the only hex in upper case;
  the ids of a platform (Annex A) have their own forms.
- **Base64** is RFC 4648 § 4's, with its padding; **base64url**, § 5's,
  without it. Each field says which.
- **Canonical JSON**, where this text compares or hashes a value by its
  bytes (a sync item's value, § 20.4; a chunk index, § 22.1), is RFC
  8785's JSON Canonicalization Scheme: no space; the members of each object
  sorted by their names as UTF-16 code units; in strings, only `"`, `\`
  and the control characters escaped (`\b`, `\t`, `\n`, `\f`, `\r`, the
  others as `\u00xx`, in lower case), every other character as it is, in
  UTF-8; and numbers as ECMAScript writes them: an integer without a
  fraction or an exponent (`1.0` and `1` are both `1`, `-0` is `0`), any
  other in the shortest form that reads back the same number (`0.5`,
  `1e+21`, `1e-7`, but `100000000000000000000` and `0.000001`). A reader
  keeps a number as the document wrote it until it writes it so. The
  canonical forms of § 8.2, § 8.4 and § 19.3, spelled out where they are
  given, agree with it. Test vectors: `vectors/canonical-json.json`.
- **Text for people** (names, summaries, notes) is Unicode. A server SHOULD
  write it in Normalization Form C. [L-2.3-5] Where this text compares or
  searches names (`q`, § 6.2 and § 8.5; the paths of a manifest, § 8.2), it
  compares them by Unicode's canonical caseless match (The Unicode
  Standard § 3.13, D145: NFD, then default case folding, then NFD), so that
  `É` and `é`, or `ß` and `ss`, are the same; a server MUST compare them
  so. [L-2.3-6] Ids, codes, tokens, keys and listed values (a platform, a
  `kind`, a genre) are compared exactly, byte for byte.
- **Nothing** is an empty list, never an error: a listing that has nothing
  for its caller and its filters MUST answer `200` with `"items": []`,
  `"next": null` and, when it gives one, `"total": 0`. [L-2.3-7] A file
  may be empty: its `size` is 0, it has a SHA-256 like any other
  (`e3b0c442…`), and any `Range` of it gives `416` (RFC 9110 § 14.1.1).

### 2.4 Routes and queries

- A route's path is the one this text writes, below `<base>`, its segments
  percent-encoded as RFC 3986 says (the ids of this text need no encoding).
  A trailing `/` makes another path: `<base>/v1/apps/` is not a route, and
  gives `404`; `<base>/v1` and `<base>/v1/` are both the handshake. A
  server MUST NOT answer a route of this text with a redirect (`3xx`).
  [L-2.4-1] A client MUST NOT follow a redirect of a route, so that its
  token and its signatures go only where it sent them (§ 2). [L-2.4-2]
- Each query parameter is given once: a server MUST answer `400` to a
  request that gives one twice (`?type=base&type=dlc`). [L-2.4-3] A list is
  one parameter, its values comma-separated (`ids`, § 7.2).
- A parameter with an empty value is absent: `?platform=&type=` asks for
  every platform and every type, so that a client may fill in a template
  as this text writes it. A server MUST read it so. [L-2.4-4] It MUST
  ignore a parameter this text does not give for that route, so that a
  later version can add one; that version says how a client learns that a
  server reads it. [L-2.4-5]
- Every route that answers `GET` MUST answer `HEAD` as it answers `GET`:
  the same status and headers, without a body (RFC 9110 § 9.3.2).
  [L-2.4-6] But a pairing's poll (§ 5.2), which a `HEAD` would not
  collect, and the event stream (§ 18.1), which never ends, MAY answer
  `HEAD` with `405`.
- A request document is sent with `Content-Type: application/json`, a
  `charset=utf-8` parameter allowed. A server MUST answer `400` to a
  route's document of another type. [L-2.4-7]

### 2.5 Browsers

A client in a web browser (Annex A.7) reads a server of another origin
only as the browser's CORS rules let it (the WHATWG Fetch standard): the
server names the origins whose pages may read its answers, and before any
request that is not a simple one, the browser asks first with a
**preflight**, an `OPTIONS` request that carries no token. Nearly every
Lantern request needs one: a request with a token, a signature, a JSON
body, `Lantern-Platform`, `Accept-Schema`, `If-None-Match`, `If-Match` or
`Upload-Offset`, and every `PUT`, `PATCH` and `DELETE`. Only a `GET` or a
`HEAD` without them, with at most `Accept`, `Accept-Language` and a single
`Range`, goes without one.

- A server SHOULD let its owner name the origins whose pages may read it
  (`https://app.example.org`), or every one (`*`), and allow none until
  they do. [L-2.5-1]
- To a request whose `Origin` it allows, on a route of this text
  (`/.well-known/lantern`, and every route below `<base>`), a server MUST
  answer, errors included, with `Access-Control-Allow-Origin`, that origin
  (then with `Vary: Origin`) or `*`, and with `Access-Control-Expose-Headers`
  naming the headers of this text that a page reads: `Date`, `ETag`,
  `Content-Range`, `Accept-Ranges`, `Repr-Digest`, `Retry-After`,
  `WWW-Authenticate`, `Accept-Signature`, `Upload-Offset`, `Upload-Length`,
  `Lantern-Chunk-Size`,
  `Allow`, `Deprecation`, `Sunset` and `Link`, [L-2.5-2] and `Lantern-Pace`
  where it sends it (§ 6.7).
- To a preflight of such a request (`OPTIONS` with
  `Access-Control-Request-Method`), whatever its route, a server MUST
  answer `204` without asking for a token, with `Access-Control-Allow-Origin`
  as above, `Access-Control-Allow-Methods` naming the method asked (or
  `GET, HEAD, POST, PUT, PATCH, DELETE`), and `Access-Control-Allow-Headers`
  naming one by one each header asked that this text gives a client:
  `Authorization`, `Content-Type`, `Content-Digest`, `Signature`,
  `Signature-Input`, `Accept-Schema`, `Lantern-Platform`, the headers of a
  backup (§ 9.2, § 9.4, § 9.5, § 9.6), `Upload-Offset`, `If-Match`, `If-None-Match`,
  `If-Range`, `Range` and `Last-Event-ID`, [L-2.5-3] and `Lantern-Queue`
  with the family `queue` (§ 25). The Fetch standard's
  `*` does not cover `Authorization`, which is named. A server SHOULD give
  `Access-Control-Max-Age`, of 600 seconds or more, so that a page does
  not ask before each request. [L-2.5-4]
- Credentials go in `Authorization` alone (§ 5.1). A server MUST NOT send
  `Access-Control-Allow-Credentials`, set a cookie on a route of this
  text, or take a token or any credential from a cookie. [L-2.5-5] A page
  thus sends a server nothing its browser keeps for it, and a page of
  another origin borrows nothing of the user's.
- To an origin it does not allow, a server sends none of these headers:
  the browser keeps its answer from the page. It answers the request
  itself as it would without `Origin`, and an `OPTIONS` that is not a
  preflight of an origin it allows with `405`.
- A server on a private network MAY answer a preflight that carries
  `Access-Control-Request-Private-Network: true` with
  `Access-Control-Allow-Private-Network: true`, for an origin it allows,
  as some browsers ask before a public page reads a private address.

### 2.6 Plain HTTP on a local network

A server at home often has no certificate. Its owner may let it answer in
plain HTTP on the local network, and a person may choose to reach it so,
knowing what it costs. Whoever is on that network can read all that passes:
the catalogue, the messages, saves that are not encrypted, a pairing code, a
token. Whoever can change it does more: responses are not signed, so they
choose what the device downloads and installs, digests included, and at
pairing they may put their own key in the place of the device's. No warning
protects from that: it is the risk the person takes. HTTPS stays what a
server offers; this is an exception, off until someone asks for it, and a
client MAY never offer it.

**A local network address** is one of `10.0.0.0/8`, `172.16.0.0/12`,
`192.168.0.0/16` (RFC 1918), `100.64.0.0/10` (RFC 6598), `fc00::/7`
(RFC 4193), `fe80::/10`, or of loopback. An IPv4-mapped IPv6 address
(`::ffff:0:0/96`) is judged by the IPv4 address it holds. No other address
is one: not a public address, not `169.254.0.0/16` (a link between two
devices, § 19.8), not the unspecified, a multicast or the broadcast address.
What counts is the address that a connection is made to, never a name: a
name in `.local` (RFC 6762) proves nothing by its form, and a public name
that resolves to a local address is local for that connection. Test vectors:
`vectors/server-addresses.json`.

**The client.**

- A client MUST NOT speak plain HTTP to a server unless the person chose it
  for that server. [L-2.6-1] Before the choice, it MUST warn that others on
  the network can read what passes and change what the device downloads and
  installs. [L-2.6-2] The person MUST be able to refuse, and refusing is what
  happens when they choose nothing. [L-2.6-3]
- A choice is for one connection, or kept for one host and port. A client
  MUST NOT carry it to another host or port, which asks again. [L-2.6-4] It
  MUST let the person withdraw a kept choice. [L-2.6-5] It SHOULD show,
  wherever it shows that server, that the connection is not encrypted.
  [L-2.6-6]
- A client MUST check, at each connection, the address it connects to, and
  send nothing over plain HTTP to one that is not a local network address,
  whatever was chosen. [L-2.6-7] It resolves the name, checks the address,
  and connects to that very address, so that a name that changes between the
  two changes nothing.
- A client MUST take a plain HTTP address of a server only from what the
  person typed: never from discovery, from an invitation's link or QR code,
  from a companion, from a document or from a redirect. [L-2.6-8]
- A client MUST NOT follow a redirect to a plain HTTP address, whatever the
  request and the scheme it left. [L-2.6-9]
- A client MUST NOT try plain HTTP by itself, because HTTPS failed or does
  not answer. [L-2.6-10] A token and a device key got over HTTPS MUST NOT be
  used over plain HTTP. [L-2.6-11] Reaching in plain HTTP a server that was
  paired in HTTPS takes all of the above again: the person types the address,
  is warned, chooses, and pairs anew, with a new key.
- Over plain HTTP, a client MUST pair with a device key and sign its requests
  (§ 5.4). [L-2.6-12] It MUST NOT send a bearer-only token. [L-2.6-13] It MUST
  NOT pair with a server whose `features.signatures` is 0. [L-2.6-14] Next to
  the pairing code, where the server's fingerprint would be (§ 5.3, there is
  none here), it MUST show the short fingerprint of its own key, the one of
  § 5.3's form over its 32 bytes, for the person to compare with the one the
  server shows. [L-2.6-15]

**The server.**

- A server MUST NOT serve Lantern in plain HTTP on a local network unless its
  owner turned that on: it is off by default. [L-2.6-16] While it is off, or
  to an address that is not a local network address, it MUST answer a plain
  HTTP request from another device with `403` `https_required`, pairing
  included. [L-2.6-17]
- Behind a reverse proxy, the scheme and the address of a request are those
  its client used, which the server learns from a proxy its owner told it to
  trust. A plain HTTP request that carries `Forwarded` or `X-Forwarded-For`
  from any other sender MUST be refused the same way. [L-2.6-18]
- Over plain HTTP, a server MUST NOT issue a token without a device key:
  `400` `key_required`. [L-2.6-19] It MUST NOT accept a bearer-only token:
  `401` `signature_required`. [L-2.6-20] It MUST NOT take a password, but
  from loopback. [L-2.6-21] Its approval page shows the short fingerprint of
  the device's key, as the list of pairings does (`key`, § 5.7), and that
  page MUST show it before the person approves. [L-2.6-22]
- A server whose plain HTTP is on SHOULD tell its owner that it is, where
  they administer it. [L-2.6-23]
- Discovery (§ 4.1) gives an HTTPS port: a server that has none MUST NOT
  answer it, or advertise itself with DNS-SD. [L-2.6-24]

Nothing of this section changes what a mirror, a peer (§ 19) or a static
library (§ 21) may do, nor a client in a browser (Annex A.7).

## 3. Versions

### 3.1 Protocol version

The major version is in the path: `<base>/v1/…`. It changes only for a
break that `schema` cannot express. A server lists the versions it serves
(`versions` in § 4.2) and SHOULD keep an old major version while clients
still call it. [L-3.1-1]

### 3.2 Document schema

Every JSON document a server returns, and every document a client sends,
MUST have an integer `schema` at its top level. [L-3.2-1]

- Adding a field keeps `schema`. A field that changes meaning, unit or type,
  or disappears, makes it go up.
- A reader MUST ignore fields it does not know. [L-3.2-2]
- A reader that gets a `schema` higher than it knows MUST treat the document
  as absent (the feature is unavailable), not as an error. [L-3.2-3] It
  MUST NOT write it back. [L-3.2-4]
- Every document has a JSON Schema in `schemas/v1/` (2020-12), with an
  example in `examples/v1/`. The schemas describe schema 1 and allow fields
  they do not list, as a reader must. A server's documents MUST be valid
  against them. [L-3.2-5]
- Each schema's `$id` is its stable address,
  `https://lantern.boreale.dev/schemas/v1/<name>.json` (`apps.json`,
  `common.json`…), where the site serves it: the address of a schema of
  `/v1/` never changes, and each release of this text (§ 3.6) carries the
  same files.
- A server MUST answer a request document of a `schema` it cannot read with
  `422` `unsupported_schema` (§ 12). [L-3.2-6]
- `features` (§ 4.2) gives, per family, the `schema` the server writes; a
  client MAY send `Accept-Schema: <family>=<n>, …` to ask for an older one,
  which a server SHOULD honour while it still can write it. [L-3.2-7]

### 3.3 Extensions

Fields and routes of a vendor's own begin with `x-<vendor>-` (field) or
live under `<base>/x/<vendor>/` (routes). Clients ignore them unless they
know them.

### 3.4 Deprecation and sunset

A route, a query parameter or a family's older `schema` that is going away
is announced on the responses that use it, with two headers:

```http
Deprecation: @1793318400
Sunset: Sun, 01 Aug 2027 00:00:00 GMT
Link: <https://lantern.boreale.dev/spec/#34-deprecation-and-sunset>; rel="deprecation"
```

`Link` is the one of RFC 8288.

- `Deprecation` (RFC 9745): since when it is deprecated, a Structured
  Fields date (`@` and Unix seconds). A server MUST send it on every
  response of a route, or in a schema, that it has deprecated. [L-3.4-1]
- `Sunset` (RFC 8594): the HTTP date after which it may stop answering. A
  server SHOULD send it once it knows that date. [L-3.4-2] It MUST NOT stop
  a deprecated route or schema before its `Sunset`. [L-3.4-3]
- An older schema stays served while clients read it: a server MUST keep
  writing it to the clients that ask for it with `Accept-Schema` (§ 3.2)
  at least until its `Sunset`. [L-3.4-4]
- A `Link` with `rel="deprecation"` MAY point at a page that says what
  replaces it.
- A client SHOULD record a `Deprecation` it gets where its developers will
  see it (a log, a report), and move to what replaces it before the
  `Sunset`. [L-3.4-5]

### 3.5 Changes and proposals

How the text changes:

1. A change starts as an issue with the repository's **Proposal** template:
   the problem, with a real case; the change (routes, fields, codes, the
   sections it touches); its effect on `schema`; how the conformance suite
   checks it; and what a client or a server that ignores it does.
2. Once it is agreed, one pull request changes SPEC.md, the schemas and
   their examples, `openapi.yaml`, the test vectors (§ 17), the suite and
   the reference server together, so that the suite never lags behind the
   text. The text's version and date go up, and its section "Changes" says
   what changed.
3. Its effect on versions:
   - an addition (a field, a route, a code, a value of a list a reader is
     told to tolerate, such as a `kind` or a genre) keeps `schema` and
     `/v1/`;
   - a field that changes meaning, unit or type, or disappears, raises the
     document's `schema`: the server writes the new one, and the old one,
     marked deprecated (§ 3.4), to the clients that ask for it;
   - a break `schema` cannot express (a route's meaning, the
     authentication) is a new major version, `/v2/`, served next to `/v1/`
     (§ 3.1).
4. Requirement ids: `L-<section>-<n>`, given once. A requirement keeps its
   id when its words or its place change; a new one takes the next free
   number of its section; the id of one that goes is never given again.

Until 1.0, the drafts keep `/v1/` and `schema` 1: a draft may still change
a shape another draft wrote, and its section "Changes" says so.

### 3.6 Releases

Each version of this text is released on the repository, by a tag
`spec-v<version>` (`spec-v0.9`): its release holds SPEC.md, the schemas,
their examples, the test vectors, `openapi.yaml` and the conformance suite,
each as an asset of its own and all in one zip, with their SHA-256 sums in
`SHA256SUMS`. GitHub attests that each asset was built from that tag by the
repository's release workflow (a build provenance attestation, SLSA). To
check an asset:

```sh
gh attestation verify lantern-0.9.zip --repo boreale-labs/lantern
sha256sum --check --ignore-missing SHA256SUMS
```

An implementation names the version it follows, and the suite of that
release checks it (§ 17).

## 4. Discovery, handshake and platforms

### 4.1 On the LAN

Lantern has its own discovery, on UDP port **47115**:

- The client sends the datagram `{"schema":1,"lantern":"discover"}` to port
  47115 as a directed broadcast (the subnet's broadcast address, such as
  `192.168.1.255`: some consoles drop `255.255.255.255`).
- A server answers unicast, to the datagram's source, with:

  ```json
  {"schema": 1, "lantern": "server", "uid": "6f1c2a8e-…",
   "name": "Living room shelf", "port": 443, "base": "/api/lantern",
   "versions": [1]}
  ```

- The server's address is the reply's source address; `port` is its HTTPS
  port, `base` and `versions` as in the handshake (§ 4.2). A server's reply
  MUST give the `uid`, `base` and `versions` of its handshake, and the port
  it answers HTTPS on. [L-4.1-1]
- Each datagram is UTF-8 JSON of at most 1200 bytes. A server answers only a
  request it can read (§ 3.2) and stays silent otherwise. It SHOULD answer
  only addresses of its own networks. [L-4.1-2] It SHOULD answer the same
  address 10 times a second at most, and stay silent beyond. [L-4.1-3]
- A server SHOULD also advertise itself with DNS-SD (RFC 6763) over
  multicast DNS (RFC 6762) as `_lantern._tcp`, with the TXT keys
  `uid=<uid>`, `path=<base>` and `v=1` (the versions, comma-separated).
  [L-4.1-4] The reference server does, with the standard library alone; a
  client that cannot read multicast DNS uses the datagram.
- A datagram with `"peers": true` also asks the consoles that share files
  (§ 19.5); a server answers it as any other. A peer's reply carries the
  fingerprint of its certificate, which a client pins (§ 19.6).
- Discovery is a hint: it finds an address and a name, nothing more. A
  reply proves nothing, and a client MUST trust a server only through TLS
  and pairing (§ 5). [L-4.1-5]

### 4.2 Handshake

`GET /.well-known/lantern` (at the origin's root, a well-known URI, RFC 8615) and `GET <base>/v1/` MUST
return the same document, but for a `retry` drawn each time (§ 4.4), with or
without a token. [L-4.2-1]

```json
{"schema": 1,
 "uid": "6f1c2a8e-…",
 "name": "Living room shelf",
 "software": {"name": "ExampleShelf", "version": "2.7.0"},
 "base": "/api/lantern",
 "versions": [1],
 "platforms": ["switch", "android"],
 "motd": "New this week: two co-op games.", "language": "en",
 "about": {"provider": "Camille", "text": "The family's game shelf.",
           "icon": {"url": "<base>/v1/server/icon/9f2c….png", "sha256": "9f2c…",
                    "type": "image/png", "width": 256, "size": 18234},
           "website": {"url": "https://games.example.org/", "external": true},
           "account_url": "https://shelf.example.org/account"},
 "account": {"name": "lea", "state": "active", "scopes": ["library", "saves", "account", "messages"],
             "bound": true, "rating_cap": {"age": 12}},
 "features": {"library": 1, "titles": 1, "changes": 1, "sections": 1,
              "homebrew": 1, "saves": 1, "cheats": 1, "requests": 0,
              "pairing": 1, "signatures": 1, "admin": 0, "events": 1,
              "peers": 1, "sync": 0, "encrypted_saves": 1, "deltas": 1,
              "account": 1, "messages": 1, "app_backups": 0,
              "telemetry": 0, "pickups": 0, "queue": 1, "offline": 1,
              "companions": 0, "groups": 0},
 "pages": ["title"],
 "auth": {"bearer_only": true, "skew": 300},
 "peers": {"key": "<base64 of 32 bytes>", "grant_lifetime": 600},
 "offline": {"lifetime": 604800, "peers": true},
 "limits": {"page_size": 500, "save_body": 8388608,
            "save_size": 1073741824, "saves_kept_per_title": 10, "save_lineage": true, "saves_total_size": 2147483648,
            "heartbeat": 15, "event_streams": 2, "wait": 60,
            "activity_days": 30, "message_size": 2048,
            "messages_per_minute": 10, "messages_per_day": 100,
            "messages_kept": 500, "message_days": 90}}
```

- `uid`: a UUID that never changes for this server. A client uses it to
  recognise the same server on the LAN and on the WAN, and to find the key
  it pinned (§ 5.3). A server MUST make it a random UUID, version 4 or 7,
  written in lower case as RFC 9562 § 4 gives it, never one made from a
  hardware address (versions 1 and 6): § 1 keeps hardware identifiers out. [L-4.2-9]
- `platforms`: the platforms the server has something for (§ 4.3). It MUST
  list every platform of an app, a homebrew or a cheat set it serves, and
  be the same for every caller. [L-4.2-2]
- `motd`, optional: a message for people, in `language` (§ 2.2).
- `about`, optional: how the server presents itself, below.
- `maintenance`, optional: that the server is in maintenance, or soon will be
  (§ 4.4).
- `pages`, optional: the pages that a web site may link to, `title` and `share` (§ 24). It MUST be the same for
  every caller; [L-4.2-18] a reader skips a name it does not know.
- `account.state`: `anonymous` (no token), `active`, or `frozen` (this
  access is suspended, § 5.11). Without a token, the
  handshake MUST answer `200` with `account.state` `anonymous`. [L-4.2-3]
- `account.suspension`, optional, with `frozen` alone: why the access is
  suspended and until when (§ 5.11).
- `account.scopes`: what this caller may do: `library`, `saves`,
  `cheats`, `cheats.write`, `requests`, `admin`, `sync.read`, `sync.write`,
  `account`, `messages`, `app_backups`, `pickups`, `groups`. `library` covers every read of the catalogue: apps, titles and
  homebrew. A later version adds scopes: a reader MUST ignore one it does not
  know, in any document that lists some, and read the rest. [L-4.2-10]
- `account.bound`: whether the caller's token is bound to a device key
  (§ 5.4); `account.rating_cap`: the rating cap its token carries, if any
  (§ 5.6).
- `features.<family>`: the `schema` the server writes for that family, or
  `0` when it does not offer it **to this caller**. [L-4.2-4] A family that is
  absent is at 0: the server is older than it. `pairing` and
  `signatures` MUST be the same for every caller, anonymous included:
  whoever can reach the server can ask to pair. [L-4.2-5]
- `auth` (§ 5.4): `bearer_only`, whether the server still issues and takes
  tokens that no key binds; `skew`, how many seconds a signature's
  `created` may differ from the server's clock.
- `limits`: `page_size`, the most items on a page (§ 6.2), 1 to 1000; with `saves`,
  `save_body`, the largest save a single request takes (§ 9.2),
  `save_size`, the largest save at all (§ 9.3),
  `saves_kept_per_title`, how many backups the server keeps per title,
  platform and account before it drops the oldest (§ 9.1), `save_lineage`,
  `true` where it keeps what each backup was made from (§ 9.6), and
  `saves_total_size`, the most bytes an account's backups take in all; with `events`,
  `heartbeat`, `event_streams` and `wait` (§ 18.4); with `sync`,
  `sync_items` (§ 20.5); with `account`, `activity_days` (§ 5.8);
  with `messages`, and to a caller with the scope `admin` when the server has
  messages, `message_size`, `messages_per_minute`, `messages_per_day`,
  `messages_kept` and `message_days`, and what a message may hold beyond a
  text, where the server takes it: `message_levels`, `message_displays`,
  `message_actions`, `message_rich`, `message_image` and `message_views`
  (§ 5.9); with `app_backups`,
  `app_backup_size`, `app_backups_kept` and, where it takes no new one,
  `app_backups_new` at `false` and, where it asks what they hold,
  `app_backup_parts` (§ 9.5); with `saves`, where it takes no new one,
  `saves_new` at `false` (§ 9.1); with `groups`, where it takes no new
  member, `groups_new` at `false` (§ 28); with `telemetry`, `telemetry_size`,
  `telemetry_days` and, where a history has an end, `telemetry_history_days`,
  and with the use `rankings`, `rankings_accounts` (§ 5.10); with `pickups`,
  `pickup_days`, `pickups_per_console` and `pickups_per_account` (§ 23.3).
- `telemetry`, with the family `telemetry`: the sections the server wants, and
  what it does with them (§ 5.10).
- `asks`, optional: what the server proposes to every device, and what it
  requires of it before it pairs (§ 5.10, § 5.12). It MUST be the same for every
  caller, with or without a token. [L-4.2-19]
- `peers`, with the family `peers`: the public key of the server's grants
  and their lifetime (§ 19.3). `offline`, with the family `offline`: how long a
  permit is good, and whether consoles take them (§ 27). `static`, in a static
  library's handshake only (§ 21.2).
- A call without a token to a private server returns the document with
  `account.state` `anonymous` and every feature at 0 but `pairing` and
  `signatures`, so a client can show the server's name and pair. A frozen
  account's handshake has every feature at 0 but those two, and `messages`
  where the server keeps them open (§ 5.11). A wrong token
  MUST give `401` here as elsewhere (§ 5.1): only its absence gives that
  document. [L-4.2-6]
- A route of a family at 0 MUST answer `404` (the server does not offer it)
  or `401`/`403` (not to this caller), never `2xx`, but for the sign-out of a
  frozen account's device (§ 5.8). [L-4.2-7] A route of a
  family above 0 MUST answer as this text says. [L-4.2-8]

**What a server says of itself.** `about` is for the screen where a user
signs in and for a client's credits ("Library provided by Camille"). Each of
its fields is optional, and so is the whole:

- `provider`: who runs the server, a name for people; `text`: a few words
  about it, in the handshake's `language` (§ 2.2).
- `icon`: the server's logo: `url`, on the server's origin; `sha256` and
  `size`, of its bytes; `type`, `image/png` or `image/jpeg`; `width`, the side
  of the square, in pixels.
- `website`: `{"url", "external": true}`, a page elsewhere; `account_url`: the
  page where a person signs in to their account on this server. Both are HTTPS.

Its rules:

- `about` MUST be the same for every caller, but for the language of its
  `text`, and with or without a token. [L-4.2-11] Whoever reaches the server
  thus reads it: a server MUST publish in it only what its owner chose to,
  never a name or an address it found by itself (an account's, the
  system's). [L-4.2-12]
- The icon MUST be a PNG or a JPEG, not animated, square, of 64 to 512 pixels
  a side and 256 KiB at most, as its `type`, `width`, `size` and `sha256`
  say. [L-4.2-13] The server MUST serve it without asking for a token, at an
  address of its origin that holds its SHA-256, [L-4.2-14] so that it is
  cached as § 14 says (`L-14-5`).
- A client that shows the icon MUST read no more than `size` bytes, 256 KiB
  at most, and check its SHA-256, its real format and its dimensions before
  it decodes it. [L-4.2-15] When anything differs, or the icon does not come,
  it shows something of its own instead, such as the name's initial, and no
  error. Test vectors: `vectors/server-icon.json`.
- A name and a logo prove nothing: anyone can copy them. A client MUST NOT
  present them as a verification of the server, and keeps the fingerprint
  shown where § 5.3 asks for it. [L-4.2-16]
- A client MUST open `website` and `account_url` only when its user asks, and
  send them no token or signature. [L-4.2-17]
- Discovery (§ 4.1) carries none of this: a client reads the handshake.

### 4.3 Platforms

A platform is a lower-case name: 1 to 32 letters, digits and `-`, starting
with a letter or a digit. The names are those of
[Atlas](https://github.com/boreale-labs/Atlas) where Atlas has one (`switch`,
`steam`, `gog`, `xbox`); for the others, this text adds `3ds` (the New
Nintendo 3DS and the 3DS family), `vita` (PlayStation Vita), `ps4`,
`android`, `ios` (iOS, iPadOS and tvOS), `windows`, `macos`, `linux` (any
Linux system, a computer or a handheld, whatever its distribution: there is
no name per distribution) and `web` (a client in a web browser, which
installs nothing: Annex A.7). A later version adds names to this list; a
vendor's own begins with `x-<vendor>-`.

- Every app (§ 6.1), title (§ 7), homebrew (§ 8), save (§ 9) and cheat set
  (§ 10) carries its `platform`.
- A client says its own platform with the header
  `Lantern-Platform: <name>` on every call, as § 2 asks (`L-2-7`).
- With the header, a server MUST answer for that platform only: the apps'
  listing, what is missing (§ 6.3), changes (§ 6.4), sections, titles,
  homebrew, saves and cheats list and read only what is of that platform;
  anything else is `404`. [L-4.3-1] A platform the server does not serve
  MUST give empty lists, not an error. [L-4.3-2] A name that is not a
  platform name MUST give `400`. [L-4.3-3]
- Without the header, a server answers for every platform, but where a
  route needs one: `POST <base>/v1/apps/missing` (§ 6.3),
  `POST <base>/v1/homebrew/updates` (§ 8.5) and the routes that write a save
  (§ 9) MUST give `400` without a platform. [L-4.3-4] A route that names a
  `title_id` or a homebrew `id` known on several platforms MUST give `400`
  too, until the client names the platform. [L-4.3-8]
- `?platform=<name>` on a listing (or on a route that needs a platform)
  MUST override the header. [L-4.3-5]
- Responses that depend on the platform SHOULD carry
  `Vary: Lantern-Platform` (§ 14). [L-4.3-6]
- A platform's profile (Annex A) says what the core leaves open. On a
  platform with no profile yet (Annex A.8), a server MAY serve apps and
  homebrew under the core's rules alone; a client MUST NOT install
  anything of a platform it has no profile for. [L-4.3-7] The same holds
  for what a profile leaves out: Linux's has no apps yet (Annex A.6), so a
  client installs none of them.

### 4.4 Maintenance

A server that is being worked on (moved, updated, restored) can say so, before
it starts and while it lasts, so that a client tells its user in plain words,
keeps what it holds, and goes on by itself afterwards. The handshake (§ 4.2)
says it, in `maintenance`, which is absent the rest of the time:

```json
"maintenance": {"active": true,
                "start": "2026-12-28T21:00:00Z", "end": "2026-12-28T22:30:00Z",
                "text": "The shelf moves to a larger disk tonight.",
                "open": ["events", "peers"], "retry": 412}
```

- `active`: `true` while it lasts; `false` when it is only planned.
- `start`: when it starts or started. It MUST be there when `active` is
  `false`. [L-4.4-1]
- `end`, optional: when the server expects to be back. It is no promise.
- `text`, optional: a few words for people, 512 bytes at most, in the
  handshake's `language` (§ 2.2).
- `open`, optional, with `active` at `true`: the families of `features` that
  this caller may go on using. Without it, none.
- `retry`, with `active` at `true`: in how many seconds the client asks again,
  1 to 3600.

**What a server does.** An older server sends none of this.

- During a maintenance, the handshake MUST still answer `200`, with
  `maintenance`, and with the `account`, `features` and `limits` it would give
  outside of it: a family that waits keeps its number, so that no client reads
  it as gone. [L-4.4-2]
- A route of a family that is not in `open` MUST answer either as usual or
  `503` `maintenance` (§ 12), with `Retry-After` and, in the problem document,
  the member `maintenance` as the handshake gives it to this caller, whose
  `retry` is the seconds of `Retry-After`. [L-4.4-3] A client that knows
  nothing of maintenance thus meets a `503` like another.
- A caller who would get `401`, `403` or `404` outside of a maintenance SHOULD
  get it during one too. [L-4.4-4] But a server that cannot tell (its accounts
  are being restored) MUST answer `503`, on the handshake too, and never
  `401`: a client told that its token is worth nothing asks its user to pair
  again. [L-4.4-5]
- `text` and a planned maintenance are for the people of the server: it MUST
  give them only to a caller to whom it offers a family beyond `pairing` and
  `signatures`. [L-4.4-6] Another one reads `active` and `retry` at most.
- An `end` MUST be after `start` and still to come when it is sent: a
  maintenance that lasts longer than planned gives a new `end`, or none.
  [L-4.4-7]
- `retry` MUST be 1 to 3600, [L-4.4-8] and SHOULD be drawn at random for each
  answer, over a minute at least and longer with many devices; when `end` is
  near, it falls after it. [L-4.4-9] A thousand consoles then come back
  one after the other, and find soon enough a server that is back early.
- A server SHOULD NOT cut the files it is sending when the maintenance starts:
  it lets them end, the next ranges of a file that the caller had begun
  included, until a moment that its owner sets. [L-4.4-10] After it, `503`.
- A maintenance SHOULD NOT outlive its owner's attention: it ends by itself, at
  its `end` or after a length its owner knows, and a restart of the server
  neither ends it nor makes it longer. [L-4.4-11] Its owner's own way to end it
  MUST NOT need a route that the maintenance closes. [L-4.4-12] A server MAY
  leave everything `open` to the scope `admin`, so that its owner looks before
  the others come back.
- With `events`, it SHOULD send the event `maintenance` (§ 18.2) when one is
  planned, changed, begun, ended or called off. [L-4.4-13]

With `peers` in `open`, the server still gives grants, and its mirrors (§ 19.7)
serve files that the client knows already. A mirror or a peer goes on without
its server for as long as a grant lasts. A static library (§ 21) has no
maintenance.

**What a client does.**

- A client MUST read as absent a `maintenance` that is not an object, whose
  `active` is not a boolean, or that is planned without a `start` it can read,
  and leave out any other field that is not of its form, an `end` that is past
  or not after `start` included. [L-4.4-14] A `retry` left out of an active one
  is read as 600.
- A maintenance is no failure: a client MUST NOT forget, because of it, a
  token, a pinned key, its queue or the library it keeps, nor present it as an
  error. [L-4.4-15] It shows the library it keeps, and says until when.
- While `active`, it MUST NOT call a family that is not in `open` before
  `retry` seconds have passed, unless its user asks to try again;
  [L-4.4-16] then it reads the handshake first, once for all that waits.
  [L-4.4-17] A download under way goes on for as long as the server answers it.
- What waits SHOULD go on by itself when the maintenance is over, downloads
  from where they stopped (Annex B.4). [L-4.4-18]
- It shows `text` as a text of the server: bounded, without control
  characters, and with nothing in it that opens.
- A `503` with the code `maintenance` and without the member is read as
  `active`, with the `Retry-After` as `retry`.

Advice in Annex B.21. Test vectors: `vectors/maintenance.json`.

## 5. Authentication and access

### 5.1 Tokens

- Every authenticated call sends `Authorization: Bearer <token>` (RFC 6750),
  signed when the token is bound to a key (§ 5.4). There is no other
  scheme: a server MUST refuse a password and HTTP Basic, on any route, and
  never ask for them. [L-5.1-1]
- A token is opaque to the client and has at least 128 bits of entropy.
  [L-5.1-2] The server MUST keep only a hash of it. [L-5.1-3] It gives one
  per device, with the scopes the user approved (§ 5.2), and MUST let the
  user list and revoke them. [L-5.1-4] A token MAY expire.
- A missing token where one is needed, or an unknown, revoked or expired
  one, MUST give `401` with `WWW-Authenticate: Bearer` (and
  `error="invalid_token"` when a token was sent). So does an
  `Authorization` of another scheme. [L-5.1-5] A valid token without the
  scope MUST give `403` `forbidden`; one of a frozen account, `403`
  `account_frozen`, but on the routes that § 5.11 leaves open. [L-5.1-6]
- A token never holds a scope its account does not hold: an account's
  scopes cut back, its tokens' are too.
- A public server answers calls without a token, as the account
  `anonymous` (§ 4.2), for the scopes it gives everyone.

### 5.2 Pairing (feature `pairing`)

How a device gets its token, modelled on the OAuth device flow (RFC 8628)
without OAuth's other parts. A private server MUST offer it. [L-5.2-1] A
public one MAY, for what it gives beyond anonymous calls.

1. `POST <base>/v1/pairing` `{"schema":1, "device":"Lea's Switch",
   "scopes":["library","saves"], "key":{"alg":"ed25519",
   "public_key":"<base64>"}}`, without a token → `200` `{"schema":1,
   "code":"KQ4M-7TXD", "verify":"https://shelf.example.org/pair",
   "verify_complete":"https://shelf.example.org/pair?code=KQ4M-7TXD",
   "poll":"<base>/v1/pairing/p_…", "interval":5, "expires":600}`. `key`
   is the device's public key (§ 5.4); `invitation`, a code of an
   invitation (§ 5.5); `app`, the client's own name and version,
   `{"name":"ExampleShelf", "version":"2.7.0"}`; `agreed`, what its user
   agreed to of what the server requires (§ 5.10); `agreed_services`, the
   services its server requires that they agreed to (§ 5.12). The last five
   are optional.
2. The device shows the code, the address `verify`, and the short
   fingerprint of the server's key (§ 5.3). The user opens `verify` on
   another device, signs in there by the server's own means, enters the
   code, compares the fingerprint, and approves the device and its scopes.
   Approval happens only on the server's side: its web page, or an admin's
   device through § 5.7. It MUST NOT happen through the device that pairs:
   no password goes through it. [L-5.2-2]
3. The device polls `GET poll` every `interval` seconds. The server MUST
   answer `202` while waiting, then `200` `{"schema":1, "token":"et_…",
   "scopes":[…], "bound":true}` once, and `410` when refused, expired,
   already collected or unknown. [L-5.2-3] The scopes MUST be those
   approved, at most those asked for and those of the account. [L-5.2-4]
   `expires`, when present, is the token's lifetime in seconds;
   `rating_cap`, the cap the token carries (§ 5.6). A pairing that sent a
   `key` polls with signed requests (§ 5.4).
4. Later calls send `Authorization: Bearer et_…` (§ 5.1), signed (§ 5.4).

- The code MUST use the alphabet `23456789ABCDEFGHJKLMNPQRSTUVWXYZ` (no
  `0`, `O`, `1` or `I`), have 8 to 32 symbols (at least 40 bits), and be
  shown in groups of 4 joined by `-`. [L-5.2-5] A server MUST read a code
  the user types, on its page or through § 5.7, ignoring case, spaces and
  dashes: `kq4m 7txd` is `KQ4M-7TXD`. [L-5.2-14]
- `interval` is 1 to 60 seconds.
- A code MUST expire within 10 minutes (`expires`, in seconds, at most
  600). [L-5.2-6] The poll address MUST be unguessable (at least 128 bits)
  and give the token once. [L-5.2-7]
- The server MUST limit pairing requests per address and attempts at a
  code: beyond them it answers `429` `slow_down` with `Retry-After`.
  [L-5.2-8] It SHOULD answer `429` `slow_down` to polls more often than
  `interval`. [L-5.2-9] It MUST count `interval` from the last poll it
  answered with `202` or `200`, never from one it refused with `429`, and
  give in `Retry-After` the seconds left until it answers again: a client
  that waits as long as `Retry-After` says, then `interval` between its
  polls, always gets its token. [L-5.2-15]

- A server MUST ignore the scopes asked for that it does not know, and pair
  the device for the others; it answers `400` `bad_request` when it knows
  none of them. [L-5.2-16] A client thus asks at once for all it can use, on a
  server of any age, and reads in `scopes` what it got.
- `device` is the name its user knows the device by: a client SHOULD let its
  user choose it, and propose one that tells two devices apart, never a
  hardware identifier. [L-5.2-17]
- `app` is what the client says of itself, for people who read a list of
  devices. It proves nothing: a server MUST NOT grant or refuse anything
  because of it. [L-5.2-18]

**While it waits.** A device that shows a code says where the pairing
stands, and how long the code still lives:

- A `202` MAY have a body, `{"schema":1, "state":"waiting", "expires":412}`:
  `state` is `waiting` until someone gave the code on the server's side, then
  `seen` while they decide; `expires`, the seconds left to the code. A server
  that gives one MUST give both, and say in it neither who gave the code nor
  from where. [L-5.2-19] A client reads a `202` without a body, or with a
  `state` that it does not know, as `waiting`: a later version adds states.
- A `410` at a poll address that the server still remembers SHOULD say which
  end it was, in the member `pairing` of its problem (§ 12): `refused` or
  `expired`. [L-5.2-20] One that was collected, or that the server does not
  know, has none.
- A client SHOULD show the state in words and the time left, which it counts
  by its own clock from the last `expires` it read, never from a date: a
  console's clock may be wrong. [L-5.2-21] At the end it stops polling, says
  which end it was when the server told it, and offers a new code. Annex B.27.

**With a QR code.** `verify_complete` is `verify` with the code in its
query (RFC 8628's `verification_uri_complete`), so that the user need not
type it:

- A server MUST give `verify_complete`, on its origin, the code in it.
  [L-5.2-10] Opening it MUST NOT approve anything by itself: the user still
  signs in, sees the device, its scopes and the fingerprint, and approves.
  [L-5.2-11]
- A client SHOULD show `verify_complete` as a QR code, which it draws
  itself: the server serves no image. [L-5.2-12] It MUST keep the code and
  the server's short fingerprint shown next to the QR code. [L-5.2-13] The
  user scans it with a phone, compares the fingerprint the page shows with
  the console's, and approves there.

### 5.3 Pinning, at pairing

A server whose certificate the client's CA store accepts needs nothing
more. Otherwise (a LAN server with a self-signed certificate):

- The fingerprint is the SHA-256 of the server's public key, its DER
  `SubjectPublicKeyInfo` (SPKI). Its short form, for people, is its first 16
  hex digits, upper-case, in groups of 4: `3F9A 1C07 B2E4 55D0`. Test
  vectors: `vectors/spki.json`.
- During pairing, the device MUST show the short form of the key it sees,
  next to the code. [L-5.3-1] The server's approval page MUST show the
  short form of its own. [L-5.3-2] The user approves only when they match.
  Over plain HTTP (§ 2.6) there is no key of the server: the device's own
  takes its place.
- Once paired, the client MUST pin the whole SHA-256 for that server's
  `uid`. [L-5.3-3] It polls and calls only over connections with that key:
  a changed key MUST fail, whatever certificate carries it, until the user
  pairs again. [L-5.3-4]
- Before pairing, a client may read the handshake and ask for a code over a
  certificate it has not verified: it sends nothing secret then.
- A link of an invitation (§ 5.5) carries the whole fingerprint: a client
  that opens it pins that one, without asking the user to compare.

### 5.4 Device keys and signed requests (feature `signatures`)

A token bound to a key the device made is worth nothing without that key:
copied off the device, out of a log or a backup, it does not work on its
own.

**At pairing.** The device makes an Ed25519 key pair (RFC 8032) for this
server, keeps its private key with the token, and sends the public key with
its pairing request, `"key": {"alg": "ed25519", "public_key": "<base64 of
its 32 bytes>"}`. The server binds the token it issues to that key.

**Pairing again.** A client keeps the key it made for a server after the
token is gone, so that a suspension is not lifted by pairing again
(§ 5.11). A device that pairs again with that server SHOULD send the same
key. [L-5.4-17] A client MUST NOT use one key for two servers: it reuses a
key only for the server it made it for, the same `uid` reached at the same
origin or with the server's key it pinned there (§ 5.3). [L-5.4-18] Erasing
the app's data erases it, and the next pairing makes a new one.

- A server that issues tokens MUST offer this feature: it takes `key` at
  pairing, binds the token to it, and checks the signatures below; its
  `features.signatures` is then 1, for every caller. [L-5.4-1]
- A client SHOULD send a key when it pairs. [L-5.4-2] A client that paired
  with a key MUST sign every request that carries its token. [L-5.4-3] It
  MUST NOT send its private key anywhere. [L-5.4-4] It SHOULD keep it where
  its system protects keys, when it has such a place. [L-5.4-5]
- A token issued without a key is **bearer-only**. A server MAY refuse to
  issue one, with `400` `key_required` to a pairing request without `key`,
  and MAY refuse the bearer-only tokens it issued before, with `401`
  `signature_required`. `auth.bearer_only` (§ 4.2) says whether it still
  issues and takes them.

**Signing a request** (RFC 9421, HTTP Message Signatures, which write their fields as Structured Field Values, RFC 9651). A request that
carries a bound token carries a signature of these components, in this
order:

| Component | What |
|---|---|
| `"@method"` | The method, in capitals (`GET`). |
| `"@target-uri"` | The request's absolute URI (RFC 9421 § 2.2.2): the scheme, the host as in `Host`, in lower case, its port only when it is not the scheme's default, then the path and query exactly as sent, their percent-encoding unchanged. |
| `"authorization"` | The `Authorization` header's value as sent. |
| `"content-digest"` | Only when the request has a body: the `Content-Digest` header (RFC 9530, `sha-256`), which the request then carries. |

and these parameters, in this order: `created`, the client's time in Unix
seconds; `nonce`, 22 to 64 characters of base64url (`A`–`Z`, `a`–`z`,
`0`–`9`, `-`, `_`) holding at least 128 random bits, new for each request;
`keyid`, the key's thumbprint, the base64url of the SHA-256 of its 32
bytes, without padding; and `alg`, `"ed25519"`. The signature's label is
`lantern`:

```http
GET /api/lantern/v1/apps?page_size=50 HTTP/1.1
Host: shelf.example.org
Authorization: Bearer et_c8V1nQ0xYb
Signature-Input: lantern=("@method" "@target-uri" "authorization");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
Signature: lantern=:<base64 of the 64 bytes>:
```

The signature base (RFC 9421 § 2.5) is one line per component, then the
parameters, joined by a line feed (`\n`), with no line feed at the end:

```text
"@method": GET
"@target-uri": https://shelf.example.org/api/lantern/v1/apps?page_size=50
"authorization": Bearer et_c8V1nQ0xYb
"@signature-params": ("@method" "@target-uri" "authorization");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
```

`@signature-params` is the `lantern` member's value in `Signature-Input`,
exactly as sent. `Signature` is the Ed25519 signature of the base's UTF-8
bytes, in base64 (with padding) between colons. Both headers carry the
`lantern` member alone. The bytes are spelled out, case by case, in
`vectors/signatures.json`.

A server MUST check the signature of every request that carries a bound
token, in this order, and answer `401` (with `WWW-Authenticate: Bearer
realm="lantern", error="invalid_token"`) with the code given: [L-5.4-6]

1. no `Signature-Input` or no `Signature`: `signature_required`;
2. a `Signature-Input` not of the form above (components other or in
   another order, a parameter missing, another `alg`), a `keyid` that is not
   the token's key, a `Content-Digest` missing on a request with a body, or
   a signature that does not verify: `signature_invalid`;
3. a `created` more than `auth.skew` seconds before or after the server's
   clock: `signature_expired`;
4. a `nonce` the server saw for this key within the window:
   `signature_replayed`.

A body that does not match its `Content-Digest` gives `422`
`digest_mismatch`, as in § 9.2.

`Content-Digest` is there for integrity: it binds the body to the signature
and protects no secret. Its SHA-256 is public (it travels in a header), fast
and deterministic by design, so a slow, salted password hash does not belong
there. No request body carries a reusable secret: no password goes through a
device (§ 5.2) and an invitation is a one-time code (§ 5.5). A secret is not
to be put in a body on the strength of the digest. A server that stores
passwords hashes them apart, with a memory-hard function (Argon2id, RFC
9106, or scrypt), never with this digest.

- **Clock.** `auth.skew` is 300 seconds, unless a server announces another,
  between 60 and 900. Every response of a server MUST carry `Date` (RFC
  9110 § 6.6.1). [L-5.4-7] A client whose signature was refused as
  `signature_expired` SHOULD take the offset of its clock to that `Date`
  and sign again with it, once: a console's clock is often wrong. [L-5.4-8]
- **Replay.** A server MUST keep each nonce it took, per key, for twice
  `auth.skew` at least, and refuse it again within that time. [L-5.4-9] A
  request is thus taken once, within its window, whatever the network
  replays.
- A `401` for a signature SHOULD carry `Accept-Signature` (RFC 9421 § 5.1)
  with the components and parameters it wants. [L-5.4-10]
- **Polling with a key.** A pairing that sent `key` polls with requests
  signed by it, without `Authorization`: their components are `"@method"`
  and `"@target-uri"` alone. The server MUST give the token only to a poll
  so signed, and answer `401` `signature_required` or `signature_invalid`
  to any other. [L-5.4-11] An address of a poll that leaks gives nothing.
- **Keys of small order.** A server MUST refuse at pairing, with `400`, a
  device key that does not decode canonically or is one of the 8 points of
  small order. [L-5.4-12] It checks every signature of a request as § 8.4
  says (`L-8.4-4`): a key or an R of small order, or S at L or above,
  never verifies.
- Revoking a device revokes its token and the binding with it; a device
  changes its key by pairing again.

**Algorithms.** Every key and signature of this text names its algorithm in `alg`, so that a later
version adds one without changing a route or a document's `schema`. The registered values:

| `alg` | Public key | Signature | Defined by |
|---|---|---|---|
| `ed25519` | 32 bytes, in base64 | 64 bytes, in base64 | Ed25519 of RFC 8032, the `alg` of RFC 9421 § 3.3.6 |

- `ed25519` is the only value registered. A server that issues tokens MUST accept it, [L-5.4-13] and a client
  that signs MUST be able to use it, [L-5.4-14] so that two parties always have an algorithm in common.
- A value is added to the table by a version of this text, with its key and signature encodings and the
  document that defines it, never by an implementation on its own. An entry for a post-quantum signature
  (ML-DSA of FIPS 204, for instance) waits for a name in RFC 9421's registry of signature algorithms, or an
  equivalent standard: this text invents none.
- A server MUST refuse at pairing, with `400` `bad_request`, a `key` whose `alg` it does not know, and a
  request whose signature carries an `alg` other than its token's key (`signature_invalid`, above). [L-5.4-15]
  A client MUST NOT treat a refusal of a key it made with an algorithm other than `ed25519` as an
  error of the server: it pairs again with `ed25519`. [L-5.4-16]
- A reader that finds an `alg` it does not know in a document it reads (a homebrew's `signature`,
  § 8.4) treats it as one it cannot check: the signature is not valid, and nothing else of the document
  changes (`L-3.2-2`).

### 5.5 Invitations

An invitation lets a device pair without anyone signing in: an admin makes
it (§ 5.7) and hands it over, as a link or a code. A server may also hand one
of a companion, another server, to a device it has paired (§ 26).

```json
{"schema": 1, "id": "i_3VxQ", "code": "MZ7Q-4KHP-XW2N-8TRD",
 "link": "https://shelf.example.org/pair?invitation=MZ7Q-4KHP-XW2N-8TRD&spki=3f9a1c07…",
 "user": "sam", "scopes": ["library"], "expires": "2026-11-06T18:00:00Z",
 "devices": 2, "used": 0, "rating_cap": {"age": 12}, "note": "Sam's consoles",
 "created": "2026-10-30T18:00:00Z"}
```

- `code`: of the pairing alphabet (§ 5.2), 16 to 32 symbols (at least 80
  bits), in groups of 4. `link`: `verify` with `invitation=<code>` in its
  query and the server's `spki=<its key's whole SHA-256, lower-case hex>`
  (§ 5.3), always when no CA vouches for its certificate.
- `user`: the account the devices join; `scopes`: what they may do, a
  subset of that account's; `expires`: when it stops, 30 days ahead at
  most; `devices`: how many devices may redeem it, 1 to 100; `used`: how
  many did; `rating_cap` (§ 5.6) and `note`, optional.
- A device redeems it by pairing (§ 5.2) with `"invitation": "<code>"`,
  which a server MUST read ignoring case, spaces and dashes, as a pairing
  code (§ 5.2). [L-5.5-4] The pairing is approved at once, for the invitation's account, with the
  scopes asked for that the invitation holds and its `rating_cap`: the
  first poll gives the token.
- A server MUST NOT pair a device with an invitation that is unknown,
  expired, revoked or used up: it answers `410` `gone`. [L-5.5-1] It MUST
  count each device it pairs with an invitation, and stop at `devices`,
  even when devices redeem it at once. [L-5.5-2] It MUST limit attempts at
  invitation codes per address as it does pairing codes (§ 5.2). [L-5.5-3]
- A device paired by an invitation keeps its token when the invitation is
  revoked or expires: an admin revokes the device itself (§ 5.7).
- An invitation is a secret while it can be redeemed: it is handed over by
  a channel the admin trusts, and whoever holds it pairs.

### 5.6 Rating caps

A token MAY carry a rating cap, set when its device is approved (on the
server's page, or through § 5.7) or by its invitation (§ 5.5), never by the
device itself: a parental control kept on the server, which a child's
console cannot loosen.

```json
"rating_cap": {"age": 12, "unrated": "show"}
"rating_cap": {"system": "PEGI", "rating": "12", "unrated": "hide"}
```

A cap is an `age`, or a rating of one `system`, read as the age the table
below gives it; `unrated` says what becomes of what has no rating this
table can read: `show` (when absent) or `hide`.

| `system` | `rating` → age |
|---|---|
| `PEGI` | `3` 3, `7` 7, `12` 12, `16` 16, `18` 18 |
| `ESRB` | `EC` 3, `E` 6, `E10+` 10, `T` 13, `M` 17, `AO` 18 |
| `CERO` | `A` 0, `B` 12, `C` 15, `D` 17, `Z` 18 |
| `USK` | `0` 0, `6` 6, `12` 12, `16` 16, `18` 18 |
| `ACB` | `G` 0, `PG` 8, `M` 15, `MA15+` 15, `R18+` 18, `X18+` 18 |
| `CLASSIND` | `L` 0, `10` 10, `12` 12, `14` 14, `16` 16, `18` 18 |
| `GRAC` | `ALL` 0, `12` 12, `15` 15, `18` 18 |

A rating of another system, or one its row does not list (`RP`), is one
this table cannot read. The age of a title (§ 7.1), or of a homebrew with
`ratings` (§ 8.1), is, for a cap of a `system`, its rating of that system
when it has one; otherwise, and for a cap of an `age`, the highest age of
its ratings the table can read: a parent's cap is never loosened by the
most lenient organisation. With none, it is unrated. It is above the cap
when its age is above the cap's.

A server MUST hide from a capped token every title above its cap (or
unrated, with `unrated` `hide`), the apps of such a title, and each
homebrew above it, everywhere: [L-5.6-1]

- listings, what is missing, updates, changes and sections (§ 6.2–6.5, § 8.5) leave
  them out; a page's `total` counts only what the token sees;
- `GET <base>/v1/titles/{title_id}`, `GET <base>/v1/homebrew/{id}`, a
  hidden app's or homebrew's file, and a cheat set of a hidden title give
  `404`, as if the server had none; `GET <base>/v1/titles?ids=` lists
  hidden ids in `unknown`; title changes (§ 7.3) leave them out;
- the account's activity (§ 5.8) leaves out what is about them, and a
  message (§ 5.9) keeps its text without its `subject` or the button that
  opens or gets them; a pickup of one of them (§ 23) is left out;
- an event about one of them is not sent (§ 18.2).

- The handshake's `account.rating_cap` MUST show the cap to its token.
  [L-5.6-2] No route lets a device change it.
- A rating cap is a filter, not a lock: an app downloaded before, a game a
  console already has, or another server, are out of its reach.

### 5.7 Administration (feature `admin`)

A small API for an admin app, on a phone say: accounts, devices, waiting
pairings and invitations. Every route below needs the scope `admin`; the
family is offered (`features.admin`) to callers that hold it. Lists are
pages, as in § 6.2: `{"schema":1, "items":[…], "total":3, "next":null}`,
with `cursor` and `page_size`.

| Route | What |
|---|---|
| `GET <base>/v1/admin/users` | The accounts: `{"name":"lea", "state":"active", "scopes":["library","saves"], "devices":2, "created":"…"}`. |
| `POST <base>/v1/admin/users` | `{"schema":1, "name":"sam", "scopes":["library"]}` → `201` the account; `409` `conflict` when the name is taken. |
| `PATCH <base>/v1/admin/users/{name}` | `{"schema":1, "state":"frozen"}`, or `"active"`, and `scopes` → `200` the account. With `"frozen"`, `suspension` (§ 5.11). |
| `DELETE <base>/v1/admin/users/{name}?confirm=<name>` | Deletes the account → `204`: its devices, invitations and waiting pairings, its save backups, its apps' backups, requests, sync data, activity, messages, telemetry and pickups. |
| `GET <base>/v1/admin/devices?user=` | The devices, one token each: `{"id":"d_…", "user":"lea", "device":"Lea's Switch", "scopes":[…], "created":"…", "bound":true, "key":"<short fingerprint>", "rating_cap":{…}, "invitation":"i_…", "expires":"…"}`, and, when the server knows them, `app` (§ 5.2) and `last_used` (§ 5.8). |
| `DELETE <base>/v1/admin/devices/{id}` | Revokes the device's token → `204`. |
| `GET <base>/v1/admin/pairings` | The pairings waiting for approval: `{"id":"pr_…", "code":"KQ4M-7TXD", "device":"Lea's Switch", "scopes":[…], "key":"<short fingerprint>", "created":"…", "expires":"…"}`, and `app`, `agreed` (§ 5.10) and `agreed_services` (§ 5.12) when the device gave them. |
| `POST <base>/v1/admin/pairings/{id}` | `{"schema":1, "decision":"approve", "user":"lea", "scopes":["library"], "rating_cap":{"age":12}}` → `204`; `"decision":"refuse"` → `204`, and the device's poll gets `410`. |
| `GET <base>/v1/admin/invitations` | The invitations that can still be redeemed (§ 5.5). |
| `POST <base>/v1/admin/invitations` | `{"schema":1, "user":"sam", "scopes":["library"], "expires":"2026-11-06T18:00:00Z", "devices":2, "rating_cap":{"age":12}, "note":"…"}` → `201` the invitation, with its `code` and `link`. |
| `DELETE <base>/v1/admin/invitations/{id}` | Revokes it → `204`: its code gives `410`. |
| `GET <base>/v1/admin/requests?status=&user=&platform=` | Every account's requests (§ 11), newest first, each with its `user`. |
| `POST <base>/v1/admin/requests/{id}` | `{"schema":1, "decision":"decline", "reason":"…"}` or `{"schema":1, "decision":"done"}` → `200` the request (§ 11). |
| `GET <base>/v1/admin/messages?user=` | Every account's messages, or one's (§ 5.9), newest first, each with its `user`. |
| `POST <base>/v1/admin/messages` | `{"schema":1, "client_id":"…", "user":"lea", "body":"…"}`, or `"everyone":true` instead of `user` → `201` the message (§ 5.9). |
| `GET <base>/v1/admin/messages/{id}/recipients` | Whom a message of the server went to, with their answer, and when they saw it if they share that (§ 5.9). |
| `PUT <base>/v1/admin/messages/images/{sha256}` | The bytes of a PNG or a JPEG, for the messages to come → `204` (§ 5.9). |

- A server MUST answer every route of this family with `403` `forbidden`
  to a token without the scope `admin` (`401` without a token). [L-5.7-1]
- A server MUST NOT return a token, a hash of one, a password or its hash
  in any document of this family. [L-5.7-2]
- A device revoked or an account frozen MUST lose its access at once, on
  its next request, but for what § 5.11 leaves a suspended one. [L-5.7-3]
- An approval MUST grant at most the scopes the device asked for and its
  account holds; `user` is the admin's own account when absent, and
  `scopes` those asked for. [L-5.7-4]
- An account's `name` is 1 to 64 letters, digits, `.`, `_` and `-`. An
  account made here has no password: its devices pair by invitation, or
  are approved here; the server's own means may give it one.
- An admin app MUST show, next to each waiting pairing, its code and the
  short fingerprint of the server's key as the app pinned it, so that its
  user compares them with the console's screen as on the server's page
  (§ 5.3). [L-5.7-5]

**Deleting an account.** `confirm` repeats the account's name, so that a
slip of the finger deletes nothing; an admin app asks its user to type it.

- A server MUST refuse a deletion whose `confirm` is not the account's
  name, with `400`, and the deletion of the caller's own account, with
  `409` `conflict`. [L-5.7-6] It MAY refuse, with `409` `conflict`, to
  delete an account its own configuration defines (a file of accounts it
  only reads), and says so in `detail`.
- A deletion MUST take effect at once and whole: the account's tokens give
  `401` from their next request, its invitations `410`, its pairings
  waiting are refused, and its save backups, its apps' backups (§ 9.5), requests, sync data
  (§ 20), activity (§ 5.8), messages (§ 5.9), telemetry (§ 5.10) and pickups (§ 23) are erased; the name then gives `404` on this family's routes.
  [L-5.7-7] An account later made with the same name inherits nothing of
  it.
- A deletion cannot be undone: the protocol keeps no account in a bin.

### 5.8 One's own account (feature `account`)

What a person sees and does about their own account from a device: who they
are signed in as, sign out, their devices, and what the server remembers of
their activity. What concerns another account is § 5.7's.

| Route | Needs | What |
|---|---|---|
| `GET <base>/v1/account` | a token | The account and the calling device, below. |
| `PATCH <base>/v1/account` | scope `messages` | `{"schema":1, "views":true}`, or `false`: whether the account tells which messages it saw (§ 5.9) → `200` the account. |
| `DELETE <base>/v1/account/devices/current` | a token, even of a frozen account | Signs the device out → `204`. |
| `PATCH <base>/v1/account/devices/current` | a token | `{"schema":1, "device":"Living room Switch"}`, `app`, or both: renames the calling device, or says its client's new version → `200` the device. |
| `GET <base>/v1/account/devices` | scope `account` | The account's devices, the last paired first: a page, as in § 6.2. |
| `GET <base>/v1/account/activity` | scope `account` | The account's activity, newest first: a page, as in § 6.2. |
| `DELETE <base>/v1/account/activity` | scope `account` | Erases it → `204`. |

A server that issues tokens SHOULD offer this family, so that a device can
sign out. [L-5.8-1] `features.account` is above 0 for every caller with a
token whose account is active, whatever its scopes, and 0 for the others.
`401` and `403` are those of § 5.1. A token never gains a scope: a device
paired before its client asked for `account` pairs again to get it. The scope
opens nothing but the account's own data, so that a server MAY give it to the
accounts it already has without asking its owner.

**The account.**

```json
{"schema": 1, "name": "lea", "state": "active", "created": "2026-10-30T18:00:00Z",
 "scopes": ["library", "saves", "requests", "account", "messages"],
 "device": {"id": "d_4kP9", "device": "Living room Switch", "current": true,
            "app": {"name": "ExampleShelf", "version": "2.7.0"},
            "scopes": ["library", "saves", "account", "messages"], "bound": true,
            "created": "2026-11-02T09:12:03Z", "last_used": "2026-12-21T20:03:00Z",
            "rating_cap": {"age": 12}},
 "views": false,
 "totals": {"devices": 2, "saves": 14, "messages": 6, "unread": 1}}
```

- `device` is the caller's, with the scopes and the `rating_cap` of its
  token. `scopes`, at the top, are the account's, and `created` when it was
  made: `scopes` tells a client what pairing again could give it.
- `views`, for a token with `messages` where the server has
  `limits.message_views`: whether the account tells which messages it saw
  (§ 5.9).
- `totals` counts what the token may list, and nothing else: `devices` with
  the scope `account`, `saves` with `saves`, `requests` with `requests`,
  `messages`, `unread` and `unread_quiet` with `messages` (§ 5.9), `app_backups` with
  `app_backups` (§ 9.5), `telemetry` with `account` (§ 5.10). A
  server MUST leave out a count, and the account's own `scopes`, for a token
  that lacks the scope: `account` for `scopes`. [L-5.8-2]

**Devices.** Each item is as `device` above; `expires` too when its token
does. `current` is `true` on the caller's, and absent from the others.
`last_used` is when a request last came with its token.

- A server MUST list the caller's account's devices, and no other's. [L-5.8-3]
- No route of this family changes or signs out another device than the
  caller's: a console lost, or a child's, cannot shut the others out. That is
  done on the server's own page (`account_url`, § 4.2) or by § 5.7.
- A server MUST NOT give in this family's documents a network address, a
  hardware identifier, a token or a key, and gives `last_used` to the minute
  at most (its seconds are `00`). [L-5.8-4]
- A name is as at pairing (§ 5.2): a server MUST answer `400` to a `PATCH`
  with neither `device` nor `app`, or with a name that is empty, longer than
  § 13 allows or holding a control character. [L-5.8-5] A renamed device keeps
  its `id`, its token and its scopes.

**Signing out.** The device asks, then forgets:

- A server MUST answer `204`, and revoke the token and the binding of its key
  at once: the next request with it gives `401`, and its event stream ends as
  § 18.1 says. [L-5.8-6] It MUST do so for a frozen account's device too.
  [L-5.8-7] Nothing of the account is erased: its backups, its requests and
  its sync data stay; only the telemetry this device sent goes (§ 5.10).
- A client that signs out MUST ask the server first, whatever
  `features.account` says, then erase its token whatever
  the answer, or without one. [L-5.8-8] It keeps the key it made for that
  server (§ 5.4). Unless it got `204` (or `401`: the
  token was already dead), it SHOULD tell its user that the access still
  exists on the server, and where to remove it. [L-5.8-9] What is installed
  on the device, and its saves, do not change.
- A `401` `unauthorized` on another request means that the access was removed
  elsewhere, or expired: a client says so and offers to pair again, rather
  than show an error.

**Activity.** What the server remembers that the account's devices did, for
the account to read and erase:

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"id": "a_91", "kind": "download", "time": "2026-12-21T20:03:00Z", "device": "Living room Switch",
   "platform": "switch", "title_id": "0100ABCD00010000", "name": "Frostline Tales"},
  {"id": "a_90", "kind": "signed_in", "time": "2026-12-21T19:58:00Z", "device": "Living room Switch"}]}
```

| `kind` | When | With |
|---|---|---|
| `signed_in` | A device was paired | |
| `signed_out` | A device signed out, or its token was revoked | |
| `download` | A device read a file of an app or a homebrew | `platform`, `title_id` or `homebrew` (its id), `name` |
| `save` | A backup was kept | `platform`, `title_id`, `name` |
| `request` | A game was asked for (§ 11) | `platform`, `title_id`, `name` |

- `device` is the device's name when it happened; `name`, the title's or the
  homebrew's, when the server knows it. A later version adds kinds: a client
  MUST skip an item whose `kind` it does not know. [L-5.8-10]
- However many requests a download takes (ranges, a resumed one), a server
  MUST keep one item for it: one per device and per title or homebrew within
  a day. [L-5.8-11]
- `limits.activity_days` says how many days the server keeps an item, 0 to
  90; at 0 it keeps none, and the list is empty. A server that offers this
  family MUST give it, and erase an item once it is older. [L-5.8-12] 30 is
  a fair default. A client that shows the activity says that the server keeps
  it, and for how long.
- A server MUST list the caller's account's activity, and no other's, and
  within the token's rating cap (§ 5.6). [L-5.8-13]
- `DELETE` MUST erase every item at once, for every device. [L-5.8-14] What
  happens afterwards is kept as before.
- An account several people share shows each of them what the others did: an
  account per person avoids it. The server's owner holds the machine and can
  read what it keeps (§ 16).

### 5.9 Messages (feature `messages`)

A person and whoever runs the server write to each other: a question about a
game, an answer, or an announcement to everyone ("closed on Sunday"). There
is one conversation per account, between it and the server's administrators;
accounts do not write to each other.

| Route | Needs | What |
|---|---|---|
| `GET <base>/v1/messages` | scope `messages` | The account's messages, newest first: a page, as in § 6.2, with `unread`. |
| `POST <base>/v1/messages` | scope `messages` | Writes to the administrators → `201` the message. |
| `POST <base>/v1/messages/read` | scope `messages` | `{"schema":1, "up_to":"m_58"}`: read, up to that one → `204`. `seen` says which were shown whole, where the account agreed to it. |
| `PUT <base>/v1/messages/{id}/answer` | scope `messages` | `{"schema":1, "choice":"yes"}`: the account's answer to a message that asks for one, in place of the one before → `204`. |
| `GET <base>/v1/messages/images/{sha256}` | scope `messages` or `admin` | The image of a message. |
| `DELETE <base>/v1/messages/{id}` | scope `messages` | Removes a message from the account's view → `204`. |
| `GET <base>/v1/admin/messages?user=` | scope `admin` | Every account's messages and the announcements, newest first, or one account's conversation: a page. |
| `POST <base>/v1/admin/messages` | scope `admin` | Writes to an account, or to everyone → `201` the message. |
| `GET <base>/v1/admin/messages/{id}/recipients` | scope `admin` | Whom a message of the server went to, their answers, and the views they share: a page. |
| `PUT <base>/v1/admin/messages/images/{sha256}` | scope `admin` | Keeps an image for the messages to come → `204`. |

`features.messages` is above 0 for a token of an active account that holds
the scope `messages`. The admin routes belong to § 5.7's family: an admin
app knows that the server has them by `limits.message_size` (§ 4.2), and a
server without messages answers them `404`. A device paired before its client
asked for `messages` pairs again to get it, as for `account` (§ 5.8), and a
server MAY likewise give the scope to the accounts it already has: it opens
nothing but the account's own conversation.

**A message.**

```json
{"schema": 1, "total": 3, "unread": 1, "next": null, "items": [
  {"id": "m_58", "from": "server", "author": "Camille", "created": "2026-12-21T20:10:00Z",
   "body": "It is there now, with its update.", "language": "en", "reply_to": "m_57",
   "subject": {"kind": "title", "platform": "switch", "title_id": "0100ABCD00010000",
               "name": "Frostline Tales"},
   "level": "info", "read": false},
  {"id": "m_57", "from": "account", "device": "Living room Switch",
   "created": "2026-12-21T19:58:00Z", "body": "Could you add Frostline Tales?", "language": "en"},
  {"id": "m_50", "from": "server", "announcement": true, "created": "2026-12-18T08:00:00Z",
   "body": "The server is closed on Sunday.", "language": "en", "level": "important",
   "expires": "2026-12-28T00:00:00Z", "read": true}]}
```

- `from`: `account`, a message the account wrote, or `server`, one its
  administrators wrote to it, or to everyone when `announcement` is `true`.
- `body`: the text, below; `language`, optional, the one its writer gave
  (§ 2.2: a server does not translate a message).
- `created`: when the server received it. `expires`, optional: when an
  administrator's message stops being of use.
- `author`, optional: the name an administrator signs with, as given in that
  message. A server MUST NOT fill it by itself, from the name of the
  administrator's account say. [L-5.9-1]
- `level`, on a message of the server: `quiet`, `info`, or `important` (below).
  A reader MUST read a level it does not know, or none, as `info`. [L-5.9-2]
- `reply_to`, optional: the id of the message it answers, which may be gone.
- `subject`, optional: what it is about: `{"kind":"title", "platform",
  "title_id"}` or `{"kind":"homebrew", "platform", "homebrew"}`, and its
  `name` when the server has it and the caller's token may see it (scope
  `library`). A later version adds kinds: a reader MUST
  show a message whose `subject` it does not know, without the subject.
  [L-5.9-3]
- `read`, on the messages of the server only: whether one of the account's
  devices said so.
- `device`, on the account's own messages only: the name, when it was sent,
  of the device that sent it (§ 5.2), absent when no device did (a page of
  the server). The server takes it from the token: a client sends nothing
  about its device, and a server MUST ignore a `device` in the body.
  [L-5.9-4] It is the name its user chose and can change (§ 5.8), and only
  the account and the administrators read it, who have it already (§ 5.7).

**Who reads.** A server MUST give an account's conversation to that account
and to the scope `admin`, and to no one else. [L-5.9-5] An administrator's
message says which side wrote it, not which account: `author` is there for
who wants to sign.

**The text.** `body` is plain text: no markup, no HTML, and a line feed (LF)
as its only control character.

- A server MUST refuse, with `400`, a body that is empty or blank, or that
  holds a control character other than LF (U+0000 to U+001F, U+007F to
  U+009F), and, with `413`, one above `limits.message_size`, counted in bytes
  of UTF-8 as § 13 counts. [L-5.9-6]
- A server MUST keep and give the text as it was sent. [L-5.9-7]

**Writing.** `{"schema":1, "client_id", "body"}`, with `language`, `reply_to`
(a message of the caller's own view) and `subject` when the client has them.

- `client_id`: 16 to 64 letters, digits, `_` and `-`, drawn at random by the
  client for this message. A client that sends a message again, for want of
  an answer, MUST send the same `client_id`. [L-5.9-8]
- A server MUST answer a `client_id` that the same account already used, with
  the same content, with `200` and the message it kept, writing nothing and
  counting nothing against the limits; [L-5.9-9] and with another content,
  with `409` `conflict`. [L-5.9-10] It remembers a `client_id` for as long as
  it keeps the message.
- `level`, `expires`, `author`, `announcement`, and `display`, `rich`, `image`
  and `actions` (below) are the administrators': a server MUST ignore them in
  an account's message. [L-5.9-11]
- A `reply_to` that names no message of the view gives `400`. A `subject` of
  a kind the server does not know is left out, and the message goes. A
  `subject` need not be in the library, which is what a person asks about
  most: a server takes one it does not have as it takes any other, and MUST
  NOT let a token without the scope `library` learn whether it has it.
  [L-5.9-12]
- A server MUST answer `429` `slow_down`, with `Retry-After`, to an account
  that writes more than `limits.messages_per_minute` in a minute or
  `limits.messages_per_day` in a day, all its devices together. [L-5.9-13]

**Reading and removing.**

- `unread` counts the messages of the server, announcements included, that
  the account has not read; `unread_quiet`, given beside it by a server that
  has the level `quiet`, how many of these are of that level. `POST …/read` marks `up_to` and everything
  before it as read, for every device; a server MUST NOT take it back when a
  device then names an older one. [L-5.9-14] An id that is not in the view
  gives `404`.
- `DELETE` MUST remove the message from the account's view, on all its
  devices, whether it wrote it, received it or everyone did; [L-5.9-15]
  another account's view and the administrators' keep it, until it is erased
  (below). A client says so: it removes, it does not take back. An id that is
  not in the view gives `404`.

**The administrators' side.** `{"schema":1, "client_id", "user", "body"}`, or
`"everyone": true` instead of `user`, with `language`, `subject`, `level`,
`expires`, `author`, and `reply_to` (a message of that conversation), and what
the server announces beyond a text (below).

- A server MUST refuse, with `400`, a message with both `user` and
  `everyone` or neither, an unknown `user`, an `expires` that is not in the
  future, and a `reply_to` with `everyone` or of another conversation.
  [L-5.9-16] `client_id` works as above, per administrator's account.
  `messages_per_minute` and `messages_per_day` do not apply.
- `GET` gives each message with its `user`, the account of the conversation,
  absent from an announcement, and without `read`: whether a person has read
  a message is theirs, and what they agree to share is another thing (below). `?user=` keeps that account's conversation, without
  the announcements; an unknown one gives an empty page.
- An announcement reaches every account that exists when it is made: an
  account made later MUST NOT see it. [L-5.9-17]

**What is kept.** The server keeps the text it is given, readable by its
owner (§ 16), and says for how long:

- A server that offers this family MUST give in `limits`: `message_size`, 512
  to 4096 bytes; `messages_per_minute` and `messages_per_day`, 1 at least;
  `messages_kept`, 1 at least; and `message_days`, 1 to 365. [L-5.9-18]
  2048, 10, 100, 500 and 90 are fair defaults.
- It MUST erase a message once it is older than `message_days` or past its
  `expires`, and the oldest of a conversation beyond `messages_kept`
  (announcements are counted apart, to the same number). [L-5.9-19]
- A message is not in the account's activity (§ 5.8), and is erased with the
  account (§ 5.7).
- For a token with a rating cap (§ 5.6), a server MUST leave out the
  `subject` of a message, and each button that opens or gets a title or a
  homebrew, when it would not give that title or homebrew to
  that token, hidden or not in the library alike. [L-5.9-20] The text stays:
  a cap filters games, not what people write.

**More than a text.** An administrator's message may also have a level and a
way to be shown, a text in blocks, an image and buttons. All of it is an
addition: `body` stays the whole text, which a client that knows nothing else
shows as before, so whoever writes says everything in it. Each part exists only
where the server announces it in `limits` (§ 4.2), to the callers that get
`message_size`:

| In `limits` | What the server takes | Absent |
|---|---|---|
| `message_levels` | The levels, `info` and `important` among them | `info` and `important` |
| `message_displays` | The values of `display` | No `display` |
| `message_actions` | The kinds of buttons | No `actions` |
| `message_rich` | The most blocks in `rich`, 1 to 64 | No `rich` |
| `message_image` | The most bytes in an image, 65536 to 524288 | No `image` |
| `message_views` | `true`: which messages were seen, from who agrees | No view is taken |

```json
{"id": "m_61", "from": "server", "created": "2026-12-22T18:00:00Z", "level": "info", "read": false,
 "body": "Frostline Tales 1.3.0\n\nIt repairs the saves of chapter 4.\n\n- Install it before you play\n- Your saves stay",
 "language": "en", "expires": "2027-01-05T18:00:00Z", "display": "banner",
 "rich": [{"kind": "heading", "runs": [{"text": "Frostline Tales 1.3.0"}]},
          {"kind": "paragraph", "runs": [{"text": "It repairs "}, {"text": "the saves of chapter 4", "bold": true}, {"text": "."}]},
          {"kind": "list", "items": [{"runs": [{"text": "Install it before you play"}]}, {"runs": [{"text": "Your saves stay"}]}]}],
 "image": {"url": "<base>/v1/messages/images/3b7e…", "sha256": "3b7e…", "type": "image/png",
           "width": 1280, "height": 720, "size": 214503},
 "actions": [{"kind": "get_title", "platform": "switch", "title_id": "0100ABCD00010000",
              "app_id": "0100ABCD00010800", "name": "Frostline Tales"},
             {"kind": "answer", "choices": [{"id": "yes", "label": "It works"}, {"id": "no", "label": "Still broken"}],
              "chosen": "yes"},
             {"kind": "link", "url": "https://games.example.org/frostline", "label": "What changed"}],
 "targeted": true, "targets": [{"console": "Q7rT2mXv9KpLw4ZsB1nYcE", "device": "Living room Switch"}]}
```

- A server MUST announce only what it takes and gives, and let its owner turn
  each part off. [L-5.9-24] It MUST leave a part that it does not announce
  out of every message, those written before included, and give a level that it
  does not announce as `info`. [L-5.9-25]
- A server MUST refuse, with `400`, an administrator's message that holds a part
  it does not announce, a kind, a level or a `display` that is not in its
  list, or one of another form than below. [L-5.9-26] A part is never dropped in silence: a
  message to everyone cannot be taken back. An older server knows none of these
  fields and ignores them, so an admin app MUST NOT send one that `limits` does
  not announce. [L-5.9-27]
- A client MUST show a message whose `display`, `rich`, `image` or button it does
  not know, cannot show or does not want, without that part, and with its
  whole text. [L-5.9-28]

**The level and the way to be shown.**

| `level` | Counts in a badge | What a client may do with it |
|---|---|---|
| `quiet` | No | Keep it in the list. |
| `info` | Yes | Show it as `display` asks. |
| `important` | Yes | The same, and keep it first until it is read. |

| `display` | What the server wishes at most |
|---|---|
| `list` | The list, and nothing else. |
| `brief` | A short notice that goes by itself. |
| `banner` | A strip that stays until its user closes it. |
| `poster` | The whole screen, when the app opens. |

- `display` is a wish, and the most a client does: the client decides, with its
  user. It MUST NOT show more than `display` says, more than `brief`
  without a `display` it knows, nor more than the list for `quiet`. [L-5.9-29]
- A client MUST let its user choose, server by server, how much a message may
  show, down to the list alone; until they allow a poster for a server, it
  shows that server's as a banner. [L-5.9-30]
- A poster is shown only as the app opens, one at a time and only while unread,
  so once for an account. A client MUST let one press close it at once. [L-5.9-31]
  It MUST NOT show a message over a game, or outside the app. [L-5.9-32]
- A server MUST refuse, with `400`, a `banner` or a `poster` without `expires`,
  and a `quiet` message whose `display` is not `list`. [L-5.9-33]
- A client leaves `unread_quiet` out of the count it shows, and gives no notice
  of a `quiet` message.

**A text in blocks.** `rich` is the same text as `body`, with its shape. It is not
Markdown, and holds no markup, address or color:

- `heading` and `paragraph` have `runs`; `list` has `items`, 1 to 32, each with
  its `runs`. A run is a `text`, not empty, and `bold` when it is `true`. 1 to 64
  runs, not blank together. `text` follows `body`'s rule on control characters; a
  line feed is for a `paragraph` only.
- The **plain text** of `rich` is each block's, with an empty line between two
  blocks: the texts of its runs one after another; for a list, a line for each
  item, `- ` and its runs. A server MUST refuse, with `400`, a `rich` whose plain
  text is not `body`, character for character. [L-5.9-34] Nobody is then
  told another thing than what an older client shows. An admin app writes `body`
  from the blocks.
- A client that meets a kind of block it does not know MUST show `body` in place
  of the whole of `rich`, never the rest without it. [L-5.9-35]

**An image.** One, which the text does without: PNG or JPEG, not animated, 64 to
1280 pixels wide, 64 to 720 high, and `limits.message_image` bytes at most.

- An administrator first sends its bytes, to an address that holds their SHA-256,
  then a message with `"image": {"sha256": "…"}`. A server MUST refuse, with
  `400`, bytes of another SHA-256 or that are not such an image, and a message
  whose image it does not have; and, with `413`, one that is too large. [L-5.9-36]
  It keeps for a day at least one that no message holds yet.
- A server MUST serve it itself, at a path of its own origin, and only to an
  account whose view holds a message with it, and to the scope `admin`. [L-5.9-37]
  To another it is `404`. It erases it with the last message that holds it.
- A client MUST take it only from the server's origin, following no redirect,
  and check it as § 4.2 says of an icon (`L-4.2-15`), by these bounds, before it
  decodes it. [L-5.9-38] When anything differs it shows the message without it,
  and no error.
- A server MUST NOT take the reading of an image for a view, below. [L-5.9-39]

**The buttons.** `actions` holds 1 to 3, in the order to show them, of a closed
list of kinds. None holds a command, a path or an argument of the server's own.

| `kind` | With | What a press does |
|---|---|---|
| `open_title` | `platform`, `title_id` | Opens the title's sheet. |
| `open_homebrew` | `platform`, `homebrew` | Opens the homebrew's sheet. |
| `get_title` | `platform`, `title_id`, and `app_id` for one update or add-on | Opens the client's usual page to download it. |
| `open_screen` | `screen`: `updates`, `downloads`, `requests`, `account` or `telemetry` | Opens that screen of the client. |
| `answer` | `choices`: 2 to 4, each an `id` and a `label` | Shows the choices, and sends the one picked. |
| `link` | `url`, HTTPS; `label`, optional | Shows the address, as text and a QR code, or opens the browser. |

- The server adds the `name` of a title or a homebrew as it does to a `subject`
  (`L-5.9-12`). The client words each button itself, but for the labels of an
  `answer` and a `link`: 1 to 80 bytes, one line, plain text as `body` is.
- A button MUST do nothing until its user presses it. [L-5.9-40] A client MUST NOT
  download, install or delete anything on that press alone: `get_title` leads to
  the page where the client asks what it always asks, with the same
  checks. [L-5.9-41]
- A client MUST NOT show a button of a kind or a screen that it does not know,
  does not have, or that this device may not use. [L-5.9-42] An app that downloads
  nothing shows no `get_title`.
- A button MUST pass the same parental control as the screen it opens; where a
  PIN protects the app, `answer` and `link` ask for it too. [L-5.9-43]
- **A link.** `url` is 512 bytes at most, in ASCII, without a user or a password.
  A client MUST show its whole host, in lower case, `xn--…` left as it is and with
  its port when it has one, beside the `label` and before it opens anything, and send it no token or
  signature. [L-5.9-44] A server MUST refuse another form with `400`, and a
  client shows no button for it. [L-5.9-45]
- **An answer.** At most one `answer` in a message. Its `id`s, each once, are 1 to 32 lower-case
  letters, digits, `_` and `-`. A server MUST keep one answer for an account, the
  last, for all its devices, give it back as `chosen` to that account, and answer
  `400` to a choice that is not in the message, or to a message that asks
  nothing. [L-5.9-46] A client says before the press that the
  administrators see the answer, with the account's name.
- A client MUST NOT tell the server that a button was pressed, but by the answer
  its user picked. [L-5.9-47]

**A message chosen by telemetry.** Where a console shares its telemetry for the use
`messages` (§ 5.10), an administrator may choose by it whom to write to: every
console on a system older than 23.0.1, say. That use is the agreement to be
chosen, and there is no other. The choice is made on the server's own pages: this
version gives no route for it.

- A server MUST mark such a message `targeted`, and give in `targets` the
  consoles of the account it was chosen for: `console`, the id of § 5.10, and
  `device`, the name of the device that sent for it. [L-5.9-48] A message goes to an
  account, once, however many of its consoles are chosen; `console` lets the app
  say "for this console", or "for Living room Switch" on another.
- A server MUST answer `400` to `targeted` or `targets` in a message posted
  by an administrator. [L-5.9-49] What is not chosen by telemetry does not say it is.
- A client MUST show, with a targeted message, that it was chosen from what a
  console shares, and lead from there to stopping it: the use `messages` of each entry
  of the account (§ 5.10), or the server's page (`account_url`, § 4.2) where its
  token lacks `account`. [L-5.9-50]
- When that use stops for a console, by whatever way, a server MUST choose it no
  more from that moment, a message prepared and not sent yet included, and take it out of the
  `targets` of the messages it keeps. [L-5.9-51] The message stays, and so do
  the announcements to come: they go to everyone.

**What was seen.** An administrator may want to know whether a message was seen. That
is the person's to say, once for the account, and off until they do.

- **Seen** means that the whole text of the message was on the screen: opened from
  the list and read to its end, or in a poster. A client MUST NOT send as seen
  a message that was only a notice, a banner, a line of the list, or marked
  as read with others. [L-5.9-52] Seen does not say understood.
- The agreement is `views`, in the account (§ 5.8), `false` until a `PATCH` sets it. A
  server MUST NOT set it by itself, or for its administrators. [L-5.9-53]
  It is apart from telemetry's, since announcements go to everyone, and
  may be asked on the same screen: a client MUST ask as § 5.10 says
  (`L-5.10-6` to `L-5.10-9`), naming it. [L-5.9-54] It MUST NOT take another
  agreement for it. [L-5.9-55]
- A client sends `seen` in `POST …/read`, 1 to 100 ids, with or without `up_to`,
  and nothing else: no device, no time, no way it was shown. It MUST NOT send any
  while `views` is `false`, nor ever a message seen before it was
  set. [L-5.9-56] Offline, it keeps them and reads `views` again before it sends
  them; when it is `false`, it erases them.
- A server MUST keep nothing of `seen` for an account whose `views` is `false`,
  while it takes `up_to` as ever and answers `204`. [L-5.9-57] It ignores an id
  that is not of a message of the server in the view: a message may have gone since. It keeps
  the first time only, its own clock's, to the minute (its seconds are `00`).
- When `views` goes to `false`, or its owner turns `message_views` off, a server
  MUST erase at once every view of the account, or of all of them, and set
  `views` to `false`. [L-5.9-58] It answers `403` `forbidden` to
  a `PATCH` to `true` while it does not announce `message_views`, and `200` to `false`.
- A server MUST NOT tell its administrators what is read, `up_to`
  included, nor that an account which does not share its views has not seen a message: they
  are told that it does not share them. [L-5.9-59]

**Whom it went to.** `GET …/admin/messages/{id}/recipients`, for a message of the server
alone (`404` for another):

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"user": "lea", "views": true, "seen": "2026-12-22T18:42:00Z",
   "answer": {"choice": "yes", "time": "2026-12-22T18:43:00Z"}},
  {"user": "sam", "views": false}]}
```

- The accounts it was written to and that still exist, by name. `views`, whether
  the account shares them, is absent where `message_views` is; `seen` only with
  `views` at `true`. An account that removed the message is listed as any other, and
  nothing says so.
- Views and answers are erased with their message and with their account.

**Showing them.**

- A client MUST show `body` and `author` as plain text: it interprets no
  markup and keeps their direction (a right-to-left text, a direction
  override) from changing anything around them. [L-5.9-21]
- A client MUST NOT open an address found in a message unless its user asks,
  nor fetch anything for it but its `image`. [L-5.9-22]
- A client MUST NOT change a setting, install, delete or send anything
  because of what a message holds: a button its user presses opens a screen,
  or sends the answer they picked, and no more. [L-5.9-23] An `important` one is shown with
  more weight, never as a window that keeps its user from playing or from
  closing it.
- A client shows that the administrators read the conversation, and never
  asks in it for a password, a token or a code.

### 5.10 Telemetry (feature `telemetry`)

What a console tells a server about itself, so that whoever runs the server
can see it, count it, and choose whom to write to: its system, its games, its
homebrew, and the time played in a week. The server reads all of it: that is
what it is for. It is the opposite of an app's own backup (§ 9.5), which no
server reads, and it needs an agreement of its own.

| Route | What |
|---|---|
| `GET <base>/v1/telemetry` | What the server keeps of the account's consoles, the last received first: a page of entries, as in § 6.2. |
| `PUT <base>/v1/telemetry/{console}/{homebrew}` | Sends a document, in place of the one before → `201` its entry the first time, then `200`. It needs a platform (§ 4.3). |
| `GET <base>/v1/telemetry/{console}/{homebrew}` | The entry, with the document in `telemetry`. |
| `DELETE <base>/v1/telemetry/{console}/{homebrew}/{choice}` | Stops one use or one section → `204`. |
| `DELETE <base>/v1/telemetry/{console}/{homebrew}` | Stops it all, and erases it → `204`, even when there was none. |
| `DELETE <base>/v1/telemetry` | The same, for every console and app of the account → `204`. |

`{homebrew}` is the id of the app that sends (§ 8.1), and `{console}` an id
that the client draws for the console, below: two apps of one console send a
document each, under the same `{console}`, and neither replaces the other's.
A platform named (§ 4.3) keeps nothing out of what the other routes read or
erase: a person stops from any of their devices.

All of it needs the scope `account` (§ 5.8), and no scope of its own: what a
token of that scope opens is the account's own data, which this is, and
what lets it leave the console is its user's agreement, which no scope
stands for. `features.telemetry` is above 0 for a token of an active account
that holds that scope, where the server offers telemetry.

**What the server says.** In the handshake (§ 4.2), to a caller for whom the
family is above 0:

```json
"telemetry": {"sections": ["system", "apps", "homebrew", "play", "transfers"],
              "uses": ["view", "statistics", "messages", "rankings", "downloads", "history"]}
```

`sections` are those it wants, and `uses` what it does with them:

| Use | What the server does |
|---|---|
| `view` | Shows it to its administrators, console by console, with the account's and the device's names. |
| `statistics` | Counts it with the other consoles'. |
| `messages` | Chooses by it whom an administrator's message goes to, which the message says (§ 5.9). |
| `rankings` | Counts the games it played and has among those of the other accounts, in lists that every user of the server sees (**Rankings**, below). |
| `downloads` | For `statistics`, `messages` and `rankings`, looks also at what this console downloaded, in the account's activity (§ 5.8). |
| `history` | Keeps what changed on this console, and not only its last state. |

- A server that offers this family MUST give `telemetry`, and in `limits`
  `telemetry_size`, the largest document in bytes, 64 KiB to 4 MiB, and
  `telemetry_days`, 30 to 366. [L-5.10-1] 1 MiB and 180 are fair defaults.
- A server MUST name every use it makes of telemetry, and no use that it does
  not make. [L-5.10-2] Its owner may offer the family without a step of
  theirs, since nothing comes before a person agrees, and MUST be able to turn
  off the family, and each use. [L-5.10-3] A server that no longer offers a use
  or a section MUST stop the one and erase what it kept for it alone, or for the
  other. [L-5.10-42]
- A later version adds sections and uses. A client MUST NOT send, nor agree
  to for its user, one that it does not know: it cannot say what it is.
  [L-5.10-4] The others stand.
- **Turned off**, the family is not at 0 while the server still keeps some:
  its user could no longer erase it. A server MUST instead give `uses` empty
  until it has erased all of it, and then may put the family at 0. [L-5.10-5]
  With `uses` empty it takes no document, makes no use of those it has, and
  still lists, gives and erases them.

**The agreement.** A client sends nothing because a server can receive it.

- Before its user agrees, a client MUST NOT send any telemetry, not even that
  they were asked or refused. [L-5.10-6] Agreeing is an act of theirs, made
  for this, on a screen that names the server, each section, each use, how
  long a history is kept, and who reads it.
- One act may accept everything, when the screen names everything. Where the
  choices are shown one by one, a client MUST NOT show one as already made,
  but one that the server proposes or requires (**What a server asks for**,
  below), which its line then says. [L-5.10-7] Nothing is agreed to before
  the act that closes the screen.
- Refusing MUST be as easy as accepting: on the same screen, in one act, shown
  with the same weight. [L-5.10-8] A client MUST NOT ask again what its user
  refused, unless they open the setting themselves. [L-5.10-9]
- An agreement is for one server, one app and what was on the screen. A client
  MUST ask again, for that alone, before it sends a section, accepts a use, or
  lets a history be kept for longer than its user was told, no limit being the
  longest; [L-5.10-10] until they answer, what they agreed to before goes on as it was. What
  they were told once and refused is not an addition. Rankings under a lower
  number of accounts than they were told are one, and wait for the answer
  (`L-5.10-50`).
- A client MUST let its user stop each section and each use, and all of it, as
  easily as they agreed, and say that stopping erases. [L-5.10-11] It tells the
  server at once or, offline, as soon as it can; it sends no document before
  it did. [L-5.10-12]
- Agreeing to sync, to backups, or to telemetry on another server or in
  another app MUST NOT be taken for this agreement. [L-5.10-13]

**What a server asks for.** Its owner may propose a choice, a section or a use,
or require it: no device then uses the server without it. The handshake says so
to every caller, before any token (§ 4.2):

```json
"asks": {"telemetry": {"sections": ["system", "apps", "play"],
                       "uses": ["view", "statistics", "history"],
                       "required": ["system", "view"], "proposed": ["play", "statistics"],
                       "history_days": 365, "held_from": "2027-01-12T00:00:00Z"}}
```

- `sections` and `uses` are those of `telemetry`, above; `history_days`, with
  `history`, and `rankings_accounts`, with `rankings`, are
  `limits.telemetry_history_days` and `limits.rankings_accounts`, absent as
  they are. `required` and `proposed` each name some of these sections and
  uses, and none is in both. A choice in neither is **optional**, as all were
  before.
- A server that proposes or requires a choice MUST give `asks`, [L-5.10-65]
  with what an account of its own reads in `telemetry` and in `limits`.
  [L-5.10-66] It MUST NOT propose or require a choice that its owner did not
  set so: until they do, every choice is optional. [L-5.10-67] One that
  requires anything MUST require one of `view`, `statistics`, `messages` and
  `rankings` at least, since a document needs one. [L-5.10-68]
- **Proposed.** A client may show the line of a proposed choice as made, and
  then says on it that the server proposes it. It asks nothing more of its
  user: one act still accepts, one refuses, and they are undone the same way.
- **Required, before pairing.** A client that reads a `required` that is not
  empty MUST ask its user, as **The agreement** says, before it asks for a
  code, [L-5.10-69] on a screen that marks each required choice and says that
  to refuse one is not to use this server. When they refuse, it MUST NOT ask
  for a code, and sends nothing. [L-5.10-70] A required section that the app
  does not read stays not known, which is no refusal.
- A later version adds choices, and other members to `asks`, each with a
  `required` of its own. A client that reads in a `required` a choice that it
  does not know, or a `required` that is not empty in a member that it does
  not know, cannot agree to it for its user (`L-5.10-4`): it MUST NOT pair,
  and says that the app is older than what this server asks. [L-5.10-71] What
  it does not know and is not required, it skips.
- `agreed`, in the pairing request (§ 5.2): the required choices that its user
  agreed to, without the sections that the app does not read. A client MUST
  send it only to a server that requires something, and only after that act.
  [L-5.10-72] A server MUST answer `403` `agreement_required`, and give no
  code, to a pairing request whose `agreed` lacks a use that it requires, an
  invitation's too; [L-5.10-73] its problem has the member `asks`, as the
  handshake gives it. It MUST NOT refuse one for a section that `agreed`
  lacks. [L-5.10-74] Its approval page shows `agreed` to whoever approves.
  Once paired, the client sends its first document at once.
- **Held to it.** A device **meets** what its server requires when it sent
  one entry at least, and each entry that it sent last has every required
  use in effect, and no required section refused or stopped. A server MAY
  hold a device that does not. It then MUST answer `403` `agreement_required`,
  with `asks`, to every call of that device but the handshake, § 5.8 and this
  section, [L-5.10-75] so that its user still sees what the server has, agrees
  again, erases it, or signs out; and MUST answer as before from the moment
  the device meets it again. [L-5.10-76] Holding erases nothing and revokes
  nothing.
- A token without the scope `account` can send no entry: a server MUST NOT
  hold its device, which nothing would free. [L-5.10-83]
- A server MUST NOT hold a device for a choice that it only proposes, nor for
  having sent no entry within a day of its pairing. [L-5.10-77] Where a choice
  becomes required, it MUST give `held_from`, a time (§ 2.3), [L-5.10-78] and
  MUST NOT hold before it, for that choice, a device that was paired by then.
  [L-5.10-82] A choice that is required no more holds no one from that
  moment, and what was agreed stands.
- **Stopping what is required.** Stopping stays as easy (`L-5.10-11`). A
  client MUST say first that this server requires the choice, and that the
  app will no longer use the server. [L-5.10-79] Once stopped, and likewise
  when it reads a required choice in `stopped`, gets that `410`, or `403`
  `agreement_required`, it MUST call nothing of that server but the handshake,
  § 5.8 and this section, [L-5.10-80] says which choice the server requires
  and where to agree again, and does not ask by itself (`L-5.10-32`).
- **Required later.** A choice that becomes required is an addition for a user
  who never answered for it: the client asks for it alone (`L-5.10-10`), says
  from when the server holds devices to it, and what they agreed to before
  goes on until they answer. For one who refused it, it is none
  (`L-5.10-9`): the client says so as above, when `held_from` is past.
- Apps of one author that share a token on a console (§ 5.8) each have their
  own agreement (`L-5.10-13`): one MUST NOT call the server, but as above,
  before its user agreed for it to what the server requires. [L-5.10-81]
- An older client reads no `asks` and sends no `agreed`: it pairs with a
  server that requires nothing, and gets `403` from one that does, whose
  `detail` says to update the app. An older server gives no `asks`: a client
  asks once paired, as before. Test vectors: `vectors/asks.json`.

**A document.**

```json
{"schema": 1, "consent": "Zk3vQ0s1T9bXhR7mWc2LpA",
 "uses": ["view", "statistics", "messages", "rankings", "history"], "history_days": 365,
 "rankings_accounts": 5, "refused": [],
 "app": {"name": "ExampleShelf", "version": "2.7.0"},
 "system": {"model": "switch-oled", "version": "23.0.1",
            "custom": {"name": "atmosphere", "version": "1.12.0"},
            "modules": [{"id": "org.example.agent", "name": "Example agent", "version": "0.4.0"}]},
 "apps": [
   {"title_id": "0100ABCD00010000", "app_id": "0100ABCD00010000", "type": "base", "version_code": 0},
   {"title_id": "0100ABCD00010000", "app_id": "0100ABCD00010800", "type": "update",
    "version_code": 196608, "version_name": "1.3.0"}],
 "homebrew": [
   {"id": "org.example.frostline", "version": "1.4.0", "build": 10400, "source": "server"},
   {"name": "Pocket Radio", "version": "0.6.0", "source": "manual"}],
 "play": {"first_week": "2026-W50", "last_week": "2026-W52", "partial": ["2026-W50", "2026-W52"],
          "titles": [{"title_id": "0100ABCD00010000", "weeks": {"2026-W51": 340, "2026-W52": 95}}]},
 "transfers": {"first_week": "2026-W49", "last_week": "2026-W52",
               "groups": [{"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000,
                           "slowed_by": {"network": 8, "limited": 2}}]}}
```

- `consent`: 16 to 64 letters, digits, `_` and `-`, drawn at random by the
  client each time its user agrees to something, and only then. A client MUST
  keep the same one until they do. [L-5.10-14] It lets the server tell a console
  that has not heard yet that its user stopped from one whose user agreed again.
- `uses`: those its user accepted, one of `view`, `statistics`, `messages` and
  `rankings` at least: `downloads` and `history` only add to them.
- `history_days`, REQUIRED with `history`: the days its user was told, or
  `null` when they were told that there is no limit. [L-5.10-15] A server takes
  any number of days, and gives it back as it came: one that goes back further
  than its calendar erases nothing.
- `rankings_accounts`, REQUIRED with `rankings`: the number of accounts its
  user was told, 1 or more. [L-5.10-48]
- `refused`: the sections the server wants and the user refused. A section that
  is **refused** is absent and listed here; one with **nothing** in it is
  there, and empty; one that is absent and not listed is **not known**: this
  app does not read it, or could not. A server MUST NOT take a section that is
  absent for an empty one. [L-5.10-16]
- `app`: the app that sends, and no other: each speaks of its own version.
- `system`: `version`, the system's, as in the profile's `requires.min`;
  `model`, a word of the profile (Annex A); `custom`, the modified system,
  whose `name` is a word of the profile too; `modules`, what runs in the
  background and that the app knows, each with a `name`, and an `id` where it
  is a homebrew. All are optional.
- `apps`: the games, updates and add-ons installed, each `app_id` once, with
  the fields of § 6.1: `version_code` is compared, `version_name`, optional, is
  read.
- `homebrew`: each with its `id` or, without one, its `name`; `version`, and
  `build` when it is known (§ 8.1); and `source`, optional: `server` when a
  client installed it from a server, which one is not said, or `manual`.
- `play`: minutes by game and by week, all the users of the console together.
  A week is an ISO 8601 one, of the console's own time zone: `2026-W52` starts
  on Monday. The document covers `first_week` to `last_week`, 12 weeks at
  most, and `partial` lists those it covers in part, such as the one that is
  not over. A week that is covered and not listed for a game is 0 minutes; one
  that is not covered is **not known**, and a reader MUST NOT show or count it
  as 0. [L-5.10-17] Test vectors: `vectors/telemetry.json`.
- `transfers`: how fast this console downloads from this server, and what
  slows it (**Downloads that are slow**, below).

What a client MUST NOT put in it: a day or an hour, a user's name or which
user played, a serial number or any hardware identifier, an address, the name
of a network, a place, a region, a language, or the space left. [L-5.10-18]

**The console's id.** `{console}` is 22 to 64 letters, digits, `_` and `-`. A
client MUST draw it at random, of 128 bits at least, never from an identifier
of the hardware or of an account, and use another one for another server or
another account of the same server. [L-5.10-19] The apps of one author may
share it on one console: a server then counts that console once.

**Receiving.**

- A server MUST answer `400` to a document that has a field of another form
  than above, an `app_id`, a game of `play` or a group of `transfers` twice, a section both present and refused, more than
  12 weeks (4 for `transfers`) or a week outside those it covers, none of the four uses,
  `history` without `history_days`, or `rankings` without `rankings_accounts`; and `413` to one above
  `limits.telemetry_size`; and keep what it had. [L-5.10-20]
- It MUST NOT keep a field that this text does not define, nor a section
  that it does not ask for; [L-5.10-21] a client that sends too much by mistake
  leaves nothing behind. One that bounds how many entries an account has answers
  `413` when that is reached, and drops none.
- The uses **in effect** are those of the document that the server offers and
  that were not stopped (below). A server MUST make no other use of the
  document. [L-5.10-22] When none of `view`, `statistics`, `messages` and
  `rankings` is left, it MUST answer `403` `forbidden` and keep nothing of it. [L-5.10-23]
- A document takes the place of the one before, whole. The server dates it
  when it receives it: a console's clock may be wrong.
- A client SHOULD send one a day at most, and one when its user changes a
  choice. [L-5.10-24] It sends one that did not change too: that it came says
  that the console is still there.

**An entry.**

```json
{"platform": "switch", "console": "Q7rT2mXv9KpLw4ZsB1nYcE", "homebrew": "org.example.shelf",
 "received": "2026-12-22T19:30:00Z", "size": 1184,
 "device": "Living room Switch", "device_id": "d_4kP9",
 "uses": ["view", "statistics", "history"], "sections": ["system", "apps", "homebrew", "play"],
 "refused": [], "stopped": ["messages"],
 "history": {"since": "2026-12-01", "days": 365}}
```

- `uses` are those in effect, `sections` those kept, `stopped` what was
  stopped at the server; `received` is given to the minute (its seconds are
  `00`), and `size` is that of the document kept, in bytes. `device` and
  `device_id` are those of the device that sent it last (§ 5.2, § 5.8).
- The document in `telemetry` is the one kept: its `uses` are those in effect
  too, and what was erased is not in it.
- **No use left.** An entry none of whose uses its server still makes, because
  its owner turned off the family or those uses, has `uses` empty, and its
  document as well. A server MUST still list it and give it, until it is erased,
  [L-5.10-43] and a client reads it like another. Only a document that is sent
  needs a use.
- `history` is there when that use is in effect: the first day it holds, and
  how many days it keeps, `null` without a limit.
- A server MUST give the account's entries, and no other's, to the account,
  [L-5.10-25] and leave out of a document it gives a token with a rating cap the
  games that the cap hides, in `apps` and in `play` (§ 5.6). [L-5.10-26]
- Beside the account, only its administrators read telemetry, on the server's
  own pages, and only for a use in effect. A server MUST NOT give it to
  another account, a peer or another server. [L-5.10-27] A ranking is not it: it
  says nothing of anyone (`L-5.10-53`).

**Stopping.** On the console that sent it, from another one, or on the server's
page (`account_url`, § 4.2):

- `{choice}` is a use or a section. A server MUST stop it at once, erase what
  it kept for it alone (the section; for `history`, the history), and list it
  in `stopped`. [L-5.10-28] It gives `404` where there is no such entry. When none of `view`,
  `statistics`, `messages` and `rankings` is left, all is stopped, as below. A console may
  also stop one by sending a document without that use, or with that section
  refused, which erases as much.
- To stop it all MUST erase the document and its history at once, and the
  server remembers only the ids of the console and of the app, and `consent`.
  [L-5.10-29]
- A console asleep then cannot put it back. While a document comes with
  the `consent` of the one that was stopped, a server MUST leave out what is in
  `stopped`, [L-5.10-30] and answer `410` `gone`, keeping nothing, when all was
  stopped. [L-5.10-31] Another `consent` is a new agreement, and clears both.
- A client MUST take `stopped`, and that `410`, as its user's own choice: it
  shows it so, sends no more of it, and does not ask again by itself.
  [L-5.10-32]
- When the device that sent it last signs out or is revoked, or the account is
  deleted (§ 5.7), a server MUST erase its entries as if all was stopped.
  [L-5.10-33] A client that signs out forgets its `consent`: pairing again asks
  again.

**How long.**

- A server MUST erase an entry, its history with it, when nothing came for it
  for `limits.telemetry_days`; [L-5.10-34] but one whose history has no limit, on
  both sides, stays until it is stopped.
- A server that offers `history` gives `limits.telemetry_history_days`, 1 at
  least, or leaves it out when it keeps a history without a limit: absent is
  the longest, so that a server that forgets it promises less privacy than it
  gives, never more. A client MUST say so before its user agrees. [L-5.10-35]
- A server MUST erase what a history holds that is older than the fewer of its
  own days and of the `history_days` of the last document, as soon as either
  goes down; [L-5.10-36] and the whole history of that console for that app,
  when a document of theirs comes without `history`. [L-5.10-37] Taken up again,
  it starts from nothing.
- A history MUST NOT hold a time finer than the day a document came, nor for
  play finer than the week. [L-5.10-38] It says when the server learned of a
  change, not when it was made, and holds nothing from before the agreement.
  A server SHOULD let the account read it whole, on its page. [L-5.10-39] This
  version gives no route for it.
- What was counted without the name of an account or the id of a console may
  stay after it is erased, and a server says so to its users. A server SHOULD
  keep telemetry out of its own backups, which would bring back what a person
  erased. [L-5.10-40]

**Downloads.** `downloads` keeps nothing more: a server reads the activity as
it is (§ 5.8), for as long as `limits.activity_days` says, and for the devices
whose entry has that use in effect. Whoever erases their activity takes it
from there too. A server MUST NOT use it so for the others. [L-5.10-41]

**Downloads that are slow.** The section `transfers` lets a server say to a
person, or to whoever runs it, why downloads are slow: the console's link, its
storage, or the server itself. It is a section like the others: a client asks
its user for it, for that alone where they agreed to the others before
(`L-5.10-10`), and sends nothing of it until they accept.

```json
{"first_week": "2026-W49", "last_week": "2026-W52",
 "groups": [{"link": "wifi", "bars": 1, "storage": "card", "downloads": 12, "rate": 9400000,
             "slowed_by": {"network": 8, "limited": 2}}]}
```

- *Which downloads.* Those that ended from `first_week` to `last_week`, 4 ISO
  8601 weeks at most, of the console's own time zone. A client MUST count
  only files that it read from this server or from the mirrors it names
  (§ 19.2, § 19.7), never those of another server or of a peer. [L-5.10-59]
  It MUST count only those that gave it 200,000,000 bytes and lasted 60
  seconds, at least: a shorter one says little. [L-5.10-60] A download lasts
  from its first request until its last byte is written, without the time it
  was paused, the console slept, or the server asked it to wait
  (`Retry-After`).
- *`groups`*: one for each `link` and `storage` that such downloads had; with
  none, the list is empty. `link` is `wifi` or `wired`; `storage`, where the
  file was written, `internal` or `card`. Either is left out when the client
  does not know it, or when it changed during the download.
- `bars`, optional, with `wifi` only: the strength of the signal, from 0 to 3,
  the median of the group's downloads.
- `downloads`: how many, 1 or more. `rate`: the median of their rates, each
  its bytes divided by how long it lasted, in bytes per second. A client MUST
  round it to two significant digits, a half up (9,437,184 is `9400000`). [L-5.10-61] Of
  an even number of values, a median is the lower of the two in the middle.
- `slowed_by`: how many of them each cause slowed, without the causes that
  slowed none:

  | Cause | The download was |
  |---|---|
  | `network` | waiting for bytes, and the server said nothing of itself |
  | `limited`, `busy`, `cold` | waiting for bytes, and the server said that word (§ 6.7) |
  | `processing` | decrypting, decompressing or checking |
  | `storage` | writing |

  A client MUST count a cause for a download only when it took 70 % of how long the
  download lasted, or more: one cause then, or none. [L-5.10-62] A download that
  none explains is in `downloads` alone, so that the causes may add up to
  less, never to more.
- *Words to come.* A later version adds links, storages and causes. A server
  MUST leave out a cause that it does not know, and a group whose `link` or
  `storage` it does not know, and take the rest of the document. [L-5.10-63] What a client reads
  back is read the same way.
- *Its history.* A history MUST NOT hold `transfers`: from one document to the
  next, it would tell the days of the downloads. [L-5.10-64]

It names no game, no file, no network and no day, and a client shows it to its
user as it would be sent. Test vectors: `vectors/transfers.json`.

**Rankings.** With `rankings`, a server gives lists of its games to its users,
as sections (§ 6.5) whose `kind` says what was counted:

| `kind` | In the order of | It reads |
|---|---|---|
| `most-played` | The accounts that played the game for 30 minutes or more over the period. | `play` |
| `rising` | How many more accounts did than over the period before, of the same length; a game that did not rise is not in it. Only a console whose document covers every week of both, and none in part, is counted. | `play` |
| `most-installed` | The accounts that have the game installed (its `base`), on the day of the count. | `apps` |
| `most-downloaded` | The accounts that downloaded the game over the period, by the devices for which `downloads` is in effect too. | The activity (§ 5.8) |

A server gives those it wants. A person who refused a section is only left out
of the lists that read it. A later version adds kinds that read these same
things; one that would read another needs a use of its own, since nobody agreed
to it here.

- *What it reads.* For `rankings`, a server MUST read nothing of a document but
  `play` and `apps`, and where it is the only one of the four uses in effect,
  keep no other section. [L-5.10-44] A client whose user accepted that one alone
  MUST send no other section. [L-5.10-45] A server that offers `rankings` wants
  one of these two at least.
- *How many accounts.* A game is in a list only when enough accounts count for
  it: the fewer they are, the easier it is to guess who. The server's owner
  chooses how many, from 1, which suits people who know each other; 5 is a fair
  default, and 10 where they do not. A server that offers `rankings` MUST give
  that number in `limits.rankings_accounts`, [L-5.10-46] and MUST leave out of
  each list a game with fewer (of the period itself, for `rising`). [L-5.10-52]
- *What its user is told.* Before its user agrees, a client MUST say that every
  user of the server sees these lists, and what that number means: that a game
  needs so many accounts or, at 1 or 2, that others may guess who plays.
  [L-5.10-58] A limit
  that is absent MUST be read as 1, never as a safer number. [L-5.10-47]
- *A lower number is another agreement.* While `rankings_accounts` of a document
  is above the server's own number, `rankings` MUST NOT be in effect for it, with
  what follows for a use that is not. [L-5.10-49] A client that reads a number
  below the one its user was told MUST ask again, for that alone, and leave the
  use out of what it sends until they answer. [L-5.10-50] A higher number asks
  nothing.
- *Accounts, not minutes.* An account MUST count once for a game, whatever its
  consoles, its apps and its minutes: [L-5.10-51] its consoles' minutes are added
  up, and where two apps of one console tell the same week of a game, the greater
  is taken. A server that knows that two `title_id`s are editions of one game may
  count them as one.
- *What is never said.* A server MUST NOT give a number of accounts, a number of
  minutes, a rise or a name with a ranking, in its title neither. [L-5.10-53]
  Games that are equal come in the order of their names, which tells nothing of
  the minutes.
- *When.* A period is 4 ISO 8601 weeks that are over, and the one before is the 4
  weeks before these. A server MUST count once a week at most, [L-5.10-54] so that
  no list shows what one person just changed; but it counts again, or takes the
  lists away, as soon as its owner raises the number. It gives `most-downloaded`
  only when it still had the whole period of the activity (`limits.activity_days`).
- *To whom.* A server MUST give a ranking only to a token of an active account,
  [L-5.10-55] never to a caller without one, even where its library is public.
  What the caller may not see is left out as everywhere (§ 5.6), and a list holds
  3 to 20 apps of the server's library, as it is given; with fewer, it is not
  given.
- *Stopping.* What a person stops is not in the next count, a week later at most;
  the lists already made name nobody, and a client says so. When the owner turns
  the use off, the lists MUST go at once. [L-5.10-56]
- A section drawn from telemetry or from the accounts' activity, whatever its
  `kind`, and without one too, MUST follow all of this. [L-5.10-57] One that comes
  from nobody, such as the owner's own choice or the last games added, does not
  need to.

Test vectors: `rankings` of `vectors/telemetry.json`.

No event tells of telemetry, and it is not in the account's activity.

### 5.11 Suspension

Whoever runs a server may suspend an access and lift the suspension later:
a whole account (`state` `frozen`, § 5.7), or, by the server's own means,
one device of it. Both read the same on the wire: the handshake gives
`account.state` `frozen`, and a route that needs the access answers `403`
`account_frozen`. A device lost or given away is revoked, not suspended.

**What it says.** The handshake of a suspended token, and the account in
§ 5.7, may give `suspension`:

```json
{"of": "device", "reason": "Back after the holidays.", "language": "en",
 "until": "2026-12-07T00:00:00Z"}
```

- `of`: `account` or `device`, what is suspended. A client reads a value it
  does not know as `account`.
- `reason`, optional: what the person who runs the server wrote for the one
  suspended; `language`, optional, the language they wrote it in.
- `until`, optional: when the server will lift the suspension by itself. A
  client shows it as a date, and reads the handshake to know whether it has
  been lifted: a console's clock may be wrong.

The rules:

- A server MUST give `suspension` only to a token whose access it suspends,
  and in the administration API (§ 5.7). [L-5.11-1]
- A server MUST put in `reason` only what its operator wrote to be read by
  that person: never a private note, a log line, another person's name or
  an address. [L-5.11-2]
- `reason` is plain text of 512 bytes of UTF-8 at most, with a line feed as
  its only control character: a server MUST refuse another with `400`.
  [L-5.11-3]
- A server that gives an `until` MUST lift the suspension at that time.
  [L-5.11-4]
- A client SHOULD show the reason, as the server's words and not its own.
  [L-5.11-5] It MUST show it as plain text, bounded, and open no address in
  it unless its user asks. [L-5.11-6]
- A server SHOULD also give the reason as the `detail` of its
  `account_frozen` errors, for a client that predates `suspension`.
  [L-5.11-7]

**Messages stay open.** A suspended person may still have to ask why, or
answer. A server that has messages (§ 5.9) SHOULD keep them open to a
suspended token that holds the scope `messages`, unless its operator closed
them for that suspension. [L-5.11-8] Then `features.messages` is above 0 in
its handshake, with the message limits, and the account's routes of § 5.9
answer as for an active one, their limits included.

- A server MUST open nothing else to a suspended token than the handshake,
  signing out (§ 5.8) and, where it keeps them open, the account's messages:
  every other feature stays at 0, the administration routes of an
  administrator's account and the event stream included. [L-5.11-9]
- A server MUST treat a suspended token as one without the scope `library`
  in its messages, and leave out every button but `answer` and `link`.
  [L-5.11-10]

A client offers the messages of a suspended access when `features.messages`
says so. It has no event stream: it reads them when its user opens them.

**Pairing again.** A suspension of one device holds its key.

- A server MUST NOT pair a device whose key is that of a suspended one, by
  an approval or by an invitation, whatever the account, while the
  suspension lasts, even after that device signed out. [L-5.11-11] It
  answers the approval with `409` `conflict` in § 5.7, and the pairing with
  an invitation with `403` `account_frozen`.
- A key proves only that a device kept it: an app whose data was erased, or
  a changed one, makes another. A server's approval page SHOULD warn
  whoever approves a pairing that the chosen account is suspended, or has a
  suspended device. [L-5.11-12]

Lifting a suspension gives back what the token had, and no more: the client
reads the handshake again. A server MUST erase `suspension`, its reason
with it, when it lifts it. [L-5.11-13]

### 5.12 Services

A **service** is a family that a server's owner offers beside the catalogue,
and that the user of an app turns on and off, server by server: what a
console keeps on the server or tells it, and what the server tells the
person. The catalogue (library, titles, homebrew, requests, the line) is not
one. A service bears its family's name:

| Service | Turned on by its user | Levels a server may set | Closed to new ones |
|---|---|---|---|
| `app_backups` (§ 9.5) | before the first backup (`L-9.5-12`) | optional, proposed, required | `limits.app_backups_new` |
| `saves` (§ 9) | before the app sends its first save | optional, proposed, required | `limits.saves_new` |
| `telemetry` (§ 5.10) | by the agreement (`L-5.10-6`) | those of its choices, in `asks.telemetry`: it is never named in `asks.services` | empty `uses` (`L-5.10-5`) |
| `messages` (§ 5.9) | on from pairing; its user may turn it off | optional | |
| `groups` (§ 28) | before the first exchange (`L-28-3`) | optional, proposed | `limits.groups_new` |

A later version adds services, each with its levels. A server has each one at
one **level**, the same for every account:

| Level | How it is said | What it means |
|---|---|---|
| disabled | the family at 0 (§ 4.2) | not offered; a right that an account lacks does the same to it alone |
| optional | in neither list below | as every service was before this section |
| proposed | in `asks.services.proposed` | the app may show it as chosen, saying that the server proposes it |
| required | in `asks.services.required` | a device that offers it does not pair without it |

```json
"asks": {"services": {"required": ["app_backups"], "proposed": ["saves"]}}
```

- A server MUST NOT name a service in `required` or `proposed` unless its
  owner set it so, it offers it and takes new ones, and the table admits that
  level for it; none is in both. [L-5.12-1] A server SHOULD let its owner
  turn each service off and set its level. [L-5.12-2]

**What a client does.** An app offers a service when it has it and asks for
its scope (§ 5.2).

- A client MUST NOT start sending for `saves`, `app_backups` or `groups`
  before an act of its user for that server, whether the service is proposed
  or required.
  [L-5.12-3]
- It MUST let its user turn each service off as easily as they turned it on,
  for that server alone, the others going on. [L-5.12-4] An agreement is for
  one server, one app and one service: agreeing to one MUST NOT be taken for
  another. [L-5.12-5]
- **Proposed.** It may show the line of a proposed service as made, saying
  that the server proposes it; the act that closes the screen turns it on,
  and refusing is as easy. A client skips a name in `proposed` that it does
  not know.
- **Required, before pairing.** A client that reads in `required` a service
  it offers MUST ask its user before it asks for a code, on a screen that
  names the server and says that to refuse is not to use it. [L-5.12-6] When
  they refuse, it MUST NOT ask for a code. [L-5.12-13] One screen may ask this and
  what § 5.10 requires. A required service that the app does not offer is not
  asked and is no refusal. A client that reads in `required` a name that it
  does not know, or one that admits no requirement in the table it knows,
  MUST NOT pair, and says that the app is older than what this server asks.
  [L-5.12-7]
- `agreed_services`, in the pairing request (§ 5.2): the required services
  that its user agreed to. A client MUST send it only to a server that
  requires a service it offers, and only after that act. [L-5.12-8] A server
  MUST answer `403` `agreement_required`, with `asks`, and give no code, to a
  pairing request whose `scopes` name a required service that its
  `agreed_services` lacks, an invitation's too. [L-5.12-9] Its approval page
  shows `agreed_services` to whoever approves.
- **A requirement is for pairing.** A server cannot tell what a console has
  turned on, and MUST NOT hold a paired device for a service (as § 5.10 holds
  one for telemetry). [L-5.12-10] To a device paired before a service became
  required, it is a proposed one.
- **Stopping what is required.** A client whose user turns off a service that
  they agreed to at pairing, and that the server still requires, MUST say
  first that this server requires it and that the app will no longer use the
  server. [L-5.12-11] Once it is off, it MUST call nothing of that server but
  the handshake, § 5.8, § 5.10 and the routes that erase what the service
  kept, until they turn it on again. [L-5.12-12]

An older client reads `asks.services` as a later member (`L-5.10-71`): it
pairs with a server that only proposes, and not with one that requires a
service; one that reads no `asks` at all gets `403` when it asks for a
required service's scope. An older server names no service: each one is
optional. Test vectors: `services` in `vectors/asks.json`.

**What else an app may turn off.** Other families have a face on a device too.
They are not services in the sense above: a server sets no level for them, none
is ever named in `asks.services`, and pairing asks nothing about them.

| What the user turns off | Families |
|---|---|
| Games | `library`, `changes` |
| Game sheets and their images | `titles` |
| Homebrew | `homebrew` |
| Cheats | `cheats` |
| Requests | `requests` |
| Games left for this console | `pickups` |
| Wishes and follows | `sync` |
| Rankings | `sections` |
| Mirrors and consoles nearby | `peers` |
| Going on without the server | `offline` |
| The server's companions | `companions` |

- An app that has one of these SHOULD let its user turn it off for that server
  alone, and on again as easily. [L-5.12-14] Each is on from pairing; what a
  section asks its user before the first use still holds (§ 19.4, § 20.1,
  § 27.5).
- While one is off, the app SHOULD call none of its routes on that server, nor
  show any of its entries. [L-5.12-15] For `pickups`, it first says that it
  accepts none (§ 23.1).
- Turning one off SHOULD erase nothing on the device, so that turning it on
  again is enough. [L-5.12-16]

What a server imposes, such as its line (§ 25), and what has no face on a
device have no switch.

## 6. Library (feature `library`)

A server MAY offer no library: it keeps saves, serves homebrew or relays
between a person's devices, and holds no game. Its `features.library` is then 0
for every caller, and it is conformant like any other (§ 17).

- Such a server MUST give 0 in `features` to `changes` and `sections` too,
  which are parts of the library, [L-6-1] and MUST answer `404` `not_found` on
  the routes of § 6.2 to § 6.5, never `401` or `403` to a token it takes.
  [L-6-2] A client older than this paragraph thus sees what is absent, and no
  access that was lost.
- It MUST NOT take the scope `library` from an account for that reason:
  [L-6-3] the scope covers the homebrew and the rest of the catalogue (§ 4.2),
  and tells a client that the account is not the reason.
- The files that another family names, such as a homebrew's packages, MUST
  still be served as § 6.6 says. [L-6-4]

To a client, `features.library` at 0 for a caller whose `account.scopes` hold
`library` says that this server has no library. Without that scope, this
account may not read one, and a frozen account reads nothing (§ 5.11).

- A client MUST NOT present a server with no library as an error, nor as a
  limit set on the account. [L-6-5]
- It SHOULD show no games for that server, rather than an empty list. [L-6-6]
- It MUST erase nothing from the device on that ground: the games installed,
  the server with its token and its pinned key, and what its user chose for it
  all stay. [L-6-7]

### 6.1 App

An app is one installable package: a base game, an update or an add-on.

```json
{"id": "a_9Qx2…",
 "platform": "switch",
 "title_id": "0100ABCD00010000",
 "app_id": "0100ABCD00010800",
 "type": "update",
 "version_code": 196608,
 "version_name": "1.3.0",
 "name": "Frostline Tales",
 "size": 734003200,
 "installed_size": 1073741824,
 "min_system": {"version": "18.1.0", "exact": true},
 "consoles": ["switch2"],
 "format": "nsz",
 "sha256": "3a7bd3e2…",
 "atlas": "Q900001",
 "added": "2026-10-28T19:02:11Z",
 "file": "<base>/v1/files/f_Zk…"}
```

- `id`: opaque, stable while the file does not change.
- `platform`: the platform it is for (§ 4.3).
- `title_id`: the game's id; `app_id`: this package's id, the same as
  `title_id` where the platform has no other. Both are opaque strings of 1
  to 128 letters, digits, `.`, `_` and `-`, compared exactly (case
  included), whose form the platform's profile gives (Annex A). An id is
  unique within its platform only. `changes` is never a title id (§ 7.3).
- `type`: a lower-case word from the profile's list. `base` (a game),
  `update` (a newer version of a game, in a package of its own) and `dlc`
  (an add-on) mean the same on every platform that has them.
- `version_code`: an integer, as the profile derives it; clients compare
  integers, never text. `version_name`, optional, is the version people
  read (`1.3.0`), never compared. Test vectors: `vectors/version-codes.json`.
- `size`: bytes, an integer of I-JSON's range (§ 2.3: 8 PiB at most). `installed_size`, optional: the bytes
  the app takes once installed, when the server knows them (an `nsz`'s,
  decompressed), which a client compares with its free space (§ 6.3).
- `format`: a lower-case word from the profile's list of package formats.
  A client MUST NOT install an app whose `format` it does not know: a
  server newer than the client, or a profile that grew, may list one. [L-6.1-3]
- `requires`, optional: what the device must provide to install and run the
  app, as an array of at most 8 lower-case tokens (`^[a-z0-9][a-z0-9-]{0,31}$`),
  each at most once. The profile lists its tokens and what each means
  (Annex A); an app with none needs nothing beyond its `format`. It is
  not the `requires` of a homebrew (§ 8.7), which is an object. A client
  MUST NOT install an app that has a token it does not know or cannot
  satisfy. [L-6.1-4] It MAY still list such an app, as unavailable, and
  say why (the format, the token): hiding it leaves the user wondering
  where the game went.
- `includes`, optional: the versions of the same game that this package
  already contains, as an array of at most 16 `{app_id, version_code}`
  (an `app_id` as above, a `version_code` as above), such as a base game
  stored with its update merged in. Once a device has installed the app, it
  has those versions too: a server counts them as installed (§ 6.3), and a
  client MUST NOT install an app of type `update` that an installed app
  `includes` at a `version_code` equal to the update's or above it. [L-6.1-5]
  Test vectors: `vectors/app-requires.json`.
- `min_system`, optional: the oldest system version the package asks of the
  device, `{"version": "18.1.0", "exact": true}`. `version` is a dotted
  version (§ 8.7) in the profile's own numbering (Annex A), and `exact` a
  boolean: `true` when the package itself states it, `false` when it is a
  floor that the server worked out (a system older than that cannot run the
  package, a newer one may still not). It is a warning that comes before the
  download, never a `requires` token: an old client refuses an app that has a
  token it does not know (`L-6.1-4`), while it ignores a field it does not
  know (`L-3.2-2`), so the field costs the clients that predate it nothing.
  A server MUST NOT give the system version as a `requires` token. [L-6.1-6]
  It MUST give `exact: true` only for a version the package states.
  [L-6.1-7] A client that reads the device's system version, and finds it
  below `version`, MUST say so before it downloads the package, with both
  versions. [L-6.1-8] It MAY then refuse the package when `exact` is `true`
  or leave the choice to the user, and it MUST NOT refuse it for
  `exact: false` alone. [L-6.1-9] A client that cannot read the device's
  version, or does not know the profile's numbering, says nothing and
  installs as it would without the field. Test vectors: `vectors/min-system.json`.
- `consoles`, optional: where the profile names several consoles of one
  platform (Annex A: `switch1` and `switch2`), those the package is made for,
  as an array of 1 to 8 lower-case words (`^[a-z0-9][a-z0-9-]{0,31}$`), each
  once. Like `min_system`, it is a warning before the download, and costs the
  clients that predate it nothing. It is not `arch` (§ 8.2): a package
  without `arch` runs everywhere, one without `consoles` says nothing.
  - A server MUST give it only when the package itself states it, as the
    profile says, or, for a homebrew's package, when its publisher does
    (§ 8.2, `L-8.2-14`); never from a file's name, from an id or from a mark
    that is missing. [L-6.1-10] It MUST NOT give it on a platform whose
    profile names no consoles. [L-6.1-11]
  - A client MUST read its absence as "not known", never as the platform's
    first console, and then installs as it would without the field.
    [L-6.1-12] It MUST read a well-formed name it does not know as another
    console than its own, not as an error. [L-6.1-13]
  - A client whose console is not listed MUST say so before it downloads the
    package. [L-6.1-14] It MAY then refuse it, or leave the choice to its
    user. One that cannot tell its own console says nothing.
  - What the file states holds over the field: a client that reads the
    console in the file it received MUST go by it, and say so before it
    installs when it is not its own, whatever `consoles` said. [L-6.1-15] Test
    vectors: `vectors/consoles.json`.
- `sha256`: of the file as served, lower-case hex. A server MUST give it,
  having hashed the file before it lists it. [L-6.1-1]
- `atlas`, optional: the game's id in [Atlas](https://atlas.boreale.dev/),
  the open data on games of Boréale: its Wikidata item, `Q` and digits
  (`Q900001`), the key of Atlas's `links.json`, which ties a game's ids on
  every platform together (a Switch title id, a Steam app id…). A client
  MAY read Atlas's data with it (how well known a game is,
  similar games); Atlas's files of one platform are keyed by that
  platform's own ids, which `links.json` gives. It is a hint about the
  game, never its identity: a client MUST NOT install or match anything by
  `atlas` alone. [L-6.1-2] Atlas is an external address (§ 7.1).
- `mirrors`, optional: other addresses of the same file, which a client may
  read it from (§ 19.2).
- `chunks`, optional: where the file's chunk index is, for an update that
  downloads only what changed (§ 22).

**Variants.** One game may be offered in several packages that differ in
`format`, in `requires` or in `consoles`: a plain one, and one stored with a compression
the device may not read. Apps MAY share an `app_id` and a `version_code`
when they differ in one of these. They are separate apps, each
with its own `id`, `size`, `sha256` and `file`, and the library lists each
of them: the client chooses (Annex B.15). Two apps with the same `app_id`, `version_code`,
`format`, `requires` and `consoles` are one package listed twice.

### 6.2 Listing

`GET <base>/v1/apps?platform=&type=&format=&title_id=&q=&sort=&page_size=&cursor=` →

```json
{"schema": 1, "items": [App, …], "total": 4123, "next": "c_…"}
```

- `platform` overrides `Lantern-Platform` (§ 4.3); `type` and `title_id`
  MUST filter, and `q` keep the apps whose `name` holds it, compared as
  § 2.3 says. [L-6.2-1] `q` is 256 bytes at most.
- `format`, optional, is one format word (§ 6.1) and keeps the apps of that
  format: a server MUST filter by it when it is given. A value that is no
  app's format gives an empty list, never an error, so that a client may ask
  for a format a server does not know. [L-6.2-7]
- `sort`: `name` (the default), by `name` compared as § 2.3 says;
  `added`, newest first; or `release`, newest first by the release of the
  app's title, those without one last. Ties MUST be broken by `id`,
  compared as bytes, smallest first, so the order is stable. [L-6.2-2]
- `cursor` is opaque; `next` is `null` on the last page. Reading with a
  cursor while the library changes MUST neither skip nor repeat an app.
  [L-6.2-3]
- A cursor MUST give `410` when it expired (the client then reads the list
  from its start), and `400` when the server never gave it, or gave it for
  another listing (or `410`, when the server cannot tell it from an expired
  one). [L-6.2-4]
- `page_size` is at most `limits.page_size`; a larger one MUST be lowered
  to it. [L-6.2-5] One that is not a positive integer, or a `q` above 256
  bytes, MUST give `400`. [L-6.2-6] Without `page_size`, the server
  chooses, within `limits.page_size`.
- `total`, optional, is how many items the whole listing holds for this
  caller and these filters, when the server counts them.

### 6.3 What the device is missing

`POST <base>/v1/apps/missing`, with `Lantern-Platform` (or `?platform=`):
`400` without one.

```json
{"schema": 1,
 "installed": [{"app_id": "0100ABCD00010000", "version_code": 0},
               {"app_id": "0100ABCD00010800", "version_code": 131072}],
 "want": ["update", "dlc"],
 "formats": ["nsp", "nsz"],
 "satisfies": ["fs-compression"]}
```

→ a listing (§ 6.2), for that platform, which MUST hold exactly: [L-6.3-1]

- with `update` in `want`: for each installed game, its newest update whose
  `version_code` is above the highest installed one of that game. An update
  is an app of type `update`, or, on a platform whose profile says that a
  newer package replaces the base, an app of type `base` of the same
  `app_id`;
- with `dlc`: the add-ons of installed games not installed;
- with `base`: the games not installed;

and, when the request has `formats` or `satisfies` (below), only the apps
the device can install: the apps whose `format` is in `formats` and whose
`requires` all are in `satisfies`. The filter applies to what the rules
above give, last: it leaves apps out, it never picks another version in
their place.

A server knows an installed app's game from its library, or from the
profile's rule when it has one. Paginated with `cursor` in the query.

`installed` is always sent, and may be empty (a console with nothing yet);
`want` holds one or more of `base`, `update` and `dlc`. A server MUST
answer `400` to a `want` empty or with another value, and to a `formats`
or `satisfies` that is not an array of at most 16 words (below); it ignores an
installed `app_id` it does not know; an `app_id` listed twice counts by its
highest `version_code`. [L-6.3-2]

`formats` and `satisfies` are optional and say what the device can install.
`formats` is an array of at most 16 format words (§ 6.1): the formats it
reads. `satisfies` is an array of at most 16 `requires` tokens (§ 6.1): the
ones it provides. When one is present, a server MUST leave out of the listing
the apps whose `format` is not in `formats`, and the apps whose `requires`
are not all in `satisfies`; an app without `requires` always passes the
second test, and an empty array is present (`formats: []` leaves out every
app). [L-6.3-3] When one is absent, that filter is not applied: a client
that does not send it gets every variant. A word of `formats` has the form
of a format word (`^[a-z0-9]{1,16}$`), a word of `satisfies` that of a token
(`^[a-z0-9][a-z0-9-]{0,31}$`); one that has not is malformed (`400`,
above), while a word or token no app has is no error.

**Included versions.** An installed `{app_id, version_code}` that equals an
app's own, whatever its variant, also installs that app's `includes`
(§ 6.1): a server MUST treat those as installed as well, for every rule
above, so that it never offers an update the device already has inside
a base game. [L-6.3-4]

**Free space.** The client decides what fits, not the server: it compares
its free space with each app's `installed_size` (its `size` when there is
none), and says which ones do not fit before it downloads them. The request
does not carry the device's free space. Only the device knows its storages
(a card, its own memory), what an install needs besides the package, and
what its user is about to remove; and the answer stays the same for every
device of a platform, which keeps it simple to compute and to cache.

### 6.4 Changes (feature `changes`)

`GET <base>/v1/changes?since=<token>` → `{"schema":1, "added":[App…],
"removed":["a_…"], "since":"<next token>"}`, for the platform the client
named, or every platform. Without `since`, it MUST return no apps and the
current token. [L-6.4-1] A `since` token MUST give `410` when it is too old
for the server (the client then reads the whole library again), and `400`
when the server never gave it (or `410`, as for a cursor, § 6.2). [L-6.4-2]
An app whose file changed is another app (its `id` changes, § 6.1): the
old id is in `removed`, the new app in `added`.
With `wait`, a request waits for what changes, and its document carries
the events of § 18 (§ 18.3).

### 6.5 Sections (feature `sections`)

`GET <base>/v1/sections` → `{"schema":1, "sections":[{"id":"new",
"title":"New", "apps":["a_…", …]}, …]}`: shelves the server curates. A
client MAY show them next to its own. The order of `apps` is the shelf's: a client
that shows it as one SHOULD keep it. [L-6.5-1]

A section may also say what it is:

```json
{"id": "played", "title": "Most played", "kind": "most-played",
 "period": {"first_week": "2026-W48", "last_week": "2026-W51"}, "calculated": "2026-12-21",
 "apps": ["a_7Hn3Wc", "a_9Qx2Lm", "a_4Tb8Vd"]}
```

- `kind`: a lower-case word of 32 characters at most, letters, digits and `-`.
  This text defines the rankings `most-played`, `rising`, `most-installed` and
  `most-downloaded` (§ 5.10), whose first app is the first of the list; a client
  that knows one may show it under its own words. A later version adds kinds: a
  client MUST treat a section whose `kind` it does not know as one without, with
  its `title`. [L-6.5-2]
- `period`: the first and the last week counted, ISO 8601 weeks (§ 5.10);
  `calculated`: the day of the count, in UTC.
- A server MUST give at most one section of each of these four kinds, with 3 to
  20 apps, one per game, `calculated` and, but for `most-installed`, `period`.
  [L-6.5-3]

### 6.6 Files

`GET <file>`:

- MUST support `Range` (`206`; `416` with `Content-Range: bytes */<size>`)
  and send `Content-Length`, `Accept-Ranges: bytes` and a strong `ETag`.
  [L-6.6-1]
- MUST send `Repr-Digest: sha-256=:<base64>:` (RFC 9530) on every response,
  whole (`200`) or ranged (`206`), and on `HEAD`: the digest of the whole
  file, the same as the app's `sha256`. [L-6.6-2]
- The bytes served MUST be those whose SHA-256 the document gives, of the
  size it gives, without a `Content-Encoding` (§ 2.1). [L-6.6-3]
- MUST honour `If-Range` with its `ETag` (RFC 9110 § 13.1.5): the range
  when the tag matches, the whole file (`200`) otherwise, so that a client
  resuming a file that changed starts again (Annex B.4). [L-6.6-6]
- A request of several ranges MAY get the whole file (`200`); a server MUST
  NOT answer `multipart/byteranges`, which no client of this text reads.
  [L-6.6-7] A suffix range (`bytes=-500`) is a range like another.
- The id in the path is opaque and not enumerable. It MAY expire: the
  client then reads the app again. An unknown or expired one MUST give
  `404` or `410`. [L-6.6-4]
- A server MAY offer a decompressed form of a compressed file under its own
  app entry (its own `format`, `size` and `sha256`), never silently.
- A client MUST check the SHA-256 of what it downloaded against the app's
  `sha256` before installing it, and refuse it when they differ, but for one
  that installs chunk by chunk as § 22.5 says. [L-6.6-5]

The same holds for every file the protocol points at: homebrew packages
(§ 8), save backups (§ 9) and cheat sets (§ 10).

### 6.7 What slows a file

A download goes at the pace of its slowest link, and a client sees only its
own side. When the slowest is the server, the server can say so with the
bytes, in the header `Lantern-Pace`, so that a client does not tell its user to
move closer to their Wi-Fi for nothing:

```
Lantern-Pace: limited;on=account;for=12600
```

It is an Item of RFC 9651, a token of this list, the one that weighs the most
when several are true:

| Word | What the server says |
|---|---|
| `limited` | It sends these bytes no faster than a limit that its owner set. |
| `busy` | It is sending as much as it can, to several at once. |
| `cold` | It does not have these bytes at hand and fetches them from a slower place first. The next time may be faster. |

With `limited`, two parameters, both optional:

- `on`: `account` or `device`, when the limit is placed on this caller's
  account, or on this device of theirs. Without it, the limit is the server's,
  or the server does not say.
- `for`: in how many seconds the limit ends, 1 to 604800 (a week). Without it,
  the server does not say, or it has no end.

**What a server does.** All of it is optional, and an older server sends none.

- A server that holds back or delays the bytes of a file SHOULD say so on the
  `200` or `206` that carries them, and on the `429` or `503` that has a client
  wait for them. [L-6.7-1] It goes by what it knows when the answer
  begins. A `HEAD`, which carries no bytes, has none.
- It MUST NOT send a word that is not true of these bytes, as far as it knows:
  a limit that is not reached slows nobody. [L-6.7-2]
- A limit placed on an account, or on one of its devices, is that account's
  business: a server MUST NOT tell it, here or anywhere else in this
  protocol, to another account, to a caller without a token, to a mirror or to a
  peer. [L-6.7-3] Its administrators, who set it, know it.
- It MUST NOT say more of the others with it: not how many they are, nor who,
  nor where the bytes come from. [L-6.7-4] Where few people share a server,
  `busy` says that another one is downloading, and `cold` that nobody read this
  file lately: its owner may prefer to leave them out.
- A server that limits SHOULD slow the bytes rather than refuse them, and keep
  some coming: a client takes a connection that stays silent for a lost one
  (Annex B.1). [L-6.7-5]
- A mirror or a peer MAY send the header, of itself alone, and MUST NOT give
  `on`: it knows no account. [L-6.7-6]

**What a client does.**

- A client MUST read as absent a header that it cannot read, that is longer
  than 256 bytes, or whose word it does not know, and leave out a parameter
  that it does not know or whose value is of another form. [L-6.7-7] Absent
  says nothing, and not that the server is fast.
- It is a hint for people. A client MUST NOT take it for an error, nor check
  less, nor ask for more at once because of it. [L-6.7-8]
- It shows it in its own words, in its user's language, and only once it saw
  for itself that the download waits for the server (Annex B.20).

Test vectors: `pace` of `vectors/transfers.json`.

## 7. Titles (feature `titles`)

What the server knows about a game, on one platform: the sheet a client
shows next to its apps. Read with the scope `library`.

### 7.1 A title

`GET <base>/v1/titles/{title_id}` →

```json
{"schema": 1, "platform": "switch", "title_id": "0100ABCD00010000",
 "language": "en", "name": "Frostline Tales",
 "publisher": "Fjord Works", "developer": "Fjord Works",
 "release": "2025-03-14", "updated": "2026-10-28T19:02:11Z",
 "atlas": "Q900001",
 "genres": ["adventure", "puzzle"], "tags": ["co-op", "winter"],
 "players": {"min": 1, "max": 4, "online": true, "online_max": 8},
 "ratings": [{"system": "PEGI", "rating": "7"}, {"system": "ESRB", "rating": "E10+"}],
 "languages": ["en", "fr", "ja"],
 "summary": "Guide a lantern-bearer across a frozen archipelago.",
 "description": "…",
 "icon": {"url": "<base>/v1/media/9f2c….jpg", "width": 256, "sha256": "9f2c…"},
 "banner": {…}, "screenshots": [{…}],
 "video": {"url": "https://video.example.org/frostline", "external": true},
 "scores": [{"source": "Example Press", "by": "critics", "score": 82, "count": 41}],
 "popularity": {"score": 64, "trend": 12},
 "similar": ["0100EFEF00020000"],
 "also_on": [{"store": "steam", "name": "Steam", "url": "https://store.example.org/app/900010"}],
 "credits": [{"about": "summary", "source": "Example Encyclopedia",
              "url": "https://wiki.example.org/Frostline_Tales", "license": "CC-BY-SA-4.0"}]}
```

- `platform` and `title_id`: as an app's (§ 6.1). A title is per platform:
  the same game on two platforms has two titles. A title of the library
  MUST be served for its platform, and an unknown one give `404`.
  [L-7.1-1]
- `language` says which language `summary` and `description` are in, the
  best the server has for `Accept-Language` (§ 2.2).
- `atlas`, optional: the game's Atlas id (§ 6.1).
- `genres`: zero or more of a fixed list, `action`, `adventure`, `rpg`,
  `strategy`, `simulation`, `sports`, `racing`, `puzzle`, `platformer`,
  `shooter`, `fighting`, `music`, `party`, `education` and `other`. A later
  version may add genres: a client shows a genre it does not know as
  `other`. `tags` are free words (32 at most, 64 bytes each).
- `players`: `min` and `max` on one device; `online` whether it plays
  online, and `online_max` how many at most.
- `ratings`: the age ratings, each `system` an organisation's short name
  (`PEGI`, `ESRB`, `CERO`, `USK`, `ACB`, `CLASSIND`, `GRAC`…) and `rating`
  its rating as that organisation writes it (`7`, `E10+`, `A`). Rating caps
  read them (§ 5.6).
- `release`: the date the game came out; `updated`: when this sheet last
  changed.
- `icon`, `banner`, `screenshots` (16 at most): images. An image on the
  server's origin SHOULD be content-addressed and served with a long cache
  lifetime. [L-7.1-2] An image elsewhere MUST be marked
  `"external": true`. [L-7.1-3]
- `video`: a page or a video elsewhere, always `external`.
- A client MUST NOT send a token, or any credential, to an `external`
  address. [L-7.1-4] It SHOULD open a `video` only when the user asks.
  [L-7.1-5]

What a server may also know of the game, from its own data or from open data
such as Atlas's. Every field is optional, and a client that does not know
one ignores it (`L-3.2-2`):

- `scores` (8 at most): what people thought of the game, one entry per
  source. `source` is the name a person reads (32 characters at most), `by`
  is `critics` (the press) or `players` (a value a client does not know is
  another kind of crowd, shown under the source's name alone), `score` an
  integer from 0 to 100 and `count`, optional, how many reviews or votes it
  comes from. Scores of two sources are not on one scale: a client shows
  each with its source and does not average them.
- `popularity`: `score`, from 1 to 100, how well known the game is, and
  `trend`, optional, how much more or less it was looked up lately, in
  percent (-100 at least). Both compare games of one server's source; they
  are for sorting and highlighting. A server MAY leave a change of
  `popularity` alone out of § 7.3, which keeps a daily figure from sending
  the whole library again.
- `similar` (16 at most): the `title_id` of games like this one, the closest
  first. A server MUST list there only other titles of the same platform
  that it serves to this caller, so that a rating cap (§ 5.6) or a share
  hides a game here too. [L-7.1-6]
- `also_on` (16 at most): the other stores that sell the game. `store` is a
  lower-case word (`steam`, `ps`, `xbox`, `gog`, `epic`…; a client shows one
  it does not know by its `name`), `name` the store's name for a person, and
  `url`, optional, the game's page there.
- `credits` (16 at most): whom a part of the sheet comes from. `about` is the
  field it credits (`summary`, `description`, `screenshots`, `scores`…),
  `source` the name to show, `url`, optional, the page it comes from, and
  `license`, optional, its SPDX identifier. A server MUST give a credit for
  what it takes from a source whose terms ask for one [L-7.1-7], and a client
  that shows that field MUST show the source on the same screen or one step
  from it. [L-7.1-8]

The `url` of `also_on` and of `credits` is an `https` page elsewhere: a client
treats it as it treats `video`'s (`L-7.1-4`, `L-7.1-5`).

### 7.2 Many titles at once

`GET <base>/v1/titles?ids=<id>,<id>,…` (100 at most, comma-separated) →
`{"schema":1, "titles":[Title…], "unknown":["…"]}`: the titles the server
has among those ids, for the platform the client named (or for each
platform that has the id), and the ids it does not know. A server MUST put
every id asked for in one of the two lists, an id asked twice once, and
answer `400` to more than 100 ids or to none. [L-7.2-1]

### 7.3 Changes

`GET <base>/v1/titles/changes?since=<token>` → `{"schema":1,
"titles":[Title…], "removed":[{"platform":"switch","title_id":"…"}],
"since":"<next token>", "more":false}`: the titles added or changed, and
those removed, since the token; a server MUST follow § 6.4's rules for
them, its tokens likewise. [L-7.3-1] A server MAY give part of them: `more` is
then `true`, and the client asks again with the new `since`.

## 8. Homebrew (feature `homebrew`)

The homebrew a server offers: apps, games, ports and tools made by their
authors, read with the scope `library`. Mods (files that change a game) are
out of scope for this version.

### 8.1 An entry

`GET <base>/v1/homebrew/{id}` →

```json
{"schema": 1,
 "id": "org.example.frostline", "platform": "switch",
 "kind": "app", "name": "Frostline", "author": "Noor",
 "tags": ["journal", "night mode"], "version": "1.4.0", "build": 10400,
 "license": "MIT", "source": "https://code.example.org/noor/frostline",
 "language": "en", "summary": "A pocket journal for long nights.",
 "description": "…",
 "icon": {"url": "https://media.example.org/frostline/icon.jpg", "external": true},
 "screenshots": [],
 "requires": {"text": "Atmosphère 1.7 or later", "min": {"atmosphere": "1.7.0"}},
 "updated": "2026-10-29T08:00:00Z",
 "package": {"format": "zip", "file": "<base>/v1/files/f_…",
             "size": 482113, "installed_size": 471136,
             "sha256": "…", "manifest_sha256": "…",
             "manifest": [{"path": "/switch/org.example.frostline/frostline.nro",
                           "size": 471040, "sha256": "…"},
                          {"path": "/config/org.example.frostline/settings.ini",
                           "size": 96, "sha256": "…"}]},
 "signature": {"alg": "ed25519", "public_key": "<base64>", "value": "<base64>"}}
```

- `id`: stable, in reverse-DNS form, lower-case (`org.example.frostline`):
  the author's, and the same for every version. Ids under `local.` are a
  server's own, for a homebrew whose author gave none; they are stable on
  that server only. An id is unique within its platform.
- `system_id`: the id the platform itself gives the installed software,
  where it has one (Annex A: a Vita or PS4 title id, a 3DS title id, an
  Android package name).
- `kind`: what it is: `app`, `game` (a game of its own), `port` (a game
  ported to the platform, § 8.6), `emulator`, `tool`, `overlay` (shown over
  other software), `sysmodule` (runs in the background with the system) or
  `theme`. A reader MUST read a kind it does not know, or none, as `app`.
  [L-8.1-1]
- `genres`, optional: zero or more of the genres of a title (§ 7.1), from
  the same fixed list, read the same way (a genre a reader does not know is
  `other`). They are meant for a `game` or a `port`; another kind MAY have
  them.
- `tags`, optional: free words for the rest, such as `video player` or
  `file manager` (§ 13 bounds them, as a title's).
- A client builds its shelves from `kind` (Games, Ports, Emulators, Tools,
  Overlays…) and, within them, sub-shelves from `genres`. An entry has no
  other shelf field: an earlier draft's `category` is gone, and a server
  MUST NOT write it. [L-8.1-2]
- `name`, `author`, `summary` and `description` (localized, `language` as
  for a title, § 7.1), `icon` and `screenshots` (images, § 7.1).
- `license`: an SPDX licence expression; `source`: where its code is.
  `assets_license`, optional: the licence of the free or replacement
  assets it bundles, when it differs (SPDX, `LicenseRef-` allowed).
- `version` is for people; `build` is an integer that grows with every
  version, and the one a client compares.
- `requires`, optional: what the device needs (§ 8.7): `text` for people,
  the conditions a client checks before it offers the package (`min` and
  `gpu`), and `homebrew`, the homebrew it needs (a runtime, a loader, a
  plugin), each `{"id":…, "min_build":…}` of the same platform, which a
  client installs first, or says which one is missing.
- `ratings`, optional: age ratings, as a title's (§ 7.1); rating caps read
  them (§ 5.6).
- `atlas`, optional: for a `game` or a `port`, the Atlas id of the game
  (§ 6.1).
- `updated`: when this entry last changed.
- `package`: the package (§ 8.2); `packages`, optional, more packages of
  the same build for other architectures (§ 8.2); `console_packages`,
  optional, more packages of the same build for other consoles (§ 8.2).
- `port`, for a `kind` `port` only: what § 8.6 says.
- An entry MUST be the same on its own route as in a listing, but for the
  manifests the listing leaves out. [L-8.1-3] An unknown id MUST give
  `404`. [L-8.1-4]

### 8.2 Packages and manifests

A package is one file, downloaded like an app's (§ 6.6): `format`, `file`,
`size`, `sha256` and `manifest_sha256` are REQUIRED. [L-8.2-1]
`installed_size`, optional, is what it takes once installed (for an
archive, its manifest's sizes added up). It is either:

- **a single file**, of one of the profile's formats: `path` says where it
  goes on the device (the profile says where a format goes); or
- **an archive** (`zip`) with a **manifest**: every file it installs, its
  `path` on the device, `size` and `sha256`, all REQUIRED. [L-8.2-2] The
  archive MUST hold each of them under its path without the leading `/`,
  of that size and SHA-256; anything else in it is ignored. [L-8.2-3]

A single file is a manifest of one entry: its `path`, `size` and `sha256`.
Where the profile says the platform's own installer installs a format, the
package has no `path`, and its manifest is empty (`[]`).

A `path` is absolute on the device's storage, as the profile maps it: it
starts with `/`; its parts are separated by `/`, none empty, `.` or `..`;
it has no `\`, `:`, `"`, control character or NUL; a part is 255 bytes at
most, the path 1024. No two paths of a manifest are the same when case is
ignored, compared as § 2.3 says. A server MUST NOT serve a manifest that breaks these rules, or
whose paths lie outside the profile's roots for homebrew (Annex A).
[L-8.2-4] Test vectors: `vectors/paths.json`.

`manifest_sha256` is the SHA-256, lower-case hex, of the manifest's
canonical form: the JSON array of its entries sorted by `path` (as UTF-8
bytes), each entry `{"path":…,"sha256":…,"size":…}` with its keys in that
order, no space, and characters other than ASCII written as they are, in
UTF-8. A server MUST give the digest of the manifest it serves. [L-8.2-5]
A listing (§ 8.5) leaves `manifest` out and keeps `manifest_sha256`; the
entry's own route has both.

On a platform with several architectures (Annex A), a package MAY carry
`arch`, the list of those it runs on: `aarch64`, `armhf` (32-bit ARM, hard
float), `x86`, `x86_64` or `riscv64` (64-bit RISC-V); a later version may
add others, of 1 to 32 lower-case letters, digits and `_`. A name not of
that form breaks this text. A reader MUST treat a well-formed name it does
not know as not its own architecture: it never installs a package for that
name alone. [L-8.2-6] A package without `arch` runs on every architecture
of its platform (a package for a runtime, such as a script or bytecode,
has none). Each package of `packages` MUST have an `arch`, and a
`signature` when the entry is signed (§ 8.4). [L-8.2-7] A client takes a
package whose `arch` lists its own, or else one without `arch`; it MUST
skip the others, and install nothing when none fits. [L-8.2-8] On a
platform with one architecture (Annex A says so), a package MUST NOT carry
`arch`. [L-8.2-9]

On a platform whose profile names several consoles (Annex A), a package MAY
carry `consoles`, those it is made for, under the rules of an app's (§ 6.1,
`L-6.1-10` to `L-6.1-15`). A server MUST give an archive's `consoles` only
when every program in it states the same: one that states none, beside one
that does, leaves the field out. [L-8.2-10]

A server MAY also give `consoles` to a package of which no program states
one, from what the publisher of that file says apart from it: a file that a
catalogue of homebrew lists for the first Switch alone is `["switch1"]`. A
server that does so MUST give every console the publisher lists that same
file for, and no other. [L-8.2-14] A client MAY list apart the entries that
have no package for its console; it MUST NOT then hide them without a way to
reach them. [L-8.2-15]

An author who builds the same
version for each console has one entry: `package` holds one build, and
`console_packages` the others, of the same `build`.

- Each package of `console_packages` MUST have `consoles`, and a `signature`
  when the entry is signed (§ 8.4), and no console may be in two packages of
  an entry. [L-8.2-11] A client that predates this field installs `package`: a
  server SHOULD put there the one for the platform's first console.
  [L-8.2-12]
- A client that knows its console MUST take, of `package` and
  `console_packages`, the one whose `consoles` lists it, or else `package`,
  with the warning of `L-6.1-14` when its `consoles` lists others; it never
  takes a package of `console_packages` that does not list its console,
  unless its user asks for that one. [L-8.2-13] Test vectors:
  `vectors/consoles.json`.
- They are not in `packages`: clients that predate this text skip a package
  without `arch` there, or refuse an entry with several packages on a
  platform of one architecture.

A package MAY carry `mirrors`, as an app (§ 19.2), and `chunks` (§ 22).

Where the profile says so (Android), a package also carries
`signer_sha256`: the SHA-256, lower-case hex, of the certificate the
platform's own signature of the package uses.

### 8.3 Installing

A client MUST:

- refuse a package whose download does not match its `sha256`, or a file
  of an archive that does not match its manifest entry; [L-8.3-1]
- refuse a manifest with a path that breaks § 8.2, or that lies outside the
  profile's roots for homebrew (Annex A), and install nothing of it;
  [L-8.3-2]
- write only the manifest's paths, and only files: never follow a link
  out of them; [L-8.3-3]
- write without asking only under the profile's roots that need no
  consent; for any path elsewhere, show every such path to the user and
  install only when they agree; [L-8.3-4]
- refuse an entry whose `system_id` is that of software another `id`
  installed, and install nothing of it; [L-8.3-5]
- keep each installed manifest, and uninstall by it alone: remove its
  files, then the folders it made that are left empty, nothing else. An
  update removes the files of the old manifest the new one no longer has.
  [L-8.3-6]

A server MUST NOT serve two entries of the same platform with the same
`system_id`. [L-8.3-7]

### 8.4 Signature

An author MAY sign their packages with ed25519 (RFC 8032). The entry then
carries `signature`: `alg` (`ed25519`), `public_key` (the 32 bytes of the
key, base64) and `value` (the 64 bytes of the signature, base64).

The signed bytes are the UTF-8 bytes of the JSON object

```text
{"build":<build>,"id":"<id>","manifest_sha256":"<hex>","platform":"<platform>","purpose":"lantern-homebrew-1","sha256":"<hex>"}
```

with these keys in this order, no space, `build` in decimal, and the
entry's values, `sha256` and `manifest_sha256` those of `package`. Each
value's form (§ 8.1, § 8.2, § 4.3) leaves nothing to escape, so the bytes
are the same for every writer. A package of `packages` or of
`console_packages` carries its own `signature`, by the same key, over the same object with its own `sha256`
and `manifest_sha256`. Test vectors: `vectors/homebrew-signatures.json`.

- A server MAY serve a signature it is given, as given; it does not sign
  for an author. It SHOULD check a signature before it serves it. [L-8.4-1]
- A client MUST check the signature of the package it installs when there
  is one, and refuse the package when it does not verify. [L-8.4-2]
- A verifier of an Ed25519 signature (of a homebrew here, of a request in
  § 5.4) MUST decode the public key and the signature's R first, and
  refuse the signature when either does not decode, is not encoded
  canonically (a y of p or more, or x = 0 with its sign bit set), or is one
  of the 8 points of small order ([8]P is the identity), and when S is L or
  more; only then does it check the equation. [L-8.4-4] Without that, a key
  and an R of small order with S = 0 pass the cofactorless equation for
  about one message in 8, and anyone can forge. Test vectors:
  `vectors/ed25519-refused.json`.
- On the first install of an `id`, the client pins its `public_key` (or
  that it had none). A later version signed by another key, or unsigned
  after a signed one, MUST be refused unless the user explicitly accepts the
  change, after the client showed both keys' short fingerprints (the
  SHA-256 of the 32 bytes, in the form of § 5.3). [L-8.4-3]
- A server MUST NOT serve a signature that L-8.4-4 refuses. [L-8.4-5]

### 8.5 Routes

- `GET <base>/v1/homebrew?platform=&q=&kind=&genre=&page_size=&cursor=` →
  a page (§ 6.2) of entries, sorted by name: `{"schema":1,
  "items":[Entry…], "total":12, "next":null}`. `q` keeps the entries whose
  name holds it, case ignored; `kind`, those of that kind (as a reader
  reads it, § 8.1); `genre`, those whose `genres` hold it. These filters
  MUST keep those entries and no others. [L-8.5-1] A `kind` or a `genre`
  that is not a lower-case word (1 to 32 letters, digits and `_`, starting
  with a letter) MUST give `400`; one the server does not know, an empty
  page. [L-8.5-2]
- `GET <base>/v1/homebrew/{id}` → the entry (§ 8.1), with its manifests.
- `POST <base>/v1/homebrew/updates`, with a platform (§ 4.3):
  `{"schema":1, "installed":[{"id":"org.example.frostline", "build":10300}]}`
  → a page that MUST hold the entries of those ids whose `build` is above
  the installed one, and only those, paginated with `cursor` in the query,
  like § 6.3. [L-8.5-3]

### 8.6 Game ports

A port (`kind` `port`) is a game ported to the platform, such as a source
port or a recreation of a game's engine, that may run on the data of the
user's own copy of the original game. A server MUST NOT serve that data: a
port's package holds the port and, at most, assets free to share, and no
route of this family serves a file the port requires from the user.
[L-8.6-1]

An entry of kind `port` has a `port` object:

```json
"port": {
  "original": {"name": "Harbor Lights", "year": 1998, "developer": "Fjord Works",
               "stores": [{"store": "gog", "id": "1207658000",
                           "url": "https://store.example.org/harbor-lights"}]},
  "engine": {"name": "Lighthouse", "version": "2.1.0",
             "source": "https://code.example.org/lea/lighthouse"},
  "data_root": "/switch/harborlights/",
  "assets": "user_owned",
  "requires_data": [
    {"path": "data/HARBOR.PAK", "size": 214748364,
     "accept": [{"sha256": "…", "label": "1.0"}, {"sha256": "…", "md5": "…", "label": "1.1"}],
     "hint": "In the folder where the game is installed."},
    {"one_of": [[{"path": "music/THEME.OGG", "hint": "From the soundtrack edition."}],
                [{"path": "data/MUSIC.PAK", "hint": "Next to HARBOR.PAK."}]],
     "optional": true}]}
```

- `original`: the game it ports: its `name`, and, optional, its `year`, its
  `developer`, the `stores` that sell it (each `store` an Atlas store name,
  its `id` there, and its `url`, external: § 7.1) and its `title`
  (`{"platform", "title_id"}`) when a server has it as an app.
- `engine`: its `name`, and, optional, its `version`, its `source` and its
  `license` when it differs from the entry's.
- `assets`: where the game's assets come from: `included` (free assets in
  the package, under `assets_license`), `demo_included` (a demo's data, free
  to share, in the package), `free_external` (free data the user fetches
  elsewhere) or `user_owned` (from the user's own copy). A reader reads a
  value it does not know as `user_owned`.
- `data_root`: the folder where the port expects its data, as an absolute
  path (§ 8.2) that ends with `/`. It lies under the profile's areas for
  ports' data (Annex A); the user approves it once, at the first install.
  From then on the client may write the user's data files there without
  asking again; the port's own files still follow the manifest's roots
  (§ 8.3).
- `requires_data`: the files the user supplies, each either a file or a
  group:
  - a file: `path`, relative to `data_root`, exact (case included): parts
    separated by `/`, as § 8.2 says, but without the leading `/`, and with
    no drive letter; `size`, optional, in bytes; `accept`, optional, the
    known versions of the file the port takes, each with a `label` and one
    or more of `sha256`, `sha1` and `md5` (lower-case hex); `hint`, which
    every file has, where the user finds it in their copy, localized like `description`, and
    never pointing at a download of it; and `optional`, `true` when the
    port runs without it (`false` when absent);
  - a group: `one_of`, two or more lists of files, of which one is enough,
    and `optional` as for a file.
- A server MUST serve a port's object of these forms, its `data_root` in
  the profile's areas. [L-8.6-2]

A client MUST:

- refuse a port whose `data_root` or one of whose data paths breaks these
  rules, and install nothing of it; [L-8.6-3]
- before it launches the port, check that each file that is not optional
  is present, and, when an `accept` gives it, that its SHA-256 is one of
  them (it MAY check `sha1` and `md5` where no `sha256` is given);
  otherwise, launch nothing, and show the user each missing or unknown
  file with its `hint`; [L-8.6-4]
- never fetch that data from the network: the user copies it from their
  own copy, by the means the device has. [L-8.6-5]

A port's data files are never in its manifest: an update or an uninstall
(§ 8.3) never removes or overwrites them.

### 8.7 Requirements

`requires` says what a device needs to run an entry:

```json
"requires": {"text": "glibc 2.30, OpenGL ES 2 or Vulkan, 1 GiB of memory, 640×480",
             "min": {"glibc": "2.30", "ram_mb": 1024, "screen": "640x480"},
             "gpu": ["gles2", "vulkan"],
             "homebrew": [{"id": "org.example.lanternlight-runtime", "min_build": 200}]}
```

- `text`, REQUIRED: the requirements, for people. [L-8.7-1]
- `min`: the lowest the device may have. Its keys are those of the
  profile (Annex A), such as `firmware`, as dotted numbers (`18.0.0`),
  and these, which any profile may use:
  - `glibc`: the version of the GNU C library, dotted (`2.30`);
  - `ram_mb`: the memory, an integer, in MiB (`1024`);
  - `screen`: the screen's size in pixels, `<width>x<height>` (`640x480`):
    the device's width and height are each at least those.
- `gpu`: the graphics interfaces the entry can use, `gles2`, `gles3`
  (OpenGL ES 2 and 3), `gl` (desktop OpenGL) and `vulkan`: the device must
  offer at least one of them. A later version may add names.
- `homebrew`: the homebrew it needs (§ 8.1).

`min` and `gpu` are conditions. A client MUST check them before it offers a
package: [L-8.7-2]

- a condition it can read and that the device fails: the client does not
  install the package, and says which condition fails and why (`glibc
  2.30 or later; this device has 2.28`);
- a condition it cannot read (a key or a `gpu` name it does not know, a
  value of another form, or something it cannot learn of the device): the
  client still offers the package, with a warning that names the
  condition, and shows `text`;
- otherwise it offers the package. Two dotted versions compare part by
  part, as numbers, a missing part being `0`.

Test vectors: `vectors/requires.json`. A key of `requires` this text does
not list is a condition a client cannot read, but for a vendor's own
(`x-<vendor>-`, § 3.3), which it ignores.

A server only serves the conditions, as the entry's author gave them: it
MUST keep the keys it does not know, and never judge a device by them nor
filter a listing with them. [L-8.7-3]

## 9. Save backups (feature `saves`, scope `saves`)

### 9.1 Backups

`GET <base>/v1/saves?platform=&title_id=` → `{"schema":1, "saves":[Save…]}`,
which MUST hold the account's own backups, newest first per title (the
order of the titles is the server's), where a save is: [L-9.1-1]

```json
{"platform": "switch", "title_id": "0100ABCD00010000", "save_id": "s_03",
 "created": "2026-10-30T09:12:00Z", "size": 1052672, "sha256": "…",
 "kind": "account", "game_version_code": 196608, "profile": "Lea",
 "note": "Chapter 4", "device": "Lea's Switch"}
```

- `slot`, optional: which of the title's save folders it is, where a title
  has several (Annex A), as the platform names it (1 to 64 letters,
  digits, `.`, `_` and `-`).
- `kind`: `account` (a user's save), `device` (the device's, shared by
  its users), `bcat` (data the system downloaded for the game), `cache`, or
  `other`, as the profile maps the platform's own kinds. A backup sent
  without one has none, and a reader reads it as `other`.
- `game_version_code`: the game's `version_code` (§ 6.1) when it was
  saved, so that a client SHOULD warn before restoring a save on an older
  game. [L-9.1-2]
- `profile`: the name the user gave the profile the save belongs to, as
  the device shows it. Never a hardware or account identifier.
- `device`: the name of the paired device that sent it (§ 5.2).
- `encryption`, only for a backup encrypted on the device: its scheme and
  key id (§ 9.4).
- The archive is a zip whose content the profile gives (Annex A); an
  encrypted backup's bytes are that zip, encrypted (§ 9.4).
- The server keeps at most `limits.saves_kept_per_title` backups per title,
  platform and account, and drops the oldest beyond it, but for what § 9.6
  has it keep.
- `GET` and `DELETE <base>/v1/saves/{title_id}/{save_id}`: the archive, as
  a file (§ 6.6), and its removal, which MUST answer `204`, the backup then
  giving `404`. [L-9.1-3]

Every route that writes a save needs a platform (§ 4.3).

**Closed to new ones.** An owner who no longer wants new saves can close the
family instead of turning it off, so that people keep those they have: it
stays above 0, and `limits.saves_new` is `false` (absent, it is `true`). A
server that says `false` MUST answer `403` `forbidden` to a save sent, in one
request or by opening an upload, and still list, give and erase those it has.
[L-9.1-4] A client MUST NOT send one there; it says that the server takes no
more. [L-9.1-5]

### 9.2 In one request

For a save of at most `limits.save_body` bytes:
`POST <base>/v1/saves/{title_id}`, the zip archive as the body
(`Content-Type: application/zip`), with:

- `Content-Digest: sha-256=:<base64>:` (RFC 9530): the server MUST answer
  `400` without it, and `422` `digest_mismatch` when the body does not
  match it. [L-9.2-1]
- `Lantern-Save-Kind`, `Lantern-Save-Slot` and `Lantern-Game-Version` (the
  integer `game_version_code`), in ASCII as they are; `Lantern-Profile` and
  `Lantern-Note` (UTF-8, percent-encoded); all within § 13's limits.

→ `201` with the save entry. A larger body gives `413`.

### 9.3 Resumable upload

For any save up to `limits.save_size` bytes, sent in chunks that survive a
lost connection:

1. `POST <base>/v1/saves/{title_id}/uploads` `{"schema":1, "size":5242880,
   "sha256":"…", "kind":"account", "game_version_code":196608,
   "profile":"Lea", "note":"Chapter 4"}` → `201` `{"schema":1,
   "upload":"<base>/v1/uploads/u_…", "chunk_size":1048576, "offset":0,
   "expires":"2026-10-31T09:12:00Z"}`. A `size` above `limits.save_size`
   MUST give `413`. [L-9.3-1]
2. `PATCH <upload>` with `Upload-Offset: <n>` and a chunk of at most
   `chunk_size` bytes as the body (`Content-Type:
   application/offset+octet-stream`) → `204` with the new `Upload-Offset`.
   An offset other than the server's MUST give `409` `conflict` with the
   server's `Upload-Offset`; a larger chunk, `413`. [L-9.3-2] A chunk MAY
   carry its own `Content-Digest`, which the server then checks (`422`
   `digest_mismatch`).
3. `HEAD <upload>` MUST answer `204` with `Upload-Offset`,
   `Upload-Length` and `Lantern-Chunk-Size` (the upload's `chunk_size`):
   where to resume after an interruption, and in what chunks, for a client
   that kept only the upload's address. [L-9.3-3] A server keeps only whole
   chunks, or says in `Upload-Offset` how much of a cut one it kept.
4. The chunk that reaches `size` ends the upload: the server MUST check the
   whole archive's SHA-256, then answer `201` with the save entry, or `422`
   `digest_mismatch` and discard it. [L-9.3-4]

`DELETE <upload>` abandons an upload (`204`). An upload not finished by
`expires` is gone (`404` or `410`). Only the account that opened an upload
sees it.

### 9.4 End-to-end encryption (feature `encrypted_saves`)

A client MAY encrypt a backup before it sends it, with a key that only its
user's devices hold: the server then keeps bytes it cannot read. A server
that offers this family keeps such backups as they come, with the metadata
that stays in clear.

**The save key.** 32 random bytes, made once, from its system's secure
random source, by the first device of the user that encrypts, and carried
by the user to their other devices (below). It never goes to a server. Two
values come from it by HKDF-SHA-256 (RFC 5869), with an empty salt:

- the **key id**, the first 8 bytes of HKDF(info `lantern-save-e2e-1 key
  id`), written as 16 lower-case hex digits: which key a backup needs,
  stored and shown in clear;
- the **wrapping key**, 32 bytes of HKDF(info `lantern-save-e2e-1 wrap`).

**A backup, scheme `lantern-save-e2e-1`.** For each backup, the client
makes a random 32-byte **file key**, wraps it with the wrapping key, and
encrypts the archive (the zip of § 9.1) with it in chunks, with
XChaCha20-Poly1305 (draft-irtf-cfrg-xchacha-03: HChaCha20, then RFC 8439's
ChaCha20-Poly1305), as age's STREAM does with ChaCha20-Poly1305:

| Bytes | What |
|---|---|
| 0–7 | `LTNE2E01`, in ASCII |
| 8–15 | the key id's 8 bytes |
| 16–39 | the wrap's nonce: 24 random bytes |
| 40–87 | the file key sealed by the wrapping key with that nonce, bytes 0–15 as additional data: 32 bytes, then the 16-byte tag |
| 88– | the chunks |

Bytes 0–87 are the **header**. The archive is cut into chunks of 65,536
bytes, the last one shorter (an empty archive is one empty chunk). Chunk
*i*, from 0, is sealed by the file key with the 24-byte nonce made of 16
zero bytes, *i* on 7 bytes big-endian, and one byte, `01` for the last
chunk and `00` for the others, with the header as additional data; it is
written as its bytes, then its 16-byte tag. The encrypted backup is
88 + *n* + 16 × (number of chunks) bytes long for an archive of *n* bytes.
Test vectors: `vectors/encrypted-saves.json`.

- A reader MUST refuse a backup whose key id is not its key's, whose header
  or any chunk does not open, whose last chunk is not marked last, or that
  goes on after it, and restore nothing of it. [L-9.4-1] A chunk cut, moved,
  dropped or added thus never goes unnoticed.
- A client MUST NOT send the save key, a file key, the wrapping key or the
  recovery phrase to any server or peer: of the key, only its id leaves the
  device. [L-9.4-2]
- A client MUST make a new file key and a new wrap nonce, from a secure
  random source, for each backup. [L-9.4-3] One that resumes an upload
  (§ 9.3) keeps the header it made and encrypts again to the same bytes,
  without keeping the encrypted file.
- A client MUST keep the archive of a backup the same, byte for byte, from
  the first time it reads it to the end of the upload, whatever the number
  of passes (the digest, the sending, each resumption): chunk *i* has a
  nonce made of *i* alone, so an archive that changed between two passes
  seals two plaintexts under one key and one nonce, which gives their XOR
  to whoever holds both. [L-9.4-10] It reads a snapshot, or a file nothing
  writes, and when it cannot be sure, it SHOULD keep each chunk's 16-byte
  tag from the first pass and compare it with the one it makes when it
  seals the chunk again, then stop the upload and start another backup,
  with a new file key, if one differs. [L-9.4-11]

**Sending it.** As any backup (§ 9.2, § 9.3), with its `encryption`,
`{"scheme": "lantern-save-e2e-1", "key_id": "0a1b2c3d4e5f6071"}`, in the
upload's document (§ 9.3), or in the header
`Lantern-Save-Encryption: lantern-save-e2e-1; key_id=0a1b2c3d4e5f6071` of a
request of § 9.2. `size`, `sha256`, `Content-Digest` and `Repr-Digest` are
those of the encrypted bytes, as the server keeps them.

- A server that offers this family MUST keep an encrypted backup's bytes as
  sent, list it with its `encryption`, and not require of it what it
  checks of an archive in clear, such as being a zip. [L-9.4-4] It MAY
  check that the bytes begin with `LTNE2E01` and the metadata's key id,
  and answer `400` otherwise.
- A server that does not offer it MUST answer `400` to a backup sent with
  an `encryption`, rather than keep it as an archive. [L-9.4-5]
- The title, `kind`, `slot`, `game_version_code`, `profile`, `note`,
  `device`, the times and the sizes stay in clear: the server needs them to
  list and keep backups. A client SHOULD leave `profile` and `note` out of
  an encrypted backup unless its user wants them shown. [L-9.4-6]

**Carrying the key.** The user moves the key from one device to another in
one of two forms of the same 35 bytes: the key's 32 bytes, then the first
3 bytes of SHA-256(`lantern-save-key` ‖ the key), written in the pairing
alphabet (§ 5.2), 5 bits a symbol, the most significant first: 56 symbols,
shown in 14 groups of 4.

- A **recovery phrase**, which the user writes down and types on the other
  device: `7KQ2-MZ4P-…`. Symbols rather than words: nothing to translate
  into the languages a console shows, no list of 2048 words to ship in a
  homebrew, the alphabet the user already types at pairing, without `0`,
  `O`, `1` or `I`, and a 24-bit check that catches a mistyped symbol. A
  reader ignores case, spaces and dashes.
- A **QR code**: `LANTERN-SAVE-KEY-1:` then the 56 symbols, which fit the
  QR code's alphanumeric mode, for a device with a camera to scan.

- A client MUST refuse a phrase or a QR code whose check does not match,
  and say so before anything else. [L-9.4-7]
- A client MUST show the phrase or the QR code only when its user asks, on
  its own screen. [L-9.4-8] It SHOULD ask the user to write the phrase down
  when it makes the key. [L-9.4-9] It keeps the key where its system
  protects keys, as a device key (§ 5.4).

**What is lost.** The server can no longer show what a backup holds, check
that it is a zip, nor keep one copy of two backups of the same save: the
same archive gives other bytes each time. Nobody can give a backup back to
a user who lost both their key and its phrase. The server still sees which
title, when, how large and from which device; it may delete a backup,
withhold one, or give an older one back: the key protects what a backup
holds, not whether it is there.

### 9.5 An app's own backups (feature `app_backups`, scope `app_backups`)

What a homebrew holds of its user and no game's save does (a play history,
settings, lists), kept on a server so that it comes back after a card is
lost, a console is reset or replaced. It is not a save: it belongs to no
title. It is always encrypted on the device, by the construction and with the
save key of § 9.4: this family has no form in clear, and the server keeps
bytes it cannot read.

| Route | What |
|---|---|
| `GET <base>/v1/app-backups` | The account's, newest first: a page, as in § 6.2. `?homebrew=<id>` keeps one homebrew's; the platform named (§ 4.3), that platform's. |
| `POST <base>/v1/app-backups/{homebrew}` | Sends one, in one request → `201` its entry. It needs a platform (§ 4.3). |
| `GET <base>/v1/app-backups/{homebrew}/{backup_id}` | Its bytes, as a file (§ 6.6), of type `application/octet-stream`. |
| `DELETE <base>/v1/app-backups/{homebrew}/{backup_id}` | Erases it → `204`. |
| `DELETE <base>/v1/app-backups/{homebrew}` | Erases all the account has of this homebrew, from every device, on the platform named or on all → `204`, even when there was none. |

`{homebrew}` is the homebrew's own id (§ 8.1), the one its author chose, on
every server the same; the server need not have it in its library.

**Offered when its owner says so.** A server MUST keep this family at 0 until
its owner has turned it on. [L-9.5-1] It is above 0 for a
token of an active account that holds the scope `app_backups`, which the scope
`saves` does not give. A client MUST NOT offer these backups, nor send one,
where the family is at 0 or absent. [L-9.5-2]

**Closed to new ones.** An owner who no longer wants these backups would, by
turning the family off, keep people from those they have. They can close it
instead: the family stays above 0, and `limits.app_backups_new` is `false`
(absent, it is `true`). A server that says `false` MUST answer `403`
`forbidden` to every backup sent, and still list, give and erase those it
has. [L-9.5-22] A client MUST NOT send one there, nor offer to start; it
offers to restore and to erase what is kept, and says that the server takes no
more. [L-9.5-23] Turned off, the family is at 0 and its routes answer `404`:
what the server kept is no longer given, and erasing it is the owner's choice.

**An entry.**

```json
{"platform": "switch", "homebrew": "org.example.frostline", "backup_id": "b_07",
 "created": "2026-12-22T19:30:00Z", "size": 26728, "sha256": "…",
 "device": "Living room Switch", "device_id": "d_4kP9",
 "encryption": {"scheme": "lantern-app-e2e-1", "key_id": "0a1b2c3d4e5f6071"}}
```

- `created` is the server's, when it received it; `size` and `sha256` are
  those of the encrypted bytes. `device` is the name the device had then
  (§ 5.2), and `device_id` its id (§ 5.8), which tells apart two consoles of
  one name. A device that pairs again is another device: its earlier backups
  stay, under the id it had.
- `parts` and `app_version`, optional: what the backup holds and by which
  version of the app it was made, where its user agreed to say (**What a
  backup holds**, below).
- This, and what any request tells (an address, a time), is all the server
  has. A client MUST NOT send it anything else about a backup, such as a
  title, a profile's name or a note, but for its parts and its app's version,
  as **What a backup holds** says. [L-9.5-3]
- A server MUST list the caller's account's backups, and no other's,
  administrators included: they have no route here. [L-9.5-4]

**The scheme `lantern-app-e2e-1`.** § 9.4's `lantern-save-e2e-1`, byte for
byte, with the same save key, the same key id and the same recovery phrase,
but for two things:

- bytes 0–7 are `LTNAPP01`;
- the wrapping key is 32 bytes of HKDF(info `lantern-app-e2e-1 wrap `, then
  the homebrew's id, in ASCII): the info ends with a space, then the id, such
  as `lantern-app-e2e-1 wrap org.example.frostline`.

What is encrypted is whatever the app writes, not a zip that this text knows.
A server that gives a backup of one homebrew for another's, or for a game's
save, thus gives bytes that do not open. The reader's and the client's rules
of § 9.4 hold here (`L-9.4-1` to `L-9.4-3`, `L-9.4-7` to `L-9.4-11`): a new
file key for each backup, so that no key and nonce ever serve twice; nothing
restored of a backup that does not open, whole or as **Reading part of one**
says; the key never sent. The save
key is random: it is never made from a password, a PIN or anything a person
chose. Test vectors: `vectors/app-backups.json`.

**Sending one.** The encrypted bytes as the body (`Content-Type:
application/octet-stream`), with `Content-Digest` as § 9.2 says, and
`Lantern-Save-Encryption: lantern-app-e2e-1; key_id=0a1b2c3d4e5f6071`. There
is no resumable upload: such a backup is small.

- A server MUST answer `400` to one without that header, of another scheme,
  shorter than 104 bytes, or whose first 16 bytes are not `LTNAPP01` and the
  key id of the header, and keep nothing of it: what an app sends in clear by
  mistake is not kept. [L-9.5-5] It MUST answer `400` without
  `Content-Digest`, and `422` `digest_mismatch` when the body does not match
  it. [L-9.5-6]
- A server that offers this family MUST give in `limits` `app_backup_size`,
  the largest one in bytes, 1 to 64 MiB, and `app_backups_kept`, how many it
  keeps per homebrew, platform and device, 1 at least; and answer `413` to a
  larger one. [L-9.5-7] 8 MiB and 10 are fair defaults.
- A server MUST keep the bytes as sent. [L-9.5-8] It MUST answer the same
  bytes sent again for that homebrew by the same device, while it keeps them,
  with `200` and the entry it has: a client whose answer was lost sends the
  same bytes, not a new encryption of them. [L-9.5-9]
- Beyond `app_backups_kept`, a server drops the oldest of that homebrew, platform and
  device. It MUST NOT drop another's to make room, nor one for its age alone.
  [L-9.5-10] One that also bounds what an account keeps in all answers `413`
  when that is full, and drops nothing.
- An erased backup MUST give `404` at once, and its bytes are not kept.
  [L-9.5-11] Deleting the account erases them all (§ 5.7).

**Reading part of one.** An app whose backup holds several kinds of data may
let its user restore some of them without downloading the rest. The server
serves the file as § 6.6 says, `Range` included, and knows nothing of what a
range holds; it does see which ranges are read.

Each chunk of the scheme opens alone. Of a backup of `size` bytes (the
entry's), there are *n* = ⌈(`size` − 88) / 65,552⌉ chunks, and chunk *i*,
from 0, is at bytes 88 + 65,552 × *i* and on, 65,552 of them but for the last
chunk, which ends the file.

- A client MAY read the header and some chunks of one of its app's backups
  rather than the whole. One that does MUST take *n* from `size`, open chunk
  *n* − 1 as the one marked last before it restores anything, and restore
  nothing of the backup when the header, that chunk or any chunk it read does
  not open. [L-9.5-24] A backup cut short, or longer than it was, is thus
  refused as a whole one would be.
- It MUST NOT restore a part unless it can tell that the part is whole: every
  chunk that holds a byte of it opened, and a digest of the part, read from
  inside the backup, matching what it read. [L-9.5-25] How a backup says
  where its parts are is the app's format (Annex B.17).

**What a backup holds, when its user says.** By default the server knows
nothing of what a backup holds. Its owner may ask to be told the kinds of
data in it and the app's version; only its user gives them, and the backup
stays encrypted all the same. `limits.app_backup_parts` says how the server
asks:

| `limits.app_backup_parts` | The client | A backup sent without them |
|---|---|---|
| absent: the server takes none | offers nothing, sends nothing | kept |
| `optional` | offers, with nothing ticked | kept |
| `proposed` | may show it ticked, saying that the server proposes it | kept |
| `required` | says that without them it cannot back up on this server | refused, `403` `forbidden` |

A client reads a value it does not know as absent. They go in two headers of
the request that sends the backup:

```
Lantern-App-Backup-Parts: activity, settings
Lantern-App-Version: 1.5.0
```

The first is a comma-separated list of 1 to 32 ids, each once, each of the
form `[a-z][a-z0-9_]{0,31}`; the second, 1 to 64 bytes of printable ASCII. The
entry gives them as `parts`, a list, and `app_version`.

- A client MUST NOT send either header unless the handshake's
  `limits.app_backup_parts` is one of the three values and its user agreed,
  for this server. [L-9.5-26] It MUST say, where it asks, that the server will
  read the kinds of data the backup holds and the app's version, and name
  those kinds. [L-9.5-27]
- Where they are required and its user refuses, a client MUST NOT send a
  backup to this server, and goes on offering to restore and erase what it
  keeps, and everything else of the server. [L-9.5-28] Where the server comes
  to ask more strictly than when its user answered (`optional`, then
  `proposed`, then `required`), it MUST ask again before the next backup, and
  what its user refused stays unsaid until they answer. [L-9.5-29] Its user stops when they want: the backups already sent keep
  what was said of them until they are dropped or erased.
- A part's id names a kind of data (`activity`, `settings`): a client MUST NOT
  put in it the name of a game, a person or a profile, nor a count or a size.
  [L-9.5-30] A client MUST send both headers or neither. [L-9.5-31]
- A server whose `limits.app_backup_parts` is one of the three values MUST
  keep what the headers say with the entry and give it back as `parts` and
  `app_version`. [L-9.5-32] It MUST answer `400`, keeping nothing, to a header
  of another form or to one of the two without the other. [L-9.5-37]
- At `required`, a server MUST answer `403` `forbidden` to a backup sent
  without them, and keep nothing of it. [L-9.5-33] The requirement is on new
  backups alone: a server MUST NOT refuse for it anything else, such as
  listing, giving or erasing backups, pairing, or any other family.
  [L-9.5-34] A client that gets this `403` reads the handshake again.
- A server that gives no `limits.app_backup_parts` MUST ignore the two
  headers, keeping nothing of them. [L-9.5-35] One that stops giving it MUST
  erase the parts and versions it had kept; the backups stay. [L-9.5-36]

The same bytes sent again give the entry the server has (`L-9.5-9`): a backup
sent without its parts gets none afterwards. A client older than this cannot
back up on a server that requires them.

**What a client does.**

- It MUST ask its user before the first backup, naming the server, and send
  to that server alone: another server, added later, is another question.
  [L-9.5-12] Its user stops it when they want, and a client that stops offers
  to erase what the server keeps.
- It MUST NOT put a token, a device key or a save key in a backup.
  [L-9.5-13] It SHOULD put in it the version of its format, when it was made
  and by which console: the server's `created` and `device` prove nothing,
  and a client says so when a backup is older than the server claims.
  [L-9.5-14]
- When a listing shows a `key_id` and the device holds no save key, it MUST
  ask for the recovery phrase before it makes a new key; its user may answer
  that they lost it. [L-9.5-15] It compares the id of the key it was given to
  the backup's before it downloads anything, and says so when that is
  another key.
- Before the first backup under a key it made, it MUST show the phrase, and
  say that without it, and without a device that still holds the key, nobody
  can read these backups again. [L-9.5-16] It SHOULD check that it was
  written down, by asking for a few of its groups. [L-9.5-17]
- It MUST ask its user before a restored backup replaces or joins what the
  device holds. [L-9.5-18] A device that holds nothing yet, new or reset, SHOULD offer to
  restore before it sends its first backup. [L-9.5-19]
- It SHOULD send one a day at most unless its user asks, and none when
  nothing changed. [L-9.5-20]

**After a reset.** The console pairs again, lists its app's backups, asks for
the phrase that their `key_id` needs, opens the one its user chooses, and
restores it. Who lost the phrase but still has the key on another device shows
it from there (§ 9.4). Who lost both can only erase the old backups and start
again with a new key. Who fears that their key is known makes another, sends a
new backup, and erases the old ones.

**What the server still sees.** Which homebrew, on which platform, from which
device, when, how large, and which key id: two devices with one key are one
person's. Sizes and times tell roughly how much an app holds and how often it
changes, and the ranges read, which part is restored. Where its user agreed, it
also sees the kinds of data a backup holds and the app's version: that there
is, say, a parental control, and which kinds were left out. It may delete a backup, withhold one, or give an older one back.

These backups are for their user alone, and tell the server nothing of what
they hold but the kinds of data and the app's version, when their user says
so. What a person agrees to let a server read is another matter, with a
family and a consent of its own: a client MUST NOT take the consent to one for
the consent to the other. [L-9.5-21] They are not in the account's activity
(§ 5.8), which the list would only repeat, and no event tells of them.

### 9.6 Saves between consoles (`limits.save_lineage`)

One person plays on several consoles. So that a client can tell which backup
is the newer one, and when two consoles each went their own way, a backup
says what it was made from, and, encrypted, whose it is and what it holds. A
server with `limits.save_lineage` `true` keeps both. It compares nothing and
merges nothing: the clients read, and the person decides.

**What a backup says.** Two fields of a save entry (§ 9.1), both optional:

- `parents`: the `save_id`s of the backups it was made from, 8 at most. An
  empty list says that it starts a line of its own. A backup made after play
  on a restored or already sent one names that one; a backup that settles a
  choice between several names each of them. Absent, the backup says nothing
  of its line.
- `sealed`: what the client says of it that the server cannot read, in
  Base64, only on an encrypted backup (§ 9.4).

They go in the upload's document (§ 9.3), or in the headers of a request of
§ 9.2: `Lantern-Save-Parents`, the ids separated by commas, or `none` for an
empty list, and `Lantern-Save-Sealed`.

- A server with `limits.save_lineage` MUST keep `parents` and `sealed` as
  sent and give them back with the entry, a parent that names a backup it no
  longer has, dropped or erased, among them. [L-9.6-1]
- It MUST answer `400`, keeping nothing, to `parents` of more than 8 ids, or
  with an id twice or of no id's form, and to a `sealed` on a backup without
  an `encryption`, above 1,536 characters, not Base64, shorter than 104 bytes
  or whose first 16 bytes are not `LTNSEAL1` and the backup's key id.
  [L-9.6-2]

**What is kept.** Of the backups of one title, platform and account, a
**head** is one that has `parents` and that no other names among its own. Two
heads or more may be two consoles that each went on from the same place.

- Beyond `limits.saves_kept_per_title`, a server with `limits.save_lineage`
  drops the oldest it may drop. It MUST NOT drop, to make room, a head, nor
  the newest backup that each device sent; it then keeps more than that
  number. [L-9.6-3] Its user may still erase any of them (§ 9.1).
- Such a server MUST give `limits.saves_total_size`, not below
  `limits.save_size`. [L-9.6-4]
- A server that gives `limits.saves_total_size` MUST answer `413`
  `too_large` to a backup that would take the account's backups beyond it,
  once those the limit per title drops are gone: at the request that sends it
  (§ 9.2), at the opening of an upload, and at its last chunk, keeping
  nothing of it and dropping no other backup to make room under that bound.
  [L-9.6-5] A client says that the server is full, and that its user
  can erase backups.

**The sealed block, scheme `lantern-save-seal-1`.** § 9.4's
`lantern-save-e2e-1`, byte for byte, with the same save key and key id, but
for two things:

- bytes 0–7 are `LTNSEAL1`;
- the wrapping key is 32 bytes of HKDF(info `lantern-save-seal-1 wrap `, then
  the platform, a space and the `title_id`, in ASCII), such as
  `lantern-save-seal-1 wrap switch 0100ABCD00010000`.

What it encrypts is a JSON document of 1,024 bytes at most:

```json
{"schema": 1, "sha256": "…", "parents": ["s_03"],
 "person": "5f0c…", "name": "Lea", "content_sha256": "…",
 "copy": "9b1e…", "copy_parents": ["c04d…"]}
```

- `sha256`: of the backup's bytes as sent, the entry's.
- `parents`: the entry's.
- `person`, for a save of kind `account`: 32 lower-case hex digits, drawn at
  random once for each person, the same on every console where they play.
  A person says on each console which of its profiles they are.
- `name`, optional: the profile's name.
- `content_sha256`: the digest of what the save holds, below.
- `copy` and `copy_parents`, optional: which copy of the save the backup is,
  and which copies it was made from, below.

- A client MUST make `person` from a secure random source, never from an
  account or hardware identifier. [L-9.6-6] It makes a new file key and wrap
  nonce for each block (`L-9.4-3`).
- A reader MUST ignore a block that does not open with the key of its backup,
  platform and title, or whose `sha256` or `parents` are not the entry's: a
  server cannot move one to another backup, nor change a line, unseen. A block
  of a higher `schema` is read as absent. [L-9.6-7]

A field added later keeps the block's `schema`, and a reader ignores one it
does not know (§ 3.2); the block stays within its 1,024 bytes.

**A copy and its line.** `parents` names backups of one server, by ids that
server gave: a copy that goes from one console to another by another way, or
that no server has, has none. So the block can also name the copy itself:

- `copy`: the copy's identifier, 32 lower-case hex digits, drawn at random
  when the copy is made;
- `copy_parents`: the `copy` identifiers of the copies it was made from, the
  newest first, 8 at most.

A copy keeps both wherever it goes, on every server it is sent to and on
every console that takes it. So two backups with the same `copy` and
`content_sha256` are the same copy, sent twice. A client MAY show them as one
choice; the backup sent after it names them both in `parents` (`L-9.6-10`).
`copy` and `copy_parents` change nothing else in what a client concludes
below, and are not held to the entry's fields: the server does not see them.

- A client that sends `copy` MUST draw it at random, never from an account or
  hardware identifier, and keep it, with its `copy_parents`, for that copy and
  no other. [L-9.6-11]
- A client MUST drop the oldest of `copy_parents`, or the whole field, rather
  than let the block pass 1,024 bytes. [L-9.6-12]
- A reader MUST read the rest of a block whose `copy` or `copy_parents` is not
  of the form above, and take that field as absent. [L-9.6-13]
- After it writes a copy into a console, a client SHOULD name that copy in the
  `copy_parents` of the next copy it makes of that save. [L-9.6-14]

**What a save holds.** The same files give the same `content_sha256` on any
console, whatever the zip or the encryption: the SHA-256 of, for each file of
the save, in the order of their paths' UTF-8 bytes, its path from the save's
root (names joined by `/`), a zero byte, its size in ASCII decimal, a zero
byte, and the 32 bytes of its SHA-256. Folders count for nothing. Test vectors:
`vectors/save-lineage.json`, with those of the block.

**What a client concludes.** It reads the backups of one person, `kind` and
`slot` of a title, and remembers for each console's save its **base**: the
backup last sent from it or written into it. Here every backup that no other
names is a head, one without `parents` too: it may be newer all the same.

- The only head is the base: there is nothing newer.
- The only head was made from the base, through `parents`: a newer save
  exists. The client may offer it.
- Otherwise (several heads, no base, or a line it cannot follow back to the
  base), it cannot know which the person wants.

- A client MUST NOT write a backup into a console unless its user asks for
  that write. [L-9.6-8]
- Where it cannot know, or the console's save changed since its base and a
  newer one exists, it MUST show each choice, the console's own save among
  them, with the console that sent it, its date and its size, and let its user
  choose; it erases none of the others by itself. [L-9.6-9]
- The backup sent after a choice MUST name in `parents` every head shown, up
  to 8, the newest first, so that the choice is not asked again. [L-9.6-10]

**What the server still sees.** With what § 9.4 leaves in clear, which backup
was made from which, so when a person's consoles went their own ways. It does
not see who the person is nor whether two saves hold the same.

## 10. Cheats (feature `cheats`)

- `GET <base>/v1/cheats?platform=&title_id=&build_id=` →
  `{"schema":1, "cheats":[Set…]}`, where a set is
  `{"id":"cs_…", "platform":"switch", "title_id":"0100ABCD00010000",
  "build_id":"4A1B2C3D4E5F6071", "source":"Community list",
  "note":"Endless lamp oil", "updated":"2026-10-29T21:00:00Z",
  "size":512, "sha256":"…"}`. A build may have several sets, from several
  sources. The filters MUST keep those sets and no others. [L-10-1]
- `build_id`: the build of the game the set is for, in the profile's form
  (Annex A), on platforms whose cheats depend on it; absent elsewhere.
- `GET <base>/v1/cheats/{id}` → the set's text, as a file (§ 6.6), in the
  platform's own format and at most 1 MiB, which the client writes where
  the profile says (Annex A). An unknown id MUST give `404`. [L-10-2]
- With scope `cheats.write`, a server MAY take
  `POST <base>/v1/cheats` and `PUT` and `DELETE <base>/v1/cheats/{id}`; the
  body of `POST` and `PUT` is `{"schema":1, "platform", "title_id",
  "build_id", "source", "note", "text"}`. `POST` answers `201` with the new
  set (`{"schema":1, "id":…}`, as listed), `PUT` and `DELETE` `204`. A
  `POST` of a set that exists (the same platform, title, build and source)
  answers `409` `conflict`: `PUT` replaces it. A server without them
  answers `405`. A server that takes them MUST answer so. [L-10-3] Without
  the scope, writing MUST be refused (`401`, `403` or `405`). [L-10-4]

## 11. Requests (feature `requests`)

A user asks their server for a game it does not have; its admin adds it,
or declines, and says why.

- `GET <base>/v1/requests` → `{"schema":1, "requests":[{"id", "platform",
  "title_id", "name", "status", "created", "updated", "reason"}…]}`: the
  account's own, of the platform named (§ 4.3), newest first. `status`:
  `open`, `done` or `declined`; `updated`, when the status last changed;
  `reason`, on a declined request only, the admin's words for its
  requester (512 bytes at most).
- `POST <base>/v1/requests` `{"schema":1, "platform":"switch",
  "title_id":"…"}` → `201` with the new request (`{"schema":1, "id":…}`,
  as listed), or `200` with the open request for the same title.
  `platform` defaults to the client's (§ 4.3). A server MUST answer so.
  [L-11-1]
- `DELETE <base>/v1/requests/{id}`: the account withdraws its own request,
  whatever its status. A server MUST answer `204`, and `404` for another
  account's request or an unknown one. [L-11-2]
- Every device of the account reads the same requests; the event `request`
  (§ 18.2) tells them when one is made, changes status or is withdrawn,
  except a device whose rating cap hides the title (§ 5.6): it gets no
  event, and reads the request in this listing.

**States.** A request goes only as this table says:

| From | To | How | Event `request` (§ 18.2) |
|---|---|---|---|
| (none) | `open` | The account asks for a title it has no open request for (`POST`). | `"status": "open"` |
| `open` | `done` | The title arrives in the library (the server sees it), or an admin says it is done. | `"status": "done"` |
| `open` | `declined` | An admin declines it, with a `reason` or without. | `"status": "declined"` |
| any | (none) | The account withdraws it (`DELETE`). | `"deleted": true` |

- `done` and `declined` are final: a server MUST NOT change a request's
  status but as the table says, and an account that asks again for the
  same title makes a new request. [L-11-3]
- With the scope `admin` (§ 5.7), `GET <base>/v1/admin/requests` lists
  every account's requests, newest first, each with its `user`, a page as
  in § 6.2, filtered by `status`, `user` and `platform`; `POST
  <base>/v1/admin/requests/{id}` decides an open one: `{"schema":1,
  "decision":"decline", "reason":"Only the games this household owns."}`
  (`reason` optional, with `decline` only) or `{"schema":1,
  "decision":"done"}`. A server MUST answer `200` with the request as it
  then is, `409` `conflict` when it is no longer open, `404` when it does
  not know it, and `400` to another decision or a `reason` with `done`.
  [L-11-4]
- A server MUST give a declined request's `reason` to its requester, in
  their listing, as the admin wrote it. [L-11-5] It is for people, in the
  admin's language: the server does not translate it.
- A server MUST send the event `request` at each change of the table, to
  the account's streams and to those of the scope `admin`, but to none
  whose rating cap hides the title (§ 18.2). [L-11-6]

## 12. Errors

Every error MUST be `application/problem+json` (RFC 9457) with a real
status code, never `2xx`. [L-12-1] `429` is the one of RFC 6585 § 4.

```json
{"schema": 1, "type": "https://lantern.boreale.dev/errors/account-frozen",
 "title": "Account frozen", "status": 403, "code": "account_frozen",
 "detail": "Your access is paused until Sunday.", "language": "en"}
```

Its `status` MUST be the response's, and its `code` one the table gives for
that status. [L-12-2] Its `type` is the code's page,
`https://lantern.boreale.dev/errors/<code, with - for _>`.

| Status | `code` | When |
|---|---|---|
| 400 | `bad_request`, `key_required` | A malformed query or body, a parameter given twice, a body that is not I-JSON (§ 2.3, § 2.4); a cursor or `since` token the server never gave; a platform missing where one is needed; a message that is blank, holds a control character or has no one recipient (§ 5.9); an app's backup in clear (§ 9.5); a pairing without a device key, on a server that issues only bound tokens (§ 5.4) |
| 401 | `unauthorized`, `signature_required`, `signature_invalid`, `signature_expired`, `signature_replayed` | No token where one is needed, or an unknown, revoked or expired one (with `WWW-Authenticate: Bearer`); a bound token without a signature (§ 5.4); a signature that does not verify or is not of the form § 5.4 gives; a signature's `created` outside the server's window; a signature's `nonce` seen before |
| 403 | `forbidden`, `account_frozen`, `agreement_required`, `https_required` | A plain HTTP request that the server does not take (§ 2.6); a scope missing; an app's backup, a save or a group's first document sent to a server that takes no new one, a backup without the parts and version it requires (§ 9.5); telemetry none of whose uses the server makes (§ 5.10); a frozen account; a pairing without what the server requires, or a device that no longer meets it, with the member `asks` (§ 5.10, § 5.12); a peer's grant missing or not valid (§ 19.4); a permit that a holder does not take, a card its server does not give (§ 27); another device's `installed` (§ 20.4); `auto` from a capped console, another console's pickup (§ 23) |
| 404 | `not_found` | |
| 405 | `bad_request` | A method the route does not take (with `Allow`) |
| 409 | `conflict` | An upload's offset that is not the server's (with `Upload-Offset`); a cheat set or an account that exists already (§ 10, § 5.7); an account that cannot be deleted (§ 5.7); a sync write of another generation (§ 20.4); a decision on a request no longer open (§ 11); a `client_id` used for another message (§ 5.9) or for other pickups (§ 23.2); a step a pickup cannot take (§ 23.3); a pass without a place, or with none left (§ 25.4); a card for the `peer` of another device (§ 27.5) |
| 410 | `gone` | An expired cursor, `since` token, event id, sync revision, pairing (with the member `pairing`, § 5.2), invitation or file id; telemetry its user stopped (§ 5.10) |
| 412 | `precondition_failed` | A sync write whose `If-Match` is not the collection's (§ 20.4) |
| 413 | `too_large` | A save or a chunk above the server's limit; a sync collection full (§ 20.5); a message above `limits.message_size` (§ 5.9); an app's backup above `limits.app_backup_size`, or an account full of them (§ 9.5); an account full of save backups (§ 9.6); a group's document, or a device's groups, above the limits of § 28; telemetry above `limits.telemetry_size` (§ 5.10) |
| 416 | `bad_request` | A range outside the file (with `Content-Range: bytes */<size>`) |
| 422 | `unsupported_schema`, `digest_mismatch` | A request document of a schema the server cannot read; a body whose SHA-256 is not the one announced |
| 429 | `slow_down` | Too many requests, messages, invitations to a companion (§ 26.2), pairing attempts, polls, event streams or downloads from a peer (with `Retry-After`) |
| 500 | `internal` | A failure of the server itself; the client may try again later |
| 503 | `unavailable`, `maintenance`, `queued` | Scanning, or a short stop (with `Retry-After`); a companion that gives no invitation for now (§ 26.2); a maintenance, with the member `maintenance` (§ 4.4); a file whose turn has not come, with the member `queue` (§ 25) |

- An unknown route MUST give `404` `not_found`. [L-12-3]
- The answer to a `HEAD` has no body, an error's included: its status and
  headers say it.
- `title` and `detail` are for people, in `language` (§ 2.2); a client
  shows them bounded and without control characters, and acts on `status`
  and `code` alone.
- New codes MAY come with later versions of this text: a client that gets a
  `code` it does not know MUST act on the status alone. [L-12-4]

## 13. Limits

A client MUST bound what it reads. [L-13-1] A server MUST stay within:
[L-13-2]

| What | At most |
|---|---|
| A JSON document | 32 MiB, nesting depth 16 |
| A string field | 4 KiB (`name` and a request's `reason` 512 bytes, `note` 120 bytes, `profile` 64 bytes), in UTF-8; but a cheat set's `text` (§ 10), 1 MiB, the set's own limit |
| A listing's `q` | 256 bytes |
| A page | 1000 items |
| Titles read at once | 100 |
| A manifest | 4096 files, each path 1024 bytes |
| A homebrew's `packages` | 16 |
| A homebrew's `console_packages`, a package's `consoles` | 8 |
| An app's backup (§ 9.5) | `limits.app_backup_size`, 64 MiB at most |
| A save's `parents`; its `sealed`, decoded (§ 9.6) | 8 ids; 1,152 bytes |
| A group's sealed document, decoded; documents per device and homebrew; homebrews per device (§ 28) | 16,384 bytes; 16; 8 |
| `Lantern-App-Backup-Parts`, `Lantern-App-Version` (§ 9.5) | 32 ids of 32 characters; 64 bytes |
| A message's `body` (§ 5.9) | `limits.message_size`, 4 KiB at most |
| A message's `rich`, `actions`, `image` (§ 5.9) | `limits.message_rich` blocks, 64 at most, each 32 items, each 64 runs; 3 buttons, 4 choices, a label 80 bytes, a `url` 512 bytes; `limits.message_image`, 512 KiB at most, 1280 by 720 pixels |
| `seen` (§ 5.9) | 100 ids |
| Telemetry (§ 5.10) | `limits.telemetry_size`, 4 MiB at most; 12 weeks, 4 for `transfers`; 64 `modules`; a version 64 bytes |
| A ranking (§ 6.5) | 20 apps |
| `tags` of a title or a homebrew | 32, each 64 bytes |
| A port's `requires_data` | 256 files, each `accept` list 32 |
| A cheat set | 1 MiB |
| A discovery datagram | 1200 bytes |
| The server's icon (§ 4.2) | 256 KiB, 512 pixels a side |
| `Signature-Input`, `Signature` | 1 KiB each |
| An event's `data` (§ 18) | 4 KiB |
| A file's `mirrors` (§ 19.2), a grant's `sources` (§ 19.7) | 8 |
| A grant (§ 19.3), a permit, a card, `Lantern-Proof` (§ 27) | 1 KiB |
| A permit's list of files (§ 27.2); each list of what was withdrawn (§ 27.3) | 100,000; 50,000 |
| `Lantern-Pace` (§ 6.7) | 256 bytes |
| `title_ids`, `consoles` left at once (§ 23.2) | 8; 32 |
| A shared list (§ 24.2) | 50,000 ids |
| A maintenance's `text`, `open` (§ 4.4) | 512 bytes; 32 families |
| A sync write (§ 20.4) | 1000 items; a collection `limits.sync_items`, 100,000 at most |
| A chunk index (§ 22.1) | 8 MiB; 100,000 chunks, each 4 times its chunker's `size` at most (16 MiB), or that `size` with `lantern-fixed-1` (4 MiB) |

A server MUST refuse a request document beyond these limits, or beyond
its own lower ones, with `400` or `413`, never fail on it. [L-13-3]

## 14. Caching

HTTP's own caching (RFC 9111) applies to every route: what follows only says what a Lantern server and client rely on.

Every `GET` returning JSON SHOULD carry an `ETag` and honour
`If-None-Match` with `304`. [L-14-1] A server that sends an `ETag` MUST
answer an `If-None-Match` that holds it (compared weakly, RFC 9110
§ 13.1.2), or `*`, with `304`, without a body, and with the `ETag`, `Vary`
and `Cache-Control` the `200` would carry; [L-14-3] and its `ETag` MUST
change when the document it would send that caller changes: another page,
another platform, language, encoding or rating cap. [L-14-4] A listing's
pages are documents like the others, each with its tag. Responses to authenticated calls
SHOULD carry `Cache-Control: private` and `Vary: Authorization`; responses
that depend on the platform or the language also vary on
`Lantern-Platform` and `Accept-Language`, and compressed ones on
`Accept-Encoding` (§ 2.1). [L-14-2]

What an address names by the SHA-256 of what it carries never changes: the server's icon (§ 4.2), the images of § 7.1, the chunk indexes of § 22.1, a permit's list (§ 27.2) and the files of a static library or a peer (§ 19.2, § 21). A server SHOULD answer these with a long `max-age` and `immutable` (RFC 8246), `private` as the others when the caller's grants decide who may read them, so that a client never revalidates them. [L-14-5]

## 15. Security and privacy

- No hardware identifier, no tracking header. A server knows a device only
  by the name its user gave it during pairing, and a save's profile only by
  the name its user gave it.
- No password goes through the device: it holds a token per server, which
  the user can revoke from the server (§ 5), bound to a key the device made
  (§ 5.4).
- No proprietary encryption of documents: TLS protects them, with a key
  pinned at pairing when no CA vouches for it (§ 5.3). Save backups may be
  encrypted on the device, by an open construction whose key the server
  never sees (§ 9.4); an app's own backups always are, and leave the device
  only for a server its user chose (§ 9.5).
- Nothing about what a console holds leaves it for sync without its
  user's consent, and the user deletes what the server keeps (§ 20).
- Telemetry, which the server reads, leaves a console only once its user agreed
  to each section and each use, for that server; it holds no name, no
  identifier of the hardware and no time finer than a week, and stopping it
  erases it (§ 5.10). The rankings that users see are counted from those who
  agreed to it, and say neither who nor how many.
- What an account's devices tell each other through the server is sealed by
  a key it never has; it sees who passes, and when (§ 28).
- A file taken from a mirror or a peer is checked as one from the server;
  a peer, or a mirror that asks for one, serves only files, by their hash,
  to the holders of a grant (§ 19). A mirror learns the address a file is
  read from, and which file, never whose account or device it is (§ 19.7).
- When the server is away, a device reads what it could read already, for some days,
  by a permit that only its own key uses. A right withdrawn meanwhile lasts until the
  permit ends, at a holder that is cut off too (§ 27.7).
- What a server says of its maintenance, and that one is planned, is for those
  who may read something of it (§ 4.4).
- A server says that it slows a file in a word, and tells a limit placed on an
  account to that account alone (§ 6.7).
- A line says how many wait before a device, never who, nor who goes first (§ 25).
- A server names another one to its own devices alone, when both owners agreed to it. No
  token passes from one to the other, and a console pairs there only once its user said yes (§ 26).
- What a server remembers of an account's activity is that account's to read
  and erase, for 90 days at most, without a network address (§ 5.8).
- A message is read by its account and the server's administrators, never by
  another account, and is erased with age (§ 5.9). It is plain text: nothing in
  it makes a client act, and its buttons, of a closed list, open a screen when
  they are pressed.
- Which messages a person saw is told to nobody until they agree to it, and
  stopping erases it (§ 5.9).
- A game left for a console is offered, never pushed: the console asks, unless its
  user chose otherwise there, and holds it to every check. The server learns what
  became of the games left there, and of no other (§ 23).
- A web site leads to a server by a plain link, holds no token, and has the list of its games
  only when the person sends it, without what is hidden from them (§ 24).
- Discovery is a hint, never a proof (§ 4.1). Nor are a server's name and
  logo (§ 4.2).
- A server cannot change a client's settings or add headers to its later
  requests.
- A client checks a download's SHA-256 before installing it (§ 6.6), and a
  homebrew's signature when it has one (§ 8.4); one put together from
  chunks, each chunk and then the whole (§ 22).
- A browser client keeps its key where no script reads it, and a server
  takes no credential from a cookie (§ 2.5, Annex A.7).
- A homebrew writes only its manifest's files, under the profile's roots,
  and nothing outside the roots that need no consent without the user's
  agreement (§ 8.3).
- A server never serves the data a port needs from the user's own copy
  of the game (§ 8.6).
- No credential goes to an external address (§ 7.1).
- Servers are for the user's own games.

## 16. Threat model

What Lantern protects against, and what it leaves to others. Each threat
names the rules that answer it.

**A hostile network** (a café's Wi-Fi, a LAN with an intruder, a forged
DNS answer or discovery reply, someone recording the traffic).

- Protected: TLS everywhere, plain HTTP on loopback only unless a person chose it for a server at home (§ 2, § 2.6); a LAN
  server's key compared by the user and pinned at pairing, a changed key
  refused (§ 5.3); discovery a hint that is never trusted (§ 4.1); tokens
  and signatures sent only to the server's origin (§ 2); requests signed
  with a nonce and a time, so that one recorded is never taken twice
  (§ 5.4); every file checked against its SHA-256, the same in the
  document and in `Repr-Digest` (§ 6.6); a peer's certificate pinned, and
  the user asked, never a silent connection, when a peer shows none, shows
  another, or does not encrypt (§ 19.6).
- Not protected: a first pairing where the user does not compare the
  fingerprints; the first use of a peer, whose announced fingerprint a
  forged reply can also give, unless the user compares it (§ 19.6); what the sizes and times of the traffic tell (which game
  was downloaded); a network that cuts the connection.
- Not protected, over plain HTTP chosen for a server at home (§ 2.6): whoever is on the network reads all that
  passes, and whoever changes it decides what the device downloads and installs, and may replace the device's
  key at pairing unless the person compares its fingerprint. What still holds: the address must be a local one,
  a token is worth nothing without the key that signs for it, and no password is typed. An address of
  `100.64.0.0/10` may be an operator's shared network, not the home's.

**A malicious or compromised server.**

- Protected: a client writes only a manifest's paths, under the profile's
  roots, and asks before any root that needs consent (§ 8.2, § 8.3); an
  author's signature, its key pinned per homebrew, is checked whatever the
  server says, so a server cannot forge an author's update (§ 8.4); a
  homebrew cannot take over another's system id (§ 8.3); a port's data is
  never fetched from the network (§ 8.6); a server cannot change a
  client's settings (§ 15); credentials never go to external addresses
  (§ 7.1); every document is bounded (§ 13) and read by the `schema` rule
  (§ 3.2); its icon is checked before it is decoded, and never shown as a
  verification (§ 4.2); a message is shown as plain text and makes a client do
  nothing by itself: a button opens a screen that asks as ever, a link shows its
  whole host first, an image comes from the server and is checked, and the
  client decides how much of the screen a message takes (§ 5.9); a companion it
  names is added only by the user, who sees its host, and gets no credential of
  another server (§ 26).
- Not protected: what a message says: a server can write anything in it, an
  address to a false page included; games and unsigned homebrew are what the server says they
  are: install them only from a server you trust. A server sees what its
  clients ask for, may hold back an update or lie about a game's sheet or
  its ratings (a rating cap trusts the server's ratings, § 5.6), and keeps
  save backups as they are sent.

**What a server relays between an account's devices** (§ 28).

- Protected: it cannot read or make a document, nor move one to another
  device, name or turn; an older one given again is below what the reader
  took.
- Not protected: it may keep documents back, which readers see as a member
  away, and it learns when each device passes. A reader that lost its record,
  as after a reinstall, may take an old document again, though never as a
  member being there. Whoever holds the save key and an access to the account
  can write under its own device, and is a member only once a user confirmed
  it; any of the account's devices with the scope may erase what all of them
  left, which the others then send again.

**A stolen token or device.**

- Protected: a token bound to its device's key is useless without it
  (§ 5.4); every device has its own token, which the user revokes from
  the server's page or an admin app (§ 5.1, § 5.7), and which its own device
  gives up by signing out (§ 5.8), without a way to sign out the others; the
  server keeps only
  hashes of tokens (§ 5.1); scopes and a rating cap limit what a token can
  do (§ 5.1, § 5.6); a poll address that leaks gives nothing (§ 5.4).
- Forged signatures: a key or an R of small order, or a signature not
  encoded canonically, is refused before the verification equation, by
  every verifier, and a device key of small order at pairing (§ 8.4,
  § 5.4): with them, the equation alone takes a forgery for about one
  message in 8, for requests and homebrew alike.
- A game left with it for the account's other consoles (§ 23) waits for whoever holds
  them to accept, unless they chose `auto`; it installs nothing else than a game of that server.
- It opens a companion with no more scopes than it has, and under the same rating cap (§ 26.2); it is
  then to be revoked there too.
- Not protected: a stolen device holds its key and its token until the user
  revokes it; a bearer-only token, which a server may refuse (§ 5.4),
  works for whoever copies it.

**A hostile manifest** (a path that climbs out of its folder, a link, two
paths that differ by case, a sysmodule slipped in, an archive larger than
it says).

- Protected: § 8.2's rules on paths, and the profile's roots (Annex A); a
  client writes files only, never through a link, and checks each against
  its manifest (§ 8.3); a manifest's digest is in an author's signature
  (§ 8.4); the limits of § 13; a port's data paths are relative to its
  data folder, which the user approves once (§ 8.6).
- Not protected: what a homebrew does once it runs.

**A malicious homebrew author.**

- Protected: a key change is refused unless the user accepts it, having
  seen both fingerprints (§ 8.4); a system id another homebrew installed is
  refused (§ 8.3); every path outside its own folders, such as a
  sysmodule's, is shown to the user first (§ 8.3); its requirements are
  checked before it is offered (§ 8.7).
- Not protected: a signature proves who made a homebrew, not that it is
  safe. Lantern reviews and sandboxes no code: that is the user's choice,
  and the platform's.

**A lost console.**

- Protected: it holds no password (§ 5.2); the user revokes its device from
  the server or an admin app on a phone (§ 5.7), and its token then fails
  at once; its backups stay on the server, for the account (§ 9).
- Not protected: what is on the console's own storage (its saves, its
  games, its key until revoked): protecting it is the platform's.

**A hostile mirror or peer** (a mirror that serves other bytes, a console
on the LAN that lies, a peer that answers slowly or never).

- Protected: every file from a mirror or a peer is checked by its size and
  SHA-256 against the server's document before it is kept, or chunk by
  chunk against the server's index (§ 19.1, § 22.5); no token, signature or
  cookie goes to them (§ 19.1); a client stops at the size, leaves a source
  that lied, and falls back to its server (§ 19.7), so that one that lies or
  goes away costs time and never a wrong byte installed.
- Not protected: on plain HTTP, whoever watches the network sees which
  file goes where; a peer or a mirror may refuse to serve, or serve slowly.
  A mirror sees the network address of each client, the files it reads, when,
  and the ranges it asks for, and may keep or tell them; over time it can tie
  the reads of one address together. It may use a grant it was sent, until it
  expires, to read that same file elsewhere (§ 19.7).

**A source that is not the one the server named** (§ 19.7: a name that leads
elsewhere, an impostor on the network).

- Protected: a client sends its grant only over a connection whose
  certificate has the server's `spki`, or that its CA store vouches for, and
  follows no redirect; what it reads is checked as from any mirror.
- Not protected: over plain HTTP on a private network, an impostor or whoever
  listens reads the grant, worth that one file until it expires.

**A permit in the wrong hands** (§ 27: a permit copied, a console stolen or revoked
while the server is away, a console that would read more than its share).

- Protected: a permit is worth nothing without its device's key, and each request is
  signed for one holder, one file and one moment (§ 27.4); it names only files its
  device could read, and shows a holder the one it asks for (§ 27.2); it ends in
  `offline.lifetime` seconds, 30 days at most; a holder that reaches its server refuses
  what was withdrawn within a minute, and one that does not, what was withdrawn before
  its last visit (§ 27.3); who may not read a file does not learn that a holder has it.
- Not protected: while a holder is cut off from the server, a device that was revoked or
  stolen since, or whose rating cap was lowered, still reads there what it could read,
  until its permit ends (§ 27.7); a holder whose clock is late gives it that much
  longer; a holder can tie together what one device or one account asks it for.

**An impostor among the consoles nearby, while the server is away.**

- Protected: a client sends a permit only to a peer whose certificate the server signed a
  card for, over that very connection, and asks its user nothing (§ 27.5); what it
  receives is checked by the hashes it had from its server.
- Not protected: a member's own console has a card, and learns which file is asked of it,
  from which address; a card stays good until it ends, for a console revoked since.

**Someone on the LAN, against a peer** (a guest's laptop, a smart TV).

- Protected: a peer serves nothing without a grant of a server it paired
  with, for that very file, valid a few minutes (§ 19.3, § 19.4), or a permit
  that its holder's key signs for (§ 27.4); it
  serves only apps and homebrew packages it holds whole, by their hash,
  never a save, a key, a token or a path (§ 19.4); it is off unless its
  user turns it on, answers its own networks only, and limits its
  downloads and requests (§ 19.4).
- Not protected: a grant seen on a plain HTTP network may be replayed, for
  that same file, until it expires; a peer's discovery reply tells the
  network its name and the uids of its servers.

**A flood of event streams, or a curious stream** (§ 18).

- Protected: each token holds a few streams at most, beyond which a server
  answers `429` (§ 18.4); a stream carries only what its caller could read,
  by scope, account, platform and rating cap (§ 18.2); a revoked token's
  stream ends at its next heartbeat (§ 18.1); events name what changed,
  never the documents, which are read with the token's rights.
- Not protected: a stream tells its caller when something it may see
  changed, and so when the server's owner is at work on the library.

**A curious server, for what it keeps of the user** (§ 5.8, § 5.10, § 9.4, § 9.5, § 20).

- Protected: nothing of what a console holds leaves it for sync without
  its user's consent, given by name for `installed` (§ 20.1); the user
  deletes what the server keeps, at once, and a console asleep cannot put
  it back (§ 20.3, § 20.5); the account's activity is erased with age, and by
  its user when they ask (§ 5.8); a backup encrypted on the device is bytes the
  server cannot read, by a key it never sees (§ 9.4), and an app's backup is
  never anything else (§ 9.5); telemetry leaves only after its user agreed to
  what the server says it does with it, and what they stop, from any of their
  devices, is erased and not put back by a console asleep (§ 5.10); a message
  chosen by it says so and leads to stopping it, and which messages were seen is
  told only by who agreed to it (§ 5.9).
- Not protected: telemetry, once sent: a server can use it otherwise than it
  says, copy it or keep it, and no rule of this text can stop it, which is why
  a person agrees server by server; the weeks and the games it holds, which in a
  household tell who was there; how well a home is connected, by `transfers`; a ranking, where it takes few accounts, or where
  everyone plays the same game, from which others guess who plays (§ 5.10); a list of downloads, for as long as the server keeps it:
  its owner can read it, or keep more than it says; the messages, which its
  administrators read, and an account's removal of one hides from itself alone (§ 5.9); when a message's image is read, which hints that
  the message was shown (§ 5.9); the metadata of an encrypted backup (its title, times,
  sizes and device) or of an app's (its homebrew, times, sizes and device), and what a server keeps while sync is on; a server
  may delete a backup, withhold one or give back an older one; a user who
  loses both their save key and its phrase loses their encrypted backups.

**A static library** (§ 21): what a web host or a USB key holds.

- Protected: the same as against a malicious server: manifests, roots,
  hashes and authors' signatures are checked whatever the source (§ 8,
  § 6.6).
- Not protected: a static library is public to whoever reaches its files,
  has no token, no rating cap and no pairing; on a local storage nothing
  says who wrote it.

**A hostile chunk index or chunk source** (§ 22: a server or a static
library whose index lies, a mirror or a peer that serves other bytes for a
range, an index made to have a client write more than the file).

- Protected: the index is checked by the size and SHA-256 its app or
  package gives, and must name that very file (§ 22.3); each chunk is
  checked by its SHA-256 before it is kept, and the file put together by
  the document's `sha256` before anything of it is installed (§ 22.3,
  § 6.6); a chunk is named by its hash alone, so a chunk found elsewhere
  (in the seed of another game, say) is the same bytes, and the file's
  digest fixes their order and place: no chunk stands for another; the
  chunks add up to the file's size, each 16 MiB at most, 100,000 at most in
  an index of 8 MiB at most (§ 13), so a client never writes more than the
  file's size whatever an index says: nothing inflates as an archive does;
  a client can always read the whole file instead.
- Not protected: the ranges a client asks for tell its server, or a
  mirror, which chunks it lacks, and so roughly which version it had; a
  hostile source wastes a client's time and bandwidth until it falls back.

**A hostile web page** (a site the user opens in the browser where a
Lantern client runs, a page of another origin).

- Protected: a server answers the pages of the origins its owner allows
  alone (§ 2.5), and takes no credential from a cookie: a page of another
  origin borrows nothing of the user's; a browser client's key cannot be
  read out of its origin's storage, and its token is worth nothing without
  it (Annex A.7); a browser client reaches only the servers its browser
  trusts, and never asks its user to accept a certificate warning
  (Annex A.7); a link to a game's page changes nothing by being opened, cannot be
  framed, and tells nothing before a sign-in (§ 24.1); the list of games goes to the
  exact origin of a site that the server's owner allows, after a press, and to nobody
  else, whichever page opened the window (§ 24.2); a site takes it only from the
  window and the origin it opened (§ 24.3).
- Not protected: an address typed wrong, or on the word of someone else, leads to a
  false server, whose page can ask for a password: the host is shown first, and passkeys,
  which a browser ties to it, give nothing to another. A script that runs in a site that keeps an
  address and a list reads both, and no more;
  a script that runs in a page of an allowed origin (a
  cross-site scripting flaw of the client) uses the key while it runs; a
  server that allows every origin lets any page its user opens read what
  it gives anonymously, from the user's own network (a library at home):
  `*` is for what is public anyway.

**A stolen admin token.**

- Protected: it is bound to its device's key like any (§ 5.4); a deletion
  asks for the account's name and refuses the caller's own (§ 5.7).
- Not protected: whoever holds an admin's device and key can delete other
  accounts and their data, and read and write messages in the server's
  name (§ 5.9): the confirmation guards against a slip, not an
  attacker. Keep the scope `admin` to few devices.

Out of scope: rights to games. Lantern serves a user's own games and
enforces nothing (§ 15).

## 17. Conformance

A conformance suite (`conformance/`) runs against a server's URL, with a
token or without, and checks every requirement of this text it can see
from outside; each check names the ids it covers. The rules it cannot see
(a client's, or a server's inside) are listed by id on the site's
[traceability page](https://lantern.boreale.dev/requirements/). With a
token, it writes only what it then deletes: save backups, an app's backups, the telemetry of
a console that does not exist, a cheat set, a request, sync items, a group's documents, a game left for its own device, the devices it pairs and the invitations it makes
(what an account's activity remembers of them stays, § 5.8),
and, with `--admin-writes`, an account of its own, which it then deletes
(§ 5.7), its messages with it (§ 5.9). With `--static`, it checks a static library (§ 21) instead of a
server, at an address or in a folder; with `--peer`, a peer (§ 19.4), its
slots of downloads included; with `--fetch-mirrors`, the bytes of every
mirror the library names (§ 19.2), read without a token or any credential
of the server, and of the sources of its grants (§ 19.7), read with the grant
alone; with `--second`, that another server and this one agree on the files they
both list, and that a client can read one from the two (§ 22.6); with `--origin`, the answers to a page of that origin, its
preflights included (§ 2.5), of a server or of a static library over
HTTP. Its rate limits of pairing and invitations come last: they
leave the suite's address limited for a while. A
reference server (`server/`) serves a folder of packages and homebrew,
exports it as a static library, and passes the suite; `server/peer.py` is a
reference peer.

**Levels.** An implementation is conformant at a level:

| Level | What |
|---|---|
| `Lantern Core` | Transport, versions and the handshake (§ 2–4); tokens, pairing and signed requests when it issues tokens (§ 5.1–5.4); the library when offered, with what is missing, changes and sections when offered, and files (§ 6), with their line when offered (§ 25); companions when offered (§ 26); errors, limits and caching (§ 12–14) |
| `+titles` | Titles (§ 7) |
| `+homebrew` | Homebrew, packages, manifests, signatures, ports and requirements (§ 8) |
| `+saves` | Save backups (§ 9) |
| `+cheats` | Cheats, and writing them when offered (§ 10) |
| `+requests` | Requests (§ 11) |
| `+account` | One's own account: signing out, devices, activity (§ 5.8) |
| `+messages` | Messages: a conversation, what is read, removing, the limits, and the administrators' side with `admin`; the blocks, images, buttons and views it announces (§ 5.9) |
| `+admin` | Administration, invitations, rating caps, deleting accounts (§ 5.5–5.7), and deciding requests when requests are offered (§ 11) |
| `+events` | Events: the stream, long polling and their limits (§ 18) |
| `+peers` | Grants, mirrors and sources (§ 19.2, § 19.3, § 19.7); with `--peer`, the peer's profile (§ 19.4) |
| `+offline` | The permits of a server: their form, their list, what was withdrawn, cards (§ 27) |
| `+sync` | Sync: collections, the merge rule, deletion (§ 20) |
| `+encrypted_saves` | End-to-end encrypted backups kept as sent (§ 9.4) |
| `+app_backups` | An app's own backups, always encrypted: kept as sent, refused in clear, limited, erased (§ 9.5) |
| `+telemetry` | Telemetry: what the server says, a document kept, refused, stopped and erased, and never put back; the rankings made of it (§ 5.10) |
| `+pickups` | Games left for a console: what each accepts, leaving, refusals, states, withdrawing (§ 23) |
| `+deltas` | Differential updates: chunk indexes, their route and the chunks they name (§ 22) |
| `+groups` | One account's devices together: documents kept as sent, refused in clear, limited, erased, and refused to a token that may not (§ 28) |
| `Lantern Static` | A static library: its layout, documents and files (§ 21), without the routes a server has |

A server with no library (§ 6) reaches `Lantern Core` like any other.

The suite prints the levels a server reaches: a level is reached when its
family is offered to the caller (`Lantern Core` asks for the scope `library`
where there is no library), none of its checks fails, and none was
left out for want of a token or a scope (run it with a token that holds
every scope, and anonymously on a public server). Every level of a server
needs `Lantern Core`; `Lantern Static` stands alone, for a static library
read with `--static`.

**The name.** Only an implementation that passes the suite at a level may
call itself "Lantern compatible" and show the badge, with that level and
the version of the text: "Lantern compatible 0.9 · Core +titles". The
badges and the registry of implementations are
[on the site](https://lantern.boreale.dev/conformance/); an implementation joins the
registry by a pull request with its report.

**Test vectors** (`vectors/`), for the libraries of clients and servers:
signed requests (§ 5.4), homebrew signatures (§ 8.4), a server's icon (§ 4.2), SPKI fingerprints
(§ 5.3), paths (§ 8.2), `version_code` per profile (Annex A),
requirements (§ 8.7), an app's `requires` and `includes` (§ 6.1, § 6.3), the consoles a package is made for (§ 6.1, § 8.2), rating caps (§ 5.6), what a client shows of a message (§ 5.9), telemetry (§ 5.10), what slows a download (§ 5.10, § 6.7), a maintenance (§ 4.4), the games left for a console (§ 23), links from a site (§ 24), a line (§ 25), a server's companions (§ 26), permits, proofs, cards and what was withdrawn (§ 27), encrypted backups and recovery
phrases (§ 9.4), an app's own backups and reading part of one (§ 9.5), grants (§ 19.3) and their sources (§ 19.7), sync's merge rule (§ 20.4), canonical
JSON (§ 2.3), the static layout (§ 21.1), chunks and their indexes
(§ 22) and one file from several servers (§ 22.6), where a client places a package for a launcher (Annex A.1), each case with what a reader decides.

## 18. Events (feature `events`)

What changed, pushed by the server as it happens, so that a client in the
background (a console's homebrew while its user plays, a home automation
integration such as boreale-ha) learns it without reading the library
again and again. Two ways carry the same events: a stream (18.1), and long
polling (18.3) for a client that cannot keep a connection open. Annex B.10
says how a console and a home automation integration use them.

### 18.1 The stream

`GET <base>/v1/events`, with `Accept: text/event-stream`, answers `200`
with `Content-Type: text/event-stream` and `Cache-Control: no-store`, and
keeps the response open: Server-Sent Events, as the WHATWG HTML standard
defines them.

```text
retry: 5000

id: s_9f2c01aa_1042
event: ready
data: {"schema":1}

: heartbeat

id: s_9f2c01aa_1043
event: request
data: {"schema":1,"id":"r_7Qm2","platform":"switch","title_id":"0100ABCD00010000","status":"done"}
```

- Each event's `id` is a token of `GET <base>/v1/changes` (§ 6.4): the
  stream and `changes?since=` share their tokens. A server MUST give every
  event an `id` that `changes?since=` takes, and that resumes just after
  that event. [L-18.1-1]
- A stream MUST begin with a `retry` field, the milliseconds a client waits
  before it connects again, then an event `ready` whose `id` is the token
  it starts from: the one the client gave, or the current one. [L-18.1-2]
  A client that connected without a token learns from it where it stands.
- A client resumes with `Last-Event-ID: <token>`, or `?since=<token>` when
  it cannot set the header (the query wins). The server MUST then send,
  after `ready`, every event after that token that the caller may see, in
  order, then the new ones as they come. [L-18.1-3] It MUST send those
  events before the stream's first heartbeat, so that a client knows, at
  that heartbeat, that it has caught up. [L-18.1-10] A token too old for the
  server MUST give `410` `gone`, and one it never gave `400` (or `410`, as
  for `since`, § 6.4), before the stream begins. [L-18.1-4] The client then
  reads again what it shows (the library, its requests) and connects
  without a token.
- `data` is one line of JSON, a document with its `schema` (§ 3.2). A reader
  MUST ignore an event whose `event` it does not know, and one whose
  document is of a newer `schema`. [L-18.1-5]
- A server MUST write a comment line (`:` and anything) or an event at
  least every `limits.heartbeat` seconds, so that the client, and the
  proxies between them, see the stream alive. [L-18.1-6] A client that
  hears nothing for twice that long connects again.
- A server MUST NOT apply a `Content-Encoding` to a stream: each event goes
  out as soon as it is written. [L-18.1-7]
- The request is authenticated, and signed when its token is bound
  (§ 5.4), once, when the stream opens. A server MUST end the stream of a
  token revoked, or of an account frozen or deleted, at the latest at its
  next heartbeat (§ 5.7). [L-18.1-8] A server MAY end any stream when it
  wants, after an hour, say: the client connects again with the last `id`
  it read.
- A client MUST wait at least `retry` before it connects again, and back
  off as Annex B.2 says while connecting fails. [L-18.1-9]

### 18.2 Events

| `event` | Who gets it | `data` |
|---|---|---|
| `ready` | Every stream | `{"schema":1}`: the stream begins (18.1). |
| `library` | Scope `library` | `{"schema":1, "families":["apps","titles","homebrew","cheats"], "platforms":["switch"]}`: something of those families changed on those platforms. The client reads their changes (§ 6.4, § 7.3) or their listings again. |
| `request` | Scope `requests`: the account's own requests; scope `admin`: every account's, with its `user` | `{"schema":1, "id", "platform", "title_id", "status"}` (§ 11), at each change of § 11's table; `"deleted": true` instead of `status` when it was withdrawn. |
| `pairing` | Scope `admin` | A pairing waiting for approval, as § 5.7 lists it: `{"schema":1, "id", "code", "device", "key", "expires"}`. |
| `save` | Scope `saves`: the account's own backups | A backup kept: `{"schema":1, "platform", "title_id", "save_id", "created", "device"}` (§ 9). |
| `sync` | Scope `sync.read`: the account's own | `{"schema":1, "collection":"wishes", "rev":42}`: a collection changed (§ 20). |
| `message` | Scope `messages`: the account's own conversation, announcements included; scope `admin`: every account's, with its `user` | A message was written: `{"schema":1, "id", "from", "level", "unread", "unread_quiet"}` (§ 5.9). When only what is read, removed or answered changed, `{"schema":1, "unread"}`, without `id`, to the account alone. |
| `maintenance` | Every stream | `{"schema":1, "active":true, "spread":60}`: the handshake's `maintenance` changed (§ 4.4). The client reads the handshake again, after a wait it draws at random between 0 and `spread` seconds (0 to 3600). |
| `pickup` | Scope `pickups`: the account's own | `{"schema":1, "id", "console", "platform", "title_id", "state"}` (§ 23.3): one was left or changed state; `"deleted": true` instead of `state` when it was withdrawn. |
| `turn` | Scope `library`: the device whose turn it is, alone | `{"schema":1, "hold":60}`: its turn has come (§ 25), and is kept for `hold` seconds (10 to 600). The client asks for its file. |
| `shutdown` | Every stream | `{"schema":1, "retry":30}`: the server is stopping; the client connects again after `retry` seconds at least. |

- A server MUST send a caller only the events of what it could read with
  its token: of its scopes and its account, of its platform when it named
  one (`Lantern-Platform` or `?platform=`, § 4.3), and within its rating
  cap (§ 5.6). [L-18.2-1] A `library` event names only the families and
  platforms of which the caller sees a change; a change it cannot see gives
  it no event. An event that names a title (`request`, `save`, `pickup`) is not sent
  to a token whose cap hides that title, be it the account's own request or
  backup, or a token of the scope `admin`; a title the server does not have
  is unrated, as in § 5.6.
- A server SHOULD send `shutdown` to every stream before it stops on
  purpose. [L-18.2-2]
- A `message` event MUST NOT hold the message's text, its author or its
  subject. [L-18.2-3] `unread` is the account's count when it happened, only
  in the events of the scope `messages`, as is `unread_quiet`, where the server has
  the level `quiet`; `level` is there on a message of the server; `user` is absent for an
  announcement. A client that tells its user of a new message does so for an
  event with an `id` whose `from` is `server` and whose `level` is not `quiet`: the others only bring a count
  or a screen up to date.
- A client MUST wait as the event `maintenance` says before it reads the
  handshake again. [L-18.2-4] `active` tells whether one is under way. The event
  holds no `text`. A server that ends its streams for a maintenance sends it
  first.
- An event says what changed, never the documents: the client reads them
  from their routes, under their own rules, and an event's `data` stays
  small (§ 13). A later version may add events.

### 18.3 Long polling

`GET <base>/v1/changes?since=<token>&wait=<seconds>`: the same events, for
a client that cannot keep a stream open (a console that sleeps, a proxy
that cuts long responses).

- With `wait`, a server MUST answer as soon as an event the caller may see
  comes after `since`, or once `wait` seconds have passed, the first of the
  two; a `wait` above `limits.wait` is lowered to it. [L-18.3-1]
- Its document MUST be that of § 6.4, with `events`: every event after `since`
  that the stream would send this caller, `{"id", "event", "data"}` each,
  in order (`ready` and `shutdown` excepted), `[]` when the wait ended with
  none; its `since` resumes after the last of them. [L-18.3-2]
- `wait` without `since`, or that is not an integer from 0, MUST give
  `400`. [L-18.3-3]
- The client asks again at once with the new `since`; it waits (Annex B.2)
  only after an error.

### 18.4 Limits

- A server that offers `events` MUST give, in its handshake's `limits`:
  `heartbeat`, the seconds between two heartbeats at most, 5 to 60;
  `event_streams`, how many streams a token may hold at once (an anonymous
  caller: an address), 1 at least; and `wait`, the longest wait of a long
  poll, 30 to 300 seconds. [L-18.4-1]
- Beyond `event_streams`, a server MUST answer `429` `slow_down`, with a
  `Retry-After` of `heartbeat` seconds at most: by then it has seen whether
  an older stream of the token still listens. [L-18.4-2]
- A server MUST also hold at most `event_streams` long polls of a token
  waiting at once (an anonymous caller: an address), counted apart from its
  streams: a stream does not take the place of a poll, nor a poll that of
  a stream. Beyond it, the answer is that of the line above. [L-18.4-4]
- A client SHOULD hold one stream per server, and none while it has
  nothing to show of what events tell. [L-18.4-3]

## 19. Mirrors and peers (feature `peers`)

A file is its SHA-256 (§ 6.6, Annex B.5): whoever serves its bytes serves
the file, and a client checks them the same way wherever they come from.
A client may thus take a file of its library from somewhere nearer than its
server: a **mirror** the server names, or a **peer**, a paired console on
the same network that holds it already. Only files go that way, by their
hash: apps and homebrew packages, never a save backup, a document, or
anything named by a path. When the server is away, no grant is made: § 27 says
how a client goes on.

### 19.1 What a client checks, whatever the source

- A client MUST check the size and SHA-256 of what a mirror or a peer
  served against its server's document (the app's, or the package's)
  before it keeps or installs any of it, or each chunk of it against its
  server's index (§ 22.3, § 22.5), treating mirrors and peers as
  untrusted: nothing they say (a size, a header, a redirect, a
  document) decides anything. [L-19.1-1]
- A client MUST NOT send a mirror or a peer its token, its signatures, a
  cookie or any credential of its server (§ 2); a peer (§ 19.4), or a
  mirror named in a grant's `sources` (§ 19.7), gets a grant, and nothing
  else, but for a permit and what goes with it (§ 27.4). [L-19.1-2]
- A client SHOULD stop reading from a source once it gave more bytes than
  the size, and take the file from its server when what a source gave
  fails its check. [L-19.1-3]

### 19.2 Mirrors

An app (§ 6.1) or a homebrew package (§ 8.2) MAY carry `mirrors`, at most
8 other addresses of the same bytes: `[{"url":
"https://mirror.example.org/frostline.nsz"}]`.

- A mirror's `url` is absolute, `https`, or `http` for an address of a
  private network: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
  `fc00::/7` or `fe80::/10`, or of loopback, for testing (§ 2). A client
  MUST NOT read a mirror over plain HTTP at another address. [L-19.2-1]
- A server MUST name as a mirror only an address that serves the file's
  exact bytes, and put none of its tokens in it. [L-19.2-2]
- A client reads a mirror as a file (§ 6.6), with `Range` to resume. A
  mirror is a hint: a client may pass it by, and takes the file from its
  server when the mirror fails.

Whoever knows such an address can read the file. A mirror that serves only
those its server allows is named elsewhere, with a grant: § 19.7.

### 19.3 Grants

A peer serves a file only to a client its server allows to read it. The
server says so with a **grant**: a short statement, signed by a key of the
server's own, that a peer checks without asking anyone.

`GET <base>/v1/grants/sha256/{hex}`, with the scope `library` →

```json
{"schema": 1, "sha256": "3a7bd3e2…", "size": 734003200,
 "grant": "eyJleHAiOjE3OTMzNDYwMDAsInB1cnBvc2UiOi…Iq9k",
 "expires": "2026-10-30T09:40:00Z",
 "sources": [{"url": "https://north.example.org/lantern/v1/blobs/sha256/3a7bd3e2…",
              "spki": "4a5fd3e0…"}]}
```

`sources`, optional, names the mirrors that serve the file to the holder of
this grant (§ 19.7).

- The server MUST answer `200` with a grant only for a file it would serve
  the caller (of its scopes and platform, within its rating cap: § 5.6),
  and `404` otherwise, as for a file it does not have. [L-19.3-1]
- A grant is `<payload>.<signature>`, each in base64url without padding.
  The payload is the UTF-8 bytes of the JSON object
  `{"exp":<Unix seconds>,"purpose":"lantern-grant-1","sha256":"<hex>","size":<bytes>,"uid":"<server's uid>"}`,
  with these keys in this order and no space, `uid` that of the server's
  handshake (§ 4.2); the signature is the Ed25519 signature (RFC 8032) of
  those bytes by the server's grant key, whose public key the handshake
  gives in `peers.key`. Test vectors: `vectors/grants.json`.
- A grant's `exp` MUST be at most `peers.grant_lifetime` seconds ahead,
  and `peers.grant_lifetime` at most 900. [L-19.3-2] A grant names one
  file of one server: whoever holds it may read that file from a peer, as
  its holder could from its server.
- The grant key MUST sign grants and the statements of § 27 alone, each with
  its own `purpose`, and stay on the server, its public key, `peers.key`, the same for every caller. [L-19.3-3] A server
  changes it only when it leaks: a peer then refuses its grants until it
  reads the handshake again.

### 19.4 Peers

A paired console MAY serve the files of its server that it holds to the
other devices of its network: it is then a **peer**. It is off until its
user turns it on.

A peer has one route, under a base path of its own (the `base` of its
discovery reply): `GET <peer base>/v1/blobs/sha256/{hex}`, with
`Lantern-Grant: <grant>` → the file whose SHA-256 is `<hex>`, served as
§ 6.6 says: `Range`, a strong `ETag`, `Repr-Digest`, `Content-Length`,
`Accept-Ranges`; `HEAD` alike. One that takes permits has more (§ 27.4, § 27.5).

A peer MUST:

- serve a file only with a grant that verifies with the `peers.key` of the
  server whose `uid` it names, a server it paired with and whose handshake
  it read over the pinned connection (§ 5.3), whose `exp` is not past by its
  clock and whose `sha256` is the path's, or with a permit it checked as § 27.4
  says, and answer `403` `forbidden` otherwise; [L-19.4-1]
- serve only files it holds whole, whose size and SHA-256 it checked against
  its server's document, and only apps and homebrew packages: never a save
  backup, a key, a token, a document or anything named by a path; a file it
  does not hold gives `404` `not_found`; [L-19.4-2]
- serve only while its user allows it, and only to addresses of its own
  networks; [L-19.4-3]
- serve at most `slots` downloads at once (its discovery reply, 1 to 8),
  and a few requests a second per address, answering `429` `slow_down`
  with `Retry-After` beyond; [L-19.4-4]
- answer errors as § 12 says, as `application/problem+json`, without
  `WWW-Authenticate`: a peer takes no token. [L-19.4-5]

A peer speaks plain HTTP on a private network (§ 19.2's addresses), never on
a link between two devices (§ 19.8), or
HTTPS with a certificate of its own, which no authority vouches for and
which a client pins as § 19.6 says. What it serves is checked by its hash,
and nothing secret goes to it but a grant, worth one file for a few
minutes; but a connection nobody checks hides nothing from the network, and
a grant sent to an impostor is a grant read by it. A client MUST NOT send a
grant over plain HTTP to an address outside a private network. [L-19.4-6]

### 19.5 Finding peers

- A client that looks for peers adds `"peers": true` to its discovery
  datagram (§ 4.1). A peer answers only such a datagram, unicast, with
  `{"schema":1, "lantern":"peer", "uid":"<the peer's own uid>",
  "name":"Lea's Switch", "port":47116, "base":"/lantern", "tls":false,
  "slots":2, "servers":["6f1c2a8e-…"]}`: `servers` are the uids of the
  servers whose grants it takes, and `tls` whether it speaks HTTPS; a peer
  that does adds `"spki":"<hex>"`, the fingerprint of its certificate
  (§ 19.6). Its
  reply MUST be of this form, within § 4.1's limits, and only from a
  peer that is on. [L-19.5-1] A client older than this version ignores a
  reply whose `lantern` is not `server`.
- A peer MAY also advertise itself with DNS-SD as `_lantern-peer._tcp`,
  with the TXT keys `uid=<the peer's own uid>`, `servers=<uid>,…`,
  `path=<base>`, `v=1` and `tls=0` or `1`, and `spki=<hex>` when `tls=1`.
- A peer that speaks HTTPS MUST give `spki` in its reply and in its TXT
  record: the SHA-256 of the DER `SubjectPublicKeyInfo` of the certificate
  it serves (§ 5.3), 64 digits of lower-case hex. A peer that speaks plain
  HTTP gives none. [L-19.5-3]
- A peer that advertises itself with DNS-SD MUST give `uid` in its TXT
  record, the one of its reply (§ 4.2's form: a UUID in lower case). The
  name of the DNS-SD instance is a label for the user, like `name`: anyone
  on the network can take it, it is not unique, and it is no `uid`.
  [L-19.5-4]
- A client takes a peer's `uid` from the TXT key `uid`, or from the reply
  of a datagram (§ 4.1) sent to the peer's address. It MUST NOT take the
  instance name, `name` or the address for a `uid`. A record whose `uid` is
  not a UUID, or that another `uid` contradicts (the record and a reply
  from the same address, or two records of one instance), is a peer it
  cannot identify. [L-19.5-5]
- A record with no `uid` (a peer older than this version) leaves the
  client with the datagram: it MAY ask that address, and uses the `uid` of
  a reply that comes from it. Without one, it has a peer with no `uid`.
  A client MUST NOT keep or look up a pin for a peer with no `uid`
  (§ 19.6). [L-19.5-6]
- A client asks the peers whose `servers` hold its server's `uid`; it MAY
  ask a peer `HEAD` first, to see whether it holds the file. A reply is a
  hint, as discovery is (§ 4.1).
- A client SHOULD look for peers at most once a minute, and read a file
  from at most 2 peers at once. [L-19.5-2]

### 19.6 Trusting a peer's connection

A peer's certificate is its own, so no authority can vouch for it; a
client pins it instead, as it pins its server's (§ 5.3), and asks its user
when it cannot. What a peer serves stays checked by its hash (§ 19.1): this
section protects what the hash cannot, the grant a client sends and who
reads it, and that the connection is not one an impostor of the LAN opened.

A client keeps, per console profile, a **peer pin** for each peer `uid` its
user let it use: `tls` with the fingerprint (`spki`) of the certificate, or
`plain`. The client reads the peer's reply (§ 19.5) and, over HTTPS, the
certificate of the connection it will use, and puts the peer in one state:

| State | When | What the client does |
|---|---|---|
| **Known** | A pin exists and matches: for `tls`, the certificate's fingerprint is the pin's, and the reply's `spki`, when it gives one, too (a reply with none does not change it); for `plain`, the peer answers plain HTTP. | Goes on. |
| **First sight** | No pin, or a `plain` one; the peer speaks HTTPS, announces `spki` and its certificate has that fingerprint. | Pins it, shows its short form (§ 5.3) in its list of peers, goes on. |
| **Unpinnable** | No pin, or a `plain` one; the peer speaks HTTPS and announces no `spki` (an older peer), or its certificate is not the one it announces. | Asks. |
| **Changed** | A `tls` pin exists and the peer's certificate, or its announced `spki`, is another. | Asks. |
| **Downgraded** | A `tls` pin exists and the peer now answers plain HTTP (a `plain` pin, and a peer that now speaks HTTPS, are the first two rows above). | Asks. |
| **Unprotected** | No pin; the peer speaks plain HTTP. | Asks. |

- A client MUST decide this before it sends a peer a grant or anything but
  the TLS handshake, over the very connection it then uses, and MUST NOT
  send the grant in the states that ask until its user chose. [L-19.6-1]
  A peer that its server vouches for by a card is in none of these states: it
  may read the card first, which tells the peer nothing (§ 27.5).
  It computes the fingerprint from the certificate that connection
  presents, in the way § 5.3 says; it ignores the certificate's dates,
  names and chain, which no one vouches for, and still offers no protocol
  older than TLS 1.2 (§ 2). [L-19.6-2]
- In a state that asks, a client MUST say what is wrong in words its user
  reads: a peer that shows no fingerprint, a certificate that is not the one
  it announces, a certificate or a protection that changed since the peer was
  last used, a peer that does not encrypt (its grant and the file cross the
  network in the clear, to anyone who listens). [L-19.6-3]
- It MUST offer three choices, the third being the default: **trust once**
  (this transfer only, nothing kept), **pin** (keep what the peer shows now,
  `tls` with the fingerprint it presents or `plain`, in place of any former
  pin, for this peer from now on) and **refuse** (the file comes from its
  server or another source, § 19.1). [L-19.6-4] For a peer with no `uid`
  (§ 19.5), which has no pin to keep, it offers the first and the third
  only, and the peer is in a state that asks whatever the pin table would
  say: **Unpinnable** when it speaks HTTPS, **Unprotected** when it speaks
  plain HTTP. [L-19.6-10]
- A client MUST NOT choose for its user: it does not trust once or pin on
  its own, not after a time, not for a peer that was used before, and not
  because the peer's reply asks it. A client that has no one to ask (a
  transfer in the background) refuses. [L-19.6-5]
- A client MUST NOT use a pin of one `uid` for another, and a pin belongs to
  a peer, not to an address: a peer that moves to another address keeps it,
  and an address that answers with another `uid` has none. [L-19.6-6]
- A client SHOULD let its user see the peers it pinned and forget one,
  which puts it back in **First sight** or **Unprotected**. [L-19.6-7]
- A peer that speaks HTTPS SHOULD show the short form of its fingerprint
  (§ 5.3) where its user turns sharing on, so that the user can compare it
  with the one a client shows. [L-19.6-8]

A pin protects every use after the first. The first, **First sight**, rests
on the reply of a datagram, which proves nothing (§ 4.1): an impostor that
answers before the real peer is pinned by a client that never saw it.
Comparing the short form, as the last rule above lets a user do, closes
that, and a client can ask for the comparison before it pins. A peer whose
certificate is renewed shows up as **Changed**:

- A peer SHOULD keep its key when it renews its certificate. [L-19.6-9]

### 19.7 Mirrors that ask for a grant

A server with many devices may leave the sending of files to mirrors of its
own, without opening them to everyone: such a mirror serves a file only with
a grant, as a peer does. The server names them in the grant's answer
(§ 19.3), as `sources`: at most 8, in the order to try them, chosen for this
caller at this moment.

```json
"sources": [{"url": "https://north.example.org/lantern/v1/blobs/sha256/3a7bd3e2…", "spki": "4a5fd3e0…", "load": "low"},
            {"url": "http://192.168.1.30:47117/lantern/v1/blobs/sha256/3a7bd3e2…"}]
```

- `url`: the absolute address of the file on that mirror, of the form
  § 19.2 gives a mirror's.
- `spki`, optional, with an `https` address only: the SHA-256 of the DER
  `SubjectPublicKeyInfo` of the mirror's certificate (§ 5.3), 64 digits of
  lower-case hex, for a mirror whose certificate no authority vouches for.
- `load`, optional: how busy that mirror is, as its server knows it when it
  answers: `low`, `medium` or `high`. It holds for a minute.

They are there, and not in the app's document, so that a mirror that comes
or goes changes no catalogue. Without `sources`, or with none, there is no
such mirror. A client that does not know the field ignores it, and reads the
file from its server as before; a server that does not know it never sends
it, and a client then does the same.

A mirror need not hold the whole library. It may be a copy of the files a
server has at hand, those most asked for, and change with them: `sources`
then differ from one file to the next and from one moment to another, and a
file few ask for has none.

**What a server does.**

- A server MUST give each source a `url` of § 19.2's form, with none of its
  tokens in it and nothing that names the caller's account or device.
  [L-19.7-1]
- It MUST name only a mirror that holds the file, by its own check of the
  mirror's bytes or by the mirror's word once it checked their size and
  SHA-256, and that asks for a grant. [L-19.7-2]
- It MUST go on serving at its own address (the app's `file`, or the
  package's) every file it names sources for: `sources` is a hint, which a
  client may pass by. [L-19.7-3] When too many ask at once, it may have them
  wait, with `429` or `503` and `Retry-After` (§ 12, Annex B.2), or in a line (§ 25).
- It SHOULD name an address of a private network only to a caller on that
  network: elsewhere the same address is another machine's. [L-19.7-4]
- The order is its advice, and its first source the one a client uses unless
  it knows better. It SHOULD put first the mirror that will serve this caller
  best, by its place and its load, and give mirrors that would do as well in
  another order from one caller to the next, so that a thousand devices that
  ask at once do not all go to the same one. [L-19.7-19] Where it would serve
  the file best itself, it names no source.

**What a client does.** A client that reads from such mirrors asks its server
for the file's grant before the download, tries the sources in their order,
and takes the file from its server when none will do.

- It MUST skip a source it cannot use (a `url` of another form, an `spki`
  that is not 64 digits of lower-case hex or that comes with plain HTTP),
  and use the others and the grant as if it were not there. [L-19.7-5] It
  never reads a source whose `spki` is wrong as one that has none. A `load`
  it does not know is as none, and the source is kept.
- Over HTTPS, before it sends the grant or any request, a client MUST check
  the certificate of the very connection it then uses: with `spki`, that its
  key has that fingerprint, which stands in for the CA store and for the
  names and dates of the certificate; without, by its CA store, as § 2 says.
  [L-19.7-6] When the check fails, it sends nothing and passes to the next
  source, and MUST NOT ask its user to accept the mirror. [L-19.7-18] The server vouches
  for each source at each grant, so a client keeps no pin of it, and the
  choices of § 19.6 do not concern it.
- It sends the grant in `Lantern-Grant`, with a request that MUST carry
  nothing else of its user, its device or its server: `User-Agent`, `Range`
  and `If-Range`, and what HTTP itself needs, but no other header of this
  text, no language, no name and no referring address. [L-19.7-7]
- It MUST NOT follow a redirect from a source, which would take the grant to
  an address its server did not name. [L-19.7-8]
- It checks what a source gives as § 19.1 says. When a chunk or the file
  fails, it MUST throw away what failed, and read nothing more of that file
  from that source. [L-19.7-9] It SHOULD NOT try that source again for
  another file before an hour has passed. [L-19.7-10]
- When a source refuses, stalls or goes away, a client SHOULD go on with the
  next one, then with its server, from the last byte it has (or the last
  chunk it checked), without showing its user a failure. [L-19.7-11] A
  source's `403` may only mean that the grant expired. Its `404` says that it
  no longer holds the file, even in the middle of a download: it did not lie,
  and a client may ask it for another file at once.
- A grant is checked when a request begins. A client whose grant is about to
  expire SHOULD ask its server for another before its next request, and go by
  the sources of the new answer. [L-19.7-12]

**Choosing among them.** A client that does nothing here follows the order,
and does well. One that wants to do better knows a thing its server does not:
how fast each mirror is from where it stands.

- It MAY measure the first sources, three at most, each by a range of the file
  that it needs anyway, and MUST NOT ask a source for bytes only to measure
  it. [L-19.7-20]
- It SHOULD keep the first source that answers, unless another is at least
  twice as fast and its `load` is not `high`; of several such, it takes the
  fastest. [L-19.7-21] A smaller difference is not worth undoing what the
  server balanced.
- It MAY pass to another source during a download when the one it reads
  becomes slow, and SHOULD NOT do so more than once a minute. [L-19.7-22]
- It tells its server nothing of what it measured.

**What a mirror does.** It answers as a peer does (§ 19.4), at the address
its server names, whatever network the client is on:

- It MUST serve a file, as § 6.6 says, only with a grant that verifies with
  the `peers.key` of its server, read over a connection it authenticated,
  whose `exp` is not past by its clock when the request begins and whose
  `sha256` is the file's, or with a permit it checked as § 27.4 says, and answer
  `403` `forbidden` otherwise, without `WWW-Authenticate`. [L-19.7-13]
- It MUST serve only files it holds whole, whose size and SHA-256 it checked
  against its server's document, and answer `404` `not_found` for any other.
  [L-19.7-14] It may drop a file at any time, whatever grants are running for
  it, between two requests of the same download too.
- It SHOULD end a response it began while the grant was valid, even past its
  `exp`. [L-19.7-15]
- It MUST NOT redirect to another address. [L-19.7-16]
- It may say that it is the one that slows the bytes (§ 6.7).
- It SHOULD keep what its requests tell (an address, a file, a time) no
  longer than it needs to serve and to protect itself. [L-19.7-17]

**What a mirror learns.** The network address a file is read from, the file
by its SHA-256 and size, the `uid` of the server, the time, the ranges, and
the client's name and version. Not the account, the device, the library or
what else the user reads. A mirror cannot make a grant, and one it was sent is
worth that same file, until it expires, at another mirror or a peer. Each
source that a client measures learns this, even when it reads the rest
elsewhere.

**When a mirror lies or goes away.** It is trusted for nothing: the size, the
SHA-256 and the index come from the server alone. Other bytes are found by
the first chunk that fails, 4 MiB at most with § 22.4's chunker, or at the
end of the file without an index; the client then goes on elsewhere. The
worst a mirror can do is waste time, and the client's server is always the
last source. A mirror that cannot reach its server still serves the holders
of a grant until it expires; no new grant is made while the server is away, which
is what permits are for (§ 27).

### 19.8 A link between two devices

Two consoles can join each other by a radio link of their own, with no router
and no network around them: what a platform's local play gives. Over such a
link a peer serves as over any network, by the same routes and under the same
rules (§ 19.4, § 27.4, § 27.5), and a client finds it as § 19.5 says, by a
datagram to the link's broadcast address or to the device that opened it. What
differs is the address, and who may stand around.

The addresses of such a link are often IPv4 link-local ones, `169.254.0.0/16`
(RFC 3927). They are addresses of a device's own networks (`L-4.1-2`,
`L-19.4-3`), and not those of a private network (§ 19.2): a home's router
keeps strangers out, and a radio link is heard by whoever is in range.

- A peer MUST speak HTTPS at an address of `169.254.0.0/16`, and answers
  `403` `forbidden` to a request that reaches it over plain HTTP from one.
  [L-19.8-1]
- A client MUST NOT speak plain HTTP to an address of `169.254.0.0/16`: a peer
  that answers plain HTTP there is refused without a question to its user, and
  a `plain` pin (§ 19.6) is neither used nor kept for it. [L-19.8-2] Over
  HTTPS, § 19.6 and § 27.5 apply as they are.
- A device MUST NOT open or join such a link by itself: only when its user
  asks, on that device, for a transfer they chose. [L-19.8-3] A setting that
  is on does not stand for that request.
- A device MUST NOT open or join one where its platform's settings restrict
  communication with other users, nor where it cannot tell; it says why.
  [L-19.8-4]
- A device that opens a link SHOULD let one other device in, and close
  it when the transfer ends, when the app closes, and after 2 minutes with
  nobody. [L-19.8-5] It goes back to the network it left, and changes none of
  the networks that the device keeps.
- What a device announces by radio to be found SHOULD be a name and a value
  drawn at random: no `uid`, no account, no serial number, no server and no
  file. [L-19.8-6]
- A client that sees a peer for the first time over such a link (**First
  sight**, § 19.6) SHOULD have its user compare the short form of the
  fingerprint on both screens before it pins. [L-19.8-7] A peer that a card
  vouches for needs none (§ 27.5).

A device on such a link has often left its network, and its server with it:
§ 27 says how it goes on, with a permit it asked for before. A grant (§ 19.3)
is asked before the link too, and lasts 15 minutes at most. The link's own
encryption, where the platform has one, adds to all this and replaces none of
it. Test vectors: `vectors/peer-links.json`.

## 20. Sync (feature `sync`)

A user's wishes, and what each of their consoles has installed, kept by
their server so that every console of theirs sees them, with the scopes
`sync.read` and `sync.write`. Requests (§ 11) are the account's already:
every device of the account reads the same ones, and the event `request`
(§ 18.2) tells them of a change.

### 20.1 Consent

- A client MUST ask its user before it turns sync on, saying which
  collections it sends and to which server, and reads or writes nothing of
  `<base>/v1/sync` before they agree. [L-20.1-1] The answer is kept per
  console profile and per server: a console of several users asks each
  one, and syncs each profile with the account its user chose (a profile
  that wants sync of its own pairs with its own account, § 5.2).
- What a console has installed MUST NOT leave it without a consent given
  for it by name: agreeing to sync wishes does not cover it. [L-20.1-2]
- A client MUST let its user turn sync off; it then stops sending at once,
  and offers to delete what the server keeps (20.5). [L-20.1-3]

### 20.2 Collections

| Collection | An item per | `key` | `value` |
|---|---|---|---|
| `wishes` | Game wished for | `<platform>/<title_id>` | `{"platform", "title_id", "name"?, "note"?}` |
| `installed` | Device of the account | The device's id, `d_…` (§ 5.7), which `GET <base>/v1/sync` gives the device | `{"device":"Lea's Switch", "platform":"switch", "apps":[{"app_id", "version_code"}…], "homebrew":[{"id", "build"}…]}` |

An item is `{"key", "value", "updated", "rev"}`, or a deletion, `{"key",
"deleted": true, "updated", "rev"}`:

- `updated`: when the item last changed, in UTC, to the millisecond
  (`2026-10-30T09:12:03.250Z`), as the device that changed it saw it,
  corrected by its offset to the server's `Date` (Annex B.9);
- `rev`: the collection's revision when the server took the change, an
  integer that grows with each change of the collection.

A later version may add collections: a reader skips one it does not know.

### 20.3 Reading

`GET <base>/v1/sync` (scope `sync.read`) → `{"schema":1,
"generation":"g_4Rz1", "device":"d_3f9a1c07b2e455d0",
"collections":{"wishes":{"rev":42, "items":12}, "installed":{"rev":7,
"items":2}}}`: what the account keeps; `device`, the caller's own key in
`installed`.

`GET <base>/v1/sync/{collection}?since=<rev>&page_size=&cursor=` →
`{"schema":1, "collection":"wishes", "generation":"g_4Rz1", "rev":42,
"items":[Item…], "next":null}`, a page as in § 6.2: with `since`, the items
changed after that revision, deletions included; without it, every item
but deletions. `rev` is the collection's when its first page was read.

- A server MUST give, after `since`, every item whose `rev` is above it,
  deletions included, or answer `410` `gone` when it no longer keeps the
  deletions that far back; the client then reads the collection whole.
  [L-20.3-1]
- `generation` changes only when the account's sync data is deleted
  (20.5). A client that reads another `generation` than the one it kept
  MUST NOT write its own items back: it drops its copy of the sync state,
  turns sync off and asks its user again (20.1). [L-20.3-2] So a console
  asleep while its user deleted their data cannot bring it back.

### 20.4 Writing and conflicts

`PATCH <base>/v1/sync/{collection}` (scope `sync.write`), `{"schema":1,
"generation":"g_4Rz1", "items":[{"key", "value", "updated"} or {"key",
"deleted": true, "updated"}…]}` → `200` `{"schema":1, "collection",
"generation", "rev", "items":[…]}`: each item sent, as the server keeps it
then, with its `rev`.

The merge rule, item by item, the same on every server:

1. Of the item the server has and the one sent, the server keeps the one
   of the later `updated`.
2. On the same `updated`, a deletion wins; between two values, the one
   whose canonical JSON (§ 2.3) is the greater string of bytes; when they
   are the same, the server keeps the one it has.
3. An item it keeps takes the collection's next `rev`; an item it does not
   keep is answered as the server has it.

So two consoles that change two items never lose each other's change, and
two that change the same item end with the same result, whatever the order
in which their changes arrive. Test vectors: `vectors/sync-merge.json`.

- A server MUST merge by these rules, item by item, and answer each item
  sent as it then keeps it. [L-20.4-1]
- A server MUST take an `updated` more than `auth.skew` seconds ahead of its
  clock as its own time: a console whose clock runs ahead cannot win every
  conflict to come. [L-20.4-2]
- `If-Match: "<generation>-<rev>"`, the collection's as a read gave them,
  makes a write all or nothing: when the collection changed since, a
  server MUST change nothing and answer `412` `precondition_failed`.
  [L-20.4-3] A client sends it when it wrote its
  items from the whole collection, and lets the rule merge otherwise.
- A server MUST refuse a write of another `generation` than its own with
  `409` `conflict`: the data was deleted since. [L-20.4-4]
- In `installed`, a device MUST be able to write its own item only: a server
  answers `403` `forbidden` to a write of another key. [L-20.4-5]
- A server MUST answer `400` to an item whose `key` or `value` is not of its
  collection's form (a `wishes` key is a platform and a title id of § 4.3 and
  § 6.1), or whose `updated` is not such a time. [L-20.4-6]

### 20.5 Deletion and retention

- `DELETE <base>/v1/sync/{collection}`, and `DELETE <base>/v1/sync` for
  every collection (scope `sync.write`) → `204`. A server MUST erase those
  items, deletions included, at once, and give the account a new
  `generation`. [L-20.5-1] Its other devices learn it at their next read
  (20.3), and from the event `sync`.
- A server MUST keep a deletion at least 30 days, so that a device that
  syncs once a month learns of it. [L-20.5-2]
- A server MUST erase the sync data of an account it deletes (§ 5.7).
  [L-20.5-3]
- A server SHOULD give `limits.sync_items`, how many items a collection
  holds at most, and answer `413` `too_large` to a write beyond. [L-20.5-4]

## 21. Static libraries

A library served as files, which change only when they are written again:
on a web host such as GitHub Pages, a NAS's web server, or a USB key or an
SD card read with no server at all. A static library is read only, and
public to whoever reaches its files.

### 21.1 Layout

A static library is a folder, its **root**: an address
(`https://lea.example.org/library/`) or a folder on a storage the device
reads. Each read route is a file below it:

| Route | File |
|---|---|
| The handshake (§ 4.2) | `lantern.json` |
| `GET <base>/v1/apps?platform=<p>` | `v1/apps/<p>/pages/<n>.json`: page *n*, from 1 |
| `GET <base>/v1/titles/{title_id}` | `v1/titles/<p>/<title_id>.json` |
| Every title of a platform | `v1/titles/<p>/pages/<n>.json`: § 7.2's document, with `next` |
| `GET <base>/v1/homebrew?platform=<p>` | `v1/homebrew/<p>/pages/<n>.json` |
| `GET <base>/v1/homebrew/{id}` | `v1/homebrew/<p>/<id>.json` |
| `GET <base>/v1/cheats?platform=<p>&title_id=<t>` | `v1/cheats/<p>/<t>.json` |
| `GET <base>/v1/cheats/{id}` | `v1/cheats/<id>.txt` |
| A file (§ 6.6) | `v1/blobs/sha256/<hex>`: the file whose SHA-256 is `<hex>` |
| A file's chunk index (§ 22.1) | `v1/chunks/sha256/<hex>.json`: the index of the file whose SHA-256 is `<hex>` |

`<p>` is a platform of the handshake's `platforms`. A title without cheat
sets has no file of them. Test vectors: `vectors/static-layout.json`.

- A listing is sorted as a server sorts it (by name: § 6.2, § 8.5) and cut
  into pages of `static.page_size` items: the cursor of page *n* + 1 is
  `"<n+1>"`, and `next` is `null` on the last page. A platform with nothing
  of a family has an empty first page. The same library gives the same
  pages.
- A static library MUST hold these files only where the table puts them,
  each valid against its schema as a server's document is (§ 3.2), its
  pages chained as above, and every file its documents point at, of their
  size and SHA-256. [L-21.1-1]
- Every `file` of a document, every `url` of an image that is not
  `external`, and every `url` of `chunks` (§ 22.1), MUST be a path
  relative to the root, such as
  `v1/blobs/sha256/3a7b…`: without a scheme, a leading `/`, a `..` part, a
  `\`, or a query. [L-21.1-2]
- Its texts are in one language, the handshake's `language` (§ 2.2).

### 21.2 Its handshake

`lantern.json` is a handshake (§ 4.2) with `static`: `{"generated":
"2026-10-30T18:00:00Z", "page_size": 100}`, when its files were written and
the size of its pages. Its `base` is `.`: the root.

- A static library's handshake MUST say `account` `{"state":"anonymous",
  "scopes":["library","cheats"]}` (without `cheats` when it has none), and
  give 0 in `features` to every family a static library cannot offer:
  `changes`, `sections`, `saves`, `encrypted_saves`, `app_backups`, `requests`,
  `pairing`, `signatures`, `account`, `messages`, `telemetry`, `pickups`, `admin`, `events`, `peers` and `sync`
  (or leave it out). [L-21.2-1]
- It may carry `about` (§ 4.2), whose icon is a file of the library
  (`v1/blobs/sha256/<hex>`); it has no `account_url`.
- `cheats`, when above 0, is read only (§ 10). `deltas` may be above 0: a
  static library holds the chunk indexes of its files (§ 22). `limits`
  gives `page_size` alone.

### 21.3 Reading one

- A client MUST read a static library's files as JSON whatever their
  `Content-Type` (a USB key has none, and a web host may say another), and
  checks every file it takes by its size and SHA-256 (§ 6.6), as from a
  server. [L-21.3-1] A web host may compress what it serves: the client
  checks the bytes once decoded.
- What a static library cannot answer, a client computes from its pages:
  what is missing, by § 6.3's rules over the whole listing of its platform;
  filters and search (§ 6.2, § 8.5); the updates of homebrew (§ 8.5), by
  comparing `build`. A client MUST compute what is missing by § 6.3's rules,
  as a server would. [L-21.3-2]
- A static library has no pairing, no token and no rating cap: whoever
  reads its files reads all of them, and one at a public address is public.
  It has no changes and no events: a client reads `lantern.json` again,
  and its pages again when `static.generated` changed (their `ETag`, where
  HTTP gives one, spares those that did not).
- Over HTTP, § 2 holds: HTTPS but on loopback (§ 2.6 is for servers alone). A static library's files
  are not a server's routes (§ 2.4): a client may follow a web host's
  redirect between them over HTTPS, as it sends them no credential. On a local storage, nothing
  says who wrote the files but the user who plugged it in; the checks of
  § 6.6 and § 8 hold as for any server.
- A client given an address MUST look for a library there in this order:
  first the origin's `/.well-known/lantern`, where a server's handshake
  (one without `static`) is the server of that origin (§ 4.2); then
  `<address>/lantern.json`, where a handshake with `static` is a static
  library whose root is the address. It passes over an error, a document
  it cannot read (not JSON, or of a newer `schema`, § 3.2) and a document
  of the other kind: a handshake with `static` at `/.well-known/lantern`
  never makes the origin's root a static library. A folder on a storage
  has no origin: its `lantern.json` alone. [L-21.3-3]
- Over HTTP, a static library's files SHOULD carry
  `Access-Control-Allow-Origin: *`, so that a page of any origin reads
  them (GitHub Pages sends it). [L-21.3-4] A browser reads them with
  requests that need no preflight (Annex A.7), which a web host does not
  answer.

## 22. Differential updates (feature `deltas`)

A newer version of a package holds much of the version a device has. With
this family, a client takes those bytes from what it holds and downloads
only the rest. A file is cut into **chunks** by a rule that depends on its
bytes alone (§ 22.2), so that two versions of a file share the chunks that
did not change, and its **index** lists them, each by its size and SHA-256
(§ 22.1). Nothing is computed per request: the index is a document written
once, which a static library holds as a file; a chunk is a range of the
file (§ 6.6), which its server, a mirror or a peer serves as it serves the
file (§ 19). Each chunk is checked by its SHA-256, and the file put
together by its app's or package's `sha256`, before anything of it is
installed; a client that cannot use an index reads the whole file, as
without this family. Save backups are not concerned.

A client that kept an app's or a package's `chunks` can take the index itself from
a mirror or a peer (§ 27.4): its `size` and `sha256` say whether it is the right one.

An index serves a second end: a client that reads a whole file from a mirror
or a peer can check it as it goes, chunk by chunk, instead of at its end
(§ 22.5). For that alone, a simpler rule will do, which costs a server no
more than the file's own SHA-256 (§ 22.4). It is also what lets a client take
one file from several of its servers at once (§ 22.6).

### 22.1 Chunk indexes

An app (§ 6.1) and a homebrew package (§ 8.2) MAY carry `chunks`, where
the index of its file is:

```json
"chunks": {"url": "<base>/v1/chunks/sha256/3a7bd3e2…", "size": 1033, "sha256": "5f0e9c1d…"}
```

`url` is the index's address (in a static library, its path, § 21.1);
`size` and `sha256` are those of the index's bytes. The index, in
canonical JSON (§ 2.3):

```json
{"chunker":{"alg":"lantern-cdc-1","size":65536},"chunks":[[48083,"ece35ba2…"],[39083,"775fb5ff…"],[136252,"c236d967…"]],"schema":1,"sha256":"3a7bd3e2…","size":223418}
```

- `sha256` and `size`: those of the whole file, as its app or package
  gives them.
- `chunker`: how the file was cut: `alg`, `lantern-cdc-1` (§ 22.2) or
  `lantern-fixed-1` (§ 22.4), and its `size`, a power of two from 65,536
  (64 KiB) to 4,194,304 (4 MiB). A later version may add chunkers.
- `chunks`: each chunk of the file, in its order, as `[size, sha256]`: its
  size in bytes and the SHA-256 of its bytes, lower-case hex. A chunk's
  offset is the sizes before it added up; the sizes add up to the file's.
  An empty file has none.

A server that gives `chunks` MUST serve at its `url` an index of that
file, of this form and within § 13's limits, cut by its `chunker` exactly
as § 22.2 or § 22.4 says and written in canonical JSON (§ 2.3): its bytes are those
whose `size` and SHA-256 `chunks` gives. [L-22.1-1] A file thus has the
same index wherever it is cut with the same `alg` and `size`. Test vectors:
`vectors/chunks.json`.

`GET <base>/v1/chunks/sha256/{hex}`, with the scope `library`, → the index
of the file whose SHA-256 is `{hex}`. A server MUST answer it for every
file it gives `chunks` for that the caller may read (of its scopes and
platform, within its rating cap: § 5.6), and `404` otherwise, as for a
file it does not have. [L-22.1-2] A client that holds a file may thus ask
for its index by its SHA-256 alone.

A server MAY leave `chunks` out of a file (a small one gains nothing).
`features.deltas` is the `schema` of the indexes it writes (§ 4.2).

### 22.2 The chunker, `lantern-cdc-1`

A content-defined chunker, of the gear hash's kind (as FastCDC), with one
parameter, its `size` S = 2^b, b from 16 to 22:

- a chunk is at least `min` = S / 4 bytes and at most `max` = 4 × S, but
  the file's last, which may be shorter; the mask M is the 64-bit integer
  whose top b bits are set, (2^b − 1) × 2^(64 − b);
- the gear table G gives, for each byte value i from 0 to 255, the first 8
  bytes, read as a big-endian integer, of the SHA-256 of the 13 ASCII
  bytes `lantern-cdc-1` followed by the byte i;
- the first chunk begins at the file's start, each next one where the last
  ended. When `min` bytes or fewer are left, they are the last chunk.
  Otherwise h is 0, and for each byte B from the chunk's start + `min` on,
  h becomes (2 × h + G[B]) modulo 2^64; the chunk ends just after the
  first byte after which h AND M is 0, or after its `max`-th byte, or at
  the file's end, the first of the three.

A chunk's end depends on its start and the bytes after it alone: a change
in a file moves the ends near it, and further on the chunks end where they
ended in the older version. Its first `min` bytes are not hashed, which
keeps chunks from being tiny and the chunker quick.

### 22.3 Updating with an index

A client that holds bytes of an older version (the package it downloaded
and kept, the files an archive installed, a file of another version: its
**seeds**) puts a newer file together:

1. It reads the index at `chunks.url`, and checks it.
2. It cuts each seed with the index's `chunker` (§ 22.2, § 22.4), and takes from it
   each chunk of the index it finds there, of the same size and SHA-256.
3. It reads the other chunks as ranges of the file (§ 6.6), from its
   server, a mirror or a peer (§ 19), joining neighbours into one range as
   it likes.
4. It checks the file put together, then installs it as any download.

- Before it uses an index, a client MUST check that its bytes are of the
  size and SHA-256 that `chunks` gives; read it as absent when its
  `schema` is above the one it knows (§ 3.2) or its chunker is one it does
  not know; and refuse it when its `sha256` or `size` is not its file's, or
  its chunks are of another form than § 22.1's: each of 1 byte to the
  chunker's `max` (with `lantern-fixed-1`, of the sizes § 22.4 gives), its SHA-256 in lower case, 100,000 at most, their sizes
  adding up to the file's. [L-22.3-1]
- A client MUST check each chunk's SHA-256, wherever it comes from, before
  it keeps it, and the whole file's size and SHA-256 against its app's or
  package's before it installs anything of it (§ 6.6), but for what § 22.5
  allows, and refuse what does not match. [L-22.3-2]
- A client MUST NOT write more than the file's size, nor read more of a
  source than the range it asked for. [L-22.3-3]
- A client SHOULD read the whole file (§ 6.6) when it cannot use an index,
  or when a chunk or a source fails, as it would without this family.
  [L-22.3-4]

A mirror or a peer is read for a range as for a file: without a
credential of the server, a peer or a source with a grant (§ 19). A partial file keeps
the chunks it checked: a client resumes with them after a lost connection
or a sleep (Annex B.4).

What a change costs: the chunks it touches, about 1.25 × S each. A
package that its format compresses whole, as one stream, differs
everywhere from one version to the next, and gains nothing; one that
compresses by blocks or by file, as `nsz` and `zip` do, keeps the parts
that did not change the same bytes, which its chunks find.

### 22.4 The fixed chunker, `lantern-fixed-1`

Every chunk is `size` bytes, but the file's last, which is what is left: from
1 byte to `size`. A file of N bytes has N / `size` chunks, rounded up, and an
empty one none. The `max` of § 22.3 is `size`.

- A client MUST refuse an index cut by `lantern-fixed-1` whose chunks are of
  other sizes than these. [L-22.4-1]
- A server that writes an index by `lantern-fixed-1` SHOULD use a `size` of
  4,194,304 (4 MiB) for every file. [L-22.4-2] Two servers that hold the same
  file then give the same index, byte for byte, which a client can compare
  (§ 22.6). A file of that size or less gains nothing from it: its one chunk is
  the file.

A server makes this index while it reads the file for its SHA-256, where
`lantern-cdc-1` looks at each byte a second time. It is for checking a file
as it comes (§ 22.5): two versions share only the chunks that did not move,
so an update downloads nearly everything. In chunks of 4 MiB, 15 GB make
about 3,600 of them, in an index of about 280 KB.

A file has one index, whichever chunker cut it. A server that already gives
one by `lantern-cdc-1` does better to keep it: its clients update by
differences with it, and check a mirror with it just as well. A client that
does not know `lantern-fixed-1` reads such an index as absent (`L-22.3-1`),
and the file whole.

### 22.5 Installing as it reads

Some platforms install a package while it downloads, without room to keep it
first. A file's SHA-256 is known only at its end, too late for bytes from a
source nobody vouches for; its index, which the server gave, is known before
the first byte.

A client MAY hand an installer a file from any source (§ 19) before it read
it whole, on these conditions:

- It MUST have the file's index from its server, checked as § 22.3 says,
  before it hands over any byte. [L-22.5-1] Without one, it installs what a
  mirror or a peer gave only once the whole file is checked (§ 19.1).
- It MUST hold each chunk whole and check its size and SHA-256 before any
  byte of it is handed over, decompressed or read for what it holds.
  [L-22.5-2]
- Before the installation is made final, it MUST make one of the two checks
  below, and undo the installation when it fails. [L-22.5-3]
- When a chunk fails, it MUST hand over nothing of it, and take that chunk
  from another source. [L-22.5-4] What was handed over before it was checked,
  and stays.

The two checks that end an installation:

1. **The whole file**: its size and SHA-256 are those of its app or package.
   When they differ though every chunk matched, the index and the document
   disagree, which is the server's fault and not a mirror's.
2. **What was installed**, for a client that reads the file out of order, or
   leaves out what the device has already: every byte it used is of a chunk it
   checked, and each content it installed, whole, has the digest that the
   package itself gives of it. A platform's profile says which digest that is
   (Annex A); where it says none, only the first check will do.

The second does not show that the index is that of the file whose `sha256` the
document gives: it takes the server's word for it, as for the document. A client
that read the whole file in order has its SHA-256 at no cost, and makes the first.

### 22.6 One file from several servers

A client may know several servers, each with its own library, account and rules,
which know nothing of each other. Two that list the same `sha256` hold the same
file, so that a client can go on with one when the other stops, or read both at
once. This section says on what conditions. It asks nothing new of a server: one
that gives a file's `chunks` has done its part.

**The same file, and its index.**

- Two files are the same when their `sha256` and their `size` are. A client MUST
  NOT put together bytes of files that differ in either, whatever else is equal:
  the title, the `app_id`, the version, the name. [L-22.6-1]
- It MUST use the bytes of a second server in one file only when it holds the
  index of the file, given by one of its servers and checked against that
  server's document as § 22.3 says, and it checks each chunk by it, whichever
  server the chunk comes from. [L-22.6-2] It keeps that one index to the end of
  the file, even when the server that gave it goes away.
- Without an index, it takes the file from one server at a time. It MAY go on
  with another from the last byte it has, as with a mirror; it MUST then check
  the whole file before it uses any of it, and when that fails, throw it all away
  and take the file from one server alone. [L-22.6-3] Nothing says which one was wrong.
- Two indexes of one file with the same `alg` and `size` are the same bytes
  (§ 22.1), and so have the same `sha256` in `chunks`. When two servers give
  different ones, one of them is wrong: a client MUST NOT mix their bytes, and
  takes the file from one of them, by its own index. [L-22.6-4] Indexes cut in
  other ways may both be right, and say nothing of each other.

An index is worth what the server that gave it is worth. A client SHOULD use the
one of the server that its user chose the file from, when it gives one.
[L-22.6-5]

**When a chunk is wrong.**

- A client MUST throw away a chunk that fails, take it from another server, and
  read nothing more of that file from the server that sent it. [L-22.6-6] It
  SHOULD NOT mix that server's bytes with another's again before an hour has
  passed; [L-22.6-7] the server's own library stays, and can be read alone.
- When the same chunk fails from two servers, the index is in doubt: the client
  MUST stop using it, and take the file whole from one server, by its own index
  or by none. [L-22.6-8]
- It SHOULD let its user learn which server sent bytes that did not match, in the
  details of the download. [L-22.6-9] It says that they did not match, not that
  the server lied: a failing disk does the same, and so does an index that is wrong.

**What each server is told.**

- A request MUST carry the credentials of the server it goes to and of no other:
  its token, its signature, its grants; and so for what else came from a server,
  an `ETag`, an id, a cursor or the address of a file. [L-22.6-10] Each
  connection is checked as that server's (§ 2, § 5.3).
- A client MUST NOT tell a server that its user has another: not its name, its
  address or its `uid`, nor that a file is there too, came from there or in what
  part. [L-22.6-11] Asking a server for an invitation to a companion that it named itself
  (§ 26.2) tells it nothing more, and what came of it is not told. This holds for every request, a message, a game asked for and telemetry
  included; what is shared of downloads counts the bytes of the server it goes
  to (§ 5.10).
- It MUST ask a server for a file, its index or its grant only when that server
  lists the file to it. [L-22.6-12] Asking by a SHA-256 learnt elsewhere would tell
  what the other one holds.

A server can still guess: it sees that only a part of a file was asked for. So
does a download that its user stopped. A server MUST NOT read it as a fault.
[L-22.6-13]

**To each its own rules.**

- What a server asks or refuses holds for it alone, and in full: a `Retry-After`,
  a `429`, a `503`, a maintenance (§ 4.4), a limit it says it applies (§ 6.7), a `401`, a `403` or a
  `404`. A client MUST keep to it with that server, whatever the others allow.
  [L-22.6-14] It may take from another, meanwhile, what that other one lists.
- Two addresses whose handshakes give the same `uid` are one server: a client
  MUST count them as one here. [L-22.6-15]
- A client SHOULD read one file from two servers at once at most, mirrors
  included, and open no more connections for two than it would for one.
  [L-22.6-16]

Advice in Annex B.5. Test vectors: `vectors/several-servers.json`.

## 23. Games left for a console (feature `pickups`, scope `pickups`)

A person chooses a game on their phone, or on their server's page, and one of
their consoles finds it at its next visit. A **pickup** is a game left for a
console, which comes and takes it: not an order. The console, and whoever
holds it, has the last word. Nobody reaches a console that sleeps, or whose
client is closed: the pickup waits on the server.

| Route | What |
|---|---|
| `GET <base>/v1/pickups/consoles` | The account's consoles that said what they do with a pickup: a page, as in § 6.2. |
| `PUT <base>/v1/pickups/consoles/current` | `{"schema":1, "accept":"ask"}`: the calling device says what it does with one → `200` the console. It needs a platform (§ 4.3). |
| `GET <base>/v1/pickups` | The account's pickups, newest first: a page, as in § 6.2. `?console=` keeps one console's (its id, or `current` for the caller), `?state=` one state's (or `open`, for `waiting`, `seen` and `queued`); the platform named (§ 4.3), that platform's. |
| `POST <base>/v1/pickups` | Leaves games for consoles → `201`, below. |
| `PUT <base>/v1/pickups/{id}/state` | `{"schema":1, "state":"queued"}`: the console says what became of one → `200` the pickup. |
| `DELETE <base>/v1/pickups/{id}` | Withdraws one → `204`. |

`features.pickups` is above 0 for a token of an active account that holds the
scopes `pickups` and `library`. A device paired before its client asked for
`pickups` pairs again to get it, as for `messages` (§ 5.9), and a server MAY
likewise give the scope to the accounts it already has: it opens nothing but the
account's own.

- A server MUST let its owner turn this family off. [L-23-1]
- It MUST give an account's pickups and consoles to that account alone, and take
  a pickup for a console of the caller's own account only. [L-23-2] An
  administrator has no route here: to point out a game to someone, there is a
  message and its button (§ 5.9).

### 23.1 What a console accepts

```json
{"schema": 1, "total": 2, "next": null, "items": [
  {"id": "d_4kP9", "device": "Living room Switch", "platform": "switch", "accept": "ask",
   "current": true, "last_used": "2026-12-24T18:03:00Z"},
  {"id": "d_7mQ2", "device": "Lea's Switch", "platform": "switch", "accept": "none",
   "last_used": "2026-12-20T09:41:00Z"}]}
```

`accept` is `none`, `ask` or `auto`: no pickup, ask on the console before each,
or put them in its queue without asking. `id`, `device`, `current` and
`last_used` are those of § 5.8. A console that never said it is not in the list, and
gets none.

- A client MUST start at `ask`, [L-23.1-1] and MUST NOT go to `auto` unless its
  user chose it on that console: nothing the server says changes it.
  [L-23.1-2]
- Where its user chooses, a client MUST say that the server learns what becomes of
  each game left there. [L-23.1-3]
- A token with a rating cap (§ 5.6) never has `auto`: a server MUST answer `403`
  `forbidden` to it, and give and apply `ask` for a console capped since.
  [L-23.1-4]
- When a console goes to `none`, a server MUST make `declined` those that are
  `waiting` or `seen` for it. [L-23.1-5]
- A server MUST take out of the list the device whose token is revoked, expired or
  signed out, and erase its pickups. [L-23.1-6]

### 23.2 Leaving a game

```json
{"schema": 1, "client_id": "n5Yw0Kq2Zr8Tb1Lx", "platform": "switch",
 "title_ids": ["0100ABCD00010000"], "consoles": ["d_4kP9", "d_7mQ2"]}
```

→

```json
{"schema": 1, "items": [
   {"id": "pk_81", "platform": "switch", "title_id": "0100ABCD00010000", "name": "Frostline Tales",
    "console": "d_4kP9", "state": "waiting", "by": "Lea's phone",
    "created": "2026-12-24T09:12:00Z", "updated": "2026-12-24T09:12:00Z", "expires": "2027-01-23T09:12:00Z"}],
 "refused": [{"title_id": "0100ABCD00010000", "console": "d_7mQ2", "reason": "console"}]}
```

- `title_ids`: 1 to 8, each once; `consoles`: 1 to 32 ids of § 23.1, each once, or
  `"all": true` in its place, for those of that platform whose `accept` is not `none` when
  the request comes. A console added later gets nothing of it. A server MUST answer `400`
  to both, to neither, and to an id that is not of its form. [L-23.2-1]
- There is one pickup per game and console. `name` is the library's, when the caller may
  see it; `by`, the name of the device that left it, absent when a page of the
  server did. The title is all that is left: the console chooses its packages as it does
  when its user asks for that game there.
- A server MUST decide each game and console on its own, and say in `refused` those it
  did not take, with the first `reason` that holds: [L-23.2-2]

| `reason` | When |
|---|---|
| `title` | The library has no such game for this caller. |
| `console` | It is not a console of § 23.1 of this account and platform, or it accepts none. |
| `rating_cap` | The console's rating cap hides the game (§ 5.6). |
| `waiting` | The same game is already open for this console. |
| `full` | `limits.pickups_per_console` or `limits.pickups_per_account` is reached. |

- A game that the caller's rating cap hides MUST be refused as `title`, as one the library
  does not have. [L-23.2-3]
- The status is `201` when something was left, and `200` otherwise.
- `client_id` is drawn as in § 5.9, and sent again with the same request for want of an
  answer. A server MUST then answer `200` with the pickups it made for it, as they now
  are, and make none; [L-23.2-4] and answer `409` `conflict` when the content is
  another. [L-23.2-5] It remembers it for `limits.pickup_days`.
- A client SHOULD say before it sends that a console takes the game at its next
  visit, and show `last_used`. [L-23.2-6]

### 23.3 What becomes of it

| From | To | Who |
|---|---|---|
| (none) | `waiting` | The account leaves it. |
| `waiting` | `seen` | The console: its user was shown it. |
| `waiting`, `seen` | `queued` | The console: it is in its queue. |
| `waiting`, `seen`, `queued` | `installed` | The console: the game is there, now or already. |
| `waiting`, `seen`, `queued` | `declined` | The console: its user does not want it. |
| `waiting`, `seen`, `queued` | `failed` | The console, with a `reason`. |
| `waiting`, `seen`, `queued` | `expired` | The server, `limits.pickup_days` after its last change. |

`installed`, `declined`, `failed` and `expired` are final. `reason` goes with
`failed`, and is one of `space` (no room), `incompatible` (this console cannot run
or install it), `gone` (the server no longer gives it), `download`, `install` or
`other`.

- A server MUST change a state as the table says only: `409` `conflict` for
  another step, `200` and nothing changed for the state it already has. [L-23.3-1]
  It MUST answer `400` to a state the console cannot give (`waiting`, `expired`, or
  one it does not know), to `failed` without a `reason` it knows, and to a `reason` with
  another state. [L-23.3-2]
- A server MUST take a state from the console the pickup is for, and no other: `403`
  `forbidden` for another device of the account, `404` for another account's. [L-23.3-3]
- A server that offers this family MUST give in `limits` `pickup_days`, 1 to 30;
  `pickups_per_console`, 1 to 100; and `pickups_per_account`, 1 to 1000, both
  counting the open ones. [L-23.3-4] 30, 50 and 200 are fair defaults. It MUST erase
  a pickup `pickup_days` after it reached a final state. [L-23.3-5]
- A server MUST leave out, for a token with a rating cap, each pickup of a game it
  would not give that token, hidden or not in the library alike, whoever left it,
  and answer `404` to its id. [L-23.3-6]
- `DELETE` withdraws a pickup in any state, from any device of the account. The console
  that did not begin it drops it; one that did may go on.
- A reader MUST skip a pickup without a `title_id` it can read, and do nothing for one whose
  `state` it does not know. [L-23.3-7]
- A server that offers `events` MUST send the event `pickup` (§ 18.2) when one is left,
  changes state or is withdrawn. [L-23.3-8]

### 23.4 What a console does

- A client MUST look at `?console=current&state=open`, and act on no other. [L-23.4-1]
  It looks when it opens, when it wakes and at the event `pickup` (Annex B.22).
- With `ask`, it MUST show what was left, and by whom, and add to its queue only
  what its user accepts on that console. [L-23.4-2]
- A pickup gives no right and skips no check: a client MUST read the title and its
  packages from the server's own routes, and hold the download and the installation
  to every rule, setting, parental control and question that a game its user asked for there
  meets. [L-23.4-3]
- A client MUST NOT delete, move, launch or replace anything, nor change a setting,
  because of a pickup; one that lacks room says so, with `failed` and `space`.
  [L-23.4-4]
- The same game left by two servers SHOULD be in the queue once. [L-23.4-5]
- A client whose user stopped accepting MUST tell the server `none`, as soon as it can reach
  it, and take none meanwhile. [L-23.4-6]

Advice in Annex B.22. Test vectors: `vectors/pickups.json`.

## 24. Links from a web site

A site about games can lead its visitor to their own server, with a game already chosen,
without an account, a token or a request to that server: it opens a page there, where
the person is at home. And it can keep, in the browser, the list of the games that server
has, once the person sent it.

These two addresses are pages for a browser, at the origin's root. They are not routes of
this text: § 2.4 and § 2.5 do not apply to them, and a page may have the session of the
server's own pages. A server says which it has in its handshake (§ 4.2), in `pages`: `title`
(§ 24.1), `share` (§ 24.2). An older server answers `404`.

### 24.1 A game's page

`GET /.well-known/lantern-title?platform=switch&title_id=0100ABCD00010000`

`title_id` holds 1 to 8 ids, comma-separated, since a game may have one per
region: the page shows those that the library has. It is up to the server what the person can do there:
leave it for their consoles (§ 23), wish for it (§ 20), ask for it (§ 11).

- A server MUST answer `400`, with a page that repeats nothing of the query, when
  `platform` or `title_id` is missing, given twice or not of its form (§ 4.3, § 6.1).
  [L-24.1-1] It ignores any other parameter.
- Opening the address MUST change nothing, the person signed in or not: no pickup,
  wish or request is made by it. [L-24.1-2]
- What the person then does there MUST go by a `POST` that holds a value that this
  server made for that session, and that no other site can know; a server refuses one
  whose `Origin` is not its own. [L-24.1-3]
- A server MUST take from the query the platform and the ids alone: every name, image
  and address it shows is its own. [L-24.1-4]
- Until the person signs in, a server whose library is not open to everyone MUST answer the same
  whatever well-formed ids it was given. [L-24.1-5]
- Once they did, a game hidden from them (§ 5.6) MUST be shown as one that the
  library does not have, in the same words. [L-24.1-6]
- A server MUST NOT take an address to come back to, nor lead from these pages to
  another origin by itself. [L-24.1-7]
- Neither page may be framed or read by another site: a server MUST send
  `Content-Security-Policy` with `frame-ancestors 'none'`, and no
  `Access-Control-Allow-Origin`. [L-24.1-8] It SHOULD send `Cache-Control: no-store` and
  `Referrer-Policy: same-origin`. [L-24.1-9] (With `no-referrer`, a browser sends `Origin: null`
  with the page's own forms, which the rule above refuses.)
- A button that sends or shares SHOULD do nothing during the first half second that the
  page is in view, so that a click begun on another page does not end on it. [L-24.1-10]
- A session cookie that is `SameSite=Strict` does not come with a link from another
  site, nor after a redirect. A server SHOULD keep it so, and have the page load itself once more from
  its own origin, rather than loosen it or show a sign-in to who is signed in.
  [L-24.1-11]

### 24.2 Sharing the list of games

`GET /.well-known/lantern-share?platform=switch&origin=https://games.example.org&state=…`

`origin` is the site's, as a browser writes it; `state`, 22 to 64 letters, digits, `_` and
`-`, drawn at random by the site for this time. The page says to which site it would send
what, and has one button. On its press, it sends one message (`postMessage`, the WHATWG HTML
standard) to the window that opened it, then closes:

```json
{"schema": 1, "lantern": "titles", "state": "n5Yw0Kq2Zr8Tb1Lx7cVd3f", "platform": "switch",
 "title_ids": ["0100ABCD00010000", "0100ABCD00020000"], "complete": true}
```

- A server MUST share only with an origin of a list its owner can read and
  change. [L-24.2-1] The list may come with an origin or two. With another `origin`, the page
  says that it does not share with it, and has no button.
- It MUST send nothing before the person, signed in, presses the button of a page that names the
  whole host of `origin`. [L-24.2-2] Nothing remembers that press for another time.
- The message MUST go to `origin` as its exact target, never to `*`, [L-24.2-3] so that a
  browser gives it to no other site, whoever opened the page.
- It MUST hold what is above and nothing else: no name of the account, the server or a game, no
  token, version, count or date. [L-24.2-4]
- `title_ids` are the games of the platform that the person who signed in may see, each once, 50,000 at
  most. A server MUST leave out those hidden from them (§ 5.6), and say nowhere, to the site or on the page,
  that some were. [L-24.2-5] `complete` is `false` only when 50,000 were not enough; those sent are then
  the last added.
- The page MUST listen to no message. [L-24.2-6]
- The window's link to its opener has to last until the press: a server MUST NOT send, on this page nor on
  the sign-in it goes through, a `Cross-Origin-Opener-Policy` other than `unsafe-none`.
  [L-24.2-7]

### 24.3 The site

- A site MUST take a server's address only from the person who types it, never from a
  link, a parameter or a file. [L-24.3-1] It keeps an origin: `https`, a host, and a port if
  need be; it MUST refuse any other scheme, a user or a password, a path, a query and a fragment.
  [L-24.3-2]
- It MUST show the whole host beside what opens it, and open it only on a click. [L-24.3-3] A link to
  § 24.1 carries `rel="noopener noreferrer"`; the window of § 24.2 needs its opener, and is the
  only one that keeps it.
- It MUST read a message only when its `origin` is the one opened, its `source` the window
  that the site opened, and its `state`, its `platform` and its form the ones expected; it drops any other,
  answers none, and stops listening after the first it takes. [L-24.3-4]
- It MUST check each id against the platform's form (Annex A), and drop the whole message when one
  is not of it, or when there are more than 50,000. [L-24.3-5]
- The address and the list MUST stay in the browser, in the storage of the site's own origin: in no request, URL,
  log or measure of audience. [L-24.3-6] The site MUST let the person erase both at any time. [L-24.3-7]
- The list is a memory, not an answer: a site SHOULD say from when it is. [L-24.3-8] It
  never proves that a game is there, or, `complete` or not, that it is missing: some may be hidden.

Advice in Annex B.23. Test vectors: `vectors/links.json`.

## 25. Waiting one's turn (feature `queue`, scope `library`)

A server sends only so many bytes a second. Divided between too many devices,
they are of use to nobody: a game that takes ten minutes takes the night, for
all at once. A server MAY rather serve some at a good speed while the others
wait in a **line**, and tell each of them its place and about how long. This
section is how it says so, and how the wait costs nobody anything: a device
that waits has not failed, and begins by itself.

Three words. A **place** is where a device stands in the line. Its **turn** is
when the server sends it files. The line is **open** while a device that asks
for a file would have to wait; the rest of the time there is none, and nothing
of this section shows.

When the line opens, how many are served at once, how long a turn lasts and who
goes first are the server's own business. A server without a line leaves
`queue` out of its `features`, or at 0. A static library (§ 21), a mirror and a
peer (§ 19) have none: they MUST NOT answer `queued`. [L-25-1]

### 25.1 What waits, and how it is said

Only the bytes of an app's file or of a homebrew's package wait, at the address
its document gives. A server MUST NOT have anything else wait in the line: not a
`HEAD`, a document, a grant (§ 19.3), a chunk index (§ 22.1), a backup or an
image. [L-25.1-1]

A client that can wait its turn says so on each request for such bytes:

```
Lantern-Queue: ?1
```

It is an Item of RFC 9651, a boolean. To a request that carries it, a server
whose line is open answers, when it is not this device's turn:

```
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Lantern-Pace: busy

{"schema": 1, "type": "https://lantern.boreale.dev/errors/queued",
 "title": "Waiting for its turn", "status": 503, "code": "queued",
 "detail": "You are 4th in line, about 6 minutes.", "language": "en",
 "queue": {"state": "waiting", "position": 4, "wait": 360,
           "retry": 30, "keep": 900, "passes": 2}}
```

`queue` says where the device stands:

- `state`: `waiting`, here always; § 25.2 has the others.
- `position`, optional: its place, 1 for the next to be served.
- `wait`, optional: in about how many seconds its turn comes, 0 to 604800.
- `retry`: in how many seconds the client asks again, 1 to 300; the seconds of
  `Retry-After`.
- `keep`: for how many seconds the place is kept for a device that does not
  ask, 60 to 86400, and at least twice `retry`.
- `priority`, optional: `true` when the place goes before the others (§ 25.4).
- `passes`, optional: how many times the account may still ask for that
  (§ 25.4), 0 to 1000.

The rules of the answer:

- A server MUST answer `503` `queued` with `Retry-After` and the member
  `queue`, [L-25.1-2] and only to a request with `Lantern-Queue: ?1`.
  [L-25.1-3] What would be refused whatever the line (`401`, `403`, `404`, a
  maintenance, § 4.4) MUST be refused as usual, and takes no place. [L-25.1-4]
- To a client that does not send the header, which is older than this section
  or cannot wait, a server SHOULD send the bytes, as slowly as it must while
  the line is open, rather than refuse them. [L-25.1-5] Such a device takes its
  place like another, is served at full speed when its turn comes, and thus
  neither fails nor goes before anyone.
- A server MUST NOT cut an answer that it began because the line opened or
  because a turn ended. [L-25.1-6] It may slow it (§ 6.7).
- `wait` MUST come from what the server measures, those with priority included,
  and be left out when it cannot tell. [L-25.1-7] It SHOULD rather be too long
  than too short. [L-25.1-8]
- `position` says that others wait, though never who: where few people share a
  server, its owner may prefer to leave it out, and `wait` with it. A server
  MUST NOT say more of them, here or in § 25.2. [L-25.1-9]

### 25.2 Where a device stands

`GET <base>/v1/queue` → `{"schema": 1, "state": "waiting", …}`, the same members
as above, for the calling device:

| `state` | What it means | Members |
|---|---|---|
| `free` | It has no place, and a file asked now would be sent now | |
| `full` | It has no place, and a file asked now would wait | `position` and `wait`, optional: those it would get |
| `waiting` | It has a place, and waits | as § 25.1 says; `retry` and `keep` MUST be there [L-25.2-1] |
| `turn` | Its turn has come: a file asked now is sent now | |

`passes` may come with any of them.

- The route MUST NOT take a place, [L-25.2-2] and asking for one's place keeps
  it, as asking for the file does. A client thus learns, before it downloads,
  how long it would wait here, and may compare with another server.
- `DELETE <base>/v1/queue` gives the place or the turn back, and MUST answer
  `204`, with or without one. [L-25.2-3]
- The answers are of the moment: a server MUST send them with
  `Cache-Control: no-store`. [L-25.2-4]
- Without a token, on a public server, the device is the address it calls from.

With `events`, a server SHOULD send the event `turn` (§ 18.2) to a device whose
turn has come, [L-25.2-5] so that it need not ask often.

### 25.3 A fair line

- A device MUST have one place at most, whatever it opens: connections, files,
  ranges, streams. [L-25.3-1] The place is the device's, not the file's: when
  its turn comes, it takes what it wants.
- Asking more often, for more files or over more connections MUST NOT bring a
  turn sooner, nor lose a place. [L-25.3-2]
- A server SHOULD serve the accounts in turn, rather than their devices: a
  place taken by the third console of an account goes after the first of
  another. [L-25.3-3]
- A server MUST keep the place of a device that it no longer hears from for
  `keep` seconds, by its last answer: it sleeps, it lost its network, its app
  began again. [L-25.3-4] A turn that comes meanwhile goes to the next one, and
  the device, once back, SHOULD be served next. [L-25.3-5]
- The line SHOULD outlive a restart of the server and a maintenance (§ 4.4),
  whose time does not count in `keep`. [L-25.3-6]
- A server MAY end a turn that lasts, so that a very large file does not hold
  the line. The device then takes a new place: its next request gets `queued`,
  and it goes on later from the byte where it stopped. A server SHOULD NOT end
  a turn while nobody waits. [L-25.3-7]
- A server MAY send small files, such as updates, without a place in the line.
- A server that fetches a file from another one, whose line it waits in, MAY
  answer `queued` in turn, with the `position` and the `wait` that it was told:
  neither names who else waits.

### 25.4 Priority

A server MAY let some places go before others: its owner decides for whom
(an account, a console, once or always), and may let an account decide a few
times by itself, which `passes` counts.

It MAY likewise let some places go after the others, for an account that another
server uses for example (§ 19). They are places without priority, and the line
tells them nothing more than their `position`.

`PUT <base>/v1/queue/pass`, without a body, uses one pass for the place of the
calling device → `200` with the document of § 25.2, whose `priority` is `true`.

- It MUST answer `200` and use nothing when the place has priority already,
  [L-25.4-1] so that a request sent twice costs one pass; `409` `conflict` when
  the device has no place or its turn has come, or when no pass is left.
  [L-25.4-2]
- A server SHOULD give a pass back when the device leaves before its turn.
  [L-25.4-3]
- Places with priority MUST NOT stop the others: while one without it waits, a
  part of the turns, a quarter at least, goes to those without. [L-25.4-4]
- A server MUST NOT tell a caller that another one has priority. [L-25.4-5] The
  others see a `position` and a `wait` that may grow.

### 25.5 What a client does

- A client that sends `Lantern-Queue: ?1` MUST NOT take `queued` for a failure,
  nor count it among its tries, nor give up by itself because the wait is long.
  [L-25.5-1] It shows the download as waiting, with its place and the time when
  it has them, and lets its user cancel it.
- Until `retry` seconds have passed, or the event `turn` came, it MUST NOT ask
  this server again for the bytes of a file, on any connection; [L-25.5-2] then
  it asks once for all that waits. [L-25.5-3] A client that has to read
  something else goes on: only files wait.
- When its turn comes, the download SHOULD begin, or go on from where it
  stopped, by itself. [L-25.5-4]
- A client MUST read as absent a member that is not of its form, and a `queue`
  without a `state` that it knows. [L-25.5-5] A `503` `queued` without a `queue`
  it can read is a wait like another, of `Retry-After` seconds, 60 without it;
  without `keep`, twice as long as `retry`.
- It SHOULD give its place back when it no longer needs it: the download was
  cancelled, or came from elsewhere. [L-25.5-6]
- While it waits, a client MAY take the file elsewhere: from the sources of its
  grant (§ 19.7), or from another server that lists the same `sha256` (§ 22.6),
  where it may have a place too. It MUST NOT pair again, or use another account
  or address, to have a second place in one line. [L-25.5-7]
- It MUST NOT use a pass unless its user asked for it, for this wait.
  [L-25.5-8]

Advice in Annex B.24. Test vectors: `vectors/queue.json`.

## 26. A server's companions (feature `companions`, scope `library`)

A person may run several servers: one at home, one in a holiday house, one in a
data centre. When the one a console knows stops, another can only take over if
the console was paired with it before. A **companion** is another server that a
server names to its devices, with an invitation for each device that asks: its
user says yes once, types nothing, and the console knows both from then on.

It is for the servers of one person, or of people who run theirs together: each
is chosen, one by one. This text has no directory of servers and no way to look
for one. A server MUST name a companion only when its own owner added it, and
with the agreement of the companion's. [L-26-1] It MUST NOT name one that it only
heard of, from another server, from discovery or from a device. [L-26-2]

Nothing else passes from one to the other here. A companion has its own library,
accounts, tokens and rules; how two servers agree on accounts, or copy files, is
their own business. A server that reads the library of another one is its client,
paired as any device is (§ 5.2), and needs nothing of this section.

`features.companions` is above 0 for a token bound to a device key (§ 5.4), of
an active account that holds the scope `library`, when the server has a companion
to name to it. To an anonymous caller, a bearer-only token or a static library's
reader (§ 21) it is 0, and a server MUST NOT tell them that it has any.
[L-26-3]

### 26.1 The list

`GET <base>/v1/companions` → every companion of the calling account, 16 at most, in the order
its server advises:

```json
{"schema": 1, "items": [
  {"uid": "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f", "name": "Holiday house",
   "urls": ["https://holidays.example.org", "https://192.168.8.20:8443"],
   "spki": "4a5fd3e0c1b28796a5f4e3d2c1b0a9f8e7d6c5b4a39281706f5e4d3c2b1a0918"}]}
```

- `uid`: the companion's own (§ 4.2). `name`: what to call it, for people.
- `urls`: 1 to 4 origins where it answers, in the order to try them: `https`, a host, a port
  if need be, and nothing after. Its handshake is at `/.well-known/lantern` there.
- `spki`, optional: the SHA-256 of its key (§ 5.3), always when no CA vouches for
  its certificate.

The rules of the list:

- A server MUST list each `uid` once, never its own, [L-26.1-1] and only the companions
  where the account has a place. [L-26.1-2]
- It MUST give the `uid` and the key that the companion itself showed, over a connection
  it checked. [L-26.1-3]
- The list MUST hold no code, token or other secret, nor say whether the
  device, or anyone, paired there. [L-26.1-4]
- It SHOULD name an address of a private network only to a caller on a private
  network: elsewhere the same address is another machine's. [L-26.1-5]
- When a companion moves, a server SHOULD give its new address once it checked
  that the same `uid` and the same key answer there. [L-26.1-6]

### 26.2 The invitation

`POST <base>/v1/companions/{uid}/invitation`, without a body, asks for an
invitation (§ 5.5) of that companion, for the calling device → `201`:

```json
{"schema": 1, "uid": "0b8e4c12-7a3d-4f65-9e21-5c7d8a9b0e3f", "code": "R7WK-3NXD-V9QH-5TMB",
 "scopes": ["library", "saves"], "rating_cap": {"age": 12}, "expires": "2026-12-25T10:30:00Z"}
```

The companion makes it, and the server gets it by means of their own, such as
§ 5.7. What it opens is no more than what the device has already:

- It MUST be for one device, and expire within an hour. [L-26.2-1]
- Its `scopes` MUST be some of those of the calling token, and never `admin`.
  [L-26.2-2]
- When the calling token carries a rating cap (§ 5.6), the invitation MUST carry the same one,
  [L-26.2-3] so that a child's console finds no way around it on the other server.
- A server MUST make one only when a device asks, for that device's own account,
  [L-26.2-4] and give a device 10 in an hour at most: beyond, `429` `slow_down`.
  [L-26.2-5]
- It MUST send the answer with `Cache-Control: no-store`, and keep the code out of
  its logs. [L-26.2-6]
- A `uid` that is not in the caller's list MUST give `404` `not_found`; [L-26.2-7] a
  companion that does not answer, or gives no invitation for now, `503`
  `unavailable` with `Retry-After`. [L-26.2-8]

A token of one server opens nothing on the other, so revoking a device here does not
revoke it there. A server that revokes a device, freezes its account or changes its rating cap
SHOULD have its companions do the same for what was paired through it, or tell
whoever does it that it remains to be done there. [L-26.2-9]

### 26.3 What a client does

- It MUST read as absent an item without a `uid`, a `name` or an address of the form
  above, or with an `spki` that is not one, and keep the others; an address of
  another form is left out alone. [L-26.3-1]
- It offers only a companion whose `uid` it does not know yet, and MUST NOT offer one named by a
  server that it knows itself only as a companion: [L-26.3-2] friends of friends are
  not the user's choice.
- It MUST ask its user before it asks for an invitation, with the companion's name,
  its host, and the name of the server that names it. [L-26.3-3] After a no, it SHOULD NOT
  ask again by itself for that `uid`. [L-26.3-4]
- Before it sends the code, it MUST check that the connection is to the key of `spki` or, without one,
  that its CA store vouches for the certificate, and that the handshake there has the
  `uid` named. [L-26.3-5] When one of them differs, it MUST stop there and say so, without a
  way to go on anyway. [L-26.3-6]
- It then pairs as § 5.5 says, with a new key (§ 5.4), and pins the key of `spki`
  as it does that of an invitation's link (§ 5.3).

From then on the companion is a server like the others that its user has, and
§ 22.6 says how a client uses several: each gets its own credentials alone, and
its files are the same when their `sha256` are. Two things more:

- What a user agreed to on one server (telemetry, § 5.10; messages seen, § 5.9;
  sync, § 20; what a console accepts, § 23) MUST NOT be taken as agreed on its companion.
  [L-26.3-7]
- A companion that leaves the list stays on the device: the client MUST NOT
  remove a server, nor what came from it, because another one no longer names it.
  [L-26.3-8]

**A server that moved.** A client that no longer reaches a server may find in the list
of its companions another address for the same `uid`. It MUST send nothing of that server's (a token,
a signature, a grant) to the new address before it checked there the `uid` and the key that it pinned
for it. [L-26.3-9] When it pinned none, it MUST ask its user first, showing the
new host. [L-26.3-10]

Advice in Annex B.25. Test vectors: `vectors/companions.json`.

## 27. When the server is away (feature `offline`)

A grant (§ 19.3) lives for minutes, and only the server makes one: when the
server stops, or the internet does, a mirror in the next room holds the game
and may not give it. With this family a server signs in advance, for a device
that is paired with it, a **permit**: what this device may read, for some days.
A mirror or a peer that holds a file, a **holder** here, serves it on that
permit while the server does not answer.

It is a fallback. While the server answers, a client goes by it and by its
grants, as without this section. It opens nothing new: a permit names only
files that its device could have read from its server the day before. What it
costs is said in § 27.7: a right that is withdrawn while a holder is cut off
from the server lasts, there, until the permit ends.

A server offers `offline` only with the family `peers`, whose key signs all of
this, and with accounts. `features.offline` MUST be 0 for a caller without a
token, or whose token no key binds (§ 5.4). [L-27-1] A server's owner can turn
the family off, and a static library (§ 21) has none. The handshake (§ 4.2)
says, to a caller that has it:

```json
"offline": {"lifetime": 604800, "peers": true}
```

`lifetime`: for how many seconds a permit is good, 3600 to 2592000 (30 days);
7 days is a good default. `peers`: whether the server's owner lets consoles
give files on a permit (§ 27.5), `false` when it is absent; mirrors do in any
case.

### 27.1 A permit

`GET <base>/v1/offline`, with the scope `library`, from a device whose token is
bound to a key →

```json
{"schema": 1,
 "permit": "eyJhY2NvdW50IjoiYV83UW0y…Iq9k",
 "expires": "2026-11-06T09:30:00Z",
 "files": {"url": "<base>/v1/offline/files/91c2e07a…", "count": 5120},
 "mirrors": [{"url": "https://north.example.org/lantern", "spki": "4a5fd3e0…"}]}
```

- `permit`: `<payload>.<signature>`, as a grant is written (§ 19.3) and signed by
  the same key, `peers.key`. The payload is the UTF-8 bytes of the JSON object
  `{"account":"<id>","count":<files>,"exp":<Unix seconds>,"iat":<Unix seconds>,"key":"<base64 of 32 bytes>","purpose":"lantern-permit-1","root":"<hex>","uid":"<server's uid>"}`,
  with these keys in this order and no space.
- `iat` and `exp`: when it was made, and when it ends, which `expires` repeats
  for people. `key`: the public key of the device (§ 5.4). `uid`: the server's
  (§ 4.2). `count` and `root`: the list of files (§ 27.2).
- `account`: 8 to 64 characters of base64url, the same for the devices of one
  account, so that a console can give to its own account alone. It says
  nothing else.
- `mirrors`, optional: at most 8 mirrors that take permits, in the order to try
  them. `url` is the mirror's base: a file is at
  `<url>/v1/blobs/sha256/{hex}`. `spki` is that of § 19.7.

The rules of the server:

- It MUST list in a permit only the files that it would serve the device at that
  moment: of its scopes and platform (§ 4.3), within its rating cap (§ 5.6).
  [L-27.1-1]
- It MUST bind the permit to the key of the calling device, [L-27.1-2] and answer
  `403` `forbidden` to a device without one.
- `exp` MUST be `offline.lifetime` seconds after `iat` at most. [L-27.1-3]
- `account` MUST be drawn at random or made with a secret of the server, [L-27.1-4]
  and MUST NOT be the account's name or an id that another document of this text
  shows. [L-27.1-7]
- It MUST name as a mirror only one that asks for a grant or a permit, by an
  `https` address, with nothing in it that names the caller. [L-27.1-5] That
  mirror may be another server of the same owner, such as a companion (§ 26), which takes these permits as
  any mirror does (§ 27.4). § 19.7 says when to name a private address
  (`L-19.7-4`).

The answer is of the moment and of one device: a server MUST send it with
`Cache-Control: no-store`. [L-27.1-6]

### 27.2 The list of files

`GET <base>/v1/offline/files/{root}`, with the same scope → the list that a permit
stands for:

```json
{"schema": 1, "files": ["0a41…", "3a7bd3e2…", "f0c7…"]}
```

`files` holds the SHA-256 of each file, an app's (§ 6.1) or a homebrew's package
(§ 8.2), each once, in ascending order; 100,000 at most. A permit does not carry
it: it carries `root`, the root of a Merkle tree over the list, built as RFC 9162
§ 2.1.1 builds its own, with SHA-256. The leaves are the files in their order.

- The hash of a leaf is the SHA-256 of a byte `00` and the 32 bytes of the
  file's SHA-256.
- The hash of a node is the SHA-256 of a byte `01`, the hash on its left and the
  hash on its right.
- A tree of n leaves, n above 1, has on its left the tree of the first k, k the
  largest power of two below n, and on its right the tree of the others.
- The root of an empty list is the SHA-256 of nothing.

`count` is the number of leaves. The device can then prove that a file is in the
list by a few hashes, without showing the others: 13 of them, 416 bytes, for
5,000 files.

- A server MUST answer with the list whose root is `{root}` when it is the one a
  permit made now for this device would have, and `404` otherwise. [L-27.2-1]
  The list only changes with the library: a client that has the one of `root`
  need not read it again.
- A client MUST check that the list has the permit's `count` and `root` before
  it keeps it, [L-27.2-2] and asks for a new permit, once, when the list answers
  `404` or differs: the library changed between the two.

### 27.3 What was withdrawn

A permit cannot be called back. The server says instead which ones no longer
count, in a list that each holder reads at each visit.

`GET <base>/v1/offline/withdrawn`, with the scope `library` →

```json
{"schema": 1, "purpose": "lantern-withdrawn-1", "uid": "6f1c2a8e-…",
 "iat": 1793345400,
 "keys": [["Zp3pS0eHqf…", 1793345100]],
 "files": [["5f0e9c1d…", 1793340000]],
 "signature": "<base64 of 64 bytes>"}
```

- `keys`: devices, each by its key's thumbprint (the `keyid` of § 5.4) and a time.
  A permit of that key whose `iat` is that time or before opens nothing.
- `files`: files, each by its SHA-256 and a time. A permit whose `iat` is that
  time or before does not open that file.
- Each list is sorted by its first value, which it holds once, and has 50,000
  entries at most. `iat`: when the list last changed, in Unix seconds.
- `signature`: the Ed25519 signature, by the key `peers.key`, of the document
  without `signature`, in canonical JSON (§ 2.3).

The rules of the server:

- It MUST add a device to `keys`, before it answers another request of this
  section, when the device is revoked, its account is frozen or deleted, or a file
  that one of its permits lists is now refused to it: hidden, above its cap, taken
  out of the library. [L-27.3-1] It MAY use `files` instead for a file that it no
  longer serves to anyone.
- It MUST keep an entry until each permit that the entry ends has expired,
  [L-27.3-2] through a restart too, and MAY then drop it.
- A permit that it makes for a device after it withdrew others MUST have a later
  `iat` than the times given there for that key and for the files it lists.
  [L-27.3-3]
- `iat` MUST grow each time the document changes. [L-27.3-4]

A file that is away for a moment, on a disk that was unplugged, need not be
withdrawn. `files` tells whoever reads it which files left a library, by their
SHA-256 alone; `keys` tells nothing of whose device it was.

### 27.4 Asking a holder

A holder has the route of a peer (§ 19.4), `GET <holder base>/v1/blobs/sha256/{hex}`,
and answers it for a permit as for a grant. The request carries four things and
no `Lantern-Grant`:

```http
GET /lantern/v1/blobs/sha256/3a7bd3e2… HTTP/1.1
Host: north.example.org
Lantern-Permit: eyJhY2NvdW50IjoiYV83UW0y…Iq9k
Lantern-Proof: 1203;path=:<base64 of the hashes>:
Lantern-Holder: 4a5fd3e0…
Signature-Input: lantern=("@method" "@target-uri" "lantern-permit" "lantern-proof" "lantern-holder");created=1793345400;nonce="tQ0Vb3Yt7sXx2c1mZ8kq4A";keyid="Zp3pS0eHqf…";alg="ed25519"
Signature: lantern=:<base64 of the 64 bytes>:
```

- `Lantern-Permit`: the permit.
- `Lantern-Proof`: an Item of RFC 9651, the place of the file in the list, from 0,
  as an Integer. Its parameter `path`, a Byte Sequence, is the audit path of
  RFC 9162 § 2.1.3: the hashes that lead from the leaf to the root, 32 bytes each,
  the nearest to the leaf first. With one file in the list, it is empty.
- `Lantern-Holder`: whom the request is for: the fingerprint of the certificate
  that the holder shows on this connection (§ 5.3), 64 lower-case hex digits, or
  `none` over plain HTTP on loopback.
- The signature is that of § 5.4, by the device's key, with these five components
  in this order, the same parameters and the same label.

A holder checks a proof as RFC 9162 § 2.1.3.2 says. From the place `f`, the
permit's `count` less one `s`, and the hash of the leaf `r`, it takes each hash
`p` of the path:

1. when `s` is 0, the proof is wrong;
2. when `f` is odd or equal to `s`, `r` becomes the node of `p` and `r`, then,
   while `f` is even and not 0, `f` and `s` are halved; otherwise `r` becomes the
   node of `r` and `p`;
3. `f` and `s` are halved, rounded down.

At the end, `s` is 0 and `r` is the `root` of the permit. A place that is not
below `count` is wrong at once.

**What a holder does.** Before it serves a file on a permit, a holder:

- MUST check that the permit is of the form above, 1 KiB at most, and verifies by
  the `peers.key` of the server whose `uid` it names, its own server, whose
  handshake it read over a connection it authenticated; [L-27.4-1]
- MUST check that `exp` is not past, by the later of its own clock and the last
  time that this server gave it: the `Date` of an answer, or the `iat` of a
  statement that verified; [L-27.4-2]
- MUST check the signature as § 5.4 says, its `keyid` that of the permit's `key`,
  its `created` within 300 seconds of the time of the holder's own `Date`, its
  nonce not seen for 600 seconds; [L-27.4-3]
- MUST check that the proof leads from the file of the path to the `root` of the
  permit; [L-27.4-4]
- MUST check that `Lantern-Holder` is the fingerprint of its own certificate;
  [L-27.4-11] a mirror whose certificate another program holds, or changes, MAY
  check instead that the host of `@target-uri` is its own name. A holder that
  takes a request thus cannot have a second one serve it, whatever `Host` it sends;
- MUST have asked its server for what was withdrawn (§ 27.3) within the last 60
  seconds, and go by the answer. [L-27.4-5] When the server does not answer within
  10 seconds, or answers `5xx`, the holder goes by the last list it has, and asks
  again a minute later at the earliest. When the server refuses it (`401`, `403`,
  `404`), or when it never had a list, it serves nothing on a permit.

So a permit withdrawn is worth nothing at a holder that reaches the server, within
a minute; and one that a client uses because its own line is cut still works at a
holder whose line is not.

- A holder MUST check the signature of a list of what was withdrawn, and its `uid`,
  and keep the one it has when the other's `iat` is older. [L-27.4-6]
- It MUST keep the last list, the key of its server and the last time the server
  gave through a restart. [L-27.4-7] A mirror that starts during a power cut would
  otherwise serve nobody, or serve whom it should not.
- It MUST answer `403` `forbidden` when one of these checks fails, whether it holds
  the file or not, [L-27.4-8] without `WWW-Authenticate`; and `404` `not_found`,
  once they all passed, for a file it does not hold. Who may not read a file thus
  never learns that it is there.
- It serves the file as § 6.6 says, over HTTPS only: it MUST NOT take a permit over
  plain HTTP, but on loopback, for tests. [L-27.4-9] The other rules of a peer
  (§ 19.4) and of a mirror (§ 19.7) hold: whole files, limits, no redirect.

A holder that installed a package and kept what surrounds its contents can put the
same bytes together again: it holds the file when each chunk of the file's index
(§ 22.1) comes out with its SHA-256. It MUST check so each chunk it makes before it
sends any of it. [L-27.4-10]

**The index, from anyone.** A holder MAY also serve a file's chunk index, at
`<holder base>/v1/chunks/sha256/{hex}`, `{hex}` the SHA-256 of the file, on the same
permit and the same proof, or on the file's grant; `404` when it has none. The
client has the size and the SHA-256 of the index in the app or the package that it
kept, and checks it as § 22.3 asks (`L-22.3-1`): whoever gives it is not believed.

### 27.5 Consoles nearby

A peer (§ 19.4) is a holder too, when its server lets it (`offline.peers`) and its
user does. § 19.6 has a client ask its user about a peer it does not know, which a
download that goes on by itself cannot do. The server thus signs, in advance, a
**card** for each console that shares: the word of the server that this certificate
is one of its devices'.

`PUT <base>/v1/offline/card`, with the scope `library`, from the console that shares:

```json
{"schema": 1, "peer": "0d9b7c52-…", "spki": "77ab01c4…"}
```

→ `200` with `{"schema": 1, "card": "<payload>.<signature>", "expires": "…"}`. `peer`
is the peer's own `uid` (§ 19.5) and `spki` the fingerprint of its certificate
(§ 5.3). The card is written and signed as a permit is, its payload being
`{"exp":<Unix seconds>,"iat":<Unix seconds>,"peer":"<peer's uid>","purpose":"lantern-card-1","spki":"<hex>","uid":"<server's uid>"}`.

- A server MUST answer `403` `forbidden` when `offline.peers` is not `true`,
  [L-27.5-1] and `409` `conflict` when a card that is still good names this `peer`
  for another device. [L-27.5-2] The `exp` of a card is bounded as a permit's.
- `DELETE <base>/v1/offline/card` tells the server that the console shares no more,
  and MUST answer `204`, with or without a card. [L-27.5-3]
- A server MUST NOT tell another device who shares. [L-27.5-4]

A peer gives its card itself, to whoever connects:
`GET <peer base>/v1/offline/cards/{uid}`, `{uid}` that of the server →
`{"schema": 1, "card": "…"}`, or `404`. It names nobody. Its discovery reply (§ 19.5)
does not change, and says neither which files it holds nor that it has a card.

- A peer MUST ask its user before it serves on permits, [L-27.5-5] and SHOULD let
  them choose between the devices of their own account, by `account`, and all those
  of the server; the former when they said nothing more. [L-27.5-6] It takes its own
  account's value from its own permit, and answers `403` to the others.
- It MUST stop serving on permits once its server says that `offline.peers` is not
  `true`, or refuses it a card. [L-27.5-9]
- It SHOULD keep its card, its `uid` and its certificate through a restart, with what
  every holder keeps (§ 27.4). [L-27.5-10] The card names the other two: a console
  that loses one of them during a power cut is vouched for by nobody, and no client
  sends it a permit until its server is back.
- A client that looks for a peer to send a permit MUST take only one that speaks
  HTTPS and whose card, read over the connection it then uses, verifies by its
  server's `peers.key`, names that server and the peer's `uid`, is not past its
  `exp`, and has the `spki` of the certificate that this connection shows.
  [L-27.5-7] It is then **vouched for**: the client asks its user nothing, keeps no
  pin and changes none (§ 19.6).
- Without such a card, a client MUST NOT send a permit to a peer, nor ask its user
  to accept it. [L-27.5-8]

### 27.6 What a client does

**While the server answers**, a client that means to go on without it asks for a
permit once a day at most, and when the `root` changed, reads the list. It keeps,
for each server and each profile of the console:

- the permit, its list, and the mirrors that came with it;
- `peers.key` and the `uid` of the server, read over the connection it trusts;
- the catalogue, with each file's `size`, `sha256` and `chunks` (§ 22.1).

**When it does not**, the client goes to the mirrors in their order, then to the
peers of its network that are vouched for.

- A client MUST ask its server first, and use a permit only when the server cannot
  be reached, gives nothing for 10 seconds, or answers `5xx` other than `queued`
  (§ 25). [L-27.6-1] It goes back to the server as soon as it answers.
- When the server answers `401`, or `403` `account_frozen`, a client MUST erase the
  permit and its list. [L-27.6-2] It erases them too when its user signs out or
  removes the server.
- It MUST check the connection to a mirror before it sends the permit, as for a
  grant (`L-19.7-6`), follow no redirect, and send nothing else of its user, its
  device or its server than the headers of § 27.4 (`L-19.7-7`). [L-27.6-3]
- It MUST check the size and the SHA-256 of what it is given, or each chunk of it,
  against the document that its server gave it, as always (§ 19.1, § 22.5),
  [L-27.6-4] and MUST NOT take a file, a version or a size from the word of a
  holder. [L-27.6-7]
- It MUST sign the fingerprint of the certificate that this very connection shows,
  [L-27.6-8] never one that a document or a reply of discovery gave; a client that
  cannot see the certificate, in a browser, signs the `spki` of the mirror (§ 27.1),
  or `none`.
- After a `403` whose `Date` is more than 300 seconds from the time it signed with,
  it SHOULD sign once more with the holder's time, as § 5.4 does: without the
  internet, a console's clock drifts, and nobody sets it right. [L-27.6-5] After
  another `403` it goes on with the next holder.
- It MUST NOT show a file as available because a permit lists it: it may be that
  nobody nearby holds it. [L-27.6-6]

What needs the server waits for it: pairing, a game added since, saves, messages,
requests.

### 27.7 What is lost while the server is away

This is the price of the family, which a server SHOULD tell its owner where they set
`lifetime`: [L-27.7-1]

| Withdrawn | At a holder that reaches the server | At one that does not |
|---|---|---|
| Before the holder's last visit | refused | refused |
| After it: a device revoked or stolen, an account frozen | refused within a minute | served what it could already read, until its permit ends |
| After it: a lower rating cap, a game hidden or removed | refused within a minute | the same |

- `lifetime` is the longest that a withdrawn right can last. A shorter one closes it
  sooner, and covers shorter failures.
- A holder whose clock is late takes a permit for as much longer, counted from the
  last time that its server gave it; never for less than the permit says.
- Whoever holds the device and its key reads what its permit lists. Copied without
  the key, a permit opens nothing.
- A holder may keep what it is asked, as a mirror may (§ 19.7). It learns more by a
  permit than by a grant: that the same device, and the same account, asked for this
  file and that one, though not whose they are, and never the rest of the list.
- None of this takes a game back that was downloaded.

Advice in Annex B.26. Test vectors: `vectors/offline.json`.

## 28. One account's devices together (feature `groups`, scope `groups`)

Several devices of one account may act as one: a household's consoles that
share a day's play time, for example. Each keeps the others told of what it
knows. This family is the letterbox between them: a device leaves documents
for the others and takes theirs. The server keeps the latest of each, sealed
by a key it never has, and reads none. It is another way to the same end as a
home's broker, and an app may use both at once.

A **group** is what one account's devices keep here for one homebrew, named
by its id (§ 8.1). The server need not have the homebrew in its library. It
knows no member list: which devices an app counts together is what the
documents say, and what its user confirmed on them.

It is a service (§ 5.12): off until its owner turns it on, then optional or
proposed, never required.

| Route | What |
|---|---|
| `POST <base>/v1/groups/{homebrew}` | One exchange: sends what changed, takes what the others sent. |
| `DELETE <base>/v1/groups/{homebrew}/devices/current` | Erases what the calling device keeps there → `204`, even when there was nothing. |
| `DELETE <base>/v1/groups/{homebrew}` | Erases what every device of the account keeps there → `204`. |

- A server MUST keep this family at 0 until its owner has turned it on.
  [L-28-1] It is above 0 for a token of an active account that holds the
  scope `groups`, bound to a device key (§ 5.4). A server MUST NOT offer it
  to a bearer-only token, nor without the family `encrypted_saves`, whose
  save key the documents are sealed from. [L-28-2]
- A client MUST NOT send anything there before an act of its user, for that
  server (`L-5.12-3`). [L-28-3] Where it asks, it MUST say what the server
  learns: which devices take part, when each passes, so the hours at which
  someone plays, and how large what they leave is. [L-28-4]
- **Closed to new ones.** With `limits.groups_new` at `false`, a server MUST
  answer `403` `forbidden` to a document from a device that keeps none for
  that homebrew, and go on with the others. [L-28-5] Absent, it is `true`.
- The family's routes take no platform: a group may span several.

**The exchange.**

```http
POST /api/lantern/v1/groups/org.example.frostline
```

```json
{"schema": 1, "since": "g_81",
 "documents": [{"name": "presence", "seq": 1799000120, "sealed": "TFROR1JQMDEL…"}]}
```

answers `200`:

```json
{"schema": 1, "since": "g_84",
 "devices": [
   {"device_id": "d_4kP9", "current": true,
    "documents": [{"name": "presence", "seq": 1799000120}]},
   {"device_id": "d_9xQ2", "current": false, "seen": "2026-12-22T19:30:00Z",
    "documents": [{"name": "presence", "seq": 1799000101, "sealed": "TFROR1JQMDEL…"}]}]}
```

- `documents`, in the request, holds 0 to 16 of them; each replaces the one
  the server keeps for this device, homebrew and `name`. `name` is
  `[a-z][a-z0-9_]{0,31}`; `seq`, an integer from 1 to 2^53−1; `sealed`, the
  base64 of the sealed bytes (below).
- `since` is what an earlier answer gave; a client leaves it out to read
  everything. A server that no longer knows it gives everything, and no
  error.
- `devices` lists the calling device first, `current` `true`, even when it
  keeps nothing, then every other device of the account that keeps something
  for this homebrew, whether or not anything changed. `documents`, for the
  calling device, names what the server keeps of it, with each `seq` and no
  `sealed`; for another, those stored since `since`, whole. `seen`, when it
  last passed, to the minute, is the server's word: it proves nothing.

The server's rules:

- It MUST keep, for each account, homebrew, device and name, the last
  document it took, as sent, and no earlier one. [L-28-6]
- A document whose `seq` is not above the kept one's MUST be ignored, not
  refused: a request sent again after a lost answer changes nothing. [L-28-7]
- It MUST list the caller's account's devices, and no other account's,
  administrators included: they have no route here. [L-28-8]
- It MUST answer `400` `bad_request` to a document whose `sealed` is shorter
  than 56 bytes or does not begin with `LTNGRP01`, or to a name, a `seq` or a
  member of another form, and keep nothing of the request. [L-28-9] It MUST
  answer `413` `too_large` to a sealed document above 16,384 bytes, to one
  that would give a device more than 16 names for one homebrew, or more than
  8 homebrews. [L-28-10]
- It SHOULD take one exchange every 10 seconds from a device before it
  answers `429`. [L-28-11]
- It MUST erase what a device keeps when the device signs out or its access
  is revoked, what an account keeps when the account is deleted, and all of
  it when its owner turns the family off. [L-28-12] It MUST NOT erase a
  document for its age before 30 days without a pass of its device.
  [L-28-13]
- It keeps a suspended device's documents (§ 5.11) and gives it `403`, as
  everywhere. None of this is in the account's activity (§ 5.8), and no event
  tells of it.

**The group key.** The documents are sealed with a key made from the save key
of § 9.4, which the user carries from one device to the other by its recovery
phrase: the **group key** is 32 bytes of HKDF-SHA-256 (RFC 5869), empty salt,
info `lantern-group-e2e-1 wrap ` followed by the homebrew's id, in ASCII (the
info ends with a space, then the id). The key id is § 9.4's. An app whose
exchange is made by another process than the one its user sees, such as a
background one, gives that process the group key and the key id alone.

- A client MUST NOT send the group key to any server or peer, [L-28-14] nor
  give the save key or its phrase to a process that only exchanges. [L-28-15]

**A sealed document, `lantern-group-e2e-1`.**

| Bytes | What |
|---|---|
| 0–7 | `LTNGRP01`, in ASCII |
| 8–15 | the key id's 8 bytes |
| 16–39 | the nonce: 24 random bytes |
| 40– | the plaintext sealed by the group key with XChaCha20-Poly1305 (§ 9.4), then its 16-byte tag |

The additional data is bytes 0–39, then, in ASCII, the homebrew's id, the
sending device's `device_id`, the `name` and the `seq` in decimal, each but
the last followed by a line feed. A server can thus not give a document for
another device's, another name's, another homebrew's or another turn's.

The plaintext is a JSON object:

```json
{"schema": 1, "member": "5a0c3e11", "doc": {"schema": 1, "…": "…"}}
```

- `member` is the app's own name for the device, 1 to 32 of `[0-9a-z_-]`, the
  same whatever channel carries its documents. It is sealed: the server never
  reads it.
- `doc` is the app's document, with its own `schema`, or `null` when the app
  has withdrawn it. What a name holds is the app's own.
- The document named `presence` is this text's: in place of `doc`, it has
  `every`, the seconds until the sender's next exchange, 30 to 900.

The rules:

- A client MUST make a new nonce, from a secure random source, each time it
  seals. [L-28-16] It MUST NOT put a password, a PIN, a token or a key in a
  document. [L-28-17]
- A client MUST drop a document that does not open, or whose key id is not
  its key's, and take nothing of it. [L-28-18] For another key id, it SHOULD
  ask its user for the recovery phrase of the device that sent it. [L-28-19]
- It MUST read `schema` as § 3.2 says: a newer plaintext or `doc` is as
  absent, without an error, and it never writes over one. [L-28-20] It skips
  a name it does not know.

**Turns, and what a server could replay.** A server cannot make or change a
document, but it can keep one back, or give an old one again.

- A device's `seq` for a name MUST be above every one it sent for that name,
  and no less than its clock's Unix time in seconds. [L-28-21] So a device
  that lost its record starts above what it sent before. One whose own entry
  shows a higher `seq` than it knows sends above that one.
- A client MUST keep, for each member and name, the highest `seq` it has
  taken, across restarts, and take nothing below it. [L-28-22] It forgets
  them when its user removes that member.
- A client MUST send a new `presence` at each exchange, [L-28-23] and judge
  whether a member is there only by its `presence`. A member is **away**
  until its `presence` has taken a higher `seq` than one an earlier exchange
  of the reader gave, since the reader last started, and away again once none
  higher has come for three times its `every`, and 180 seconds at least, by
  the reader's own clock. [L-28-24] What a first exchange gives says nothing:
  it may be of any age, a console switched off hours ago or an old copy given
  again. `seen` and the answer of the server say nothing of it either.
- A client MUST send again, with a higher `seq`, a document of its own that
  an answer does not list at the `seq` it last sent: a server may have lost
  or erased it. [L-28-40]
- An app MUST NOT let an away member be worth more to the user than one that
  is there: what it cannot know it counts on the safe side. [L-28-25]

**Who a member is.** Whoever holds the save key and an access to the account
can seal a document and call itself anything.

- A client MUST apply nothing of a member its user has not confirmed, but what
  asks for that confirmation; [L-28-26] it takes no document that bears its
  own `member`. [L-28-27]
- The `device_id` under which a client first takes a confirmed member's
  document is that member's. It MUST NOT take that member's from another
  until its user confirms the member again. [L-28-28] It SHOULD then say that
  the device changed. [L-28-39]
- A member missing from `devices` has sent nothing: a client MUST NOT remove
  a member for it, nor erase what it knows. [L-28-29]

Taking a device out of the app's group stops the others from counting it, not
from reading: it still holds the save key. Revoking its access on the server
(§ 5) does both, for what comes after.

**Two channels.** An app that also exchanges these documents another way, such
as through a home's broker, has one view of each member.

- A client MUST count each member once, by `member`, and never add what two
  channels say of it. [L-28-30] It takes the newer of two copies by what the
  document itself says, never by the channel; of a count that only grows
  within a period, such as the minutes played in a day, it MUST keep the
  largest it has taken for that period. [L-28-31] A member is away only when
  it is away on every channel. [L-28-32]

**When the server does not answer, or says no.** Not reaching the server and
being told to stop are two things.

- The server **withdraws** the service from a device with `403` `forbidden`
  or `account_frozen`, `401` `unauthorized`, or a handshake, taken with that
  token, that has `features.groups` at 0; but not with the `403` of
  `limits.groups_new`, for a device that never took part. A client then MUST
  stop applying what it knows from this channel alone, and say so. [L-28-33]
- Anything else (no network, a failed TLS connection, `429`, `5xx`, a
  maintenance, `401` `signature_expired` or another signature code) is the
  server out of reach: a client MUST NOT take it as a withdrawal. [L-28-34]
  Its members become away, as above.

**What a client does.**

- While what it shares is in use, such as a game in front, it SHOULD exchange
  every 60 seconds; otherwise every 300 seconds; and at once when the use
  starts and when the device wakes. [L-28-35] It SHOULD NOT exchange more
  often than every 30 seconds otherwise. [L-28-36]
- It MUST NOT turn a network on for an exchange. [L-28-37]
- It MUST let its user turn the service off (`L-5.12-4`), behind whatever
  guards what it changes, and then erase what the device keeps there, or say
  that it could not. [L-28-38]

**What the server still sees.** The account, which devices take part, which
homebrew, when each passes and how often, so when someone is playing, the key
id, the names and sizes of the documents. Not what they hold: no minutes, no
limit, no name of a person or of a game. It may keep a document back or give
an old one: the rules above bound what that changes to what a lost link does.

Test vectors: `vectors/groups.json`.

## Annex A — Platform profiles

A profile says, for one platform, what the core leaves open. It gives:

- the form of `title_id` and `app_id`, with a regular expression;
- the app `type`s, and how `version_code` is derived;
- the package `format`s;
- for cheats: the file format, the form of `build_id` and where the client
  puts a set;
- for saves: the kinds, the slots where a title has several, and what the
  archive holds, at which root;
- for homebrew: the package formats and where a single file goes, the
  `system_id` where there is one, the architectures (`arch`, § 8.2) when
  there are several, the roots a client may write to without asking, those
  that need the user's consent, the areas for a port's `data_root`
  (§ 8.6), and the keys of `requires.min`.

Paths are written as § 8.2 says; the profile says how they map to the
device. The Switch's profile is complete. Those of the 3DS, the Vita, the
PS4, Android and Linux are drafts, **to be reviewed by someone who knows
the platform**: what is marked "(to check)" is not settled. The
browser's, `web`, gives it nothing to install (Annex A.7). The other
platforms are open: no profile yet (Annex A.8).

### A.1 Nintendo Switch (`switch`)

- **Ids.** `title_id`: the base game's id, 16 upper-case hex digits
  (`^[0-9A-F]{16}$`), its lowest 13 bits zero. `app_id`: the package's own
  id, of the same form: the `title_id` for the base, the `title_id` plus
  `800` (hex) for its update, and an add-on's own id above it. A Switch 2
  Edition (below) is the one exception.
- **Switch 2 Editions.** An edition is a first-Switch game with its upgrade
  pack, and stays that game: its `title_id` is the first Switch game's
  (`0100…`). With the pack active, the program runs under an id of its own:
  that game's, its first byte `01` changed to `04`, plus the index of the
  pack's add-on. A package that holds it gives that id, such as
  `04004D300C5AE001` for the game `01004D300C5AE000`.
  - An id of this form starts with `04` and its lowest 13 bits are between 1
    and `7FF` (hex). A server MUST give an app whose `app_id` has this form
    the `title_id` found by changing the first byte to `01` and setting the
    lowest 13 bits to zero. [L-A.1-6] Such an app is a `base` game, `04` in
    place of `01` alone (13 bits zero) not being of this form: a game made
    for Switch 2 has such an id, and it is its `title_id`.
  - The game's updates and add-ons keep the ids they have on the first Switch;
    the pack itself, when it is a package of its own, is one of its add-ons.
  - `schema` stays 1 and `title_id` keeps its form: a client of an earlier
    draft lists such an app as any other. The schema of an app is wider, for a
    `base` app's `app_id` only: a server of an earlier draft refuses one. Test
    vectors: `vectors/switch-ids.json`.
- **Types**: `base`, `update`, `dlc`. An update is a package of its own.
- **Versions.** `version_code`: the integer title version, as the system
  reads it (`196608` for `v196608`); `version_name`: the display version of
  the game's control data (`1.3.0`).
- **Formats**: `nsp`, `nsz`, `xci`, `xcz`, `nup`. The extensions of the
  compressed packages (`nsz`, `xcz`) that most installers cannot read are not
  formats of their own: an app says them with `requires` (below), so that
  the installable formats stay these four. `nup` is the fifth, a package that
  is placed, not installed (below).
- **System version** (`min_system`, § 6.1). The numbers are the system's
  own, `18.1.0`. A package states the oldest system it runs on in the
  `RequiredSystemVersion` of its content meta (`cnmt.xml`), a 32-bit
  integer: the major version in bits 26 to 31, the minor in bits 20 to 25,
  the micro in bits 16 to 19, and a release step in the low 16 bits that is
  not part of the version (`1209008128` is `18.1.0`; a number below 65536, such as `0`, asks nothing).
  A server that reads it gives `exact: true`. When it can only read the
  generation of the key that the package's ticket names, it may give the
  first system that knows that generation, with `exact: false`. A client
  reads the device's version from the system, and shows it in the same form.
- **Consoles** (`consoles`, § 6.1, § 8.2): `switch1`, the first Switch, every
  model of it, and `switch2`, Nintendo Switch 2. The ids and the formats are
  the same on both.
  - An app states it in the header of its content meta (`cnmt`), whose byte
    0xD is the platform since system 17.0.0: at 1, the server gives
    `["switch2"]`. At 0, it gives nothing: an older package leaves 0 there
    too, and a Switch 2 runs most of the first one's games, so that
    `["switch1"]` would warn for nothing.
  - An `.nro` or an `.ovl` states it in a record after its `MOD0` header,
    whose offset is the little-endian word at 0x04 of the file. 0x1C bytes
    after `MOD0` come records of 12 bytes: those of libnx (`LNY0`, `LNY1`,
    `LNY2`), then, in a program made with libounce, `OUN0` and a
    little-endian word: 1 gives `["switch1"]`, 2 `["switch2"]`. All of it is
    in the first 4 KiB. A program without the record, or with another
    number, states nothing: libnx writes none, nor did the first versions of
    libounce.
  - A Switch 2 program never runs on a `switch1`: a client may refuse it
    there. A `switch1` homebrew on a `switch2` is not known to fail: a client
    warns, and leaves the choice.
- **Telemetry** (§ 5.10). `model` is `switch` (the first model and its later
  revision alike), `switch-lite`, `switch-oled` or `switch-2`; a reader shows
  one it does not know as it is. `custom.name` is `atmosphere`. `version` is the
  firmware's, `23.0.1`, without what a modified system adds to its text. In
  `transfers`, `bars` is what the system gives, 0 to 3; `wired` is the dock's
  port or a network adapter; `internal` is the console's own memory, `card` the
  microSD card.
- **Digests of the contents** (§ 22.5). A content (`.nca`) is checked by its
  SHA-256, once decompressed when the package holds it as NCZ: the content
  meta gives it for each content it lists, and the content meta's own begins with
  the 32 hex digits of its file name. A `nup`, which is placed, is always checked
  whole (`L-A.1-3`).
- **`requires` tokens** (§ 6.1). A package may be stored in a way the
  console reads only with help; the tokens say what it takes:

  | Token | The device must provide |
  |---|---|
  | `fs-compression` | The package is stored with the firmware's own compression layer (a plain `nsp` whose program is compressed that way, signed outside the platform maker's tools): firmware 12.0.0 or later. The update is usually merged into the package (`includes`), and the platform's official updates must not be installed over it. |
  | `sigpatch` | A system that runs packages whose signatures were not made by the platform maker's tools, that is, with its signature checks patched. |
  | `ncz-sparse` | An `nsz` or `xcz` that holds NCZ files with counter offsets, for a base stored sparse. |
  | `ncz-lz4` | An `nsz` or `xcz` that holds NCZ files which keep the platform's LZ4 blocks decompressed. |
  | `sd-launcher` | A launcher that the user put on the console and that runs packages from the SD card: the package is placed there, never installed. A client cannot check it: the user says it has one, in its settings. |

  A client that does not know a token does not install the app (§ 6.1). A
  plain package, and a standard `nsz` or `xcz`, have no `requires`.
- **Placed packages (`nup`).** A `nup` is one file that holds a game, with
  the updates and add-ons merged in it, for a launcher to run from the SD
  card. Its ids are those of the game it holds, and one `title_id` serves a
  game made for both consoles. The
  console's installer never sees it, and a client that does not know the
  format ignores it already (`L-6.1-3`). A server MUST give every app of
  format `nup` the token `sd-launcher`. [L-A.1-1] Where the same game is also
  offered as an `nsp`, Annex B.15 then prefers the `nsp`, which has fewer
  `requires`. The server gives `includes` (§ 6.1) the base, updates and add-ons
  the file holds, so that a client does not offer the platform's update over
  it. A `nup` that holds an update alone is an app of type `update`.
- **Placing a `nup`.** A client that offers a `nup` places it and never
  installs it: it keeps its own list of the packages it placed and gives it as
  installed to `/v1/apps/missing` (§ 6.3), without reading the console, and
  removing a game removes its files, never the launcher's saves. It MUST:
  - write the file only as `/Games/<name> [<app_id>][v<version_code>].nup`,
    `<name>` being the title with `/`, `\`, `:`, `"`, `*`, `?`, `<`, `>`, `|`
    and control characters taken out (those that § 8.2 and the FAT file
    systems forbid), the spaces and dots at its ends trimmed, and cut so that
    the whole name stays under 255 bytes (`game` when nothing is left), and
    never elsewhere without the user's consent (`L-8.3-4`); [L-A.1-2]
  - write to a temporary file of the same card, named with the suffix
    `.part`, check the SHA-256 of the whole file, and only then rename it,
    so that an interrupted download leaves nothing that a launcher takes for a
    complete package; [L-A.1-3]
  - on a card in FAT32, which holds no file of 4 GiB or more, write parts
    of 4 294 967 295 bytes at most, in order, in the form that the user's
    launcher reads, since none is read by all: either files named
    `….nup.001`, `….nup.002` and so on, in the same folder, or a folder named
    `….nup` that holds `00`, `01` and so on, that folder then taking the
    `.part` suffix (`L-A.1-3`); the `sha256` stays that of the whole file,
    checked as the parts are written; [L-A.1-4]
  - replace the file of an older `version_code` of the same `app_id` only
    once the new one is complete and checked; [L-A.1-5]
- **Placing a package for a launcher.** A client that cannot install packages
  on the device it runs on (a console whose system gives it no installer) MAY
  instead place one of the first Switch's games for a launcher that the user
  put on the console, which runs it from the SD card. Which launcher, and
  whether it needs anything else, is the user's business: the client installs
  nothing and changes nothing in the package. It MUST place in this way only
  an app of format `nsp`, `nsz`, `xci` or `xcz` with no `requires` (nothing
  says a launcher reads such a package), whose `app_id` begins with `01` and
  whose `consoles`, when given, lists `switch1`. [L-A.1-7] It keeps its own
  list of what it placed, as for a `nup`: it gives it as installed to
  `/v1/apps/missing` (§ 6.3), with the formats it places among `formats`, and
  removing a game removes the files it wrote, never the saves or anything the
  launcher made.

  Such a client MUST:
  - write there only once its user chose, or accepted, the folder the
    launcher reads, and directly in that folder, not in subfolders, which some
    launchers do not read (a folder of parts aside); [L-A.1-8]
  - name the file `<name> [<app_id>][v<version_code>].<format>`, `<name>`
    being the title of the base game, for its updates and add-ons too, so that
    a launcher finds them together, cleaned as a `nup`'s (`L-A.1-2`) and cut
    so that no name written, its `.part` suffix included, is over 255 bytes
    (`game` when nothing is left); [L-A.1-9]
  - write to a temporary file of the same card, named with the suffix
    `.part`, check the SHA-256 of the whole file, and only then rename it;
    [L-A.1-10]
  - on a card in FAT32, write a package of more than 4 294 967 295 bytes in
    parts, in either form of `L-A.1-4`, the one the launcher reads: files
    named `<name>….<format>.001`, `.002` and so on, or a folder of that name
    holding `00`, `01` and so on; until the SHA-256 of the whole file is
    checked, what is written keeps the suffix `.part` (each file of the first
    form, the folder of the second); [L-A.1-11]
  - replace what it placed for an older `version_code` of the same `app_id`
    only once the new one is complete and checked. [L-A.1-12]

  A client that knows that no launcher on the console reads a package's format
  SHOULD say so before the download. [L-A.1-13] Test vectors:
  `vectors/launcher-placement.json`.
- **Paths**: `/` is the SD card's root.
- **Cheats.** Atmosphère's text format. `build_id`: upper-case hex, 1 to 64
  digits; Atmosphère names its files with the first 16, those of the main
  executable's build id. The client writes a set to
  `/atmosphere/contents/<title_id>/cheats/<build_id>.txt`, never to
  `toggles.txt`, the file where Atmosphère keeps which cheats are on.
- **Saves.** Kinds `account` (a user's save; `profile` is the user's
  nickname), `device`, `bcat`, `cache`, and `other` for the rest
  (temporary, StreamPlay and system saves). No slots. The zip holds the
  save filesystem's files as they are in it, at the root of the archive.
- **Homebrew.** Formats `nro` (a single file, at `/switch/<id>/<id>.nro`:
  the homebrew menu takes a folder's `.nro` of the folder's name, or its
  only one), `ovl` (an overlay, a single file in `/switch/.overlays/`, under its own file name, which some loaders expect) and
  `zip`; an archive puts at most one `.nro` in a folder, or one of the
  folder's name. No `system_id`. One architecture, so no `arch`.
  Roots without consent: `/switch/<id>/` and `/config/<id>/` (a
  convention of homebrew, not a rule of the system). Roots that need
  consent: `/atmosphere/`, which holds sysmodules
  (`/atmosphere/contents/<program id>/`, with `exefs.nsp`,
  `flags/boot2.flag` and `toolbox.json`), LayeredFS files and
  `exefs_patches`; and `/switch/.overlays/`, which holds overlays (`.ovl`
  files, which need nx-ovlloader: `requires.homebrew`). Nothing else.
  Areas for a port's `data_root`: `/switch/` and `/config/`.
  `requires.min` keys: `firmware` (the system version, `18.0.0`) and
  `atmosphere` (`1.7.0`).
- **Reading an `.nro`.** A server reads its name and author from the control
  data (NACP) in its asset section; from system 21.0.0, its block of titles
  may be compressed with Deflate (`TitlesDataFormat` 1). The NACP's version
  is text only: `build` comes from the author's `homebrew.json`, never from
  the NACP.

### A.2 New Nintendo 3DS (`3ds`), draft

To be reviewed by someone who knows the platform.

- **Ids.** `title_id`: 16 upper-case hex digits, the game's id, which
  begins with `00040000` (a demo's with `00040002`):
  `^0004000[02][0-9A-F]{8}$`. `app_id`: the package's own id, the
  `title_id` for the game; an update's begins with `0004000E`, an
  add-on's with `0004008C`, with the same last 8 digits as the game's
  (`^0004(0000|0002|000E|008C)[0-9A-F]{8}$`).
- **Types**: `base`, `update`, `dlc`. An update is a package of its own.
- **Versions.** `version_code`: the 16-bit title version of the title
  metadata; `version_name`: its top 6 bits, next 6 bits and low 4 bits,
  as major, minor and micro (`2069` is `2.1.5`).
- **Formats**: `cia` only. Cartridge dumps (`3ds`, `cci`) are never
  installed.
- **Paths**: `/` is the SD card's root.
- **Cheats.** Gateshark codes in Luma3DS's text format, one file per game,
  at `/cheats/<title_id>.txt`. No `build_id`. Rosalina prefers
  `/luma/titles/<title_id>/cheats.txt`: when that file exists, the client
  warns the user that it, not the new set, is the one in use.
- **Saves.** The game's save data as `device` (the 3DS has a single
  user); its extra data as `other`, in an archive of its own, its `slot`
  the extra data's id (to check). What the zip holds and at which root
  (to check).
- **Homebrew.** Formats `3dsx` (a single file, at `/3ds/<id>/<id>.3dsx`)
  and `zip`; a `cia` is installed by the system as a title, which installs
  it without asking: the client always asks the user first, and its
  `system_id` is the title id. A server MAY read a `3dsx`'s name and author
  from its SMDH, which has no version: `build` comes from the author.
  One architecture, so no `arch`. Roots without consent: `/3ds/<id>/`.
  Roots that need consent: `/luma/` (plugins, titles' patches,
  sysmodules), `/boot.firm`, `/boot.3dsx` and `/gm9/`. Areas for a port's
  `data_root`: `/3ds/`. `requires.min` keys: `firmware` (the system
  version without its region, `11.17.0`) and `luma`.

### A.3 PlayStation Vita (`vita`), draft

To be reviewed by someone who knows the platform.

- **Ids.** `title_id`: nine upper-case letters and digits
  (`^[A-Z0-9]{9}$`); a game's is four letters and five digits
  (`PCSE00000`). `app_id`: the `title_id` for the game and its update; an
  add-on's content id
  (`^[A-Z]{2}[0-9]{4}-[A-Z0-9]{9}_[0-9]{2}-[A-Z0-9]{16}$`).
- **Types**: `base` (`CATEGORY` `gd` in its `param.sfo`), `update` (`gp`),
  `dlc` (`ac`).
- **Versions.** `version_code`: `APP_VER` `XX.YY` as `XX`×100+`YY`
  (`01.03` gives `103`); `version_name`: `APP_VER`.
- **Formats**: `vpk`, and `pkg` only with its licence.
- **Paths**: `/ux0/`, `/ur0/` and `/uma0/` are the storages `ux0:`, `ur0:`
  and `uma0:`.
- **Cheats.** VitaCheat's `.psv` files, at
  `/ux0/vitacheat/db/<title_id>.psv`; no `build_id` (to check: VitaCheat is
  closed source).
- **Saves.** The game's save data as `device`; the zip holds the decrypted
  folder `ux0:user/00/savedata/<title_id>/`, with its `sce_sys/`, at the
  root of the archive.
- **Homebrew.** Format `vpk`, unpacked and promoted by the client, which
  asks the user first: no `path`, and the app lands in
  `ux0:app/<title_id>/`. `system_id`: that title id. One architecture, so
  no `arch`. Roots without consent: `/ux0/data/<id>/`. Roots that need
  consent: `/ux0/tai/`, `/ur0/tai/` and the plugins' `config.txt` in them
  (to check: which of them takes precedence). Areas for a port's
  `data_root`: `/ux0/data/`.

### A.4 PlayStation 4 (`ps4`), draft

To be reviewed by someone who knows the platform.

- **Ids.** `title_id`: four upper-case letters and five digits
  (`^[A-Z]{4}[0-9]{5}$`, `CUSA00000`). `app_id`: the `title_id` for the
  game and its update; an add-on's content id
  (`^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_[0-9]{2}-[A-Z0-9]{16}$`).
- **Types**: `base`, `update`, `dlc`.
- **Versions.** `version_code`: `APP_VER` `XX.YY` as `XX`×100+`YY`;
  `version_name`: `APP_VER`.
- **Formats**: `pkg`.
- **Paths**: `/` is the system's root as homebrew see it; `/data/` is
  `/user/data/`.
- **Cheats.** GoldHEN's formats, `json`, `shn` and `mc4`, at
  `/data/GoldHEN/cheats/<format>/<title_id>_<build_id>.<format>`, one format
  per title and version. `build_id`: the game's `APP_VER` (`01.03`), with
  `_<process>` when a set is for another process than the game's.
- **Saves.** `account`, one backup per save directory, its `slot` the
  directory's name (to check: how they lie on the disk).
- **Homebrew.** Format `pkg`, installed by the system's package service,
  which shows nothing: the client asks the user first (to check). No
  `path`. `system_id`: its title id. One architecture, so no `arch`. Roots
  without consent: `/data/<id>/`. Roots that need consent:
  `/data/GoldHEN/`. Areas for a port's `data_root`: `/data/`.
  `requires.min` keys: `firmware` and `goldhen`.

### A.5 Android (`android`), draft

To be reviewed by someone who knows the platform.

- **Ids.** `title_id`: the app's package name
  (`^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$`); `app_id`: the same.
- **Types**: `base` only: a newer package of the same `app_id` replaces the
  old one, and is the update § 6.3 looks for. The system has no add-ons,
  and this version has no expansion files (OBB).
- **Versions.** `version_code`: the package's `versionCode`;
  `version_name`: its `versionName`.
- **Formats**: `apk`, and `apks` (split packages, installed in one session).
- **Cheats**: none.
- **Saves**: no profile (an app's data is its own).
- **Homebrew.** Formats `apk` and `apks`, installed by the system's
  installer: no `path`. The installer asks the user, unless the client is
  the app's installer of record and the conditions of `setRequireUserAction`
  hold. `system_id`: the package name. `signer_sha256` (§ 8.2): the
  SHA-256 of the signing certificate, which an update must share. `arch`,
  from Android's ABIs: `arm64-v8a` is `aarch64`, `armeabi-v7a` is
  `armhf`, `x86` is `x86` and `x86_64` is `x86_64`; a package without
  `arch` holds every ABI it needs. Areas for a
  port's `data_root`: a folder the user picks for it (to check).
  `requires.min` keys: `sdk` (the lowest API level, `26`). Android 14 and
  15 refuse a package whose `targetSdkVersion` is below 23 and 24.

### A.6 Linux (`linux`), draft

To be reviewed by someone who knows the platform.

One platform for every Linux system, a computer or a handheld, whatever its
distribution: what differs between them (architecture, C library,
graphics, memory, screen) is said by `arch` (§ 8.2) and `requires`
(§ 8.7), not by a platform name.

- **Ids.** Linux has no id of its own for installed software: no
  `system_id`. This version serves homebrew only: a server MAY serve apps
  under the core's rules, as on an open platform (§ 4.3), and a client
  installs none of them.
- **Paths.** `/` is the folder the client chose for homebrew, and showed
  the user: on a handheld, its ports folder as PortMaster uses it (to
  check: it differs between distributions, such as `/roms/ports/`); on a
  computer, `$XDG_DATA_HOME` (`~/.local/share/`), so that a homebrew's
  own folder is `$XDG_DATA_HOME/<id>/`. A client writes nothing outside
  that folder.
- **Homebrew.** Format `zip`, an archive with a manifest (§ 8.2); no single
  file. A file is made executable (mode `0755`, else `0644`) when the
  archive's entry for it has its owner's execute bit (the zip's external
  attributes); the client never sets another bit (setuid, setgid, sticky),
  and refuses a package whose archive holds a link at a manifest's path.
  Roots without consent: `/<id>/`. Roots that need consent: the rest of
  `/`, such as a launcher script next to the ports' folders, or a port's
  folder of the name PortMaster gives it; a client refuses a path that
  another installed homebrew's manifest holds. `arch`: `aarch64`, `armhf`,
  `x86`, `x86_64` and `riscv64`. Areas for a port's `data_root`: `/`, the
  client's folder (a port's data folder, such as `/<id>/data/`, lies in
  it). `requires.min` keys: `glibc`, `ram_mb` and `screen`; the graphics
  interfaces go in `requires.gpu` (§ 8.7; to check: how a client learns
  them, such as from EGL and Vulkan's loader).
- **Cheats**: none in this version.
- **Saves**: none in this version (no system saves).
- **PortMaster.** Most ports for Linux handhelds follow
  [PortMaster](https://portmaster.games/)'s packaging: a launcher script in
  the ports folder, the port's files in a folder next to it, and the
  game's data supplied by the user. A Lantern port of that kind keeps that
  layout (the script and the folder need consent, above) and says in
  `requires_data` (§ 8.6) what the user supplies. PortMaster names its
  architectures `aarch64`, `armhf` and `x86_64`, as Lantern does, so a
  port's list carries over as it is (to check).

### A.7 Web (`web`)

A client in a web browser: a page, or an app installed from one, that
reads a library in the browser. It installs nothing: what it downloads, it
hands to its user, to copy to a console's card, say. Its rules follow from
what a browser allows and forbids; a server's side of them is § 2.5.

- **Ids, types, formats, cheats, saves, homebrew**: none in this version.
  A server MUST NOT list an app, a title, a homebrew, a cheat set or a save
  of platform `web`, nor `web` among its handshake's `platforms`: a
  browser has nothing to install. [L-A.7-1] A browser client shows the
  library of another platform, which it names with `?platform=`.
- **Headers.** The browser writes `User-Agent` itself (§ 2, `L-2-5`), and
  `Lantern-Platform` would need a preflight before every read (§ 2.5): a
  browser client names the platform it shows with `?platform=` instead
  (§ 4.3, `L-4.3-5`).
- **Transport.** A browser client MUST be served over HTTPS (or plain HTTP
  from loopback, for testing), and read servers, mirrors and peers over
  HTTPS only, but a server on loopback. [L-A.7-2] A page over HTTPS cannot
  read plain HTTP (mixed content): a mirror or a peer over plain HTTP
  (§ 19) is passed by, and the file taken from the server. So is a source
  with an `spki` (§ 19.7), which a page cannot check, and one that does not
  answer the preflight that `Lantern-Grant` asks for (§ 2.5).
- **No pinning.** A page cannot see the key of the server it reaches, so
  it can neither pin it (§ 5.3) nor show its fingerprint at pairing. A
  browser client MUST reach only a server whose certificate its browser
  accepts by its CA store, never asking its user to accept a certificate
  the browser warns about. [L-A.7-3] A server at home is then
  read by a browser with a certificate of a public CA, for a domain of its
  owner's, or of a CA its user installed on that device; one with a
  self-signed certificate is not for browser clients.
- **Device keys.** A browser client MUST pair with a device key (§ 5.4),
  made by WebCrypto (Ed25519) as not extractable, and keep it, and its
  token, in its own origin's IndexedDB alone: never in a cookie,
  `localStorage`, a URL, or anywhere a script reads a key's bytes.
  [L-A.7-4] It sends its token in `Authorization` alone, signed (§ 5.4).
- **Events.** `EventSource` sends no `Authorization`: a browser client
  reads the stream (§ 18.1) with `fetch`, or polls long (§ 18.3).
- **Static libraries.** A web host such as GitHub Pages answers no
  preflight. A browser client MUST read a static library with requests a
  browser sends without one: `GET` or `HEAD`, with no header but those the
  browser sets itself, `Accept`, `Accept-Language` and a single `Range`.
  [L-A.7-5] The host sends `Access-Control-Allow-Origin: *` (§ 21.3).
- **Downloads.** A browser client MUST check what it downloads (its size
  and SHA-256, § 6.6; each chunk, § 22.3) before it hands it to its user,
  and hand over nothing that fails. [L-A.7-6]

### A.8 Open platforms

Open: no profile yet. `ios`, `windows` and `macos`, and Atlas's store names
(`steam`, `gog`, `xbox`), have none; § 4.3 says what a server and a client
do on them.

## Annex B — Client guidelines

Not normative: advice from what consoles and phones meet in use. A client
that follows it is kinder to its users and to the servers it reads.

### B.1 Timeouts

- Connect: 10 seconds, 3 on the LAN; the TLS handshake within the same
  time.
- A JSON request: 30 seconds without a byte, 60 in all.
- A file: no limit in all, but 60 seconds without a byte, then resume
  (B.4).
- Polling a pairing: as `interval` says, until `expires`; after a `429`,
  wait as long as its `Retry-After` says, then `interval` again (§ 5.2).

### B.2 Retries

- Retry only what can be retried: `GET`, `HEAD`, `PUT` and `DELETE`; the
  `POST`s that only read (`apps/missing`, `homebrew/updates`); a `PATCH`
  of an upload after a `HEAD` that says where to resume. Never retry
  another `POST` blindly: a request posted twice is two requests.
- Retry after a connection lost, `408`, `429`, `500`, `502`, `503` and
  `504`; never after another `4xx`.
- Back off exponentially with full jitter: before try *n*, wait a random
  time between 0 and min(60, 2^*n*) seconds; give up after 5 tries, and
  say so.
- `Retry-After` is a floor: wait at least that long, whatever the backoff
  says.
- Waiting because the server asks is not a failure: a `429`, or a `503` with
  `Retry-After`, on a file does not count among the 5 tries. Show the download
  as waiting its turn, not as failed, let the user cancel it, and ask again
  when the time is up.
- A maintenance (§ 4.4) is such a wait, for everything at once: see B.21. A line
  (§ 25) is another, for files: see B.24.
- After `401` `signature_expired`, sign again once with the server's
  `Date` (§ 5.4); after any other `401`, ask the user to pair again
  rather than retry.

### B.3 Offline, from the cache

- Keep the last handshake, the pages read, the titles and their images,
  each with its `ETag`; revalidate with `If-None-Match` when online.
- With no server, show the cached library, marked offline with its age;
  what needs the server (a download, a backup) waits and says so.
- A cached document of a newer `schema` is absent, as on the wire (§ 3.2).
- Nothing is installed from the cache without its SHA-256 checked.

### B.4 Downloads that survive sleep

- Write to a partial file, and keep its URL, its `ETag` and the app's
  `sha256` beside it; hash as the bytes arrive, keeping the state of the
  hash, or hash the partial file again on resuming.
- After sleep or a lost connection, resume with `Range: bytes=<have>-` and
  `If-Range: <ETag>`. A `206` goes on; a `200` means the file changed:
  start again. A `404` or `410` means its id expired: read the app again
  and compare its `sha256`.
- On a console, hold a sleep lock while downloading if the system has one,
  and say that a download pauses with the console.
- A save's upload resumes the same way, from `HEAD`'s `Upload-Offset`
  (§ 9.3).
- A file put together from chunks (§ 22.3) resumes by the chunks already
  checked: keep, beside the partial file, which of the index's chunks it
  holds.

### B.5 Several servers

- A file is its SHA-256: two apps of the same `sha256` are the same
  package, whatever server lists them. Show it once, with its servers;
  take it from the fastest (the LAN first), and check it the same way.
- Titles merge by `platform` and `title_id`; homebrew by `platform` and
  `id`, the highest `build` first. A homebrew's pinned key is the id's,
  whatever the server: a server cannot bring another key (§ 8.4).
- A server in maintenance (§ 4.4) is passed by, not removed: what another one
  lists under the same `sha256` comes from there, and only what it alone has
  waits for it.
- Each server keeps its own token, key, pin and rating cap; a cap one
  server sets says nothing of another.
- When a download stops, try the same server again for a short break, then
  another that lists the same `sha256` (§ 22.6), then another package of the same
  version, which is another file and begins again. Leave a server that gives
  nothing for 10 seconds; one that asks to wait less than 30 seconds is worth the
  wait. The user is told of a failure only when none is left.
- Two servers at once are faster only when the server is the slowest link: a
  console on Wi-Fi gains nothing from a second one at home. Begin with one; add the
  second for a large file (100 MB or more) when the download waits for the network,
  and keep it only if the whole goes at least a fifth faster. Give each chunks at
  the rate it sends them, and ask the faster one again for a chunk that holds up the rest.
- In the details of a download, name the servers and what each gave. That stays
  on the device.

### B.6 Errors and fingerprints

- Show an error's `title` and `detail` (§ 12), bounded, without control
  characters, with the server's name; the status and `code` in small, for
  a report; never the raw JSON.
- Show a fingerprint in monospace, in groups of 4, large enough to compare
  across a room. At pairing, the code, the fingerprint and the QR code
  side by side (§ 5.2, § 5.3).
- A changed key is an alarm, not an error: say that the server's key
  changed, show both fingerprints, and pair again only when the user asks.

### B.7 A port's data, before launch

- Check § 8.6's files before each launch; keep their hashes by size and
  time of change, so that a launch needs no new hashing unless a file
  changed.
- Show each missing or unknown file with its `hint`; when a group
  (`one_of`) has several ways, show them all.
- Check again as soon as the user says they copied the files.

### B.8 A cold start's budget

The first start of a client on a server it paired with, before its first
screen, needs at most:

| Request | What |
|---|---|
| 1 | `GET <base>/v1/` (§ 4.2) |
| 2 | The first page of the library, `page_size=50` (§ 6.2), or of homebrew |
| 3 | The titles of the apps on screen, at once (`GET <base>/v1/titles?ids=`, § 7.2) |

that is 3 requests, and 256 KiB of JSON at most as they travel (compressed
when the server compresses, § 2.1). Images come after, lazily, cached by
their content. The conformance suite measures these three requests on a
server and warns when they take more than 256 KiB.

### B.9 Clocks

A console's clock is often wrong. Take the offset to the server's `Date`
from the handshake's response, and sign with it (§ 5.4); show times in the
device's own zone.

### B.10 Events in the background

- **A console's homebrew.** While its user plays, a homebrew in the
  background keeps one stream (§ 18.1) to its server, and shows a small
  notice when a request it made is done, a message arrived or a backup came
  from another console. When the console sleeps the stream dies: on waking, the
  homebrew asks `changes?since=<the last id>&wait=0` once, which gives
  what happened while it slept, then opens its stream again with
  `Last-Event-ID`. A homebrew that cannot keep a socket in the background
  long-polls with a `wait` of a minute or so instead.
- **A home automation integration** (boreale-ha, for Home Assistant). It
  pairs as a device, by a QR code shown in its configuration, with the
  scopes of what it shows: `library` for a sensor of new games, `requests`
  for the state of a household's requests, `admin` to raise a notification
  when a console waits for approval (the event `pairing`, with its code
  and its fingerprint, which the admin compares before approving), and
  `messages` for the count of unread messages and an event at each new one
  (the event `message`, § 18.2: one with an `id`, `from` the `server`), whose
  text it reads from `/v1/messages` only if its user wants it shown. It
  keeps one stream, turns each event into an event of its own, marks the
  server unavailable on `shutdown` and comes back after its `retry`.
- Both keep the last `id` they read, so that nothing is missed across a
  restart, and read the library again only after a `410`.

### B.11 Sharing on the LAN

- Turn sharing on only when the user asks, say what it does ("other
  consoles of this network may download the games this console holds,
  once your server allows them"), and show how many downloads it served.
- Before reading a file from a peer, ask the server for a grant; ask
  peers `HEAD` first, take the file from one, keep reading the file from
  the server when the peer is slower or fails, and check it whole before
  keeping it.
- A save backup never goes through a peer, encrypted or not.

### B.12 Sync and save keys

- Ask for consent once per profile, in plain words: "Keep your wishes on
  Living room shelf, so that your other consoles see them?" and,
  separately, "Also share what this console has installed?".
- Read `GET <base>/v1/sync/{collection}?since=` at start and on each event
  `sync`; write each change as it happens, with its `updated`.
- When a console makes a save key, show its phrase once, ask the user to
  write it down, and offer to show it again later; never put it in a
  screenshot the system takes by itself, where the system lets a homebrew
  say so.

### B.13 Differential updates

- Keep the package of each app and homebrew installed, where the device
  has room, or the last one downloaded: it is the seed of the next update
  (§ 22.3). A console that shares files on the LAN (§ 19.4) holds them
  anyway.
- Cut a seed once per chunker `size` and keep its chunks' list, by the
  seed's SHA-256, rather than cut it again at each update.
- Ask for the chunks to read in a few ranges: join neighbours, and those a
  few kilobytes apart, which costs less than another request.
- Show what an update downloads, and what it saves ("12 MB of 1.4 GB"),
  and check free space against the file's `size`: the file is put
  together beside the old one before it replaces it.

### B.14 Browser clients

- Keep the key and the token in IndexedDB, under the server's `uid`; a
  user who clears the site's data pairs again.
- Read the event stream with `fetch` and a stream reader, or long-poll:
  `EventSource` cannot carry `Authorization` nor a signature.
- Hand a download to the user only once checked (Annex A.7): hash it as it
  arrives (WebCrypto has no streaming SHA-256: a small library does it),
  then offer it to save.
- A page served by the server itself (its own origin) needs no CORS at
  all; one served elsewhere needs the server's owner to allow its origin
  (§ 2.5): say so, with that origin, when a preflight fails.

### B.15 Variants and packages a device cannot use

- Send `formats` and `satisfies` to `/v1/apps/missing` (§ 6.3) with what the
  device really reads and provides, so that the server does not list what
  cannot be installed. For a listing (§ 6.2), keep the whole answer: a user
  who cannot install a game may still want to know it exists.
- Among variants of one `app_id` and `version_code` (§ 6.1), prefer one
  whose `consoles` lists the device's, then one without `consoles`; among
  those, the one with the fewest `requires`, then the smallest `size`: a plain package over
  one that needs a patched system, a smaller file over a larger one.
- Show a package the device cannot install as unavailable, and say what it
  lacks (the format, or the token); never install it to see. A package that
  the client places for a launcher (Annex A.1) is not unavailable.
- A game that arrives with its update inside (`includes`) is up to date as
  far as those versions go: do not offer the official update over it, as it
  would replace what the package merged.

### B.16 Messages

- Read the first page when the screen opens, and at each `message` event;
  follow `next` only as far as the first id already known, since older
  messages do not change, but for `read`, `chosen` and `targets`. Read again from the start when `total` does not add
  up: messages are erased with age.
- Keep a draft with its `client_id`, on the device, until the server
  answers: a send cut by sleep or by the network is then sent again without
  being written twice. A new text is a new `client_id`.
- Count the bytes left as the user types, by `limits.message_size`: a letter
  of many scripts takes two to four.
- Mark as read what was on the screen, not what was downloaded.
- Where the feature is at 0 and the account's `scopes` (§ 5.8) hold
  `messages`, the device was paired before: offer to pair again. Where they
  do not, the server's owner has not given it.
- Say how long messages are kept (`limits.message_days`), and that removing
  one hides it from this account only.
- Offer, server by server: allow or not, the most it may show (list, notice,
  banner, poster), whether an `important` one passes the rest, and one time of day for
  a single banner that gathers what came. Put "Show less from this server" on
  each banner and poster. These choices stay on the device: the server does not
  learn them. Start at the banner.
- Close a poster on the button that goes back, and ignore one that was already
  held when it opened. Mark it as read once it was shown: it does not come again
  on another device.
- Word the buttons in the user's language and with the game's name: "Get Frostline Tales".
  On a console, show a link as a QR code with its host under it.
- Read an image when the message is listed rather than when it is opened, so
  that its reading says less of what was seen; and keep it by its SHA-256.
- An admin app writes the text first, whole: older clients show that alone. "Press
  the button below" says nothing to them.
- `vectors/messages.json` gives, case by case, what to show of a message.

### B.17 An app's own backups

- To let a part be restored alone (§ 9.5), give each part whole entries of
  their own, compress each entry rather than the whole, and put an index
  where it can be found from the header or the end, with each entry's SHA-256.
- Where the server asks what a backup holds, keep it to one box under the
  switch: "Let Living room shelf see what kinds of data it holds: activity,
  settings, profiles. Not their content."
- Say in one screen what goes, where and who can read it: "A copy of your play
  history, encrypted on this console, on Living room shelf. The server cannot
  read it. Without your recovery phrase, nobody can." Then one switch, off.
- The apps of one author may share one save key on a device, where the system
  lets them: one phrase per person, not one per app.
- Encrypt once, in memory or in a file, and keep those bytes until the server
  answers: sent again as they are, they are not a second backup.
- Group the list by `device_id` and show each console's name, the newest first,
  with the date found inside once a backup is open.
- Offer *Save now*, *Restore*, and *Stop and erase from the server*, which
  erases this homebrew's backups one device at a time or all together, and
  says which.
- Where `limits.app_backups_new` is `false`, keep *Restore* and *Erase*, drop
  *Save now*, and say why in one line.
- Where the feature is at 0 and the account's `scopes` (§ 5.8) hold
  `app_backups`, the device was paired before: offer to pair again. Where they
  do not, the server's owner has not turned it on, or not for this account:
  show nothing, or that alone.

### B.18 Asking for telemetry

- Ask on one screen, once the device is paired: "Living room shelf offers", then
  a line for each thing: this console's information (system, games, homebrew,
  time played by week); how fast its downloads from this server go and what
  slows them (Wi-Fi or cable, signal, card); writing to you by it, and by your downloads; the history
  of this console and how long it is kept; counting its games in the lists that
  every user of the server sees (rankings); and, where the server has
  `limits.message_views` (§ 5.9), telling it which of its messages you saw. Under them: "The people who run this
  server see it, with this console's name. Nothing has left yet."
- For rankings, say the number in words. At 5: "A game is only in a list when at
  least 5 accounts play it, have it or downloaded it. Nobody sees who, nor how
  much." At 1 or 2: "Few accounts are enough for a game to be in a list: the
  other users may guess that it is you." When it goes down, show that line
  again, alone. When its user stops: "Your games leave the lists at the next
  count, within a week."
- Three buttons of one size: *Turn all on*, *Choose*, *No thanks*. In *Choose*,
  every line starts at "No", but those the server proposes, which start at
  "Yes" under the words "Proposed by this server", and those it requires, which
  are locked under "Required by this server". Closing the screen is "later":
  show it once more, then leave it in the settings.
- Where the server requires something, show the screen before the code, and
  call the third button what it does: *Refuse and do not connect*. Say under
  the required lines: "This server only accepts consoles that share this.
  Refusing sends nothing." Where the app reads none of a required section, say
  so on its line instead of asking for it.
- Before a required choice is stopped: "This server requires it. Stopping it
  erases what the server has, and this app will no longer use this server."
  When the server requires something more, name it alone, with the date from
  which it holds consoles to it, and offer *Agree*, *Later* and *Disconnect*.
- Ignore a button that was already held when the screen opened.
- Where parental controls protect the app, put the screen behind their PIN.
- When the server adds something, show the screen again with that alone.
- Keep with the agreement what the screen said: the sections and uses known
  then, those accepted, the days of history, the number of accounts of the
  rankings, and the `consent` drawn.
- A document is read back from `GET`, not from what the app would send now:
  the screen "What this server has" shows what it has.
- Where the feature is at 0 and the token's `scopes` (§ 4.2) lack `account`,
  the device may have been paired before its client asked for it: offer to pair
  again. Where they hold it, the server does not offer telemetry: show nothing.
- Offline, keep the stop and send it first at the next connection, and say so:
  "It will be erased when the server is reached."

### B.19 Taking files from mirrors

- With the family `peers`, ask for a file's grant just before its download,
  and again a minute before it expires if the download goes on. With no
  `sources` in the answer, go on with the server: there is nothing to say.
- Read the index first, when the file has one, then the ranges of its chunks;
  8 MiB at a time or more keeps the number of requests low. Two sources at
  once at most.
- Leave a source that gives nothing for 10 seconds, or that stays for 10
  seconds under half the rate it had; try the next one, then the server.
- Measure only for a large file (100 MB or more), with one chunk or 4 MiB from
  each of the first sources, and keep what was learnt of a mirror for the
  other files of the same hour. For a small file, the first source will do.
- Tell the user nothing of a mirror that fails while the file still comes from
  elsewhere; in the details of a download, say where it comes from. When every
  source and the server failed, say what the server answered.
- A mirror whose bytes fail their check is worth a line in the log, with its
  address and the chunk's number, and never the grant.

### B.20 Saying what slows a download

- Measure where the time goes: waiting for bytes, working on them (decrypting,
  decompressing, checking), writing them. A read by ranges hears what the server
  says at each answer; one long answer, only at its start.
- Say something only with enough to go by: 200 MB, a minute, and one cause for
  70 % of the time, as in § 5.10. Otherwise say nothing.
- One cause, one thing to do:

  | What is seen | What to say |
  |---|---|
  | `network`, 0 or 1 bar | The signal is weak: move the console closer to the router. |
  | `network`, a good signal | This is the usual speed over Wi-Fi. A cable may go faster. |
  | `network`, by cable, near 11 MB/s | The adapter or the cable seems limited to 100 Mb/s. |
  | `storage`, to a card | The card writes slowly: install to the console's memory, or try another card. |
  | `processing` | The console is decompressing: nothing to set. |
  | `limited` | Your server limits the speed, until 23:00 when `for` says so; with `on`, for your account or for this console. |
  | `busy` | Many are downloading at the moment. |
  | `cold` | Your server is fetching this game: the next download of it will be faster. |

- Count the time of `for` from when the answer came, and forget a word when a
  later answer has none, or another.
- Keep the cause in the details of the download. Give a notice only when the
  same cause comes back over several downloads, rarely, with a way to stop it.
- Never say what the console cannot know, such as the band of its Wi-Fi.

### B.21 A server in maintenance

- Planned: one quiet line where the server is shown, with its hours in the
  device's own zone, such as "Maintenance tonight, 22:00 to 23:30". A notice at
  most once for each `start`. Before a download that will not end in time, say
  that it will pause.
- Under way: the library kept, marked "In maintenance, back around 23:30", the
  server's `text` under it, and a button to try now. Without an `end`, no hour:
  "Back soon". Past the hour first announced: "It takes longer than planned".
- A download that waits says "Waiting for the end of the maintenance", and
  keeps its place in the queue and its partial file. With `peers` in `open`, or
  with another server that lists the same `sha256`, it goes on from there.
- A backup or a message that could not be sent stays on the device and leaves
  afterwards, if its user still wants it.
- One request when `retry` is over, the handshake, whatever waits. Coming back
  from sleep does not make it sooner. Then the downloads, one after the other as
  usual, and the library's changes (§ 6.4) rather than the whole library.
- When it is over, say so only where the user was waiting for it.
- Compare times with the server's clock (B.9).

### B.22 Games left for a console

- Look once when the app opens, once after a wake, and at each event `pickup`;
  with no stream, with the library's changes. Never a loop of its own.
- Put what was left first on the home screen: "Lea's phone left you Frostline
  Tales", with *Add to the queue* and *No thanks*. Say `seen` when it was on the
  screen, not when it was read from the server.
- Keep the answers that could not be sent, and send them afterwards, in order. A `409`
  or a `404` means that the server moved on: read again, and drop yours.
- A game already installed is `installed` at once, without a question.
- On the sending side: "Living room Switch will find it the next time the app is open there.
  Last seen yesterday, 18:03." After it, show the state in words, and *Withdraw*
  while it is open.
- Name each refusal for what the person can do: turn it on on that console, wait, or
  nothing to do. For `title`, say that the server does not have the game, and no more.

### B.23 A site that links to servers

- Ask for the address once, and accept `shelf.example.org` as typed: add `https://`,
  then show what you kept. Keep several, and let the person choose.
- Open the window of § 24.2 in the click itself, or the browser blocks it. Give up when it is closed
  without a message: the person changed their mind, which is no error.
- Say "On your server, on 24 December" and never "available". Offer to refresh and to
  erase, side by side. Browsers erase such storage by themselves: Safari after seven
  days without a visit.
- A server at home may have a certificate that the browser warns about, or answer on the home network
  only: say so beside the link, and never tell the person to pass a warning.

### B.24 Waiting one's turn

- Say the place and the time together: "4th in line, about 6 minutes". Round the
  time up, to the minute, then to five minutes above twenty. Without a `wait`, say
  the place alone; without a `position`, "Waiting for its turn".
- Between two answers, let the time go down, and stop at "less than a minute". When
  an answer gives more than before, show it without a remark: it is an estimate.
- Say once that nothing is to be done: the download begins by itself, and the
  console may do something else meanwhile. No button to try again, which would
  change nothing.
- Ask with `GET <base>/v1/queue` rather than for the file while several minutes
  remain. With a stream open (§ 18), the event `turn` tells sooner.
- After sleep or a restart, ask at once: the place is kept for `keep` seconds. When
  the place got worse, say that the console was away too long.
- When a turn ended before the file did, say "Paused so that others get their turn",
  with the new place and what is already there.
- Several downloads for one server have one place: show it once, above them.
- With several servers that list the file, ask each `GET <base>/v1/queue` first and
  begin with the one that is `free`. When all are full, wait on the shortest `wait`,
  and look at the others every few minutes. Give the place back once the file comes
  from elsewhere.
- Offer a pass where it helps: `passes` above 0, and more than a few minutes to
  wait. Say how many are left, and ask before using one.

### B.25 A server's companions

- Read the list when the app opens, once a day at most, with `If-None-Match`, and while all goes well: the day
  the server stops is too late.
- Ask in one sentence, with what it is for: "Also add Holiday house (holidays.example.org)? Living room shelf
  names it. Your games go on from there when this one is down." Two buttons, and a place in the settings
  where the companions refused can be found again.
- Ask for the invitation once the user said yes, not before, and use it at once. When it has expired, ask for
  another one, without a new question.
- On the companion, choose the scopes that the client uses, as for any pairing. Telemetry, sync and the rest are
  asked there when they are of use, not all at once.
- When both servers list a game, show it once, and say in the details where it comes from.
- When a server does not answer, try its other addresses, then ask its companions for a new one, once per
  start and once per hour at most.
- When a console is lost, tell its user that it is to be revoked on each server.

### B.26 Going on without the server

- Ask for the permit in the background, at the first visit of the day, and say nothing
  of it. Write the permit, its list and the catalogue together, so that a power cut
  leaves the old three or the new three.
- Say what happens, once and calmly: "Bridge not reachable. Still downloading, from the
  mirror in the living room." Say when what is shown was last brought up to date.
- When nobody nearby has the game, say so, and what would help: open the app on another
  console that has it, and leave it on the screen. A download that waits for the server
  is not a failure.
- Once a minute at most, try the server again; when it answers, finish the chunk that is
  being read, then go on there.
- Take a file from a mirror rather than from a console: it is always on, and a console
  on Wi-Fi sends each byte through the air twice.
- Where sharing is turned on, say what it does: "The consoles of your account can take
  games from this one when the server does not answer", and offer the wider choice under
  it. Stop on a low battery, and while a game runs.
- When the permit ends in less than a day and the server is still away, say until when
  downloads go on.
- On the server, show the owner how long a withdrawn right may last beside the setting,
  and when each mirror last asked for what was withdrawn.

### B.27 While a device pairs

- Show the code, the fingerprint and the QR code still, and never hide them
  behind what moves: an animation says that the console waits, not what to
  type.
- Say the state in words under it: "Waiting for you to enter this code on the
  server's page", then, at `seen`, "Code entered. Approve this console on the
  server's page", then "Connected". A ring or a bar that empties shows the
  time left, with the minutes and seconds beside it; under a minute, say it in
  words too.
- Count the time by a clock that does not jump (the time since start, not the
  date), and take the server's `expires` again at each `202` that has one.
- At the end, stop the animation: "This code expired" or "Refused on the
  server", with one button, *New code*. Ask for no new code without that
  press: a console left on that screen would ask all night.
- Where the platform lets the screen dim, keep it lit while a code is shown.
- Honour the system's setting that reduces motion: the time left is then a
  number alone.
- A server's page shows the same time left for the code it was given, and,
  once approved, whether the console collected its access.

### B.28 Saves between consoles

- Before writing into a console, keep a copy of its save on the card and read
  it back; write nothing where that fails. Leave a mark until the written save
  has been checked file by file against the archive, and offer the copy again
  if the mark is still there at the next start.
- Neither copy nor write a save while its game runs.
- Send nothing when the `content_sha256` is the base's.
- Encrypt what is sent between consoles (§ 9.4), and leave `profile` and
  `note` out: the name is in the sealed block.
- Ask before writing a save of kind `device` on another console than its own,
  saying that it is shared by every profile; never write a `bcat` one there.
- Warn before writing a game known to punish it (an online ban, or a save tied
  to its console), and before writing a save from a newer version of the game
  than the one installed (`L-9.1-2`).
- On a console whose save the client has never seen, show the choice of
  `L-9.6-9` rather than the newest backup alone.

### B.29 Services

- Show a server's services together, on its page: one line each, among those
  the app offers and the server has, saying on, off, proposed by this server
  or required. Each line opens what that service asks and its settings.
- Show no line for a service the server does not offer.
- The same page holds the switches of the other families (§ 5.12), one line for
  each that the app has and the server offers, on until the user says otherwise.
  A line for games appears only where there is a library.
- On a server with no library, the page says what the server does offer. Say
  nothing of the games it does not have.

### B.30 A household's play time

What an app that shares a day's play time between consoles by § 28 needs
beside it:

- Exchange the same documents as over its other channels, so that only the
  transport differs, and merge them by the console's id.
- A setting of play time, changed on any console of the group, is the whole
  group's. A parental code is each console's own, and never leaves it.
- A console that cannot be reached keeps a buffer of play, 15 minutes unless
  the parent sets another: the others set it aside for it, and it plays no
  more than it beyond what it last knew.
- A console from which the service is withdrawn goes back to the day's whole
  limit and says why on screen: a household may then play it more than once
  over, which a buffer would not stop, and would hold a child to an adult's
  setting.

## Annex C — The road to 1.0

Not normative: what this text needs before its version 1.0, when `/v1/`
and `schema` 1 stop changing shape, and where each criterion stands at this
draft, 0.12.

| | Criterion | Where it stands at 0.12 |
|---|---|---|
| 1 | **Two independent servers and two independent clients** reach `Lantern Core` with the conformance suite, each written from this text by people who did not write the other ones, and each pair of them works together: pairing, listing, downloading, what is missing. | Open. One server passes the suite, the reference server of this repository; the libraries of lantern-sdk are written by this text's authors and do not count. The registry on the site lists who passes. |
| 2 | **A core with no open question**: every section from § 2 to § 14, and § 17, without a part marked "to check", and no issue labelled as a question on them left open. | Met. 0.6 settled what the core left open, and 0.7 what browsers ask of it (§ 2.5) and the canonical form of numbers (§ 2.3); their Changes list each point. None of those sections is marked "to check", and the list below holds no question on them. It stays met while no issue labelled as a question on them is open. |
| 3 | **Profiles reviewed for two platforms at least**, by people who know them and are not this text's authors: the Switch's and one other, their ids, formats, paths and roots tried on real devices. | Open. The Switch's profile is complete, not yet reviewed from outside; the drafts (A.2 to A.6) keep their "(to check)". |
| 4 | **An outside review** of what holds keys: signed requests (§ 5.4), encrypted backups (§ 9.4, § 9.5), grants and peers (§ 19), by someone who did not write them. | Open. |
| 5 | **A released, attested text**: each version a release of its files, with their sums and a build provenance attestation (§ 3.6). | Met from 0.6: the release workflow is in place; its tags, `spec-v0.6` and `spec-v0.7`, are the maintainer's to make. |

Then, at 1.0:

- The families beyond the core (§ 7 to § 11, § 18 to § 24) may stay at
  `schema` 1 and still grow after 1.0, by additions only (§ 3.5).
- The drafts' rule (§ 3.5) ends: a change of shape raises a document's
  `schema`, and the older one stays served while clients read it.

**Open questions.** What is still to decide, which the 1.0 gate reads:
criterion 2 holds while the first list is empty.

- On the core (§ 2 to § 14, § 17): none.
- Elsewhere: every "(to check)" of the drafts' profiles (Annex A.2 to
  A.6), which only someone who knows the platform can settle.

Browser clients (§ 2.5, Annex A.7) and updates by their differences (§ 22),
on the list until 0.6, are settled by 0.7.

**Where each part stands.** Not a promise: the state of the text at this draft.

| Part | State at 0.12 |
|---|---|
| § 2 to § 14, and § 17: the core | Settled: no part marked "to check" (criterion 2). |
| § 5.4, § 9.4, § 9.5 and § 19: signed requests, encrypted backups, grants and peers | Settled in this text, and still to be reviewed by someone who did not write them (criterion 4). |
| § 7 to § 11 and § 18 to § 24: the families beyond the core | Settled in their shape; they may still grow by additions after 1.0 (§ 3.5). |
| Annex A: the Switch's profile | Complete. |
| Annex A.2 to A.6: the other drafts' profiles | Drafts, each with its "(to check)" items, to settle by someone who knows the platform. |
| Annex A.7: the browser | Settled by 0.7. |

## Annex D — Reading guide, glossary and checklist

Not normative: help to read this text, without any requirement of its own. Where it and a section differ, the section holds.

### D.1 Where to start

The text is long, and a client or a server does not need all of it. The table says what to read first for the work in hand, then what the work may add.

| You write | Read first | Then, as the work needs |
|---|---|---|
| A client of a static library (a web host, a USB key) | § 2, § 3, § 4.2, § 4.3, § 6.1, § 6.2, § 6.6, § 21; Annex A for the platform | § 7 (titles), § 8 (homebrew), § 22 (updates by their differences) |
| A client of a server with accounts | the same, then § 4.1, § 5, § 12, § 13, § 14 | Annex B; the families it uses, § 7 to § 11 |
| A homebrew installer | § 8, with Annex A's paths and roots | § 8.4 (signatures), § 8.6 (game ports), § 22 |
| Save backups | § 9 | § 9.4 (encryption on the device and its key) |
| An app that tells a server about its console | § 5.8, § 5.10, Annex B.18 | § 5.9 (what the server then writes) |
| An app that keeps its own data on a server | § 9.4, § 9.5, Annex B.17 | § 5.2 (its scope, at pairing) |
| A client that runs in the background (home automation, a console's homebrew while its user plays) | § 18, § 6.4, Annex B.10 | § 20 (sync) |
| A server | § 2 to § 6, § 12 to § 14, § 17 | § 15 and § 16; then each family it offers |
| A mirror or a peer | § 19 | § 6.6 (files and ranges), § 22.4 and § 22.5 (checking a file as it comes) |
| An app or a page that sends a game to a console | § 23, Annex B.22 | § 18 (events), § 5.8 (the devices) |
| A web site that links to servers | § 24, Annex B.23 | Annex A for the ids |
| A library as plain files | § 21 | § 22 (the chunk indexes a static library holds) |

### D.2 Glossary

Each word is the one the text uses; the section after it defines it.

- **Account**: who a token belongs to, with its name, its state (`anonymous`, `active` or `frozen`) and its scopes (§ 4.2, § 5).
- **Activity**: what a server remembers that an account's devices did, for that account to read and erase (§ 5.8).
- **App backup**: what a homebrew keeps of its user on a server, always encrypted on the device (§ 9.5).
- **App**: a game, an update or an add-on of one platform that a library lists: its title id, app id, type, version, size, format, `sha256` and file (§ 6.1).
- **Base**: the path under which a server serves its routes, given as `base` in its handshake (§ 2).
- **Bearer-only token**: a token that no device key binds, so that whoever holds it can use it (§ 5.4).
- **Card**: the word of a server, signed, that a certificate is that of a console that shares, with which a client uses it without asking (§ 27.5).
- **Chunk**: a part of a file, cut by a rule that depends on the bytes alone, so that two versions of a file share the chunks that did not change (§ 22).
- **Companion**: another server that a server names to its own devices, both owners agreeing, with an invitation for each device that asks (§ 26).
- **Console**, in `consoles`: one of the machines that a profile names within a platform, such as `switch1` and `switch2` (§ 6.1, Annex A.1).
- **Feature** (also **family**): a group of routes that a server declares in `features`, with the `schema` it writes, or `0` when it does not offer it to this caller (§ 4.2).
- **Grant**: a short statement, signed by the server, that lets a peer or a source serve one file to a client without asking the server (§ 19.3).
- **Handshake**: the document at `/.well-known/lantern` and at `<base>/v1/` that says what a server is, what it offers and its limits (§ 4.2).
- **Holder**: a mirror or a peer that holds a file and serves it on a permit (§ 27).
- **Homebrew**: a program or a game port with a manifest that says where each of its files goes (§ 8).
- **Index** (of chunks): the document that lists a file's chunks, each by its size and SHA-256 (§ 22.1).
- **Invitation**: a code or a link made by an admin, with which a device pairs without anyone signing in (§ 5.5).
- **Line**: the devices that wait for a server to send them files, each with its place, until its turn (§ 25).
- **Maintenance**: a time, planned or not, during which a server answers `503` and says until when (§ 4.4).
- **Message**: a plain text between an account and the server's administrators, or from them to everyone (§ 5.9).
- **View**: that the whole text of a message was on an account's screen, told to the server only by who agreed to it (§ 5.9).
- **Mirror**: another address that serves the same bytes of a file (§ 19.2).
- **Pace**: what a server says of itself when it is what slows a file: `limited`, `busy` or `cold` (§ 6.7).
- **Pass**: what an account uses to have one place go before the others (§ 25.4).
- **Peer**: a paired console that serves, on its network, the files of its server that it holds (§ 19.4).
- **Permit**: what a server signs in advance for one device, with which its key reads the files it may, for some days, while the server is away (§ 27.1).
- **Pickup**: a game left for a console, which finds it at its next visit and decides (§ 23).
- **Pinning**: keeping the whole SHA-256 of a server's key for its `uid` and refusing any other (§ 5.3).
- **Platform** and **profile**: the platform an app runs on, and the part of Annex A that says what differs for it: ids, formats, paths and roots (§ 4.3).
- **Scope**: what a token lets its device do: `library`, `saves`, `cheats`, `cheats.write`, `requests`, `admin`, `sync.read`, `sync.write`, `account`, `messages`, `app_backups`, `pickups` (§ 4.2).
- **Ranking**: a section whose order comes from what the accounts that agreed to it play, have or download (§ 5.10, § 6.5).
- **Save key**: 32 random bytes that a user's devices hold and no server sees, which opens their encrypted backups; written down, it is the recovery phrase (§ 9.4).
- **Schema**: the integer in every document that says its shape, which a reader that does not know it skips (§ 3.2).
- **Seed**: bytes of an older version that a client holds and takes chunks from to put a newer file together (§ 22.3).
- **Source**: a mirror that asks for a grant, which the server names with it (§ 19.7).
- **Static library**: a library served as files that change only when written again (§ 21).
- **Telemetry**: what a console tells a server about itself, for the server to read, once its user agreed (§ 5.10).
- **Asks**: what a server's owner proposes to every device or requires of it, said in the handshake before any token; a device that refuses what is required does not pair (§ 5.10).
- **Token**: the secret a device holds for a server, which the user can revoke from the server (§ 5.1).
- **`uid`**: the UUID that identifies a server and never changes (§ 4.2).

### D.3 Checklist: what protects whom

A reading aid for § 15 and § 16, from the requirements that carry the weight. Each line names the requirement; the section holds its exact words.

**A client:**

- verifies the certificate or the key it pinned, and speaks plain HTTP only on loopback (`L-2-1`, `L-2-2`);
- shows the key's short fingerprint at pairing, pins the whole SHA-256 and fails on another key (`L-5.3-1`, `L-5.3-3`, `L-5.3-4`);
- signs every request that carries a bound token, and never sends its private key (`L-5.4-3`, `L-5.4-4`);
- signs out by asking the server, then erases its token and key whatever the answer (`L-5.8-8`);
- checks a server's icon before it decodes it, and never shows it as a verification (`L-4.2-15`, `L-4.2-16`);
- checks a download's SHA-256, and for a file put together from chunks, each chunk and then the whole (`L-6.6-5`, `L-22.3-2`);
- installs an app only when it knows its `format` and every `requires` token and can satisfy them, and never an update that an installed app already includes (`L-6.1-3`, `L-6.1-4`, `L-6.1-5`);
- warns before downloading a package whose `min_system` is above the device's system version, and refuses it only when `exact` is true (`L-6.1-8`, `L-6.1-9`);
- says before the download that a package is made for another console, and goes by what the file states (`L-6.1-14`, `L-6.1-15`);
- shows a message as plain text, opens nothing in it by itself and does nothing because of it (`L-5.9-21` to `L-5.9-23`);
- lets a message's button act only when pressed, never downloads on that press alone, and shows a link's whole host (`L-5.9-40`, `L-5.9-41`, `L-5.9-44`);
- decides itself how much a message shows, and never over a game (`L-5.9-29` to `L-5.9-32`);
- says when a message was chosen by telemetry and leads to stopping it, and tells which it showed only once its user agreed (`L-5.9-50`, `L-5.9-54` to `L-5.9-56`);
- places a `nup` under `/Games/`, through a `.part` file, in parts under 4 GiB on FAT32 in the form the launcher reads, and replaces an older version only once the new one is checked (`L-A.1-2` to `L-A.1-5`);
- places a package for a launcher only when it has no `requires`, and only in a folder its user agreed to (`L-A.1-7`, `L-A.1-8`);
- treats a mirror or a peer as untrusted and sends it no credential (`L-19.1-1`, `L-19.1-2`);
- uses a permit only when its server does not answer, sends it only over a connection it checked or to a peer that its server vouches for, and erases it when the server refuses it (`L-27.5-7`, `L-27.5-8`, `L-27.6-1` to `L-27.6-4`);
- sends a grant only to a source whose certificate it checked, follows no redirect from it, and leaves one that lied (`L-19.7-6` to `L-19.7-9`);
- installs a file as it comes only by the server's index, each chunk checked first, then the whole file or each content installed (`L-22.5-1` to `L-22.5-4`);
- takes one file from several servers only when its SHA-256 and size are the same, each chunk checked by one index (`L-22.6-1`, `L-22.6-2`, `L-22.6-4`);
- sends each server its own credentials alone, and never tells one of another (`L-22.6-10` to `L-22.6-12`);
- checks a homebrew's signature and pins its author's key (`L-8.4-2`, `L-8.4-3`);
- never sends the save key to a server or a peer, and refuses a mistyped phrase (`L-9.4-2`, `L-9.4-7`);
- sends an app's backup only to the server its user chose, and shows the phrase before the first (`L-9.5-2`, `L-9.5-12`, `L-9.5-16`);
- asks its user before it syncs anything (`L-20.1-1`);
- sends no telemetry before its user agreed to each part of it, on a screen where refusing is as easy, and asks again for what is added (`L-5.10-6` to `L-5.10-10`);
- says who sees the rankings and how many accounts a game needs, and asks again when that number goes down (`L-5.10-47`, `L-5.10-50`, `L-5.10-58`);
- puts no name, identifier of the hardware, day or hour in it (`L-5.10-18`, `L-5.10-19`);
- tells a server only of the downloads it made from it, in counts and rounded rates (`L-5.10-59` to `L-5.10-62`);
- asks before it takes a game left for it, unless its user chose otherwise on that console, and holds it to every check (`L-23.1-1`, `L-23.1-2`, `L-23.4-2` to `L-23.4-4`);
- adds a server's companion only once its user said yes, checks its key and `uid` before the invitation leaves, and keeps an address of a server that moved to the key it pinned (`L-26.3-3`, `L-26.3-5`, `L-26.3-9`);
- bounds everything it reads (`L-13-1`).

**A server:**

- offers device keys, checks each signature in the order the text gives and keeps the nonces it saw (`L-5.4-1`, `L-5.4-6`, `L-5.4-9`);
- refuses keys of small order, at pairing and in a signature (`L-5.4-12`, `L-8.4-5`);
- lets a pairing code expire within ten minutes, limits attempts, and never approves through the device that pairs (`L-5.2-6`, `L-5.2-8`, `L-5.2-2`);
- refuses an invitation that is unknown, expired, revoked or used up, counts its devices and limits attempts (`L-5.5-1`, `L-5.5-2`, `L-5.5-3`);
- shows an account its own devices and activity alone, and forgets the activity in time (`L-5.8-3`, `L-5.8-12`, `L-5.8-13`);
- gives a conversation to its account and the administrators alone, limits what an account writes, and erases messages in time (`L-5.9-5`, `L-5.9-13`, `L-5.9-19`);
- keeps which messages were seen only for who agreed, and erases it when they stop (`L-5.9-57` to `L-5.9-59`);
- uses telemetry only as its user accepted, erases what they stop at once, and never takes it back from a console asleep (`L-5.10-22`, `L-5.10-28` to `L-5.10-31`);
- counts in a ranking only who agreed to that number of accounts, gives it to accounts alone, and never says who or how many (`L-5.10-49`, `L-5.10-52`, `L-5.10-53`, `L-5.10-55`);
- gives a grant only for a file the caller may read, for fifteen minutes at most (`L-19.3-1`, `L-19.3-2`);
- signs a permit only for files the device may read, bound to its key, for thirty days at most, and says at once what it withdraws (`L-27.1-1` to `L-27.1-3`, `L-27.3-1`, `L-27.3-2`);
- tells a limit placed on an account to that account alone (`L-6.7-3`);
- names as a source only a mirror that holds the file and asks for a grant, and goes on serving the file itself (`L-19.7-2`, `L-19.7-3`);
- keeps an encrypted backup's bytes as sent (`L-9.4-4`, `L-9.5-8`);
- offers apps' backups only once its owner turned them on, and refuses one in clear (`L-9.5-1`, `L-9.5-5`);
- leaves a game for the consoles of the caller's own account alone, and takes a state from that console only (`L-23-2`, `L-23.3-3`);
- changes nothing when a link is opened, tells nothing before a sign-in, and shares its list only on a press, with an origin its owner allows, without a word on what is hidden (`L-24.1-2`, `L-24.1-5`, `L-24.2-1` to `L-24.2-5`);
- names a companion only when both owners agreed, to its paired devices alone, and gives no invitation that opens more than the device has (`L-26-1`, `L-26-3`, `L-26.2-1` to `L-26.2-3`).

**A web site** takes a server's address from the person alone, reads the list only from the window and the origin it opened, and keeps both in the browser (`L-24.3-1`, `L-24.3-4`, `L-24.3-6`).

**A peer** serves only with a grant that verifies, only files it holds whole, and only to the addresses of its own networks (`L-19.4-1`, `L-19.4-2`, `L-19.4-3`); on a link between two devices, over HTTPS alone (`L-19.8-1`).

**A mirror named in `sources`** serves only with a grant that verifies, only files it holds whole, redirects nowhere, and keeps little of who read what (`L-19.7-13`, `L-19.7-14`, `L-19.7-16`, `L-19.7-17`).

**A holder**, a mirror or a peer that takes permits, checks the permit, its end, the signature, the proof and what its server withdrew before each answer, says the same to whoever may not read, and takes none over plain HTTP, nor one made for another holder (`L-27.4-1` to `L-27.4-5`, `L-27.4-8`, `L-27.4-9`, `L-27.4-11`).

## Annex E — References

Not normative: the documents this text relies on, and for what. The requirements are in the sections; where an RFC is named there, its text holds as it is written, for what the section takes from it.

### E.1 Relied on

| Document | Used for |
|---|---|
| RFC 2119, RFC 8174 | The key words (above § 1). |
| RFC 3629 | UTF-8, the encoding of every document (§ 2). |
| RFC 8259, RFC 7493, RFC 8785 | JSON; I-JSON, the profile every document keeps; the canonical form signed texts take (§ 2.3, § 8.4). |
| RFC 3339, RFC 3986, RFC 4648 | Times, URIs, base64 and base64url (§ 2.3). |
| RFC 3927 | IPv4 link-local addresses, those of a link between two devices (§ 19.8). |
| RFC 9110, RFC 9111, RFC 9113 | HTTP's semantics, its caching, and HTTP/2 (§ 2, § 14). |
| RFC 8446, RFC 9325, RFC 8996 | TLS 1.3, how to use TLS 1.2 and 1.3 well, and the retirement of TLS 1.0 and 1.1 (§ 2). |
| RFC 8615 | The well-known URIs `/.well-known/lantern` (§ 4.2), `/.well-known/lantern-title` and `/.well-known/lantern-share` (§ 24). |
| RFC 9114, RFC 6797 | HTTP/3 (§ 2), and `Strict-Transport-Security` (§ 2). |
| RFC 9562 | UUIDs: the form of `uid` (§ 4.2). |
| RFC 8246 | `immutable` in `Cache-Control` (§ 14). |
| RFC 6585 | `429 Too Many Requests` (§ 12). |
| RFC 8288, RFC 8594, RFC 9745 | `Link`, `Sunset` and `Deprecation` (§ 3.4). |
| RFC 7932, RFC 8878 | The Brotli and Zstandard content codings (§ 2.1). |
| RFC 9421, RFC 9530, RFC 9651 | HTTP Message Signatures, `Content-Digest` and `Repr-Digest`, and the Structured Field Values they are written in (§ 5.4, § 6.6). |
| RFC 9457 | `application/problem+json` (§ 12). |
| RFC 9162 | The Merkle tree over a permit's files, and its audit paths (§ 27.2, § 27.4): the construction alone, not Certificate Transparency. |
| RFC 8032, RFC 5869, RFC 8439 | Ed25519, HKDF and ChaCha20-Poly1305 (§ 5.4, § 9.4). |
| RFC 6762, RFC 6763 | Multicast DNS and DNS-SD (§ 4.1). |
| RFC 1918, RFC 6598, RFC 4193 | The private, shared and unique local address ranges of a local network (§ 2.6). |

### E.2 Related work, not relied on

- RFC 9449, OAuth 2.0 Demonstrating Proof of Possession (DPoP), binds a token to a key the client holds, as § 5.4 does. Lantern's binding uses HTTP Message Signatures instead, which also cover the request's body digest, and asks for no authorization server: a library server on a LAN has none.
- RFC 6750 and RFC 8628, bearer tokens and the device authorization grant, are what § 5 starts from: the token is bearer-only until a device binds it to its key, and pairing works as the device flow does.

### E.3 Registered names

None. The well-known URI suffixes `lantern` (§ 4.2), `lantern-title` and `lantern-share` (§ 24) and the `Lantern-*` request and response headers (§ 2, § 8, § 9) are Lantern's own, not entered in any IANA registry, and no registration is requested: a name that another party took would be found out by the handshake (§ 4.2), which every client reads first.

## Changes

- 0.1 (2026-10-30): first draft.
- 0.1 (2026-10-30), from the conformance suite: wrong credentials give 401
  on the handshake too, and so does an unknown token; a family at 0 answers
  404, 401 or 403; `sort` defaults to `name` and `release` is newest first;
  a `page_size` above the limit is lowered to it; codes for 405 and 416.
- 0.1 (2026-10-30): an expired cursor or `since` token gives 410, one
  the server never gave 400 (or 410 if it cannot tell); a 416 carries `Content-Range: bytes */<size>`; a
  failure of the server answers 500 with the code `internal`.
- 0.2 (2026-10-30): a protocol of its own, with nothing kept for the
  protocols in use before it; still `/v1/` and `schema` 1, as a draft.
  - Discovery (§ 4.1): Lantern's own datagrams on UDP 47115, a DNS-SD
    `_lantern._tcp` advertisement, and discovery as a hint only. Ownfoil's
    datagram and port are gone.
  - Authentication (§ 5): bearer tokens only, per device, hashed by the
    server, revocable, possibly expiring; HTTP Basic is gone. Pairing is
    required of a private server, approved on the server's side only, with
    codes of an unambiguous alphabet (40 bits at least) that expire within
    10 minutes and are rate-limited (429 `slow_down`). `pairing` is offered
    to every caller, anonymous included.
  - Transport (§ 2, § 5.3): HTTPS everywhere, plain HTTP on loopback only;
    a self-signed key is pinned at pairing, after the user compared its
    SPKI fingerprint on the console and on the server.
  - Integrity (§ 6.1, § 6.6): `sha256` is required on every app,
    `Repr-Digest` on every file response, and a client always checks a
    download before installing it.
- 0.3 (2026-10-30): every platform Aurore runs on, and four families;
  still `/v1/` and `schema` 1, as a draft. Files become § 6.6, and the
  sections from 7 on are renumbered: errors are § 12.
  - Platforms (§ 4.3, Annex A): a core that knows no platform, and a
    profile per platform. Every app, title, homebrew, save and cheat set
    carries `platform`; the handshake lists `platforms`; a client names its
    own with `Lantern-Platform` (or `?platform=`), and the server answers
    for it alone. Atlas's platform names, and `3ds`, `vita`, `ps4`,
    `android`, `ios`, `windows`, `macos`, `linux` and `web`. Profiles: the
    Switch's complete; the 3DS's, the Vita's, the PS4's, Android's and
    Linux's (one platform for computers and handhelds alike) as drafts;
    the others open, where a client installs nothing.
  - Apps (§ 6.1): `title_id` and `app_id` are opaque strings of the
    profile's form, `type` and `format` come from its lists, and `version`
    and `display_version` become `version_code` and `version_name`. What
    is missing (§ 6.3) needs a platform.
  - Titles (§ 7): `titles` replaces `media`, with developer, genres from a
    fixed list and tags, players on one device and online, age ratings
    per organisation, a localized summary and description, images and an
    external video, and `updated`; many titles in one request, and their
    changes.
  - Homebrew (§ 8): a new family: entries with a stable reverse-DNS id, a
    `kind` and a `build` to compare, packages of one file or a zip with a
    manifest, per architecture where a platform has several, the rules a
    client follows to install and uninstall them, an optional ed25519
    signature whose key is pinned per id, and the updates of what is
    installed; dependencies on other homebrew, and the platform's own id
    of what is installed, which a client never lets two entries share.
    Game ports name their original game, engine and data folder, and the
    files the user supplies from their own copy, which a server never
    serves. Mods are out of scope.
    Shelves come from `kind` and `genres` (the titles' list), with free
    `tags`, and the listing filters by `kind` and `genre`. Requirements
    (§ 8.7) a client checks before it offers a package: `requires.min`
    (`glibc`, `ram_mb`, `screen`, and the profile's keys) and
    `requires.gpu`; one it cannot read gives a warning, one that fails a
    refusal. Architectures add `riscv64`; one a reader does not know is
    never its own.
  - Saves (§ 9): resumable uploads in chunks; `Content-Digest` required on
    a save sent in one request, and checked (422 `digest_mismatch`); a
    save's `kind`, `slot`, `game_version_code`, `profile` and `platform`; the
    handshake's `limits` say the sizes and how many backups are kept.
  - Cheats (§ 10): several sets per build, each with its id, source,
    update time and SHA-256, read by id; writing them needs
    `cheats.write`.
  - Requests (§ 11) carry `platform`.
- 0.4 (2026-10-30): access and the quality of the text; still `/v1/` and
  `schema` 1, as a draft. Every 0.3 route and field stays, with the
  additions below; § 5 becomes "Authentication and access".
  - Requirement ids (§ 3.5): every MUST and SHOULD has its id, `L-<section>-<n>`,
    which the suite's checks name. Rules the 0.3 suite already enforced as
    plain statements are now written as requirements (MUST), without
    changing their meaning; a client sends its token and signatures to the
    server's origin alone (§ 2).
  - Device keys and signed requests (§ 5.4, feature `signatures`): an
    Ed25519 key made at pairing, `key` in the pairing request; requests of a
    bound token signed by RFC 9421 (`@method`, `@target-uri`,
    `authorization`, `content-digest`; `created`, `nonce`, `keyid`, `alg`)
    within a skew of 300 seconds, nonces kept against replay; the poll of a
    keyed pairing signed; new codes `signature_required`,
    `signature_invalid`, `signature_expired`, `signature_replayed` (401) and
    `key_required` (400). Tokens without a key are bearer-only, which a
    server MAY refuse. The handshake adds `auth`, `account.bound` and
    `features.signatures`.
  - Pairing (§ 5.2): `verify_complete`, for a QR code a client draws, the
    code and fingerprint still shown next to it; the token's document adds
    `bound` and `rating_cap`.
  - Invitations (§ 5.5), rating caps (§ 5.6, with a table of ages per
    rating system) and an administration API (§ 5.7, feature and scope
    `admin`): accounts, devices, pairings waiting, invitations; 409 for an
    account that exists, 410 for an invitation that does not.
  - `Accept-Language` (§ 2.2) chooses the language of errors and of the
    handshake's `motd`; a problem and the handshake carry `language`.
  - Compression (§ 2.1): `zstd` or `br`, and `gzip`, recommended on JSON,
    never on files; a note on HTTP/2.
  - `Deprecation` and `Sunset` (§ 3.4); how the text changes (§ 3.5).
  - `atlas` on apps, titles and homebrew (§ 6.1); `installed_size` on apps
    and packages, and a client that decides what fits (§ 6.3); `ratings`
    on homebrew (§ 8.1).
  - `DELETE <base>/v1/requests/{id}` (§ 11).
  - A security fix to Ed25519 verification (§ 8.4, § 5.4): a verifier
    refuses a key or an R of small order and encodings that are not
    canonical, before the equation, which alone accepted a forgery (a key
    and an R of small order, S = 0) for about one message in 8; a server
    refuses a device key of small order at pairing. The reference server and
    the suite's reference client did accept such forgeries until 0.4;
    `vectors/ed25519-refused.json` holds the cases.
  - A server refuses a document beyond the limits without failing (§ 13).
  - A threat model (§ 16); conformance levels, the name and the badge
    (§ 17); test vectors (`vectors/`); client guidelines (Annex B).
- 0.5 (2026-10-30): what happens while nobody asks, files shared on the
  LAN, sync, encrypted backups and static libraries; still `/v1/` and
  `schema` 1, as a draft. Every 0.4 route and field stays, with the
  additions below; four optional families are new, each declared in
  `features`: `events`, `peers`, `sync` and `encrypted_saves`.
  - Events (§ 18): Server-Sent Events at `<base>/v1/events`, whose ids are
    `changes` tokens, so that `Last-Event-ID` resumes where
    `changes?since=` would; events `library`, `request`, `pairing`, `save`,
    `sync` and `shutdown`, each only to the callers that could read what it
    is about; heartbeats, `retry`, a limit of streams per token; long
    polling with `changes?wait=`, whose document gains `events`. The
    handshake's `limits` add `heartbeat`, `event_streams` and `wait`.
  - Mirrors and peers (§ 19): `mirrors` on apps and packages; grants,
    signed by a key of the server's own (`peers` in the handshake), with
    which a paired console shares the files it holds, by their SHA-256, at
    `/v1/blobs/sha256/{hex}`; peers found by discovery (`"peers": true`, a
    reply `lantern` `peer`) or DNS-SD. A client checks what a mirror or a
    peer gives as what its server gives; plain HTTP is allowed for them on
    a private network only (§ 2).
  - Sync (§ 20): wishes and what each console has installed, kept per
    account with the scopes `sync.read` and `sync.write`, only with the
    user's consent; an item merge rule by time, with `If-Match` for a write
    all or nothing (new code `412` `precondition_failed`), and deletion,
    which a console asleep cannot undo (`generation`).
  - Encrypted backups (§ 9.4): `lantern-save-e2e-1`, XChaCha20-Poly1305 in
    chunks of 64 KiB with a file key wrapped by a key derived from the
    user's save key (HKDF-SHA-256); the key carried as a recovery phrase in
    the pairing alphabet, or a QR code; `encryption` on a backup.
  - Static libraries (§ 21): the read routes as files (handshake,
    pages of fixed cursors, titles, homebrew, cheats, files by their
    SHA-256), a handshake with `static`, and what a client computes
    itself; the reference server exports one, and the suite checks one
    (`--static`).
  - Deleting an account (§ 5.7): `DELETE <base>/v1/admin/users/{name}`,
    confirmed by the name, which revokes its devices and erases its data;
    the suite now deletes the account it makes.
  - Discovery (§ 4.1): the reference server advertises itself with DNS-SD,
    with the standard library alone.
  - The schemas check the ids of every profile, the draft ones included,
    in every document that carries them, and a cheat set's `build_id` per
    profile.
  - A threat model for each addition (§ 16), conformance levels `+events`,
    `+peers`, `+sync`, `+encrypted_saves` and `Lantern Static` (§ 17),
    client guidelines B.10 to B.12, and the road to 1.0 (Annex C).
- 0.6 (2026-10-30): the draft that readies the text for 1.0; still `/v1/`
  and `schema` 1, as a draft. Every 0.5 route and field stays, with the
  additions below; four points narrow what a document or a request may be,
  each marked **(narrower)**: no server or client of this text wrote them,
  and the schemas, which keep `schema` 1 (§ 3.5), now refuse them.
  - A core with no open question (Annex C, criterion 2). What § 2 to § 14
    and § 17 left open is settled:
    - JSON is I-JSON (§ 2.3, `L-2.3-1`): no member name twice, no unpaired
      surrogate, no byte order mark; integers between −(2^53 − 1) and
      2^53 − 1, so `size` is no longer "a 64-bit integer" **(narrower)**; a
      request document that is not I-JSON gives `400`.
    - Times are RFC 3339 in UTC with `Z`, no offset **(narrower)**, a
      fraction of 1 to 9 digits read by every reader; dates `YYYY-MM-DD`
      (§ 2.3, `L-2.3-2`, `L-2.3-3`).
    - Hex digests are lower-case everywhere, and a path's SHA-256 of
      another form gives `404` (§ 2.3, `L-2.3-4`).
    - Names are compared and searched by Unicode's canonical caseless
      match, written in NFC; ids, codes and listed values exactly
      (§ 2.3, `L-2.3-5`, `L-2.3-6`): `q` "searches names" (§ 6.2), which
      said neither how nor in what, keeps the apps whose `name` holds it,
      and a manifest's paths "the same when case is ignored" (§ 8.2) are
      compared that way.
    - Nothing is an empty page (`items` `[]`, `next` `null`), never an
      error; an empty file has its SHA-256 and gives `416` to any range
      (§ 2.3, `L-2.3-7`).
    - Routes and queries (§ 2.4): paths exactly as written, a trailing `/`
      another path, no redirect from a server and none followed by a
      client (`L-2.4-1`, `L-2.4-2`); a parameter given twice gives `400`
      **(narrower)** (`L-2.4-3`); an empty value is absent, so that the
      templates this text writes (`?platform=&type=`) work as they are
      (`L-2.4-4`); a parameter a route does not know is ignored
      (`L-2.4-5`); `HEAD` on every `GET` route but a pairing's poll and
      the event stream (`L-2.4-6`); a request document sent as anything but
      `application/json` gives `400` (`L-2.4-7`).
    - Listings (§ 6.2): the order of `name`, `added` and `release` (the
      title's release, newest first, those without one last), ties by `id`
      as bytes; `q` of 256 bytes at most; a `page_size` that is not a
      positive integer gives `400` (`L-6.2-6`); `total` optional, exact when
      given; `limits.page_size` 1 to 1000 (§ 4.2).
    - What is missing (§ 6.3, `L-6.3-2`): `installed` may be empty, `want`
      is one or more of `base`, `update` and `dlc`, anything else `400`
      **(narrower)**; an unknown `app_id` is ignored, one listed twice
      counts by its highest version.
    - Changes (§ 6.4): an app whose file changed is removed, then added
      under its new id.
    - Files (§ 6.6): `If-Range` honoured (`L-6.6-6`), as Annex B.4 relied
      on; several ranges may get the whole file, never
      `multipart/byteranges` (`L-6.6-7`).
    - Titles at once (§ 7.2): an id asked twice is answered once; no id
      gives `400`. Saves (§ 9.1): newest first per title, the order of the
      titles the server's; a backup without `kind` is read as `other`.
    - Platforms (§ 4.3): an id known on several platforms gives `400`
      without a platform, now with its id (`L-4.3-8`); a client's
      `Lantern-Platform` is the SHOULD of § 2 (`L-2-7`), as § 4.3 now says.
    - Pairing and invitations: a code typed is read ignoring case, spaces
      and dashes, on the server's page and in an invitation (`L-5.2-14`,
      `L-5.5-4`); `interval` is 1 to 60 seconds. Discovery: "a few times a
      second" is 10 replies a second to an address at most (`L-4.1-3`).
    - Caching (§ 14): a server that sends an `ETag` answers
      `If-None-Match` with it, weakly compared, or `*`, by `304` with the
      same `ETag`, `Vary` and `Cache-Control` (`L-14-3`), and its tag
      changes with the document a caller would get (`L-14-4`).
    - Errors (§ 12): a parameter twice, a body not I-JSON; the answer to a
      `HEAD` has no body.
    - The schemas' `$id` are their stable addresses,
      `https://lantern.boreale.dev/schemas/v1/<name>.json` (§ 3.2), and
      the times, dates, integers and pairing `interval` above are checked
      by them.
  - Requests (§ 11): their states and transitions as a table, `done` and
    `declined` final (`L-11-3`); an admin declines a request, with a
    `reason` its requester reads, or marks it done, at
    `POST <base>/v1/admin/requests/{id}`, and lists every account's at
    `GET <base>/v1/admin/requests` (`L-11-4`, `L-11-5`); a request gains
    `updated` and `reason`; the event `request` at each transition, to the
    account and to the scope `admin`, with the request's `user` (`L-11-6`,
    § 18.2).
  - Events (§ 18.1): the events after a resumed token come before the
    stream's first heartbeat, which tells a client it caught up
    (`L-18.1-10`).
  - Events (§ 18.4): the long polls a token leaves waiting are bounded by
    `event_streams` too, counted apart from its streams (`L-18.4-4`).
  - Encrypted backups (§ 9.4): the archive stays the same, byte for byte,
    through every pass of an upload, since a chunk's nonce is its index
    alone (`L-9.4-10`, `L-9.4-11`).
  - Mirrors (§ 19.2): plain HTTP on loopback too, for testing, as § 2
    allows.
  - Releases (§ 3.6): each version of the text released by a tag
    `spec-v<version>`, its files, a zip, their SHA-256 sums and build
    provenance attestations, checked with `gh attestation verify`.
  - Editorial, no change to any schema: Atlas's data a client may read
    (§ 6.1) no longer names prices; Lantern carries no notion of price or
    promotion.
  - Conformance (§ 17): the suite reads every mirror with
    `--fetch-mirrors`, fills a peer's slots of downloads, and checks what
    0.6 settles; the road to 1.0 says where each criterion stands, and
    lists the questions still open (Annex C).
- 0.7 (2026-10-30): differential updates, browser clients, and what the
  suite still could not check; still `/v1/` and `schema` 1, as a draft.
  Every 0.6 route and field stays, with the additions below; one optional
  family is new, declared in `features`: `deltas`. Four points narrow what
  a server or a document may be, each marked **(narrower)**, as 0.6 did;
  one widens what a client may do, marked **(wider)**.
  - Differential updates (§ 22, feature `deltas`): a file cut into chunks
    by `lantern-cdc-1`, a content-defined chunker spelled out to the byte
    (a gear table of SHA-256, a mask, a least and a largest chunk), so that
    two versions share the chunks that did not change; an index per file,
    in canonical JSON, each chunk by its size and SHA-256, named by
    `chunks` on an app or a package (its `url`, `size` and SHA-256) and
    served at `<base>/v1/chunks/sha256/{hex}`, or as a file of a static
    library (§ 21.1); a client takes the chunks it holds from its seeds and
    reads the others as ranges of the file, from its server, a mirror or a
    peer, checks each chunk, then the whole file, before installing it, and
    reads the whole file when anything fails (`L-22.1-1`, `L-22.1-2`,
    `L-22.3-1` to `L-22.3-4`). No patch format and no work per request:
    the index is written once, a chunk is a range. Limits (§ 13): an index
    of 8 MiB, 100,000 chunks, 16 MiB a chunk. A threat model for it
    (§ 16), the level `+deltas` (§ 17), vectors (`vectors/chunks.json`)
    and client guidelines (Annex B.13).
  - Browsers (§ 2.5): the CORS answers a server gives the origins its
    owner allows, errors and preflights included, the request headers it
    names and the response headers it exposes (`L-2.5-1` to `L-2.5-5`); no
    credential in a cookie, never `Access-Control-Allow-Credentials`. The
    `web` profile (Annex A.7): a browser client installs nothing and is
    served over HTTPS, reaches only servers its browser trusts, since it
    cannot pin a key, keeps a non-extractable WebCrypto key in IndexedDB,
    reads a static library with simple requests, and checks what it hands
    its user (`L-A.7-2` to `L-A.7-6`). A server serves nothing of platform
    `web` and does not list it **(narrower)** (`L-A.7-1`): until 0.6, `web`
    was an open platform, of which a server could serve apps. A browser
    client is not held to `User-Agent`, which its browser writes, nor to
    `Lantern-Platform` (`L-2-5`, `L-2-7`) **(wider)**. Open platforms
    become Annex A.8. Client guidelines B.14. Annex C's two open questions
    beyond the profiles are settled.
  - Canonical JSON (§ 2.3): RFC 8785's, numbers as ECMAScript writes them,
    members sorted by UTF-16 code units, where sync's merge rule said
    "keys sorted" without saying how, and nothing of numbers **(narrower)**;
    on the same `updated` and the same canonical JSON, the server keeps its
    own item (§ 20.4). Vectors: `vectors/canonical-json.json`, and numbers
    in `vectors/sync-merge.json`.
  - Pairing (§ 5.2): a server counts `interval` from the last poll it
    answered, never from one it refused with `429`, and its `Retry-After`
    is the time left, so that a client polling a little fast is not shut
    out for good **(narrower)** (`L-5.2-15`).
  - Static libraries (§ 21.3): a client looks for a server's handshake at
    the origin's `/.well-known/lantern` first, then for `lantern.json` at
    the address, passing over what it cannot read, and never takes a
    static handshake at `/.well-known/lantern` for a library's root
    (`L-21.3-3`); over HTTP, files carry `Access-Control-Allow-Origin: *`
    (`L-21.3-4`); the chunk indexes of the files (§ 21.1).
  - Resumable uploads (§ 9.3): `HEAD` on an upload also gives
    `Lantern-Chunk-Size`, its `chunk_size`, so that a client resuming
    after a restart, which kept only the upload's address, sends chunks
    the server takes **(narrower)** (`L-9.3-3`).
  - Limits (§ 13): a cheat set's `text`, written through § 10, is the one
    string beyond 4 KiB: 1 MiB, the set's own limit, as § 10 said.
  - Conformance (§ 17): `--origin` checks a server's or a static library's
    answers to a page of that origin; the suite asks for `zstd` only when
    its Python reads it, and checks the reference server's images on its
    own origin (§ 7.1).
- 0.8 (2026-11-01): a reading guide, a glossary and a checklist, and where
  each part stands; nothing else. No route, field, code or requirement
  changes, and the suite, the reference server and `openapi.yaml` only
  change their version.
  - Annex D (new, not normative): where to start by what one writes (D.1),
    a glossary (D.2) and a checklist of the requirements that protect a
    client and a server, by their ids (D.3).
  - Annex C: the state of each part of the text at this draft.
- 0.9 (2026-11-04): packages a device may not be able to use, and variants of
  one game. Additions only: `schema` stays 1.
  - `requires` on an app (§ 6.1): lower-case tokens, defined by the profile,
    for what the device must provide; a client does not install an app
    whose `format` or token it does not know or cannot satisfy
    (`L-6.1-3`, `L-6.1-4`). Annex A.1 lists the Switch's four, and says that
    the NCZ extensions of `nsz` and `xcz` are `requires`, not new formats.
  - `includes` on an app (§ 6.1): versions of the same game that the package
    already contains; the server counts them as installed in what is missing
    (`L-6.3-4`) and a client installs no update that an installed app
    includes (`L-6.1-5`).
  - Variants (§ 6.1): apps may share `app_id` and `version_code` when they
    differ in `format` or `requires`; Annex B.15 says how a client may choose.
  - `format` filter on `/v1/apps` (§ 6.2, `L-6.2-7`); `formats` and
    `satisfies` in the request of `/v1/apps/missing` (§ 6.3, `L-6.3-1`,
    `L-6.3-2`, `L-6.3-3`): a server that gets them leaves out what the
    device cannot install, and one that does not gets every variant.
  - Vectors: `vectors/app-requires.json`. The suite's `conformance/checks_v09.py`
    checks each new requirement against a server that lists such apps, and
    names the client rules it cannot see.
- 0.10 (2026-11-04): the RFCs the text relies on, named and listed; nothing else. No route,
  field, code or requirement changes, and the suite, the reference server and
  `openapi.yaml` only change their version.
  - Cited where they apply: RFC 3629 and RFC 8259 (§ 2), RFC 8446, RFC 9325 and
    RFC 8996 for TLS (§ 2), RFC 8615 for `/.well-known/lantern` (§ 4.2),
    RFC 8288 for `Link` (§ 3.4), RFC 9651 for the Structured Field Values
    of signatures (§ 5.4), RFC 6585 for `429` (§ 12) and RFC 9111 for caching
    (§ 14).
  - Annex E (new, not normative): the documents relied on and for what, the
    related work (RFC 9449) and the names registered.
- 0.11 (2026-11-05): what the RFCs ask of a server and a client, taken up; additions only.
  Annex E no longer says that a registration of `lantern` is requested: none is.
  - TLS 1.2 at least, on both sides (§ 2, `L-2-9`, `L-2-10`, RFC 8996); `Strict-Transport-Security`
    for a server that browsers reach from the internet, as a recommendation
    (§ 2, `L-2-11`, RFC 6797); HTTP/3 named next to HTTP/1.1 and HTTP/2 (§ 2).
  - `uid` is a random UUID of version 4 or 7, in lower case, never one made from a
    hardware address (§ 4.2, `L-4.2-9`, RFC 9562).
  - What an address names by its SHA-256 is served with a long lifetime and
    `immutable`, as a recommendation (§ 14, `L-14-5`, RFC 8246). The reference server
    does so for its chunk indexes, as it did for its images.
  - Annex E: RFC 9114, 6797, 9562 and 8246; E.3 says that nothing is registered.
  - The suite checks the four rules a server shows (`conformance/checks_v11.py`).
- Next (not numbered yet): post-quantum readiness, additions only: `schema` stays 1.
  - Transport (§ 2, `L-2-12`): TLS libraries are not set so that a hybrid key exchange
    (`X25519MLKEM768`) is impossible; a key pinned is not a secret exchange.
  - Signatures (§ 5.4, `L-5.4-13` to `L-5.4-16`): a registry of `alg` values, `ed25519` the only one,
    open to a later signature algorithm; an unknown `alg` is refused, never guessed. The suite checks the pairing.
- Next (not numbered yet), peers: a peer pins its certificate. Additions only:
  `schema` stays 1.
  - A peer that speaks HTTPS announces `spki`, the SHA-256 of its certificate's
    key, in its discovery reply and its DNS-SD record (§ 19.5, `L-19.5-3`).
  - A client pins it per peer `uid` (§ 19.6, `L-19.6-1` to `L-19.6-9`) and,
    for a peer with no fingerprint, a changed certificate, a downgrade or a
    peer on plain HTTP, tells its user and offers to trust once, pin or
    refuse, never connecting silently. Vectors: `vectors/peer-pinning.json`.
  - A peer's identity in DNS-SD: the pin is per `uid`, and the TXT record gave
    none, so a pin held for an instance name would hold for any peer that took
    the name. A peer that advertises itself gives `uid` in its TXT record
    (§ 19.5, `L-19.5-4`); a client takes the `uid` from there or from a reply,
    never from the instance name, `name` or an address (`L-19.5-5`); a peer with
    no `uid` is not pinned and is asked about each time, with no choice to pin
    (`L-19.5-6`, `L-19.6-10`). Vectors: `vectors/peer-pinning.json`, `identity`.

- Next (not numbered yet): the system version a package asks for. Additions only:
  `schema` stays 1.
  - `min_system` on an app (§ 6.1): `{"version", "exact"}`, a warning that comes before
    the download. It is a field and not a `requires` token, so that a client that
    predates it, which refuses an app with a token it does not know (`L-6.1-4`), still
    installs the game. A server never gives it as a token and gives `exact: true` only
    for a version the package states (`L-6.1-6`, `L-6.1-7`); a client warns when the device is
    below it, may refuse on `exact` alone and never on a floor (`L-6.1-8`, `L-6.1-9`).
  - Annex A.1: where the Switch's number comes from (`RequiredSystemVersion`) and how it
    is packed. Vectors: `vectors/min-system.json`.
- Next (not numbered yet): a package a launcher runs from the SD card, for the
  Switch. Additions only: `schema` stays 1.
  - Format `nup` and the token `requires: sd-launcher` (Annex A.1): the
    package is placed under `/Games/`, never installed. A server gives the
    token to every `nup` (`L-A.1-1`); a client writes it only there, through a
    temporary file, in parts under 4 GiB on FAT32, and replaces an older version
    once the new one is checked (`L-A.1-2` to `L-A.1-5`).
  - `includes` says what a `nup` holds. No new platform: a `nup` is a `switch`
    app, and Switch 2 games use the same ids.
  - Vectors: `vectors/app-requires.json`, `vectors/nup-placement.json` (the names and the parts).
- Next (not numbered yet): a publisher's word for a homebrew's console. Additions
  only: `schema` stays 1.
  - A server may give a homebrew's package the consoles its publisher lists that
    file for, when no program of the package states one (§ 8.2, `L-8.2-14`), and a
    client may list apart what has no package for its console (`L-8.2-15`).
- Next (not numbered yet): suspension (§ 5.11). `schema` stays 1.
  - `account.suspension` in the handshake and in the administration API:
    what is suspended, why, until when.
  - A suspended access may keep its messages, and nothing else (`L-5.11-8`
    to `L-5.11-10`); before, it had every feature at 0.
  - A client keeps its device key per server, after signing out too, and
    sends it again (`L-5.4-17`, `L-5.4-18`); `L-5.8-8` no longer erases it.
    A server pairs no key of a suspended device (`L-5.11-11`).
- Next (not numbered yet): who runs a server, and one's own account. Additions only:
  `schema` stays 1.
  - `about` in the handshake (§ 4.2, `L-4.2-11` to `L-4.2-17`): the server's provider, text, icon,
    website and account page, readable without a token; an icon is a small PNG or JPEG that a client
    checks before it decodes it. Vectors: `vectors/server-icon.json`.
  - The family `account` (§ 5.8) and its scope: the account and its device, signing out (a frozen
    account's device included), renaming the device, the account's devices, and its activity, kept
    `limits.activity_days` and erased on demand. Level `+account` (§ 17).
  - Pairing (§ 5.2): a server ignores the scopes it does not know (`L-5.2-16`), so that
    asking for a new one never breaks a pairing; `app`, the client's name and version, which grants nothing (`L-5.2-18`). A reader
    ignores a scope it does not know (`L-4.2-10`).
  - `app` and `last_used` in § 5.7's devices, `app` in its pairings; deleting an account erases its
    activity (`L-5.7-7`).
  - An older client ignores all of it. With an older server, `features.account` is absent: a client
    hides the account's screens, and its sign-out is local, which it says (`L-5.8-9`).
- Next (not numbered yet): messages, and the console a package is made for. Additions only:
  `schema` stays 1.
  - The family `messages` (§ 5.9) and its scope: a conversation between an account and the server's
    administrators, and announcements; plain text, `limits.message_size` bytes at most; a `client_id`
    that keeps a message from being written twice; what is read, removing, how many and how long
    (`L-5.9-1` to `L-5.9-23`). `GET` and `POST /v1/admin/messages` (§ 5.7), the event `message` (§ 18.2,
    `L-18.2-3`), `totals.messages` and `totals.unread` (§ 5.8). Deleting an account erases its messages
    (`L-5.7-7`). Level `+messages` (§ 17), advice in Annex B.16.
  - `consoles` on an app (§ 6.1, `L-6.1-10` to `L-6.1-15`) and on a homebrew's package (§ 8.2, `L-8.2-10`):
    the consoles it is made for, given only when the package states it; absent, it is not known. It is
    not `arch`, whose absence means everywhere, and which a platform of one architecture forbids (`L-8.2-9`).
    Annex A.1 says where the Switch's packages state it. Vectors: `vectors/consoles.json`.
  - `console_packages` on a homebrew (§ 8.2, `L-8.2-11` to `L-8.2-13`): the same build for other consoles.
    It is not `packages`, which the clients that predate it refuse on the Switch.
  - An older client ignores all of it and installs `package` as before. With an older server,
    `features.messages` is absent: a client hides the screen.
- Next (not numbered yet): an app's own backups. Additions only: `schema` stays 1.
  - The family `app_backups` (§ 9.5) and its scope: what a homebrew keeps of its user, encrypted on the
    device and never in clear, with § 9.4's save key and recovery phrase, under the scheme
    `lantern-app-e2e-1`, whose wrapping key is the homebrew's own (`L-9.5-1` to `L-9.5-23`). At 0 until
    the server's owner turns it on, who can also close it to new backups while those it has are still
    read and erased. Vectors: `vectors/app-backups.json`.
  - `limits.app_backup_size`, `limits.app_backups_kept` and `limits.app_backups_new` (§ 4.2), `totals.app_backups` (§ 5.8). Deleting an
    account erases them (`L-5.7-7`). Level `+app_backups` (§ 17), advice in Annex B.17.
  - `lantern-save-e2e-1` and the backups of saves do not change. An older client ignores all of it; with an
    older server, `features.app_backups` is absent: a client hides the function and sends nothing.
- Next (not numbered yet): telemetry. Additions only: `schema` stays 1.
  - The family `telemetry` (§ 5.10): what a console tells a server about itself, for the server to
    read: its system, games, homebrew and minutes played by week, one document per console and app,
    replaced each time. The server says in the handshake which sections it wants and what it does with
    them (`telemetry`), and nothing leaves before a person agreed to each (`L-5.10-1` to `L-5.10-42`).
    What they stop is erased, and a `consent` drawn at each agreement keeps a console asleep from
    putting it back. `history`, an agreement of its own, keeps what changed. Vectors:
    `vectors/telemetry.json`.
  - No new scope: it needs `account` (§ 5.8), so that a console already paired with it does not pair again.
  - `limits.telemetry_size`, `limits.telemetry_days` and `limits.telemetry_history_days` (§ 4.2), the
    last absent when a history has no limit; `totals.telemetry` (§ 5.8). Signing out, revoking a device
    and deleting an account (`L-5.7-7`) erase it. Level `+telemetry` (§ 17), advice in Annex B.18, the
    Switch's words in Annex A.1.
  - An older client ignores all of it. With an older server, `features.telemetry` is absent: a client
    shows nothing and sends nothing.
- Next (not numbered yet): telemetry with no use left, a clarification: `schema` stays 1.
  - An entry none of whose uses its server still makes is given with `uses` empty, in the entry and in its
    document (`L-5.10-43`). `telemetry-entry.json` refused that answer, which § 5.10 already asked for; it
    takes it now, and `telemetry.json`, what a client sends, still wants a use. No answer changes: a client that
    reads `uses` as a list has nothing to do. The suite reads such an entry (`telemetry.list`).
  - `history_days` has no upper bound: a server takes more days than its calendar holds. The suite sends as
    many as a JSON number holds exactly (`telemetry.history`). Vectors: `documents` and `entries` of
    `vectors/telemetry.json`.
- Next (not numbered yet): events under a rating cap, a clarification: `schema` stays 1.
  - `L-18.2-1` already kept a token's events within its cap, while `L-11-6` sent every `request` to
    the account and to the scope `admin`. The cap wins: a `request` or a `save` of a title it hides is
    not sent (§ 5.6, § 11, § 18.2). The listing of § 11 does not change. The suite checks it
    (`events.rating-cap`).
- Next (not numbered yet): richer messages. Additions only: `schema` stays 1.
  - An administrator's message (§ 5.9) may have a level `quiet`, a `display` (from the list to a poster,
    the client deciding), its text in blocks (`rich`, whose plain text is `body`), an image that the server
    serves, and up to 3 buttons of a closed list, an answer among them (`L-5.9-24` to `L-5.9-47`). Each is
    announced in `limits` (`message_levels`, `message_displays`, `message_rich`, `message_image`,
    `message_actions`), and off where it is not. `L-5.9-11`, `L-5.9-20`, `L-5.9-22` and `L-5.9-23` speak of them too.
  - `targeted` and `targets`: a message chosen by telemetry says so and leads to stopping it. The use
    `messages` (§ 5.10) is the agreement to it (`L-5.9-48` to `L-5.9-51`).
  - Views: `seen` in `POST /v1/messages/read`, whose `up_to` may then be absent, only for an account that set
    `views` with `PATCH /v1/account` (§ 5.8), where the server has `limits.message_views`; stopping erases
    them (`L-5.9-52` to `L-5.9-59`).
  - Routes: `PUT /v1/messages/{id}/answer`, `GET /v1/messages/images/{sha256}`,
    `GET /v1/admin/messages/{id}/recipients`, `PUT /v1/admin/messages/images/{sha256}`. `unread_quiet` beside
    `unread`, and `level` in the event `message` (§ 18.2). No new scope. Advice in Annex B.16 and B.18.
    Vectors: `vectors/messages.json`.
  - An older client ignores all of it, shows `body` whole and reads `quiet` as `info`. An older server
    announces none of it: an admin app then sends a plain text, and a client asks for no view.
- Next (not numbered yet): rankings. Additions only: `schema` stays 1.
  - The use `rankings` of telemetry (§ 5.10): the games most played, rising, most installed and most
    downloaded among the accounts that agreed, in lists that every account of the server sees
    (`L-5.10-44` to `L-5.10-58`). It stands alone, without `view` or `statistics`, and then only `play`
    and `apps` leave the console. `downloads` may add to it.
  - `limits.rankings_accounts` (§ 4.2): how many accounts a game needs, which the server's owner chooses from
    1; `rankings_accounts` of a document says the number its user was told, and a lower one is asked again.
  - `kind`, `period` and `calculated` of a section, and its order (§ 6.5, `L-6.5-1` to `L-6.5-3`). Level
    `+telemetry` (§ 17) covers them. Advice in Annex B.18. Vectors: `plans`, `documents` and `rankings` of
    `vectors/telemetry.json`.
  - An older client does not know the use, so that it does not agree to it and is not counted, and shows a
    ranking as a shelf with its title. An older server offers no such use: a client asks nothing.
- Next (not numbered yet): mirrors that ask for a grant, and files checked as they come. Additions only:
  `schema` stays 1. One point widens what a client may do, marked **(wider)**.
  - `sources` in a grant's answer (§ 19.3, § 19.7): the mirrors that serve this file to its holder, in the
    order to try, each with its address and, for a certificate no authority vouches for, its `spki`
    (`L-19.7-1` to `L-19.7-22`). The client sends them the grant and nothing else, follows no redirect, checks
    all they give, and falls back to its server. `mirrors` (§ 19.2), open to whoever knows the address, does not
    change. Vectors: `vectors/sources.json`.
    The order is the server's advice, and `load` says how busy each is: a client may measure the first three and
    take one that is twice as fast (`L-19.7-19` to `L-19.7-22`).
    A mirror may hold a part of the library, which changes: a `404` sends the client on, and is no lie.
  - `lantern-fixed-1` (§ 22.4, `L-22.4-1`): chunks of one size, made while the file is hashed. Vectors: `fixed`
    of `vectors/chunks.json`.
  - **(wider)** A client may install a file as it reads it, from any source, when it has the server's index:
    each chunk checked before a byte of it is used, the whole file before the installation is final (§ 22.5,
    `L-22.5-1` to `L-22.5-4`; `L-6.6-5`, `L-19.1-1` and `L-22.3-2` speak of it).
  - Annex B.2: waiting because the server asks is not a failure. Annex B.19: taking files from mirrors.
  - An older client ignores `sources`, reads an index by `lantern-fixed-1` as absent, and takes each file whole
    from its server, which still serves it. An older server gives no `sources`: a client does the same.
- Next (not numbered yet): saying what slows a download. Additions only: `schema` stays 1.
  - The header `Lantern-Pace` (§ 6.7), on a file's answer: the server limits, is busy, or fetches the bytes from
    a slower place (`L-6.7-1` to `L-6.7-8`). A limit placed on an account is told to that account alone. A
    server that lets pages of other origins read it exposes the header too (§ 2.5).
  - The section `transfers` of telemetry (§ 5.10): by link and storage, how many downloads, their usual rate and
    what slowed them (`L-5.10-59` to `L-5.10-64`). It names no game, network or day, no history holds it, and a
    client asks for it before it sends it, as for every section that is added.
  - Advice in Annex B.18 and B.20, the Switch's words in Annex A.1. Vectors: `vectors/transfers.json`.
  - An older client ignores the header, and neither knows nor sends the section. An older server sends no header
    and does not ask for the section: a client then says what it sees from its own side.
- Next (not numbered yet): maintenance. Additions only: `schema` stays 1.
  - `maintenance` in the handshake (§ 4.4, `L-4.4-1` to `L-4.4-18`): planned or under way, its hours, a few
    words, what stays open and when to ask again. The handshake goes on answering; the other routes give `503`
    with the new code `maintenance`, whose document holds the same object (§ 12). `unavailable` stays for a scan
    or a short stop.
  - The event `maintenance` (§ 18.2, `L-18.2-4`), which every stream gets, without the words.
  - `retry`, drawn for each answer, spreads the return of many devices. `L-4.2-1` leaves it out of what is the
    same in the two addresses of the handshake.
  - Advice in Annex B.21, B.2 and B.5. Vectors: `vectors/maintenance.json`.
  - An older client ignores the field and the event, and reads the code by its status: a `503` with
    `Retry-After`. An older server says nothing before it stops, and a client reads its `503` as before.
- Next (not numbered yet): a game left for a console, and links from a web site. Additions only: `schema` stays 1.
  - The family `pickups` (§ 23) and its scope: a game chosen on a phone or on the server's page waits for one of the
    account's consoles, or all, which finds it at its next visit. The console asks, unless its user chose otherwise
    there, and says what became of it (`L-23-1` to `L-23.4-6`). `limits.pickup_days`, `limits.pickups_per_console` and
    `limits.pickups_per_account` (§ 4.2); the event `pickup` (§ 18.2). Deleting an account erases them (`L-5.7-7`). Level
    `+pickups` (§ 17), advice in Annex B.22. Vectors: `vectors/pickups.json`.
  - Two pages for a browser (§ 24), named in the handshake's `pages` (`L-4.2-18`): `/.well-known/lantern-title`, a game's
    page, which changes nothing by being opened, and `/.well-known/lantern-share`, by which a person sends the list of
    their games to a web site that the server's owner allows, by `postMessage`, without a token (`L-24.1-1` to `L-24.3-8`).
    Advice in Annex B.23. Vectors: `vectors/links.json`.
  - An older client ignores all of it, and gets no pickup, since it never said that it accepts some. With an older server,
    `features.pickups` is absent, and the pages answer `404`: a client hides the function, and a site's link leads nowhere.
- Next (not numbered yet): one file from several servers. Additions only: `schema` stays 1, and nothing new is
  asked of a server. One point widens what a client may do, marked **(wider)**.
  - § 22.6 (`L-22.6-1` to `L-22.6-16`): when a client may take one file from two servers that know nothing of each
    other, by the same SHA-256 and size and one index; what it does of a wrong chunk; that each server gets its own
    credentials alone and never learns of another; that each one's limits hold for it alone.
  - **(wider)** `L-22.5-3`: a client that installs a file as it reads it may end by checking each content it installed
    against the digest the package gives, instead of the whole file, where the platform's profile says which
    (Annex A.1 for the Switch): it can then read out of order, and leave out what the device has.
  - `L-22.4-2`: chunks of 4 MiB for every file cut by `lantern-fixed-1`, so that two servers give the same index.
  - The suite's `--second` compares two servers. Advice in Annex B.5. Vectors: `vectors/several-servers.json`.
  - An older client takes each file from one server, as before. With an older server, which gives no `chunks`, a
    client takes the file from one server at a time.
- Next (not numbered yet): waiting one's turn. Additions only: `schema` stays 1.
  - The family `queue` (§ 25), within the scope `library`: a server that cannot serve everyone at a good speed has some
    devices wait, tells each its place and about how long, and sends it its file when its turn comes (`L-25-1` to
    `L-25.5-8`). The new code `queued`, a `503` with the member `queue` (§ 12); `GET` and `DELETE <base>/v1/queue`;
    `PUT <base>/v1/queue/pass`, by which an account goes first a few times; the event `turn` (§ 18.2).
  - Only a client that sends `Lantern-Queue: ?1` gets `queued`. A server that lets pages of other origins read it lets
    them send the header (§ 2.5).
  - Advice in Annex B.24 and B.2. Vectors: `vectors/queue.json`.
  - An older client does not send the header, and gets its bytes, more slowly while the line is open. With an older
    server, `features.queue` is absent, the header is ignored, and nobody waits.
- Next (not numbered yet): a server's companions. Additions only: `schema` stays 1.
  - The family `companions` (§ 26), within the scope `library`: a server names to its paired devices the
    other servers that its owner chose, `GET <base>/v1/companions`, and hands each one that asks an invitation of theirs,
    `POST <base>/v1/companions/{uid}/invitation`, for one device, an hour at most, with no more scopes than it has and the same
    rating cap (`L-26-1` to `L-26.3-10`). Its user says yes once; the console then has both, as § 22.6 says.
  - A server that moved is found again through its companions, by its `uid` and its pinned key (`L-26.3-9`).
  - No directory of servers, and no list that anyone may read. Advice in Annex B.25. Vectors: `vectors/companions.json`.
  - An older client ignores all of it. With an older server, `features.companions` is absent: a second server is added by
    hand, as before. The companion itself needs nothing new: it gives an invitation of § 5.5.
- Next (not numbered yet): going on while the server is away. Additions only: `schema` stays 1.
  - The family `offline` (§ 27), within the scope `library` and beside `peers`: a server signs in advance, for a device
    whose token a key binds, a permit for the files it may read, good for some days (`L-27-1` to `L-27.7-1`).
    `GET <base>/v1/offline`, `/offline/files/{root}` and `/offline/withdrawn`; `PUT` and `DELETE <base>/v1/offline/card`;
    the handshake's `offline`.
  - A mirror or a peer serves a file on `Lantern-Permit`, `Lantern-Proof`, `Lantern-Holder` and a signature of the device's key, once it
    checked them and what the server withdrew. A console that shares shows a card that its server signed, and a client
    then uses it without asking its user (§ 27.5, § 19.6).
  - A chunk index may come from a mirror or a peer, checked as before (§ 27.4).
  - The key of the grants signs these too, each statement with its own `purpose` (`L-19.3-3` is wider by that).
  - What a right withdrawn is worth while the server is away: § 27.7. Advice in Annex B.26. Vectors: `vectors/offline.json`.
  - An older client asks for none of it. With an older server, `features.offline` is absent; an older mirror or peer
    answers a permit with `403`, and has no card.
- Next (not numbered yet): a link between two devices. Additions only: `schema` stays 1, and no route is new.
  - Two consoles joined by a radio link of their own, with no router (§ 19.8): a peer serves there as elsewhere, over
    HTTPS alone, and a client speaks no plain HTTP to an address of `169.254.0.0/16` (`L-19.8-1`, `L-19.8-2`).
  - A link opens when its user asks, on each device, never where the platform restricts communication, lets one device
    in, says little by radio and closes by itself (`L-19.8-3` to `L-19.8-6`). A first sight there is compared on both
    screens; a card needs none (`L-19.8-7`).
  - Vectors: `vectors/peer-links.json`.
  - An older client never looks there. An older peer that speaks plain HTTP on such a link is refused by a client of
    this version.
- Next (not numbered yet): Switch 2 Editions, for the Switch. `schema` stays 1.
  - Annex A.1: the program id of an edition (`04…001`) is a `base` game under the first Switch game's `title_id`
    (`L-A.1-6`), where it used to read as an add-on of a game that does not exist. Vectors: `vectors/switch-ids.json`.
  - The schema of an app is wider: a `base` app's `app_id` may be an edition's.
  - An older client lists such an app as any other.
- Next (not numbered yet): a fuller sheet for a game. Additions only: `schema` stays 1.
  - Title (§ 7.1): `scores` (critics and players, by source), `popularity`, `similar` (titles the server serves,
    `L-7.1-6`), `also_on` (other stores) and `credits` (whom a text or a picture comes from, `L-7.1-7`, `L-7.1-8`).
    All optional.
  - An older client ignores them. An older server gives none.
- Next (not numbered yet): what a server asks of a device, and a pairing that says where it stands. Additions only:
  `schema` stays 1, and no route is new.
  - The handshake's `asks`, for every caller (`L-4.2-19`): the sections and uses of telemetry that the server proposes,
    and those it requires (§ 5.10, `L-5.10-65` to `L-5.10-83`). A client asks before the code where something is
    required, sends `agreed` with its pairing request, and asks for no code when its user refuses. A server refuses a
    pairing without what it requires, `403` with the new code `agreement_required`, and may hold a device that no
    longer meets it, but for the handshake, the account and telemetry; `held_from` gives the devices paired before a
    date to meet what was added.
  - `L-5.10-7` is wider by that: a line that the server proposes or requires may be shown as made, when it says so.
  - Pairing (§ 5.2): a `202` may say `state` (`waiting`, `seen`) and the seconds left (`L-5.2-19`); a `410` may say
    `refused` or `expired` in the member `pairing` (`L-5.2-20`); a client shows both (`L-5.2-21`). § 5.7's pairings
    have `agreed`. Advice in Annex B.18 and B.27. Vectors: `vectors/asks.json`.
  - An older client ignores `asks` and the body of a `202`, and cannot pair with a server that requires something. An
    older server gives neither: a client asks once paired, and counts the time from the first `expires`.
- Next (not numbered yet): what an app's backup holds, when its user says, and restoring a part of one. Additions
  only: `schema` stays 1, and no route is new.
  - `limits.app_backup_parts` (`optional`, `proposed`, `required`) and, where the user agreed, the headers
    `Lantern-App-Backup-Parts` and `Lantern-App-Version`, kept as the entry's `parts` and `app_version`
    (`L-9.5-26` to `L-9.5-37`). `L-9.5-3` allows them, and them alone. Absent, a server takes none of it.
  - A client may read the header, some chunks and the last one by ranges, and restore a part (`L-9.5-24`,
    `L-9.5-25`). The scheme `lantern-app-e2e-1` is unchanged. Vectors: `partial` in `vectors/app-backups.json`.
  - An older client sends neither header, and gets `403` from a server that requires them. An older server ignores
    them and keeps none.
- Next (not numbered yet): saves between consoles. Additions only: `schema` stays 1, and no route is new.
  - `limits.save_lineage`, a save's `parents` and `sealed`, with the headers `Lantern-Save-Parents` and
    `Lantern-Save-Sealed`; what a server then keeps beyond the limit per title, `limits.saves_total_size`, the
    scheme `lantern-save-seal-1`, the digest of what a save holds and what a client concludes (§ 9.6,
    `L-9.6-1` to `L-9.6-10`). A client writes a backup into a console only when its user asks. Advice in
    Annex B.28. Vectors: `vectors/save-lineage.json`.
  - The sealed block may name the copy itself, `copy` and `copy_parents`, so that a copy keeps its identity
    from one console or server to another (`L-9.6-11` to `L-9.6-14`). The block's `schema` stays 1, and a
    reader that does not know the fields ignores them.
  - `lantern-save-e2e-1` is unchanged. An older client ignores all of it, and its backups are no head: they
    rotate as before, but for each device's newest. An older server ignores the two fields.
- 0.12 (2026-12-31): a server on a local network may be reached in plain HTTP. Additions only: `schema` stays 1,
  and no route is new.
  - A new § 2.6: what a local network address is, the person's choice and its warning, no way back to plain HTTP
    by itself, signed tokens only, and the server's setting, off by default. `L-2-2` and `L-2-3` now allow it.
  - The error code `https_required` (§ 12).
  - `vectors/server-addresses.json`; the suite checks what a server shows of § 2.6, and the reference server has
    `--plain-http-lan`.
- Next (not numbered yet): a Switch package placed for a launcher, for a client
  that cannot install. No new field or route: `schema` stays 1, and servers have
  nothing to change.
  - Annex A.1: such a client may place an `nsp`, `nsz`, `xci` or `xcz` of the
    first Switch with no `requires` in a launcher's folder, chosen by its user
    (`L-A.1-7`, `L-A.1-8`), under a name that keeps a game, its updates and
    add-ons together (`L-A.1-9`), through a `.part` file, in parts above 4 GiB
    on FAT32 (`L-A.1-10`, `L-A.1-11`); it replaces an older version once the new
    one is checked (`L-A.1-12`) and says when no launcher reads the format
    (`L-A.1-13`). Vectors: `vectors/launcher-placement.json`.
  - The parts of a `nup` may also be a folder `….nup` holding `00`, `01` and so
    on, when the user's launcher reads that form and not `….nup.001`
    (`L-A.1-4`). Vectors: the same file, under `nup_folder`.
- Next (not numbered yet): one account's devices together (§ 28, family `groups`, scope `groups`, a service of
  § 5.12): `POST` and `DELETE` under `/v1/groups/{homebrew}`, documents sealed by `lantern-group-e2e-1` from the save
  key, `limits.groups_new` (`L-28-1` to `L-28-39`). Additions only: `schema` stays 1. Advice in Annex B.30; threats
  in § 16. Vectors: `vectors/groups.json`.
- Next (not numbered yet): services. Additions only: `schema` stays 1, and no route is new.
  - A new § 5.12: what a service is (`app_backups`, `saves`, `telemetry`, `messages`), its level (disabled,
    optional, proposed, required) and `asks.services`; `agreed_services` in the pairing request; `403`
    `agreement_required` without a required one; a paired device is never held for one (`L-5.12-1` to
    `L-5.12-13`). Advice in Annex B.29. Vectors: `services` in `vectors/asks.json`.
  - `limits.saves_new`: a server closed to new saves (`L-9.1-4`, `L-9.1-5`).
  - A server may offer no library (§ 6, `L-6-1` to `L-6-7`) and still reaches `Lantern Core`.
  - The other families with a face on a device may be turned off in an app, as a SHOULD (§ 5.12, `L-5.12-14` to
    `L-5.12-16`).
  - Every level and setting from before keeps its meaning; a server that names no service leaves each optional.
    An older client skips what is proposed and does not pair where a service is required. An older server gives
    neither.
