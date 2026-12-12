# Phase P2 — Interactive Local Web UI

- Plan ID: `super8-web-ui`
- Phase: P2
- Plan version: 1
- Validated against master version: 7
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: f5aeb69
- Implementation mode: subagent
- Implemented by: p2-ui-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Build and serve a self-contained static single-page web UI (`src/super8/web/static/index.html`, `styles.css`, `app.js`) directly from the FastAPI backend with zero frontend build toolchain or external CDN dependencies. Users can drag-and-drop a local video clip, select film stocks (`kodachrome`, `ektachrome`, `trix`), tune `fps`, `grain`, `aspect`, `border`, `audio`, and `crf`, scrub timestamps on an aligned before/after split preview still, render and watch a short preview MP4, copy equivalent `super8` CLI and `--dry-run` FFmpeg commands, and export/download full Super 8 MP4 videos with clear progress and FFmpeg error banners.

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D4 | Serves static HTML/CSS/JS single-page studio from `src/super8/web/static/` wired to every P1 API endpoint for upload, stock/parameter tuning, before/after split still preview, short preview clip player, copyable CLI/FFmpeg commands, and full async MP4 render/download with error display | A1, A2, A3, A4 |
| D6 | Keeps format, lint, strict mypy, and full test suite (including new `tests/test_web_ui.py`) passing cleanly | A5 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | `starlette==1.10.0` (via `fastapi==0.168.0`) emits `StarletteDeprecationWarning` when `httpx` is used with `TestClient`, recommending `httpx2`. | Expected benign test warning during `pytest tests/test_web_ui.py`; do not upgrade dependencies in P2 unless needed, and verify all tests pass cleanly. |
| L2 | FFmpeg 9.0.2 single-frame JPEG output executes with zero warnings when passing `-f image2 -update 1` alongside `-frames:v 1 -c:v mjpeg -q:v 3`. | Frontend `app.js` can safely call `POST /api/preview-frame` for both `variant: "styled"` and `variant: "original"` JPEG frames and render them as aligned split-view object URLs. |

## 3. Scope

In scope:
- Update `src/super8/web/app.py` to mount static assets from `src/super8/web/static/` at `/static`, serve `index.html` at `GET /`, and expose `GET /api/health` for JSON health checks.
- Update `tests/test_web_api.py` health assertion from `GET /` to `GET /api/health` so P1 API tests remain green alongside HTML serving at `/`.
- Create self-contained offline-capable frontend files under `src/super8/web/static/`:
  - `index.html` — semantic single-page studio markup (upload dropzone/file picker, clip metadata bar, error banner, before/after split still viewport + timestamp scrubber, short preview clip player, stock preset selector, parameter controls, async render & download panel, copyable CLI and FFmpeg `--dry-run` command panels).
  - `styles.css` — clean, responsive, darkroom-inspired local UI styling (zero external font/CSS CDN links).
  - `app.js` — vanilla ES module wiring all UI controls to `/api/presets`, `/api/probe`, `DELETE /api/clips/{clip_id}`, `/api/preview-frame`, `/api/preview-clip`, `/api/command`, `/api/render`, `/api/jobs/{job_id}`, and `/api/jobs/{job_id}/download` with debounced `AbortController` preview updates, `URL.revokeObjectURL` cleanup, safe `textContent` rendering, and actionable error display.
- Create `tests/test_web_ui.py` verifying HTML/CSS/JS static serving, zero external CDN dependencies, required interactive controls, API route wiring consistency, and end-to-end UI flow contract.

Out of scope:
- Dedicated `super8-ui` CLI launcher script and browser auto-open flags (Phase P3).
- Core zero-dependency CLI isolation verification without `[ui]` and `README.md` updates (Phase P3).
- Multi-clip batch queue or timeline editing (non-goal for v1).
- Node.js, npm, Vite, or frontend bundler toolchains (non-goal).
- Work discovered during implementation that is not required for this phase's acceptance criteria; report it as a new phase or next-phase amendment.

## 4. Entry conditions

