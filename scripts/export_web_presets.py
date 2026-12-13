"""Export film stock presets from super8.models to web/src/presets.json."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any

from super8 import filtergraph
from super8.models import (
    RESOLUTION_DIMENSIONS,
    STOCK_PRESETS,
    AspectMode,
    AudioMode,
    FilmStock,
    MediaInfo,
    RenderOptions,
    SpliceFlashMode,
    StockPreset,
    resolution_for_dimensions,
)

PRESETS_PATH = Path(__file__).resolve().parent.parent / "web" / "src" / "presets.json"
DEFAULT_STOCK = FilmStock.KODACHROME


def _jsonable(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    return value


def _halation_lut(preset: StockPreset) -> list[list[float]]:
    """Return the effective per-channel [threshold, gain] pairs of the CLI's halation lutrgb."""
    text = filtergraph._build_halation_lut(preset)
    return [[float(t), float(g)] for t, g in re.findall(r"\(val-(\d+)\)\*([\d.]+)", text)]


def _mono_mixer(preset: StockPreset) -> list[float]:
    """Return the effective 3x3 channel mixer (row-major) of the CLI's monochrome grade."""
    text = filtergraph._build_rgb_grade_filter(preset).split("=", 1)[1]
    values = [float(value) for value in text.split(":")]
    return [values[row * 4 + col] for row in range(3) for col in range(3)]


def _audio_bitrate(mode: AudioMode) -> int:
    """Return the AAC bitrate (bits/s) the CLI hands FFmpeg for `mode` on a clip with audio."""
    info = MediaInfo(640, 480, 30.0, 2.0, True, "h264", "aac")
    command = filtergraph.build_ffmpeg_command("in.mp4", "out.mp4", RenderOptions(audio=mode), info)
    return int(command[command.index("-b:a") + 1].removesuffix("k")) * 1000


def _audio_chain() -> dict[str, Any]:
    """Return the vintage audio chain numbers parsed from the CLI's filter strings."""
    voice, hiss, _mix = filtergraph._build_vintage_audio_chains()

    def match(pattern: str, text: str) -> tuple[str, ...]:
        found = re.search(pattern, text)
        assert found is not None, pattern
        return found.groups()

    (sample_rate,) = match(r"sample_rates=(\d+)", voice)
    voice_hp, voice_lp = match(r"highpass=f=(\d+),lowpass=f=(\d+)", voice)
    attacks, decays, points, gain = match(
        r"compand=attacks=([\d.]+):decays=([\d.]+):points=([^:]+):gain=([\d.]+)", voice
    )
    color, amplitude = match(r"anoisesrc=color=(\w+):amplitude=([\d.]+)", hiss)
    hiss_hp, hiss_lp = match(r"highpass=f=(\d+),lowpass=f=(\d+)", hiss)
    return {
        "sample_rate": int(sample_rate),
        "highpass_hz": float(voice_hp),
        "lowpass_hz": float(voice_lp),
        "compand": {
            "attack": float(attacks),
            "decay": float(decays),
            "points": [[float(v) for v in pair.split("/")] for pair in points.split("|")],
            "gain_db": float(gain),
        },
        "hiss": {
            "color": color,
            "amplitude": float(amplitude),
            "highpass_hz": float(hiss_hp),
            "lowpass_hz": float(hiss_lp),
        },
        "vintage_bitrate": _audio_bitrate(AudioMode.VINTAGE),
        "keep_bitrate": _audio_bitrate(AudioMode.KEEP),
    }


def _flicker() -> dict[str, float]:
    """Return the flicker amplitudes (per unit of strength) and frequencies the CLI prints."""
    text = filtergraph._build_flicker_filter(1.0)
    assert text is not None
    found = re.search(
        r"brightness=([\d.]+)\*sin\(2\*PI\*t\*([\d.]+)\)\+([\d.]+)\*sin\(2\*PI\*t\*([\d.]+)\)", text
    )
    assert found is not None, text
    amp1, freq1, amp2, freq2 = (float(value) for value in found.groups())
    return {"amplitude1": amp1, "frequency1": freq1, "amplitude2": amp2, "frequency2": freq2}


