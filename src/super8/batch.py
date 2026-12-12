"""Batch input discovery and output target resolution for Super 8 renders."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from super8.errors import InvalidOptionError

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"})


@dataclass(frozen=True, slots=True)
class RenderTarget:
    """Pair of resolved input and output paths for a single render job."""

    input_path: Path
    output_path: Path


def _default_output_name(input_path: Path, *, preview: bool) -> str:
    suffix = "_super8_preview.mp4" if preview else "_super8.mp4"
    return f"{input_path.stem}{suffix}"


def discover_inputs(raw_inputs: Sequence[Path | str]) -> tuple[list[Path], bool]:
    """Resolve file and directory arguments into a deduplicated list of video paths.

    Returns ``(inputs, is_batch)`` where ``is_batch`` is True when multiple paths
    were supplied or any argument is a directory.
    """
    if not raw_inputs:
        raise InvalidOptionError("Provide at least one input video file or directory.")

    discovered: list[Path] = []
    seen: set[Path] = set()
    is_batch = len(raw_inputs) > 1

    for raw in raw_inputs:
        path = Path(raw)
        if not path.exists():
            raise InvalidOptionError(f"Input path does not exist: {path}")

        if path.is_dir():
            is_batch = True
            entries = sorted(path.iterdir(), key=lambda entry: entry.name)
            matches = [
                entry
                for entry in entries
                if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS
            ]
            if not matches:
                supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
                raise InvalidOptionError(
                    f"No supported video files found in directory '{path}' "
                    f"(supported extensions: {supported})."
                )
            for match in matches:
                resolved = match.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    discovered.append(match)
        elif path.is_file():
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                discovered.append(path)
        else:
            raise InvalidOptionError(f"Input path is not a regular file or directory: {path}")

    return discovered, is_batch


def resolve_targets(
    inputs: Sequence[Path],
    output: Path | str | None,
    *,
    is_batch: bool,
    preview: bool = False,
) -> list[RenderTarget]:
    """Map discovered input files to validated output MP4 target paths."""
    if not inputs:
        raise InvalidOptionError("No input files to process.")

    out_path = Path(output) if output is not None else None
    if is_batch and out_path is not None and out_path.exists() and not out_path.is_dir():
        raise InvalidOptionError(
            f"In batch mode, --output must be a directory, not an existing file: {out_path}"
        )

    targets: list[RenderTarget] = []
    seen_outputs: dict[Path, Path] = {}

    for input_path in inputs:
        default_name = _default_output_name(input_path, preview=preview)
        if out_path is None:
            target_output = input_path.with_name(default_name)
        elif is_batch or (out_path.exists() and out_path.is_dir()):
            target_output = out_path / default_name
        else:
            target_output = out_path

        resolved_input = input_path.resolve()
        resolved_output = target_output.resolve()
        if resolved_output == resolved_input:
            raise InvalidOptionError(
                f"Output path cannot be the same as input file: {target_output}"
            )
        if resolved_output in seen_outputs:
            first_input = seen_outputs[resolved_output]
            raise InvalidOptionError(
                f"Output filename collision: '{first_input}' and '{input_path}' "
                f"both resolve to '{target_output}'."
            )
        seen_outputs[resolved_output] = input_path
        targets.append(RenderTarget(input_path=input_path, output_path=target_output))

    return targets
