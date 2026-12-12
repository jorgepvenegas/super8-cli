"""Domain models, film stock presets, and render option validation."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from super8.errors import InvalidOptionError


class FilmStock(StrEnum):
    """Supported Super 8 film stock presets."""

    KODACHROME = "kodachrome"
    EKTACHROME = "ektachrome"
    TRIX = "trix"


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


_PRESET_MAP: dict[FilmStock, StockPreset] = {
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
    ),
}

STOCK_PRESETS: Mapping[FilmStock, StockPreset] = MappingProxyType(_PRESET_MAP)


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