- [x] Working tree is clean on branch `plan/super8-web-ui` with P1 closed (`f1c6e3c` / `69308ad`) — verify: `git branch --show-current && git status --short`
- [x] Baseline checks pass before edits — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`
- [x] Phase plan revalidated against current master version (`Master version: 6`)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Mount static assets and serve studio HTML at root route

- Depends on: none
- Files:
  - `src/super8/web/app.py` (modify) — mount `StaticFiles` at `/static` pointing to `Path(__file__).resolve().parent / "static"`, serve `index.html` from `GET /` via `FileResponse`, and expose `GET /api/health` returning `{"name": "super8", "version": __version__, "status": "ok"}`
  - `tests/test_web_api.py` (modify) — update `test_root_and_presets_metadata` to assert JSON health payload on `GET /api/health`
- Change: Wire FastAPI to serve the static frontend bundle directly from the `super8.web` package directory while keeping JSON health status available at `GET /api/health` and leaving all `/api/*` endpoints unchanged.
- Acceptance:
  - [x] `GET /api/health` returns `200` with `{"name": "super8", "version": ..., "status": "ok"}`
  - [x] `GET /` serves `src/super8/web/static/index.html` with `text/html` content type
  - [x] `/static/styles.css` and `/static/app.js` are served from package static directory
- Verification: `uv run --no-sync mypy src/super8/web` — Result: `Success: no issues found in 5 source files`
- Rollback: `git checkout -- src/super8/web/app.py tests/test_web_api.py`

### S2 — Create single-page studio HTML and darkroom-inspired CSS

- Depends on: S1
- Files:
  - `src/super8/web/static/index.html` (create) — semantic single-page layout with zero external CDN links
  - `src/super8/web/static/styles.css` (create) — responsive darkroom-inspired styling for desktop and narrow viewports
- Change: Build clean, accessible markup and styling for the Super 8 Studio interface covering:
  - Header with branding, loaded clip summary (filename, resolution, fps, duration, audio presence), and Replace/Clear clip button.
  - Dismissible actionable error banner (`role="alert"`) for upload, preview, or FFmpeg failures.
  - Drag-and-drop video upload dropzone + native file picker accepting `.mp4,.mov,.mkv,.avi,.webm,.m4v`.
  - Preview viewport with two tabs:
    - **Before / After Still**: aligned `original` and `styled` image layers, interactive split comparison range slider (`0–100%`) with visible divider handle, timestamp scrubber (`0` to clip duration) with formatted time readout, and subtle loading indicator.
    - **Short Preview Clip**: native HTML5 video player, preview start and duration controls (`0.5–15s`, default `4s`), and Render Preview Clip button.
  - Controls sidebar:
    - Film stock cards container (populated from `/api/presets` for Kodachrome 40, Ektachrome 100D, Tri-X 7266 with stock descriptions).
    - Frame rate quick pills (`18`, `24`) plus custom integer input (`1–120`).
    - Grain intensity slider (`0.00–2.00`, step `0.05`) with numeric badge.
    - Aspect ratio selector (`crop`, `pillarbox`, `original`).
    - Film gate & sprocket border toggle checkbox/switch.
    - Audio mode selector (`vintage`, `silent`, `keep`) with hint when source clip is silent.
    - CRF quality slider (`0–51`, default `18`) with numeric badge and Reset Defaults button.
    - Full Render & Export section with Render Full MP4 button, live job status badge, and Download MP4 button/link.
  - Reproducible Commands section showing equivalent `super8 ...` CLI command and FFmpeg `--dry-run` command with individual Copy buttons.
- Acceptance:
  - [x] `index.html` references only local `/static/styles.css` and `/static/app.js` (no remote CDN URLs)
  - [x] All required controls and preview regions have clear semantic labels and stable IDs/data attributes
- Verification: `uv run --no-sync python -c "from pathlib import Path; h = Path('src/super8/web/static/index.html').read_text(); assert '/static/styles.css' in h and '/static/app.js' in h and 'https://' not in h and 'http://' not in h"` — Result: exited 0 (verified local static links and zero external URLs)
- Rollback: remove `src/super8/web/static/index.html` and `src/super8/web/static/styles.css`

### S3 — Implement vanilla JS studio controller

- Depends on: S2
- Files:
  - `src/super8/web/static/app.js` (create) — zero-dependency ES module connecting UI state and interactions to the local FastAPI API
- Change: Implement clean client-side state and API orchestration:
  - Bootstraps from `GET /api/presets`, renders stock cards dynamically with descriptions and swatches, and initializes default control values.
  - Handles drag-and-drop and file-picker selection via `POST /api/probe`, cleans up any replaced clip via `DELETE /api/clips/{clip_id}`, populates clip metadata and timestamp slider bounds, and triggers initial before/after preview frames + command preview.
  - Debounces visual control and timestamp changes (~140ms) with `AbortController` so rapid slider movement cancels stale requests; caches and only refetches the `original` frame when `clip_id`, `timestamp`, or `aspect` changes while refetching `styled` whenever any visual parameter changes; revokes previous `URL.createObjectURL` blobs cleanly to prevent memory leaks.
  - Updates the split comparison overlay position smoothly via slider input and pointer drag on the viewport.
  - Triggers `POST /api/preview-clip` on button click, binds returned `preview_url` to the video player, and updates displayed preview dimensions/commands.
  - Refreshes `POST /api/command` whenever clip or render settings change, and implements one-click Copy to clipboard with temporary confirmation state (with fallback if clipboard API is unavailable).
  - Submits `POST /api/render`, polls `GET /api/jobs/{job_id}` until `completed` or `failed`, shows progress/status, enables the `/api/jobs/{job_id}/download` action on completion, and displays structured error details in the alert banner on any API or FFmpeg failure.
  - Uses `textContent` and safe DOM construction (never interpolating filenames or API error strings via `innerHTML`).
- Acceptance:
  - [x] `app.js` passes JavaScript syntax verification (if `node` is installed) and references only real endpoints exposed by `create_app()`
  - [x] No unsafe `innerHTML` interpolation of user filenames or server error messages
- Verification: `uv run --no-sync python -c "from pathlib import Path; js = Path('src/super8/web/static/app.js').read_text(); assert '/api/presets' in js and '/api/probe' in js and '/api/preview-frame' in js and '/api/preview-clip' in js and '/api/command' in js and '/api/render' in js and 'innerHTML' not in js"` — Result: exited 0 (also syntax-checked via JavaScriptCore `jsc`: `JS syntax OK`)
- Rollback: remove `src/super8/web/static/app.js`

### S4 — Add automated UI serving, asset integrity, and end-to-end flow tests

- Depends on: S3
- Files:
  - `tests/test_web_ui.py` (create) — automated `TestClient` tests verifying:
    - `GET /` returns `200` `text/html` with all required interactive control hooks, zero external HTTP/HTTPS CDN dependencies, and valid references to `/static/styles.css` and `/static/app.js`
    - `GET /static/styles.css` (`text/css`) and `GET /static/app.js` (JavaScript MIME type) return `200` with non-empty assets
    - Every `/api/...` path referenced in `app.js` matches a route registered on `create_app()` (catching route drift automatically)
    - If `node` is available on `PATH`, `node --check src/super8/web/static/app.js` succeeds with exit code 0 (syntax check)
    - End-to-end UI session workflow against real synthetic FFmpeg media: load `/` -> `/api/presets` -> upload via `/api/probe` -> request `original` and `styled` `/api/preview-frame` -> generate playable `/api/preview-clip` -> fetch `/api/command` -> submit `/api/render` -> poll `/api/jobs/{job_id}` -> download playable MP4
- Change: Add behavior-verifying tests for the static UI bundle, offline/security hygiene, route contract parity, and full browser-equivalent API flow, then run all master standards commands.
- Acceptance:
  - [x] `tests/test_web_ui.py` passes cleanly alongside all existing tests
  - [x] `ruff format --check .`, `ruff check .`, `mypy src tests`, and `pytest` all pass with exit code 0
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — Result: 29 files formatted, ruff clean, mypy clean in 21 files, 107 passed (1 benign L1 StarletteDeprecationWarning)
- Rollback: remove `tests/test_web_ui.py`

## 6. Phase acceptance criteria

- [x] A1 — FastAPI serves `index.html` at `GET /`, static CSS/JS at `/static/*`, and JSON health status at `GET /api/health` directly from the `super8.web` package directory with zero external CDN dependencies — verify: `uv run --no-sync pytest tests/test_web_ui.py`
- [x] A2 — Static studio UI includes drag-and-drop/file-picker upload, dynamic stock cards (`kodachrome`, `ektachrome`, `trix`), controls for `fps`, `grain`, `aspect`, `border`, `audio`, and `crf`, timestamp scrubber, before/after split still comparison, playable short preview clip player, copyable CLI and FFmpeg `--dry-run` command display, async full MP4 render/download, and actionable error banner — verify: `uv run --no-sync pytest tests/test_web_ui.py`
- [x] A3 — `app.js` is syntactically valid, uses safe DOM updates without `innerHTML`, manages `AbortController` / object-URL cleanup, and every `/api/...` route it calls matches a registered FastAPI route — verify: `uv run --no-sync pytest tests/test_web_ui.py`
- [x] A4 — End-to-end UI workflow (load UI -> presets -> probe -> before/after preview frames -> preview clip -> command -> async render -> download) succeeds against real FFmpeg media — verify: `uv run --no-sync pytest tests/test_web_ui.py`
- [x] A5 — Repository code standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`) pass cleanly — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests`, `uv run --no-sync pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Stale preview frames arriving out-of-order while dragging grain/timestamp sliders | Medium | Medium | Debounce requests and cancel superseded `fetch` calls with `AbortController`; revoke previous `URL.createObjectURL` blobs on update. |
| Misaligned before/after split images across `crop` (4:3), `pillarbox` (4:3), and `original` (16:9 / 9:16) aspect modes | Low | Medium | Both `original` and `styled` preview frames from P1 share exact `resolve_output_dimensions`; overlay both images identically inside a single aspect-preserving container using `clip-path: inset(0 ... 0 0)`. |
| XSS or broken UI when user uploads a clip with quotes/special characters in filename or FFmpeg emits angle brackets in stderr | Low | Medium | Never use `innerHTML`; populate filenames, commands, and errors exclusively via `textContent` and verify in `tests/test_web_ui.py`. |
| Route URL drift between `app.js` and FastAPI backend | Low | High | Add an automated route-parity test in `tests/test_web_ui.py` verifying every `/api/...` endpoint referenced in `app.js` exists in `app.routes`. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: p2-ui-worker
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run:
  - `uv run --no-sync pytest tests/test_web_ui.py` — `4 passed, 1 warning in 1.86s`
  - `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — `29 files already formatted`, ruff clean, `Success: no issues found in 21 source files`, `107 passed, 1 warning in 18.12s`

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_web_ui.py` — `test_serves_static_studio_html_css_js_and_health_without_external_cdns` passed |
| A2 | met | `uv run --no-sync pytest tests/test_web_ui.py` — verified all studio controls, dropzone, tabs, split still comparison, preview clip player, command copy buttons, async render/download, and alert banner |
| A3 | met | `uv run --no-sync pytest tests/test_web_ui.py` — `test_app_js_routes_dom_ids_and_security_hygiene` and `test_app_js_syntax_is_valid` passed (zero `innerHTML`, `AbortController` + `URL.revokeObjectURL`, DOM ID parity, FastAPI route parity, JS syntax valid via `jsc`) |
| A4 | met | `uv run --no-sync pytest tests/test_web_ui.py` — `test_end_to_end_ui_session_workflow` passed against synthetic FFmpeg media (presets -> probe -> preview frames -> preview clip -> command -> async render -> ffprobe-verified MP4 download -> clip delete) |
| A5 | met | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — all checks passed (`107 passed`) |
| D4 (master) | met | `uv run --no-sync pytest tests/test_web_ui.py` — `4 passed`; self-contained static HTML/CSS/JS studio served from `src/super8/web/static/` wired to all P1 API endpoints |
| D6 (master) | met | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — P2 contribution met: format, lint, strict mypy, and full pytest pass; `README.md` updates follow in P3 |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| D-P2-1 | `node` is not installed on `PATH` in this macOS workspace; macOS built-in JavaScriptCore (`/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc`) is available and validates `app.js` syntax when `node` is absent. | note | P2, P3 | Implemented `node --check` with `jsc` fallback in `tests/test_web_ui.py` so JS syntax verification runs locally without skipping while remaining portable to environments with `node`. |

**Master updates written:** Master version bumped to 7; added L3 to Discovery ledger; checked off D4; recorded commit f5aeb69 and P2 closeout history; updated Resume brief for P3.
**Next-phase updates written:** P3 plan to be written next with L1 and L3 applied.
**Remaining work and handoff:** Phase P2 is complete and pushed on `plan/super8-web-ui`; ready for coordinator closeout and Phase P3 (UI Launcher, Core Isolation, and Docs).
