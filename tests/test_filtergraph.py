"""Unit tests for pure Super 8 FFmpeg filtergraph and command builders."""

from __future__ import annotations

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
