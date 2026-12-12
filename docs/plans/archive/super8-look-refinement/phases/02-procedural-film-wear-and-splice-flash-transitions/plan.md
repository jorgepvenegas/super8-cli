# Phase P2 — Procedural Film Wear and Splice Flash Transitions

- Plan ID: `super8-look-refinement`
- Phase: P2
- Plan version: 1
- Validated against master version: 7
- Status: done
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: 81e855f
- Implementation mode: subagent
- Implemented by: p2-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P1
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Add opt-in procedural film wear (`wear: 0.0..1.0`, default `0.0`) producing lightweight sparse dust specks and intermittent drifting vertical emulsion scratches with zero filtergraph overhead when disabled, and opt-in head/tail splice flash transitions (`splice_flash: none|start|end|both`, default `none`) producing warm white/amber light-leak flashes (neutral white on `trix`) without breaking clip duration, audio sync, or single-frame preview scrubbing.

## 2. Scope

In scope:
- `SpliceFlashMode` StrEnum (`none`, `start`, `end`, `both`) and validated `wear: float = 0.0` / `splice_flash: SpliceFlashMode = SpliceFlashMode.NONE` fields on `RenderOptions` in `src/super8/models.py`, re-exported in `src/super8/__init__.py`
- Lightweight, deterministic, zero-external-asset procedural wear filter builder (sparse transient dust/hair specks + intermittent vertical emulsion scratches, zero `geq`, zero extra nodes when `wear == 0.0`, strictly achromatic) in `src/super8/filtergraph.py`
- Opt-in start/end splice flash transition filter builder (warm white/amber light-leak on color stocks, neutral white on `trix`, zero extra nodes when `none`, duration-aware tail window, `timestamp_offset` support in `build_filter_complex` and `build_preview_frame_command`) in `src/super8/filtergraph.py`
- Unit tests in `tests/test_models.py` and `tests/test_filtergraph.py` plus real FFmpeg integration tests in `tests/test_render_integration.py`

Out of scope:
- CLI flags (`--resolution`, `--wear`, `--splice-flash`) and `README.md` updates (P3)
- Local Web Studio (`super8-ui`) schemas, command builder, and UI controls (P4)
- Frame-line vertical roll animations during splice flashes (explicit non-goal per intake decision A2)
- External image/video overlay assets or per-frame full-frame `geq` expressions

## 3. Phase acceptance criteria

- [x] A1 — `SpliceFlashMode` (`none`, `start`, `end`, `both`) and `RenderOptions(wear=..., splice_flash=...)` default to `wear=0.0` and `splice_flash=SpliceFlashMode.NONE`, validate bounds (`0.0 <= wear <= 1.0`, non-bool, finite; valid `SpliceFlashMode`), and raise `InvalidOptionError` on invalid inputs — verify: `uv run pytest tests/test_models.py`
- [x] A2 — When `wear == 0.0` and `splice_flash is SpliceFlashMode.NONE`, `build_filter_complex` emits zero wear/flash filter nodes (zero runtime overhead); when `wear > 0.0`, it emits deterministic, resolution-scaled, non-`geq` dust speck and vertical scratch filters that scale with `wear` — verify: `uv run pytest tests/test_filtergraph.py -k "wear or splice_flash"`
- [x] A3 — Real FFmpeg renders with `wear > 0.0` produce valid H.264 MP4s with observable frame differences vs `wear == 0.0` while keeping `trix` strictly monochrome (RGB spread <= 8) — verify: `uv run pytest tests/test_render_integration.py -k wear`
- [x] A4 — Real FFmpeg renders with `splice_flash` (`start`, `end`, `both`) produce visibly brighter overexposed boundary frames compared to mid-clip frames, preserve clip duration and audio sync, preserve warm amber tint on color stocks and strict monochrome neutrality on `trix`, and respect `timestamp_offset` during mid-clip single-frame preview renders — verify: `uv run pytest tests/test_render_integration.py -k splice_flash`
- [x] A5 — Repository standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, full `pytest`) pass cleanly and core `super8` modules remain strictly stdlib-only — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| FFmpeg `drawbox` `x`/`y` options are init-time constants, not per-frame `t` expressions | High | Medium | Verified via `ffmpeg -h filter=drawbox`: use timeline `enable=` expressions across staggered scratch lanes and transient dust/hair `drawbox` primitives so scratches drift intermittently and specks appear transiently without `geq` or invalid expressions. |
| Tail splice flash when `media_info` is `None` or duration is `0.0` or clip is preview-sliced | Medium | Medium | Compute effective clip duration from `media_info.duration`, `preview_start`, and `preview_seconds` (for full renders) or `media_info.duration` (for single-frame preview); omit tail window safely when duration is unknown or `<= 0.0`. |
| Single-frame preview (`-ss timestamp`) resets filtergraph `t` to `0`, falsely triggering a head flash when scrubbing mid-clip | Medium | High | Pass `timestamp_offset=timestamp` from `build_preview_frame_command` to `build_filter_complex` so flash/wear time expressions evaluate against `t + timestamp_offset` while producing identical graphs when `wear == 0.0` and `splice_flash is NONE`. |
| Warm amber splice flash tint leaking chroma into `trix` monochrome output | Low | High | Branch on `preset.monochrome`: use neutral white (`0xFFFFFF`) on `trix` and warm white/amber (`0xFFF4DC` / `0xFFD896`) on color stocks; assert RGB spread <= 8 in real FFmpeg integration tests. |

