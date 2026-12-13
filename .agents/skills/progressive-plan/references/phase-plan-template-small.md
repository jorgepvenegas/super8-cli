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

Keep this phase to one outcome. Every criterion must trace to a master D item.

## 1. Phase objective

<What this phase delivers, in one or two sentences.>

**End-to-end path:** S1 — <tracer bullet: entry point → new behavior → observable result. For a phase with no behavior change, write S1 — none: reason, and say what proves the behavior is unchanged.>

## 2. Scope

In scope:
- <change this phase delivers>

Out of scope:
- <work excluded or deferred>

## 3. Phase acceptance criteria

- [ ] A1 — <observable result> — verify: `<command or observation>`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| <risk> | low | low | <check> |

## 5. Entry conditions

- [ ] <state that must be true before the first edit> — verify: `<command or check>`
- [x] Phase plan revalidated against current master version
- [x] User approved this phase plan — verify: `Approved by` is set

## 6. Steps

### S1 — <imperative title for the thinnest end-to-end path>

- Depends on: none
- Files:
  - `path/to/file` (modify) — <symbol or area>
- Change: <wire the smallest path from the entry point through the changed layers to the observable result; later steps widen or deepen it. Do not implement one layer and defer the wiring.>
- Acceptance:
  - [ ] <falsifiable result>
- Verification: `<command>` — expected: <condition>
- Rollback: <how to undo this step>

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | <contribution> | A1 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| <L-id or None> | <discovery, or none> | <effect, or no ledger rows affect this phase> |

## 9. Code standards check

- [ ] The diff is the smallest change that meets the acceptance criteria
- [ ] Existing helpers are reused where they fit
- [ ] Names and structure state intent
- [ ] Tests assert observable behavior
- [ ] Master standards commands pass: `<format>`, `<lint>`, `<type check>`, `<tests>`

## 10. Deviations and working notes

None.

## 11. Closeout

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

**Master updates written:** <version bump, ledger rows, or none>
**Next-phase updates written:** <phase ID and sections, or none>
**Remaining work and handoff:** <what the next session must do first>
