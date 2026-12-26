## Areas

This repo is the umbrella: it keeps the skills every area uses (core) and pulls the 10 area repos in as submodules.

```bash
git clone --recurse-submodules https://github.com/hussainaty/ai-agent-skills.git
```

| # | Area | Contents |
|---|---|---|
| 1 | [Software engineering, testing and the build cycle](areas/skills-software-engineering) | 4 own, 9 vendored packs |
| 2 | [Blender and animation](areas/skills-blender-animation) | 1 own, 6 vendored packs |
| 3 | [Finance and stock markets](areas/skills-finance-markets) | 2 own |
| 4 | [CAD and Inventor for circuits and electronics](areas/skills-cad-electronics) | 1 own |
| 5 | [CAD and Inventor for mechanical parts and 3D printing](areas/skills-cad-mechanical-3dprint) | 5 own |
| 6 | [CAD and Inventor for civil and architecture](areas/skills-cad-civil-architecture) | 2 own |
| 7 | [AI, machine learning and agentic work](areas/skills-ai-agents) | 6 own, 5 vendored packs |
| 8 | [Mathematical functions and proofs](areas/skills-math-proofs) | 1 own |
| 9 | [Quantum theory mathematics](areas/skills-quantum-math) | 1 own |
| 10 | [Software security](areas/skills-software-security) | 5 own |

Core skills kept here: `working-context-notebook`, `workflow-preflight`, `session-wrap-up`, `global-memory-recovery`, `workspace-hygiene`, `disk-triage`, `client-profiling`, `scrapegraphai-research`.
Each area repo has its own `tools/` (validator and installer) and can be cloned on its own.

# AI agent skills

