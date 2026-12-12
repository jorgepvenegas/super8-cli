# Phase P3 — CLI Flags, End-to-End Integration Tests, and Docs

- Plan ID: `super8-look-refinement`
- Phase: P3
- Plan version: 1
- Validated against master version: 7
- Status: in_progress
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: pending
- Implementation mode: subagent
- Implemented by: p3-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P2
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Expose `--resolution`, `--wear`, and `--splice-flash` in the `super8` CLI with full argument validation and `RenderOptions` wiring, add end-to-end CLI integration tests covering all new flags, and update `README.md` CLI documentation and examples to match `super8 --help`.

## 2. Scope

In scope:
- Add `--resolution {480p,720p,1080p}` (default `720p`), `--wear FLOAT` (`0.0..1.0`, default `0.0`), and `--splice-flash {none,start,end,both}` (default `none`) to `src/super8/cli.py`, wiring them into `RenderOptions` and updating `--aspect` help text
- Add unit and end-to-end FFmpeg CLI tests for `--resolution`, `--wear`, `--splice-flash`, invalid values, and `--dry-run` inspection in `tests/test_cli.py`
- Update `README.md` intro, CLI usage examples, and CLI Options table to document `--resolution`, `--wear`, and `--splice-flash` matching `uv run super8 --help`

Out of scope:
- Local Web Studio (`super8-ui`) backend schemas, CLI command builder, static UI, and web README section updates (P4)
- Changes to `src/super8/models.py` or `src/super8/filtergraph.py` (already completed and verified in P1 and P2)
- Any out-of-scope refactors or dependency additions

## 3. Phase acceptance criteria

- [x] A1 — `super8 --help` exposes `--resolution {480p,720p,1080p}` (default `720p`), `--wear` (`0.0..1.0`, default `0.0`), and `--splice-flash {none,start,end,both}` (default `none`), and `_build_options` maps them cleanly into `RenderOptions` with validation errors exiting non-zero cleanly — verify: `uv run super8 --help && uv run pytest tests/test_cli.py`
- [x] A2 — End-to-end CLI tests render real MP4 outputs for `--resolution` (`480p`, `1080p`, and `original` aspect), `--wear`, and `--splice-flash` (`start`/`end`/`both`) and verify probed output dimensions, video/audio codecs, and `--dry-run` filtergraph behavior — verify: `uv run pytest tests/test_cli.py tests/test_render_integration.py`
- [x] A3 — `README.md` CLI options table and examples accurately document `--resolution`, `--wear`, and `--splice-flash` matching `uv run super8 --help` — verify: `uv run super8 --help` compared against `README.md`
- [x] A4 — Repository standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, full `pytest`) pass with zero errors and core `super8` CLI remains strictly stdlib-only — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| CLI help text drifts from `README.md` options table | Low | Low | Compare `uv run super8 --help` output directly against the `README.md` CLI Options table in S3 before closeout. |
| Invalid `--resolution` or `--splice-flash` exits with argparse code `2` vs `InvalidOptionError` code `1` | Low | Low | Test both argparse `choices` rejections (`SystemExit` code 2) and `RenderOptions` range rejections (`--wear -0.1`, `--wear 1.5` returning exit code `1` with `super8: error:`). |

## 5. Entry conditions

- [x] P1 (`f293328`) and P2 (`40148d2`) are closed (`done`) and branch `plan/super8-look-refinement` is clean with 153 tests passing — verify: `git status --short && uv run pytest -q` (passed: clean branch, 153 passed in 24.10s)
- [x] Phase plan revalidated against current master version (v7)
- [x] User approved this phase plan (yolo authorization recorded in master) — verify: `Approved by` is set and status is `in_progress` (transitioned from `ready` by coordinator)

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Wire `--resolution`, `--wear`, and `--splice-flash` into `src/super8/cli.py`

