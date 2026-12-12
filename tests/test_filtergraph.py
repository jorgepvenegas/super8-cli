"""Unit tests for pure Super 8 FFmpeg filtergraph and command builders."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest

from super8.errors import InvalidOptionError, OutputExistsError
from super8.ffmpeg import probe_media, run_ffmpeg
from super8.filtergraph import (
    build_ffmpeg_command,
    build_filter_complex,
    build_preview_frame_command,
    resolve_output_dimensions,
)
from super8.models import (
    AspectMode,
    AudioMode,
    FilmStock,
    MediaInfo,
    RenderOptions,
    Resolution,
    SpliceFlashMode,
    dimensions_for_resolution,
    get_preset,
)
from super8.pipeline import (
    PreviewFrameResult,
    RenderResult,
    clamp_preview_timestamp,
    render_preview_frame,
    render_video,
)


def _sample_media(*, has_audio: bool = True) -> MediaInfo:
    return MediaInfo(
        width=1920,
        height=1080,
        fps=30.0,
        duration=12.0,
        has_audio=has_audio,
        video_codec="h264",
        audio_codec="aac" if has_audio else None,
    )


def _extract_filter_complex(command: list[str]) -> str:
    idx = command.index("-filter_complex")
    return command[idx + 1]


def test_build_ffmpeg_command_is_deterministic_across_stock_and_option_matrix() -> None:
    media_audio = _sample_media(has_audio=True)
    media_silent = _sample_media(has_audio=False)

    for stock in FilmStock:
        for aspect in AspectMode:
            for audio in AudioMode:
                for border in (True, False):
                    for grain in (0.0, 1.0):
                        for media in (media_audio, media_silent):
                            options = RenderOptions(
                                stock=stock,
                                aspect=aspect,
                                audio=audio,
                                border=border,
                                grain=grain,
                                preview_seconds=3.0 if border else None,
                                preview_start=1.5 if border else 0.0,
                            )
                            cmd1 = build_ffmpeg_command("in.mp4", "out.mp4", options, media)
                            cmd2 = build_ffmpeg_command("in.mp4", "out.mp4", options, media)
                            assert cmd1 == cmd2
                            assert cmd1[0] == "ffmpeg"
                            assert cmd1[-1] == "out.mp4"


def test_stock_presets_produce_distinct_grading_and_monochrome_trix() -> None:
    koda = build_filter_complex(
        RenderOptions(stock=FilmStock.KODACHROME),
        get_preset(FilmStock.KODACHROME),
        has_audio=False,
    )
    ekta = build_filter_complex(
        RenderOptions(stock=FilmStock.EKTACHROME),
        get_preset(FilmStock.EKTACHROME),
        has_audio=False,
    )
    trix = build_filter_complex(
        RenderOptions(stock=FilmStock.TRIX),
        get_preset(FilmStock.TRIX),
        has_audio=False,
    )

    assert koda != ekta
    assert koda != trix
    assert ekta != trix

    assert "colorbalance=" in koda
    assert "colorbalance=" in ekta
    assert "colorchannelmixer=" not in koda
    assert "colorchannelmixer=" not in ekta

    assert "colorchannelmixer=" in trix
    assert "colorbalance=" not in trix
    assert "saturation=0.000" in trix
    # Monochrome grain must stay luma-only (zero chroma noise).
    assert "c1s=0:c2s=0" in trix


def test_grain_zero_omits_noise_and_positive_grain_scales_strength() -> None:
    preset = get_preset(FilmStock.KODACHROME)

    no_grain = build_filter_complex(RenderOptions(grain=0.0), preset, has_audio=False)
    normal_grain = build_filter_complex(RenderOptions(grain=1.0), preset, has_audio=False)
    heavy_grain = build_filter_complex(RenderOptions(grain=2.0), preset, has_audio=False)

    assert "noise=" not in no_grain
    assert "noise=c0s=18:" in normal_grain
    assert "noise=c0s=36:" in heavy_grain


def test_border_toggle_uses_single_frame_procedural_mask_when_enabled() -> None:
    preset = get_preset(FilmStock.KODACHROME)

    with_border = build_filter_complex(RenderOptions(border=True), preset, has_audio=False)
    without_border = build_filter_complex(RenderOptions(border=False), preset, has_audio=False)

    assert "color=c=black:s=960x720:d=1:r=1,trim=end_frame=1,format=rgba,geq=" in with_border
    assert "overlay=0:0:shortest=0:repeatlast=1:eof_action=repeat" in with_border

    assert "geq=" not in without_border
    assert "overlay=" not in without_border


def test_aspect_modes_switch_between_crop_and_pillarbox() -> None:
    preset = get_preset(FilmStock.KODACHROME)

    crop_graph = build_filter_complex(
        RenderOptions(aspect=AspectMode.CROP), preset, has_audio=False
    )
    pillarbox_graph = build_filter_complex(
        RenderOptions(aspect=AspectMode.PILLARBOX), preset, has_audio=False
    )

    assert "force_original_aspect_ratio=increase" in crop_graph
    assert "pad=" not in crop_graph

    assert "force_original_aspect_ratio=decrease" in pillarbox_graph
    assert "pad=964:724:(ow-iw)/2:(oh-ih)/2:color=black" in pillarbox_graph


def test_core_visual_stages_present_in_filtergraph() -> None:
    graph = build_filter_complex(
        RenderOptions(fps=24), get_preset(FilmStock.KODACHROME), has_audio=False
    )

    assert "setsar=1" in graph
    assert "fps=24" in graph
    # Gate weave uses time-varying crop expression.
    assert "crop=960:720:x=" in graph
    assert "sin(2*PI*t*" in graph
    # Vintage lens softening, halation glow, flicker, and optical vignette.
    assert "unsharp=" in graph
    assert "gblur=sigma=" in graph
    assert "blend=all_mode=screen:" in graph
    assert "eval=frame" in graph
    assert "vignette=angle=" in graph


@pytest.mark.parametrize("audio_mode", [AudioMode.VINTAGE, AudioMode.KEEP, AudioMode.SILENT])
def test_silent_input_never_emits_audio_stream_references(audio_mode: AudioMode) -> None:
    cmd = build_ffmpeg_command(
        Path("silent.mp4"),
        Path("out.mp4"),
        RenderOptions(audio=audio_mode),
        _sample_media(has_audio=False),
    )
    fg = _extract_filter_complex(cmd)

    assert "[0:a" not in fg
    assert "[aout]" not in fg
    assert "anoisesrc" not in fg
    assert "-an" in cmd
    assert "-c:a" not in cmd
    assert "0:a:0" not in cmd


def test_audio_modes_with_audio_input() -> None:
    media = _sample_media(has_audio=True)

    vintage_cmd = build_ffmpeg_command(
        "in.mp4", "out.mp4", RenderOptions(audio=AudioMode.VINTAGE), media
    )
    vintage_fg = _extract_filter_complex(vintage_cmd)
    assert "[0:a:0]" in vintage_fg
    assert "highpass=" in vintage_fg
    assert "lowpass=" in vintage_fg
    assert "compand=" in vintage_fg
    assert "anoisesrc=color=pink:" in vintage_fg
    assert "amix=inputs=2:duration=first:" in vintage_fg
    assert "[aout]" in vintage_cmd
    assert "-c:a" in vintage_cmd
    assert "-an" not in vintage_cmd

    keep_cmd = build_ffmpeg_command("in.mp4", "out.mp4", RenderOptions(audio=AudioMode.KEEP), media)
    keep_fg = _extract_filter_complex(keep_cmd)
    assert "[0:a" not in keep_fg
    assert "anoisesrc" not in keep_fg
    assert "0:a:0" in keep_cmd
    assert "-c:a" in keep_cmd
    assert "-an" not in keep_cmd

    silent_cmd = build_ffmpeg_command(
        "in.mp4", "out.mp4", RenderOptions(audio=AudioMode.SILENT), media
    )
    silent_fg = _extract_filter_complex(silent_cmd)
    assert "[0:a" not in silent_fg
    assert "anoisesrc" not in silent_fg
    assert "-an" in silent_cmd
    assert "-c:a" not in silent_cmd


def test_preview_seek_and_duration_placed_before_input() -> None:
    media = _sample_media(has_audio=True)

    full_cmd = build_ffmpeg_command("in.mp4", "out.mp4", RenderOptions(), media)
    assert "-ss" not in full_cmd
    assert "-t" not in full_cmd

    preview_cmd = build_ffmpeg_command(
        "in.mp4",
        "out.mp4",
        RenderOptions(preview_start=2.5, preview_seconds=5.0),
        media,
    )
    input_idx = preview_cmd.index("-i")
    ss_idx = preview_cmd.index("-ss")
    t_idx = preview_cmd.index("-t")

    assert ss_idx < input_idx
    assert t_idx < input_idx
    assert preview_cmd[ss_idx + 1] == "2.5"
    assert preview_cmd[t_idx + 1] == "5"


def test_overwrite_and_mp4_encoding_flags() -> None:
    media = _sample_media(has_audio=False)

    no_overwrite = build_ffmpeg_command(
        "in.mp4", "out.mp4", RenderOptions(overwrite=False, crf=20), media
    )
    overwrite = build_ffmpeg_command(
        "in.mp4", "out.mp4", RenderOptions(overwrite=True, crf=16), media
    )

    assert "-n" in no_overwrite
    assert "-y" not in no_overwrite
    assert "-y" in overwrite
    assert "-n" not in overwrite

    for cmd, expected_crf in ((no_overwrite, "20"), (overwrite, "16")):
        assert cmd[cmd.index("-c:v") + 1] == "libx264"
        assert cmd[cmd.index("-crf") + 1] == expected_crf
        assert cmd[cmd.index("-pix_fmt") + 1] == "yuv420p"
        assert cmd[cmd.index("-movflags") + 1] == "+faststart"


def test_render_video_dry_run_skips_ffmpeg_and_returns_command(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    media = _sample_media(has_audio=True)
    inp = tmp_path / "clip.mp4"
    out = tmp_path / "nested" / "clip_super8.mp4"
    called = False

    monkeypatch.setattr("super8.pipeline.probe_media", lambda _path: media)

    def fail_if_called(_args: object) -> None:
        nonlocal called
        called = True
        raise AssertionError("run_ffmpeg must not be called in dry_run mode")

    monkeypatch.setattr("super8.pipeline.run_ffmpeg", fail_if_called)

    result = render_video(inp, out, RenderOptions(stock=FilmStock.EKTACHROME), dry_run=True)

    assert isinstance(result, RenderResult)
    assert result.dry_run is True
    assert result.input_path == inp
    assert result.output_path == out
    assert result.media_info == media
    assert result.command[0] == "ffmpeg"
    assert result.command[-1] == str(out)
    assert not called
    assert not out.exists()
    assert not out.parent.exists()


def test_render_video_raises_output_exists_before_invoking_ffmpeg(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    inp = tmp_path / "clip.mp4"
    out = tmp_path / "existing.mp4"
    out.write_bytes(b"already-here")

    monkeypatch.setattr("super8.pipeline.probe_media", lambda _path: _sample_media())
    monkeypatch.setattr(
        "super8.pipeline.run_ffmpeg",
        lambda _args: (_ for _ in ()).throw(AssertionError("ffmpeg should not run")),
    )

    with pytest.raises(OutputExistsError, match="already exists") as exc_info:
        render_video(inp, out, RenderOptions(overwrite=False))

    assert exc_info.value.output_path == out


def test_render_video_executes_ffmpeg_and_creates_output_parent_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    media = _sample_media(has_audio=False)
    inp = tmp_path / "clip.mp4"
    out = tmp_path / "out_dir" / "clip_super8.mp4"
    captured: list[list[str]] = []

    monkeypatch.setattr("super8.pipeline.probe_media", lambda _path: media)

    def fake_run_ffmpeg(args: list[str]) -> None:
        assert out.parent.is_dir()
        captured.append(list(args))

    monkeypatch.setattr("super8.pipeline.run_ffmpeg", fake_run_ffmpeg)

    result = render_video(inp, out, RenderOptions(stock=FilmStock.TRIX))

    assert result.dry_run is False
    assert len(captured) == 1
    assert tuple(captured[0]) == result.command


@pytest.mark.parametrize(
    ("src_size", "expected_size"),
    [
        ((3840, 2160), (1280, 720)),
        ((1920, 1080), (1280, 720)),
        ((1080, 1920), (720, 1280)),
        ((1440, 1080), (960, 720)),
        ((1080, 1080), (720, 720)),
        ((640, 360), (640, 360)),
    ],
)
def test_aspect_original_preserves_aspect_ratio_capped_at_720p_short_edge(
    src_size: tuple[int, int], expected_size: tuple[int, int]
) -> None:
    media = MediaInfo(
        width=src_size[0],
        height=src_size[1],
        fps=30.0,
        duration=5.0,
        has_audio=False,
        video_codec="h264",
    )
    options = RenderOptions(aspect=AspectMode.ORIGINAL, border=True)

    assert resolve_output_dimensions(options, media) == expected_size

    cmd = build_ffmpeg_command("in.mp4", "out.mp4", options, media)
    fc = _extract_filter_complex(cmd)
    expected_w, expected_h = expected_size
    assert "force_original_aspect_ratio" not in fc
    assert "pad=" not in fc
    assert f"crop={expected_w}:{expected_h}:x=" in fc
    assert f"color=c=black:s={expected_w}x{expected_h}:d=1:r=1" in fc


def test_build_preview_frame_command_styled_reuses_exact_filter_complex_with_no_audio() -> None:
    media = _sample_media(has_audio=True)
    for stock in FilmStock:
        for aspect in AspectMode:
            options = RenderOptions(
                stock=stock,
                aspect=aspect,
                audio=AudioMode.VINTAGE,
                border=True,
                overwrite=True,
            )
            cmd = build_preview_frame_command(
                "in.mp4",
                "frame.jpg",
                options,
                media,
                timestamp=3.25,
                styled=True,
            )
            expected_fc = build_filter_complex(
                options, get_preset(stock), has_audio=False, media_info=media
            )

            assert _extract_filter_complex(cmd) == expected_fc
            assert cmd.index("-ss") < cmd.index("-i")
            assert cmd[cmd.index("-ss") + 1] == "3.25"
            assert cmd[cmd.index("-frames:v") + 1] == "1"
            assert cmd[cmd.index("-c:v") + 1] == "mjpeg"
            assert "-an" in cmd
            assert "[0:a" not in expected_fc
            assert "[aout]" not in expected_fc
            assert "anoisesrc" not in expected_fc


@pytest.mark.parametrize("aspect", [AspectMode.CROP, AspectMode.PILLARBOX, AspectMode.ORIGINAL])
def test_build_preview_frame_command_original_matches_aspect_without_super8_effects(
    aspect: AspectMode,
) -> None:
    media = _sample_media(has_audio=True)
    options = RenderOptions(
        stock=FilmStock.TRIX,
        aspect=aspect,
        border=True,
        grain=1.5,
        audio=AudioMode.VINTAGE,
    )
    cmd = build_preview_frame_command(
        "in.mp4",
        "before.jpg",
        options,
        media,
        timestamp=0.0,
        styled=False,
    )
    fc = _extract_filter_complex(cmd)
    target_w, target_h = resolve_output_dimensions(options, media)

    assert "-ss" not in cmd
    assert cmd[cmd.index("-frames:v") + 1] == "1"
    assert "-an" in cmd
    assert f"scale={target_w}:{target_h}" in fc
    if aspect is AspectMode.CROP:
        assert "force_original_aspect_ratio=increase" in fc
        assert f"crop={target_w}:{target_h}" in fc
    elif aspect is AspectMode.PILLARBOX:
        assert "force_original_aspect_ratio=decrease" in fc
        assert f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:color=black" in fc
    else:
        assert "force_original_aspect_ratio" not in fc
        assert "pad=" not in fc

    for forbidden in (
        "colorbalance=",
        "colorchannelmixer=",
        "lutrgb=",
        "gblur=",
        "noise=",
        "vignette=",
        "geq=",
        "overlay=",
        "sin(2*PI*t",
        "anoisesrc",
    ):
        assert forbidden not in fc


def test_build_preview_frame_command_rejects_invalid_timestamp_and_quality() -> None:
    media = _sample_media()
    options = RenderOptions()
    with pytest.raises(InvalidOptionError, match="timestamp"):
        build_preview_frame_command("in.mp4", "out.jpg", options, media, timestamp=-0.1)
    with pytest.raises(InvalidOptionError, match="timestamp"):
        build_preview_frame_command("in.mp4", "out.jpg", options, media, timestamp=float("nan"))
    with pytest.raises(InvalidOptionError, match="quality"):
        build_preview_frame_command("in.mp4", "out.jpg", options, media, quality=0)
    with pytest.raises(InvalidOptionError, match="quality"):
        build_preview_frame_command("in.mp4", "out.jpg", options, media, quality=32)


def test_clamp_preview_timestamp_bounds() -> None:
    assert clamp_preview_timestamp(-2.0, 10.0) == 0.0
    assert clamp_preview_timestamp(0.0, 10.0) == 0.0
    assert clamp_preview_timestamp(4.5, 10.0) == 4.5
    assert clamp_preview_timestamp(10.0, 10.0) == pytest.approx(9.95)
    assert clamp_preview_timestamp(25.0, 2.0) == pytest.approx(1.95)
    assert clamp_preview_timestamp(1.0, 0.02) == 0.0
    assert clamp_preview_timestamp(1.0, 0.0) == 0.0
    with pytest.raises(InvalidOptionError, match="timestamp"):
        clamp_preview_timestamp(float("inf"), 10.0)


def test_render_preview_frame_clamps_timestamp_and_writes_valid_jpeg(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=0.6:size=640x360:rate=30",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ]
    )
    info = probe_media(clip)

    styled_out = tmp_path / "styled.jpg"
    original_out = tmp_path / "original.jpg"
    options = RenderOptions(stock=FilmStock.KODACHROME, aspect=AspectMode.CROP, overwrite=True)

    styled_result = render_preview_frame(
        clip, styled_out, options, timestamp=99.0, styled=True, media_info=info
    )
    original_result = render_preview_frame(
        clip, original_out, options, timestamp=99.0, styled=False, media_info=info
    )

    assert isinstance(styled_result, PreviewFrameResult)
    assert styled_result.styled is True
    assert styled_result.timestamp == pytest.approx(max(0.0, info.duration - 0.05))
    assert original_result.styled is False
    assert original_result.timestamp == styled_result.timestamp

    styled_bytes = styled_out.read_bytes()
    original_bytes = original_out.read_bytes()
    assert styled_bytes.startswith(b"\xff\xd8\xff")
    assert original_bytes.startswith(b"\xff\xd8\xff")
    assert styled_bytes != original_bytes

    styled_info = probe_media(styled_out)
    original_info = probe_media(original_out)
    assert (styled_info.width, styled_info.height) == (960, 720)
    assert (original_info.width, original_info.height) == (960, 720)


@pytest.mark.parametrize(
    ("resolution", "aspect", "src_size", "expected_size"),
    [
        (Resolution.R480P, AspectMode.CROP, (3840, 2160), (640, 480)),
        (Resolution.R720P, AspectMode.CROP, (3840, 2160), (960, 720)),
        (Resolution.R1080P, AspectMode.CROP, (3840, 2160), (1440, 1080)),
        (Resolution.R480P, AspectMode.PILLARBOX, (1920, 1080), (640, 480)),
        (Resolution.R720P, AspectMode.PILLARBOX, (1920, 1080), (960, 720)),
        (Resolution.R1080P, AspectMode.PILLARBOX, (1920, 1080), (1440, 1080)),
        (Resolution.R480P, AspectMode.ORIGINAL, (3840, 2160), (854, 480)),
        (Resolution.R720P, AspectMode.ORIGINAL, (3840, 2160), (1280, 720)),
        (Resolution.R1080P, AspectMode.ORIGINAL, (3840, 2160), (1920, 1080)),
        (Resolution.R480P, AspectMode.ORIGINAL, (2160, 3840), (480, 854)),
        (Resolution.R720P, AspectMode.ORIGINAL, (2160, 3840), (720, 1280)),
        (Resolution.R1080P, AspectMode.ORIGINAL, (2160, 3840), (1080, 1920)),
        (Resolution.R1080P, AspectMode.ORIGINAL, (640, 360), (640, 360)),
    ],
)
def test_resolution_presets_produce_even_dimensions_across_aspect_modes(
    resolution: Resolution,
    aspect: AspectMode,
    src_size: tuple[int, int],
    expected_size: tuple[int, int],
) -> None:
    width, height = dimensions_for_resolution(resolution)
    options = RenderOptions(aspect=aspect, width=width, height=height, border=True)
    media = MediaInfo(
        width=src_size[0],
        height=src_size[1],
        fps=30.0,
        duration=4.0,
        has_audio=False,
        video_codec="h264",
    )

    out_w, out_h = resolve_output_dimensions(options, media)
    assert (out_w, out_h) == expected_size
    assert out_w % 2 == 0
    assert out_h % 2 == 0

    fc = build_filter_complex(
        options, get_preset(FilmStock.KODACHROME), has_audio=False, media_info=media
    )
    assert f"crop={out_w}:{out_h}:x=" in fc
    assert f"color=c=black:s={out_w}x{out_h}:d=1:r=1,trim=end_frame=1,format=rgba,geq=" in fc


def _extract_spatial_params(filter_complex: str) -> tuple[float, float, int]:
    sigma_match = re.search(r"gblur=sigma=([0-9.]+)", filter_complex)
    weave_match = re.search(r"crop=\d+:\d+:x=\d+\+([0-9.]+)\*sin", filter_complex)
    unsharp_match = re.search(r"unsharp=(\d+):(\d+):", filter_complex)
    assert sigma_match is not None
    assert weave_match is not None
    assert unsharp_match is not None
    assert unsharp_match.group(1) == unsharp_match.group(2)
    return float(sigma_match.group(1)), float(weave_match.group(1)), int(unsharp_match.group(1))


def test_resolution_scales_spatial_filters_proportionally_across_tiers_and_aspects() -> None:
    preset = get_preset(FilmStock.KODACHROME)

    params_by_res: dict[Resolution, tuple[float, float, int]] = {}
    for res in Resolution:
        width, height = res.dimensions
        fc = build_filter_complex(
            RenderOptions(width=width, height=height), preset, has_audio=False
        )
        params_by_res[res] = _extract_spatial_params(fc)

    sigma_480, weave_480, unsharp_480 = params_by_res[Resolution.R480P]
    sigma_720, weave_720, unsharp_720 = params_by_res[Resolution.R720P]
    sigma_1080, weave_1080, unsharp_1080 = params_by_res[Resolution.R1080P]

    assert sigma_480 < sigma_720 < sigma_1080
    assert sigma_480 == pytest.approx(preset.halation_radius * (480.0 / 720.0), abs=0.02)
    assert sigma_720 == pytest.approx(preset.halation_radius, abs=0.02)
    assert sigma_1080 == pytest.approx(preset.halation_radius * 1.5, abs=0.02)

    assert weave_480 < weave_720 < weave_1080
    assert weave_480 == pytest.approx(preset.weave_amplitude * (480.0 / 720.0), abs=0.02)
    assert weave_720 == pytest.approx(preset.weave_amplitude, abs=0.02)
    assert weave_1080 == pytest.approx(preset.weave_amplitude * 1.5, abs=0.02)

    assert (unsharp_480, unsharp_720, unsharp_1080) == (3, 5, 7)

    # Identical short-edge tier yields identical spatial parameters across 4:3, 16:9, and 9:16.
    for res in Resolution:
        width, height = res.dimensions
        expected_params = params_by_res[res]
        for src_w, src_h in ((3840, 2160), (2160, 3840)):
            media = MediaInfo(
                width=src_w,
                height=src_h,
                fps=30.0,
                duration=4.0,
                has_audio=False,
                video_codec="h264",
            )
            fc = build_filter_complex(
                RenderOptions(aspect=AspectMode.ORIGINAL, width=width, height=height),
                preset,
                has_audio=False,
                media_info=media,
            )
            assert _extract_spatial_params(fc) == expected_params

    # Very small custom dimensions clamp sigma >= 0.5 and keep unsharp kernel odd in [3, 13].
    tiny_fc = build_filter_complex(
        RenderOptions(width=32, height=32, border=False), preset, has_audio=False
    )
    tiny_sigma, _tiny_weave, tiny_unsharp = _extract_spatial_params(tiny_fc)
    assert tiny_sigma >= 0.5
    assert 3 <= tiny_unsharp <= 13
    assert tiny_unsharp % 2 == 1


def test_wear_zero_emits_no_wear_nodes_and_positive_wear_scales_deterministically() -> None:
    preset = get_preset(FilmStock.KODACHROME)
    clean_bordered = build_filter_complex(
        RenderOptions(wear=0.0, border=True), preset, has_audio=False
    )
    clean_unbordered = build_filter_complex(
        RenderOptions(wear=0.0, border=False), preset, has_audio=False
    )
    assert "drawbox=" not in clean_bordered
    assert "drawbox=" not in clean_unbordered
    assert "geq=" not in clean_unbordered

    low = build_filter_complex(RenderOptions(wear=0.2, border=False), preset, has_audio=False)
    mid = build_filter_complex(RenderOptions(wear=0.5, border=False), preset, has_audio=False)
    high = build_filter_complex(RenderOptions(wear=1.0, border=False), preset, has_audio=False)
    high_repeat = build_filter_complex(
        RenderOptions(wear=1.0, border=False), preset, has_audio=False
    )

    assert high == high_repeat
    assert "geq=" not in high

    low_boxes = re.findall(r"drawbox=[^,;]+", low)
    mid_boxes = re.findall(r"drawbox=[^,;]+", mid)
    high_boxes = re.findall(r"drawbox=[^,;]+", high)
    assert 0 < len(low_boxes) < len(mid_boxes) < len(high_boxes)

    # Includes both full-height vertical scratches (h=ih) and localized dust specks (h=<px>).
    assert any(":h=ih:" in box for box in high_boxes)
    assert any(re.search(r":h=\d+:", box) for box in high_boxes)

    # All wear primitives are strictly achromatic white/black so Tri-X stays monochrome.
    for box in high_boxes:
        assert re.search(r":color=(white|black)@[0-9.]+:", box)

    # Alpha opacity scales up with wear intensity.
    low_max_alpha = max(float(m) for m in re.findall(r":color=(?:white|black)@([0-9.]+):", low))
    high_max_alpha = max(float(m) for m in re.findall(r":color=(?:white|black)@([0-9.]+):", high))
    assert high_max_alpha > low_max_alpha

    # Wear geometry scales with resolution (1080p > 480p).
    w480, h480 = Resolution.R480P.dimensions
    w1080, h1080 = Resolution.R1080P.dimensions
    fc_480 = build_filter_complex(
        RenderOptions(wear=1.0, width=w480, height=h480, border=False), preset, has_audio=False
    )
    fc_1080 = build_filter_complex(
        RenderOptions(wear=1.0, width=w1080, height=h1080, border=False), preset, has_audio=False
    )
    max_w_480 = max(int(m) for m in re.findall(r"drawbox=x=\d+:y=\d+:w=(\d+):", fc_480))
    max_w_1080 = max(int(m) for m in re.findall(r"drawbox=x=\d+:y=\d+:w=(\d+):", fc_1080))
    assert max_w_1080 > max_w_480

    # When border is enabled, wear sits before the gate border overlay.
    wear_bordered = build_filter_complex(
        RenderOptions(wear=0.6, border=True), preset, has_audio=False
    )
    assert wear_bordered.index("drawbox=") < wear_bordered.index("[vgraded]")


def test_splice_flash_modes_duration_handling_and_trix_neutrality() -> None:
    media = _sample_media(has_audio=False)
    koda = get_preset(FilmStock.KODACHROME)
    trix = get_preset(FilmStock.TRIX)

    none_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.NONE), koda, has_audio=False, media_info=media
    )
    assert "drawbox=" not in none_fc
    assert none_fc.count("eval=frame") == 1  # flicker only

    start_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.START), koda, has_audio=False, media_info=media
    )
    end_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.END), koda, has_audio=False, media_info=media
    )
    both_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.BOTH), koda, has_audio=False, media_info=media
    )

    assert start_fc.count("eval=frame") == 2
    assert end_fc.count("eval=frame") == 2
    assert both_fc.count("eval=frame") == 2
    assert "clip(1-t/0.280" in start_fc
    assert "11.720" not in start_fc
    assert "clip((t-11.720)/0.280" in end_fc
    assert "clip(1-t/" not in end_fc
    assert "clip(1-t/0.280" in both_fc
    assert "clip((t-11.720)/0.280" in both_fc

    # Color stocks use warm white/amber bands; Tri-X uses pure neutral white only.
    for color_hex in ("0xFFF4DC", "0xFFD998", "0xFFC06E"):
        assert color_hex in both_fc

    trix_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.TRIX, splice_flash=SpliceFlashMode.BOTH),
        trix,
        has_audio=False,
        media_info=media,
    )
    assert "0xFFFFFF" in trix_fc
    for warm_hex in ("0xFFF4DC", "0xFFD998", "0xFFC06E"):
        assert warm_hex not in trix_fc

    # Missing or zero duration safely omits tail flash without raising.
    end_no_media = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.END), koda, has_audio=False, media_info=None
    )
    assert end_no_media == none_fc

    zero_media = MediaInfo(
        width=1280, height=720, fps=30.0, duration=0.0, has_audio=False, video_codec="h264"
    )
    end_zero_dur = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.END),
        koda,
        has_audio=False,
        media_info=zero_media,
    )
    assert end_zero_dur == none_fc

    both_no_media = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.BOTH), koda, has_audio=False, media_info=None
    )
    assert both_no_media == start_fc

    # Preview-sliced renders place tail flash at the sliced duration rather than source duration.
    sliced_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.END, preview_start=2.0, preview_seconds=3.0),
        koda,
        has_audio=False,
        media_info=media,
    )
    assert "clip((t-2.720)/0.280" in sliced_fc

    # Very short clips clamp flash duration to half the clip duration.
    short_media = MediaInfo(
        width=1280, height=720, fps=30.0, duration=0.30, has_audio=False, video_codec="h264"
    )
    short_fc = build_filter_complex(
        RenderOptions(splice_flash=SpliceFlashMode.BOTH),
        koda,
        has_audio=False,
        media_info=short_media,
    )
    assert "clip(1-t/0.150" in short_fc
    assert "clip((t-0.150)/0.150" in short_fc


def test_build_preview_frame_command_applies_timestamp_offset_for_wear_and_splice_flash() -> None:
    media = _sample_media(has_audio=True)
    options = RenderOptions(
        wear=0.6,
        splice_flash=SpliceFlashMode.BOTH,
        preview_seconds=2.0,
        overwrite=True,
    )

    mid_cmd = build_preview_frame_command(
        "in.mp4", "mid.jpg", options, media, timestamp=4.5, styled=True
    )
    mid_fc = _extract_filter_complex(mid_cmd)
    assert "(t+4.5)" in mid_fc
    # Single-frame preview targets the full source clip duration (12.0s), not preview_seconds.
    assert "11.720" in mid_fc

    start_cmd = build_preview_frame_command(
        "in.mp4", "start.jpg", options, media, timestamp=0.0, styled=True
    )
    start_fc = _extract_filter_complex(start_cmd)
    assert "(t+0" not in start_fc
    assert "clip(1-t/0.280" in start_fc

    original_cmd = build_preview_frame_command(
        "in.mp4", "orig.jpg", options, media, timestamp=4.5, styled=False
    )
    original_fc = _extract_filter_complex(original_cmd)
    assert "drawbox=" not in original_fc
    assert "eval=frame" not in original_fc


def test_all_seventeen_stocks_produce_unique_deterministic_filtergraphs() -> None:
    graphs: dict[FilmStock, str] = {}
    for stock in FilmStock:
        preset = get_preset(stock)
        options = RenderOptions(stock=stock, splice_flash=SpliceFlashMode.START)
        first = build_filter_complex(options, preset, has_audio=False)
        second = build_filter_complex(options, preset, has_audio=False)
        assert first == second
        graphs[stock] = first

    assert len(graphs) == 17
    assert len(set(graphs.values())) == 17


def test_legacy_three_stocks_preserve_exact_filtergraph_parameters() -> None:
    expected = {
        FilmStock.KODACHROME: (
            "unsharp=5:5:-0.35:5:5:-0.20,"
            "format=gbrp,"
            "colorbalance=rs=0.045:gs=-0.012:bs=-0.055:"
            "rm=0.075:gm=0.022:bm=-0.070:rh=0.090:gh=0.035:bh=-0.055",
            r"lutrgb=r=clip((val-170)*2.8\,0\,255):g=clip((val-200)*1.6\,0\,255):b=clip((val-230)*0.7\,0\,255)",
            "eq=brightness=0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1):eval=frame",
            "r=8+227*",
        ),
        FilmStock.EKTACHROME: (
            "unsharp=5:5:-0.35:5:5:-0.20,"
            "format=gbrp,"
            "colorbalance=rs=-0.070:gs=0.015:bs=0.105:"
            "rm=-0.035:gm=0.022:bm=0.065:rh=-0.015:gh=0.010:bh=0.035",
            r"lutrgb=r=clip((val-170)*2.8\,0\,255):g=clip((val-200)*1.6\,0\,255):b=clip((val-230)*0.7\,0\,255)",
            "eq=brightness=0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1):eval=frame",
            "r=8+227*",
        ),
        FilmStock.TRIX: (
            "unsharp=5:5:-0.35:5:5:-0.20,"
            "format=gbrp,"
            "colorchannelmixer=.32:.56:.12:0:.32:.56:.12:0:.32:.56:.12",
            r"lutrgb=r=clip((val-190)*2.4\,0\,255):g=clip((val-190)*2.4\,0\,255):b=clip((val-190)*2.4\,0\,255)",
            "eq=brightness=0.012*sin(2*PI*t*6.3)+0.008*sin(2*PI*t*11.1):eval=frame",
            "r=8+217*",
        ),
    }
    for stock, snippets in expected.items():
        fc = build_filter_complex(RenderOptions(stock=stock), get_preset(stock), has_audio=False)
        for snippet in snippets:
            assert snippet in fc


def test_tinted_nitrate_vs_neutral_monochrome_filtergraph_rules() -> None:
    media = _sample_media(has_audio=False)

    nitrate_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.NITRATE, border=True, splice_flash=SpliceFlashMode.BOTH),
        get_preset(FilmStock.NITRATE),
        has_audio=False,
        media_info=media,
    )
    assert (
        "colorchannelmixer=0.365:0.638:0.137:0:0.307:0.538:0.115:0:0.230:0.403:0.086" in nitrate_fc
    )
    assert "colorbalance=" not in nitrate_fc
    assert "saturation=0.920" in nitrate_fc
    assert "saturation=0.000" not in nitrate_fc
    assert "c1s=0:c2s=0" in nitrate_fc
    # Sepia-tinted nitrate uses warm sprocket & warm splice flashes, not sterile neutral white.
    assert "r=8+227*" in nitrate_fc
    assert "g=8+216*" in nitrate_fc
    assert "b=8+197*" in nitrate_fc
    assert "0xFFF4DC" in nitrate_fc
    assert "0xFFFFFF" not in nitrate_fc

    for neutral_stock in (FilmStock.TRIX, FilmStock.PLUSX, FilmStock.DOUBLEX):
        neutral_fc = build_filter_complex(
            RenderOptions(stock=neutral_stock, border=True, splice_flash=SpliceFlashMode.BOTH),
            get_preset(neutral_stock),
            has_audio=False,
            media_info=media,
        )
        assert "colorchannelmixer=.32:.56:.12:0:.32:.56:.12:0:.32:.56:.12" in neutral_fc
        assert "colorbalance=" not in neutral_fc
        assert "saturation=0.000" in neutral_fc
        assert "c1s=0:c2s=0" in neutral_fc
        assert "r=8+217*" in neutral_fc
        assert "g=8+217*" in neutral_fc
        assert "b=8+217*" in neutral_fc
        assert "0xFFFFFF" in neutral_fc
        assert "0xFFF4DC" not in neutral_fc


def test_custom_halation_lut_softness_and_flicker_scaling() -> None:
    nitrate_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.NITRATE), get_preset(FilmStock.NITRATE), has_audio=False
    )
    v50d_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.VISION3_50D),
        get_preset(FilmStock.VISION3_50D),
        has_audio=False,
    )
    v500t_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.VISION3_500T),
        get_preset(FilmStock.VISION3_500T),
        has_audio=False,
    )

    # Custom halation LUT expressions match preset thresholds/gains.
    assert (
        r"lutrgb=r=clip((val-156)*3.2\,0\,255):g=clip((val-208)*1.2\,0\,255):b=clip((val-238)*0.5\,0\,255)"
        in v500t_fc
    )
    assert (
        r"lutrgb=r=clip((val-180)*2.5\,0\,255):g=clip((val-195)*2.0\,0\,255):b=clip((val-220)*1.1\,0\,255)"
        in nitrate_fc
    )

    # Optical softness scales unsharp luma/chroma amounts (1920s nitrate softer than modern 50D).
    assert "unsharp=5:5:-0.54:5:5:-0.31" in nitrate_fc
    assert "unsharp=5:5:-0.23:5:5:-0.13" in v50d_fc

    # Flicker amplitude scales proportionally and omits the flicker eq stage when set to 0.0.
    assert "eq=brightness=0.022*sin(2*PI*t*6.3)+0.015*sin(2*PI*t*11.1):eval=frame" in nitrate_fc
    assert "eq=brightness=0.007*sin(2*PI*t*6.3)+0.004*sin(2*PI*t*11.1):eval=frame" in v50d_fc

    no_flicker_preset = replace(get_preset(FilmStock.VISION3_50D), flicker_strength=0.0)
    no_flicker_fc = build_filter_complex(
        RenderOptions(stock=FilmStock.VISION3_50D), no_flicker_preset, has_audio=False
    )
    assert "eval=frame" not in no_flicker_fc
