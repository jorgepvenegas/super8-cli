"""Pure, deterministic FFmpeg filtergraph and command builders for Super 8 emulation."""

from __future__ import annotations

import math
from pathlib import Path

from super8.errors import InvalidOptionError
from super8.models import (
    AspectMode,
    AudioMode,
    MediaInfo,
    RenderOptions,
    SpliceFlashMode,
    StockPreset,
    get_preset,
)

_VIDEO_OUT_LABEL = "[vout]"
_AUDIO_OUT_LABEL = "[aout]"
_REFERENCE_SHORT_EDGE = 720.0
_SPROCKET_ASPECT_RATIO = 1.14 / 0.91  # Physical Super 8 perforation: 1.14mm H x 0.91mm W.
_SPLICE_FLASH_DURATION = 0.28

# Deterministic vertical scratch tracks:
# (x_frac, drift_steps_px, period_s, phase_s, tone, base_alpha, min_wear)
_SCRATCH_TRACKS: tuple[tuple[float, tuple[int, ...], float, float, str, float, float], ...] = (
    (0.31, (-2, 0, 2), 1.37, 0.05, "white", 0.36, 0.0),
    (0.73, (2, 0, -2), 2.11, 0.42, "black", 0.40, 0.35),
    (0.52, (-1, 1, 3), 1.79, 0.88, "white", 0.32, 0.70),
)

# Deterministic sparse dust specks and tiny hair slivers inside the aperture:
# (x_frac, y_frac, w_px, h_px, period_s, phase_s, tone, base_alpha)
_DUST_SPECS: tuple[tuple[float, float, int, int, float, float, str, float], ...] = (
    (0.24, 0.22, 3, 3, 1.13, 0.00, "white", 0.68),
    (0.68, 0.34, 2, 2, 0.89, 0.16, "black", 0.64),
    (0.46, 0.71, 5, 2, 1.49, 0.33, "white", 0.60),
    (0.81, 0.58, 3, 2, 1.27, 0.08, "black", 0.62),
    (0.35, 0.48, 2, 5, 1.73, 0.52, "white", 0.58),
    (0.61, 0.19, 4, 3, 0.97, 0.24, "black", 0.60),
    (0.28, 0.81, 3, 3, 1.61, 0.71, "white", 0.64),
    (0.76, 0.76, 6, 1, 2.03, 0.44, "black", 0.58),
    (0.54, 0.41, 2, 3, 1.31, 0.91, "white", 0.62),
    (0.87, 0.27, 3, 2, 1.87, 1.12, "black", 0.56),
    (0.41, 0.14, 1, 6, 2.29, 0.63, "white", 0.58),
    (0.64, 0.86, 4, 2, 1.57, 1.05, "black", 0.60),
)

_SPLICE_FLASH_COLOR_BANDS: tuple[tuple[str, float], ...] = (
    ("0xFFF4DC", 0.62),
    ("0xFFD998", 0.38),
    ("0xFFC06E", 0.18),
)
_SPLICE_FLASH_MONO_BANDS: tuple[tuple[str, float], ...] = (
    ("0xFFFFFF", 0.62),
    ("0xFFFFFF", 0.38),
    ("0xFFFFFF", 0.18),
)


def _round_even(value: float) -> int:
    return max(2, round(value / 2.0) * 2)


def _spatial_scale(width: int, height: int) -> float:
    """Return spatial filter scale relative to the 720p short-edge baseline."""
    return min(width, height) / _REFERENCE_SHORT_EDGE


def _build_unsharp_filter(scale: float, softness: float = 1.0) -> str:
    """Build resolution-scaled vintage optical softening filter with odd kernel in [3, 13]."""
    matrix = max(3, min(13, 2 * round(2.0 * scale) + 1))
    clamped = max(0.0, softness)
    luma = max(-1.5, -0.35 * clamped)
    chroma = max(-1.5, -0.20 * clamped)
    if luma == 0.0:
        luma = 0.0
    if chroma == 0.0:
        chroma = 0.0
    return f"unsharp={matrix}:{matrix}:{luma:.2f}:{matrix}:{matrix}:{chroma:.2f}"


