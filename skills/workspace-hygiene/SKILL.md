---
name: workspace-hygiene
description: Open the right account's browser profile or CLI token on demand instead of keeping many accounts open, keep scratch work out of C:, and at the end of every task close the browsers and processes it opened and free RAM and disk. Use whenever a task needs a web dashboard or cloud account (Google, Supabase, Vercel, GitHub), creates scratch files, starts a dev server, or finishes.
---

# Workspace hygiene

The machine has little free RAM and little space on C:. Open what a task needs when it needs it,
and give everything back when the task ends. Scripts are in `scripts/` (Windows PowerShell 5.1).

## Accounts: CLI first, then the visible browser

1. **CLI with a per-account token** when the service has one: Vercel, Supabase, GitHub.
   `scripts/ai-account.ps1 exec <account> -- vercel ls --scope <team>` puts that account's token in
   the child command's environment only. Never print, log or copy a token. If the account has no
   token, ask the user to run `ai-account.ps1 set <account> <vercel|supabase|github>` (hidden input,
   encrypted with Windows DPAPI for their user) and continue with other work meanwhile. Several
   tokens at once: the user fills a file of `account.service=token` lines and runs
   `ai-account.ps1 import <file>`. That encrypts each line, then wipes and deletes the file. Services
   other than vercel, supabase and github set `<SERVICE>_TOKEN`.
   Read `D:\job\ai-browser\accounts.md` first: it maps each account to its projects, URLs and team
   scopes on this machine (local only, no secrets), and lists projects that are forbidden. Add to
   it when the user names a new project.
   A token often reaches a shared team that holds other people's projects. Address only the
   projects the user named, always by name; never run team-wide listings (`vercel project ls`,
   `vercel ls` without a project, team env or domain lists), whose output would show the rest.
2. **The user's own Chrome, visibly, through Claude in Chrome** when only the web UI will do.
   This is the default. Claude Code's Chrome integration (`claude --chrome`, or turned on for good
   with `/chrome`) drives a visible window in the user's real, signed-in profile. Before acting on a
   site it asks ("Claude in Chrome wants to ..."). At login pages and captchas it stops for the user.
   `accounts.md` names which Chrome profile holds which project's accounts. The extension must be
   installed in that profile and signed in to the same Claude account as the session. With several
   browsers connected, `/chrome` chooses one.
   Before a browser task, say which profile, site and steps, and wait for the user's yes.
   Close the tabs you opened when you are done.
3. **Headless fallback**, only when the user approves running unseen. These are separate Chrome
   profiles (for example `client-a`, `client-b`), stored in `D:\job\ai-browser\profiles`:
   - `ai-browser.ps1 list` shows the profiles and which are open.
   - `ai-browser.ps1 open <name> -Url <url>` starts it headless (low RAM). Add `-Headed` only when
     the user wants to watch.
   - `ai-browser.ps1 run <name> -- <agent-browser command>` drives it (`snapshot -i`, `click @e3`,
     `fill`, `get text` ...).
   - `ai-browser.ps1 close <name>` as soon as the browser work is done.
   A missing profile needs the user once: `ai-browser.ps1 setup <name> -Url https://accounts.google.com,https://supabase.com/dashboard/sign-in,https://vercel.com/login`
   opens a normal Chrome window on that profile and they sign in to its accounts. Sign-in is never
   automated: Google may refuse sign-ins from automated browsers, and passwords stay with the user.
   After that the agent opens the profile itself.
4. Outside the Claude in Chrome extension, never close or drive the user's own Chrome window, and
   never use `--auto-connect` on it.
5. Do not pass an existing Chrome profile name (`--profile "Profile 4"`) to agent-browser to borrow
   the user's logins. It copies the profile (about 0.5 GB) into TEMP, which is on C:, and the
   copy is signed out: Chrome encrypts sign-in cookies so they work only in the original profile
   folder (tested 2026-12-11 with Google, GitHub and Vercel). Use the profiles `setup` creates.

## MCP servers on demand

Of the user-scope servers, only `session_supervisor` (main account) loads in every session; plugin
servers and claude.ai connectors are separate, and Codex keeps its own config. The other servers
(sculta, engineering_copilot, openrouter_free, opencode_guarded, opencode_supervisor,
opencode_openrouter, hermes_supervisor, codex_project_metadata, rea) live in
`D:\job\ai-browser\mcp-library.json` (`MCP_LIBRARY` overrides it; same shape as `.mcp.json`, no
secrets) and start only for the task that needs them:
- **One call from any session:** `python <skill>/scripts/mcp-on-demand.py list | tools <server> | call <server> <tool> -`
  (JSON arguments on stdin; or `"@args.json"`). Any Python works: without the `mcp` package the script
  re-runs itself with `MCP_PYTHON` (default the session-supervisor runtime). The server starts, runs
  that tool, and stops. Use `tools` first to see the argument names.
