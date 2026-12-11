#!/usr/bin/env python3
"""Snapshot and compare the non-code state a project runs in, and turn the
differences into delta-debugging candidates.

  snapshot [--root DIR] [--out FILE]
      Tool versions, installed Python packages, lock-file pins, config-file
      fingerprints and flattened keys, and environment variable NAMES with a
      short hash of each value. Values that look secret are hashed, never stored.
  diff A.json B.json
      What changed between two snapshots (e.g. a working and a failing machine).
  from-git --root DIR --good REV [--out FILE] [--no-split]
      Non-code files that differ between REV and the working tree, emitted as
      ddmin.py candidates whose "good" text comes from REV.

Standard library only. Nothing here edits the project.
"""
import argparse
import configparser
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

CONFIG_GLOBS = [
    "*.yaml", "*.yml", "*.json", "*.toml", "*.ini", "*.cfg", "*.conf", "*.properties", "*.xml",
    ".env", ".env.*", "*.env", ".npmrc", ".yarnrc*", ".nvmrc", ".python-version", ".tool-versions",
    "Dockerfile", "Dockerfile.*", "docker-compose*.yml", "compose*.yaml", "Procfile", "Makefile",
    "requirements*.txt", "constraints*.txt", "Pipfile", "Pipfile.lock", "poetry.lock", "uv.lock",
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Gemfile", "Gemfile.lock", "go.mod", "go.sum",
    "Cargo.toml", "Cargo.lock", "pom.xml", "build.gradle*", "gradle.properties", "nginx.conf",
    "*.service", "web.config", "app.config", ".htaccess", "setup.cfg", "pyproject.toml", "tsconfig*.json",
]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".tox", "dist", "build", ".agent-context",
             "graphify-out", ".idea", ".vscode"}
SECRET_RE = re.compile(r"(pass(word|wd)?|secret|token|api[_-]?key|private|credential|auth|cookie|session|dsn|conn(ection)?_?str)", re.I)
TOOLS = [("python", ["python", "--version"]), ("node", ["node", "--version"]), ("npm", ["npm", "--version"]),
         ("git", ["git", "--version"]), ("java", ["java", "-version"]), ("docker", ["docker", "--version"]),
         ("go", ["go", "version"]), ("dotnet", ["dotnet", "--version"]), ("rustc", ["rustc", "--version"])]


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def short_hash(value):
    return hashlib.sha256(str(value).encode("utf-8", "replace")).hexdigest()[:12]


def is_config(name):
    return any(fnmatch.fnmatch(name, g) for g in CONFIG_GLOBS) and not name.endswith((".min.json", ".map"))


def is_config_path(rel):
    parts = rel.replace("\\", "/").split("/")
    if any(p in SKIP_DIRS for p in parts[:-1]):
        return False
    if len(parts) >= 3 and parts[0] == ".github" and parts[1] == "workflows":
        return True
    return is_config(parts[-1])


def safe_value(key, value):
    text = str(value)
    if SECRET_RE.search(str(key)) or len(text) > 200:
        return "sha256:" + short_hash(text)
    return text


def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = safe_value(prefix, obj)
    return out


def parse_keys(path, text):
    """Best-effort flattened key -> value map; never raises."""
    name = os.path.basename(path).lower()
    try:
        if name.endswith(".json") and not name.endswith("lock.json"):
            return flatten(json.loads(text))
        if name.endswith(".toml"):
            import tomllib
            return flatten(tomllib.loads(text))
        if name.endswith((".ini", ".cfg")):
            cp = configparser.ConfigParser(interpolation=None)
            cp.read_string(text)
            return {f"{s}.{k}": safe_value(k, v) for s in cp.sections() for k, v in cp[s].items()}
        if name.startswith(".env") or name.endswith((".env", ".properties")):
            out = {}
            for line in text.splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    out[k.strip()] = "sha256:" + short_hash(v.strip())  # .env values are always hashed
            return out
        if name.endswith((".yaml", ".yml")):
            return yaml_keys(text)
    except Exception as exc:  # parse errors are themselves a finding
        return {"__parse_error__": f"{type(exc).__name__}: {str(exc)[:160]}"}
    return {}


def yaml_keys(text):
    """Indentation-based YAML flattener for mappings (no dependency). Reports tabs as an error."""
    try:
        import yaml  # optional, more exact
        return flatten(yaml.safe_load(text) or {})
    except ImportError:
        pass
    out, stack = {}, []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            out["__parse_error__"] = f"tab indentation on line {n}"
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        m = re.match(r"^(-\s+)?([^:#]+?):(\s+(.*))?$", line)
        if not m:
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        key = m.group(2).strip().strip("'\"")
        val = (m.group(4) or "").split(" #")[0].strip()
        path = ".".join([s[1] for s in stack] + [key])
        if val:
            out[path] = safe_value(path, val)
        else:
            stack.append((indent, key))
    return out


