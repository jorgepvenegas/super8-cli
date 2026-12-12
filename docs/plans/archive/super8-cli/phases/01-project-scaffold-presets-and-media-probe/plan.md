# Phase P1 — Project Scaffold, Presets, and Media Probe

- Plan ID: `super8-cli`
- Phase: P1
- Plan version: 1
- Validated against master version: 5
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: f59a206
- Implementation mode: subagent
- Implemented by: p1-scaffold-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: none
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Establish the `uv`-managed Python project scaffold (`super8`), core typed domain models and film stock presets (`kodachrome`, `ektachrome`, `trix`), `ffprobe` media metadata inspection, and the `ffmpeg` command execution wrapper. This creates the clean, tested foundation that Phase P2's procedural Super 8 filtergraph engine and Phase P3's CLI build upon.

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Creates `pyproject.toml`, `.python-version`, `.gitignore`, `src/super8/` package layout, and configures `ruff`, `mypy`, and `pytest` via `uv`. | A1 |
| D2 | Defines `FilmStock`, `StockPreset` definitions (`kodachrome`, `ektachrome`, `trix`), `AudioMode`, `AspectMode`, and validated `RenderOptions` consumed by P2's filtergraph builder. | A2 |
| D3 | Defines `MediaInfo` (`has_audio`, dimensions, fps, duration) via `ffprobe` so P2 can handle silent inputs and audio modes cleanly. | A3 |
| D5 | Implements explicit typed exceptions (`FFmpegNotFoundError`, `MediaProbeError`, `FFmpegExecutionError`) and binary discovery for `ffmpeg`/`ffprobe`. | A3, A4 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Repository contains Python skill scripts under `.agents/`; `pyproject.toml` sets `[tool.ruff] extend-exclude = [".agents", ".pi"]`. | Applied in S1 `pyproject.toml` so repo-wide `ruff` commands stay scoped to project code. |

Write `None` with a one-line reason when no ledger row affects this phase.

## 3. Scope

In scope:
- `pyproject.toml` (project metadata, `super8` entry-point placeholder wiring, `ruff`, `mypy`, `pytest` config, zero runtime deps), `.python-version` (`3.13`), `.gitignore`, and `uv.lock`.
- `src/super8/__init__.py` and `src/super8/errors.py` (typed exception hierarchy).
- `src/super8/models.py` (`FilmStock`, `AudioMode`, `AspectMode`, `StockPreset`, `RenderOptions`, `MediaInfo`, preset registry for `kodachrome`, `ektachrome`, `trix`, and option validation).
- `src/super8/ffmpeg.py` (`find_binary`, `probe_media` using `ffprobe -v error -print_format json -show_format -show_streams`, `format_command` via `shlex.join`, and `run_ffmpeg`).
- Comprehensive unit and lightweight real-`ffprobe` tests in `tests/test_models.py` and `tests/test_ffmpeg.py`.

Out of scope:
- Super 8 FFmpeg filtergraph construction and video/audio rendering (Phase P2).
- CLI argument parsing, batch directory scanning, `--preview`, `--dry-run`, and `README.md` (Phase P3).
- Any work discovered during implementation that is not required for P1's acceptance criteria; report it as a discovery instead.

## 4. Entry conditions

- [x] Git branch is `plan/super8-cli` with clean working tree — verify: `git branch --show-current && git status --short`
- [x] `uv`, `ffmpeg`, and `ffprobe` are available on `PATH` — verify: `which uv ffmpeg ffprobe`
- [x] Phase plan revalidated against current master version (v4)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Initialize uv project scaffold and quality tooling

- Depends on: none
- Files:
  - `.python-version` (create) — pin Python `3.13` for `uv`
  - `.gitignore` (create) — ignore Python caches, `.venv/`, build artifacts, `.DS_Store`, `.pi/`
  - `pyproject.toml` (create) — `hatchling` or `setuptools` src-layout package `super8`, `requires-python = ">=3.11"`, zero runtime dependencies, dev dependencies (`pytest`, `ruff`, `mypy`), strict `mypy` and `ruff` configuration
  - `uv.lock` (create) — generated via `uv sync`
  - `src/super8/__init__.py` (create) — package version (`__version__`) and public exports
  - `src/super8/errors.py` (create) — `Super8Error`, `FFmpegNotFoundError`, `MediaProbeError`, `FFmpegExecutionError`, `InvalidOptionError`
- Change: Create the `uv`-managed Python project structure and error hierarchy with strict typing and lint/format tooling configured.
- Acceptance:
  - [x] `uv sync` succeeds and creates a working environment with `pytest`, `ruff`, and `mypy`
  - [x] `uv run python -c "import super8; print(super8.__version__)"` exits 0
