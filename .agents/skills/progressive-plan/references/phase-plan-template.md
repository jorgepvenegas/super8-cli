# Phase {{PHASE_ID}} — {{PHASE_NAME}}

- Plan ID: `{{SLUG}}`
- Phase: {{PHASE_ID}}
- Plan version: 1
- Validated against master version: {{MASTER_VERSION}}
- Status: draft
- Approved by: pending
- Approved at: pending
- Commit: pending
- Implementation mode: subagent
- Implemented by: pending
- Implemented at: pending
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: {{DEPENDS_ON}}
- Written: {{DATE}}
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

<What this phase delivers and how it moves the master objective forward. One or two sentences.>

**End-to-end path:** S1 — <tracer bullet: entry point → new behavior → observable result. For a phase with no behavior change, write S1 — none: reason, and say what proves the behavior is unchanged.>

## 2. Scope

In scope:
- <change this phase delivers>

Out of scope:
- <adjacent work deferred or excluded>
- <work discovered during implementation; report it as a new phase or next-phase amendment>

## 3. Phase acceptance criteria

- [ ] A1 — <observable result> — verify: `<command or observation>`
- [ ] A2 — <observable result> — verify: `<command or observation>`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|

## 5. Entry conditions

- [ ] <state that must be true before the first edit> — verify: `<command or check>`
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — <imperative title for the thinnest end-to-end path>

- Depends on: none
- Files:
  - `path/to/file` (modify) — <symbol or area>
  - `path/to/new_file` (create) — <purpose>
- Change: <wire the smallest path from the entry point through the changed layers to the observable result; later steps widen or deepen it. Do not implement one layer and defer the wiring.>
- Acceptance:
  - [ ] <falsifiable result>
- Verification: `<command>` — expected: <condition or exact output>
- Rollback: <how to undo this step alone>

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | <contribution> | A1 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| <L-id or None> | <discovery from the master ledger> | <how it changes a step or acceptance criterion> |

Write `None` and a one-line reason when no ledger row applies.

## 9. Code standards check

- [ ] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [ ] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [ ] Names and structure state intent; comments explain only non-obvious reasons
- [ ] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [ ] Master standards commands pass: `<format>`, `<lint>`, `<type check>`, `<tests>`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date:
- Session:
- Result: <one sentence a human understands>
- Proof: <the command or observation that shows it works>
- Verdict: pending
- Steps complete:
- Verification run:

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met / partial / not met / deferred | `<command>` — <result> |
| D1 (master) | met / partial / not met / deferred | `<command>` — <result> |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|

**Master updates written:** <version bump, ledger rows, phase map changes, or none>
**Next-phase updates written:** <phase ID, plan version, sections changed, or none>
**Remaining work and handoff:** <what the next session must do first>
