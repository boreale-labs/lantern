#!/usr/bin/env python3
"""The CI's job summaries (.github/workflows/), as Markdown on stdout, in the
layout of the layout check's (library/boreale-site/tools/layout_summary.py):
read on a phone, so the verdict and what failed first, as short lists, and the
numbers last. Standard library only.

    tools/ci_summary.py tests <junit.xml> [--suite <label> <output.txt>]...
    tools/ci_summary.py run <results.txt>

`tests`: the unit tests' JUnit report (pytest --junitxml) and what
conformance/run.py printed for each server it was run against. A missing file
is a step that stopped before the end, and fails the verdict.
`run`: ci-ok's lines, "ok <job>: <result>, expected <result>".
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SHOWN = 10      # failures listed before the rest is folded
SLOWEST = 5
TOTALS = re.compile(r"^(\d+) passed, (\d+) failed, (\d+) warning\(s\), (\d+) skipped")


def code(text):
    """In a code span: a test's own words are not Markdown."""
    return "`" + " ".join(text.split()).replace("`", "'") + "`"


def minutes(seconds):
    seconds = round(seconds)
    return f"{seconds // 60} min {seconds % 60:02d} s" if seconds >= 60 else f"{seconds} s"


def folded(title, lines):
    return [f"<details><summary>{title}</summary>", "", *lines, "", "</details>", ""]


def short_list(lines, what):
    out = lines[:SHOWN] + [""]
    if len(lines) > SHOWN:
        out += folded(f"{len(lines) - SHOWN} more {what}", lines[SHOWN:])
    return out


def unit_tests(path):
    """(passed, skipped, failures, cases, seconds), or None for a report that is not there or not whole."""
    try:
        root = ET.parse(path).getroot()      # written by this job's own pytest
    except (OSError, ET.ParseError):
        return None
    suites = [root] if root.tag == "testsuite" else list(root)
    cases, failures, skipped = [], [], 0
    for case in (c for s in suites for c in s.iter("testcase")):
        name = f"{case.get('classname', '')}.{case.get('name', '')}".strip(".")
        cases.append((float(case.get("time") or 0), name))
        bad = case.find("failure")
        bad = case.find("error") if bad is None else bad
        if bad is not None:
            failures.append((name, (bad.get("message") or "").split("\n")[0][:200]))
        elif case.find("skipped") is not None:
            skipped += 1
    # A test with several failed subtests, or failing again at its cleanup, is listed once.
    failures = list(dict(failures).items())
    names = {name for _, name in cases}
    passed = len(names) - len(failures) - skipped
    return passed, skipped, failures, cases, sum(float(s.get("time") or 0) for s in suites)


def conformance(path):
    """(passed, failed, warnings, skipped, [FAIL lines]), or None for a run that did not reach its totals."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    totals = next((m for m in map(TOTALS.match, reversed(lines)) if m), None)
    if totals is None:
        return None
    return (*map(int, totals.groups()), [line[4:].strip() for line in lines if line.startswith("FAIL ")])


def tests_summary(junit, suites):
    unit = unit_tests(junit)
    runs = [(label, conformance(path)) for label, path in suites]
    unit_failed = len(unit[2]) if unit else 0
    suite_failed = sum(r[1] for _, r in runs if r)
    stopped = ([] if unit else ["the unit tests"]) + [label for label, r in runs if not r]
    if unit_failed or suite_failed:
        parts = ([f"{unit_failed} unit test{'s' if unit_failed > 1 else ''}"] if unit_failed else []) \
            + ([f"{suite_failed} conformance check{'s' if suite_failed > 1 else ''}"] if suite_failed else [])
        head = f"## ❌ Tests: {' and '.join(parts)} failed"
    elif stopped:
        head = f"## ❌ Tests: {stopped[0]} did not finish"
    else:
        head = f"## ✅ Tests: {unit[0]} passed, conformance without a failure"
    out = [head, ""]
    if unit_failed:
        out += short_list([f"- {code(name)}" + (f" · {code(why)}" if why else "") for name, why in unit[2]], "tests")
    for label, run in runs:
        if run and run[1]:
            out += [f"**Conformance, {label}**", ""] + short_list([f"- {code(line)}" for line in run[4]], "checks")
    if stopped:
        out += [f"Did not finish: {', '.join(stopped)}. See the job's log.", ""]
    done = [(label, run) for label, run in runs if run]
    if done:
        out += ["| Conformance | Passed | Skipped |", "|---|---:|---:|"]
        out += [f"| {label} | {run[0]} | {run[3]} |" for label, run in done] + [""]
        warned = sum(run[2] for _, run in done)
        if warned:
            out += [f"⚠️ {warned} conformance warning{'s' if warned > 1 else ''}: see the job's log.", ""]
    if unit:
        passed, skipped, _, cases, seconds = unit
        slowest = sorted(cases, reverse=True)[:SLOWEST]
        out += folded("Slowest tests", [f"- {minutes(t)} · {code(name)}" for t, name in slowest])
        out += [f"<sub>{passed} unit test{'' if passed == 1 else 's'} passed · {skipped} skipped · {minutes(seconds)}</sub>", ""]
    return "\n".join(out)


def run_summary(results):
    rows = [m.groups() for m in (re.match(r"^(ok|FAILED) ([\w-]+): (\w+), expected (\w+)$", line)
                                 for line in results.splitlines()) if m]
    failed = [row for row in rows if row[0] != "ok"]
    if not rows:
        head = "## ❌ CI: no result read"
    elif failed:
        head = f"## ❌ CI: {', '.join(row[1] for row in failed)} did not pass"
    else:
        head = "## ✅ CI: every check passed"
    out = [head, ""]
    out += [f"- **{job}**: {result}, expected {expected}" for _, job, result, expected in failed]
    if failed:
        out.append("")
    ran = [job for verdict, job, result, _ in rows if verdict == "ok" and result == "success"]
    idle = [job for verdict, job, result, _ in rows if verdict == "ok" and result == "skipped"]
    facts = ([f"passed: {', '.join(ran)}"] if ran else []) + ([f"nothing to check: {', '.join(idle)}"] if idle else [])
    if facts:
        out += [f"<sub>{' · '.join(facts)}</sub>", ""]
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description="The CI's job summaries.")
    commands = parser.add_subparsers(dest="command", required=True)
    tests = commands.add_parser("tests")
    tests.add_argument("junit")
    tests.add_argument("--suite", nargs=2, action="append", default=[], metavar=("LABEL", "OUTPUT"))
    commands.add_parser("run").add_argument("results")
    options = parser.parse_args(argv)
    if options.command == "tests":
        text = tests_summary(options.junit, options.suite)
    else:
        path = Path(options.results)
        text = run_summary(path.read_text(encoding="utf-8") if path.is_file() else "")
    sys.stdout.write(text + "\n")


if __name__ == "__main__":
    main()
