#!/usr/bin/env python3
"""The home page's two pictures of an app that speaks Lantern: Pulka's sign-in and saves screens, copied from its
website (taken there by its own tools/site_screenshots.py, with made-up games) into site/assets/shots/<language>/.

    python3 tools/shots.py [Pulka's site]     (needs Pillow; again when one of these screens changes)

Each is a WebP per theme, and another cut for a phone where one is needed: SIZES says how large, for build_site.py.
"""
import io
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "site" / "assets" / "shots"
SITE = "https://boreale-labs.github.io/Pulka/"
# name: (its picture there, the part shown or None for all of it, the part a phone shows or None for the same), a part being
# (left, top, right, bottom): the code to check, and the saves' sheet, near enough to be read.
SHOTS = {"sign_in": ("sign_in-phone", None, None), "saves": ("saves", (201, 156, 1080, 646), (201, 156, 721, 646))}
SIZES = {"sign_in": ((740, 336), None), "saves": ((879, 490), (520, 490))}


def main() -> None:
    from PIL import Image
    site = sys.argv[1] if len(sys.argv) > 1 else SITE

    def copy(language, shot, theme):
        source, whole, phone = SHOTS[shot]
        with urllib.request.urlopen(f"{site}assets/images/screenshots/{language}/{source}-{theme}.webp", timeout=60) as answer:
            data = answer.read()
        folder = OUT / language
        folder.mkdir(parents=True, exist_ok=True)
        with Image.open(io.BytesIO(data)) as picture:
            for part, name, size in zip((whole, phone), (f"{shot}-{theme}", f"{shot}-phone-{theme}"), SIZES[shot]):
                if part:
                    picture.convert("RGB").crop(part).save(folder / f"{name}.webp", quality=86, method=6)
                elif size:
                    if picture.size != size:
                        raise SystemExit(f"shots: {source} is {picture.size}, not {size}")
                    (folder / f"{name}.webp").write_bytes(data)

    languages = sorted(p.stem for p in (ROOT / "site" / "i18n").glob("*.json"))
    jobs = [(language, shot, theme) for language in languages for shot in SHOTS for theme in ("light", "dark")]
    with ThreadPoolExecutor(8) as pool:
        for done in [pool.submit(copy, *job) for job in jobs]:
            done.result()
    print(f"shots: {sum(1 for _ in OUT.rglob("*.webp"))} pictures, {sum(f.stat().st_size for f in OUT.rglob('*.webp')) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
