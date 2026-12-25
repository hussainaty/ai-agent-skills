import contextlib
import io
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sgai_local as sg  # noqa: E402


def run(*argv, env=None, modules=None):
    out, err = io.StringIO(), io.StringIO()
    clean = {k: v for k, v in os.environ.items() if k not in sg.KEY_ENV.values()}
    with mock.patch.dict(os.environ, {**clean, **(env or {})}, clear=True), mock.patch.dict(sys.modules, modules or {}), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sg.main(list(argv))
    return code, out.getvalue(), err.getvalue()


def fake_library(seen):
    class Graph:
        def __init__(self, **kw):
            seen.update(kw)

        def run(self):
            return {"price": 5}
    graphs = types.ModuleType("scrapegraphai.graphs")
    graphs.SmartScraperGraph = Graph
    return {"scrapegraphai": types.ModuleType("scrapegraphai"), "scrapegraphai.graphs": graphs}


class Local(unittest.TestCase):
    def test_no_key_stops_before_loading_the_library(self):
        code, out, err = run("extract", "https://example.invalid", "price", "--model", "openai/x", modules={"scrapegraphai.graphs": None})
        self.assertEqual((code, out), (2, "")); self.assertIn("OPENAI_API_KEY", err)

    def test_unknown_provider_is_refused(self):
        self.assertEqual(run("extract", "https://example.invalid", "price", "--model", "nobody/x")[0], 2)

    def test_key_reaches_the_library_but_is_never_printed(self):
        seen = {}
        code, out, err = run("extract", "https://example.invalid", "price", "--model", "groq/x", env={"GROQ_API_KEY": "test-value-123"}, modules=fake_library(seen))
        self.assertEqual(code, 0); self.assertEqual(json.loads(out)["result"], {"price": 5})
        self.assertEqual(seen["config"]["llm"]["api_key"], "test-value-123"); self.assertNotIn("test-value-123", out + err)

    def test_local_model_needs_no_key(self):
        seen = {}
        self.assertEqual(run("extract", "https://example.invalid", "price", "--model", "ollama/x", modules=fake_library(seen))[0], 0)
        self.assertNotIn("api_key", seen["config"]["llm"])

    def test_fetch_prints_trimmed_text_and_closes_the_browser(self):
        page, browser, pw = mock.Mock(), mock.Mock(), mock.MagicMock()
        page.title.return_value, page.inner_text.return_value = "T", "  one \n\n two  "
        browser.new_page.return_value = page
        pw.__enter__.return_value.chromium.launch.return_value = browser
        api = types.ModuleType("playwright.sync_api")
        api.sync_playwright = lambda: pw
        code, out, _ = run("fetch", "https://example.invalid", "--max-chars", "5", modules={"playwright": types.ModuleType("playwright"), "playwright.sync_api": api})
        self.assertEqual(code, 0); self.assertEqual(json.loads(out)["text"], "one\nt"); self.assertEqual(json.loads(out)["chars"], 7)
        browser.close.assert_called_once()

    def test_telemetry_is_off(self):
        self.assertEqual(os.environ["SCRAPEGRAPHAI_TELEMETRY_ENABLED"], "false")


if __name__ == "__main__":
    unittest.main()
