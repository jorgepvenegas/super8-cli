# Phase P1 — Cloudflare Pages deploy

- Plan ID: `cloudflare-pages-deploy`
- Phase: P1
- Plan version: 2
- Validated against master version: 3
- Status: in_progress
- Approved by: Jorge Venegas
- Approved at: 2026-12-13
- Commit: pending
- Implementation mode: subagent
- Implemented by: p1-worker
- Implemented at: 2026-12-13
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: none
- Written: 2026-12-13
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Make `web/` deployable on Cloudflare Pages through Git integration: the build output carries a `_headers` file Cloudflare applies, the repo pins the Node version for Cloudflare's build, the GitHub Pages deploy job is removed, and the README tells the maintainer exactly how to connect the project. This delivers the whole master objective except the one-time dashboard connection, which is the maintainer's (see master §5).

**End-to-end path:** S1 — `web/public/_headers` → `npm run build` copies it to `dist/_headers` → Cloudflare's Pages runtime (`wrangler pages dev dist`) serves `/` and `/assets/*` with the CSP, hardening, and cache headers, observed with `curl -sI`.

## 2. Scope

In scope:
- `web/public/_headers` (new) and a Vitest drift test that compares its CSP with the `index.html` meta CSP.
- `web/.node-version` (new), pinning `24`.
- Removing the `deploy` job from `.github/workflows/web.yml` and updating its header comment.
- Replacing the README "Deploy to GitHub Pages" subsection with "Deploy to Cloudflare Pages".

Out of scope:
- Connecting the Cloudflare project, a live deploy, a custom domain, `wrangler.toml`, Pages Functions, or an Actions-based deploy.
- Re-enabling CI triggers or editing the `check` job (C13).
- Any change to the meta CSP or to app code under `web/src/` beyond the new test file.
- Work found during implementation; report it as a new phase or an amendment.

## 3. Phase acceptance criteria

- [x] A1 — `dist/_headers` exists after `npm run build`. For `/*` it sets `Content-Security-Policy` to the meta CSP directives plus `frame-ancestors 'none'`, along with `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`. For `/assets/*` it sets `Cache-Control: public, max-age=31536000, immutable`. A Vitest test parses both files and fails if any meta CSP directive is missing from or different in `_headers` — verify: `cd web && npm run build && cat dist/_headers && npm test`
- [x] A2 — Under Cloudflare's runtime, `/` returns `content-security-policy` (containing `connect-src 'self'` and `frame-ancestors 'none'`) and `x-content-type-options: nosniff`, and an `/assets/*.js` file returns `cache-control: public, max-age=31536000, immutable` — verify: `cd web && (npx --yes wrangler@4.173.1 pages dev dist --port 8788 &) ; sleep 8; curl -sI http://localhost:8788/ ; curl -sI http://localhost:8788/assets/$(ls dist/assets | grep '^studio-.*\.js$')`
- [x] A3 — `web.yml` has no `deploy` job or Pages actions, its header comment no longer mentions a Pages deploy, the `check` job and the paused triggers are unchanged, and actionlint passes — verify: `! grep -nE 'deploy-pages|upload-pages-artifact|configure-pages|^  deploy:' .github/workflows/web.yml && git diff main -- .github/workflows/web.yml && uvx --from actionlint-py actionlint .github/workflows/web.yml`
- [x] A4 — `web/.node-version` contains `24`. The README has a "Deploy to Cloudflare Pages" subsection giving: framework preset None, root directory `web`, build command `npm run build`, build output directory `dist`, production branch `main`, the fact that branches get preview URLs, the fact that Node comes from `web/.node-version`, what `_headers` does and that the meta CSP stays for other hosts, and a `curl -sI` check of the live URL. The README no longer mentions GitHub Pages — verify: `cat web/.node-version && grep -n 'Cloudflare Pages' README.md && ! grep -n 'GitHub Pages' README.md`
- [x] A5 — The full web gate and the e2e privacy test still pass (meta CSP untouched) — verify: `cd web && npm run check && npx playwright test privacy`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| `_headers` syntax or path rule not applied by Cloudflare | low | headers missing in production | A2 runs Cloudflare's own `wrangler pages dev`; it parses `_headers` the same way |
| `/*` and `/assets/*` rules both match assets, so headers are duplicated or conflict | medium | doubled or conflicting `cache-control` | Put `Cache-Control` only in the `/assets/*` block; A2 inspects asset headers |
| Long cache on `index.html` would pin old builds | low | stale app after deploy | Only `/assets/*` (content-hashed) gets `immutable`; `/` keeps Cloudflare's default |
| `frame-ancestors 'none'` blocks a wanted embed | low | studio cannot be iframed | No embed requirement exists; recorded in C3 |
| Prettier tries to format `_headers` or `.node-version` | low | `format:check` fails | A5 runs `format:check`; add to `.prettierignore` only if it actually fails |
| `npx wrangler` download unavailable offline | low | A2 cannot run | Report as blocked; do not add wrangler as a dependency |

