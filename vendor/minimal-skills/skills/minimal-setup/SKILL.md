---
name: minimal-setup
description: Use when the user wants to install or upgrade Minimal, sign in with min auth login, set up a project with min init, start, attach to, list or remove min boxes and sessions with min session start or min box, develop a repo in a Minimal box, or script boxes in CI. Do not use for working inside a box (minimal-sandbox), minimal.toml authoring (minimal-config), loadouts (minimal-loadouts), box networking or preview URLs (minimal-networking), diagnostics bundles (minimal-diag), or non-Minimal sandboxes like venv, Docker, or direnv.
---

# Minimal setup and boxes

These skills describe Minimal 0.8. On a 0.7 install, read
https://minimal.dev/docs/0.7 instead.

Minimal runs each project's work in a box, an isolated Linux environment
built from the project's `minimal.toml`. Every session and every task is a
box. `min` is the host CLI. `mip` is the package and build CLI, and it exists
on Linux only, so a macOS user has no `mip`. Its reference is at
https://minimal.dev/docs/reference/cli-mip.
Read the box model at https://minimal.dev/docs/concepts/domain-model and the
full command reference at https://minimal.dev/docs/reference/cli-min instead
of guessing flags.

## Install

Install with the shell installer, which runs on Linux x86_64 and aarch64 and
on macOS with Apple Silicon:

```shell
curl --proto "=https" --tlsv1.2 -fsSL https://go.minimal.dev/preview/skill | sh
```

Minimal 0.8 ships on the `preview` channel first. `stable` holds the release
line before it, and `unstable` and `nightly` hold development builds. Swap
the channel segment of the `go.minimal.dev` URL to pick another channel, and
keep the `/skill` after it, which only marks where the command was copied
from. Pass `--version <version>` to the installer for a specific release.
Check the install with `min --version` in a new shell. The install page at
https://minimal.dev/docs/start/install lists the requirements for each
platform.

Upgrade by running the same command again. An upgrade stops the daemon,
which ends every running box, so the installer asks first.
`MINIMAL_INSTALL_FORCE_STOP=1` skips the question in scripts. Before going
from 0.7 to 0.8, read https://minimal.dev/docs/start/upgrade-from-0-7.
Uninstall from the same channel with `sh -s -- --uninstall`.

The installer never asks for root. The one step that needs it is
`min finalize-install`, which runs every privileged item the machine still
lacks in one `sudo` call, `kvm` group membership on Linux included. Until it
runs, Minimal works and the hostname proxy serves box names. The
minimal-networking skill covers the proxy.
`--show` lists what is missing and runs nothing, `--show --script` prints
the script, and `--undo` removes it all. A login that began before the
`kvm` membership still gets the VM provider, through `sg kvm`, where the
host has `sg`. Without `sg`, the membership takes effect at the next login.

Once a day, `min` asks update.minimal.dev whether its channel has a newer
release. The first short command at a terminal, such as `min ls` but not
bare `min`, discloses this on stderr. The check never writes to stdout or
changes an exit code. Any of `MINIMAL_TELEMETRY=0`, `DO_NOT_TRACK`, `CI`,
`OTEL_SDK_DISABLED=true` or `[telemetry] enabled = false` in `config.toml`
turns it off. `min update-check --dry-run` prints the request and the switch
that stops it. The telemetry reference is at
https://minimal.dev/docs/reference/telemetry.
`min update` is unrelated. It re-pins the project's upstream and is not a
self-update.

## Onboard a project

1. Run `min auth login` once on the host. It signs in to GitHub, keeps the
   sign-in in the host keychain, and asks the user to install the Minimal
   GitHub App on the repositories their boxes may reach. On a machine with
   no browser, use `min auth login --device`.
2. Run `min` in the project directory. It attaches to the project's box.
   With no box for the project, it attaches to the user's one other box, or
   opens a picker when there are several. With no box at all, it starts one
   from the directory and attaches the terminal. `min session start` starts
   another box. When `min` asks to approve the GitHub sign-in for the
   project, choose `Yes, for every box in <project>`.
   Run `min` again later to attach to that box.

GitHub access and secrets need a VM-backed host: macOS, or Linux where
`/dev/kvm` opens for the user. A box started before `min auth login` has no
GitHub token, so remove it and start a new one. The box hands the sign-in to
`git` over HTTPS only, so an SSH `origin` fails. For a walkthrough, see
https://minimal.dev/docs/start/getting-started

