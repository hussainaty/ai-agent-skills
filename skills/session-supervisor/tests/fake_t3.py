"""Stand-in for the `t3` CLI used by test_t3_dispatch.py.

Behaves like `t3 thread start ... --worktree BASE --branch B --wait --json`: makes a
real git worktree, applies the edit the brief asks for, and prints T3's JSON shape.
Brief directives: "EDIT <file>: <old> -> <new>", "FAIL", "ASK". Every call is logged.
"""
import json
import os
import re
import subprocess
import sys
import time
import uuid

args = sys.argv[1:]
log = os.environ.get("FAKE_T3_LOG")
stdin = sys.stdin.read() if "-" in args else ""
if log:  # one file per call: parallel appends to a shared file lose lines on Windows
    with open(os.path.join(log, f"{uuid.uuid4().hex}.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"args": args, "stdin": stdin}))
if os.environ.get("FAKE_T3_DOWN"):
    print("No running T3 Code server uses ~/.t3. Start T3 Code, then retry.", file=sys.stderr)
    sys.exit(1)
if args[:2] == ["thread", "list"]:
    print("[]")
    sys.exit(0)
if args[:2] != ["thread", "start"]:
    sys.exit(64)


def flag(name):
    return args[args.index(name) + 1] if name in args else None


branch, base = flag("--branch"), flag("--worktree")
root = os.environ["FAKE_T3_WORKTREES"]
wt = os.path.join(root, branch.replace("/", "-"))
for attempt in range(20):  # parallel calls race on git's lock files; T3's server serializes this itself
    if subprocess.run(["git", "worktree", "add", "-q", "-b", branch, wt, base], capture_output=True).returncode == 0:
        break
    time.sleep(0.2)
else:
    sys.exit("fake t3: could not create worktree")
if "FAIL" in stdin:
    print(json.dumps({"threadId": "t-fail", "status": "failed", "reply": "", "error": "agent error", "output": None}))
    sys.exit(1)
if "ASK" in stdin:
    print(json.dumps({"threadId": "t-ask", "status": "waiting", "reply": "Which file?", "error": None, "output": None}))
    sys.exit(2)
changed = []
for name, old, new in re.findall(r"EDIT (\S+): (.+?) -> (.+)", stdin):
    path = os.path.join(wt, name)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text.replace(old.strip(), new.strip()))
    changed.append(name)
os.makedirs(os.path.join(wt, "__pycache__"), exist_ok=True)  # junk a real test run leaves behind
with open(os.path.join(wt, "__pycache__", "x.pyc"), "wb") as fh:
    fh.write(b"\0junk")
print(json.dumps({"threadId": f"t-{branch}", "status": "completed", "reply": "done", "error": None,
                  "output": {"verdict": "done", "files_changed": changed, "tests_run": [], "evidence": "fake",
                             "open_issues": []}}))