def resolve_output_dimensions(
    options: RenderOptions, media_info: MediaInfo | None
) -> tuple[int, int]:
    """Resolve output (width, height), capping short edge at options.height for original aspect."""
    if options.aspect is not AspectMode.ORIGINAL or media_info is None:
        return options.width, options.height

    src_w = media_info.width
    src_h = media_info.height
    short_edge = min(src_w, src_h)
    max_short = options.height
    if short_edge > max_short:
        scale = max_short / short_edge
        return _round_even(src_w * scale), _round_even(src_h * scale)
    return _round_even(src_w), _round_even(src_h)


def _build_aspect_filters(aspect: AspectMode, width: int, height: int) -> list[str]:
    if aspect is AspectMode.CROP:
        return [
            f"scale={width}:{height}:force_original_aspect_ratio=increase",
            f"crop={width}:{height}",
            "setsar=1",
        ]
    if aspect is AspectMode.PILLARBOX:
        return [
            f"scale={width}:{height}:force_original_aspect_ratio=decrease",
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black",
            "setsar=1",
        ]
    return [
        f"scale={width}:{height}",
        "setsar=1",
    ]


def _build_framing_filters(
    options: RenderOptions, preset: StockPreset, width: int, height: int, *, scale: float
) -> list[str]:
    weave_amp = max(0.0, preset.weave_amplitude * scale)
    weave_margin = math.ceil(weave_amp) if weave_amp > 0.0 else 0
    overscale_w = width + 2 * weave_margin
    overscale_h = height + 2 * weave_margin

    filters = _build_aspect_filters(options.aspect, overscale_w, overscale_h)
    filters.append(f"fps={options.fps}")

    if weave_margin > 0:
        x_expr = f"{weave_margin}+{weave_amp:.2f}*sin(2*PI*t*1.7+0.4*sin(2*PI*t*0.37))"
        y_expr = f"{weave_margin}+{weave_amp:.2f}*cos(2*PI*t*2.3+0.5*sin(2*PI*t*0.53))"
        filters.append(f"crop={width}:{height}:x={x_expr}:y={y_expr}")

    return filters


def _build_rgb_grade_filter(preset: StockPreset) -> str:
    if preset.monochrome:
        if preset.monochrome_tint is None:
            return "colorchannelmixer=.32:.56:.12:0:.32:.56:.12:0:.32:.56:.12"
        tr, tg, tb = preset.monochrome_tint
        return (
            f"colorchannelmixer="
            f"{0.32 * tr:.3f}:{0.56 * tr:.3f}:{0.12 * tr:.3f}:0:"
            f"{0.32 * tg:.3f}:{0.56 * tg:.3f}:{0.12 * tg:.3f}:0:"
            f"{0.32 * tb:.3f}:{0.56 * tb:.3f}:{0.12 * tb:.3f}"
        )

    rs, gs, bs = preset.shadows_rgb
    rm, gm, bm = preset.midtones_rgb
    rh, gh, bh = preset.highlights_rgb
    return (
        f"colorbalance="
        f"rs={rs:.3f}:gs={gs:.3f}:bs={bs:.3f}:"
        f"rm={rm:.3f}:gm={gm:.3f}:bm={bm:.3f}:"
        f"rh={rh:.3f}:gh={gh:.3f}:bh={bh:.3f}"
    )


def _build_halation_lut(preset: StockPreset) -> str:
    if preset.halation_lut is not None:
        (r_thresh, r_gain), (g_thresh, g_gain), (b_thresh, b_gain) = preset.halation_lut
        return (
            rf"lutrgb="
            rf"r=clip((val-{r_thresh})*{r_gain:.1f}\,0\,255):"
            rf"g=clip((val-{g_thresh})*{g_gain:.1f}\,0\,255):"
            rf"b=clip((val-{b_thresh})*{b_gain:.1f}\,0\,255)"
        )
    if preset.monochrome:
        expr = r"clip((val-190)*2.4\,0\,255)"
        return f"lutrgb=r={expr}:g={expr}:b={expr}"
    # Red scatters deepest through film emulsion, giving warm red-amber halation on color stocks.
    return (
        r"lutrgb="
        r"r=clip((val-170)*2.8\,0\,255):"
        r"g=clip((val-200)*1.6\,0\,255):"
        r"b=clip((val-230)*0.7\,0\,255)"
    )


def _build_flicker_filter(flicker_strength: float) -> str | None:
    if flicker_strength <= 0.0:
        return None
    amp1 = 0.012 * flicker_strength
    amp2 = 0.008 * flicker_strength
    return f"eq=brightness={amp1:.3f}*sin(2*PI*t*6.3)+{amp2:.3f}*sin(2*PI*t*11.1):eval=frame"


