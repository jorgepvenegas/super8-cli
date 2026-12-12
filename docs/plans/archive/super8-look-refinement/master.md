# Master Plan — Super 8 Look Refinement

- Plan ID: `super8-look-refinement`
- Master version: 7
- Status: complete
- Created: 2026-12-12
- Source: https://github.com/jorgepvenegas/super8-cli/issues/2
- Size: large
- Mode: yolo
- Mode authorized by: user, 2026-12-12
- Owner: coordinator
- Plan directory: `docs/plans/archive/super8-look-refinement`
- Branch: `plan/super8-look-refinement`
- History: per-phase

> Agents read this file and the current phase plan. Humans read the generated `progress.md`.

## 1. Objective

Give `super8` CLI and `super8-ui` local studio users authentic, configurable Super 8 film refinement—ergonomic output resolution presets (`480p`, `720p`, `1080p`) with resolution-invariant optical scaling, calibrated stock/halation/gate-sprocket proportions, opt-in procedural film wear (sparse dust specks and intermittent vertical emulsion scratches with zero overhead when off), and opt-in start/end splice flash transitions—100% procedural via FFmpeg with zero external assets and a strictly zero-dependency core CLI.

## 2. Goal flow

A user-visible flow for the approving human. Use three to six nodes; no code symbols, phase IDs, or internal component names.

```mermaid
flowchart LR
    A["Digital video clip<br/>fixed 720p look without organic wear"] --> B["Choose resolution & look<br/>480p/720p/1080p and calibrated stock"]
    B --> C["Optionally enable reel artifacts<br/>procedural dust, scratches, and splice flashes"]
    C --> D["Preview or render in CLI or Web Studio<br/>copy reproducible commands or export MP4"]
    D --> E["Authentic Super 8 MP4<br/>consistent optical texture, synced audio, zero external assets"]
```

## 3. Definition of done

