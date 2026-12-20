# Annotated task recipes

These worked examples show how task keys compose. The schema is
authoritative for every key, type, and default:
https://minimal.dev/docs/reference/tasks

## Arguments: types, enums, defaults, interpolation

```toml
[tasks.greeter]
args.name = "string"                     # With no default, --name is mandatory.
args.greeting = { type = "string", help = "salutation", default = "Hello" }
exec = "echo %{greeting} %{name}"        # Nickel interpolation, not $VAR.

[tasks.deploy]
args.env = ["staging", "prod"]           # min accepts only these values.
exec = "railway up --environment %{env}"
```

`min task run greeter --name world` fills `%{name}`. The schema lists the
accepted arg types. A `default` is always a TOML string, such as
`default = "3"` for a number. Every command string is a Nickel string, so
you write a literal `%{` as `%{"%"}{`.

## exec vs bash vs echo

```toml
[tasks.build]
exec = ["cargo", "build", "--release"]   # One command in argv-list form.

[tasks.reset-db]
bash = "dropdb dev || true && createdb dev && psql dev < schema.sql"

[tasks.docs]
echo = "Docs live at https://minimal.dev/docs/reference/minimal-dot-toml"
# echo runs /bin/echo in the task's box. Use it for pointers and reminders.
```

## Environment, state, results

```toml
[tasks.integration]
packages = ["postgresql-client"]         # Only this task gets psql.
env_vars.RAILS_ENV = "test"              # Sets a fixed value.
env_vars.TEST_SHARD = { inherit = true }  # min copies it from the shell that
                                         # runs `min task run`.
# min checks every declared name, fixed or inherited, against [vars] in
# user_policy.toml. At a terminal, min asks once per name. Without one, the
# name must already match `allow`. See the user-policy page.
state_key = "integration"                # Caches state across runs.
inherit_cwd = true                       # Starts where invoked, not repo root.

[[tasks.integration.file_exports]]
path = "coverage/report.html"  # min copies it to the project at task end.
```

User policy: https://minimal.dev/docs/reference/user-policy

The task's box also takes the `env_vars` of `[defaults]`, and the task's
own value wins. An `inherit` variable there that your shell does not set
refuses the run. Put a variable meant only for sessions in
`[defaults.session]`.

`min task run` uploads a copy of the project to `/workbench` in the task's
box. A file the task writes stays in the box unless `file_exports` names
it. `patches` copies nothing from the host under `min task run`. A `~/`
path there names the box's home, and `min task run` refuses an absolute path
with exit code 3. Host paths in `patches` apply only under `mip run` on a
Linux host, and the `[patches]` section of your user policy decides which
ones apply.

Never map a credential store such as `~/.aws`, `~/.ssh`, or `~/.netrc` into
a task. Every command the task runs can read it. An inherited env var is
readable the same way, so do not inherit a token. Name its service in
`network.uses`, or declare it in a `secrets` table:
https://minimal.dev/docs/how-to/secrets-and-services

## Network

```toml
[tasks.offline-check]
exec = ["cargo", "test", "--offline"]
network.mode = "none"                    # This task's box gets no network.
```

A task with no `mode` in its own table or in `[defaults]` runs in
`host_ip`. On a VM-backed host, every macOS
host included, `min task run` refuses `own_ip` for a box with no written
name. Run it with `--name <name>`, or set the task's `[box] name`.

## Interactive shells and TUIs

A task cannot be interactive. A task that sets `interactive = true` fails to
load with exit code 3. Declare the shell or TUI as a session entry:

```toml
[sessions.tui]
packages = ["base", "git", "nano"]
exec = "bash -l"                         # Runs on the session's terminal.
```

Start it with `min session start tui`. A project with no session entry has
an implicit `default` entry.

After adding or editing any task or entry, validate the file and fix
everything the check reports.
