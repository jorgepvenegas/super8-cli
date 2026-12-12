# Phase P1 — Decade-Spanning Film Stock Models and Filtergraph Engine

- Plan ID: `expand-film-stocks`
- Phase: P1
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: c3c5bf4
- Implementation mode: subagent
- Implemented by: p1-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: none
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Introduce the `FilmDecade` taxonomy and expand `FilmStock` / `STOCK_PRESETS` from 3 to 17 historically grounded stocks spanning the 1920s through the 2010s, extend the FFmpeg filtergraph engine to render tinted monochrome, custom halation LUTs, optical softness, and flicker intensity while keeping `kodachrome`, `ektachrome`, and `trix` filtergraphs unchanged, and prove behavior with unit and FFmpeg integration tests.

## 2. Scope

In scope:
- Add `FilmDecade(StrEnum)` (`1920s`–`2010s`) and expand `FilmStock(StrEnum)` to 17 stocks in `src/super8/models.py` (keeping `kodachrome` default and existing slugs unchanged).
- Extend `StockPreset` with `decade`, `swatch_colors`, `monochrome_tint`, `halation_lut`, `flicker_strength`, and `softness`, plus a helper to group/order presets by decade (`presets_by_decade` or `STOCK_PRESETS` ordered cleanly).
- Export `FilmDecade` (and any new helper) from `src/super8/__init__.py`.
- Update `src/super8/filtergraph.py` to honor `monochrome_tint`, `halation_lut`, `flicker_strength`, and `softness` while emitting byte-for-byte identical filtergraphs for `kodachrome`, `ektachrome`, and `trix` and preserving strict chroma neutrality on untinted monochrome stocks (`trix`, `plusx`, `doublex`).
- Add comprehensive unit tests in `tests/test_models.py` and `tests/test_filtergraph.py`, plus FFmpeg end-to-end visual/neutrality integration tests in `tests/test_render_integration.py`.
- Update existing hardcoded 3-stock set assertions in `tests/test_web_api.py`, `tests/test_web_ui.py`, and `tests/test_ui_launcher.py` so the full test suite passes cleanly after P1.

Out of scope:
- CLI `--list-presets` decade grouping and `README.md` updates (deferred to P2).
- Web Studio API schema extensions (`decade`, `swatch_colors`, `options.decades`) and frontend decade filter UI / swatches (deferred to P3).
- Auto-changing user `fps`, `wear`, or `audio` defaults when switching film stocks.
- Any work discovered during implementation outside P1's scope; report it as a new phase or next-phase amendment.

## 3. Phase acceptance criteria

- [x] A1 — `FilmDecade` defines 10 consecutive decades (`1920s`–`2010s`), `FilmStock` defines all 17 stocks in `C1`, every `StockPreset` in `STOCK_PRESETS` has valid `decade`, 3-color hex `swatch_colors`, finite calibrated parameters, and `get_preset` resolves every stock case-insensitively while rejecting unknown slugs — verify: `uv run pytest tests/test_models.py`
- [x] A2 — `build_filter_complex` preserves exact existing filtergraph strings for `kodachrome`, `ektachrome`, and `trix`, renders distinct filtergraphs across all 17 stocks, applies tinted `colorchannelmixer` + warm border/splice-flash styling for tinted monochrome (`nitrate`), applies neutral `colorchannelmixer` + `saturation=0.0` + `c1s=0:c2s=0` + neutral border/splice-flash for untinted B&W (`trix`, `plusx`, `doublex`), and honors custom `halation_lut`, `softness`, and `flicker_strength` — verify: `uv run pytest tests/test_filtergraph.py`
- [x] A3 — Real FFmpeg renders succeed for representative new stocks across eras (including tinted sepia `nitrate`, neutral B&W `plusx`/`doublex`, color reversal/negative stocks such as `technicolor`, `ektachrome160`, `velvia`, `vision3_500t`) and prove observable color/tonality differentiation (sepia warmth on `nitrate`, strict chroma neutrality on `plusx`/`doublex`, warm-vs-cool separation, high saturation on `velvia`) — verify: `uv run pytest tests/test_render_integration.py`
- [x] A4 — Core `super8` modules remain strictly zero-dependency (stdlib-only) and format, lint, strict mypy, and the full test suite pass cleanly — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Tinted monochrome (`nitrate` sepia) loses tint if `eq` applies `saturation=0.0` or produces invalid `colorchannelmixer` coefficients > 2.0 | Medium | High | Compute tinted `colorchannelmixer` weights `(0.32*tr, 0.56*tg, 0.12*tb)` well inside `[0.0, 2.0]` (e.g. `tr=1.14, tg=0.96, tb=0.72`), keep `saturation > 0.0` when `monochrome_tint` is set, and verify sepia R > G > B in `tests/test_render_integration.py`. |
| Changing flicker or softness expressions alters existing `kodachrome`/`ektachrome`/`trix` filtergraph strings and breaks existing unit tests | Medium | Medium | Default `flicker_strength=1.0`, `softness=1.0`, `monochrome_tint=None`, `halation_lut=None`; format default values identically (`-0.35`, `-0.20`, `0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1)`) and assert exact preservation in `tests/test_filtergraph.py`. |
| Existing web tests hardcode `{"kodachrome", "ektachrome", "trix"}` and fail when `FilmStock` expands | High | Low | Update the 3 stock-set assertions in `tests/test_web_api.py`, `tests/test_web_ui.py`, and `tests/test_ui_launcher.py` in S4 to validate against `[stock.value for stock in FilmStock]`. |

