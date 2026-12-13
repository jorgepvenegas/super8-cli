# Phase P4 — Private Browser Studio UI

- Plan ID: `browser-local-super-8-studio`
- Phase: P4
- Plan version: 1
- Validated against master version: 32
- Status: done
- Approved by: Jorge Venegas (yolo)
- Approved at: 2026-12-12
- Commit: dd6295e
- Implementation mode: subagent
- Implemented by: p4-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P2,P3
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Replace the spike page with the real studio. A user picks or drops a local clip and sees its metadata. They choose a stock from decade-filtered cards, tune every option, and scrub a live before/after canvas preview that updates without exporting. They can render a short preview clip, and export the full MP4 with progress and cancel, streamed to disk where the browser allows. All of this runs on-device, and the privacy test covers the whole flow.

## 2. Scope

In scope:
- Porting the existing studio's layout and styling (`src/super8/web/static/index.html`, `styles.css`, and the `app.js` interactions: stock cards, decade filter, controls, before/after split, tabs, error banner) to TypeScript in `web/`, with every `fetch('/api/…')` replaced by the local engine.
- Clip probing (dimensions, fps, duration, audio, rotation).
- Single-frame styled and unstyled preview (L9).
- A preview clip via `renderVideo` with the preview window.
- Export with phase-aware progress (preparing audio, rendering), cancel, and `audioNote` (L15).
- Streamed save via the File System Access API with a download fallback (R3, L7).
- Lazy-loading the engine so the build has no chunk-size warning (L7).
- Exporting the flicker and weave coefficients from Python (L14).
- Migrating the existing e2e specs from the spike page to the studio's selectors, plus a studio e2e.

Out of scope:
- Removing the FastAPI studio, the deploy workflow, and the README (P5).
- A copy-CLI-command panel (YAGNI; not in D6).
- Multi-clip batch, PWA/offline, and analytics (non-goals).
- Changes to `src/super8/`.

## 3. Phase acceptance criteria

- [ ] A1 — The flicker and weave coefficients come from `presets.json`, parsed from the CLI's filter expressions, and the sync test asserts them. `look.ts` and `framing.ts` contain no numeric literals for them — verify: `uv run --no-sync pytest tests/test_web_presets.py && ! grep -nE "0\\.012|0\\.008|6\\.3|11\\.1|1\\.7\\b|2\\.3\\b|0\\.37|0\\.53" web/src/engine/look.ts web/src/engine/framing.ts`
- [ ] A2 — Studio e2e, part 1, in Chrome: choosing a file and dropping a file (a synthetic `DataTransfer` drop) both load the clip and show its metadata pills (resolution, fps, duration, audio, output size). The decade filter narrows the stock cards, and selecting a card changes the styled preview canvas's pixels. Scrubbing changes the frame. Dragging the before/after split changes which side is styled. Changing grain, border, aspect or resolution updates the preview without exporting (no download, no `renderVideo` call) — verify: `cd web && npx playwright test studio`
- [ ] A3 — Studio e2e, part 2: A preview clip renders and plays in a video element from a `blob:` URL. Full export shows progress reaching 100% and saves an MP4 that ffprobe validates. Cancel mid-export stops the work, shows a cancelled state, and leaves the studio usable. `audioNote` is shown when it's set. With `VideoEncoder` removed via `addInitScript`, the page shows the unsupported-browser message naming the missing API, and disables export. — verify: `cd web && npx playwright test studio`
- [ ] A4 — Where `showSaveFilePicker` exists, export streams to the chosen file through a streaming target instead of buffering the whole MP4 in memory. Otherwise it falls back to a download link. Vitest covers the target selection, and the e2e covers the fallback path — verify: `cd web && npm test && npx playwright test studio`
- [ ] A5 — The engine loads via dynamic `import()`, and `npm run build` prints no chunk-size warning without raising `chunkSizeWarningLimit` — verify: `cd web && npm run build 2>&1 | grep -c "larger than 500"` → `0` and `grep -c chunkSizeWarningLimit vite.config.ts` → `0`
- [ ] A6 — Privacy: `privacy.spec.ts` covers the whole studio flow (load, scrub, stock change, preview clip, export) with only same-origin, `blob:` or `data:` requests. The CSP meta is unchanged, with `connect-src 'self'` — verify: `cd web && npx playwright test privacy`
- [ ] A7 — The existing render, audio and parity specs drive the studio UI and still pass. All master standards pass, and `src/super8/` is unchanged — verify: Python standards + `cd web && npm run check && npx playwright test && npm run parity` + `git diff --stat main -- src/super8 | wc -l` → `0`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Seek-and-decode of a single frame per scrub is slow on long-GOP files | medium | medium | Coalesce scrubs (render the latest request only). Use Mediabunny's `getSample(t)`. Measure in e2e and note it. |
| `showSaveFilePicker` can't be automated in Playwright | high | low | Vitest covers the streaming-target selection with stubs. E2E exercises the download fallback (the picker is absent in the test, or stubbed). |
| Porting `app.js` turns into a rewrite | medium | medium | Keep its DOM structure and CSS class names, and replace only the transport and state with typed modules. No framework. |
| Migrating existing specs loses coverage | low | high | A7 requires the same assertions to pass. Counts are logged before and after. |
| Two WebGL contexts (preview plus export) exhaust GPU contexts | low | medium | Dispose the preview renderer during export, or share a context. Check in e2e by exporting after previewing. |