- Depends on: none
- Files:
  - `src/super8/cli.py` (modify) — import `Resolution`, `SpliceFlashMode`, `dimensions_for_resolution`; add `--resolution`, `--wear`, `--splice-flash` arguments in `build_parser`; update `--aspect` help text; pass resolved `width`, `height`, `wear`, and `splice_flash` in `_build_options`
- Change:
  - Add `--resolution` with `choices=[res.value for res in Resolution]`, `default=Resolution.R720P.value`, and clear help explaining 4:3 dimensions (`640x480`, `960x720`, `1440x1080`) and `--aspect original` short-edge cap.
  - Add `--wear` with `type=float`, `default=0.0`, and help `"Procedural film wear (sparse dust specks and vertical scratches) intensity from 0.0 to 1.0 (default: %(default)s)."`
  - Add `--splice-flash` with `choices=[mode.value for mode in SpliceFlashMode]`, `default=SpliceFlashMode.NONE.value`, and help `"Optional overexposure light-leak flash at clip boundaries: none, start, end, or both (default: %(default)s)."`
  - Update `--aspect` help text so `original` references the selected `--resolution` short-edge cap rather than fixed 720p.
  - In `_build_options`, compute `width, height = dimensions_for_resolution(args.resolution)` and pass `width=width, height=height, wear=args.wear, splice_flash=SpliceFlashMode(args.splice_flash)` into `RenderOptions`.
- Acceptance:
  - [x] `uv run super8 --help` displays `--resolution`, `--wear`, and `--splice-flash` with expected choices and defaults
  - [x] Existing CLI invocations without the new flags preserve identical default `RenderOptions` (`960x720`, `wear=0.0`, `splice_flash=none`)
- Verification: `uv run super8 --help && uv run pytest tests/test_cli.py` — result: passed (`--resolution`, `--wear`, `--splice-flash` printed with expected choices/defaults; 19 passed in 5.06s)
- Rollback: `git checkout -- src/super8/cli.py`

### S2 — Add CLI unit and end-to-end FFmpeg tests in `tests/test_cli.py`

- Depends on: S1
- Files:
  - `tests/test_cli.py` (modify) — extend help check, invalid option tests, dry-run tests, and end-to-end render tests for `--resolution`, `--wear`, and `--splice-flash`
- Change:
  - Extend `test_help_and_version_and_list_presets` to assert `--resolution`, `--wear`, and `--splice-flash` appear in `--help`.
  - Extend `test_invalid_option_values_exit_nonzero` with out-of-range `--wear` (`-0.1`, `1.5`), and verify invalid `--resolution` / `--splice-flash` choices are rejected cleanly by argparse (`SystemExit` with non-zero code).
  - Add end-to-end CLI tests verifying:
    - `--resolution 480p` renders `640x480`, `--resolution 1080p` renders `1440x1080`, and `--resolution 480p --aspect original` preserves aspect ratio capped cleanly.
    - `--wear 0.6 --splice-flash both` renders a valid H.264 + AAC MP4 cleanly end-to-end, and `--dry-run` includes `drawbox=` wear/flash filters when enabled and omits them when defaults (`--wear 0`, `--splice-flash none`) are used.
- Acceptance:
  - [x] All new CLI tests pass with real FFmpeg execution and fail if flag wiring breaks
  - [x] `uv run pytest tests/test_cli.py tests/test_render_integration.py` passes cleanly
- Verification: `uv run pytest tests/test_cli.py tests/test_render_integration.py` — result: passed (40 passed in 21.48s; 27 CLI tests + 13 render integration tests)
- Rollback: `git checkout -- tests/test_cli.py`

### S3 — Update `README.md` CLI documentation and run full standards verification

- Depends on: S1, S2
- Files:
  - `README.md` (modify) — document `--resolution`, `--wear`, and `--splice-flash` in the CLI Options table, update `--aspect` description, and add a concise usage example showcasing 1080p master output with procedural wear and splice flashes
