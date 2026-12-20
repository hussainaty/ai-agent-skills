import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import t3_dispatch as td  # noqa: E402

FAKE = os.path.join(HERE, "fake_t3.py")


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(args),
                          check=True, capture_output=True, text=True).stdout


def cache(d, name, status="ready", used=(10,), models=()):
    with open(os.path.join(d, f"{name}.json"), "w", encoding="utf-8") as fh:
        json.dump({"instanceId": name, "status": status, "enabled": True, "auth": {"status": "authenticated"},
                   "models": [{"slug": m} for m in models],
                   "usageLimits": {"windows": [{"label": "w", "usedPercent": u} for u in used]}}, fh)


class Providers(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def test_exhausted_codex_falls_back_to_claude(self):
        cache(self.d, "codex", used=(100,), models=["gpt-6-luna", "gpt-5.6-luna"])
        cache(self.d, "claudeAgent", used=(9, 42), models=["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"])
        s = td.provider_status(self.d)
        self.assertFalse(s["codex"]["headroom"])
        self.assertEqual(td.choose("standard", s), ("claudeAgent", "claude-sonnet-5-5"))
        self.assertEqual(td.choose("cheap", s), ("claudeAgent", "claude-haiku-5-5"))

    def test_claude_first_codex_only_as_fallback(self):
        cache(self.d, "codex", used=(20,), models=["gpt-6-luna", "gpt-5.6-luna"])
        cache(self.d, "claudeAgent", models=["claude-haiku-5-5", "claude-sonnet-5-5"])
        s = td.provider_status(self.d)
        self.assertEqual(td.choose("standard", s), ("claudeAgent", "claude-sonnet-5-5"))
        self.assertEqual(td.choose("cheap", s), ("claudeAgent", "claude-haiku-5-5"))
        cache(self.d, "claudeAgent", used=(97,), models=["claude-haiku-5-5", "claude-sonnet-5-5"])
        self.assertEqual(td.choose("standard", td.provider_status(self.d)), ("codex", "gpt-6-luna"))

    def test_stale_cache_is_flagged(self):
        import datetime
        cache(self.d, "codex", models=["gpt-6-luna"])  # no checkedAt: unknown age
        path = os.path.join(self.d, "claudeAgent.json")
        cache(self.d, "claudeAgent", models=["claude-sonnet-5-5"])
        with open(path) as fh:
            data = json.load(fh)
        data["checkedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        with open(path, "w") as fh:
            json.dump(data, fh)
        s = td.provider_status(self.d)
        self.assertTrue(s["codex"]["stale"])
        self.assertFalse(s["claudeAgent"]["stale"])

    def test_nothing_ready_returns_none_and_bad_cache_is_tolerated(self):
        cache(self.d, "codex", status="error", models=["gpt-6-luna"])
        with open(os.path.join(self.d, "claudeAgent.json"), "w") as fh:
            fh.write("{not json")
        self.assertIsNone(td.choose("strong", td.provider_status(self.d)))


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.proj = os.path.join(self.tmp, "proj")
        os.makedirs(self.proj)
        git(self.proj, "init", "-q", "-b", "main")
        for name, body in (("add.py", "def add(a, b):\n    return a - b\n"),
                           ("mul.py", "# header\ndef mul(a, b):\n    return a + b\n")):
            with open(os.path.join(self.proj, name), "w", newline="") as fh:
                fh.write(body)
        git(self.proj, "add", ".")
        git(self.proj, "commit", "-qm", "init")
        self.log = os.path.join(self.tmp, "calls")
        os.makedirs(self.log)
        self.cache = os.path.join(self.tmp, "cache")
        os.makedirs(self.cache)
        cache(self.cache, "codex", used=(100,), models=["gpt-6-luna"])
        cache(self.cache, "claudeAgent", models=["claude-haiku-5-5", "claude-sonnet-5-5"])
        self.env = {"T3_BIN": FAKE, "FAKE_T3_LOG": self.log, "FAKE_T3_WORKTREES": os.path.join(self.tmp, "wts")}
        self.old_env = {k: os.environ.get(k) for k in list(self.env) + ["FAKE_T3_DOWN"]}
        os.environ.update(self.env)
        self.old_cache, td.CACHE_DIR = td.CACHE_DIR, self.cache
        self.addCleanup(self.restore)

    def restore(self):
        td.CACHE_DIR = self.old_cache
        for k, v in self.old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = td.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def tasks(self, items):
        path = os.path.join(self.tmp, "tasks.json")
        with open(path, "w") as fh:
            json.dump(items, fh)
        return path

    def run_two(self):
        t = self.tasks([{"id": "fix-add", "tier": "cheap", "brief": "EDIT add.py: a - b -> a + b"},
                        {"id": "fix-mul", "brief": "EDIT mul.py: a + b -> a * b"}])
        code, out, _ = self.call("run", t, "--project", self.proj)
        return code, json.loads(out)

    def test_parallel_run_uses_worktrees_schema_stdin_and_picked_models(self):
        code, report = self.run_two()
        self.assertEqual(code, 0, report)
        by_id = {r["id"]: r for r in report["results"]}
        self.assertEqual(by_id["fix-add"]["model"], "claude-haiku-5-5")
        self.assertEqual(by_id["fix-mul"]["model"], "claude-sonnet-5-5")  # default tier: standard
        for r in report["results"]:
            self.assertEqual(r["status"], "completed")
            self.assertEqual(r["output"]["verdict"], "done")
            self.assertIn("1 file changed", r["diffstat"])  # __pycache__ junk excluded
            self.assertTrue(os.path.isdir(r["worktree"]))
        calls = [td.read_json(os.path.join(self.log, name)) for name in os.listdir(self.log)]
        calls = [c for c in calls if c["args"][:2] == ["thread", "start"]]
        self.assertEqual(len(calls), 2)
        for c in calls:
            a = c["args"]
            self.assertEqual(a[:4], ["thread", "start", ".", "-"])
            for f in ("--worktree", "--branch", "--output-schema", "--wait", "--json", "--provider", "--model"):
                self.assertIn(f, a)
            self.assertIn("do not commit, push", c["stdin"])
            self.assertNotIn("EDIT", " ".join(a))  # brief never on the command line

    def test_apply_clean_merge_conflict_and_cleanup(self):
        self.run_two()
        # project changes mul.py away from the worker's edit (clean merge) ...
        with open(os.path.join(self.proj, "mul.py"), "w", newline="") as fh:
            fh.write("# header (edited here)\ndef mul(a, b):\n    return a + b\n")
        code, out, _ = self.call("apply", "--project", self.proj, "--branch", "t3/fix-add")
        self.assertEqual((code, json.loads(out)["applied"]), (0, ["add.py"]))
        code, out, _ = self.call("apply", "--project", self.proj, "--branch", "t3/fix-mul")
        self.assertEqual((code, json.loads(out)["merged"]), (0, ["mul.py"]))
        with open(os.path.join(self.proj, "mul.py")) as fh:
            self.assertEqual(fh.read(), "# header (edited here)\ndef mul(a, b):\n    return a * b\n")
        self.assertFalse(os.path.exists(os.path.join(self.proj, "__pycache__")))
        status = git(self.proj, "status", "--porcelain")
        self.assertIn(" M add.py", status)  # unstaged
        # cleanup refuses a dirty worktree without --force, then removes it
        code, _, err = self.call("cleanup", "--project", self.proj, "--branch", "t3/fix-add")
        self.assertEqual(code, 1)
        code, _, _ = self.call("cleanup", "--project", self.proj, "--branch", "t3/fix-add", "--force")
        self.assertEqual(code, 0)
        self.assertNotIn("t3/fix-add", git(self.proj, "branch"))
        self.assertIsNone(td.worktree_for(self.proj, "t3/fix-add"))

    def test_overlapping_edit_is_reported_and_file_left_alone(self):
        self.run_two()
        mine = "# header\ndef mul(a, b):\n    return b + a  # mine\n"
        with open(os.path.join(self.proj, "mul.py"), "w", newline="") as fh:
            fh.write(mine)
        code, out, _ = self.call("apply", "--project", self.proj, "--branch", "t3/fix-mul")
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(out)["conflicts"]), 1)
        with open(os.path.join(self.proj, "mul.py")) as fh:
            self.assertEqual(fh.read(), mine)

    def test_failed_and_waiting_exit_codes(self):
        t = self.tasks([{"id": "a", "brief": "FAIL"}])
        self.assertEqual(self.call("run", t, "--project", self.proj)[0], 1)
        t = self.tasks([{"id": "b", "brief": "ASK"}, {"id": "c", "brief": "EDIT add.py: a - b -> a + b"}])
        code, out, _ = self.call("run", t, "--project", self.proj)
        self.assertEqual(code, 2)
        self.assertEqual({r["id"]: r["status"] for r in json.loads(out)["results"]}["b"], "waiting_for_input")

    def test_server_down_and_no_provider(self):
        t = self.tasks([{"id": "a", "brief": "x"}])
        os.environ["FAKE_T3_DOWN"] = "1"
        code, _, err = self.call("run", t, "--project", self.proj)
        self.assertEqual(code, 4)
        self.assertIn("not running", err)
        del os.environ["FAKE_T3_DOWN"]
        cache(self.cache, "claudeAgent", used=(99,), models=["claude-sonnet-5-5"])
        self.assertEqual(self.call("run", t, "--project", self.proj)[0], 3)

    def test_rejects_unsafe_ids_and_bad_tasks(self):
        for bad in ([{"id": "a&calc", "brief": "x"}], [{"id": "a", "brief": "x", "brief_file": "y"}],
                    [{"id": "a", "brief": "x"}, {"id": "a", "brief": "y"}], [{"id": "a", "brief": "x", "tier": "huge"}],
                    [{"id": "a", "brief": "x", "base": "HEAD&calc"}], [{"id": "a", "brief": "x", "base": "HEAD^"}],
                    [{"id": "a", "brief": "x", "schema": "missing.json"}]):
            with self.assertRaises(SystemExit):
                self.call("run", self.tasks(bad), "--project", self.proj)


if __name__ == "__main__":
    unittest.main()
