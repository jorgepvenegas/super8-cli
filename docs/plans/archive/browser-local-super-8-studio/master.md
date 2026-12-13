# Master Plan — Browser-Local Super 8 Studio

- Plan ID: `browser-local-super-8-studio`
- Master version: 38
- Status: complete
- Created: 2026-12-12
- Source: user request (conversation, 2026-12-12)
- Size: large
- Mode: yolo
- Mode authorized by: Jorge Venegas, 2026-12-12
- Owner: coordinator (Claude Code)
- Plan directory: `docs/plans/archive/browser-local-super-8-studio`
- Branch: `plan/browser-local-super-8-studio`
- History: per-phase

> Agents read this file and the current phase plan. Humans read the generated `progress.md`.

## 1. Objective

Anyone with a recent Chrome, Edge, or Safari can open a statically hosted Super 8 studio, pick a video from their own device, tune a film stock and options with a live preview, and export a Super 8-style MP4, without the video ever leaving their machine. No server, upload, or third-party processing is involved. The look comes from the same 17 film stocks as the `super8` CLI, so it matches the CLI's output by eye. The Python CLI stays as the power-user path, and the FastAPI-backed local studio is retired.

## 2. Goal flow

```mermaid
flowchart LR
    A["Today<br/>studio needs a Python server<br/>and FFmpeg to see results"] --> B["Open the hosted studio<br/>in a browser"]
    B --> C["Pick a video from the device<br/>it never leaves the machine"]
    C --> D["Choose a film stock and options<br/>live before/after preview"]
    D --> E["Export a Super 8 MP4<br/>saved straight to disk"]
```

## 3. Definition of done

- [x] D1 — `web/` builds into a static `dist/` folder (HTML, JS, CSS, WASM-free) that runs from any static host, with every runtime asset bundled and same-origin — verify: `cd web && npm ci && npm run build && ls dist/index.html`
- [x] D2 — Privacy: loading, previewing, and exporting a clip sends no network request outside the page origin, and the page's Content-Security-Policy restricts `connect-src` to `'self'` — verify: `cd web && npx playwright test privacy`
- [x] D3 — A browser render produces a playable H.264 MP4 for every one of the 17 stocks and for every video option the CLI has (resolution, aspect crop/pillarbox/original, fps, grain, border, wear, splice flash, preview start/length), with the expected dimensions, fps, and duration — verify: `cd web && npx playwright test render` (asserts container metadata of each output)
- [x] D4 — Look parity: for every stock, browser frames match `super8` CLI reference frames by eye on a generated side-by-side contact sheet, and the grade-only mean per-channel difference stays within the tolerance recorded in P2 — verify: `cd web && npm run parity` → numeric check passes and `web/parity-out/contact-sheet.png` is reviewed
- [x] D5 — Audio: `vintage` gives band-limited, compressed, hiss-mixed mono AAC; `keep` gives the source audio as AAC; `silent`, or a source with no audio, gives no audio track — verify: `cd web && npx playwright test audio`
- [x] D6 — Studio UI: pick a file or drag and drop it, stock cards with the decade filter, every option control, a live before/after canvas preview that updates without exporting, export with progress and cancel, a saved MP4, and a clear message on browsers without WebCodecs — verify: `cd web && npx playwright test studio`
- [x] D7 — Presets have one source: web stock data is generated from `super8.models`, and a test fails when the generated file is out of date — verify: `uv run --no-sync pytest tests/test_web_presets.py`
- [x] D8 — The FastAPI studio is removed (`src/super8/web/`, `super8-ui`, the `ui` extra, and its tests), the `super8` CLI behaves the same as before, and the Python standards pass — verify: `test ! -d src/super8/web && uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`
- [x] D9 — `.github/workflows/web.yml` defines the web and Python checks job (macOS, C12) and a Pages deploy job gated to pushes to `main`. Its automatic triggers are commented out per C13, so it is manual-dispatch only. The README documents the browser studio, supported browsers, privacy guarantees, and how to re-enable CI and Pages — verify: `uvx --from actionlint-py actionlint .github/workflows/web.yml && cd web && npm run check`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `pyproject.toml`, `README.md`, and from P1 on `web/package.json` and `web/tsconfig.json` |
| Format | Python: `uv run --no-sync ruff format --check .` · Web: `cd web && npm run format:check` (Prettier) |
| Lint | Python: `uv run --no-sync ruff check .` · Web: none; strict `tsc` is the gate |
| Type check | Python: `uv run --no-sync mypy src tests` · Web: `cd web && npm run typecheck` (`tsc --noEmit`, `strict: true`) |
| Tests | Python: `uv run --no-sync pytest` · Web unit: `cd web && npm test` (Vitest) · Web e2e: `cd web && npx playwright test` (Chrome channel, for proprietary H.264) |
| Project rules | Core `src/super8/*.py` stays stdlib-only. Stock numbers live only in `super8.models`, and the web app consumes the generated JSON; never hand-copy preset values. No runtime network fetches and no CDN assets in `web/`. Test fixtures are generated synthetically (FFmpeg `testsrc`/`sine` or in-browser canvas); never commit third-party media. Keep `[tool.ruff] extend-exclude = [".agents", ".pi"]` intact. |

