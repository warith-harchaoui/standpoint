"""Model-free tests for the static build's Python halves (webapp/).

The in-browser journeys (Pyodide boot, the distilled student answering the
engine's calls) are exercised by Playwright out-of-repo; what belongs in CI is
the deterministic Python that ships to the browser:

- ``beh_shim.py`` — the memoized-replay stand-in for best-engine-ai-helper.
  Its whole contract is subtle enough to guard: a miss must raise
  :class:`PendingLLM`, which must NOT be an ``Exception`` (``noun_forms`` wraps
  its model call in ``except Exception`` and would silently swallow the pending
  signal), and a seeded key must replay to a hit.

The module is loaded from ``webapp/`` by path: it is shipped source, not an
installed package.

The lead-magnet gate (``webapp/gate/``, PHP) is exercised end-to-end by
Playwright out-of-repo; here CI guards its deterministic contracts: the
generic-domain blocklist actually separates generic from professional
addresses, the ``.htaccess`` and ``serve.php`` protect the SAME app surface
(the two lists drifting apart is exactly the bug that would leak the app),
and every PHP source parses (when a ``php`` binary is available).
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

_WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
_GATE = _WEBAPP / "gate"


def _load(name: str, path: Path) -> ModuleType:
    """Import a webapp source file by path under module name `name`."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def beh_shim() -> ModuleType:
    """The browser shim, imported fresh from webapp/beh_shim.py."""
    return _load("_test_beh_shim", _WEBAPP / "beh_shim.py")


def test_shim_miss_raises_pending_which_is_not_an_exception(beh_shim: ModuleType) -> None:
    """A cache miss raises PendingLLM, and PendingLLM must bypass `except Exception`.

    `noun_forms` wraps its model call in `except Exception` (naive-plural
    fallback); if PendingLLM were an Exception subclass, the replay signal
    would be swallowed there and the browser could never serve a real answer.
    """
    schema = {"type": "object", "properties": {"x": {"type": "string"}}}
    with pytest.raises(beh_shim.PendingLLM) as excinfo:
        beh_shim.llm.chat("some prompt", engine={}, json_schema=schema)
    assert not isinstance(excinfo.value, Exception)
    payload = excinfo.value.payload()
    assert payload["prompt"] == "some prompt"
    assert payload["schema"] == schema
    assert payload["key"]  # non-empty deterministic key


def test_shim_seeded_answer_replays_as_a_hit(beh_shim: ModuleType) -> None:
    """seed(key, answer) then the SAME call returns the answer (replay converges)."""
    schema = {"type": "object", "properties": {"y": {"type": "integer"}}}
    with pytest.raises(beh_shim.PendingLLM) as excinfo:
        beh_shim.llm.chat("rate things", json_schema=schema)
    beh_shim.seed(excinfo.value.key, {"y": 4})
    assert beh_shim.llm.chat("rate things", json_schema=schema) == {"y": 4}
    # A different prompt is a different key: still pending, not a stale hit.
    with pytest.raises(beh_shim.PendingLLM):
        beh_shim.llm.chat("rate other things", json_schema=schema)


def test_gate_blocklist_separates_generic_from_professional() -> None:
    """The vendored domain list refuses the big generic providers, not companies."""
    domains = set((_GATE / "free_domains.txt").read_text().split())
    assert len(domains) > 5000, "blocklist suspiciously small; vendoring broke"
    for generic in (
        "gmail.com",
        "yahoo.com",
        "yahoo.fr",
        "hotmail.com",
        "outlook.com",
        "icloud.com",
        "protonmail.com",
        "orange.fr",
        "wanadoo.fr",
        "free.fr",
        "laposte.net",
        "mailinator.com",  # disposable providers are refused too
    ):
        assert generic in domains, f"{generic} missing from the blocklist"
    for professional in ("deraison.ai", "anthropic.com", "airbus.com"):
        assert professional not in domains, f"{professional} wrongly blocklisted"


