# Master Plan — Expand Film Stock Presets Across Decades

- Plan ID: `expand-film-stocks`
- Master version: 6
- Status: complete
- Created: 2026-12-12
- Source: user request
- Size: large
- Mode: yolo
- Mode authorized by: user, 2026-12-12
- Owner: coordinator
- Plan directory: `docs/plans/archive/expand-film-stocks`
- Branch: `plan/expand-film-stocks`
- History: per-phase

> Agents read this file and the current phase plan. Humans read the generated `progress.md`.

## 1. Objective

Expand `super8` CLI and `super8-ui` local studio from 3 film stocks to a curated catalog of 17 historically grounded film stock presets spanning every decade from the 1920s through the 2010s—combining early cinema/8mm eras with iconic Super 8 cartridge stocks—backed by richer procedural FFmpeg filtergraph tuning (tinted monochrome, per-stock halation LUTs, optical softness, and flicker intensity), decade-grouped CLI listings, and decade filter pills with data-driven swatches in the Web Studio UI, while keeping `kodachrome`, `ektachrome`, and `trix` backward-compatible and visually unchanged and preserving a strictly zero-dependency core CLI.

## 2. Goal flow

A user-visible flow for the approving human. Use three to six nodes; no code symbols, phase IDs, or internal component names.

```mermaid
flowchart LR
    A["Only 3 film stocks today<br/>Kodachrome, Ektachrome, Tri-X"] --> B["Browse stocks by decade<br/>1920s through 2010s in CLI or Web Studio"]
    B --> C["Select a decade film stock<br/>tinted sepia, vintage reversal, tungsten, or modern cinema negative"]
    C --> D["Preview or render with FFmpeg<br/>decade-authentic color, halation, softness, grain, and flicker"]
    D --> E["Playable Super 8 MP4<br/>distinct era character, backward-compatible defaults, zero external assets"]
```

## 3. Definition of done

- [x] D1 — `FilmDecade` enum (`1920s`–`2010s`) and 17 `FilmStock` presets (`nitrate`, `technicolor`, `plusx`, `anscochrome`, `trix`, `fujichrome`, `doublex`, `kodachrome`, `ektachrome160`, `agfachrome`, `eastman5247`, `velvia`, `crossprocess`, `ektachrome`, `vision3_200t`, `vision3_50d`, `vision3_500t`) are exported from `super8` with extended `StockPreset` metadata (`decade`, `swatch_colors`, `monochrome_tint`, `halation_lut`, `flicker_strength`, `softness`), valid lookup/normalization, and `kodachrome` preserved as default — verify: `uv run pytest tests/test_models.py`
- [x] D2 — Deterministic, zero-dependency FFmpeg filtergraph renders tinted monochrome (e.g., 1920s sepia `nitrate`), per-stock halation LUTs, optical softness, and flicker intensity while preserving byte-for-byte identical filtergraphs for `kodachrome`, `ektachrome`, and `trix`, strict chroma neutrality for untinted B&W stocks (`trix`, `plusx`, `doublex`), and distinct visual renders across eras — verify: `uv run pytest tests/test_filtergraph.py tests/test_render_integration.py`
- [x] D3 — `super8 --list-presets` groups stocks chronologically by decade with the `[default]` marker on `kodachrome`, `super8 --preset STOCK` accepts all 17 flat stock slugs, and `README.md` documents the expanded decade/stock catalog matching CLI output — verify: `uv run pytest tests/test_cli.py && uv run super8 --list-presets`
- [x] D4 — `super8-ui` exposes `decade`, `swatch_colors`, and ordered `options.decades` in `GET /api/presets`, renders decade filter pills (`All` + decades) and compact stock cards with data-driven color swatches and decade badges in the static UI, and keeps core `super8` CLI strictly zero-dependency — verify: `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py`
- [x] D5 — Format, lint, strict mypy, and full test suite pass cleanly — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `pyproject.toml` and `README.md` |
| Format | `uv run ruff format --check .` |
| Lint | `uv run ruff check .` |
| Type check | `uv run mypy src tests` |
| Tests | `uv run pytest` |
| Project rules | Keep core `super8` modules (`src/super8/*.py` outside `src/super8/web/`) strictly stdlib-only with zero third-party runtime imports (`[project].dependencies = []`). Keep all FFmpeg effects 100% procedural and deterministic with no external LUTs or assets, and avoid per-frame `geq` expressions. Keep existing `kodachrome`, `ektachrome`, and `trix` filtergraphs visually unchanged. Reuse `STOCK_PRESETS` and `FilmDecade` across CLI and web UI without duplicating preset metadata. |

## 5. Non-goals

