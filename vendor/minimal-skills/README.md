<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/minimal-mark-light.svg">
    <img src="assets/minimal-mark-dark.svg" alt="Minimal logo" width="120">
  </picture>
</p>

<h1 align="center">minimal-skills</h1>

Claude Code skills for the [Minimal](https://minimal.dev) developer system,
packaged as a plugin, plus the eval pipeline that tests them. Each skill
teaches Claude Code how to drive one part of Minimal (setup, configuration,
networking, diagnostics), and the pipeline tests every skill for trigger
accuracy, answer quality, and drift against the published docs.

The repo also holds the files that tell a coding agent it is running inside
a Minimal sandbox, for Claude Code, Codex, OpenCode, Pi and Maki. See
[Sandbox integrations](#sandbox-integrations).

## Install

```
claude plugin marketplace add gominimal/minimal-skills
claude plugin install minimal@gominimal
```

Or run `/plugin` inside the Claude Code REPL and install `minimal` from the
`gominimal` marketplace.

## Skills

| Skill | What it does |
|---|---|
| `minimal-setup` | Get a repo running in the Minimal developer system: install, `min init`, starting and managing boxes and sessions. |
| `minimal-sandbox` | Work correctly from inside a sandbox (a session or task box): the in-sandbox `min` helper, installing and persisting packages, task limits, what survives where. |
| `minimal-config` | Author and validate `minimal.toml`: packages, stacks, upstream pinning, `mip check`/`min check`. |
| `minimal-loadouts` | Personalize boxes with per-developer loadouts: editors, dotfiles, env vars, patches, composition rules. |
| `minimal-networking` | Box networking: `--network` modes, egress rules, `.min.internal` names, publishing and forwarding ports, `min finalize-install`. |
| `minimal-diag` | Diagnose broken boxes and builds: `min bug` support bundles, uploading one for diagnosis with `min bug --upload` or `min diag upload`, deleting it with `min diag delete`. |

## Eval pipeline

The pipeline has two tiers and two canaries. The binding contract for cases,
checks, and the runner CLI is [evals/SCHEMA.md](evals/SCHEMA.md). The
methodology follows
[Testing Agent Skills](https://www.philschmid.de/testing-skills).

- **PR text tier**: every pull request runs a no-secrets URL lint, then the
  text-tier suite (does the right skill trigger, does no skill trigger on
  negative cases, does the response pass its checks). Each case runs one
  trial, and regression cases gate the merge.
- **Nightly functional tier**: the full suite (3 trials) on runners with a
  real Minimal installed from both the `preview` and `nightly` channels, so a
  Minimal release that breaks a skill surfaces within a day.
- **Obsolescence canary** (nightly, advisory): the text tier re-run with the
  skills not installed. When the bare model passes everywhere, a skill no
  longer adds anything and should be slimmed or retired.
- **Docs-drift canary** (nightly): the job hashes the published `minimal.dev`
  pages the skills link and compares them to `evals/docs-snapshots.json`.
  When a page changes, the job raises a warning and opens a re-baseline pull
  request, so a reviewer re-checks the skill against the page before the
  merge. The job fails only when it cannot fetch a page or open the pull
  request.

Failures of blocking nightly jobs open or update a single tracking issue.

## Dev loop

The LLM recipes need the `claude` CLI on PATH
(`npm install -g @anthropic-ai/claude-code`), authenticated. Locally, sign in
with `claude` login. CI passes a `CLAUDE_CODE_OAUTH_TOKEN` secret generated
with `claude setup-token`. `lint-urls` and `lint-parity` need neither.

```
just lint-urls        # liveness-check every docs URL in the skills
just lint-parity      # assert the minimal README's install and start commands match minimal-setup
just eval             # text tier, all skills, 1 trial
just eval-skill minimal-setup   # text tier, one skill
just triggers         # fast trigger-accuracy pass
just functional       # functional tier; needs a local Minimal install
just obsolescence     # text tier with the skills not installed
just report           # open the latest JSON report
```

## Sandbox integrations

`sandbox/` holds two texts for a coding agent that runs inside a Minimal
sandbox. `primer.md` tells the agent at session start that it is sandboxed
and that the `min` helper lists its own commands. `denial.md` is the
correction the agent gets when a command fails because a tool is missing or
the operation only works on the host. Every agent gets the same words.

| Agent | Files | How the text reaches the agent |
|---|---|---|
| Claude Code | `sandbox/hooks.json`, `session-primer.sh`, `denial-triage.sh` | A SessionStart hook prints the primer. A Bash tool hook prints the denial text. |
| Codex | `sandbox/codex/hooks.json` | `/etc/codex/hooks.json` runs the same two scripts. |
| OpenCode | `sandbox/opencode/plugins/minimal-sandbox.ts` | A plugin adds the primer to the system prompt and the denial text to a failed shell result. |
| Pi | `sandbox/pi/extension.ts` | An extension does the same. A wrapper flag loads it. |
| Maki | `sandbox/maki/README.md` | A wrapper passes the primer with `--append-system-prompt`. Maki gets no denial text. |

Each script, plugin and extension first checks that `/usr/bin/min` is
executable, so it does nothing outside a sandbox. The README in each
directory lists the install path of every file and the upstream version its
facts were read from.

Only the Claude Code files are installed by a package today (see Notes). The
Codex, OpenCode, Pi and Maki files have not been run inside those agents.
`evals/test_sandbox_assets.py` runs the scripts, the plugin and the extension
against stub payloads.

## Repo layout

```
.claude-plugin/       plugin and marketplace manifests
skills/               one directory per skill, each with a SKILL.md
sandbox/              primer and denial text for sandboxed agents, with each agent's wiring
evals/                eval harness: runner.py, checks.py, cases/, SCHEMA.md
.github/workflows/    pr-evals.yml (PR gate), nightly-evals.yml (nightly tier)
justfile              local dev-loop recipes
```

## Notes

- Skills link the published docs at `minimal.dev` instead of restating them.
  The URL contract is in [evals/SCHEMA.md](evals/SCHEMA.md).
- The skills describe Minimal 0.8, on the `preview` channel. For a 0.7
  install, read https://minimal.dev/docs/0.7 instead.
- Behavior claims are checked against a real install of that release. The
  skills link anything the reference documents instead of restating it.
  Where the running `min` and the published docs disagree, the skill states
  what the running `min` does.
- Sandboxed Claude Code sessions get this content through the
  `claude-code-minimal-plugin` package in `gominimal/pkgs`, which fetches a
  tagged snapshot of this repo and assembles `skills/minimal-sandbox/` plus
  the `sandbox/` hooks into an in-sandbox plugin. A session gets that plugin
  when its project lists the `claude` package, which installs `claude-code`
  and the plugin together. The `claude-code` package alone does not install
  the plugin. A marketplace install on a developer host ships the skills
  only, never the hooks.

## License

MIT, see [LICENSE](LICENSE).

The optional LLM style judge (`--judge`) uses the Anthropic SDK and needs
`ANTHROPIC_API_KEY`. The default pipeline authenticates the `claude` CLI
alone and never requires it.