## 5. Entry conditions

- [x] P1 is closed (`done`, commit `86a88f7`) and branch `plan/super8-look-refinement` is clean with 135 tests passing — verify: `git status --short && uv run pytest -q` (verified: clean working tree on `plan/super8-look-refinement`, 135 passed)
- [x] Phase plan revalidated against current master version (v6)
- [x] User approved this phase plan (yolo authorization recorded in master) — verify: `Approved by` is set and status is `ready` (approved `user (yolo)` on `2026-12-12`, moved to `in_progress` by coordinator)

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Add `SpliceFlashMode` and `wear` / `splice_flash` fields to `RenderOptions`

- Depends on: none
- Files:
  - `src/super8/models.py` (modify) — add `SpliceFlashMode` StrEnum (`NONE = "none"`, `START = "start"`, `END = "end"`, `BOTH = "both"`), add `wear: float = 0.0` and `splice_flash: SpliceFlashMode = SpliceFlashMode.NONE` fields and `__post_init__` validation on `RenderOptions`
  - `src/super8/__init__.py` (modify) — re-export `SpliceFlashMode` in `__all__`
- Change:
  - Define `SpliceFlashMode(StrEnum)` with `"none"`, `"start"`, `"end"`, `"both"`.
  - Add `wear: float = 0.0` and `splice_flash: SpliceFlashMode = SpliceFlashMode.NONE` to `RenderOptions`.
  - Validate in `RenderOptions.__post_init__`: `wear` must not be `bool`, must be finite (`math.isfinite`), and must satisfy `0.0 <= self.wear <= 1.0` (raising `InvalidOptionError` with `"wear"`); `splice_flash` must be a `SpliceFlashMode` instance (raising `InvalidOptionError` with `"splice_flash"`).
  - Export `SpliceFlashMode` from `src/super8/__init__.py`.
- Acceptance:
  - [x] `RenderOptions()` defaults to `wear=0.0` and `splice_flash=SpliceFlashMode.NONE`
  - [x] Out-of-range/non-finite/bool `wear` values and non-enum `splice_flash` values raise `InvalidOptionError`
- Verification: `uv run pytest tests/test_models.py` — result: `30 passed in 0.02s` (pre-S3), `43 passed in 0.02s` (post-S3)
- Rollback: `git checkout -- src/super8/models.py src/super8/__init__.py`

### S2 — Implement procedural film wear and splice flash filters in `filtergraph.py`

- Depends on: S1
- Files:
  - `src/super8/filtergraph.py` (modify) — add `_build_wear_filters`, `_build_splice_flash_filters`, `_effective_clip_duration`, and wire them into `build_filter_complex` and `build_preview_frame_command` (with `timestamp_offset`)
