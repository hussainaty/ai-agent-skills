# Annotated minimal.toml: pnpm/Node project

This worked example shows how the sections compose. The schema is
authoritative for every key and type:
https://minimal.dev/docs/reference/minimal-dot-toml

```toml
[upstream]
repo = "https://github.com/gominimal/pkgs"
branch = "main"
# Always present, as a full hash.
locked_commit = "d39aaaa581f983d6b3ba5eaaf383485a602f37f0"

[stack]
use = "pnpm"                     # Every task gets the stack's packages.
build_packages = ["railway"]     # Adds a build-time tool to the stack.

[defaults]
state_key = "dev"                # Every box of the project shares one /state.

[sessions.default]
packages = ["base", "git", "nano"]  # `min session start` starts this session.

[tasks.dev]
exec = "pnpm run dev"            # Bare names resolve to /bin/pnpm in the box.

[tasks.preview]
env_vars.PORT = "8080"           # The task sees this fixed value.
bash = "pnpm run build && pnpm run start"

[tasks.deploy]
packages = ["railway"]           # Only this task gets the railway CLI.
exec = "railway up"

[tasks.deploy.secrets.RAILWAY_TOKEN]
source = "store"  # The box gets a sealed value. The token stays on the host.
store = "keychain"
id = "railway-token"
```

Notes:

- `min init` detects the pnpm stack from `pnpm-lock.yaml` and proposes most
  of this. Prefer it over hand-writing from scratch.
- The deploy token is a `secrets` table, not an inherited `env_vars` value.
  The box gets a sealed value, and the Box Egress Proxy puts the real token
  into requests to the hosts of its rule. `min secret set railway-token`
  with `--authority`, `--header` and `--prefix` stores the value and writes
  that rule. A box with a grant needs a VM-backed host:
  https://minimal.dev/docs/how-to/secrets-and-services
- Validate after every edit and fix everything the check reports.
