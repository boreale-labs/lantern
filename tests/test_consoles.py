"""The console a package is made for (SPEC.md § 6.1, § 8.2, Annex A.1): its test vectors, the reference server and the
suite, which fails the servers that guess it.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import base64
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
import library
from test_account import Case, quietly
from test_conformance import run_suite

from server import lantern_server as ls
from server import nro

V1 = "/api/lantern/v1"
VECTORS = json.loads((ROOT / "vectors" / "consoles.json").read_text(encoding="utf-8"))


class Vectors(unittest.TestCase):
    def test_programs(self):
        """L-6.1-10: what a program states, read by the client's code and by the server's."""
        for c in VECTORS["programs"]:
            head = base64.b64decode(c["head"])
            self.assertEqual((client.program_console(head), nro.built_for(head)), (c["console"],) * 2, c["name"])
            for n in range(len(head)):      # cut anywhere, nothing raised and no other console read
                self.assertIn(client.program_console(head[:n]), (None, c["console"]))
                self.assertIn(nro.built_for(head[:n]), (None, c["console"]))

    def test_what_a_client_says(self):
        """L-6.1-12, L-6.1-13, L-6.1-14, L-6.1-15."""
        for c in VECTORS["cases"]:
            self.assertEqual(client.console_check(c["package"], c["device"]), c["before"], c["name"])
            self.assertEqual(client.console_check(c["package"], c["device"], c["file"]), c["after"], c["name"])

    def test_the_package_taken(self):
        """L-8.2-13."""
        for c in VECTORS["picks"]:
            taken = client.pick_for_console(c["entry"], c["device"])
            self.assertEqual((taken["sha256"], client.console_check(taken, c["device"])), (c["takes"], c["says"]), c["name"])

    def test_the_variant_preferred(self):
        """Annex B.15: made for this console, then not said, then for another; without a console, as before."""
        one, two, plain = ({"id": i, "size": s, **more} for i, s, more in (
            ("a_1", 10, {"consoles": ["switch1"]}), ("a_2", 30, {"consoles": ["switch2"]}), ("a_3", 20, {})))
        for console, apps, want in (("switch2", [one, two, plain], "a_2"), ("switch2", [one, plain], "a_3"),
                                    ("switch1", [two, plain, one], "a_1"), (None, [one, two, plain], "a_1")):
            self.assertEqual(client.prefer_variant(apps, console)["id"], want)


class Served(Case):
    def homebrew(self, change=None, files=None):
        """The entry TWINLAMP as a server gives it, its homebrew.json changed by `change`; None when it skips it."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name) / "library" / "homebrew" / "twinlamp"
        folder.mkdir(parents=True)
        for name, data in library.HOMEBREW.items():
            if name.startswith("homebrew/twinlamp/"):
                (folder / Path(name).name).write_bytes(data)
        for name, data in (files or {}).items():
            (folder / name).write_bytes(data)
        meta = json.loads((folder / "homebrew.json").read_text(encoding="utf-8"))
        if change:
            change(meta)
        (folder / "homebrew.json").write_text(json.dumps(meta), encoding="utf-8")
        lib, _ = quietly(ls.Library, folder.parent.parent, Path(tmp.name) / "state.json")
        entry = lib.homebrew.get(("switch", library.TWINLAMP))
        return entry and entry["doc"]

    def test_a_package_per_console(self):
        """L-8.2-10, L-8.2-11, L-8.2-12: the consoles their programs state, each signed, the first one's in `package`."""
        srv = self.running(None)
        doc = self.ok(srv.get(f"{V1}/homebrew/{library.TWINLAMP}"))
        self.assertEqual([p["consoles"] for p in client.packages_of(doc)], [["switch1"], ["switch2"]])
        self.assertNotIn("packages", doc)       # which a released client refuses on a Switch
        for package, console in ((doc["package"], 1), (doc["console_packages"][0], 2)):
            self.assertEqual(srv.get(package["file"])[2], library.TWINLAMP_NROS[console])
        plain = self.ok(srv.get(f"{V1}/homebrew/{library.PAPERLAMP}"))
        self.assertNotIn("consoles", plain["package"])
        page = self.ok(srv.get(f"{V1}/homebrew"))["items"]
        listed = next(e for e in page if e["id"] == library.TWINLAMP)
        self.assertFalse(any("manifest" in p for p in client.packages_of(listed)))

    def test_nothing_is_guessed(self):
        """L-6.1-10: a program that states none gives none, whatever its folder says."""
        def alone(meta):
            for k in ("console_packages", "signature"):
                meta.pop(k)
            meta["consoles"] = ["switch1"]
        for stated, want in ((0, None), (1, ["switch1"]), (2, ["switch2"])):
            data = library.nro("Twin Lamp", "Ines", "2.0.0", console=stated)
            doc = self.homebrew(alone, {"twinlamp.nro": data})
            self.assertEqual(doc["package"].get("consoles"), want)

    def test_a_zip(self):
        """L-8.2-10: the console all its programs state, or none."""
        def zipped(meta):
            for k in ("console_packages", "signature"):
                meta.pop(k)
            meta["file"] = "twinlamp.zip"
        one, two, none = (library.nro("Twin Lamp", "Ines", "2.0.0", console=n) for n in (1, 2, 0))
        for programs, want in (((two, two), ["switch2"]), ((one, two), None), ((two, none), None)):
            data = library.zipped({f"switch/{library.TWINLAMP}/{n}.nro": p for n, p in enumerate(programs)})
            doc = self.homebrew(zipped, {"twinlamp.zip": data})
            self.assertEqual(doc["package"].get("consoles"), want)

    def test_packages_refused(self):
        """L-8.2-11: two for one console, one that states none."""
        self.assertIsNotNone(self.homebrew())
        for stated in (1, 0):
            data = library.nro("Twin Lamp", "Ines", "2.0.0", console=stated)
            self.assertIsNone(self.homebrew(lambda m: m.pop("signature") and m["console_packages"][0].pop("signature"),
                                            {"twinlamp-switch2.nro": data}))

    def test_an_app(self):
        """L-6.1-10, L-6.1-11: what library.json says of the package; a name no profile has, or of a platform that
        names none, is left out."""
        srv = self.running(None)
        apps = self.ok(srv.get(f"{V1}/apps?page_size=100"))["items"]
        self.assertEqual([a["consoles"] for a in apps if "consoles" in a], [["switch2"]])
        meta = json.loads((srv.root / "library.json").read_text(encoding="utf-8"))
        for e in meta["apps"]:
            e["consoles"] = ["switch1", "switch9"] if e.get("platform", "switch") == "switch" else ["switch1"]
        (srv.root / "library.json").write_text(json.dumps(meta), encoding="utf-8")
        lib, _ = quietly(ls.Library, srv.root, srv.state)
        self.assertFalse(any("consoles" in e["doc"] for e in lib.apps.values()))


