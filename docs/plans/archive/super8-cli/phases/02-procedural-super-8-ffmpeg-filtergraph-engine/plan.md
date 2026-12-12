# Phase P2 — Procedural Super 8 FFmpeg Filtergraph Engine

- Plan ID: `super8-cli`
- Phase: P2
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: cedeecc
- Implementation mode: subagent
- Implemented by: p2-filtergraph-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Implement the pure, deterministic procedural Super 8 FFmpeg filtergraph builder and high-level single-video render pipeline (`src/super8/filtergraph.py` and `src/super8/pipeline.py`). This phase delivers the core visual and audio emulation — 4:3 framing (`crop` or `pillarbox`), 18/24 fps cadence, film stock color grading (`kodachrome`, `ektachrome`, `trix`), highlight halation glow, organic film grain, subtle gate weave, optical vignette, lightweight procedural rounded-gate/sprocket border overlay, and `silent`/`vintage`/`keep` audio handling — verified by unit tests and real end-to-end FFmpeg integration renders.

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D2 | Builds and renders playable 4:3 Super 8 MP4s at 18/24 fps with procedural `kodachrome`, `ektachrome`, and `trix` grading, halation glow, film grain, subtle gate weave, and vignette. | A1, A2, A4 |
| D3 | Implements the procedural rounded-gate/sprocket border toggle (`--border`/`--no-border`) and `silent`/`vintage`/`keep` audio chains, gracefully handling silent source videos without failing. | A2, A3, A4 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Repository contains Python skill scripts under `.agents/`; `pyproject.toml` sets `[tool.ruff] extend-exclude = [".agents", ".pi"]`. | Keep `[tool.ruff] extend-exclude` untouched (P2 does not modify `pyproject.toml`); all new files under `src/super8/` and `tests/` must pass repo-wide `ruff` checks cleanly. |
| L2 | Single-frame border mask keeps CPU renders fast and retires R1; monochrome Tri-X uses luma-only noise and chroma-neutral border RGB. | Applied directly in `src/super8/filtergraph.py` and verified in `tests/test_render_integration.py`. |

## 3. Scope

In scope:
- `src/super8/filtergraph.py` — pure filtergraph and FFmpeg argv builders:
  - 4:3 framing (`crop` / `pillarbox` with `setsar=1`) and target frame rate (`fps`)
  - Subtle mechanical gate weave via slight overscale + time-varying `crop` expression
  - Film stock color/monochrome grading (`eq`, `colorbalance`, `colorchannelmixer` for B&W `trix`), subtle vintage lens softening (`unsharp`), highlight halation glow (`lutrgb` + `gblur` + `blend=all_mode=screen`)
  - Organic temporal film grain (`noise`, omitted when `grain == 0.0`), subtle projector luminance flicker, and `vignette`
  - Optional procedural rounded-gate + left sprocket perforation mask generated as a single cached RGBA frame (`color` + single-frame `geq` + `overlay=0:0:repeatlast=1`) so per-pixel mask math runs only once per render regardless of video length
  - Audio filter chains for `AudioMode.SILENT` (`-an`), `AudioMode.KEEP` (direct AAC encode when audio exists, `-an` otherwise), and `AudioMode.VINTAGE` (mono bandpass `highpass`/`lowpass` + `compand` + subtle pink projector hiss `anoisesrc`/`amix` when audio exists, `-an` otherwise)
  - Full `build_ffmpeg_command(input_path, output_path, options, media_info)` including preview seek/duration (`-ss`, `-t`), H.264/MP4 compatibility flags (`libx264`, `yuv420p`, `+faststart`, `-crf`), and overwrite flags (`-y` / `-n`)
- `src/super8/pipeline.py` — `RenderResult` dataclass and `render_video(input_path, output_path, options, *, dry_run=False)` orchestrating `probe_media`, output-overwrite guard (`FileExistsError` or `Super8Error`), `build_ffmpeg_command`, and `run_ffmpeg`
- `src/super8/__init__.py` — export `build_ffmpeg_command`, `render_video`, and `RenderResult`
- `tests/test_filtergraph.py` — fast unit tests covering every stock preset, aspect mode, border on/off, grain 0 vs >0, audio modes (with and without input audio), preview seek/duration, and overwrite flags
- `tests/test_render_integration.py` — real `ffmpeg` integration tests converting synthetic test videos (color SMPTE/testsrc + sine audio, and silent video) across stocks, fps (18 & 24), border on/off, aspect modes, preview slicing, and all three audio modes, inspecting outputs with `probe_media` and verifying visual differences (e.g., Tri-X monochrome chroma neutrality, border matte pixels vs unbordered frames)