A full software-engineering workflow for coding agents (Claude Code, Codex,
OpenCode, Hermes, and anything else that reads the
[Agent Skills format](https://agentskills.io/specification)), plus the skills
it is built from. Each skill is a folder with a `SKILL.md`, plus references
and tested scripts where they help. Original skills are MIT licensed; bundled
third-party skills keep their own licenses ([VENDOR.md](VENDOR.md)).

## The workflow

[`engineering-workflow`](areas/skills-software-engineering/skills/engineering-workflow) takes a request from
idea to a tested, documented, remembered result:

```
0 recall + route ─ 1 research ─ 2 QUESTION GATE (human answers) ─ 3 plan: tasks in waves
     │                                                                   │
     │        ┌───────────── for every task ──────────────┐              │
     │        │ 4 implementer ─ 5 jury (3–5) + judge ─ 6 testing team │ <──┘
     │        └───────────────────────────────────────────┘
     └─ 9 project graph + docs + memory ─ 8 whole-project tests ─ 7 connect tasks (seam tests)
```

- **Research first.** Public evidence (`scrapegraphai-research` + Agent
  Reach), repository context (`graphify`), and client context
  (`client-profiling`, kept private).
- **Questions before building.** Every open question goes to the human in
  one document, marked blocking or non-blocking, with defaults. The workflow
  stops until the blocking ones are answered.
- **Implementer, jury, judge.** Each task has its own implementer agent, a
  blind jury of reviewers with different lenses (`the-jury`), and a judge who
  verifies findings and returns ACCEPT, REVISE, or ESCALATE.
- **A testing team after each task.** Unit, contract, journey, security,
  and visual testers. They test; they never edit production code.
- **Connect, then test the whole.** Seam tests after each wave, then the
  full suite, end-to-end journeys, and release checks.
- **Graph and memory.** The project graph gets task, decision, test, and
  verdict nodes. Memory is written by type (working, semantic, episodic,
  procedural), with one dated `session-wrap-up` file per session.

The full list of collected skills, and where each one fits, is in
[COLLECTION.md](COLLECTION.md).

## Main working flow

Every skill here runs on
[`working-context-notebook`](skills/working-context-notebook): an editable
notebook of exact, sourced facts beside an untouched raw log. Each edit is
validated and checkpointed, and the accepted revision is read back after
context compaction, so a value read early in a long task is still exact at
the end. It needs only files and standard-library Python, so it works the
same in Claude Code, Codex, and OpenCode. The idea comes from the Context
Language Models paper (arXiv 2609.37725);
[`references/implementations.md`](skills/working-context-notebook/references/implementations.md)
lists what was taken from five open implementations and what was left out.

## Session supervisor

[`session-supervisor`](areas/skills-ai-agents/skills/session-supervisor) coordinates related worker sessions, delegates implementation and tests, and supports project-scoped Codex and Claude Code session controls. OpenCode and Hermes require their own separately configured bridges. Automatic Codex wakeup after a rate limit is not yet connected to a verified host dispatcher. See the skill README for setup and limitations.

## Original skills

| Skill | What it does |
|---|---|
| [`engineering-workflow`](areas/skills-software-engineering/skills/engineering-workflow) | The full workflow above: research, question gate, jury-reviewed tasks, testing team, integration, whole-project tests, project graph, memory. |
| [`working-context-notebook`](skills/working-context-notebook) | The main working flow: goal, facts with sources, tracker, ruled-out attempts, and next step in one notebook; `check`/`accept` validate each edit, `recall` re-reads a bounded part of a logged event, `diff` and `history` show what changed, and budget reminders fire at 50, 75, and 90%. |
| [`session-wrap-up`](skills/session-wrap-up) | One dated file of decisions (not dialogue) per session plus one index; reads back only the relevant entries next time. |
| [`chatbot-to-agent`](areas/skills-ai-agents/skills/chatbot-to-agent) | Turns a company chatbot into a safe agent in nine tested layers: system prompt, RAG with citations, MCP tools, role-based access with the user's identity on each tool call, injection guardrails and PII masking, caching and a small/large model router, tracing, evals that gate every change, versioned prompts. |
| [`skill-eval`](areas/skills-ai-agents/skills/skill-eval) | Measures whether a skill helps: runs its eval cases with and without it (isolated home, 3+ runs per arm, free deterministic checks) on top of `claude plugin eval`, and checks the bench first with a lift skill (+1.00) and a placebo (0.00). Reports "too easy" when the baseline already passes. |
| [`disk-triage`](skills/disk-triage) | Read-only table of what fills a disk: size, name, what it is, where photos, videos and downloads came from, and whether it is worth keeping. |
| [`backtest-leakage-guard`](areas/skills-finance-markets/skills/backtest-leakage-guard) | Finds look-ahead and leakage in backtest code, train/test splits and feature dates. |
| [`forecast-check`](areas/skills-finance-markets/skills/forecast-check) | Tests whether saved forecasts really beat a simple guess, by more than luck. |
| [`circuit-rules`](areas/skills-cad-electronics/skills/circuit-rules) | Electrical rule check of a KiCad or JSON netlist: LED current, shorts, resistor power, capacitor voltage, decoupling. |
| [`printability-check`](areas/skills-cad-mechanical-3dprint/skills/printability-check) | STL checks before printing: watertight, bed fit, overhangs, thin walls, loose shells; compares 18 ways to lay the part down. |
| [`gcode-sanity`](areas/skills-cad-mechanical-3dprint/skills/gcode-sanity) | Pre-flight check of printer G-code: homing, temperatures, bounds, first layer, filament and time. |
| [`sheet-metal-bend`](areas/skills-cad-mechanical-3dprint/skills/sheet-metal-bend) | Flat-pattern length, bend deduction, minimum radius, flange and hole distances. |
| [`bolted-joint`](areas/skills-cad-mechanical-3dprint/skills/bolted-joint) | Bolt torque and preload, slip, combined loads, worst bolt of a pattern, thread length, edge distance. |
| [`structural-precheck`](areas/skills-cad-civil-architecture/skills/structural-precheck) | Preliminary beam and column sizing: bending, shear, deflection, buckling. Not a substitute for an engineer. |
| [`concrete-precheck`](areas/skills-cad-civil-architecture/skills/concrete-precheck) | Preliminary reinforced concrete to Eurocode 2: beam steel, stirrups, slender columns. |
| [`lean-check`](areas/skills-math-proofs/skills/lean-check) | Finds `sorry`, new axioms and changed statements in Lean 4 proofs, and compiles them when Lean is installed. |
| [`qasm-verify`](areas/skills-quantum-math/skills/qasm-verify) | Exact equivalence and probability checks for OpenQASM circuits up to 12 qubits. |
| [`agent-and-mcp-safety`](areas/skills-software-security/skills/agent-and-mcp-safety) | Read-only audit of MCP servers, agent settings, hooks and skills. |
| [`dependency-risk`](areas/skills-software-security/skills/dependency-risk) | Vulnerable, fake, too-new or unpinned dependencies. |
| [`secret-scan-and-rotate`](areas/skills-software-security/skills/secret-scan-and-rotate) | Finds leaked keys in files and the whole git history with values masked, flags keys that are gone from the code but still in history, and walks through rotating them without downtime. |
| [`secure-baseline`](areas/skills-software-security/skills/secure-baseline) | Pass/fail security checklist for small projects: secrets, .env handling, lockfiles, debug mode, Supabase service_role in frontend and tables without RLS, open Firebase rules, CORS, JWT/TLS checks, SQL strings, root containers, unsafe GitHub Actions, live security headers and cookies. |
| [`asvs-review`](areas/skills-software-security/skills/asvs-review) | Goes through OWASP ASVS 5.0.0 requirement by requirement and refuses a pass without evidence. |
| [`client-profiling`](skills/client-profiling) | Private per-client profiles from a CRM export, mapped to product capabilities. Refuses to write inside a git repo and skips phone/email columns. |
| [`workflow-preflight`](skills/workflow-preflight) | Before substantive work, picks the smallest set of installed skills that covers the task, or decides none is needed. Includes routing evals. |
| [`agent-workflow-pipeline`](areas/skills-ai-agents/skills/agent-workflow-pipeline) | Coordinates repository context (Graphify), public research, implementation, verification, and optional local model routing across Claude Code, Codex, OpenCode, Hermes, Coder, and TrueForge. |
| [`product-quality-loop`](areas/skills-software-engineering/skills/product-quality-loop) | Plans, implements, and verifies scoped software changes through real user journeys, proportionate tests, visual checks, and authorized release steps. |
| [`remote-agent-graphify`](areas/skills-ai-agents/skills/remote-agent-graphify) | Prepares and refreshes Graphify repository context for agents running in Coder workspaces or the TrueForge harness, with explicit token budgets. |
| [`global-memory-recovery`](skills/global-memory-recovery) | Keeps a device-local, account-independent map of projects and task IDs, so work can continue after an account switch or lost chat. Never stores transcripts or secrets. |
| [`verified-code-translation`](areas/skills-software-engineering/skills/verified-code-translation) | Ports code between languages, especially high-level to C, Rust, or assembly. It orders the work by the dependency graph, untangles cycles, flags lock-order deadlock risks, and runs isolated implementer/adversarial-reviewer pairs in Docker containers that scale up and down. It proves the new "engine" behaves like the old one with black-box differential fuzzing and produces an evidence package for safety-critical review (DO-178C, IEC 61508, IEC 60880, NASA). |
| [`scrapegraphai-research`](skills/scrapegraphai-research) | Web research with ScrapeGraphAI and Exa, Agent Reach install/update for platform content (YouTube, GitHub, Reddit, X, RSS), a key-free route through the local open-source ScrapeGraphAI library (`scripts/sgai_local.py`), plus a scientific mode that scales effort to the question, vets papers (venue, artifacts, scale), and verifies every citation. |
| [`blender-stylized-2d-animation`](areas/skills-blender-animation/skills/blender-stylized-2d-animation) | Builds stylized 2D-look (cel/toon) Blender scenes through the Blender Lab MCP: flat colour bands, inverted-hull outlines, boil animation on twos, procedural fire, Geometry Nodes bubbles. **Animates existing character art without losing detail:** cuts the original drawing into jointed parts (never redraws it), rebuilds hidden joint ends, enforces joint limits, and walks with foot lock, generates jointed motion (each joint follows its parent a few frames late, planted feet locked), blinks and lip-sync from mouth shapes, and gates every step (0 unassigned pixels, rest pose ≥ 35 dB versus the original, edge check on posed frames). |
| [`cad-agent`](areas/skills-cad-mechanical-3dprint/skills/cad-agent) | Designs parts for AutoCAD, Inventor, Blender and 3D printing from one checked spec: dimensions, volume, mass, wall thickness and printer fit are computed first, then a DXF and AutoLISP solid, a self-verifying Inventor COM script, a Blender preview and an STL checked against the math. Fast path through the Sculta MCP (`sculta-3d` 0.5.0, signature-checked) for fillets, gears and STEP export. |
| [`config-root-cause`](areas/skills-software-engineering/skills/config-root-cause) | Finds the cause of a failure that may not be in the code (lock file, environment variable, config, runtime or CI setting, permissions, data): free-model workers survey each area read-only, the supervisor checks their claims, isolates the cause with delta debugging, and fixes only the smallest set of changes. |
| [`workflow-all`](areas/skills-ai-agents/skills/workflow-all) | `/workflow-all` sends one standing instruction to every running Claude Code session to carry on its own task under the engineering workflow, without restarting or dropping work, and reports which sessions received, held or refused it. |
| [`workspace-hygiene`](skills/workspace-hygiene) | Opens an account's browser profile or CLI token only when a task needs it, keeps scratch work off C:, starts project workers in their own window (OpenCode, Claude, Codex or the Antigravity CLI), and at the end of a task closes what it opened and frees RAM and disk. |

## Install

Copy a skill folder into your agent's skills directory:

- Claude Code: `~/.claude/skills/<skill>/` or `<repo>/.claude/skills/<skill>/`
- Codex: `~/.codex/skills/<skill>/` or `<repo>/.agents/skills/<skill>/`

```bash
git clone --recurse-submodules https://github.com/hussainaty/ai-agent-skills
cp -r ai-agent-skills/areas/skills-software-engineering/skills/verified-code-translation ~/.claude/skills/
```

(Already cloned without `--recurse-submodules`? Run `git submodule update --init` inside it.)

Or use the pack tool (standard library only), which verifies hashes and
frontmatter before installing. Each repo has its own manifest, so run it at the
root for the core skills and again inside each area for that area's skills:

```bash
python tools/skill_pack.py verify     # checks manifest.json against skills/ (core skills)
python tools/skill_pack.py list
python tools/skill_pack.py install --help
for a in areas/*/; do [ -f "$a/tools/skill_pack.py" ] && (cd "$a" && python tools/skill_pack.py verify); done
python tools/validate_skills.py          # checks every SKILL.md, core and areas, against the Agent Skills format
```

To change an area skill: `cd areas/<repo> && git switch main`, commit and push there, then
commit the new submodule pin here (`git add areas/<repo>`).

`validate_skills.py` follows Anthropic's
[skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices).
It reports errors for invalid names and descriptions and for broken
references to bundled files. It warns about bodies over 500 lines, long
references without a table of contents, and unlinked references. Run it on
your own skills too.

`areas/skills-ai-agents/adapters/hermes-config.example.yaml` shows a Hermes agent configuration.
The skills reference optional tools (Graphify, ScrapeGraphAI, Coder,
TrueForge, Blender MCP) by name only. No keys or machine-specific
configuration are included.

## How they were tested

- **verified-code-translation:** 26 self-tests (`python tests/test_scripts.py`;
  set `VCT_DOCKER_IMAGE=<image with sh+python3>` to include the Docker
  tests). It also ran end to end: real Claude agents ported a 7-module
  Python program with an import cycle to C11 under the strict profile.
  All 6 units were accepted, and the differential test showed 443 cases
  with 0 divergences. See
  [`references/worked-example.md`](areas/skills-software-engineering/skills/verified-code-translation/references/worked-example.md),
  including the bugs that run found in the skill itself.
- **blender-stylized-2d-animation:** built and rendered headless on Blender 5.2.1 LTS (EEVEE). The cut-out workflow was proven on a real
  character that an earlier AI attempt had redrawn and lost detail on. The rest pose matches the original at 35.6 dB with every freckle
  and boot line intact. Arms are bent by bones, so the elbows have no seam. The eyes blink and the mouth speaks: a closed smile was split
  into upper lip, lower lip and a painted interior, and the Arabic basmala is lip-synced from 24 mouth shapes with the lips shut on every
  b and m. An automatic gate checked all 224 frames of the walk, wave, idle and speech; 223 passed and one has a single near-transparent
  pixel where two outlines meet. Motion reports found no pops after a head-nod sign flip was caught and fixed. The client artwork is not
  published. 19 tests cover the cutter, the patches, the edge gate, foot lock, blinks and lip-sync on synthetic figures (`tests/`).
- **working-context-notebook:** 23 tests (`python tests/test_notebook.py`) cover the validator, recall, reminders, and the benchmark's answer key.
  The recall benchmark (`scripts/bench.py`) has not been run against a model yet, so no measured gain is claimed.
- **scrapegraphai-research:** used for the research behind `verified-code-translation`.
  Sources are in [`references/research.md`](areas/skills-software-engineering/skills/verified-code-translation/references/research.md).

## Important limits

AI-translated code is unverified tool output. `verified-code-translation`
makes verification systematic and produces evidence for qualified reviewers.
It does not certify software, and measured timing is not a worst-case
execution-time (WCET) bound. Read
[`references/safety-critical.md`](areas/skills-software-engineering/skills/verified-code-translation/references/safety-critical.md)
before using it on anything safety-related.

## Third-party skills

Bundled copies, with licenses and local changes, are listed in
[VENDOR.md](VENDOR.md). Skills that are not bundled, with their install
commands, are in [COLLECTION.md](COLLECTION.md).

## Credits

The workflow draws on Bun's Zig -> Rust port write-up, the research papers
listed in `research.md`, and Zha Art's "Eggs in Blender (stylized)"
technique short. The memory rules follow the CoALA-style memory map in
Nerdy Engineering Stuff's "Agent Memory Types Explained" short; the session
wrap-up pattern comes from nocodealex's wrap-up skill reel; the review jury builds
on tech-leads-club's `the-jury`. The working notebook follows the
Context Language Models paper (Shao et al.) and Nerdy Engineering Stuff's short
on it; only ideas were taken from the paper's non-commercial code. Code in `skills/` is original; `vendor/` keeps
its authors' licenses.
