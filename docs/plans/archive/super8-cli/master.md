# Master Plan — Super 8 Film CLI

- Plan ID: `super8-cli`
- Master version: 6
- Status: complete
- Created: 2026-12-12
- Source: user request (2026-12-12)
- Size: large
- Mode: standard
- Mode authorized by: none
- Owner: coordinator
- Plan directory: `docs/plans/archive/super8-cli`
- Branch: `plan/super8-cli`
- History: per-phase

`Status` is one of `draft`, `active`, `complete`, or `blocked`. `approve` sets `active`; `close` sets `complete` when every phase is done.

`Mode` is `standard` or `yolo`. In `yolo` mode the user authorizes the coordinator to approve and implement every phase without further review; it still never merges, deploys, or marks the PR ready. `Mode authorized by` records `<user>, <date>` and is required for `yolo`.

`History` is `per-phase` or `keep`. `per-phase` lets the condense gate rebuild the branch as one commit per phase before review. `keep` disables condensing and preserves every planning and closeout commit.

## 1. Objective

Provide a Python CLI (`super8`) powered by FFmpeg that converts existing digital video files (single clips or batches/folders) into authentic Super 8 film-style MP4 videos. Users can choose classic film stock presets (`kodachrome`, `ektachrome`, `trix`), customize key parameters (frame rate, grain intensity, border toggle, audio treatment, aspect handling), render fast short previews before full encoding, and inspect generated FFmpeg commands via `--dry-run`.

## 2. Goal flow

A high-level view of the user-visible outcome for the person approving phases. Keep it to the main path and avoid implementation detail.

```mermaid
flowchart LR
    A["Digital video files<br/>single clip or folder"] --> B["Run super8 CLI<br/>choose stock preset & overrides"]
    B --> C["Preview or inspect<br/>optional short clip or dry-run"]
    C --> D["Apply Super 8 pipeline<br/>4:3, 18/24 fps, grade, grain, weave, border & audio"]
    D --> E["Playable Super 8 MP4<br/>ready to watch or share"]
```

## 3. Definition of done

- [x] D1 — Repository is a packaged `uv` Python project (`super8`) with passing format, lint, type-check, and test suites — verify: `uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest`
- [x] D2 — Filtergraph engine renders playable 4:3 Super 8 MP4 videos at 18 or 24 fps with procedural film stock grading (`kodachrome`, `ektachrome`, `trix`), halation/warm glow, film grain, subtle gate weave, and vignette — verify: `uv run pytest tests/test_filtergraph.py tests/test_render_integration.py`
- [x] D3 — Optional rounded-gate / sprocket border (`--border` / `--no-border`) and audio modes (`silent`, `vintage`, `keep`) produce verified video/audio streams, including muted output with no audio stream for `silent` and graceful handling of silent input videos — verify: `uv run pytest tests/test_render_integration.py`
- [x] D4 — `super8` CLI supports single-file and batch (multiple files or directory) processing, stock presets, key overrides (`--fps`, `--grain`, `--border`/`--no-border`, `--audio`, `--aspect`), `--preview` short-clip rendering, and `--dry-run` command output — verify: `uv run pytest tests/test_cli.py && uv run super8 --help`
- [x] D5 — Actionable error handling and non-zero exit codes for missing `ffmpeg`/`ffprobe`, missing/unreadable input files, empty directories, and existing output paths unless `--overwrite` is passed — verify: `uv run pytest tests/test_cli.py`
- [x] D6 — `README.md` documents prerequisites (`ffmpeg`), `uv` usage, film stock presets, CLI flags, and single/batch/preview examples matching `super8 --help` — verify: `test -s README.md && uv run super8 --help`

## 4. Code standards

| Topic | Rule or command |
|---|---|
| Source of truth | `pyproject.toml` (created in P1) |
| Format | `uv run ruff format --check .` |
| Lint | `uv run ruff check .` |
| Type check | `uv run mypy src tests` |
| Tests | `uv run pytest` |
| Project rules | Zero third-party runtime dependencies (Python stdlib + system `ffmpeg`/`ffprobe` only). Keep filtergraph construction pure and deterministic, separated from subprocess execution. |

## 5. Non-goals

- GUI, desktop app, or web frontend (deferred to future iterations)
- Loading external `.cube` LUT files or external video overlay assets (v1 is fully procedural via FFmpeg)
- Real-time camera/stream capture or custom GPU shaders outside FFmpeg
- Multi-clip timeline editing, transitions, or subtitle burn-in

## 6. Current state and assumptions

