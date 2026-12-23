"""The home page's own piece: the page as a small Lantern app that reads the demo library (site/README.md).

The build reads the demo (tools/make_demo.py) as site/assets/live.js will in a browser, and writes the page as it
is once that is done: the library's games, and what went over the wire at each of the three steps. So nothing is
missing without script, and nothing shown is written by hand. The script's button does it again, for real.

    read(demo)                          what the page shows, from the demo's own documents
    copy_covers(shown, demo, out)       its games' covers, as files of the page
    html(catalog, root, shown)    the section
"""
import hashlib
import html as html_
import json
import shutil
from pathlib import Path

PLATFORM = "switch"
NAMES = {"3ds": "New 3DS", "android": "Android", "linux": "Linux", "switch": "Nintendo Switch", "vita": "PS Vita"}


def read(demo: Path) -> dict:
    """The demo's handshake, its first page of games for the Switch, the games of all its pages and one file."""
    def load(path):
        return json.loads((demo / path).read_text(encoding="utf-8"))
    hello, items, pages, number = load("lantern.json"), [], [], "1"
    while number:
        pages.append(load(f"v1/apps/{PLATFORM}/pages/{number}.json"))
        items += pages[-1]["items"]
        number = pages[-1].get("next")
    games = []
    for item in (i for i in items if i["type"] == "base"):
        computed = hashlib.sha256((demo / item["file"]).read_bytes()).hexdigest()
        icon = load(f"v1/titles/{PLATFORM}/{item['title_id']}.json")["icon"]["url"]
        games.append({**item, "computed": computed, "icon": icon})
    return {"hello": hello, "page": pages[0], "games": games}


def copy_covers(shown: dict, demo: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for game in shown["games"]:
        shutil.copyfile(demo / game["icon"], out / f"{game['title_id']}.png")


def compact(value) -> str:
    """A value on one line, coloured as site.css does (.k a name, .s a text); live.js's compact() is the same."""
    if isinstance(value, dict):
        return "{ " + ", ".join(f'<span class="k">"{html_.escape(k)}"</span>: {compact(v)}' for k, v in value.items()) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(compact(v) for v in value) + "]"
    if isinstance(value, str):
        return f'<span class="s">"{html_.escape(value, quote=False)}"</span>'
    return json.dumps(value)


def lines(document: dict, keys, indent: str = "  ") -> str:
    return "\n".join(f'{indent}<span class="k">"{k}"</span>: {compact(document[k])},' for k in keys if k in document)


def hello_text(hello: dict) -> str:
    features = compact({k: v for k, v in hello["features"].items() if v})
    return ("{\n" + lines(hello, ("schema", "name", "versions", "platforms"))
            + f'\n  <span class="k">"features"</span>: {features},\n  …\n}}')


def page_text(page: dict) -> str:
    first = lines(page["items"][0], ("name", "version_name", "size", "format", "sha256"), "      ")
    return ('{\n  <span class="k">"items"</span>: [\n    {\n' + first + "\n      …\n    }, …\n  ],\n"
            + lines(page, ("total", "next")) + "\n  …\n}")


def size(n: int, unit: str, mark: str = ".") -> str:
    """A size in `unit` (kilobytes), with the language's decimal mark."""
    return f"{n / 1024:g} {unit}".replace(".", mark, 1)


def html(catalog: dict, root: str, shown: dict, mark: str = ".") -> str:
    c, last = catalog, shown["games"][-1]
    attribute = lambda text: html_.escape(text, quote=True)   # noqa: E731
    steps = "".join(
        f'<li><input type="radio" name="live-step" id="live-{n}"{" checked" if n == 1 else ""}>'
        f'<label for="live-{n}">{c[f"live_{n}"]}</label><p>{c[f"live_{n}_text"]}</p></li>' for n in (1, 2, 3))
    games = "".join(
        f'<li data-id="{g["title_id"]}"><span class="cover"><img src="{root}assets/covers/{g["title_id"]}.png" alt="" width="256" height="256" '
        f'loading="lazy" decoding="async"><svg class="tick" viewBox="0 0 24 24" role="img" aria-label="{attribute(c["live_checked"])}">'
        f'<path d="M6.5 12.5l3.7 3.7 7.3-8"/></svg></span><span class="game-name">{html_.escape(g["name"])}</span><small>{size(g["size"], c["kilobytes"], mark)}</small></li>'
        for g in shown["games"])
    platforms = "".join(f'<li{" class=here" if p == PLATFORM else ""}>{html_.escape(NAMES.get(p, p))}</li>' for p in shown["hello"]["platforms"])
    texts = " ".join(f'data-{k}="{attribute(c["live_" + k])}"' for k in ("busy", "done", "failed"))
    return f"""<section id="how" class="section" data-demo="{root}demo/" data-platform="{PLATFORM}" {texts}>
    <div class="section-head">
      <h2>{c["live_title"]}</h2>
      <p>{c["live_lede"]}</p>
    </div>
    <div class="live-grid">
      <ol class="live-steps">{steps}</ol>
      <div class="live-app">
        <div class="live-bar"><img src="{root}assets/marks/lantern.svg" alt="" width="28" height="28"><strong lang="en">{html_.escape(shown["hello"]["name"])}</strong><ul>{platforms}</ul></div>
        <ul class="live-games" lang="en">{games}</ul>
        <div class="live-go" hidden><button type="button" class="button primary live-run">{c["live_run"]}</button><p class="live-said" role="status" aria-live="polite"></p></div>
      </div>
      <div class="live-wire">
        <h3>{c["live_wire"]}</h3>
        <div class="wires">
        <div class="wire wire-1"><pre tabindex="0"><code><span class="req-line">GET /demo/lantern.json</span>
<span class="reply">{hello_text(shown["hello"])}</span></code></pre></div>
        <div class="wire wire-2"><pre tabindex="0"><code><span class="req-line">GET /demo/v1/apps/{PLATFORM}/pages/1.json</span>
<span class="reply">{page_text(shown["page"])}</span></code></pre></div>
        <div class="wire wire-3"><pre tabindex="0"><code><span class="req-line">GET /demo/v1/blobs/sha256/{last["sha256"][:12]}…</span></code></pre>
          <dl class="prints"><div><dt>{c["live_said"]}</dt><dd class="announced">{last["sha256"]}</dd></div><div><dt>{c["live_found"]}</dt><dd class="computed">{last["computed"]}</dd></div></dl></div>
        </div>
      </div>
    </div>
  </section>"""
