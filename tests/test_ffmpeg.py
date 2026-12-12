"""Unit and lightweight integration tests for ffprobe and ffmpeg wrappers."""

from __future__ import annotations

import json
import shlex
import subprocess
from pathlib import Path

import pytest

from super8.errors import FFmpegExecutionError, FFmpegNotFoundError, MediaProbeError
from super8.ffmpeg import (
    _parse_probe_payload,
    find_binary,
    format_command,
    probe_media,
    run_ffmpeg,
)


def test_find_binary_raises_actionable_error_when_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("super8.ffmpeg.shutil.which", lambda _name: None)

    with pytest.raises(FFmpegNotFoundError, match="Install FFmpeg") as exc_info:
        find_binary("ffmpeg")

    assert exc_info.value.binary == "ffmpeg"


def test_format_command_shell_quotes_spaces_and_special_chars() -> None:
    args = ["ffmpeg", "-i", "my vacation (2026).mp4", "-vf", "eq=contrast=1.1,noise=alls=18", "o"]
    formatted = format_command(args)

    assert shlex.split(formatted) == args
    assert "'my vacation (2026).mp4'" in formatted


def test_parse_probe_payload_fractional_fps_and_audio() -> None:
    payload = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": 1920,
                    "height": 1080,
                    "avg_frame_rate": "30000/1001",
                    "r_frame_rate": "30/1",
                },
                {
                    "codec_type": "audio",
                    "codec_name": "aac",
                },
            ],
            "format": {"duration": "12.500"},
        }
    )

    info = _parse_probe_payload(payload, "sample.mp4")

    assert info.width == 1920
    assert info.height == 1080
    assert info.fps == pytest.approx(30000 / 1001)
    assert info.duration == pytest.approx(12.5)
    assert info.has_audio is True
    assert info.video_codec == "h264"
    assert info.audio_codec == "aac"


def test_parse_probe_payload_falls_back_to_r_frame_rate_when_avg_is_zero() -> None:
    payload = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "hevc",
                    "width": 1280,
                    "height": 720,
                    "avg_frame_rate": "0/0",
                    "r_frame_rate": "24000/1001",
                    "duration": "4.2",
                }
            ],
            "format": {"duration": "N/A"},
        }
    )

    info = _parse_probe_payload(payload, "vfr.mov")

    assert info.fps == pytest.approx(24000 / 1001)
    assert info.duration == pytest.approx(4.2)
    assert info.has_audio is False
    assert info.audio_codec is None


def test_parse_probe_payload_rejects_malformed_json() -> None:
    with pytest.raises(MediaProbeError, match="Failed to parse ffprobe JSON"):
        _parse_probe_payload("{not-json", "broken.mp4")


def test_parse_probe_payload_rejects_missing_video_stream() -> None:
    payload = json.dumps({"streams": [{"codec_type": "audio", "codec_name": "mp3"}], "format": {}})

    with pytest.raises(MediaProbeError, match="No video stream found"):
        _parse_probe_payload(payload, "audio_only.mp3")


def test_parse_probe_payload_rejects_unparseable_frame_rate() -> None:
    payload = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": 640,
                    "height": 480,
                    "avg_frame_rate": "0/0",
                    "r_frame_rate": "0/0",
                }
            ],
            "format": {},
        }
    )

    with pytest.raises(MediaProbeError, match="frame rate"):
        _parse_probe_payload(payload, "bad_fps.mp4")


def test_probe_media_raises_on_missing_or_non_video_file(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.mp4"
    with pytest.raises(MediaProbeError, match="does not exist"):
        probe_media(missing)

    text_file = tmp_path / "not_a_video.txt"
    text_file.write_text("hello world", encoding="utf-8")
    with pytest.raises(MediaProbeError, match="ffprobe failed"):
        probe_media(text_file)


def test_run_ffmpeg_raises_execution_error_with_stderr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("super8.ffmpeg.find_binary", lambda _name: "/usr/bin/ffmpeg")

    def fake_run(
        cmd: list[str], *, capture_output: bool, text: bool, check: bool
    ) -> subprocess.CompletedProcess[str]:
        assert cmd == ["/usr/bin/ffmpeg", "-i", "missing.mp4", "out.mp4"]
        assert capture_output is True
        assert text is True
        assert check is False
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr="missing.mp4: No such file or directory\n",
        )

    monkeypatch.setattr("super8.ffmpeg.subprocess.run", fake_run)

    with pytest.raises(FFmpegExecutionError, match="No such file or directory") as exc_info:
        run_ffmpeg(["ffmpeg", "-i", "missing.mp4", "out.mp4"])

    assert exc_info.value.returncode == 1
    assert "No such file or directory" in exc_info.value.stderr


def test_probe_media_real_synthetic_clips_with_and_without_audio(tmp_path: Path) -> None:
    with_audio = tmp_path / "with_audio.mp4"
    run_ffmpeg(
        [
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=0.5:size=320x240:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.5",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(with_audio),
        ]
    )

    info_audio = probe_media(with_audio)
    assert info_audio.width == 320
    assert info_audio.height == 240
    assert info_audio.fps == pytest.approx(24.0, abs=0.1)
    assert info_audio.duration == pytest.approx(0.5, abs=0.15)
    assert info_audio.has_audio is True
    assert info_audio.video_codec == "h264"
    assert info_audio.audio_codec == "aac"

    silent = tmp_path / "silent.mp4"
    run_ffmpeg(
        [
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=0.5:size=320x240:rate=30000/1001",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(silent),
        ]
    )

    info_silent = probe_media(silent)
    assert info_silent.width == 320
    assert info_silent.height == 240
    assert info_silent.fps == pytest.approx(30000 / 1001, abs=0.1)
    assert info_silent.duration == pytest.approx(0.5, abs=0.15)
    assert info_silent.has_audio is False
    assert info_silent.audio_codec is None


@pytest.mark.parametrize(
    "rotation_payload",
    [
        {"side_data_list": [{"side_data_type": "Display Matrix", "rotation": -90}]},
        {"tags": {"rotate": "90"}},
    ],
)
def test_parse_probe_payload_swaps_dimensions_for_rotated_video(
    rotation_payload: dict[str, object],
) -> None:
    payload = json.dumps(
        {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": 1920,
                    "height": 1080,
                    "avg_frame_rate": "30/1",
                    **rotation_payload,
                }
            ],
            "format": {"duration": "3.0"},
        }
    )

    info = _parse_probe_payload(payload, "vertical.mov")
    assert info.width == 1080
    assert info.height == 1920
