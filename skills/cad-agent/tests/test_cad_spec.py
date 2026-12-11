import importlib.util
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import cad_spec  # noqa: E402

BRACKET = {"name": "bracket", "base": {"type": "box", "x": 80, "y": 40, "z": 6},
           "holes": [{"x": 10, "y": 10, "d": 5.5}, {"x": 70, "y": 10, "d": 5.5}, {"x": 40, "y": 28, "d": 12}],
           "material": {"name": "PLA", "density_g_cm3": 1.24}, "min_wall": 1.5, "printer_bed": [220, 220, 250]}
FLANGE = {"name": "flange", "base": {"type": "cylinder", "d": 60, "h": 8},
          "holes": [{"x": 0, "y": 0, "d": 20}, {"x": 22, "y": 0, "d": 6}],
          "material": {"name": "Al", "density_g_cm3": 2.7}, "min_wall": 2}
BLENDER = os.environ.get("CAD_AGENT_BLENDER") or shutil.which("blender") or r"D:\apps exe\blender.exe"


class Math(unittest.TestCase):
    def test_box_volume_mass_and_walls_by_hand(self):
        r = cad_spec.analyse(BRACKET)
        hand = 80 * 40 * 6 - 6 * math.pi * (2.75 ** 2 * 2 + 6 ** 2)
        self.assertAlmostEqual(r["volume_mm3"], hand, places=3)
        self.assertAlmostEqual(r["mass_g"], hand / 1000 * 1.24, places=3)
        self.assertEqual(r["bounding_box_mm"], [80, 40, 6])
        # small holes to edge: 10 - 2.75 = 7.25; big hole to top edge: 40 - 28 - 6 = 6.0 (thinnest)
        self.assertAlmostEqual(r["thinnest_wall_mm"], 6.0, places=4)
        self.assertTrue(r["ok"], r["issues"])

    def test_cylinder_volume_and_wall(self):
        r = cad_spec.analyse(FLANGE)
        hand = math.pi * 8 * (30 ** 2 - 10 ** 2 - 3 ** 2)
        self.assertAlmostEqual(r["volume_mm3"], hand, places=3)
        walls = {w["between"]: w["mm"] for w in r["walls"]}
        self.assertAlmostEqual(walls["hole 2 and outer edge"], 30 - 22 - 3)
        self.assertAlmostEqual(walls["hole 1 and hole 2"], 22 - 10 - 3)

    def test_rule_violations_are_reported(self):
        bad = json.loads(json.dumps(BRACKET))
        bad["holes"].append({"x": 79, "y": 20, "d": 4})        # breaks out of the edge
        bad["holes"].append({"x": 12, "y": 12, "d": 3})        # overlaps hole 1
        bad["printer_bed"] = [50, 50, 50]
        r = cad_spec.analyse(bad)
        text = " | ".join(r["issues"])
        self.assertFalse(r["ok"])
        self.assertIn("hole 4 and outer edge overlap or break out", text)
        self.assertIn("hole 1 and hole 5", text)
        self.assertIn("printer bed", text)

    def test_thin_wall_below_minimum(self):
        thin = json.loads(json.dumps(BRACKET))
        thin["min_wall"] = 6.5
        self.assertTrue(any("below min_wall" in i for i in cad_spec.analyse(thin)["issues"]))

    def test_bad_specs_rejected(self):
        for bad in ({"base": {"type": "box", "x": 0, "y": 1, "z": 1}},
                    {"base": {"type": "cone"}},
                    {"units": "in", "base": {"type": "box", "x": 1, "y": 1, "z": 1}},
                    {"base": {"type": "box", "x": 1, "y": 1, "z": 1}, "holes": [{"x": "a", "y": 0, "d": 1}]},
                    {"base": {"type": "box", "x": float("nan"), "y": 1, "z": 1}}):
            with self.assertRaises(cad_spec.SpecError):
                cad_spec.analyse(bad)


class Outputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.report, self.files = cad_spec.build(BRACKET, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_writes_all_outputs(self):
        self.assertEqual(self.files, ["autocad_part.lsp", "blender_preview.py", "drawing.dxf",
                                      "inventor_part.py", "report.json"])

    def test_dxf_reads_back_with_the_same_geometry(self):
        try:
            import ezdxf
        except ImportError:
            self.skipTest("ezdxf not installed")
        doc = ezdxf.readfile(os.path.join(self.tmp, "drawing.dxf"))
        msp = doc.modelspace()
        circles = sorted(round(c.dxf.radius, 4) for c in msp.query("CIRCLE"))
        self.assertEqual(circles, [2.75, 2.75, 6.0])
        xs = [p for l in msp.query('LINE[layer=="OUTLINE"]') for p in (l.dxf.start.x, l.dxf.end.x)]
        self.assertEqual((min(xs), max(xs)), (0.0, 80.0))
        self.assertEqual(len(msp.query('LINE[layer=="HIDDEN"]')), 6)

    def test_autolisp_parentheses_balance_and_subtracts_each_hole(self):
        text = open(os.path.join(self.tmp, "autocad_part.lsp"), encoding="utf-8").read()
        code = "\n".join(l.split(";;")[0] for l in text.splitlines())
        depth = 0
        for ch in code.replace('\\"', ""):
            depth += ch == "("
            depth -= ch == ")"
            self.assertGreaterEqual(depth, 0)
        self.assertEqual(depth, 0)
        self.assertEqual(text.count("_.SUBTRACT"), 3)
        self.assertIn('"80,40,6"', text)

    def test_generated_python_compiles(self):
        for name in ("inventor_part.py", "blender_preview.py"):
            with open(os.path.join(self.tmp, name), encoding="utf-8") as fh:
                compile(fh.read(), name, "exec")


class FakeCOM:
    """Records Inventor API calls; reports a volume computed from what it was told to build."""

    def __init__(self, volume_cm3):
        self.calls, self.volume = [], volume_cm3

    def __getattr__(self, name):
        return _Node(self, name)


class _Node:
    def __init__(self, root, path):
        self.root, self.path = root, path

    def __getattr__(self, name):
        if name == "Volume":
            return self.root.volume
        return _Node(self.root, f"{self.path}.{name}")

    def __setattr__(self, name, value):
        if name in ("root", "path"):
            object.__setattr__(self, name, value)
        else:
            self.root.calls.append((f"{self.path}.{name}=", (value,)))

    def __call__(self, *args):
        self.root.calls.append((self.path, args))
        return _Node(self.root, f"{self.path}()")


class FakeClient:
    def __init__(self, volume_cm3):
        self.app = FakeCOM(volume_cm3)

    def GetActiveObject(self, progid):
        assert progid == "Inventor.Application"
        return self.app


class Inventor(unittest.TestCase):
    def load(self, report):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        path = os.path.join(tmp, "inventor_part.py")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(cad_spec.inventor(report))
        spec = importlib.util.spec_from_file_location("inventor_part", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_builds_in_centimetres_and_verifies_volume(self):
        report = cad_spec.analyse(BRACKET)
        mod = self.load(report)
        client = FakeClient(report["volume_cm3"])
        self.assertEqual(mod.main(client), 0)
        calls = dict((p.split(".")[-1], a) for p, a in client.app.calls)
        self.assertIn("AddAsTwoPointRectangle", calls)
        points = [a for p, a in client.app.calls if p.endswith("CreatePoint2d")]
        self.assertIn((8.0, 4.0), points)                       # 80 x 40 mm -> 8 x 4 cm
        radii = [a[1] for p, a in client.app.calls if p.endswith("AddByCenterRadius")]
        for got, want in zip(sorted(radii), [0.275, 0.275, 0.6]):
            self.assertAlmostEqual(got, want, places=9)
        self.assertEqual(calls["SetDistanceExtent"], (0.6, 20993))  # 6 mm high, positive direction
        self.assertEqual(calls["SetThroughAllExtent"], (20995,))

    def test_volume_mismatch_fails(self):
        report = cad_spec.analyse(BRACKET)
        mod = self.load(report)
        self.assertEqual(mod.main(FakeClient(report["volume_cm3"] * 1.02)), 1)


class Mesh(unittest.TestCase):
    def test_binary_and_ascii_stl_volume(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        # unit cube scaled to 10 x 20 x 5 mm, 12 outward triangles
        v = [(0, 0, 0), (10, 0, 0), (10, 20, 0), (0, 20, 0), (0, 0, 5), (10, 0, 5), (10, 20, 5), (0, 20, 5)]
        faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
                 (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
        binp = os.path.join(tmp, "b.stl")
        with open(binp, "wb") as fh:
            fh.write(b"\0" * 80 + struct.pack("<I", len(faces)))
            for f in faces:
                fh.write(struct.pack("<12fH", 0, 0, 0, *[c for i in f for c in v[i]], 0))
        asc = os.path.join(tmp, "a.stl")
        with open(asc, "w") as fh:
            fh.write("solid t\n" + "".join("facet normal 0 0 0\nouter loop\n" + "".join(
                f"vertex {v[i][0]} {v[i][1]} {v[i][2]}\n" for i in f) + "endloop\nendfacet\n" for f in faces) + "endsolid t\n")
        report = {"volume_mm3": 1000.0, "bounding_box_mm": [10, 20, 5]}
        for path in (binp, asc):
            res = cad_spec.verify_stl(report, path)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["triangles"], 12)


@unittest.skipUnless(os.path.exists(BLENDER), "Blender not found; set CAD_AGENT_BLENDER")
class BlenderEndToEnd(unittest.TestCase):
    def test_blender_mesh_matches_spec_math(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        spec = os.path.join(tmp, "flange.json")
        with open(spec, "w") as fh:
            json.dump(FLANGE, fh)
        out = os.path.join(tmp, "out")
        self.assertEqual(cad_spec.main(["run-blender", spec, "--out", out, "--blender", BLENDER]), 0)
        for ext in (".stl", ".blend", ".png"):
            self.assertTrue(os.path.getsize(os.path.join(out, "flange" + ext)) > 0)


if __name__ == "__main__":
    unittest.main()
