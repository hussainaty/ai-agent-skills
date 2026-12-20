# Annotated minimal.toml: Rust project

This trimmed config is adapted from the one Minimal builds itself with. It
shows how the sections compose. The schema is authoritative for every key
and type: https://minimal.dev/docs/reference/minimal-dot-toml

```toml
[upstream]                       # Pins the source of packages and stacks.
repo = "https://github.com/gominimal/pkgs"
branch = "main"
# A full hash. Only an update the user asks for rewrites it.
locked_commit = "d299744531767b2edeb5b0ead2178dadc40bbeed"

[stack]
use = "rust"                     # Every task gets the stack's packages.
runtime_packages = ["socat"]     # Adds packages the stack does not ship.

[defaults]
# Every box with this key, sessions included, shares one /state.
state_key = "dev"

[defaults.session]
packages = ["just", "protobuf"]  # Every contributor's session gets these.

[sessions.default]
# min runs this on the session's terminal in place of the login shell.
exec = "bash --noprofile -l"

[tasks.test]
exec = "cargo test --verbose"
inherit_cwd = true               # Runs where invoked, not at the repo root.

[tasks.ci]
inherit_cwd = true
bash = """
set -e
cargo test --verbose
cargo fmt -- --check
cargo clippy --all-targets -- -D warnings
"""

# Built with: mip materialize bash-img -o ./bash.tar
[outputs.bash-img]
type = "oci-image"
packages = ["bash", "coreutils", "tar"]
cmd = ["/usr/bin/bash", "-l"]
```

Notes:

- `locked_commit` makes the supply chain reproducible. Never delete it, and
  never refresh it unless the user asks.
- The interactive shell is a session entry. If a task sets
  `interactive = true`, the file fails to load. `min session start` starts
  `[sessions.default]`, and `min task run test` runs the test task in a box
  of its own.
- `inherit_cwd` matters for cargo tasks in workspaces. Without it, the task
  always runs at the repo root.
- Validate after editing and fix everything the check reports.