- Verification: `uv sync && uv run python -c "import super8; print(super8.__version__)"` — expected: exits 0 and prints a version string
  - Result (2026-12-12): passed — created `.venv` with Python 3.13.2, installed `super8`, `pytest`, `ruff`, `mypy`, and printed `0.1.0`.
- Rollback: Remove `.python-version`, `.gitignore`, `pyproject.toml`, `uv.lock`, and `src/super8/`

### S2 — Implement FilmStock presets and RenderOptions models

- Depends on: S1
- Files:
  - `src/super8/models.py` (create) — `FilmStock` (`kodachrome`, `ektachrome`, `trix`), `AudioMode` (`vintage`, `silent`, `keep`), `AspectMode` (`crop`, `pillarbox`), `StockPreset` (color/grain/halation/contrast/saturation/vignette/weave parameters), `STOCK_PRESETS` registry, `get_preset()`, `RenderOptions` (with validation for `fps`, `grain` range `0.0..2.0`, `height`/`width` even positive ints, `preview_seconds`, `preview_start`), and `MediaInfo` dataclass
  - `src/super8/__init__.py` (modify) — export core models and `get_preset`
  - `tests/test_models.py` (create) — unit tests for preset lookup, defaults (C2, C3), and invalid option rejection (`InvalidOptionError`)
- Change: Define immutable dataclasses and enums capturing all Super 8 stock presets and user render options, validating invalid values up front with clear messages.
- Acceptance:
  - [x] `kodachrome`, `ektachrome`, and `trix` presets resolve via `get_preset` with distinct visual tuning parameters (including monochrome flag on `trix`)
  - [x] Invalid `fps` (e.g. `<= 0`), out-of-range `grain`, negative `preview_start`, or non-positive `preview_seconds` raise `InvalidOptionError`
  - [x] Default `RenderOptions` matches master decision C3 (`kodachrome`, `18` fps, `crop`, `vintage` audio, `border=True`, `960x720`)
- Verification: `uv run pytest tests/test_models.py` — expected: all tests pass
  - Result (2026-12-12): passed — 25 passed in 0.03s.
- Rollback: Remove `src/super8/models.py`, `tests/test_models.py`, and revert exports in `src/super8/__init__.py`

### S3 — Implement ffprobe inspection and ffmpeg runner wrapper

- Depends on: S2
- Files:
  - `src/super8/ffmpeg.py` (create) — `find_binary(name)`, `probe_media(path)` parsing `ffprobe` JSON into `MediaInfo` (width, height, fps parsed safely from `avg_frame_rate`/`r_frame_rate`, duration, `has_audio`, codec names), `format_command(args)` returning a copy-pasteable shell string, and `run_ffmpeg(args)` executing `ffmpeg` and raising `FFmpegExecutionError` with stderr context on non-zero exit
  - `tests/test_ffmpeg.py` (create) — unit tests for binary-missing errors, JSON parsing edge cases (silent video, fractional fps like `30000/1001`, malformed JSON, missing video stream, command formatting), plus one lightweight integration test generating a 0.5s synthetic clip with `ffmpeg` in `tmp_path` and probing it with `probe_media`
- Change: Build a reliable, well-typed subprocess layer around `ffprobe` and `ffmpeg` so downstream phases never parse raw probe output or hand-roll error handling.
- Acceptance:
  - [x] `find_binary` raises `FFmpegNotFoundError` with install guidance when a binary is missing
  - [x] `probe_media` accurately extracts dimensions, fractional fps, duration, and `has_audio=True/False` on real synthetic clips and raises `MediaProbeError` on missing or non-video files
  - [x] `run_ffmpeg` raises `FFmpegExecutionError` capturing exit code and stderr on failure, and `format_command` properly shell-quotes arguments containing spaces/special characters
- Verification: `uv run pytest tests/test_ffmpeg.py` — expected: all tests pass
  - Result (2026-12-12): passed — 10 passed in 0.34s (including real `ffmpeg`/`ffprobe` synthetic clips with and without audio).
- Rollback: Remove `src/super8/ffmpeg.py` and `tests/test_ffmpeg.py`

### S4 — Run full Phase P1 quality and test verification

- Depends on: S3
- Files:
  - `src/super8/` (modify if needed for lint/format/type fixes only)
  - `tests/` (modify if needed for lint/format/type fixes only)
- Change: Run all master code-standards commands (`ruff format --check`, `ruff check`, `mypy`, `pytest`) and resolve any formatting, lint, or type issues without weakening rules.
- Acceptance:
  - [x] All four master code-standards commands pass with zero errors or warnings
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — expected: exit code 0 across all commands
  - Result (2026-12-12): passed — `ruff format --check` (8 files), `ruff check` (0 errors), `mypy src tests` (0 issues in 6 files), `pytest` (35 passed in 0.31s).
