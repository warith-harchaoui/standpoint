"""The model a caller chose reaches every model call, the written analysis included.

``positioning(model=...)`` handed the model to pole naming and noun naming,
but ``Positioning`` did not keep it: ``to_markdown`` and ``export`` then wrote
the analysis with the default model. On a machine without that default, the
caller who passed ``--model`` got an empty analysis after a timeout.

No model server is needed: the transport is replaced by a recorder.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import standpoint as sp

TABLE = Path(__file__).resolve().parent.parent / "examples" / "laptops.csv"
CHOSEN = "tiny-model"


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch) -> list[str | None]:
    """Record the ``model=`` of every transport call, answering each in its own shape."""
    calls: list[str | None] = []

    def chat(prompt, **kwargs):
        calls.append(kwargs.get("model"))
        props = (kwargs.get("json_schema") or {}).get("properties", {})
        if "left" in props:
            return {"left": "Cheap", "right": "Powerful", "bottom": "Heavy", "top": "Portable"}
        if "singular" in props:
            return {"singular": "Laptop", "plural": "Laptops"}
        return "A short reading of the map."

    monkeypatch.setattr(sp.llm, "chat", chat)
    monkeypatch.setattr(sp, "engine", lambda: {"vlm": {"model": "the-default"}})
    return calls


def test_positioning_keeps_the_model(seen: list[str | None]) -> None:
    pos = sp.positioning(str(TABLE), model=CHOSEN)
    assert pos.model == CHOSEN


def test_to_markdown_uses_the_chosen_model(seen: list[str | None]) -> None:
    pos = sp.positioning(str(TABLE), model=CHOSEN)
    seen.clear()
    pos.to_markdown()
    assert seen and set(seen) == {CHOSEN}


def test_export_uses_the_chosen_model(seen: list[str | None], tmp_path: Path) -> None:
    pos = sp.positioning(str(TABLE), model=CHOSEN)
    seen.clear()
    pos.export(str(tmp_path))
    assert seen and set(seen) == {CHOSEN}


def test_run_passes_the_model_to_every_call(seen: list[str | None], tmp_path: Path) -> None:
    sp.run(str(TABLE), outdir=str(tmp_path), model=CHOSEN)
    assert seen and set(seen) == {CHOSEN}


def test_no_model_keeps_the_resolved_default(seen: list[str | None]) -> None:
    pos = sp.positioning(str(TABLE))
    pos.to_markdown()
    assert pos.model is None
    assert seen and set(seen) == {None}
