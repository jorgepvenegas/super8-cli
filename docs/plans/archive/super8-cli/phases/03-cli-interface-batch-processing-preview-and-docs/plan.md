# Phase P3 — CLI Interface, Batch Processing, Preview, and Docs

- Plan ID: `super8-cli`
- Phase: P3
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: 0245eb0
- Implementation mode: subagent
- Implemented by: p3-cli-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P2
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Deliver the user-facing `super8` command-line interface, batch input discovery and output path resolution, `--preview` and `--dry-run` workflows, actionable error handling with proper exit codes, end-to-end CLI tests, and `README.md` usage documentation. As the final phase, P3 also proves all six master Definition of Done items (`D1`–`D6`).

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Registers the `super8` console script entry point in `pyproject.toml` and verifies format, lint, type-check, and full pytest suite pass cleanly. | A4 |
| D2 | Exposes all film stocks (`kodachrome`, `ektachrome`, `trix`), frame rates (`18`, `24`), aspect, and grain options via CLI flags and verifies end-to-end CLI renders. | A1, A3 |
| D3 | Exposes `--border`/`--no-border` and `--audio` (`vintage`, `silent`, `keep`) via CLI flags and verifies end-to-end CLI renders. | A1, A3 |
| D4 | Implements single-file and batch (multiple files/directory) CLI workflow, presets, overrides, `--preview`, `--dry-run`, and `--list-presets`. | A1, A2, A3 |
| D5 | Implements actionable stderr diagnostics and non-zero exit codes for missing `ffmpeg`/`ffprobe`, missing/unreadable inputs, empty directories, output collisions, and existing outputs unless `--overwrite` is passed. | A2, A3 |
| D6 | Writes `README.md` documenting FFmpeg prerequisites, `uv` usage, film stock presets, CLI flags matching `super8 --help`, and single/batch/preview/dry-run examples. | A4 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Repository contains Python skill scripts under `.agents/`; `pyproject.toml` sets `[tool.ruff] extend-exclude = [".agents", ".pi"]`. | Keep `[tool.ruff] extend-exclude = [".agents", ".pi"]` intact when adding `[project.scripts]` in `pyproject.toml` in S1. |
| L2 | Single-frame border mask keeps 2s 960x720 CPU renders under 1s and retires R1; monochrome Tri-X uses luma-only noise and chroma-neutral border RGB. | Keep CLI defaults aligned with P2 (`border=True` by default with `--no-border`, `kodachrome` default, `18` fps, `vintage` audio) and verify preview/border workflows end-to-end in `tests/test_cli.py`. |

## 3. Scope

In scope:
- `pyproject.toml` (modify) — register `[project.scripts]` entry point `super8 = "super8.cli:main"` (preserving `[tool.ruff] extend-exclude`).
- `src/super8/batch.py` (create) — video extension filtering (`.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`, case-insensitive), `discover_inputs(paths)` (single file, multiple files, non-recursive directory scan, clear error on missing paths or empty directories), and `resolve_output_targets(inputs, output, *, is_batch, preview)` (default `{stem}_super8.mp4`, `{stem}_super8_preview.mp4` for `--preview`, directory output handling, collision detection, and existing-file target validation).
- `src/super8/cli.py` (create) — stdlib `argparse` CLI (`build_parser()`, `main(argv=None) -> int`):
  - Positional `inputs` (`nargs="*"` so `--list-presets` works without inputs; requires >= 1 input otherwise)
  - `-o` / `--output`, `-p` / `--preset` (`kodachrome`, `ektachrome`, `trix`), `--fps`, `--grain`, `--border` / `--no-border` (`BooleanOptionalAction`, default `True`), `--audio` (`vintage`, `silent`, `keep`), `--aspect` (`crop`, `pillarbox`), `--crf`
  - `--preview` (boolean flag rendering a 5-second test clip by default), `--preview-seconds` (`float`, custom preview duration implying `--preview`), and `--preview-start` (`float`, default `0.0`)
  - `--dry-run` (prints formatted FFmpeg commands via `format_command` without executing `ffmpeg`)
  - `-y` / `--overwrite`
  - `--list-presets` and `--version`
  - Clean console progress/summary and actionable stderr error reporting (catching `Super8Error` without raw tracebacks, returning non-zero exit code)
