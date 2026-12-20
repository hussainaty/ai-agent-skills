---
name: minimal-loadouts
description: "Use when personalizing Minimal boxes or sessions with loadouts, e.g. bringing an editor, dotfiles, shell config, env vars, or personal tooling into min boxes without touching the project's committed minimal.toml, authoring or fixing a loadout TOML file, selecting loadouts at min session start, setting default loadouts, or resolving loadout conflicts. Do not use for the project-wide minimal.toml (minimal-config), box lifecycle (minimal-setup), or dotfiles outside Minimal: your own machine's .zshrc, stow, or devcontainers."
---

# Minimal loadouts

These skills describe Minimal 0.8. On a 0.7 install, read
https://minimal.dev/docs/0.7 instead.

A loadout is a per-developer bundle of packages, env vars, file patches, and
hooks layered onto the boxes you start. The project's `minimal.toml` declares
what every contributor needs, and a loadout carries what you want on top. Put
personal tooling (editors, multiplexers, dotfiles) into a loadout, not into
the committed `minimal.toml`. The how-to is at
https://minimal.dev/docs/how-to/loadouts, and the full schema and composition
rules are at https://minimal.dev/docs/reference/loadouts

## Files and selection

- One TOML file per loadout, at `<config>/minimal/loadouts/<name>.toml` or
  `<config>/minimal/loadouts/<name>/loadout.toml`. On both Linux and macOS
  that directory is `~/.config/minimal/loadouts/`, and `min dirs` prints it.
  The second layout keeps the loadout, its hook scripts, and its files in one
  directory you can clone from git.
- The filename is the loadout's name. For `<name>/loadout.toml`, the
  directory name is the name. Nothing inside the file names it. A `name`
  field still loads, with a warning, and the filename wins when the two
  differ. The field is not needed, so you can delete it.
- Defining one name in both layouts is an error, and neither file takes
  precedence. `min loadout list` and any start selecting it fail with
  `is defined twice`, naming both paths. Delete one of the two files.
- Apply with `min session start --loadout NAME`. The flag repeats, and
  `min box start`, `min task run`, and `min box run` take it too. Set
  `[loadouts] default_loadouts = ["NAME"]` in
  `<config>/minimal/config.toml` to apply automatically. Any explicit
  `--loadout` replaces the defaults, and `--no-loadouts` skips them all.
- With no flag and an empty `default_loadouts`, `min` applies the loadout
  named `default`. When the loadouts directory holds no loadout at all, `min`
  first writes `default.toml` (common Linux tools plus the `github` service)
  and creates the directory. `write_default = false` under `[loadouts]` stops
  that.
- `min` reads loadouts once, on the host, when the box is created. An edit
  does not change an existing box. Remove it with `min box rm --force <box>`
  and start a new one. `min box spec <entry>` previews the composed result.
- Sessions are `open` by default and take loadouts. Tasks are `sealed` by
  default and take none. `loadout_mode` on the entry changes that.
  `--loadout` on a sealed box is an error.
- `min loadout list` (alias `ls`) shows every loadout in both layouts. It
  reports a loadout that fails to load on stderr and exits non-zero, and it
  still lists the valid loadouts.

## Authoring

```toml
# file: ~/.config/minimal/loadouts/dev.toml, or dev/loadout.toml.
# The path names the loadout.
description = "helix + zellij with my dotfiles"
packages    = ["helix", "zellij"]

patches = [
    { dest = ".config/helix/config.toml", source = "~/dotfiles/helix/config.toml" },
    { dest = ".config/helix/themes/",     source = "~/dotfiles/helix/themes/**/*.toml" },
]

[env_vars]
EDITOR = "hx"
PAGER  = { inherit = true, default = "less" }
```

These directives prevent the common failures:

- `[env_vars]` values take three forms: a literal, `{ inherit = true }`, or
  `{ inherit = true, default = "..." }`. `{ inherit = true }` copies the
  variable from the host env, and `min` drops it with a warning when the host
  leaves it unset. `min` rejects `inherit = false`. Omit the variable
  instead. Names hold only letters, digits, and `_`, and do not start with a
  digit. `PATH = "/opt/bin:$PATH"` prepends to the box's default `PATH`. An
  older `[vars]` table still loads with a hint. Rename it to `[env_vars]`.
- When the host variable named by `{ inherit = true }` is unset, a loadout
  and a project diverge, despite carrying the same syntax. A loadout drops it
  with a warning and the box starts. A project's
  `[defaults.session.env_vars]` fails the start with `could not resolve
  pending var <NAME>`.
