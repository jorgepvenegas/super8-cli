# Phase P4 — Local Web Studio Integration

- Plan ID: `super8-look-refinement`
- Phase: P4
- Plan version: 1
- Validated against master version: 7
- Status: in_progress
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: pending
- Implementation mode: subagent
- Implemented by: p4-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P3
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Expose `resolution`, `wear`, and `splice_flash` across the local web studio (`super8-ui`) backend schemas, `/api/presets` metadata, CLI/`--dry-run` command builder, and static single-page UI with automated API/UI test coverage and updated `README.md` web studio docs, while keeping the core `super8` CLI strictly zero-dependency and completing the final master definition-of-done sweep.

## 2. Scope

In scope:
- Add `resolution` (`Resolution`, default `720p`), `wear` (`0.0..1.0`, default `0.0`), and `splice_flash` (`SpliceFlashMode`, default `none`) to `RenderSettingsModel` and `to_render_options` in `src/super8/web/schemas.py`
- Expose `resolutions`, `wear_range`, and `splice_flash_modes` in `GET /api/presets` in `src/super8/web/app.py`
- Emit `--resolution`, `--wear`, and `--splice-flash` flags when non-default in `build_cli_command` in `src/super8/web/jobs.py`
- Add Resolution selector (`#resolution-select`), Film Wear slider (`#wear-slider` / `#wear-value`), and Splice Flash selector (`#splice-flash-select`) in `src/super8/web/static/index.html` and wire them in `src/super8/web/static/app.js` (including updating `nextOriginalKey` with `state.settings.resolution` so changing resolution refreshes the aspect-matched original frame)
- Update `tests/test_web_api.py`, `tests/test_web_ui.py`, and the `Local Web UI (super8-ui)` section of `README.md`

Out of scope:
- Core engine or CLI changes (`src/super8/models.py`, `src/super8/filtergraph.py`, `src/super8/cli.py` already completed in P1–P3)
- Third-party JS frameworks, CSS preprocessors, CDN links, or new Python dependencies
- Multi-clip web UI batch queue or remote hosting features

## 3. Phase acceptance criteria

- [x] A1 — `RenderSettingsModel` validates `resolution` (`480p`/`720p`/`1080p`, default `720p`), `wear` (`0.0..1.0`, default `0.0`), and `splice_flash` (`none`/`start`/`end`/`both`, default `none`), maps them cleanly to `RenderOptions`, `/api/presets` exposes their defaults and options, and `build_cli_command` generates valid `super8` CLI flags parsed identically by `super8.cli.build_parser()` — verify: `uv run pytest tests/test_web_api.py`
- [x] A2 — Static UI (`index.html` and `app.js`) exposes `#resolution-select`, `#wear-slider` (`#wear-value`), and `#splice-flash-select`, passes DOM ID / API route / XSS hygiene / JS syntax checks, refreshes aspect-matched original frames when `resolution` changes, and renders non-default `resolution`/`wear`/`splice_flash` previews and full MP4 downloads end-to-end — verify: `uv run pytest tests/test_web_ui.py`
- [x] A3 — Core `super8` CLI remains strictly zero-dependency (`[project].dependencies = []`, zero third-party imports in core `src/super8/*.py`), and `README.md` documents the new `super8-ui` controls accurately — verify: `uv run pytest tests/test_ui_launcher.py tests/test_web_api.py -k "core_modules or launcher"`
- [x] A4 — Final master definition-of-done sweep (`D1..D7`) and all repository standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, full `pytest`) pass cleanly — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Changing `resolution` in the web UI reuses a cached `"original"` still frame at the previous resolution, breaking split-slider alignment | Medium | Medium | Include `state.settings.resolution` in `nextOriginalKey` inside `refreshPreviewFrames()` in `src/super8/web/static/app.js`. |
| New `app.js` syntax fails JavaScriptCore (`jsc`) check or introduces an unmapped DOM ID | Low | Low | `tests/test_web_ui.py` validates every `getElementById(...)` against `index.html` and runs `node --check` / `jsc` syntax validation automatically. |
| `test_live_uvicorn_http_smoke` in `tests/test_ui_launcher.py` fails inside restricted loopback sandboxes | Low | Medium | Run full `uv run pytest` and verify all launcher tests pass cleanly in this workspace (baseline passed 114/114 without issue). |