- Change:
  - Add helper `_time_expr(timestamp_offset: float) -> str` returning `"t"` when `timestamp_offset <= 0.0` else `f"(t+{timestamp_offset:g})"`.
  - Add `_build_wear_filters(options: RenderOptions, width: int, height: int, *, scale: float, timestamp_offset: float = 0.0) -> list[str]`:
    - Return `[]` immediately when `options.wear == 0.0` (zero extra filter nodes, zero overhead).
    - When `options.wear > 0.0`, emit deterministic, strictly achromatic (`white@alpha` / `black@alpha`), resolution-scaled (`scale`) `drawbox` filters with timeline `enable=` expressions (no `geq`):
      - Intermittent drifting vertical hairline scratches: staggered thin vertical `drawbox` lanes (`w=max(1, round(1.4 * scale))`, full height) with periodic `enable=` windows that step across nearby horizontal positions, scaling opacity and active window count/duty with `options.wear`.
      - Sparse transient dust specks and tiny hair slivers: small `drawbox` particles (2–6px scaled by `scale`, bright and dark emulsion artifacts) appearing in brief 1–2 frame periodic bursts across non-harmonic intervals and varied positions inside the image area, scaling speck count and opacity with `options.wear`.
    - Place wear filters in `post_halation` (before the rounded film gate border overlay so dust/scratches stay inside the projected film frame).
  - Add `_effective_clip_duration(options: RenderOptions, media_info: MediaInfo | None, *, full_clip: bool = False) -> float | None`:
    - When `full_clip` is True (single-frame preview seeking into the full source clip), return `media_info.duration` if `media_info` is present and `media_info.duration > 0.0`, else `None`.
    - Otherwise (video render), account for `options.preview_start` and `options.preview_seconds`: if `media_info` has `duration > 0.0`, compute `remaining = max(0.0, media_info.duration - options.preview_start)` and cap by `options.preview_seconds` when set; else fall back to `options.preview_seconds` if set, else `None`.
  - Add `_build_splice_flash_filters(options: RenderOptions, preset: StockPreset, *, clip_duration: float | None, timestamp_offset: float = 0.0) -> list[str]`:
    - Return `[]` immediately when `options.splice_flash is SpliceFlashMode.NONE`.
    - Use a brief flash window (`~0.28s`, clamped to at most half the clip duration when very short and known) at clip head (`START` or `BOTH`) and/or clip tail (`END` or `BOTH`, when `clip_duration` is known and `> 0.0`).
    - Render the overexposure flash with lightweight `eq=brightness=...:eval=frame` plus stepped full-frame `drawbox=x=0:y=0:w=iw:h=ih:t=fill:color=...:enable=...` layers:
      - Color stocks (`not preset.monochrome`): warm white-to-amber gradient (`0xFFF4DC` peak fading through `0xFFD998` to `0xFFC06E`).
      - Monochrome (`preset.monochrome`, `trix`): pure neutral white (`0xFFFFFF`) so RGB spread stays `<= 8`.
    - Place splice flash filters in `post_halation` before the rounded border overlay so the flash illuminates the projected frame without breaking gate matte corners or clip duration/audio sync.
  - Update `build_filter_complex(..., timestamp_offset: float = 0.0, full_clip_duration: bool = False)` (keyword-only optional params with backwards-compatible defaults) and update `build_preview_frame_command` to pass `timestamp_offset=timestamp, full_clip_duration=True`. Verify that when `wear == 0.0` and `splice_flash is SpliceFlashMode.NONE`, `build_filter_complex` output is unchanged.
- Acceptance:
  - [x] `wear=0.0` and `splice_flash=NONE` emit zero `drawbox` filters and zero splice-flash `eq` expressions
  - [x] `wear > 0.0` emits deterministic non-`geq` `drawbox` dust/scratch filters whose count/opacity increase with `wear` and scale cleanly with resolution
  - [x] `splice_flash` emits head/tail boundary overexposure filters matching `START`, `END`, `BOTH` with neutral white on `trix` and warm amber on color stocks, and degrades safely when `media_info` is `None`
  - [x] `build_preview_frame_command` passes `timestamp_offset=timestamp` so mid-clip previews do not falsely show the `t=0` head flash
- Verification: `uv run pytest tests/test_filtergraph.py` — result: `42 passed in 0.46s` (pre-S3), `45 passed` (post-S3)
- Rollback: `git checkout -- src/super8/filtergraph.py`

### S3 — Add unit and real FFmpeg integration tests for wear and splice flashes

- Depends on: S1, S2
- Files:
  - `tests/test_models.py` (modify) — add validation tests for `SpliceFlashMode` and `RenderOptions.wear` / `RenderOptions.splice_flash` (defaults, boundaries, invalid values)
  - `tests/test_filtergraph.py` (modify) — add unit tests for wear zero-overhead vs active filtergraph, determinism, `wear` intensity scaling, `splice_flash` modes (`none`/`start`/`end`/`both`), missing-duration fallback, monochrome neutrality in expressions, and `build_preview_frame_command` timestamp offset handling
  - `tests/test_render_integration.py` (modify) — add real FFmpeg integration tests for:
    - `wear > 0.0` vs `wear == 0.0` producing valid H.264 output with observable pixel difference and strict `trix` monochrome neutrality (RGB spread `<= 8`)
    - `splice_flash` (`start`, `end`, `both`) producing visibly brighter boundary frames vs mid-clip frames, preserving clip duration and audio sync, warm color tint on `kodachrome` vs strict neutral monochrome on `trix`, and mid-clip `render_preview_frame` not showing head flash
- Change:
  - Write focused behavioral tests decoding start, mid-clip, and tail frames via FFmpeg to prove visible wear artifacts, overexposure flashes, duration/audio preservation, and `trix` chroma neutrality.
