# Phase P3 — UI Launcher, Core Isolation, and Docs

- Plan ID: `super8-web-ui`
- Phase: P3
- Plan version: 1
- Validated against master version: 8
- Status: done
- Approved by: user (yolo)
- Approved at: 2026-12-12
- Commit: 4ec86f4
- Implementation mode: subagent
- Implemented by: p3-launcher-worker
- Implemented at: 2026-12-12
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P2
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Wire the dedicated `super8-ui` CLI launcher bound strictly to `127.0.0.1` by default with `--host`, `--port`, `--no-open`, and `--version` options, provide clear actionable errors when optional `[ui]` dependencies are missing, verify true zero-dependency isolation of the core `super8` CLI without site-packages, verify live `uvicorn` serving end-to-end, and document `[ui]` installation and `super8-ui` usage in `README.md`.

## 2. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D1 | Proves core `super8` CLI imports and executes cleanly with zero third-party packages available in an isolated Python subprocess while `[project].dependencies = []` and `[project.optional-dependencies].ui` stay intact | A2 |
| D5 | Implements `super8-ui` script entrypoint (`src/super8/web/launcher.py` + `pyproject.toml`), binding to `127.0.0.1` by default with `--host`, `--port`, `--no-open`, missing-extra install hint, and untouched `super8` CLI parsing | A1, A2, A3 |
| D6 | Documents optional `[ui]` installation and `super8-ui` usage in `README.md` and verifies `ruff format --check .`, `ruff check .`, `mypy src tests`, and the complete `pytest` suite pass | A4, A5 |

## Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L1 | `starlette==1.10.0` (via `fastapi==0.168.0`) emits `StarletteDeprecationWarning` when `httpx` is used with `TestClient`, recommending `httpx2`. | Benign expected warning during `pytest`; keep existing `httpx` dev dependency unchanged and ensure all tests pass cleanly. |
| L3 | `node` is not installed on `PATH` in this macOS workspace; macOS JavaScriptCore (`/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc`) validates `app.js` syntax when `node` is absent. | Keep `tests/test_web_ui.py` green during P3 full-suite verification without assuming `node` is installed. |
| L4 | macOS Seatbelt sandbox permits `uvicorn` `socket.bind` on `127.0.0.1` but blocks outbound loopback TCP `connect` in `test_live_uvicorn_http_smoke`. | Verified `test_live_uvicorn_http_smoke` outside sandbox with full live HTTP smoke test preserved intact. |

## 3. Scope

In scope:
- Create `src/super8/web/launcher.py` implementing the `super8-ui` CLI entrypoint (stdlib-only top-level imports, lazy optional-dependency checks, `127.0.0.1` default host, `--host`, `--port`, `--no-open`, `--version`, optional browser auto-open, non-loopback warning, and `uvicorn.run` invocation).
- Register `super8-ui = "super8.web.launcher:main"` in `pyproject.toml` under `[project.scripts]` and sync the editable entrypoint (`uv sync --extra ui` / `uv.lock` if changed).
- Create `tests/test_ui_launcher.py` covering argument parsing, stdlib-only top-level imports in `launcher.py`, missing `[ui]` extra error reporting, browser auto-open / `--no-open`, non-loopback warning, isolated zero-dependency core `super8` CLI execution without site-packages, and a live local `uvicorn` HTTP smoke test.
- Update `README.md` to document optional `[ui]` installation, `super8-ui` flags and workflow, and development setup with `--extra ui`.

Out of scope:
- Modifying `src/super8/cli.py`, `src/super8/filtergraph.py`, `src/super8/models.py`, or `src/super8/pipeline.py` (core CLI and engine remain untouched).
- Adding authentication, TLS, remote deployment guides, or multi-clip batch queue features (non-goals).
- Work discovered during implementation that is not required for this phase's acceptance criteria; report it as a new phase or next-phase amendment.

## 4. Entry conditions

