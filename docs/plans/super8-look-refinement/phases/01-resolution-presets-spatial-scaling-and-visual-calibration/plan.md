# Phase P1 — Resolution Presets, Spatial Scaling, and Visual Calibration

- Plan ID: `super8-look-refinement`
- Phase: P1
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: f293328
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

Add ergonomic output resolution presets (`480p`, `720p`, `1080p`) to the domain model, scale spatial filter parameters (`halation_radius`, `weave_amplitude`, `unsharp`) proportionally to output short edge relative to 720p, and calibrate stock presets, halation curves, and rounded-gate/sprocket proportions to physical Super 8 geometry—verified by unit and real FFmpeg integration tests.

## 2. Scope

In scope:
- `Resolution` StrEnum (`480p`, `720p`, `1080p`) and dimension helpers (`dimensions_for_resolution`, `resolution_for_dimensions`) in `src/super8/models.py` and re-exported in `src/super8/__init__.py`
- Proportional spatial scaling helper (`min(target_w, target_h) / 720.0`) applied to `weave_amplitude`, `halation_radius`, and `unsharp` filter parameters in `src/super8/filtergraph.py`
- Calibration of `StockPreset` parameters in `src/super8/models.py` and halation/border mask proportions in `src/super8/filtergraph.py` against physical Super 8 film gate geometry (5.79x4.01 mm aperture, 0.91x1.14 mm centered left sprocket)
- Unit tests in `tests/test_models.py` and `tests/test_filtergraph.py` plus real FFmpeg resolution/calibration tests in `tests/test_render_integration.py`

Out of scope:
- Procedural wear (`--wear`) and splice flash (`--splice-flash`) implementation (P2)
- CLI flag parsing (`--resolution`, `--wear`, `--splice-flash`) and `README.md` updates (P3)
- Web studio (`super8-ui`) backend or frontend changes (P4)
- Any work discovered outside this scope; report it as a discovery rather than implementing it

## 3. Phase acceptance criteria

- [x] A1 — `Resolution` enum (`480p`, `720p`, `1080p`) and helpers map `480p -> (640, 480)`, `720p -> (960, 720)`, `1080p -> (1440, 1080)` with round-trip lookup and keep `RenderOptions()` default at `(960, 720)` — verify: `uv run pytest tests/test_models.py`
- [x] A2 — `resolve_output_dimensions` and `build_filter_complex` produce verified even dimensions across `480p`, `720p`, and `1080p` in `crop`, `pillarbox`, and `original` aspect modes (including landscape 16:9 and portrait 9:16), and scale `halation_radius`, `weave_amplitude`, and `unsharp` proportionally by `min(target_w, target_h) / 720.0` (exact `1.0x` at 720p) — verify: `uv run pytest tests/test_filtergraph.py -k resolution`
- [x] A3 — Calibrated `StockPreset` curves, halation thresholds, and rounded-gate/sprocket border proportions render cleanly in real FFmpeg at `480p`, `720p`, and `1080p`, preserving stock differentiation, dark corners, bright left sprocket, and strict `trix` monochrome neutrality (RGB spread <= 8) — verify: `uv run pytest tests/test_render_integration.py`
- [x] A4 — Repository standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, full `pytest`) pass with zero errors and core `super8` modules remain strictly stdlib-only — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Changing `unsharp` matrix size or `StockPreset` values breaks existing hardcoded filtergraph unit test assertions | Medium | Low | Inspect `tests/test_models.py`, `tests/test_filtergraph.py`, and `tests/test_render_integration.py` carefully; keep 720p baseline matrix `5:5` and preserve all documented invariants (e.g., `grain_strength` ordering, Tri-X RGB spread <= 8, sprocket pixel probe positions). |
| Very small `480p` or small `original` clips produce invalid `gblur` sigma or even `unsharp` kernel size | Low | Medium | Clamp scaled `halation_radius` to `>= 0.5` and ensure `unsharp` matrix size is an odd integer clamped to `[3, 13]` (3 at 480p, 5 at 720p, 7 at 1080p). |
| Sprocket geometry refinement moves the perforation away from existing integration test probe `(30, 360)` at `960x720` | Low | Low | Verify exact sprocket bounds `(sx0..sx1, sy0..sy1)` contain `(30, 360)` at `960x720` and corners `(5,5)/(954,5)/(5,714)/(954,714)` remain dark matte. |

