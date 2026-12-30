# AGENTS.md

## Project layout

- `src/super8/` — zero-dependency Python CLI that builds procedural FFmpeg filtergraphs for Super 8 film looks.
- `web/` — static browser studio (Vite, TypeScript, Vitest, Playwright); it runs entirely client-side.
- `scripts/export_web_presets.py` — exports film stock data from `super8.models` to `web/src/presets.json`.
- `docs/plans/` — archived progressive plans; historical records, do not edit unless recording a plan.

## Checks

Python (needs FFmpeg/FFprobe on `PATH`):

```bash
uv sync
uv run ruff format --check .
uv run ruff check .
uv run mypy --no-incremental src tests scripts
uv run pytest
```

Browser studio (from `web/`, Node 24 per `web/.node-version`):

```bash
npm ci
npm run check          # format, strict tsc, Vitest, build
npx playwright test    # end-to-end; needs Google Chrome (H.264 encoding)
npm run parity         # compares every stock with CLI reference frames
```

After changing film stock data or engine constants in Python, regenerate the web copy:

```bash
uv run python scripts/export_web_presets.py
```

`tests/test_web_presets.py` fails when `web/src/presets.json` is stale.

## Deployment

- Canonical host: Cloudflare Pages project `super8-studio` at https://super8-studio.pages.dev.
- Git integration: `jorgepvenegas/super8-cli`, production branch `main`; pushes to `main` deploy production and other branches get preview URLs.
- Build settings: root `web`, command `npm run build`, output `dist`; Node version from `web/.node-version`.
- `.github/workflows/web.yml` only runs checks and its triggers are paused; it does not deploy.
- `web/public/_headers` is copied to `dist/_headers`. Its CSP must stay in sync with the meta CSP in `web/index.html` (guarded by `web/src/deploy-headers.test.ts`); do not loosen either policy.
- Keep the studio free of runtime network fetches and CDN assets; it must work offline and the privacy e2e test enforces same-origin requests.
- Do not deploy to the legacy Worker `super8-cli.jorgepvenegas.workers.dev`; it is a stale manual deployment from 2026-12-13 with no Git integration.
