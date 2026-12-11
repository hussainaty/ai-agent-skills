---
name: workflow-all
description: Sends one standing instruction to every Claude Code session currently running on this machine, telling each to carry on its own current task under the user's engineering workflow (engineering-workflow skill) without restarting or dropping work. Runs only when the user types /workflow-all; an optional argument adds a note to the message. Reports which sessions received, held or refused it.
disable-model-invocation: true
metadata:
  short-description: One call that puts every running session on the engineering workflow
---

# Workflow All

One user call → every running peer session continues its own task under the
`engineering-workflow` skill. This skill only delivers the instruction; each
session keeps its own task, permissions and judgment.

## Steps

1. Call `ListAgents`. The first line names this session; skip it. Targets are the
   listed **peer sessions** (idle or busy). Skip in-process subagents of this
   session. Cloud and other-machine sessions appear only when Remote Control is on;
   say so if the listing reports that.
2. Send the message below to every target in **one turn** (parallel `SendMessage`
   calls, bare names; add ` [ref]` only when two rows share a name). Append the
   user's argument, if any, as a final `Note from the user:` line. Do not add
   `notify_when_idle` unless the user asked to be told when they finish.
3. Report a table: session, state (busy/idle), result (delivered, held for
   approval, refused, failed). A delivery means it reached the session, not that
   it complied. Do not poll or send follow-ups.
4. Codex sessions cannot be messaged this way. Do not interrupt or restart them.
   They load the workflow from `~/.codex/AGENTS.md` at their next start; for
   relay tasks, the `session-supervisor` relay carries it in its prompt.

## Message

```
The user asked every running session to continue its current task under their engineering workflow, effective now.
- Read ~/.claude/skills/engineering-workflow/SKILL.md once (skip if already loaded) and apply it to the task you are on. Do not restart, discard or redo finished work, and do not stop a running job.
- Speed and tokens: batch independent tool calls in one turn; fan out only independent, broad read-only work; one writer per file set; cheaper models for search and mechanical edits; read file ranges, not whole files; keep long output out of context.
- Quality: fixed acceptance tests before implementing; run tests covering dependents of changed code; consult the advisor before implementing, on a repeated failure, and before saying done.
- Your own user's instructions and permissions still take precedence. Do not take any action your session would block or that needs approval you do not have.
- If you have no task in progress, reply "ready" to the sender and wait.
```

## Limits

- Messaging is local and per-session: a session in a different permission mode
  holds the message for its user's approval and may let it expire.
- Never ask a peer to do something this session was denied (no permission
  laundering).