- `patches` sources resolve on the host. `~` expands to the host home, the
  expanded path must be absolute, and globs need a literal directory prefix.
  `~/dotfiles/**/*.lua` works, and `min` rejects bare `**/*.lua`. `min`
  rejects `..` everywhere. `dest` is relative to the box user's home. For
  glob sources it is a directory. A plain directory source (`source =
  "~/dotfiles/nvim"`) copies its contents recursively into `dest`, skipping
  `.git`, `node_modules`, and similar, with a 100 MiB cap. `min` drops a
  missing source with a warning, so opportunistic dotfile patches are safe.
- `min` checks `packages` names at start, and an unknown one stops the start
  with `no such package: <name>`. One newer than the `[upstream]` pin needs
  `min update`.
- `[network]` takes only `uses`, `egress.allow_dns_hosts`, and
  `egress.allow_subnets` (see the how-to).
- `[[lifecycle_hooks]]` run. Each script is a table
  (`{ type = "inline", value = "..." }` or `{ type = "external", value =
  "./hooks/on-activate.sh" }`), never a bare string, with an optional
  `timeout` in seconds (default 60, cap 300). The transitions are
  `on_activate`, `on_attach`, `on_detach`, and `on_destroy`. `min` refuses
  `on_failure`. An external path resolves under `$LOADOUT_ROOT`, which is
  `<config>/minimal/loadouts/<name>/` in both layouts (beside `<name>.toml`,
  or the directory holding `loadout.toml`). That directory must be real, not
  a symlink. A symlinked one fails the start. A project declares the same
  block one level down, as `[[defaults.session.lifecycle_hooks]]`, so `min`
  reports a top-level copy pasted into a `minimal.toml` as an unknown field
  and does not run it.
- Your loadout's hooks are your own files and run without a policy decision.
  The `[hooks]` section of `<config>/minimal/user_policy.toml` decides for a
  project that declares hooks, not for your loadout. The user-policy
  reference is at https://minimal.dev/docs/reference/user-policy. For an
  undecided project, `min` prompts. With `--no-input` or no terminal, it
  fails the start with the stanza to paste. A loadout needs no allow-list
  entry. `--no-hooks` skips every hook from both origins. `min` records it
  on the box, so it holds for the later attach, detach, and end of the box
  too.

  ```toml
  [hooks]
  allow = ["/abs/path/to/project"]   # the project, never the loadout
  ```
- Only `on_attach` output reaches your terminal. The other hooks write to
  the daemon log. A failing `on_activate` fails the start, and the error
  names the hook and what it printed. The other transitions never block.
  `min box spec <box>` lists a box's hooks with the loadout or project that
  declared each.
- A hook's command runs inside the box, not on the host, so `$HOME` and every
  path in it resolve in the sandbox. Hooks run after `patches` are in place,
  so a hook may read a file the loadout patched in.

## Shell personalization: rc files and vars

By default the attach shell is
`bash --noprofile --rcfile <daemon rc> -i`, an interactive non-login bash.
The daemon's rc sources `~/.bashrc` from the box home, so a patched-in
`.bashrc` applies. The login chain (`.bash_profile`, `.bash_login`,
`.profile`) is never read. If your bash setup lives in `.bash_profile`, patch
it in with `dest = ".bashrc"`. A `.bashrc` that sets its own `DEBUG` trap
has a caveat, which the reference above covers. Setting `SHELL` in
`[env_vars]` to one of bash, sh, zsh, fish, or nu (with its package in the
loadout) changes which shell attach opens. `SHELL = "/usr/bin/fish"` plus
`packages = ["fish"]` makes attach open fish, which reads its own patched
`config.fish`. `min` chooses the shell once per box, so a change needs a new
box. Env-only settings can also go in `[env_vars]`. `PS1` replaces the stock
prompt, and a once-only banner can be a `PROMPT_COMMAND` that unsets itself.

## Composition rules

Contributions from the project and every applied loadout compose into one
box. When they clash, these rules apply:

- `min` deduplicates a package listed twice.
- `min` deduplicates a var name set twice to the same value. The same name
  with different values is a hard conflict that fails the start, and no
  override precedence applies. Fix the clash or add the name to the `ignore`
  list in your user policy.
- The same patch dest with different sources is also a conflict.
- Two loadouts with the same name cannot be applied together.

Loadout items also pass through the user policy
(`<config>/minimal/user_policy.toml`). A `deny` pattern fails the
composition client-side before the daemon is involved. `min` treats a
missing policy file as an empty policy, and the box starts.
