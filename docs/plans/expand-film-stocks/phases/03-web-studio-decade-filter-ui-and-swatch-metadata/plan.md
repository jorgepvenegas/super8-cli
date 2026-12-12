# Phase P3 — Web Studio Decade Filter UI and Swatch Metadata

- Plan ID: `expand-film-stocks`
- Phase: P3
- Plan version: 1
- Validated against master version: 6
- Status: in_progress
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: pending
- Implementation mode: subagent
- Implemented by: P3 implementation subagent (Claude)
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P2
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Expose each film stock's `decade` and `swatch_colors` plus an ordered `options.decades` list from `GET /api/presets`, and update the `super8-ui` Film Stock panel with decade filter pills (`All` + decades) and compact stock cards that draw their swatch gradients from API data and show a decade badge, completing the 17-stock browse experience in the Web Studio while keeping the core CLI zero-dependency.

## 2. Scope

In scope:
- Extend `StockPresetInfo` in `src/super8/web/schemas.py` with `decade: FilmDecade` and `swatch_colors: list[str]` sourced from `StockPreset` (no duplicated metadata).
- Add `options["decades"]` (ordered `FilmDecade` values that have at least one preset, reusing `presets_by_decade()`) to `GET /api/presets` in `src/super8/web/app.py`, keeping `presets` in `STOCK_PRESETS` order.
- Add a decade filter pill container (`id="decade-filter"`, `role="radiogroup"`) above `#stock-cards` in `src/super8/web/static/index.html`.
- In `src/super8/web/static/app.js`, render `All` + decade pills from `options.decades`, filter visible stock cards by the active decade (client-side state only), build each card's swatch as an inline `linear-gradient` from `preset.swatch_colors` via `element.style.background` (no `innerHTML`), and add a decade badge next to the existing B&W/Color tag. The selected stock must stay selected even when filtered out of view, and the active pill resets to `All` on Reset Defaults only if it would hide the default stock.
- In `src/super8/web/static/styles.css`, remove the hardcoded `.stock-swatch-kodachrome|ektachrome|trix` rules, add decade pill styles (reuse `.pill-btn` look where possible), compact card spacing, a decade badge style, and a bounded scroll region for `#stock-cards` so 17 cards do not overflow the controls column.
- Update tests: `tests/test_web_api.py` (decade/swatch fields per preset match `STOCK_PRESETS`, `options.decades` order), `tests/test_web_ui.py` (`decade-filter` required id, no hardcoded per-stock `.stock-swatch-SLUG` CSS, app.js references `swatch_colors`/`decades`, JS syntax still valid), `tests/test_ui_launcher.py` (live `/api/presets` exposes all 17 stocks with `decade` and `options.decades`).
- Update the `README.md` `## Local Web UI` bullet to mention decade filter pills.
- Run the final master definition-of-done sweep (D1–D5).

Out of scope:
- New render parameters, preset auto-overrides of `fps`/`wear`/`audio`/`border` (master non-goal), or changes to `src/super8/models.py`, `src/super8/filtergraph.py`, or `src/super8/cli.py`.
- Frontend build tooling or third-party JS/CSS (master non-goal).
- Persisting the decade filter across sessions or in the URL.
- Any work discovered during implementation outside P3's scope; report it as a new phase or discovery.

## 3. Phase acceptance criteria

