"""Single-video Super 8 render pipeline orchestration."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from super8.errors import InvalidOptionError, OutputExistsError
from super8.ffmpeg import probe_media, run_ffmpeg
from super8.filtergraph import build_ffmpeg_command, build_preview_frame_command
from super8.models import MediaInfo, RenderOptions


@dataclass(frozen=True, slots=True)
class RenderResult:
    """Structured result of a single Super 8 render (or dry-run)."""

    input_path: Path
    output_path: Path
    media_info: MediaInfo
    command: tuple[str, ...]
    dry_run: bool


@dataclass(frozen=True, slots=True)
class PreviewFrameResult:
    """Structured result of a single-frame JPEG preview render."""

    input_path: Path
    output_path: Path
    media_info: MediaInfo
    timestamp: float
    styled: bool
    command: tuple[str, ...]


def clamp_preview_timestamp(timestamp: float, duration: float) -> float:
    """Clamp a seek timestamp safely within ``[0.0, max(0.0, duration - 0.05)]``."""
    if isinstance(timestamp, bool) or not math.isfinite(timestamp):
        raise InvalidOptionError(f"timestamp must be a finite number, got {timestamp!r}.")
    if timestamp <= 0.0 or duration <= 0.0:
        return 0.0
    max_timestamp = max(0.0, duration - 0.05)
    return min(timestamp, max_timestamp)


def render_video(
    input_path: Path | str,
    output_path: Path | str,
    options: RenderOptions | None = None,
    *,
    dry_run: bool = False,
    media_info: MediaInfo | None = None,
) -> RenderResult:
    """Probe an input video, build the Super 8 FFmpeg command, and optionally render it."""
    resolved_options = options if options is not None else RenderOptions()
    in_path = Path(input_path)
    out_path = Path(output_path)

    resolved_media = media_info if media_info is not None else probe_media(in_path)
    if not dry_run and not resolved_options.overwrite and out_path.exists():
        raise OutputExistsError(out_path)

    command = build_ffmpeg_command(in_path, out_path, resolved_options, resolved_media)
    if not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(command)

    return RenderResult(
        input_path=in_path,
        output_path=out_path,
        media_info=resolved_media,
        command=tuple(command),
        dry_run=dry_run,
    )


def render_preview_frame(
    input_path: Path | str,
    output_path: Path | str,
    options: RenderOptions | None = None,
    *,
    timestamp: float = 0.0,
    styled: bool = True,
    quality: int = 3,
    media_info: MediaInfo | None = None,
) -> PreviewFrameResult:
    """Render a single styled or aspect-matched original JPEG preview frame."""
    resolved_options = options if options is not None else RenderOptions()
    in_path = Path(input_path)
    out_path = Path(output_path)

    resolved_media = media_info if media_info is not None else probe_media(in_path)
    clamped_timestamp = clamp_preview_timestamp(timestamp, resolved_media.duration)
    if not resolved_options.overwrite and out_path.exists():
        raise OutputExistsError(out_path)

    command = build_preview_frame_command(
        in_path,
        out_path,
        resolved_options,
        resolved_media,
        timestamp=clamped_timestamp,
        styled=styled,
        quality=quality,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(command)

    return PreviewFrameResult(
        input_path=in_path,
        output_path=out_path,
        media_info=resolved_media,
        timestamp=clamped_timestamp,
        styled=styled,
        command=tuple(command),
    )
