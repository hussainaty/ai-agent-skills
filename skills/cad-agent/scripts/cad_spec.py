#!/usr/bin/env python3
"""One design spec -> checked math + AutoCAD, Inventor, Blender and 3D-print outputs.

The spec (JSON, millimetres) is the single source of truth. Every output is
generated from it, so the drawing, the 3D model, the preview and the printed
part all carry the same numbers, and the numbers are checked before anything is
built.

  check SPEC.json                 validate and print the math (volume, mass, walls, fit)
  build SPEC.json --out DIR       write report.json, drawing.dxf (AutoCAD, R12),
                                  autocad_part.lsp (AutoCAD 3D solid via AutoLISP),
                                  inventor_part.py (Inventor via COM, cm units, self-checking),
                                  blender_preview.py (Blender scene + STL export)
  verify-stl SPEC.json FILE.stl   compare an exported mesh's volume and size to the math
  run-blender SPEC.json --out DIR --blender PATH
                                  build, then run Blender headless to make the .blend,
                                  STL and PNG, and verify the STL against the math

Spec:
  {"name": "bracket", "units": "mm",
   "base": {"type": "box", "x": 80, "y": 40, "z": 6}      (corner at origin)
        or {"type": "cylinder", "d": 50, "h": 10},        (axis on Z at origin)
   "holes": [{"x": 10, "y": 10, "d": 5.5}],               (through-holes along Z)
   "material": {"name": "PLA", "density_g_cm3": 1.24},
   "min_wall": 1.5, "printer_bed": [220, 220, 250]}
Standard library only.
"""
import argparse
import json
import math
import os
import shutil
import struct
import subprocess
import sys

SEGMENTS = 128  # mesh resolution for round features; volume error ~0.04 %


class SpecError(ValueError):
    pass


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def num(obj, key, where):
    v = obj.get(key)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
        raise SpecError(f"{where}.{key} must be a positive number, got {v!r}")
    return float(v)


def normalize(spec):
    if spec.get("units", "mm") != "mm":
        raise SpecError("units must be mm (convert before building)")
    base = spec.get("base") or {}
    kind = base.get("type")
    if kind == "box":
        b = {"type": "box", "x": num(base, "x", "base"), "y": num(base, "y", "base"), "z": num(base, "z", "base")}
    elif kind == "cylinder":
        b = {"type": "cylinder", "d": num(base, "d", "base"), "h": num(base, "h", "base")}
    else:
        raise SpecError("base.type must be 'box' or 'cylinder'")
    holes = []
    for i, h in enumerate(spec.get("holes", [])):
        x, y = h.get("x"), h.get("y")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (x, y)):
            raise SpecError(f"holes[{i}] needs numeric x and y")
        holes.append({"x": float(x), "y": float(y), "d": num(h, "d", f"holes[{i}]")})
    mat = spec.get("material") or {"name": "PLA", "density_g_cm3": 1.24}
    return {"name": str(spec.get("name", "part")), "base": b, "holes": holes,
            "material": {"name": mat.get("name", "material"), "density_g_cm3": num(mat, "density_g_cm3", "material")},
            "min_wall": float(spec.get("min_wall", 1.0)), "printer_bed": spec.get("printer_bed")}


def height(b):
    return b["z"] if b["type"] == "box" else b["h"]