- External `.cube` LUT files, grain packs, or overlay video/image assets
- Automatically overriding user render settings (`fps`, `wear`, `audio`, `border`) when selecting a film stock preset (explicitly excluded by intake answer A2)
- Renaming or removing existing `kodachrome`, `ektachrome`, or `trix` slugs or changing the `kodachrome` default
- Adding a frontend build toolchain or third-party JavaScript frameworks to `super8-ui`

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | User request (2026-12-12) + intake answers A1–A4 | Source: user request ("expand the film stock preset to more decades and films"). Problem: `super8` only offers 3 stocks (`kodachrome`, `ektachrome`, `trix`) with no decade taxonomy, no tinted B&W/sepia or per-stock halation/softness/flicker tuning, and flat CLI/UI lists. Outcome: 17 decade-spanning film stocks (`1920s`–`2010s`) across models, filtergraph, CLI, Web Studio, and docs. Decisions: A1 combine broad historical span (1920s/30s–2010s) and iconic Super 8 cartridge stocks; A2 extend `StockPreset` + filtergraph (decade, tinted B&W/sepia, halation LUT, softness, flicker, data-driven swatches) while keeping existing 3 presets visually unchanged; A3 group by decade in `super8 --list-presets` and add decade filter pills + compact cards with data-driven swatches in Web Studio (keep `--preset STOCK` flat); A4 standard per-phase approval mode. Size: large (3 phases). |
| Domain models | `src/super8/models.py:14-188`, `src/super8/__init__.py:1-53` | `FilmStock(StrEnum)` has 3 entries (`kodachrome`, `ektachrome`, `trix`). `StockPreset` has 16 frozen fields with no `decade`, `swatch_colors`, `monochrome_tint`, `halation_lut`, `flicker_strength`, or `softness`. |
| Filtergraph engine | `src/super8/filtergraph.py:71-174,319-489` | `_build_unsharp_filter` hardcodes `-0.35` / `-0.20`; `_build_rgb_grade_filter` emits a single fixed neutral `colorchannelmixer` for monochrome; `_build_halation_lut` has only monochrome vs one red-amber formula; `build_filter_complex` hardcodes flicker `0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1)`. `_build_border_mask_chain` and `_build_splice_flash_filters` branch on `preset.monochrome`. |
| CLI & docs | `src/super8/cli.py:52-58,178-183`, `README.md:31-40,134,164` | `--preset` derives choices dynamically from `FilmStock`; `_print_presets` prints a flat list with `{stock.value:<10}` padding (will need wider alignment for longer slugs like `ektachrome160`, `vision3_500t`). |
| Web studio (`super8-ui`) | `src/super8/web/schemas.py:66-106`, `src/super8/web/app.py:150-173`, `src/super8/web/static/index.html:246-252`, `src/super8/web/static/app.js:224-281`, `src/super8/web/static/styles.css:557-642` | `StockPresetInfo` omits decade and swatch colors; `styles.css` hardcodes `.stock-swatch-kodachrome`, `.stock-swatch-ektachrome`, `.stock-swatch-trix`. Tests in `test_web_api.py:133`, `test_web_ui.py:265`, and `test_ui_launcher.py:304` hardcode the 3-stock set and must stay green as `FilmStock` expands in P1. |
| Baseline | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (2026-12-12) | Clean pass on `main` (`3132507`): 38 files formatted, ruff clean, mypy clean across 23 files, 162 tests passed in 28.86s (1 expected StarletteDeprecationWarning for httpx). |

**Assumptions:** All 17 stocks can be expressed cleanly using FFmpeg's existing `colorchannelmixer`, `colorbalance`, `lutrgb`, `gblur`, `blend`, `eq`, `unsharp`, `noise`, and `vignette` filters already verified on the local FFmpeg build. Tinted monochrome stocks (such as `nitrate` sepia) should use warm sprocket/splice-flash styling rather than strictly neutral grayscale, whereas untinted monochrome stocks (`trix`, `plusx`, `doublex`) remain strictly chroma-neutral.
**Unknowns:** Exact numerical calibration of the 14 new stocks' color balance, halation LUTs, and sepia `colorchannelmixer` weights to ensure observable visual differentiation in pixel-level FFmpeg integration tests; verified in P1.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Decade-Spanning Film Stock Models and Filtergraph Engine | Add FilmDecade, 17 stocks (1920s–2010s), extended StockPreset fields, and tinted monochrome/halation/softness/flicker filtergraph support with tests. | none | done | [plan](phases/01-decade-spanning-film-stock-models-and-filtergraph-engine/plan.md) |
| P2 | CLI Decade Grouping and Documentation | Group super8 --list-presets chronologically by decade, verify all stocks via CLI, and update README.md with the expanded decade/stock reference. | P1 | done | [plan](phases/02-cli-decade-grouping-and-documentation/plan.md) |
| P3 | Web Studio Decade Filter UI and Swatch Metadata | Expose decade and data-driven swatch metadata in GET /api/presets and add decade filter pills plus compact stock cards in super8-ui with API/UI/launcher tests. | P2 | done | [plan](phases/03-web-studio-decade-filter-ui-and-swatch-metadata/plan.md) |