## 5. Entry conditions

- [x] Working tree is clean on branch `plan/expand-film-stocks` — verify: `git status --short && git branch --show-current`
- [x] Baseline checks pass (`ruff`, `mypy`, `pytest`: 162 passed) — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`
- [x] Phase plan revalidated against current master version (`4`)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Add `FilmDecade`, extended `StockPreset` fields, and 17-stock catalog

- Depends on: none
- Files:
  - `src/super8/models.py` (modify) — `FilmDecade`, `FilmStock`, `StockPreset`, `_PRESET_MAP`, `STOCK_PRESETS`, `get_preset`, `presets_by_decade`
  - `src/super8/__init__.py` (modify) — export `FilmDecade` and `presets_by_decade`
- Change:
  - Add `FilmDecade(StrEnum)` in chronological order: `D1920S = "1920s"`, `D1930S = "1930s"`, `D1940S = "1940s"`, `D1950S = "1950s"`, `D1960S = "1960s"`, `D1970S = "1970s"`, `D1980S = "1980s"`, `D1990S = "1990s"`, `D2000S = "2000s"`, `D2010S = "2010s"`.
  - Expand `FilmStock(StrEnum)` to the 17 stocks from decision `C1`, preserving `KODACHROME = "kodachrome"`, `EKTACHROME = "ektachrome"`, `TRIX = "trix"` and adding `NITRATE = "nitrate"`, `TECHNICOLOR = "technicolor"`, `PLUSX = "plusx"`, `ANSCOCHROME = "anscochrome"`, `FUJICHROME = "fujichrome"`, `DOUBLEX = "doublex"`, `EKTACHROME160 = "ektachrome160"`, `AGFACHROME = "agfachrome"`, `EASTMAN5247 = "eastman5247"`, `VELVIA = "velvia"`, `CROSSPROCESS = "crossprocess"`, `VISION3_200T = "vision3_200t"`, `VISION3_50D = "vision3_50d"`, `VISION3_500T = "vision3_500t"`. Keep `RenderOptions.stock` default as `FilmStock.KODACHROME`.
  - Extend `StockPreset` with `decade: FilmDecade`, `swatch_colors: tuple[str, str, str]`, and defaulted visual fields `monochrome_tint: tuple[float, float, float] | None = None`, `halation_lut: tuple[tuple[int, float], tuple[int, float], tuple[int, float]] | None = None`, `flicker_strength: float = 1.0`, `softness: float = 1.0`, plus a convenience property `is_neutral_monochrome: bool` (`self.monochrome and self.monochrome_tint is None`).
  - Calibrate all 17 presets in `_PRESET_MAP` with historically accurate names, concise descriptions, decade tags, 3-stop hex `swatch_colors`, and distinct visual parameters while leaving `kodachrome` (`1970s`), `ektachrome` (`2000s`), and `trix` (`1960s`) visual parameters unchanged (`monochrome_tint=None`, `halation_lut=None`, `flicker_strength=1.0`, `softness=1.0`).
  - Add `presets_by_decade() -> dict[FilmDecade, tuple[StockPreset, ...]]` returning decades in chronological `FilmDecade` order (only non-empty decades) for reuse by CLI (P2) and Web Studio (P3).
- Acceptance:
  - [x] `STOCK_PRESETS` contains all 17 `FilmStock` members, each with a valid `FilmDecade`, 3 valid `#RRGGBB` `swatch_colors`, and distinct tuning parameters.
  - [x] `presets_by_decade()` covers all 10 decades in chronological order and partitions all 17 stocks without duplicates or omissions.
  - [x] `src/super8/models.py` and `src/super8/__init__.py` import stdlib and `super8` modules only.