- [x] D1 — Resolution presets (`480p`, `720p` default, `1080p`) work across `crop`, `pillarbox`, and `original` aspect modes with verified even dimensions (`640x480`, `960x720`, `1440x1080` for 4:3; short-edge cap `480`/`720`/`1080` for `original`) and proportionally scaled spatial filters (`halation_radius`, `weave_amplitude`, `unsharp`), while keeping `RenderOptions` backwards compatible (`960x720` default) — verify: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k resolution`
- [x] D2 — Film stock presets (`kodachrome`, `ektachrome`, `trix`), halation expressions, and rounded-gate/sprocket border proportions are calibrated to physical Super 8 geometry while preserving stock separation and strict `trix` monochrome neutrality — verify: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py`
- [x] D3 — Opt-in procedural film wear (`--wear 0.0..1.0`, default `0.0`) renders lightweight, deterministic sparse dust specks and intermittent vertical emulsion scratches when `> 0.0`, emits zero wear filter nodes when `0.0`, and preserves strict monochrome neutrality on `trix` — verify: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k wear`
- [x] D4 — Opt-in splice flash transitions (`--splice-flash none|start|end|both`, default `none`) produce brief overexposure light-leak flashes (warm white/amber on color stocks, neutral white on `trix`) at clip boundaries without breaking clip duration, audio sync, or mid-clip still preview scrubbing — verify: `uv run pytest tests/test_models.py tests/test_filtergraph.py tests/test_render_integration.py -k splice_flash`
- [x] D5 — Core `super8` CLI exposes `--resolution`, `--wear`, and `--splice-flash` with full validation, end-to-end FFmpeg integration coverage, and updated `README.md` matching `super8 --help` — verify: `uv run pytest tests/test_cli.py tests/test_render_integration.py && uv run super8 --help`
- [x] D6 — Local web studio (`super8-ui`) exposes `resolution`, `wear`, and `splice_flash` in FastAPI schemas, `/api/presets`, CLI/`--dry-run` command builders, static UI controls, and web API/UI tests while keeping core `super8` CLI strictly zero-dependency — verify: `uv run pytest tests/test_web_api.py tests/test_web_ui.py tests/test_ui_launcher.py`
- [x] D7 — Format, lint, strict mypy, and full test suite pass cleanly — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `pyproject.toml` and `README.md` |
| Format | `uv run ruff format --check .` |
| Lint | `uv run ruff check .` |
| Type check | `uv run mypy src tests` |
| Tests | `uv run pytest` |
| Project rules | Keep core `super8` modules (`src/super8/*.py` outside `src/super8/web/`) strictly stdlib-only with zero third-party runtime imports (`[project].dependencies = []`). Avoid per-frame full-frame `geq` expressions for procedural wear or flashes. Reuse `build_filter_complex`, `build_ffmpeg_command`, and `resolve_output_dimensions` across CLI and web UI without duplicating filtergraph logic. |

## 5. Non-goals

- External video/image overlay files, PNG/MOV grain packs, or `.cube` LUT files
- Multi-clip timeline stitching or transitions between distinct input video files
- Frame-line vertical roll animations during splice flashes (user selected pure warm white/amber light-leak flash; neutral white on `trix`)
- Heavy frontend build toolchains or third-party JS frameworks in `super8-ui`

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | [Issue #2](https://github.com/jorgepvenegas/super8-cli/issues/2) read 2026-12-12 + intake answers | Source: GitHub issue #2. Problem: v1 filtergraph is fixed at 720p default with no resolution preset flag, no organic film dust/scratches, no clip boundary splice flashes, and uncalibrated v1 proportions. Decisions: A1 single `--wear 0.0..1.0` (default `0.0`); A2 `--splice-flash {none,start,end,both}` (default `none`, warm white/amber light-leak, neutral white on `trix`); A3 include `super8-ui` backend/UI integration; A4 Yolo mode authorized by user. Size: large (4 phases). |
| Domain models | `src/super8/models.py:14-203`, `src/super8/__init__.py:1-45` | `RenderOptions` defaults to `width=960, height=720`, `FilmStock`, `AudioMode`, `AspectMode`. `StockPreset` defines color balance, grain, halation, vignette, and weave parameters. |
| Filtergraph engine | `src/super8/filtergraph.py:26-384` | `resolve_output_dimensions` already caps short edge to `options.height` in `original` mode. Spatial filters (`weave_amplitude`, `unsharp=5:5:-0.35:5:5:-0.20`, `halation_radius`) are currently fixed to 720p pixel values. `_build_border_mask_chain` runs `geq` strictly once (`d=1:r=1,trim=end_frame=1`). `build_preview_frame_command` seeks with `-ss timestamp` before `-i`, resetting filtergraph `t` to `0`. |
| CLI & pipeline | `src/super8/cli.py:19-221`, `src/super8/pipeline.py:48-118` | `cli.py` maps argparse flags directly into `RenderOptions`; `pipeline.py` probes media and passes `MediaInfo` to `build_ffmpeg_command` and `build_preview_frame_command`. |
| Web studio (`super8-ui`) | `src/super8/web/schemas.py:20-53`, `src/super8/web/jobs.py:60-92`, `src/super8/web/app.py:143-165`, `src/super8/web/static/index.html:245-318`, `src/super8/web/static/app.js:4-112` | `RenderSettingsModel` uses `ConfigDict(extra="forbid")`, converts to `RenderOptions`, and `build_cli_command` builds matching `super8` CLI flags. |
| Baseline | `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest` (2026-12-12) | Clean pass on `main` (`59af723`): 32 files formatted, ruff clean, mypy clean across 23 files, 114 tests passed in 18.66s (1 expected StarletteDeprecationWarning for httpx), FFmpeg 9.0.2 on PATH. |

**Assumptions:** No local real-footage media files are present in the repository; visual calibration in P1 will tune parameters against physical Super 8 film gate geometry (5.79x4.01 mm frame, 0.91x1.14 mm centered left sprocket) and verify visual/color behavior with deterministic FFmpeg test patterns and pixel assertions while preserving existing test contracts. FFmpeg 9.0.2 on PATH supports `drawbox`, `noise`, `eq`, `lutyuv`/`lutrgb`, `gblur`, and `blend` with `enable=` and `eval=frame` expressions (verified in P1/P2 integration tests).
**Unknowns:** Exact FFmpeg expression syntax for fast, sparse procedural dust specks without full-frame `geq` will be verified directly against FFmpeg 9.0.2 in P2.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Resolution Presets, Spatial Scaling, and Visual Calibration | Add 480p/720p/1080p resolution presets, proportional spatial filter scaling, and calibrated stock/halation/border proportions with tests. | none | done | [plan](phases/01-resolution-presets-spatial-scaling-and-visual-calibration/plan.md) |
| P2 | Procedural Film Wear and Splice Flash Transitions | Add opt-in procedural dust/scratch wear (zero overhead at 0.0) and start/end splice flashes preserving duration, audio sync, and Tri-X neutrality. | P1 | done | [plan](phases/02-procedural-film-wear-and-splice-flash-transitions/plan.md) |
| P3 | CLI Flags, End-to-End Integration Tests, and Docs | Expose --resolution, --wear, and --splice-flash in super8 CLI with end-to-end FFmpeg integration tests and updated README matching --help. | P2 | done | [plan](phases/03-cli-flags-end-to-end-integration-tests-and-docs/plan.md) |
| P4 | Local Web Studio Integration | Expose resolution, wear, and splice-flash controls in super8-ui backend, CLI builder, and static UI while keeping core CLI zero-dependency. | P3 | done | [plan](phases/04-local-web-studio-integration/plan.md) |

Status: `planned`, `ready` (approved), `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
Keep later phases `planned` until their plan is written. Write each plan with `add-phase --outline` then `write-plan` just before the phase starts, and stop for approval unless the master records `Mode: yolo`. `Parallel safe: yes` in a phase plan allows intentional work before its dependencies finish.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-12 | Add `Resolution` StrEnum (`480p`, `720p`, `1080p`) mapping to `(640, 480)`, `(960, 720)`, `(1440, 1080)` while keeping `RenderOptions.width` / `RenderOptions.height` (default `960x720`) as canonical dimensions and exposing helpers `dimensions_for_resolution` / `resolution_for_dimensions`. | Keeps `RenderOptions` 100% backwards-compatible with v1 callers and tests, avoids contradictory resolution vs width/height fields, and automatically drives `original` aspect short-edge capping via `options.height`. | all |
| C2 | 2026-12-12 | Scale spatial filter parameters (`halation_radius`, `weave_amplitude`, `unsharp` matrix size, and P2 scratch thickness) proportionally by `spatial_scale = min(target_w, target_h) / 720.0` relative to the 720p baseline. | Ensures 480p, 720p, and 1080p renders—including portrait 9:16 and landscape 16:9 clips in `original` aspect mode—share identical perceived optical texture while keeping 720p scale at exactly `1.0`. | P1, P2 |
| C3 | 2026-12-12 | Expose procedural wear as a single opt-in `wear: float = 0.0` (`0.0..1.0`, CLI `--wear`) controlling sparse dust specks and intermittent vertical emulsion scratches together, emitting zero extra filter nodes when `wear == 0.0`. | Matches intake decision A1, preserves v1 default output and zero runtime overhead when disabled, and keeps CLI/UI controls concise. | P2, P3, P4 |
| C4 | 2026-12-12 | Expose splice flashes as `SpliceFlashMode` StrEnum (`none`, `start`, `end`, `both`, default `none`, CLI `--splice-flash`) rendering warm white/amber light-leak overexposure on color stocks and neutral white on `trix`, with `timestamp_offset` support for single-frame preview seeking. | Matches intake decision A2, preserves `trix` monochrome neutrality, keeps clip duration and audio sync untouched, and prevents mid-clip still previews (`-ss timestamp`) from falsely showing the `t=0` head flash. | P2, P3, P4 |
| C5 | 2026-12-12 | Expose `resolution`, `wear`, and `splice_flash` in `super8-ui` (`RenderSettingsModel`, `/api/presets`, `build_cli_command`, and static HTML/JS controls) while keeping core `super8` CLI strictly zero-dependency. | Matches intake decision A3 so CLI and local Web Studio stay in feature parity without compromising zero-dependency core packaging. | P4 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-12 | P1 | P1 | Basing _build_border_mask_chain margins and sprocket sizing on min(width, height) with physical Super 8 1.14/0.91 ratio preserves perforation shape across 4:3, 16:9, and vertical 9:16 frames. | note | Applied in P1 filtergraph calibration; no plan change required. | applied |
| L2 | 2026-12-12 | P2 | P2 | Placing splice-flash eq=brightness before the stepped tinted drawbox wash bands prevents brightness lift from clipping warm amber tint to pure white on color stocks while keeping Tri-X neutral. | note | Applied in P2 filtergraph implementation and verified in integration tests. | applied |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`. Statuses: `open`, `applied`, `superseded`, `wontfix`.
`Affects` is `all`, one phase, or a list/range such as `P3–P5`. A `ready`, `in_progress`, or `done` phase must list every affecting row in `Prior discoveries applied`.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|
| R1 | Procedural dust/scratch FFmpeg filter expressions must avoid per-frame full-frame `geq` overhead and stay deterministic and chroma-neutral on `trix`. | coordinator | P2 | resolved |
| R2 | Tail splice flash requires knowing effective clip duration (accounting for `preview_start` and `preview_seconds`); must degrade safely when `media_info` is `None` or duration is `0.0`. | coordinator | P2 | resolved |

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | addressed | A1, A2, A3, A4 | 86a88f7 | [report](phases/01-resolution-presets-spatial-scaling-and-visual-calibration/plan.md) |
| P2 | 2026-12-12 | addressed | A1, A2, A3, A4, A5 | 81e855f | [report](phases/02-procedural-film-wear-and-splice-flash-transitions/plan.md) |
| P3 | 2026-12-12 | addressed | A1, A2, A3, A4 | 70a5f69 | [report](phases/03-cli-flags-end-to-end-integration-tests-and-docs/plan.md) |
| P4 | 2026-12-12 | addressed | A1, A2, A3, A4 | 420a1f3 | [report](phases/04-local-web-studio-integration/plan.md) |

## 12. Resume brief

- Current phase: none
- Last verdict: addressed
- Next action: Condense per-phase history (`--plans keep`), archive completed plan files, and update draft PR #6 title and body.
- Open decisions: none
- PR: https://github.com/jorgepvenegas/super8-cli/pull/6
- Last updated: 2026-12-12
