"""Domain models, film stock presets, and render option validation."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from super8.errors import InvalidOptionError


class FilmDecade(StrEnum):
    """Chronological film stock eras from the 1920s through the 2010s."""

    D1920S = "1920s"
    D1930S = "1930s"
    D1940S = "1940s"
    D1950S = "1950s"
    D1960S = "1960s"
    D1970S = "1970s"
    D1980S = "1980s"
    D1990S = "1990s"
    D2000S = "2000s"
    D2010S = "2010s"


class FilmStock(StrEnum):
    """Supported Super 8 film stock presets ordered chronologically by decade."""

    NITRATE = "nitrate"
    TECHNICOLOR = "technicolor"
    PLUSX = "plusx"
    ANSCOCHROME = "anscochrome"
    TRIX = "trix"
    FUJICHROME = "fujichrome"
    DOUBLEX = "doublex"
    KODACHROME = "kodachrome"
    EKTACHROME160 = "ektachrome160"
    AGFACHROME = "agfachrome"
    EASTMAN5247 = "eastman5247"
    VELVIA = "velvia"
    CROSSPROCESS = "crossprocess"
    EKTACHROME = "ektachrome"
    VISION3_200T = "vision3_200t"
    VISION3_50D = "vision3_50d"
    VISION3_500T = "vision3_500t"


class AudioMode(StrEnum):
    """Audio treatment modes for rendered output."""

    VINTAGE = "vintage"
    SILENT = "silent"
    KEEP = "keep"


class AspectMode(StrEnum):
    """How input frames are sized/framed for Super 8 output."""

    CROP = "crop"
    PILLARBOX = "pillarbox"
    ORIGINAL = "original"


class SpliceFlashMode(StrEnum):
    """Opt-in overexposure light-leak flash placement at clip boundaries."""

    NONE = "none"
    START = "start"
    END = "end"
    BOTH = "both"


class Resolution(StrEnum):
    """Supported Super 8 output resolution presets (4:3 nominal or short-edge cap)."""

    R480P = "480p"
    R720P = "720p"
    R1080P = "1080p"

    @property
    def dimensions(self) -> tuple[int, int]:
        """Return canonical 4:3 (width, height) dimensions for this resolution preset."""
        return RESOLUTION_DIMENSIONS[self]


_RESOLUTION_DIMENSIONS_MAP: dict[Resolution, tuple[int, int]] = {
    Resolution.R480P: (640, 480),
    Resolution.R720P: (960, 720),
    Resolution.R1080P: (1440, 1080),
}

RESOLUTION_DIMENSIONS: Mapping[Resolution, tuple[int, int]] = MappingProxyType(
    _RESOLUTION_DIMENSIONS_MAP
)

_DIMENSIONS_TO_RESOLUTION: dict[tuple[int, int], Resolution] = {
    dims: res for res, dims in _RESOLUTION_DIMENSIONS_MAP.items()
}


def dimensions_for_resolution(resolution: Resolution | str) -> tuple[int, int]:
    """Resolve a resolution preset name or enum to canonical 4:3 (width, height) dimensions."""
    if isinstance(resolution, Resolution):
        return RESOLUTION_DIMENSIONS[resolution]
    normalized = resolution.strip().lower()
    try:
        enum_res = Resolution(normalized)
    except ValueError as exc:
        valid = ", ".join(member.value for member in Resolution)
        raise InvalidOptionError(
            f"Unknown resolution '{resolution}'. Choose one of: {valid}."
        ) from exc
    return RESOLUTION_DIMENSIONS[enum_res]


def resolution_for_dimensions(width: int, height: int) -> Resolution | None:
    """Return the matching Resolution preset for standard 4:3 dimensions, or None if custom."""
    return _DIMENSIONS_TO_RESOLUTION.get((width, height))


@dataclass(frozen=True, slots=True)
class StockPreset:
    """Procedural visual tuning parameters for a Super 8 film stock."""

    stock: FilmStock
    name: str
    description: str
    monochrome: bool
    contrast: float
    brightness: float
    saturation: float
    gamma: float
    shadows_rgb: tuple[float, float, float]
    midtones_rgb: tuple[float, float, float]
    highlights_rgb: tuple[float, float, float]
    grain_strength: float
    halation_strength: float
    halation_radius: float
    vignette_angle: float
    weave_amplitude: float
    decade: FilmDecade
    swatch_colors: tuple[str, str, str]
    monochrome_tint: tuple[float, float, float] | None = None
    halation_lut: tuple[tuple[int, float], tuple[int, float], tuple[int, float]] | None = None
    flicker_strength: float = 1.0
    softness: float = 1.0

    @property
    def is_neutral_monochrome(self) -> bool:
        """Return True when the stock is strictly achromatic (untinted black-and-white)."""
        return self.monochrome and self.monochrome_tint is None


_PRESET_MAP: dict[FilmStock, StockPreset] = {
    FilmStock.NITRATE: StockPreset(
        stock=FilmStock.NITRATE,
        name="Nitrate Sepia",
        description="Warm sepia-toned silent-era silver halide with heavy flicker and soft optics.",
        monochrome=True,
        contrast=1.24,
        brightness=-0.02,
        saturation=0.92,
        gamma=0.90,
        shadows_rgb=(0.0, 0.0, 0.0),
        midtones_rgb=(0.0, 0.0, 0.0),
        highlights_rgb=(0.0, 0.0, 0.0),
        grain_strength=30.0,
        halation_strength=0.32,
        halation_radius=13.0,
        vignette_angle=0.72,
        weave_amplitude=3.2,
        decade=FilmDecade.D1920S,
        swatch_colors=("#d8b684", "#8f6538", "#2d1d10"),
        monochrome_tint=(1.14, 0.96, 0.72),
        halation_lut=((180, 2.5), (195, 2.0), (220, 1.1)),
        flicker_strength=1.85,
        softness=1.55,
    ),
    FilmStock.TECHNICOLOR: StockPreset(
        stock=FilmStock.TECHNICOLOR,
        name="Technicolor Three-Strip",
        description="Lush dye-transfer primaries, rich crimsons, emerald greens, and warm glow.",
        monochrome=False,
        contrast=1.22,
        brightness=0.008,
        saturation=1.36,
        gamma=0.94,
        shadows_rgb=(0.035, 0.018, -0.045),
        midtones_rgb=(0.095, 0.035, -0.065),
        highlights_rgb=(0.110, 0.045, -0.075),
        grain_strength=15.0,
        halation_strength=0.28,
        halation_radius=12.0,
        vignette_angle=0.56,
        weave_amplitude=2.4,
        decade=FilmDecade.D1930S,
        swatch_colors=("#e63e2e", "#2b9b68", "#d9a236"),
        halation_lut=((168, 2.7), (192, 1.9), (225, 0.8)),
        flicker_strength=1.35,
        softness=1.25,
    ),
    FilmStock.PLUSX: StockPreset(
        stock=FilmStock.PLUSX,
        name="Plus-X 7265",
        description="Classic medium-speed black-and-white with smooth tones and fine grain.",
        monochrome=True,
        contrast=1.14,
        brightness=0.005,
        saturation=0.0,
        gamma=0.98,
        shadows_rgb=(0.0, 0.0, 0.0),
        midtones_rgb=(0.0, 0.0, 0.0),
        highlights_rgb=(0.0, 0.0, 0.0),
        grain_strength=15.0,
        halation_strength=0.18,
        halation_radius=8.5,
        vignette_angle=0.50,
        weave_amplitude=2.2,
        decade=FilmDecade.D1940S,
        swatch_colors=("#dcdbd6", "#8c8c8a", "#262626"),
        flicker_strength=1.25,
        softness=1.18,
    ),
    FilmStock.ANSCOCHROME: StockPreset(
        stock=FilmStock.ANSCOCHROME,
        name="Anscochrome 50",
        description="Pastel mid-century reversal with dusty rose warmth and soft cyan skies.",
        monochrome=False,
        contrast=1.04,
        brightness=0.015,
        saturation=0.92,
        gamma=1.04,
        shadows_rgb=(0.025, -0.010, 0.040),
        midtones_rgb=(0.055, -0.015, -0.020),
        highlights_rgb=(0.075, 0.020, -0.035),
        grain_strength=19.0,
        halation_strength=0.26,
        halation_radius=11.5,
        vignette_angle=0.54,
        weave_amplitude=2.3,
        decade=FilmDecade.D1950S,
        swatch_colors=("#e5a399", "#87b5b0", "#5b4844"),
        halation_lut=((175, 2.4), (200, 1.5), (222, 0.9)),
        flicker_strength=1.15,
        softness=1.22,
    ),
    FilmStock.TRIX: StockPreset(
        stock=FilmStock.TRIX,
        name="Tri-X 7266",
        description="High-contrast black-and-white reversal stock with pronounced film grain.",
        monochrome=True,
        contrast=1.32,
        brightness=-0.015,
        saturation=0.0,
        gamma=0.93,
        shadows_rgb=(0.0, 0.0, 0.0),
        midtones_rgb=(0.0, 0.0, 0.0),
        highlights_rgb=(0.0, 0.0, 0.0),
        grain_strength=28.0,
        halation_strength=0.24,
        halation_radius=9.5,
        vignette_angle=0.58,
        weave_amplitude=2.4,
        decade=FilmDecade.D1960S,
        swatch_colors=("#ecebe6", "#7d7c78", "#161616"),
    ),
    FilmStock.FUJICHROME: StockPreset(
        stock=FilmStock.FUJICHROME,
        name="Fujichrome R25",
        description="Single-8 daylight reversal with crisp emerald greens and fine grain.",
        monochrome=False,
        contrast=1.12,
        brightness=0.004,
        saturation=1.18,
        gamma=0.99,
        shadows_rgb=(-0.030, 0.032, 0.045),
        midtones_rgb=(-0.018, 0.048, 0.018),
        highlights_rgb=(0.015, 0.030, -0.010),
        grain_strength=12.0,
        halation_strength=0.18,
        halation_radius=8.0,
        vignette_angle=0.46,
        weave_amplitude=1.7,
        decade=FilmDecade.D1960S,
        swatch_colors=("#6dc28f", "#2f8c67", "#1e3a33"),
        halation_lut=((182, 2.2), (195, 1.9), (222, 0.9)),
        flicker_strength=0.95,
        softness=0.92,
    ),
    FilmStock.DOUBLEX: StockPreset(
        stock=FilmStock.DOUBLEX,
        name="Double-X 5222",
        description="Cinema black-and-white negative with moody midtones and gritty grain.",
        monochrome=True,
        contrast=1.22,
        brightness=-0.025,
        saturation=0.0,
        gamma=0.95,
        shadows_rgb=(0.0, 0.0, 0.0),
        midtones_rgb=(0.0, 0.0, 0.0),
        highlights_rgb=(0.0, 0.0, 0.0),
        grain_strength=24.0,
        halation_strength=0.28,
        halation_radius=11.0,
        vignette_angle=0.56,
        weave_amplitude=2.1,
        decade=FilmDecade.D1960S,
        swatch_colors=("#d4d4d2", "#69696b", "#141416"),
        halation_lut=((185, 2.6), (185, 2.6), (185, 2.6)),
        flicker_strength=1.10,
        softness=1.08,
    ),
    FilmStock.KODACHROME: StockPreset(
        stock=FilmStock.KODACHROME,
        name="Kodachrome 40",
        description="Warm ambers and rich reds, punchy contrast, and warm highlight halation.",
        monochrome=False,
        contrast=1.15,
        brightness=0.005,
        saturation=1.22,
        gamma=0.95,
        shadows_rgb=(0.045, -0.012, -0.055),
        midtones_rgb=(0.075, 0.022, -0.070),
        highlights_rgb=(0.090, 0.035, -0.055),
        grain_strength=18.0,
        halation_strength=0.30,
        halation_radius=11.0,
        vignette_angle=0.52,
        weave_amplitude=2.0,
        decade=FilmDecade.D1970S,
        swatch_colors=("#e79e34", "#c84b2c", "#4a2318"),
    ),
    FilmStock.EKTACHROME160: StockPreset(
        stock=FilmStock.EKTACHROME160,
        name="Ektachrome 160",
        description="High-speed 1970s tungsten stock with gritty grain and cool teal shadows.",
        monochrome=False,
        contrast=1.18,
        brightness=-0.008,
        saturation=1.10,
        gamma=0.96,
        shadows_rgb=(-0.055, 0.020, 0.095),
        midtones_rgb=(0.020, 0.010, 0.030),
        highlights_rgb=(0.055, 0.025, -0.020),
        grain_strength=26.0,
        halation_strength=0.25,
        halation_radius=10.5,
        vignette_angle=0.54,
        weave_amplitude=2.2,
        decade=FilmDecade.D1970S,
        swatch_colors=("#d8a962", "#4e8e9e", "#1d3240"),
        halation_lut=((172, 2.5), (198, 1.5), (218, 1.0)),
        flicker_strength=1.15,
        softness=1.10,
    ),
    FilmStock.AGFACHROME: StockPreset(
        stock=FilmStock.AGFACHROME,
        name="Agfachrome Moviechrome",
        description="European reversal stock with earthy olive greens and warm ochre tones.",
        monochrome=False,
        contrast=1.06,
        brightness=0.010,
        saturation=0.96,
        gamma=1.02,
        shadows_rgb=(0.020, 0.015, -0.035),
        midtones_rgb=(0.050, 0.038, -0.055),
        highlights_rgb=(0.065, 0.040, -0.045),
        grain_strength=17.0,
        halation_strength=0.22,
        halation_radius=9.5,
        vignette_angle=0.49,
        weave_amplitude=1.9,
        decade=FilmDecade.D1970S,
        swatch_colors=("#d5a94c", "#7c8b48", "#3d3321"),
        halation_lut=((176, 2.3), (196, 1.8), (232, 0.6)),
        flicker_strength=1.05,
        softness=1.05,
    ),
    FilmStock.EASTMAN5247: StockPreset(
        stock=FilmStock.EASTMAN5247,
        name="Eastman 5247",
        description="1980s Hollywood tungsten negative with amber highlights and cyan shadows.",
        monochrome=False,
        contrast=1.08,
        brightness=-0.004,
        saturation=1.08,
        gamma=1.01,
        shadows_rgb=(-0.035, 0.012, 0.050),
        midtones_rgb=(0.030, 0.010, -0.025),
        highlights_rgb=(0.065, 0.028, -0.040),
        grain_strength=14.0,
        halation_strength=0.22,
        halation_radius=9.0,
        vignette_angle=0.45,
        weave_amplitude=1.6,
        decade=FilmDecade.D1980S,
        swatch_colors=("#e0a65a", "#8c6954", "#223845"),
        halation_lut=((168, 2.7), (202, 1.4), (232, 0.6)),
        flicker_strength=0.85,
        softness=0.90,
    ),
    FilmStock.VELVIA: StockPreset(
        stock=FilmStock.VELVIA,
        name="Velvia 50",
        description="Ultra-vivid 1990s slide stock with saturated primaries and fine grain.",
        monochrome=False,
        contrast=1.24,
        brightness=-0.005,
        saturation=1.48,
        gamma=0.94,
        shadows_rgb=(0.045, -0.030, 0.055),
        midtones_rgb=(0.055, 0.025, 0.015),
        highlights_rgb=(0.070, 0.015, -0.020),
        grain_strength=9.0,
        halation_strength=0.14,
        halation_radius=6.5,
        vignette_angle=0.44,
        weave_amplitude=1.4,
        decade=FilmDecade.D1990S,
        swatch_colors=("#e84e6f", "#f09a2b", "#2a5d9e"),
        halation_lut=((175, 2.5), (205, 1.3), (220, 1.0)),
        flicker_strength=0.75,
        softness=0.72,
    ),
    FilmStock.CROSSPROCESS: StockPreset(
        stock=FilmStock.CROSSPROCESS,
        name="Cross-Processed E-6",
        description="Experimental E-6 in C-41 look with acid green highlights and teal shadows.",
        monochrome=False,
        contrast=1.28,
        brightness=-0.010,
        saturation=1.26,
        gamma=0.92,
        shadows_rgb=(-0.085, 0.030, 0.110),
        midtones_rgb=(-0.020, 0.065, -0.045),
        highlights_rgb=(0.065, 0.085, -0.110),
        grain_strength=20.0,
        halation_strength=0.22,
        halation_radius=9.0,
        vignette_angle=0.52,
        weave_amplitude=1.8,
        decade=FilmDecade.D1990S,
        swatch_colors=("#cdd647", "#2ea889", "#173252"),
        halation_lut=((180, 2.2), (178, 2.4), (235, 0.5)),
        flicker_strength=1.05,
        softness=0.95,
    ),
    FilmStock.EKTACHROME: StockPreset(
        stock=FilmStock.EKTACHROME,
        name="Ektachrome 100D",
        description="Cooler shadows, vivid blues and cyans, cleaner highlights, and finer grain.",
        monochrome=False,
        contrast=1.10,
        brightness=0.0,
        saturation=1.14,
        gamma=1.01,
        shadows_rgb=(-0.070, 0.015, 0.105),
        midtones_rgb=(-0.035, 0.022, 0.065),
        highlights_rgb=(-0.015, 0.010, 0.035),
        grain_strength=11.0,
        halation_strength=0.16,
        halation_radius=7.5,
        vignette_angle=0.44,
        weave_amplitude=1.5,
        decade=FilmDecade.D2000S,
        swatch_colors=("#6dc4dc", "#2f7da3", "#193146"),
    ),
    FilmStock.VISION3_200T: StockPreset(
        stock=FilmStock.VISION3_200T,
        name="Vision3 200T",
        description="Versatile tungsten cinema negative with cool shadows and red halation.",
        monochrome=False,
        contrast=1.06,
        brightness=0.002,
        saturation=1.04,
        gamma=1.02,
        shadows_rgb=(-0.040, 0.005, 0.065),
        midtones_rgb=(0.015, 0.008, 0.015),
        highlights_rgb=(0.038, 0.014, -0.015),
        grain_strength=13.0,
        halation_strength=0.20,
        halation_radius=8.5,
        vignette_angle=0.40,
        weave_amplitude=1.3,
        decade=FilmDecade.D2000S,
        swatch_colors=("#d4996e", "#527c8c", "#1d2d3d"),
        halation_lut=((165, 2.9), (206, 1.3), (236, 0.5)),
        flicker_strength=0.70,
        softness=0.80,
    ),
    FilmStock.VISION3_50D: StockPreset(
        stock=FilmStock.VISION3_50D,
        name="Vision3 50D",
        description="Ultra-fine-grain daylight negative with neutral color and wide latitude.",
        monochrome=False,
        contrast=1.04,
        brightness=0.005,
        saturation=1.06,
        gamma=1.03,
        shadows_rgb=(-0.012, 0.006, 0.020),
        midtones_rgb=(0.018, 0.010, -0.008),
        highlights_rgb=(0.025, 0.012, -0.012),
        grain_strength=7.0,
        halation_strength=0.12,
        halation_radius=6.0,
        vignette_angle=0.35,
        weave_amplitude=1.1,
        decade=FilmDecade.D2010S,
        swatch_colors=("#e5c27a", "#78a6a3", "#2b3d47"),
        halation_lut=((182, 2.2), (210, 1.2), (238, 0.5)),
        flicker_strength=0.55,
        softness=0.65,
    ),
    FilmStock.VISION3_500T: StockPreset(
        stock=FilmStock.VISION3_500T,
        name="Vision3 500T",
        description="High-speed tungsten cinema negative with cool shadows and crimson glow.",
        monochrome=False,
        contrast=1.12,
        brightness=-0.012,
        saturation=1.05,
        gamma=0.98,
        shadows_rgb=(-0.075, 0.005, 0.115),
        midtones_rgb=(-0.032, 0.012, 0.068),
        highlights_rgb=(0.045, 0.005, -0.015),
        grain_strength=22.0,
        halation_strength=0.34,
        halation_radius=12.5,
        vignette_angle=0.46,
        weave_amplitude=1.5,
        decade=FilmDecade.D2010S,
        swatch_colors=("#d94436", "#3d6a99", "#132238"),
        halation_lut=((156, 3.2), (208, 1.2), (238, 0.5)),
        flicker_strength=0.75,
        softness=0.85,
    ),
}

STOCK_PRESETS: Mapping[FilmStock, StockPreset] = MappingProxyType(_PRESET_MAP)


def presets_by_decade() -> dict[FilmDecade, tuple[StockPreset, ...]]:
    """Return film stock presets grouped by decade in chronological FilmDecade order."""
    grouped: dict[FilmDecade, list[StockPreset]] = {decade: [] for decade in FilmDecade}
    for preset in STOCK_PRESETS.values():
        grouped[preset.decade].append(preset)
    return {decade: tuple(presets) for decade, presets in grouped.items() if presets}


def get_preset(stock: FilmStock | str) -> StockPreset:
    """Resolve a film stock name or enum to its StockPreset."""
    if isinstance(stock, FilmStock):
        return STOCK_PRESETS[stock]
    normalized = stock.strip().lower()
    try:
        enum_stock = FilmStock(normalized)
    except ValueError as exc:
        valid = ", ".join(member.value for member in FilmStock)
        raise InvalidOptionError(f"Unknown film stock '{stock}'. Choose one of: {valid}.") from exc
    return STOCK_PRESETS[enum_stock]


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True, slots=True)
class RenderOptions:
    """Validated user configuration for a Super 8 render."""

    stock: FilmStock = FilmStock.KODACHROME
    fps: int = 18
    grain: float = 1.0
    border: bool = True
    audio: AudioMode = AudioMode.VINTAGE
    aspect: AspectMode = AspectMode.CROP
    width: int = 960
    height: int = 720
    crf: int = 18
    preview_seconds: float | None = None
    preview_start: float = 0.0
    overwrite: bool = False
    wear: float = 0.0
    splice_flash: SpliceFlashMode = SpliceFlashMode.NONE

    def __post_init__(self) -> None:
        if not isinstance(self.stock, FilmStock):
            raise InvalidOptionError(f"stock must be a FilmStock, got {self.stock!r}.")
        if not isinstance(self.audio, AudioMode):
            raise InvalidOptionError(f"audio must be an AudioMode, got {self.audio!r}.")
        if not isinstance(self.aspect, AspectMode):
            raise InvalidOptionError(f"aspect must be an AspectMode, got {self.aspect!r}.")
        if not isinstance(self.splice_flash, SpliceFlashMode):
            raise InvalidOptionError(
                f"splice_flash must be a SpliceFlashMode, got {self.splice_flash!r}."
            )
        if not _is_strict_int(self.fps) or self.fps <= 0:
            raise InvalidOptionError(f"fps must be a positive integer, got {self.fps!r}.")
        if (
            isinstance(self.grain, bool)
            or not math.isfinite(self.grain)
            or not (0.0 <= self.grain <= 2.0)
        ):
            raise InvalidOptionError(f"grain must be between 0.0 and 2.0, got {self.grain!r}.")
        if (
            isinstance(self.wear, bool)
            or not math.isfinite(self.wear)
            or not (0.0 <= self.wear <= 1.0)
        ):
            raise InvalidOptionError(f"wear must be between 0.0 and 1.0, got {self.wear!r}.")
        if not _is_strict_int(self.width) or self.width <= 0 or self.width % 2 != 0:
            raise InvalidOptionError(f"width must be a positive even integer, got {self.width!r}.")
        if not _is_strict_int(self.height) or self.height <= 0 or self.height % 2 != 0:
            raise InvalidOptionError(
                f"height must be a positive even integer, got {self.height!r}."
            )
        if not _is_strict_int(self.crf) or not (0 <= self.crf <= 51):
            raise InvalidOptionError(f"crf must be an integer between 0 and 51, got {self.crf!r}.")
        if (
            isinstance(self.preview_start, bool)
            or not math.isfinite(self.preview_start)
            or self.preview_start < 0.0
        ):
            raise InvalidOptionError(f"preview_start must be >= 0.0, got {self.preview_start!r}.")
        if self.preview_seconds is not None and (
            isinstance(self.preview_seconds, bool)
            or not math.isfinite(self.preview_seconds)
            or self.preview_seconds <= 0.0
        ):
            raise InvalidOptionError(
                f"preview_seconds must be > 0.0 when set, got {self.preview_seconds!r}."
            )


@dataclass(frozen=True, slots=True)
class MediaInfo:
    """Metadata parsed from ffprobe for an input video file."""

    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool
    video_codec: str
    audio_codec: str | None = None
