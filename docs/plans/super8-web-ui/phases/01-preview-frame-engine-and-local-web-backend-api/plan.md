# Phase P1 — Preview Frame Engine and Local Web Backend API

- Plan ID: `super8-web-ui`
- Phase: P1
- Plan version: 1
- Validated against master version: 6
- Status: done
- Approved by: user
- Approved at: 2026-12-12
- Commit: 6cd7613
- Implementation mode: subagent
- Implemented by: p1-backend-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: none
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Extend the core Super 8 engine with deterministic single-frame preview helpers that reuse `build_filter_complex` (plus aspect-matched original frame extraction for before/after comparison), add the optional `[ui]` FastAPI/Uvicorn dependency group to `pyproject.toml`, and build the local web backend API (`src/super8/web/`) with streaming uploads, safe temporary workspace management, presets/probe/preview-frame/preview-clip/command/async render endpoints, and automated unit + FFmpeg integration tests.

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Declares `[project.optional-dependencies].ui` (`fastapi`, `uvicorn`, `python-multipart`) while keeping `[project].dependencies = []` and zero third-party imports in core `super8` modules | A1 |
| D2 | Adds `build_preview_frame_command` / `render_preview_frame` reusing `build_filter_complex` (and shared framing helper for original before-frame) and uses `render_video` for preview clips | A2 |
| D3 | Implements FastAPI app with `/api/presets`, `/api/probe`, `/api/preview-frame`, `/api/preview-clip`, `/api/command`, `/api/render`, `/api/jobs/{job_id}`, `/api/jobs/{job_id}/download`, streaming uploads, validation, and workspace cleanup | A3, A4 |
| D6 | Ensures format, lint, strict mypy, and full pytest suite (existing 86 + new filtergraph and web API tests) pass | A5 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| None | No ledger entries exist yet in `master.md` at P1 draft time. | No prior discoveries to apply; baseline constraints from Section 6 and C1–C4 are incorporated directly into S1–S5. |

## 3. Scope

In scope:
- Optional `[ui]` extra (`fastapi`, `uvicorn`, `python-multipart`) and `httpx` dev dependency in `pyproject.toml` + lockfile update (`uv.lock`).
- Core engine additions in `src/super8/filtergraph.py` and `src/super8/pipeline.py` for single-frame JPEG preview rendering (styled via `build_filter_complex` and aspect-matched original via shared framing helper), plus CLI command formatting helper for reproducible `super8` commands.
- Local web backend package under `src/super8/web/`:
  - `workspace.py` — temp directory workspace manager with chunked streaming upload storage, sanitized filenames, strict UUID/path containment, TTL pruning, and shutdown cleanup.
  - `jobs.py` — thread-backed async render job manager running `render_video`, tracking `queued` / `running` / `completed` / `failed` states, error messages, and output paths.
  - `schemas.py` — Pydantic request/response models and conversion/validation into `RenderOptions`.
  - `app.py` — FastAPI application factory (`create_app`) with lifespan cleanup and REST API endpoints (`/api/presets`, `/api/probe`, `DELETE /api/clips/{clip_id}`, `/api/preview-frame`, `/api/preview-clip`, `/api/previews/{preview_id}`, `/api/command`, `/api/render`, `/api/jobs/{job_id}`, `/api/jobs/{job_id}/download`, plus minimal `/` health/placeholder route until P2 serves static UI).
- Automated unit and FFmpeg integration tests in `tests/test_filtergraph.py` and `tests/test_web_api.py`.

Out of scope:
- Interactive HTML/CSS/JS frontend UI (deferred to P2).
- `super8-ui` CLI launcher script and `README.md` updates (deferred to P3).
- Multi-clip batch queue endpoints or ZIP downloads (non-goal for v1).
- Authentication, TLS, or non-local hosting (non-goal).
- Work discovered during implementation that is not required for this phase's acceptance criteria; report it as a new phase or next-phase amendment.

## 4. Entry conditions

