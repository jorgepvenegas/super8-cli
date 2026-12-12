"""Pydantic request and response schemas for the local Super 8 web API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from super8.models import (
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
)
from super8.web.jobs import JobStatus, RenderJob


class RenderSettingsModel(BaseModel):
    """User-configurable Super 8 film rendering parameters."""

    model_config = ConfigDict(extra="forbid")

    stock: FilmStock = FilmStock.KODACHROME
    fps: int = Field(default=18, ge=1, le=120)
    grain: float = Field(default=1.0, ge=0.0, le=2.0, allow_inf_nan=False)
    wear: float = Field(default=0.0, ge=0.0, le=1.0, allow_inf_nan=False)
    splice_flash: SpliceFlashMode = SpliceFlashMode.NONE
    border: bool = True
    audio: AudioMode = AudioMode.VINTAGE
    resolution: Resolution = Resolution.R720P
    aspect: AspectMode = AspectMode.CROP
    crf: int = Field(default=18, ge=0, le=51)

    def to_render_options(
        self,
        *,
        preview_seconds: float | None = None,
        preview_start: float = 0.0,
        overwrite: bool = False,
    ) -> RenderOptions:
        """Convert validated API settings into a core ``RenderOptions`` instance."""
        width, height = dimensions_for_resolution(self.resolution)
        return RenderOptions(
            stock=self.stock,
            fps=self.fps,
            grain=self.grain,
            wear=self.wear,
            splice_flash=self.splice_flash,
            border=self.border,
            audio=self.audio,
            aspect=self.aspect,
            width=width,
            height=height,
            crf=self.crf,
            preview_seconds=preview_seconds,
            preview_start=preview_start,
            overwrite=overwrite,
        )


class StockPresetInfo(BaseModel):
    """Serialized film stock preset metadata for the studio UI."""

    stock: FilmStock
    name: str
    description: str
    decade: FilmDecade
    swatch_colors: list[str]
    monochrome: bool
    contrast: float
    brightness: float
    saturation: float
    gamma: float
    grain_strength: float
    halation_strength: float
    vignette_angle: float
    weave_amplitude: float

    @classmethod
    def from_preset(cls, preset: StockPreset) -> StockPresetInfo:
        return cls(
            stock=preset.stock,
            name=preset.name,
            description=preset.description,
            decade=preset.decade,
            swatch_colors=list(preset.swatch_colors),
            monochrome=preset.monochrome,
            contrast=preset.contrast,
            brightness=preset.brightness,
            saturation=preset.saturation,
            gamma=preset.gamma,
            grain_strength=preset.grain_strength,
            halation_strength=preset.halation_strength,
            vignette_angle=preset.vignette_angle,
            weave_amplitude=preset.weave_amplitude,
        )


class PresetsResponse(BaseModel):
    """Response payload for ``GET /api/presets``."""

    presets: list[StockPresetInfo]
    defaults: RenderSettingsModel
    options: dict[str, object]


class MediaInfoResponse(BaseModel):
    """Serialized ``ffprobe`` metadata for a video clip."""

    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool
    video_codec: str
    audio_codec: str | None = None

    @classmethod
    def from_media_info(cls, info: MediaInfo) -> MediaInfoResponse:
        return cls(
            width=info.width,
            height=info.height,
            fps=info.fps,
            duration=info.duration,
            has_audio=info.has_audio,
            video_codec=info.video_codec,
            audio_codec=info.audio_codec,
        )


class ProbeResponse(BaseModel):
    """Response payload for ``POST /api/probe``."""

    clip_id: str
    filename: str
    size_bytes: int
    media_info: MediaInfoResponse


class DeleteClipResponse(BaseModel):
    """Response payload for ``DELETE /api/clips/{clip_id}``."""

    deleted: bool
    clip_id: str


class PreviewFrameRequest(RenderSettingsModel):
    """Request body for ``POST /api/preview-frame``."""

    clip_id: str = Field(min_length=1)
    timestamp: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    variant: Literal["styled", "original"] = "styled"


class PreviewClipRequest(RenderSettingsModel):
    """Request body for ``POST /api/preview-clip``."""

    clip_id: str = Field(min_length=1)
    start: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    duration: float = Field(default=4.0, gt=0.0, allow_inf_nan=False)


class PreviewClipResponse(BaseModel):
    """Response payload for ``POST /api/preview-clip``."""

    preview_id: str
    clip_id: str
    preview_url: str
    start: float
    duration: float
    output_dimensions: tuple[int, int]
    media_info: MediaInfoResponse
    cli_command: str
    ffmpeg_command: str


class CommandRequest(RenderSettingsModel):
    """Request body for ``POST /api/command``."""

    clip_id: str = Field(min_length=1)
    preview: bool = False
    preview_start: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    preview_seconds: float | None = Field(default=None, gt=0.0, allow_inf_nan=False)


class CommandResponse(BaseModel):
    """Response payload for ``POST /api/command``."""

    clip_id: str
    output_filename: str
    output_dimensions: tuple[int, int]
    cli_command: str
    ffmpeg_command: str


class RenderRequest(RenderSettingsModel):
    """Request body for ``POST /api/render``."""

    clip_id: str = Field(min_length=1)


class JobResponse(BaseModel):
    """Response payload for async render job creation and status polling."""

    job_id: str
    clip_id: str
    status: JobStatus
    output_filename: str
    download_url: str | None = None
    error: str | None = None
    cli_command: str
    ffmpeg_command: str

    @classmethod
    def from_job(cls, job: RenderJob) -> JobResponse:
        download_url = (
            f"/api/jobs/{job.job_id}/download" if job.status is JobStatus.COMPLETED else None
        )
        return cls(
            job_id=job.job_id,
            clip_id=job.clip_id,
            status=job.status,
            output_filename=job.output_filename,
            download_url=download_url,
            error=job.error,
            cli_command=job.cli_command,
            ffmpeg_command=job.ffmpeg_command,
        )