- [x] A1 — `GET /api/presets` returns 17 presets in `FilmStock` order, each with `decade` and a 3-color `swatch_colors` list matching `STOCK_PRESETS`, plus `options.decades` equal to the chronological `FilmDecade` values — verify: `uv run pytest tests/test_web_api.py -k presets`
- [x] A2 — The studio HTML exposes a `decade-filter` radiogroup; `app.js` builds `All` + decade pills from `options.decades`, filters cards by decade, renders swatches from `swatch_colors` and a decade badge, and `styles.css` contains no per-stock `.stock-swatch-SLUG` rules — verify: `uv run pytest tests/test_web_ui.py`
- [x] A3 — The live `super8-ui` server serves all 17 stocks with decade metadata, and the core CLI stays strictly stdlib-only — verify: `uv run pytest tests/test_ui_launcher.py && PYTHONPATH=src uv run python -S -m super8 --list-presets`
- [x] A4 — Every master definition-of-done item D1–D5 passes: format, lint, strict mypy, and the full test suite are clean — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| 17 full-size cards push the render controls far below the fold in the controls column | High | Medium | Compact card padding and a `max-height` + `overflow-y: auto` region on `#stock-cards`; decade pills narrow the list further. |
| Filtering hides the currently selected stock, confusing the user | Medium | Low | Keep `state.settings.stock` unchanged when filtering; selection is independent of visibility. Reset Defaults returns the filter to `All` if the default stock is hidden. |
| Swatch colors injected into inline styles could become an injection vector | Low | Low | Values come from server-side constants; still assign via `element.style.background` with a strict `#rrggbb` check, never `innerHTML`. Existing security-hygiene test in `test_web_ui.py` must stay green. |
| No browser-level JS test harness exists; UI behavior is checked only via static assertions and `node --check` | Medium | Low | Assert concrete identifiers in `app.js` (`swatch_colors`, `decades`, `decade-filter`) and keep logic small; coordinator inspects the diff. |

## 5. Entry conditions

- [x] Phase P2 is `done` (`b0182c6`) and working tree is clean on `plan/expand-film-stocks` (untracked `.claude/` ignored) — verify: `git status --short && git branch --show-current`
- [x] Baseline checks pass (`171 passed`) — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`
- [x] Phase plan revalidated against current master version (`6`)
- [x] User approved this phase plan (yolo authorization) — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Expose decade and swatch metadata in `GET /api/presets`

- Depends on: none
- Files:
  - `src/super8/web/schemas.py` (modify) — `StockPresetInfo`
  - `src/super8/web/app.py` (modify) — `get_presets`
  - `tests/test_web_api.py` (modify) — `test_root_and_presets_metadata`
- Change:
  - Add `decade: FilmDecade` and `swatch_colors: list[str]` to `StockPresetInfo` and populate them in `from_preset`.
  - Add `"decades": [decade.value for decade in presets_by_decade()]` to the `options` dict.
  - Extend `test_root_and_presets_metadata` to assert every preset's `decade` and `swatch_colors` equal `STOCK_PRESETS` values and `options.decades == [d.value for d in FilmDecade]`.
- Acceptance:
  - [x] API payload carries decade/swatch metadata for all 17 stocks and ordered decades.
- Verification: `uv run pytest tests/test_web_api.py -k presets && uv run mypy src/super8/web` — expected: pass, mypy clean.
- Rollback: `git checkout -- src/super8/web/schemas.py src/super8/web/app.py tests/test_web_api.py`

### S2 — Decade filter pills, data-driven swatches, and compact cards in the static UI

- Depends on: S1
- Files:
  - `src/super8/web/static/index.html` (modify) — Film Stock panel
  - `src/super8/web/static/app.js` (modify) — `el`, `state`, `renderStockCards`, new decade filter render/sync, reset handler
  - `src/super8/web/static/styles.css` (modify) — stock card / swatch / pill / badge styles
  - `tests/test_web_ui.py` (modify) — required ids and static asset assertions
- Change:
  - Add a `div` with `id="decade-filter"`, `class="decade-filter"`, `role="radiogroup"`, and `aria-label="Filter film stocks by decade"` before `#stock-cards`.
  - In `app.js`: store `options.decades` and an `activeDecade` (`"all"` default) in state; render pill buttons (`All`, then each decade) with `role="radio"`/`aria-checked`; on click set `activeDecade` and toggle `hidden` on cards whose `data-decade` does not match; set each card's `data-decade`; build swatch background as `linear-gradient(180deg, c0 0%, c1 55%, c2 100%)` from validated `#rrggbb` `swatch_colors`; add a `.stock-card-decade` badge with `preset.decade`; in the Reset Defaults handler, reset `activeDecade` to `"all"` when the default stock's decade is hidden.
  - In `styles.css`: delete the three `.stock-swatch-SLUG` rules; add `.decade-filter` (wrapping pill row), reuse/extend `.pill-btn` active styling for decade pills, tighten `.stock-card` padding/gap, shrink `.stock-swatch` height, add `.stock-card-decade`, and give `.stock-cards` a bounded `max-height` with `overflow-y: auto`.
  - In `tests/test_web_ui.py`: add `decade-filter` to `required_ids`; assert `styles.css` contains no `.stock-swatch-kodachrome`/`-ektachrome`/`-trix` rules; assert `app.js` references `swatch_colors`, `decades`, and `decadeFilter`/`decade-filter`.