- Rollback: Revert any adjustments made in S4

## 6. Phase acceptance criteria

- [x] A1 — `uv` project scaffold (`pyproject.toml`, `.python-version`, `.gitignore`, `uv.lock`, `src/super8/`) installs cleanly and passes `ruff format --check`, `ruff check`, `mypy`, and `pytest` — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`
- [x] A2 — Film stock presets (`kodachrome`, `ektachrome`, `trix`) and `RenderOptions` defaults/validation match master decisions C2–C3 and reject invalid options with `InvalidOptionError` — verify: `uv run pytest tests/test_models.py`
- [x] A3 — `probe_media` parses real `ffprobe` output (with and without audio, fractional fps) into `MediaInfo` and raises `MediaProbeError` / `FFmpegNotFoundError` on failure — verify: `uv run pytest tests/test_ffmpeg.py`
- [x] A4 — `run_ffmpeg` and `format_command` execute/format commands cleanly and surface `FFmpegExecutionError` with stderr on failure — verify: `uv run pytest tests/test_ffmpeg.py`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| `ffprobe` `avg_frame_rate` can be `"0/0"` on some variable-frame-rate or synthetic streams | Medium | Medium | Fall back to `r_frame_rate` when `avg_frame_rate` is `0/0` or missing; cover in `tests/test_ffmpeg.py`. |
| `pyproject.toml` `[project.scripts]` pointing to a not-yet-created CLI module could fail entry-point checks | Low | Low | Omit `[project.scripts]` until P3 (or provide a stub only in P3); keep P1 scoped strictly to library modules. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: p1-scaffold-worker (c9fde25a-b38b-4086-a50a-17c676f40ba6)
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run: `uv sync && uv run python -c "import super8; print(super8.__version__)"`, `uv run pytest tests/test_models.py`, `uv run pytest tests/test_ffmpeg.py`, `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv sync` succeeded (Python 3.13.2); `uv run ruff format --check .` (8 files formatted), `uv run ruff check .` (0 errors), `uv run mypy src tests` (0 issues in 6 files), `uv run pytest` (35 passed in 0.31s). |
| A2 | met | `uv run pytest tests/test_models.py` — 25 passed; covers `kodachrome`/`ektachrome`/`trix` presets, C2–C3 defaults, boundary values, and `InvalidOptionError` rejection. |
| A3 | met | `uv run pytest tests/test_ffmpeg.py` — 10 passed; covers `find_binary`, fractional fps (`30000/1001`), `0/0` `avg_frame_rate` fallback to `r_frame_rate`, malformed JSON, missing video stream, missing/non-video files, and real synthetic clips with/without audio. |
| A4 | met | `uv run pytest tests/test_ffmpeg.py` — 10 passed; covers `format_command` shell quoting and `run_ffmpeg` execution + `FFmpegExecutionError` capturing exit code and stderr. |
| D1 (master) | met | `uv`-managed `super8` package (`pyproject.toml`, `.python-version`, `.gitignore`, `uv.lock`, `src/super8/`) with all four master standards commands passing cleanly. |
| D2 (master) | met | P1 contribution met: film stock presets (`kodachrome`, `ektachrome`, `trix`) and validated `RenderOptions` implemented in `src/super8/models.py` (`uv run pytest tests/test_models.py` — 25 passed); filtergraph rendering follows in P2. |
| D3 (master) | met | P1 contribution met: `MediaInfo` (`has_audio`, dimensions, fps, duration, codecs) implemented in `src/super8/ffmpeg.py` (`uv run pytest tests/test_ffmpeg.py` — 10 passed); audio/border rendering follows in P2. |
| D5 (master) | met | P1 contribution met: typed exceptions (`FFmpegNotFoundError`, `MediaProbeError`, `FFmpegExecutionError`, `InvalidOptionError`) and binary discovery implemented (`uv run pytest tests/test_ffmpeg.py` — 10 passed); CLI exit-code handling follows in P3. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| L1 | Repository contains Python skill scripts under `.agents/`; `[tool.ruff]` sets `extend-exclude = [".agents", ".pi"]` so repo-wide `ruff format --check .` and `ruff check .` stay scoped to project code. | note | all | Recorded in closeout for coordinator ledger |

**Master updates written:** Master version bumped to 5; recorded L1 in Discovery ledger; checked off D1; recorded commit and closeout history; updated Resume brief for P2.
**Next-phase updates written:** none
**Remaining work and handoff:** Phase P1 is complete and ready for coordinator closeout; Phase P2 can now build the procedural Super 8 FFmpeg filtergraph engine on top of `super8.models` and `super8.ffmpeg`.
