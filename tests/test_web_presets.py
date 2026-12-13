"""Keeps web/src/presets.json in sync with super8.models."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from super8.models import FilmStock

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "export_web_presets", ROOT / "scripts" / "export_web_presets.py"
)
assert _spec is not None and _spec.loader is not None
export_web_presets = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(export_web_presets)


def test_committed_presets_match_fresh_export() -> None:
    committed = (ROOT / "web" / "src" / "presets.json").read_text()
    assert committed == export_web_presets.render_json()


def test_presets_hold_every_stock_with_decade() -> None:
    data = json.loads((ROOT / "web" / "src" / "presets.json").read_text())
    assert [s["stock"] for s in data["stocks"]] == [s.value for s in FilmStock]
    assert len(data["stocks"]) == 17
    assert all(s["decade"].endswith("s") for s in data["stocks"])
    assert data["defaultStock"] == "kodachrome"


def test_check_flag_detects_stale_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    stale = tmp_path / "presets.json"
    stale.write_text("{}\n")
    monkeypatch.setattr(export_web_presets, "PRESETS_PATH", stale)
    assert export_web_presets.main(["--check"]) == 1
