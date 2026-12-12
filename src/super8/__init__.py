"""Super 8 film-style video processing package."""

from super8.errors import (
    FFmpegExecutionError,
    FFmpegNotFoundError,
    InvalidOptionError,
    MediaProbeError,
    Super8Error,
)
from super8.models import (
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmStock,
    MediaInfo,
    RenderOptions,
    StockPreset,
    get_preset,
)

__version__ = "0.1.0"

__all__ = [
    "STOCK_PRESETS",
    "AspectMode",
    "AudioMode",
    "FFmpegExecutionError",
    "FFmpegNotFoundError",
    "FilmStock",
    "InvalidOptionError",
    "MediaInfo",
    "MediaProbeError",
    "RenderOptions",
    "StockPreset",
    "Super8Error",
    "__version__",
    "get_preset",
]
