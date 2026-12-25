#!/usr/bin/env python3
"""Every file a skill's instructions point to must exist.

  python tools/check_refs.py            the umbrella's own skills and every area's own skills

Checks Markdown links and `scripts/...`, `references/...`, `assets/...`, `templates/...` in backticks. A path may belong to
another skill when that skill is named just before it, as in: product-quality-loop's `references/e2e-testing.md`.
Fenced code blocks are examples and are not checked. Exit codes: 0 fine, 1 something is missing.
"""
import re
import sys
from pathlib import Path

LINK = re.compile(r"\]\(([^)#\s]+)[^)]*\)")
PATH = re.compile(r"`(?:python3? )?((?:scripts|references|assets|templates)/[\w./-]*\w)")
FENCE = re.compile(r"^([ \t]*)(```|~~~).*?^[ \t]*\2[^\n]*$", re.M | re.S)


def missing(root: Path) -> list[str]:
    skills = {p.parent.name: p.parent for pat in ("skills/*/SKILL.md", "areas/*/skills/*/SKILL.md") for p in root.glob(pat)}
    out = []
    for name, base in sorted(skills.items()):
        for f in sorted(base.rglob("*.md")):
            if {"evals", "tests", "calibration"} & set(f.relative_to(base).parts):
                continue
            text = FENCE.sub(lambda m: "\n" * m[0].count("\n"), f.read_text(encoding="utf-8", errors="replace"))
            for m in [*LINK.finditer(text), *PATH.finditer(text)]:
                ref = m[1]
                if re.match(r"[a-z][\w+.-]*:|/", ref, re.I) or "<" in ref:
                    continue
                before = text[max(0, m.start() - 160):m.start()]
                owners = [d for n, d in skills.items() if re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", before)]
                sibling = re.match(r"(?:\.\./)+([\w-]+)/(.+)", ref)
                places = [f.parent / ref, base / ref, *(d / ref for d in owners)]
                if sibling and sibling[1] in skills:              # ../other-skill/file works once the skills are installed side by side
                    places.append(skills[sibling[1]] / sibling[2])
                if not any(p.exists() for p in places):
                    out.append(f"{f.relative_to(root).as_posix()}:{text.count(chr(10), 0, m.start()) + 1}: {ref}")
    return out


if __name__ == "__main__":
    found = missing(Path(__file__).resolve().parent.parent)
    print("\n".join(f"FAIL  {x}" for x in found) or "every file the skills point to exists")
    sys.exit(1 if found else 0)
