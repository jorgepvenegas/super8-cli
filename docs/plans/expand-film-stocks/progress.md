# Expand Film Stock Presets Across Decades — progress

> Generated from `master.md` and the phase plans. Do not edit by hand.

Updated 2026-12-12 · master v4 · active · 0/3 phases done

## What this is

Expand `super8` CLI and `super8-ui` local studio from 3 film stocks to a curated catalog of 17 historically grounded film stock presets spanning every decade from the 1920s through the 2010s—combining early cinema/8mm eras with iconic Super 8 cartridge stocks—backed by richer procedural FFmpeg filtergraph tuning (tinted monochrome, per-stock halation LUTs, optical softness, and flicker intensity), decade-grouped CLI listings, and decade filter pills with data-driven swatches in the Web Studio UI, while keeping `kodachrome`, `ektachrome`, and `trix` backward-compatible and visually unchanged and preserving a strictly zero-dependency core CLI.

## Where it stands

- **Now — P1 Decade-Spanning Film Stock Models and Filtergraph Engine**: Introduce the `FilmDecade` taxonomy and expand `FilmStock` / `STOCK_PRESETS` from 3 to 17 historically grounded stocks spanning the 1920s through the 2010s, extend the FFmpeg…
- **Planned — P2 CLI Decade Grouping and Documentation**: Group super8 --list-presets chronologically by decade, verify all stocks via CLI, and update README.md with the expanded decade/stock reference.
- **Planned — P3 Web Studio Decade Filter UI and Swatch Metadata**: Expose decade and data-driven swatch metadata in GET /api/presets and add decade filter pills plus compact stock cards in super8-ui with API/UI/launcher tests.

## Needs you

- Approve and delegate P1 (`docs/plans/expand-film-stocks/phases/01-decade-spanning-film-stock-models-and-filtergraph-engine/plan.md`).
- Risk R1: Tinted monochrome (`nitrate` sepia) must retain warm sepia toning through the `eq` stage while keeping strictly untinted monochrome stocks… (open)
- Risk R2: Expanding `FilmStock` in P1 affects hardcoded 3-stock set assertions in `tests/test_web_api.py`, `tests/test_web_ui.py`, and… (open)

## Proof

- Definition of done: 0/5 checked. Pending: D1, D2, D3, D4, D5.

## Decisions worth knowing

- **C1** Define `FilmDecade(StrEnum)` covering 10 consecutive decades (`1920s`–`2010s`) and expand `FilmStock(StrEnum)` to 17 presets: `nitrate` (1920s), `technicolor` (1930s), `plusx` (1940s), `anscochrome` (1950s), `trix` /…
- **C2** Extend `StockPreset` with `decade`, `swatch_colors`, and defaulted filtergraph fields (`monochrome_tint=None`, `halation_lut=None`, `flicker_strength=1.0`, `softness=1.0`) where defaults emit the exact existing FFmpeg…
- **C3** Keep `--preset STOCK` and API `stock` values flat while grouping `super8 --list-presets` chronologically by decade and providing decade filter pills + data-driven swatches in `super8-ui`.

## Detail

- [Master plan](master.md)
- [P1 phase plan](phases/01-decade-spanning-film-stock-models-and-filtergraph-engine/plan.md)
