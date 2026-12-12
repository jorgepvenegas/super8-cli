# Master Plan — Super 8 Local Web UI

- Plan ID: `super8-web-ui`
- Master version: 8
- Status: complete
- Created: 2026-12-12
- Source: https://github.com/jorgepvenegas/super8-cli/issues/4
- Size: large
- Mode: yolo
- Mode authorized by: user, 2026-12-12
- Owner: coordinator
- Plan directory: `docs/plans/archive/super8-web-ui`
- Branch: `plan/super8-web-ui`
- History: per-phase

`Status` is one of `draft`, `active`, `complete`, or `blocked`. `approve` sets `active`; `close` sets `complete` when every phase is done.

`Mode` is `standard` or `yolo`. In `yolo` mode the user authorizes the coordinator to approve and implement every phase without further review; it still never merges, deploys, or marks the PR ready. `Mode authorized by` records `<user>, <date>` and is required for `yolo`.

`History` is `per-phase` or `keep`. `per-phase` lets the condense gate rebuild the branch as one commit per phase before review. `keep` disables condensing and preserves every planning and closeout commit.

## 1. Objective

Give `super8` users an interactive local web studio launched via `super8-ui` on `127.0.0.1` so they can load a local video clip, tune Super 8 film stock presets and overrides visually with near-instant before/after preview frames and short playable preview clips, copy the equivalent `super8` CLI or `--dry-run` FFmpeg command, and render/download full Super 8 MP4 videos—all powered by the existing `super8` engine while keeping the core `super8` CLI strictly zero-dependency.

## 2. Goal flow

A high-level view of the user-visible outcome for the person approving phases. Keep it to the main path and avoid implementation detail.

```mermaid
flowchart LR
    A["Local video clip<br/>trial-and-error CLI flags"] --> B["Launch local web studio<br/>drop clip & inspect metadata"]
    B --> C["Tune Super 8 look<br/>stock, fps, grain, aspect, border, audio"]
    C --> D["Compare live previews<br/>before/after still & short preview clip"]
    D --> E["Export or script<br/>download full MP4 or copy CLI command"]
```

## 3. Definition of done

- [x] D1 — Core `super8` CLI remains zero-dependency (`[project].dependencies = []`) and runs without the optional `ui` extra, while `[project.optional-dependencies].ui` declares `fastapi`, `uvicorn`, and `python-multipart` — verify: `uv run --no-sync python -c "import tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']" && uv run --no-sync pytest tests/test_cli.py`
- [x] D2 — Single-frame preview (styled and aspect-matched original) and short preview clip rendering reuse `super8.filtergraph.build_filter_complex` and `super8.pipeline.render_video` with no duplicated filtergraph logic — verify: `uv run --no-sync pytest tests/test_filtergraph.py tests/test_web_api.py`
- [x] D3 — Local FastAPI backend exposes `/api/presets`, `/api/probe`, `/api/preview-frame`, `/api/preview-clip`, `/api/command`, and async `/api/render` + `/api/jobs/{job_id}` + download, with streaming uploads, input/path validation, and temporary workspace cleanup — verify: `uv run --no-sync pytest tests/test_web_api.py`
- [x] D4 — Self-contained static single-page web UI (HTML/CSS/JS served directly by the Python package, no frontend build toolchain) provides drag-and-drop upload, stock cards, parameter controls (`fps`, `grain`, `aspect`, `border`, `audio`, `crf`), timestamp scrubber, before/after split still preview, short preview MP4 player, copyable CLI and `--dry-run` FFmpeg commands, and full MP4 render/download with actionable FFmpeg error banners — verify: `uv run --no-sync pytest tests/test_web_ui.py`
- [x] D5 — Dedicated `super8-ui` entrypoint binds to `127.0.0.1` by default (with `--host`, `--port`, `--no-open`), reports an actionable install hint when `[ui]` dependencies are missing, and leaves core `super8` CLI parsing unchanged — verify: `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py && uv run --no-sync super8-ui --help`
- [x] D6 — Format, lint, strict mypy, and full test suite pass and `README.md` documents optional `[ui]` installation and `super8-ui` usage — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `pyproject.toml` and `README.md` |
| Format | `uv run --no-sync ruff format --check .` |
| Lint | `uv run --no-sync ruff check .` |
| Type check | `uv run --no-sync mypy src tests` |
| Tests | `uv run --no-sync pytest` |
| Project rules | Keep core `super8` modules (`src/super8/*.py` outside `src/super8/web/`) strictly stdlib-only with zero third-party runtime imports. Never duplicate FFmpeg filtergraph logic; reuse `build_filter_complex`, `build_ffmpeg_command`, `probe_media`, and `render_video`. Keep `[tool.ruff] extend-exclude = [".agents", ".pi"]` intact. |

