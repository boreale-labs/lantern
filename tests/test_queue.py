"""The line for files (SPEC.md § 25): its rules on an invented clock, the reference server, the suite, and its vectors.

    python3 -m unittest discover -s tests

Each test names the requirements it checks (SPEC.md § 3.5).
"""
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "conformance"))

import lantern_client as client
from test_account import Case, device
from test_conformance import run_suite

from server import lantern_server as ls
from server import line

V1 = "/api/lantern/v1"
QUEUE = V1 + "/queue"
CAN_WAIT = {"Lantern-Queue": "?1"}


class Rules(unittest.TestCase):
    def setUp(self):
        self.now, self.told = 1000.0, []

    def line(self, slots=1, **more):
        return line.Line(slots=slots, clock=lambda: self.now, tell=lambda key, hold: self.told.append(key), **more)

    def test_no_line_while_there_is_room(self):
        q = self.line(2)
        self.assertEqual(q.look("a", "lea"), {"state": "free"})
        self.assertIsNone(q.ask("a", "lea"))
        self.assertIsNone(q.ask("b", "ines"))
        self.assertEqual(q.look("a", "lea"), {"state": "turn"})
        self.assertEqual(q.look("c", "mila"), {"state": "full", "position": 1})

    def test_one_place_whatever_is_opened(self):
        """L-25.3-1, L-25.3-2, L-25.2-2: neither more requests nor more looks bring a turn sooner."""
        q = self.line()
        for _ in range(4):
            self.assertIsNone(q.ask("a", "lea"))
        q.look("c", "mila")
        q.ask("b", "ines")
        for _ in range(20):
            self.assertEqual(q.ask("c", "mila")["position"], 2)
        self.assertEqual(len(q.places), 2)
        self.assertEqual(q.ask("b", "ines")["position"], 1)

    def test_a_turn_comes_when_one_is_over(self):
        """L-25.2-5: the next one is told, and nobody takes its turn while it is held."""
        q = self.line()
        q.ask("a", "lea")
        q.ask("b", "ines")
        q.ask("c", "mila")
        q.sent("a")
        self.now += line.IDLE + 1
        q.follow()
        self.assertEqual(self.told, ["b"])
        self.assertEqual(q.ask("c", "mila")["position"], 1)
        self.assertEqual(q.look("b", "ines")["state"], "turn")
        self.assertIsNone(q.ask("b", "ines"))

    def test_a_device_away_keeps_its_place(self):
        """L-25.3-4, L-25.3-5: its turn goes to the next one, and it is served next once back; then it is forgotten."""
        q = self.line()
        q.ask("a", "lea")
        q.ask("asleep", "ines")
        q.ask("c", "mila")
        q.ask("d", "tom")
        q.leave("a")
        self.assertEqual(self.told, ["asleep"])
        self.now += line.HOLD + 1
        self.assertIsNone(q.ask("c", "mila"))
        self.assertEqual(q.ask("asleep", "ines")["position"], 1)
        q.ask("d", "tom")
        q.leave("c")
        self.assertIsNone(q.ask("asleep", "ines"))
        self.now += line.KEEP + 1
        q.follow()
        self.assertEqual(q.places, {})

    def test_no_more_turns_than_there_are(self):
        """One that comes back late, when its turn went to another, waits."""
        q = self.line()
        q.ask("a", "lea")
        q.ask("late", "ines")
        q.ask("c", "mila")
        q.leave("a")
        self.now += line.HOLD + 1
        self.assertIsNone(q.ask("c", "mila"))
        self.assertEqual(q.ask("late", "ines")["state"], "waiting")
        self.assertEqual(len(q.turns), 1)

    def test_accounts_in_turn(self):
        """L-25.3-3: the consoles of one account do not take every turn."""
        q = self.line()
        q.ask("a", "lea")
        for key in ("b1", "b2", "b3"):
            q.ask(key, "ines")
        q.ask("c", "mila")
        q.ask("a2", "lea")
        self.assertEqual([p.key for p in q.order()], ["b1", "c", "b2", "a2", "b3"])

    def test_a_long_turn_ends_when_others_wait(self):
        """L-25.3-7: and not before; it goes on behind them."""
        q = self.line()
        q.ask("a", "lea")
        self.now += line.TURN + 1
        self.assertIsNone(q.ask("a", "lea"))
        q.ask("b", "ines")
        self.assertEqual(q.ask("a", "lea")["position"], 1)
        self.assertIsNone(q.ask("b", "ines"))

    def test_the_wait_told_is_measured(self):
        """L-25.1-7: none before some turns were seen, then what they took."""
        q = self.line()
        for key in "abc":
            q.ask(key, None)
            self.now += 300
            q.leave(key)
        q.ask("d", None)
        self.assertEqual(q.ask("e", None)["wait"], 300)
        self.assertEqual(q.ask("f", None)["wait"], 600)

    def test_priority(self):
        """L-25.4-4: one turn in two at most goes before the others; nobody else is told why (L-25.4-5)."""
        q = self.line(first=lambda account: account.startswith("vip"))
        q.ask("a", "lea")
        for key in ("n1", "n2", "n3"):
            q.ask(key, key)
        for key in ("v1", "v2", "v3"):
            self.assertTrue(q.ask(key, "vip" + key)["priority"])
        self.assertEqual([p.key for p in q.order()], ["v1", "n1", "v2", "n2", "v3", "n3"])
        self.assertNotIn("priority", q.ask("n1", "n1"))
        served = []
        for _ in range(6):
            q.leave((served or ["a"])[-1])
            served.append(self.told[-1])
            self.assertIsNone(q.ask(served[-1], None))
        self.assertEqual(served, ["v1", "n1", "v2", "n2", "v3", "n3"])

    def test_passes(self):
        """L-25.4-1 to L-25.4-3."""
        q = self.line(passes=1)
        q.ask("a", "lea")
        self.assertFalse(q.use_pass("b", "ines"))           # no place
        q.ask("n", "mila")
        q.ask("b", "ines")
        self.assertFalse(q.use_pass("a", "lea"))            # its turn has come
        for _ in range(2):
            self.assertTrue(q.use_pass("b", "ines"))
        self.assertEqual({k: q.look("b", "ines")[k] for k in ("position", "priority", "passes")},
                         {"position": 1, "priority": True, "passes": 0})
        q.leave("b")
        self.assertEqual(q.look("b", "ines")["passes"], 1)
        q.ask("b", "ines")
        q.use_pass("b", "ines")
        q.leave("a")
        self.assertIsNone(q.ask("b", "ines"))
        q.leave("b")
        self.assertIsNone(q.ask("n", "mila"))
        q.ask("b", "ines")
        self.assertFalse(q.use_pass("b", "ines"))           # none left
        self.now += line.WEEK
        self.assertEqual(q.left("ines"), 1)

    def test_a_maintenance_loses_no_place(self):
        """L-25.3-6."""
        q = self.line()
        q.ask("a", "lea")
        q.ask("b", "ines")
        self.now += 3600
        q.rest()
        self.assertEqual(q.ask("c", "mila")["position"], 1)
        self.assertEqual(self.told, ["b"])

    def test_a_thousand_wait(self):
        """It stays light: a tenth of a second at most for an answer, on the slowest machine of the tests."""
        q = self.line(20, passes=2)
        for n in range(1020):
            q.ask(n, f"account {n % 400}")
        began = time.perf_counter()
        for n in range(20, 120):
            q.ask(n, f"account {n % 400}")
        self.assertLess((time.perf_counter() - began) / 100, 0.1)


