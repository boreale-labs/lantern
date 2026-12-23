"""The place this website opens on (boreale-site's docs/design.md, "Drawing a place"): a lantern beside the
lake, on the path from the house that keeps the games to the ones that play them. Plain SVG, in the classes of
boreale-site's landscape.css, whose colours follow the visitor's theme; the lake mirrors it by itself.

    scene.html(label)     the scene, under the home page's hero (tools/build_site.py)
"""
from boreale_site import landscape

GROUND = landscape.HORIZON


def shape(points, css: str = "s-build") -> str:
    return f'<path class="{css}" d="M{"L".join(f"{x:g} {y:g}" for x, y in points)}Z"/>'


def box(x: float, y: float, width: float, height: float, css: str = "s-build", round_: float = 0) -> str:
    corner = f' rx="{round_:g}"' if round_ else ""
    return f'<rect class="{css}" x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}"{corner}/>'


def lantern(x: float, top: float, size: float) -> str:
    """Lantern's mark as the thing itself: its ring, its cap, its glass lit, its foot. `x` is its middle, `top`
    the top of its ring, `size` its height."""
    u = size / 100
    def at(dx, dy):
        return x + dx * u, top + dy * u
    glass = shape([at(-24, 35), at(24, 35), at(21, 86), at(-21, 86)], "s-window")
    ring = (f'<circle class="s-build" cx="{x:g}" cy="{top + 9 * u:g}" r="{9 * u:g}"/>'
            f'<circle class="s-window" cx="{x:g}" cy="{top + 9 * u:g}" r="{5 * u:g}" opacity="0.35"/>')
    cap = shape([at(-9, 17), at(9, 17), at(16, 24), at(33, 36), at(-33, 36), at(-16, 24)])
    bars = "".join(shape([at(a, 35), at(a + 4, 35), at(b + 4, 87), at(b, 87)]) for a, b in ((-26, -23), (22, 19)))
    flame = (f'<path class="s-steel flame" d="M{x:g} {top + 48 * u:g}C{x + 5 * u:g} {top + 57 * u:g} {x + 9 * u:g} {top + 62 * u:g} '
             f'{x + 9 * u:g} {top + 70 * u:g}A{9 * u:g} {9 * u:g} 0 0 1 {x - 9 * u:g} {top + 70 * u:g}C{x - 9 * u:g} '
             f'{top + 62 * u:g} {x - 5 * u:g} {top + 57 * u:g} {x:g} {top + 48 * u:g}Z"/>')
    foot = shape([at(-25, 85), at(25, 85), at(31, 95), at(31, 100), at(-31, 100), at(-31, 95)])
    return ring + glass + flame + bars + cap + foot


def lamppost(x: float) -> str:
    """The lantern of the path, hung from its post: what the eye goes to."""
    top, reach = 262, 62
    post = (f'<path class="s-build" d="M{x - 6:g} {GROUND}L{x - 3.5:g} {top + 44:g}C{x - 3.5:g} {top + 12:g} {x - 26:g} {top + 4:g} '
            f'{x - reach - 4:g} {top + 10:g}L{x - reach - 4:g} {top + 3:g}C{x - 24:g} {top - 5:g} {x + 4.5:g} {top + 4:g} '
            f'{x + 4.5:g} {top + 44:g}L{x + 7:g} {GROUND}Z"/>')
    return (f'<g class="s-flame">{landscape.glow(x - reach, top + 84, 172)}</g>' + post + shape([(x - 17, GROUND), (x - 10, GROUND - 13), (x + 11, GROUND - 13), (x + 18, GROUND)])
            + lantern(x - reach, top + 5, 128))


def small_lamp(x: float, turn: int) -> str:
    """One of the path's low lamps; `turn`, when it swells as the light goes from the library to the cabins (site.css)."""
    return (f'<g class="turn turn-{turn}">{landscape.glow(x, GROUND - 33, 40)}</g>' + box(x - 1.8, GROUND - 24, 3.6, 24) + box(x - 6.5, GROUND - 42, 13, 18, "s-window", 2)
            + shape([(x - 10, GROUND - 41), (x - 4, GROUND - 49), (x + 4, GROUND - 49), (x + 10, GROUND - 41)]) + box(x - 8, GROUND - 26, 16, 4))


def library(x: float) -> str:
    """The house that keeps the games: a long window, the games on their shelves behind it. 150 wide from `x`."""
    wall = GROUND - 62
    shelf = wall + 34
    spines = box(x + 24, shelf, 80, 3) + "".join(box(x + 31 + at_, shelf - tall, wide, tall) for at_, wide, tall in (
        (0, 7, 19), (9, 7, 15), (18, 9, 21), (38, 7, 17), (47, 8, 21), (57, 7, 14)))
    return (landscape.glow(x + 64, wall + 26, 96) + landscape.smoke(x + 115, wall - 66) + box(x + 108, wall - 64, 15, 46) + box(x + 10, wall, 130, 62)
            + box(x + 24, wall, 80, 42, "s-window") + spines
            + shape([(x - 6, wall + 5), (x + 75, wall - 48), (x + 156, wall + 5), (x + 151, wall + 12), (x + 75, wall - 38), (x - 1, wall + 12)], "s-build-2")
            + shape([(x + 6, wall + 8), (x + 75, wall - 38), (x + 144, wall + 8)])
            + box(x + 114, wall + 18, 17, 44, "s-build-2"))


def cabin(x: float, height: float, lit: float = 1) -> str:
    """A house where one plays: a roof down to the ground, one tall window. `x` is its middle."""
    half = height * 0.56
    top = GROUND - height
    w, sill = height * 0.17 * lit, GROUND - height * 0.2
    head = top + height * 0.42
    return (landscape.glow(x, GROUND - height * 0.4, height * 0.75)
            + shape([(x, top - 7), (x + half + 7, GROUND), (x - half - 7, GROUND)], "s-build-2")
            + shape([(x, top + 5), (x + half - 3, GROUND), (x - half + 3, GROUND)])
            + shape([(x, head - w * 0.95), (x + w, head + w * 0.7), (x + w, sill), (x - w, sill), (x - w, head + w * 0.7)], "s-window")
            + box(x - 1.5, head - w, 3, sill - head + w) + box(x - w, (head + sill) / 2 + 4, 2 * w, 3))


def html(label: str) -> str:
    pines = "".join(landscape.pine(x, h) for x, h in ((218, 96), (246, 138), (283, 74), (1178, 82), (1207, 128), (1241, 100)))
    wide = (pines + library(322) + "".join(small_lamp(x, turn) for turn, x in enumerate((516, 592, 858, 928), 1)) + cabin(1012, 88) + cabin(1106, 66)
            + lamppost(766))
    phone = (landscape.pine(452, 92) + library(462) + small_lamp(842, 3) + cabin(916, 80) + landscape.pine(980, 104) + lamppost(756))
    return landscape.scene(wide, label, ground=landscape.shore(130, 1310), phone=phone, css="place")
