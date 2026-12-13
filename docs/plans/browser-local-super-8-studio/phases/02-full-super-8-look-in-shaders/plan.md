# Phase P2 — Full Super 8 Look in Shaders

- Plan ID: `browser-local-super-8-studio`
- Phase: P2
- Plan version: 1
- Validated against master version: 21
- Status: done
- Approved by: Jorge Venegas (yolo)
- Approved at: 2026-12-12
- Commit: 1b30ea4
- Implementation mode: subagent
- Implemented by: p2-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Complete the Super 8 look in the browser. Every stock and every CLI video option (resolution, aspect, fps, grain, softness, halation, flicker, weave, vignette, border, wear, splice flash, preview start and length) renders through WebGL2. A parity harness shows each stock matching the `super8` CLI by eye on a contact sheet, with a numeric guard on deterministic frames.

## 2. Scope

In scope:
- Exporting the engine constants per C8, and typing them in TS.
- Pure TS framing and timing: output dimensions, aspect transforms, rotation and pixel aspect, FFmpeg `fps`-style frame selection (L3), preview window, and weave offsets.
- Pure TS per-frame look parameters: flicker, grain amplitude, vignette, halation, softness, wear boxes, splice-flash bands, and border/sprocket geometry.
- A multi-pass WebGL2 renderer covering every stage of `build_filter_complex`, with YUV-to-RGB/colour-range correction if parity shows a shift (L2).
- Extending `renderVideo` to the full option set, plus minimal option controls on the spike page so e2e can drive them.
- An e2e render matrix and a CLI-vs-browser parity harness with a contact sheet and numeric guard.
- Typing `e2e/` with `@types/node` (L4), and resolving the duplicated grade mirror (L5).

Out of scope:
- Audio (P3).
- Studio layout, live preview, file streaming, and code splitting (P4).
- CRF (C9).
- Changes to `src/super8/`.

## 3. Phase acceptance criteria

- [x] A1 — `presets.json` carries the C8 engine constants, and the sync test covers them. The TS code uses no retyped copies of those numbers — verify: `uv run --no-sync pytest tests/test_web_presets.py && grep -nE "0\\.31|1\\.37|0xFFF4DC|1\\.14" web/src/engine/*.ts` → no matches outside generated JSON
- [x] A2 — Unit tests cover framing and look math against values derived from the Python implementation: output dimensions for crop, pillarbox, and original at 16:9, 9:16, and 4:3 across 480p, 720p, and 1080p; frame selection for 30→18 and 24→18 fps; the preview window; weave offsets at t=0 and t=1; border geometry for 960×720 and 1280×720; active wear boxes at a given t; and splice-flash brightness at its head and tail — verify: `cd web && npm test`
- [x] A3 — Chrome e2e renders every one of the 17 stocks (0.5 s, 480p) and an option matrix to valid H.264 with the expected `ffprobe` dimensions, fps, and duration. The matrix covers 480p, 720p, and 1080p crop; pillarbox; original on 16:9 and 9:16 sources; 24 fps; and preview start 0.5 s with length 1.0 s. Wear, splice flash, and border visibly change pixels (border corners are dark, a start splice brightens the first frame, wear differs from no wear) — verify: `cd web && npx playwright test render`
- [x] A4 — `npm run parity` renders a synthetic colour clip through the CLI and the browser for every stock, with matching options, and writes `web/parity-out/contact-sheet.png` (columns: source, CLI, browser; one row per stock). With grain 0 and wear 0, the per-channel mean absolute difference at t=0.5 s is ≤ 10/255 for every stock, and the max is logged — verify: `cd web && npm run parity` + coordinator views the contact sheet
- [x] A5 — `e2e/` and `playwright.config.ts` are type-checked, and the shader is the only implementation of the grade math, or any TS mirror is exercised against the real shader output — verify: `cd web && npm run typecheck && grep -n '"e2e' tsconfig.json`
- [x] A6 — All master standards pass, and `src/super8/` is unchanged — verify: Python standards commands + `cd web && npm run check && npx playwright test` + `git diff --stat main -- src/super8 | wc -l` → `0`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| FFmpeg `eq`, `vignette`, `unsharp`, and `noise` formulas are approximated wrongly, so parity fails | medium | high | Port from the libavfilter sources (`vf_eq.c`, `vf_vignette.c`, `vf_unsharp.c`, `vf_noise.c`). Diagnose with per-stage CLI renders. If 10/255 is unreachable after a faithful port, stop and report the best value with evidence. Don't loosen the tolerance. |
| Colour-matrix and range mismatch (BT.601 vs BT.709, limited vs full) shifts every stock (L2) | medium | high | Parity on the neutral and colour fixture first. Convert explicitly from the decoded frame's `colorSpace` if needed. |
| `eq` in FFmpeg operates on YUV (luma/chroma) while the grade runs in RGB (`gbrp`) | high | medium | Keep the stage order and colour domain of `build_filter_complex`: grade and halation in RGB, then `eq`, grain, flicker, and vignette in YUV, done in-shader via a matrix. |
| A 1080p multi-pass is slow | low | medium | Run the halation blur at reduced resolution if throughput drops below real time at 1080p. Log fps in e2e. |
| CLI parity renders make the e2e suite slow | medium | low | Use 1 s clips at 480p. Parity runs in its own script, separate from the default `npx playwright test` (via `grepInvert` or a project). |