Out of scope:
- CLI argument parsing, `super8` script entry point in `pyproject.toml`, batch directory discovery, console formatting, and `README.md` (Phase P3).
- External `.cube` LUT loading or external video overlay files (non-goal in master).
- Any work discovered during implementation that is not required for P2's acceptance criteria; report it as a discovery instead.

## 4. Entry conditions

- [x] Phase P1 is closed (`done`) and branch is `plan/super8-cli` with clean working tree — verify: `git branch --show-current && git status --short` (verified: on `plan/super8-cli`; only coordinator's uncommitted P2 start status edits present)
- [x] Baseline P1 tests and quality checks pass — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (verified: 9 files formatted, ruff clean, mypy clean, 35 passed)
- [x] Phase plan revalidated against current master version (v5)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready` (verified: approved by `user` on `2026-12-12`, transitioned to `in_progress`)

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Implement pure Super 8 FFmpeg filtergraph and command builder

- Depends on: none
- Files:
  - `src/super8/filtergraph.py` (create) — `build_filter_complex(options, preset, has_audio)` and `build_ffmpeg_command(input_path, output_path, options, media_info)` implementing framing (`crop`/`pillarbox`), `fps`, gate weave, stock color/B&W grade, lens softening, highlight halation (`gblur` + `screen` blend), grain (`noise`, skipped at `grain == 0.0`), subtle flicker, vignette, single-frame procedural rounded-gate + sprocket border overlay when `options.border` is True, audio chains (`silent`/`vintage`/`keep` with graceful silent-input fallback), preview `-ss`/`-t`, and H.264 MP4 output args
  - `tests/test_filtergraph.py` (create) — unit tests verifying deterministic filtergraph structure, stock-specific differences (`kodachrome` vs `ektachrome` vs `trix`), `grain=0.0` omitting `noise`, `border=True/False` toggling the gate/sprocket mask, `aspect` crop vs pillarbox, all `AudioMode` branches with `has_audio=True/False`, preview `-ss`/`-t` placement, and `-y`/`-n` overwrite flags
- Change: Create pure, side-effect-free functions that translate `RenderOptions`, `StockPreset`, and `MediaInfo` into valid FFmpeg `filter_complex` strings and full command argv lists.
- Acceptance:
  - [x] `build_ffmpeg_command` produces deterministic argv lists for all combinations of `FilmStock`, `AspectMode`, `AudioMode`, `border`, `grain`, `preview_seconds`, and `has_audio`
  - [x] Procedural border mask uses single-frame generation (`d=1` / `repeatlast=1`) rather than per-frame `geq` over the video stream
  - [x] Silent inputs never produce broken `[0:a]` filter references in `vintage` or `keep` modes
- Verification: `uv run pytest tests/test_filtergraph.py` — result: 12 passed in 0.03s (later 15 passed in 0.04s after S2 pipeline unit tests)
- Rollback: Remove `src/super8/filtergraph.py` and `tests/test_filtergraph.py`

### S2 — Implement single-video render pipeline orchestration

- Depends on: S1
- Files:
  - `src/super8/errors.py` (modify) — add `OutputExistsError(Super8Error)` for refusing to overwrite an existing output path when `overwrite=False`
  - `src/super8/pipeline.py` (create) — `RenderResult` frozen dataclass (`input_path`, `output_path`, `media_info`, `command`, `dry_run`) and `render_video(input_path, output_path, options, *, dry_run=False)` that validates input via `probe_media`, checks existing output when `not options.overwrite` and `not dry_run` (or always before writing), builds the FFmpeg argv via `build_ffmpeg_command`, skips `run_ffmpeg` when `dry_run=True`, ensures output parent directory exists on real renders, and invokes `run_ffmpeg`
  - `src/super8/__init__.py` (modify) — export `OutputExistsError`, `RenderResult`, `build_ffmpeg_command`, and `render_video`
- Change: Wire `probe_media`, `build_ffmpeg_command`, and `run_ffmpeg` into a clean reusable `render_video` entry point for both integration tests and Phase P3's CLI.
- Acceptance:
  - [x] `render_video(..., dry_run=True)` returns the full command and probed `MediaInfo` without executing `ffmpeg` or creating the output file
  - [x] `render_video(..., overwrite=False)` raises `OutputExistsError` before invoking `ffmpeg` if `output_path` already exists
  - [x] `render_video` executes `ffmpeg` and returns `RenderResult` when `dry_run=False`
- Verification: `uv run pytest tests/test_filtergraph.py -v && uv run mypy src tests` — result: 15 passed in 0.04s; mypy strict clean (0 issues in 9 source files)
- Rollback: Remove `src/super8/pipeline.py` and revert additions to `src/super8/errors.py` and `src/super8/__init__.py`

### S3 — Add end-to-end FFmpeg integration tests across stocks, borders, audio, and preview

- Depends on: S2
- Files:
  - `tests/test_render_integration.py` (create) — real FFmpeg integration tests using short synthetic fixtures generated in `tmp_path` (a 16:9 1280x720 30fps 2-second test video with 440Hz sine audio, plus a 1-second silent test video):
    - Render `kodachrome` default (18 fps, 960x720, `crop`, `border=True`, `vintage` audio) and verify via `probe_media` (width=960, height=720, fps≈18, `has_audio=True`, H.264/AAC, non-zero size)
    - Render `ektachrome` at `24` fps with `pillarbox`, `border=False`, `grain=0.0`, `keep` audio and verify via `probe_media` (fps≈24, `has_audio=True`)
    - Render `trix` with `silent` audio and verify via `probe_media` (`has_audio=False`) and confirm output frames are grayscale (using FFmpeg `signalstats` or frame pixel check)
    - Render silent input video under both `vintage` and `keep` audio modes and verify both succeed cleanly with `has_audio=False`
    - Render with `preview_seconds=0.8` and `preview_start=0.5` and verify output duration is shortened (~0.8s, well below 2.0s)
    - Verify `border=True` vs `border=False` produces dark border pixels at the frame corners and an illuminated sprocket perforation region on the left matte edge (sampling actual decoded pixels via `ffmpeg` raw RGB output)
    - Verify `dry_run=True` does not write output and `overwrite=False` raises `OutputExistsError` on an existing file
- Change: Prove every procedural FFmpeg filter expression actually executes cleanly on real `ffmpeg`, produces playable H.264/AAC MP4 output with expected geometry/cadence/audio/visual properties, and finishes quickly.
- Acceptance:
  - [x] Every real FFmpeg render test succeeds cleanly (exit 0) and completes in a few seconds total
  - [x] Probed output dimensions (`960x720`), frame rates (`18` and `24`), audio presence/absence, monochrome saturation on `trix`, preview duration, and border corner/sprocket pixels are all verified programmatically
- Verification: `uv run pytest tests/test_render_integration.py -v` — result: 8 passed in 6.10s
- Rollback: Remove `tests/test_render_integration.py`

### S4 — Run full Phase P2 quality and test verification

- Depends on: S3
- Files:
  - `src/super8/` (modify if needed for lint/format/type fixes only)
  - `tests/` (modify if needed for lint/format/type fixes only)
- Change: Run all four master code-standards commands (`ruff format --check`, `ruff check`, `mypy`, `pytest`) across the full repository and fix any formatting, lint, or type issues without weakening rules.
- Acceptance:
  - [x] All four master code-standards commands pass with zero errors or warnings
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: 13 files formatted, ruff clean, mypy clean (10 source files), 58 passed in 6.41s
- Rollback: Revert any adjustments made in S4

## 6. Phase acceptance criteria

- [x] A1 — Pure filtergraph builder (`src/super8/filtergraph.py`) constructs deterministic Super 8 FFmpeg filtergraphs and commands covering all stocks (`kodachrome`, `ektachrome`, `trix`), aspect modes (`crop`, `pillarbox`), frame rates, grain, halation, gate weave, vignette, optional single-frame procedural gate/sprocket border, preview slicing, and audio modes — verify: `uv run pytest tests/test_filtergraph.py`
- [x] A2 — End-to-end FFmpeg renders produce valid playable 4:3 H.264 MP4s at requested fps (18 & 24) with verified stock visuals (including grayscale `trix` and `border=True` matte/sprocket pixels) and preview slicing — verify: `uv run pytest tests/test_render_integration.py`
- [x] A3 — Audio modes (`silent`, `vintage`, `keep`) produce verified audio stream presence/absence and handle silent source clips gracefully without FFmpeg stream-mapping errors — verify: `uv run pytest tests/test_render_integration.py`
- [x] A4 — `render_video` supports `dry_run=True` without invoking `ffmpeg`, guards existing output paths via `OutputExistsError` unless `overwrite=True`, and all master standards commands pass cleanly — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| FFmpeg `filter_complex` syntax subtleties (expression quoting, `geq` alpha channel, `blend` pixel format mismatches between `gbrp` and `yuv420p`) | Medium | High | Explicitly normalize pixel formats (`format=gbrp` / `format=rgba` / `format=yuv420p`) at filter boundaries and verify every branch with real `ffmpeg` renders in `tests/test_render_integration.py`. |
| Single-frame procedural border overlay duration mismatch (`overlay` terminating early at 1 frame or hanging indefinitely) | Medium | High | Use `overlay=0:0:shortest=0:repeatlast=1:eof_action=repeat` (or `eof_action=pass` with `repeatlast=1`) and verify output duration matches input duration in `tests/test_render_integration.py`. |
| `anoisesrc` infinite stream causing `amix` to render forever in `vintage` audio mode | Medium | High | Always set `amix=inputs=2:duration=first:dropout_transition=0` (with input audio as stream 0) and assert bounded output duration in `tests/test_render_integration.py`. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: p2-filtergraph-worker
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run: `uv run ruff format --check .` (13 files already formatted), `uv run ruff check .` (All checks passed), `uv run mypy src tests` (Success: no issues found in 10 source files), `uv run pytest tests/test_filtergraph.py tests/test_render_integration.py` (23 passed in 6.10s), `uv run pytest -v` (58 passed in 6.41s)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_filtergraph.py` (15 passed in 0.04s): verified deterministic filtergraphs & argv across all stock/aspect/audio/border/grain/preview/overwrite combinations, single-frame border mask, and silent-input safety. |
| A2 | met | `uv run pytest tests/test_render_integration.py -v` (8 passed in 6.10s): verified real FFmpeg H.264 960x720 renders at 18 & 24 fps across `kodachrome`, `ektachrome`, and `trix` (max RGB channel spread <= 8), `border=True` dark matte corners + bright left sprocket vs `border=False`, and `preview_start=0.5`/`preview_seconds=0.8` slicing. |
| A3 | met | `uv run pytest tests/test_render_integration.py -v`: verified `vintage` and `keep` produce AAC audio on audio inputs, `silent` strips audio (`has_audio=False`), and silent input clips render cleanly without errors under both `vintage` and `keep` (`has_audio=False`). |
| A4 | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (exit 0; 58 passed): verified `render_video(..., dry_run=True)` skips `ffmpeg` and `overwrite=False` raises `OutputExistsError` in both unit (`tests/test_filtergraph.py`) and real-media (`tests/test_render_integration.py`) tests. |
| D2 (master) | met | `uv run pytest tests/test_filtergraph.py tests/test_render_integration.py` (23 passed in 6.10s): renders playable 4:3 Super 8 MP4s at 18/24 fps with `kodachrome`, `ektachrome`, and `trix` grading, halation, grain, gate weave, and vignette. |
| D3 (master) | met | `uv run pytest tests/test_render_integration.py` (8 passed in 6.10s): verified optional procedural rounded-gate/sprocket border toggle and `silent`/`vintage`/`keep` audio modes including graceful silent-input handling. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| L2 | Single-frame border mask (`color=c=black:s=WxH:d=1:r=1,trim=end_frame=1,format=rgba,geq=...` with `overlay=0:0:shortest=0:repeatlast=1:eof_action=repeat`) evaluates `geq` once per render, keeps 2s 960x720 renders under 1s on CPU, and preserves exact main-stream duration on both sub-second (`0.4s`) and multi-second clips; monochrome Tri-X requires luma-only `noise` (`c1s=0:c2s=0`) and chroma-neutral border RGB (`225,225,225`) to stay grayscale. | note | P2, P3 | none |

**Master updates written:** Master version bumped to 6; recorded L2 in Discovery ledger; checked off D2 and D3; closed R1 and R2; recorded P2 commit and closeout history; updated Resume brief for P3.
**Next-phase updates written:** none
**Remaining work and handoff:** Phase P2 complete; ready for coordinator commit recording, P2 closeout, and Phase P3 (CLI, batch processing, preview/dry-run UX, and README).
