"""Command-line launcher for the local Super 8 web studio."""

from __future__ import annotations

import argparse
import importlib.util
import ipaddress
import sys
import threading
import webbrowser
from collections.abc import Sequence

from super8 import __version__
from super8.errors import Super8Error
from super8.ffmpeg import find_binary

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
BROWSER_OPEN_DELAY_SECONDS = 0.75

_UI_DEPENDENCIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("fastapi", ("fastapi",)),
    ("uvicorn", ("uvicorn",)),
    ("python-multipart", ("python_multipart", "multipart")),
)

_UI_INSTALL_HINT = "Install them with `uv sync --extra ui` or `pip install 'super8[ui]'`."


def _parse_port(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("port must be an integer between 1 and 65535.") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be an integer between 1 and 65535.")
    return port


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``super8-ui`` launcher."""
    parser = argparse.ArgumentParser(
        prog="super8-ui",
        description="Launch the local Super 8 web studio.",
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help="Host interface to bind the local server to (default: %(default)s).",
    )
    parser.add_argument(
        "--port",
        type=_parse_port,
        default=DEFAULT_PORT,
        help="TCP port to listen on, from 1 to 65535 (default: %(default)s).",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not automatically open the studio URL in your default web browser.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def check_ui_dependencies() -> list[str]:
    """Return missing optional ``[ui]`` package names required to run the web studio."""
    missing: list[str] = []
    for package_name, module_names in _UI_DEPENDENCIES:
        if not any(importlib.util.find_spec(module) is not None for module in module_names):
            missing.append(package_name)
    return missing


def is_loopback_host(host: str) -> bool:
    """Return True when ``host`` resolves syntactically to a local loopback address."""
    normalized = host.strip().strip("[]").lower()
    if normalized == "localhost":
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def build_studio_url(host: str, port: int) -> str:
    """Format the local studio HTTP URL for display and browser opening."""
    normalized = host.strip().strip("[]")
    if normalized == "0.0.0.0":
        browser_host = DEFAULT_HOST
    elif normalized == "::":
        browser_host = "::1"
    else:
        browser_host = normalized
    if ":" in browser_host:
        return f"http://[{browser_host}]:{port}"
    return f"http://{browser_host}:{port}"


def schedule_browser_open(
    url: str,
    *,
    delay_seconds: float = BROWSER_OPEN_DELAY_SECONDS,
) -> threading.Timer:
    """Schedule opening ``url`` in the default browser on a daemon timer thread."""
    timer = threading.Timer(delay_seconds, webbrowser.open, args=(url,))
    timer.daemon = True
    timer.start()
    return timer


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``super8-ui`` launcher and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    missing = check_ui_dependencies()
    if missing:
        missing_list = ", ".join(missing)
        print(
            f"super8-ui: error: missing optional UI dependencies: {missing_list}.\n"
            f"{_UI_INSTALL_HINT}",
            file=sys.stderr,
        )
        return 1

    try:
        find_binary("ffprobe")
        find_binary("ffmpeg")
    except Super8Error as exc:
        print(f"super8-ui: error: {exc}", file=sys.stderr)
        return 1

    host: str = args.host
    port: int = args.port

    if not is_loopback_host(host):
        print(
            f"super8-ui: warning: binding to non-loopback host '{host}'. "
            "Super 8 Studio is unauthenticated and intended for local-only use.",
            file=sys.stderr,
        )

    try:
        import uvicorn

        from super8.web.app import create_app
    except ModuleNotFoundError as exc:
        print(
            f"super8-ui: error: missing optional UI dependency ({exc.name}).\n{_UI_INSTALL_HINT}",
            file=sys.stderr,
        )
        return 1

    url = build_studio_url(host, port)
    print(f"Starting Super 8 Studio at {url} (Press Ctrl+C to stop)")

    timer: threading.Timer | None = None
    if not args.no_open:
        timer = schedule_browser_open(url)

    try:
        uvicorn.run(create_app(), host=host, port=port)
    finally:
        if timer is not None:
            timer.cancel()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