To share the setup, run `min init` in the repository root. It detects the
stack, shows the `minimal.toml` it proposes, and writes it when the user
accepts. `-y` skips the question, and off a terminal `min init` refuses
without it. It refuses to replace an existing file unless given `--force`.
The file holds the `[upstream]` pin, `[defaults] state_key = "dev"`,
`[defaults.network] uses = ["github"]` when `origin` is on github.com, and a
`[sessions.default]` entry whose `packages` list the box's tools. Add the
team's tools there and commit `minimal.toml`. For stacks, tasks, upstream
pins and the rest of the schema, hand off to the minimal-config skill. The
schema reference is at https://minimal.dev/docs/reference/minimal-dot-toml.

`min session start` creates a new box from a session entry and attaches the
terminal. It never reuses an existing box. `--detach` creates the box,
prints its id and returns, which is the form for headless use.

The box gets a copy of the project at `/workbench`. A directory that is not a
version control root and has no `minimal.toml` gets the question
`Upload all files from this directory?`, and the default No starts the box
with an empty workspace. `min` does not read `.gitignore`, so a `.env` file in
the project reaches the box. `min` leaves a linked Git worktree's `.git` file
out of the upload, so the box holds the files but no repository. Use a
regular clone when the box must commit.

A missing `minimal.toml` does not block a start. The box gets a default
`minimal.toml` in its own workspace, and the host checkout stays as it was.

## Providers on Linux

On Linux, `min` can host boxes two ways, and the choice changes how a box
sees the network. `--provider` is a global flag, accepted on every
subcommand.

- `local-minvmd` runs minimald inside the minvmd micro-VM, the same topology
  macOS uses. It is the default where `/dev/kvm` opens for the user.
  `--vm <name>` works with this provider only and runs a named VM with its
  own state beside the default one.
- `local` runs minimald natively on the host, the default where `/dev/kvm`
  does not open. A box with no `network.mode` shares the host's network
  namespace, which is the `host_ip` mode. The `own_ip` mode isolates the box
  into its own namespace.

Without `--provider`, `min` reads `MIN_PROVIDER`, then the top-level
`provider` key of `config.toml`, then checks `/dev/kvm`. macOS has no choice
to make, because minvmd is the only backend there.

Each provider keeps its own boxes. `min ls` lists only the chosen provider's
boxes, so pass the same `--provider` to `ls`, `box rm` and the other verbs
that you passed when starting the box. Otherwise the box looks like it
vanished. For reaching the host or a peer box, use minimal-networking.

## Box lifecycle

- `min ls` lists every box of every project, the same as
  `min box list --all`. `min session list` lists this project's session
  boxes, and `--all` covers every project.
- `min session attach [BOX]` re-enters a session box by name, id, or a unique
  id prefix. With no argument it picks this project's running session box,
  or starts its only stopped or exited one again.
- Detach with `ctrl-]` then `d`. The box keeps running. Exiting the shell
  ends the box in the `exited` state and keeps its files, unless the entry
  sets `lifetime = "until_stopped"`. Rebind the chord under `[session-keys]`
  in `config.toml`. The reference is at
  https://minimal.dev/docs/reference/loadouts#session-keys.
- An attach exits 0 on detach or shell exit, and 254 when the daemon ends it
  through removal, another attach or shutdown. It exits 255 when the
  connection fails, and 1 when the daemon refuses it.
- The attach shell is bash unless the composed `SHELL` names a supported
  shell: `SHELL = "/usr/bin/fish"` in the entry's `env_vars` plus the `fish`
  package opens fish on attach. An entry that sets `exec` runs that command
  on the terminal in place of the shell, and `SHELL` does not change it.
- `min box rename <BOX> <NEW_NAME>` renames a box. A name is one DNS label
  and is not shaped like a box id. The names `host`, `local`, `localhost`,
  `minimald` and `self` are reserved. Unnamed boxes take `<project>` or
  `<project>-<entry>`, with `-<n>` added on a clash. If another box already
  holds a `--name`, `min` refuses the start with exit 2. Every box is
  reachable as `<name>.min.internal`, which minimal-networking covers.
- `min box exec <BOX> -- <COMMAND>...` runs a command in a running box and
  exits with its code. It runs the words with no shell, so use
  `sh -c '...'` for pipes and `$VAR`. It refuses a stopped box with exit 2.
  Start the box first with `min box resume --detach <BOX>`.
- `min box stop <BOX>` stops a box and keeps it. It refuses a box that is
  still being created, so run it again once `min ls` shows the box running.
  `min box rm <BOX>` removes a stopped or exited box, and `--force` stops a
  running one first. Without `--force` it checks for changed files and
  unpushed commits, and off a terminal it refuses such a box with exit 2.
  `min box prune` removes every stopped or exited box across every project.
  It keeps and names a box that holds such work or that it cannot check,
  and `--force` removes those too. `--dry-run` previews and `-y` skips the
  question.
