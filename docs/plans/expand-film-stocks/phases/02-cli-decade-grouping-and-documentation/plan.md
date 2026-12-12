# Phase P2 — CLI Decade Grouping and Documentation

- Plan ID: `expand-film-stocks`
- Phase: P2
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: b0182c6
- Implementation mode: subagent
- Implemented by: subagent (P2 worker)
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Update the `super8` CLI so `super8 --list-presets` displays all 17 film stocks grouped chronologically by decade (`1920s`–`2010s`) with clean alignment and the `[default]` marker on `kodachrome`, verify flat `--preset STOCK` invocations across all 17 stocks, and update `README.md` to document the expanded decade/stock catalog matching `super8 --help` and `super8 --list-presets`.

## 2. Scope

In scope:
- Update `_print_presets()` in `src/super8/cli.py` to reuse `presets_by_decade()` and format stocks grouped chronologically under decade headings (`1920s`–`2010s`) with dynamic slug width alignment and `[default]` on `kodachrome`.
- Keep `--preset` accepting all 17 flat `FilmStock` choices (using a readable `metavar="PRESET"` with help referencing `--list-presets` so `super8 --help` remains concise).
- Add CLI tests in `tests/test_cli.py` covering chronological decade grouping in `--list-presets`, `--dry-run` acceptance across all 17 stocks, invalid preset rejection, and an end-to-end render using a newly added decade stock.
- Update `README.md` Film Stock Presets table, CLI Options `-p, --preset` description, and usage examples to reflect the 17-stock catalog spanning the 1920s–2010s.

Out of scope:
- Web Studio API schema extensions (`decade`, `swatch_colors`, `options.decades`) and frontend decade filter UI / swatches (deferred to P3).
- Adding a new CLI `--decade` filter flag or altering `src/super8/models.py` / `src/super8/filtergraph.py`.
- Any work discovered during implementation outside P2's scope; report it as a new phase or next-phase amendment.

## 3. Phase acceptance criteria

- [x] A1 — `super8 --list-presets` prints all 10 decades (`1920s`–`2010s`) in chronological order, lists all 17 stock slugs and names under their exact `StockPreset.decade` heading with aligned columns and `[default]` on `kodachrome` only, and `super8 --help` stays readable while `--preset` validates against all 17 `FilmStock` choices — verify: `uv run pytest tests/test_cli.py -k list_presets && uv run super8 --list-presets && uv run super8 --help`
- [x] A2 — `super8 --preset STOCK` accepts every one of the 17 flat stock slugs (verified in `--dry-run` across all 17 stocks and end-to-end FFmpeg render for a new decade stock) and rejects unknown slugs cleanly — verify: `uv run pytest tests/test_cli.py`
- [x] A3 — `README.md` documents all 17 film stocks with their decade, preset slug, stock name, and character matching `STOCK_PRESETS` and keeps the CLI Options table consistent with `super8 --help` — verify: `uv run python -c "from pathlib import Path; from super8 import FilmDecade, STOCK_PRESETS; text = Path('README.md').read_text(); assert all(d.value in text for d in FilmDecade); assert all(f'\`{s.value}\`' in text and p.name in text for s, p in STOCK_PRESETS.items())"`
- [x] A4 — Core CLI remains strictly stdlib-only (`PYTHONPATH=src uv run python -S -m super8 --list-presets`) and format, lint, strict mypy, and full test suite pass cleanly — verify: `PYTHONPATH=src uv run python -S -m super8 --list-presets && uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Longer slugs such as `ektachrome160`, `crossprocess`, `vision3_200t`, and `vision3_500t` overflow the old `<10` padding in `_print_presets()` | High | Low | Compute padding width dynamically from `max(len(stock.value) for stock in FilmStock)` in `_print_presets()`. |
| `argparse` default choice rendering dumps all 17 stock slugs inline in `super8 --help`, degrading readability | Medium | Low | Keep `choices=[stock.value for stock in FilmStock]` for exact validation and set `metavar="PRESET"` with help mentioning `--list-presets`. |

## 5. Entry conditions

- [x] Phase P1 is `done` (`c3c5bf4`) and working tree is clean on `plan/expand-film-stocks` — verify: `git status --short && git branch --show-current`
- [x] Baseline checks pass (`169 passed`) — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`
- [x] Phase plan revalidated against current master version (`6`)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Group `super8 --list-presets` by decade and polish `--preset` help

