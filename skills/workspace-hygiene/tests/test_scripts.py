import asyncio
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load(library):
    """Import mcp-on-demand.py with a stand-in for the mcp package: no server is started."""
    spec = importlib.util.spec_from_file_location("mcp_on_demand", SCRIPTS / "mcp-on-demand.py")
    mod = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"mcp": types.ModuleType("mcp")}), mock.patch.dict(os.environ, {"MCP_LIBRARY": str(library)}):
        spec.loader.exec_module(mod)
    return mod


def reply(text, error=False):
    return types.SimpleNamespace(content=[types.SimpleNamespace(text=text)], isError=error)


class Session:
    def __init__(self):
        self.calls = []

    async def call_tool(self, tool, args):
        self.calls.append((tool, args))
        if tool == "slow":
            await asyncio.sleep(5)
        return reply(f"{tool} done", tool == "bad")


class OnDemand(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.lib = self.dir / "lib.json"
        self.lib.write_text(json.dumps({"mcpServers": {"cad": {"command": "node", "args": ["cad.js"]}, "web": {"type": "http", "url": "https://example.invalid"}}}), encoding="utf-8")
        self.m = load(self.lib)
        self.s = Session()

        async def session(spec, fn, timeout):
            return await fn(self.s)
        self.m._session = session

    def main(self, *argv, stdin=""):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "stdin", io.StringIO(stdin)):
            code = self.m.main(list(argv))
        return code, out.getvalue()

    def test_list_and_usage(self):
        self.assertIn("cad", self.main("list")[1])
        self.assertEqual(self.main("call", "cad")[0], 2)

    def test_call_reads_arguments_from_stdin_file_and_inline(self):
        f = self.dir / "a.json"
        f.write_text('{"x": 2}', encoding="utf-8-sig")
        for raw, stdin in (("-", '\ufeff{"x": 2}'), (f"@{f}", ""), ('{"x": 2}', "")):
            self.assertEqual(self.main("call", "cad", "make", raw, stdin=stdin), (0, "make done\n"))
        self.assertEqual(self.s.calls, [("make", {"x": 2})] * 3)

    def test_a_tool_error_is_exit_1(self):
        self.assertEqual(self.main("call", "cad", "bad")[0], 1)

    def test_batch_runs_on_after_an_error_and_stops_at_a_timeout(self):
        self.assertEqual(self.main("batch", "cad", '[{"tool": "bad"}, {"tool": "b"}]')[0], 1)
        self.assertEqual([c[0] for c in self.s.calls], ["bad", "b"])
        code, out = self.main("batch", "cad", '[{"tool": "slow", "timeout_s": 0.05}, {"tool": "never"}]')
        self.assertEqual(code, 1); self.assertIn("timed out", out); self.assertNotIn("never", [c[0] for c in self.s.calls])

    def test_unknown_and_remote_servers_are_refused(self):
        for argv in (("call", "nope", "x"), ("call", "web", "x"), ("config", "cad,nope")):
            with self.assertRaises(SystemExit) as e:
                self.main(*argv)
            self.assertIsInstance(e.exception.code, str)

    def test_config_holds_only_the_named_server(self):
        path = Path(self.main("config", "cad")[1].strip())
        self.addCleanup(path.unlink)
        self.assertEqual(list(json.loads(path.read_text(encoding="utf-8"))["mcpServers"]), ["cad"])


class PowerShell(unittest.TestCase):
    @unittest.skipUnless(shutil.which("powershell") or shutil.which("pwsh"), "PowerShell is not installed")
    def test_every_script_parses(self):
        code = ("$bad = 0; foreach ($f in Get-ChildItem $env:HYGIENE_SCRIPTS -Filter *.ps1) { $e = $null; "
                "[void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$null, [ref]$e); "
                "if ($e) { $bad++; \"$($f.Name): $($e[0].Message)\" } }; exit $bad")
        for shell in filter(None, map(shutil.which, ("powershell", "pwsh"))):
            r = subprocess.run([shell, "-NoProfile", "-Command", code], capture_output=True, text=True, timeout=90,
                               env=dict(os.environ, HYGIENE_SCRIPTS=str(SCRIPTS)))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