## 5. Entry conditions

- [ ] P1 is `done`, and the branch is clean and pushed — verify: `git status --short && git log origin/plan/browser-local-super-8-studio -1`
- [ ] `uv run --no-sync super8 --version` works (for parity) — verify: command
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Export engine constants (C8)

- Depends on: none
- Files:
  - `scripts/export_web_presets.py` (modify) — add an `engine` section: `Resolution` presets (name → width/height), `RenderOptions` defaults and validated ranges (fps, grain, wear, preview), `AspectMode`/`SpliceFlashMode` values, `_SCRATCH_TRACKS`, `_DUST_SPECS`, splice colour/mono bands, `_SPLICE_FLASH_DURATION`, `_REFERENCE_SHORT_EDGE`, `_SPROCKET_ASPECT_RATIO`.
  - `web/src/presets.json` (modify) — regenerated.
  - `tests/test_web_presets.py` (modify) — assert that the engine section matches the Python constants.
  - `web/src/engine/presets.ts` (modify) — types and accessors for the engine section.
- Change: one source for every look number.
- Acceptance:
  - [x] Sync test passes, and changing a table value in Python makes `--check` fail.
- Verification: `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py`
- Rollback: revert the four files.

### S2 — Framing and timing math

- Depends on: S1
- Files:
  - `web/src/engine/framing.ts` (create) — mirrors `resolve_output_dimensions`, `_build_aspect_filters`, and `_build_framing_filters`. Provides: output size; a source→target texture transform for crop/pillarbox/original, with weave overscale margin; weave x/y offset at t (same sine expressions); rotation (Mediabunny track rotation) and pixel-aspect handling; an output frame grid using FFmpeg `fps` filter rounding (nearest, L3); and the preview start/length window.
  - `web/src/engine/framing.test.ts` (create) — the A2 framing and timing cases.
- Change: frame geometry and timing match the CLI.
- Acceptance:
  - [x] A2 framing cases pass.
- Verification: `cd web && npm test`
- Rollback: delete the files.

### S3 — Per-frame look parameters

