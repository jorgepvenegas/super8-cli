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
        contrast=1.12,
        brightness=0.01,
        saturation=1.18,
        gamma=0.96,
        shadows_rgb=(0.04, -0.01, -0.05),
        midtones_rgb=(0.06, 0.02, -0.06),
        highlights_rgb=(0.08, 0.03, -0.05),
        grain_strength=18.0,
        halation_strength=0.28,
        halation_radius=10.0,
        vignette_angle=0.55,
        weave_amplitude=2.0,
    ),
    FilmStock.EKTACHROME: StockPreset(
        stock=FilmStock.EKTACHROME,
        name="Ektachrome 100D",
        description="Cooler shadows, vivid blues and cyans, cleaner highlights, and finer grain.",
        monochrome=False,
        contrast=1.08,
        brightness=0.0,
        saturation=1.12,
        gamma=1.02,
        shadows_rgb=(-0.06, 0.01, 0.09),
        midtones_rgb=(-0.03, 0.02, 0.06),
        highlights_rgb=(-0.01, 0.01, 0.04),
        grain_strength=12.0,
        halation_strength=0.18,
        halation_radius=8.0,
        vignette_angle=0.48,
        weave_amplitude=1.5,
    ),
    FilmStock.TRIX: StockPreset(
        stock=FilmStock.TRIX,
        name="Tri-X 7266",
        description="High-contrast black-and-white reversal stock with pronounced film grain.",
        monochrome=True,
        contrast=1.28,
        brightness=-0.02,
        saturation=0.0,
        gamma=0.94,
        shadows_rgb=(0.0, 0.0, 0.0),
        midtones_rgb=(0.0, 0.0, 0.0),
        highlights_rgb=(0.0, 0.0, 0.0),
        grain_strength=26.0,
        halation_strength=0.22,
        halation_radius=9.0,
        vignette_angle=0.62,
        weave_amplitude=2.5,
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

    def __post_init__(self) -> None:
        if not isinstance(self.stock, FilmStock):
            raise InvalidOptionError(f"stock must be a FilmStock, got {self.stock!r}.")
        if not isinstance(self.audio, AudioMode):
            raise InvalidOptionError(f"audio must be an AudioMode, got {self.audio!r}.")
        if not isinstance(self.aspect, AspectMode):
            raise InvalidOptionError(f"aspect must be an AspectMode, got {self.aspect!r}.")
        if not _is_strict_int(self.fps) or self.fps <= 0:
            raise InvalidOptionError(f"fps must be a positive integer, got {self.fps!r}.")
        if (
            isinstance(self.grain, bool)
            or not math.isfinite(self.grain)
            or not (0.0 <= self.grain <= 2.0)
        ):
            raise InvalidOptionError(f"grain must be between 0.0 and 2.0, got {self.grain!r}.")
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