## 5. Entry conditions

- [x] P1 (`f293328`), P2 (`40148d2`), and P3 (`b422ed0`) are closed (`done`) and branch `plan/super8-look-refinement` is clean with 161 tests passing — verify: `git status --short && uv run pytest -q`
- [x] Phase plan revalidated against current master version (v7)
- [x] User approved this phase plan (yolo authorization recorded in master) — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Expose `resolution`, `wear`, and `splice_flash` in `super8.web` backend schemas, presets, and CLI builder

- Depends on: none
- Files:
  - `src/super8/web/schemas.py` (modify) — add `resolution: Resolution = Resolution.R720P`, `wear: float = Field(default=0.0, ge=0.0, le=1.0, allow_inf_nan=False)`, and `splice_flash: SpliceFlashMode = SpliceFlashMode.NONE` to `RenderSettingsModel`; map `resolution` via `dimensions_for_resolution` plus `wear` and `splice_flash` in `to_render_options`
  - `src/super8/web/app.py` (modify) — expose `resolutions`, `wear_range`, and `splice_flash_modes` in `GET /api/presets` response `options`
  - `src/super8/web/jobs.py` (modify) — emit `--resolution`, `--wear`, and `--splice-flash` in `build_cli_command` when non-default (using `resolution_for_dimensions(options.width, options.height)`)
- Change:
  - In `RenderSettingsModel.to_render_options`: compute `width, height = dimensions_for_resolution(self.resolution)` and pass `width=width, height=height, wear=self.wear, splice_flash=self.splice_flash` to `RenderOptions`.
  - In `GET /api/presets`: add `"resolutions": [member.value for member in Resolution]`, `"wear_range": {"min": 0.0, "max": 1.0, "step": 0.05}`, and `"splice_flash_modes": [member.value for member in SpliceFlashMode]`.
  - In `build_cli_command`: emit `--resolution` with the preset string when `resolution_for_dimensions(options.width, options.height)` is a non-default `Resolution`; emit `--wear` with the formatted float when `not math.isclose(options.wear, _DEFAULT_OPTIONS.wear, abs_tol=1e-9)`; emit `--splice-flash` with the mode string when `options.splice_flash is not _DEFAULT_OPTIONS.splice_flash`.
- Acceptance:
  - [x] `/api/presets` returns `resolution: "720p"`, `wear: 0.0`, `splice_flash: "none"` in `defaults` and valid choice/range metadata in `options`
  - [x] `/api/preview-frame`, `/api/preview-clip`, `/api/command`, and `/api/render` accept and validate `resolution`, `wear`, and `splice_flash` and reject invalid values with 422
  - [x] `build_cli_command` emits flags accepted by `super8.cli.build_parser()` and omits them when at default values
- Verification: `uv run pytest tests/test_web_api.py` — result: `10 passed, 1 warning in 3.29s` (and `11 passed` after S3 expansion)
- Rollback: `git checkout -- src/super8/web/schemas.py src/super8/web/app.py src/super8/web/jobs.py`

### S2 — Add Resolution, Film Wear, and Splice Flash controls to the static Web UI

- Depends on: S1
- Files:
  - `src/super8/web/static/index.html` (modify) — add `#resolution-select` (`480p`, `720p` selected, `1080p`), `#wear-slider` + `#wear-value` (`0`..`1`, step `0.05`, value `0`), and `#splice-flash-select` (`none`, `start`, `end`, `both`) inside the `Camera & Lab Controls` panel
  - `src/super8/web/static/app.js` (modify) — add `resolution`, `wear`, `splice_flash` to `FALLBACK_DEFAULTS`, `el`, `buildRenderSettingsPayload`, `syncControlsFromState`, and input/change listeners; include `state.settings.resolution` in `nextOriginalKey` inside `refreshPreviewFrames`
