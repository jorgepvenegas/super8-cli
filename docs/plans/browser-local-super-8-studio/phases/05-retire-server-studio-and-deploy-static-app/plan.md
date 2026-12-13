# Phase P5 — Retire Server Studio and Deploy Static App

- Plan ID: `browser-local-super-8-studio`
- Phase: P5
- Plan version: 3
- Validated against master version: 38
- Status: done
- Approved by: Jorge Venegas (yolo)
- Approved at: 2026-12-12
- Commit: fbf14c0
- Implementation mode: subagent
- Implemented by: p5-worker
- Implemented at: 2026-12-13
- Exception approved by: none
- Exception reason: none
- Parallel safe: no
- Depends on: P4
- Written: 2026-12-12
- Master plan: [master.md](../../master.md)

> Read `master.md` first. Every phase acceptance criterion must trace to a master definition-of-done item.

## 1. Phase objective

Finish the migration:
- Retire the FastAPI studio while keeping the core CLI's stdlib-only guarantee tested.
- Fix the ignored early file selection (L20).
- Add a GitHub Actions workflow that runs every check on pull requests and deploys `web/dist` to GitHub Pages on pushes to `main`.
- Document the browser studio, supported browsers, privacy, and known differences in the README.

## 2. Scope

In scope:
- Deleting `src/super8/web/` and its three test modules (L18).
- Removing the `ui` extra, the `super8-ui` script, and the dev dependency `httpx`, which is only used by `tests/test_web_api.py`, then refreshing `uv.lock`.
- Moving the CLI-only part of the stdlib isolation test into `tests/test_cli.py`.
- Queueing an early file (L20).
- `.github/workflows/web.yml`.
- README updates (L12, L17, L19).

Out of scope:
- Enabling Pages in repository settings, or any deploy (non-goal; a human does it after merge).
- Changes to CLI behaviour.
- Further engine work.

## 3. Phase acceptance criteria

- [x] A1 — The FastAPI studio is gone. `src/super8/web/`, `tests/test_web_api.py`, `tests/test_web_ui.py` and `tests/test_ui_launcher.py` no longer exist, and `pyproject.toml` and `uv.lock` have no `fastapi`, `uvicorn`, `python-multipart`, `httpx` or `super8-ui`. `uv lock --check` passes. A test in `tests/test_cli.py` still proves `python -S -m super8 --version`, `--list-presets` and `--help` run without site-packages — verify: `test ! -d src/super8/web && ! grep -nE "fastapi|uvicorn|python-multipart|httpx|super8-ui" pyproject.toml uv.lock && uv lock --check && uv run --no-sync pytest tests/test_cli.py -k site_packages`
- [x] A2 — A file chosen (or dropped) before the lazily loaded studio is ready gets loaded once the studio is ready, not ignored. A Chrome e2e delays the studio chunk and asserts the clip metadata appears — verify: `cd web && npx playwright test studio`
- [x] A3 — `.github/workflows/web.yml` passes actionlint. On `pull_request` and on push to `main`, it runs the Python standards and `npm ci`, `npm run check`, `npx playwright test` and `npm run parity` on `macos-latest` (C12), with ffmpeg and Chrome. A `deploy` job that runs only on push to `main` builds `web/dist` and deploys it with `actions/upload-pages-artifact` and `actions/deploy-pages`, with minimal `pages`/`id-token` permissions. The automatic triggers are commented out per C13, so the evidence is actionlint plus the local suites; a green PR check is not required — verify: `uvx --from actionlint-py actionlint .github/workflows/web.yml`
- [x] A4 — The README describes the browser studio. It replaces the `super8-ui` section and covers: what it does;; that video never leaves the device (CSP `connect-src 'self'`);; supported browsers (Chrome and Edge tested; Safari via WebKit evidence; others get a message);; the required APIs;; streaming save vs in-memory download;; the AAC→Opus→video-only audio fallback;; the BT.709/BT.601 note for untagged HD clips;; running it locally (`cd web && npm ci && npm run dev`) and the GitHub Pages deploy, including the one-time "enable Pages" step;; the development commands.. The README no longer mentions `super8-ui`, `--extra ui` or the copy-command panel. The CLI Options table still matches `super8 --help`. — verify: `! grep -nE "super8-ui|--extra ui|extra ui" README.md && grep -n "connect-src" README.md && uv run --no-sync super8 --help >/dev/null`
- [x] A5 — All master standards pass, with a fresh mypy cache (L21) — verify: `uv run --no-sync ruff format --check . && uv run --no-sync ruff check . && uv run --no-sync mypy --no-incremental src tests scripts && uv run --no-sync pytest && cd web && npm run check && npx playwright test && npm run parity`