def analyse(spec):
    """All the numbers the outputs must agree with."""
    s = normalize(spec)
    b, holes, H = s["base"], s["holes"], height(s["base"])
    issues, walls = [], []
    if b["type"] == "box":
        solid = b["x"] * b["y"] * H
        bbox = [b["x"], b["y"], H]
        for i, h in enumerate(holes):
            r = h["d"] / 2
            edge = min(h["x"] - r, b["x"] - h["x"] - r, h["y"] - r, b["y"] - h["y"] - r)
            walls.append({"between": f"hole {i + 1} and outer edge", "mm": round(edge, 4)})
    else:
        R = b["d"] / 2
        solid = math.pi * R * R * H
        bbox = [b["d"], b["d"], H]
        for i, h in enumerate(holes):
            edge = R - math.hypot(h["x"], h["y"]) - h["d"] / 2
            walls.append({"between": f"hole {i + 1} and outer edge", "mm": round(edge, 4)})
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            a, c = holes[i], holes[j]
            gap = math.hypot(a["x"] - c["x"], a["y"] - c["y"]) - a["d"] / 2 - c["d"] / 2
            walls.append({"between": f"hole {i + 1} and hole {j + 1}", "mm": round(gap, 4)})
    for w in walls:
        if w["mm"] <= 0:
            issues.append(f"{w['between']} overlap or break out ({w['mm']} mm)")
        elif w["mm"] < s["min_wall"]:
            issues.append(f"{w['between']} wall {w['mm']} mm is below min_wall {s['min_wall']} mm")
    removed = sum(math.pi * (h["d"] / 2) ** 2 * H for h in holes)
    volume = solid - removed
    bed = s["printer_bed"]
    if bed and any(a > c for a, c in zip(sorted(bbox), sorted(bed))):
        issues.append(f"part {bbox} does not fit printer bed {bed} in any axis-aligned orientation")
    return {
        "name": s["name"], "units": "mm", "base": b, "holes": holes,
        "volume_mm3": round(volume, 4), "volume_cm3": round(volume / 1000, 6),
        "mass_g": round(volume / 1000 * s["material"]["density_g_cm3"], 4), "material": s["material"],
        "bounding_box_mm": bbox, "min_wall_mm": s["min_wall"],
        "walls": walls, "thinnest_wall_mm": min((w["mm"] for w in walls), default=None),
        "issues": issues, "ok": not issues,
    }


# ---------------------------------------------------------------- AutoCAD (DXF R12)

def dxf(report):
    """2D drawing: top view at the origin, front view below it, dimension notes."""
    b, holes, H = report["base"], report["holes"], height(report["base"])
    out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC",
           "0", "SECTION", "2", "ENTITIES"]

    def line(layer, x1, y1, x2, y2):
        out.extend(["0", "LINE", "8", layer, "10", f"{x1:.4f}", "20", f"{y1:.4f}", "30", "0",
                    "11", f"{x2:.4f}", "21", f"{y2:.4f}", "31", "0"])

    def circle(layer, x, y, r):
        out.extend(["0", "CIRCLE", "8", layer, "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0", "40", f"{r:.4f}"])

    def text(x, y, size, s):
        out.extend(["0", "TEXT", "8", "DIMS", "10", f"{x:.4f}", "20", f"{y:.4f}", "30", "0", "40", f"{size:.4f}", "1", s])

    if b["type"] == "box":
        w, d, x0 = b["x"], b["y"], 0.0
        for seg in ((0, 0, w, 0), (w, 0, w, d), (w, d, 0, d), (0, d, 0, 0)):
            line("OUTLINE", *seg)
        text(0, d + 3, 2.5, f"{w:g} x {d:g} x {H:g} mm")
    else:
        R = b["d"] / 2
        w, d, x0 = b["d"], b["d"], -R
        circle("OUTLINE", 0, 0, R)
        text(-R, R + 3, 2.5, f"D{b['d']:g} x {H:g} mm")
    for i, h in enumerate(holes, 1):
        circle("HOLES", h["x"], h["y"], h["d"] / 2)
        line("CENTER", h["x"] - h["d"] * 0.75, h["y"], h["x"] + h["d"] * 0.75, h["y"])
        line("CENTER", h["x"], h["y"] - h["d"] * 0.75, h["x"], h["y"] + h["d"] * 0.75)
        text(h["x"] + h["d"] / 2 + 1, h["y"] + 1, 1.8, f"H{i} D{h['d']:g} THRU @ ({h['x']:g}, {h['y']:g})")
    fy = (-R if b["type"] == "cylinder" else 0) - H - 15  # front view below the top view
    for seg in ((x0, fy, x0 + w, fy), (x0 + w, fy, x0 + w, fy + H), (x0 + w, fy + H, x0, fy + H), (x0, fy + H, x0, fy)):
        line("OUTLINE", *seg)
    for h in holes:
        for xe in (h["x"] - h["d"] / 2, h["x"] + h["d"] / 2):
            line("HIDDEN", xe, fy, xe, fy + H)
    text(x0, fy - 5, 2.5, f"FRONT VIEW  volume {report['volume_mm3']:g} mm3  mass {report['mass_g']:g} g ({report['material']['name']})")
    out += ["0", "ENDSEC", "0", "EOF"]
    return "\n".join(out) + "\n"


