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
    SpliceFlashMode,
    dimensions_for_resolution,
)
from super8.pipeline import render_preview_frame, render_video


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


def _luminance(rgb: tuple[float, float, float]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _decode_all_frames_rgb(video_path: Path, width: int, height: int) -> list[bytes]:
    """Decode all frames of a short clip into packed RGB24 byte buffers."""
    ffmpeg_bin = find_binary("ffmpeg")
    result = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    frame_bytes = width * height * 3
    assert len(result.stdout) >= frame_bytes
    assert len(result.stdout) % frame_bytes == 0
    return [
        result.stdout[offset : offset + frame_bytes]
        for offset in range(0, len(result.stdout), frame_bytes)
    ]


def _mean_interior_rgb(raw_rgb: bytes, width: int, height: int) -> tuple[float, float, float]:
    """Return mean (R, G, B) inside the projected Super 8 aperture (excluding gate border)."""
    x_start = int(width * 0.20)
    x_end = int(width * 0.88)
    y_start = int(height * 0.12)
    y_end = int(height * 0.88)
    r_sum = g_sum = b_sum = count = 0
    for y in range(y_start, y_end, 4):
        row_offset = y * width * 3
        for x in range(x_start, x_end, 4):
            idx = row_offset + x * 3
            r_sum += raw_rgb[idx]
            g_sum += raw_rgb[idx + 1]
            b_sum += raw_rgb[idx + 2]
            count += 1
    assert count > 0
    return r_sum / count, g_sum / count, b_sum / count


def _max_rgb_spread(raw_rgb: bytes, *, pixel_step: int = 9) -> int:
    return max(
        max(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2])
        - min(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2])
        for i in range(0, len(raw_rgb), pixel_step * 3)
    )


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