- Acceptance:
  - [x] Static assets serve the decade filter, swatches come only from API data, and existing security-hygiene and JS syntax tests stay green.
- Verification: `uv run pytest tests/test_web_ui.py` — expected: all pass.
- Rollback: `git checkout -- src/super8/web/static tests/test_web_ui.py`

### S3 — Launcher smoke coverage, README, and final definition-of-done sweep

- Depends on: S1, S2
- Files:
  - `tests/test_ui_launcher.py` (modify) — `test_live_uvicorn_http_smoke`
  - `README.md` (modify) — `## Local Web UI` bullet
- Change:
  - In `test_live_uvicorn_http_smoke`, assert the live `/api/presets` stock set equals all `FilmStock` values, each preset has a `decade`, and `options.decades` matches `FilmDecade` order.
  - Update the README studio bullet to mention browsing the 17 stocks with decade filter pills and color swatches.
  - Run every master D1–D5 verify command.
- Acceptance:
  - [x] Launcher smoke test covers decade metadata; README matches the UI; D1–D5 all pass.
- Verification: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py tests/test_cli.py tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py && uv run super8 --list-presets && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — expected: exit 0.
- Rollback: `git checkout -- tests/test_ui_launcher.py README.md`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D4 | Adds `decade`, `swatch_colors`, and `options.decades` to the API, decade filter pills and data-driven swatch cards to the UI, with API/UI/launcher tests and a zero-dependency core check. | A1, A2, A3 |
| D5 | Final format, lint, strict mypy, and full-suite sweep after the last phase. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L2 | `uv run python -S` skips editable `.pth` files so stdlib-only import checks require `PYTHONPATH=src`. | Applied in A3 (`PYTHONPATH=src uv run python -S -m super8 --list-presets`). |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 10. Deviations and working notes

- S1: `uv run pytest tests/test_web_api.py -k presets && uv run mypy src/super8/web` — 1 passed, mypy clean.
- S2: `uv run pytest tests/test_web_ui.py` — all pass (node --check syntax test included).
- S3: `uv run pytest tests/test_ui_launcher.py` — pass; `PYTHONPATH=src uv run python -S -m super8 --list-presets` — prints decade-grouped list with stdlib only.
- Final sweep: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — 43 files formatted, ruff clean, mypy clean, 171 passed.
- Swatch gradient is only applied when `swatch_colors` has 3 strict `#rrggbb` values; otherwise the swatch keeps the default CSS background.
- No browser harness: filter/reset behavior verified by static assertions and code inspection only.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: P3 implementation subagent
- Result: The Web Studio now shows 17 film stocks with decade filter pills, data-driven swatches, and decade badges, backed by decade and swatch metadata in the presets API.
- Proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` all clean (171 passed).
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run: S1-S3 step verifications, `PYTHONPATH=src uv run python -S -m super8 --list-presets`, D1-D4 verify commands (159 passed), D5 standards sweep (171 passed).

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_web_api.py -k presets` passed (`test_root_and_presets_metadata` checks decade, 3-color swatch_colors, options.decades) |
| A2 | met | `uv run pytest tests/test_web_ui.py` passed (decade-filter id, no `.stock-swatch-SLUG` CSS, app.js references swatch_colors/options?.decades) |
| A3 | met | `uv run pytest tests/test_ui_launcher.py` passed; `PYTHONPATH=src uv run python -S -m super8 --list-presets` ran |
| A4 | met | format/ruff/mypy clean, 171 passed |
| D1 (master) | met | `uv run pytest tests/test_models.py` passed (in 159-test run) |
| D2 (master) | met | `uv run pytest tests/test_filtergraph.py tests/test_render_integration.py` passed (in 159-test run) |
| D3 (master) | met | `uv run pytest tests/test_cli.py && uv run super8 --list-presets` passed, decade-grouped output |
| D4 (master) | met | `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py` passed |
| D5 (master) | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` exit 0, 171 passed |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|

**Master updates written:** none — coordinator owns master
**Next-phase updates written:** none (final phase)
**Remaining work and handoff:** none; coordinator records commit and closes P3 and the plan.