def autolisp(report):
    """AutoCAD 3D solid: (load "autocad_part.lsp") then type BUILDPART."""
    b, holes, H = report["base"], report["holes"], height(report["base"])
    lines = [f";; {report['name']} - generated from the spec; units mm. Load, then run BUILDPART.",
             "(defun c:BUILDPART (/ base hole oldos)",
             "  (setq oldos (getvar \"OSMODE\")) (setvar \"OSMODE\" 0)",
             "  (setvar \"INSUNITS\" 4)"]
    if b["type"] == "box":
        lines.append(f"  (command \"_.BOX\" \"0,0,0\" \"{b['x']:g},{b['y']:g},{H:g}\")")
    else:
        lines.append(f"  (command \"_.CYLINDER\" \"0,0,0\" \"{b['d'] / 2:g}\" \"{H:g}\")")
    lines.append("  (setq base (entlast))")
    for h in holes:
        lines.append(f"  (command \"_.CYLINDER\" \"{h['x']:g},{h['y']:g},-1\" \"{h['d'] / 2:g}\" \"{H + 2:g}\")")
        lines.append("  (setq hole (entlast))")
        lines.append("  (command \"_.SUBTRACT\" base \"\" hole \"\")")
    lines += [f"  (princ \"\\nExpected volume {report['volume_mm3']:g} mm3. Check with MASSPROP.\")",
              "  (setvar \"OSMODE\" oldos) (princ))", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- Inventor (COM)

INVENTOR_TEMPLATE = '''"""{name}: build the part in a running Autodesk Inventor through COM, then check it.

Generated from the design spec. Inventor's API works in centimetres, so every
millimetre value below is divided by 10. Requires Windows, Inventor and pywin32
(pip install pywin32). Run: python inventor_part.py
"""
import sys

SPEC = {spec}
EXPECTED_VOLUME_CM3 = {volume_cm3!r}
K_PART_DOC = 12290       # kPartDocumentObject
K_JOIN, K_CUT = 20481, 20482
K_POSITIVE, K_SYMMETRIC = 20993, 20995


def cm(mm):
    return round(mm * 0.1, 9)  # Inventor API length unit is cm


def connect(client):
    try:
        return client.GetActiveObject("Inventor.Application")  # reuse the open Inventor
    except Exception:
        app = client.Dispatch("Inventor.Application")           # starts a new Inventor process
        app.Visible = True
        return app


def build(app):
    doc = app.Documents.Add(K_PART_DOC, app.FileManager.GetTemplateFile(K_PART_DOC))
    cd = doc.ComponentDefinition
    tg = app.TransientGeometry
    base, holes = SPEC["base"], SPEC["holes"]
    height = cm(base["z"] if base["type"] == "box" else base["h"])
    sk = cd.Sketches.Add(cd.WorkPlanes.Item(3))  # XY plane
    if base["type"] == "box":
        sk.SketchLines.AddAsTwoPointRectangle(tg.CreatePoint2d(0, 0), tg.CreatePoint2d(cm(base["x"]), cm(base["y"])))
    else:
        sk.SketchCircles.AddByCenterRadius(tg.CreatePoint2d(0, 0), cm(base["d"] / 2))
    ext = cd.Features.ExtrudeFeatures
    d = ext.CreateExtrudeDefinition(sk.Profiles.AddForSolid(), K_JOIN)
    d.SetDistanceExtent(height, K_POSITIVE)
    ext.Add(d)
    if holes:
        hs = cd.Sketches.Add(cd.WorkPlanes.Item(3))
        for h in holes:
            hs.SketchCircles.AddByCenterRadius(tg.CreatePoint2d(cm(h["x"]), cm(h["y"])), cm(h["d"] / 2))
        cut = ext.CreateExtrudeDefinition(hs.Profiles.AddForSolid(), K_CUT)
        cut.SetThroughAllExtent(K_SYMMETRIC)
        ext.Add(cut)
    return doc


def verify(doc, tolerance=0.005):
    volume = float(doc.ComponentDefinition.MassProperties.Volume)  # cm^3
    error = abs(volume - EXPECTED_VOLUME_CM3) / EXPECTED_VOLUME_CM3
    print(f"Inventor volume {{volume:.4f}} cm3, spec {{EXPECTED_VOLUME_CM3:.4f}} cm3, error {{error:.4%}}")
    return error <= tolerance


def main(client=None):
    if client is None:
        import win32com.client as client
    doc = build(connect(client))
    ok = verify(doc)
    print("MATCHES SPEC" if ok else "DOES NOT MATCH SPEC - inspect the features before using this part")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
'''


def inventor(report):
    spec = {"base": report["base"], "holes": report["holes"]}
    return INVENTOR_TEMPLATE.format(name=report["name"], spec=json.dumps(spec), volume_cm3=report["volume_cm3"])


# ---------------------------------------------------------------- Blender preview

BLENDER_TEMPLATE = '''"""{name}: Blender preview built from the same spec (1 Blender unit = 1 mm).

Run: blender -b --python blender_preview.py -- OUT_DIR
Writes OUT_DIR/{name}.blend, {name}.stl (for 3D printing) and {name}.png.
"""
import math
import os
import sys

import bpy

SPEC = {spec}
SEGMENTS = {segments}
out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.getcwd()
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = "MILLIMETERS"

base, holes = SPEC["base"], SPEC["holes"]
H = base["z"] if base["type"] == "box" else base["h"]
if base["type"] == "box":
    bpy.ops.mesh.primitive_cube_add(size=1, location=(base["x"] / 2, base["y"] / 2, H / 2))
    part = bpy.context.active_object
    part.scale = (base["x"], base["y"], H)
else:
    bpy.ops.mesh.primitive_cylinder_add(vertices=SEGMENTS, radius=base["d"] / 2, depth=H, location=(0, 0, H / 2))
    part = bpy.context.active_object
bpy.ops.object.transform_apply(scale=True)
part.name = SPEC["name"]
for i, h in enumerate(holes):
    bpy.ops.mesh.primitive_cylinder_add(vertices=SEGMENTS, radius=h["d"] / 2, depth=H + 2, location=(h["x"], h["y"], H / 2))
    cutter = bpy.context.active_object
    mod = part.modifiers.new(f"hole{{i + 1}}", "BOOLEAN")
    mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
    bpy.context.view_layer.objects.active = part
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

mat = bpy.data.materials.new("material")
mat.diffuse_color = (0.55, 0.62, 0.72, 1)
part.data.materials.append(mat)

bpy.ops.object.select_all(action="DESELECT")
part.select_set(True)
bpy.context.view_layer.objects.active = part
bpy.ops.wm.stl_export(filepath=os.path.join(out, SPEC["name"] + ".stl"), export_selected_objects=True)

size = max(part.dimensions)
cx, cy, cz = (sum(v.co[k] for v in part.data.vertices) / len(part.data.vertices) for k in range(3))
bpy.ops.object.camera_add(location=(cx + size * 1.3, cy - size * 1.6, cz + size * 1.4))
cam = bpy.context.active_object
cam.data.clip_end = size * 20
direction = (cx - cam.location.x, cy - cam.location.y, cz - cam.location.z)
cam.rotation_euler = (math.atan2(math.hypot(direction[0], direction[1]), -direction[2]), 0,
                      math.atan2(direction[1], direction[0]) - math.pi / 2)
scene.camera = cam
bpy.ops.object.light_add(type="SUN", location=(0, 0, size * 3))
bpy.context.active_object.data.energy = 3
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.resolution_x, scene.render.resolution_y = 800, 600
scene.render.filepath = os.path.join(out, SPEC["name"] + ".png")
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, SPEC["name"] + ".blend"))
print("BLENDER_PREVIEW_DONE", out)
'''


def blender(report):
    spec = {"name": report["name"], "base": report["base"], "holes": report["holes"]}
    return BLENDER_TEMPLATE.format(name=report["name"], spec=json.dumps(spec), segments=SEGMENTS)


# ---------------------------------------------------------------- mesh check

def read_stl(path):
    with open(path, "rb") as fh:
        data = fh.read()
    tris = []
    if len(data) >= 84 and 84 + 50 * struct.unpack("<I", data[80:84])[0] == len(data):
        n = struct.unpack("<I", data[80:84])[0]
        for i in range(n):
            vals = struct.unpack("<12f", data[84 + 50 * i: 84 + 50 * i + 48])
            tris.append((vals[3:6], vals[6:9], vals[9:12]))
        return tris
    verts = [tuple(map(float, l.split()[1:4])) for l in data.decode("ascii", "replace").splitlines()
             if l.strip().startswith("vertex")]
    return [tuple(verts[i:i + 3]) for i in range(0, len(verts) - 2, 3)]


def mesh_stats(tris):
    vol = 0.0
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for a, b, c in tris:
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        for p in (a, b, c):
            for k in range(3):
                lo[k], hi[k] = min(lo[k], p[k]), max(hi[k], p[k])
    return abs(vol), [round(hi[k] - lo[k], 4) for k in range(3)], len(tris)


def verify_stl(report, path, tolerance=0.005):
    vol, size, n = mesh_stats(read_stl(path))
    vol_err = abs(vol - report["volume_mm3"]) / report["volume_mm3"]
    size_err = max(abs(a - b) for a, b in zip(sorted(size), sorted(report["bounding_box_mm"])))
    return {"triangles": n, "mesh_volume_mm3": round(vol, 4), "spec_volume_mm3": report["volume_mm3"],
            "volume_error": round(vol_err, 6), "mesh_size_mm": size, "spec_size_mm": report["bounding_box_mm"],
            "size_error_mm": round(size_err, 4), "ok": vol_err <= tolerance and size_err <= 0.01}


# ---------------------------------------------------------------- commands

def build(spec, out):
    report = analyse(spec)
    os.makedirs(out, exist_ok=True)
    files = {"report.json": json.dumps(report, indent=2) + "\n", "drawing.dxf": dxf(report),
             "autocad_part.lsp": autolisp(report), "inventor_part.py": inventor(report),
             "blender_preview.py": blender(report)}
    for name, text in files.items():
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    return report, sorted(files)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("spec")
    b = sub.add_parser("build")
    b.add_argument("spec")
    b.add_argument("--out", required=True)
    b.add_argument("--force", action="store_true", help="build even when checks report issues")
    v = sub.add_parser("verify-stl")
    v.add_argument("spec")
    v.add_argument("stl")
    r = sub.add_parser("run-blender")
    r.add_argument("spec")
    r.add_argument("--out", required=True)
    r.add_argument("--blender", default=shutil.which("blender") or "blender")
    r.add_argument("--force", action="store_true")
    args = p.parse_args(argv)
    try:
        spec = read_json(args.spec)
        report = analyse(spec)
    except SpecError as exc:
        print(f"spec error: {exc}", file=sys.stderr)
        return 2
    if args.cmd == "check":
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1
    if args.cmd == "verify-stl":
        result = verify_stl(report, args.stl)
        print(json.dumps(result, indent=2))
        return 0 if result["ok"] else 1
    if not report["ok"] and not args.force:
        print(json.dumps({"ok": False, "issues": report["issues"]}, indent=2))
        return 1
    report, files = build(spec, args.out)
    if args.cmd == "build":
        print(json.dumps({"ok": report["ok"], "out": os.path.abspath(args.out), "files": files,
                          "volume_mm3": report["volume_mm3"], "mass_g": report["mass_g"]}, indent=2))
        return 0
    proc = subprocess.run([args.blender, "-b", "--factory-startup", "--python",
                           os.path.join(args.out, "blender_preview.py"), "--", os.path.abspath(args.out)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if "BLENDER_PREVIEW_DONE" not in proc.stdout:
        print(proc.stdout[-2000:], proc.stderr[-2000:], file=sys.stderr)
        return 3
    result = verify_stl(report, os.path.join(args.out, report["name"] + ".stl"))
    print(json.dumps(dict(result, out=os.path.abspath(args.out)), indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
