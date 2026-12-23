<div align="center">

<picture>
  <source media="(prefers-color-scheme: light)" srcset=".github/readme/banner-light.webp">
  <img src=".github/readme/banner-dark.webp" alt="Lantern: one language for your game server and every app" width="100%">
</picture>

### Lantern — An open protocol for game library servers

With it, the server that keeps your games at home and the apps on your consoles,<br>phones and computers understand each other, whoever made them.

[![status: Draft](https://img.shields.io/badge/status-Draft-orange.svg)](SPEC.md)
[![license: MIT and CC BY 4.0](https://img.shields.io/badge/license-MIT%20%2B%20CC%20BY%204.0-blue.svg)](#license-and-credits)

[**See&nbsp;it&nbsp;work**](https://lantern.boreale.dev/?utm_source=github&utm_medium=readme#how) ·
[**Read&nbsp;the&nbsp;specification**](SPEC.md) ·
[**Write&nbsp;a&nbsp;server&nbsp;or&nbsp;an&nbsp;app**](https://lantern.boreale.dev/start/?utm_source=github&utm_medium=readme)

</div>

## Your library, on every screen you play on

<picture>
  <source media="(prefers-color-scheme: light)" srcset=".github/readme/library-light.webp">
  <img src=".github/readme/library-dark.webp" alt="The demo library, read by a page that speaks Lantern: six made-up games with their covers and sizes, each file checked, and five platforms" width="100%">
</picture>

A server offers what it chooses to, and each app shows what it finds there.

- **Your games**, platform by platform, with a summary, artwork and age ratings in your language.
- **No password on the console.** You approve a console from your phone or computer, and take that back at any time.
- **Every file can be checked.** A download must match the fingerprint announced, to the last byte. If it does not, the app refuses it.
- **Saves travel too**, from the console to your server and back, encrypted on the console first if your server offers it.
- **Only what changed is downloaded**, from your server or from a console nearby that already has it.
- **Homebrew and ports.** Each file goes where its author says, and nowhere else without your consent.

Lantern is an agreement, not an app: there is nothing to install. It carries what your server holds and nothing else; it finds no games and gives none away.

> [!WARNING]
> **Draft.** The text may still change before 1.0, and that is the time to say so: an issue about a route, a field or a missing case helps every server and client to come.

## Where to next?

- **You have a library.** [Lantern Bridge](https://github.com/boreale-labs/lantern-bridge) (coming soon) gathers the games of your folders, Ownfoil, AeroFoil or RomM into one library that your consoles can read.
- **You write an app or a server.** [Lantern SDK](https://github.com/boreale-labs/lantern-sdk) has both sides ready-made, in eight languages. [Start here](https://lantern.boreale.dev/start/?utm_source=github&utm_medium=readme) explains the protocol in a few requests.
- **You want every detail.** [The specification](SPEC.md), also [on the site](https://lantern.boreale.dev/spec/?utm_source=github&utm_medium=readme) with a number for every rule and a search.

[Pulka](https://github.com/boreale-labs/Pulka) (coming soon) is the first app to speak it.

## Try it

- [The demo library](https://lantern.boreale.dev/demo/?utm_source=github&utm_medium=readme), made-up games to point a client at.
- [The document checker](https://lantern.boreale.dev/check/?utm_source=github&utm_medium=readme): paste a document, and your browser checks it against the schemas.
- The reference server, on a folder of packages, with Python alone:

```sh
python3 -m server --library ~/games
```

## For authors

REST and JSON, versioned by path (`/v1/`) and by a `schema` in every document, so a client and a server of different ages keep working together. The core knows no platform; Annex A has a profile for each, from the Nintendo Switch to the browser.

- [What each draft adds](docs/features.md) · [releases and figures](docs/releases-and-figures.md).
- [The conformance suite, the reference server and the test vectors](docs/conformance.md): the suite gives a server its [level](https://lantern.boreale.dev/conformance/?utm_source=github&utm_medium=readme) and the "Lantern compatible" badge.
- To build on: the [JSON Schemas](schemas/v1/), the [OpenAPI description](openapi.yaml) and the [vectors](vectors/). No version of the text is released yet.

## Contributing

[![ci](https://github.com/boreale-labs/lantern/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/boreale-labs/lantern/actions/workflows/ci.yml)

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