| Area | Evidence | Constraint or surprise |
|---|---|---|
| Request | User request (2026-12-12) + intake answers | Source: user request. Problem: no CLI exists to stylize digital videos as Super 8 film. Outcome: `uv`-managed Python CLI wrapping FFmpeg for procedural Super 8 look (4:3, 18/24 fps, Kodachrome/Ektachrome/Tri-X, grain, gate weave, halation, vignette, optional gate/sprocket border, silent/vintage/keep audio), single + batch + `--preview` + `--dry-run`. Constraints: system `ffmpeg`/`ffprobe`, stdlib runtime. Non-goals: GUI, external LUTs/overlays. Size: large (3 phases). |
| Repository | `/Users/jorge/code/qwen4` inspected 2026-12-12 | Empty project directory (only `.agents/`, `.pi/`, `skills-lock.json`). Initialized local git repo (`main` branch + `plan/super8-cli` branch) with no remote configured. |
| FFmpeg toolchain | `ffmpeg -version` & `ffmpeg -filters` (2026-12-12) | Local `ffmpeg` 9.0.2 (`ffmpeg-full` via Homebrew) and `ffprobe` present with `libx264`, `noise`, `vignette`, `curves`, `eq`, `colorbalance`, `colorchannelmixer`, `gblur`, `blend`, `crop`, `pad`, `scale`, `fps`, `geq`, `unsharp`, `highpass`, `lowpass`, `anoisesrc`, `amix`, `compand`, `drawbox`, `format`, `hue`, `rgbashift`, `tmix`. |
| Python runtime | `uv python list --only-installed` (2026-12-12) | `uv` installed; Python 3.11.12, 3.12.13, 3.13.2, 3.14.4, 3.15.2 available. Will pin `.python-version` to `3.13` with `requires-python = ">=3.11"` so dev tools (`mypy`, `ruff`, `pytest`) have reliable prebuilt wheels. |
| Baseline | `git status --short` (clean on `plan/super8-cli`) | No existing source code or tests yet; P1 establishes baseline tooling and test suite. |

**Assumptions:** End users have `ffmpeg` and `ffprobe` on `PATH` with standard GPL filters (`libx264`, `aac`, `noise`, `vignette`, `gblur`, `curves`, `geq`). Verified locally on FFmpeg 9.0.2; P2 integration tests will verify every exact filter expression against real `ffmpeg`.
**Unknowns:** Performance of procedural gate-weave/border filter expressions (e.g., `geq` vs `crop`/`pad`/`drawbox` mask) on 1080p clips — P2 will benchmark and select fast FFmpeg expressions so rendering remains practical on CPU.

## 7. Phase map

| ID | Phase | Outcome | Depends on | Status | Plan |
|---|---|---|---|---|---|
| P1 | Project Scaffold, Presets, and Media Probe | Packaged uv Python project with FilmStock presets, RenderOptions models, ffprobe inspection, and ffmpeg runner verified by unit tests and quality checks. | none | done | [plan](phases/01-project-scaffold-presets-and-media-probe/plan.md) |
| P2 | Procedural Super 8 FFmpeg Filtergraph Engine | Complete procedural Super 8 video/audio filtergraph (4:3 framing, 18/24 fps, Kodachrome/Ektachrome/Tri-X grades, halation, grain, gate weave, vignette, optional sprocket/gate border, silent/vintage/keep audio) verified against real ffmpeg renders. | P1 | done | [plan](phases/02-procedural-super-8-ffmpeg-filtergraph-engine/plan.md) |
| P3 | CLI Interface, Batch Processing, Preview, and Docs | User-facing super8 CLI supporting single-file and batch inputs, presets and overrides, --preview, --dry-run, error handling, end-to-end tests, and README usage documentation. | P2 | done | [plan](phases/03-cli-interface-batch-processing-preview-and-docs/plan.md) |

Status: `planned`, `ready`, `in_progress`, `done`, `blocked`, `needs_replan`, `superseded`.
`ready` means the user has explicitly approved that phase plan. A written plan is not `ready` until it passes the approval gate. Later phases may stay as outlines; add them with `add-phase --outline`, then write the plan with `write-plan` just before the phase starts and stop for approval, unless the master records `Mode: yolo`.

A phase plan with `Parallel safe: yes` may be approved before its dependencies are done. Use it only for phases the master explicitly marks independent.

## 8. Cross-phase decisions

Append-only. Supersede a decision with a new row; never delete history.