- Change:
  - Keep all controls consistent with existing studio styling (no external URLs, no `innerHTML`/`outerHTML`/`insertAdjacentHTML`).
  - Wire `#resolution-select`, `#wear-slider` (updating `#wear-value` to `.toFixed(2)`), and `#splice-flash-select` to `onSettingsChanged({ visualFrame: true })` so live still previews, output dimension pill, and reproducible CLI/FFmpeg commands stay synchronized.
  - Ensure `nextOriginalKey` includes `${state.settings.resolution}` so switching between `480p`/`720p`/`1080p` re-fetches the aspect-matched original frame at matching dimensions.
- Acceptance:
  - [x] `index.html` includes `#resolution-select`, `#wear-slider`, `#wear-value`, and `#splice-flash-select` with exact backend option values
  - [x] `app.js` passes syntax check, DOM ID check, API route parity check, and XSS hygiene check
- Verification: `uv run pytest tests/test_web_ui.py` — result: `4 passed, 1 warning in 1.81s`
- Rollback: `git checkout -- src/super8/web/static/index.html src/super8/web/static/app.js`

### S3 — Expand web API/UI tests, update `README.md`, and run final DoD sweep

- Depends on: S1, S2
- Files:
  - `tests/test_web_api.py` (modify) — assert new `/api/presets` defaults/options, invalid `resolution`/`wear`/`splice_flash` 422 rejections, `/api/command` CLI flag parity with `build_parser()` for `resolution`, `wear`, and `splice_flash`, and `/api/preview-frame` + `/api/render` at non-default resolution (e.g., `480p`) with wear and splice flash
  - `tests/test_web_ui.py` (modify) — assert `#resolution-select`, `#wear-slider`, `#splice-flash-select` IDs and select options exist in `index.html`, verify `resolution` is included in `nextOriginalKey` / `app.js`, and exercise non-default `resolution`, `wear`, and `splice_flash` in `test_end_to_end_ui_session_workflow`
  - `README.md` (modify) — update the `Local Web UI (super8-ui)` bullet list to mention tuning `resolution`, `wear`, and `splice-flash` alongside existing controls
- Change:
  - Add targeted behavioral assertions without duplicating existing tests.
  - Run the complete verification suite for all master DoD items `D1..D7` and confirm zero errors across format, lint, strict mypy, and full `pytest`.
