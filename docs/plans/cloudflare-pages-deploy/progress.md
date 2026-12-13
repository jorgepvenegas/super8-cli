# Cloudflare Pages Deploy — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-13 · master v3 · active · 0/1 phases done

## What this is

The browser Super 8 studio in `web/` is published on Cloudflare Pages at a `*.pages.dev` URL. Cloudflare builds it from GitHub on every push to `main` and gives every other branch a preview URL, with no GitHub Actions minutes or API-token secrets involved. Responses carry the studio's Content-Security-Policy and hardening headers from Cloudflare itself, and hashed assets are cached long-term. The repository documents the one-time dashboard setup, so the maintainer can connect the project in a few minutes. GitHub Pages is no longer a deploy target.

**Intake**
- Problem: the studio is a static app, but its only deploy path is a paused GitHub Pages job (C13), so it is not published anywhere.
- Outcome: the maintainer connects the repo once in the Cloudflare dashboard; after that, `main` is live on `*.pages.dev` and branches get preview URLs.
- Acceptance: see D1–D4.
- Constraints: no new runtime dependency or network fetch in the app; the meta CSP stays, so other static hosts keep the same protection; GitHub CI stays paused (C13).
- Non-goals: see §5.
- Unknowns: none blocking. Answers from 2026-12-13 are recorded in C1–C4.

## Where it stands

- **Now — P1 Cloudflare Pages deploy**: Make `web/` deployable on Cloudflare Pages through Git integration: the build output carries a `_headers` file Cloudflare applies, the repo pins the Node version for Cloudflare's…

## Needs you

- Fix the plan check first: docs/plans/cloudflare-pages-deploy/phases/01-cloudflare-pages-deploy/plan.md: validated against master v2, master is v3; revalidate the phase plan

## Proof

- Definition of done: 0/4 checked. Pending: D1, D2, D3, D4.
- P1 proof: `wrangler pages dev dist` served `/` with the CSP and nosniff headers and an asset with `cache-control: public, max-age=31536000, immutable`; `npm run check` and `playwright test privacy` pass.

## Decisions worth knowing

- **C1** Deploy through Cloudflare Pages Git integration (dashboard-connected repo, builds on push, branch previews); no wrangler/Actions deploy
- **C2** Remove the GitHub Pages deploy job from `web.yml`; Cloudflare is the only host
- **C3** Add `web/public/_headers` with the meta CSP plus `frame-ancestors 'none'`, `X-Content-Type-Options`, `Referrer-Policy`, and immutable caching for `/assets/*`; keep the meta CSP; guard drift with a unit test
- **C4** No custom domain; use `*.pages.dev`

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-cloudflare-pages-deploy/plan.md)
