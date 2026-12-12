"""Subprocess wrappers for ffprobe media inspection and ffmpeg execution."""

from __future__ import annotations

import json
import math
import shlex
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path

from super8.errors import FFmpegExecutionError, FFmpegNotFoundError, MediaProbeError
from super8.models import MediaInfo


def find_binary(name: str) -> str:
    """Locate an external binary on PATH or raise FFmpegNotFoundError."""
    resolved = shutil.which(name)
    if resolved is None:
        raise FFmpegNotFoundError(name)
    return resolved


def format_command(args: Sequence[str]) -> str:
    """Format a command argv sequence into a copy-pasteable shell string."""
    return shlex.join(args)


def _parse_frame_rate(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        rate = float(value)
        return rate if math.isfinite(rate) and rate > 0.0 else None
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.upper() == "N/A":
        return None
    try:
        rate = float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return None
    return rate if math.isfinite(rate) and rate > 0.0 else None


def _parse_positive_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if value > 0 else None


def _parse_duration(
    video_stream: Mapping[str, object],
    format_info: Mapping[str, object],
) -> float:
    for candidate in (format_info.get("duration"), video_stream.get("duration")):
        if isinstance(candidate, bool) or candidate is None:
            continue
        if isinstance(candidate, (int, float)):
            duration = float(candidate)
        elif isinstance(candidate, str):
            text = candidate.strip()
            if not text or text.upper() == "N/A":
                continue
            try:
                duration = float(text)
            except ValueError:
                continue
        else:
            continue
        if math.isfinite(duration) and duration >= 0.0:
            return duration
    return 0.0


def _extract_rotation_degrees(video_stream: Mapping[str, object]) -> int:
    """Return stream rotation in degrees (0, 90, 180, 270) from side data or tags."""
    side_data_list = video_stream.get("side_data_list")
    if isinstance(side_data_list, list):
        for item in side_data_list:
            if not isinstance(item, dict):
                continue
            rotation = item.get("rotation")
            if isinstance(rotation, (int, float)) and not isinstance(rotation, bool):
                return round(rotation) % 360

    tags = video_stream.get("tags")
    if isinstance(tags, dict):
        rotate_tag = tags.get("rotate")
        if isinstance(rotate_tag, str):
            try:
                return round(float(rotate_tag.strip())) % 360
            except ValueError:
                pass
    return 0


def _select_video_stream(streams: list[dict[str, object]]) -> dict[str, object] | None:
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    if not video_streams:
        return None
    for stream in video_streams:
        disposition = stream.get("disposition")
        if isinstance(disposition, dict) and disposition.get("attached_pic") == 1:
            continue
        return stream
    return video_streams[0]


def _parse_probe_payload(payload: str, source: Path | str) -> MediaInfo:
    try:
        raw: object = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise MediaProbeError(f"Failed to parse ffprobe JSON for {source}: {exc}") from exc

    if not isinstance(raw, dict):
        raise MediaProbeError(f"Unexpected ffprobe output format for {source}.")

    raw_streams = raw.get("streams")
    if not isinstance(raw_streams, list):
        raise MediaProbeError(f"Missing streams list in ffprobe output for {source}.")

    streams: list[dict[str, object]] = [
        stream for stream in raw_streams if isinstance(stream, dict)
    ]

    video_stream = _select_video_stream(streams)
    if video_stream is None:
        raise MediaProbeError(f"No video stream found in {source}.")

    width = _parse_positive_int(video_stream.get("width"))
    height = _parse_positive_int(video_stream.get("height"))
    if width is None or height is None:
        raise MediaProbeError(f"Video stream in {source} is missing valid dimensions.")

    # FFmpeg auto-rotates decoded frames before filter_complex; expose display dimensions.
    if _extract_rotation_degrees(video_stream) in (90, 270):
        width, height = height, width

    # Some variable-frame-rate or synthetic streams report avg_frame_rate as "0/0".
    fps = _parse_frame_rate(video_stream.get("avg_frame_rate"))
    if fps is None:
        fps = _parse_frame_rate(video_stream.get("r_frame_rate"))
    if fps is None:
        raise MediaProbeError(f"Could not determine frame rate for {source}.")

    raw_format = raw.get("format")
    format_info: dict[str, object] = raw_format if isinstance(raw_format, dict) else {}
    duration = _parse_duration(video_stream, format_info)

    raw_video_codec = video_stream.get("codec_name")
    video_codec = (
        raw_video_codec if isinstance(raw_video_codec, str) and raw_video_codec else "unknown"
    )

    audio_stream = next(
        (stream for stream in streams if stream.get("codec_type") == "audio"),
        None,
    )
    has_audio = audio_stream is not None
    audio_codec: str | None = None
    if audio_stream is not None:
        raw_audio_codec = audio_stream.get("codec_name")
        if isinstance(raw_audio_codec, str) and raw_audio_codec:
            audio_codec = raw_audio_codec

    return MediaInfo(
        width=width,
        height=height,
        fps=fps,
        duration=duration,
        has_audio=has_audio,
        video_codec=video_codec,
        audio_codec=audio_codec,
    )


def probe_media(path: Path | str) -> MediaInfo:
    """Inspect a media file with ffprobe and return structured MediaInfo."""
    ffprobe_bin = find_binary("ffprobe")
    media_path = Path(path)
    if not media_path.exists():
        raise MediaProbeError(f"Input file does not exist: {media_path}")
    if not media_path.is_file():
        raise MediaProbeError(f"Input path is not a file: {media_path}")

    command = [
        ffprobe_bin,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(media_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit code {result.returncode}"
        raise MediaProbeError(f"ffprobe failed for {media_path}: {detail}")

    return _parse_probe_payload(result.stdout, media_path)


def run_ffmpeg(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run ffmpeg with the given arguments and raise FFmpegExecutionError on failure."""
    ffmpeg_bin = find_binary("ffmpeg")
    command = [ffmpeg_bin, *args[1:]] if args and args[0] == "ffmpeg" else [ffmpeg_bin, *args]

    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise FFmpegExecutionError(command, result.returncode, result.stderr)
    return result
