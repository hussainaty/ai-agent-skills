# Live connectors (MCP) for AutoCAD and Inventor

None of these has been installed or audited here; the claims below come from
each project's own description (search of 2026-12-01). Vet before use.

## Vetting checklist

1. Read the source, not only the README. COM servers run as you, with full
   access to your files.
2. Look for tools that run arbitrary code: `execute_python`, `script`,
   PowerShell or AutoLISP eval. Disable them, or allow them only per call.
3. Check the license, recent commits and open issues. Prefer projects with tests.
4. Pin a release or commit. Install into its own virtual environment.
5. First run on a disposable drawing or part, never on production files.
6. Check that COM calls are serialized. AutoCAD's automation is single-threaded,
   and `Dispatch("Inventor.Application")` starts a new Inventor unless the
   server attaches to the running one.

## AutoCAD (full AutoCAD on Windows; LT has no COM)

| Project | Claims | Note |
|---|---|---|
| rlongdragon/autocad-mcp | AutoCAD 2026 via ActiveX/COM: 2D geometry, layers, blocks, dimensions, screenshot feedback; mm and degrees; serialized calls | Screenshot feedback fits this skill's loop |
| helgapatel405/Autocad-MCP | 122 tools; live COM plus headless ezdxf; ISO GD&T and tolerance validation | Headless mode works without AutoCAD |
| U-C4N/Autocad-MCP | 240+ tools; COM or headless ezdxf; P&ID, floor plans, takeoffs | Its own benchmark reports missed targets on AutoCAD 2026 |
| LokmenoWer/best-cad-mcp | Drawing, editing, annotation, plotting, 3D solids; single-thread COM | |
| puran-water/autocad-mcp | AutoCAD LT via file IPC and AutoLISP | Can run free-form AutoLISP; may be stale |
| ajaquin8/autocad-mcp | Inspect and edit a running drawing | From Codex's original research |

## Inventor (Windows, Inventor installed)

| Project | Claims | Note |
|---|---|---|
| hsavas/inventor-mcp | Sketches, features, assemblies, joints, drawings, parameters, exports; pywin32 | From Codex's original research |
| effectustasi/autodesk-inventor-mcp | Zero dependencies via PowerShell; includes a `script` tool | Arbitrary script tool: gate it |
| cenitu/inventor-mcp-server | Documents, sheet metal, assemblies, drawings, BOM, interference checks; `execute_python` | Arbitrary Python: gate it |
| Andiveli/mcp-cad | .NET 8, 32 tools, early-bound COM, Inventor since v0.2.0 | |

## Autodesk official

- Product Help MCP (github.com/Autodesk/ai-integrations): read-only documentation
  for AutoCAD, Inventor and others. It is safe to add for looking up commands.
- Fusion MCP: controls Fusion only.
