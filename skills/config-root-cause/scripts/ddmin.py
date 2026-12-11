#!/usr/bin/env python3
"""Find the smallest set of non-code changes that fixes one failing check.

Delta debugging (Zeller & Hildebrandt, TSE 2002, "Simplifying and Isolating
Failure-Inducing Input"): start from the failing state, revert subsets of the
candidate changes to their known-good values in a throwaway copy, run the
check, and narrow down to a 1-minimal set: reverting all of it passes, and
dropping any single member from it no longer passes.

Candidate kinds (JSON list under "candidates"):
  {"id": "...", "kind": "file",  "path": "rel/path", "good": "<full good text>"}
  {"id": "...", "kind": "file",  "path": "...", "good": "...", "split": true}
        -> expanded into one candidate per changed hunk of that file
  {"id": "...", "kind": "delete", "path": "rel/path"}       (good state: file absent)
  {"id": "...", "kind": "env",   "name": "VAR", "good": "value" | null}  (null = unset)

Usage:
  python ddmin.py run CANDIDATES.json --workdir DIR --check "CMD"
                  [--repeat N] [--timeout S] [--ignore PAT ...] [--singles] [--out REPORT.json]
Exit code: 0 minimal set found, 2 preconditions failed, 3 check is flaky.
The workdir itself is never modified; every trial runs in a temporary copy.
"""
import argparse
import difflib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

DEFAULT_IGNORE = [".git", "node_modules", "__pycache__", ".venv", "venv", ".tox", "dist", "build"]


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_text(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def expand(candidates, workdir):
    """Split file candidates marked split=true into per-hunk candidates."""
    out = []
    for c in candidates:
        if c.get("kind") == "file" and c.get("split"):
            target = os.path.join(workdir, c["path"])
            bad = load_text(target).splitlines(keepends=True) if os.path.exists(target) else []
            good = c["good"].splitlines(keepends=True)
            ops = []
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, bad, good, autojunk=False).get_opcodes():
                if tag == "equal":
                    continue
                if tag == "replace" and i2 - i1 == j2 - j1:  # same-size block: one candidate per line
                    ops += [(tag, i1 + k, i1 + k + 1, j1 + k, j1 + k + 1) for k in range(i2 - i1)]
                else:
                    ops.append((tag, i1, i2, j1, j2))
            if len(ops) <= 1:
                out.append({k: v for k, v in c.items() if k != "split"})
                continue
            for n, op in enumerate(ops, 1):
                tag, i1, i2, j1, j2 = op
                out.append({"id": f"{c['id']}#{n}", "kind": "hunk", "path": c["path"], "op": [i1, i2, j1, j2],
                            "line": i1 + 1, "good_lines": good[j1:j2]})
        else:
            out.append(c)
    ids = [c["id"] for c in out]
    if len(ids) != len(set(ids)):
        raise SystemExit("candidate ids must be unique")
    return out


