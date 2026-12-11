# Research behind cad-agent

Starting point: Codex's research of 2026-11-24 (notebook `engineering-cad`), which found:
- Kimi K3's published model card mentions CAD work through long-running tool
  use, but documents no proprietary AutoCAD or Inventor controller.
- Autodesk's own MCP servers are Product Help (read-only documentation) and
  Fusion (Fusion only), so neither controls AutoCAD or Inventor.
- Inventor exposes a Windows COM Automation API.

| Finding | Source | Used for |
|---|---|---|
| A training-free VLM agent plans, runs FreeCAD Python, and checks how each command changes the geometry before the next step; it beat VLM baselines and supervised methods on several CAD benchmarks. | Mallis et al., CAD-Assistant, ICCV 2025, arXiv 2412.13810 | The loop: one change, then geometry feedback |
| Python (CadQuery) programs beat command-sequence representations on execution validity and geometric accuracy; failures retried with error feedback (up to 3). | Text2CAD-Bench, arXiv 2605.18430 | Spec/code as the source of truth; fix-and-recheck |
| An agent writing CadQuery improved with feedback from rendering, validation and finite-element analysis (up to 10 revisions); many evaluations use only 4-6 renders. | "Self-Improving CAD Generation Agents with FEA as Feedback", arXiv 2605.17448 | Numeric checks before visual ones; FEA as a later extension |
| 17,900 executable CadQuery programs over 106 industrial part families; direct code access scored well above visual-only question answering. | BenchCAD, arXiv 2605.10865 | Verify numbers from the model, not only the picture |
| Benchmark scores submitted STEP/BREP files; reference baseline iterates code with per-turn rendered feedback. | huggingface/cadgenbench | Output-based verification |
| A small generate-render-review loop gained little (mean IoU 0.186 vs 0.172, within noise). | vishal9483/mecagent-technical-test (GitHub) | Do not rely on visual review alone |

New since Codex's research (2026-12-01): many more AutoCAD and Inventor MCP
servers exist, including dual engines (live COM plus headless ezdxf) and
servers that run arbitrary scripts. See [connectors](connectors.md).
