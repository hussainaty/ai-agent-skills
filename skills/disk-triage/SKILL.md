---
name: disk-triage
description: Read-only disk cleanup report. Sorts the biggest files and folders by size in one text table that says what each one is (installed app, game, photos, videos, project, build output, cache, installer, archive, virtual disk), where photos, videos and downloads came from (camera model, WhatsApp, Telegram, screenshots, download site), whether it is worth keeping, and how much space it takes. Use when a drive is full, when the user asks what they can delete, what is taking space, or to clean up files, folders, apps, photos or videos. It never deletes; deletion is a separate step the user approves.
metadata:
  short-description: Table of what fills a disk and what is worth keeping
---

# Disk triage

## Run

```
python scripts/disk_triage.py PATH [PATH ...] [--depth 3] [--min-mb 200] [--seconds 60] [--json out.json]
```

Standard library only. It changes nothing. Exit codes: 0 finished, 1 finished but incomplete (the table then
shows minimum sizes), 2 a path is not a folder. Scan two drives as two parallel runs. For a closer look at one
row, run it again on that folder with a smaller `--min-mb`.

| Verdict | Means |
|---|---|
| rebuildable | build output with its project beside it (`node_modules` next to `package.json`, a real `venv`) |
| review | could go, after the check named in the row |
| keep | personal media, projects, sign-ins, Windows, virtual disks |

Links and junctions are skipped, so nothing is counted twice and nothing outside the folder is reported.

## Turn the table into an answer

1. Give the user one table, largest first: size, name, what it is, where it came from, keep or not. Group it as
   *safe*, *your call* and *keep*. Say what you checked and what you only inferred.
2. "Not changed for years" does not mean worthless: old photos, videos and design files are often the only copy.
   Suggest an external drive for them, never deletion.
3. Before calling something a duplicate or a backup copy, compare it (hash or file list).
4. Docker, WSL, browsers and apps are cleaned with their own tools. Docker volumes can hold databases: list them,
   and leave them unless the user names them.

## Delete only what was approved

1. Wait for the user to name the items. Look inside each one again right before deleting.
2. Skip links, check that no running program uses the folder, and use literal paths, never a path built from a variable.
3. If it has no other copy, use the Recycle Bin or keep a small archive of the part that cannot be rebuilt.
4. To move something off a full drive: copy, compare every file, rename the old one, link the old place to the new
   one, test the program, and only then delete the old copy.
5. Report free space before and after, and anything that was not deleted.

## Measured

- **Unit tests** (`tests/`, 13): build output needs its project beside it, camera model read from EXIF, WhatsApp and
  screenshot names, installed apps, private folders always kept, no double counting, links not followed, nothing modified.
- **Real run** (2026-12-25, Windows 11): one 270 GB drive and one user profile, scanned together in under 80 s each.
  The first run labelled code folders full of screenshots as photo albums and a shared apps folder as one app; both are now tests.
- **Limits:** source detection reads names, EXIF and the Windows download mark, so edited or re-saved media shows
  "unknown source". The verdict is a rule of thumb, not proof that a file is unused.
- **Lift:** not measured yet.
