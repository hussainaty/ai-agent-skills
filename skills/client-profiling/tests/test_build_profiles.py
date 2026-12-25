import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_profiles as bp  # noqa: E402

CRM = "\ufeffExport,,,\nClient,Phone,Email,Stage\nAcme | Co,0100000001,a@example.invalid,Lead\n,0100000002,b@example.invalid,Won\nShort\n"


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.crm = self.dir / "crm.csv"
        self.crm.write_text(CRM, encoding="utf-8")
        self.out = self.dir / "private"

    def run_main(self, *argv, git=False):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(bp, "inside_git", return_value=git), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = bp.main([str(self.crm), *argv])
        return code, out.getvalue(), err.getvalue()

    def build(self, *extra, **kw):
        return self.run_main("--out", str(self.out), "--name-col", "Client", *extra, **kw)

    def text(self):
        return "\n".join(p.read_text(encoding="utf-8") for p in self.out.rglob("*.md"))

    def test_skipped_columns_are_never_written(self):
        self.assertEqual(self.build("--skip", "Phone,Email")[0], 0)
        self.assertIn("Lead", self.text())
        for private in ("0100000001", "0100000002", "example.invalid"):
            self.assertNotIn(private, self.text())

    def test_skip_ignores_capitals(self):
        self.assertEqual(self.build("--skip", "phone, EMAIL")[0], 0)
        self.assertNotIn("0100000001", self.text()); self.assertNotIn("example.invalid", self.text())

    def test_misspelled_skip_writes_nothing(self):
        code, _, err = self.build("--skip", "Phnoe,Email")
        self.assertEqual(code, 2); self.assertIn("Phnoe", err); self.assertFalse(self.out.exists())

    def test_unknown_or_skipped_name_column_is_refused(self):
        self.assertEqual(self.run_main("--out", str(self.out), "--name-col", "Customer")[0], 2)
        self.assertEqual(self.build("--skip", "client")[0], 2)
        self.assertFalse(self.out.exists())

    def test_columns_that_differ_only_in_capitals(self):
        self.crm.write_text("name,Name,Stage\nlow,High,Lead\n", encoding="utf-8")
        self.assertEqual(self.run_main("--out", str(self.out), "--name-col", "Name")[0], 0)
        self.assertIn("# High", self.text())
        self.assertEqual(self.run_main("--out", str(self.out), "--name-col", "NAME")[0], 2)

    def test_names_match_whatever_the_spacing(self):
        self.crm.write_text('Client,Stage,City\n"Big  Co",Lead,Cairo\n', encoding="utf-8")
        a = self.dir / "a.json"
        a.write_text(json.dumps({"Big  Co": {"needs": "fast setup"}}), encoding="utf-8")
        _, _, err = self.build("--analysis", str(a))
        self.assertIn("fast setup", self.text()); self.assertNotIn("not in the CRM", err)

    def test_profiles_left_from_an_earlier_run_are_reported(self):
        self.build("--skip", "Phone")
        self.crm.write_text("Client,Phone,Email\nNew,1,n@example.invalid\n", encoding="utf-8")
        _, _, err = self.build("--skip", "Phone,Email")
        self.assertIn("WARNING: 3 profiles", err); self.assertIn("01-acme-co.md", err); self.assertNotIn("01-new.md", err)

    def test_refuses_a_git_folder(self):
        code, _, err = self.build(git=True)
        self.assertEqual(code, 2); self.assertIn("git", err); self.assertFalse(self.out.exists())

    def test_really_detects_a_git_folder(self):
        repo = self.dir / "repo"
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        self.assertTrue(bp.inside_git(repo / "not" / "yet" / "there"))

    def test_inspect_flags_private_columns_and_shows_no_values(self):
        code, out, _ = self.run_main("--inspect", "--header-row", "2")
        self.assertEqual(code, 0); self.assertIn("[sensitive?] Phone", out); self.assertNotIn("0100000001", out)

    def test_every_row_gets_a_profile_and_a_name(self):
        self.build("--skip", "Phone,Email")
        self.assertEqual(sorted(p.name for p in (self.out / "profiles").iterdir()), ["01-acme-co.md", "02-client-2.md", "03-short.md"])
        self.assertIn("Acme \\| Co", (self.out / "README.md").read_text(encoding="utf-8"))

    def test_analysis_fills_the_profile_and_unknown_clients_are_reported(self):
        a = self.dir / "a.json"
        a.write_text(json.dumps({"Short": {"needs": "fast setup"}, "Nobody": {}}), encoding="utf-8")
        _, _, err = self.build("--skip", "Phone,Email", "--analysis", str(a))
        self.assertIn("fast setup", self.text()); self.assertIn("Nobody", err)


if __name__ == "__main__":
    unittest.main()
