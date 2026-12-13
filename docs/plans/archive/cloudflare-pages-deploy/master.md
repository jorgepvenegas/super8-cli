# Master Plan — Cloudflare Pages Deploy

- Plan ID: `cloudflare-pages-deploy`
- Master version: 3
- Status: complete
- Created: 2026-12-13
- Source: user request (conversation, 2026-12-13): "use Cloudflare Pages to publish the web app of Super 8"
- Size: medium
- Mode: standard
- Mode authorized by: none
- Owner: coordinator (Claude Code)
- Plan directory: `docs/plans/archive/cloudflare-pages-deploy`
- Branch: `plan/cloudflare-pages-deploy`
- History: per-phase

> Agents read this file and the current phase plan. Humans read the generated `progress.md`.

## 1. Objective

The browser Super 8 studio in `web/` is published on Cloudflare Pages at a `*.pages.dev` URL. Cloudflare builds it from GitHub on every push to `main` and gives every other branch a preview URL, with no GitHub Actions minutes or API-token secrets involved. Responses carry the studio's Content-Security-Policy and hardening headers from Cloudflare itself, and hashed assets are cached long-term. The repository documents the one-time dashboard setup, so the maintainer can connect the project in a few minutes. GitHub Pages is no longer a deploy target.

**Intake**
- Problem: the studio is a static app, but its only deploy path is a paused GitHub Pages job (C13), so it is not published anywhere.
- Outcome: the maintainer connects the repo once in the Cloudflare dashboard; after that, `main` is live on `*.pages.dev` and branches get preview URLs.
- Acceptance: see D1–D4.
- Constraints: no new runtime dependency or network fetch in the app; the meta CSP stays, so other static hosts keep the same protection; GitHub CI stays paused (C13).
- Non-goals: see §5.
- Unknowns: none blocking. Answers from 2026-12-13 are recorded in C1–C4.

## 2. Goal flow

A user-visible flow for the approving human. Use three to six nodes; no code symbols, phase IDs, or internal component names.

```mermaid
flowchart LR
    A["Today<br/>the studio is not published<br/>GitHub Pages deploy is paused"] --> B["Connect the repo once<br/>in the Cloudflare dashboard"]
    B --> C["Push to main<br/>Cloudflare builds web/"]
    C --> D["Studio is live on pages.dev<br/>with security headers"]
    B --> E["Push any branch<br/>gets a preview URL"]
```

## 3. Definition of done

- [x] D1 — `npm run build` emits `dist/_headers` that applies the same CSP as the `index.html` meta tag (plus `frame-ancestors 'none'`) and hardening headers to every path, and long-lived immutable caching to `/assets/*`; a unit test fails if the `_headers` CSP and the meta CSP drift apart — verify: `cd web && npm run build && test -f dist/_headers && npm test`
- [x] D2 — Cloudflare's Pages runtime serves `dist/` with those headers: `/` returns `content-security-policy` and `x-content-type-options: nosniff`, and an `/assets/*.js` file returns `cache-control: public, max-age=31536000, immutable` — verify: `cd web && npx --yes wrangler@4.173.1 pages dev dist --port 8788` then `curl -sI` on `/` and one asset
- [x] D3 — `.github/workflows/web.yml` has no GitHub Pages deploy job and still defines the paused check job (C13 unchanged) — verify: `! grep -nE 'deploy-pages|upload-pages-artifact|configure-pages' .github/workflows/web.yml && uvx --from actionlint-py actionlint .github/workflows/web.yml`
- [x] D4 — The README replaces "Deploy to GitHub Pages" with a Cloudflare Pages section giving the exact dashboard settings (root directory `web`, build command `npm run build`, output `dist`, production branch `main`, Node version from `web/.node-version`), branch previews, the headers file, and how to check the live headers; `web/.node-version` pins Node 24 to match CI — verify: `grep -n 'Cloudflare Pages' README.md && ! grep -n 'GitHub Pages' README.md && cat web/.node-version`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `README.md`, `pyproject.toml`, `web/package.json`, `web/tsconfig.json`, `web/.prettierrc.json`; no AGENTS.md/CLAUDE.md |
| Format | Web: `cd web && npm run format:check` (Prettier) · Python: `uv run --no-sync ruff format --check .` (unchanged by this plan) |
| Lint | Web: none (strict `tsc` is the gate) · Workflow: `uvx --from actionlint-py actionlint .github/workflows/web.yml` |
| Type check | `cd web && npm run typecheck` |
| Tests | `cd web && npm test` (Vitest, `src/**/*.test.ts`) · full gate: `cd web && npm run check` |
| Project rules | No runtime network fetches or CDN assets in `web/`. No new npm dependency: wrangler is run via `npx --yes wrangler@4.173.1` for local verification only. GitHub CI triggers stay commented out (C13). |

