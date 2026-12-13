"""Export film stock presets from super8.models to web/src/presets.json."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any

from super8.models import STOCK_PRESETS, FilmStock

PRESETS_PATH = Path(__file__).resolve().parent.parent / "web" / "src" / "presets.json"
DEFAULT_STOCK = FilmStock.KODACHROME


def _jsonable(value: Any) -> Any:
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    return value


def build_presets() -> dict[str, Any]:
    """Return every stock preset, in FilmStock order, as JSON-serializable data."""
    stocks = [
        {field.name: _jsonable(getattr(preset, field.name)) for field in fields(preset)}
        for preset in STOCK_PRESETS.values()
    ]
    return {"defaultStock": DEFAULT_STOCK.value, "stocks": stocks}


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