## 5. Entry conditions

- [ ] P2 and P3 are `done`, and the branch is clean and pushed — verify: `git status --short`
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Export flicker and weave coefficients (L14)

- Depends on: none
- Files:
  - `scripts/export_web_presets.py` (modify) — parse the coefficients from `_build_flicker_filter(1.0)` and the weave crop expressions in `_build_framing_filters`.
  - `web/src/presets.json` (modify) — regenerated.
  - `tests/test_web_presets.py` (modify) — assert them.
  - `web/src/engine/presets.ts` (modify) — accessors.
  - `web/src/engine/look.ts` (modify) — flicker uses the exported coefficients.
  - `web/src/engine/framing.ts` (modify) — weave uses the exported coefficients.
- Change: closes C8 for the remaining look formulas.
- Acceptance:
  - [ ] A1 passes, and the existing framing and look tests still pass.
- Verification: `uv run --no-sync pytest tests/test_web_presets.py && cd web && npm test`
- Rollback: revert the files.

### S2 — Engine additions for the studio

- Depends on: S1
- Files:
  - `web/src/engine/probe.ts` (create) — `probeClip(file)` returns width, height (rotation applied), fps, duration, hasAudio, audio codec decodability, and output dimensions for given options.
  - `web/src/engine/preview.ts` (create) — `createPreview(file)` returns `{ frameAt(t, options): Promise of styled and original frames }`. It renders one decoded frame through the look renderer, and through an unstyled framing pass (the same output size and aspect, no look) for the before side. It coalesces concurrent requests, and rebuilds the renderer only when the stock, resolution, aspect, grain or border change (L9).
  - `web/src/engine/gl.ts` (modify) — expose the unstyled framing pass needed by `preview.ts`, reusing the existing framing shader code.
  - `web/src/engine/render.ts` (modify) — accept an optional output target (a streaming writable or a buffer), and report progress phases (`audio`, `video`, `finalizing`) (L15).
  - `web/src/engine/save.ts` (create) — `chooseSaveTarget()`: use the File System Access writable when `showSaveFilePicker` exists, otherwise a buffer and a download.
  - `web/src/engine/save.test.ts` (create) — the A4 selection with stubs.
  - `web/src/engine/render.test.ts` (modify) — adjust to the new signature.
- Change: the studio has everything it needs from the engine.
- Acceptance:
  - [ ] A typecheck and unit tests pass.
- Verification: `cd web && npm run typecheck && npm test`
- Rollback: revert the files.

### S3 — Studio UI