- Depends on: S1
- Files:
  - `web/src/engine/look.ts` (create) — pure functions mirroring the filtergraph builders:
    - spatial scale;
    - unsharp kernel and amount;
    - halation threshold, gain, and sigma;
    - eq uniforms;
    - grain luma and chroma amplitude from `noise` strength;
    - flicker brightness(t);
    - vignette angle;
    - wear boxes active at t, including the `timestamp_offset` semantics for previews;
    - splice-flash brightness and active bands at t (head and tail, colour or mono);
    - border gate/sprocket geometry and feathers, as in `_build_border_mask_chain`.
  - `web/src/engine/look.test.ts` (create) — the A2 look cases.
  - `web/src/engine/grade.ts` (modify) — fold into `look.ts` or keep only the uniform mapping. Remove `applyGrade` unless A5's real-shader check exercises it (L5).
  - `web/src/engine/grade.test.ts` (modify or delete) — follows the `grade.ts` change. The every-stock-uniform check moves to `look.test.ts` if `grade.ts` is removed.
- Change: all time- and geometry-dependent parameters live in testable code. Shaders only receive uniforms.
- Acceptance:
  - [x] A2 look cases pass, and no constant is retyped.
- Verification: `cd web && npm test`
- Rollback: revert the files.

### S4 — Multi-pass WebGL2 look renderer

- Depends on: S2, S3
- Files:
  - `web/src/engine/gl.ts` (modify) — replace the single grade pass with the full stage order of `build_filter_complex`:
    1. framing sample with weave and softness (unsharp);
    2. mixer and colorbalance (RGB);
    3. halation: threshold LUT → separable Gaussian (two passes) → screen blend at strength;
    4. eq in the luma/chroma domain;
    5. grain: seeded hash of pixel and frame index, luma plus reduced chroma, mono for monochrome stocks;
    6. flicker;
    7. vignette;
    8. wear boxes (uniform arrays);
    9. splice flash (brightness plus band fills);
    10. border mask composite (analytic rounded rect and sprocket, matching the geq mask).

    Apply the colour-space correction found in parity (L2). Export `createLookRenderer`.
- Change: the browser renders the complete look.
- Acceptance:
  - [x] Shaders compile, and the render e2e passes.
- Verification: `cd web && npm run typecheck && npx playwright test render`
- Rollback: `git checkout` the file.

### S5 — Full render options and spike controls

- Depends on: S4
- Files:
  - `web/src/engine/render.ts` (modify) — `RenderOptions` gains `resolution`, `aspect`, `fps`, `grain`, `border`, `wear`, `spliceFlash`, `previewStart`, and `previewSeconds`, with defaults and range validation from the exported engine constants. It uses the framing grid and per-frame look parameters.
  - `web/src/main.ts` (modify) — minimal labelled controls for each option, so e2e can set them. P4 replaces this page.
  - `web/index.html` (modify) — markup for the controls.
- Change: every CLI video option is reachable in the browser.
- Acceptance:
  - [x] Invalid values are rejected with a message, and defaults match the CLI.
- Verification: `cd web && npm run typecheck && npm test`
- Rollback: revert the files.

### S6 — E2E matrix, parity harness, and e2e typing

- Depends on: S5
- Files:
  - `web/package.json` / `web/package-lock.json` (modify) — add `@types/node` (L4, the only new dependency) and a `parity` script.
  - `web/tsconfig.json` (modify) — include `e2e/` and `playwright.config.ts`.
  - `web/playwright.config.ts` (modify) — keep parity out of the default run (project or `grepInvert`), and run it via `npm run parity`.
  - `web/e2e/global-setup.ts` (modify) — add fixtures:
    - a colour-chart clip (gradients, primaries, skin-like tones), 640×480;
    - 16:9 (1280×720) and 9:16 (720×1280) clips;
    - a 24 fps clip.
  - `web/e2e/probe.ts` (modify) — helpers for a raw RGB frame at t, per-channel mean absolute difference, and corner/region means.
  - `web/e2e/render.spec.ts` (modify) — the A3 matrix.
  - `web/e2e/parity.spec.ts` (create) — for each stock:
    - run `uv run --no-sync super8 $FIXTURE -p $STOCK --grain 0 --audio silent --resolution 480p --preview-seconds 1 -o $CLI_OUT -y`;
    - render the same options in the browser;
    - compare the frames at 0.5 s and assert ≤ 10/255;
    - render again with grain at its default for the contact sheet.

    Then build `parity-out/contact-sheet.png` with ffmpeg `hstack`/`vstack` and a stock label per row, and log the max difference.
