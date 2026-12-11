#!/usr/bin/env python3
"""Validate worker hypotheses against the real files before the supervisor trusts them.

Free and small models hallucinate file contents (Ciri, arXiv 2310.09690, validates
LLM output for this reason). Each claim must quote text that actually appears at the
cited location. Input: a JSON list (or {"hypotheses": [...]}) of objects with
  id, category, path, line, quote, [value_now], [expected], [why], [probe]
Output: the same claims split into "verified" and "rejected" (with a reason).
A claim with no path (e.g. a server setting read from a command) is kept as
"unverified" and needs a second, independent probe before it counts (RIVA,
arXiv 2603.02345: cross-check tool output before trusting a drift finding).

Usage: python check_claims.py CLAIMS.json --root DIR [--window 3]
"""
import argparse
import json
import os
import sys

CATEGORIES = {"dependency", "env", "config", "server", "build", "data", "permission", "network", "other"}


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def norm(s):
    return " ".join(str(s).split())


def check(claims, root, window=3):
    verified, rejected, unverified = [], [], []
    root = os.path.abspath(root)
    for c in claims:
        if not isinstance(c, dict) or not c.get("id"):
            rejected.append({"claim": c, "reason": "not an object with an id"})
            continue
        if c.get("category") not in CATEGORIES:
            rejected.append({"claim": c, "reason": f"category must be one of {sorted(CATEGORIES)}"})
            continue
        path = c.get("path")
        if not path:
            unverified.append(dict(c, note="no file location: needs a second independent probe"))
            continue
        full = os.path.abspath(os.path.join(root, path))
        if os.path.commonpath([full, root]) != root:
            rejected.append({"claim": c, "reason": "path escapes the project root"})
            continue
        if not os.path.isfile(full):
            rejected.append({"claim": c, "reason": "file does not exist"})
            continue
        quote = norm(c.get("quote", ""))
        if not quote:
            rejected.append({"claim": c, "reason": "no quote of the offending text"})
            continue
        with open(full, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
        line = c.get("line")
        if isinstance(line, int) and line > 0:
            lo, hi = max(0, line - 1 - window), min(len(lines), line + window)
            span = norm(" ".join(lines[lo:hi]))
            if quote in span:
                verified.append(c)
                continue
        hits = [i + 1 for i, l in enumerate(lines) if quote in norm(l)]
        if hits:
            verified.append(dict(c, line=hits[0], note=f"line corrected from {line} to {hits[0]}"))
        else:
            rejected.append({"claim": c, "reason": "quoted text not found in file"})
    return {"verified": verified, "unverified": unverified, "rejected": rejected}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("claims")
    p.add_argument("--root", default=".")
    p.add_argument("--window", type=int, default=3)
    args = p.parse_args(argv)
    data = read_json(args.claims)
    claims = data.get("hypotheses", []) if isinstance(data, dict) else data
    result = check(claims, args.root, args.window)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"verified {len(result['verified'])}, unverified {len(result['unverified'])}, rejected {len(result['rejected'])}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
