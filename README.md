# super8

Convert digital video files or folders into authentic Super 8 film-style MP4 videos using FFmpeg.

`super8` is a zero-dependency Python CLI that builds deterministic, fully procedural FFmpeg filtergraphs—no external LUTs or overlay video files required. By default it renders playable H.264 MP4 (`libx264`, `yuv420p`, `+faststart`) at 4:3 (`960x720`), 18 fps, with film stock color grading, highlight halation, organic film grain, subtle gate weave and flicker, vignette, an optional rounded film gate with left sprocket perforation, and warm vintage magnetic-stripe audio.

## Prerequisites

- **FFmpeg & FFprobe** on `PATH` (standard build with `libx264` and `aac`, e.g. `brew install ffmpeg` on macOS)
- **Python 3.11+** and **[uv](https://docs.astral.sh/uv/)**

## Setup

```bash
uv sync
uv run super8 --version
```

You can invoke the CLI either via `uv run super8` or `uv run python -m super8`.

## Film Stock Presets

Run `uv run super8 --list-presets` to inspect available stocks:

| Preset | Stock | Character |
|---|---|---|
| `kodachrome` *(default)* | Kodachrome 40 | Warm ambers and rich reds, punchy contrast, and warm highlight halation. |
| `ektachrome` | Ektachrome 100D | Cooler shadows, vivid blues and cyans, cleaner highlights, and finer grain. |
| `trix` | Tri-X 7266 | High-contrast black-and-white reversal stock with pronounced film grain. |

## Usage Examples

### Single file (default Kodachrome 40, 18 fps, border, vintage audio)

Writes `vacation_super8.mp4` alongside the input file:

```bash
uv run super8 vacation.mp4
```

Specify a custom output path:

```bash
uv run super8 vacation.mp4 -o out/vacation_k40.mp4
```

### Custom film stock and overrides

High-contrast black-and-white Tri-X at 24 fps, pillarboxed 4:3, no border, silent output:

```bash
uv run super8 clip.mov -o clip_trix.mp4 \
  --preset trix \
  --fps 24 \
  --grain 1.4 \
  --no-border \
  --audio silent \
  --aspect pillarbox
```

### Keep original aspect ratio

Preserve the source aspect ratio (16:9, 9:16 vertical, etc.) while keeping Super 8 720p grain, halation, and weave scale:

```bash
uv run super8 clip.mp4 --aspect original
```

### Fast preview before full render

Render a 5-second preview (`vacation_super8_preview.mp4` by default):

```bash
uv run super8 --preview vacation.mp4
```

Render a custom 3-second preview starting 12 seconds into the clip:

```bash
uv run super8 vacation.mp4 --preview-seconds 3 --preview-start 12 --preset ektachrome
```

### Inspect the generated FFmpeg command (`--dry-run`)

Print the exact shell-escaped `ffmpeg` command without executing it:

```bash
uv run super8 vacation.mp4 --preset kodachrome --dry-run
```

### Batch processing (folders and multiple files)

Process all supported videos (`.mp4`, `.mov`, `.mkv`, `.avi`, `.webm`, `.m4v`, non-recursive) in a folder into an output directory:

```bash
uv run super8 ./raw_clips -o ./super8_exports --preset ektachrome
```

Or pass multiple files explicitly (writes `<stem>_super8.mp4` alongside each source when `-o` is omitted):

```bash
uv run super8 reel1.mp4 reel2.mov --overwrite
```

## CLI Options

Matches `uv run super8 --help`:

| Option | Default | Description |
|---|---|---|
| `inputs` | — | One or more input video files or directories to process. |
| `-o`, `--output OUTPUT` | alongside input | Output MP4 path (single input) or output directory (batch mode). Defaults to `<stem>_super8.mp4` (or `<stem>_super8_preview.mp4` with `--preview`). |
| `-p`, `--preset {kodachrome,ektachrome,trix}` | `kodachrome` | Film stock preset. |
| `--fps FPS` | `18` | Output frame rate in frames per second (classic Super 8: `18` or `24`). |
| `--grain GRAIN` | `1.0` | Film grain intensity multiplier from `0.0` to `2.0`. |
| `--border` / `--no-border` | `--border` | Include or disable the rounded Super 8 film gate and left sprocket border. |
| `--audio {vintage,silent,keep}` | `vintage` | Audio treatment: `vintage` (mono band-limited + subtle tape hiss), `silent` (strip audio), or `keep` (AAC re-encode). Silent input videos are handled gracefully. |
| `--aspect {crop,pillarbox,original}` | `crop` | Aspect ratio handling: `crop` (4:3 center crop), `pillarbox` (4:3 with black bars), or `original` (preserve source aspect ratio with short edge capped at 720p for authentic Super 8 grain/halation scale). |
| `--crf CRF` | `18` | H.264 Constant Rate Factor (`0`–`51`; lower is higher quality). |
| `--preview` | off | Render a short 5-second preview clip with `_super8_preview.mp4` default naming. |
| `--preview-seconds SECONDS` | — | Custom preview duration in seconds (implies `--preview`). |
| `--preview-start SECONDS` | `0.0` | Start timestamp in seconds for preview rendering. |
| `--dry-run` | off | Print the generated FFmpeg command(s) without executing FFmpeg. |
| `-y`, `--overwrite` | off | Overwrite existing output file(s) instead of exiting with an error. |
| `--list-presets` | — | List available film stock presets and exit. |
| `--version` | — | Print the `super8` version and exit. |

## Development

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest
```
