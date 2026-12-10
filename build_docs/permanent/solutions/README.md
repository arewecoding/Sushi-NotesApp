# Sushi Compound Learnings (`solutions/`)

This directory stores verified, non-obvious engineering learnings captured via `/ce-compound` and audited via `/ce-compound-refresh`.

## How Agents Use This Store

1. **Before implementing in an unfamiliar or high-risk area:** Scan matching subdirectories under `build_docs/permanent/solutions/` for prior root causes, architectural patterns, and known pitfalls.
2. **After solving a non-trivial bug or architectural challenge:** Run `/ce-compound` to record the root cause, prevention rule, and counterfactual reasoning if it is not already obvious from code, types, or tests.
3. **For agent workflow or policy adjustments:** Record the causal history in [`agent_docs/policy_evolution_log.md`](../../../agent_docs/policy_evolution_log.md) before modifying any file in `agent_docs/` or `AGENTS.md`.