- `src/super8/__main__.py` (create) — enables `python -m super8` delegating to `cli.main()`
- `tests/test_cli.py` (create) — unit + real end-to-end CLI tests covering single file, batch directory + multi-file, presets & overrides, `--preview` / `--preview-start`, `--dry-run`, `--list-presets`, `--help`, and all error cases (missing binary, missing file, empty folder, existing output without/with `--overwrite`, invalid options, batch output collision)
- `README.md` (create) — complete user documentation aligned with `uv run super8 --help`

Out of scope:
- GUI/web UI, external `.cube` LUTs, external overlay assets, recursive directory traversal flags not requested, or filtergraph redesign.
- Any work discovered during implementation that is not required for P3's acceptance criteria; report it as a discovery instead.

## 4. Entry conditions

- [x] Phase P2 is closed (`done`) and branch is `plan/super8-cli` with clean working tree — verify: `git branch --show-current && git status --short` (verified: `plan/super8-cli`, only coordinator `in_progress` edits in `master.md` and P3 `plan.md`)
- [x] Baseline P1+P2 standards and tests pass — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (verified: 14 files formatted, ruff clean, mypy 10 files clean, 58 passed)
- [x] Phase plan revalidated against current master version (v6)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready` (approved by `user` on `2026-12-12`, transitioned to `in_progress`)

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Implement batch input discovery and output target resolution

- Depends on: none
- Files:
  - `src/super8/batch.py` (create) — `SUPPORTED_EXTENSIONS` (`.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`), `RenderTarget` dataclass (`input_path`, `output_path`), `discover_inputs(raw_inputs)` (returns `(inputs, is_batch)`, scans directories non-recursively sorted by name, deduplicates preserving order, raises `InvalidOptionError` on missing paths, unsupported non-file paths, or directories containing no video files), and `resolve_targets(inputs, output, *, is_batch, preview)` (maps single file or batch inputs to output MP4 paths, appends `_super8.mp4` or `_super8_preview.mp4` by default, rejects `--output` pointing to an existing regular file in batch mode, and rejects duplicate resolved output paths)
- Change: Separate file/directory discovery and output path mapping into a pure, easy-to-test module following decision C4.
- Acceptance:
  - [x] Single file, multi-file, and directory inputs resolve cleanly with non-video files ignored in directory scans
  - [x] Empty directories, missing paths, batch-to-existing-file `--output`, and duplicate output filename collisions raise `InvalidOptionError` with clear messages
- Verification: `uv run mypy src/super8/batch.py` — result: `Success: no issues found in 1 source file`
- Rollback: Remove `src/super8/batch.py`

### S2 — Implement `super8` CLI and package entry points

- Depends on: S1
- Files:
  - `src/super8/cli.py` (create) — `build_parser()` and `main(argv=None) -> int` supporting all flags (`inputs`, `-o/--output`, `-p/--preset`, `--fps`, `--grain`, `--border/--no-border`, `--audio`, `--aspect`, `--crf`, `--preview`, `--preview-seconds`, `--preview-start`, `--dry-run`, `-y/--overwrite`, `--list-presets`, `--version`), orchestrating `discover_inputs`, `resolve_targets`, `render_video`, and `format_command`, with clear stdout summaries and clean stderr error reporting (no tracebacks on `Super8Error`)
  - `src/super8/__main__.py` (create) — module runner `raise SystemExit(main())`
  - `pyproject.toml` (modify) — add `[project.scripts]` with `super8 = "super8.cli:main"` (keeping `[tool.ruff] extend-exclude = [".agents", ".pi"]` intact)
- Change: Wire the complete user-facing `super8` CLI on top of `batch.py`, `models.py`, `pipeline.py`, and `ffmpeg.py` and register the console script via `uv sync`.
- Acceptance:
  - [x] `uv sync && uv run super8 --help` and `uv run super8 --list-presets` exit 0 and display all presets and flags accurately
  - [x] `uv run python -m super8 --version` exits 0 and prints the package version
- Verification: `uv sync && uv run super8 --help && uv run super8 --list-presets && uv run python -m super8 --version` — result: exit 0; displayed all flags, 3 presets (`kodachrome`, `ektachrome`, `trix`), and `super8 0.1.0`
- Rollback: Remove `src/super8/cli.py`, `src/super8/__main__.py`, and revert `[project.scripts]` in `pyproject.toml`

### S3 — Add comprehensive CLI unit and end-to-end tests

- Depends on: S2
- Files:
  - `tests/test_cli.py` (create) — tests covering:
    - `--help`, `--version`, and `--list-presets`
    - Single-file end-to-end render on real synthetic video with default preset and with explicit overrides (`--preset trix --fps 24 --grain 0 --no-border --audio silent --aspect pillarbox`)
    - Batch folder conversion (multiple synthetic clips + non-video file ignored) both with `-o OUT_DIR` and default in-place `_super8.mp4` naming
    - `--preview` (default 5s, including `super8 --preview input.mp4` ordering) and explicit `--preview-seconds 0.8 --preview-start 0.4` verifying `_super8_preview.mp4` default naming and shortened output duration
    - `--dry-run` verifying printed shell-escaped FFmpeg command and confirming `ffmpeg` is not invoked and no output file is created
    - Error handling & non-zero exit codes for: missing `ffmpeg`/`ffprobe` (mocked), missing input file, empty directory, existing output file without `--overwrite` vs succeeding with `--overwrite`, invalid option values (`--fps 0`, `--grain 3.0`), batch `--output` pointing to an existing regular file, and output filename collisions across batch directories
- Change: Verify every CLI workflow, flag combination, and failure path programmatically.
- Acceptance:
  - [x] All tests in `tests/test_cli.py` pass cleanly with real FFmpeg end-to-end checks and deterministic error assertions
- Verification: `uv run pytest tests/test_cli.py -v` — result: `18 passed in 4.95s`
- Rollback: Remove `tests/test_cli.py`

### S4 — Write README documentation and run final full verification sweep

- Depends on: S3
- Files:
  - `README.md` (create) — concise, accurate user guide covering overview, prerequisites (`ffmpeg`/`ffprobe`), installation & running with `uv`, film stock presets (`kodachrome`, `ektachrome`, `trix`), complete CLI options reference matching `uv run super8 --help`, and practical single-file, override, `--preview`, `--dry-run`, and batch folder examples
  - `src/super8/` (modify if needed for lint/format/type fixes only)
  - `tests/` (modify if needed for lint/format/type fixes only)
- Change: Document the finished CLI accurately and execute every master standards and DoD verification command across the whole repository.
- Acceptance:
  - [x] `README.md` exists, is non-empty, and every documented flag/preset matches `uv run super8 --help` and `uv run super8 --list-presets`
  - [x] Full standards and test suite pass with exit code 0
- Verification: `test -s README.md && uv run super8 --help && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: exit 0; 19 files formatted, ruff clean, mypy 14 source files clean, `76 passed in 11.18s`
- Rollback: Remove `README.md` and revert any S4 adjustments