- Change:
  - Update the CLI intro/examples and **CLI Options** table in `README.md` so every CLI flag, choice list, and default matches `uv run super8 --help` verbatim.
  - Leave the `Local Web UI (super8-ui)` section for P4 (which wires those controls into `super8-ui`).
  - Run full verification suite (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`).
- Acceptance:
  - [x] `README.md` CLI Options table lists `--resolution`, `--wear`, and `--splice-flash` with accurate choices and defaults matching `uv run super8 --help`
  - [x] `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passes cleanly
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: passed (37 files formatted, ruff clean, mypy clean across 23 files, 161 passed in 27.89s)
- Rollback: `git checkout -- README.md`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D5 | Exposes `--resolution`, `--wear`, and `--splice-flash` in `super8` CLI with full validation, end-to-end FFmpeg CLI tests, and updated `README.md` matching `super8 --help`. | A1, A2, A3 |
| D7 | Verifies repository format, lint, strict mypy, and full test suite pass cleanly after P3 changes. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| None | No prior discovery ledger entries affect P3 (`L1` affects P1; `L2` affects P2). | Proceeding directly with P3 CLI wiring, tests, and documentation using the P1/P2 model and filtergraph interfaces. |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 10. Deviations and working notes

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p3-worker
- Result: Wired `--resolution`, `--wear`, and `--splice-flash` into the `super8` CLI with full argument validation, end-to-end FFmpeg CLI tests, and updated `README.md` documentation matching `super8 --help`.
- Proof: `uv run super8 --help` prints all three new flags matching `README.md`, and `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (161 passed in 27.89s, including 27 CLI tests and 13 render integration tests).
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run:
  - S1: `uv run super8 --help && uv run pytest tests/test_cli.py` -> exit 0 (19 passed in 5.06s)
  - S2: `uv run pytest tests/test_cli.py tests/test_render_integration.py` -> exit 0 (40 passed in 21.48s)
  - S3 / Phase: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` -> exit 0 (37 files formatted, ruff clean, mypy clean across 23 files, 161 passed in 27.89s)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run super8 --help` prints `--resolution {480p,720p,1080p}` (default `720p`), `--wear` (default `0.0`), and `--splice-flash {none,start,end,both}` (default `none`); `tests/test_cli.py` verifies `_build_options` mapping, out-of-range `--wear` exit code `1`, and invalid `--resolution`/`--splice-flash` choices exiting with argparse code `2`. |
| A2 | met | `uv run pytest tests/test_cli.py tests/test_render_integration.py` passed (40/40), verifying real MP4 renders for `--resolution 480p` (`640x480`), `1080p` (`1440x1080`), `--resolution 480p --aspect original` (`854x480`), `--wear 0.6 --splice-flash both` (H.264 + AAC), `--splice-flash start`/`end`, and `--dry-run` `drawbox=` presence/omission. |
| A3 | met | `README.md` intro, 1080p wear+splice-flash usage example, `--aspect original` example, and CLI Options table match `uv run super8 --help` flag names, choices, defaults, and descriptions; `Local Web UI (super8-ui)` left untouched for P4. |
| A4 | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` exited 0 (37 files formatted, ruff clean, mypy clean in 23 files, 161 passed); `src/super8/cli.py` imports only stdlib and internal `super8` modules. |
| D5 (master) | met | Core `super8` CLI exposes `--resolution`, `--wear`, and `--splice-flash` with full validation, end-to-end FFmpeg CLI tests, and updated `README.md` matching `super8 --help` (A1–A3). |
| D7 (master) | met | Format, lint, strict mypy, and full 161-test suite pass cleanly after P3 changes (A4). |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|

**Master updates written:** pending (coordinator records commit and closes P3)
**Next-phase updates written:** none
**Remaining work and handoff:** Phase P4 (`Local Web Studio Integration`) remains to expose `resolution`, `wear`, and `splice_flash` in `super8-ui` backend schemas, presets, CLI command builder, static UI, tests, and web README section.
