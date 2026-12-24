# Principles files template

Short files the agent and the team read before making choices. Point to them from the project's CLAUDE.md or AGENTS.md. Each stays under one page; record the decision and the reason, not history.

- `docs/PRODUCT.md`: who it is for, the problem, what good looks like, what is out of scope, the metrics that matter.
- `docs/DESIGN.md`: visual and interaction rules, the components to reuse, tone, accessibility floor, things never to do.
- `docs/SECURITY.md`: threat model (users, what to protect, likely attackers, accepted risks), secrets handling, data that must never leave, actions that always need a human.

Add a "Done means" line to the project's CLAUDE.md: the verify skill passes, the relevant tests pass, and the principles were followed.
