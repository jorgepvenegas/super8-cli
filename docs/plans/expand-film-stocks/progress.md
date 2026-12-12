# Expand Film Stock Presets Across Decades — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-12 · master v6 · active · 1/3 phases done

## What this is

Expand `super8` CLI and `super8-ui` local studio from 3 film stocks to a curated catalog of 17 historically grounded film stock presets spanning every decade from the 1920s through the 2010s—combining early cinema/8mm eras with iconic Super 8 cartridge stocks—backed by richer procedural FFmpeg filtergraph tuning (tinted monochrome, per-stock halation LUTs, optical softness, and flicker intensity), decade-grouped CLI listings, and decade filter pills with data-driven swatches in the Web Studio UI, while keeping `kodachrome`, `ektachrome`, and `trix` backward-compatible and visually unchanged and preserving a strictly zero-dependency core CLI.

## Where it stands

- **Done — P1 Decade-Spanning Film Stock Models and Filtergraph Engine**: Added the 1920s–2010s `FilmDecade` taxonomy and 17 calibrated film stock presets with extended procedural FFmpeg filtergraph support (tinted monochrome, custom halation LUTs…
- **Now — P2 CLI Decade Grouping and Documentation**: Update the `super8` CLI so `super8 --list-presets` displays all 17 film stocks grouped chronologically by decade (`1920s`–`2010s`) with clean alignment and the `[default]` marker…
- **Planned — P3 Web Studio Decade Filter UI and Swatch Metadata**: Expose decade and data-driven swatch metadata in GET /api/presets and add decade filter pills plus compact stock cards in super8-ui with API/UI/launcher tests.

## Needs you

- Request user approval for P2 (`docs/plans/expand-film-stocks/phases/02-cli-decade-grouping-and-documentation/plan.md`).

## Proof

- Definition of done: 2/5 checked. Pending: D3, D4, D5.
- P1 proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (41 files formatted, ruff clean, mypy clean across 23 files, 169 tests passed in 31.15s) and `PYTHONPATH=src uv run python -S` imported `super8`, `super8.models`, and `super8.filtergraph` with stdlib only.

## Decisions worth knowing

- **C1** Define `FilmDecade(StrEnum)` covering 10 consecutive decades (`1920s`–`2010s`) and expand `FilmStock(StrEnum)` to 17 presets: `nitrate` (1920s), `technicolor` (1930s), `plusx` (1940s), `anscochrome` (1950s), `trix` /…
- **C2** Extend `StockPreset` with `decade`, `swatch_colors`, and defaulted filtergraph fields (`monochrome_tint=None`, `halation_lut=None`, `flicker_strength=1.0`, `softness=1.0`) where defaults emit the exact existing FFmpeg…
- **C3** Keep `--preset STOCK` and API `stock` values flat while grouping `super8 --list-presets` chronologically by decade and providing decade filter pills + data-driven swatches in `super8-ui`.

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-decade-spanning-film-stock-models-and-filtergraph-engine/plan.md)
- [P2 phase plan](phases/02-cli-decade-grouping-and-documentation/plan.md)