- Depends on: S2
- Files:
  - `web/index.html` (modify) — the studio markup, ported from `src/super8/web/static/index.html`: header, clip summary pills, error banner, drop zone, stock cards with decade filter, controls, preview with before/after split and scrubber, a preview-clip tab, and an export panel with progress, cancel, audio note and save/download. The CSP meta is unchanged. Remove server-only elements (commands panel).
  - `web/src/styles.css` (create) — ported from `src/super8/web/static/styles.css`, keeping class names, and dropping rules for removed elements.
  - `web/src/main.ts` (modify) — the bootstrap: feature detection (unsupported message plus disabled export), then dynamic `import()` of the studio and engine (A5).
  - `web/src/ui/` (create) — typed UI modules ported from the `app.js` interactions (state, stock cards and decade filter, controls, preview and split, export). The module layout is the implementer's choice, with one concern per module and no framework.
- Change: the real studio, fully local.
- Acceptance:
  - [ ] A manual run in `npm run preview` works end to end with the fixtures, and A5 holds.
- Verification: `cd web && npm run check && npm run build 2>&1 | grep -c "larger than 500"` → `0`
- Rollback: `git checkout` the files and remove `web/src/ui/`.

### S4 — E2E migration and studio/privacy specs

- Depends on: S3
- Files:
  - `web/e2e/render.spec.ts`, `web/e2e/audio.spec.ts`, `web/e2e/parity.spec.ts` (modify) — drive the studio's controls with the same assertions as before.
  - `web/e2e/studio.spec.ts` (create) — the A2, A3 and A4-fallback checks.
  - `web/e2e/privacy.spec.ts` (modify) — the full studio flow (A6).
  - `web/e2e/probe.ts` (modify only if a helper is needed) — e.g. a canvas pixel hash.
- Change: automated evidence for A2–A7.
- Acceptance:
  - [ ] All specs pass, and the before/after spec counts are logged in the closeout.
- Verification: `cd web && npx playwright test && npm run parity`
- Rollback: revert the files.

### S5 — Final standards pass