## 5. Non-goals

- Multi-clip batch queue in the web UI (explicitly deferred to a follow-up issue per intake decision A3)
- Cloud hosting, user accounts, authentication, remote public exposure, or multi-tenant deployment
- Non-linear video editing (cutting, multi-track timelines, transitions, titles, audio tracks)
- Heavy frontend build toolchains (Node/npm/Vite/React bundling)

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | [Issue #4](https://github.com/jorgepvenegas/super8-cli/issues/4) read 2026-12-12 + intake answers | Source: GitHub issue #4. Problem: dialing in film stock, grain, aspect, border, and audio via CLI requires trial-and-error. Outcome: local web UI (`super8-ui` on `127.0.0.1`) with live before/after frame preview, playable short preview clip, copyable CLI/`--dry-run` commands, and async MP4 export. Decisions: FastAPI + Uvicorn + python-multipart in `[ui]` extra; dedicated `super8-ui` entrypoint; single-clip v1 studio (no batch queue). Size: large (3 phases). |
| Core engine | `src/super8/models.py:14-203`, `src/super8/filtergraph.py:25-317`, `src/super8/pipeline.py:25-52`, `src/super8/ffmpeg.py:18-216` | Cleanly separated from CLI parsing. `build_filter_complex` handles framing, grading, halation, grain, flicker, vignette, border, and vintage audio. No single-frame preview helper exists yet. |
| Core CLI & packaging | `src/super8/cli.py:19-221`, `pyproject.toml:1-40` | `super8` takes positional `inputs`; `dependencies = []`; dev group has `mypy`, `pytest`, `ruff`. Python `>=3.11`, `.python-version` pinned to `3.13`. |
| Baseline | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` (2026-12-12) | Clean pass on `main` (`9145799`): 19 files formatted, ruff clean, mypy clean across 14 files, 86 tests passed in 12.98s. |

**Assumptions:** End users have `ffmpeg` and `ffprobe` on `PATH` and install the optional UI dependencies via `uv sync --extra ui` (or `pip install 'super8[ui]'`). Local `ffmpeg` supports `-frames:v 1` MJPEG output with the existing `-filter_complex` graph (verified in P1 integration tests).
**Unknowns:** Installing the new `[ui]` optional dependencies (`fastapi`, `uvicorn`, `python-multipart`) and `httpx` dev dependency via `uv sync --extra ui` requires PyPI network access during P1 setup; will verify exact versions and mypy strict compatibility in P1.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Preview Frame Engine and Local Web Backend API | Single-frame preview helper reusing build_filter_complex, optional [ui] FastAPI/Uvicorn backend bound to 127.0.0.1 with streaming upload, temp workspace cleanup, presets/probe/preview-frame/preview-clip/command/async render API endpoints, and automated tests. | none | done | [plan](phases/01-preview-frame-engine-and-local-web-backend-api/plan.md) |
| P2 | Interactive Local Web UI | Self-contained static single-page web UI served by the local backend with drag-and-drop upload, film stock selector, Super 8 parameter controls, timestamp scrubber, before/after split still preview, short preview clip player, copyable CLI and FFmpeg dry-run commands, and async MP4 render and download. | P1 | done | [plan](phases/02-interactive-local-web-ui/plan.md) |
| P3 | UI Launcher, Core Isolation, and Docs | Dedicated super8-ui launcher with host/port/browser options and actionable missing-extra error handling, verified zero-dependency core super8 CLI isolation, end-to-end verification, and updated README.md documentation. | P2 | done | [plan](phases/03-ui-launcher-core-isolation-and-docs/plan.md) |

Status: `planned`, `ready`, `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
`ready` means the user has explicitly approved that phase plan. A written plan is not `ready` until it passes the approval gate. Later phases may stay as outlines; add them with `add-phase --outline`, then write the plan with `write-plan` just before the phase starts and stop for approval, unless the master records `Mode: yolo`.

A phase plan with `Parallel safe: yes` may be approved before its dependencies are done. Use it only for phases the master explicitly marks independent.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-12 | Place web UI dependencies (`fastapi`, `uvicorn`, `python-multipart`) in `[project.optional-dependencies].ui` (plus `httpx` in `dev` for FastAPI `TestClient`), keeping `[project].dependencies = []`. | Preserves zero-dependency core `super8` CLI while giving the web backend typed validation, streaming multipart uploads, and clean HTTP Range media responses. | all |
| C2 | 2026-12-12 | Use a dedicated `super8-ui` script entrypoint (bound to `127.0.0.1` by default) instead of adding subcommands to `super8`. | Keeps `super8 INPUTS` positional argument parsing 100% backward-compatible and isolates optional web imports from core CLI startup. | P1, P3 |
| C3 | 2026-12-12 | Scope v1 web UI to a single-clip interactive studio served as static HTML/CSS/JS directly from `src/super8/web/static/` with no frontend build toolchain. | Keeps UX focused, packaging simple inside the Python wheel, and defers multi-clip batch queue cleanly to a follow-up issue. | P1, P2, P3 |
| C4 | 2026-12-12 | Align before/after preview frames by framing the `"original"` frame with the same aspect/dimensions (`resolve_output_dimensions` + aspect crop/pillarbox/original without Super 8 color/grain/weave/border) as the `"styled"` frame, which reuses `build_filter_complex`. | Guarantees 1:1 visual fidelity with CLI renders and pixel-accurate alignment in the UI split comparison slider across `crop`, `pillarbox`, and `original` aspect modes. | P1, P2 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-12 | P1 | P2,P3 | starlette==1.10.0 (via fastapi==0.168.0) emits StarletteDeprecationWarning when httpx is used with TestClient, recommending httpx2. | note | All tests pass; note for P2/P3 test runs (optionally switch dev dep to httpx2 later). | applied |
| L2 | 2026-12-12 | P1 | P2 | FFmpeg 9.0.2 single-frame JPEG output executes with zero warnings when passing -f image2 -update 1 alongside -frames:v 1 -c:v mjpeg -q:v 3. | note | Applied in build_preview_frame_command; P2 can call POST /api/preview-frame directly for styled and original JPEG frames. | applied |
| L3 | 2026-12-12 | P2 | P3 | node is not installed on PATH in this macOS workspace; macOS JavaScriptCore (/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc) validates app.js syntax when node is absent. | note | Implemented node --check with jsc fallback in tests/test_web_ui.py; keep test_web_ui green in P3. | applied |
| L4 | 2026-12-12 | P3 | P3 | macOS Seatbelt sandbox permits uvicorn socket.bind on 127.0.0.1 but blocks outbound loopback TCP connect in test_live_uvicorn_http_smoke; verified outside sandbox with test kept intact. | note | Verified test_live_uvicorn_http_smoke and full 114-test suite cleanly without weakening the test. | applied |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`.
Statuses: `open`, `applied`, `superseded`, `wontfix`. Only `superseded` rows are skipped by discovery propagation.

Every row must have an `Affects` value: `all`, one phase ID, or a comma-separated list/range such as `P3–P5`. `check` fails a `ready`, `in_progress`, or `done` phase that does not list every affecting row in its `Prior discoveries applied` table.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|
| R1 | Adding `[ui]` packages (`fastapi`, `uvicorn`, `python-multipart`) and `httpx` requires PyPI network access during `uv sync --extra ui` and must pass strict `mypy src tests`. | Coordinator / P1 worker | P1 | resolved |
| R2 | Large uploaded video files must stream to disk in chunks (never buffered wholly in RAM) and temporary clips/previews/renders must be cleaned up on TTL expiry and app shutdown without breaking active downloads. | P1 worker | P1 | resolved |
| R3 | Seeking near the end of a short clip with `-ss` + `-frames:v 1` can produce zero frames in FFmpeg if the timestamp exceeds the last decodable frame; timestamps must be safely clamped against probed duration. | P1 worker | P1 | resolved |
| R4 | Core `super8` CLI must never import `fastapi` or `uvicorn` even indirectly, and `super8-ui` must show a clear install message when `[ui]` is absent. | P1 & P3 workers | P3 | resolved |

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | addressed | A1, A2, A3, A4, A5 | 6cd7613 | [report](phases/01-preview-frame-engine-and-local-web-backend-api/plan.md) |
| P2 | 2026-12-12 | addressed | A1, A2, A3, A4, A5 | 3c67401 | [report](phases/02-interactive-local-web-ui/plan.md) |
| P3 | 2026-12-12 | addressed | A1, A2, A3, A4, A5 | 4ec86f4 | [report](phases/03-ui-launcher-core-isolation-and-docs/plan.md) |

## 12. Resume brief

- Current phase: none
- Last verdict: addressed
- Next action: Review draft PR https://github.com/jorgepvenegas/super8-cli/pull/5 and mark ready / merge when satisfied.
- Open decisions: none
- PR: https://github.com/jorgepvenegas/super8-cli/pull/5
- Last updated: 2026-12-12