class Suite(Case):
    def fails(self, change, cid, level="FAIL"):
        class Edited(ls.Handler):
            def homebrew_view(self, entry, full):
                doc = json.loads(json.dumps(super().homebrew_view(entry, full)))
                change(doc)
                return doc
        _, report = run_suite(self.running(None, handler=Edited).url)
        self.assertRegex(report, rf"{level}  § \S+\s+{re.escape(cid)} ", report)

    def test_a_console_guessed(self):
        """L-6.1-10, L-8.2-10."""
        def guess(doc):
            if doc["id"] == library.PAPERLAMP:
                doc["package"]["consoles"] = ["switch1"]
        self.fails(guess, "homebrew.packages")

    def test_a_console_twice(self):
        """L-8.2-11."""
        def twice(doc):
            if "console_packages" in doc:
                doc["package"]["consoles"] = ["switch1", "switch2"]
        self.fails(twice, "homebrew.kinds")

    def test_the_second_console_first(self):
        """L-8.2-12, a SHOULD."""
        def swap(doc):
            if "console_packages" in doc:
                doc["package"], doc["console_packages"] = doc["console_packages"][0], [doc["package"]]
        self.fails(swap, "homebrew.consoles-first", "WARN")

    def test_a_platform_without_consoles(self):
        """L-6.1-11, which the schema holds; a name of no known profile is only warned of."""
        for platform, level, cid in (("android", "FAIL", "apps.pages.name"), ("switch", "WARN", "apps.consoles")):
            srv = self.running(None)
            for e in srv.lib.apps.values():
                if e["doc"]["platform"] == platform:
                    e["doc"]["consoles"] = ["switch9"]
            _, report = run_suite(srv.url)
            self.assertRegex(report, rf"{level}  § \S+\s+{re.escape(cid)} ", report)


if __name__ == "__main__":
    unittest.main()
