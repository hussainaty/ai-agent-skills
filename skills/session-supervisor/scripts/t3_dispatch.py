#!/usr/bin/env python3
"""Run worker briefs as parallel T3 Code threads, one git worktree each.

T3 Code (https://t3.codes, MIT) runs Codex, Claude Code and other agents behind one
server. This script drives its `t3 thread start` CLI so a supervisor can hand out
several independent work packages at once and get back only schema-bound results.

  providers [--json]
      Which T3 providers are ready, their usage windows, and the model each tier
      would use now. Read from T3's own status cache (internal format; read defensively).
  run TASKS.json --project DIR [--tier cheap|standard|strong] [--provider ID --model SLUG]
                 [--concurrency 3] [--schema FILE] [--base REV] [--out FILE]
      TASKS.json: [{"id": "fix-parser", "brief": "...", "tier": "cheap", "base": "HEAD"}, ...]
      ("brief_file" may replace "brief"). Each task runs in its own new worktree on
      branch t3/<id>; the brief goes in on stdin. Prints one compact result per task:
      status, schema output, worktree, diffstat.
  apply --project DIR --branch BRANCH
      Apply the worktree's uncommitted and committed changes to the project as an
      unstaged patch (after the supervisor has reviewed the diff).
  cleanup --project DIR --branch BRANCH [--force]
      Remove the worktree and delete its branch. T3 places worktrees under
      ~/.t3/worktrees, so clean up after every merge.

Exit codes: 0 ok, 1 a task failed, 2 a task waits for user input, 3 no provider
with headroom, 4 T3 server not running, 5 cleanup left a folder T3 still holds. Standard library only.
"""
import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(os.environ.get("T3CODE_HOME", os.path.join(HOME, ".t3")), "caches")
USAGE_LIMIT = 95  # percent; a window at or above this is treated as exhausted
# Preference order; the first ready provider/model with headroom wins. Claude comes first: the
# user has a Claude subscription and no Codex subscription, so Codex is only a fallback while its
# free ChatGPT allowance has headroom.
TIERS = {
    "cheap": [("claudeAgent", "claude-haiku-5-5"), ("claudeAgent", "claude-sonnet-5-5"), ("codex", "gpt-5.6-luna")],
    "standard": [("claudeAgent", "claude-sonnet-5-5"), ("codex", "gpt-6-luna")],
    "strong": [("claudeAgent", "claude-opus-5-5"), ("codex", "gpt-6-luna")],
}
DEFAULT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["done", "blocked", "failed"]},
        "files_changed": {"type": "array", "items": {"type": "string"}},
        "tests_run": {"type": "array", "items": {"type": "object", "properties": {
            "command": {"type": "string"}, "result": {"type": "string"}},
            "required": ["command", "result"], "additionalProperties": False}},
        "evidence": {"type": "string"},
        "open_issues": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "files_changed", "tests_run", "evidence", "open_issues"],
    "additionalProperties": False,
}
BRIEF_FOOTER = ("\n\nRules: work only inside this worktree; do not commit, push, install global "
                "packages or touch secrets. Run the tests named above, fix failures, rerun. "
                "Reply with the required JSON only.")
EXCLUDE = [":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/*.pyc", ":(exclude,glob)**/node_modules/**",
           ":(exclude,glob)**/.pytest_cache/**", ":(exclude,glob)**/dist/**", ":(exclude,glob)**/build/**"]
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,48}$")
REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/~-]{0,199}$")  # no ^: cmd.exe escape character
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}$")
UNSAFE_RE = re.compile(r'[&|%^<>"\r\n]')
STALE_SECONDS = 3600


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def t3_command():
    explicit = os.environ.get("T3_BIN")
    candidates = [explicit] if explicit else [os.path.join(HOME, ".t3", "bin", "t3.cmd" if os.name == "nt" else "t3"),
                                              shutil.which("t3")]
    for c in candidates:
        if c and os.path.exists(c):
            return [sys.executable, c] if c.endswith(".py") else [c]
    raise SystemExit("t3 CLI not found: open T3 Code once, or set T3_BIN")


