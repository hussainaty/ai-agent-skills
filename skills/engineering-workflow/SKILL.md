---
name: engineering-workflow
description: Run a proportionate end-to-end engineering workflow for substantial builds, changes and releases, using existing context, risk-based review and verification, and human decisions only when needed.
metadata:
  short-description: Evidence-led engineering with risk-based delegation and verification
---

# Engineering Workflow

Use this workflow for substantial engineering work. Preserve the project's established architecture, user decisions, permissions and existing workflows. Continue from current state rather than starting a competing process. The lead owns acceptance and may implement directly or delegate when the expected benefit justifies coordination. Do not require a fixed team, a jury, or a human approval for every task.

**One lead session per project.** The session running this workflow is the lead for the whole project: related tasks in that project run here, the lead makes or merges every edit, and it starts workers under it (lean Claude workers, T3 threads, Codex jobs) rather than opening separate full sessions for parts of one project. Start a separate session only for an unrelated project, so each project's context stays isolated and does not fill another's window. Keep one notebook per task; never merge notebooks or session records across projects.

## Flow

1. **Understand and route.** Inspect relevant repository instructions, current Git state, existing tests and accepted notebook state. Use `workflow-preflight` and the existing `working-context-notebook`. Read only relevant skills and sources. Define observable acceptance criteria and risks; reuse existing architecture and prior evidence.
2. **Research and decisions.** Research only material unknowns and current external facts. Resolve routine reversible choices from existing conventions. Batch genuinely material human-owned decisions with context and reasonable options; keep working on independent safe items while decisions are pending. Do not require a question gate or plan approval when the task already authorizes the work.
3. **Plan and implement.** Choose the smallest maintainable change. Group related delegated work into a complete brief with relevant context, scope, tests, acceptance criteria and stop conditions. Choose model and number of agents based on demonstrated suitability, independence, risk, cost and elapsed time; one agent is valid. Keep one writer per shared file set, reuse related worker sessions, and let workers implement, test and repair until completion or a real blocker.
4. **Verify and review.** Where useful, reproduce bugs and prefer a focused failing test before a behavioral fix. Run the cheapest meaningful checks during iteration and broader integration checks when warranted. Review the actual diff, important edge cases and test evidence; use independent review, a jury or specialized security testing when risk or an explicit request justifies it. Do not create tests that merely mirror implementation or bypass failing checks to appear green.
   - **Fix acceptance tests before implementing.** Take them from the human, the spec, or a separate test author, and do not let the implementer weaken them to pass. Agents resolved 94.3% of SWE-Bench Verified issues against human-written tests but 69.8% when generating their own (TDFlow, arXiv 2510.23761).
   - **Run the tests that cover dependents of the changed code**, not only the new tests: find them with `graphify` or an import/call search. Graph-based impact analysis cut test-level regressions from 6.08% to 1.82% (TDAD, arXiv 2603.17973).

   **Advisor checkpoints (Claude Code).** Where an advisor model is configured (`advisorModel`, `/advisor` or `--advisor`), consult it at three points: at the end of step 3's planning, before implementing; whenever the same error or failing check recurs; and before reporting the task done in step 5. Check its advice against the code and the test evidence before acting on it. Agents without an advisor, such as Codex, use an independent reviewer at the same three points when the risk justifies it. Headless Claude workers started with `claude -p` take `--advisor <model>` for one session.
5. **Integrate and deliver.** Review seams for multi-component work, document useful changes, and deploy or communicate externally only when authorized and available. When deployment is in scope, use project-appropriate health checks and recovery. Report actual verification and limitations. Record concise sourced state in the existing notebook; retain substantive cross-session memory only when requested. Then run `workspace-hygiene`'s `task-cleanup.ps1` to close the browsers and processes the task opened and delete its scratch folder.

## Speed, parallelism and token budget

- **Parallel by default for independent work.** Send independent tool calls (reads, searches, test runs) in one turn rather than one per turn. Fan out read-only research and search to subagents or workers only when the pieces are independent and broad. Anthropic's multi-agent research system scored 90.2% above a single agent on breadth-first research, and parallel tool calls cut research time by up to 90%. It also used about 15x the tokens of a chat, so do not fan out narrow or sequential work.
- **Parallel writers only on disjoint files.** Give each implementer its own file set or git worktree, with one writer per shared file set. Merge through the lead, which runs the dependent tests (step 4). Writers editing the same files make conflicting decisions; serialize them instead.
- **Run parallel writers as T3 Code threads when T3 is installed.** Use `session-supervisor`'s `t3_dispatch.py`:
  - each package gets its own worktree, a model picked by tier and usage headroom, and a schema-bound result;
  - the lead reviews each diff and reruns its tests, applies it unstaged, then removes the worktree.
- **Fit the model to the role.** Use a cheaper, faster model (Sonnet or Haiku; Codex mini tiers) for search, summarizing and mechanical edits. Keep the strongest model for planning, design, debugging and final review, with the advisor checkpoints above. The lead plans; workers implement from that plan. In a study of coding-agent teams, delegating only the planning matched delegating every stage at half the cost, and cheap implementers lowered results (arXiv 2610.17471), so give implementation the standard tier or better and keep the cheap tier for search and mechanical work.
- **Start workers lean.** A scoped worker does not need the user's settings, MCP servers or skill list. `session-supervisor`'s `claude_start` starts workers lean by default: measured on the same fix, input fell from 127k-212k to 28k-38k tokens and time from 16-20 s to 9-12 s, with tests passing in every run ([lean workers](../session-supervisor/references/lean-workers.md)). Put every rule the worker needs in its brief.
- **Spend context on evidence, not dumps.**
  - Query `graphify` or grep before broad reads, then read file ranges, not whole files.
  - Don't re-read a file you just edited.
  - Log long command output to the notebook's raw log and keep only the exact values.
  - Workers return a compressed result (verdict, `file:line` evidence, tests run, open issues), not transcripts or full files.
  - Briefs carry goal, scope, acceptance tests and stop conditions, not the lead's whole history.
- **Keep caches warm.** Reuse related sessions and stable prompt prefixes instead of starting fresh ones. Don't reload whole histories, skill collections or logs.

## Continuity

Retain related worker sessions and wait efficiently for completion; do not duplicate a running job on timeout. A rate-limited session cannot act, so arm continuation before the limit: in a session that can schedule its own messages (Claude Code Remote, including one a remote assistant started), a long task creates a recurring hourly scheduled task bound to that session. It points to the task's notebook, continues only when the work stopped unfinished, and is deleted when the task is done. A one-shot reminder is not enough: if it fires while the limit still holds, nothing re-arms it. The `session-supervisor` handoff guidance preserves the task state when limits are observed, but a handoff file cannot wake or start another agent. Do not claim automatic continuation, model availability, token savings or successful verification without evidence. Record actual per-role usage, latency and outcomes when exposed; mark unavailable metrics unknown.

For an explicitly requested or risk-justified full independent jury, testing team and dependency-wave process, consult [full-team workflow](references/full-team-workflow.md) as an optional playbook. Its gates, role counts and permissions are not universal requirements; current user instructions and host rules take precedence. Supporting references and templates remain available.