- **Servers that keep state** (opencode and hermes job dispatch and polling, REA's open documents):
  `batch <server> "@steps.json"` runs several calls in one server session; for longer work use a
  session with `--mcp-config` (next item).
- **A whole worker session:** `scripts/ai-work.ps1 <project> "<task>" -Worker claude -Mcp sculta,openrouter_free`
  loads them with `--mcp-config` for that worker only. By hand: `claude --mcp-config (mcp-on-demand.py config sculta)`.
- **A project that always needs one:** put it in that project's `.mcp.json` (project scope).
To add a server, add it to the library, not with `claude mcp add -s user`. Backups of the configs
from before the move: `D:\repo-backups\workflow-update-2026-12-24\*.before-mcp-move`.
Tested 2026-12-24: all 9 library servers started and listed their tools; a call ran from another
project folder with plain `python` and from PowerShell with stdin; a two-call `batch` on
opencode_guarded ran in one session and left no processes; a `claude -p --mcp-config` session saw
sculta's 4 tools.

## Starting a worker for a project

`scripts/ai-work.ps1 <project> "<task>" [-Worker opencode|claude|codex|agy] [-Mcp a,b]` opens a visible window in the
project folder and starts an autonomous worker. It never touches running sessions. Workers follow
the global rule: they decide and act on their own, and ask only before something irreversible or
outward-facing.
- Projects come from `projects.json` in `AI_BROWSER_HOME`. Each entry gives the folder, the Claude
  config folder (the account), the Chrome profile and the project rules. See `projects.example.json`.
- `opencode` (default) runs OpenCode with the free `opencode/deepseek-v4.1-flash-free`. It runs the
  task with `opencode run` (streamed in the window), then reopens the same session in the TUI.
  It uses its own data folder, because a stale key in the user's OpenCode settings blocks the free
  models. It writes only inside the project folder.
- `claude` opens the project's Chrome profile and starts Claude Code with `--chrome --permission-mode auto`
  on the project's account. Use it for anything that needs the browser or a dashboard.
- `codex` runs Codex sandboxed (`-s workspace-write -a never`).
- `agy` runs the Antigravity CLI 1.6.4 (`D:\job\ai-tools\agy\bin\agy.exe`, Google-signed, on the user's
  Google AI Pro sign-in) with `--mode accept-edits -i <task>`; default model `gemini-helium-high`, others
  from `agy models`. Good for long documents, research write-ups and a second opinion; it does not
  generate Veo video (no built-in tool as of 2026-12-24). Check quota with `agy usage`. Headless, read
  only: `agy -p "<prompt>" --mode plan --model gemini-helium-medium` (tested 2026-12-24: correct
  cantilever deflection, 11.5 s). Never pass `--dangerously-skip-permissions`.
- `-DryRun` prints the plan without starting anything.
- `"defaultWorker"` in a project's entry picks its worker when `-Worker` is not given (for example
  `claude` for a project whose work is mostly in the browser).
- `"docker": true` in a project's entry: the launcher starts Docker Desktop when the engine is not
  running, and tells the worker to use `docker compose` in the project folder.
Tested 2026-12-12: a Claude worker drove Chrome Profile 4 visibly; an OpenCode worker edited a file.

## Scratch space

Put every scratch file, clone, download and benchmark for a task in `D:\job\ai-scratch\<task>`, never
directly under a drive root (`D:\name`) and never on C:. A folder directly under a drive root is
protected from deletion by Claude Code's own safety check, so only the user could remove it.

## At the end of every task

Run `scripts/task-cleanup.ps1` once the result is verified and reported:

```
task-cleanup.ps1 -Browsers client-a -Pids 1234 -Scratch D:\job\ai-scratch\<task>
```

- It closes the named browser profiles (or `-AllBrowsers`; with neither it closes profiles idle
  10+ minutes), stops the processes this task started and their children, deletes the task's
  scratch folder, and reports free RAM and C:.
- It refuses to stop agent sessions, editors, shells and system processes, and refuses `node`
  processes that belong to agent tools. Pass only PIDs this task started. **Never stop the user's
  running Claude Code sessions.**
- When C: is below 20 GB free it runs `~/bin/ai-cleanup.ps1 -Force`, which clears only known
  caches.
- Keep anything the user asked for, and anything you are unsure about. Say in the final answer what
  was closed and removed.

A `SessionEnd` hook runs `ai-browser.ps1 sweep -IdleMinutes 15` as a backstop, so a profile left
open by a session that ended is closed later without closing one another session is using.

## Setup on a new machine

Needs Chrome and `agent-browser` (`npm i -g agent-browser`). Data paths: `AI_BROWSER_HOME`
(default `D:\job\ai-browser`), `AI_SCRATCH` (default `D:\job\ai-scratch`), `AI_CLEANUP_SCRIPT`
(default `~\bin\ai-cleanup.ps1`). Account names, tokens and profiles stay on the machine, never in git.
