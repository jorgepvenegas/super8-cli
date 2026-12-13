"""Unit and end-to-end CLI tests for super8."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from super8 import __version__
from super8.batch import discover_inputs, resolve_targets
from super8.cli import _build_options, build_parser, main
from super8.errors import InvalidOptionError
from super8.ffmpeg import probe_media, run_ffmpeg
from super8.models import STOCK_PRESETS, FilmDecade, FilmStock, SpliceFlashMode


@pytest.fixture(scope="module")
def sample_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a synthetic 2-second 16:9 640x360 30fps color+audio clip once per module."""
    work_dir = tmp_path_factory.mktemp("super8_cli_fixtures")
    clip = work_dir / "sample_2s.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=2:size=640x360:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(clip),
        ]
    )
    return clip


def test_help_and_version_and_list_presets(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as help_exit:
        main(["--help"])
    assert help_exit.value.code == 0
    help_out = capsys.readouterr().out
    for flag in (
        "--output",
        "--preset",
        "--fps",
        "--grain",
        "--wear",
        "--splice-flash",
        "--border",
        "--no-border",
        "--audio",
        "--resolution",
        "--aspect",
        "--crf",
        "--preview",
        "--preview-seconds",
        "--preview-start",
        "--dry-run",
        "--overwrite",
        "--list-presets",
        "--version",
    ):
        assert flag in help_out
    assert "--preset PRESET" in help_out
    assert "{480p,720p,1080p}" in help_out
    assert "{none,start,end,both}" in help_out
    assert "{nitrate," not in help_out

    with pytest.raises(SystemExit) as version_exit:
        main(["--version"])
    assert version_exit.value.code == 0
    assert __version__ in capsys.readouterr().out

    assert main(["--list-presets"]) == 0
    presets_out = capsys.readouterr().out
    lines = presets_out.splitlines()

    decades_seen: list[str] = []
    stocks_by_decade: dict[str, list[str]] = {}
    stock_lines: list[str] = []
    current_decade: str | None = None

    for line in lines[1:]:
        if not line.strip():
            continue
        if not line.startswith("  "):
            current_decade = line.strip()
            decades_seen.append(current_decade)
            stocks_by_decade[current_decade] = []
        else:
            assert current_decade is not None
            stocks_by_decade[current_decade].append(line)
            stock_lines.append(line)

    assert decades_seen == [decade.value for decade in FilmDecade]
    assert len(stock_lines) == len(FilmStock)

    # All stock lines align the display-name column after dynamic slug padding.
    paren_columns = {line.index("(") for line in stock_lines}
    assert len(paren_columns) == 1

    default_lines = [line for line in stock_lines if "[default]" in line]
    assert len(default_lines) == 1
    assert default_lines[0].lstrip().startswith(f"{FilmStock.KODACHROME.value} ")

    for stock, preset in STOCK_PRESETS.items():
        decade_lines = stocks_by_decade[preset.decade.value]
        matching = [line for line in decade_lines if line.lstrip().startswith(f"{stock.value} ")]
        assert len(matching) == 1, f"{stock.value} missing from {preset.decade.value} section"
        assert f"({preset.name})" in matching[0]
        assert preset.description in matching[0]


def test_cli_preset_dry_run_accepts_all_stocks_and_rejects_unknown(
    sample_clip: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for stock in FilmStock:
        out_file = tmp_path / f"{stock.value}.mp4"
        exit_code = main(
            [str(sample_clip), "-o", str(out_file), "--preset", stock.value, "--dry-run"]
        )
        captured = capsys.readouterr()
        assert exit_code == 0, f"--preset {stock.value} failed"
        assert captured.err == ""
        tokens = shlex.split(captured.out.strip())
        assert tokens[0] == "ffmpeg"
        assert "-filter_complex" in tokens
        assert tokens[-1] == str(out_file)

    with pytest.raises(SystemExit) as exc_info:
        main([str(sample_clip), "--preset", "unknown_stock", "--dry-run"])
    assert exc_info.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_cli_new_decade_stock_renders_end_to_end(
    sample_clip: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out_file = tmp_path / "nitrate_480p.mp4"
    exit_code = main(
        [
            str(sample_clip),
            "-o",
            str(out_file),
            "--preset",
            FilmStock.NITRATE.value,
            "--resolution",
            "480p",
            "--preview-seconds",
            "0.3",
            "--audio",
            "silent",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert "nitrate" in captured.out
    assert out_file.is_file()

    info = probe_media(out_file)
    assert (info.width, info.height) == (640, 480)
    assert info.video_codec == "h264"
    assert info.has_audio is False


def test_python_module_entrypoint_version() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "super8", "--version"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == f"super8 {__version__}"


def test_single_file_default_render_end_to_end(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "holiday.mp4"
    shutil.copy2(sample_clip, src)

    exit_code = main([str(src)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""

    expected_out = tmp_path / "holiday_super8.mp4"
    assert expected_out.is_file()
    assert str(expected_out) in captured.out

    info = probe_media(expected_out)
    assert info.width == 960
    assert info.height == 720
    assert info.fps == pytest.approx(18.0, abs=0.2)
    assert info.video_codec == "h264"
    assert info.has_audio is True
    assert info.audio_codec == "aac"


def test_single_file_overrides_trix_24fps_silent_no_border_pillarbox(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "custom_trix.mp4"
    exit_code = main(
        [
            str(sample_clip),
            "-o",
            str(out_file),
            "--preset",
            "trix",
            "--fps",
            "24",
            "--grain",
            "0",
            "--no-border",
            "--audio",
            "silent",
            "--aspect",
            "pillarbox",
            "--crf",
            "22",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert out_file.is_file()

    info = probe_media(out_file)
    assert info.width == 960
    assert info.height == 720
    assert info.fps == pytest.approx(24.0, abs=0.2)
    assert info.video_codec == "h264"
    assert info.has_audio is False
    assert info.audio_codec is None


def test_batch_folder_with_output_dir_and_in_place(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "clips"
    folder.mkdir()
    clip_a = folder / "a_first.mp4"
    clip_b = folder / "b_second.MOV"
    shutil.copy2(sample_clip, clip_a)
    shutil.copy2(sample_clip, clip_b)
    (folder / "notes.txt").write_text("ignore me", encoding="utf-8")
    nested = folder / "nested"
    nested.mkdir()
    shutil.copy2(sample_clip, nested / "ignored_recursive.mp4")

    # Batch to explicit output directory.
    out_dir = tmp_path / "rendered"
    exit_code = main(
        [
            str(folder),
            "-o",
            str(out_dir),
            "--preset",
            "ektachrome",
            "--preview-seconds",
            "0.4",
            "--audio",
            "silent",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Completed 2 Super 8 renders." in captured.out
    assert sorted(p.name for p in out_dir.iterdir()) == [
        "a_first_super8_preview.mp4",
        "b_second_super8_preview.mp4",
    ]
    for rendered in out_dir.iterdir():
        info = probe_media(rendered)
        assert info.width == 960
        assert info.height == 720
        assert info.video_codec == "h264"

    # Batch in-place (omitting -o) writes _super8.mp4 alongside source clips.
    exit_code_in_place = main(
        [str(clip_a), str(clip_b), "--no-border", "--grain", "0", "--audio", "silent"]
    )
    assert exit_code_in_place == 0
    assert (folder / "a_first_super8.mp4").is_file()
    assert (folder / "b_second_super8.mp4").is_file()
    assert not (nested / "ignored_recursive_super8.mp4").exists()


def test_preview_flag_before_positional_and_custom_preview_slice(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "reel.mp4"
    shutil.copy2(sample_clip, src)

    # Verify `--preview` before the positional input does not consume the filename.
    dry_code = main(["--preview", "--dry-run", str(src)])
    dry_out = capsys.readouterr().out.strip()
    assert dry_code == 0
    tokens = shlex.split(dry_out)
    assert "-t" in tokens
    assert tokens[tokens.index("-t") + 1] == "5"
    assert tokens[-1] == str(tmp_path / "reel_super8_preview.mp4")

    # Real preview render with explicit start and duration produces shortened clip.
    preview_code = main(["--preview-seconds", "0.8", "--preview-start", "0.4", str(src)])
    captured = capsys.readouterr()
    assert preview_code == 0
    assert captured.err == ""

    preview_out = tmp_path / "reel_super8_preview.mp4"
    assert preview_out.is_file()
    info = probe_media(preview_out)
    assert 0.55 <= info.duration <= 1.05
    assert info.width == 960
    assert info.height == 720
    assert info.has_audio is True


def test_dry_run_prints_command_without_invoking_ffmpeg(
    sample_clip: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out_file = tmp_path / "never_created.mp4"

    def _forbid_ffmpeg(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("run_ffmpeg must not be called during --dry-run")

    monkeypatch.setattr("super8.pipeline.run_ffmpeg", _forbid_ffmpeg)

    exit_code = main([str(sample_clip), "-o", str(out_file), "--dry-run"])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert not out_file.exists()

    tokens = shlex.split(captured.out.strip())
    assert tokens[0] == "ffmpeg"
    assert "-filter_complex" in tokens
    assert "libx264" in tokens
    assert tokens[-1] == str(out_file)


@pytest.mark.parametrize("missing_bin", ["ffmpeg", "ffprobe"])
def test_error_missing_ffmpeg_or_ffprobe(
    sample_clip: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    missing_bin: str,
) -> None:
    real_which = shutil.which

    def _fake_which(name: str) -> str | None:
        if name == missing_bin:
            return None
        return real_which(name)

    monkeypatch.setattr("super8.ffmpeg.shutil.which", _fake_which)

    out_file = tmp_path / "out.mp4"
    exit_code = main([str(sample_clip), "-o", str(out_file)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert missing_bin in captured.err
    assert "Traceback" not in captured.err
    assert not out_file.exists()


def test_error_missing_input_no_inputs_corrupt_input_and_empty_dir(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([]) == 1
    err = capsys.readouterr().err
    assert "input" in err.lower()
    assert "Traceback" not in err

    missing = tmp_path / "does_not_exist.mp4"
    assert main([str(missing)]) == 1
    err = capsys.readouterr().err
    assert "does not exist" in err

    empty_dir = tmp_path / "empty_folder"
    empty_dir.mkdir()
    (empty_dir / "readme.txt").write_text("not a video", encoding="utf-8")
    assert main([str(empty_dir)]) == 1
    err = capsys.readouterr().err
    assert "No supported video files" in err

    corrupt = tmp_path / "corrupt.mp4"
    corrupt.write_text("not valid mp4 data", encoding="utf-8")
    assert main([str(corrupt), "-o", str(tmp_path / "corrupt_out.mp4")]) == 1
    err = capsys.readouterr().err
    assert "ffprobe failed" in err
    assert "Traceback" not in err


def test_existing_output_requires_overwrite_flag(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "existing.mp4"
    out_file.write_bytes(b"placeholder")

    exit_code = main([str(sample_clip), "-o", str(out_file)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "already exists" in captured.err
    assert "--overwrite" in captured.err
    assert out_file.read_bytes() == b"placeholder"

    ok_code = main(
        [
            str(sample_clip),
            "-o",
            str(out_file),
            "--overwrite",
            "--preview-seconds",
            "0.4",
            "--audio",
            "silent",
        ]
    )
    assert ok_code == 0
    info = probe_media(out_file)
    assert info.video_codec == "h264"


@pytest.mark.parametrize(
    "bad_args",
    [
        ["--fps", "0"],
        ["--grain", "3.0"],
        ["--wear", "-0.1"],
        ["--wear", "1.5"],
        ["--crf", "99"],
        ["--preview-seconds", "0"],
        ["--preview-start", "-1"],
    ],
)
def test_invalid_option_values_exit_nonzero(
    sample_clip: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_args: list[str],
) -> None:
    exit_code = main([str(sample_clip), "-o", str(tmp_path / "out.mp4"), *bad_args])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.err.startswith("super8: error:")
    assert "Traceback" not in captured.err


def test_batch_output_file_error_and_filename_collision(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dir_a = tmp_path / "dir_a"
    dir_b = tmp_path / "dir_b"
    dir_a.mkdir()
    dir_b.mkdir()
    clip_a = dir_a / "same_stem.mp4"
    clip_b = dir_b / "same_stem.mov"
    shutil.copy2(sample_clip, clip_a)
    shutil.copy2(sample_clip, clip_b)

    existing_regular_file = tmp_path / "not_a_dir.mp4"
    existing_regular_file.write_bytes(b"file")
    assert main([str(clip_a), str(clip_b), "-o", str(existing_regular_file)]) == 1
    assert "must be a directory" in capsys.readouterr().err

    out_dir = tmp_path / "merged_out"
    assert main([str(clip_a), str(clip_b), "-o", str(out_dir)]) == 1
    assert "collision" in capsys.readouterr().err.lower()


def test_batch_helpers_deduplicate_and_guard_in_place_overwrite(tmp_path: Path) -> None:
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"stub")

    discovered, is_batch = discover_inputs([clip, clip])
    assert discovered == [clip]
    assert is_batch is True

    existing_dir = tmp_path / "dest"
    existing_dir.mkdir()
    targets = resolve_targets([clip], existing_dir, is_batch=False, preview=False)
    assert targets[0].output_path == existing_dir / "clip_super8.mp4"

    with pytest.raises(InvalidOptionError, match="same as input"):
        resolve_targets([clip], clip, is_batch=False, preview=False)


def test_cli_aspect_original_preserves_source_aspect_ratio(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "original_16_9.mp4"
    exit_code = main(
        [
            str(sample_clip),
            "-o",
            str(out_file),
            "--aspect",
            "original",
            "--preview-seconds",
            "0.4",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""

    info = probe_media(out_file)
    assert (info.width, info.height) == (640, 360)
    assert info.fps == pytest.approx(18.0, abs=0.2)


@pytest.mark.parametrize(
    "bad_args",
    [
        ["--resolution", "4k"],
        ["--resolution", "360p"],
        ["--splice-flash", "middle"],
    ],
)
def test_invalid_choice_flags_rejected_by_argparse(
    sample_clip: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    bad_args: list[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main([str(sample_clip), "-o", str(tmp_path / "out.mp4"), *bad_args])
    assert exc_info.value.code == 2
    err = capsys.readouterr().err
    assert "invalid choice" in err


def test_build_options_defaults_and_new_flags() -> None:
    parser = build_parser()

    default_opts, default_preview = _build_options(parser.parse_args(["clip.mp4"]))
    assert default_preview is False
    assert (default_opts.width, default_opts.height) == (960, 720)
    assert default_opts.wear == 0.0
    assert default_opts.splice_flash is SpliceFlashMode.NONE

    custom_opts, custom_preview = _build_options(
        parser.parse_args(
            [
                "clip.mp4",
                "--resolution",
                "1080p",
                "--wear",
                "0.45",
                "--splice-flash",
                "end",
            ]
        )
    )
    assert custom_preview is False
    assert (custom_opts.width, custom_opts.height) == (1440, 1080)
    assert custom_opts.wear == pytest.approx(0.45)
    assert custom_opts.splice_flash is SpliceFlashMode.END


def test_cli_resolution_presets_end_to_end(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out_480 = tmp_path / "out_480p.mp4"
    assert (
        main(
            [
                str(sample_clip),
                "-o",
                str(out_480),
                "--resolution",
                "480p",
                "--preview-seconds",
                "0.4",
                "--audio",
                "silent",
            ]
        )
        == 0
    )
    assert capsys.readouterr().err == ""
    info_480 = probe_media(out_480)
    assert (info_480.width, info_480.height) == (640, 480)
    assert info_480.video_codec == "h264"

    out_1080 = tmp_path / "out_1080p.mp4"
    assert (
        main(
            [
                str(sample_clip),
                "-o",
                str(out_1080),
                "--resolution",
                "1080p",
                "--preview-seconds",
                "0.4",
                "--audio",
                "silent",
            ]
        )
        == 0
    )
    assert capsys.readouterr().err == ""
    info_1080 = probe_media(out_1080)
    assert (info_1080.width, info_1080.height) == (1440, 1080)
    assert info_1080.video_codec == "h264"

    # Verify --resolution 480p caps a 720p 16:9 clip's short edge to 480 in original aspect mode.
    hd_clip = tmp_path / "hd_720p.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=0.6:size=1280x720:rate=24",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(hd_clip),
        ]
    )
    out_orig_480 = tmp_path / "out_orig_480p.mp4"
    assert (
        main(
            [
                str(hd_clip),
                "-o",
                str(out_orig_480),
                "--resolution",
                "480p",
                "--aspect",
                "original",
                "--audio",
                "silent",
            ]
        )
        == 0
    )
    assert capsys.readouterr().err == ""
    info_orig = probe_media(out_orig_480)
    assert (info_orig.width, info_orig.height) == (854, 480)
    assert info_orig.video_codec == "h264"


def test_cli_wear_and_splice_flash_dry_run_and_end_to_end(
    sample_clip: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def _extract_filtergraph(cli_args: list[str]) -> str:
        code = main([str(sample_clip), "-o", str(tmp_path / "dry.mp4"), "--dry-run", *cli_args])
        assert code == 0
        out = capsys.readouterr().out.strip()
        tokens = shlex.split(out)
        return tokens[tokens.index("-filter_complex") + 1]

    default_graph = _extract_filtergraph([])
    assert "drawbox=" not in default_graph

    explicit_off_graph = _extract_filtergraph(["--wear", "0", "--splice-flash", "none"])
    assert "drawbox=" not in explicit_off_graph

    wear_graph = _extract_filtergraph(["--wear", "0.6"])
    assert "drawbox=" in wear_graph

    flash_graph = _extract_filtergraph(["--splice-flash", "start"])
    assert "drawbox=" in flash_graph

    # Full end-to-end render with wear + both splice flashes + vintage audio.
    out_both = tmp_path / "wear_flash_both.mp4"
    exit_code = main(
        [
            str(sample_clip),
            "-o",
            str(out_both),
            "--wear",
            "0.6",
            "--splice-flash",
            "both",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    info_both = probe_media(out_both)
    assert (info_both.width, info_both.height) == (960, 720)
    assert info_both.video_codec == "h264"
    assert info_both.has_audio is True
    assert info_both.audio_codec == "aac"

    for mode in ("start", "end"):
        out_mode = tmp_path / f"flash_{mode}.mp4"
        code = main(
            [
                str(sample_clip),
                "-o",
                str(out_mode),
                "--splice-flash",
                mode,
                "--preview-seconds",
                "0.6",
                "--audio",
                "silent",
            ]
        )
        assert code == 0
        assert capsys.readouterr().err == ""
        info_mode = probe_media(out_mode)
        assert (info_mode.width, info_mode.height) == (960, 720)
        assert info_mode.video_codec == "h264"


def test_cli_runs_without_site_packages() -> None:
    src_dir = Path(__file__).resolve().parents[1] / "src"
    isolated_env = {"PYTHONPATH": str(src_dir), "PATH": os.environ.get("PATH", "")}

    def run_isolated(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-S", *args],
            env=isolated_env,
            capture_output=True,
            text=True,
            check=False,
        )

    # Confirm site-packages are genuinely excluded under `python -S`.
    assert run_isolated("-c", "import pytest").returncode != 0

    version = run_isolated("-m", "super8", "--version")
    assert version.returncode == 0, version.stderr
    assert version.stdout.strip() == f"super8 {__version__}"

    presets = run_isolated("-m", "super8", "--list-presets")
    assert presets.returncode == 0, presets.stderr
    assert "kodachrome" in presets.stdout
    assert "trix" in presets.stdout

    help_output = run_isolated("-m", "super8", "--help")
    assert help_output.returncode == 0, help_output.stderr
    assert "usage: super8" in help_output.stdout
