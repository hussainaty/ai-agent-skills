"""Call an MCP server for one task without loading it in every session.

The servers live in a library file (default D:\\job\\ai-browser\\mcp-library.json, override with
MCP_LIBRARY), in the same shape as .mcp.json. Each call starts the server, runs what was asked and
stops it, so nothing stays in memory.

    mcp-on-demand.py list                              servers in the library
    mcp-on-demand.py tools <server>                    the server's tools and their arguments
    mcp-on-demand.py call <server> <tool> -            run one tool, JSON arguments on stdin
    mcp-on-demand.py call <server> <tool> "@args.json" arguments from a file (quote it in PowerShell)
    mcp-on-demand.py call <server> <tool> '<json>'     inline JSON (bash; PowerShell 5.1 strips quotes)
    mcp-on-demand.py batch <server> "@steps.json"      several calls in ONE server session:
                                                       [{"tool": "...", "args": {...}, "timeout_s": 900}, ...]
                                                       (timeout per step; the server stops after the last step,
                                                       so end with a wait/check step for dispatched jobs)
    mcp-on-demand.py config <server>[,<server>...]     write a --mcp-config file for one session

Servers that keep state between calls (job dispatch and polling, open documents) need `batch` or a
session with --mcp-config. Any Python can start this script: without the `mcp` package it re-runs
itself with MCP_PYTHON (default: the session-supervisor runtime).
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

LIB = Path(os.environ.get("MCP_LIBRARY", r"D:\job\ai-browser\mcp-library.json"))
RUNTIME = os.environ.get("MCP_PYTHON", r"C:\Users\HP\Documents\Codex\2026-10-29\fo\work\session-supervisor-runtime\Scripts\python.exe")

try:
    import mcp  # noqa: F401
except ImportError:
    if os.environ.get("_MCP_ON_DEMAND_REEXEC") or not Path(RUNTIME).exists():
        sys.exit(f"the mcp package is missing and MCP_PYTHON ({RUNTIME}) is not usable")
    import subprocess
    env = dict(os.environ, _MCP_ON_DEMAND_REEXEC="1")
    sys.exit(subprocess.call([RUNTIME, os.path.abspath(__file__), *sys.argv[1:]], env=env))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def read_json(raw):
    """'-' = stdin, '@file' = file (BOM tolerated), else inline JSON."""
    if raw == "-":
        return json.loads(sys.stdin.read().lstrip("\ufeff") or "{}")
    if raw.startswith("@"):
        return json.loads(Path(raw[1:]).read_text(encoding="utf-8-sig"))
    return json.loads(raw)


def show(res):
    for c in res.content:
        print(getattr(c, "text", None) or json.dumps(c.model_dump(), default=str)[:2000])
    return bool(getattr(res, "is_error", getattr(res, "isError", False)))


def library():
    if not LIB.exists():
        sys.exit(f"no MCP library at {LIB}")
    return json.loads(LIB.read_text(encoding="utf-8"))["mcpServers"]


def server(name):
    lib = library()
    if name not in lib:
        sys.exit(f"unknown server '{name}'; known: {', '.join(lib)}")
    return lib[name]


async def _session(spec, fn, timeout):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    env = dict(os.environ, **(spec.get("env") or {}))
    params = StdioServerParameters(command=spec["command"], args=spec.get("args", []), env=env, cwd=spec.get("cwd"))
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await asyncio.wait_for(s.initialize(), timeout)
        return await (asyncio.wait_for(fn(s), timeout) if timeout else fn(s))


def run(name, fn, timeout):
    spec = server(name)
    if spec.get("type", "stdio") != "stdio":
        sys.exit(f"'{name}' is not a stdio server; add it to the session with: config {name}")
    return asyncio.run(_session(spec, fn, timeout))


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__); return 0
    cmd, rest = argv[0], argv[1:]
    timeout = float(os.environ.get("MCP_CALL_TIMEOUT", "300"))
    if cmd == "list":
        for k, v in library().items():
            print(f"{k:24s} {v.get('command')} {' '.join(v.get('args', []))[:90]}")
    elif cmd == "tools" and len(rest) == 1:
        async def tools(s):
            return (await s.list_tools()).tools
        for t in run(rest[0], tools, timeout):
            schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {}
            props, req = schema.get("properties", {}), set(schema.get("required", []))
            args = ", ".join(f"{a}{'' if a in req else '?'}" for a in props)
            print(f"{t.name}({args})\n    {(t.description or '').strip().splitlines()[0][:150] if t.description else ''}")
    elif cmd == "call" and len(rest) in (2, 3):
        args = read_json(rest[2] if len(rest) == 3 else "{}")

        async def call(s):
            return await s.call_tool(rest[1], args)
        return 1 if show(run(rest[0], call, timeout)) else 0
    elif cmd == "batch" and len(rest) == 2:
        steps = read_json(rest[1])

        async def many(s):
            # Each step has its own timeout ("timeout_s" in the step, else MCP_CALL_TIMEOUT) and its
            # result is printed as soon as it finishes; a timed-out step stops the batch.
            failed = 0
            for st in steps:
                print(f"== {st['tool']}", flush=True)
                try:
                    res = await asyncio.wait_for(s.call_tool(st["tool"], st.get("args", {})),
                                                 float(st.get("timeout_s", timeout)))
                except asyncio.TimeoutError:
                    print(f"timed out after {st.get('timeout_s', timeout)} s; later steps not run", flush=True)
                    return failed + 1
                failed += show(res)
                sys.stdout.flush()
            return failed
        return 1 if run(rest[0], many, None) else 0
    elif cmd == "config" and len(rest) == 1:
        names = [n for n in rest[0].split(",") if n]
        cfg = {"mcpServers": {n: server(n) for n in names}}
        fd, path = tempfile.mkstemp(prefix="mcp-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        print(path)
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