- Depends on: none
- Files:
  - `src/super8/cli.py` (modify) — `build_parser`, `_print_presets`
- Change:
  - In `build_parser()`, keep `-p`/`--preset` using `choices=[stock.value for stock in FilmStock]` and `default=FilmStock.KODACHROME.value`, and set `metavar="PRESET"` with concise help text `"Film stock preset (default: %(default)s; run --list-presets to see all stocks by decade)."` so `--help` stays clean while validating all 17 flat slugs.
  - Update `_print_presets()` to reuse `presets_by_decade()` from `super8.models`, compute dynamic slug column width `max(len(stock.value) for stock in FilmStock)`, and print chronological decade headings (`1920s`, `1930s`, ..., `2010s`) with each stock indented beneath its decade showing slug, `({preset.name})`, `[default]` for `FilmStock.KODACHROME`, and `preset.description`.
- Acceptance:
  - [x] `super8 --list-presets` groups all 17 stocks chronologically under all 10 decade headings (`1920s`–`2010s`) with aligned slugs and `[default]` on `kodachrome` only.
  - [x] `PYTHONPATH=src uv run python -S -m super8 --list-presets` exits 0 with zero third-party imports.
- Verification: `PYTHONPATH=src uv run python -S -m super8 --list-presets && uv run super8 --help && uv run mypy src/super8/cli.py` — expected: exit 0, chronological decade sections with 17 stocks, readable `--help`, mypy clean.
- Rollback: `git checkout -- src/super8/cli.py`

### S2 — Expand CLI tests for decade-grouped listing and new film stocks

- Depends on: S1
- Files:
  - `tests/test_cli.py` (modify) — `test_help_and_version_and_list_presets` and new CLI stock tests
- Change:
  - Update `test_help_and_version_and_list_presets` (or add a dedicated test) to verify `--list-presets` renders all 10 `FilmDecade` headings in strict chronological order, places every `FilmStock` under its exact `preset.decade` section with its display name, and marks only `kodachrome` as `[default]`.
  - Add a `--dry-run` matrix test verifying `main([str(sample_clip), "--preset", stock.value, "--dry-run"]) == 0` for all 17 `FilmStock` members and rejecting an unknown preset slug cleanly.
  - Add a short end-to-end CLI render test (e.g. `480p`, `--preview-seconds 0.3`, `--preset nitrate` or `--preset vision3_500t`) proving a new decade stock renders playable H.264 output via `super8` CLI.
- Acceptance:
  - [x] All CLI tests pass and would fail if a decade heading were out of order, a stock were placed in the wrong decade, or any of the 17 stocks failed CLI parsing/dry-run.
- Verification: `uv run pytest tests/test_cli.py` — expected: all CLI tests pass.
- Rollback: `git checkout -- tests/test_cli.py`

### S3 — Update `README.md` with the expanded decade/stock catalog and run full checks

- Depends on: S1, S2
- Files:
  - `README.md` (modify) — `## Film Stock Presets`, `## CLI Options` (`-p`, `--preset` row), and brief stock reference in `## Local Web UI`
- Change:
  - Replace the 3-row `## Film Stock Presets` table with a clean Decade / Preset / Stock / Character table covering all 17 stocks chronologically from `1920s` through `2010s` (marking `kodachrome` as `*(default)*`), matching `STOCK_PRESETS` names and descriptions.
  - Update the `-p`, `--preset PRESET` row in `## CLI Options` to match `uv run super8 --help` (referencing `--list-presets` for all 17 stocks across the 1920s–2010s).
  - Update the `super8-ui` bullet mentioning the 3 stock names so it accurately references the expanded 1920s–2010s catalog without claiming features not yet built until P3.