- [x] Working tree is clean on branch `plan/super8-web-ui` with P1 and P2 closed (`6cd7613`, `3c67401`, `f5ef623`) — verify: `git branch --show-current && git status --short` (`plan/super8-web-ui`; only coordinator `in_progress` edits in `master.md` and `plan.md`)
- [x] Baseline checks pass before edits — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` (30 files formatted, ruff clean, mypy clean across 21 files, 107 passed)
- [x] Phase plan revalidated against current master version (`Master version: 7`)
- [x] User approved this phase plan (via yolo authorization) — verify: `Approved by` is set and status is `ready` (marked `in_progress` by coordinator)

## 5. Steps

If a step reveals work outside this phase, report it and continue the approved steps unless it blocks them. Do not add it to this plan or implement it here.

### S1 — Implement `super8-ui` launcher and register script entrypoint

- Depends on: none
- Files:
  - `src/super8/web/launcher.py` (create) — stdlib-only CLI parser (`build_parser`), optional dependency preflight (`check_ui_dependencies`), browser-open scheduler, and `main(argv)` entrypoint launching `uvicorn.run(create_app(), host=..., port=...)`
  - `pyproject.toml` (modify) — add `super8-ui = "super8.web.launcher:main"` to `[project.scripts]`
  - `uv.lock` (modify if updated by `uv sync --extra ui`) — keep lockfile synchronized if entrypoint metadata updates
- Change: Implement `super8-ui` so `--help` and `--version` work with zero third-party imports, default host is strictly `127.0.0.1` and default port is `8000` (validated `1–65535`), missing `fastapi`/`uvicorn`/`python-multipart` prints an actionable install hint (`uv sync --extra ui` or `pip install 'super8[ui]'`) to `stderr` and exits `1`, missing `ffmpeg`/`ffprobe` prints `FFmpegNotFoundError` cleanly and exits `1`, non-loopback `--host` prints a security warning about unauthenticated local-only use, and `--no-open` disables opening the browser URL. Register `super8-ui` in `pyproject.toml` and refresh `.venv/bin/super8-ui`.
- Acceptance:
  - [x] `uv run --no-sync super8-ui --help` exits 0 and shows `--host`, `--port`, `--no-open`, and `--version` with `127.0.0.1` and `8000` defaults
  - [x] `src/super8/web/launcher.py` has zero top-level third-party imports
- Verification: `uv sync --extra ui --offline && uv run --no-sync super8-ui --help && uv run --no-sync super8-ui --version && uv run --no-sync mypy src/super8/web/launcher.py` — passed (exit 0; showed `--host`, `--port`, `--no-open`, `--version` with `127.0.0.1` and `8000`, printed `super8-ui 0.1.0`, mypy clean in 1 file)
- Rollback: `git checkout -- pyproject.toml uv.lock` and remove `src/super8/web/launcher.py`

### S2 — Add launcher, core zero-dependency isolation, and live-server smoke tests

- Depends on: S1
- Files:
  - `tests/test_ui_launcher.py` (create) — unit and integration tests covering:
    - `build_parser()` defaults (`127.0.0.1`, `8000`, `no_open=False`), custom flags, and invalid port rejection
    - AST check confirming `src/super8/web/launcher.py` has zero top-level third-party imports
    - Missing `[ui]` dependency detection returns exit code `1` with actionable install hint (`uv sync --extra ui` / `super8[ui]`) on `stderr`
    - Missing `ffmpeg`/`ffprobe` returns exit code `1` with actionable message on `stderr`
    - Normal launch invokes `create_app()` and `uvicorn.run(...)` with expected host/port, honors `--no-open`, schedules browser open when `--no-open` is omitted, and prints warning on non-loopback `--host 0.0.0.0`
    - True zero-dependency core CLI isolation test: run `sys.executable -S` (no site-packages) with `PYTHONPATH=src` invoking `-m super8 --version`, `-m super8 --list-presets`, and `-m super8 --help`, asserting exit code `0` and expected output
    - Live `uvicorn` HTTP smoke test on an ephemeral `127.0.0.1` port fetching `GET /`, `GET /api/health`, and `GET /api/presets` via stdlib `urllib.request`, then shutting down cleanly
- Change: Write focused, behavior-verifying tests for the launcher, zero-dependency core CLI guarantee, and real `uvicorn` serving.
- Acceptance:
  - [x] All tests in `tests/test_ui_launcher.py` pass without hanging or leaking sockets/threads
  - [x] Core CLI runs with `python -S` (zero site-packages) without error
- Verification: `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py` — passed (26 passed in 5.71s; ran unsandboxed for loopback TCP `connect()` in `test_live_uvicorn_http_smoke`)
- Rollback: remove `tests/test_ui_launcher.py`

### S3 — Update `README.md` and run final master DoD verification sweep

- Depends on: S2
- Files:
  - `README.md` (modify) — add Local Web UI (`super8-ui`) installation, launch flags, and feature overview matching `super8-ui --help`, and note `uv sync --extra ui` in Development setup while highlighting that core `super8` CLI remains zero-dependency
- Change: Document how users install the optional `[ui]` extra (`uv sync --extra ui` or `pip install 'super8[ui]'`), launch the local studio (`uv run super8-ui`), use its flags (`--host`, `--port`, `--no-open`, `--version`), and run the full development checks. Then execute every repository standards command and master DoD check.
- Acceptance:
  - [x] `README.md` accurately documents `[ui]` installation, `super8-ui` flags matching `super8-ui --help`, and core zero-dependency behavior
  - [x] All master standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`) and all D1–D6 verification commands pass
