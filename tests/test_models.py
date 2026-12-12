"""Unit tests for film stock presets and render option validation."""

from __future__ import annotations

import math

import pytest

from super8 import (
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmStock,
    InvalidOptionError,
    RenderOptions,
    Resolution,
    SpliceFlashMode,
    dimensions_for_resolution,
    get_preset,
    resolution_for_dimensions,
)


def test_default_render_options_match_spec() -> None:
    opts = RenderOptions()

    assert opts.stock is FilmStock.KODACHROME
    assert opts.fps == 18
    assert opts.grain == 1.0
    assert opts.border is True
    assert opts.audio is AudioMode.VINTAGE
    assert opts.aspect is AspectMode.CROP
    assert opts.width == 960
    assert opts.height == 720
    assert opts.preview_seconds is None
    assert opts.preview_start == 0.0
    assert opts.overwrite is False
    assert opts.wear == 0.0
    assert opts.splice_flash is SpliceFlashMode.NONE


def test_all_film_stocks_have_distinct_presets() -> None:
    assert set(STOCK_PRESETS) == {FilmStock.KODACHROME, FilmStock.EKTACHROME, FilmStock.TRIX}

    kodachrome = get_preset(FilmStock.KODACHROME)
    ektachrome = get_preset("EKTACHROME")
    trix = get_preset(" trix ")

    assert kodachrome.monochrome is False
    assert ektachrome.monochrome is False
    assert trix.monochrome is True
    assert trix.saturation == 0.0

    # Kodachrome is warmer (positive red/negative blue) whereas Ektachrome leans cool/blue.
    assert kodachrome.midtones_rgb[0] > ektachrome.midtones_rgb[0]
    assert ektachrome.shadows_rgb[2] > kodachrome.shadows_rgb[2]

    # Ektachrome has finer grain than Kodachrome; Tri-X has the most pronounced grain.
    assert ektachrome.grain_strength < kodachrome.grain_strength < trix.grain_strength
    assert trix.contrast > kodachrome.contrast


def test_get_preset_rejects_unknown_stock() -> None:
    with pytest.raises(InvalidOptionError, match="Unknown film stock"):
        get_preset("velvia")


@pytest.mark.parametrize("fps", [0, -18, True])
def test_render_options_rejects_invalid_fps(fps: int) -> None:
    with pytest.raises(InvalidOptionError, match="fps"):
        RenderOptions(fps=fps)


@pytest.mark.parametrize("grain", [-0.1, 2.1, math.nan, math.inf])
def test_render_options_rejects_out_of_range_grain(grain: float) -> None:
    with pytest.raises(InvalidOptionError, match="grain"):
        RenderOptions(grain=grain)


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 720),
        (-960, 720),
        (961, 720),
        (960, 721),
        (960, 0),
    ],
)
def test_render_options_rejects_invalid_dimensions(width: int, height: int) -> None:
    with pytest.raises(InvalidOptionError, match=r"width|height"):
        RenderOptions(width=width, height=height)


@pytest.mark.parametrize("crf", [-1, 52])
def test_render_options_rejects_invalid_crf(crf: int) -> None:
    with pytest.raises(InvalidOptionError, match="crf"):
        RenderOptions(crf=crf)


@pytest.mark.parametrize("preview_start", [-0.5, math.nan, math.inf])
def test_render_options_rejects_invalid_preview_start(preview_start: float) -> None:
    with pytest.raises(InvalidOptionError, match="preview_start"):
        RenderOptions(preview_start=preview_start)


@pytest.mark.parametrize("preview_seconds", [0.0, -3.0, math.nan, math.inf])
def test_render_options_rejects_invalid_preview_seconds(preview_seconds: float) -> None:
    with pytest.raises(InvalidOptionError, match="preview_seconds"):
        RenderOptions(preview_seconds=preview_seconds)


def test_render_options_accepts_boundary_values() -> None:
    opts = RenderOptions(
        stock=FilmStock.TRIX,
        fps=24,
        grain=0.0,
        border=False,
        audio=AudioMode.SILENT,
        aspect=AspectMode.PILLARBOX,
        width=640,
        height=480,
        crf=0,
        preview_start=0.0,
        preview_seconds=5.0,
        overwrite=True,
    )
    assert opts.grain == 0.0
    assert opts.preview_seconds == 5.0

    max_grain = RenderOptions(grain=2.0, crf=51)
    assert max_grain.grain == 2.0
    assert max_grain.crf == 51


def test_resolution_presets_map_canonical_dimensions_and_round_trip() -> None:
    assert list(Resolution) == [Resolution.R480P, Resolution.R720P, Resolution.R1080P]
    assert [res.value for res in Resolution] == ["480p", "720p", "1080p"]

    expected = {
        Resolution.R480P: (640, 480),
        Resolution.R720P: (960, 720),
        Resolution.R1080P: (1440, 1080),
    }
    for res, dims in expected.items():
        assert res.dimensions == dims
        assert dimensions_for_resolution(res) == dims
        assert dimensions_for_resolution(f" {res.value.upper()} ") == dims
        assert resolution_for_dimensions(*dims) is res

    assert resolution_for_dimensions(1280, 720) is None
    assert resolution_for_dimensions(800, 600) is None

    default_opts = RenderOptions()
    assert resolution_for_dimensions(default_opts.width, default_opts.height) is Resolution.R720P


@pytest.mark.parametrize("raw_resolution", ["360p", "4k", "720", ""])
def test_resolution_rejects_unknown_value(raw_resolution: str) -> None:
    with pytest.raises(InvalidOptionError, match="Unknown resolution"):
        dimensions_for_resolution(raw_resolution)


def test_wear_defaults_and_boundary_values() -> None:
    assert RenderOptions().wear == 0.0
    assert RenderOptions(wear=0.0).wear == 0.0
    assert RenderOptions(wear=0.5).wear == 0.5
    assert RenderOptions(wear=1.0).wear == 1.0


@pytest.mark.parametrize("wear", [-0.01, 1.01, math.nan, math.inf, -math.inf, True, False])
def test_wear_rejects_invalid_values(wear: float | bool) -> None:
    with pytest.raises(InvalidOptionError, match="wear"):
        RenderOptions(wear=wear)


def test_splice_flash_enum_defaults_and_valid_modes() -> None:
    assert list(SpliceFlashMode) == [
        SpliceFlashMode.NONE,
        SpliceFlashMode.START,
        SpliceFlashMode.END,
        SpliceFlashMode.BOTH,
    ]
    assert [mode.value for mode in SpliceFlashMode] == ["none", "start", "end", "both"]
    assert RenderOptions().splice_flash is SpliceFlashMode.NONE

    for mode in SpliceFlashMode:
        assert RenderOptions(splice_flash=mode).splice_flash is mode


@pytest.mark.parametrize("bad_mode", ["start", "invalid", None, 1])
def test_splice_flash_rejects_non_enum_values(bad_mode: object) -> None:
    with pytest.raises(InvalidOptionError, match="splice_flash"):
        RenderOptions(splice_flash=bad_mode)  # type: ignore[arg-type]
