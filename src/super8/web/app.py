"""FastAPI application factory and local REST API routes for Super 8 Web UI."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Request, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from super8 import __version__
from super8.batch import SUPPORTED_EXTENSIONS
from super8.errors import (
    FFmpegExecutionError,
    FFmpegNotFoundError,
    InvalidOptionError,
    MediaProbeError,
    Super8Error,
)
from super8.ffmpeg import probe_media
from super8.filtergraph import resolve_output_dimensions
from super8.models import (
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmStock,
    Resolution,
    SpliceFlashMode,
    presets_by_decade,
)
from super8.pipeline import render_preview_frame, render_video
from super8.web.jobs import (
    JobStatus,
    RenderJobManager,
    default_output_filename,
    format_cli_command,
    format_ffmpeg_dry_run_command,
)
from super8.web.schemas import (
    CommandRequest,
    CommandResponse,
    DeleteClipResponse,
    JobResponse,
    MediaInfoResponse,
    PresetsResponse,
    PreviewClipRequest,
    PreviewClipResponse,
    PreviewFrameRequest,
    ProbeResponse,
    RenderRequest,
    RenderSettingsModel,
    StockPresetInfo,
)
from super8.web.workspace import (
    DEFAULT_MAX_UPLOAD_BYTES,
    DEFAULT_TTL_SECONDS,
    WorkspaceManager,
    WorkspaceNotFoundError,
    WorkspaceValidationError,
)

MIN_PREVIEW_CLIP_SECONDS = 0.5
MAX_PREVIEW_CLIP_SECONDS = 15.0
DEFAULT_PREVIEW_CLIP_SECONDS = 4.0
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _error_response(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"detail": detail, "code": code})


def create_app(
    *,
    workspace_dir: Path | None = None,
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    ttl_seconds: float = DEFAULT_TTL_SECONDS,
) -> FastAPI:
    """Create a configured local FastAPI application for the Super 8 studio."""
    workspace = WorkspaceManager(
        root_dir=workspace_dir,
        max_upload_bytes=max_upload_bytes,
        ttl_seconds=ttl_seconds,
    )
    job_manager = RenderJobManager(workspace)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            job_manager.shutdown(wait=True)
            workspace.cleanup()

    app = FastAPI(
        title="Super 8 Studio",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.workspace = workspace
    app.state.job_manager = job_manager
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(WorkspaceValidationError)
    async def _handle_workspace_validation(
        _request: Request, exc: WorkspaceValidationError
    ) -> JSONResponse:
        return _error_response(status.HTTP_400_BAD_REQUEST, "validation_error", str(exc))

    @app.exception_handler(WorkspaceNotFoundError)
    async def _handle_workspace_not_found(
        _request: Request, exc: WorkspaceNotFoundError
    ) -> JSONResponse:
        return _error_response(status.HTTP_404_NOT_FOUND, "not_found", str(exc))

    @app.exception_handler(InvalidOptionError)
    async def _handle_invalid_option(_request: Request, exc: InvalidOptionError) -> JSONResponse:
        return _error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_option", str(exc))

    @app.exception_handler(MediaProbeError)
    async def _handle_media_probe(_request: Request, exc: MediaProbeError) -> JSONResponse:
        return _error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, "media_probe_error", str(exc))

    @app.exception_handler(FFmpegNotFoundError)
    async def _handle_ffmpeg_not_found(_request: Request, exc: FFmpegNotFoundError) -> JSONResponse:
        return _error_response(status.HTTP_503_SERVICE_UNAVAILABLE, "ffmpeg_not_found", str(exc))

    @app.exception_handler(FFmpegExecutionError)
    async def _handle_ffmpeg_execution(
        _request: Request, exc: FFmpegExecutionError
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "ffmpeg_execution_error", str(exc)
        )

    @app.exception_handler(Super8Error)
    async def _handle_super8_error(_request: Request, exc: Super8Error) -> JSONResponse:
        return _error_response(status.HTTP_500_INTERNAL_SERVER_ERROR, "super8_error", str(exc))

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(path=STATIC_DIR / "index.html", media_type="text/html")

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"name": "super8", "version": __version__, "status": "ok"}

    @app.get("/api/presets", response_model=PresetsResponse)
    async def get_presets() -> PresetsResponse:
        return PresetsResponse(
            presets=[StockPresetInfo.from_preset(preset) for preset in STOCK_PRESETS.values()],
            defaults=RenderSettingsModel(),
            options={
                "stocks": [member.value for member in FilmStock],
                "decades": [decade.value for decade in presets_by_decade()],
                "resolutions": [member.value for member in Resolution],
                "audio_modes": [member.value for member in AudioMode],
                "aspect_modes": [member.value for member in AspectMode],
                "splice_flash_modes": [member.value for member in SpliceFlashMode],
                "fps_presets": [18, 24],
                "fps_range": {"min": 1, "max": 120},
                "grain_range": {"min": 0.0, "max": 2.0, "step": 0.05},
                "wear_range": {"min": 0.0, "max": 1.0, "step": 0.05},
                "crf_range": {"min": 0, "max": 51},
                "preview_seconds_range": {
                    "min": MIN_PREVIEW_CLIP_SECONDS,
                    "max": MAX_PREVIEW_CLIP_SECONDS,
                    "default": DEFAULT_PREVIEW_CLIP_SECONDS,
                },
                "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
            },
        )

    @app.post("/api/probe", response_model=ProbeResponse)
    async def probe_uploaded_clip(file: Annotated[UploadFile, File(...)]) -> ProbeResponse:
        try:
            record = await workspace.store_upload(
                file.filename,
                file,
                protected_clip_ids=job_manager.active_clip_ids(),
            )
        finally:
            await file.close()

        return ProbeResponse(
            clip_id=record.clip_id,
            filename=record.filename,
            size_bytes=record.size_bytes,
            media_info=MediaInfoResponse.from_media_info(record.media_info),
        )

    @app.delete("/api/clips/{clip_id}", response_model=DeleteClipResponse)
    async def delete_clip(clip_id: str) -> DeleteClipResponse:
        workspace.delete_clip(clip_id)
        return DeleteClipResponse(deleted=True, clip_id=clip_id)

    @app.post("/api/preview-frame")
    async def preview_frame(request: PreviewFrameRequest) -> Response:
        clip = workspace.get_clip(request.clip_id)
        options = request.to_render_options(overwrite=True)
        frame_path = workspace.allocate_preview_frame_path()
        try:
            result = await asyncio.to_thread(
                render_preview_frame,
                clip.source_path,
                frame_path,
                options,
                timestamp=request.timestamp,
                styled=(request.variant == "styled"),
                media_info=clip.media_info,
            )
            jpeg_bytes = frame_path.read_bytes()
        finally:
            frame_path.unlink(missing_ok=True)

        return Response(
            content=jpeg_bytes,
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-store",
                "X-Preview-Timestamp": f"{result.timestamp:g}",
            },
        )

    @app.post("/api/preview-clip", response_model=PreviewClipResponse)
    async def preview_clip(request: PreviewClipRequest) -> PreviewClipResponse:
        clip = workspace.get_clip(request.clip_id)
        clamped_duration = max(
            MIN_PREVIEW_CLIP_SECONDS, min(MAX_PREVIEW_CLIP_SECONDS, request.duration)
        )
        clip_duration = clip.media_info.duration
        max_start = max(0.0, clip_duration - 0.25) if clip_duration > 0 else 0.0
        clamped_start = min(request.start, max_start)

        render_options = request.to_render_options(
            preview_seconds=clamped_duration,
            preview_start=clamped_start,
            overwrite=True,
        )
        preview_id, preview_path = workspace.allocate_preview_clip_path(clip.clip_id)
        try:
            await asyncio.to_thread(
                render_video,
                clip.source_path,
                preview_path,
                render_options,
                media_info=clip.media_info,
            )
            preview_info = await asyncio.to_thread(probe_media, preview_path)
        except BaseException:
            preview_path.unlink(missing_ok=True)
            raise

        workspace.register_preview_clip(preview_id, clip.clip_id, preview_path)
        display_options = request.to_render_options(
            preview_seconds=clamped_duration,
            preview_start=clamped_start,
            overwrite=False,
        )
        dimensions = resolve_output_dimensions(display_options, clip.media_info)
        return PreviewClipResponse(
            preview_id=preview_id,
            clip_id=clip.clip_id,
            preview_url=f"/api/previews/{preview_id}",
            start=clamped_start,
            duration=clamped_duration,
            output_dimensions=dimensions,
            media_info=MediaInfoResponse.from_media_info(preview_info),
            cli_command=format_cli_command(clip.filename, display_options, preview=True),
            ffmpeg_command=format_ffmpeg_dry_run_command(
                clip.filename, display_options, clip.media_info, preview=True
            ),
        )

    @app.get("/api/previews/{preview_id}")
    async def get_preview_clip(preview_id: str) -> FileResponse:
        record = workspace.get_preview_clip(preview_id)
        return FileResponse(
            path=record.path,
            media_type="video/mp4",
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/api/command", response_model=CommandResponse)
    async def build_command(request: CommandRequest) -> CommandResponse:
        clip = workspace.get_clip(request.clip_id)
        preview_enabled = request.preview or request.preview_seconds is not None
        preview_seconds = (
            request.preview_seconds
            if request.preview_seconds is not None
            else (DEFAULT_PREVIEW_CLIP_SECONDS if request.preview else None)
        )
        preview_start = request.preview_start if preview_enabled else 0.0
        options = request.to_render_options(
            preview_seconds=preview_seconds,
            preview_start=preview_start,
            overwrite=False,
        )
        output_filename = default_output_filename(clip.filename, preview=preview_enabled)
        dimensions = resolve_output_dimensions(options, clip.media_info)
        return CommandResponse(
            clip_id=clip.clip_id,
            output_filename=output_filename,
            output_dimensions=dimensions,
            cli_command=format_cli_command(clip.filename, options, preview=preview_enabled),
            ffmpeg_command=format_ffmpeg_dry_run_command(
                clip.filename, options, clip.media_info, preview=preview_enabled
            ),
        )

    @app.post("/api/render", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
    async def start_render(request: RenderRequest) -> JobResponse:
        clip = workspace.get_clip(request.clip_id)
        options = request.to_render_options(overwrite=True)
        job = job_manager.submit(clip, options)
        return JobResponse.from_job(job)

    @app.get("/api/jobs/{job_id}", response_model=JobResponse)
    async def get_job_status(job_id: str) -> JobResponse:
        job = job_manager.get_job(job_id)
        return JobResponse.from_job(job)

    @app.get("/api/jobs/{job_id}/download", response_model=None)
    async def download_job_output(job_id: str) -> FileResponse | JSONResponse:
        job = job_manager.get_job(job_id)
        if job.status is JobStatus.FAILED:
            return _error_response(
                status.HTTP_409_CONFLICT,
                "job_failed",
                job.error or "Render job failed.",
            )
        if job.status is not JobStatus.COMPLETED:
            return _error_response(
                status.HTTP_409_CONFLICT,
                "job_not_ready",
                f"Render job is not completed yet (status: {job.status.value}).",
            )
        if not job.output_path.is_file():
            raise WorkspaceNotFoundError(f"Rendered output file is missing for job: {job.job_id}")
        return FileResponse(
            path=job.output_path,
            media_type="video/mp4",
            filename=job.output_filename,
        )

    return app
