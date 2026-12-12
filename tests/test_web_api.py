"""Automated unit and FFmpeg integration tests for the local Super 8 web API."""

from __future__ import annotations

import ast
import shlex
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from super8.cli import build_parser
from super8.errors import FFmpegExecutionError
from super8.ffmpeg import probe_media, run_ffmpeg
from super8.models import STOCK_PRESETS, AspectMode, FilmDecade, FilmStock
from super8.web import create_app
from super8.web.workspace import WorkspaceManager


@pytest.fixture(scope="module")
def sample_clip_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a synthetic 16:9 1280x720 30fps 1.6s color video with 440Hz audio."""
    work_dir = tmp_path_factory.mktemp("super8_web_fixtures")
    clip = work_dir / "vacation_reel.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=1.6:size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1.6",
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


def _upload_sample_clip(
    client: TestClient,
    clip_path: Path,
    *,
    filename: str = "vacation_reel.mp4",
) -> dict[str, object]:
    with clip_path.open("rb") as handle:
        response = client.post(
            "/api/probe",
            files={"file": (filename, handle, "video/mp4")},
        )
    assert response.status_code == 200, response.text
    payload: dict[str, object] = response.json()
    return payload


def _poll_job_until_terminal(
    client: TestClient,
    job_id: str,
    *,
    timeout_seconds: float = 30.0,
) -> dict[str, object]:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200, response.text
        data: dict[str, object] = response.json()
        if data["status"] in {"completed", "failed"}:
            return data
        time.sleep(0.05)
    raise AssertionError(f"Render job {job_id} did not finish within {timeout_seconds}s")


def test_core_modules_outside_web_have_no_third_party_imports() -> None:
    src_root = Path(__file__).resolve().parents[1] / "src" / "super8"
    forbidden = {"fastapi", "uvicorn", "starlette", "pydantic", "multipart", "httpx"}

    for py_file in sorted(src_root.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, (
                        f"Core module {py_file.name} imports forbidden package {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert node.module.split(".")[0] not in forbidden, (
                    f"Core module {py_file.name} imports forbidden package {node.module}"
                )


def test_root_and_presets_metadata() -> None:
    app = create_app()
    with TestClient(app) as client:
        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "ok"

        resp = client.get("/api/presets")
        assert resp.status_code == 200
        payload = resp.json()

        stocks = [item["stock"] for item in payload["presets"]]
        assert stocks == [stock.value for stock in FilmStock]
        preset_by_stock = {item["stock"]: item for item in payload["presets"]}
        for stock, preset in STOCK_PRESETS.items():
            item = preset_by_stock[stock.value]
            assert item["decade"] == preset.decade.value
            assert item["swatch_colors"] == list(preset.swatch_colors)
            assert len(item["swatch_colors"]) == 3
        assert payload["options"]["decades"] == [decade.value for decade in FilmDecade]
        assert preset_by_stock["kodachrome"]["monochrome"] is False
        assert preset_by_stock["ektachrome"]["monochrome"] is False
        assert preset_by_stock["trix"]["monochrome"] is True
        assert payload["defaults"]["stock"] == "kodachrome"
        assert payload["defaults"]["fps"] == 18
        assert payload["defaults"]["grain"] == 1.0
        assert payload["defaults"]["wear"] == 0.0
        assert payload["defaults"]["splice_flash"] == "none"
        assert payload["defaults"]["border"] is True
        assert payload["defaults"]["audio"] == "vintage"
        assert payload["defaults"]["resolution"] == "720p"
        assert payload["defaults"]["aspect"] == "crop"
        assert payload["defaults"]["crf"] == 18
        assert payload["options"]["stocks"] == [stock.value for stock in FilmStock]
        assert payload["options"]["resolutions"] == ["480p", "720p", "1080p"]
        assert payload["options"]["wear_range"] == {"min": 0.0, "max": 1.0, "step": 0.05}
        assert payload["options"]["splice_flash_modes"] == ["none", "start", "end", "both"]


def test_probe_upload_sanitizes_filename_and_cleans_up_invalid_uploads(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    workspace_dir = tmp_path / "ws"
    app = create_app(workspace_dir=workspace_dir, max_upload_bytes=10 * 1024 * 1024)
    with TestClient(app) as client:
        # Path-traversal filename is safely stripped to basename.
        probed = _upload_sample_clip(client, sample_clip_path, filename="../../my reel!.mp4")
        assert probed["filename"] == "my_reel_.mp4" or probed["filename"] == "my_reel.mp4"
        assert "/" not in str(probed["filename"])
        assert "\\" not in str(probed["filename"])
        assert ".." not in str(probed["filename"])

        media_info = probed["media_info"]
        assert isinstance(media_info, dict)
        assert media_info["width"] == 1280
        assert media_info["height"] == 720
        assert media_info["has_audio"] is True
        assert media_info["video_codec"] == "h264"

        clips_dir = workspace_dir / "clips"
        assert len(list(clips_dir.iterdir())) == 1

        # Unsupported extension returns 400 and creates no clip dir.
        bad_ext = client.post(
            "/api/probe",
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        )
        assert bad_ext.status_code == 400
        assert bad_ext.json()["code"] == "validation_error"
        assert len(list(clips_dir.iterdir())) == 1

        # Empty upload returns 400 and leaves no orphaned files.
        empty_resp = client.post(
            "/api/probe",
            files={"file": ("empty.mp4", b"", "video/mp4")},
        )
        assert empty_resp.status_code == 400
        assert len(list(clips_dir.iterdir())) == 1

        # Corrupt bytes with .mp4 extension fail ffprobe with 422 and clean up temp dir.
        corrupt_resp = client.post(
            "/api/probe",
            files={"file": ("corrupt.mp4", b"not-a-valid-mp4-stream", "video/mp4")},
        )
        assert corrupt_resp.status_code == 422
        assert corrupt_resp.json()["code"] == "media_probe_error"
        assert len(list(clips_dir.iterdir())) == 1

        # Delete clip removes its directory cleanly.
        clip_id = str(probed["clip_id"])
        del_resp = client.delete(f"/api/clips/{clip_id}")
        assert del_resp.status_code == 200
        assert del_resp.json() == {"deleted": True, "clip_id": clip_id}
        assert list(clips_dir.iterdir()) == []


def test_probe_rejects_oversized_upload_and_cleans_up(tmp_path: Path) -> None:
    workspace_dir = tmp_path / "ws_limit"
    app = create_app(workspace_dir=workspace_dir, max_upload_bytes=128)
    with TestClient(app) as client:
        resp = client.post(
            "/api/probe",
            files={"file": ("big.mp4", b"x" * 256, "video/mp4")},
        )
        assert resp.status_code == 400
        assert "exceeds maximum" in resp.json()["detail"]
        assert list((workspace_dir / "clips").iterdir()) == []


def test_preview_frame_styled_and_original_across_stocks_borders_aspects_and_clamping(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    app = create_app(workspace_dir=tmp_path / "ws_frames")
    with TestClient(app) as client:
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        for aspect, expected_dims in (
            (AspectMode.CROP, (960, 720)),
            (AspectMode.PILLARBOX, (960, 720)),
            (AspectMode.ORIGINAL, (1280, 720)),
        ):
            original_resp = client.post(
                "/api/preview-frame",
                json={
                    "clip_id": clip_id,
                    "timestamp": 0.5,
                    "variant": "original",
                    "aspect": aspect.value,
                },
            )
            assert original_resp.status_code == 200
            assert original_resp.headers["content-type"] == "image/jpeg"
            assert original_resp.headers["cache-control"] == "no-store"
            assert original_resp.content.startswith(b"\xff\xd8\xff")

            orig_file = tmp_path / f"orig_{aspect.value}.jpg"
            orig_file.write_bytes(original_resp.content)
            orig_info = probe_media(orig_file)
            assert (orig_info.width, orig_info.height) == expected_dims

            styled_resp = client.post(
                "/api/preview-frame",
                json={
                    "clip_id": clip_id,
                    "timestamp": 0.5,
                    "variant": "styled",
                    "stock": FilmStock.KODACHROME.value,
                    "aspect": aspect.value,
                    "border": True,
                },
            )
            assert styled_resp.status_code == 200
            assert styled_resp.content.startswith(b"\xff\xd8\xff")
            assert styled_resp.content != original_resp.content

            styled_file = tmp_path / f"styled_{aspect.value}.jpg"
            styled_file.write_bytes(styled_resp.content)
            styled_info = probe_media(styled_file)
            assert (styled_info.width, styled_info.height) == expected_dims

        # All stocks + border toggle produce distinct styled JPEG outputs.
        trix_no_border = client.post(
            "/api/preview-frame",
            json={
                "clip_id": clip_id,
                "timestamp": 99.0,  # Far beyond 1.6s clip duration -> safely clamped.
                "variant": "styled",
                "stock": FilmStock.TRIX.value,
                "border": False,
                "grain": 1.5,
            },
        )
        assert trix_no_border.status_code == 200
        assert trix_no_border.content.startswith(b"\xff\xd8\xff")
        clamped_ts = float(trix_no_border.headers["x-preview-timestamp"])
        assert 0.0 < clamped_ts < 1.6

        ekta_resp = client.post(
            "/api/preview-frame",
            json={
                "clip_id": clip_id,
                "timestamp": 0.25,
                "variant": "styled",
                "stock": FilmStock.EKTACHROME.value,
                "border": True,
            },
        )
        assert ekta_resp.status_code == 200
        assert ekta_resp.content.startswith(b"\xff\xd8\xff")
        assert ekta_resp.content != trix_no_border.content


def test_preview_clip_playback_and_command_endpoint(sample_clip_path: Path, tmp_path: Path) -> None:
    app = create_app(workspace_dir=tmp_path / "ws_preview_clip")
    with TestClient(app) as client:
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        preview_resp = client.post(
            "/api/preview-clip",
            json={
                "clip_id": clip_id,
                "start": 0.2,
                "duration": 0.8,
                "stock": "ektachrome",
                "fps": 24,
                "grain": 0.5,
                "border": False,
                "audio": "keep",
                "aspect": "pillarbox",
                "crf": 20,
            },
        )
        assert preview_resp.status_code == 200, preview_resp.text
        data = preview_resp.json()
        assert data["preview_url"] == f"/api/previews/{data['preview_id']}"
        assert data["output_dimensions"] == [960, 720]
        assert "--preset ektachrome" in data["cli_command"]
        assert "--fps 24" in data["cli_command"]
        assert "--grain 0.5" in data["cli_command"]
        assert "--no-border" in data["cli_command"]
        assert "--audio keep" in data["cli_command"]
        assert "--aspect pillarbox" in data["cli_command"]
        assert "--crf 20" in data["cli_command"]
        assert "--preview-seconds 0.8" in data["cli_command"]
        assert "--preview-start 0.2" in data["cli_command"]
        assert data["ffmpeg_command"].startswith("ffmpeg ")
        assert "vacation_reel_super8_preview.mp4" in data["ffmpeg_command"]

        # Verify CLI command parses cleanly with super8's real ArgumentParser.
        cli_argv = shlex.split(data["cli_command"])
        assert cli_argv[0] == "super8"
        parsed = build_parser().parse_args(cli_argv[1:])
        assert parsed.inputs == ["vacation_reel.mp4"]
        assert parsed.preset == "ektachrome"
        assert parsed.fps == 24
        assert parsed.grain == pytest.approx(0.5)
        assert parsed.border is False
        assert parsed.audio == "keep"
        assert parsed.aspect == "pillarbox"
        assert parsed.crf == 20
        assert parsed.preview_seconds == pytest.approx(0.8)
        assert parsed.preview_start == pytest.approx(0.2)

        # Fetch playable preview MP4 and verify with ffprobe.
        media_resp = client.get(data["preview_url"])
        assert media_resp.status_code == 200
        assert media_resp.headers["content-type"] == "video/mp4"
        preview_file = tmp_path / "downloaded_preview.mp4"
        preview_file.write_bytes(media_resp.content)
        info = probe_media(preview_file)
        assert (info.width, info.height) == (960, 720)
        assert info.fps == pytest.approx(24.0, abs=0.5)
        assert info.video_codec == "h264"
        assert info.has_audio is True

        # Check /api/command for full render vs preview mode.
        cmd_resp = client.post(
            "/api/command",
            json={
                "clip_id": clip_id,
                "stock": "trix",
                "audio": "silent",
                "aspect": "original",
                "preview": False,
            },
        )
        assert cmd_resp.status_code == 200
        cmd_data = cmd_resp.json()
        assert cmd_data["output_filename"] == "vacation_reel_super8.mp4"
        assert cmd_data["output_dimensions"] == [1280, 720]
        assert "--preset trix" in cmd_data["cli_command"]
        assert "--audio silent" in cmd_data["cli_command"]
        assert "--aspect original" in cmd_data["cli_command"]
        assert "--resolution" not in cmd_data["cli_command"]
        assert "--wear" not in cmd_data["cli_command"]
        assert "--splice-flash" not in cmd_data["cli_command"]
        assert "--preview" not in cmd_data["cli_command"]
        assert "-an" in cmd_data["ffmpeg_command"]

        # Verify non-default resolution, wear, and splice_flash flags parse with super8 CLI parser.
        custom_cmd_resp = client.post(
            "/api/command",
            json={
                "clip_id": clip_id,
                "stock": "kodachrome",
                "resolution": "1080p",
                "wear": 0.45,
                "splice_flash": "both",
                "preview": False,
            },
        )
        assert custom_cmd_resp.status_code == 200, custom_cmd_resp.text
        custom_cmd_data = custom_cmd_resp.json()
        assert custom_cmd_data["output_dimensions"] == [1440, 1080]
        assert "--resolution 1080p" in custom_cmd_data["cli_command"]
        assert "--wear 0.45" in custom_cmd_data["cli_command"]
        assert "--splice-flash both" in custom_cmd_data["cli_command"]
        custom_argv = shlex.split(custom_cmd_data["cli_command"])
        assert custom_argv[0] == "super8"
        parsed_custom = build_parser().parse_args(custom_argv[1:])
        assert parsed_custom.resolution == "1080p"
        assert parsed_custom.wear == pytest.approx(0.45)
        assert parsed_custom.splice_flash == "both"


def test_async_render_job_completes_and_downloads_playable_mp4(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    app = create_app(workspace_dir=tmp_path / "ws_render")
    with TestClient(app) as client:
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        start_resp = client.post(
            "/api/render",
            json={
                "clip_id": clip_id,
                "stock": "kodachrome",
                "fps": 18,
                "grain": 0.8,
                "border": True,
                "audio": "vintage",
                "aspect": "crop",
                "crf": 22,
            },
        )
        assert start_resp.status_code == 202, start_resp.text
        initial = start_resp.json()
        job_id = initial["job_id"]
        assert initial["status"] in {"queued", "running", "completed"}
        assert initial["output_filename"] == "vacation_reel_super8.mp4"

        finished = _poll_job_until_terminal(client, job_id)
        assert finished["status"] == "completed", finished
        assert finished["error"] is None
        assert finished["download_url"] == f"/api/jobs/{job_id}/download"

        dl_resp = client.get(str(finished["download_url"]))
        assert dl_resp.status_code == 200
        assert dl_resp.headers["content-type"] == "video/mp4"
        assert 'filename="vacation_reel_super8.mp4"' in dl_resp.headers["content-disposition"]

        rendered_file = tmp_path / "vacation_reel_super8.mp4"
        rendered_file.write_bytes(dl_resp.content)
        info = probe_media(rendered_file)
        assert (info.width, info.height) == (960, 720)
        assert info.fps == pytest.approx(18.0, abs=0.5)
        assert info.video_codec == "h264"
        assert info.has_audio is True


def test_preview_frame_and_render_with_resolution_wear_and_splice_flash(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    app = create_app(workspace_dir=tmp_path / "ws_480p_wear")
    with TestClient(app) as client:
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        settings = {
            "stock": "kodachrome",
            "resolution": "480p",
            "wear": 0.5,
            "splice_flash": "both",
            "aspect": "crop",
            "border": True,
        }

        orig_resp = client.post(
            "/api/preview-frame",
            json={"clip_id": clip_id, "timestamp": 0.05, "variant": "original", **settings},
        )
        styled_resp = client.post(
            "/api/preview-frame",
            json={"clip_id": clip_id, "timestamp": 0.05, "variant": "styled", **settings},
        )
        assert orig_resp.status_code == 200, orig_resp.text
        assert styled_resp.status_code == 200, styled_resp.text
        assert styled_resp.content != orig_resp.content

        for name, payload_bytes in (
            ("orig_480p.jpg", orig_resp.content),
            ("styled_480p.jpg", styled_resp.content),
        ):
            frame_file = tmp_path / name
            frame_file.write_bytes(payload_bytes)
            frame_info = probe_media(frame_file)
            assert (frame_info.width, frame_info.height) == (640, 480)

        start_resp = client.post("/api/render", json={"clip_id": clip_id, **settings})
        assert start_resp.status_code == 202, start_resp.text
        initial = start_resp.json()
        assert "--resolution 480p" in initial["cli_command"]
        assert "--wear 0.5" in initial["cli_command"]
        assert "--splice-flash both" in initial["cli_command"]

        finished = _poll_job_until_terminal(client, initial["job_id"])
        assert finished["status"] == "completed", finished
        dl_resp = client.get(str(finished["download_url"]))
        assert dl_resp.status_code == 200

        rendered_file = tmp_path / "vacation_reel_480p.mp4"
        rendered_file.write_bytes(dl_resp.content)
        info = probe_media(rendered_file)
        assert (info.width, info.height) == (640, 480)
        assert info.video_codec == "h264"
        assert info.has_audio is True


def test_async_render_job_reports_ffmpeg_execution_error_cleanly(
    sample_clip_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_failing_render(*_args: object, **_kwargs: object) -> object:
        raise FFmpegExecutionError(["ffmpeg", "-i", "bad.mp4"], 1, "Simulated codec error")

    monkeypatch.setattr("super8.web.jobs.render_video", fake_failing_render)

    app = create_app(workspace_dir=tmp_path / "ws_render_fail")
    with TestClient(app) as client:
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        start_resp = client.post("/api/render", json={"clip_id": clip_id})
        assert start_resp.status_code == 202
        job_id = start_resp.json()["job_id"]

        finished = _poll_job_until_terminal(client, job_id)
        assert finished["status"] == "failed"
        assert finished["download_url"] is None
        assert "Simulated codec error" in str(finished["error"])

        dl_resp = client.get(f"/api/jobs/{job_id}/download")
        assert dl_resp.status_code == 409
        assert dl_resp.json()["code"] == "job_failed"
        assert "Simulated codec error" in dl_resp.json()["detail"]


def test_validation_path_traversal_unknown_ids_and_lifespan_cleanup(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    workspace_dir = tmp_path / "ws_security"
    app = create_app(workspace_dir=workspace_dir)

    with TestClient(app) as client:
        assert workspace_dir.is_dir()
        probed = _upload_sample_clip(client, sample_clip_path)
        clip_id = str(probed["clip_id"])

        # Invalid render settings and preview parameters are rejected with 422.
        for bad_payload in (
            {"clip_id": clip_id, "stock": "unknown_stock"},
            {"clip_id": clip_id, "grain": 3.5},
            {"clip_id": clip_id, "wear": -0.1},
            {"clip_id": clip_id, "wear": 1.2},
            {"clip_id": clip_id, "splice_flash": "middle"},
            {"clip_id": clip_id, "resolution": "4k"},
            {"clip_id": clip_id, "crf": 99},
            {"clip_id": clip_id, "fps": 0},
            {"clip_id": clip_id, "timestamp": -1.0},
            {"clip_id": clip_id, "variant": "raw"},
        ):
            resp = client.post("/api/preview-frame", json=bad_payload)
            assert resp.status_code == 422, (bad_payload, resp.text)

        for endpoint in ("/api/preview-clip", "/api/command", "/api/render"):
            for bad_field in (
                {"resolution": "4k"},
                {"wear": 1.5},
                {"splice_flash": "flash"},
            ):
                resp = client.post(endpoint, json={"clip_id": clip_id, **bad_field})
                assert resp.status_code == 422, (endpoint, bad_field, resp.text)

        # Unknown valid hex IDs return 404.
        unknown_id = "0" * 32
        assert client.post("/api/command", json={"clip_id": unknown_id}).status_code == 404
        assert client.delete(f"/api/clips/{unknown_id}").status_code == 404
        assert client.get(f"/api/previews/{unknown_id}").status_code == 404
        assert client.get(f"/api/jobs/{unknown_id}").status_code == 404

        # Path-traversal attempts in body or path are rejected with 4xx.
        for bad_token in ("../etc/passwd", "..\\secret", "clip/../../x", "not-a-hex-token"):
            body_resp = client.post("/api/command", json={"clip_id": bad_token})
            assert body_resp.status_code == 400
            assert body_resp.json()["code"] == "validation_error"

        assert client.get("/api/jobs/..%2F..%2Fetc%2Fpasswd").status_code in {400, 404}
        assert client.delete("/api/clips/not-a-valid-token").status_code == 400
        assert client.get("/api/previews/not-a-valid-token").status_code == 400

    # Exiting the TestClient context runs FastAPI lifespan shutdown -> cleans workspace.
    assert not workspace_dir.exists()


def test_workspace_ttl_pruning_preserves_protected_clips(
    sample_clip_path: Path, tmp_path: Path
) -> None:
    import asyncio

    class _FileChunkReader:
        def __init__(self, data: bytes) -> None:
            self._data = data
            self._offset = 0

        async def read(self, size: int = -1) -> bytes:
            if self._offset >= len(self._data):
                return b""
            end = len(self._data) if size < 0 else self._offset + size
            chunk = self._data[self._offset : end]
            self._offset = end
            return chunk

    workspace = WorkspaceManager(root_dir=tmp_path / "ws_ttl", ttl_seconds=0.05)
    try:
        raw_bytes = sample_clip_path.read_bytes()
        clip1 = asyncio.run(workspace.store_upload("clip1.mp4", _FileChunkReader(raw_bytes)))
        clip2 = asyncio.run(workspace.store_upload("clip2.mp4", _FileChunkReader(raw_bytes)))

        time.sleep(0.08)
        removed = workspace.prune_expired(protected_clip_ids={clip2.clip_id})
        assert removed == 1
        assert not clip1.directory.exists()
        assert clip2.source_path.is_file()
    finally:
        workspace.cleanup()
        assert not workspace.root.exists()
