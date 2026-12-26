"""The quick start writes the very table it then reads.

``examples/programming_languages.csv`` lives in the repository, not in the
PyPI package, so a newcomer coming from PyPI had no file for the first command
(DX review, 2026-12-21). The quick start now writes it with a heredoc; this
test keeps that heredoc identical to the file in ``examples/``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("name", ["README.md", "LISEZMOI.md"])
def test_the_heredoc_matches_the_example_file(name: str) -> None:
    text = (_ROOT / name).read_text(encoding="utf-8")
    match = re.search(
        r"cat > examples/programming_languages\.csv <<'CSV'\n(.*?)\nCSV\n", text, re.S
    )
    assert match, f"{name}: the quick start no longer writes its table"
    expected = (_ROOT / "examples" / "programming_languages.csv").read_text(encoding="utf-8")
    assert match.group(1) == expected.rstrip("\n")


def test_a_silent_model_is_named_with_the_way_out(monkeypatch, caplog) -> None:
    """ "LLM unavailable" alone left a newcomer waiting with no next step."""
    import logging

    import standpoint as sp

    table = sp.parse_table(str(_ROOT / "examples" / "programming_languages.csv"))
    result = sp.analyze(table)

    def timeout(*_a, **_k):
        raise RuntimeError("Read timed out. (read timeout=120.0)")

    monkeypatch.setattr(sp.llm, "chat", timeout)
    with caplog.at_level(logging.ERROR, logger="standpoint"), pytest.raises(RuntimeError):
        sp.axis_poles(result, model="tiny-model:1b")
    message = caplog.text
    assert "'tiny-model:1b'" in message and "--model" in message and "timed out" in message


def test_help_does_not_load_scikit_learn() -> None:
    """scikit-learn took half of the 20 s ``standpoint --help`` used to cost."""
    import subprocess
    import sys

    code = "import sys, standpoint.cli; print('sklearn' in sys.modules)"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert proc.stdout.strip() == "False", proc.stderr