- Verification: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest && uv run --no-sync super8-ui --help` — passed (32 files formatted, ruff clean, mypy clean in 23 files, 114 passed in 18.47s, `super8-ui --help` exit 0)
- Rollback: `git checkout -- README.md`

## 6. Phase acceptance criteria

- [x] A1 — Dedicated `super8-ui` entrypoint binds to `127.0.0.1:8000` by default, supports `--host`, `--port`, `--no-open`, and `--version`, warns on non-loopback bind, and prints an actionable install hint when `[ui]` dependencies are absent — verify: `uv run --no-sync pytest tests/test_ui_launcher.py && uv run --no-sync super8-ui --help`
- [x] A2 — Core `super8` CLI runs cleanly with zero third-party runtime packages (`python -S` with `PYTHONPATH=src`) and existing CLI tests pass unchanged — verify: `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py`
- [x] A3 — Live `uvicorn` local server serves the studio HTML (`GET /`), health endpoint (`GET /api/health`), and presets (`GET /api/presets`) cleanly on `127.0.0.1` — verify: `uv run --no-sync pytest tests/test_ui_launcher.py`
- [x] A4 — `README.md` documents optional `[ui]` installation, `super8-ui` launch options matching `super8-ui --help`, and local studio features — verify: `uv run --no-sync python -c "from pathlib import Path; r = Path('README.md').read_text(); assert 'super8-ui' in r and '--extra ui' in r and '127.0.0.1' in r"`
- [x] A5 — Repository code standards (`ruff format --check .`, `ruff check .`, `mypy src tests`, `pytest`) pass cleanly across the whole codebase — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest`

## 7. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy src tests`, `uv run --no-sync pytest`

## 8. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Refreshing `.venv/bin/super8-ui` after adding `[project.scripts]` in `pyproject.toml` may require `uv sync --extra ui` outside sandbox if `uv` checks PyPI | Medium | Low | Try `uv sync --extra ui --offline` inside sandbox first; if offline resolution fails, run `uv sync --extra ui` with `BypassSandbox: true`, then verify `uv run --no-sync super8-ui --help` inside sandbox. |
| Live `uvicorn` server thread in `tests/test_ui_launcher.py` could hang or leak a port if shutdown is not awaited cleanly | Low | Medium | Bind an ephemeral free port on `127.0.0.1`, run `uvicorn.Server` with `install_signal_handlers` overridden to no-op in a background thread, set `server.should_exit = True` in `finally`, and join with timeout. |
| Core `super8` package could accidentally import `super8.web` or third-party dependencies | Low | High | Verify with a real `sys.executable -S` (no site-packages) subprocess test in `tests/test_ui_launcher.py` and keep `launcher.py` top-level imports strictly stdlib + `super8` core. |

## 9. Deviations and working notes

Append during implementation. One line per deviation: date, step, what changed, why, approval if needed. A deviation records an approved adjustment; it must not be used to add out-of-scope work.

## 10. Closeout

Fill at the end of every implementation session. Do not mark the phase done until this section is complete and the master is updated. Set `Implemented by` to the worker name or ID and `Implemented at` to the implementation date; `close` requires both.

