# The full collection

This is everything the [engineering workflow](areas/skills-software-engineering/skills/engineering-workflow) can
use. Where each skill fits is listed in
[`areas/skills-software-engineering/skills/engineering-workflow/references/skill-map.md`](areas/skills-software-engineering/skills/engineering-workflow/references/skill-map.md).

## Bundled in this repository

- **Original skills** (`skills/`, MIT): `engineering-workflow`,
  `session-wrap-up`, `client-profiling`, `workflow-preflight`,
  `agent-workflow-pipeline`, `product-quality-loop`, `scrapegraphai-research`
  (with Agent Reach), `verified-code-translation`, `remote-agent-graphify`,
  `global-memory-recovery`, `blender-stylized-2d-animation`.
- **Third-party copies** (`vendor/`, each under its own license): see
  [VENDOR.md](VENDOR.md).

## Install from source

These are not bundled. Install them from their authors, and review each one
first: skills run with your agent's full permissions.

```bash
# Review jury and judge (Phase 5)
npx skills add tech-leads-club/agent-skills --skill the-jury --agent claude-code

# softaworks agent toolkit (44 skills: requirements-clarity, qa-test-planner,
# c4-architecture, session-handoff, mermaid-diagrams, skill-judge, ...)
npx skills add softaworks/agent-toolkit --agent claude-code

# Browser automation, security, testing
npx skills add vercel-labs/agent-browser --agent claude-code
npx skills add usestrix/strix --skill application-security-testing --agent claude-code
npx skills add alinaqi/maggy --skill playwright-testing --agent claude-code
npx skills add wshobson/agents --skill code-review-excellence --agent claude-code

# Frontend and React
npx skills add pbakaus/impeccable --agent claude-code
npx skills add vercel-labs/agent-skills --skill react-best-practices --agent claude-code
npx skills add anthropics/skills --skill frontend-design --agent claude-code

# Client and account research (for client-profiling)
npx skills add anthropics/knowledge-work-plugins --skill account-research --agent claude-code
npx skills add phuryn/pm-skills --skill ideal-customer-profile --agent claude-code

# Animation (each for its own job; the bundled blender skill covers cut-out animation of existing art)
npx skills add rig-c/core --agent claude-code                 # Spine rigs and motion, validated, with variants to vote on
npx skills add RobLe3/cc-blender-skill --agent claude-code    # Blender 3D + an animation review gate
npx skills add scenario-labs/skills --agent claude-code       # generated assets and Blender 3D animation
npx skills add heygen-com/hyperframes --agent claude-code     # HTML written as video
# GenielabsOpenSource/spine-animation-ai exports to Spine, but its splitter regenerates the art with an image
# model: avoid it when the artist's pixels must be kept. calesthio/OpenMontage (AGPL-3.0) is a full video pipeline.

# Video, code search, prompts, skill discovery
npx skills add remotion-dev/skills --agent claude-code
npx skills add ast-grep/agent-skill --agent claude-code
npx skills add vercel-labs/skills --skill find-skills --agent claude-code
```

### Memory and session tools (reviewed 2026-12-20)

This pack already covers working memory (`working-context-notebook`), one file
per session (`session-wrap-up`) and the device map (`global-memory-recovery`).
Run at most one automatic memory tool beside them: each one adds hooks and
context to every prompt.

| Tool | What it is | Fit here |
|---|---|---|
| [ribbon](https://github.com/robonuggets/ribbon) | Band showing usage left, reset times and prompt-cache state. Not memory. Local only | Good: helps with rate-limit handoffs. `areas/skills-software-engineering/vendor/ribbon` |
| [gstack](https://github.com/garrytan/gstack) | Review, QA, planning and shipping skills plus a destructive-command guard. Not memory, though it can feed gbrain | Partial: overlaps `engineering-workflow`; the guard and `/review` add most. Windows gets minimal support; about 1.1 GB installed |
| [gbrain](https://github.com/garrytan/gbrain) | Searchable memory over Markdown, shared by agents through MCP | Overlaps claude-mem. Documented for macOS and Linux. The default local database serves one session at a time, so parallel sessions need one shared `gbrain serve --http`. Archives conversations locally by default (`gbrain transcripts archive off`) |
| [mem0 CLI](https://github.com/mem0ai/mem0/tree/main/cli) | Hosted memory API | Every note goes to mem0's servers: never client data, secrets or private project facts. `init --agent` creates an account key |
| [minimal](https://github.com/gominimal/minimal-skills) | Sandboxed dev boxes. Not memory | Installer covers Linux and macOS only, so WSL on Windows. `areas/skills-software-engineering/vendor/minimal-skills` |

```bash
claude plugin install ribbon --marketplace robonuggets/ribbon

# gstack, light: prefixed names (/gstack-review), no browser download, only the destructive-command guard
git clone --single-branch --depth 1 https://github.com/garrytan/gstack.git ~/.claude/skills/gstack
cd ~/.claude/skills/gstack && ./setup --prefix --no-browser --no-harness-auto --no-plan-tune-hooks --no-timeline-stop-hook
```

Also used: [mattpocock/skills](https://github.com/mattpocock/skills) (`tdd`,
`grilling`, `code-review`),
[rebelytics/one-skill-to-rule-them-all](https://github.com/rebelytics/one-skill-to-rule-them-all)
(`task-observer`),
[alirezarezvani/claude-skills](https://github.com/alirezarezvani/claude-skills)
(`senior-prompt-engineer`), and
[Panniantong/agent-reach](https://github.com/Panniantong/agent-reach) (CLI,
installed per `scrapegraphai-research/references/agent-reach.md`).
