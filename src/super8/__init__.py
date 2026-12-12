"""Super 8 film-style video processing package."""

from super8.errors import (
    FFmpegExecutionError,
    FFmpegNotFoundError,
    InvalidOptionError,
    MediaProbeError,
    OutputExistsError,
    Super8Error,
)
from super8.filtergraph import build_ffmpeg_command
from super8.models import (
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmDecade,
    FilmStock,
    MediaInfo,
    RenderOptions,
    Resolution,
    SpliceFlashMode,
    StockPreset,
    dimensions_for_resolution,
    get_preset,
    presets_by_decade,
    resolution_for_dimensions,
)
from super8.pipeline import RenderResult, render_video

__version__ = "0.1.0"

__all__ = [
    "STOCK_PRESETS",
    "AspectMode",
    "AudioMode",
    "FFmpegExecutionError",
    "FFmpegNotFoundError",
    "FilmDecade",
    "FilmStock",
    "InvalidOptionError",
    "MediaInfo",
    "MediaProbeError",
    "OutputExistsError",
    "RenderOptions",
    "RenderResult",
    "Resolution",
    "SpliceFlashMode",
    "StockPreset",
    "Super8Error",
    "__version__",
    "build_ffmpeg_command",
    "dimensions_for_resolution",
    "get_preset",
    "presets_by_decade",
    "render_video",
    "resolution_for_dimensions",
]
