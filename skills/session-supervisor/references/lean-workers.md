# Lean workers

A headless worker started with plain `claude -p` loads everything an interactive
session loads: user settings and their hooks and plugins, every MCP server, the
skill list and CLAUDE.md. For a scoped worker most of that is unused context that
is paid for again on every turn.

## The flags

`claude_adapter.LEAN_ARGS`, used by `claude_start` (default) and by relay tasks
registered with `--lean`:

| Flag | Effect |
| --- | --- |
| `--setting-sources project,local` | skips user settings, so user hooks and plugins do not run |
| `--strict-mcp-config` (no `--mcp-config`) | loads no MCP servers |
| `--disable-slash-commands` | no skills or custom commands |
| `--exclude-dynamic-system-prompt-sections` | moves per-machine prompt parts out, so parallel workers share the prompt cache |
| `--tools Read,Edit,Write,Bash,Glob,Grep` | file and shell tools only |

`--bare` is not used: it signs in only with `ANTHROPIC_API_KEY` or an
`apiKeyHelper`, never with a Claude subscription login.

Codex: `codex exec --ignore-user-config` skips `$CODEX_HOME/config.toml` (MCP
servers, model defaults) for a new job; a resumed chat keeps its setup. Its
effect has not been measured yet.

## Measurement (2026-12-11)

Task: fix `mean()` in a two-file repo so two unit tests pass, without editing the
tests. Claude Code 2.1.341, `--model haiku`, `--permission-mode acceptEdits`,
three runs per profile, each in a fresh copy of the repo. Input = fresh + cache
read + cache creation tokens, from `--output-format json`.

| Profile | Input tokens | Output | Time | Cost (reported) | Tests |
| --- | --- | --- | --- | --- | --- |
| default | 169,039 / 126,670 / 212,458 | 873 / 981 / 1,223 | 16 / 16 / 20 s | $0.0069 / $0.0066 / $0.0076 | pass, tests untouched, 3/3 |
| lean | 37,146 / 27,759 / 37,706 | 869 / 755 / 843 | 9 / 9 / 12 s | $0.0027 / $0.0012 / $0.0014 | pass, tests untouched, 3/3 |

That is about 78-82% less input and about 45% less time on this task. It is one
small task on one host: the share saved is largest for short workers, where
start-up context dominates, and smaller for long ones.

## Limits

- The worker does not see the user's CLAUDE.md rules, skills or memory. The lead's
  brief carries scope, acceptance tests, the test command and "do not commit".
- No MCP tools inside the worker. Use `lean=false` when the worker needs them, or
  pass a minimal `--mcp-config` in a custom launch.
- T3 Code's `thread start` has no way to pass CLI flags, so T3 threads load the
  full setup.

## Repeat the measurement

Make a throwaway repo, run the same brief with and without `LEAN_ARGS`, and read
`usage` and `total_cost_usd` from `--output-format json`. Accept a change only if
tests still pass.
