"""
Every console script answers ``--help`` and returns, instead of serving.

``standpoint-gui`` and ``standpoint-mcp`` read their bind from the environment
and ignored their arguments, so ``standpoint-gui --help`` started a server and
never returned: the 0.13.2 release check sat on it for nine hours. Each script
named in ``[project.scripts]`` now runs with ``--help`` under a timeout and must
print a click usage line.

Author
------
Warith HARCHAOUI <warithmetics@deraison.ai>
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _scripts() -> list[tuple[str, str]]:
    # Read rather than parsed: ``tomllib`` is 3.11+.
    manifest = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    block = manifest.split("[project.scripts]", 1)[1].split("\n[", 1)[0]
    return re.findall(r'^([\w-]+)\s*=\s*"([\w.]+):(\w+)"', block, re.M)


@pytest.mark.parametrize(("name", "module", "func"), _scripts())
def test_the_command_answers_help(name: str, module: str, func: str) -> None:
    # Without the [mcp] extra, standpoint-mcp exits on purpose with the install
    # line; a CI job that installs only [dev,gui] has nothing to ask it.
    if module == "standpoint.mcp" and importlib.util.find_spec("fastmcp") is None:
        pytest.skip('standpoint-mcp needs the [mcp] extra: pip install "standpoint[mcp]"')
    code = f"import sys; from {module} import {func}; sys.argv[0] = {name!r}; {func}()"
    proc = subprocess.run(
        [sys.executable, "-c", code, "--help"],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    assert "Usage:" in proc.stdout, proc.stdout[:400]