## 5. Entry conditions

- [x] Clean working tree on branch `plan/super8-look-refinement` with baseline 114 tests passing — verify: `git branch --show-current && uv run pytest` (verified: `plan/super8-look-refinement`, 114 passed in 19.15s)
- [x] Phase plan revalidated against current master version (v5)
- [x] User approved this phase plan (yolo authorization recorded in master) — verify: `Approved by` is set and status is `ready` (promoted to `in_progress` by coordinator prior to spawn)

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Add `Resolution` enum, helpers, and calibrated `StockPreset` tuning in `models.py`

- Depends on: none
- Files:
  - `src/super8/models.py` (modify) — add `Resolution` StrEnum (`R480P = "480p"`, `R720P = "720p"`, `R1080P = "1080p"`), `RESOLUTION_DIMENSIONS`, `dimensions_for_resolution`, `resolution_for_dimensions`; audit and refine `StockPreset` values for Kodachrome 40, Ektachrome 100D, and Tri-X 7266
  - `src/super8/__init__.py` (modify) — export `Resolution`, `dimensions_for_resolution`, and `resolution_for_dimensions` in `__all__`
- Change:
  - Add `Resolution(StrEnum)` with values `"480p"`, `"720p"`, `"1080p"` and `dimensions` property (or `RESOLUTION_DIMENSIONS` mapping: `480p -> (640, 480)`, `720p -> (960, 720)`, `1080p -> (1440, 1080)`).
  - Add `dimensions_for_resolution(resolution: Resolution | str) -> tuple[int, int]` (validating string inputs and raising `InvalidOptionError` on unknown values) and `resolution_for_dimensions(width: int, height: int) -> Resolution | None`.
  - Keep `RenderOptions.width = 960` and `RenderOptions.height = 720` defaults unchanged for backwards compatibility.
  - Calibrate `StockPreset` color balance, contrast/gamma, halation strength/radius, grain strength, and vignette angle for richer Kodachrome warm reds/ambers, cleaner cool Ektachrome shadows/cyans, and crisp high-contrast Tri-X monochrome while preserving grain ordering (Ektachrome finest, Kodachrome medium, Tri-X strongest), Tri-X contrast higher than Kodachrome, and `trix.saturation == 0.0`.
- Acceptance:
  - [x] `dimensions_for_resolution` resolves `"480p"`, `"720p"`, `"1080p"` (case-insensitive) to `(640, 480)`, `(960, 720)`, `(1440, 1080)` and raises `InvalidOptionError` for invalid names
  - [x] `resolution_for_dimensions` maps standard pairs back to `Resolution` and returns `None` for custom dimensions
  - [x] `RenderOptions()` default remains `960x720` and all stock preset invariants hold
- Verification: `uv run pytest tests/test_models.py` — result: 25 passed in 0.02s (after S1), 30 passed in 0.02s (after S3)
- Rollback: `git checkout -- src/super8/models.py src/super8/__init__.py`

### S2 — Implement proportional spatial scaling and calibrated halation/border proportions in `filtergraph.py`

- Depends on: S1
- Files:
  - `src/super8/filtergraph.py` (modify) — add spatial scaling helper (`_spatial_scale(width, height)`), scale `weave_amplitude`, `halation_radius`, and `unsharp` parameters, refine halation LUT and rounded-gate/sprocket proportions
