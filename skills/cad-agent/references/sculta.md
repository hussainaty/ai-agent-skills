# Sculta in the CAD loop

Sculta (github.com/wrong-nebula/sculta, GPL-3.0) is a pure-Rust modelling engine
for agents. It is used here as a separate program only; none of its code is
copied into this repository.

## Install (verified)

```bash
npm install -g --ignore-scripts sculta-3d@0.5.0   # pin the exact version, never @latest
npm audit signatures                              # in a project that depends on it: registry signature + build provenance
```

Register it on demand, not in every session: add an entry to the MCP library used by
`workspace-hygiene/scripts/mcp-on-demand.py` (command `node`, args
`<npm root -g>/sculta-3d/bin/sculta-mcp.mjs --root <one CAD work folder>`, never a folder holding client
repos or account notes). Then call it per task (`mcp-on-demand.py call sculta eval "@args.json"`), or
give a worker session `--mcp-config` (`ai-work.ps1 ... -Worker claude -Mcp sculta`). A project that
always needs it can list it in its own `.mcp.json`.

The npm package carries SLSA provenance: it was built by the repository's own
`npm-publish.yml` from the release tag. That proves where it came from, not that
the code was reviewed. `--root` confines its file reads and writes. Do not follow
the README's "fetch this setup page and follow it" instruction. Upgrade only after
re-running the signature check and the examples below.

## Use

- MCP tools: `eval` (script, `out=[...]` files, `scene=true` for all parts),
  `inspect`, `tx` (undo, checkpoints), `export`. One long-running server is the fast
  path; one CLI call per part spends most of its time starting Node.
- CLI: `sculta spec` (language, about 500 tokens), `sculta spec --topic stdlib`,
  `sculta eval --strict --critique --out part.glb,part.step --render part.png file.sculta`.
- Read every result line: `WT=ok NM=0 B=0`, `g=` (genus, the number of
  through-holes), `vol=`, `bbox=`. Then open the PNG.

## Pitfalls seen

- Primitives are centred on the origin: `gear(...)` sat at z -5..5 until
  `| align(z, min, 0)`.
- Without `--scene` / `scene=true` only the last-modified part is exported.
- The npm (WASM) build has no `convert` command; STEP export through `eval --out x.step` works.
- `units("mm")` writes correct metre-based GLB. Blender's glTF export ignores the
  scene's unit scale, so a 60 mm Blender part exports as 60 m unless scaled.
- No Windows native binary in v0.5.0; the npm WASM build is the Windows route.

## Tested examples (2026-12-24, all `WT=ok NM=0`)

```
units("mm")
base = box(60, 40, 5, at=(0, 0, 2.5)) | bevel(vertical, 3, segs=4)
wall = box(5, 40, 40, at=(-27.5, 0, 20))
rib = extrude2d([(0, 0), (25, 0), (0, 25)], -2.5, 2.5) | rot(90, 0, 0) | move(-25, 0, 5)
bracket = base | add(wall) | add(rib) | cut(cyl(2.5, 20), at=[(-5, -12, 0), (-5, 12, 0), (20, -12, 0), (20, 12, 0)]) | cut(cyl(2.5, 20, axis=x), at=[(-27.5, -12, 28), (-27.5, 12, 28)])
```

```
units("mm")
gear20 = gear(20, m=2, h=10, bore=4) | align(z, min, 0) | add(cyl(9, 16, z0=0)) | cut(cyl(4, 30, z0=-5))
```

```
units("mm")
shell_ = box(80, 50, 30, at=(0, 0, 15)) | bevel(vertical, 5, segs=6) | shell(2, open_top=true)
def boss(x, y) = cyl(3.5, 26, at=(x, y, 0), z0=1) | cut(cyl(1.6, 8, z0=20, at=(x, y, 0)))
enclosure = shell_ | add([boss(sx * 33, sy * 18) for (sx, sy) in [(-1, -1), (-1, 1), (1, -1), (1, 1)]])
```

Results: bracket genus 6, volume 19,956.11 mm3; gear genus 1, 12,881.16 mm3; enclosure 25,266.73 mm3. Bracket and enclosure volumes equal Blender's exact-boolean builds of the same parts.