- Depends on: S4
- Files: none new.
- Change: run every master standards command.
- Acceptance:
  - [ ] All pass, and `src/super8/` is unchanged.
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests scripts && uv run --no-sync pytest && cd web && npm run check && npx playwright test && npm run parity`
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D7 | Flicker and weave coefficients exported | A1 |
| D6 | Studio UI: load, cards, filter, controls, live before/after, preview clip, export, cancel, unsupported message | A2, A3, A4 |
| D1 | Lazy-loaded static bundle without the oversized chunk | A5 |
| D2 | Privacy over the full studio flow | A6 |
| D3 | Render matrix still passes through the studio UI | A7 |
| D4 | Parity still passes through the studio UI | A7 |
| D5 | Audio specs still pass through the studio UI; `audioNote` shown | A3, A7 |
| D8 | Python standards green; CLI untouched | A7 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Mediabunny pipeline shape | S2 reuses `Input`/`VideoSampleSink` for `probe.ts` and `preview.ts` (`getSample(t)`) |
| L7 | Bundle >500 kB; output buffered in memory | S2 adds the streaming save target (A4); S3 lazy-loads the engine (A5) |
| L9 | Renderer API; rebuild rules; unstyled framing not exposed | S2 adds `preview.ts` with the rebuild rules and exposes the unstyled framing pass in `gl.ts` (A2) |
| L10 | Throughput is about 90 fps at 720p | Preview renders on demand per scrub, on the main thread, with no worker |
| L12 | Untagged 1280×720 clips: BT.709 vs BT.601 difference | Not applicable to the UI; documented in P5's README |
| L13 | Unmodelled FFmpeg details | Not applicable; parity still guarded (A7) |
| L14 | Flicker and weave coefficients retyped | S1 exports them; A1 |
| L15 | Audio API, `audioNote`, static progress during audio prep | S2 adds progress phases; S3 shows the audio phase and `audioNote` (A3) |
| L22 | Mediabunny chunk 465 kB; main-thread preview; long-GOP unmeasured (recorded at P4 close) | Not applicable to this phase; accepted note |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, framework, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests scripts`, `uv run --no-sync pytest`, `cd web && npm run check`, `cd web && npx playwright test`, `cd web && npm run parity`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-12, S2: `renderVideo` now takes `onProgress({ phase, fraction })`, an optional `SaveSink` as a fifth argument, and returns `blob: Blob | null` (null when streamed). The plan asked for an output target and progress phases; this is the smallest signature that carries both. `LookRenderer` also gained `dispose()` (releases the GPU context, used by preview rebuilds and after each render) and `drawOriginal()`.
- 2026-12-12, S2: the WebGL context is now created with `antialias: false`. `drawOriginal` blits the framed target to the canvas, and Chrome rejects a flipped blit into a multisampled default framebuffer. No visible change (full-screen quads); parity unchanged at 4.25/255.
- 2026-12-12, S3: preview start and length live in the Short Preview Clip tab (as in the old studio) and the full export always renders the whole clip. A "Download preview" link was added to that tab so the render matrix can save preview-clip output. The old studio's CRF slider and commands panel are not ported (C9; commands panel is out of scope per S3).
- 2026-12-12, S4: render.spec.ts, parity.spec.ts and audio.spec.ts keep every assertion; they changed only through `renderInBrowser` in `e2e/probe.ts`. One selector moved in audio.spec.ts: the "no audio track" note for preview-window renders is read from `#preview-clip-meta` (preview clip tab) instead of `#audio-note`; the export panel's `#audio-note` is asserted in studio.spec.ts.
- 2026-12-12, S3: `web/src/ui/` holds `dom`, `state`, `stocks`, `controls`, `still`, `clip`, `preview-clip`, `export-panel`, `studio`; `web/src/engine/save.test.ts`, `probe.ts`, `preview.ts`, `save.ts` were created as the plan lists.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p4-worker
- Result: `web/` is now the real studio. A user picks or drops a clip and sees its metadata, filters stock cards by decade, tunes every option, scrubs a live before/after canvas with a draggable and keyboard-operable split, renders a short preview clip into a video element, and exports the full MP4 with phase-aware progress, cancel and the audio note. Where `showSaveFilePicker` exists the export streams to the chosen file through a Mediabunny `StreamTarget`; otherwise it is buffered and offered as a download link. The engine and studio load through dynamic `import()` and the build prints no chunk-size warning. Flicker and weave coefficients now come from `presets.json` (L14).
- Proof: `cd web && npx playwright test` passes 59 specs (render 32, audio 9, privacy 1, studio 17); `npm run parity` passes 19 with max 4.25/255 unchanged; `npm test` 119 passed; `uv run --no-sync pytest` 183 passed; `grep -c "larger than 500"` on the build output is 0 and `chunkSizeWarningLimit` appears 0 times in `vite.config.ts`.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5
- Verification run:
  - S1: `uv run --no-sync pytest tests/test_web_presets.py` -> 12 passed; `cd web && npm test` -> all pass; A1 grep -> no matches.
  - S2: `cd web && npm run typecheck && npm test` -> clean, 119 passed (4 new in `save.test.ts`).
  - S3: `cd web && npm run check` -> format, strict tsc, 119 Vitest, build pass; build lists chunks index 3 kB, presets 12 kB, studio 157 kB, support 465 kB (shared mediabunny) with no warning.
  - S4: `cd web && npx playwright test` -> 59 passed in 54 s; `npm run parity` -> 19 passed, max 4.25/255.
  - S5: `uv run --no-sync ruff format --check .` (51 files formatted), `ruff check .` (clean), `mypy src tests scripts` (clean, 25 files; see discovery P4-d5 about a stale cache), `pytest` (183 passed), `cd web && npm run check` (pass), `npx playwright test` (59 passed), `npm run parity` (19 passed), `git diff --stat main -- src/super8 | wc -l` -> 0.
