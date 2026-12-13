# Phase P1 — Browser Render Spike

- Plan ID: `browser-local-super-8-studio`
- Phase: P1
- Plan version: 1
- Validated against master version: 21
- Status: done
- Approved by: Jorge Venegas (yolo)
- Approved at: 2026-12-12
- Commit: 4dbd3c1
- Implementation mode: subagent
- Implemented by: p1-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: none
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Prove the C1 engine end to end. A static Vite + TypeScript app in `web/` decodes a local clip with WebCodecs, grades each frame with a WebGL2 shader (Kodachrome color balance and `eq`), and encodes and saves an H.264 MP4 in the browser, with no server. It also sets up the tooling, the preset export, and the Chrome e2e harness that later phases build on.

## 2. Scope

In scope:
- Python preset export to `web/src/presets.json` and a sync test (C6).
- The `web/` toolchain: Vite, strict TypeScript, Vitest, Playwright (Chrome channel), Prettier, and Mediabunny, with a committed `package-lock.json`.
- Engine core: decode, crop to 960×720 (CLI `crop` at 720p), resample to 18 fps, a WebGL2 color-grade pass (colorbalance or monochrome mixer, then eq contrast/brightness/saturation/gamma), H.264 encode, and an MP4 mux. The output is video-only.
- A minimal spike page: file input, stock dropdown, render button, progress, download link, and an unsupported-browser message. The page has a CSP meta tag.
- Unit tests for the grade math and e2e tests for rendering and privacy, with synthetic FFmpeg fixtures generated at test time.

Out of scope:
- Halation, grain, flicker, weave, vignette, softness, border, wear, splice flash, other aspects and resolutions, and preview range (P2).
- Audio (P3).
- The real studio UI (P4).
- Removing the FastAPI studio, the deploy workflow, and the README (P5).

## 3. Phase acceptance criteria

