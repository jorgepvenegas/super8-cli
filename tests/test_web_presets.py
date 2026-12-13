"""Keeps web/src/presets.json in sync with super8.models."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from super8 import filtergraph
from super8.errors import InvalidOptionError
from super8.models import RESOLUTION_DIMENSIONS, FilmStock, RenderOptions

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


def _engine() -> dict[str, object]:
    data = json.loads((ROOT / "web" / "src" / "presets.json").read_text())
    engine: dict[str, object] = data["engine"]
    return engine


def test_engine_resolutions_and_defaults_match_models() -> None:
    engine = _engine()
    assert engine["resolutions"] == {
        res.value: list(dims) for res, dims in RESOLUTION_DIMENSIONS.items()
    }
    defaults = RenderOptions()
    exported = engine["defaults"]
    assert isinstance(exported, dict)
    assert exported["resolution"] == "720p"
    assert (exported["fps"], exported["grain"], exported["border"]) == (
        defaults.fps,
        defaults.grain,
        defaults.border,
    )
    assert exported["aspect"] == defaults.aspect.value
    assert exported["splice_flash"] == defaults.splice_flash.value
    assert exported["preview_seconds"] is None


@pytest.mark.parametrize("name", ["grain", "wear"])
def test_engine_ranges_are_the_bounds_render_options_accepts(name: str) -> None:
    ranges = _engine()["ranges"]
    assert isinstance(ranges, dict)
    low, high = ranges[name]
    RenderOptions(**{name: low})
    RenderOptions(**{name: high})
    for outside in (low - 0.01, high + 0.01):
        with pytest.raises(InvalidOptionError):
            RenderOptions(**{name: outside})


def test_engine_tables_match_filtergraph_constants() -> None:
    engine = _engine()
    assert engine["scratch_tracks"] == json.loads(json.dumps(filtergraph._SCRATCH_TRACKS))
    assert engine["dust_specs"] == json.loads(json.dumps(filtergraph._DUST_SPECS))
    assert engine["reference_short_edge"] == 720.0
    flash = engine["splice_flash"]
    assert isinstance(flash, dict)
    assert flash["duration"] == filtergraph._SPLICE_FLASH_DURATION
    assert flash["color_bands"][0] == ["0xFFF4DC", 0.62]


def test_changing_a_table_value_makes_check_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    scratch = list(filtergraph._SCRATCH_TRACKS)
    scratch[0] = (0.99, *scratch[0][1:])
    monkeypatch.setattr(filtergraph, "_SCRATCH_TRACKS", tuple(scratch))
    assert export_web_presets.main(["--check"]) == 1


def test_engine_exports_the_filters_the_cli_hands_ffmpeg() -> None:
    engine = _engine()
    luts = engine["halation_luts"]
    mixers = engine["mono_mixers"]
    assert isinstance(luts, dict) and isinstance(mixers, dict)
    assert set(luts) == {s.value for s in FilmStock}
    assert set(mixers) == {"nitrate", "plusx", "trix", "doublex"}
    # Nitrate has its own LUT; Kodachrome falls back to the CLI default.
    assert luts["nitrate"] == [[180.0, 2.5], [195.0, 2.0], [220.0, 1.1]]
    assert luts["kodachrome"] == [[170.0, 2.8], [200.0, 1.6], [230.0, 0.7]]
    assert mixers["plusx"] == [0.32, 0.56, 0.12] * 3
    assert mixers["nitrate"][:3] == [0.365, 0.638, 0.137]
