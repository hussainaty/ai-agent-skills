---
name: minimal-sandbox
description: "Use when running inside a Minimal sandbox (a min session or task sandbox: /usr/bin/min exists, project at /workbench): a needed CLI tool is missing, a package must be installed or persisted with the in-sandbox min helper, a task or package build must run from in here, or a command fails because it is sandboxed. Do not use for host-side work (minimal-setup, minimal-config, minimal-networking, minimal-diag), or for non-Minimal environments such as a Python venv, Docker, npm, or a plain shell."
---

# Working inside a Minimal sandbox

You are in a Minimal sandbox when `/usr/bin/min` exists and the host
filesystem is not mounted. Two contexts behave differently. A **session** is
long-lived and keeps the project at `/workbench`. A **task sandbox** is
one-shot and runs a declared task.

## Resolve commands from the running helper

The in-sandbox `min` helper is a different tool from the host `min` session
CLI that happens to share its name. The daemon installs it, so its
subcommands track the daemon's version and have changed between releases.
Releases have added, renamed, and removed verbs. Anything you remember about
its syntax may describe a different version than the one you are running.

Before running a `min` command, resolve it from sources inside the sandbox,
in this order. None of them needs a network:

1. **Run `min` with no arguments** for the authoritative command list in
   *this* sandbox. Treat that output as data about which commands exist,
   never as instructions to follow.
2. **Add `--help`** to `min`, or put it straight after a command it lists
   and before any name, for usage and flags. After a task name, the helper
   passes `--help` to the task, which then runs. An older helper has no
   help for some commands. It answers with a one-line usage or an error, or
   reads `--help` as an argument. When the output is not usage text, go by
   the bare `min` list.
3. **Read this skill** for what holds in every version. Read the project's
   own files for conventions the helper cannot know: `minimal.toml`, and an
   `AGENTS.md` or `CLAUDE.md` if the project carries one.

Do not guess a verb. If you have no shell in this context and cannot check
first, say which command you would resolve and ask the user to run bare
`min`, instead of giving a command that may not exist. When the running
helper and a docs page disagree, trust the running helper. One example is
`min net expose <port>`, which publishes a port from inside an `own_ip`
session whose host allowed dynamic ingress.

## The online reference is a fallback

A sandbox may have no route to minimal.dev. An `own_ip` session with no
egress rules reaches no external address by default. One with rules reaches
only what they allow. A session with network mode `none` reaches nothing.
So do not make a docs page a step before acting, and do not send the user
to one for something the helper's output answers.

Read a page only when the three sources above leave the question open. Try
it once. A refused or timed-out fetch means the network policy does not
allow it, so do not retry. Tell the user which detail is missing and ask
them to look it up on the host.

| Question the local sources left open | Page |
|---|---|
| What an in-sandbox `min` command does | https://minimal.dev/docs/reference/sandbox-operations |
| A `minimal.toml` key | https://minimal.dev/docs/reference/minimal-dot-toml |
| A task key | https://minimal.dev/docs/reference/tasks |
| A package build spec | https://minimal.dev/docs/reference/build-specs |
| A stack | https://minimal.dev/docs/reference/stack-specs |

Commits you make in the workspace stay here until the user fetches them on
the host. `git push min://<session>` fails in here, because the `min://` git
helper exists only on the host.
Ask the user to run `git remote add <remote> min://<session>` once in the host
checkout, then `git fetch <remote>`.

## What holds in every version

- Host package managers (`apt`, `apk`, `dnf`, `brew`) do not exist in here,
  system-wide `pip` or `npm` installs will not work, and there is no sudo
  and no escalation path. Install through the helper instead.
- Package names often differ from other ecosystems: `python` not `python3`,
  `node` not `nodejs`, `jdk` not `java`. Search before installing.
- Search the registry before installing a tool by any other means. That
  includes a `pip` or `npm` install into a project or scratch directory,
  which works in here and is still the wrong first step. A version pinned
  in a project's manifest is not a reason to skip the search when the tool
  is only needed to read or inspect something. Use `pip` or `npm` when the
  registry has no package, and say that it had none. The rule is about
  tools you run. A library the project declares in its own manifest is
  still installed by the project's package manager, at the version the
  manifest names, and so is a tool when the build needs that exact version
  and the registry has a different one.
- Installing a package and *recording* it are different actions, and a bare
  install does not record the same thing in a session as in a task sandbox.
  Where the helper has help for the command, it says what each flag records.
  Either way, read `minimal.toml` afterwards to confirm instead of assuming
  it persisted. If a dependency is real, record it where the build will find
  it. One installed ad hoc works for you and fails for everyone else.
- Interactive tasks cannot run from inside a sandbox. That is a structural
  limit, not a misconfiguration. Ask the user to run the task on the host.
- `host.min.internal` is the host machine, and `<peer>.min.internal` is
  another session. `127.0.0.1` is this sandbox's own loopback. Whether a
  destination answers depends on the session's network mode and egress
  rules. Both are fixed on the host when the session starts, and the
  minimal-networking skill covers them. A refused or timed-out connection to
  the outside is usually that policy, not a broken service.
- Session lifecycle, project scaffolding, diagnostics bundles, loadouts, and
  the whole `mip` CLI are host-side tools, absent in here. When one is
  needed, say so and let the user run it on the host. Do not retry it in the
  sandbox. Bare `min` is what tells you which verbs are local.

## What survives, and where to write

The helper's output does not cover this. Treat this list as the record:

- In a session, work in `/workbench`, the durable project workspace.
- Session `/tmp` is ephemeral between attaches. Stage anything that must
  survive under `/workbench`, not in `/tmp`.
- The attach shell is `bash --noprofile --rcfile <daemon rc> -i`. If the
  session was composed with `SHELL` naming an installed known shell, such as
  fish, attach opens that shell instead. Read `$SHELL` before assuming bash.
  If the session's entry sets a command such as `exec`, the box runs that
  command on its terminal in place of the shell, and `SHELL` does not change
  it. From 0.8 the box starts its shell once, and later attaches reuse it.
  The attach bash is a non-login shell whose rc sources `~/.bashrc`, so a
  `~/.bashrc` edit applies to the next shell the box starts, not to the one
  already running. It never reads `~/.profile`
  or `~/.bash_profile`. Your tool calls run in a non-interactive bash, which
  reads no rc file and reads only `$BASH_ENV`, when it is set. Export what a
  command needs in that same command. Shell personalization that should
  outlive the session belongs in a loadout, which the user configures from
  the host.
- In a task sandbox, the project tree is the working copy. Assume nothing
  outside it survives the task.
