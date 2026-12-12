"""Automated tests for static UI serving, asset hygiene, route parity, and end-to-end UI flow."""

from __future__ import annotations

import re
import shutil
import subprocess
import time
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from super8.ffmpeg import probe_media, run_ffmpeg
from super8.models import FilmStock
from super8.web import create_app

STATIC_DIR = Path(__file__).resolve().parents[1] / "src" / "super8" / "web" / "static"
JSC_PATH = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/A/Helpers/jsc")


class _IdAndControlParser(HTMLParser):
    """Collect element IDs, stylesheet/script links, and select options from index.html."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.scripts: list[str] = []
        self.select_options: dict[str, list[str]] = {}
        self.roles: dict[str, str] = {}
        self._current_select: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        elem_id = attr_map.get("id")
        if elem_id:
            self.ids.add(elem_id)
            role = attr_map.get("role")
            if role:
                self.roles[elem_id] = role

        if tag == "link" and attr_map.get("href"):
            self.links.append(str(attr_map["href"]))
        elif tag == "script" and attr_map.get("src"):
            self.scripts.append(str(attr_map["src"]))
        elif tag == "select" and elem_id:
            self._current_select = elem_id
            self.select_options[elem_id] = []
        elif tag == "option" and self._current_select is not None:
            value = attr_map.get("value")
            if value is not None:
                self.select_options[self._current_select].append(value)

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._current_select = None


@pytest.fixture(scope="module")
def sample_ui_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Create a synthetic 16:9 1280x720 30fps 1.5s video with audio for UI flow testing."""
    work_dir = tmp_path_factory.mktemp("super8_ui_fixtures")
    clip = work_dir / "studio_test_clip.mp4"
    run_ffmpeg(
        [
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "smptebars=duration=1.5:size=1280x720:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1.5",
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


def _normalize_route_path(raw_path: str) -> str:
    """Normalize FastAPI {param} and JS ${...} path segments to a shared placeholder."""
    normalized = re.sub(r"\$\{[^}]+\}", "{param}", raw_path)
    normalized = re.sub(r"\{[^}]+\}", "{param}", normalized)
    return normalized


def test_serves_static_studio_html_css_js_and_health_without_external_cdns() -> None:
    app = create_app()
    with TestClient(app) as client:
        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert health_data["name"] == "super8"
        assert health_data["status"] == "ok"

        root_resp = client.get("/")
        assert root_resp.status_code == 200
        assert root_resp.headers["content-type"].startswith("text/html")
        html = root_resp.text
        assert "http://" not in html
        assert "https://" not in html

        parser = _IdAndControlParser()
        parser.feed(html)
        assert "/static/styles.css" in parser.links
        assert "/static/app.js" in parser.scripts

        required_ids = {
            "clip-summary",
            "clip-filename",
            "error-banner",
            "error-message",
            "upload-dropzone",
            "file-input",
            "tab-still",
            "tab-clip",
            "original-frame",
            "styled-frame",
            "split-slider",
            "timestamp-slider",
            "preview-video",
            "preview-start",
            "preview-duration",
            "render-preview-btn",
            "decade-filter",
            "stock-cards",
            "fps-input",
            "grain-slider",
            "wear-slider",
            "wear-value",
            "splice-flash-select",
            "resolution-select",
            "aspect-select",
            "border-toggle",
            "audio-select",
            "crf-slider",
            "reset-defaults-btn",
            "cli-command",
            "ffmpeg-command",
            "copy-cli-btn",
            "copy-ffmpeg-btn",
            "render-full-btn",
            "render-status-badge",
            "download-mp4-btn",
        }
        missing_ids = required_ids - parser.ids
        assert not missing_ids, f"Missing required UI control IDs: {sorted(missing_ids)}"
        assert parser.roles.get("error-banner") == "alert"
        assert parser.select_options["resolution-select"] == ["480p", "720p", "1080p"]
        assert parser.select_options["splice-flash-select"] == ["none", "start", "end", "both"]
        assert parser.select_options["aspect-select"] == ["crop", "pillarbox", "original"]
        assert parser.select_options["audio-select"] == ["vintage", "silent", "keep"]

        css_resp = client.get("/static/styles.css")
        assert css_resp.status_code == 200
        assert css_resp.headers["content-type"].startswith("text/css")
        assert len(css_resp.text.strip()) > 0
        assert "http://" not in css_resp.text
        for stock in FilmStock:
            assert f".stock-swatch-{stock.value}" not in css_resp.text
        assert "https://" not in css_resp.text

        js_resp = client.get("/static/app.js")
        assert js_resp.status_code == 200
        assert "javascript" in js_resp.headers["content-type"]
        assert len(js_resp.text.strip()) > 0
        assert "http://" not in js_resp.text
        assert "https://" not in js_resp.text


def test_app_js_routes_dom_ids_and_security_hygiene() -> None:
    app = create_app()
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")

    # Never interpolate filenames or FFmpeg stderr via unsafe HTML sinks.
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "AbortController" in js
    assert "URL.revokeObjectURL" in js

    # Swatches and decade pills are data-driven from /api/presets.
    assert "swatch_colors" in js
    assert "options?.decades" in js
    assert 'getElementById("decade-filter")' in js

    # Changing resolution must invalidate the aspect-matched original frame cache key.
    original_key_match = re.search(r"const nextOriginalKey\s*=\s*`([^`]+)`", js)
    assert original_key_match is not None
    assert "${state.settings.aspect}" in original_key_match.group(1)
    assert "${state.settings.resolution}" in original_key_match.group(1)

    # Every getElementById(...) call in app.js must resolve to a real element in index.html.
    parser = _IdAndControlParser()
    parser.feed(html)
    referenced_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
    assert referenced_ids, "Expected app.js to bind UI elements by ID"
    missing_from_html = referenced_ids - parser.ids
    assert not missing_from_html, f"app.js references missing HTML IDs: {sorted(missing_from_html)}"

    # Every /api/... endpoint referenced in app.js must match a registered FastAPI route.
    registered_api_routes = {
        _normalize_route_path(route.path)
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
    }
    referenced_api_paths = {
        _normalize_route_path(match) for match in re.findall(r"""["'`](/api/[^"'`\s]+)["'`]""", js)
    }
    assert referenced_api_paths, "Expected app.js to call /api/* endpoints"
    unknown_routes = referenced_api_paths - registered_api_routes
    assert not unknown_routes, (
        f"app.js calls unregistered API routes: {sorted(unknown_routes)} "
        f"(registered: {sorted(registered_api_routes)})"
    )


def test_app_js_syntax_is_valid() -> None:
    app_js = STATIC_DIR / "app.js"
    node_bin = shutil.which("node")
    if node_bin is not None:
        result = subprocess.run(
            [node_bin, "--check", str(app_js)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"node --check failed: {result.stderr}"
        return

    if JSC_PATH.is_file():
        result = subprocess.run(
            [
                str(JSC_PATH),
                "-e",
                f"new Function(readFile({str(app_js)!r}));",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"jsc syntax check failed: {result.stderr}"
        return

    pytest.skip("Neither node nor JavaScriptCore (jsc) is available for JS syntax validation")


def test_end_to_end_ui_session_workflow(sample_ui_clip: Path, tmp_path: Path) -> None:
    app = create_app(workspace_dir=tmp_path / "ws_ui_e2e")
    with TestClient(app) as client:
        # 1. Load studio page and bootstrap presets.
        assert client.get("/").status_code == 200
        presets_resp = client.get("/api/presets")
        assert presets_resp.status_code == 200
        presets_data = presets_resp.json()
        stocks = [item["stock"] for item in presets_data["presets"]]
        assert stocks == [stock.value for stock in FilmStock]

        # 2. Upload local video clip via /api/probe.
        with sample_ui_clip.open("rb") as handle:
            probe_resp = client.post(
                "/api/probe",
                files={"file": ("studio_test_clip.mp4", handle, "video/mp4")},
            )
        assert probe_resp.status_code == 200, probe_resp.text
        probed = probe_resp.json()
        clip_id = probed["clip_id"]
        assert probed["media_info"]["width"] == 1280
        assert probed["media_info"]["height"] == 720

        settings = {
            "stock": "ektachrome",
            "fps": 24,
            "grain": 0.9,
            "wear": 0.4,
            "splice_flash": "both",
            "resolution": "480p",
            "border": True,
            "audio": "vintage",
            "aspect": "crop",
            "crf": 20,
        }

        # 3. Fetch aligned original + styled before/after preview frames.
        orig_resp = client.post(
            "/api/preview-frame",
            json={"clip_id": clip_id, "timestamp": 0.4, "variant": "original", **settings},
        )
        styled_resp = client.post(
            "/api/preview-frame",
            json={"clip_id": clip_id, "timestamp": 0.4, "variant": "styled", **settings},
        )
        assert orig_resp.status_code == 200
        assert styled_resp.status_code == 200
        assert orig_resp.content.startswith(b"\xff\xd8\xff")
        assert styled_resp.content.startswith(b"\xff\xd8\xff")
        assert orig_resp.content != styled_resp.content

        orig_frame_path = tmp_path / "ui_orig_480p.jpg"
        orig_frame_path.write_bytes(orig_resp.content)
        styled_frame_path = tmp_path / "ui_styled_480p.jpg"
        styled_frame_path.write_bytes(styled_resp.content)
        assert (probe_media(orig_frame_path).width, probe_media(orig_frame_path).height) == (
            640,
            480,
        )
        assert (probe_media(styled_frame_path).width, probe_media(styled_frame_path).height) == (
            640,
            480,
        )

        # 4. Render and fetch a playable short preview MP4.
        preview_resp = client.post(
            "/api/preview-clip",
            json={"clip_id": clip_id, "start": 0.2, "duration": 0.8, **settings},
        )
        assert preview_resp.status_code == 200, preview_resp.text
        preview_data = preview_resp.json()
        preview_media = client.get(preview_data["preview_url"])
        assert preview_media.status_code == 200
        assert preview_media.headers["content-type"] == "video/mp4"
        assert len(preview_media.content) > 0

        # 5. Fetch reproducible CLI and FFmpeg dry-run commands.
        cmd_resp = client.post(
            "/api/command",
            json={"clip_id": clip_id, "preview": False, **settings},
        )
        assert cmd_resp.status_code == 200
        cmd_data = cmd_resp.json()
        assert cmd_data["output_dimensions"] == [640, 480]
        assert cmd_data["cli_command"].startswith("super8 ")
        assert "--preset ektachrome" in cmd_data["cli_command"]
        assert "--resolution 480p" in cmd_data["cli_command"]
        assert "--wear 0.4" in cmd_data["cli_command"]
        assert "--splice-flash both" in cmd_data["cli_command"]
        assert cmd_data["ffmpeg_command"].startswith("ffmpeg ")

        # 6. Submit async full render, poll until completion, and download playable MP4.
        render_resp = client.post("/api/render", json={"clip_id": clip_id, **settings})
        assert render_resp.status_code == 202, render_resp.text
        job_id = render_resp.json()["job_id"]

        deadline = time.monotonic() + 30.0
        final_job: dict[str, object] | None = None
        while time.monotonic() < deadline:
            poll_resp = client.get(f"/api/jobs/{job_id}")
            assert poll_resp.status_code == 200
            payload: dict[str, object] = poll_resp.json()
            if payload["status"] in {"completed", "failed"}:
                final_job = payload
                break
            time.sleep(0.05)

        assert final_job is not None
        assert final_job["status"] == "completed", final_job
        download_url = str(final_job["download_url"])
        dl_resp = client.get(download_url)
        assert dl_resp.status_code == 200
        assert dl_resp.headers["content-type"] == "video/mp4"

        exported = tmp_path / "studio_test_clip_super8.mp4"
        exported.write_bytes(dl_resp.content)
        exported_info = probe_media(exported)
        assert (exported_info.width, exported_info.height) == (640, 480)
        assert exported_info.fps == pytest.approx(24.0, abs=0.5)
        assert exported_info.video_codec == "h264"
        assert exported_info.has_audio is True

        # 7. Clear clip removes workspace media cleanly.
        del_resp = client.delete(f"/api/clips/{clip_id}")
        assert del_resp.status_code == 200
        assert del_resp.json() == {"deleted": True, "clip_id": clip_id}
