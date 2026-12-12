"""End-to-end FFmpeg integration tests for the Super 8 filtergraph and render pipeline."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from super8.errors import OutputExistsError
from super8.ffmpeg import find_binary, probe_media, run_ffmpeg
from super8.models import AspectMode, AudioMode, FilmStock, RenderOptions
from super8.pipeline import render_video


def _decode_first_frame_rgb(video_path: Path, width: int, height: int) -> bytes:
    """Decode the first frame of a video to packed RGB24 bytes."""
    ffmpeg_bin = find_binary("ffmpeg")
    result = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    expected_bytes = width * height * 3
    assert len(result.stdout) == expected_bytes
    return result.stdout


def _pixel_rgb(raw_rgb: bytes, width: int, x: int, y: int) -> tuple[int, int, int]:
    idx = (y * width + x) * 3
    return raw_rgb[idx], raw_rgb[idx + 1], raw_rgb[idx + 2]


def _luminance(rgb: tuple[int, int, int]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


@pytest.fixture(scope="module")
def sample_color_audio_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a synthetic 16:9 1280x720 30fps 2-second color clip with 440Hz sine audio."""
    work_dir = tmp_path_factory.mktemp("super8_fixtures")
    clip = work_dir / "smpte_audio_2s.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=2:size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(clip),
        ]
    )
    return clip