def walk_configs(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            rel = os.path.relpath(os.path.join(dirpath, f), root).replace("\\", "/")
            if is_config_path(rel):
                yield rel


def run_quiet(cmd, cwd=None):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        p = subprocess.run([exe] + cmd[1:], cwd=cwd, capture_output=True, text=True, timeout=20)
        return (p.stdout or p.stderr).strip().splitlines()[0] if (p.stdout or p.stderr).strip() else ""
    except Exception:
        return None


def snapshot(root):
    snap = {"root": os.path.abspath(root), "platform": sys.platform, "tools": {}, "python_packages": {},
            "env": {}, "configs": {}}
    for name, cmd in TOOLS:
        v = run_quiet(cmd)
        if v is not None:
            snap["tools"][name] = v
    try:
        from importlib import metadata
        snap["python_packages"] = {d.metadata["Name"].lower(): d.version for d in metadata.distributions() if d.metadata["Name"]}
    except Exception:
        pass
    for k, v in os.environ.items():
        snap["env"][k] = "sha256:" + short_hash(v)
    for rel in walk_configs(root):
        path = os.path.join(root, rel)
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            continue
        if len(data) > 2_000_000:
            snap["configs"][rel] = {"sha256": short_hash(data), "bytes": len(data)}
            continue
        text = data.decode("utf-8", "replace")
        snap["configs"][rel] = {"sha256": short_hash(data), "bytes": len(data), "keys": parse_keys(rel, text)}
    return snap


def diff_maps(a, b, label):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            out.append({"area": label, "key": k, "a": a.get(k, "<absent>"), "b": b.get(k, "<absent>")})
    return out


def diff(a, b):
    changes = diff_maps(a.get("tools", {}), b.get("tools", {}), "tool")
    changes += diff_maps(a.get("python_packages", {}), b.get("python_packages", {}), "python-package")
    changes += diff_maps(a.get("env", {}), b.get("env", {}), "env")
    ca, cb = a.get("configs", {}), b.get("configs", {})
    for rel in sorted(set(ca) | set(cb)):
        fa, fb = ca.get(rel), cb.get(rel)
        if fa is None or fb is None:
            changes.append({"area": "config-file", "key": rel, "a": "<absent>" if fa is None else "present",
                            "b": "<absent>" if fb is None else "present"})
        elif fa.get("sha256") != fb.get("sha256"):
            keyed = diff_maps(fa.get("keys", {}), fb.get("keys", {}), "config-key")
            for c in keyed:
                c["key"] = f"{rel}:{c['key']}"
            changes += keyed or [{"area": "config-file", "key": rel, "a": fa["sha256"], "b": fb["sha256"]}]
    return changes


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


def from_git(root, good, split=True):
    names = git(root, "diff", "--name-status", "--no-renames", good, "--").splitlines()
    names += [f"??\t{p}" for p in git(root, "ls-files", "--others", "--exclude-standard").splitlines()]
    cands = []
    for line in names:
        status, rel = line.split("\t", 1)
        if not is_config_path(rel):
            continue
        cid = "file:" + rel
        if status.startswith("A") or status == "??":
            cands.append({"id": cid, "kind": "delete", "path": rel})
        else:
            good_text = git(root, "show", f"{good}:{rel}")
            c = {"id": cid, "kind": "file", "path": rel, "good": good_text}
            if split and not status.startswith("D"):
                c["split"] = True
            cands.append(c)
    return {"good": good, "candidates": cands}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot")
    s.add_argument("--root", default=".")
    s.add_argument("--out")
    d = sub.add_parser("diff")
    d.add_argument("a")
    d.add_argument("b")
    g = sub.add_parser("from-git")
    g.add_argument("--root", default=".")
    g.add_argument("--good", required=True)
    g.add_argument("--out")
    g.add_argument("--no-split", action="store_true")
    args = p.parse_args(argv)
    if args.cmd == "snapshot":
        result = snapshot(args.root)
    elif args.cmd == "diff":
        result = diff(read_json(args.a), read_json(args.b))
    else:
        result = from_git(args.root, args.good, split=not args.no_split)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if getattr(args, "out", None):
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {args.out}" + (f" ({len(result['candidates'])} candidates)" if args.cmd == "from-git" else ""))
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