- `min host stop <HOST>` stops every running box on a host, then its daemon.
  The boxes stay. `min host list` names the hosts. `--force` on a VM host can
  lose data not yet written inside the VM.

## Scripting and CI

- Off a terminal, `min` asks nothing. It implies `--no-input`, and a choice
  that needs an answer fails with the candidates or a ready-to-paste rule.
  Bare `min` off a terminal starts nothing and exits 0, so start boxes with
  `min session start --detach`. Without `--detach` and a terminal, it exits 2.
- Inherited vars need approval, so allow-list them before the first headless
  run. `<config>/minimal/user_policy.toml` gates every `{ inherit = true }`
  name from the project, and its reference is at
  https://minimal.dev/docs/reference/user-policy. A headless start prints
  the snippet naming what is missing, but only once it failed:

  ```toml
  [vars]
  allow = ["MY_APP_*", "RUST_LOG"]   # exact names or globs
  ```
- The same file's `[hooks]` section, keyed on the project root, decides
  whether project lifecycle hooks run. For a project the file has not
  decided, a headless start fails and prints the stanza to paste. Hooks
  from the user's own loadouts need no entry.
  `min` records `--no-hooks` on the box, so later attaches skip hooks too.

  ```toml
  [hooks]
  allow = ["/abs/path/to/project"]
  ```
- A credential, such as the GitHub sign-in or a stored secret, needs the
  project approved.
  Off a terminal an unapproved start exits 2, so answer the prompt once at a
  terminal or add a `[credential-rules]` rule to `user_policy.toml`.
- Prefer a declared task for work that runs more than once, such as CI
  steps, agent wrappers and test lanes, and run it with
  `min task run <TASK>`. A task is committed and reviewable, runs in a box of
  its own, and exits with the task's code. The box stays afterwards, and
  `min task list` lists it. `-C <DIR>` runs another project's task. The
  minimal-config skill owns the schema, and its reference is at
  https://minimal.dev/docs/reference/tasks.
- For one-off work against a box you already have, use `min box exec`.
  `min session attach` opens an interactive shell and takes no command.
- Start the daemon before fanning out concurrent `min` commands. With no
  daemon running, each client races to start one. The losers fail with
  `Failed to ensure the minimald daemon is running`, and the winner's box is
  healthy. Warm the daemon with one `min ls`, then parallelize.
- Read box state with `min ls -o json` or `min session list --json`. Each
  prints one JSON array with an object per box. Each object has `id`,
  `name`, `state` and `project`, and `state` is `running`, `stopped` or
  `exited`. A failure under `-o json` writes one `min/v1/error` object on
  stderr with a `code` to branch on. The table is for people and its layout
  can change. Set `MINIMAL_TELEMETRY=0` in scripts anyway, even though `CI`
  already stops the update check.
- Commits made in a box stay there until the host pulls them. In the host
  checkout, run `git pull min://<box>`, or `git fetch min://<box>` to merge
  nothing. `git push min://<box>` sends host commits into the box. The
  `git-remote-min` helper, which serves `min://` URLs, comes with `min` on
  the host.

## Inside a box

Everything an agent does from inside a box belongs to the minimal-sandbox
skill, so hand off there. That covers installing tools with the in-box `min`
helper, persisting dependencies, task limits and what survives where. The
in-box helper is a different tool from the host `min` CLI. Its reference is
at https://minimal.dev/docs/reference/sandbox-operations.

To run Claude Code inside a box, add the `claude` package to the entry's
`packages`. `min add --box claude` writes it to `[defaults.session]`. The
`claude` package installs Claude Code together with the Minimal plugin, which
gives the agent in the box the minimal-sandbox skill and its hooks. Store
the Claude token on the host with `min secret set claude-code-oauth-token`
and name the services in the entry's `network.uses`, rather than inheriting
a token every process in the box can read. Ask the user before putting any
credential into a box. The recipe is at
https://minimal.dev/docs/how-to/run-an-agent

## Loadouts

Personal tooling, such as an editor, dotfiles or env vars, belongs in a
loadout applied with `min session start --loadout NAME`, and not in the
committed `minimal.toml`. Authoring loadout files, selection defaults, and
composition conflicts belong to the minimal-loadouts skill. Hand off there.

## When something breaks

Tell the user about `min bug`. It collects a diagnostic bundle to share with
the Minimal team. The minimal-diag skill owns the diagnostics workflow, so
hand off there.