def _weave() -> dict[str, dict[str, float]]:
    """Return the weave crop's carrier and modulation frequencies and depths the CLI prints."""
    filters = filtergraph._build_framing_filters(
        RenderOptions(), STOCK_PRESETS[DEFAULT_STOCK], 640, 480, scale=1.0
    )
    crop = next(f for f in filters if f.startswith("crop=") and "x=" in f)
    axes = {}
    for axis, trig in (("x", "sin"), ("y", "cos")):
        found = re.search(
            rf"{axis}=[\d.]+\+[\d.]+\*{trig}\(2\*PI\*t\*([\d.]+)\+([\d.]+)\*sin\(2\*PI\*t\*([\d.]+)\)\)",
            crop,
        )
        assert found is not None, crop
        frequency, depth, modulation = (float(value) for value in found.groups())
        axes[axis] = {"frequency": frequency, "depth": depth, "modulation_frequency": modulation}
    return axes


def build_engine() -> dict[str, Any]:
    """Return the non-stock constants the look depends on, read from the CLI's own modules."""
    defaults = RenderOptions()
    default_resolution = resolution_for_dimensions(defaults.width, defaults.height)
    assert default_resolution is not None
    return {
        "resolutions": {res.value: list(dims) for res, dims in RESOLUTION_DIMENSIONS.items()},
        "aspect_modes": [mode.value for mode in AspectMode],
        "splice_flash_modes": [mode.value for mode in SpliceFlashMode],
        "defaults": {
            "resolution": default_resolution.value,
            "aspect": defaults.aspect.value,
            "fps": defaults.fps,
            "grain": defaults.grain,
            "border": defaults.border,
            "wear": defaults.wear,
            "splice_flash": defaults.splice_flash.value,
            "preview_start": defaults.preview_start,
            "preview_seconds": defaults.preview_seconds,
            "audio": defaults.audio.value,
        },
        "audio_modes": [mode.value for mode in AudioMode],
        "audio": _audio_chain(),
        # The bounds RenderOptions.__post_init__ enforces; tests/test_web_presets.py checks them.
        "ranges": {"grain": [0.0, 2.0], "wear": [0.0, 1.0]},
        # What the CLI actually hands FFmpeg for each stock, so the web never re-derives defaults.
        "halation_luts": {p.stock.value: _halation_lut(p) for p in STOCK_PRESETS.values()},
        "mono_mixers": {
            p.stock.value: _mono_mixer(p) for p in STOCK_PRESETS.values() if p.monochrome
        },
        "reference_short_edge": filtergraph._REFERENCE_SHORT_EDGE,
        "sprocket_aspect_ratio": filtergraph._SPROCKET_ASPECT_RATIO,
        "scratch_tracks": _jsonable(filtergraph._SCRATCH_TRACKS),
        "dust_specs": _jsonable(filtergraph._DUST_SPECS),
        "flicker": _flicker(),
        "weave": _weave(),
        "splice_flash": {
            "duration": filtergraph._SPLICE_FLASH_DURATION,
            "color_bands": _jsonable(filtergraph._SPLICE_FLASH_COLOR_BANDS),
            "mono_bands": _jsonable(filtergraph._SPLICE_FLASH_MONO_BANDS),
        },
    }


def build_presets() -> dict[str, Any]:
    """Return every stock preset and the engine constants as JSON-serializable data."""
    stocks = [
        {field.name: _jsonable(getattr(preset, field.name)) for field in fields(preset)}
        for preset in STOCK_PRESETS.values()
    ]
    return {"defaultStock": DEFAULT_STOCK.value, "stocks": stocks, "engine": build_engine()}


def render_json() -> str:
    """Return the canonical text of presets.json."""
    return json.dumps(build_presets(), indent=2) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 when presets.json is stale")
    args = parser.parse_args(argv)

    expected = render_json()
    if args.check:
        if not PRESETS_PATH.exists() or PRESETS_PATH.read_text() != expected:
            print(f"{PRESETS_PATH} is stale; run scripts/export_web_presets.py", file=sys.stderr)
            return 1
        return 0
    PRESETS_PATH.write_text(expected)
    return 0


if __name__ == "__main__":
    sys.exit(main())