- [x] A1 — `scripts/export_web_presets.py` writes `web/src/presets.json` holding all 17 stocks with every `StockPreset` field, and `tests/test_web_presets.py` fails when the committed JSON differs from a fresh export — verify: `uv run --no-sync pytest tests/test_web_presets.py`
- [x] A2 — `cd web && npm ci && npm run check` passes: Prettier check, `tsc --noEmit` strict, Vitest, and `vite build` producing a static `dist/index.html` with relative asset paths — verify: `cd web && npm run check && ls dist/index.html`
- [x] A3 — In Chrome (Playwright `channel: 'chrome'`), loading a synthetic 2 s 640×480 30 fps H.264 clip and rendering with Kodachrome downloads an MP4 that `ffprobe` reports as `h264`, 960×720, 18 fps, duration 2.0 s ± 0.15 s. The test logs render throughput in frames per second — verify: `cd web && npx playwright test render`
- [x] A4 — The grade is applied. Vitest checks that the grade uniforms for every stock come from `presets.json` (not literals), and the rendered Kodachrome frame of a neutral-gray source has a red mean above its blue mean (the warm cast) — verify: `cd web && npm test && npx playwright test render`
- [x] A5 — Privacy: during load and render, every request the page makes is same-origin, and `index.html` has a CSP meta with `connect-src 'self'` — verify: `cd web && npx playwright test privacy`
- [x] A6 — The Python standards still pass, with no change to `src/super8/` — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests scripts && uv run --no-sync pytest && git diff --stat main -- src/super8 | wc -l` → `0`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Mediabunny's per-frame processing API differs from the assumed one | medium | medium | Read its docs and types in `node_modules/mediabunny`. If there's no process hook, use its sample sinks and sources directly (`VideoSampleSink` → GL → `CanvasSource`). |
| Playwright Chrome headless refuses the H.264 encoder | low | high | Use `channel: 'chrome'`. If the encoder is still unsupported, report it as blocked with the `VideoEncoder.isConfigSupported` output. |
| FFmpeg `colorbalance` semantics (shadow/mid/highlight weighting) are hard to reproduce | medium | low (P1 bar is warm cast only) | Reproduce from FFmpeg's `vf_colorbalance.c` formula. Exact tuning is P2. |
| WebGL2 context is unavailable in headless | low | high | Use `OffscreenCanvas('webgl2')`. Fall back to headed mode with `--headless=new` flags in the Playwright config. |

## 5. Entry conditions

- [ ] On branch `plan/browser-local-super-8-studio` with a clean tree — verify: `git branch --show-current && git status --short`
- [ ] Node ≥ 20, npm, Google Chrome, and ffmpeg/ffprobe are available — verify: `node --version && ls "/Applications/Google Chrome.app" && ffprobe -version | head -1`
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Export presets from Python

- Depends on: none
- Files:
  - `scripts/export_web_presets.py` (create) — build a JSON-serializable dict of every `STOCK_PRESETS` entry (all dataclass fields, enum values as strings, tuples as arrays, in `FilmStock` order) plus the default stock. `main()` writes `web/src/presets.json` with a trailing newline; `--check` exits 1 when the file is stale.
  - `web/src/presets.json` (create) — generated output.
  - `tests/test_web_presets.py` (create) — asserts the committed file equals a fresh export, and that it holds 17 stocks with the decade field.
  - `pyproject.toml` (modify only if needed) — add `scripts` to the mypy/ruff paths only if they aren't already covered. Ruff `src` already covers the repo root.
- Change: one source of stock data for the web (C6).
- Acceptance:
  - [ ] A fresh export matches the committed JSON, and editing a number in the JSON makes the test fail.
- Verification: `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py` — expected: exit 0, tests pass
- Rollback: delete the three files.

### S2 — Scaffold the web toolchain

- Depends on: S1
- Files:
  - `web/package.json` (create) — `"private": true`, `"type": "module"`. Scripts: `dev`, `build` (`vite build`), `preview`, `typecheck` (`tsc --noEmit`), `test` (`vitest run`), `e2e` (`playwright test`), `format` / `format:check` (Prettier), and `check` (format:check, typecheck, test, build). devDependencies: vite, typescript, vitest, @playwright/test, prettier. dependency: mediabunny. Use exact current versions.
  - `web/package-lock.json` (create) — from `npm install`.
  - `web/tsconfig.json` (create) — `strict: true`, ES2022, DOM and DOM.Iterable libs, `moduleResolution: bundler`, `resolveJsonModule`.
  - `web/vite.config.ts` (create) — `base: './'` so the build works under a Pages subpath; Vitest config with `environment: 'node'` for pure modules.
  - `web/playwright.config.ts` (create) — `use.channel: 'chrome'`; `webServer` runs `npm run build && npm run preview` on a fixed port; `globalSetup` points at the fixture script.
  - `web/.prettierrc.json` (create), `web/.prettierignore` (create) — ignore `dist`, `presets.json`, `test-results`, `playwright-report`, `parity-out`.
  - `web/.gitignore` (create) — `node_modules`, `dist`, `test-results`, `playwright-report`, `parity-out`.
  - `web/index.html` (create) — the spike page shell, with a CSP meta: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:`.
- Change: a buildable, typed, testable static app (C5, C7).
- Acceptance:
  - [ ] `npm ci && npm run build` produces `dist/index.html` that references assets with relative `./` paths.
- Verification: `cd web && npm ci && npm run build && grep -c '"./' dist/index.html` — expected: build succeeds, count ≥ 1
- Rollback: `rm -rf web/` except `web/src/presets.json`.

### S3 — Grade math and WebGL2 renderer

