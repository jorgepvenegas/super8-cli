"""Command-line interface for converting digital videos to Super 8 film style."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from super8 import __version__
from super8.batch import discover_inputs, resolve_targets
from super8.errors import OutputExistsError, Super8Error
from super8.ffmpeg import find_binary, format_command
from super8.models import (
    AspectMode,
    AudioMode,
    FilmStock,
    RenderOptions,
    Resolution,
    SpliceFlashMode,
    dimensions_for_resolution,
    presets_by_decade,
)
from super8.pipeline import render_video

DEFAULT_PREVIEW_SECONDS = 5.0


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``super8`` CLI."""
    parser = argparse.ArgumentParser(
        prog="super8",
        description=(
            "Convert digital video files or folders into authentic Super 8 film-style MP4 videos "
            "using FFmpeg."
        ),
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        help="Input video file(s) or directory(ies) to process.",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help=(
            "Output MP4 file path for a single input, or output directory for batch mode. "
            "Defaults to <stem>_super8.mp4 (or <stem>_super8_preview.mp4 with --preview) "
            "alongside each source file."
        ),
    )
    parser.add_argument(
        "-p",
        "--preset",
        choices=[stock.value for stock in FilmStock],
        default=FilmStock.KODACHROME.value,
        metavar="PRESET",
        help=(
            "Film stock preset (default: %(default)s; "
            "run --list-presets to see all stocks by decade)."
        ),
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=18,
        help=(
            "Output frame rate in frames per second "
            "(default: %(default)s; classic Super 8: 18 or 24)."
        ),
    )
    parser.add_argument(
        "--grain",
        type=float,
        default=1.0,
        help="Film grain intensity multiplier from 0.0 to 2.0 (default: %(default)s).",
    )
    parser.add_argument(
        "--wear",
        type=float,
        default=0.0,
        help=(
            "Procedural film wear (sparse dust specks and vertical scratches) intensity "
            "from 0.0 to 1.0 (default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--splice-flash",
        choices=[mode.value for mode in SpliceFlashMode],
        default=SpliceFlashMode.NONE.value,
        help=(
            "Optional overexposure light-leak flash at clip boundaries: "
            "none, start, end, or both (default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--border",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Include rounded Super 8 film gate and left sprocket border (default: enabled).",
    )
    parser.add_argument(
        "--audio",
        choices=[mode.value for mode in AudioMode],
        default=AudioMode.VINTAGE.value,
        help="Audio treatment mode: vintage, silent, or keep (default: %(default)s).",
    )
    parser.add_argument(
        "--resolution",
        choices=[res.value for res in Resolution],
        default=Resolution.R720P.value,
        help=(
            "Output resolution preset: 480p (640x480), 720p (960x720), or 1080p (1440x1080) "
            "for 4:3, or short-edge cap with --aspect original (default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--aspect",
        choices=[mode.value for mode in AspectMode],
        default=AspectMode.CROP.value,
        help=(
            "Output aspect ratio handling: crop (4:3 center crop), pillarbox (4:3 with bars), "
            "or original (preserve source aspect ratio with short edge capped by --resolution; "
            "default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--crf",
        type=int,
        default=18,
        help=(
            "H.264 Constant Rate Factor from 0 to 51; "
            "lower is higher quality (default: %(default)s)."
        ),
    )
    parser.add_argument(
        "--preview",
        action="store_true",
        help=(
            f"Render a short preview clip ({DEFAULT_PREVIEW_SECONDS:g}s by default) "
            "with '_super8_preview.mp4' default naming."
        ),
    )
    parser.add_argument(
        "--preview-seconds",
        type=float,
        default=None,
        metavar="SECONDS",
        help="Custom preview duration in seconds (implies --preview).",
    )
    parser.add_argument(
        "--preview-start",
        type=float,
        default=0.0,
        metavar="SECONDS",
        help="Start timestamp in seconds for preview rendering (default: %(default)s).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the generated FFmpeg command(s) without executing FFmpeg.",
    )
    parser.add_argument(
        "-y",
        "--overwrite",
        action="store_true",
        help="Overwrite existing output file(s).",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="List available film stock presets and exit.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _print_presets() -> None:
    print("Available Super 8 film stock presets (grouped by decade):")
    slug_width = max(len(stock.value) for stock in FilmStock)
    for decade, presets in presets_by_decade().items():
        print(f"\n{decade.value}")
        for preset in presets:
            default_tag = " [default]" if preset.stock is FilmStock.KODACHROME else ""
            print(
                f"  {preset.stock.value:<{slug_width}} ({preset.name}){default_tag} "
                f"- {preset.description}"
            )


def _build_options(args: argparse.Namespace) -> tuple[RenderOptions, bool]:
    preview_enabled = bool(args.preview or args.preview_seconds is not None)
    preview_seconds: float | None
    if args.preview_seconds is not None:
        preview_seconds = args.preview_seconds
    elif args.preview:
        preview_seconds = DEFAULT_PREVIEW_SECONDS
    else:
        preview_seconds = None

    width, height = dimensions_for_resolution(args.resolution)
    options = RenderOptions(
        stock=FilmStock(args.preset),
        fps=args.fps,
        grain=args.grain,
        wear=args.wear,
        splice_flash=SpliceFlashMode(args.splice_flash),
        border=bool(args.border),
        audio=AudioMode(args.audio),
        aspect=AspectMode(args.aspect),
        width=width,
        height=height,
        crf=args.crf,
        preview_seconds=preview_seconds,
        preview_start=args.preview_start,
        overwrite=bool(args.overwrite),
    )
    return options, preview_enabled


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``super8`` CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.list_presets:
        _print_presets()
        return 0

    try:
        options, preview_enabled = _build_options(args)
        inputs, is_batch = discover_inputs(args.inputs)
        targets = resolve_targets(inputs, args.output, is_batch=is_batch, preview=preview_enabled)

        if not args.dry_run:
            find_binary("ffprobe")
            find_binary("ffmpeg")
            if not options.overwrite:
                for target in targets:
                    if target.output_path.exists():
                        raise OutputExistsError(target.output_path)

        total = len(targets)
        for index, target in enumerate(targets, start=1):
            result = render_video(
                target.input_path,
                target.output_path,
                options,
                dry_run=bool(args.dry_run),
            )
            if result.dry_run:
                print(format_command(result.command))
            elif total > 1:
                print(
                    f"[{index}/{total}] Rendered {target.input_path.name} -> {target.output_path}"
                )
            else:
                print(
                    f"Rendered {target.output_path} "
                    f"({options.stock.value}, {options.fps} fps, {options.audio.value} audio)"
                )

        if not args.dry_run and total > 1:
            print(f"Completed {total} Super 8 renders.")
        return 0
    except Super8Error as exc:
        print(f"super8: error: {exc}", file=sys.stderr)
        return 1