## 5. Non-goals

- A server fallback, an upload path, or any remote processing.
- ffmpeg.wasm or any FFmpeg-in-browser engine (C1).
- Bit-exact parity with FFmpeg output; matching by eye is the bar (C3).
- Custom LUTs or scanned overlays (issue #3); multi-clip batch queue; timeline editing.
- Guaranteed Firefox support. It's best-effort, and the browser is feature-detected with a clear message.
- PWA/offline install, accounts, or analytics.
- Enabling GitHub Pages in the repository settings or running a production deploy. The workflow is delivered, and a human enables it after merge.
- Changing `super8` CLI flags or rendering behavior.

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | User request in conversation, 2026-12-12 | Run the web app entirely in the browser with no API, so users' videos never go to a server. Intake answers: (1) WebCodecs + WebGL2 engine; (2) replace the FastAPI studio; (3) match by eye on reference frames; (4) recent Chrome/Edge/Safari, GitHub Pages. Yolo mode authorized by Jorge Venegas. Size: large. |
| Look engine | `src/super8/filtergraph.py:446-536` `build_filter_complex` | Chain: aspect scale/crop/pad (`:103`) → fps → sine-based weave crop (`:124`) → `unsharp` softness (`:76`) → `colorbalance` or monochrome `colorchannelmixer` (`:137`) → halation `lutrgb` threshold + `gblur` + screen blend (`:162`, `:516`) → `eq` contrast/brightness/saturation/gamma → `noise` grain (`:197`) → `eq` sine flicker (`:188`) → `vignette` → `drawbox` wear tables (`:25-46`, `:239`) → splice flash (`:291`) → `geq` rounded gate + sprocket mask overlay (`:358`). Every stage is per-pixel or a separable blur, so it maps onto fragment shaders. `noise` is random, so a seeded hash is acceptable. |
| Audio | `src/super8/filtergraph.py:423` `_build_vintage_audio_chains`; `:592-600` | Vintage: mono 44.1 kHz, 220 Hz high-pass, 4.8 kHz low-pass, compand, plus pink-noise hiss (high-pass 180 Hz, low-pass 3.6 kHz, amplitude 0.012), AAC 128k. Keep: AAC 192k. Silent: no audio. |
| Presets | `src/super8/models.py` — `StockPreset`, 17 `FilmStock`s, `FilmDecade` | Plain dataclasses of numbers, so they serialize cleanly to JSON. |
| Current studio | `src/super8/web/` (app.py 349, jobs, workspace, schemas, launcher, static app.js 1143 lines, index.html, styles.css); tests `tests/test_web_api.py`, `tests/test_web_ui.py`, `tests/test_ui_launcher.py`; `pyproject.toml` `ui` extra and `super8-ui` script | Every operation is a `fetch('/api/...')` to FastAPI running FFmpeg. The layout and controls (stock cards, decade filter, before/after) are reference material for P4; the transport goes away. |
| Toolchain | `node v24.16.0`, npm; Google Chrome.app installed; Playwright browsers cached | Playwright's bundled Chromium lacks the proprietary H.264 codecs, so e2e uses `channel: 'chrome'`. The GitHub ubuntu runners ship Chrome. |
| Remote | `origin git@github.com:jorgepvenegas/super8-cli.git`; `gh` authenticated | A draft PR is possible. |
| Baseline | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` (2026-12-12, `a6dd4d6`) | Clean: 43 files formatted, ruff clean, mypy clean (23 files), 171 passed in 34s. `ffmpeg 9.0.2` on PATH for generating reference frames and fixtures. |

**Assumptions:** These still need verifying, so each one is checked in P1.

- Mediabunny can drive WebCodecs decode, encode and MP4 muxing and allows per-frame processing.
- Chrome's `VideoEncoder` produces H.264 (`avc1`) in Playwright with the `chrome` channel.
- `AudioEncoder` with AAC (`mp4a.40.2`) is available in Chrome and Safari.

**Unknowns:**

- How close FFmpeg's `colorbalance`/`eq`/`vignette` math can be reproduced in GLSL. P2 will settle this.
- How large a file can be exported before memory limits hit. P1 measures it, and P4 streams to disk where possible.
- AAC encoding support in Safari. P3 will check, with a fallback decision recorded.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Browser Render Spike | In-browser decode → WebGL2 Kodachrome grade → H.264 MP4, with presets exported from Python and a Chrome e2e test | none | done | [plan](phases/01-browser-render-spike/plan.md) |
| P2 | Full Super 8 Look in Shaders | All 17 stocks and every video option render in the browser and match CLI reference frames by eye | P1 | done | [plan](phases/02-full-super-8-look-in-shaders/plan.md) |
| P3 | Browser Audio Treatment | Vintage, keep, and silent audio modes work in browser renders, with the vintage band-limited, compressed, hiss-mixed sound | P1 | done | [plan](phases/03-browser-audio-treatment/plan.md) |
| P4 | Private Browser Studio UI | Static studio: local clip, stock/option controls, live before/after preview, export with progress; no media leaves the device | P2,P3 | done | [plan](phases/04-private-browser-studio-ui/plan.md) |
| P5 | Retire Server Studio and Deploy Static App | The FastAPI studio is removed, the CLI is unchanged, a GitHub Pages workflow builds and deploys web/, and the README documents the browser studio | P4 | done | [plan](phases/05-retire-server-studio-and-deploy-static-app/plan.md) |

Status: `planned`, `ready` (approved), `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
Keep later phases `planned` until their plan is written. Write each plan with `add-phase --outline` then `write-plan` just before the phase starts, and stop for approval unless the master records `Mode: yolo`. `Parallel safe: yes` in a phase plan allows intentional work before its dependencies finish.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-12 | The engine is WebCodecs (decode/encode) + WebGL2 fragment shaders, with Mediabunny for demuxing and muxing; no ffmpeg.wasm | Fast GPU/hardware path, live preview, bounded memory, small static bundle; user choice | all |
| C2 | 2026-12-12 | The static browser studio replaces the FastAPI studio, which is removed in P5 | User choice; one studio to maintain | P4, P5 |
| C3 | 2026-12-12 | The parity bar is a by-eye match to CLI reference frames, plus a coarse numeric guard on grade-only frames; grain and wear use a seeded deterministic hash, not FFmpeg's RNG | User choice; bit-exact parity would force ffmpeg.wasm | P2, P3 |
| C4 | 2026-12-12 | Targets are recent Chrome, Edge, and Safari with WebCodecs; other browsers are feature-detected and get a message. Hosting is GitHub Pages | User choice | P4, P5 |
| C5 | 2026-12-12 | The web toolchain is Vite + TypeScript (strict) + Vitest + Playwright (Chrome channel) + Prettier in `web/`, using npm with a committed lockfile. This supersedes the earlier `super8-web-ui` non-goal of no frontend build toolchain | WebCodecs/WebGL code needs types and bundling; a static deploy needs a build | all |
| C6 | 2026-12-12 | Stock data comes from Python only: `scripts/export_web_presets.py` writes `web/src/presets.json` from `super8.models`, and `tests/test_web_presets.py` fails when it's stale | Avoid hand-copied preset numbers drifting | all |
| C7 | 2026-12-12 | Privacy: no runtime third-party requests; all dependencies are bundled; the CSP meta restricts `connect-src 'self'`; a Playwright test asserts no off-origin requests | Makes the privacy promise verifiable | P1, P4, P5 |
| C8 | 2026-12-12 | The preset export also carries engine constants: resolution presets, RenderOptions defaults and ranges, wear scratch/dust tables, splice-flash bands and duration, and the reference short edge and sprocket aspect. They are read from super8.models and super8.filtergraph (the private module constants included) and are never retyped in TS | Extends C6 single source to every number the look depends on without changing src/super8 | P2-P4 |
| C9 | 2026-12-12 | Browser export maps no CRF; the encoder uses Mediabunny QUALITY_HIGH. crf stays a CLI-only option | WebCodecs exposes bitrate/quality, not x264 CRF; D3 does not list crf | P2,P4 |
| C10 | 2026-12-12 | Audio fallback: when AAC (mp4a.40.2) can't be encoded, use Opus in MP4. If no audio codec can be encoded, the export is video-only and the UI says why. No silent failure | Safari AudioEncoder AAC support is unverified (R1, L6); keep export working everywhere WebCodecs video works | P3,P4 |
| C11 | 2026-12-12 | Audio DSP is pure TypeScript on Float32Array: RBJ Butterworth biquads, an af_compand port, and seeded pink noise. OfflineAudioContext is used only for decoding, resampling to 44.1 kHz, and downmixing to mono | WebAudio BiquadFilter Q semantics and DynamicsCompressor differ from FFmpeg; pure DSP is deterministic and unit-testable in Vitest | P3 |
| C12 | 2026-12-13 | The CI check job runs on macos-latest, which has Google Chrome with AAC AudioEncoder, so the D5 AAC assertions run unchanged in CI. The deploy job may stay on ubuntu-latest | User choice 2026-12-13 resolving L23; keeps tests unweakened; repo is public so macOS minutes are free | P5 |
| C13 | 2026-12-13 | GitHub CI is paused. In .github/workflows/web.yml the pull_request and push triggers are commented out, leaving workflow_dispatch only, so nothing runs or deploys automatically. P5 and D9 are verified by actionlint plus the local suites, not by a green PR check. Re-enabling the triggers is follow-up work for a human | User request 2026-12-13: macOS runners queue too long; ignore CI on GitHub for now | P5 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-12 | P1 | P2-P4 | Mediabunny 1.66.7 shape: Input(BlobSource)->VideoSampleSink.samplesAtTimestamps(grid)->toCanvasImageSource->WebGL2->CanvasSource(avc)->Output(Mp4OutputFormat fastStart in-memory, BufferTarget); no per-frame hook needed | note | Recorded for later phase plans | open |
| L2 | 2026-12-12 | P1 | P2 | Decoded YUV is converted to sRGB by the browser on texture upload; no explicit BT.601/709 or range handling yet (R2) | next-phase-amend | P2 adds parity check and colour-matrix correction if contact sheet shows a shift | open |
| L3 | 2026-12-12 | P1 | P2 | Frame selection uses last source frame at/before each output time, not FFmpeg fps nearest rounding; rotation metadata and non-square SAR ignored in GL crop | next-phase-amend | P2 aligns frame selection with FFmpeg fps semantics and handles rotation/SAR in framing | open |
| L4 | 2026-12-12 | P1 | P2 | e2e/ and playwright.config.ts are excluded from tsc because typing them needs @types/node (outside C5 list) | next-phase-amend | Allow @types/node devDependency in P2 and re-include e2e in typecheck | open |
| L5 | 2026-12-12 | P1 | P2 | Grade math is duplicated in the GLSL shader and the TS mirror applyGrade used by unit tests; the mirror can drift from the shader | next-phase-amend | P2 parity test exercises the real shader; keep the TS mirror only if it still earns its place | open |
| L6 | 2026-12-12 | P1 | P3 | Chrome 158 AudioEncoder supports mp4a.40.2 only in a secure context (localhost and https OK); Safari unchecked | note | P3 verifies Safari support and records fallback (R1) | open |
| L7 | 2026-12-12 | P1 | P4 | Production bundle is 544 kB (Vite >500 kB warning); output is buffered in memory via BufferTarget | note | P4 streams output to disk where File System Access is available (R3) and may lazy-load the engine | open |
| L8 | 2026-12-12 | P2 | P2 | P1 colorbalance shader used lightness=(max+min)/2; libavfilter uses max+min (0..2). Fixed in P2; caused first parity miss | plan-defect | Fixed in P2; parity guard now covers it | open |
| L9 | 2026-12-12 | P2 | P4 | Renderer API for preview: staticLook+framingFor once, createLookRenderer(look, framing, source) -> {canvas, draw(frame, frameLook, frameIndex)}; rebuild on stock/resolution/aspect/grain/border change; wear/splice/time are per-frame. Unstyled before-framing is not exposed yet | next-phase-amend | P4 plan uses this API for live preview and adds an unstyled framing path for before/after | open |
| L10 | 2026-12-12 | P2 | P4 | Throughput headless Chrome on dev Mac: 91/89/40 fps at 480p/720p/1080p end to end | note | Live preview can render on demand per scrub without a worker | open |
| L11 | 2026-12-12 | P2 | P3 | renderVideo uses previewWindow and frame grid from framing.ts; audio must be trimmed to the same window and added to the same Output before output.start() | next-phase-amend | P3 plan trims audio to previewWindow and adds the track before start | open |
| L12 | 2026-12-12 | P2 | P4,P5 | Untagged 1280x720 clips decode as BT.709 in Chrome but BT.601 in FFmpeg (~12/255 green diff on Kodachrome); tagged and 640x480 clips match | note | Document in README as a known difference; not a parity-suite case | open |
| L13 | 2026-12-12 | P2 | all | Not modelled by choice: 4:2:0 subsampling, FFmpeg bicubic scaler, non-square pixels in original-mode sizing, stage-wise 8-bit rounding | note | Accepted under C3 by-eye parity; max diff 4.25/255 | open |
| L14 | 2026-12-12 | P3 | P4 | Flicker (0.012/0.008, 6.3/11.1 Hz) and weave (1.7/2.3/0.37/0.53, 0.4/0.5) coefficients are retyped in look.ts/framing.ts, violating C8; the P2 A1 grep did not cover them | plan-defect | P4 exports them from the CLI filter expressions and asserts in the sync test | open |
| L15 | 2026-12-12 | P3 | P4 | Audio API: RenderOptions.audio (default vintage); renderVideo returns {blob, audioNote}; audio fully decoded before output.start() so progress is static during that step; treatAudio returns an AudioBuffer usable for preview playback; vintageChain is synchronous on the main thread | next-phase-amend | P4 shows audioNote, reports an audio-preparing progress state, and may play treatAudio output for preview | open |
| L16 | 2026-12-12 | P3 | P3 | Mono downmix done in TS at 1/sqrt(n) per channel (WebAudio's 0.5 downmix was 2.37 dB under CLI); OfflineAudioContext only resamples | note | Recorded as P3 deviation; narrows C11 | open |
| L17 | 2026-12-12 | P3 | P5 | Playwright WebKit 2388 (Safari 27.2 engine) reports AudioEncoder supports mp4a.40.2 and opus; real Safari not run | note | R1 mitigated; README lists Safari as supported with this caveat | open |
| L18 | 2026-12-12 | P4 | P5 | FastAPI studio leftovers to remove: src/super8/web/ (incl static), tests/test_web_api.py, test_web_ui.py, test_ui_launcher.py, pyproject ui extra and super8-ui script, README studio sections | next-phase-amend | P5 S1 removes them | open |
| L19 | 2026-12-12 | P4 | P5 | README facts: needs WebCodecs VideoDecoder + VideoEncoder(H.264) + WebGL2 OffscreenCanvas; Chrome/Edge tested, Safari via WebKit evidence only; AVI not accepted; CSP connect-src self; streaming save writes moov at end (fastStart false), cancel aborts writable; without picker MP4 built in memory then downloaded; untagged 1280x720 clips differ ~12/255 green from CLI | next-phase-amend | P5 README documents these | open |
| L20 | 2026-12-12 | P4 | P5 | A file chosen before the lazily loaded studio chunks finish is silently ignored | next-phase-amend | P5 queues the first selected/dropped file until the studio module is ready (D6 robustness), with an e2e | open |
| L21 | 2026-12-12 | P4 | P5 | mypy incremental cache reported stale errors for tests/test_ui_launcher.py; --no-incremental is clean | note | Goes away when P5 deletes the file; CI uses a fresh cache | open |
| L22 | 2026-12-12 | P4 | all | Shared mediabunny chunk is 465 kB (35 kB under Vite warning); live preview main-thread with 80 ms debounce; long-GOP sources unmeasured | note | Accepted; revisit only if users report slow scrubbing | open |
| L23 | 2026-12-12 | P5 | P5 | Chrome on the ubuntu CI runner has no AAC AudioEncoder; the studio correctly falls back to Opus (C10), but audio.spec.ts asserts AAC, so 3 specs fail in CI (run 49076801649). H.264 encode works there; 58/61 specs pass | plan-defect | Blocked: user decides how D5 AAC assertions are verified in CI | open |
| L24 | 2026-12-12 | P5 | P5 | actions/upload-artifact rejects ':' in filenames such as web/test-results/fixtures/matrix-tall.mp4-original-on-9:16.mp4, so the failure-artifact upload fails | phase-amend | Exclude web/test-results/fixtures from the artifact path when P5 resumes | open |
| L25 | 2026-12-13 | P5 | P5 | Homebrew ffmpeg lacks drawtext; workflow installs keg-only ffmpeg-full and prepends its bin to GITHUB_PATH. Unconfirmed on a runner because the rerun was cancelled while queued (C13) | note | Confirm on first manual workflow_dispatch run after re-enabling | open |
| L26 | 2026-12-13 | P5 | P5 | With triggers paused, deploy never runs automatically; Pages must be enabled once by a human and the triggers uncommented | note | Documented in README and PR body | open |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`. Statuses: `open`, `applied`, `superseded`, `wontfix`.
`Affects` is `all`, one phase, or a list/range such as `P3–P5`. A `ready`, `in_progress`, or `done` phase must list every affecting row in `Prior discoveries applied`.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|
| R1 | Safari `AudioEncoder` may lack AAC; the fallback (silent or Opus-in-MP4) must be decided | coordinator | P3 | open |
| R2 | FFmpeg's YUV↔RGB conversion and filter math differ from WebGL, so colors may shift; mitigated by the parity contact sheet and numeric guard | coordinator | P2 | open |
| R3 | Large or long clips may exhaust memory if output is buffered; stream to disk via the File System Access API where available | coordinator | P4 | open |
| R4 | Headless H.264 encoding in CI needs Chrome; e2e uses `channel: 'chrome'` | coordinator | P1 | open |

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | addressed | A1, A2, A3, A4, A5, A6 | 4dbd3c1 | [report](phases/01-browser-render-spike/plan.md) |
| P2 | 2026-12-12 | addressed | A1, A2, A3, A4, A5, A6 | 63942b9 | [report](phases/02-full-super-8-look-in-shaders/plan.md) |
| P3 | 2026-12-12 | addressed | A1, A2, A3, A4, A5, A6 | 59bf3f4 | [report](phases/03-browser-audio-treatment/plan.md) |
| P4 | 2026-12-12 | addressed | A1, A2, A3, A4, A5, A6, A7 | 1ebf2ad | [report](phases/04-private-browser-studio-ui/plan.md) |
| P5 | 2026-12-13 | addressed | A1, A2, A3, A4, A5 | fbf14c0 | [report](phases/05-retire-server-studio-and-deploy-static-app/plan.md) |

## 12. Resume brief

- Current phase: none (all phases done)
- Last verdict: P5 addressed
- Next action: End of plan: condense, archive, update draft PR 8
- Open decisions: none
- PR: https://github.com/jorgepvenegas/super8-cli/pull/8
- Last updated: 2026-12-12
