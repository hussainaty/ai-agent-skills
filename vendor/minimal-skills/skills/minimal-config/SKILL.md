---
name: minimal-config
description: "Use when writing or editing minimal.toml, adding a package to a project's Minimal config, declaring a session or box entry, defining or fixing a Minimal task, pinning or updating the [upstream], resolving `mip check` errors or legacy-table hints, explaining unexpected locked_commit changes, or choosing a Minimal stack or output. Do not use for box or session lifecycle and host CLI usage (minimal-setup), working inside a box (minimal-sandbox), generic TOML syntax, or other manifests such as Cargo.toml or package.json."
---

# Authoring and validating minimal.toml

These skills describe Minimal 0.8. On a 0.7 install, read
https://minimal.dev/docs/0.7 instead.

`minimal.toml` is the declarative config for Minimal. The `mip` CLI reads
its package and build sections, and `min` starts boxes from its entries. In
0.8 every session and task is a box, and each `[sessions.<name>]`,
`[tasks.<name>]` or `[boxes.<name>]` table is an entry.

Read the schema rather than reproducing it from memory. Keys, types, and
section names change between releases, and a config written from a
half-remembered shape fails validation in ways that are tedious to unpick.

## Where to read, by what you are doing

| Activity | Reference |
|---|---|
| The `minimal.toml` schema: every section, entry table, key, and type | https://minimal.dev/docs/reference/minimal-dot-toml |
| Declaring or fixing a task: actions, args, env, patches, state, network | https://minimal.dev/docs/reference/tasks |
| Giving a box a token or a service through `network.uses` or `secrets` | https://minimal.dev/docs/how-to/secrets-and-services |
| Choosing or changing the stack | https://minimal.dev/docs/reference/stack-specs |
| Writing a package build spec in `packages/<name>/build.ncl` | https://minimal.dev/docs/reference/build-specs |
| Per-developer loadouts, which never belong in `minimal.toml` | https://minimal.dev/docs/reference/loadouts |
| Running `mip` on a Linux host | https://minimal.dev/docs/reference/cli-mip |
| Doing any of this from inside a box | https://minimal.dev/docs/reference/sandbox-operations |

## Project conventions

These are conventions and the traps that most often break a config:

- **Pin `[upstream]`.** Every minimal.toml you emit needs `repo`, `branch`,
  and a full `locked_commit` hash. An unpinned config does not
  resolve, and an unpinned supply chain is not reproducible.
- **Never run `min update` or `mip update` as a side effect** of other work.
  Each re-resolves `branch` to its current HEAD and rewrites `locked_commit`
  in place for the upstream and every sideload that names a branch. Run one
  only when the user asks for new pins, and tell them to expect a diff on
  those fields. An unexplained `locked_commit` change in a diff usually comes
  from one of these commands.
- **Always validate after any change**, whether you hand-edited the file or
  a CLI wrote it, and fix everything the check reports. `mip check` checks
  packages and stacks. The full `mip` CLI is Linux-only and does not exist on
  macOS installs. From inside a box on any platform, the in-box `min check`
  is the equivalent. On the host, `min box spec <entry>` expands one entry
  and names the table that set each value. It shows the spec even for an
  entry that a start or a run refuses, so you can see why.
- **Interactive work is a session entry.** A task that sets
  `interactive = true` fails to load with exit code 3. Declare a shell or a
  TUI as `[sessions.<name>]`, and start it with `min session start <name>`.
  A session entry may set `exec` or `bash` to run that command on its
  terminal in place of the login shell.
- **Write the 0.8 table names.** Project-wide session settings go in
  `[defaults.session]`, and one session's settings in `[sessions.<name>]`.
  Variables go in `env_vars`. `min` still reads `[session]`, `vars`,
  `vars_lenient`, `[params]` and a `profile` key, and prints a hint that
  names the rename each time. Make the rename the hint names. The legacy
  table at https://minimal.dev/docs/reference/minimal-dot-toml#legacy lists
  each one, and https://minimal.dev/docs/start/upgrade-from-0-7 lists the
  other 0.8 changes.
- **Minimal has no profiles.** `profile` is deprecated. Move a profile's
  packages to where they are used: a task's `packages`,
  `[defaults.session] packages` for a tool every session needs, or the
  `[stack]` build or runtime packages.
- **The build section is `[stack]`.** A file that says `[harness]` fails to
  load, and the error names the rename. Rename the table. Nothing else
  changes.
- **A task's box takes `[defaults]` too.** A task can set `network.mode`,
  `network.egress` and `network.uses`, and its box also takes the `network`
  keys and `env_vars` of `[defaults]`. With no `mode` in any of those
  tables, it runs in `host_ip`. An `inherit` variable of `[defaults]` that
  your shell does not set refuses `min task run`. Put a key or a variable
  meant only for sessions in `[defaults.session]`. On a VM-backed host,
  every macOS host included, `min task run` refuses `own_ip` for a box with
  no written name. Give the box one with `--name <name>` or the task's
  `[box] name`.
- **Keep tokens out of `env_vars`.** The Box Spec stores an `env_vars` value
  as written, and every command in the box can read an inherited one. Name
  the token's service in `network.uses`, or declare it in a `secrets` table
  under an entry or `[defaults]`. `min` ignores a top-level `[secrets]`
  table.
- **Read an unknown-field warning as a nesting error first.** The
  `help: do you need to update to a newer version of minimal?` line appended
  to it is a blanket suffix. Upgrading usually fixes nothing. Check the key's
  nesting against the schema instead. Lifecycle hooks are the common trap. A
  loadout declares `[[lifecycle_hooks]]` at the top level, and a project
  declares `[[defaults.session.lifecycle_hooks]]` or
  `[[sessions.<name>.lifecycle_hooks]]`. The warning repeats once per
  decode, so one box start prints it several times for a single mistake.
- **Scaffold before hand-authoring.** `min init` inspects the source tree,
  detects the stack, and proposes a config. It writes the session entry as
  `[sessions.default]` and `state_key = "dev"` under `[defaults]`.
  `min init --session <name>` and `min init --task <name>` add one entry to
  an existing file. Hand-author only when detection picks wrong or the
  layout is unusual, and validate either way.

## Where a package goes

Aim to put each package where it is needed and nowhere broader. Scope is a
judgement call the schema cannot make for you:

| Need | Section |
|---|---|
| Tool needed to build the project | `[stack] build_packages` |
| Library the built artifact needs at runtime | `[stack] runtime_packages` |
| Tool every contributor's session should have | `[defaults.session] packages` |
| Tool one named session needs | `[sessions.<name>] packages` |
| Tool exactly one task needs | `[tasks.<name>] packages` |

`min add` writes some of these for you. `--box` writes `[defaults.session]`,
`--build` and `--runtime` write `[stack]`, and `--task <name>` writes an
existing task. Either way, the package belongs in the committed config. Do
not install it ad hoc. A package that exists only in your box works for you
and fails for everyone else.

## Out of scope

- Box and session lifecycle and host CLI usage (start, attach, stop,
  remove) belong to the minimal-setup skill. Working from inside a box
  belongs to minimal-sandbox. Defer to them.
- This skill covers Minimal config only, not Cargo.toml, package.json, or
  other ecosystems' manifests.

## References

These worked examples show how the pieces compose in a real project. They
illustrate and do not replace the schema. The reference table above is
authoritative.

- `references/minimal-toml-rust.md`: annotated Rust project config.
- `references/minimal-toml-node.md`: annotated pnpm/Node project config.
- `references/tasks-examples.md`: annotated task recipes.