## 4. Risks and unknowns

| Risk | Likelihood | Impact | Mitigation or check |
|---|---|---|---|
| Ubuntu runner Chrome lacks H.264 encode in headless mode, or GPU WebGL2 is software-only and slow | medium | high | Use `ubuntu-latest`, which has Google Chrome stable. Raise Playwright timeouts only if it's merely slow. If H.264 encode is unavailable in CI, stop and report (a stop condition). Don't skip tests. |
| Parity tolerance differs on SwiftShader (software GL) | medium | medium | Run parity in CI. If it fails only in CI, report it with the numbers. Don't loosen the tolerance. |
| `uv lock` needs network to re-resolve | low | low | It runs locally with network; `uv lock --check` verifies it. |
| Deleting the tests loses the core-isolation evidence | low | high | A1 keeps the `python -S` CLI test in `tests/test_cli.py`. |

## 5. Entry conditions

- [ ] P4 is `done`, and the branch is clean and pushed — verify: `git status --short`
- [ ] Phase plan revalidated against current master version
- [ ] User approved this phase plan — verify: `Approved by` is set and status is `ready`

## 6. Steps

If a step reveals work outside this phase, report it and continue unless it blocks you.

### S1 — Retire the FastAPI studio

- Depends on: none
- Files:
  - `src/super8/web/` (delete) — the whole package, including `static/`.
  - `tests/test_web_api.py`, `tests/test_web_ui.py`, `tests/test_ui_launcher.py` (delete).
  - `tests/test_cli.py` (modify) — add the CLI-only `python -S` isolation test (`--version`, `--list-presets`, `--help`), adapted from `test_core_cli_and_launcher_help_run_without_site_packages` without the launcher parts.
  - `pyproject.toml` (modify) — remove `[project.optional-dependencies].ui`, the `super8-ui` script, and `httpx` from the dev group.
  - `uv.lock` (modify) — `uv lock`.
- Change: one studio (C2). The core CLI is unchanged and its isolation is still tested.
- Acceptance:
  - [ ] The A1 checks pass.
- Verification: A1 command, plus `uv run --no-sync pytest`
- Rollback: `git checkout main -- src/super8/web tests pyproject.toml uv.lock`

### S2 — Queue an early file selection (L20)

- Depends on: none
- Files:
  - `web/src/main.ts` (modify) — capture the first file chosen or dropped before the studio module resolves, and hand it over once it's ready.
  - `web/e2e/studio.spec.ts` (modify) — delay the studio chunk via `page.route` (same-origin), choose a file immediately, and assert the metadata appears.
- Change: no silently ignored input.
- Acceptance:
  - [ ] A2 passes.
- Verification: `cd web && npx playwright test studio`
- Rollback: revert the two files.

### S3 — CI and Pages workflow

- Depends on: S1
- Files:
  - `.github/workflows/web.yml` (create) —
    - Triggers: `pull_request` and `push` to `main`.
    - `check` job on `macos-latest` (C12; Chrome there encodes AAC):
      - checkout;
      - `astral-sh/setup-uv` + `uv sync`;
      - Python standards;
      - `actions/setup-node` (from `.nvmrc` or a pinned major), with an npm cache keyed on `web/package-lock.json`;
      - ffmpeg via `brew install ffmpeg`;
      - in `web/`: `npm ci`, `npm run check`, `npx playwright test`, `npm run parity`;
      - upload `web/test-results` (excluding `web/test-results/fixtures`, L24) and `web/parity-out` as artifacts on failure.
    - `deploy` job: `needs: check`; `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`; build, `actions/configure-pages`, `actions/upload-pages-artifact` with `path: web/dist`, `actions/deploy-pages`; `permissions: pages: write, id-token: write`; `environment: github-pages`; `concurrency: pages`.
    - Top-level `permissions: contents: read`. Pin action major versions.
- Change: D9 automation.
- Acceptance:
  - [x] actionlint is clean and the local suites pass (C13 drops the green PR check).
- Verification: `uvx --from actionlint-py actionlint .github/workflows/web.yml` → no output. Push, then `gh pr checks 8 --watch` → check passes.
- Rollback: delete the file.

### S4 — README