## 6. Phase acceptance criteria

- [x] A1 — `super8` CLI supports single-file rendering with all presets (`kodachrome`, `ektachrome`, `trix`), overrides (`--fps`, `--grain`, `--border`/`--no-border`, `--audio`, `--aspect`, `--crf`), `--preview`, and `--dry-run` — verify: `uv run pytest tests/test_cli.py -v && uv run super8 --help`
- [x] A2 — Batch processing handles multiple files and directories (ignoring non-video files, resolving `-o` directory or default `_super8.mp4`/`_super8_preview.mp4` paths) and reports actionable errors with non-zero exit codes for missing binaries, missing inputs, empty folders, output collisions, invalid options, and existing outputs unless `--overwrite` — verify: `uv run pytest tests/test_cli.py -v`
- [x] A3 — End-to-end CLI tests verify real FFmpeg renders for single-file, batch, preview slicing, and preset/audio/border overrides — verify: `uv run pytest tests/test_cli.py tests/test_render_integration.py`
- [x] A4 — `README.md` accurately documents prerequisites, `uv` usage, presets, flags, and examples, and all master standards commands (`ruff format --check`, `ruff check`, `mypy`, `pytest`) pass cleanly — verify: `test -s README.md && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| `argparse` `--preview` with optional value (`nargs="?"`) greedily consumes a following positional filename (e.g. `super8 --preview input.mp4`) | Medium | High | Use `--preview` as a boolean flag (default 5.0s) paired with `--preview-seconds SECONDS` (implies preview) and `--preview-start SECONDS`, and test `super8 --preview input.mp4` ordering explicitly in `tests/test_cli.py`. |
| `uv run super8` after modifying `pyproject.toml` requires re-syncing entry points | Low | Low | Run `uv sync` explicitly in S2 verification before testing `uv run super8 --help`. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: p3-cli-worker
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run: `test -s README.md && uv run super8 --help > /dev/null && uv run super8 --list-presets && uv run python -m super8 --version && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (exit 0; 19 files formatted, ruff clean, mypy 14 source files clean, 76 passed in 11.18s)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run super8 --help`, `uv run super8 --list-presets`, `uv run python -m super8 --version` exit 0; `tests/test_cli.py` (18 passed) verifies single-file defaults, overrides (`--preset`, `--fps`, `--grain`, `--border`/`--no-border`, `--audio`, `--aspect`, `--crf`), `--preview`/`--preview-seconds`/`--preview-start`, and `--dry-run`. |
| A2 | met | `tests/test_cli.py` verifies directory & multi-file batch renders (`-o` dir and in-place `_super8.mp4`/`_super8_preview.mp4`), non-video & nested-dir filtering, and exit code 1 with actionable stderr (no tracebacks) for missing `ffmpeg`/`ffprobe`, missing/corrupt input, empty dir, existing output without/with `--overwrite`, invalid options, batch-to-file `-o`, and filename collisions. |
| A3 | met | Real FFmpeg end-to-end tests pass across `tests/test_cli.py` (18 passed) and `tests/test_render_integration.py` (8 passed), verifying H.264 960x720 outputs, 18/24 fps, Tri-X grayscale/silent, border/no-border, batch folders, and shortened preview durations via `probe_media`. |
| A4 | met | `test -s README.md` exits 0 with documented prerequisites, `uv` setup, presets, CLI flags matching `super8 --help`, and examples; `uv run ruff format --check .` (19 files formatted), `uv run ruff check .` (clean), `uv run mypy src tests` (14 files clean), and `uv run pytest` (76 passed). |
| D1 (master) | met | `pyproject.toml` packages `super8` with `[project.scripts]` (`super8 = "super8.cli:main"`) and zero runtime dependencies; `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` all pass (76 passed). |
| D2 (master) | met | `tests/test_filtergraph.py` (15 passed), `tests/test_render_integration.py` (8 passed), and `tests/test_cli.py` (18 passed) verify 4:3 960x720 18/24 fps renders with `kodachrome`, `ektachrome`, and `trix` grading, halation, grain, gate weave, and vignette. |
| D3 (master) | met | `tests/test_render_integration.py` and `tests/test_cli.py` verify `--border`/`--no-border` pixel geometry (dark matte corners + illuminated left sprocket) and `vintage`, `silent` (no audio stream), and `keep` audio modes including graceful handling of silent sources. |
| D4 (master) | met | `uv run super8 --help` exits 0 and `tests/test_cli.py` (18 passed) verifies single-file, multi-file, and directory batch processing, presets, overrides (`--fps`, `--grain`, `--border`/`--no-border`, `--audio`, `--aspect`, `--crf`), `--preview`/`--preview-seconds`/`--preview-start`, `--dry-run`, and `--list-presets`. |
| D5 (master) | met | `tests/test_cli.py` verifies actionable stderr errors and exit code 1 (no tracebacks) for missing `ffmpeg`/`ffprobe`, missing/unreadable inputs, empty directories, existing output paths unless `--overwrite` is passed, invalid options, and batch output collisions. |
| D6 (master) | met | `test -s README.md` exits 0; `README.md` documents FFmpeg prerequisites, `uv` usage, all 3 presets matching `super8 --list-presets`, all CLI flags matching `super8 --help`, and single/override/preview/dry-run/batch examples. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|

**Master updates written:** Checked off D4, D5, and D6 (all D1–D6 complete); recorded P3 commit and closeout history; marked master status `complete`; updated Resume brief.
**Next-phase updates written:** none
**Remaining work and handoff:** None; all P3 acceptance criteria and master DoD items (D1–D6) are met and committed on `plan/super8-cli`. Ready for coordinator commit recording and final closeout.