## 5. Entry conditions

- [ ] On branch `plan/cloudflare-pages-deploy` with a clean tree apart from plan files — verify: `git branch --show-current && git status --short`
- [ ] Baseline green — verify: `cd web && npm run check`
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Ship `_headers` through the build and prove Cloudflare serves it

- Depends on: none
- Files:
  - `web/public/_headers` (create) — `/*` block with CSP (meta directives plus `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, and `Referrer-Policy: no-referrer`; `/assets/*` block with `Cache-Control: public, max-age=31536000, immutable`. Add a one-line comment that the CSP mirrors the `index.html` meta tag.
  - `web/.gitignore` (modify) — add `.wrangler` so local `wrangler pages dev` state is never committed (L1)
  - `web/src/deploy-headers.test.ts` (create) — read `web/index.html` and `web/public/_headers`, parse both CSPs into directive maps, and assert every meta directive appears in `_headers` with the same sources.
- Change: create the file and the test, build, and serve `dist/` with pinned `npx wrangler pages dev`.
- Acceptance:
  - [x] `npm run build` puts `_headers` in `dist/`
  - [x] The test passes, and fails when one source is removed from the `_headers` CSP (check by hand, then restore)
  - [x] The curl output shows the A2 headers
- Verification: A1 and A2 commands — expected: headers present as listed
- Rollback: delete `web/public/` and the test file

### S2 — Remove the GitHub Pages deploy job

- Depends on: none
- Files:
  - `.github/workflows/web.yml` (modify) — delete the `deploy:` job; change line 3's comment to say the triggers re-enable CI only (deploys come from Cloudflare Pages Git integration)
- Change: delete the job and edit only that comment. Leave `permissions`, triggers, and the `check` job byte-for-byte unchanged.
- Acceptance:
  - [x] A3 holds
- Verification: A3 command — expected: no grep matches, the diff touches only the comment and the deploy job, actionlint prints nothing
- Rollback: `git checkout main -- .github/workflows/web.yml`

### S3 — Pin Node and document the Cloudflare setup

- Depends on: S1
- Files:
  - `web/.node-version` (create) — `24`
  - `README.md` (modify) — replace the "### Deploy to GitHub Pages" subsection under "## Browser Studio" with "### Deploy to Cloudflare Pages"; fix any other GitHub Pages mention
- Change: concise numbered dashboard steps (Workers & Pages → Create → Pages → Connect to Git → pick the repo → the settings in A4). Then: what a push to `main` and a push to another branch do, what `_headers` sets and why the meta CSP stays, and `curl -sI https://PROJECT.pages.dev/ (PROJECT is the name chosen in the dashboard)` to confirm the headers. Note that GitHub CI stays paused and is separate from deploys.
- Acceptance:
  - [x] A4 holds
- Verification: A4 command — expected: `24`, at least one Cloudflare match, no GitHub Pages match
- Rollback: `git checkout main -- README.md && rm web/.node-version`

### S4 — Run the full gate

- Depends on: S1, S2, S3
- Files: none
- Change: none; run the standards and e2e privacy test.
- Acceptance:
  - [x] A5 holds
- Verification: `cd web && npm run check && npx playwright test privacy` and `uvx --from actionlint-py actionlint .github/workflows/web.yml` — expected: all pass
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | `_headers` in the build output plus drift test | A1, A5 |
| D2 | Cloudflare runtime serves the headers | A2 |
| D3 | GitHub Pages job removed, workflow still valid | A3 |
| D4 | README Cloudflare section and `.node-version` | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | `wrangler pages dev` writes `web/.wrangler/` state that was not ignored | S1 also adds `.wrangler` to `web/.gitignore`; the P1 commit must not contain `web/.wrangler/` |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `cd web && npm run format:check`, `uvx --from actionlint-py actionlint .github/workflows/web.yml`, `cd web && npm run typecheck`, `cd web && npm test`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-13, S1: the A2 asset name `studio-*.js` is fine; the hand-run also used `index-*.js`. Evidence from `npx --yes wrangler@4.173.1 pages dev dist --port 8788` (processes killed afterwards):
  - `/`: `Cache-Control: public, max-age=0, must-revalidate`, `content-security-policy: default-src 'self'; ... connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'`, `referrer-policy: no-referrer`, `x-content-type-options: nosniff`
  - `/assets/index-*.js`: `Cache-Control: public, max-age=31536000, immutable` (single value, not duplicated), plus the `/*` CSP, referrer and nosniff headers
- 2026-12-13, S1: drift check by hand: changing `worker-src 'self' blob:` to `worker-src 'self'` in `_headers` failed the test (`worker-src: expected ['self'] to deeply equal ['self', 'blob:']`); file restored and test passes.
- 2026-12-13, S1: ledger L1 (phase-amend, applied): `wrangler pages dev` writes `web/.wrangler/` state; added `.wrangler` to `web/.gitignore`, removed the stray files from the index and disk, and recommitted.
- 2026-12-13, S2: `! grep -nE 'deploy-pages|...|^  deploy:'` no matches; diff touches only the comment and the deploy job; actionlint clean.
- 2026-12-13, S3: `cat web/.node-version` is `24`; Cloudflare Pages match present in README; no `GitHub Pages` match.
- 2026-12-13, S4: `cd web && npm run check` passed (format, typecheck, 7 files/120 tests, build); `npx playwright test privacy` 1 passed; actionlint clean.

## 11. Closeout

- Date: 2026-12-13
- Session: p1-worker
- Result: web/ now ships a `_headers` file that Cloudflare Pages applies, the GitHub Pages deploy job is gone, and the README explains the one-time Cloudflare dashboard setup.
- Proof: `wrangler pages dev dist` served `/` with the CSP and nosniff headers and an asset with `cache-control: public, max-age=31536000, immutable`; `npm run check` and `playwright test privacy` pass.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run: `npm run build && cat dist/_headers && npm test`; wrangler + curl (see section 10); A3 grep, git diff and actionlint; A4 cat/grep; `npm run check`; `npx playwright test privacy`

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | build emits `dist/_headers`; 120 tests pass; test fails when a CSP source is removed |
| A2 | met | wrangler pages dev + `curl -sI` show CSP (with `connect-src 'self'`, `frame-ancestors 'none'`), nosniff, immutable asset cache |
| A3 | met | no deploy job or Pages actions; diff limited to comment and deploy job; actionlint clean |
| A4 | met | `.node-version` is `24`; README Cloudflare section present; no GitHub Pages mention |
| A5 | met | `npm run check` and `npx playwright test privacy` pass |
| D1 (master) | met | A1 evidence |
| D2 (master) | met | A2 evidence |
| D3 (master) | met | A3 evidence |
| D4 (master) | met | A4 evidence |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| L1 | `wrangler pages dev` writes `web/.wrangler/`, which must be gitignored | phase-amend (applied) | P1 | `.wrangler` added to `web/.gitignore` |

**Master updates written:** none
**Next-phase updates written:** none
**Remaining work and handoff:** Maintainer connects the repo in the Cloudflare dashboard and confirms the Node version on the first build.
