# Verify skill template

Copy to `<project>/.claude/skills/verify/SKILL.md` and fill in the brackets. Keep it short: the agent reads it before every "done".

```markdown
---
name: verify
description: Proves a change to [project] works by running it and trying to break it. Use before reporting any change done.
---

# Verify [project]

1. **Start:** [command, port, seed data]. Wait for [ready signal].
2. **Main flow:** [the 3-6 steps a user takes]. Capture evidence at each step: [screenshot / render / measured value] to `[evidence dir]`.
3. **Try to break it:** empty input, very long input, double submit, [small screen / slow network / last item], [domain edge case].
4. **Checks that must pass:** [test command] exits 0; [metric] within [limit].
5. **Pass means:** [one sentence]. Anything else is a fail, reported with the evidence path.
6. **Stop** everything this skill started. Off limits: [files, deploys, production data].
7. **Report:** pass or fail per step, evidence paths, what was not checked.
```

Principles: open the evidence and look at it; a structural check passing is not proof. Never point verify at production.