def test_render_wear_produces_observable_artifacts_and_preserves_trix_neutrality(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    w480, h480 = dimensions_for_resolution(Resolution.R480P)
    clean_out = tmp_path / "koda_clean.mp4"
    worn_out = tmp_path / "koda_wear.mp4"

    render_video(
        sample_color_audio_clip,
        clean_out,
        RenderOptions(
            stock=FilmStock.KODACHROME,
            width=w480,
            height=h480,
            grain=0.0,
            wear=0.0,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=0.8,
        ),
    )
    render_video(
        sample_color_audio_clip,
        worn_out,
        RenderOptions(
            stock=FilmStock.KODACHROME,
            width=w480,
            height=h480,
            grain=0.0,
            wear=0.85,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=0.8,
        ),
    )

    worn_info = probe_media(worn_out)
    assert (worn_info.width, worn_info.height) == (640, 480)
    assert worn_info.video_codec == "h264"
    assert worn_info.fps == pytest.approx(18.0, abs=0.2)

    clean_frames = _decode_all_frames_rgb(clean_out, w480, h480)
    worn_frames = _decode_all_frames_rgb(worn_out, w480, h480)
    assert len(clean_frames) == len(worn_frames)
    assert len(worn_frames) >= 8

    # Wear produces localized observable pixel differences across frames while staying sparse.
    max_frame_diff = 0
    changed_pixels_total = 0
    for clean_frame, worn_frame in zip(clean_frames[:10], worn_frames[:10], strict=True):
        for idx in range(0, len(clean_frame), 3):
            diff = abs(worn_frame[idx] - clean_frame[idx])
            if diff > max_frame_diff:
                max_frame_diff = diff
            if diff >= 20:
                changed_pixels_total += 1

    assert max_frame_diff >= 25
    assert changed_pixels_total > 100
    # Artifacts are sparse relative to the total pixel budget across 10 frames.
    assert changed_pixels_total < (w480 * h480 * 10) * 0.05

    # Gate matte corners remain dark (wear sits inside the rounded film border).
    for cx, cy in ((4, 4), (635, 4), (4, 475), (635, 475)):
        assert _luminance(_pixel_rgb(worn_frames[1], w480, cx, cy)) < 25.0

    # Tri-X with heavy wear stays strictly monochrome across active wear frames.
    trix_wear_out = tmp_path / "trix_wear.mp4"
    render_video(
        sample_color_audio_clip,
        trix_wear_out,
        RenderOptions(
            stock=FilmStock.TRIX,
            width=w480,
            height=h480,
            wear=0.9,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=0.8,
        ),
    )
    trix_info = probe_media(trix_wear_out)
    assert trix_info.video_codec == "h264"
    trix_frames = _decode_all_frames_rgb(trix_wear_out, w480, h480)
    for frame in (trix_frames[0], trix_frames[1], trix_frames[len(trix_frames) // 2]):
        assert _max_rgb_spread(frame) <= 8


def test_render_splice_flash_transitions_preserve_duration_audio_color_and_preview_offset(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    w480, h480 = dimensions_for_resolution(Resolution.R480P)

    both_out = tmp_path / "koda_flash_both.mp4"
    render_video(
        sample_color_audio_clip,
        both_out,
        RenderOptions(
            stock=FilmStock.KODACHROME,
            width=w480,
            height=h480,
            grain=0.0,
            splice_flash=SpliceFlashMode.BOTH,
            border=True,
            audio=AudioMode.VINTAGE,
        ),
    )
    both_info = probe_media(both_out)
    assert (both_info.width, both_info.height) == (640, 480)
    assert both_info.fps == pytest.approx(18.0, abs=0.2)
    assert both_info.duration == pytest.approx(2.0, abs=0.25)
    assert both_info.has_audio is True
    assert both_info.video_codec == "h264"
    assert both_info.audio_codec == "aac"

    both_frames = _decode_all_frames_rgb(both_out, w480, h480)
    first_rgb = _mean_interior_rgb(both_frames[0], w480, h480)
    mid_rgb = _mean_interior_rgb(both_frames[len(both_frames) // 2], w480, h480)
    last_rgb = _mean_interior_rgb(both_frames[-1], w480, h480)

    assert _luminance(first_rgb) > _luminance(mid_rgb) + 35.0
    assert _luminance(last_rgb) > _luminance(mid_rgb) + 35.0
    # Color stock splice flash preserves warm amber cast (R > B).
    assert first_rgb[0] - first_rgb[2] > 15.0
    assert last_rgb[0] - last_rgb[2] > 15.0
    # Rounded border corners stay dark matte during peak splice flash.
    for cx, cy in ((4, 4), (635, 4), (4, 475), (635, 475)):
        assert _luminance(_pixel_rgb(both_frames[0], w480, cx, cy)) < 25.0

    # START-only flashes the head without brightening the tail; END-only flashes the tail only.
    start_out = tmp_path / "koda_flash_start.mp4"
    end_out = tmp_path / "koda_flash_end.mp4"
    for mode, out_path in (
        (SpliceFlashMode.START, start_out),
        (SpliceFlashMode.END, end_out),
    ):
        render_video(
            sample_color_audio_clip,
            out_path,
            RenderOptions(
                stock=FilmStock.KODACHROME,
                width=w480,
                height=h480,
                grain=0.0,
                splice_flash=mode,
                border=True,
                audio=AudioMode.SILENT,
            ),
        )

    start_frames = _decode_all_frames_rgb(start_out, w480, h480)
    start_first = _luminance(_mean_interior_rgb(start_frames[0], w480, h480))
    start_mid = _luminance(_mean_interior_rgb(start_frames[len(start_frames) // 2], w480, h480))
    start_last = _luminance(_mean_interior_rgb(start_frames[-1], w480, h480))
    assert start_first > start_mid + 35.0
    assert abs(start_last - start_mid) < 15.0

    end_frames = _decode_all_frames_rgb(end_out, w480, h480)
    end_first = _luminance(_mean_interior_rgb(end_frames[0], w480, h480))
    end_mid = _luminance(_mean_interior_rgb(end_frames[len(end_frames) // 2], w480, h480))
    end_last = _luminance(_mean_interior_rgb(end_frames[-1], w480, h480))
    assert end_last > end_mid + 35.0
    assert abs(end_first - end_mid) < 15.0

    # Tri-X splice flash uses neutral white and preserves strict monochrome neutrality.
    trix_flash_out = tmp_path / "trix_flash_both.mp4"
    render_video(
        sample_color_audio_clip,
        trix_flash_out,
        RenderOptions(
            stock=FilmStock.TRIX,
            width=w480,
            height=h480,
            splice_flash=SpliceFlashMode.BOTH,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=1.2,
        ),
    )
    trix_frames = _decode_all_frames_rgb(trix_flash_out, w480, h480)
    trix_first = _luminance(_mean_interior_rgb(trix_frames[0], w480, h480))
    trix_mid = _luminance(_mean_interior_rgb(trix_frames[len(trix_frames) // 2], w480, h480))
    trix_last = _luminance(_mean_interior_rgb(trix_frames[-1], w480, h480))
    assert trix_first > trix_mid + 35.0
    assert trix_last > trix_mid + 35.0
    for frame in (trix_frames[0], trix_frames[len(trix_frames) // 2], trix_frames[-1]):
        assert _max_rgb_spread(frame) <= 8

    # Single-frame preview scrubbing applies timestamp_offset so mid-clip frames do not head-flash.
    src_info = probe_media(sample_color_audio_clip)
    preview_opts_both = RenderOptions(
        stock=FilmStock.KODACHROME,
        width=w480,
        height=h480,
        grain=0.0,
        splice_flash=SpliceFlashMode.BOTH,
        border=True,
        overwrite=True,
    )
    preview_opts_none = RenderOptions(
        stock=FilmStock.KODACHROME,
        width=w480,
        height=h480,
        grain=0.0,
        splice_flash=SpliceFlashMode.NONE,
        border=True,
        overwrite=True,
    )

    head_jpg = tmp_path / "preview_head.jpg"
    mid_both_jpg = tmp_path / "preview_mid_both.jpg"
    mid_none_jpg = tmp_path / "preview_mid_none.jpg"
    tail_jpg = tmp_path / "preview_tail.jpg"

    render_preview_frame(
        sample_color_audio_clip, head_jpg, preview_opts_both, timestamp=0.0, media_info=src_info
    )
    render_preview_frame(
        sample_color_audio_clip, mid_both_jpg, preview_opts_both, timestamp=1.0, media_info=src_info
    )
    render_preview_frame(
        sample_color_audio_clip, mid_none_jpg, preview_opts_none, timestamp=1.0, media_info=src_info
    )
    render_preview_frame(
        sample_color_audio_clip, tail_jpg, preview_opts_both, timestamp=1.95, media_info=src_info
    )

    head_luma = _luminance(
        _mean_interior_rgb(_decode_first_frame_rgb(head_jpg, w480, h480), w480, h480)
    )
    mid_both_luma = _luminance(
        _mean_interior_rgb(_decode_first_frame_rgb(mid_both_jpg, w480, h480), w480, h480)
    )
    mid_none_luma = _luminance(
        _mean_interior_rgb(_decode_first_frame_rgb(mid_none_jpg, w480, h480), w480, h480)
    )
    tail_luma = _luminance(
        _mean_interior_rgb(_decode_first_frame_rgb(tail_jpg, w480, h480), w480, h480)
    )

    assert head_luma > mid_both_luma + 35.0
    assert tail_luma > mid_both_luma + 35.0
    assert abs(mid_both_luma - mid_none_luma) < 5.0


def test_render_tinted_nitrate_sepia_and_neutral_bw_stocks(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    w480, h480 = dimensions_for_resolution(Resolution.R480P)

    nitrate_out = tmp_path / "nitrate_480p.mp4"
    render_video(
        sample_color_audio_clip,
        nitrate_out,
        RenderOptions(
            stock=FilmStock.NITRATE,
            width=w480,
            height=h480,
            grain=0.0,
            border=True,
            audio=AudioMode.SILENT,
            preview_seconds=0.3,
        ),
    )
    nitrate_info = probe_media(nitrate_out)
    assert (nitrate_info.width, nitrate_info.height) == (640, 480)
    assert nitrate_info.video_codec == "h264"

    nitrate_rgb = _decode_first_frame_rgb(nitrate_out, w480, h480)
    mean_r, mean_g, mean_b = _mean_interior_rgb(nitrate_rgb, w480, h480)
    # 1920s nitrate produces an observable warm sepia cast (R > G > B).
    assert mean_r > mean_g > mean_b
    assert mean_r - mean_b > 20.0

    # Untinted monochrome stocks (Plus-X and Double-X) stay strictly chroma-neutral even with
    # gate border and splice flashes enabled.
    for neutral_stock in (FilmStock.PLUSX, FilmStock.DOUBLEX):
        neutral_out = tmp_path / f"{neutral_stock.value}_480p.mp4"
        render_video(
            sample_color_audio_clip,
            neutral_out,
            RenderOptions(
                stock=neutral_stock,
                width=w480,
                height=h480,
                border=True,
                splice_flash=SpliceFlashMode.BOTH,
                audio=AudioMode.SILENT,
                preview_seconds=0.3,
            ),
        )
        neutral_info = probe_media(neutral_out)
        assert (neutral_info.width, neutral_info.height) == (640, 480)
        assert neutral_info.video_codec == "h264"

        frames = _decode_all_frames_rgb(neutral_out, w480, h480)
        assert len(frames) >= 2
        for frame in (frames[0], frames[len(frames) // 2], frames[-1]):
            assert _max_rgb_spread(frame) <= 8


def test_render_cross_decade_color_stocks_differentiate_warmth_and_saturation(
    sample_color_audio_clip: Path, tmp_path: Path
) -> None:
    w480, h480 = dimensions_for_resolution(Resolution.R480P)
    stocks = (
        FilmStock.TECHNICOLOR,
        FilmStock.ANSCOCHROME,
        FilmStock.EKTACHROME160,
        FilmStock.VELVIA,
        FilmStock.VISION3_500T,
    )
    frames: dict[FilmStock, bytes] = {}
    for stock in stocks:
        out_path = tmp_path / f"{stock.value}_480p.mp4"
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
        info = probe_media(out_path)
        assert (info.width, info.height) == (640, 480)
        assert info.video_codec == "h264"
        frames[stock] = _decode_first_frame_rgb(out_path, w480, h480)

    def mean_red_minus_blue(raw_rgb: bytes) -> float:
        diffs = [raw_rgb[i] - raw_rgb[i + 2] for i in range(0, len(raw_rgb), 15)]
        return sum(diffs) / len(diffs)

    def mean_chroma_spread(raw_rgb: bytes) -> float:
        spreads = [
            max(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2])
            - min(raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2])
            for i in range(0, len(raw_rgb), 15)
        ]
        return sum(spreads) / len(spreads)

    # 1930s Technicolor renders noticeably warmer than cool tungsten 2010s Vision3 500T.
    tech_warmth = mean_red_minus_blue(frames[FilmStock.TECHNICOLOR])
    v500t_warmth = mean_red_minus_blue(frames[FilmStock.VISION3_500T])
    assert tech_warmth > v500t_warmth + 10.0

    # Hyper-saturated 1990s Velvia 50 has higher chroma spread than pastel 1950s Anscochrome.
    velvia_chroma = mean_chroma_spread(frames[FilmStock.VELVIA])
    ansco_chroma = mean_chroma_spread(frames[FilmStock.ANSCOCHROME])
    assert velvia_chroma > ansco_chroma + 12.0

    # All five color renders produce distinct pixel output.
    assert len(set(frames.values())) == len(stocks)