- Verification: `uv run mypy src/super8/models.py src/super8/__init__.py && PYTHONPATH=src uv run python -S -c "import super8; assert len(super8.STOCK_PRESETS) == 17 and len(super8.presets_by_decade()) == 10"` — result: exit 0; mypy clean (2 source files) and stdlib-only import verified (17 stocks, 10 decades; `PYTHONPATH=src` required because `-S` skips editable `.pth`).
- Rollback: `git checkout -- src/super8/models.py src/super8/__init__.py`

### S2 — Extend FFmpeg filtergraph engine for decade stock character

- Depends on: S1
- Files:
  - `src/super8/filtergraph.py` (modify) — `_build_unsharp_filter`, `_build_rgb_grade_filter`, `_build_halation_lut`, `_build_flicker_filter`, `_build_border_mask_chain`, `_build_splice_flash_filters`, `build_filter_complex`
- Change:
  - Update `_build_unsharp_filter(scale: float, softness: float = 1.0) -> str` to scale `-0.35 * softness` and `-0.20 * softness` (formatting to `:.2f` so `softness=1.0` emits exact `-0.35` and `-0.20`).
  - Update `_build_rgb_grade_filter(preset: StockPreset) -> str`:
    - When `preset.monochrome` and `preset.monochrome_tint is None`: emit exact `colorchannelmixer=.32:.56:.12:0:.32:.56:.12:0:.32:.56:.12`.
    - When `preset.monochrome` and `preset.monochrome_tint is not None`: scale luminance weights `(0.32, 0.56, 0.12)` per channel by `(tr, tg, tb)` to produce deterministic tinted monochrome (e.g., sepia) in one `colorchannelmixer` pass.
    - Otherwise: emit `colorbalance` as before.
  - Update `_build_halation_lut(preset: StockPreset) -> str`:
    - When `preset.halation_lut is not None`: emit `lutrgb` with the preset's `(r_thresh, r_gain)`, `(g_thresh, g_gain)`, `(b_thresh, b_gain)` expressions.
    - Otherwise: preserve the exact existing neutral-monochrome vs warm red-amber `lutrgb` expression.
  - Add `_build_flicker_filter(flicker_strength: float) -> str | None`:
    - When `flicker_strength <= 0.0`, return `None`.
    - Scale the existing `0.012` and `0.008` amplitudes by `flicker_strength` formatted to `:.3f` so `flicker_strength=1.0` emits the exact existing `eq=brightness=0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1):eval=frame`.
  - Keep strictly neutral grayscale handling (`c1s=0:c2s=0` grain for any `preset.monochrome`, neutral `(225, 225, 225)` border sprocket and `0xFFFFFF` splice flashes for `preset.is_neutral_monochrome`, warm sprocket/splice flashes for color and sepia-tinted stocks).
- Acceptance:
  - [x] `build_filter_complex` output for `kodachrome`, `ektachrome`, and `trix` matches the prior filtergraph structure and parameter strings identically.
  - [x] Every stock in `FilmStock` builds a deterministic, unique `filter_complex` string.
  - [x] Untinted monochrome stocks (`trix`, `plusx`, `doublex`) emit neutral `colorchannelmixer`, `saturation=0.000`, `c1s=0:c2s=0`, neutral sprocket, and neutral splice flashes; tinted monochrome (`nitrate`) emits tinted `colorchannelmixer`, non-zero saturation, and `c1s=0:c2s=0` grain.
- Verification: `uv run mypy src/super8/filtergraph.py && uv run pytest tests/test_filtergraph.py` — result: exit 0; mypy clean (1 source file), 45 passed in 0.50s, plus verified byte-for-byte preservation of `kodachrome`/`ektachrome`/`trix` and 17/17 unique filtergraphs.
- Rollback: `git checkout -- src/super8/filtergraph.py`

### S3 — Add model and filtergraph unit tests for the 17-stock catalog

- Depends on: S1, S2
- Files:
  - `tests/test_models.py` (modify) — expand preset catalog tests, decade grouping tests, swatch/parameter validation, update unknown-stock test slug (since `velvia` is now a valid stock)
  - `tests/test_filtergraph.py` (modify) — add tests for all 17 stocks' determinism and uniqueness, tinted monochrome (`nitrate`), untinted monochrome neutrality (`trix`, `plusx`, `doublex`), custom halation LUTs, optical softness, flicker scaling, and unchanged existing 3 presets
