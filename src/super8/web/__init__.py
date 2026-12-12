"""Local FastAPI web studio backend for super8."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from super8.web.app import create_app

__all__ = ["create_app"]


def __getattr__(name: str) -> object:
    if name == "create_app":
        from super8.web.app import create_app as _create_app

        return _create_app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
