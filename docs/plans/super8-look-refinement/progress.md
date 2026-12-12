# Super 8 Look Refinement — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-12 · master v7 · complete · 4/4 phases done

## What this is

Give `super8` CLI and `super8-ui` local studio users authentic, configurable Super 8 film refinement—ergonomic output resolution presets (`480p`, `720p`, `1080p`) with resolution-invariant optical scaling, calibrated stock/halation/gate-sprocket proportions, opt-in procedural film wear (sparse dust specks and intermittent vertical emulsion scratches with zero overhead when off), and opt-in start/end splice flash transitions—100% procedural via FFmpeg with zero external assets and a strictly zero-dependency core CLI.

## Where it stands

- **Done — P1 Resolution Presets, Spatial Scaling, and Visual Calibration**: Added `480p`/`720p`/`1080p` resolution presets, resolution-invariant spatial filter scaling (`min(width, height) / 720.0`), and calibrated stock curves, halation LUTs, and…
- **Done — P2 Procedural Film Wear and Splice Flash Transitions**: Added opt-in procedural film wear (`wear: 0.0..1.0`) and head/tail splice flash transitions (`SpliceFlashMode`) with zero filtergraph overhead when disabled, full Tri-X monochrome…
- **Done — P3 CLI Flags, End-to-End Integration Tests, and Docs**: Wired `--resolution`, `--wear`, and `--splice-flash` into the `super8` CLI with full argument validation, end-to-end FFmpeg CLI tests, and updated `README.md` documentation…
- **Done — P4 Local Web Studio Integration**: Local Web Studio (`super8-ui`) now exposes `resolution`, `wear`, and `splice_flash` across FastAPI schemas, `/api/presets`, reproducible CLI/FFmpeg builders, static darkroom…

## Needs you

- Condense per-phase history (`--plans keep`), archive completed plan files, and update draft PR #6 title and body.

## Proof

- All 7 definition-of-done items are checked.
- P4 proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (`38 files already formatted`, ruff clean, mypy clean across 23 files, `162 passed, 1 warning in 28.51s`), along with all targeted DoD commands `D1..D7`.

## Decisions worth knowing

- **C1** Add `Resolution` StrEnum (`480p`, `720p`, `1080p`) mapping to `(640, 480)`, `(960, 720)`, `(1440, 1080)` while keeping `RenderOptions.width` / `RenderOptions.height` (default `960x720`) as canonical dimensions and…
- **C2** Scale spatial filter parameters (`halation_radius`, `weave_amplitude`, `unsharp` matrix size, and P2 scratch thickness) proportionally by `spatial_scale = min(target_w, target_h) / 720.0` relative to the 720p baseline.
- **C3** Expose procedural wear as a single opt-in `wear: float = 0.0` (`0.0..1.0`, CLI `--wear`) controlling sparse dust specks and intermittent vertical emulsion scratches together, emitting zero extra filter nodes when `wear…
- **C4** Expose splice flashes as `SpliceFlashMode` StrEnum (`none`, `start`, `end`, `both`, default `none`, CLI `--splice-flash`) rendering warm white/amber light-leak overexposure on color stocks and neutral white on `trix`…
- **C5** Expose `resolution`, `wear`, and `splice_flash` in `super8-ui` (`RenderSettingsModel`, `/api/presets`, `build_cli_command`, and static HTML/JS controls) while keeping core `super8` CLI strictly zero-dependency.

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-resolution-presets-spatial-scaling-and-visual-calibration/plan.md)
- [P2 phase plan](phases/02-procedural-film-wear-and-splice-flash-transitions/plan.md)
- [P3 phase plan](phases/03-cli-flags-end-to-end-integration-tests-and-docs/plan.md)
- [P4 phase plan](phases/04-local-web-studio-integration/plan.md)
