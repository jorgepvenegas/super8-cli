# Master Plan — {{TITLE}}

- Plan ID: `{{SLUG}}`
- Master version: 1
- Status: draft
- Created: {{DATE}}
- Source: <issue URL, ticket ID, or user request>
- Size: {{SIZE}}
- Mode: {{MODE}}
- Mode authorized by: {{MODE_AUTHORIZED_BY}}
- Owner: <coordinator agent or user>
- Plan directory: `{{PLAN_DIR}}`
- Branch: `{{BRANCH}}`
- History: per-phase

> Agents read this file and the current phase plan. Humans read the generated `progress.md`.

## 1. Objective

<One paragraph. The user-visible outcome and who uses it. Do not restate the task as an activity.>

## 2. Goal flow

A user-visible flow for the approving human. Use three to six nodes; no code symbols, phase IDs, or internal component names.

```mermaid
flowchart LR
    A["Current situation<br/>what the user cannot do today"] --> B["Trigger<br/>what starts the workflow"]
    B --> C["Main step<br/>what the user does or sees"]
    C --> D["Desired outcome<br/>what becomes possible"]
```

`check` requires a fenced `mermaid` block.

## 3. Definition of done

- [ ] D1 — <observable result> — verify: `<command or observation>`
- [ ] D2 — <observable result> — verify: `<command or observation>`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `<AGENTS.md, CLAUDE.md, contributor docs, tool config>` |
| Format | `<command or none>` |
| Lint | `<command or none>` |
| Type check | `<command or none>` |
| Tests | `<command>` |
| Project rules | <non-obvious conventions the code does not show, or none> |

Write `none` only for a check the project does not have.

## 5. Non-goals

- <Adjacent work explicitly excluded>
- <Cleanup or refactor that must not happen in this plan>

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | <source and date read> | <scope, gap-question answers, and assumptions> |
| <component> | `path:line` — <symbol> | <what limits the design> |
| Baseline | `<command>` — <result> | <failing tests or warnings> |

**Assumptions:** <facts not verified, and how each will be checked>
**Unknowns:** <remaining unknowns and who resolves them>

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|

Status: `planned`, `ready` (approved), `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
Keep later phases `planned` until their plan is written. Write each plan with `add-phase --outline` then `write-plan` just before the phase starts, and stop for approval unless the master records `Mode: yolo`. `Parallel safe: yes` in a phase plan allows intentional work before its dependencies finish.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | {{DATE}} | <decision> | <why> | <phase IDs> |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`. Statuses: `open`, `applied`, `superseded`, `wontfix`.
`Affects` is `all`, one phase, or a list/range such as `P3–P5`. A `ready`, `in_progress`, or `done` phase must list every affecting row in `Prior discoveries applied`.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|

## 12. Resume brief

- Current phase: <ID or none>
- Last verdict: <addressed | partial | blocked | none>
- Next action: <one concrete action>
- Open decisions: <IDs or none>
- PR: <none | declined (<date>) | draft PR URL>
- Last updated: {{DATE}}