- Acceptance:
  - [x] `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py` passes cleanly
  - [x] All master DoD verification commands (`D1..D7`) pass cleanly
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: `38 files already formatted`, ruff clean, `mypy` clean in 23 source files, `162 passed, 1 warning in 28.51s`
- Rollback: `git checkout -- tests/test_web_api.py tests/test_web_ui.py README.md`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Final verification sweep confirms resolution presets and spatial scaling remain passing end-to-end (delivered in P1). | A4 |
| D2 | Final verification sweep confirms calibrated stocks, halation, and border proportions remain passing end-to-end (delivered in P1). | A4 |
| D3 | Final verification sweep confirms procedural film wear remains passing end-to-end (delivered in P2). | A4 |
| D4 | Final verification sweep confirms splice flash transitions remain passing end-to-end (delivered in P2). | A4 |
| D5 | Final verification sweep confirms core CLI flags and README remain passing end-to-end (delivered in P3). | A4 |
| D6 | Exposes `resolution`, `wear`, and `splice_flash` across `super8-ui` backend schemas, `/api/presets`, CLI command builder, static UI, tests, and web README while keeping core CLI zero-dependency. | A1, A2, A3 |
| D7 | Runs and proves format, lint, strict mypy, and full test suite pass cleanly across the complete repository. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| None | No prior discovery ledger entries affect P4 (`L1` affects P1; `L2` affects P2). | Proceeding directly with P4 Web Studio integration using P1–P3 interfaces. |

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
- Session: p4-worker
- Result: Local Web Studio (`super8-ui`) now exposes `resolution`, `wear`, and `splice_flash` across FastAPI schemas, `/api/presets`, reproducible CLI/FFmpeg builders, static darkroom controls, README docs, and end-to-end API/UI tests with zero third-party dependencies in the core CLI.
- Proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (`38 files already formatted`, ruff clean, mypy clean across 23 files, `162 passed, 1 warning in 28.51s`), along with all targeted DoD commands `D1..D7`.
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run:
  - Baseline: `git status --short && uv run pytest -q` → clean branch `plan/super8-look-refinement`, `161 passed, 1 warning in 27.76s`
  - S1: `uv run pytest tests/test_web_api.py` → `10 passed, 1 warning in 3.29s`
  - S2: `uv run pytest tests/test_web_ui.py` → `4 passed, 1 warning in 1.81s`
  - D6 / web suite: `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py` → `22 passed, 1 warning in 5.91s`
  - A3: `uv run pytest tests/test_ui_launcher.py tests/test_web_api.py -k "core_modules or launcher"` → `8 passed, 10 deselected, 1 warning in 0.58s`
  - D1: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution` → `20 passed, 81 deselected in 1.53s`
  - D2: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py` → `101 passed in 13.44s`
  - D3: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k wear` → `11 passed, 90 deselected in 1.40s`
  - D4: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k splice_flash` → `8 passed, 93 deselected in 2.79s`
  - D5: `uv run pytest tests/test_cli.py tests/test_render_integration.py && uv run super8 --help` → `40 passed in 21.58s` and `--help` matches `README.md`
  - D7 / A4: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` → `38 files already formatted`, `All checks passed!`, `Success: no issues found in 23 source files`, `162 passed, 1 warning in 28.51s`

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_web_api.py` (11/11 passed): validates `/api/presets` defaults/options, 422 rejection for invalid `resolution`/`wear`/`splice_flash`, CLI flag parity with `super8.cli.build_parser()`, and `480p` + wear + splice-flash renders. |
| A2 | met | `uv run pytest tests/test_web_ui.py` (4/4 passed): verifies `#resolution-select`, `#wear-slider`, `#wear-value`, `#splice-flash-select`, `nextOriginalKey` resolution cache key, JS syntax, DOM ID/API route parity, XSS hygiene, and 480p end-to-end UI workflow. |
| A3 | met | `uv run pytest tests/test_ui_launcher.py tests/test_web_api.py -k "core_modules or launcher"` (8/8 passed): confirms core `src/super8/*.py` modules have zero third-party imports; `README.md` updated for new `super8-ui` controls. |
| A4 | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed cleanly (`162 passed, 1 warning in 28.51s`). |
| D1 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution` → `20 passed, 81 deselected in 1.53s`. |
| D2 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py` → `101 passed in 13.44s`. |
| D3 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k wear` → `11 passed, 90 deselected in 1.40s`. |
| D4 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k splice_flash` → `8 passed, 93 deselected in 2.79s`. |
| D5 (master) | met | `uv run pytest tests/test_cli.py tests/test_render_integration.py && uv run super8 --help` → `40 passed in 21.58s` and `--help` displays `--resolution`, `--wear`, and `--splice-flash` matching `README.md`. |
| D6 (master) | met | `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py` → `22 passed, 1 warning in 5.91s`; core `src/super8/*.py` remains strictly zero-dependency. |
| D7 (master) | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` → `38 files already formatted`, `All checks passed!`, `Success: no issues found in 23 source files`, `162 passed, 1 warning in 28.51s`. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| None | No unexpected discoveries during P4 implementation. | note | P4 | None required. |

**Master updates written:** none (coordinator owns master.md closeout)
**Next-phase updates written:** none (final phase)
**Remaining work and handoff:** None; ready for coordinator `record-commit` and `close`.
