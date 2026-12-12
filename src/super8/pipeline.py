"""Single-video Super 8 render pipeline orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from super8.errors import OutputExistsError
from super8.ffmpeg import probe_media, run_ffmpeg
from super8.filtergraph import build_ffmpeg_command
from super8.models import MediaInfo, RenderOptions


@dataclass(frozen=True, slots=True)
class RenderResult:
    """Structured result of a single Super 8 render (or dry-run)."""

    input_path: Path
    output_path: Path
    media_info: MediaInfo
    command: tuple[str, ...]
    dry_run: bool


def render_video(
    input_path: Path | str,
    output_path: Path | str,
    options: RenderOptions | None = None,
    *,
    dry_run: bool = False,
) -> RenderResult:
    """Probe an input video, build the Super 8 FFmpeg command, and optionally render it."""
    resolved_options = options if options is not None else RenderOptions()
    in_path = Path(input_path)
    out_path = Path(output_path)

    media_info = probe_media(in_path)
    if not dry_run and not resolved_options.overwrite and out_path.exists():
        raise OutputExistsError(out_path)

    command = build_ffmpeg_command(in_path, out_path, resolved_options, media_info)
    if not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        run_ffmpeg(command)

    return RenderResult(
        input_path=in_path,
        output_path=out_path,
        media_info=media_info,
        command=tuple(command),
        dry_run=dry_run,
    )
