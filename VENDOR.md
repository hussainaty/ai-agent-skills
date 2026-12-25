# Third-party skills

After the split, each vendored folder lives in the area repo shown in its path (`areas/<repo>/vendor/...`);
each area repo also has its own VENDOR.md.

These folders are copies of other people's open-source skills, redistributed
under their own licenses (the LICENSE file is kept in each folder). They are
included so the [engineering workflow](areas/skills-software-engineering/skills/engineering-workflow) works out
of the box. All credit goes to their authors; please star and contribute
upstream.

| Folder | Upstream | License | Local changes |
|---|---|---|---|
| `areas/skills-ai-agents/vendor/agent-pods` | [jgharbieh/agent-pods](https://github.com/jgharbieh/agent-pods) | MIT | none. Frozen: upstream is archived |
| `areas/skills-software-engineering/vendor/caveman` | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) | Apache-2.0 (NOTICE; earlier parts MIT) | skills and licence files only, from `95227c7` |
| `areas/skills-software-engineering/vendor/claude-browser-stack` | [jgharbieh/claude-browser-stack](https://github.com/jgharbieh/claude-browser-stack) | MIT | none. Frozen: upstream is no longer available |
| `areas/skills-ai-agents/vendor/claude-collab` | [maarudth/claude-collab](https://github.com/maarudth/claude-collab) | Apache-2.0 | 3 lines added to `package.json`; LF line endings; 2026-12-25: lockfile refreshed and `zod` 4.6.7 (security); MIT licence added for the bundled `piv-*` skills |
| `areas/skills-software-engineering/vendor/coleam00-skills` | [coleam00/skills](https://github.com/coleam00/skills) | MIT | `build-dark-factory/scripts/_test_audit_runner.py` finds its folder from `__file__` instead of the author's hard-coded path |
| `areas/skills-software-engineering/vendor/taste-skill` | [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) (+ taste-skill-classics, imagegen-skills) | MIT | assembled from three repos; see the area's VENDOR.md |
| `areas/skills-software-engineering/vendor/web-scraping` | [bcharleson/webscraping-skill](https://github.com/bcharleson/webscraping-skill) | MIT | none |
| `areas/skills-ai-agents/vendor/graphify` | [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) v0.9.133 | Apache-2.0 (NOTICE: earlier parts MIT) | Updated 2026-12-25 from v0.9.34; skill file and references only; LICENSE, NOTICE and LICENSE-MIT from the same release. CLI must be 0.9.115 or later (GHSA-g6c9-j4vm-mwq4) |
| `areas/skills-ai-agents/vendor/error-analysis` | [hamelsmu/evals-skills](https://github.com/hamelsmu/evals-skills) | MIT | skill folder only; LICENSE fetched from upstream. Frozen: upstream is archived, see `error-discovery` |
| `areas/skills-ai-agents/vendor/error-discovery` | [ai-evals-course/evals-skills](https://github.com/ai-evals-course/evals-skills) @ `80d5f7b` | Apache-2.0 | Added 2026-12-25; `skills/error-discovery` without `agents/openai.yaml`; LICENSE from upstream |
| `areas/skills-software-engineering/vendor/refactor-safely` | [tirth8205/code-review-graph](https://github.com/tirth8205/code-review-graph) @ `b4e03b7` | MIT | Updated 2026-12-25; skill folder only; LICENSE fetched from upstream |
| `areas/skills-software-engineering/vendor/repo-story-time` | [github/awesome-copilot](https://github.com/github/awesome-copilot) @ `72b50b3` | MIT | Updated 2026-12-25; skill folder only; LICENSE fetched from upstream |
| `areas/skills-blender-animation/vendor/blender-skills` | [arjun988/blender-skills](https://github.com/arjun988/blender-skills) | MIT | 95 skills moved from `.claude/skills` to `skills`; the site, assets and `.mcp.json` (starts a Blender MCP server) are left out |
| `areas/skills-software-engineering/vendor/ribbon` | [robonuggets/ribbon](https://github.com/robonuggets/ribbon) | MIT | banner and screenshots left out |
| `areas/skills-software-engineering/vendor/minimal-skills` | [gominimal/minimal-skills](https://github.com/gominimal/minimal-skills) | MIT | plugin manifest and skills only; evals and sandbox hooks left out |

Nothing was removed from these copies except where the table says so. Version-control metadata and
dependency folders (`node_modules`) are not included.

Some skills are not bundled, because their license does not allow
redistribution, the license is unclear, or the skill was not reviewed. Install
those from source; see [COLLECTION.md](COLLECTION.md).

Copyright holders who prefer not to be redistributed here can open an issue,
and the copy will be replaced with an install link.