- Depends on: S2
- Files:
  - `web/src/engine/presets.ts` (create) — typed view of `presets.json` (`StockPreset`, `FilmStock` union, `getPreset`).
  - `web/src/engine/grade.ts` (create) — pure function from a preset to shader uniforms: colorbalance shadows/mid/highlights vectors (or the monochrome mixer matrix with optional tint), plus eq contrast, brightness, saturation, gamma.
  - `web/src/engine/grade.test.ts` (create) — Vitest. Every stock's uniforms equal its JSON values. A monochrome stock yields an equal-row (neutral) or tinted mixer. A known colorbalance input/output pair, computed from FFmpeg's formula, is reproduced by a TS reference of the shader math within 1/255.
  - `web/src/engine/gl.ts` (create) — WebGL2 on an `OffscreenCanvas`: upload a `VideoFrame` (or `CanvasImageSource`) as a texture, draw a fullscreen quad with the grade fragment shader, and expose the canvas for encoding. Crop/scale to the target size happens via texture coordinates (CLI `crop` semantics: scale to cover, center-crop).
- Change: the per-frame look pipeline, starting with the grade stage.
- Acceptance:
  - [ ] Unit tests pass, and the shader is a single source string that later phases extend.
- Verification: `cd web && npm test` — expected: all pass
- Rollback: delete the files.

### S4 — Render pipeline and spike page

- Depends on: S3
- Files:
  - `web/src/engine/render.ts` (create) — `renderVideo(file: File, opts: { stock, fps, width, height }, onProgress, signal) => Promise of an MP4 Blob`. Pipeline: Mediabunny `Input` from a `BlobSource` → decode video samples → select frames on the 18 fps output grid (FFmpeg `fps` filter semantics: nearest source frame per output timestamp) → GL grade → encode H.264 (`avc`) → `Mp4OutputFormat` with a buffer target, fast start. Supports `AbortSignal` cancellation.
  - `web/src/engine/support.ts` (create) — feature detection for `VideoEncoder`, `VideoDecoder`, `OffscreenCanvas` WebGL2, and `VideoEncoder.isConfigSupported` for avc at the target size.
  - `web/src/main.ts` (create) — spike page wiring: file input, stock select (all stocks from presets), render button, progress text, and a download link via `URL.createObjectURL`. When unsupported, show a message naming the missing APIs.
- Change: a full in-browser render path.
- Acceptance:
  - [ ] A manual render in `npm run dev` with a real clip produces a playable MP4.
- Verification: `cd web && npm run typecheck && npm run build` — expected: pass; e2e in S5
- Rollback: delete the files.

### S5 — Chrome e2e: render and privacy

- Depends on: S4
- Files:
  - `web/e2e/global-setup.ts` (create) — run `ffmpeg` to generate `test-results/fixtures/gray.mp4`: 2 s, 640×480, 30 fps, H.264 yuv420p, neutral gray (`color=c=0x808080` plus a little `testsrc` motion is fine, as long as the frame mean is neutral). Skip with a clear error when ffmpeg is missing.
  - `web/e2e/probe.ts` (create) — helper that runs `ffprobe -show_streams -show_format -of json` and extracts a frame mean via ffmpeg (`signalstats` or raw RGB averaging) for assertions.
  - `web/e2e/render.spec.ts` (create) — load the page, `setInputFiles`, choose `kodachrome`, render, and capture the download. Assert h264, 960×720, `r_frame_rate` 18/1, duration 2.0 ± 0.15 s, and a frame mean with R > B. Log frames per second.
  - `web/e2e/privacy.spec.ts` (create) — record every `request` during load and render, and assert each URL is same-origin or `blob:`/`data:`. Assert the CSP meta contains `connect-src 'self'`.
- Change: automated evidence for A3–A5.
- Acceptance:
  - [ ] Both specs pass locally in Chrome.
- Verification: `cd web && npx playwright test` — expected: all pass, throughput logged
- Rollback: delete the files.

### S6 — Final standards pass