- Change:
  - Update `tests/test_models.py` to assert all 17 `FilmStock` entries, all 10 `FilmDecade` entries via `presets_by_decade()`, valid `#RRGGBB` `swatch_colors`, distinct visual parameters across stocks, backward-compatible `kodachrome`/`ektachrome`/`trix` ordering/properties, and rejection of an unknown stock slug (e.g. `"unknown_stock"`).
  - Update `tests/test_filtergraph.py` to verify all 17 stocks produce deterministic and distinct filtergraphs, `nitrate` uses tinted `colorchannelmixer` with non-zero saturation and warm border/flash, `plusx`/`doublex`/`trix` stay strictly neutral monochrome, custom `halation_lut` / `softness` / `flicker_strength` emit expected FFmpeg expressions, and `kodachrome`/`ektachrome`/`trix` preserve exact expected strings.
- Acceptance:
  - [x] All model and filtergraph tests pass and would fail if any stock were dropped, duplicated, had invalid swatch hex colors, or broke monochrome neutrality or sepia tinting.
- Verification: `uv run pytest tests/test_models.py tests/test_filtergraph.py` — result: exit 0; 93 passed in 0.58s.
- Rollback: `git checkout -- tests/test_models.py tests/test_filtergraph.py`

### S4 — Add FFmpeg integration tests and update existing stock-set assertions

- Depends on: S2, S3
- Files:
  - `tests/test_render_integration.py` (modify) — add real FFmpeg render integration tests for representative new stocks across eras
  - `tests/test_web_api.py` (modify) — update line 133 stock set assertion to match `FilmStock`
  - `tests/test_web_ui.py` (modify) — update line 265 stock list assertion to match `FilmStock`
  - `tests/test_ui_launcher.py` (modify) — update line 304 stock set assertion to match `FilmStock`
- Change:
  - Add integration tests in `tests/test_render_integration.py` rendering representative new stocks at `480p` (`preview_seconds=0.3`) via real FFmpeg:
    - Tinted monochrome (`nitrate`): produces playable H.264 MP4 with observable warm sepia cast (`mean R > mean G > mean B`) and distinct output from neutral B&W.
    - Neutral monochrome (`plusx`, `doublex`): produces playable H.264 MP4 with strict chroma neutrality (`max(|R-G|, |G-B|, |R-B|) <= 8`, matching existing `trix` tolerance) including with `--border` and `--splice-flash`.
    - Cross-decade color stocks (`technicolor`, `ektachrome160`, `velvia`, `vision3_500t`): render cleanly via FFmpeg and exhibit distinct color characteristics (e.g., `velvia` higher chroma spread than `anscochrome` or `agfachrome`, `vision3_500t` cooler shadow/blue balance vs warm `kodachrome`/`technicolor`).
  - Update hardcoded 3-stock set assertions in `tests/test_web_api.py:133`, `tests/test_web_ui.py:265`, and `tests/test_ui_launcher.py:304` to compare against `FilmStock` so the entire test suite passes cleanly at the end of P1.