- Change:
  - Add `_spatial_scale(width: int, height: int) -> float` returning `min(width, height) / 720.0` (so 720p in 4:3, 16:9, or 9:16 is `1.0`, 480p is `0.6667`, 1080p is `1.5`).
  - Scale `weave_amp = max(0.0, preset.weave_amplitude * scale)` in `_build_framing_filters` so gate weave amplitude scales linearly with resolution.
  - Scale `halation_sigma = max(0.5, preset.halation_radius * scale)` for `gblur=sigma=...` when halation is enabled.
  - Add `_build_unsharp_filter(scale: float) -> str` choosing odd matrix size clamped to `[3, 13]` (`3` at 480p, `5` at 720p, `7` at 1080p) with calibrated vintage optical softening amounts (`-0.35` luma / `-0.20` chroma at 720p).
  - Refine `_build_halation_lut` thresholds/slopes for natural warm red/amber highlight bloom on color stocks and clean luma-only bloom on monochrome `trix`.
  - Calibrate `_build_border_mask_chain` gate margins, corner radius, and left sprocket dimensions/placement against physical Super 8 geometry (5.79x4.01 mm gate, 0.91x1.14 mm centered left perforation, slightly refined matte edge feathering) while ensuring corners and left matte remain dark and the sprocket remains cleanly illuminated across `480p`, `720p`, and `1080p` (including pixel probes at `960x720`).
- Acceptance:
  - [x] `build_filter_complex` produces proportionally smaller `halation_radius`, `weave_amplitude`, and `unsharp` matrix at `480p` and proportionally larger values at `1080p` compared to `720p`, with identical scale factor across 4:3, 16:9, and 9:16 at the same resolution tier
  - [x] `_build_border_mask_chain` stays single-frame (`d=1:r=1,trim=end_frame=1`) and produces valid RGBA masks at `480p`, `720p`, `1080p`, and `original` aspect ratios
  - [x] Monochrome `trix` output remains strictly chroma-neutral
- Verification: `uv run pytest tests/test_filtergraph.py` — result: 28 passed (with 9 integration tests, 37 passed in 7.43s after S2); 42 passed after S3 (`-k resolution`: 14 passed in 0.02s)
- Rollback: `git checkout -- src/super8/filtergraph.py`

### S3 — Add resolution, spatial scaling, and calibration unit & FFmpeg integration tests

- Depends on: S1, S2
- Files:
  - `tests/test_models.py` (modify) — add unit tests for `Resolution`, `dimensions_for_resolution`, `resolution_for_dimensions`, and invalid resolution error handling
  - `tests/test_filtergraph.py` (modify) — add unit tests verifying even output dimensions across `480p`/`720p`/`1080p` x `crop`/`pillarbox`/`original` (landscape & portrait) and proportional scaling of `halation_radius`, `weave_amplitude`, and `unsharp`
  - `tests/test_render_integration.py` (modify) — add real FFmpeg integration tests rendering `480p` and `1080p` clips across aspect modes, verifying probed even dimensions, dark gate corners, illuminated left sprocket at non-720p resolution, and `trix` monochrome neutrality
- Change:
  - Add targeted behavioral tests in `tests/test_models.py`, `tests/test_filtergraph.py`, and `tests/test_render_integration.py`. Keep integration clips short (`0.3s`–`0.4s` preview slice) so the test suite stays fast.
  - Ensure any existing assertions that checked exact pre-calibration `grain_strength` or `pad` literals still match or are updated only if a calibrated parameter changed intentionally (document any intentional update in Deviations).