| ID | Date | Decision | Reason | Affects |
|---|---|---|---|---|
| C1 | 2026-12-12 | Python 3.11+ (`uv`, `.python-version` pinned to `3.13`), zero third-party runtime dependencies, dev toolchain `ruff` + `mypy` + `pytest`. | Matches user choice, keeps CLI fast and dependency-light, ensures reliable dev tool wheels while remaining broadly compatible. | all |
| C2 | 2026-12-12 | Three built-in film stock presets: `kodachrome` (default: warm ambers/reds, rich contrast, warm halation), `ektachrome` (cooler shadows, vivid blues/cyans, finer grain), `trix` (high-contrast B&W with pronounced grain). | Covers the three iconic Super 8 film stocks cleanly with predictable preset parameters. | P1, P2, P3 |
| C3 | 2026-12-12 | Default Super 8 output: H.264 MP4 (`libx264`, `yuv420p`, `+faststart`), 4:3 frame (`960x720`, `crop` default or `pillarbox`), `18` fps (`24` supported), `vintage` audio default (`silent` and `keep` supported), rounded gate/sprocket border enabled by default (`--no-border` to disable). | Authentic Super 8 defaults with modern playback compatibility across macOS/web/mobile players. | P1, P2, P3 |
| C4 | 2026-12-12 | Batch mode accepts multiple file paths and/or directories (non-recursive scan for `.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`), writing outputs into `--output` directory or alongside each source file with `_super8.mp4` suffix when omitted. | Predictable, non-destructive default naming for both single-file and multi-file workflows. | P3 |

## 9. Discovery ledger

Append-only. One row per discovery that changed or could change a plan. Use `note` for findings worth keeping with no plan change.

| ID | Date | Phase | Affects | Discovery | Type | Action taken | Status |
|---|---|---|---|---|---|---|---|
| L1 | 2026-12-12 | P1 | all | Repository contains Python skill scripts under .agents/; pyproject.toml sets [tool.ruff] extend-exclude = ['.agents', '.pi'] so repo-wide ruff checks stay scoped to project code. | note | Recorded in pyproject.toml; keep extend-exclude intact in future edits. | applied |
| L2 | 2026-12-12 | P2 | P2,P3 | Single-frame border mask (color + trim=end_frame=1 + geq + overlay repeatlast=1) keeps 2s 960x720 CPU renders under 1s and retires R1; monochrome Tri-X uses luma-only noise (c1s=0:c2s=0) and chroma-neutral border RGB. | note | Applied in src/super8/filtergraph.py; keep CLI preview/border defaults aligned in P3. | applied |

Types: `note`, `phase-amend`, `next-phase-amend`, `master-amend`, `new-phase`, `scope-change`, `plan-defect`.
Statuses: `open`, `applied`, `superseded`, `wontfix`. Only `superseded` rows are skipped by discovery propagation.

Every row must have an `Affects` value: `all`, one phase ID, or a comma-separated list/range such as `P3–P5`. `check` fails a `ready`, `in_progress`, or `done` phase that does not list every affecting row in its `Prior discoveries applied` table.

## 10. Open questions, risks, and blockers

| ID | Question or risk | Owner | Needed by | Status |
|---|---|---|---|---|
| R1 | Complex per-pixel FFmpeg expressions (`geq`) can be slow on high-res video; procedural gate/sprocket mask and weave must be kept lightweight or generated once as a cached single-frame overlay/alpha mask within FFmpeg. | Coordinator / P2 worker | P2 | resolved |
| R2 | Input videos without an audio track must not fail when `--audio vintage` or `--audio keep` is selected. | P2 worker | P2 | resolved |
| R3 | No git remote configured on this local repository, so draft PR creation on GitHub is unavailable unless a remote is added later. | User | End of plan | open |

## 11. Closeout history

| Phase | Date | Verdict | Criteria met | Commit | Report |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | addressed | A1, A2, A3, A4 | f59a206 | [report](phases/01-project-scaffold-presets-and-media-probe/plan.md) |
| P2 | 2026-12-12 | addressed | A1, A2, A3, A4 | cedeecc | [report](phases/02-procedural-super-8-ffmpeg-filtergraph-engine/plan.md) |
| P3 | 2026-12-12 | addressed | A1, A2, A3, A4 | 0245eb0 | [report](phases/03-cli-interface-batch-processing-preview-and-docs/plan.md) |

## 12. Resume brief

- Current phase: none
- Last verdict: addressed
- Next action: Decide whether to keep (archive) or remove the completed plan files on `plan/super8-cli`, then condense branch history (`History: per-phase`).
- Open decisions: none
- PR: none (local git repository has no remote configured)
- Last updated: 2026-12-12
