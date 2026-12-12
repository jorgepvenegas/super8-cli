"""End-to-end FFmpeg integration tests for the Super 8 filtergraph and render pipeline."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from super8.errors import OutputExistsError
from super8.ffmpeg import find_binary, probe_media, run_ffmpeg
from super8.models import (
    AspectMode,
    AudioMode,
    FilmStock,
    RenderOptions,
    Resolution,
    dimensions_for_resolution,
)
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


def test_render_resolution_presets_480p_and_1080p_border_and_trix_neutrality(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    # 480p 4:3 crop with border: verify exact dimensions, dark corners, and illuminated sprocket.
    w480, h480 = dimensions_for_resolution(Resolution.R480P)
    out_480 = tmp_path / "koda_480p.mp4"
    render_video(
        sample_color_audio_clip,
        out_480,
        RenderOptions(
            stock=FilmStock.KODACHROME,
            width=w480,
            height=h480,
            border=True,
            grain=0.0,
            audio=AudioMode.SILENT,
            preview_seconds=0.3,
        ),
    )
    info_480 = probe_media(out_480)
    assert (info_480.width, info_480.height) == (640, 480)
    assert info_480.video_codec == "h264"

    rgb_480 = _decode_first_frame_rgb(out_480, 640, 480)
    for cx, cy in ((4, 4), (635, 4), (4, 475), (635, 475)):
        assert _luminance(_pixel_rgb(rgb_480, 640, cx, cy)) < 25.0
    assert _luminance(_pixel_rgb(rgb_480, 640, 28, 80)) < 25.0
    assert _luminance(_pixel_rgb(rgb_480, 640, 28, 240)) > 180.0

    # 480p original aspect preserves 16:9 with short-edge cap at 480.
    out_480_orig = tmp_path / "orig_480p.mp4"
    render_video(
        sample_color_audio_clip,
        out_480_orig,
        RenderOptions(
            aspect=AspectMode.ORIGINAL,
            width=w480,
            height=h480,
            audio=AudioMode.SILENT,
            preview_seconds=0.3,
        ),
    )
    info_480_orig = probe_media(out_480_orig)
    assert (info_480_orig.width, info_480_orig.height) == (854, 480)

    # 1080p Tri-X with border: verify dimensions, sprocket geometry, and monochrome neutrality.
    w1080, h1080 = dimensions_for_resolution(Resolution.R1080P)
    out_1080 = tmp_path / "trix_1080p.mp4"
    render_video(
        sample_color_audio_clip,
        out_1080,
        RenderOptions(
            stock=FilmStock.TRIX,
            width=w1080,
            height=h1080,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=0.3,
        ),
    )
    info_1080 = probe_media(out_1080)
    assert (info_1080.width, info_1080.height) == (1440, 1080)
    assert info_1080.video_codec == "h264"

    rgb_1080 = _decode_first_frame_rgb(out_1080, 1440, 1080)
    for cx, cy in ((6, 6), (1433, 6), (6, 1073), (1433, 1073)):
        assert _luminance(_pixel_rgb(rgb_1080, 1440, cx, cy)) < 25.0
    assert _luminance(_pixel_rgb(rgb_1080, 1440, 64, 180)) < 25.0
    assert _luminance(_pixel_rgb(rgb_1080, 1440, 64, 540)) > 180.0

    # Sample across the entire 1080p Tri-X frame to confirm strict chroma neutrality.
    max_spread = max(
        max(rgb_1080[i], rgb_1080[i + 1], rgb_1080[i + 2])
        - min(rgb_1080[i], rgb_1080[i + 1], rgb_1080[i + 2])
        for i in range(0, len(rgb_1080), 27)
    )
    assert max_spread <= 8


def test_calibrated_stocks_differentiate_warm_kodachrome_and_cool_ektachrome(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    w480, h480 = dimensions_for_resolution(Resolution.R480P)
    koda_out = tmp_path / "koda_grade.mp4"
    ekta_out = tmp_path / "ekta_grade.mp4"

    for stock, out_path in (
        (FilmStock.KODACHROME, koda_out),
        (FilmStock.EKTACHROME, ekta_out),
    ):
        render_video(
            sample_color_audio_clip,
            out_path,
            RenderOptions(
                stock=stock,
                width=w480,
                height=h480,
                border=False,
                grain=0.0,
                audio=AudioMode.SILENT,
                preview_seconds=0.3,
            ),
        )

    def mean_red_minus_blue(raw_rgb: bytes) -> float:
        diffs = [raw_rgb[i] - raw_rgb[i + 2] for i in range(0, len(raw_rgb), 15)]
        return sum(diffs) / len(diffs)

    koda_warmth = mean_red_minus_blue(_decode_first_frame_rgb(koda_out, w480, h480))
    ekta_warmth = mean_red_minus_blue(_decode_first_frame_rgb(ekta_out, w480, h480))
    assert koda_warmth > ekta_warmth + 10.0