def _build_grain_filter(options: RenderOptions, preset: StockPreset) -> str | None:
    if options.grain == 0.0:
        return None
    luma_strength = min(100, round(preset.grain_strength * options.grain))
    if luma_strength <= 0:
        return None
    if preset.monochrome:
        return f"noise=c0s={luma_strength}:c0f=t+u:c1s=0:c2s=0"
    chroma_strength = max(1, luma_strength // 3)
    return (
        f"noise=c0s={luma_strength}:c0f=t+u:"
        f"c1s={chroma_strength}:c1f=t+u:"
        f"c2s={chroma_strength}:c2f=t+u"
    )


def _time_expr(timestamp_offset: float) -> str:
    return "t" if timestamp_offset <= 0.0 else f"(t+{timestamp_offset:g})"


def _effective_clip_duration(
    options: RenderOptions, media_info: MediaInfo | None, *, full_clip: bool = False
) -> float | None:
    if full_clip:
        if media_info is not None and media_info.duration > 0.0:
            return media_info.duration
        return None

    if media_info is not None and media_info.duration > 0.0:
        remaining = max(0.0, media_info.duration - options.preview_start)
        effective = (
            min(remaining, options.preview_seconds)
            if options.preview_seconds is not None
            else remaining
        )
        return effective if effective > 0.0 else None

    if options.preview_seconds is not None and options.preview_seconds > 0.0:
        return options.preview_seconds
    return None


def _build_wear_filters(
    options: RenderOptions,
    width: int,
    height: int,
    *,
    scale: float,
    timestamp_offset: float = 0.0,
) -> list[str]:
    if options.wear == 0.0:
        return []

    t_expr = _time_expr(timestamp_offset)
    filters: list[str] = []

    # Staggered vertical hairline lanes simulate lateral scratch drift without per-frame geq.
    scratch_w = max(1, round(1.4 * scale))
    burst_dur = 0.14 + 0.16 * options.wear
    for x_frac, drift_steps, period, phase, tone, base_alpha, min_wear in _SCRATCH_TRACKS:
        if options.wear < min_wear:
            continue
        step_dur = burst_dur / len(drift_steps)
        alpha = min(0.55, base_alpha * (0.35 + 0.65 * options.wear))
        for idx, drift_px in enumerate(drift_steps):
            x = max(0, min(width - scratch_w, round(width * x_frac + drift_px * scale)))
            start = phase + idx * step_dur
            end = start + step_dur
            enable = rf"between(mod({t_expr}\,{period:.2f})\,{start:.3f}\,{end:.3f})"
            filters.append(
                f"drawbox=x={x}:y=0:w={scratch_w}:h=ih:color={tone}@{alpha:.2f}:t=fill:enable={enable}"
            )

    speck_count = max(3, min(len(_DUST_SPECS), round(2 + 10 * options.wear)))
    speck_dur = max(0.055, min(0.11, 1.5 / options.fps))
    for x_frac, y_frac, w_px, h_px, period, phase, tone, base_alpha in _DUST_SPECS[:speck_count]:
        box_w = max(1, round(w_px * scale))
        box_h = max(1, round(h_px * scale))
        x = max(0, min(width - box_w, round(width * x_frac)))
        y = max(0, min(height - box_h, round(height * y_frac)))
        alpha = min(0.80, base_alpha * (0.45 + 0.55 * options.wear))
        end = phase + speck_dur
        enable = rf"between(mod({t_expr}\,{period:.2f})\,{phase:.3f}\,{end:.3f})"
        filters.append(
            f"drawbox=x={x}:y={y}:w={box_w}:h={box_h}:color={tone}@{alpha:.2f}:t=fill:enable={enable}"
        )

    return filters


def _build_splice_flash_filters(
    options: RenderOptions,
    preset: StockPreset,
    *,
    clip_duration: float | None,
    timestamp_offset: float = 0.0,
) -> list[str]:
    if options.splice_flash is SpliceFlashMode.NONE:
        return []

    include_start = options.splice_flash in (SpliceFlashMode.START, SpliceFlashMode.BOTH)
    has_duration = clip_duration is not None and clip_duration > 0.0
    include_end = (
        options.splice_flash in (SpliceFlashMode.END, SpliceFlashMode.BOTH) and has_duration
    )
    if not include_start and not include_end:
        return []

    flash_dur = _SPLICE_FLASH_DURATION
    if has_duration and clip_duration is not None:
        flash_dur = min(_SPLICE_FLASH_DURATION, clip_duration * 0.5)
    if flash_dur <= 0.0:
        return []

    t_expr = _time_expr(timestamp_offset)
    brightness_terms: list[str] = []
    if include_start:
        brightness_terms.append(rf"clip(1-{t_expr}/{flash_dur:.3f}\,0\,1)")
    tail_start = 0.0
    if include_end and clip_duration is not None:
        tail_start = max(0.0, clip_duration - flash_dur)
        brightness_terms.append(rf"clip(({t_expr}-{tail_start:.3f})/{flash_dur:.3f}\,0\,1)")

    combined = "+".join(brightness_terms)
    brightness_expr = f"0.48*({combined})" if len(brightness_terms) > 1 else f"0.48*{combined}"
    # Apply overexposure lift before tinted drawbox bands so warm amber cast is not clipped white.
    filters = [f"eq=brightness={brightness_expr}:eval=frame"]

    bands = _SPLICE_FLASH_MONO_BANDS if preset.is_neutral_monochrome else _SPLICE_FLASH_COLOR_BANDS
    b1 = flash_dur * 0.35
    b2 = flash_dur * 0.70
    head_enables = (
        rf"gte({t_expr}\,0)*lt({t_expr}\,{b1:.3f})",
        rf"gte({t_expr}\,{b1:.3f})*lt({t_expr}\,{b2:.3f})",
        rf"gte({t_expr}\,{b2:.3f})*lt({t_expr}\,{flash_dur:.3f})",
    )

    t1 = tail_start + flash_dur * 0.30
    t2 = tail_start + flash_dur * 0.65
    tail_enables = (
        rf"gte({t_expr}\,{t2:.3f})",
        rf"gte({t_expr}\,{t1:.3f})*lt({t_expr}\,{t2:.3f})",
        rf"gte({t_expr}\,{tail_start:.3f})*lt({t_expr}\,{t1:.3f})",
    )

    for idx, (color, alpha) in enumerate(bands):
        enables: list[str] = []
        if include_start:
            enables.append(head_enables[idx])
        if include_end:
            enables.append(tail_enables[idx])
        enable_expr = "+".join(enables)
        filters.append(
            f"drawbox=x=0:y=0:w=iw:h=ih:t=fill:color={color}@{alpha:.2f}:enable={enable_expr}"
        )

    return filters


def _build_border_mask_chain(width: int, height: int, *, monochrome: bool) -> str:
    """Build a single-frame RGBA rounded-gate + left sprocket perforation mask."""
    short_edge = min(width, height)
    scale = _spatial_scale(width, height)

    # Scale gate margins and perforation off short_edge so Super 8 proportions stay consistent
    # across 4:3, 16:9, and vertical 9:16 frames.
    left_margin = max(8, min(width // 4, round(short_edge * 0.112)))
    right_margin = max(4, min(width // 8, round(short_edge * 0.028)))
    tb_margin = max(4, min(height // 8, round(short_edge * 0.038)))

    x0 = left_margin
    x1 = width - right_margin
    y0 = tb_margin
    y1 = height - tb_margin
    aperture_r = max(2, min(round(short_edge * 0.035), (x1 - x0) // 4, (y1 - y0) // 4))

    sprocket_gap = max(2, round(left_margin * 0.16))
    sprocket_w = max(4, round(left_margin * 0.62))
    sx1 = max(5, left_margin - sprocket_gap)
    sx0 = max(1, sx1 - sprocket_w)
    if sx1 < sx0 + 4:
        sx1 = sx0 + 4
    sprocket_h = max(4, round((sx1 - sx0) * _SPROCKET_ASPECT_RATIO))
    sprocket_h = min(sprocket_h, max(4, (y1 - y0) // 2))
    sy0 = (height - sprocket_h) // 2
    sy1 = sy0 + sprocket_h
    sprocket_r = max(
        1,
        min(
            round(min(sx1 - sx0, sy1 - sy0) * 0.18),
            max(1, (sx1 - sx0) // 2 - 1),
            max(1, (sy1 - sy0) // 2 - 1),
        ),
    )

    sprocket_feather = max(1.0, 1.5 * scale)
    sprocket_dist = (
        rf"hypot(X-clip(X\,{sx0 + sprocket_r}\,{sx1 - sprocket_r})\,"
        rf"Y-clip(Y\,{sy0 + sprocket_r}\,{sy1 - sprocket_r}))"
    )
    sprocket_mask = (
        rf"clip((({sprocket_r + sprocket_feather / 2:.2f})-{sprocket_dist})"
        rf"/{sprocket_feather:.2f}\,0\,1)"
    )

    gate_feather = max(1.5, 2.5 * scale)
    alpha_slope = 255.0 / gate_feather
    gate_dist = (
        rf"hypot(X-clip(X\,{x0 + aperture_r}\,{x1 - aperture_r})\,"
        rf"Y-clip(Y\,{y0 + aperture_r}\,{y1 - aperture_r}))"
    )
    alpha_expr = (
        rf"clip(({gate_dist}-({aperture_r - gate_feather / 2:.2f}))*{alpha_slope:.2f}\,0\,255)"
    )

    matte_level = 8
    # Keep untinted monochrome borders chroma-neutral so B&W stocks remain strictly grayscale.
    sprocket_rgb = (225, 225, 225) if monochrome else (235, 224, 205)
    r_delta, g_delta, b_delta = (channel - matte_level for channel in sprocket_rgb)

    geq = (
        f"geq="
        f"r={matte_level}+{r_delta}*{sprocket_mask}:"
        f"g={matte_level}+{g_delta}*{sprocket_mask}:"
        f"b={matte_level}+{b_delta}*{sprocket_mask}:"
        f"a={alpha_expr}"
    )

    # Generate strictly 1 frame (d=1, r=1, end_frame=1) so geq runs once per render.
    return f"color=c=black:s={width}x{height}:d=1:r=1,trim=end_frame=1,format=rgba,{geq}[mask]"


def _build_vintage_audio_chains() -> list[str]:
    return [
        (
            "[0:a:0]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=mono,"
            "highpass=f=220,lowpass=f=4800,"
            "compand=attacks=0.02:decays=0.25:points=-80/-80|-30/-20|-10/-6|0/-2:gain=2[avoice]"
        ),
        (
            "anoisesrc=color=pink:amplitude=0.012:sample_rate=44100,"
            "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=mono,"
            "highpass=f=180,lowpass=f=3600[ahiss]"
        ),
        # duration=first ensures the infinite anoisesrc stream stops with input audio.
        f"[avoice][ahiss]amix=inputs=2:duration=first:dropout_transition=0:normalize=0{_AUDIO_OUT_LABEL}",
    ]


def build_filter_complex(
    options: RenderOptions,
    preset: StockPreset,
    has_audio: bool,
    *,
    media_info: MediaInfo | None = None,
    timestamp_offset: float = 0.0,
    full_clip_duration: bool = False,
) -> str:
    """Build the deterministic FFmpeg -filter_complex graph for Super 8 emulation."""
    chains: list[str] = []
    target_w, target_h = resolve_output_dimensions(options, media_info)
    scale = _spatial_scale(target_w, target_h)

    pre_halation = [
        *_build_framing_filters(options, preset, target_w, target_h, scale=scale),
        _build_unsharp_filter(scale, preset.softness),
        "format=gbrp",
        _build_rgb_grade_filter(preset),
    ]

    post_halation: list[str] = [
        "format=yuv420p",
        (
            f"eq=contrast={preset.contrast:.3f}:brightness={preset.brightness:.3f}:"
            f"saturation={preset.saturation:.3f}:gamma={preset.gamma:.3f}"
        ),
    ]
    grain_filter = _build_grain_filter(options, preset)
    if grain_filter is not None:
        post_halation.append(grain_filter)

    flicker_filter = _build_flicker_filter(preset.flicker_strength)
    if flicker_filter is not None:
        post_halation.append(flicker_filter)

    post_halation.extend(
        [
            f"vignette=angle={preset.vignette_angle:.3f}:eval=init",
            *_build_wear_filters(
                options,
                target_w,
                target_h,
                scale=scale,
                timestamp_offset=timestamp_offset,
            ),
            *_build_splice_flash_filters(
                options,
                preset,
                clip_duration=_effective_clip_duration(
                    options, media_info, full_clip=full_clip_duration
                ),
                timestamp_offset=timestamp_offset,
            ),
        ]
    )

    video_end_label = "[vgraded]" if options.border else _VIDEO_OUT_LABEL
    if not options.border:
        post_halation.append("format=yuv420p")

    if preset.halation_strength > 0.0 and preset.halation_radius > 0.0:
        halation_sigma = max(0.5, preset.halation_radius * scale)
        chains.append(f"[0:v]{','.join(pre_halation)},split=2[base][hisrc]")
        chains.append(f"[hisrc]{_build_halation_lut(preset)},gblur=sigma={halation_sigma:.2f}[hi]")
        blend = f"blend=all_mode=screen:all_opacity={preset.halation_strength:.3f}"
        chains.append(f"[base][hi]{blend},{','.join(post_halation)}{video_end_label}")
    else:
        chains.append(f"[0:v]{','.join([*pre_halation, *post_halation])}{video_end_label}")

    if options.border:
        chains.append(
            _build_border_mask_chain(target_w, target_h, monochrome=preset.is_neutral_monochrome)
        )
        chains.append(
            f"[vgraded][mask]overlay=0:0:shortest=0:repeatlast=1:eof_action=repeat,"
            f"format=yuv420p{_VIDEO_OUT_LABEL}"
        )

    if options.audio is AudioMode.VINTAGE and has_audio:
        chains.extend(_build_vintage_audio_chains())

    return ";".join(chains)


def build_ffmpeg_command(
    input_path: Path | str,
    output_path: Path | str,
    options: RenderOptions,
    media_info: MediaInfo,
) -> list[str]:
    """Build the complete FFmpeg argv command for rendering a Super 8 MP4."""
    preset = get_preset(options.stock)
    filter_complex = build_filter_complex(
        options, preset, has_audio=media_info.has_audio, media_info=media_info
    )

    command: list[str] = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y" if options.overwrite else "-n",
    ]

    if options.preview_start > 0.0:
        command.extend(["-ss", f"{options.preview_start:g}"])
    if options.preview_seconds is not None:
        command.extend(["-t", f"{options.preview_seconds:g}"])

    command.extend(
        [
            "-i",
            str(input_path),
            "-filter_complex",
            filter_complex,
            "-map",
            _VIDEO_OUT_LABEL,
        ]
    )

    audio_args: list[str]
    if options.audio is AudioMode.SILENT or not media_info.has_audio:
        audio_args = ["-an"]
    elif options.audio is AudioMode.VINTAGE:
        audio_args = ["-map", _AUDIO_OUT_LABEL, "-c:a", "aac", "-b:a", "128k"]
    else:
        audio_args = ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k"]

    command.extend(
        [
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            str(options.crf),
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            *audio_args,
            str(output_path),
        ]
    )
    return command


def build_preview_frame_command(
    input_path: Path | str,
    output_path: Path | str,
    options: RenderOptions,
    media_info: MediaInfo,
    *,
    timestamp: float = 0.0,
    styled: bool = True,
    quality: int = 3,
) -> list[str]:
    """Build a deterministic FFmpeg command to render a single JPEG preview frame."""
    if isinstance(timestamp, bool) or not math.isfinite(timestamp) or timestamp < 0.0:
        raise InvalidOptionError(f"timestamp must be a finite number >= 0.0, got {timestamp!r}.")
    if isinstance(quality, bool) or not isinstance(quality, int) or not (1 <= quality <= 31):
        raise InvalidOptionError(f"quality must be an integer between 1 and 31, got {quality!r}.")

    if styled:
        preset = get_preset(options.stock)
        filter_complex = build_filter_complex(
            options,
            preset,
            has_audio=False,
            media_info=media_info,
            timestamp_offset=timestamp,
            full_clip_duration=True,
        )
    else:
        target_w, target_h = resolve_output_dimensions(options, media_info)
        aspect_filters = [
            *_build_aspect_filters(options.aspect, target_w, target_h),
            "format=yuv420p",
        ]
        filter_complex = f"[0:v]{','.join(aspect_filters)}{_VIDEO_OUT_LABEL}"

    command: list[str] = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y" if options.overwrite else "-n",
    ]
    if timestamp > 0.0:
        command.extend(["-ss", f"{timestamp:g}"])

    command.extend(
        [
            "-i",
            str(input_path),
            "-filter_complex",
            filter_complex,
            "-map",
            _VIDEO_OUT_LABEL,
            "-frames:v",
            "1",
            "-c:v",
            "mjpeg",
            "-q:v",
            str(quality),
            "-f",
            "image2",
            "-update",
            "1",
            "-an",
            str(output_path),
        ]
    )
    return command