- Acceptance:
  - [x] Every `FilmDecade` (`1920s`–`2010s`) and every `FilmStock` slug + display name in `STOCK_PRESETS` appears accurately in `README.md`.
  - [x] Full repository standards suite passes cleanly.
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — expected: exit 0, all checks and tests pass.
- Rollback: `git checkout -- README.md`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D3 | Groups `super8 --list-presets` chronologically by decade, verifies all 17 flat `--preset` slugs in CLI tests, and updates `README.md` to match CLI output. | A1, A2, A3 |
| D5 | Verifies zero-dependency core CLI (`PYTHONPATH=src uv run python -S`), format, lint, strict mypy, and full test suite pass cleanly after P2. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L2 | `uv run python -S` skips editable `.pth` files so stdlib-only import checks require `PYTHONPATH=src`. | Applied in A4 and S1 verification (`PYTHONPATH=src uv run python -S -m super8 --list-presets`). |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 10. Deviations and working notes

None yet.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: P2 worker subagent (prior session) implemented S1–S3; coordinator verified and closed out in the resumed session.
- Result: `super8 --list-presets` now lists all 17 film stocks under chronological decade headings (1920s–2010s), `--preset` accepts every stock with a concise `--help`, and the README documents the full catalog.
- Proof: `PYTHONPATH=src uv run python -S -m super8 --list-presets` prints 10 decade sections with 17 aligned stocks and `[default]` only on `kodachrome`; full suite `171 passed`.
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run: `PYTHONPATH=src uv run python -S -m super8 --list-presets` (exit 0); `uv run super8 --help` (shows `-p, --preset PRESET`); `uv run pytest tests/test_cli.py` (29 passed); A3 README assertion script (exit 0); `uv run ruff format --check .` (42 files formatted), `uv run ruff check .` (clean), `uv run mypy src tests` (23 files clean), `uv run pytest` (171 passed, 1 expected warning)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `tests/test_cli.py::test_help_and_version_and_list_presets` asserts decade order == `FilmDecade`, each stock under its `preset.decade`, single aligned `(` column, `[default]` only on `kodachrome`, `--preset PRESET` in help; manual `--list-presets` output shows 10 decades / 17 stocks |
| A2 | met | `tests/test_cli.py::test_cli_preset_dry_run_accepts_all_stocks_and_rejects_unknown` (17 stocks dry-run exit 0, `unknown_stock` exits 2 with "invalid choice"); `tests/test_cli.py::test_cli_new_decade_stock_renders_end_to_end` (`nitrate` 640x480 H.264) — `uv run pytest tests/test_cli.py` 29 passed |
| A3 | met | README assertion script (all `FilmDecade` values and every `` `slug` `` + `preset.name` present) exit 0; `README.md` CLI Options row `-p`, `--preset PRESET` matches `--help` |
| A4 | met | `PYTHONPATH=src uv run python -S -m super8 --list-presets` exit 0; ruff format/check clean, mypy clean (23 files), `uv run pytest` 171 passed |
| D3 (master) | met | Same evidence as A1–A3: decade-grouped `--list-presets`, 17 flat `--preset` slugs tested, README matches CLI output |
| D5 (master) | met | After P2: `uv run ruff format --check .` (42 files), `uv run ruff check .` clean, `uv run mypy src tests` clean, `uv run pytest` 171 passed (final D5 sweep remains for P3) |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|

None.

**Master updates written:** D3 checked in master; resume brief advanced to P3.
**Next-phase updates written:** none required (L2 already affects P3).
**Remaining work and handoff:** None for P2. P3 (Web Studio decade filter UI and swatch metadata) is next.