- Depends on: S1, S3
- Files:
  - `README.md` (modify) — replace the "Local Web UI (`super8-ui`)" section with "Browser Studio" (the A4 content), update Setup and Development (remove `--extra ui`; add the web commands), and leave the CLI sections unchanged.
- Change: user and developer docs for the browser studio.
- Acceptance:
  - [ ] The A4 checks pass.
- Verification: the A4 command
- Rollback: `git checkout README.md`

### S5 — Final standards pass

- Depends on: S1–S4
- Files: none new.
- Change: run every master standards command with a fresh mypy cache, and confirm the PR check is green after the final push.
- Acceptance:
  - [ ] A5 passes, and `gh pr checks 8` is green.
- Verification: the A5 command and `gh pr checks 8`
- Rollback: n/a

## 7. Master traceability

| Master item | How this phase advances it | Phase criterion |
|---|---|---|
| D8 | FastAPI studio removed; CLI isolation still tested; Python standards green | A1, A5 |
| D6 | Early file selection no longer ignored | A2 |
| D9 | CI on PRs, Pages deploy on `main`, README | A3, A4 |
| D1 | `web/dist` is what Pages serves, built by CI | A3 |
| D2 | Privacy guarantee documented; privacy spec runs in CI | A3, A4 |
| D3 | Render matrix runs in CI | A3, A5 |
| D4 | Parity runs in CI | A3, A5 |
| D5 | Audio specs run in CI | A3, A5 |
| D7 | Preset sync test runs in CI | A3, A5 |

## 8. Prior discoveries applied

| Ledger | Discovery | Effect on this phase |
|---|---|---|
| L12 | Untagged 1280×720 BT.709 vs BT.601 difference | S4 README documents it (A4) |
| L13 | Unmodelled FFmpeg details | Not applicable; parity still runs in CI |
| L17 | WebKit reports AAC and Opus `AudioEncoder` support; real Safari not run | S4 README lists Safari with this caveat (A4) |
| L18 | FastAPI studio leftovers | S1 removes them (A1) |
| L19 | README browser, API, save, and CSP facts | S4 documents them (A4) |
| L20 | Early file selection ignored | S2 queues it (A2) |
| L21 | Stale mypy incremental cache | A5 runs `mypy --no-incremental`; CI starts with no cache |
| L22 | Chunk size, main-thread preview | Not applicable; no change |
| L23 | Ubuntu Chrome lacks AAC encoding; audio specs fail in CI | Found during this phase; blocks A3 and A5 until the user decides |
| L24 | upload-artifact rejects colons in fixture names | Found during this phase; S3 excludes fixtures from the artifact upload on resume |
| L25 | ffmpeg-full needed for drawtext on macOS; unconfirmed on runner | Found and applied during this phase (S3) |
| L26 | Paused triggers mean no automatic deploy | Found during this phase; README documents re-enabling |

## 9. Code standards check

- [x] The diff is the smallest change that meets the acceptance criteria; no speculative abstraction, unused code, or new dependency
- [x] Existing helpers are reused where they fit; duplication the change creates is removed without adding a framework for two similar lines
- [x] Names and structure state intent; comments explain only non-obvious reasons
- [x] Every new test fails if the behavior it covers breaks; no test restates the implementation
- [x] Master standards commands pass: `uv run --no-sync ruff format --check .`, `uv run --no-sync ruff check .`, `uv run --no-sync mypy --no-incremental src tests scripts`, `uv run --no-sync pytest`, `cd web && npm run check`, `cd web && npx playwright test`, `cd web && npm run parity`

## 10. Deviations and working notes

- 2026-12-13, S3: per C12 (user decision on the L23 blocker), the check job moves to macos-latest and ffmpeg comes from Homebrew; the artifact upload excludes fixtures (L24). Plan v2.

One line per deviation: date, step, what changed, why, and any approval. Do not use this section for out-of-scope work.

- 2026-12-13, S3 and S5: per C13 the `pull_request` and `push` triggers are commented out (`workflow_dispatch` only); the green `gh pr checks 8` requirement is dropped and A3 rests on actionlint plus the local suites. Jobs are unchanged. The CI runs below are history.
- 2026-12-13, S3: first CI run on ubuntu-latest failed 3 AAC audio specs (Opus fallback; L23). On macos-latest the check job then failed only the parity contact sheet, because Homebrew `ffmpeg` has no `drawtext`; the workflow installs `ffmpeg-full` (keg-only, bin dir added to `GITHUB_PATH`). No test changed.

