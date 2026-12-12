"""Unit and integration tests for the super8-ui launcher and core CLI isolation."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import pytest
import uvicorn

from super8 import FilmDecade, FilmStock, __version__
from super8.web import create_app, launcher

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
LAUNCHER_PATH = SRC_DIR / "super8" / "web" / "launcher.py"


class _ThreadSafeUvicornServer(uvicorn.Server):
    """Uvicorn server variant that skips signal registration on worker threads."""

    def install_signal_handlers(self) -> None:
        return None


def _pick_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    assert isinstance(port, int)
    return port


def test_parser_defaults_custom_flags_and_invalid_ports(
    capsys: pytest.CaptureFixture[str],
) -> None:
    parser = launcher.build_parser()

    defaults = parser.parse_args([])
    assert defaults.host == "127.0.0.1"
    assert defaults.port == 8000
    assert defaults.no_open is False

    custom = parser.parse_args(["--host", "localhost", "--port", "9123", "--no-open"])
    assert custom.host == "localhost"
    assert custom.port == 9123
    assert custom.no_open is True

    with pytest.raises(SystemExit) as help_exit:
        parser.parse_args(["--help"])
    assert help_exit.value.code == 0
    help_out = capsys.readouterr().out
    assert "--host" in help_out
    assert "--port" in help_out
    assert "--no-open" in help_out
    assert "--version" in help_out
    assert "127.0.0.1" in help_out
    assert "8000" in help_out

    with pytest.raises(SystemExit) as version_exit:
        parser.parse_args(["--version"])
    assert version_exit.value.code == 0
    assert capsys.readouterr().out.strip() == f"super8-ui {__version__}"

    for bad_port in ("0", "65536", "-5", "abc"):
        with pytest.raises(SystemExit) as bad_exit:
            parser.parse_args(["--port", bad_port])
        assert bad_exit.value.code == 2
        assert "1 and 65535" in capsys.readouterr().err


def test_launcher_has_zero_top_level_third_party_imports() -> None:
    tree = ast.parse(LAUNCHER_PATH.read_text(encoding="utf-8"), filename=str(LAUNCHER_PATH))
    allowed_roots = set(sys.stdlib_module_names) | {"super8"}

    top_level_roots: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                top_level_roots.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level_roots.add(node.module.split(".", 1)[0])

    unexpected = sorted(top_level_roots - allowed_roots)
    assert unexpected == []


def test_missing_ui_dependencies_reports_actionable_install_hint(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    real_find_spec = importlib.util.find_spec

    def _fake_find_spec(name: str, package: str | None = None) -> object:
        if name in {"fastapi", "uvicorn", "python_multipart", "multipart"}:
            return None
        return real_find_spec(name, package)

    monkeypatch.setattr(importlib.util, "find_spec", _fake_find_spec)

    exit_code = launcher.main(["--no-open"])
    stderr = capsys.readouterr().err

    assert exit_code == 1
    assert "fastapi" in stderr
    assert "uvicorn" in stderr
    assert "python-multipart" in stderr
    assert "uv sync --extra ui" in stderr
    assert "super8[ui]" in stderr


def test_missing_ffmpeg_reports_actionable_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("super8.ffmpeg.shutil.which", lambda _name: None)

    exit_code = launcher.main(["--no-open"])
    stderr = capsys.readouterr().err

    assert exit_code == 1
    assert "ffprobe" in stderr
    assert "PATH" in stderr


def test_launch_invokes_uvicorn_honors_no_open_and_warns_on_non_loopback(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import super8.web.app as web_app

    fake_app = object()
    create_calls: list[bool] = []
    uvicorn_calls: list[tuple[object, str, int]] = []
    scheduled_urls: list[str] = []
    cancelled_timers: list[bool] = []

    class _FakeTimer:
        def cancel(self) -> None:
            cancelled_timers.append(True)

    def _fake_create_app() -> Any:
        create_calls.append(True)
        return fake_app

    def _fake_uvicorn_run(app: Any, *, host: str, port: int) -> None:
        uvicorn_calls.append((app, host, port))

    def _fake_schedule_browser_open(url: str, *, delay_seconds: float = 0.75) -> Any:
        assert delay_seconds > 0
        scheduled_urls.append(url)
        return _FakeTimer()

    monkeypatch.setattr(web_app, "create_app", _fake_create_app)
    monkeypatch.setattr(uvicorn, "run", _fake_uvicorn_run)
    monkeypatch.setattr(launcher, "schedule_browser_open", _fake_schedule_browser_open)

    # Default loopback bind with --no-open: no browser timer, no security warning.
    assert launcher.main(["--no-open"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "http://127.0.0.1:8000" in captured.out
    assert uvicorn_calls == [(fake_app, "127.0.0.1", 8000)]
    assert scheduled_urls == []
    assert len(create_calls) == 1

    # Default auto-open without --no-open schedules browser open and cancels timer on exit.
    assert launcher.main(["--port", "8765"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert scheduled_urls == ["http://127.0.0.1:8765"]
    assert cancelled_timers == [True]
    assert uvicorn_calls[-1] == (fake_app, "127.0.0.1", 8765)

    # Non-loopback host emits a clear unauthenticated local-only security warning.
    assert launcher.main(["--host", "0.0.0.0", "--port", "8123", "--no-open"]) == 0
    captured = capsys.readouterr()
    assert "non-loopback" in captured.err
    assert "unauthenticated" in captured.err
    assert uvicorn_calls[-1] == (fake_app, "0.0.0.0", 8123)


def test_core_cli_and_launcher_help_run_without_site_packages() -> None:
    isolated_env = {
        "PYTHONPATH": str(SRC_DIR),
        "PATH": os.environ.get("PATH", ""),
    }

    # Confirm site-packages are genuinely excluded under `python -S`.
    check_no_fastapi = subprocess.run(
        [sys.executable, "-S", "-c", "import fastapi"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_no_fastapi.returncode != 0

    version_proc = subprocess.run(
        [sys.executable, "-S", "-m", "super8", "--version"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert version_proc.returncode == 0, version_proc.stderr
    assert version_proc.stdout.strip() == f"super8 {__version__}"

    presets_proc = subprocess.run(
        [sys.executable, "-S", "-m", "super8", "--list-presets"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert presets_proc.returncode == 0, presets_proc.stderr
    assert "kodachrome" in presets_proc.stdout
    assert "ektachrome" in presets_proc.stdout
    assert "trix" in presets_proc.stdout

    help_proc = subprocess.run(
        [sys.executable, "-S", "-m", "super8", "--help"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert help_proc.returncode == 0, help_proc.stderr
    assert "usage: super8" in help_proc.stdout

    # Launcher --help works without third-party packages, and running it shows the install hint.
    ui_help_proc = subprocess.run(
        [sys.executable, "-S", "-m", "super8.web.launcher", "--help"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ui_help_proc.returncode == 0, ui_help_proc.stderr
    assert "usage: super8-ui" in ui_help_proc.stdout

    ui_missing_proc = subprocess.run(
        [sys.executable, "-S", "-m", "super8.web.launcher", "--no-open"],
        env=isolated_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ui_missing_proc.returncode == 1
    assert "uv sync --extra ui" in ui_missing_proc.stderr
    assert "super8[ui]" in ui_missing_proc.stderr


def test_live_uvicorn_http_smoke(tmp_path: Path) -> None:
    port = _pick_free_loopback_port()
    app = create_app(workspace_dir=tmp_path / "live_smoke_ws")
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )
    server = _ThreadSafeUvicornServer(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.monotonic() + 5.0
        while not server.started:
            if not thread.is_alive():
                pytest.fail("Live uvicorn server exited before starting.")
            if time.monotonic() > deadline:
                pytest.fail("Timed out waiting for live uvicorn server to start.")
            time.sleep(0.05)

        base_url = f"http://127.0.0.1:{port}"

        with urllib.request.urlopen(f"{base_url}/", timeout=5.0) as index_resp:
            assert index_resp.status == 200
            assert "text/html" in index_resp.headers.get("Content-Type", "")
            html_body = index_resp.read().decode("utf-8")
            assert "Super 8 Studio" in html_body

        with urllib.request.urlopen(f"{base_url}/api/health", timeout=5.0) as health_resp:
            assert health_resp.status == 200
            health_payload = json.loads(health_resp.read().decode("utf-8"))
            assert health_payload == {"name": "super8", "version": __version__, "status": "ok"}

        with urllib.request.urlopen(f"{base_url}/api/presets", timeout=5.0) as presets_resp:
            assert presets_resp.status == 200
            presets_payload = json.loads(presets_resp.read().decode("utf-8"))
            preset_stocks = {item["stock"] for item in presets_payload["presets"]}
            assert preset_stocks == {stock.value for stock in FilmStock}
            assert all(item["decade"] for item in presets_payload["presets"])
            assert presets_payload["options"]["decades"] == [d.value for d in FilmDecade]
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        assert not thread.is_alive(), "Live uvicorn server thread did not shut down cleanly."
