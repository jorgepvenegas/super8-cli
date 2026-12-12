# super8

Convert digital video files or folders into authentic Super 8 film-style MP4 videos using FFmpeg.

`super8` is a zero-dependency Python CLI that builds deterministic, fully procedural FFmpeg filtergraphs—no external LUTs or overlay video files required. By default it renders playable H.264 MP4 (`libx264`, `yuv420p`, `+faststart`) at 4:3 `720p` (`960x720`, configurable via `--resolution`), 18 fps, with film stock color grading, highlight halation, organic film grain, subtle gate weave and flicker, vignette, an optional rounded film gate with left sprocket perforation, opt-in procedural film wear (`--wear`) and boundary splice flashes (`--splice-flash`), and warm vintage magnetic-stripe audio.

## Prerequisites

- **FFmpeg & FFprobe** on `PATH` (standard build with `libx264` and `aac`, e.g. `brew install ffmpeg` on macOS)
- **Python 3.11+** and **[uv](https://docs.astral.sh/uv/)**

## Setup

The core `super8` CLI has zero third-party Python dependencies:

```bash
uv sync
uv run super8 --version
```

You can invoke the CLI either via `uv run super8` or `uv run python -m super8`.

To include the optional local web studio (`super8-ui`), install the `ui` extra:

```bash
uv sync --extra ui
```

(Or `pip install 'super8[ui]'` when installing from a package environment.)

## Film Stock Presets

Run `uv run super8 --list-presets` to inspect all 17 available stocks grouped chronologically by decade (`1920s`–`2010s`):

| Decade | Preset | Stock | Character |
|---|---|---|---|
| 1920s | `nitrate` | Nitrate Sepia | Warm sepia-toned silent-era silver halide with heavy flicker and soft optics. |
| 1930s | `technicolor` | Technicolor Three-Strip | Lush dye-transfer primaries, rich crimsons, emerald greens, and warm glow. |
| 1940s | `plusx` | Plus-X 7265 | Classic medium-speed black-and-white with smooth tones and fine grain. |
| 1950s | `anscochrome` | Anscochrome 50 | Pastel mid-century reversal with dusty rose warmth and soft cyan skies. |
| 1960s | `trix` | Tri-X 7266 | High-contrast black-and-white reversal stock with pronounced film grain. |
| 1960s | `fujichrome` | Fujichrome R25 | Single-8 daylight reversal with crisp emerald greens and fine grain. |
| 1960s | `doublex` | Double-X 5222 | Cinema black-and-white negative with moody midtones and gritty grain. |
| 1970s | `kodachrome` *(default)* | Kodachrome 40 | Warm ambers and rich reds, punchy contrast, and warm highlight halation. |
| 1970s | `ektachrome160` | Ektachrome 160 | High-speed 1970s tungsten stock with gritty grain and cool teal shadows. |
| 1970s | `agfachrome` | Agfachrome Moviechrome | European reversal stock with earthy olive greens and warm ochre tones. |
| 1980s | `eastman5247` | Eastman 5247 | 1980s Hollywood tungsten negative with amber highlights and cyan shadows. |
| 1990s | `velvia` | Velvia 50 | Ultra-vivid 1990s slide stock with saturated primaries and fine grain. |
| 1990s | `crossprocess` | Cross-Processed E-6 | Experimental E-6 in C-41 look with acid green highlights and teal shadows. |
| 2000s | `ektachrome` | Ektachrome 100D | Cooler shadows, vivid blues and cyans, cleaner highlights, and finer grain. |
| 2000s | `vision3_200t` | Vision3 200T | Versatile tungsten cinema negative with cool shadows and red halation. |
| 2010s | `vision3_50d` | Vision3 50D | Ultra-fine-grain daylight negative with neutral color and wide latitude. |
| 2010s | `vision3_500t` | Vision3 500T | High-speed tungsten cinema negative with cool shadows and crimson glow. |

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

Or render a 1920s sepia silent-era look with `nitrate` (or a modern 2010s tungsten look with `vision3_500t`):

```bash
uv run super8 clip.mov -o clip_nitrate.mp4 --preset nitrate --wear 0.35
```

### 1080p master with procedural film wear and splice flashes

Render a 1080p (`1440x1080`) Kodachrome master with sparse procedural dust/scratches and head/tail splice flashes:

```bash
uv run super8 clip.mp4 -o clip_1080p_reel.mp4 \
  --resolution 1080p \
  --wear 0.45 \
  --splice-flash both
```

### Keep original aspect ratio

Preserve the source aspect ratio (16:9, 9:16 vertical, etc.) with short edge capped by `--resolution` (`720p` default) and proportionally scaled Super 8 grain, halation, and weave:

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
| `-p`, `--preset PRESET` | `kodachrome` | Film stock preset (run `--list-presets` to see all 17 stocks grouped by decade from the 1920s through the 2010s). |
| `--fps FPS` | `18` | Output frame rate in frames per second (classic Super 8: `18` or `24`). |
| `--grain GRAIN` | `1.0` | Film grain intensity multiplier from `0.0` to `2.0`. |
| `--wear WEAR` | `0.0` | Procedural film wear (sparse dust specks and vertical scratches) intensity from `0.0` to `1.0`. |
| `--splice-flash {none,start,end,both}` | `none` | Optional overexposure light-leak flash at clip boundaries: `none`, `start`, `end`, or `both`. |
| `--border` / `--no-border` | `--border` | Include or disable the rounded Super 8 film gate and left sprocket border. |
| `--audio {vintage,silent,keep}` | `vintage` | Audio treatment mode: `vintage` (mono band-limited + subtle tape hiss), `silent` (strip audio), or `keep` (AAC re-encode). Silent input videos are handled gracefully. |
| `--resolution {480p,720p,1080p}` | `720p` | Output resolution preset: `480p` (`640x480`), `720p` (`960x720`), or `1080p` (`1440x1080`) for 4:3, or short-edge cap with `--aspect original`. |
| `--aspect {crop,pillarbox,original}` | `crop` | Output aspect ratio handling: `crop` (4:3 center crop), `pillarbox` (4:3 with black bars), or `original` (preserve source aspect ratio with short edge capped by `--resolution`). |
| `--crf CRF` | `18` | H.264 Constant Rate Factor (`0`–`51`; lower is higher quality). |
| `--preview` | off | Render a short 5-second preview clip with `_super8_preview.mp4` default naming. |
| `--preview-seconds SECONDS` | — | Custom preview duration in seconds (implies `--preview`). |
| `--preview-start SECONDS` | `0.0` | Start timestamp in seconds for preview rendering. |
| `--dry-run` | off | Print the generated FFmpeg command(s) without executing FFmpeg. |
| `-y`, `--overwrite` | off | Overwrite existing output file(s) instead of exiting with an error. |
| `--list-presets` | — | List available film stock presets and exit. |
| `--version` | — | Print the `super8` version and exit. |

## Local Web UI (`super8-ui`)

Launch an interactive local browser studio powered by the same FFmpeg filtergraph engine—bound strictly to `127.0.0.1` by default with no external services or frontend build step:

```bash
uv sync --extra ui
uv run super8-ui
```

With the studio running at `http://127.0.0.1:8000`, you can:

- Drag and drop a local video clip and inspect its probed resolution, frame rate, duration, and audio metadata
- Browse 17 film stock presets spanning the 1920s–2010s with decade filter pills and color swatches, then tune `resolution`, `fps`, `grain`, `wear`, `splice-flash`, `aspect`, `border`, `audio`, and `crf`
- Scrub any timestamp and compare the styled Super 8 frame against the aspect-matched original using a before/after split slider
- Render and play a short preview MP4 clip in the browser
- Copy the equivalent `super8` CLI command or raw `--dry-run` FFmpeg command
- Render and download the full Super 8 MP4 output

If you run `super8-ui` without installing the `[ui]` extra (`fastapi`, `uvicorn`, `python-multipart`), it exits with an actionable install hint while keeping the core `super8` CLI strictly zero-dependency.

### Launcher Options

Matches `uv run super8-ui --help`:

| Option | Default | Description |
|---|---|---|
| `--host HOST` | `127.0.0.1` | Host interface to bind the local server to. Non-loopback hosts emit a warning because Super 8 Studio is unauthenticated and intended for local-only use. |
| `--port PORT` | `8000` | TCP port to listen on (`1`–`65535`). |
| `--no-open` | off | Do not automatically open the studio URL in your default web browser. |
| `--version` | — | Print the `super8-ui` version and exit. |

## Development

Install the dev dependencies together with the optional `ui` extra so the full test suite (CLI, web API, web UI, and launcher) can run:

```bash
uv sync --extra ui
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest
```