class Server(Case):
    def full(self, **queue):
        """A server whose one turn is Lea's, whom Mila then waits for."""
        self.srv = self.running(queue={"slots": 1, "passes": 1, **queue})
        self.line = self.srv.server.line
        self.lea, self.mila = (self.srv.pair(name, device(f"{name}'s Switch", "library")) for name in ("lea", "mila"))
        apps = self.ok(self.srv.get(V1 + "/apps", self.lea))["items"]
        self.app = max(apps, key=lambda a: a["size"])
        self.assertEqual(self.ask(self.lea)[0], 206)
        self.key = next(iter(self.line.turns))

    def ask(self, token, method="GET", **headers):
        return self.srv.request(self.app["file"], token, {"Range": "bytes=0-9", **CAN_WAIT, **headers}, method=method)

    def test_off_by_default(self):
        srv = self.running(None)
        self.assertEqual(self.ok(srv.get(V1 + "/"))["features"]["queue"], 0)
        self.assertEqual(srv.get(QUEUE)[0], 404)

    def test_queued(self):
        """L-25.1-1 to L-25.1-4: a file waits, and nothing else does."""
        self.full()
        status, headers, body = self.ask(self.mila, **{"Accept-Language": "fr"})
        doc = json.loads(body)
        self.assertEqual((status, doc["code"], doc["title"], headers["Lantern-Pace"]), (503, "queued", "File d’attente", "busy"))
        self.assertEqual(doc["queue"], {"state": "waiting", "position": 1, "retry": line.NEAR, "keep": line.KEEP, "passes": 1})
        self.assertEqual(headers["Retry-After"], str(line.NEAR))
        self.assertEqual(self.ask(self.mila, "HEAD")[0], 206)
        self.ok(self.srv.get(V1 + "/apps", self.mila))
        self.ok(self.srv.get(V1 + "/grants/sha256/" + self.app["sha256"], self.mila))
        self.assertEqual(self.srv.request(V1 + "/files/none", self.mila, CAN_WAIT)[0], 404)
        self.assertEqual(self.ask("nobody's")[0], 401)
        self.assertEqual(self.ask(self.lea)[0], 206)

    def test_its_routes(self):
        """L-25.2-1 to L-25.2-4, L-25.4-1, L-25.4-2."""
        self.full()
        self.assertEqual(self.ok(self.srv.get(QUEUE, self.mila)), {"schema": 1, "state": "full", "position": 1, "passes": 1})
        self.assertEqual(self.srv.request(QUEUE + "/pass", self.mila, method="PUT")[0], 409)
        self.ask(self.mila)
        for _ in range(2):
            doc = self.ok(self.srv.request(QUEUE + "/pass", self.mila, method="PUT"))
            self.assertEqual((doc["priority"], doc["passes"]), (True, 0))
        for _ in range(2):
            self.assertEqual(self.srv.request(QUEUE, self.mila, method="DELETE")[0], 204)
        status, headers, _ = self.srv.get(QUEUE, self.mila)
        self.assertEqual((status, headers["Cache-Control"]), (200, "no-store"))
        self.assertEqual(self.line.places, {})

    def test_an_older_client(self):
        """L-25.1-5: its bytes come slowly, then at full speed once its turn has come."""
        self.full()
        size = 40 << 10
        self.assertGreater(self.app["size"], 0)
        with mock.patch.object(ls, "QUEUE_SLOW", 8 << 10), mock.patch.object(ls.time, "sleep") as slept:
            slept.side_effect = lambda s: self.line.leave(self.key)
            status, headers, body = self.srv.request(self.app["file"], self.mila, {"Range": f"bytes=0-{size - 1}"})
        self.assertEqual((status, headers["Lantern-Pace"], len(body)), (206, "busy", min(size, self.app["size"])))

    def test_the_event(self):
        """L-25.2-5: the device whose turn has come is told, alone."""
        self.full()
        since = self.ok(self.srv.get(V1 + "/changes", self.mila))["since"]
        self.ask(self.mila)
        self.srv.request(QUEUE, self.lea, method="DELETE")
        after = f"{V1}/changes?since={since}&wait=1"
        self.assertEqual([(e["event"], e["data"]) for e in self.ok(self.srv.get(after, self.mila))["events"]],
                         [("turn", {"schema": 1, "hold": line.HOLD})])
        self.assertEqual(self.ok(self.srv.get(after, self.lea))["events"], [])
        self.assertEqual(self.ask(self.mila)[0], 206)

    def test_a_maintenance_first(self):
        """L-25.1-4."""
        self.full()
        self.srv.server.maintenance.plan(grace=0)
        self.assertEqual(json.loads(self.ask(self.mila)[2])["code"], "maintenance")

    def test_the_suite_while_the_line_is_open(self):
        """The suite's own device waits, and still gets its bytes where it does not say it can."""
        self.full()
        with mock.patch.object(ls, "QUEUE_SLOW", 1 << 30), mock.patch.object(line, "IDLE", 600):
            code, report = run_suite(self.srv.url, "--token", self.mila)
        self.assertEqual([x for x in report.splitlines() if x.startswith("FAIL")], [], report)
        self.assertEqual(code, 0)
        self.assertRegex(report, r"PASS  § 25.1\s+queue.file .*\n?.*waits, place 1")


class Vectors(unittest.TestCase):
    def test_vectors(self):
        """L-25.5-2, L-25.5-5."""
        doc = json.loads((ROOT / "vectors" / "queue.json").read_text(encoding="utf-8"))
        for c in doc["cases"]:
            self.assertEqual(client.read_queue(c["queue"], *([c["retry_after"]] if "retry_after" in c else [])), c["reads"], c["name"])
        for c in doc["ask"]:
            self.assertEqual(client.may_take(client.read_queue(c["queue"]), c["waited"], c["told"]), c["may"], c["name"])


if __name__ == "__main__":
    unittest.main()