- Date: 2026-12-12
- Session: 5984d131-b306-42e1-aa89-7a48b8996e0f
- Verdict: addressed
- Steps complete: S1, S2, S3
- Verification run:
  - `uv sync --extra ui --offline` — resolved/rebuilt editable `super8==0.1.0` with `.venv/bin/super8-ui` in 190ms (exit 0)
  - `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests` — 32 files already formatted, ruff clean, mypy clean in 23 source files (exit 0)
  - `uv run --no-sync super8-ui --help && uv run --no-sync super8-ui --version` — exit 0, prints defaults `127.0.0.1` / `8000` and `super8-ui 0.1.0`
  - `uv run --no-sync python -c "from pathlib import Path; r = Path('README.md').read_text(); assert 'super8-ui' in r and '--extra ui' in r and '127.0.0.1' in r"` — exit 0 (`A4 OK`)
  - `uv run --no-sync python -c "import tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']"` — exit 0 (`D1 pyproject OK`)
  - `uv run --no-sync pytest tests/test_cli.py tests/test_filtergraph.py tests/test_web_api.py tests/test_web_ui.py` — 61 passed, 1 expected warning (L1) in 10.65s (sandboxed)
  - `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py` — 26 passed in 5.71s (unsandboxed for live loopback TCP `connect()`)
  - `uv run --no-sync pytest` — 114 passed, 1 expected warning (L1) in 18.47s (unsandboxed for live loopback TCP `connect()`)

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | `uv run --no-sync pytest tests/test_ui_launcher.py && uv run --no-sync super8-ui --help` — 7 launcher tests passed (defaults `127.0.0.1:8000`, `--host`/`--port`/`--no-open`/`--version`, non-loopback warning, missing `[ui]` install hint, missing FFmpeg error, AST zero top-level third-party imports); `super8-ui --help` exit 0 |
| A2 | met | `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py` — 26 passed including `sys.executable -S` (no site-packages) invoking `-m super8 --version`, `--list-presets`, `--help` and `-m super8.web.launcher --help`/`--no-open` |
| A3 | met | `uv run --no-sync pytest tests/test_ui_launcher.py` — `test_live_uvicorn_http_smoke` served `GET /` (200 `text/html`), `GET /api/health` (200 JSON), and `GET /api/presets` (200 JSON with 3 stocks) over live `127.0.0.1` `uvicorn` and shut down cleanly |
| A4 | met | `uv run --no-sync python -c "from pathlib import Path; r = Path('README.md').read_text(); assert 'super8-ui' in r and '--extra ui' in r and '127.0.0.1' in r"` — exit 0; `README.md` documents `[ui]` setup, `super8-ui` flags matching `--help`, studio features, and zero-dependency core CLI |
| A5 | met | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — 32 files formatted, ruff clean, mypy clean across 23 files, 114 passed in 18.47s |
| D1 (master) | met | `uv run --no-sync python -c "import tomllib, pathlib; d = tomllib.loads(pathlib.Path('pyproject.toml').read_text()); assert d['project']['dependencies'] == []; assert 'ui' in d['project']['optional-dependencies']"` + `uv run --no-sync pytest tests/test_cli.py tests/test_ui_launcher.py` — zero core dependencies verified in `pyproject.toml` and `python -S` subprocess; 26 passed |
| D2 (master) | met | `uv run --no-sync pytest tests/test_filtergraph.py tests/test_web_api.py` — 38 passed (28 filtergraph + 10 web API), reusing `build_filter_complex` and `render_video` with no duplicated filtergraph logic |
| D3 (master) | met | `uv run --no-sync pytest tests/test_web_api.py` — 10 passed covering `/api/presets`, `/api/probe`, `/api/preview-frame`, `/api/preview-clip`, `/api/command`, async `/api/render` + `/api/jobs/{job_id}` + download, streaming uploads, validation, and workspace cleanup |
| D4 (master) | met | `uv run --no-sync pytest tests/test_web_ui.py` — 4 passed verifying static HTML/CSS/JS studio assets, control bindings, JS syntax via `jsc`, and end-to-end UI flow |
| D5 (master) | met | `uv run --no-sync pytest tests/test_ui_launcher.py tests/test_cli.py && uv run --no-sync super8-ui --help` — 26 passed and `super8-ui --help` exits 0 with `127.0.0.1:8000` defaults, `--host`/`--port`/`--no-open`, actionable missing-extra hint, and unchanged `super8` CLI |
| D6 (master) | met | `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy src tests && uv run --no-sync pytest` — all checks clean (32 formatted, 0 lint, 0 mypy in 23 files, 114 passed) and `README.md` documents `[ui]` install and `super8-ui` usage |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P3-D1 | macOS Seatbelt agent sandbox permits `socket.bind(("127.0.0.1", 0))` for `uvicorn`, but blocks outbound TCP `socket.connect(("127.0.0.1", port))` with `Errno 1 Operation not permitted`, so `test_live_uvicorn_http_smoke` requires `BypassSandbox: true` inside this sandbox (runs normally in unsandboxed local/CI environments). | note | P3 | Recorded in P3 closeout; kept full live HTTP smoke test intact without weakening or skipping it. |

**Master updates written:** Master version bumped to 8; added L4 to Discovery ledger; checked off D5 and D6; resolved R4; recorded commit 4ec86f4 and P3 closeout history; marked master complete and updated Resume brief.
**Next-phase updates written:** none (final phase)
**Remaining work and handoff:** None. Coordinator to record the P3 commit hash, close P3, and complete the master plan.