- Acceptance:
  - [x] Real FFmpeg integration tests pass for representative new stocks across decades and monochrome/color categories.
  - [x] Full repository standards suite (`ruff format --check`, `ruff check`, `mypy src tests`, `pytest`) passes with 0 failures.
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: exit 0; 41 files formatted, ruff clean, mypy clean (23 source files), 169 passed in 31.15s.
- Rollback: `git checkout -- tests/test_render_integration.py tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Defines `FilmDecade` (`1920s`–`2010s`), all 17 `FilmStock` presets, extended `StockPreset` metadata, and `presets_by_decade()` with unit tests. | A1 |
| D2 | Extends `filtergraph.py` for tinted monochrome, custom halation LUTs, optical softness, and flicker intensity while preserving existing 3 presets and proving renders via FFmpeg integration tests. | A2, A3 |
| D5 | Verifies formatting, linting, strict mypy, zero-dependency core CLI, and the entire test suite remain green after P1. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | `tests/test_web_api.py:552` also used `'velvia'` as an invalid stock fixture in validation tests. | Handled in S4 by updating `'velvia'` to `'unknown_stock'` within the already in-scope `tests/test_web_api.py`. |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 10. Deviations and working notes

- `tests/test_web_api.py:552` also used `"velvia"` as an invalid stock slug in the validation test; updated to `"unknown_stock"` alongside the line 133 stock-set update within the same in-scope file.
- `uv run python -S` skips `.venv` site-packages (including editable `.pth`), so stdlib-only import verification ran with `PYTHONPATH=src uv run python -S -c "import super8, super8.models, super8.filtergraph; ..."`.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p1-worker
- Result: Added the 1920s–2010s `FilmDecade` taxonomy and 17 calibrated film stock presets with extended procedural FFmpeg filtergraph support (tinted monochrome, custom halation LUTs, optical softness, and flicker scaling), keeping `kodachrome`, `ektachrome`, and `trix` byte-for-byte unchanged.
- Proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (41 files formatted, ruff clean, mypy clean across 23 files, 169 tests passed in 31.15s) and `PYTHONPATH=src uv run python -S` imported `super8`, `super8.models`, and `super8.filtergraph` with stdlib only.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4
- Verification run:
  - `uv run mypy src/super8/models.py src/super8/__init__.py && PYTHONPATH=src uv run python -S -c "import super8; assert len(super8.STOCK_PRESETS) == 17 and len(super8.presets_by_decade()) == 10"` -> exit 0
  - `uv run mypy src/super8/filtergraph.py && uv run pytest tests/test_filtergraph.py` -> exit 0 (45 passed)
  - `uv run pytest tests/test_models.py tests/test_filtergraph.py` -> exit 0 (93 passed)
  - `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` -> exit 0 (169 passed in 31.15s)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_models.py` (44 passed): verified 10 consecutive `FilmDecade` entries (`1920s`–`2010s`), all 17 `FilmStock` presets from `C1`, chronological `presets_by_decade()`, valid 3-stop `#RRGGBB` `swatch_colors`, finite distinct parameters, and case-insensitive `get_preset` with unknown-slug rejection. |
| A2 | met | `uv run pytest tests/test_filtergraph.py` (49 passed): verified byte-for-byte preservation of `kodachrome`, `ektachrome`, and `trix` filtergraphs, 17/17 unique deterministic filtergraphs, sepia-tinted `nitrate` with warm sprocket/splice flashes and luma-only grain, strictly neutral `trix`/`plusx`/`doublex`, and custom `halation_lut`, `softness`, and `flicker_strength` expressions. |
| A3 | met | `uv run pytest tests/test_render_integration.py` (15 passed): real FFmpeg 480p renders confirmed warm sepia cast (`R > G > B`, `R - B > 20`) on `nitrate`, strict chroma neutrality (`max_rgb_spread <= 8`) on `plusx` and `doublex` with border and splice flashes, warm-vs-cool separation (`technicolor` vs `vision3_500t`), higher saturation on `velvia` vs `anscochrome`, and distinct renders across eras. |
| A4 | met | `PYTHONPATH=src uv run python -S` stdlib-only import check + `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (41 files formatted, ruff clean, mypy clean across 23 files, 169 passed, including `tests/test_ui_launcher.py` core CLI isolation checks). |
| D1 (master) | met | `FilmDecade`, 17 `FilmStock` presets, extended `StockPreset` metadata, `presets_by_decade()`, and `super8` exports implemented and verified by `tests/test_models.py`. |
| D2 (master) | met | Procedural FFmpeg filtergraph extended for tinted monochrome, per-stock halation LUTs, optical softness, and flicker intensity while preserving exact `kodachrome`/`ektachrome`/`trix` filtergraphs and neutral B&W stocks; verified by `tests/test_filtergraph.py` and `tests/test_render_integration.py`. |
| D5 (master) | met | Full standards check (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`: 169 passed) passes cleanly after P1. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P1-D1 | `tests/test_web_api.py:552` also used `"velvia"` as an unknown-stock fixture in validation tests alongside line 133's 3-stock set assertion. | note | P1 | Updated `"velvia"` to `"unknown_stock"` in `tests/test_web_api.py:552` (in-scope file). |
| P1-D2 | `uv run python -S` suppresses site-packages including the editable `.pth` hook, so stdlib-only import checks require `PYTHONPATH=src`. | note | P1 | Verified with `PYTHONPATH=src uv run python -S` and recorded in S1/Closeout. |

**Master updates written:** Master bumped to v6 (`L1`, `L2` logged; `D1`, `D2` checked; `R1`, `R2` resolved; P1 closed in phase map and closeout history).
**Next-phase updates written:** none
**Remaining work and handoff:** P2 (decade-grouped `super8 --list-presets` and `README.md` documentation) and P3 (Web Studio `/api/presets` decade/swatch metadata and decade filter UI with data-driven swatches).