def t3(args, stdin=None, timeout=3600, cwd=None):
    p = subprocess.run(t3_command() + args, input=stdin, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def git(project, *args, check=True):
    p = subprocess.run(["git", "-C", project] + list(args), capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if check and p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


# ------------------------------------------------------------------ providers

def provider_status(cache_dir=None):
    cache_dir = cache_dir or CACHE_DIR
    status = {}
    for name in ("codex", "claudeAgent"):
        d = read_json(os.path.join(cache_dir, f"{name}.json"), {}) or {}
        windows = (d.get("usageLimits") or {}).get("windows") or []
        used = [w.get("usedPercent") for w in windows if isinstance(w, dict) and isinstance(w.get("usedPercent"), (int, float))]
        status[d.get("instanceId") or name] = {
            "ready": d.get("status") == "ready" and d.get("enabled", True) and (d.get("auth") or {}).get("status") == "authenticated",
            "models": [m.get("slug") for m in d.get("models", []) if isinstance(m, dict)],
            "usage": [{k: w.get(k) for k in ("label", "usedPercent", "resetsAt") if k in w} for w in windows if isinstance(w, dict)],
            "headroom": not used or max(used) < USAGE_LIMIT,
            "checked_at": d.get("checkedAt"),
            "stale": cache_age(d.get("checkedAt")) > STALE_SECONDS,
        }
    return status


def cache_age(stamp):
    """Seconds since T3 last refreshed this provider's status; infinite when unknown."""
    import datetime
    try:
        when = datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return (datetime.datetime.now(datetime.timezone.utc) - when).total_seconds()
    except ValueError:
        return float("inf")


def choose(tier, status):
    for provider, model in TIERS[tier]:
        s = status.get(provider)
        if s and s["ready"] and s["headroom"] and model in s["models"]:
            return provider, model
    return None


# ------------------------------------------------------------------ run

def server_up(project):
    code, out, err = t3(["thread", "list", "--project", project, "--json"], timeout=60, cwd=project)
    return "No running T3 Code server" not in (out + err)


def worktree_for(project, branch):
    path = None
    for line in git(project, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def run_task(task, project, schema_path, args, status):
    tid = task["id"]
    branch = f"t3/{tid}"
    if args.provider:
        provider, model = args.provider, args.model
    else:
        picked = choose(task.get("tier", args.tier), status)
        if not picked:
            return {"id": tid, "status": "no_provider", "error": f"no ready provider with headroom for tier {task.get('tier', args.tier)}"}
        provider, model = picked
    brief = task.get("brief")
    if brief is None:
        with open(task["brief_file"], encoding="utf-8") as fh:
            brief = fh.read()
    cmd = ["thread", "start", ".", "-", "--title", f"worker: {tid}", "--provider", provider, "--model", model,
           "--worktree", task.get("base", args.base), "--branch", branch, "--output-schema", task.get("schema", schema_path),
           "--wait", "--json"]
    code, out, err = t3(cmd, stdin=brief + BRIEF_FOOTER, timeout=args.timeout, cwd=project)
    result = {"id": tid, "provider": provider, "model": model, "branch": branch, "exit": code}
    try:
        data = json.loads(out[out.index("{"):]) if "{" in out else {}
    except ValueError:
        data = {}
    state = "waiting_for_input" if code == 2 else (data.get("status") or ("failed" if code else "unknown"))
    result.update(status=state,
                  thread=data.get("threadId"), output=data.get("output"), error=data.get("error") or (err.strip()[-400:] or None))
    wt = worktree_for(project, branch)
    result["worktree"] = wt
    if wt:
        git(wt, "add", "-A", "--intent-to-add", ".", check=False)  # count new files too
        stat = git(wt, "diff", "--stat", task.get("base", args.base), "--", ".", *EXCLUDE, check=False).strip().splitlines()
        result["diffstat"] = stat[-1] if stat else "no changes"
    return result


def cmd_run(args):
    project = os.path.abspath(args.project)
    tasks = read_json(args.tasks)
    if not isinstance(tasks, list) or not tasks:
        raise SystemExit("TASKS.json must be a non-empty list")
    for t in tasks:
        if not isinstance(t, dict) or not ID_RE.match(str(t.get("id", ""))):
            raise SystemExit(f"task id must match {ID_RE.pattern}: {t!r}")
        if ("brief" in t) == ("brief_file" in t):
            raise SystemExit(f"task {t['id']}: give exactly one of brief / brief_file")
        if t.get("tier", args.tier) not in TIERS:
            raise SystemExit(f"task {t['id']}: unknown tier")
        # values below reach t3.cmd's command line, where cmd.exe interprets & | % ^ < > "
        if not REF_RE.match(str(t.get("base", args.base))):
            raise SystemExit(f"task {t['id']}: base must be a plain git ref matching {REF_RE.pattern}")
        schema = t.get("schema")
        if schema is not None and (not os.path.isfile(schema) or UNSAFE_RE.search(schema)):
            raise SystemExit(f"task {t['id']}: schema must be an existing file path without & | % ^ < > \"")
    if not REF_RE.match(args.base):
        raise SystemExit(f"--base must be a plain git ref matching {REF_RE.pattern}")
    if args.schema and (not os.path.isfile(args.schema) or UNSAFE_RE.search(args.schema)):
        raise SystemExit("--schema must be an existing file path without & | % ^ < > \"")
    if args.provider and not (ID_RE.match(args.provider) and MODEL_RE.match(args.model or "")):
        raise SystemExit("--provider/--model contain unexpected characters")
    if len({t["id"] for t in tasks}) != len(tasks):
        raise SystemExit("task ids must be unique")
    if bool(args.provider) != bool(args.model):
        raise SystemExit("--provider and --model go together")
    if not server_up(project):
        print("T3 Code server is not running: open the T3 Code app, or run `t3 serve --host 127.0.0.1 --no-browser`.",
              file=sys.stderr)
        return 4
    status = provider_status()
    schema_path = args.schema
    tmp = None
    if not schema_path:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(DEFAULT_SCHEMA, tmp)
        tmp.close()
        schema_path = tmp.name
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
            results = list(pool.map(lambda t: run_task(t, project, schema_path, args, status), tasks))
    finally:
        if tmp:
            os.unlink(tmp.name)
    report = {"project": project, "results": results}
    stale = sorted({r["provider"] for r in results if status.get(r.get("provider"), {}).get("stale")})
    if stale:
        report["warning"] = f"usage data for {', '.join(stale)} was over an hour old when the model was picked"
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    states = {r["status"] for r in results}
    if "waiting_for_input" in states:
        return 2
    if states == {"no_provider"}:
        return 3
    return 0 if states == {"completed"} else 1


# ------------------------------------------------------------------ apply / cleanup

def cmd_apply(args):
    """Bring the worker's files into the project, unstaged.

    Uses git's own checkout (correct line-ending conversion) instead of a text patch.
    A file the project also changed since the worktree's base gets a 3-way merge.
    """
    project = os.path.abspath(args.project)
    wt = worktree_for(project, args.branch)
    if not wt:
        raise SystemExit(f"no worktree for branch {args.branch}")
    base = git(project, "merge-base", "HEAD", args.branch).strip()
    git(wt, "add", "-A", "--", ".", *EXCLUDE)
    tree = git(wt, "write-tree").strip()
    changes = [l.split("	") for l in git(project, "diff", "--name-status", "--no-renames", base, tree, "--", ".",
                                              *EXCLUDE).splitlines() if l]
    if not changes:
        print("nothing to apply")
        return 0
    applied, merged, conflicts = [], [], []
    for status, path in changes:
        full = os.path.join(project, path)
        base_blob = git(project, "rev-parse", "--verify", "-q", f"{base}:{path}", check=False).strip()
        here = git(project, "hash-object", "--", path, check=False).strip() if os.path.exists(full) else ""
        if here == base_blob:  # project untouched since base: take the worker's version as is
            if status == "D":
                os.remove(full)
            else:
                git(project, "checkout", tree, "--", path)
                git(project, "restore", "--staged", "--", path, check=False)
            applied.append(path)
            continue
        if status == "D" or not base_blob or not here:
            conflicts.append(f"{path} (changed on both sides; resolve by hand)")
            continue
        with open(full, "rb") as fh:
            crlf = b"\r\n" in fh.read()
        ours_blob = git(project, "hash-object", "-w", "--", path).strip()  # clean (normalized) copy of the project file
        with tempfile.TemporaryDirectory() as tmp:
            parts = {}
            for name, spec in (("ours", ours_blob), ("base", f"{base}:{path}"), ("theirs", f"{tree}:{path}")):
                parts[name] = os.path.join(tmp, name)
                with open(parts[name], "w", encoding="utf-8", newline="") as fh:
                    fh.write(git(project, "show", spec))
            code = subprocess.run(["git", "merge-file", "-L", "project", "-L", "base", "-L", "worker", parts["ours"],
                                   parts["base"], parts["theirs"]], capture_output=True).returncode
            if code == 0:  # write back only a clean merge, in the file's own line endings
                with open(parts["ours"], encoding="utf-8", newline="") as fh:
                    text = fh.read().replace("\r\n", "\n")
                with open(full, "w", encoding="utf-8", newline="") as fh:
                    fh.write(text.replace("\n", "\r\n") if crlf else text)
        (merged if code == 0 else conflicts).append(path if code == 0 else f"{path} (overlapping edits; project file left unchanged)")
    print(json.dumps({"applied": applied, "merged": merged, "conflicts": conflicts}, indent=2))
    return 0 if not conflicts else 1


def cmd_cleanup(args):
    project = os.path.abspath(args.project)
    wt = worktree_for(project, args.branch)
    if wt:
        dirty = git(wt, "status", "--porcelain", check=False).strip()
        if dirty and not args.force:
            print(f"worktree {wt} has changes; apply them first or pass --force", file=sys.stderr)
            return 1
        git(project, "worktree", "remove", "--force", wt, check=False)
    git(project, "worktree", "prune", check=False)
    git(project, "branch", "-D", args.branch, check=False)
    left = wt and os.path.isdir(wt)
    if left:
        shutil.rmtree(wt, ignore_errors=True)
        left = os.path.isdir(wt)
    if left:
        print(f"branch {args.branch} removed; folder {wt} is still locked (T3 holds it while its thread is open). "
              "Close or archive the thread in T3, or rerun cleanup after T3 closes.", file=sys.stderr)
        return 5
    print(f"removed {wt or '(no worktree)'} and branch {args.branch}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pr = sub.add_parser("providers")
    pr.add_argument("--json", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("tasks")
    r.add_argument("--project", required=True)
    r.add_argument("--tier", default="standard", choices=sorted(TIERS))
    r.add_argument("--provider")
    r.add_argument("--model")
    r.add_argument("--concurrency", type=int, default=3)
    r.add_argument("--schema")
    r.add_argument("--base", default="HEAD")
    r.add_argument("--timeout", type=float, default=3600)
    r.add_argument("--out")
    a = sub.add_parser("apply")
    a.add_argument("--project", required=True)
    a.add_argument("--branch", required=True)
    c = sub.add_parser("cleanup")
    c.add_argument("--project", required=True)
    c.add_argument("--branch", required=True)
    c.add_argument("--force", action="store_true")
    args = p.parse_args(argv)
    if args.cmd == "providers":
        status = provider_status()
        picks = {tier: choose(tier, status) for tier in TIERS}
        if args.json:
            print(json.dumps({"providers": status, "tiers": picks}, indent=2))
        else:
            for name, s in status.items():
                usage = ", ".join(f"{u.get('label')} {u.get('usedPercent')}%" for u in s["usage"]) or "no usage data"
                note = f"; STALE (checked {s['checked_at']}; open T3 to refresh)" if s["stale"] else ""
                print(f"{name}: {'ready' if s['ready'] else 'not ready'}; {usage}; headroom={s['headroom']}{note}")
            for tier, pick in picks.items():
                print(f"  {tier}: {'/'.join(pick) if pick else 'NONE AVAILABLE'}")
        return 0
    return {"run": cmd_run, "apply": cmd_apply, "cleanup": cmd_cleanup}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
