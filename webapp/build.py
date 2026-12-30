"""Compose the static, SFTP-uploadable Standpoint web app.

The static build is the same single-page GUI the FastAPI server serves at
``/gui`` — literally the same HTML string (``standpoint.webgui.GUI_HTML``) —
with two build-time twists:

1. ``backend-pyodide.js`` is injected *before* the page's main script, so the
   page's ``window.backend`` override kicks in and every data operation runs on
   an in-browser Python engine (Pyodide) instead of a server. Uploading the
   resulting folder to any static host (e.g. SFTP to
   https://deraison.ai/standpoint) yields a fully working app: no process to
   run, nothing to maintain server-side.
2. Absolute server URLs (``/static/...``, ``/favicon.ico``,
   ``/site.webmanifest``) become bundle-relative so the app works from any
   mount point.

What lands in the build folder (``dist/`` for short in the rest of this file):

- ``index.html``          the composed page
- ``backend-pyodide.js``  the Pyodide transport + memoized-replay LLM driver
- ``py/beh_shim.py``      browser stand-in for best_engine_ai_helper (see file)
- ``py/glue.py``          the endpoint logic, mirrored from standpoint.api
- ``py/manifest.json``    vendored wheel list, in install order
- ``wheels/*.whl``        standpoint + pure-Python deps absent from Pyodide
                          (langdetect, et_xmlfile, openpyxl)
- ``i18n/<lang>.json``    the GUI string tables, exported so localization
                          needs no Python at page load
- ``examples/*.csv``      the tracked example tables (one per example button)
- ``static/*``            icons + webmanifest (paths rewritten to relative),
                          incl. the sprezzature favicon/PWA set generated from
                          assets/logo.png and the Open Graph card (og-card.png)
- ``robots.txt`` / ``sitemap.xml`` / ``llms.txt`` / ``llms-full.txt`` /
  ``humans.txt``          SEO + GEO indexes (sprezzature-publish site_indexes)
- ``*.md``                the curated Markdown corpus (README, LISEZMOI, GUI,
                          EXAMPLES, EXEMPLES) the indexes cite, served raw
- ``index.php``           the PUBLIC landing page (lead-magnet gate): SEO head,
                          static example figures, professional-email form
- ``gate/*.php``, ``gate/free_domains.txt``, ``gate/track.js``, ``.htaccess``
                          the gate itself (see webapp/gate/auth.php): magic-link
                          auth, per-user activity logs, generic-domain blocklist;
                          the .htaccess routes every app file through the gate
- ``private/``            runtime data (secret, leads, logs), pre-created here
                          with its "Require all denied" .htaccess

The gate needs the host to run PHP (deraison.ai does, 8.1) and to honour
.htaccess rewrites; served without PHP the SAME dist/ degrades to the old
ungated static app (index.html still works directly), which is also how the
local python -m http.server smoke tests keep passing.

``index.html`` additionally carries the deployment head block (canonical URL,
Open Graph / Twitter card, Schema.org JSON-LD) from ``seo/head-seo.html``,
resolved against ``--base-url`` (default: https://deraison.ai/standpoint).

Run from the repo root with the project env active::

    python webapp/build.py --clean --no-gate --model distillation/checkpoints/llm-engine

writes ``$STANDPOINT_SITE_DIR/standpoint/``: the local mirror of the folder served at
https://deraison.ai/standpoint, so deploying is a plain SFTP put of that one
folder, code and model together, nothing else to think about. Its parent
``$STANDPOINT_SITE_DIR`` (the site mirror; ``web/`` in this checkout when the
variable is unset, git-ignored) mirrors the rest of the site (index.php, includes/, the
other projects) and belongs to deraison.ai, not here: this build never creates,
moves or deletes anything there, and ``resolve_out()`` refuses an ``--out``
that would.

Since 2026-09-23 the site is OPEN ACCESS (no email gate); on a host that still
carries the old gate, delete the server-side ``.htaccess``, ``index.php`` and
``gate/`` or every request keeps 302-ing to the login form.

    # Gated variant (magic-link email wall), kept working but no longer deployed:
    python webapp/build.py --clean --model distillation/checkpoints/llm-engine

    # Open-access mirror (sev7n): same recipe, a folder of its own, outside
    # the deraison.ai mirror.
    python webapp/build.py --no-gate --clean --out /path/to/sev7n-standpoint \\
        --base-url https://deraison.ai/standpoint

The Pyodide runtime itself is loaded from the jsDelivr CDN at page load (see
``backend-pyodide.js``): only the wheels built here ship in the folder.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import click

# Repo layout anchors: this file lives in <repo>/webapp/.
WEBAPP = Path(__file__).resolve().parent
REPO = WEBAPP.parent

# Where the build lands, and the one folder this project owns. SITE_DIR is the
# local mirror of the WHOLE deraison.ai site (its index.php, includes/, feeds,
# and the other projects' folders); only the `standpoint/` sub-folder under it
# is ours, and it maps one-to-one to https://deraison.ai/standpoint, so the
# deploy is a plain SFTP put of that single folder. NOTHING else under SITE_DIR
# is ever created, moved or deleted here -- see resolve_out(), which enforces
# it rather than trusting whoever types --out. The mirror's location is the
# machine's business: $STANDPOINT_SITE_DIR names it, and without it the build
# lands in web/ at the repo root (git-ignored).
SITE_DIR = Path(os.environ.get("STANDPOINT_SITE_DIR") or REPO / "web").expanduser().resolve()
OWN_DIR = SITE_DIR / "standpoint"
DIST = OWN_DIR

# Where the bundle is deployed; drives the canonical URL, the OG image URL and
# every absolute URL in sitemap.xml / llms.txt (override with --base-url).
BASE_URL = "https://deraison.ai/standpoint"

# The sprezzature-publish scripts used for the SEO/GEO artifacts.
_SPREZZATURE = Path.home() / ".claude" / "skills" / "sprezzature-publish" / "scripts"

# Pure-Python deps to vendor as wheels, in INSTALL ORDER (dependencies first:
# micropip installs each with deps=False, so order is the dependency resolution).
# Version pins mirror pyproject.toml lower bounds; bump deliberately, not by drift.
VENDORED = ["langdetect==1.0.9", "et_xmlfile", "openpyxl"]


def _run(cmd: list[str]) -> None:
    """Run a subprocess loudly; a non-zero exit aborts the build."""
    print("$", " ".join(cmd))
    subprocess.run(cmd, check=True)


def build_wheels() -> list[str]:
    """Build the vendored wheels (standpoint + pure-Python deps) into dist/wheels.

    Returns
    -------
    list[str]
        Wheel filenames in install order (dependencies before dependents),
        ready for ``py/manifest.json``.
    """
    wheels_dir = DIST / "wheels"
    # Start clean: a version bump would otherwise leave the previous standpoint
    # wheel behind and break the exactly-one pick below.
    if wheels_dir.exists():
        shutil.rmtree(wheels_dir)
    wheels_dir.mkdir(parents=True)
    # --no-deps everywhere: the browser install is deps=False by design (the
    # numeric stack comes from the Pyodide distribution, the LLM helper is
    # shimmed), so the build must not drag in wheels nobody installs.
    for spec in VENDORED:
        _run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-w", str(wheels_dir), spec])
    _run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-w", str(wheels_dir), str(REPO)])

    names = {p.name for p in wheels_dir.glob("*.whl")}

    def pick(prefix: str) -> str:
        """The one wheel whose filename starts with `prefix` (fail loudly otherwise)."""
        found = sorted(n for n in names if n.startswith(prefix))
        if len(found) != 1:
            raise SystemExit(f"expected exactly one {prefix}* wheel, found {found}")
        return found[0]

    # Explicit install order: langdetect and the openpyxl chain first, then
    # standpoint itself (its import pulls all of them plus the shimmed helper).
    return [pick("langdetect"), pick("et_xmlfile"), pick("openpyxl"), pick("standpoint")]


def export_i18n() -> None:
    """Dump each language's GUI string table to dist/i18n/<lang>.json.

    Exported at build time so the page localizes instantly from a static fetch,
    without waiting for the Python engine to boot.
    """
    import standpoint as sp

    out = DIST / "i18n"
    out.mkdir(parents=True, exist_ok=True)
    for lang in sorted(sp.SUPPORTED_LANGS):
        strings = dict(sp.i18n(lang).get("gui") or sp.i18n("en")["gui"])
        (out / f"{lang}.json").write_text(
            json.dumps(strings, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"i18n/{lang}.json ({len(strings)} strings)")


def compose_index(base_url: str, *, gated: bool = True, llm_server: dict | None = None) -> None:
    """Write dist/index.html: GUI_HTML + Pyodide backend + relative URLs + SEO head.

    Parameters
    ----------
    base_url
        Deployment URL, used for the canonical/OG/JSON-LD head block.
    gated
        Whether this build ships the lead-magnet gate. A gate-less build must
        not reference ``gate/track.js``: the file is not copied, so the tag
        would only buy a 404 in every visitor's console.
    llm_server
        Optional ``{url, model, key}`` for a shared OpenAI-compatible inference
        server. Injected as ``window.__standpointLLMServer``; the page decides
        at runtime whether it is actually reachable (an http endpoint cannot be
        called from an https page) and falls back to the in-page model. Absent
        by default, so the public builds stay purely in-browser.
    """
    from standpoint.webgui import GUI_HTML

    html = GUI_HTML
    # Bundle-relative asset URLs, so the app works mounted under /standpoint/.
    html = html.replace('href="/favicon.ico"', 'href="./static/favicon.ico"')
    html = html.replace('href="/site.webmanifest"', 'href="./static/site.webmanifest"')
    html = html.replace('"/static/', '"./static/')
    # The SEO/GEO head block (canonical, Open Graph / Twitter card, JSON-LD) is a
    # deployment concern, so it lives in the build, not in GUI_HTML: the localhost
    # server GUI must never claim the deraison.ai canonical.
    seo_head = (WEBAPP / "seo" / "head-seo.html").read_text(encoding="utf-8")
    seo_head = seo_head.replace("{BASE}", base_url.rstrip("/"))
    html = html.replace("</title>", "</title>\n" + seo_head, 1)
    # Inject the backend override BEFORE the page's main script: the page keeps
    # `window.backend` when one is already defined (see webgui.py's backend layer).
    anchor = "<script>\n// --- tiny state"
    if html.count(anchor) != 1:
        raise SystemExit("GUI_HTML anchor not found: webgui.py layout changed, update build.py")
    tracker = '<script src="./gate/track.js" defer></script>\n' if gated else ""
    # Injected BEFORE backend-pyodide.js, which reads it at module scope.
    server = (
        f"<script>window.__standpointLLMServer = {json.dumps(llm_server)};</script>\n"
        if llm_server
        else ""
    )
    html = html.replace(
        anchor,
        tracker + server + '<script src="./backend-pyodide.js"></script>\n' + anchor,
    )
    html = self_host_styles(html)
    (DIST / "index.html").write_text(html, encoding="utf-8")
    print("index.html composed")


# What GUI_HTML loads from third parties before its first paint, for the localhost
# server GUI. The static build serves both from its own folder instead (see
# webapp/style/): no connection to three other hosts on a phone before the page
# shows, and no Tailwind compiler running in every visitor's browser.
_GOOGLE_FONTS = (
    '  <link rel="preconnect" href="https://fonts.googleapis.com" />\n'
    '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
    '  <link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700;800'
    '&family=Roboto+Serif:wght@400;500;600&family=Roboto+Mono&display=swap" rel="stylesheet" />\n'
)
_TAILWIND_CDN = '  <script src="https://cdn.tailwindcss.com"></script>\n'


def self_host_styles(html: str) -> str:
    """Swap the Google Fonts sheet and the Tailwind CDN for the files of webapp/style/.

    The compiled Tailwind sheet goes at the END of <head>, where the CDN
    injected its rules: utilities keep winning over the page's own <style>
    on equal specificity, exactly as before.
    """
    for block in (_GOOGLE_FONTS, _TAILWIND_CDN):
        if html.count(block) != 1:
            raise SystemExit(
                "GUI_HTML <head> changed: update _GOOGLE_FONTS / _TAILWIND_CDN in build.py"
            )
    html = html.replace(
        _GOOGLE_FONTS, '  <link rel="stylesheet" href="./static/style/roboto.css" />\n', 1
    )
    html = html.replace(_TAILWIND_CDN, "", 1)
    return html.replace(
        "</head>", '  <link rel="stylesheet" href="./static/style/tailwind.css" />\n</head>', 1
    )


def copy_styles(dist: Path) -> None:
    """Copy webapp/style/ (compiled Tailwind, Roboto sheet and fonts) to <dist>/static/style/."""
    dst = dist / "static" / "style"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    shutil.copy2(WEBAPP / "style" / "tailwind.css", dst / "tailwind.css")
    shutil.copy2(WEBAPP / "style" / "roboto.css", dst / "roboto.css")
    shutil.copytree(WEBAPP / "style" / "fonts", dst / "fonts")


def copy_assets(wheel_names: list[str]) -> None:
    """Copy the transport, glue, icons, starter table; write the wheel manifest."""
    (DIST / "py").mkdir(parents=True, exist_ok=True)
    shutil.copy2(WEBAPP / "backend-pyodide.js", DIST / "backend-pyodide.js")
    shutil.copy2(WEBAPP / "beh_shim.py", DIST / "py" / "beh_shim.py")
    shutil.copy2(WEBAPP / "glue.py", DIST / "py" / "glue.py")
    (DIST / "py" / "manifest.json").write_text(json.dumps({"wheels": wheel_names}, indent=1))

    # Icons: start from the server's /static (logo, legacy names some caches may
    # still ask for), then overlay the fuller sprezzature set generated from
    # assets/logo.png (webapp/seo/icons: 16/32/48, apple-touch, 192/512 +
    # maskable PWA icons) and the Open Graph card.
    static_src = REPO / "standpoint" / "static"
    static_dst = DIST / "static"
    if static_dst.exists():
        shutil.rmtree(static_dst)
    shutil.copytree(static_src, static_dst)
    for icon_file in (WEBAPP / "seo" / "icons").iterdir():
        if icon_file.suffix in {".png", ".ico"}:
            shutil.copy2(icon_file, static_dst / icon_file.name)
    shutil.copy2(WEBAPP / "seo" / "og-card.png", static_dst / "og-card.png")

    # One merged manifest: the sprezzature icon set + the app's identity, with
    # URLs relative to the manifest's own location (dist/static/), so the PWA
    # opens the app root, not the static folder.
    manifest = json.loads(
        (WEBAPP / "seo" / "icons" / "site.webmanifest").read_text(encoding="utf-8")
    )
    manifest["description"] = (
        "Turn a comparison table into a labelled 2D positioning map, entirely in your browser."
    )
    manifest["start_url"] = "../"
    manifest["scope"] = "../"
    for icon in manifest.get("icons", []):
        icon["src"] = "./" + icon["src"].lstrip("/")
    (static_dst / "site.webmanifest").write_text(json.dumps(manifest, indent=2))

    # The same tracked example tables the API serves (one per example button),
    # so the two builds boot identically and offer identical datasets. The
    # language matrix is completed here: every dataset ships as <id>.en.csv AND
    # <id>.fr.csv (the base file fills any missing translation), so the page
    # can fetch the current language's variant directly, without 404 probing.
    examples_dst = DIST / "examples"
    examples_dst.mkdir(parents=True, exist_ok=True)
    for csv in (REPO / "examples").glob("*.csv"):
        shutil.copy2(csv, examples_dst / csv.name)
    base_ids = [p.stem for p in examples_dst.glob("*.csv") if "." not in p.stem]
    for base_id in base_ids:
        for lang in ("en", "fr"):
            variant = examples_dst / f"{base_id}.{lang}.csv"
            if not variant.exists():
                shutil.copy2(examples_dst / f"{base_id}.csv", variant)

    # After the static/ rebuild above, which would wipe it.
    copy_styles(DIST)
    print("assets copied")


def gate_assets(base_url: str) -> None:
    """Install the lead-magnet gate: landing page, PHP endpoints, .htaccess.

    The interactive app stays exactly as composed by :func:`compose_index`;
    the gate wraps it at the HTTP layer (see ``webapp/gate/auth.php`` for the
    architecture). The landing page reuses the same SEO head block as the app,
    so gating changes what visitors can DO, not what crawlers can read.
    """
    gate_src = WEBAPP / "gate"
    gate_dst = DIST / "gate"
    gate_dst.mkdir(parents=True, exist_ok=True)
    for name in (
        "auth.php",
        "access.php",
        "login.php",
        "serve.php",
        "track.php",
        "track.js",
        "free_domains.txt",
        # The healing template: auth.php restores the root .htaccess from this
        # copy when an SFTP sync drops or overwrites the dotfile (seen in prod).
        "htaccess.dist",
    ):
        shutil.copy2(gate_src / name, gate_dst / name)

    # The public landing (dist/index.php) carries the deployment SEO head.
    seo_head = (WEBAPP / "seo" / "head-seo.html").read_text(encoding="utf-8")
    seo_head = seo_head.replace("{BASE}", base_url.rstrip("/"))
    landing = (gate_src / "landing.php").read_text(encoding="utf-8")
    if landing.count("<!--SEO_HEAD-->") != 1:
        raise SystemExit("landing.php SEO_HEAD placeholder missing")
    (DIST / "index.php").write_text(landing.replace("<!--SEO_HEAD-->", seo_head), encoding="utf-8")

    shutil.copy2(gate_src / "htaccess.dist", DIST / ".htaccess")

    # Pre-create the runtime data directory already web-denied, so the deny
    # rule is in place from the very first upload (auth.php re-asserts it).
    # private/ ships with its deny rule and NOTHING else: a local dev run leaves
    # magic-link outboxes, a session secret and per-user logs in here, and none
    # of that belongs in an upload. The server makes its own.
    private = DIST / "private"
    if private.exists():
        shutil.rmtree(private)
    private.mkdir(parents=True)
    (private / ".htaccess").write_text("Require all denied\n", encoding="utf-8")
    print("gate installed (index.php, gate/, .htaccess, private/)")


def site_indexes(base_url: str) -> None:
    """Emit robots.txt, sitemap.xml, llms.txt, llms-full.txt and humans.txt into dist/.

    Runs sprezzature-publish's stdlib-only ``site_indexes.py`` over a staged
    corpus: the built ``index.html`` (for the sitemap) plus the repo's curated
    Markdown (README/LISEZMOI, GUI, EXAMPLES/EXEMPLES), which becomes the
    ``llms-full.txt`` full-text body that generative engines read.
    """
    script = _SPREZZATURE / "site_indexes.py"
    if not script.exists():
        print(f"note: {script} not found; skipping robots/sitemap/llms indexes")
        return
    corpus = ["README.md", "LISEZMOI.md", "GUI.md", "EXAMPLES.md", "EXEMPLES.md"]
    # The corpus ships in dist/ too, so every URL the sitemap and llms.txt cite
    # actually resolves — and generative engines get raw Markdown to read.
    for name in corpus:
        shutil.copy2(REPO / name, DIST / name)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        shutil.copy2(DIST / "index.html", stage / "index.html")
        for name in corpus:
            shutil.copy2(REPO / name, stage / name)
        # humans.txt credits: the script reads AUTHORS when present.
        (stage / "AUTHORS").write_text("Warith Harchaoui — https://deraison.ai\n", encoding="utf-8")
        _run(
            [
                sys.executable,
                str(script),
                "--root",
                str(stage),
                "--base-url",
                base_url,
                "--out",
                str(stage),
                "--humans",
                "--name",
                "Standpoint",
                "--summary",
                "Standpoint turns a comparison table into a labelled 2D positioning "
                "map, entirely in the visitor's browser (WebAssembly). By Warith "
                "Harchaoui (https://deraison.ai). Free, BSD 3-Clause.",
            ]
        )
        for name in ("robots.txt", "sitemap.xml", "llms.txt", "llms-full.txt", "humans.txt"):
            if (stage / name).exists():
                shutil.copy2(stage / name, DIST / name)
                print(f"{name} written")


# Extensions deraison.ai's host refuses to serve: any URL ending in one of these
# answers 403 with an HTML error body, whether or not the file exists. Measured
# on 2026-09-25 by probing nonexistent names, so the list reflects the rule and
# not this payload. `.txt`, `.csv`, `.js`, `.css`, `.html`, `.xml`, `.svg`,
# images, `.whl`, `.wasm` and `.webmanifest` all pass.
BLOCKED_EXTS = (
    ".bak",
    ".db",
    ".env",
    ".ini",
    ".json",
    ".lock",
    ".log",
    ".md",
    ".old",
    ".py",
    ".sh",
    ".sql",
    ".sqlite",
    ".toml",
    ".yaml",
    ".yml",
)

# Injected before backend-pyodide.js by --ext-txt, so it is in place before the
# page reads its i18n, before Pyodide is handed py/glue.py, and before
# transformers.js builds the model's own file names.
EXT_TXT_SHIM = """(() => {
  "use strict";
  // Some hosts refuse whole families of extensions outright -- deraison.ai
  // answers 403 to any .py/.json/.md/... URL, even one that points at no file,
  // and the page then parses an HTML error body as code. --ext-txt ships every
  // such payload as <name><ext>.txt and this shim points same-origin reads at
  // that twin. It patches fetch rather than the call sites because
  // transformers.js composes config.json, tokenizer.json and friends itself:
  // there is no call site to edit. Cross-origin reads are left alone, the CDN
  // serving Pyodide and transformers.js having no such rule.
  const BLOCKED = __EXTS__;
  const swap = (u) => {
    try {
      const url = new URL(u, document.baseURI);
      if (url.origin !== location.origin) return null;
      if (!BLOCKED.some((e) => url.pathname.endsWith(e))) return null;
      url.pathname += ".txt";
      return url.href;
    } catch (e) {
      return null;
    }
  };
  const native = window.fetch.bind(window);
  window.fetch = (input, init) => {
    if (typeof input === "string" || input instanceof URL) {
      return native(swap(String(input)) || input, init);
    }
    if (typeof Request !== "undefined" && input instanceof Request) {
      const target = swap(input.url);
      return native(target ? new Request(target, input) : input, init);
    }
    return native(input, init);
  };
})();
"""


def ext_as_txt(base_url: str) -> None:
    """Ship every blocked-extension file as <name><ext>.txt; install the shim.

    A workaround for a hostile host, not a preference: the bytes are unchanged
    and the readers (`Response.json()`, `.text()`) ignore the content type, so
    the only thing that moves is the URL the browser asks for. The generated
    indexes are rewritten too, or they would cite 403s -- but only where they
    point at THIS deployment, leaving the GitHub links they also carry alone.
    """
    shim = EXT_TXT_SHIM.replace("__EXTS__", json.dumps(list(BLOCKED_EXTS)))
    (DIST / "ext-txt.js").write_text(shim, encoding="utf-8")
    index = DIST / "index.html"
    html = index.read_text(encoding="utf-8")
    anchor = '<script src="./backend-pyodide.js"></script>'
    if html.count(anchor) != 1:
        raise SystemExit("backend-pyodide.js tag not found: cannot install the ext shim")
    index.write_text(
        html.replace(anchor, '<script src="./ext-txt.js"></script>\n' + anchor, 1),
        encoding="utf-8",
    )

    renamed = [f for f in sorted(DIST.rglob("*")) if f.is_file() and f.suffix in BLOCKED_EXTS]
    for src in renamed:
        src.rename(src.with_name(src.name + ".txt"))

    # The SEO/GEO indexes cite the Markdown corpus by absolute URL; those URLs
    # just moved. Scope the rewrite to this deployment's own prefix.
    prefix = base_url.rstrip("/")
    moved = {f.name for f in renamed}
    for name in ("sitemap.xml", "llms.txt", "llms-full.txt", "humans.txt", "robots.txt"):
        doc = DIST / name
        if not doc.exists():
            continue
        text = doc.read_text(encoding="utf-8")
        for basename in moved:
            text = text.replace(f"{prefix}/{basename}", f"{prefix}/{basename}.txt")
        doc.write_text(text, encoding="utf-8")

    listing = ", ".join(sorted(moved)) or "none"
    print(f"--ext-txt: {len(renamed)} files shipped as .txt twins ({listing})")


def resolve_out(out: Path, *, clean: bool) -> Path:
    """Resolve ``--out``, refuse anything that is not ours, then (re)create it.

    The default target sits inside a mirror of a live site, one mistyped path
    away from an ``rmtree`` over it, so the two rules are mechanical rather
    than a matter of care:

    1. the target may not BE the mirror, an ancestor of it, or any folder
       inside it other than our own ``standpoint/`` (building elsewhere under
       ``SITE_DIR`` would add files to the site's own tree);
    2. ``--clean`` may only delete a folder a previous build wrote, recognised
       by the two files no other folder would carry together.

    Anything else exits with a message; deleting a folder that is not ours
    stays a manual, deliberate act.
    """
    resolved = out.expanduser().resolve()
    if resolved == SITE_DIR or resolved in SITE_DIR.parents:
        raise SystemExit(
            f"refusing to build into {resolved}: that is the deraison.ai mirror "
            f"itself (or a parent of it). This project owns {OWN_DIR} and nothing else."
        )
    if SITE_DIR in resolved.parents and not (resolved == OWN_DIR or OWN_DIR in resolved.parents):
        raise SystemExit(
            f"refusing to build into {resolved}: inside the deraison.ai mirror, "
            f"only {OWN_DIR} belongs to this project."
        )
    if clean and resolved.exists():
        stamp = ("index.html", "backend-pyodide.js")
        if not all((resolved / f).exists() for f in stamp):
            raise SystemExit(
                f"refusing to --clean {resolved}: it exists but is not a previous "
                f"build of this app (no {' + '.join(stamp)}). Remove it by hand if "
                "that is really what you meant."
            )
        shutil.rmtree(resolved)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


# ``--llm-server`` and ``--llm-server-model`` go together: click checks the pair
# inside the callback and raises a UsageError, which prints the usage line and
# exits 2 exactly as argparse's ``parser.error`` did.
@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--clean", is_flag=True, help="Remove a previous build before building.")
@click.option(
    "--base-url",
    default=BASE_URL,
    show_default=True,
    help="Deployment URL for canonical/OG/sitemap.",
)
@click.option(
    "--llm-server",
    default=None,
    metavar="URL",
    help="Point the Laziness button at a shared OpenAI-compatible server "
    "(e.g. http://gpu1.example:8000) instead of the in-page model. The page "
    "still falls back to the in-page model whenever the server cannot be used "
    "— including from an https page, which browsers forbid from calling an "
    "http endpoint.",
)
@click.option(
    "--llm-server-path",
    default=None,
    metavar="PATH",
    help="Endpoint path on that server (default /v1/chat/completions, which is "
    "raw vLLM; an Open-WebUI gateway answers on /api/chat/completions).",
)
@click.option(
    "--llm-server-credentials",
    is_flag=True,
    help="Send the visitor's cookies with the call, so an SSO session on the "
    "gateway authorises it and no token ships in the page. Requires the server "
    "to name this deployment's origin in Access-Control-Allow-Origin; browsers "
    "refuse credentials against a wildcard.",
)
@click.option(
    "--llm-server-login",
    default=None,
    metavar="URL",
    help="Where a visitor signs in to that server, quoted back to them when the "
    "call comes back unauthenticated.",
)
@click.option(
    "--llm-server-model",
    default=None,
    metavar="NAME",
    help="Model id to ask that server for (required with --llm-server).",
)
@click.option(
    "--model",
    "model_dir",
    type=click.Path(path_type=Path, exists=True, file_okay=False),
    default=None,
    help="Copy this folder in as llm-engine/ inside the build (the distilled "
    "student the page downloads at load, produced by "
    "distillation/scripts/05_export_browser.py). Several hundred MB, so it is "
    "opt-in: without it the bundle expects the folder uploaded separately.",
)
@click.option(
    "--no-gate",
    is_flag=True,
    help="Build the freely accessible app: no landing page, no PHP endpoints, "
    "no .htaccess, no activity tracking (for hosts without PHP, or for a mirror "
    "that is meant to be open).",
)
@click.option(
    "--ext-txt",
    is_flag=True,
    help="Ship every file whose extension the host refuses (.py, .json, .md, "
    ".yaml, .toml, ...) as <name><ext>.txt, and rewrite same-origin reads in "
    "the page. Needed on deraison.ai, which answers 403 to those extensions "
    'across the whole domain — reaching the visitor as "Unexpected token '
    "'<'\" or a SyntaxError on an HTML error body.",
)
@click.option(
    "--out",
    "out_dir",
    type=click.Path(path_type=Path),
    default=DIST,
    show_default=True,
    help="Output folder; use a separate one to keep that build intact. Refused "
    f"if it would write anywhere else inside the {SITE_DIR} mirror.",
)
def main(
    clean: bool,
    base_url: str,
    llm_server: str | None,
    llm_server_path: str | None,
    llm_server_credentials: bool,
    llm_server_login: str | None,
    llm_server_model: str | None,
    model_dir: Path | None,
    no_gate: bool,
    ext_txt: bool,
    out_dir: Path,
) -> None:
    """Build the static Standpoint web app end to end.

    \f

    ``--clean`` wipes a previous build first. Everything after the form feed is
    for readers of the source: click truncates ``--help`` there, so the
    numpydoc block below never reaches the terminal.

    Parameters
    ----------
    clean : bool
        Remove a previous build before building.
    base_url : str
        Deployment URL used for canonical/OG/sitemap.
    llm_server, llm_server_path, llm_server_credentials, llm_server_login, llm_server_model
        Shared-inference-server wiring; the first two require the model id.
    model_dir : Path or None
        Folder copied in as ``llm-engine/``.
    no_gate : bool
        Build without the landing page / PHP gate.
    ext_txt : bool
        Rename host-refused extensions to ``.txt`` and rewrite reads.
    out_dir : Path
        Output folder, validated by :func:`resolve_out`.
    """
    global DIST  # every helper writes relative to this module-level anchor
    DIST = resolve_out(out_dir, clean=clean)

    wheels = build_wheels()
    export_i18n()
    server = None
    if llm_server:
        if not llm_server_model:
            raise click.UsageError("--llm-server needs --llm-server-model")
        server = {"url": llm_server, "model": llm_server_model}
        if llm_server_path:
            server["path"] = llm_server_path
        if llm_server_credentials:
            server["credentials"] = "include"
        if llm_server_login:
            server["loginUrl"] = llm_server_login
        print(f"shared inference server wired in: {llm_server} ({llm_server_model})")
    compose_index(base_url, gated=not no_gate, llm_server=server)
    copy_assets(wheels)
    if model_dir:
        model_dst = DIST / "llm-engine"
        if model_dst.exists():
            shutil.rmtree(model_dst)
        shutil.copytree(model_dir, model_dst)
        size = sum(f.stat().st_size for f in model_dst.rglob("*") if f.is_file())
        print(f"llm-engine/ copied ({size / 1e6:.0f} MB)")
    if no_gate:
        print("gate skipped (--no-gate): index.html is the entry point, open access")
    else:
        gate_assets(base_url)
    site_indexes(base_url)
    if ext_txt:
        ext_as_txt(base_url)
    total = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file())
    print(f"\n{DIST} ready ({total / 1e6:.1f} MB before the CDN-served Pyodide runtime).")
    print("Upload the CONTENTS of that folder to the web folder it mirrors (/standpoint).")
    if no_gate:
        print("Open access: if the server still carries the old gate, delete its")
        print(".htaccess, index.php and gate/ there, or requests keep 302-ing to")
        print("the login form. Leave private/ alone (it holds the collected leads).")
    else:
        print("Dotfiles included (.htaccess). Do NOT use a mirroring sync that deletes")
        print("remote files: private/ on the server holds the leads and the session secret.")


if __name__ == "__main__":
    main()
