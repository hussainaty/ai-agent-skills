# Research behind config-root-cause

| Finding | Source | Used for |
|---|---|---|
| Delta debugging isolates failure-inducing changes between a working and a failing state; `ddmin` returns a 1-minimal subset, usually in a logarithmic number of tests, and handles changes that only fail in combination. | Zeller & Hildebrandt, "Simplifying and Isolating Failure-Inducing Input", IEEE TSE 2002; Zeller, ESEC/FSE 1999 "Yesterday, my program worked. Today, it does not. Why?" | `scripts/ddmin.py`, steps 2 and 6 |
| 546 real misconfigurations (309 commercial, 237 open source) were characterized; most are wrong parameter values rather than missing features, and many give no clear error message. | Yin et al., "An Empirical Study on Configuration Errors in Commercial and Open Source Systems", SOSP 2011, doi 10.1145/2043556.2043572 | Measuring instead of guessing from symptoms |
| LLMs used as configuration validators (Ciri) found 45 of 51 real misconfigurations with Claude-3-Opus, but hallucinate and vary between runs, so their output must be validated. | Lian, Chen et al., "Configuration Validation with Large Language Models", arXiv 2310.09690 | Worker role, `scripts/check_claims.py` |
| An agent relying on one tool's output cannot tell a real configuration drift from a faulty tool call; cross-validation by a second agent and multiple probes fixes this at modest token cost. | Abuzakuk et al., "RIVA: Leveraging LLM Agents for Reliable Configuration Drift Detection", arXiv 2603.02345 (EuroMLSys 2026) | Unverified claims need a second independent probe (step 5) |
| A multi-agent LLM framework diagnoses Kubernetes configuration errors by splitting analysis across agents, with a benchmark of misconfiguration cases. | KubeLLM, "LLM-Based Multi-Agent Framework for Troubleshooting Distributed Systems" (UTSA) | One worker per area |
| Testing configuration values with the code that uses them (Ctest) catches misconfigurations before deployment. | Sun et al., "Testing Configuration Changes in Context to Prevent Production Failures", OSDI 2020; Xu & Legunsen, "Configuration Testing: Testing Configuration Values as Code and with Code", arXiv 1905.12195 | Step 8: run tests covering dependents of the changed setting |

Inference, not from a paper: dependency and lock-file changes are treated as
ordinary delta-debugging candidates. The search found no paper applying
delta debugging to package versions specifically, and some version combinations
will fail to install; treat those trials as failures and report them.