def apply(trial_dir, selected, env):
    """Revert the selected candidates to their good state inside trial_dir."""
    hunks = {}
    for c in selected:
        kind = c["kind"]
        if kind == "env":
            if c.get("good") is None:
                env.pop(c["name"], None)
            else:
                env[c["name"]] = str(c["good"])
        elif kind == "file":
            path = os.path.join(trial_dir, c["path"])
            os.makedirs(os.path.dirname(path) or trial_dir, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(c["good"])
        elif kind == "delete":
            path = os.path.join(trial_dir, c["path"])
            if os.path.exists(path):
                os.remove(path)
        elif kind == "hunk":
            hunks.setdefault(c["path"], []).append(c)
        else:
            raise SystemExit(f"unknown candidate kind: {kind!r}")
    for rel, items in hunks.items():
        path = os.path.join(trial_dir, rel)
        bad = load_text(path).splitlines(keepends=True) if os.path.exists(path) else []
        result, pos = [], 0
        for c in sorted(items, key=lambda h: h["op"][0]):
            i1, i2 = c["op"][0], c["op"][1]
            result += bad[pos:i1] + c["good_lines"]
            pos = i2
        result += bad[pos:]
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write("".join(result))


class Runner:
    def __init__(self, workdir, check, candidates, repeat=1, timeout=300, ignore=None):
        self.workdir, self.check, self.cands = workdir, check, candidates
        self.repeat, self.timeout = repeat, timeout
        self.ignore = shutil.ignore_patterns(*(ignore if ignore is not None else DEFAULT_IGNORE))
        self.cache, self.trials, self.flaky = {}, [], []

    def test(self, subset):
        """True when reverting exactly `subset` makes the check pass."""
        key = frozenset(c["id"] for c in subset)
        if key in self.cache:
            return self.cache[key]
        results = []
        for _ in range(self.repeat):
            tmp = tempfile.mkdtemp(prefix="ddmin-")
            try:
                trial = os.path.join(tmp, "w")
                shutil.copytree(self.workdir, trial, ignore=self.ignore)
                env = dict(os.environ)
                apply(trial, subset, env)
                start = time.time()
                try:
                    proc = subprocess.run(self.check, shell=True, cwd=trial, env=env, timeout=self.timeout,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    results.append(proc.returncode == 0)
                except subprocess.TimeoutExpired:
                    results.append(False)
                elapsed = round(time.time() - start, 3)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        passed = all(results)
        if len(set(results)) > 1:
            self.flaky.append(sorted(key))
        self.cache[key] = passed
        self.trials.append({"reverted": sorted(key), "passed": passed, "runs": results, "seconds": elapsed})
        return passed


def ddmin(items, test):
    """Return a 1-minimal sublist of items for which test() holds (test(items) must hold)."""
    c, n = list(items), 2
    while len(c) >= 2:
        size = len(c)
        chunks = [c[i * size // n:(i + 1) * size // n] for i in range(n)]
        chunks = [ch for ch in chunks if ch]
        for ch in chunks:
            if test(ch):
                c, n = ch, 2
                break
        else:
            for ch in chunks:
                comp = [x for x in c if x not in ch]
                if comp and test(comp):
                    c, n = comp, max(n - 1, 2)
                    break
            else:
                if n >= len(c):
                    break
                n = min(len(c), 2 * n)
    if len(c) == 1 and test([]):
        return []
    return c


def run(args):
    spec = read_json(args.candidates)
    workdir = os.path.abspath(args.workdir)
    cands = expand(spec["candidates"] if isinstance(spec, dict) else spec, workdir)
    runner = Runner(workdir, args.check, cands, args.repeat, args.timeout, args.ignore)
    report = {"workdir": workdir, "check": args.check, "candidates": [c["id"] for c in cands]}
    base_fails = not runner.test([])
    all_fixes = runner.test(cands)
    report["preconditions"] = {"failing_state_fails": base_fails, "reverting_all_passes": all_fixes}
    if runner.flaky:
        report.update(status="flaky", flaky=runner.flaky, trials=runner.trials)
        return report, 3
    if not (base_fails and all_fixes):
        report["status"] = "preconditions_failed"
        report["hint"] = ("check already passes: nothing to isolate" if not base_fails else
                          "reverting every candidate does not fix it: cause is outside the candidates (code or unlisted setting)")
        report["trials"] = runner.trials
        return report, 2
    minimal = ddmin(cands, runner.test)
    if args.singles:
        report["singles"] = {c["id"]: runner.test([c]) for c in cands}
    report.update(status="isolated" if not runner.flaky else "flaky",
                  minimal=[{k: c[k] for k in ("id", "kind", "path", "name", "line") if k in c} for c in minimal],
                  trial_count=len(runner.trials), trials=runner.trials)
    if runner.flaky:
        report["flaky"] = runner.flaky
        return report, 3
    return report, 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("candidates")
    r.add_argument("--workdir", required=True)
    r.add_argument("--check", required=True)
    r.add_argument("--repeat", type=int, default=1, help="runs per trial; disagreeing runs mark the check flaky")
    r.add_argument("--timeout", type=float, default=300)
    r.add_argument("--ignore", nargs="*", default=None, help="copy-ignore patterns (default: VCS, deps, caches)")
    r.add_argument("--singles", action="store_true", help="also measure each candidate reverted alone")
    r.add_argument("--out")
    args = p.parse_args(argv)
    report, code = run(args)
    text = json.dumps(report, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    summary = {k: report[k] for k in ("status", "preconditions", "minimal", "trial_count", "hint", "flaky", "singles") if k in report}
    print(json.dumps(summary, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
