---
name: purge
disable-model-invocation: true
description: Run ambitious codebase maintenance campaigns — delete dead code, chase 100x speedups, turn fixed bugs into property tests, prove or break invariants, and enforce zero-excuse clean-code standards. Use when asked to purge, simplify, de-bloat, speed up, harden, deep-clean, or raise standards across an existing codebase.
---

# Purge

A purge campaign starts as a delusion and ends as a receipt. The mission is stated in absolutes — delete half of it, make it 100x faster, prove every invariant — because absolutes expose the real ceiling. The ambition is allowed to be unreasonable. The evidence is not.

Every campaign answers three questions in writing:

1. **Claim.** One sentence, one number, one scope.
2. **Proof.** The command, benchmark, or check that makes the claim falsifiable.
3. **Behavior delta.** "Nothing observable" or the explicit list the user accepted.

No claim without a baseline. No deletion without a green suite. No speedup without a measurement. No "proved" without naming the proof strength.

## Pick one mission

Take the mission the user named, or the one with the highest user pain per unit of proof. Do not run a buffet of half-missions. `references/missions.md` holds the full catalog with each mission's claim shape, attack, proof, and traps.

| Group | Missions |
|---|---|
| Extermination | delete half the codebase · delete every unused export · delete every dependency · delete every feature flag · delete every TODO · collapse the config layer |
| Velocity | 100x faster hot path · halve memory · ten-second test suite · reproducible build · no network, clocks, or sleeps in tests |
| Truth | every fixed bug becomes a property test · every invariant proved or counterexampled · fuzz every parser · every error path tested · idempotent and resumable operations · failures that explain themselves |
| Severance | acyclic dependencies, no layer skips · pure core, imperative shell · one source of truth · zero global mutable state · invalid states unrepresentable |
| Steel | every trust boundary validated · no secret reaches a log · every resource bounded · delete every retry and fix the flakiness |
| Proof | kill every surviving mutant · replace every mock with a fake · cover the risky 10% · README claims as executable examples |
| Boredom | replace clever code with obvious code · halve the maximum complexity |
| Absolution | zero warnings, zero suppressions · strict types with no ignores · zero-config dev loop · zero stale docs |

## Loop

### 0. Recon

- Read `AGENTS.md`/`CLAUDE.md`, contributor docs, CI config, and the build/test/lint/bench commands. Run every check through the repo's own environment.
- Run the baseline: build, tests, type check, lint, and the mission's benchmark. A red baseline is campaign zero — record it, fix or isolate it, and do not stack a mission on top of it.
- Take the census: `python3 scripts/census.py . --json docs/maintenance/<slug>/census-before.json`.
- Map the target: entry points, hot paths, public API, ownership, generated and vendored code.

### 1. Claim

Write the claim before touching code. Read the mission's entry in `references/missions.md` and fill its shape with real commands and numbers. If the claim cannot be falsified, it is not a mission yet.

### 2. Attack

- Add characterization or golden tests before changing behavior-critical code; they are the safety net for deletion and refactoring.
- Work in slices that each leave the suite green. One slice, one verifiable change.
- For large campaigns, delegate independent probes (dead-code map, benchmark harness, invariant inventory, bug mining) to parallel workers. Workers write files; you read the files. Never put two workers on the same files.
- Keep a running log in the campaign report: attempt, result, next.

### 3. Proof

- Rerun the full native suite plus every check the claim names.
- Take the census after and diff it.
- Review the diff for metric gaming: tests deleted, assertions weakened, input shrunk, benchmark scope narrowed, code moved instead of removed, flags disabled instead of deleted, errors caught and ignored.
- If the claim fails, report the ceiling and the reason. A measured ceiling is a successful campaign; a fake number is not.

### 4. Land

- Commit per proven slice; the message states the metric and the proof command.
- Put the report and census files in `docs/maintenance/<slug>/` (or the PR body when the repo does not keep docs). Commit the report; do not commit benchmark scratch output.
- Revert anything unproven. Give the user the scorecard.

## Guardrails

- **Behavior is the contract.** Unless the mission explicitly changes behavior and the user accepted it, public behavior stays identical. List every observable change.
- **Metric integrity.** Benchmark the production build on the same machine, with warmup and repeated runs; report p50/p95/p99 and variance. LOC counts exclude generated, vendored, and test code unless the mission counts them. Never delete tests, shrink workloads, or weaken assertions to move a number.
- **Deletion safety.** Prove a symbol unused with the compiler, language server, or a repo-wide tool before deleting; then delete in slices and keep each slice only if the suite stays green. Deleting public API needs an explicit user decision.
- **Proof honesty.** Use the ladder in `references/proof.md`: machine-checked proof > exhaustive small-domain check > property test > fuzz corpus > example test > inspection. State the rung.
- **Risk budget.** Stop when the next slice costs more than the remaining payoff. Write the stopping point and the residual risk down.
- **No rewrites.** Purge the code that exists. Do not start a parallel implementation, add a framework, or take a new dependency unless the mission is about dependencies.

## Surgical mode

Surgical mode is the zero-excuse pass: cut precisely, leave no debris, tolerate no excuse. No warning survives, no suppression is added, no clever code goes unexplained. When the mission is standards, run the checklist in `references/standards.md`: strict type checking, zero suppressions, zero warnings, names that state units and failure modes, files and functions that fit on a screen, comments only for non-obvious why, no dead code, no duplicate sources of truth, effects at the edges. Enforce it with tooling and review, not vibes.

## Report

Use `references/report-template.md`. The scorecard is the deliverable: claim, baseline, result, evidence command, behavior delta, ceiling, residual risk, next mission.