Write `none` only for a check the project does not have.

## 5. Non-goals

- Creating or connecting the Cloudflare project, or any live deploy: that is a one-time dashboard action by the maintainer after merge (the agent has no Cloudflare credentials).
- A custom domain (C4); `*.pages.dev` is enough.
- Re-enabling GitHub CI triggers or changing the check job (C13 stands).
- A wrangler-based or GitHub Actions deploy, `wrangler.toml`, or Pages Functions.
- Removing or loosening the meta CSP, or any change to app code under `web/src/` other than the new drift test.

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | Conversation, 2026-12-13 | Gap answers: Git integration, remove GitHub Pages job, add `_headers` and keep meta CSP, no custom domain (C1–C4) |
| App build | `web/vite.config.ts:4` — `base: './'`; `web/package.json` `build: vite build` | Relative asset paths; output is `web/dist/` with hashed files under `dist/assets/`. No `web/public/` dir yet, and Vite copies `public/` verbatim into `dist/` |
| CSP | `web/index.html:6-9` — meta CSP `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:` | `frame-ancestors` is ignored in a meta CSP, so it only takes effect as a header. `web/e2e/privacy.spec.ts:32-35` asserts the meta tag and must keep passing |
| Deploy | `.github/workflows/web.yml:52-80` — `deploy` job (configure-pages, upload-pages-artifact, deploy-pages); triggers commented out (C13 of archived plan) | Header comment line 3 mentions "main-branch Pages deploy" and must be updated |
| Docs | `README.md` "### Deploy to GitHub Pages" under "## Browser Studio" | Replace with the Cloudflare section |
| Node | CI uses `node-version: 24`; Cloudflare Pages reads `.node-version` in the build root | No `.node-version` exists |
| Tooling | `wrangler` not installed; npm reports `wrangler@4.173.1` | Use pinned `npx` for D2 only |
| Baseline | `cd web && npm run check` — format, typecheck, 6 files/119 tests passed, build OK; `actionlint web.yml` — OK | none |

**Assumptions:** Cloudflare Pages applies `dist/_headers` rules and honours `web/.node-version` when the root directory is `web`; D2 checks the first with Cloudflare's own `wrangler pages dev`, and the maintainer confirms the second on the first dashboard build.
**Unknowns:** The live project name and URL; chosen by the maintainer when connecting the repo.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Cloudflare Pages deploy | web/ deploys to Cloudflare Pages via Git integration with security and cache headers; GitHub Pages job removed | none | done | [plan](phases/01-cloudflare-pages-deploy/plan.md) |

Status: `planned`, `ready` (approved), `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
Keep later phases `planned` until their plan is written. Write each plan with `add-phase --outline` then `write-plan` just before the phase starts, and stop for approval unless the master records `Mode: yolo`. `Parallel safe: yes` in a phase plan allows intentional work before its dependencies finish.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-13 | Deploy through Cloudflare Pages Git integration (dashboard-connected repo, builds on push, branch previews); no wrangler/Actions deploy | User choice; avoids API-token secrets and the paused GitHub CI | P1 |
| C2 | 2026-12-13 | Remove the GitHub Pages deploy job from `web.yml`; Cloudflare is the only host | User choice | P1 |
| C3 | 2026-12-13 | Add `web/public/_headers` with the meta CSP plus `frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy`, and immutable caching for `/assets/*`; keep the meta CSP; guard drift with a unit test | User choice; meta CSP keeps other hosts safe, headers add what a meta tag cannot | P1 |
| C4 | 2026-12-13 | No custom domain; use `*.pages.dev` | User choice | P1 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-13 | P1 | P1 | wrangler pages dev writes local Miniflare state to web/.wrangler/, which web/.gitignore does not ignore; the first P1 commit captured 21 sqlite files | phase-amend | Add web/.gitignore (modify: add .wrangler) to S1 files; worker rebuilds the unpushed P1 commit without web/.wrangler | open |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`. Statuses: `open`, `applied`, `superseded`, `wontfix`.
`Affects` is `all`, one phase, or a list/range such as `P3–P5`. A `ready`, `in_progress`, or `done` phase must list every affecting row in `Prior discoveries applied`.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-13 | addressed | A1, A2, A3, A4, A5 | db4ecae | [report](phases/01-cloudflare-pages-deploy/plan.md) |

## 12. Resume brief

- Current phase: P1
- Last verdict: none
- Next action: user reviews and approves the P1 plan
- Open decisions: none
- PR: https://github.com/jorgepvenegas/super8-cli/pull/9 (draft; review PR declined 2026-12-13)
- Last updated: 2026-12-13
