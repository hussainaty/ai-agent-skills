import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))

import check_claims  # noqa: E402
import ddmin  # noqa: E402
import envsnap  # noqa: E402

PY = f'"{sys.executable}"'

# Two settings each break the check (timeout < 5, retries == 0), so the minimal
# fix must revert both; three other changed lines are noise. Plus
# MODE=strict from the environment is a separate independent cause.
CHECK = r'''
import os, sys
cfg = {}
for line in open("config.yaml"):
    if ":" in line and not line.startswith(" "):
        k, v = line.split(":", 1); cfg[k.strip()] = v.strip()
t, r = int(cfg["timeout"]), int(cfg["retries"])
if t < 5 or r == 0: sys.exit(1)
if os.environ.get("APP_MODE") == "strict": sys.exit(1)
if "requests==2.0" in open("requirements.txt").read(): sys.exit(1)
'''

GOOD_YAML = "name: demo\ntimeout: 30\nretries: 3\nlog: info\ncolor: blue\n"
BAD_YAML = "name: demo2\ntimeout: 2\nretries: 0\nlog: debug\ncolor: red\n"


def make_project(d, yaml_text=BAD_YAML, reqs="requests==2.31\nflask==3.0\n"):
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "check.py"), "w").write(CHECK)
    open(os.path.join(d, "config.yaml"), "w", newline="").write(yaml_text)
    open(os.path.join(d, "requirements.txt"), "w", newline="").write(reqs)


class DdminCore(unittest.TestCase):
    def test_finds_single_cause(self):
        self.assertEqual(ddmin.ddmin(list("abcdefgh"), lambda s: "e" in s), ["e"])

    def test_finds_interacting_pair(self):
        got = ddmin.ddmin(list(range(10)), lambda s: 3 in s and 8 in s)
        self.assertEqual(sorted(got), [3, 8])

    def test_result_is_one_minimal(self):
        test = lambda s: {1, 4, 6} <= set(s)
        got = ddmin.ddmin(list(range(8)), test)
        self.assertTrue(test(got))
        for x in got:
            self.assertFalse(test([y for y in got if y != x]))


class DdminRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.proj = os.path.join(self.tmp, "proj")
        make_project(self.proj)
        self.before = open(os.path.join(self.proj, "config.yaml")).read()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_cands(self, cands):
        path = os.path.join(self.tmp, "cands.json")
        json.dump({"candidates": cands}, open(path, "w"))
        return path

    def test_isolates_two_interacting_yaml_lines_among_noise(self):
        cands = self.write_cands([{"id": "cfg", "kind": "file", "path": "config.yaml", "good": GOOD_YAML, "split": True},
                                  {"id": "env-color", "kind": "env", "name": "UNRELATED_VAR", "good": None}])
        out = os.path.join(self.tmp, "report.json")
        code = ddmin.main(["run", cands, "--workdir", self.proj, "--check", f"{PY} check.py", "--out", out])
        report = json.load(open(out))
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "isolated")
        lines = sorted(m["line"] for m in report["minimal"])
        self.assertEqual(lines, [2, 3], report["minimal"])  # timeout + retries, not the 3 noise lines
        self.assertEqual(open(os.path.join(self.proj, "config.yaml")).read(), self.before, "workdir must stay untouched")

    def test_env_cause_and_singles_measure(self):
        make_project(self.proj, yaml_text=GOOD_YAML)
        os.environ["APP_MODE"] = "strict"
        try:
            cands = self.write_cands([{"id": "env-mode", "kind": "env", "name": "APP_MODE", "good": None},
                                      {"id": "reqs", "kind": "file", "path": "requirements.txt", "good": "requests==2.31\n"}])
            report, code = ddmin.run(ddmin.main.__globals__["argparse"].Namespace(
                candidates=cands, workdir=self.proj, check=f"{PY} check.py", repeat=1, timeout=60,
                ignore=None, singles=True, out=None))
        finally:
            del os.environ["APP_MODE"]
        self.assertEqual(code, 0)
        self.assertEqual([m["id"] for m in report["minimal"]], ["env-mode"])
        self.assertEqual(report["singles"], {"env-mode": True, "reqs": False})

    def test_cause_outside_candidates_reports_preconditions(self):
        make_project(self.proj, yaml_text=GOOD_YAML, reqs="requests==2.0\n")
        cands = self.write_cands([{"id": "cfg", "kind": "file", "path": "config.yaml", "good": GOOD_YAML}])
        code = ddmin.main(["run", cands, "--workdir", self.proj, "--check", f"{PY} check.py"])
        self.assertEqual(code, 2)

    def test_flaky_check_is_flagged(self):
        flaky = os.path.join(self.tmp, "flaky.py")
        open(flaky, "w").write("import random,sys; sys.exit(random.choice([0,1]))")
        cands = self.write_cands([{"id": "x", "kind": "env", "name": "NOPE", "good": "1"}])
        report, code = ddmin.run(ddmin.main.__globals__["argparse"].Namespace(
            candidates=cands, workdir=self.proj, check=f'{PY} "{flaky}"', repeat=12, timeout=60,
            ignore=None, singles=False, out=None))
        self.assertEqual(code, 3)
        self.assertEqual(report["status"], "flaky")

    def test_delete_candidate(self):
        open(os.path.join(self.proj, "override.yaml"), "w").write("x: 1\n")
        make_project(self.proj, yaml_text=GOOD_YAML)
        check = f'{PY} -c "import os,sys; sys.exit(1 if os.path.exists(\'override.yaml\') else 0)"'
        cands = self.write_cands([{"id": "del", "kind": "delete", "path": "override.yaml"},
                                  {"id": "noise", "kind": "env", "name": "NOPE", "good": "1"}])
        report, code = ddmin.run(ddmin.main.__globals__["argparse"].Namespace(
            candidates=cands, workdir=self.proj, check=check, repeat=1, timeout=60, ignore=None, singles=False, out=None))
        self.assertEqual((code, [m["id"] for m in report["minimal"]]), (0, ["del"]))