## 11. Closeout

- Date: 2026-12-13
- Session: p5-worker
- Result: The FastAPI studio, its extra, script, `httpx` and three test modules are gone; a CLI-only `python -S` isolation test replaces the launcher one. A file chosen or dropped before the studio chunks load is queued and loaded once ready. `.github/workflows/web.yml` defines the Python and web checks on macOS and a Pages deploy gated to `main`; its triggers are paused per C13 (manual dispatch only). The README documents the browser studio.
- Proof: CI is paused per C13 (no green run claimed; the earlier ubuntu run failed 3 AAC specs and the macOS run was cancelled while queued). Locally: ruff format and check clean, `mypy --no-incremental src tests scripts` clean, pytest 162 passed, `npm run check` (119 Vitest, build), `npx playwright test` 61 passed, `npm run parity` 19 passed.
- Verdict: addressed
- Steps complete: S1, S2, S3, S4, S5
- Verification run:
  - S1: A1 command -> no grep matches, `uv lock --check` clean, `pytest tests/test_cli.py -k site_packages` passes; full pytest 162 passed.
  - S2: `npx playwright test studio -g "before the studio"` -> 2 passed; with the `src` change stashed both fail.
  - S3: `uvx --from actionlint-py actionlint .github/workflows/web.yml` -> no output.
  - S4: A4 command -> no `super8-ui`/`extra ui` match, `connect-src` found, `super8 --help` runs.
  - S5: all standards commands pass (see Proof); CI paused per C13.

| Criterion | Verdict | Evidence |
|---|---|---|
| A1 | met | A1 command passes; pytest 162 passed |
| A2 | met | two studio specs (choose, drop) delay the studio chunk and assert the metadata appears; they fail without the fix; studio specs pass in the full run |
| A3 | met | actionlint clean; CI paused per C13 (no green run claimed); `deploy` keeps `if: push && refs/heads/main`; local suites pass |
| A4 | met | A4 command passes; README has the Browser Studio section |
| A5 | met | all standards commands pass locally (see Proof) |
| D1 (master) | met | `npm run check` builds `web/dist` with relative base and bundled same-origin assets; CI builds it and `deploy` publishes it |
| D2 (master) | met | privacy spec passes in the full e2e run, locally; CSP `connect-src 'self'` documented |
| D3 (master) | met | render specs (32) pass locally |
| D4 (master) | met | `npm run parity` 19 passed locally (max 4.25/255 earlier); contact sheet written to `web/parity-out/contact-sheet.png`; by-eye review of the sheet was done in P2 and the look code is unchanged |
| D5 (master) | met | audio specs (9) pass locally, where Chrome encodes AAC |
| D6 (master) | met | studio specs pass incl. the new early-file specs |
| D7 (master) | met | `tests/test_web_presets.py` runs in pytest locally |
| D8 (master) | met | `src/super8/web/` removed, no `super8-ui` or `ui` extra; CLI isolation test passes; Python standards pass |
| D9 (master) | met | amended D9 (C13): workflow defines the macOS check job and the main-gated deploy job with triggers commented out, actionlint clean; README documents the studio, browsers, privacy and how to re-enable CI and Pages; `npm run check` passes. CI itself is paused per C13, not run |

**Discoveries no earlier plan predicted:**

| ID | Discovery | Type | Applies to | Action written |
|---|---|---|---|---|
| P5-d1 | Homebrew `ffmpeg` lacks the `drawtext` filter that the parity contact sheet needs; `ffmpeg-full` (keg-only) has it, so the workflow installs that and prepends its bin to `GITHUB_PATH` | note | CI | none |
| P5-d2 | `deploy` is gated to push on `main` and, with the triggers paused (C13), cannot run automatically; Pages must be enabled once (Settings, Pages, GitHub Actions) | note | after merge | README documents it |
| P5-d3 | The `ffmpeg-full` install fix for the macOS contact sheet was never confirmed on a runner because the rerun was cancelled while queued | note | CI re-enable | none |

**Master updates written:** none (coordinator owns master.md)
**Next-phase updates written:** none; this is the last phase
**Remaining work and handoff:** a human uncomments the `pull_request` and `push` triggers in `web.yml` (C13) and enables Pages; the macOS CI job is untested end to end (last CI evidence: macOS run got 61 e2e and 18 parity passing, then the contact sheet failed on `drawtext`; the `ffmpeg-full` fix was never confirmed in CI).