Status: `planned`, `ready` (approved), `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
Keep later phases `planned` until their plan is written. Write each plan with `add-phase --outline` then `write-plan` just before the phase starts, and stop for approval unless the master records `Mode: yolo`. `Parallel safe: yes` in a phase plan allows intentional work before its dependencies finish.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-12 | Define `FilmDecade(StrEnum)` covering 10 consecutive decades (`1920s`–`2010s`) and expand `FilmStock(StrEnum)` to 17 presets: `nitrate` (1920s), `technicolor` (1930s), `plusx` (1940s), `anscochrome` (1950s), `trix` / `fujichrome` / `doublex` (1960s), `kodachrome` / `ektachrome160` / `agfachrome` (1970s), `eastman5247` (1980s), `velvia` / `crossprocess` (1990s), `ektachrome` / `vision3_200t` (2000s), and `vision3_50d` / `vision3_500t` (2010s), preserving `kodachrome` as the default. | Satisfies intake decision A1 ("1 and 2": broad historical span plus iconic Super 8 cartridge stocks) with zero decade gaps and full backward compatibility for existing slugs. | all |
| C2 | 2026-12-12 | Extend `StockPreset` with `decade`, `swatch_colors`, and defaulted filtergraph fields (`monochrome_tint=None`, `halation_lut=None`, `flicker_strength=1.0`, `softness=1.0`) where defaults emit the exact existing FFmpeg filter strings. | Satisfies intake decision A2: enables genuine decade look differentiation (sepia nitrate, crimson tungsten halation, vintage optical softness, projector flicker) while guaranteeing byte-for-byte unchanged filtergraphs for `kodachrome`, `ektachrome`, and `trix`. | P1, P3 |
| C3 | 2026-12-12 | Keep `--preset STOCK` and API `stock` values flat while grouping `super8 --list-presets` chronologically by decade and providing decade filter pills + data-driven swatches in `super8-ui`. | Satisfies intake decision A3: preserves ergonomic, backward-compatible CLI/API invocations while making 17 stocks easy to browse by era in both terminal and browser. | P2, P3 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-12 | P1 | P1 | tests/test_web_api.py:552 also used 'velvia' as an invalid stock fixture in validation tests | note | Updated to 'unknown_stock' in P1 (in-scope file). | applied |
| L2 | 2026-12-12 | P1 | P2,P3 | uv run python -S skips editable .pth files so stdlib-only import checks require PYTHONPATH=src | note | Use PYTHONPATH=src uv run python -S for stdlib-only core checks in P2 and P3. | applied |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`. Statuses: `open`, `applied`, `superseded`, `wontfix`.
`Affects` is `all`, one phase, or a list/range such as `P3–P5`. A `ready`, `in_progress`, or `done` phase must list every affecting row in `Prior discoveries applied`.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|
| R1 | Tinted monochrome (`nitrate` sepia) must retain warm sepia toning through the `eq` stage while keeping strictly untinted monochrome stocks (`trix`, `plusx`, `doublex`) 100% chroma-neutral across grading, grain, border sprocket, and splice flashes. | coordinator | P1 | resolved |
| R2 | Expanding `FilmStock` in P1 affects hardcoded 3-stock set assertions in `tests/test_web_api.py`, `tests/test_web_ui.py`, and `tests/test_ui_launcher.py`; those assertions must be updated in P1 so the full test suite stays green after every phase. | coordinator | P1 | resolved |

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | addressed | A1, A2, A3, A4 | 5546659 | [report](phases/01-decade-spanning-film-stock-models-and-filtergraph-engine/plan.md) |
| P2 | 2026-12-12 | addressed | A1, A2, A3, A4 | 06bc26b | [report](phases/02-cli-decade-grouping-and-documentation/plan.md) |
| P3 | 2026-12-12 | addressed | A1, A2, A3, A4 | 32feba2 | [report](phases/03-web-studio-decade-filter-ui-and-swatch-metadata/plan.md) |

## 12. Resume brief

- Current phase: P3
- Last verdict: addressed
- Next action: Condense history, archive plan files, and update the draft PR title/body (yolo end state).
- Open decisions: none
- PR: https://github.com/jorgepvenegas/super8-cli/pull/7
- Last updated: 2026-12-12