def test_gate_htaccess_and_serve_protect_the_same_app_surface() -> None:
    """The Apache rewrites and serve.php's own matcher must never drift apart.

    .htaccess decides WHICH URLs go through the gate; serve.php re-matches the
    path before serving. A surface listed in one but not the other either
    leaks an app file to anonymous visitors or 404s it for signed-in ones.
    """
    htaccess = (_GATE / "htaccess.dist").read_text()
    serve = (_GATE / "serve.php").read_text()
    for surface in ("index\\.html", "backend-pyodide\\.js", "py|wheels|i18n|vocab|examples"):
        assert surface in htaccess, f".htaccess no longer routes {surface} through the gate"
        assert surface in serve, f"serve.php no longer matches {surface}"
    # The two other denial layers: runtime data, and the library file.
    assert "private" in htaccess
    assert "gate/auth\\.php" in htaccess
    # The self-heal loop: auth.php restores the root .htaccess from the shipped
    # template when a sync drops the dotfile (2026-09-20 prod incident), so the
    # function, its invocation, and the template's presence in the build are
    # all load-bearing.
    auth = (_GATE / "auth.php").read_text()
    assert "function ensure_htaccess" in auth, "self-heal function removed from auth.php"
    assert auth.rstrip().endswith("ensure_htaccess();"), "self-heal no longer runs on require"
    build = (_WEBAPP / "build.py").read_text()
    assert '"htaccess.dist"' in build, "healing template no longer shipped by build.py"


def test_gate_php_sources_parse() -> None:
    """Every PHP file passes `php -l` (skipped where no php binary exists, e.g. CI)."""
    php = shutil.which("php")
    if php is None:
        pytest.skip("no php binary on this machine")
    for source in sorted(_GATE.glob("*.php")):
        result = subprocess.run(
            [php, "-l", str(source)], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, f"{source.name}: {result.stdout}{result.stderr}"


def test_gate_landing_keeps_consent_honeypot_and_seo_anchor() -> None:
    """The landing template ships its legal + anti-bot + SEO integration points."""
    landing = (_GATE / "landing.php").read_text()
    assert landing.count("<!--SEO_HEAD-->") == 1, "build.py's SEO head anchor is gone"
    assert 'name="consent"' in landing, "GDPR consent checkbox removed"
    assert 'name="website"' in landing, "bot honeypot field removed"
    assert "gate/access.php" in landing, "form no longer posts to the gate"


@pytest.fixture(scope="module")
def build() -> ModuleType:
    """webapp/build.py, imported by path (it is a script, not a package module)."""
    return _load("_test_webapp_build", _WEBAPP / "build.py")


def test_static_build_loads_no_third_party_style_before_first_paint(build: ModuleType) -> None:
    from standpoint.webgui import GUI_HTML

    html = build.self_host_styles(GUI_HTML)
    head = html.split("</head>", 1)[0]
    assert "cdn.tailwindcss.com" not in html
    assert "fonts.googleapis.com" not in head and "fonts.gstatic.com" not in head
    assert './static/style/roboto.css"' in head
    # last in <head>, where the CDN injected its rules: utilities still win over the page's <style>
    assert head.rstrip().endswith('<link rel="stylesheet" href="./static/style/tailwind.css" />')


def test_self_host_styles_refuses_a_head_it_does_not_recognise(build: ModuleType) -> None:
    with pytest.raises(SystemExit):
        build.self_host_styles("<html><head></head></html>")


def test_every_font_the_roboto_sheet_names_is_shipped() -> None:
    import re

    sheet = (_WEBAPP / "style" / "roboto.css").read_text()
    names = re.findall(r"url\((fonts/[^)]+)\)", sheet)
    assert names, "roboto.css names no font file"
    missing = [n for n in names if not (_WEBAPP / "style" / n).is_file()]
    assert not missing, f"fonts named by roboto.css but absent: {missing}"
    assert (_WEBAPP / "style" / "tailwind.css").stat().st_size > 1000
