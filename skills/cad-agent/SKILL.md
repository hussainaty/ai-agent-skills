---
name: cad-agent
description: Lets any coding agent design parts for AutoCAD, Autodesk Inventor, Blender and 3D printing from one checked design spec - real dimensions, volume, mass, wall thickness and printer fit computed first, then a DXF drawing and AutoLISP solid for AutoCAD, a self-verifying Inventor COM script, a Blender preview and an STL whose mesh is checked against the math. Also routes to vetted live MCP connectors when AutoCAD or Inventor is installed. Use for mechanical parts, brackets, plates, flanges, enclosures, fixtures and 3D-print jobs, or when the user wants an agent to work inside AutoCAD or Inventor.
metadata:
  short-description: Spec-first CAD for AutoCAD, Inventor, Blender and 3D printing, with checked math
---

# CAD Agent

There is no special "AI inside AutoCAD". Strong CAD agents (Kimi K3's CAD demos,
CAD-Assistant at ICCV 2025) combine a capable model, tools that operate the CAD
program, and **feedback from the resulting geometry** after each step. This skill
supplies the tools and the feedback for any agent. Evidence and sources:
[research](references/research.md).

## The loop

1. **Requirements first.** Collect units (mm), overall size, hole sizes and
   positions, material, minimum wall, tolerances and the target: AutoCAD drawing,
   Inventor part, 3D print, or all. Ask only for what you cannot infer; say what
   you assumed.
2. **Write the spec** (`scripts/cad_spec.py` docstring has the format): a box or
   cylinder base plus through-holes, material density, `min_wall`, optional
   `printer_bed`. Spec-as-code beats command sequences for validity and accuracy
   (Text2CAD-Bench).
3. **Check the math before building.**
   `python scripts/cad_spec.py check spec.json` prints the volume, mass, bounding
   box, every wall thickness and any rule violations: a hole breaking out of the
   part, holes overlapping, a wall thinner than `min_wall`, or a part too big for
   the printer bed. Fix the spec until it reports `"ok": true`. Do not build
   around a violation unless the user accepts it (`--force`).
4. **Build every target from the same spec.**
   `python scripts/cad_spec.py run-blender spec.json --out DIR --blender <blender.exe>`
   writes:
   - `drawing.dxf`: top and front views, for AutoCAD (R12, any version);
   - `autocad_part.lsp`: the 3D solid in AutoCAD (`(load "...")`, then `BUILDPART`; `MASSPROP` shows the volume);
   - `inventor_part.py`: builds the part in a running Inventor through COM, in cm,
     then compares Inventor's own volume to the spec and fails on a mismatch above 0.5 %;
   - `blender_preview.py`, plus the `.blend`, `.png` and `.stl` it produces.

   Without Blender, use `build` instead of `run-blender`.
5. **Verify the result, not the script.** `run-blender` measures the exported STL's
   volume and size against the spec (tolerance 0.5 %; round features carry about
   0.04 % faceting error). Look at the PNG. For anything else exported, run
   `verify-stl spec.json part.stl`. One change per iteration; re-check after each.
6. **Report** the numbers (volume, mass, thinnest wall), the files, the
   verification result, and what was not verified live.

## Fast path: Sculta (shapes the spec generator cannot make)

When the `sculta` MCP server or CLI is available (on demand: `workspace-hygiene/scripts/mcp-on-demand.py`, or `ai-work.ps1 -Mcp sculta`), use it for parts beyond box or
cylinder bases: fillets and bevels, pockets, ribs, shells, bosses, gears, threads,
lofts. It builds closed solids from short scripts, refuses booleans it had to fake,
renders a 4-view PNG without a GPU and exports GLB, STL, 3MF and STEP. Keep the
same loop: write the numbers first, build, then read the result back (`inspect`:
`WT=ok NM=0`, genus = number of through-holes, volume, size) and **look at the
render**, because a valid solid can still be the wrong shape. Measured on this
laptop (2026-12-24): three parts in 0.53 s through the MCP server against 3.5 s in
a warm Blender, with about 5x shorter scripts and volumes matching Blender's to
0.01 mm3. Setup, pitfalls and tested examples: [Sculta](references/sculta.md).

## Live AutoCAD or Inventor

The scripts above work without either program installed. To let an agent
operate a running AutoCAD or Inventor, add an MCP connector. Vet it first using
[connectors](references/connectors.md): Windows only, full AutoCAD (not LT) for
COM, and turn off or gate any tool that runs arbitrary code. Then keep this
skill's loop: change one thing, read the geometry back through the connector,
compare it to the spec's math, and stop on a mismatch.

## Limits

- Geometry covered by the generator: box or cylinder bases with vertical
  through-holes. Fillets, pockets, ribs, shells, gears and threads go through
  Sculta; sheet metal and complex assemblies through a live connector or by hand,
  checked with the same loop.
- Circuit and electrical drawings are not generated here. Use AutoCAD
  Electrical or an EDA tool, and still verify the outputs.
- Computed mass and walls are geometry checks, not engineering approval. Load,
  stress and safety decisions need a qualified engineer; production drawings need
  review.
- The Inventor and AutoLISP outputs were tested against a recording fake and for
  syntax, not in live Inventor or AutoCAD. Run them on a disposable file first.
