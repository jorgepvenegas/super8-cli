"""Unit tests for film stock presets and render option validation."""

from __future__ import annotations

import math
import re

import pytest

from super8 import (
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmDecade,
    FilmStock,
    InvalidOptionError,
    RenderOptions,
    Resolution,
    SpliceFlashMode,
    dimensions_for_resolution,
    get_preset,
    presets_by_decade,
    resolution_for_dimensions,
)

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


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
    expected_stocks = [
        FilmStock.NITRATE,
        FilmStock.TECHNICOLOR,
        FilmStock.PLUSX,
        FilmStock.ANSCOCHROME,
        FilmStock.TRIX,
        FilmStock.FUJICHROME,
        FilmStock.DOUBLEX,
        FilmStock.KODACHROME,
        FilmStock.EKTACHROME160,
        FilmStock.AGFACHROME,
        FilmStock.EASTMAN5247,
        FilmStock.VELVIA,
        FilmStock.CROSSPROCESS,
        FilmStock.EKTACHROME,
        FilmStock.VISION3_200T,
        FilmStock.VISION3_50D,
        FilmStock.VISION3_500T,
    ]
    assert list(FilmStock) == expected_stocks
    assert list(STOCK_PRESETS) == expected_stocks

    kodachrome = get_preset(FilmStock.KODACHROME)
    ektachrome = get_preset("EKTACHROME")
    trix = get_preset(" trix ")

    assert kodachrome.monochrome is False
    assert ektachrome.monochrome is False
    assert trix.monochrome is True
    assert trix.is_neutral_monochrome is True
    assert trix.saturation == 0.0

    # Kodachrome is warmer (positive red/negative blue) whereas Ektachrome leans cool/blue.
    assert kodachrome.midtones_rgb[0] > ektachrome.midtones_rgb[0]
    assert ektachrome.shadows_rgb[2] > kodachrome.shadows_rgb[2]

    # Ektachrome has finer grain than Kodachrome; Tri-X has the most pronounced grain.
    assert ektachrome.grain_strength < kodachrome.grain_strength < trix.grain_strength
    assert trix.contrast > kodachrome.contrast

    # Existing three stocks preserve default filtergraph extension values for exact compatibility.
    for legacy_preset in (kodachrome, ektachrome, trix):
        assert legacy_preset.monochrome_tint is None
        assert legacy_preset.halation_lut is None
        assert legacy_preset.flicker_strength == 1.0
        assert legacy_preset.softness == 1.0


def test_presets_metadata_decades_swatches_and_distinct_parameters() -> None:
    expected_decades = [
        FilmDecade.D1920S,
        FilmDecade.D1930S,
        FilmDecade.D1940S,
        FilmDecade.D1950S,
        FilmDecade.D1960S,
        FilmDecade.D1970S,
        FilmDecade.D1980S,
        FilmDecade.D1990S,
        FilmDecade.D2000S,
        FilmDecade.D2010S,
    ]
    assert list(FilmDecade) == expected_decades
    assert [decade.value for decade in FilmDecade] == [f"{year}s" for year in range(1920, 2020, 10)]

    grouped = presets_by_decade()
    assert list(grouped) == expected_decades

    seen_stocks: list[FilmStock] = []
    for decade, decade_presets in grouped.items():
        assert len(decade_presets) >= 1
        for preset in decade_presets:
            assert preset.decade is decade
            seen_stocks.append(preset.stock)

    assert len(seen_stocks) == len(FilmStock)
    assert set(seen_stocks) == set(FilmStock)

    tuning_signatures: set[tuple[object, ...]] = set()
    neutral_mono_stocks: set[FilmStock] = set()
    tinted_mono_stocks: set[FilmStock] = set()

    for stock in FilmStock:
        preset = STOCK_PRESETS[stock]
        assert preset.stock is stock
        assert preset.name.strip() != ""
        assert preset.description.strip() != ""
        assert isinstance(preset.decade, FilmDecade)

        # Case-insensitive and whitespace-trimmed lookup works for every stock.
        assert get_preset(stock) is preset
        assert get_preset(stock.value.upper()) is preset
        assert get_preset(f"  {stock.value}  ") is preset

        # Swatch colors are 3 valid #RRGGBB hex strings.
        assert len(preset.swatch_colors) == 3
        for color in preset.swatch_colors:
            assert _HEX_COLOR_RE.match(color), f"Invalid hex swatch {color!r} on {stock.value}"

        # Calibrated numeric parameters are finite and in valid ranges.
        for val in (
            preset.contrast,
            preset.brightness,
            preset.saturation,
            preset.gamma,
            preset.grain_strength,
            preset.halation_strength,
            preset.halation_radius,
            preset.vignette_angle,
            preset.weave_amplitude,
            preset.flicker_strength,
            preset.softness,
            *preset.shadows_rgb,
            *preset.midtones_rgb,
            *preset.highlights_rgb,
        ):
            assert math.isfinite(val)

        assert preset.contrast > 0.0
        assert preset.gamma > 0.0
        assert preset.saturation >= 0.0
        assert preset.grain_strength >= 0.0
        assert preset.halation_strength >= 0.0
        assert preset.halation_radius >= 0.0
        assert preset.vignette_angle >= 0.0
        assert preset.weave_amplitude >= 0.0
        assert preset.flicker_strength >= 0.0
        assert preset.softness >= 0.0

        if preset.monochrome_tint is not None:
            assert preset.monochrome is True
            assert preset.is_neutral_monochrome is False
            assert preset.saturation > 0.0
            for multiplier in preset.monochrome_tint:
                assert math.isfinite(multiplier)
                assert 0.0 <= 0.56 * multiplier <= 2.0
            tinted_mono_stocks.add(stock)
        elif preset.monochrome:
            assert preset.is_neutral_monochrome is True
            assert preset.saturation == 0.0
            neutral_mono_stocks.add(stock)
        else:
            assert preset.is_neutral_monochrome is False

        if preset.halation_lut is not None:
            assert len(preset.halation_lut) == 3
            for threshold, gain in preset.halation_lut:
                assert 0 <= threshold <= 255
                assert math.isfinite(gain) and gain > 0.0

        tuning_signatures.add(
            (
                preset.monochrome,
                preset.monochrome_tint,
                preset.contrast,
                preset.brightness,
                preset.saturation,
                preset.gamma,
                preset.shadows_rgb,
                preset.midtones_rgb,
                preset.highlights_rgb,
                preset.grain_strength,
                preset.halation_strength,
                preset.halation_radius,
                preset.halation_lut,
                preset.vignette_angle,
                preset.weave_amplitude,
                preset.flicker_strength,
                preset.softness,
            )
        )

    assert len(tuning_signatures) == len(FilmStock)
    assert neutral_mono_stocks == {FilmStock.PLUSX, FilmStock.TRIX, FilmStock.DOUBLEX}
    assert tinted_mono_stocks == {FilmStock.NITRATE}


def test_get_preset_rejects_unknown_stock() -> None:
    with pytest.raises(InvalidOptionError, match="Unknown film stock"):
        get_preset("unknown_stock")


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