- [x] Working tree is clean on branch `plan/super8-web-ui` — verify: `git branch --show-current && git status --short` (verified `plan/super8-web-ui`, only coordinator's `in_progress` markers present)
- [x] Baseline checks pass before edits — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` (21 files formatted, ruff clean, mypy clean across 14 files, 86 passed in 13.20s)
- [x] Phase plan revalidated against current master version (`Master version: 4`)
- [x] User approved this phase plan — verify: `Approved by` is set and status is `ready` (`Approved by: user`, `Approved at: 2026-12-12`)

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Add optional `[ui]` dependencies and sync environment

- Depends on: none
- Files:
  - `pyproject.toml` (modify) — add `[project.optional-dependencies]` with `ui = ["fastapi>=0.115", "uvicorn>=0.32", "python-multipart>=0.0.18"]` and add `"httpx>=0.28"` to `[dependency-groups] dev` while keeping `[project] dependencies = []`
  - `uv.lock` (modify) — updated lockfile from `uv sync --extra ui`
- Change: Declare the optional `ui` dependency group in `pyproject.toml` without adding any dependency to `[project].dependencies`, add `httpx` to `dev` for FastAPI `TestClient`, and sync the environment with `uv sync --extra ui`.
- Acceptance:
  - [x] `[project].dependencies` remains `[]`
  - [x] `[project.optional-dependencies].ui` includes `fastapi`, `uvicorn`, and `python-multipart`
  - [x] `fastapi`, `uvicorn`, `multipart`, and `httpx` import cleanly inside the synced `uv` environment
- Verification: `uv run --no-sync python -c "import fastapi, uvicorn, multipart, httpx, tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']"` — result: exited 0 after `uv sync --extra ui` installed `fastapi==0.168.0`, `uvicorn==0.56.0`, `python-multipart==0.0.34`, `httpx==0.29.0`.
- Rollback: `git checkout -- pyproject.toml uv.lock`

### S2 — Add single-frame preview builders to core filtergraph and pipeline

- Depends on: none
- Files:
  - `src/super8/filtergraph.py` (modify) — extract shared aspect-framing helper without duplicating framing math, add `build_preview_frame_command(...)` (reusing `build_filter_complex(..., has_audio=False)` for `styled=True`, and shared aspect framing for `styled=False`)
  - `src/super8/pipeline.py` (modify) — add `render_preview_frame(...)` with safe timestamp clamping against `media_info.duration`, plus optional `media_info` parameter on `render_video` or clean reuse of `probe_media`
  - `tests/test_filtergraph.py` (modify) — add unit tests for `build_preview_frame_command` (styled vs original, timestamp placement, `-frames:v 1`, aspect modes, zero audio chain)
- Change: Provide pure, deterministic single-frame JPEG command construction in `filtergraph.py` so styled preview frames execute the exact `build_filter_complex` pipeline and original before-frames apply the matching aspect dimensions/crop/pillarbox without Super 8 grading, grain, weave, or border. Add `render_preview_frame` in `pipeline.py` that clamps timestamps safely within `[0, max(0.0, duration - 0.05)]` and runs `run_ffmpeg`. Keep core modules 100% stdlib-only.
- Acceptance:
  - [x] `build_preview_frame_command(..., styled=True)` embeds the exact output of `build_filter_complex(..., has_audio=False)` and `-frames:v 1`
  - [x] `build_preview_frame_command(..., styled=False)` matches `resolve_output_dimensions` and aspect framing without Super 8 color/grain/border filters
  - [x] `render_preview_frame` clamps out-of-range timestamps safely and writes a valid JPEG file
- Verification: `uv run --no-sync pytest tests/test_filtergraph.py` — result: 28 passed in 0.53s.
- Rollback: `git checkout -- src/super8/filtergraph.py src/super8/pipeline.py tests/test_filtergraph.py`

### S3 — Implement workspace storage, command formatting, and async render job manager

- Depends on: S1, S2
- Files:
  - `src/super8/web/__init__.py` (create) — package marker exporting `create_app` lazily or cleanly
  - `src/super8/web/workspace.py` (create) — `WorkspaceManager` managing a dedicated temp root, streaming uploaded file chunks to disk, sanitizing filenames (preventing path traversal and rejecting empty/oversized/unsupported files), storing probed `MediaInfo` per `clip_id`, registering preview artifacts, enforcing TTL cleanup, and cleaning up on close
  - `src/super8/web/jobs.py` (create) — `RenderJobManager` managing background thread execution of `render_video`, job status transitions (`queued`, `running`, `completed`, `failed`), captured `Super8Error` / `FFmpegExecutionError` details, output file paths, and reproducible `super8` CLI + FFmpeg `--dry-run` command formatting
- Change: Implement isolated workspace storage and background render job execution under `src/super8/web/` without modifying core `super8` CLI code. Ensure uploaded files are streamed to disk in chunks (e.g., 1 MiB) rather than buffered in memory, all clip/preview/job IDs are validated as safe opaque tokens resolved strictly within the workspace root, and `cleanup()` removes temporary directories cleanly. Provide a helper that formats the exact equivalent `super8 CLIP_FILENAME ...` CLI command (omitting defaults cleanly or matching `cli.py` flags accurately) alongside `format_command(build_ffmpeg_command(...))`.
- Acceptance:
  - [x] Uploaded clips stream to disk under isolated UUID directories and reject path traversal tokens
  - [x] `RenderJobManager` runs `render_video` asynchronously, records `completed` with output path or `failed` with actionable error text, and cleans up cleanly
  - [x] Reproducible CLI command uses valid `super8` flags matching `src/super8/cli.py`
- Verification: `uv run --no-sync mypy src/super8/web` — result: Success: no issues found in 3 source files.
- Rollback: remove `src/super8/web/`

### S4 — Implement FastAPI application and local API endpoints

- Depends on: S3
- Files:
  - `src/super8/web/schemas.py` (create) — Pydantic request/response models for presets, probe result, preview frame/clip options, command preview, and async render job status, translating cleanly into `RenderOptions`
  - `src/super8/web/app.py` (create) — `create_app(...)` FastAPI factory with lifespan cleanup and endpoints:
    - `GET /api/presets` — returns `STOCK_PRESETS` metadata, option defaults, and allowed enum/range values
    - `POST /api/probe` — streams uploaded file to workspace, runs `probe_media`, returns `clip_id`, sanitized `filename`, and `media_info` (returns `400`/`422` on invalid/corrupt media and cleans up failed upload)
    - `DELETE /api/clips/{clip_id}` — removes clip and associated preview files from workspace
    - `POST /api/preview-frame` — renders styled (`variant="styled"`) or aspect-matched original (`variant="original"`) JPEG frame at `timestamp` via `render_preview_frame`, returning `image/jpeg` bytes (with `Cache-Control: no-store`)
    - `POST /api/preview-clip` — renders short preview MP4 (default 4.0s, clamped `0.5–15.0s`) via `render_video`, returns metadata + `preview_url` + `cli_command` + `ffmpeg_command`
    - `GET /api/previews/{preview_id}` — serves generated preview MP4 via `FileResponse` (`media_type="video/mp4"`, Range-capable)
    - `POST /api/command` — returns equivalent `super8` CLI command and FFmpeg `--dry-run` command for the current options and clip
    - `POST /api/render` — enqueues full async render job and returns `202` with initial job state
    - `GET /api/jobs/{job_id}` — returns current job status, error (if failed), `output_filename`, `download_url`, and commands
    - `GET /api/jobs/{job_id}/download` — serves completed MP4 as attachment (`STEM_super8.mp4`)
- Change: Wire FastAPI routes over `WorkspaceManager`, `RenderJobManager`, and `super8` core functions (`STOCK_PRESETS`, `probe_media`, `render_preview_frame`, `render_video`, `build_ffmpeg_command`, `format_command`). Map `InvalidOptionError` / `MediaProbeError` to `400`/`422`, missing IDs to `404`, and `FFmpegNotFoundError` / `FFmpegExecutionError` to structured JSON error responses (`500`/`503`) with actionable messages.
- Acceptance:
  - [x] All documented `/api/*` endpoints work end-to-end against real media via `TestClient`
  - [x] Validation errors (invalid stock, out-of-range grain/crf/fps, unknown `clip_id`/`job_id`, non-video upload, path traversal IDs) return structured 4xx responses without leaking tracebacks or leaving orphaned upload files
  - [x] Lifespan shutdown cleans up temporary workspace directory
- Verification: `uv run --no-sync mypy src tests` — result: Success: no issues found in 19 source files (and 20 source files after S5).
- Rollback: `git checkout -- src/super8/web/schemas.py src/super8/web/app.py` (or delete newly created files)

### S5 — Add comprehensive automated API unit and FFmpeg integration tests

- Depends on: S4
- Files:
  - `tests/test_web_api.py` (create) — FastAPI `TestClient` tests using real synthetic FFmpeg fixtures (mirroring `tests/test_render_integration.py`) covering:
    - `GET /api/presets` metadata completeness (`kodachrome`, `ektachrome`, `trix`)
    - `POST /api/probe` with real synthetic MP4 (and error handling + temp cleanup on corrupt/non-video upload)
    - `POST /api/preview-frame` for both `styled` (all stocks, border on/off, aspect modes) and `original` variants, verifying valid JPEG output, matching aspect dimensions, and safe clamping when timestamp exceeds duration
    - `POST /api/preview-clip` + `GET /api/previews/{preview_id}` verifying playable MP4 output probed via `probe_media` and matching `cli_command`/`ffmpeg_command`
    - `POST /api/command` verifying CLI flags and FFmpeg `--dry-run` output
    - `POST /api/render` + polling `GET /api/jobs/{job_id}` + `GET /api/jobs/{job_id}/download` verifying completed playable MP4 download, plus simulated `FFmpegExecutionError` failing cleanly with an actionable error message
    - Validation and security checks: invalid stock/grain/crf/fps, unknown IDs, path-traversal attempts (`../`), and workspace cleanup on app lifespan exit
- Change: Write focused, behavior-verifying tests for every API endpoint, error path, and cleanup guarantee, then run all repository quality checks.
- Acceptance:
  - [x] Every API endpoint and error scenario listed in D2 and D3 has a failing-if-broken automated test
  - [x] Full `ruff format --check .`, `ruff check .`, `mypy src tests`, and `pytest` pass cleanly
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — result: 27 files formatted, ruff clean, mypy clean across 20 files, 103 passed in 17.09s.
- Rollback: remove `tests/test_web_api.py`

## 6. Phase acceptance criteria

- [x] A1 — `pyproject.toml` keeps `[project].dependencies = []`, declares `[project.optional-dependencies].ui` (`fastapi`, `uvicorn`, `python-multipart`), and core `super8` modules outside `src/super8/web/` have zero third-party runtime imports — verify: `uv run --no-sync python -c "import tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']" && uv run --no-sync pytest tests/test_cli.py`
- [x] A2 — Single-frame preview (`build_preview_frame_command` / `render_preview_frame`) reuses `build_filter_complex` for styled frames and shared aspect framing for matching original before-frames, and clamps out-of-range timestamps safely — verify: `uv run --no-sync pytest tests/test_filtergraph.py`
- [x] A3 — Local FastAPI app serves `/api/presets`, `/api/probe`, `/api/preview-frame`, `/api/preview-clip`, `/api/previews/{preview_id}`, `/api/command`, `/api/render`, `/api/jobs/{job_id}`, and `/api/jobs/{job_id}/download` end-to-end against real synthetic media using `super8` engine functions — verify: `uv run --no-sync pytest tests/test_web_api.py`
- [x] A4 — API validates all inputs and IDs (rejecting invalid options, non-video files, and path-traversal attempts with clean 4xx responses), streams uploads to disk, and removes temporary workspace files on failed uploads, clip deletion, and app shutdown — verify: `uv run --no-sync pytest tests/test_web_api.py`
- [x] A5 — Repository code standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`) pass cleanly — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests`, `uv run --no-sync pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| `uv sync --extra ui` requires PyPI network access outside the sandbox to resolve `fastapi`, `uvicorn`, `python-multipart`, and `httpx` | High | Medium | Run `uv sync --extra ui` with explicit permission if blocked by sandbox; once synced in `.venv` and `uv.lock`, run all checks offline with `uv run --no-sync`. |
| `mypy --strict` warnings with FastAPI/Starlette decorators or `UploadFile` / `FileResponse` annotations | Medium | Low | Type-annotate all route handlers and Pydantic models explicitly; verify `uv run --no-sync mypy src tests` passes with zero errors and no broad `# type: ignore`. |
| FFmpeg `-ss` fast-seek near clip end returning 0 frames for `-frames:v 1` | Medium | Medium | Clamp requested timestamp to `[0.0, max(0.0, duration - 0.05)]` and test boundary timestamps in `tests/test_web_api.py`. |
| Temporary upload/preview/render files leaking on disk after failed uploads or server shutdown | Medium | Medium | Wrap upload writes in `try/except` cleanup, enforce workspace TTL pruning, and remove workspace root in FastAPI lifespan shutdown; test cleanup in `tests/test_web_api.py`. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: p1-backend-worker
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5
- Verification run:
  - `uv run --no-sync python -c "import tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']" && uv run --no-sync pytest tests/test_cli.py` — exited 0; 19 passed in 5.41s
  - `uv run --no-sync pytest tests/test_filtergraph.py tests/test_web_api.py` — 38 passed in 3.95s
  - `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — 27 files formatted, ruff clean, mypy clean across 20 source files, 103 passed (1 warning) in 17.09s

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync python -c "import tomllib, pathlib; ..."` + `uv run --no-sync pytest tests/test_cli.py` (19 passed) + `test_core_modules_outside_web_have_no_third_party_imports` in `tests/test_web_api.py` |
| A2 | met | `uv run --no-sync pytest tests/test_filtergraph.py` — 28 passed in 0.53s covering `build_preview_frame_command` (styled/original, aspect modes, zero audio), `clamp_preview_timestamp`, and real FFmpeg `render_preview_frame` |
| A3 | met | `uv run --no-sync pytest tests/test_web_api.py` — 10 passed covering `/api/presets`, `/api/probe`, `/api/preview-frame`, `/api/preview-clip`, `/api/previews/{preview_id}`, `/api/command`, `/api/render`, `/api/jobs/{job_id}`, `/api/jobs/{job_id}/download` against real synthetic FFmpeg media |
| A4 | met | `uv run --no-sync pytest tests/test_web_api.py` — verified 400/422/404 responses for invalid options, unsupported/empty/oversized/corrupt uploads, unknown IDs, path traversal tokens, clip deletion, TTL pruning with protected active clips, and FastAPI lifespan workspace cleanup |
| A5 | met | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — 27 files formatted, ruff clean, mypy clean across 20 files, 103 passed in 17.09s |
| D1 (master) | met | `pyproject.toml` keeps `dependencies = []` and declares `[project.optional-dependencies].ui`; verified with `uv run --no-sync pytest tests/test_cli.py` (19 passed) and AST import check |
| D2 (master) | met | `uv run --no-sync pytest tests/test_filtergraph.py tests/test_web_api.py` — 38 passed; styled preview frames reuse `build_filter_complex`, original frames reuse `_build_aspect_filters` + `resolve_output_dimensions`, and preview clips reuse `render_video` |
| D3 (master) | met | `uv run --no-sync pytest tests/test_web_api.py` — 10 passed verifying all backend endpoints, streaming chunked uploads, validation, and temporary workspace cleanup |
| D6 (master) | met | P1 contribution met: format, lint, strict mypy, and full 103-test suite pass (`uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`); `README.md` documentation for `[ui]` and `super8-ui` follows in P3 |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| N1 | `starlette==1.10.0` (resolved via `fastapi==0.168.0`) emits `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` during `pytest`. | note | P2, P3 | Recorded in P1 closeout; tests pass cleanly and future phases may optionally switch `httpx` to `httpx2` if desired. |
| N2 | FFmpeg 9.0.2 single-frame JPEG output works cleanly with zero warnings when passing `-f image2 -update 1` alongside `-frames:v 1 -c:v mjpeg -q:v 3`. | note | P1 | Applied directly in `build_preview_frame_command` and verified with real FFmpeg tests. |

**Master updates written:** Master version bumped to 6; added L1 and L2 to Discovery ledger; checked off D1, D2, D3; resolved R1, R2, R3; recorded commit 6cd7613 and P1 closeout history; updated Resume brief for P2.
**Next-phase updates written:** P2 plan to be written next with L1 and L2 applied.
**Remaining work and handoff:** P1 is complete. Next phases: P2 (self-contained static HTML/CSS/JS studio UI served from `src/super8/web/static/` by `create_app()`) and P3 (dedicated `super8-ui` launcher script, zero-dependency core isolation verification without `[ui]`, and `README.md` documentation).