- Acceptance:
  - [x] New resolution tests verify `480p` (`640x480`), `720p` (`960x720`), and `1080p` (`1440x1080`) for 4:3 and short-edge caps `480`/`720`/`1080` for `original`
  - [x] Real FFmpeg renders at `480p` and `1080p` succeed and probe to exact expected even dimensions
  - [x] `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passes cleanly
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: 35 files formatted, ruff clean, mypy clean across 23 files, 135 passed in 20.06s
- Rollback: `git checkout -- tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Adds `Resolution` presets and proportional spatial scaling across `480p`/`720p`/`1080p` and all aspect modes while keeping `RenderOptions` backwards compatible. | A1, A2 |
| D2 | Calibrates `StockPreset` curves, halation LUT, and physical Super 8 gate/sprocket proportions with unit and real FFmpeg verification. | A3 |
| D7 | Verifies format, lint, strict mypy, and full test suite pass cleanly after P1 changes. | A4 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | Basing `_build_border_mask_chain` margins and sprocket sizing on `min(width, height)` with physical Super 8 `1.14 / 0.91` ratio preserves perforation shape across 4:3, 16:9, and vertical 9:16 frames. | Applied during S2 border mask calibration in P1; verified across 480p, 720p, 1080p, and original aspect modes. |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy src tests`, `uv run pytest`

## 10. Deviations and working notes

None — all steps (S1, S2, S3) implemented as planned; all pre-existing assertions remained valid without weakening or rewriting.

## 11. Closeout

Fill at the end of every implementation session. Set `Implemented by` and `Implemented at` before `close`.

- Date: 2026-12-12
- Session: p1-worker
- Result: Added `480p`/`720p`/`1080p` resolution presets, resolution-invariant spatial filter scaling (`min(width, height) / 720.0`), and calibrated stock curves, halation LUTs, and physical Super 8 gate/sprocket proportions with full unit and real FFmpeg verification.
- Proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution && uv run pytest` exited 0 (35 files formatted, ruff clean, mypy clean across 23 files, 20 resolution tests passed, 135 total tests passed).
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run: `uv run pytest tests/test_models.py` (30 passed); `uv run pytest tests/test_filtergraph.py -k resolution` (14 passed); `uv run pytest tests/test_render_integration.py` (11 passed); `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution` (20 passed); `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (all clean, 135 passed in 20.06s).

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_models.py` — 30 passed (`Resolution` enum, `dimensions_for_resolution`, `resolution_for_dimensions`, invalid resolution errors, `RenderOptions()` default `960x720`). |
| A2 | met | `uv run pytest tests/test_filtergraph.py -k resolution` — 14 passed (verified even dimensions across `480p`/`720p`/`1080p` x `crop`/`pillarbox`/`original` for 4:3, 16:9, 9:16; proportional scaling of `gblur=sigma`, weave amplitude, and odd `unsharp` matrix 3/5/7). |
| A3 | met | `uv run pytest tests/test_render_integration.py` — 11 passed (real FFmpeg renders at `480p`, `720p`, `1080p` and `original` aspect; verified dark corners, illuminated left sprocket at 480p/720p/1080p, Kodachrome vs Ektachrome warmth separation, and Tri-X RGB spread <= 8). |
| A4 | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — 35 files formatted, ruff clean, mypy clean across 23 files, 135 passed (including `test_core_modules_outside_web_have_no_third_party_imports`). |
| D1 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution` — 20 passed; `RenderOptions` default `(960, 720)` preserved. |
| D2 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py` — 83 passed (calibrated stocks, halation LUT, and physical `1.14 / 0.91` Super 8 sprocket geometry). |
| D7 (master) | met | Standards pass cleanly after P1 (`ruff format --check .`, `ruff check .`, `mypy src tests`, 135 `pytest` tests); final full-plan verification remains open through P4. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P1-D1 | v1 `_build_border_mask_chain` derived sprocket width from frame `width` and height from frame `height`, distorting the perforation to ~3:1 on 4:3 and ~7.3:1 on 9:16; basing gate/sprocket dimensions on `min(width, height)` with the physical Super 8 `1.14 / 0.91` ratio keeps perforation shape consistent across 4:3, 16:9, and 9:16. | note | P1 | Documented in P1 closeout; no plan change required. |

**Master updates written:** none (coordinator owns `master.md`)
**Next-phase updates written:** none (P2 plan not yet written)
**Remaining work and handoff:** P1 is implemented, verified, committed, and pushed on `plan/super8-look-refinement`. Coordinator to record the commit hash, close P1, update `master.md`, and plan P2 (Procedural Film Wear and Splice Flash Transitions).
