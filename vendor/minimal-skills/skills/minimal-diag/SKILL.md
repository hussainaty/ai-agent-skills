---
name: minimal-diag
description: Use when Minimal itself is broken or misbehaving and the user wants to report a bug, report a suspected vulnerability in Minimal, collect diagnostics, or send an existing bundle for diagnosis, e.g. a min session or box won't start, the minimald daemon is unreachable, a VM boot hangs, or the user has a minimal-diag bundle to upload. Do not use for box names that do not resolve or ports that are not published (minimal-networking), for a daemon that fails to start only when several commands run at once (minimal-setup), for general debugging of the user's own application, or for bug reports about non-Minimal software.
---

# minimal-diag

These skills describe Minimal 0.8. On a 0.7 install, read
https://minimal.dev/docs/0.7 instead.

This skill covers Minimal's diagnostic bundles: `min bug` collects one, and
`min diag upload` sends it somewhere that will diagnose it.

## When to run it

Run `min bug` for any hard-to-explain Minimal failure, before filing a report:
boxes that won't start, VM boots that hang, an unreachable daemon, or any
broken state you cannot explain. Collect the bundle first, then report.

`min doctor` is not a general health check. It verifies the hash chain of
the egress audit log and exits 6 when a record was changed or removed. Use
it only when the question is whether that log was tampered with.

## Invocation

Run `min bug` in the project directory, or pass `-C <dir>`. The bundle
records the project `min bug` ran in. `min bug` is a host command. The `min`
inside a box is a separate helper with no `bug` or `diag`, so from a box,
have the user run it on the host (minimal-sandbox skill). `min bug` writes
`minimal-diag-<timestamp>.tar.zst` to the current directory. Flags:

- `--output <path>` (or `-o`): write the bundle to a specific path instead.
- `--no-guest`: collect from this computer only and ask no daemon for its
  bundle. Pass this when the VM or daemon is stuck, so collection cannot
  hang on it.
- `--guest-timeout-secs <N>`: wait at most N seconds for each daemon's
  bundle (default 60).
- `--log-tail-bytes <N>`: keep this many bytes from the end of each log
  file. The default is 32 MiB and the maximum is 64 MiB. `min` refuses a
  value outside that range and collects nothing. Raise it when the incident
  is older than the default tail covers.
- `--upload`: also send the bundle for a diagnosis (see below). `min` writes
  the bundle to disk first either way, so a failed upload never loses it.
- `--security`: with `--upload`, send it as a security report (see "Reporting
  a suspected vulnerability"). `min` refuses it without `--upload`.
- `--endpoint <url>`: send to another diag portal. The default is
  `https://agents.minimal.farm`.

## Safe to run on a broken install

`min bug` works even when no daemon is running and never starts one, and it
changes no box, VM or config state. Its only writes outside the bundle
are the daily update check's, in the state directory:
`update-check.json`, and `update-check.lock`, which exists only while a check
runs. `MINIMAL_TELEMETRY=0` prevents both. Run it on any broken install.
`min bug` records a collector that fails or times out as an entry in the
bundle's `manifest.json`, and the run still succeeds.

## What is in the bundle, and privacy

The bundle contains host system facts, log tails, redacted config, state
listings, the terminal `min bug` ran on (`host/terminal.json`), the project
(`project/project.json`), and a `manifest.json` of any collector that
failed. `host/telemetry.json` records the telemetry settings. When
telemetry is on, the bundle also holds the newest spool files, redacted.

Reassure users before they share it. `min bug` redacts values that look like
secrets, such as tokens. Environment variables appear by name only, except a
short allowlist (`HOME`, `PATH`, `SHELL`, `TERM`, `RUST_LOG` and the
`XDG_` and `MINIMAL_` names, among others) that keeps its values. Box and
project files appear as name and size listings, never their contents. The
docs ask the user to review the archive before sharing it. The details are at
https://minimal.dev/docs/reference/telemetry#diagnostic-bundles

## Uploading it for a diagnosis

`min bug --upload` collects the bundle and uploads it in one step:

```
min bug --upload --context "min session start hangs at 'booting' and never returns"
```

`min` writes the bundle to disk first, so a failed upload never loses it. On
success it prints:

```
Report:  https://agents.minimal.farm/diag/<id>
The bundle is stored for the minimal team for 7 days. It is not diagnosed until someone signs in at the report URL and starts the diagnosis.
Expires: <date>
Delete:  min diag delete <id> <token>
```

Paste the report URL into the issue you file. The diagnosis does not start on
its own. Any signed-in GitHub account can start one at the report URL, so do
not poll for a verdict. A security report needs a portal owner to start it.
The report URL holds no delete token, so it is safe to paste. The portal
takes bundles up to 64 MiB. The bundle expires after 7 days. The command on
the `Delete:` line removes it sooner. That line is the only place the delete
token appears, so keep it if the user may want the bundle gone.

To send a bundle collected earlier, or one somebody handed you:

```
min diag upload minimal-diag-20260913T175713Z.tar.zst --context "..."
```

`min diag collect` is the same command as `min bug`, under the `<noun> <verb>`
name. Either spelling works. The full command reference is at
https://minimal.dev/docs/reference/cli-min#bug

### Write a `--context`

The agent that reads the bundle learns what is in it and nothing about what
you were trying to do. Write one sentence saying the command you ran, what you
expected, and what happened instead. Without it, the agent can only describe
your log files and cannot give a verdict.

### No account, no token

The upload needs no authentication: no account, no token, no login, and
nothing to set up first. The upload request sends the bundle and the
`--context` text and nothing else that identifies the user. The bundle itself
still carries host facts, log tails and state listings, and the `--context`
text is whatever the user wrote, so either can identify a person or project.
If the CLI cannot reach the portal, the page at
https://agents.minimal.farm/diag accepts the file.

### Before you upload

Uploading sends the bundle off the machine, which collecting it does not.
The archive is the same either way. `min bug` redacts secret-shaped values
and lists box and project files by name and size only, but log tails, config
and telemetry spool files can still identify a person or project. Confirm
with the user before uploading a bundle from a machine you were not asked to
diagnose. Anyone with the report URL can read
an ordinary report.

## Reporting a suspected vulnerability

Keep a suspected vulnerability out of public issues, along with its bundle
and report URL. Tell the user to email security@minimal.dev. When the report
comes with a diagnostics bundle, tell them to add `--security`:

```
min bug --upload --security --context "what you found"
min diag upload minimal-diag-20260913T175713Z.tar.zst --security --context "..."
```

Only portal owners can read a security report. Its description is never
public, the portal never files it to public GitHub, and the results go to a
private channel. The command prints a `Receipt:` URL instead of `Report:`.
That page only confirms receipt and does not change, so do not poll it.
Nobody can reply through it. To hear back, the user emails
security@minimal.dev with the id.

Keep `--security` on the command even when the upload fails. If `min` rejects
the flag or the upload fails, send the report by email. On the page at
https://agents.minimal.farm/diag, tick the security disclosure box first.

## Reporting

For an ordinary bug, attach the report URL to the issue. When you cannot
upload, tell users to attach the bundle itself when they report the issue to
the Minimal dev team.

## Out of scope

Collect the bundle and, if the user wants a verdict, upload it. The portal's
agent reads the bundle against Minimal's own source, which you cannot do from
here, so leave the root cause to it. For deeper setup and box
troubleshooting, use the minimal-setup skill. A box name that does not
resolve, or a port that is not published, is a networking configuration
problem. Use the minimal-networking skill for it, and collect no bundle.