- Depends on: S5
- Files: none new. Fix only files from S1–S5.
- Change: run every master standards command and fix violations in the phase's own files.
- Acceptance:
  - [ ] All Python and web commands pass, and `src/super8/` is unchanged.
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests scripts && uv run --no-sync pytest && cd web && npm run check && npx playwright test` — expected: all pass
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D7 | Preset export and sync test | A1 |
| D1 | Static build with relative, bundled assets | A2 |
| D9 | `npm run check` gate that CI will call in P5 | A2 |
| D3 | First H.264 render with correct dimensions, fps, and duration | A3 |
| D4 | Grade stage driven by preset data; warm cast confirmed | A4 |
| D2 | CSP and same-origin request test | A5 |
| D8 | Python standards stay green; CLI untouched | A6 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| None | `discoveries` returns no ledger rows for P1; this is the first phase | none |
| L13 | Unmodelled FFmpeg details (recorded after P1 closed) | Not applicable: P1 had only the grade stage; accepted under C3 in P2 |
| L22 | Mediabunny chunk 465 kB; main-thread preview; long-GOP unmeasured (recorded at P4 close) | Not applicable to this phase; accepted note |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency beyond C5's list
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests scripts`, `uv run --no-sync pytest`, `cd web && npm run check`, `cd web && npx playwright test`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-12 S1: added `import pytest` typing to the stale-check test; `scripts/` is covered by `mypy src tests scripts`, no pyproject change needed.
- 2026-12-12 S1: presets.json keeps every `StockPreset` field (snake_case keys as in Python) plus `defaultStock`.
- 2026-12-12 S2: `e2e/` and `playwright.config.ts` are excluded from `tsc --noEmit` (tsconfig `include`: `src`, `vite.config.ts`) because typing them needs `@types/node`, which is outside C5's dependency list; Playwright type-strips them itself. Coordinator may decide to allow `@types/node` and re-include them.
- 2026-12-12 S2: added `web/.prettierrc.json` options `singleQuote`, `printWidth: 100`; `.prettierignore` also lists `package-lock.json`.
- 2026-12-12 S3: `FilmStock` is `string` (not a literal union) so stock ids are not hand-copied into TS; `Rgb` is `number[]` because JSON imports widen tuples.
- 2026-12-12 S3: colour-stock grade uses the mixer as identity and monochrome stocks zero the colorbalance offsets, so one shader path serves both.
- 2026-12-12 S4: frames are chosen with Mediabunny `samplesAtTimestamps` (last source frame at or before each grid time), not FFmpeg's nearest-frame rounding; P2 may refine.
- Step verification: S1 `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py` -> exit 0, 3 passed. S2 `cd web && npm ci && npm run build && grep -c '"./' dist/index.html` -> built, count 4. S3 `cd web && npm test` -> 5 passed. S4 `npm run typecheck && npm run build` -> pass. S5 `npx playwright test` -> 2 passed. S6 all standards commands -> pass.
- Manual `npm run dev` render (S4 acceptance) was substituted by the Playwright render of the same page against the preview build, which produced and ffprobed a playable MP4.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p1-worker
- Result: A static Vite + TypeScript page decodes a local clip with Mediabunny/WebCodecs, grades it with a WebGL2 Kodachrome shader, and saves a 960x720 18 fps H.264 MP4 entirely in the browser, at about 111 fps.
- Proof: `cd web && npx playwright test` passes render and privacy specs in Chrome; the ffprobe-checked output is h264 960x720 18/1 with a warm frame mean (139,129,107) from a neutral 128 gray source.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5, S6
- Verification run: `uv run --no-sync ruff format --check .`, `ruff check .`, `mypy src tests scripts` (all clean), `pytest` (174 passed), `cd web && npm run check` (pass), `cd web && npx playwright test` (2 passed), `git diff --stat main -- src/super8 | wc -l` = 0.

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_web_presets.py` -> 3 passed (17 stocks, decade field, stale `--check` returns 1, committed JSON equals fresh export) |
| A2 | met | `cd web && npm run check && ls dist/index.html` -> format, tsc strict, 5 Vitest tests, vite build pass; index.html uses `./assets/...` paths |
| A3 | met | `npx playwright test render` -> h264, 960x720, 18/1, duration within 0.15 s; logged `render throughput: 111.8 fps (36 frames in 0.32 s)` |
| A4 | met | `npm test` checks uniforms equal presets.json and a hand-derived colorbalance pair; render spec asserts R > B (mean 139,129,107) |
| A5 | met | `npx playwright test privacy` -> all requests same-origin/blob/data; CSP meta contains `connect-src 'self'` |
| A6 | met | ruff format/check, mypy (25 files), pytest 174 passed; `git diff --stat main -- src/super8 | wc -l` -> 0 |
| D1 (master) | met | P1 contribution: `npm run build` → static `dist/index.html` with relative assets; studio UI arrives in P4 | (full item open)
| D2 (master) | met | P1 contribution: `npx playwright test privacy` passed (coordinator re-run); full studio flow re-checked in P4 | (full item open)
| D3 (master) | met | P1 contribution: `npx playwright test render` passed: h264 960x720 18/1 ~2 s; other stocks/options in P2 | (full item open)
| D4 (master) | met | P1 contribution: Kodachrome warm cast (139,129,107) + grade unit tests; contact-sheet parity in P2 | (full item open)
| D7 (master) | met | `uv run --no-sync pytest tests/test_web_presets.py` → 3 passed |
| D8 (master) | met | P1 contribution: Python standards green (174 passed), `src/super8` untouched; FastAPI removal in P5 | (full item open)
| D9 (master) | met | P1 contribution: `npm run check` passes; workflow and README in P5 | (full item open)

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P1-d1 | Mediabunny 1.66.7 API: `Input(BlobSource, ALL_FORMATS)`, `VideoSampleSink.samplesAtTimestamps(grid)`, `sample.toCanvasImageSource()` into `texImage2D`, `CanvasSource(offscreenCanvas, {codec:'avc', quality: QUALITY_HIGH}).add(ts, dur)`, `Output(Mp4OutputFormat({fastStart:'in-memory'}), BufferTarget)`; no per-frame process hook is needed | note | P2, P3 | none |
| P1-d2 | Chrome 158 (channel chrome, headless) reports `AudioEncoder.isConfigSupported({codec:'mp4a.40.2'})` supported: true (secure context required). Safari not checked | note | P3 | none |
| P1-d3 | Colour handling: the browser converts decoded YUV to sRGB when uploading a VideoFrame to the texture, and the encoder receives sRGB canvas frames; no explicit BT.601/709 handling yet. Parity of YUV<->RGB is P2 work (R2) | next-phase-amend | P2 | none written; coordinator to fold into P2 |
| P1-d4 | `e2e/` and `playwright.config.ts` are not covered by `tsc --noEmit` because `@types/node` is outside C5's dependency list | phase-amend | P2, P4 | coordinator to decide whether to allow `@types/node` |
| P1-d5 | Bundle is 544 kB (Mediabunny is not tree-shaken much), above Vite's 500 kB warning; harmless for D1 | note | P4, P5 | none |
| P1-d6 | The spike picks frames by last-frame-at-or-before the grid time; FFmpeg `fps` rounds to the nearest frame. Rotation metadata and non-square pixels are not handled in the GL crop | next-phase-amend | P2 | none written |

**Master updates written:** none (coordinator owns master.md)
**Next-phase updates written:** none
**Remaining work and handoff:** P2 adds the remaining filter stages and options (halation, grain, flicker, weave, vignette, softness, border, wear, splice flash, aspect modes, resolution, preview range) on top of `FRAGMENT_SHADER` in `web/src/engine/gl.ts`. P3 adds audio (AAC encodable in Chrome). Memory ceiling for large exports was not measured (output is buffered in memory with `fastStart: 'in-memory'`); P4 should stream to disk where possible (R3).