- E2E spec counts: before P4 (git stash of this phase) render 32, audio 9, privacy 1 = 42, parity 19; after render 32, audio 9, privacy 1, studio 17 = 59, parity 19. Render, audio and parity keep every assertion and drive the studio UI (stock cards, selects, sliders, preview-clip tab, Export button, download link). Privacy now runs load, scrub, stock change, preview clip and export.
- Screenshots (not committed; `web/test-results/` is gitignored), clip `wide.mp4` loaded, timestamp 1.0 s, split at 50%: `/Users/jorge/code/qwen4/web/test-results/studio-desktop.png` (1440 px wide) and `/Users/jorge/code/qwen4/web/test-results/studio-phone.png` (390 px wide). Both viewed. Desktop: header with brand and the clip pills (resolution, fps, duration, audio, output size) on one line, the preview stage left with the split handle, tags and two sliders under it, stock cards with the decade filter and the option controls stacked in the right column, export panel at the bottom of that column. The stage column is short, so empty space sits under it, as in the old studio. Phone: single column in the order header, pills, preview with the two sliders, stock cards, controls, export. Nothing is clipped, the stage scales to the width, and there is no horizontal scroll (`scrollWidth` 390 equals `innerWidth` 390; desktop 1440 equals 1440).

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_web_presets.py` -> 12 passed (new test builds the flicker and weave CLI expressions from the exported numbers and finds them in `_build_flicker_filter(2.0)` and `_build_framing_filters`; the committed JSON must equal the export); the grep over `look.ts` and `framing.ts` finds nothing; existing look and framing Vitest cases (flicker and weave values read from ffmpeg) still pass |
| A2 | met | `npx playwright test studio`: choosing and dropping a file (synthetic `DataTransfer`) show the pills; decade filter narrows the cards; selecting a stock changes the styled canvas hash and not the original; scrubbing changes the original canvas; pointer-dragging the split leaves the left strip equal to the all-original screenshot and the right strip equal to the all-styled one; grain, border, aspect and resolution each change the styled canvas with no download, no progress bar, no preview video and the badge still Idle |
| A3 | met | same run: the preview clip's `src` starts with `blob:` and plays (currentTime > 0, 960 px wide); full export reaches progress 1, the badge reads Done and ffprobe reads h264 960x720, 2 s; cancel mid-export (1080p, 120 fps) shows Cancelled, hides Download, re-enables Export and the stock cards still repaint; the audio note is shown for a clip with no audio; with `VideoEncoder` deleted the banner names "WebCodecs VideoEncoder" and both render buttons are disabled |
| A4 | met | `npm test` -> `save.test.ts` (no picker gives an in-memory sink; a picker gives a streamed `StreamTarget` with `fastStart: false` and nothing buffered; a dismissed picker rejects with its AbortError; discard aborts the writable); studio spec: a stubbed `showSaveFilePicker` receives the MP4 as positioned chunks that reassemble into a valid h264 file and no download link appears; every other render spec uses the download fallback; a dismissed picker cancels without an error |
| A5 | met | `npm run build 2>&1 | grep -c "larger than 500"` -> 0 and `grep -c chunkSizeWarningLimit vite.config.ts` -> 0; `main.ts` only imports the CSS and `import()`s `./engine/support`, `./engine/presets` and `./ui/studio` |
| A6 | met | `npx playwright test privacy`: load, scrub, stock change, preview clip and export; every request is same-origin, `blob:` or `data:`; the CSP meta is unchanged with `connect-src 'self'` |
| A7 | met | render, audio and parity specs pass through the studio UI (59 passed; parity 19 passed, max 4.25/255); all standards commands pass; `git diff --stat main -- src/super8 | wc -l` -> 0 |
| D1 (master) | met | P4 contribution: lazy-loaded static bundle with no chunk warning and all assets same-origin; deploy workflow in P5 (full item open) |
| D2 (master) | met | P4 contribution: `playwright test privacy` covers the whole studio flow (full item open only if P5 changes the CSP) |
| D3 (master) | met | P4 contribution: all 17 stocks and the option matrix render through the studio controls with ffprobe-checked dimensions, fps and duration (`playwright test render`, 32 specs) |
| D4 (master) | met | P4 contribution: `npm run parity` through the studio, max 4.25/255; the contact sheet from P2 is unchanged by this phase, rewritten at `web/parity-out/contact-sheet.png` |
| D5 (master) | met | P4 contribution: audio specs pass through the studio (9); `audioNote` shown in the export panel and in the preview clip note |
| D6 (master) | met | `npx playwright test studio`: file pick and drop, decade-filtered stock cards, every option control, live before/after canvas, export with progress and cancel, a saved MP4 (download or streamed), and the unsupported-browser message |
| D7 (master) | met | P4 contribution: flicker and weave coefficients exported and sync-tested (L14 closed); C8 now holds for every look formula (full item satisfied; keep it green) |
| D8 (master) | met | P4 contribution: Python standards green (183 passed), `src/super8` untouched; FastAPI removal in P5 (full item open) |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P4-d1 | Files that still reference the FastAPI studio for P5: `src/super8/web/` (app.py, jobs, workspace, schemas, launcher, `static/index.html`, `styles.css`, `app.js` which this phase read but did not change), `tests/test_web_api.py`, `tests/test_web_ui.py`, `tests/test_ui_launcher.py`, the `ui` extra and `super8-ui` script in `pyproject.toml`, and README sections on the local studio. The CSS in `web/src/styles.css` is a port of `static/styles.css` minus the commands panel | next-phase-amend | P5 | none; coordinator to fold into the P5 plan |
| P4-d2 | README facts for P5: the studio needs WebCodecs (`VideoDecoder`, `VideoEncoder` with H.264) and WebGL2 on `OffscreenCanvas`; unsupported browsers get a banner naming the missing API, and the export and preview-clip buttons are disabled. Chrome and Edge are tested through Playwright Chrome; Safari is only evidenced by the P3 WebKit run (L17). Input is anything Mediabunny demuxes (MP4, MOV, MKV, WebM); AVI is not accepted. Nothing is uploaded: the CSP is `connect-src 'self'` and `privacy.spec.ts` asserts it. | next-phase-amend | P5 | none |
| P4-d3 | Streaming save behaviour for the README: where `showSaveFilePicker` exists (Chromium desktop) the user picks the file first and the MP4 is written while it is encoded, so memory does not grow with clip length. It uses `fastStart: false`, so the `moov` box is at the end of the file (plays everywhere, but is not "fast start" for web streaming). Cancelling aborts the writable, so no partial file is kept. Without the picker (Safari, Firefox) the MP4 is built in memory with `fastStart: 'in-memory'` and offered as a download link; audio is still decoded fully into memory first (P3-d1). | next-phase-amend | P5 | none |
| P4-d4 | L12 colour note for the README: untagged 1280x720 clips decode as BT.709 in Chrome but BT.601 in FFmpeg, about 12/255 in green on Kodachrome; tagged clips and 640x480 clips match. The studio follows what the browser shows. | next-phase-amend | P5 | none |
| P4-d5 | `uv run --no-sync mypy src tests scripts` reported 6 `tests/test_ui_launcher.py` errors from a stale incremental cache (also with this phase stashed); `mypy --no-incremental` is clean at 25 files. Not caused by this phase | note | P5 | none; delete `.mypy_cache` if it recurs |
| P4-d6 | The shared `support` chunk (mediabunny) is 465 kB, under the 500 kB warning by 35 kB. More engine code that lands in that chunk could bring the warning back; split further if it does. | note | P5 | none |
| P4-d7 | A file chosen before the studio chunks finish loading is ignored (the handlers attach after `import()` and the feature probe). E2E waits for the stock cards to exist. Fixing it would mean attaching the file input before the dynamic import; not needed for D6 | note | P5 | none |
| P4-d8 | The live preview renders on the main thread per scrub with an 80 ms debounce and latest-request-wins; no slowness was seen on the fixtures (e2e preview updates land well within 15 s polls, usually under a second). Long-GOP sources were not measured | note | none | none |

**Master updates written:** none (coordinator owns master.md)
**Next-phase updates written:** none; P4-d1 to P4-d4 are for the coordinator to fold into the P5 plan
**Remaining work and handoff:** P5 removes the FastAPI studio and its tests and extra, adds the GitHub Actions workflow, and documents the browser studio in the README using P4-d2 to P4-d4. Open for the coordinator: L7 (bundle size and streaming save) and L9, L14, L15 can be marked applied; R3 is addressed by the streamed save.