class Envsnap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_snapshot_hashes_secrets_and_env_values(self):
        d = os.path.join(self.tmp, "a")
        os.makedirs(os.path.join(d, "node_modules"))
        open(os.path.join(d, "app.yaml"), "w").write("db:\n  host: localhost\n  password: hunter2\nport: 8080\n")
        open(os.path.join(d, ".env"), "w").write("API_KEY=abc123\n")
        open(os.path.join(d, "node_modules", "x.json"), "w").write("{}")
        os.environ["ENVSNAP_TEST_SECRET"] = "s3cr3t-value"
        try:
            snap = envsnap.snapshot(d)
        finally:
            del os.environ["ENVSNAP_TEST_SECRET"]
        text = json.dumps(snap)
        for secret in ("hunter2", "abc123", "s3cr3t-value"):
            self.assertNotIn(secret, text)
        keys = snap["configs"]["app.yaml"]["keys"]
        self.assertEqual(keys["db.host"], "localhost")
        self.assertEqual(keys["port"], "8080")
        self.assertTrue(keys["db.password"].startswith("sha256:"))
        self.assertNotIn("node_modules/x.json", snap["configs"])

    def test_diff_reports_changed_keys(self):
        a = {"tools": {"node": "v20"}, "env": {"X": "sha256:1"}, "configs": {"c.json": {"sha256": "1", "keys": {"p": "1"}}}}
        b = {"tools": {"node": "v22"}, "env": {}, "configs": {"c.json": {"sha256": "2", "keys": {"p": "2"}}}}
        areas = {(c["area"], c["key"]) for c in envsnap.diff(a, b)}
        self.assertEqual(areas, {("tool", "node"), ("env", "X"), ("config-key", "c.json:p")})

    def test_yaml_tab_indentation_is_reported(self):
        # PyYAML (if installed) raises, which parse_keys records; the fallback parser flags the tab itself.
        self.assertIn("__parse_error__", envsnap.parse_keys("x.yaml", "a:\n\tb: 1\n"))

    def test_from_git_emits_only_non_code_candidates(self):
        if not shutil.which("git"):
            self.skipTest("git missing")
        d = os.path.join(self.tmp, "repo")
        make_project(d, yaml_text=GOOD_YAML)
        g = lambda *a: subprocess.run(["git", "-C", d] + list(a), check=True, capture_output=True)
        g("init", "-q")
        g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", ".")
        g("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "good")
        open(os.path.join(d, "config.yaml"), "w", newline="").write(BAD_YAML)
        open(os.path.join(d, "check.py"), "a").write("\n# code change\n")
        open(os.path.join(d, "new.toml"), "w").write("a = 1\n")
        res = envsnap.from_git(d, "HEAD")
        ids = {c["id"]: c["kind"] for c in res["candidates"]}
        self.assertEqual(ids, {"file:config.yaml": "file", "file:new.toml": "delete"})
        cfg = [c for c in res["candidates"] if c["path"] == "config.yaml"][0]
        self.assertEqual(cfg["good"], GOOD_YAML)
        # end to end: git candidates -> ddmin
        cands = os.path.join(self.tmp, "c.json")
        json.dump(res, open(cands, "w"))
        report, code = ddmin.run(ddmin.main.__globals__["argparse"].Namespace(
            candidates=cands, workdir=d, check=f"{PY} check.py", repeat=1, timeout=60, ignore=None, singles=False, out=None))
        self.assertEqual(code, 0, report)
        self.assertTrue(all(m["path"] == "config.yaml" for m in report["minimal"]))


class Claims(unittest.TestCase):
    def test_verifies_rejects_and_corrects(self):
        tmp = tempfile.mkdtemp()
        try:
            open(os.path.join(tmp, "c.yaml"), "w").write("a: 1\nb: 2\ntimeout: 2\n")
            claims = [
                {"id": "ok", "category": "config", "path": "c.yaml", "line": 3, "quote": "timeout: 2"},
                {"id": "moved", "category": "config", "path": "c.yaml", "line": 40, "quote": "a: 1"},
                {"id": "fake", "category": "config", "path": "c.yaml", "line": 1, "quote": "timeout: 9000"},
                {"id": "nofile", "category": "dependency", "path": "missing.txt", "line": 1, "quote": "x"},
                {"id": "escape", "category": "config", "path": "../../etc/passwd", "line": 1, "quote": "root"},
                {"id": "server", "category": "server", "quote": "ulimit -n 256"},
                {"id": "badcat", "category": "vibes", "path": "c.yaml", "quote": "a: 1"},
            ]
            r = check_claims.check(claims, tmp)
            self.assertEqual([c["id"] for c in r["verified"]], ["ok", "moved"])
            self.assertEqual(r["verified"][1]["line"], 1)
            self.assertEqual([c["id"] for c in r["unverified"]], ["server"])
            self.assertEqual(sorted(x["claim"]["id"] for x in r["rejected"]), ["badcat", "escape", "fake", "nofile"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
