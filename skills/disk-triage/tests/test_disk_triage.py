import contextlib, io, os, struct, subprocess, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import disk_triage as dt


def jpeg(make=b"Canon\0", model=b"Canon EOS R6\0"):
    ifd = struct.pack("<H", 2)
    base = 8 + 2 + 24 + 4
    ifd += struct.pack("<HHII", 0x010F, 2, len(make), base) + struct.pack("<HHII", 0x0110, 2, len(model), base + len(make))
    tiff = b"II*\0" + struct.pack("<I", 8) + ifd + struct.pack("<I", 0) + make + model
    return b"\xff\xd8\xff\xe1\0\0Exif\0\0" + tiff


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name)

    def put(self, rel, size=40000, data=b""):
        p = self.d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data + b"\0" * (size - len(data))); return p

    def rows(self, **k):
        r, self.unread, _ = dt.triage([str(self.d)], min_mb=k.pop("min_mb", .01), apps=k.pop("apps", {}), **k)
        return {os.path.relpath(x["path"], self.d).replace("\\", "/"): x for x in r}


class Triage(Base):
    def test_build_output_needs_proof(self):
        self.put("app/node_modules/x/a.bin"); self.put("app/package.json", 10); self.put("mine/target/thesis.bin")
        r = self.rows()
        self.assertTrue(r["app/node_modules"]["verdict"].startswith("rebuildable"))
        self.assertFalse(any(x["verdict"].startswith("rebuildable") for k, x in r.items() if k.startswith("mine")))

    def test_photos_say_where_they_come_from(self):
        self.put("trip/a.jpg", data=jpeg()); self.put("chat/IMG-20240101-WA0001.jpg"); self.put("shots/Screenshot 2024.png")
        r = self.rows()
        self.assertEqual((r["trip"]["kind"], r["trip"]["what"]), ("photos", "camera: Canon EOS R6"))
        self.assertEqual(r["chat"]["what"], "WhatsApp")
        self.assertIn("screenshots", r["shots"]["what"])
        self.assertTrue(all(x["verdict"].startswith("keep") for x in r.values()))

    def test_videos_and_age(self):
        p = self.put("clips/VID_20200101.mp4"); os.utime(p, (1.5e9, 1.5e9))
        w = self.rows()["clips"]
        self.assertEqual(w["kind"], "videos"); self.assertIn("phone or camera", w["what"]); self.assertIn("not changed for", w["what"])

    def test_installed_app_is_uninstalled_not_deleted(self):
        self.put("Foo/foo.exe")
        r = self.rows(apps={os.path.normcase(str(self.d / "Foo")): "Foo Editor"})["Foo"]
        self.assertIn("Foo Editor", r["what"]); self.assertIn("uninstall", r["verdict"])

    def test_private_folders_are_kept(self):
        self.put(".ssh/id"); self.put("x/.claude/a.bin")
        self.assertTrue(all(x["verdict"] == "keep" for x in self.rows().values()))

    def test_screenshots_inside_code_copies_are_not_a_photo_album(self):
        for n in "ab":
            self.put(f"wt/{n}/package.json", 10); self.put(f"wt/{n}/shot.png", 9000)
        r = self.rows()["wt"]
        self.assertEqual(r["kind"], "projects"); self.assertNotIn("external", r["verdict"])

    def test_packages_do_not_count_as_projects(self):
        for n in "abc":
            self.put(f"site/node_modules/{n}/package.json", 5000)
        self.put("site/pic.png", 9000); self.put("site/pic2.png", 9000)
        self.assertNotIn("projects", {x["kind"] for x in self.rows().values()})

    def test_program_data_names_its_program(self):
        self.put("AppData/Local/Discord/x/blob")
        self.assertIn("Discord", next(iter(self.rows().values()))["what"])

    def test_shared_apps_folder_is_split(self):
        self.put("apps/Tool/tool.exe"); self.put("apps/other/x.vhdx")
        r = self.rows(apps={os.path.normcase(str(self.d / "apps")): "Blender"})
        self.assertNotIn("apps", r); self.assertTrue(r["apps/other/x.vhdx" if "apps/other/x.vhdx" in r else "apps/other"]["verdict"].startswith("keep"))

    def test_archive_beside_its_folder(self):
        self.put("big.zip"); self.put("big/a.bin")
        self.assertIn("compare", self.rows()["big.zip"]["verdict"])

    def test_sizes_are_not_counted_twice(self):
        self.put("m/a/x.bin"); self.put("m/b/y.jpg"); self.put("m/small.bin", 20000)
        self.assertEqual(sum(x["size"] for x in self.rows().values()), 100000)

    def test_links_are_not_followed(self):
        self.put("real/a.bin")
        link = self.d / "link"
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(self.d / "real")], check=True, capture_output=True)
        else:
            link.symlink_to(self.d / "real", target_is_directory=True)
        self.assertEqual(list(self.rows()), ["real/a.bin"])
        if os.name == "nt":
            os.rmdir(link)

    def test_nothing_changes_and_exit_codes(self):
        self.put("a/x.bin"); before = sorted((str(p), p.stat().st_mtime_ns) for p in self.d.rglob("*"))
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(dt.main([str(self.d), "--min-mb", "0.01"]), 0)
            self.assertEqual(dt.main([str(self.d / "missing")]), 2)
            self.assertEqual(dt.main([str(self.d), "--seconds", "-1"]), 1)
        self.assertIn("INCOMPLETE", o.getvalue())
        self.assertEqual(before, sorted((str(p), p.stat().st_mtime_ns) for p in self.d.rglob("*")))


if __name__ == "__main__":
    unittest.main()
