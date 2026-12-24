---
name: config-root-cause
description: Diagnoses a brownfield failure whose cause may not be in the code - a dependency version or lock file, environment variable, config or YAML file, server or runtime setting, build/CI setting, permission or data state. Free-model workers survey each area read-only in parallel; the supervisor validates their claims, measures which changes cause the failure with delta debugging, and fixes only the smallest set of changes that resolves that one issue. Use when something "worked before", works on one machine but not another, broke after an upgrade or deploy, or fails without a code change.
metadata:
  short-description: Non-code root cause by free workers, measured with delta debugging, minimal fix
---

# Config Root Cause

Find the smallest set of non-code changes that causes **one** issue, prove it by
measurement, and change only that. Most real misconfigurations are wrong
parameter values, and they are hard to diagnose from symptoms alone (Yin et al.,
SOSP 2011, 546 real cases). So measure instead of guessing. Sources and numbers:
[research notes](references/research.md).

## Roles

- **Supervisor** (you, the strongest model, with the advisor if configured): owns
  the reproducible check, validates evidence, runs the measurement, and makes the
  fix. Only the supervisor edits files.
- **Workers**: free models, read-only, one area each, run in parallel. Use
  `hermes_setup` to list free model ids, then `hermes_dispatch` (one call per
  area, all in the same turn) with the project directory. `hermes_supervisor` is
  an on-demand server: if its tools are not in this session, run the survey in a
  worker session that loads it (`ai-work.ps1 <project> "<task>" -Worker claude -Mcp hermes_supervisor,openrouter_free`)
  or as one `mcp-on-demand.py batch hermes_supervisor` that dispatches and then
  waits for every job. A one-shot `call` cannot dispatch: the server stops when the
  call returns and the job is lost. If Hermes errors, use
  `openrouter_free_models` + `openrouter_free_complete` (on demand: `workspace-hygiene/scripts/mcp-on-demand.py call openrouter_free ...`) instead, pasting the
  relevant file excerpts with line numbers into the prompt, and set
  `reasoning_enabled: false`: reasoning models otherwise spend the whole token
  budget thinking and return nothing. No free route available → do the survey
  yourself; never fall back to a paid model silently.

## Steps

1. **Pin the symptom to one check.** Write the single command that fails now and
   should pass: a test, a curl against a health endpoint, a build, a script. Run it
   3 times. If it is not consistently failing, stop and report flakiness first:
   delta debugging needs a deterministic check.
2. **Find a known-good reference.** In order of preference: a git revision where it
   worked (`git log` on config and lock files, `git bisect` if needed), another
   machine or environment where it works, or the documented defaults.
3. **Snapshot and diff the non-code state.**
   `python scripts/envsnap.py snapshot --out bad.json` here, and on the good
   machine if there is one, then `envsnap.py diff good.json bad.json`. With a
   good git revision:
   `python scripts/envsnap.py from-git --good <rev> --out candidates.json`.
   Snapshots hash environment-variable values and secret-looking keys, so they
   are safe to share with workers.
4. **Brief the workers in parallel**, one area each: dependency and lock files;
   environment variables; config/YAML/JSON/TOML/INI files; server, OS and runtime
   (ports, TLS, ulimits, file permissions, time zone, locale, proxy); build and CI;
   data and state (caches, migrations, stale artifacts). Each brief carries the
   symptom, the failing check's output (trimmed), the diff from step 3 and this
   return contract. Return JSON only:
   `{"hypotheses": [{"id", "category", "path", "line", "quote", "value_now", "expected", "why", "probe"}]}`
   where `category` is one of `dependency env config server build data permission network other`,
   `quote` is the exact offending text, and `probe` is a read-only command that
   would confirm it. At most 5 hypotheses, ranked. No edits, no installs.
5. **Validate the claims.** `python scripts/check_claims.py claims.json --root .`
   keeps a claim only if its quoted text really is at the cited location;
   claims without a file (server, network) stay *unverified* until a second,
   independent probe agrees. Run the probes yourself and record the outputs;
   one tool's word is not enough. Drop what fails.
6. **Measure.** Turn the surviving differences into candidates (each reverts one
   change to its good value: a file or a single hunk of it, a deleted file, an
   environment variable), then
   `python scripts/ddmin.py run candidates.json --workdir . --check "<cmd>" --singles --repeat 2 --out report.json`.
   It works on temporary copies and never touches the project. It reports:
   - `isolated` with the 1-minimal set: reverting all of it passes, dropping any
     one member fails;
   - `preconditions_failed`: either the check already passes, or reverting
     everything still fails. The second means the cause is outside the
     candidates: widen the survey once, then hand it back as a likely code bug,
     with the evidence;
   - `flaky`: the check disagrees with itself; stabilise it first.
   `--singles` adds a one-at-a-time table. A member that fixes it alone and a
   set that needs several members are both reported as measured.
   Things that cannot be reverted in a copy (a server setting, an installed
   tool version) are measured by the same rule by hand: change one, rerun the
   check, change it back.
7. **Fix the minimal set only.** Apply exactly the members of the minimal set to
   the real project, in the smallest form (one key, one pin, one variable), and
   leave the rest of the diff alone even if it looks wrong. List those other
   suspects separately for the user instead. Back up any file outside version
   control before editing it.
8. **Verify.** Run the check 3 times, then the tests that cover the dependents of
   the changed setting (see `engineering-workflow` step 4). Report the cause,
   the measurement table, the fix, and the verification output.

## Rules

- One issue per run. A second symptom gets its own check and its own run.
- Workers never edit, install, restart services or read secrets. Do not paste
  secret values into briefs; snapshots carry hashes only.
- Changes to shared servers, production configuration or other people's machines
  need the user's approval before step 7; the measurement in step 6 never does,
  since it runs in copies.
- Prefer the narrowest fix: pin one dependency instead of upgrading everything,
  set one key instead of replacing a file.
- Report claims you could not measure as unverified, never as the cause.