- Change: automated evidence for A3–A5.
- Acceptance:
  - [x] All specs pass, and the contact sheet exists.
- Verification: `cd web && npm run typecheck && npx playwright test && npm run parity`
- Rollback: revert the files.

### S7 — Final standards pass

- Depends on: S6
- Files: none new. Fix only the files from S1–S6.
- Change: run every master standards command.
- Acceptance:
  - [x] All pass, and `src/super8/` is unchanged.
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests scripts && uv run --no-sync pytest && cd web && npm run check && npx playwright test && npm run parity`
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D7 | Engine constants exported and sync-tested | A1 |
| D3 | All stocks and options render with correct metadata | A2, A3 |
| D4 | Contact sheet and numeric parity guard | A4 |
| D9 | Typed e2e; `npm run check` stays green | A5 |
| D8 | Python standards green, CLI untouched | A6 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Mediabunny pipeline shape | S5 keeps the `VideoSampleSink` → GL → `CanvasSource` path; no new I/O design |
| L2 | YUV→sRGB on upload, no explicit matrix or range handling | S4 applies a colour-space correction if S6 parity shows a shift; risk row added |
| L3 | Frame selection at-or-before; rotation and SAR ignored | S2 implements FFmpeg `fps` rounding plus rotation and pixel-aspect handling; A2 tests 30→18 and 24→18 |
| L4 | e2e excluded from tsc for lack of `@types/node` | S6 adds `@types/node` and includes e2e in tsc; A5 |
| L5 | Grade math duplicated in GLSL and the TS mirror | S3 removes `applyGrade` unless it is checked against real shader output; A5 |
| L8 | P1 colorbalance lightness defect | Found and fixed during this phase; parity guard covers it |
| L13 | Unmodelled FFmpeg details (4:2:0, bicubic, rounding) | Found during this phase; accepted under C3 with max diff 4.25/255 |
| L22 | Mediabunny chunk 465 kB; main-thread preview; long-GOP unmeasured (recorded at P4 close) | Not applicable to this phase; accepted note |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency beyond `@types/node`
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests scripts`, `uv run --no-sync pytest`, `cd web && npm run check`, `cd web && npx playwright test`, `cd web && npm run parity`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-12 S1: the engine section also carries `halation_luts` and `mono_mixers`, parsed from the strings `_build_halation_lut` and `_build_rgb_grade_filter` return, because the default LUT (170/200/230) and the monochrome mixer weights are literals inside those functions and must not be retyped in TS (C8). `ranges` (grain 0-2, wear 0-1) are written in the exporter because Python only enforces them inside `RenderOptions.__post_init__`; `test_engine_ranges_are_the_bounds_render_options_accepts` pins them to the real validation.
- 2026-12-12 S1: `@types/node` 24.19.5 added as the one new devDependency (L4), pinned like the other dev dependencies.
- 2026-12-12 S3: filtergraph formula literals (flicker amplitudes and frequencies, wear and gate fractions, eq/splice factors) are mirrored in `look.ts`/`framing.ts` as formulas, not data tables; the unit tests compare them against values read from the Python builders. Only tables and constants listed in C8 are exported.
- 2026-12-12 S3: `frameLook` uses one clock `t` (time within the rendered clip) for flicker, weave, wear and splice. The CLI's `timestamp_offset` (single-frame preview quirk: flicker and weave keep t=0, wear and splice use t+offset) is supported by `wearBoxes`/`spliceFlashAt` through an optional argument but is not wired into `frameLook`; a live preview at video time T should pass T as `t`, which is what a full render does at that instant.
- 2026-12-12 S2: source geometry for framing and `original`-mode sizing uses Mediabunny's display size (pixel-aspect and rotation applied). The CLI sizes `original` from ffprobe's coded size and ignores SAR there, so non-square-pixel sources can differ in output size; square-pixel sources (the tested ones) are identical.
- 2026-12-12 S4: colour domain. grade and halation run in RGB, then eq, grain, flicker, vignette, drawbox and the border overlay run on BT.601 limited-range YCbCr code values inside one shader pass, mirroring the CLI's gbrp to yuv420p switch. Chroma is not actually subsampled: the unsharp chroma blur samples every second pixel and chroma noise is hashed per 2x2 block to approximate the half-size planes.
- 2026-12-12 S4: the halation Gaussian runs at half size (sigma halved) with a threshold pass that averages four lutrgb-clipped full-size pixels; the source texture uses mipmaps so downscaling is not aliased.
- 2026-12-12 S4: P1's shader used `(max+min)/2` as the colorbalance lightness; libavfilter's `vf_colorbalance.c` uses `max+min` (0 to 2), verified with ffmpeg on a gray ramp (rm has no effect at gray 128, rh adds 0.7 x). Fixed; this was the cause of the first parity failures (blue channel up to 10.1 on crossprocess).
- 2026-12-12 S5: added `web/src/engine/render.test.ts` (not in the step's file list) so the acceptance (defaults match the CLI, invalid values rejected with a message) is tested.
- 2026-12-12 S5: `RenderOptions` replaces `width`/`height` with `resolution` (CLI preset names); `main.ts` drops its fixed 960x720 output.
- 2026-12-12 S6: `web/e2e/global-setup.ts` also regenerates `gray.mp4`: P1's `drawbox=x='t*200'` never moved (in drawbox `t` is thickness), so the box now moves via `overlay`. The mean stays neutral gray.
- 2026-12-12 S6: `npm run parity` is `PARITY=1 playwright test parity` (POSIX env syntax); `playwright.config.ts` ignores `parity.spec.ts` unless `PARITY` is set. Contact-sheet labels use ffmpeg `drawtext` with the fontconfig default font.
- 2026-12-12 S6: parity fixtures are tagged BT.709 limited. For an untagged 1280x720 clip, Chrome decodes as BT.709 while FFmpeg (and so the CLI) assumes BT.601, giving a 11.9/255 green difference on Kodachrome (measured once, not part of the suite); untagged 640x480 clips match (see discoveries).
- Step verification: S1 `uv run --no-sync python scripts/export_web_presets.py --check && uv run --no-sync pytest tests/test_web_presets.py` -> exit 0, 9 passed. S2 `cd web && npm test` -> framing tests pass (19 cases incl. 36 dimension rows, 30->18 and 24->18 selection from ffmpeg). S3 `cd web && npm test` -> 86 passed total, grep for retyped constants -> no matches. S4 `cd web && npm run typecheck && npx playwright test render` -> shaders compile, all render specs pass. S5 `cd web && npm run typecheck && npm test` -> pass; invalid options throw (`validateRenderOptions`). S6 `cd web && npm run typecheck && npx playwright test && npm run parity` -> 33 passed, 19 parity passed, max 4.25/255. S7 all standards commands -> pass (below).

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p2-worker
- Result: The browser renders the complete Super 8 look for all 17 stocks and every CLI video option (resolution, aspect crop/pillarbox/original, fps, grain, border, wear, splice flash, preview start/length, display rotation) through a seven-pass WebGL2 renderer, and matches the CLI on a colour chart to within 4.25/255 mean absolute difference per channel (tolerance 10/255).
- Proof: `cd web && npm run parity` renders the chart through the CLI and the browser for every stock, logs `max per-channel mean absolute difference: 4.25 / 255` (grade-only and with border, grain 0, wear 0, t=0.5 s), and writes `web/parity-out/contact-sheet.png` and `report.json`; `npx playwright test` passes 33 specs including all 17 stocks and the option matrix with ffprobe-checked dimensions, fps and duration.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5, S6, S7
- Verification run: `uv run --no-sync ruff format --check .` (clean), `ruff check .` (clean), `mypy src tests scripts` (clean, 25 files), `pytest` (180 passed), `cd web && npm run check` (format, tsc strict incl. e2e, 99 Vitest tests, build: pass), `cd web && npx playwright test` (33 passed), `cd web && npm run parity` (19 passed, max 4.25/255), `git diff --stat main -- src/super8 | wc -l` = 0, A1 grep -> no matches.

Parity, per-channel mean absolute difference (0-255) at t=0.5 s, grain 0, wear 0, 480p, 640x480 chart, worst channel per stock (grade-only / with border): nitrate 2.10 / 1.90, technicolor 3.90 / 3.53, plusx 4.07 / 3.57, anscochrome 4.00 / 3.42, trix 3.23 / 2.84, fujichrome 3.73 / 3.42, doublex 3.39 / 2.98, kodachrome 3.31 / 3.07, ektachrome160 3.75 / 3.37, agfachrome 4.25 / 3.66, eastman5247 3.41 / 3.14, velvia 3.28 / 2.94, crossprocess 3.24 / 2.93, ektachrome 3.75 / 3.21, vision3_200t 3.27 / 3.03, vision3_50d 2.93 / 2.60, vision3_500t 3.15 / 2.81. A display-rotated clip (aspect original) gives 3.26.

By eye (contact sheet, columns source / CLI / browser, 17 rows): the browser column reads as the same film stock as the CLI column in every row. Sepia nitrate, the monochrome stocks (plusx, trix, doublex), and the warm and cool casts (kodachrome amber, technicolor and velvia saturated reds and greens, ektachrome and vision3 teal shadows, crossprocess acid greens and yellows) agree in hue, contrast and vignette falloff. The gate border, rounded corners and the sprocket hole land in the same place. Differences are subtle: the browser is a touch crisper and slightly more saturated in the brightest patches (white and cyan patches on technicolor, velvia, vision3), and its grain is a seeded hash rather than FFmpeg's noise table, so the texture is similar in strength but not identical. Weave offsets are the same, so the chart edges line up. Nothing looks wrong in any stock.

Throughput (headless Chrome 158 on this Mac, 2 s 1280x720 source, 36 output frames, page load, decode, encode and mux included): 480p 91 fps, 720p 89 fps, 1080p 40 fps (all above real time at 18 fps). The 1080p halation Gaussian runs at half size, so no extra reduction was needed.

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_web_presets.py` -> 9 passed (engine constants, ranges pinned to `RenderOptions` validation, a changed table makes `--check` return 1); `grep -nE "0\.31|1\.37|0xFFF4DC|1\.14" web/src/engine/*.ts` -> no matches |
| A2 | met | `cd web && npm test` -> 99 passed: 36 output-size rows from `resolve_output_dimensions`, 30->18 and 24->18 frame selection read from ffmpeg `fps`, preview window, weave offsets at t=0 and t=1 from ffmpeg `crop`, border geometry for 960x720 and 1280x720 (and two more sizes) from the CLI's geq expressions, wear boxes, splice-flash brightness and bands at head and tail |
| A3 | met | `cd web && npx playwright test render` -> all 17 stocks (0.5 s, 480p) and the matrix (480p/720p/1080p crop, pillarbox, original on 16:9 and 9:16, 24 fps, preview start 0.5 length 1.0, display rotation) pass ffprobe h264, dimensions, fps, duration; border corners < 20 vs > dark+40 without border, start splice raises the first frame by > 80 and fades by 0.8 s, wear changes the scratch lane by > 1.5 |
| A4 | met | `cd web && npm run parity` -> max 4.25/255 over 17 stocks x (grade-only, with border); contact sheet at `web/parity-out/contact-sheet.png` viewed (see above) |
| A5 | met | `cd web && npm run typecheck` passes with `"e2e"` and `playwright.config.ts` in `tsconfig.json` `include`; `applyGrade` and `grade.ts` removed, the shader is the only grade implementation and the parity run exercises it against the CLI |
| A6 | met | all standards commands pass (see Verification run); `git diff --stat main -- src/super8 | wc -l` -> 0 |
| D3 (master) | met | P2 contribution: all 17 stocks and every video option render with expected dimensions, fps and duration (`npx playwright test render`); audio options remain for P3 (full item open) |
| D4 (master) | met | `npm run parity` numeric check passes at 4.25/255 and the contact sheet was reviewed by eye |
| D7 (master) | met | P2 contribution: C8 engine constants exported and sync-tested (`tests/test_web_presets.py`) |
| D8 (master) | met | P2 contribution: Python standards green (180 passed), `src/super8` untouched; FastAPI removal in P5 (full item open) |
| D9 (master) | met | P2 contribution: `npm run check` green with typed e2e; workflow and README in P5 (full item open) |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P2-d1 | `vf_colorbalance.c` weights use lightness `l = max + min` (0 to 2); P1's shader halved it, which made shadow/midtone offsets far too strong (blue up to 10.1/255 on crossprocess). Fixed in the new grade pass | note | P3, P4 | none; resolved in this phase |
| P2-d2 | Renderer API for P4: `staticLook(preset, options, w, h)` once, `framingFor(...)` once, `createLookRenderer(look, framing, source)` returns `{ canvas, draw(frame, frameLook, frameIndex) }`; per frame call `frameLook(look, preset, options, clipDuration, t)`. For a live preview of video time T pass `t = T` and the full clip duration (the CLI's preview-frame `timestamp_offset` quirk is not mirrored). `draw` takes any `TexImageSource` (VideoFrame, canvas, ImageBitmap); `canvas` is an `OffscreenCanvas` that P4 can `drawImage` to a visible canvas. Rebuild the renderer when stock, resolution, aspect, grain or border change; wear, splice flash and time are per-frame only. A before/after view needs the unstyled framing, which the renderer does not expose yet | next-phase-amend | P4 | none written; coordinator to fold into the P4 plan |
| P2-d3 | Throughput is 91 / 89 / 40 fps at 480p / 720p / 1080p, so live preview (a few frames per second) has ample headroom; the whole renderer is 7 draw calls per frame at output size plus half-size halation | note | P4 | none |
| P2-d4 | `renderVideo` computes the clip window with `previewWindow` (start, duration) and the frame grid with `outputFrameCount`/`sourceTimeForSlot`; P3 should cut audio to the same `[firstTimestamp + start, + duration)` window and can reuse the Output built in `renderVideo` (add an audio track before `output.start()`) | next-phase-amend | P3 | none written; coordinator to fold into the P3 plan |
| P2-d5 | Colour tagging: a source tagged BT.709 or any untagged SD clip matches the CLI; an untagged HD clip is decoded as BT.709 by Chrome but as BT.601 by FFmpeg, so the CLI and the browser differ by about 12/255 in green on Kodachrome (measured once). The browser result follows what players show; the Chrome encoder tags its output BT.709 limited | note | P4 | none |
| P2-d6 | Not modelled, by choice: real 4:2:0 chroma subsampling (approximated by stride-2 chroma blur and 2x2-block chroma noise), FFmpeg's bicubic scaler (bilinear plus mipmaps), non-square pixels in `original`-mode sizing, and exact 8-bit rounding between stages. None moves the parity above 4.25/255 | note | P4 | none |
| P2-d7 | The bundle grew to 564 kB (Vite warns above 500 kB); the engine is not code-split | note | P4, P5 | none; L7 still open |

**Master updates written:** none (coordinator owns master.md)
**Next-phase updates written:** none; P2-d2 and P2-d4 are for the coordinator to fold into the P4 and P3 plans
**Remaining work and handoff:** P3 adds audio to `renderVideo`'s Output using the same preview window; P4 builds the studio UI on `createLookRenderer` (see P2-d2) and streams output to disk. Open for the coordinator: whether L2/L3/L4/L5 can be marked applied (colour handling verified by parity, fps selection and rotation done, `@types/node` and typed e2e done, grade mirror removed).