@pytest.fixture(scope="module")
def sample_silent_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a synthetic 16:9 1280x720 30fps 1-second silent video clip."""
    work_dir = tmp_path_factory.mktemp("super8_silent_fixtures")
    clip = work_dir / "silent_1s.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=1:size=1280x720:rate=30",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ]
    )
    return clip


def test_render_kodachrome_default_with_border_and_vintage_audio(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    output = tmp_path / "kodachrome_default.mp4"
    result = render_video(sample_color_audio_clip, output, RenderOptions())

    assert result.dry_run is False
    assert output.is_file()
    assert output.stat().st_size > 0

    info = probe_media(output)
    assert info.width == 960
    assert info.height == 720
    assert info.fps == pytest.approx(18.0, abs=0.2)
    assert info.duration == pytest.approx(2.0, abs=0.25)
    assert info.has_audio is True
    assert info.video_codec == "h264"
    assert info.audio_codec == "aac"


def test_render_ektachrome_24fps_pillarbox_no_border_no_grain_keep_audio(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    output = tmp_path / "ektachrome_24fps.mp4"
    options = RenderOptions(
        stock=FilmStock.EKTACHROME,
        fps=24,
        aspect=AspectMode.PILLARBOX,
        border=False,
        grain=0.0,
        audio=AudioMode.KEEP,
    )
    render_video(sample_color_audio_clip, output, options)

    info = probe_media(output)
    assert info.width == 960
    assert info.height == 720
    assert info.fps == pytest.approx(24.0, abs=0.2)
    assert info.duration == pytest.approx(2.0, abs=0.25)
    assert info.has_audio is True
    assert info.video_codec == "h264"
    assert info.audio_codec == "aac"


def test_render_trix_silent_produces_grayscale_video_without_audio(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    output = tmp_path / "trix_silent.mp4"
    options = RenderOptions(stock=FilmStock.TRIX, audio=AudioMode.SILENT)
    render_video(sample_color_audio_clip, output, options)

    info = probe_media(output)
    assert info.width == 960
    assert info.height == 720
    assert info.fps == pytest.approx(18.0, abs=0.2)
    assert info.has_audio is False
    assert info.audio_codec is None

    # Confirm the colorful SMPTE source is converted to chroma-neutral grayscale.
    src_rgb = _decode_first_frame_rgb(sample_color_audio_clip, 1280, 720)
    src_spread = max(
        max(src_rgb[i], src_rgb[i + 1], src_rgb[i + 2])
        - min(src_rgb[i], src_rgb[i + 1], src_rgb[i + 2])
        for i in range(0, len(src_rgb), 300)
    )
    assert src_spread > 150

    out_rgb = _decode_first_frame_rgb(output, 960, 720)
    out_max_spread = max(
        max(out_rgb[i], out_rgb[i + 1], out_rgb[i + 2])
        - min(out_rgb[i], out_rgb[i + 1], out_rgb[i + 2])
        for i in range(0, len(out_rgb), 3)
    )
    assert out_max_spread <= 8


@pytest.mark.parametrize("audio_mode", [AudioMode.VINTAGE, AudioMode.KEEP])
def test_render_silent_source_gracefully_without_audio_stream(
    sample_silent_clip: Path, tmp_path: Path, audio_mode: AudioMode
) -> None:
    output = tmp_path / f"silent_input_{audio_mode.value}.mp4"
    render_video(sample_silent_clip, output, RenderOptions(audio=audio_mode))

    info = probe_media(output)
    assert info.width == 960
    assert info.height == 720
    assert info.has_audio is False
    assert info.audio_codec is None
    assert info.duration == pytest.approx(1.0, abs=0.25)


def test_render_preview_slices_duration_and_start(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    output = tmp_path / "preview.mp4"
    options = RenderOptions(preview_start=0.5, preview_seconds=0.8)
    render_video(sample_color_audio_clip, output, options)

    info = probe_media(output)
    assert 0.55 <= info.duration <= 1.05
    assert info.width == 960
    assert info.height == 720
    assert info.has_audio is True


def test_border_overlay_draws_dark_corners_and_illuminated_left_sprocket(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    bordered = tmp_path / "bordered.mp4"
    unbordered = tmp_path / "unbordered.mp4"

    render_video(
        sample_color_audio_clip,
        bordered,
        RenderOptions(border=True, grain=0.0, audio=AudioMode.SILENT, preview_seconds=0.3),
    )
    render_video(
        sample_color_audio_clip,
        unbordered,
        RenderOptions(border=False, grain=0.0, audio=AudioMode.SILENT, preview_seconds=0.3),
    )

    bordered_rgb = _decode_first_frame_rgb(bordered, 960, 720)
    unbordered_rgb = _decode_first_frame_rgb(unbordered, 960, 720)

    # All four corners of bordered output are dark matte.
    for cx, cy in ((5, 5), (954, 5), (5, 714), (954, 714)):
        assert _luminance(_pixel_rgb(bordered_rgb, 960, cx, cy)) < 25.0

    # Left matte above the sprocket is dark, while the sprocket center is brightly illuminated.
    matte_luma = _luminance(_pixel_rgb(bordered_rgb, 960, 30, 120))
    sprocket_luma = _luminance(_pixel_rgb(bordered_rgb, 960, 30, 360))
    assert matte_luma < 25.0
    assert sprocket_luma > 180.0

    # Without border, the bright top-left SMPTE bar extends into the corner.
    unbordered_corner_luma = _luminance(_pixel_rgb(unbordered_rgb, 960, 5, 5))
    bordered_corner_luma = _luminance(_pixel_rgb(bordered_rgb, 960, 5, 5))
    assert unbordered_corner_luma > bordered_corner_luma + 40.0


def test_render_dry_run_and_overwrite_guard_real_media(
    sample_silent_clip: Path, tmp_path: Path
) -> None:
    output = tmp_path / "guarded.mp4"

    dry_result = render_video(sample_silent_clip, output, RenderOptions(), dry_run=True)
    assert dry_result.dry_run is True
    assert dry_result.media_info.has_audio is False
    assert not output.exists()

    output.write_bytes(b"existing-placeholder")
    with pytest.raises(OutputExistsError, match="already exists"):
        render_video(sample_silent_clip, output, RenderOptions(overwrite=False))

    render_video(
        sample_silent_clip,
        output,
        RenderOptions(overwrite=True, preview_seconds=0.3),
    )
    info = probe_media(output)
    assert info.video_codec == "h264"


def test_render_aspect_original_preserves_16_9_and_vertical_9_16(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    wide_out = tmp_path / "wide_original.mp4"
    render_video(
        sample_color_audio_clip,
        wide_out,
        RenderOptions(aspect=AspectMode.ORIGINAL, preview_seconds=0.4),
    )
    wide_info = probe_media(wide_out)
    assert (wide_info.width, wide_info.height) == (1280, 720)
    assert wide_info.fps == pytest.approx(18.0, abs=0.2)

    vertical_in = tmp_path / "vertical_in.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=0.5:size=1080x1920:rate=30",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(vertical_in),
        ]
    )
    vertical_out = tmp_path / "vertical_original.mp4"
    render_video(
        vertical_in,
        vertical_out,
        RenderOptions(aspect=AspectMode.ORIGINAL, audio=AudioMode.SILENT),
    )
    vertical_info = probe_media(vertical_out)
    assert (vertical_info.width, vertical_info.height) == (720, 1280)
