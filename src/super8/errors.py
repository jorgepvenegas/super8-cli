"""Typed exception hierarchy for super8."""

from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import Path


class Super8Error(Exception):
    """Base exception for all super8 errors."""


class InvalidOptionError(Super8Error):
    """Raised when render options or preset arguments are invalid."""


class FFmpegNotFoundError(Super8Error):
    """Raised when a required FFmpeg binary is not available on PATH."""

    def __init__(self, binary: str) -> None:
        self.binary = binary
        super().__init__(
            f"Required binary '{binary}' was not found on PATH. "
            "Install FFmpeg (e.g. `brew install ffmpeg` on macOS or via your package manager) "
            "and ensure both `ffmpeg` and `ffprobe` are on PATH."
        )


class MediaProbeError(Super8Error):
    """Raised when ffprobe fails or returns unreadable media metadata."""


class OutputExistsError(Super8Error):
    """Raised when an output path already exists and overwrite is disabled."""

    def __init__(self, output_path: Path | str) -> None:
        self.output_path = Path(output_path)
        super().__init__(
            f"Output file already exists: {self.output_path}. Pass --overwrite to replace it."
        )


class FFmpegExecutionError(Super8Error):
    """Raised when an ffmpeg invocation exits with a non-zero status."""

    def __init__(self, command: Sequence[str], returncode: int, stderr: str) -> None:
        self.command = list(command)
        self.returncode = returncode
        self.stderr = stderr
        detail = stderr.strip()
        summary = f"ffmpeg failed with exit code {returncode}: {shlex.join(self.command)}"
        if detail:
            summary = f"{summary}\n{detail}"
        super().__init__(summary)