- Acceptance:
  - [x] `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k "wear or splice_flash"` passes cleanly
  - [x] `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passes with zero errors
- Verification: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` — result: 36 files formatted, ruff clean, mypy clean across 23 files, 153 passed in 23.94s
- Rollback: `git checkout -- tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py`

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D3 | Implements opt-in procedural film wear (`0.0..1.0`, zero overhead when `0.0`, non-`geq`, deterministic, `trix`-neutral) with unit and real FFmpeg tests. | A1, A2, A3 |
| D4 | Implements opt-in start/end splice flash transitions (`none`/`start`/`end`/`both`, warm color vs neutral `trix`, duration/audio preserved, preview-timestamp aware) with unit and real FFmpeg tests. | A1, A2, A4 |
| D7 | Verifies repository format, lint, strict mypy, and full test suite pass cleanly after P2 changes. | A5 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L2 | Placing splice-flash `eq=brightness` before the stepped tinted `drawbox` wash bands prevents brightness lift from clipping warm amber tint to pure white on color stocks while keeping Tri-X neutral. | Applied in P2 S2 `_build_splice_flash_filters` and verified in S3 Kodachrome warmth and Tri-X neutrality tests. |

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
- Session: p2-worker
- Result: Added opt-in procedural film wear (`wear: 0.0..1.0`) and head/tail splice flash transitions (`SpliceFlashMode`) with zero filtergraph overhead when disabled, full Tri-X monochrome neutrality, preview timestamp offset handling, and unit plus real FFmpeg integration coverage.
- Proof: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` passed (36 files formatted, ruff clean, mypy clean across 23 files, 153 passed in 23.94s), including `11 passed` for `-k wear` and `8 passed` for `-k splice_flash`.
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run:
  - `uv run pytest tests/test_models.py -q` -> `43 passed in 0.02s`
  - `uv run pytest tests/test_filtergraph.py -k "wear or splice_flash" -q` -> `3 passed, 42 deselected in 0.01s`
  - `uv run pytest tests/test_render_integration.py -k wear -q` -> `1 passed, 12 deselected in 1.37s`
  - `uv run pytest tests/test_render_integration.py -k splice_flash -q` -> `1 passed, 12 deselected in 2.78s`
  - `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k wear` -> `11 passed, 90 deselected in 1.46s`
  - `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k splice_flash` -> `8 passed, 93 deselected in 2.79s`
  - `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` -> 36 files formatted, ruff clean, mypy clean (23 files), 153 passed in 23.94s; AST check confirmed all `src/super8/*.py` core modules remain strictly stdlib-only.

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run pytest tests/test_models.py -q` -> `43 passed in 0.02s`; verified `SpliceFlashMode` enum, defaults (`wear=0.0`, `splice_flash=NONE`), boundary values, and `InvalidOptionError` on invalid inputs. |
| A2 | met | `uv run pytest tests/test_filtergraph.py -k "wear or splice_flash" -q` -> `3 passed`; verified zero wear/flash nodes when disabled, deterministic non-`geq` resolution-scaled achromatic `drawbox` wear scaling with `wear`, splice flash modes/fallbacks, and `timestamp_offset` handling. |
| A3 | met | `uv run pytest tests/test_render_integration.py -k wear -q` -> `1 passed in 1.37s`; verified real FFmpeg H.264 render with sparse observable frame differences vs `wear=0.0`, dark border corners, and Tri-X RGB spread `<= 8`. |
| A4 | met | `uv run pytest tests/test_render_integration.py -k splice_flash -q` -> `1 passed in 2.78s`; verified visibly brighter boundary frames for `START`/`END`/`BOTH`, preserved ~2.0s duration and AAC vintage audio, warm amber tint on Kodachrome, Tri-X RGB spread `<= 8`, and mid-clip `render_preview_frame` respecting `timestamp_offset`. |
| A5 | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` -> clean pass (36 files formatted, ruff clean, mypy clean across 23 files, 153 passed); AST import check verified core `src/super8/*.py` modules are strictly stdlib-only. |
| D3 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k wear` -> `11 passed in 1.46s`. |
| D4 (master) | met | `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k splice_flash` -> `8 passed in 2.79s`. |
| D7 (master) | met | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` -> all checks clean, 153 passed. |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P2-D1 | Placing splice-flash `eq=brightness=...:eval=frame` before the stepped tinted `drawbox` wash layers prevents the brightness lift from clipping the warm amber color cast (`0xFFF4DC` / `0xFFD998` / `0xFFC06E`) to pure white on color stocks while keeping `trix` (`0xFFFFFF`) strictly chroma-neutral. | note | P2 | Documented in `src/super8/filtergraph.py` comment and verified by Kodachrome warmth and Tri-X neutrality assertions in `tests/test_render_integration.py`. |

**Master updates written:** pending (coordinator)
**Next-phase updates written:** none
**Remaining work and handoff:** Ready for coordinator `record-commit` and `close`, then P3 (CLI flags `--resolution`, `--wear`, `--splice-flash`, CLI integration tests, and `README.md` updates).
