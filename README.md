<div align="center">

<picture>
  <source media="(prefers-color-scheme: light)" srcset=".github/readme/banner-light.webp">
  <img src=".github/readme/banner-dark.webp" alt="Lantern: an open protocol for game library servers" width="760">
</picture>

</div>

# Lantern

A REST and JSON protocol between the servers people run at home for their own games and the apps that read them. It covers browsing, verified downloads, device pairing, save backups, homebrew packages and events, on any platform. This repository holds the specification, its schemas, a conformance suite and a reference server.

[![status: Draft](https://img.shields.io/badge/status-Draft-orange.svg)](SPEC.md)
[![ci](https://github.com/boreale-labs/lantern/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/boreale-labs/lantern/actions/workflows/ci.yml)
[![license: MIT and CC BY 4.0](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue.svg)](#license-and-credits)

[Specification](SPEC.md) · [Quick start for authors](https://lantern.boreale.dev/start/?utm_source=github&utm_medium=readme) · [Demo library](https://lantern.boreale.dev/demo/?utm_source=github&utm_medium=readme) · [What each draft adds](docs/features.md)

> [!WARNING]
> **Draft.** The text may still change before 1.0, and no version is released yet. Comments from client and server authors are welcome in the [issues](https://github.com/boreale-labs/lantern/issues).

## What the protocol covers

- **Versioning** by path (`/v1/`) and by a `schema` in every document, so that a client and a server of different ages keep working together.
- **Library**: titles, versions, sheets, artwork and age ratings, per platform. The core knows no platform; Annex A has a profile for each.
- **Downloads**: a SHA-256 for every file, ranges, differential updates, transfers between paired devices on the LAN.
- **Devices**: a token per device, bound to a key made at pairing; requests signed with HTTP Message Signatures (RFC 9421); no password on the device.
- **Homebrew and ports**: packages with a manifest, requirements and optional author signatures.
- **Saves and cheats**: resumable save backups, with optional end-to-end encryption; cheat sets per game version.
- **One account's consoles together**: a server relays what they seal for each other, such as a day's play time, and reads none of it.
- **Events**: changes pushed as Server-Sent Events.
- **Static libraries**: the read routes as plain files, for any web host, a NAS or a USB drive.

Lantern is a protocol only: it provides no games, and says nothing of where a library comes from.

## Try it

A static library needs nothing but `curl`:

```sh
curl https://lantern.boreale.dev/demo/lantern.json
```

<picture>
  <source media="(prefers-color-scheme: light)" srcset=".github/readme/library-light.webp">
  <img src=".github/readme/library-dark.webp" alt="The demo library in a browser client: six made-up games, each file checked against its SHA-256" width="640">
</picture>

<sub>The same library, read by the client on [the site's home page](https://lantern.boreale.dev/?utm_source=github&utm_medium=readme). Its games are made up.</sub>

The reference server (Python, standard library only) serves a folder of packages:

```sh
python3 -m server --library ~/games
```

[The document checker](https://lantern.boreale.dev/check/?utm_source=github&utm_medium=readme) validates a handshake or any other document against the schemas, in the browser.

## Implement it

| | |
|---|---|
| [`SPEC.md`](SPEC.md) | the specification ([on the site](https://lantern.boreale.dev/spec/?utm_source=github&utm_medium=readme), with a search) |
| [`schemas/v1/`](schemas/v1/), [`openapi.yaml`](openapi.yaml) | JSON Schemas and the OpenAPI description |
| [`vectors/`](vectors/) | test vectors |
| [`conformance/`](docs/conformance.md) | the suite that gives a server its [level](https://lantern.boreale.dev/conformance/?utm_source=github&utm_medium=readme) |
| [`server/`](server/) | the reference server |

Existing implementations: [lantern-sdk](https://github.com/boreale-labs/lantern-sdk), client and server libraries in eight languages; [Lantern Bridge](https://github.com/boreale-labs/lantern-bridge) (coming soon), a gateway in front of Ownfoil, AeroFoil, RomM, a Tinfoil shop or folders; [Pulka](https://github.com/boreale-labs/Pulka) (coming soon), a client for the Switch.

[How releases will be built, and the figures](docs/releases-and-figures.md)

## Contributing

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), which also says how to propose a change to the protocol. A security flaw is reported privately, as [SECURITY.md](SECURITY.md) says. Everyone follows the [code of conduct](CODE_OF_CONDUCT.md).

## How it's made

[![Human-led, AI-assisted](https://raw.githubusercontent.com/boreale-labs/boreale/main/branding/badge-ai.svg)](https://boreale.dev/how/?utm_source=github&utm_medium=readme)

Lantern is built by [JigSawFr](https://github.com/JigSawFr), a full-stack
engineer who has shipped production software for years, with AI coding
assistants as part of the toolbox.

- **I decide**: architecture, scope, what ships and what doesn't.
- **AI helps write**: first drafts of code and tests, docs, and the translations.
- **I review everything**: every change is read, tested and signed before it reaches `main`.

Nothing in the specification, the suite or the reference server calls an AI service. More on [boreale.dev](https://boreale.dev/how/?utm_source=github&utm_medium=readme).

## License and credits

- The specification's text: [CC BY 4.0](LICENSES/CC-BY-4.0.txt).
- Everything else (schemas, OpenAPI description, examples, conformance suite, reference server): [MIT](LICENSES/MIT.txt), so that any server or client, under any licence, can implement the protocol and copy its schemas as they are.

Only an implementation that passes the conformance suite at a level may call itself "Lantern compatible" and show the badge, with that level (SPEC.md § 17).

Not affiliated with or endorsed by Nintendo, Sony, Google, Apple or Microsoft. The names of their platforms are their trademarks.
