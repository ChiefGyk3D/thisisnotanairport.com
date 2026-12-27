from __future__ import annotations

import functools
import http.server
import re
import shutil
import socketserver
import threading
from pathlib import Path
from typing import Self

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
NAV_JS = PUBLIC_DIR / "nav.js"
NAV_CSS = PUBLIC_DIR / "nav.css"
ABOUT_HTML = PUBLIC_DIR / "about.html"
HEADERS_FILE = PUBLIC_DIR / "_headers"

ATTRACTION_ASSETS = (
    "arrivals.js",
    "arrivals.css",
    "checkin.js",
    "checkin.css",
    "tsa.js",
    "tsa.css",
    "lostfound.js",
    "lostfound.css",
    "complaints.js",
    "complaints.css",
    "sponsors.js",
    "sponsors.css",
    "rewards.js",
    "rewards.css",
)


def parse_public_headers() -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw_line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()
    assert "Content-Security-Policy" in headers, "public/_headers must define CSP"
    return headers


class _ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


def _make_csp_handler(
    directory: Path, response_headers: dict[str, str], request_log: list[str]
):
    class _CSPHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:
            request_log.append(self.path)
            super().do_GET()

        def end_headers(self) -> None:
            for key, value in response_headers.items():
                self.send_header(key, value)
            super().end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return

    return functools.partial(_CSPHandler, directory=str(directory))


class _LocalCSPServer:
    def __init__(self, root: Path, headers: dict[str, str]) -> None:
        self.root = root
        self.headers = headers
        self.requests: list[str] = []
        self._server: _ReusableTCPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> Self:
        handler = _make_csp_handler(self.root, self.headers, self.requests)
        self._server = _ReusableTCPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    @property
    def base_url(self) -> str:
        assert self._server is not None
        port = self._server.server_address[1]
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *args: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)


def _copy_core_public_assets(target_dir: Path) -> None:
    for name in (
        "BarlowCondensed_700Bold.ttf",
        "OFL.txt",
        "about.html",
        "board.js",
        "flights.js",
        "index.html",
        "nav.css",
        "nav.js",
        "sky.svg",
        "style.css",
        "tux.png",
    ):
        shutil.copy2(PUBLIC_DIR / name, target_dir / name)


def _write_stub_module(
    target_dir: Path, slug: str, global_name: str, marker_text: str
) -> None:
    (target_dir / f"{slug}.css").write_text(
        f".stub-{slug} {{ border: 2px solid #fbb03b; padding: 12px; background: #121212; color: #f8f6f1; }}\n",
        encoding="utf-8",
    )
    (target_dir / f"{slug}.js").write_text(
        f"""(function (global) {{
  'use strict';
  global.__navTestState = global.__navTestState || {{ mounts: [], destroys: [], contexts: [] }};
  global.{global_name} = Object.freeze({{
    mount: function (containerEl, context) {{
      global.__navTestState.mounts.push('{slug}');
      global.__navTestState.contexts.push({{ slug: '{slug}', context: context || null }});
      var box = containerEl.ownerDocument.createElement('div');
      box.className = 'stub-{slug}';
      box.setAttribute('data-stub-panel', '{slug}');
      var title = containerEl.ownerDocument.createElement('h3');
      title.textContent = '{marker_text}';
      var note = containerEl.ownerDocument.createElement('p');
      note.textContent = context && context.tag ? 'Context: ' + context.tag : 'Context: none';
      box.appendChild(title);
      box.appendChild(note);
      containerEl.replaceChildren(box);
      return Object.freeze({{
        destroy: function () {{
          global.__navTestState.destroys.push('{slug}');
          containerEl.replaceChildren();
        }},
      }});
    }},
  }});
}})(window);
""",
        encoding="utf-8",
    )


def _write_harness(
    target_dir: Path,
    available_sections: list[str] | None = None,
    *,
    include_stubs: tuple[str, ...] = (
        "tsa",
        "lostfound",
        "complaints",
        "sponsors",
        "rewards",
    ),
) -> None:
    _copy_core_public_assets(target_dir)

    stub_specs = {
        "tsa": ("IDGAFTSA", "TSA Checkpoint Ready"),
        "lostfound": ("IDGAFLostFound", "Lost & Found Desk Ready"),
        "complaints": ("IDGAFComplaints", "Complaint Shredder Ready"),
        "sponsors": ("IDGAFSponsors", "Parody Sponsors Wall Ready"),
        "rewards": ("IDGAFRewards", "Frequent Fucker Rewards Ready"),
    }
    for slug in include_stubs:
        global_name, marker_text = stub_specs[slug]
        _write_stub_module(target_dir, slug, global_name, marker_text)

    avail_js = "undefined" if available_sections is None else repr(available_sections)
    (target_dir / "harness.js").write_text(
        f"""(function () {{
  'use strict';
  window.__navChanges = [];
  var navContainer = document.getElementById('nav-container');
  var mountHost = document.getElementById('nav-stage');
  var boardEl = document.getElementById('board-section');
  window.__navCtrl = window.IDGAFNav.mount(navContainer, {{
    availableSections: {avail_js},
    mountHostEl: mountHost,
    boardEl: boardEl,
    getContext: function (sectionId) {{
      return {{ tag: 'ctx-' + sectionId }};
    }},
    onSectionChange: function (detail) {{
      window.__navChanges.push({{
        id: detail.id,
        previousId: detail.previousId,
        status: detail.status,
        error: detail.error,
      }});
    }},
  }});
}})();
""",
        encoding="utf-8",
    )

    (target_dir / "harness.html").write_text(
        """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nav Harness | ChiefGyk3D International</title>
<link rel="icon" href="tux.png">
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="nav.css">
</head>
<body>
<main>
<header>
<div><small><b>///</b> CHIEFGYK3D INTERNATIONAL</small>
<h1>THIS IS NOT AN <em>AIRPORT.</em></h1>
<p>There is no need to announce your departure.</p></div>
<img src="tux.png" alt="Renegade Tux giving you the finger">
</header>
<div id="nav-container"></div>
<section id="nav-stage" hidden></section>
<section id="board-section" aria-label="Departures board">
<div class="bar">
<h2>DEPARTURES</h2>
<span class="clock">LOCAL TIME <time></time></span>
<button id="sound" aria-label="Flap sound" aria-pressed="false" title="Toggle flap sound">S</button>
</div>
<div class="grid labels"><span>Time</span><span>Flight</span><span>Destination</span><span>Gate</span><span>Status</span></div>
<div id="rows"></div>
<div class="controls"><span id="page"></span><div id="dots"></div>
<button id="prev" aria-label="Previous flights">&lt;</button>
<button id="pause" aria-label="Pause rotation">II</button>
<button id="next" aria-label="Next flights">&gt;</button></div>
</section>
<footer><div><strong>Still leaving?</strong> Your boarding pass is ready.</div>
<button id="leave">Proceed to Fuck Off</button></footer>
</main>
<dialog aria-labelledby="passTitle">
<button id="close" aria-label="Close">x</button>
<small>CHIEFGYK3D INTERNATIONAL</small><h2 id="passTitle">BOARDING PASS</h2>
<h2 id="dest"></h2><div id="details"></div>
<button id="print">Print pass</button> <a id="exit">Exit terminal</a>
</dialog>
<script src="flights.js"></script>
<script src="board.js"></script>
<script src="nav.js"></script>
<script src="harness.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )


def test_static_hygiene_csp_and_no_em_dashes() -> None:
    for path in (NAV_JS, NAV_CSS, ABOUT_HTML):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found em dash in {path.name}"
        assert "\u2013" not in text, f"Found en dash in {path.name}"

    nav_js = NAV_JS.read_text(encoding="utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "Function(",
    ):
        assert forbidden not in nav_js, f"Forbidden sink {forbidden} found in nav.js"
    assert not re.search(r"\.style\.", nav_js), (
        "Inline .style.* mutation forbidden in nav.js"
    )

    about_html = ABOUT_HTML.read_text(encoding="utf-8")
    assert "<script" not in about_html.lower(), (
        "about.html must stay static with zero scripts"
    )
    assert "<style" not in about_html.lower(), (
        "about.html must not contain inline <style>"
    )
    assert "style=" not in about_html.lower(), (
        "about.html must not contain inline style attributes"
    )
    assert not re.search(r"\son[a-z]+\s*=", about_html, flags=re.IGNORECASE), (
        "No inline event handlers"
    )
    assert "http://" not in about_html.lower(), "No insecure http:// URLs in about.html"
    https_urls = re.findall(r"https://[^\s\"'<>]+", about_html, flags=re.IGNORECASE)
    assert https_urls == ["https://github.com/ChiefGyk3D/thisisnotanairport.com"], (
        f"Unexpected external https:// URLs in about.html: {https_urls}"
    )
    assert not re.search(
        r"""\b(?:src|href|srcset|data|poster)\s*=\s*["']?\s*//""",
        about_html,
        flags=re.IGNORECASE,
    ), "No protocol-relative URLs in about.html"
    assert not re.search(
        r"<(?:img|script|iframe|link|audio|video|source|object|embed|track)\b[^>]*https?://",
        about_html,
        flags=re.IGNORECASE,
    ), "about.html must not load external assets on page load"
    assert 'href="index.html"' in about_html, (
        "about.html must link cleanly back to relative index.html"
    )
    assert "Apache License, Version 2.0" in about_html
    assert "SIL Open Font License" in about_html
    assert "Renegade Tux" in about_html

    nav_css = NAV_CSS.read_text(encoding="utf-8")
    assert "@media print" in nav_css
    assert "prefers-reduced-motion: reduce" in nav_css


def test_lazy_loading_destroy_and_unavailable_hiding_over_http_csp(
    tmp_path: Path,
) -> None:
    _write_harness(
        tmp_path, available_sections=["departures", "tsa", "lostfound", "about"]
    )
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        console_errors: list[str] = []
        external_requests: list[str] = []

        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        page.on(
            "request",
            lambda req: (
                external_requests.append(req.url)
                if not req.url.startswith(server.base_url)
                else None
            ),
        )

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Core board stays intact and visible with zero attraction assets requested on initial load.
        assert page.locator("#board-section").is_visible()
        assert page.locator("#nav-stage").is_hidden()
        assert page.locator(".tile i").count() == 258
        for asset in ATTRACTION_ASSETS:
            assert f"/{asset}" not in server.requests, (
                f"Attraction asset {asset} loaded eagerly!"
            )

        # Frozen API + registry check.
        assert page.evaluate("Object.isFrozen(window.IDGAFNav)")
        assert page.evaluate("Object.isFrozen(window.IDGAFNav.SECTIONS)")
        assert page.evaluate("window.IDGAFNav.SECTIONS.every(s => Object.isFrozen(s))")

        # Unavailable sections (complaints, sponsors, rewards, arrivals, checkin) MUST stay hidden.
        visible_sections = page.evaluate(
            "Array.from(document.querySelectorAll('[data-nav-section]')).map(el => el.dataset.navSection)"
        )
        assert visible_sections == ["departures", "tsa", "lostfound", "about"]
        assert (
            page.locator('[data-nav-section="departures"]').get_attribute(
                "aria-current"
            )
            == "page"
        )

        # Selecting unavailable section via API fails closed with zero asset fetches.
        unavailable_result = page.evaluate(
            "window.__navCtrl.selectSection('complaints')"
        )
        assert unavailable_result["ok"] is False
        assert unavailable_result["status"] == "unavailable"
        assert "/complaints.js" not in server.requests
        assert "/complaints.css" not in server.requests

        # Click TSA Security: lazy-loads tsa.js and tsa.css exactly once, hides board, passes getContext.
        page.click('[data-nav-section="tsa"]')
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert page.locator("#board-section").is_hidden()
        assert (
            page.locator('[data-nav-section="tsa"]').get_attribute("aria-current")
            == "page"
        )
        assert (
            page.locator('[data-nav-section="departures"]').get_attribute(
                "aria-current"
            )
            is None
        )
        assert (
            "Context: ctx-tsa" in page.locator('[data-stub-panel="tsa"]').inner_text()
        )
        assert server.requests.count("/tsa.js") == 1
        assert server.requests.count("/tsa.css") == 1
        assert "/lostfound.js" not in server.requests
        assert "/lostfound.css" not in server.requests

        # Switch to Lost & Found: destroys TSA, lazy-loads lostfound.js + lostfound.css once.
        page.click('[data-nav-section="lostfound"]')
        page.locator('[data-stub-panel="lostfound"]').wait_for(state="visible")
        assert page.locator('[data-stub-panel="tsa"]').count() == 0
        assert page.evaluate("window.__navTestState.destroys") == ["tsa"]
        assert server.requests.count("/lostfound.js") == 1
        assert server.requests.count("/lostfound.css") == 1

        # Switch back to TSA Security: destroys Lost & Found, reuses cached TSA script/style (zero extra fetches).
        page.click('[data-nav-section="tsa"]')
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert page.evaluate("window.__navTestState.destroys") == ["tsa", "lostfound"]
        assert server.requests.count("/tsa.js") == 1
        assert server.requests.count("/tsa.css") == 1

        # Browser Back returns to Lost & Found cleanly; Back to Departures restores board.
        page.go_back()
        page.locator('[data-stub-panel="lostfound"]').wait_for(state="visible")
        assert (
            page.locator('[data-nav-section="lostfound"]').get_attribute("aria-current")
            == "page"
        )

        # Return to Departures via Back to Departures button.
        page.click(".nav-back-btn")
        assert page.locator("#board-section").is_visible()
        assert page.locator("#nav-stage").is_hidden()
        assert (
            page.locator('[data-nav-section="departures"]').get_attribute(
                "aria-current"
            )
            == "page"
        )
        assert page.evaluate("window.__navTestState.destroys") == [
            "tsa",
            "lostfound",
            "tsa",
            "lostfound",
        ]

        assert not errors, errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        browser.close()


def test_hostile_asset_paths_basepath_and_hash_xss_rejected(tmp_path: Path) -> None:
    _write_harness(tmp_path, available_sections=["departures", "tsa", "about"])
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        hostile_hash = "#<img src=x onerror=window.__xss=1>"
        page.goto(
            f"{server.base_url}/harness.html{hostile_hash}", wait_until="networkidle"
        )

        # Hostile hash never triggers XSS, never echoes raw payload into DOM, never fetches attractions.
        assert page.evaluate("window.__xss === undefined")
        assert "<img" not in page.locator("#nav-container").inner_text()
        assert page.locator("#board-section").is_visible()
        for asset in ATTRACTION_ASSETS:
            assert f"/{asset}" not in server.requests

        # Direct validation tests for hostile asset paths and basePaths.
        rejected_assets = [
            "",
            "https://evil.example/tsa.js",
            "http://evil.example/tsa.js",
            "//evil.example/tsa.js",
            "../tsa.js",
            "/tsa.js",
            "sub/tsa.js",
            "tsa.js?cache=1",
            "tsa.js#frag",
            "javascript:alert(1)",
            "data:text/javascript,alert(1)",
            "evil.js",
            "tsa.css",  # wrong expected extension when checking 'js'
            "tsa.js\\evil",
            "tsa.js\n",
            "__proto__",
            "constructor",
        ]
        for bad in rejected_assets:
            result = page.evaluate(
                "p => window.IDGAFNav.validateAssetPath(p, 'js')", bad
            )
            assert result is None, (
                f"Expected validateAssetPath({bad!r}, 'js') to reject"
            )

        assert (
            page.evaluate("window.IDGAFNav.validateAssetPath('tsa.js', 'js')")
            == "tsa.js"
        )
        assert (
            page.evaluate("window.IDGAFNav.validateAssetPath('./tsa.css', 'css')")
            == "tsa.css"
        )

        rejected_bases = [
            "https://evil.example/",
            "//evil.example/",
            "../",
            "/abs/",
            "a/../b/",
            "javascript:alert(1)",
            "sub?x=1",
            "sub#x",
            "sub\\dir/",
        ]
        for bad_base in rejected_bases:
            assert (
                page.evaluate("b => window.IDGAFNav.validateBasePath(b)", bad_base)
                is None
            )
            threw = page.evaluate(
                """b => {
                  try {
                    window.IDGAFNav.mount(document.createElement('div'), { basePath: b });
                    return false;
                  } catch (err) {
                    return err instanceof TypeError;
                  }
                }""",
                bad_base,
            )
            assert threw is True, (
                f"Expected mount() to throw TypeError for hostile basePath {bad_base!r}"
            )

        # Hostile section IDs in availableSections are silently dropped.
        safe_avail = page.evaluate(
            """() => {
              var host = document.createElement('div');
              var ctrl = window.IDGAFNav.mount(host, {
                availableSections: ['__proto__', 'constructor', 'javascript:alert(1)', '../evil', 'tsa'],
                syncHash: false
              });
              var list = ctrl.getAvailableSections();
              ctrl.destroy();
              return list;
            }"""
        )
        assert safe_avail == ["departures", "tsa"]

        assert not errors, errors
        browser.close()


def test_graceful_fallback_and_retry_on_missing_asset(tmp_path: Path) -> None:
    # Omit tsa.js initially to verify graceful 404 fallback and retry recovery.
    _write_harness(
        tmp_path, available_sections=["departures", "tsa", "about"], include_stubs=()
    )
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        page.click('[data-nav-section="tsa"]')

        # Fallback error UI renders cleanly without crashing page.
        page.locator(".nav-fallback").wait_for(state="visible")
        assert (
            "SECTION TEMPORARILY CLOSED"
            in page.locator(".nav-fallback-title").inner_text().upper()
        )
        assert (
            "Transportation Shitposting Administration"
            in page.locator(".nav-fallback-msg").inner_text()
        )

        # Now ship tsa.js + tsa.css and click Try Again.
        _write_stub_module(tmp_path, "tsa", "IDGAFTSA", "TSA Recovered After Retry")
        page.click(".nav-action-retry")
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert (
            "TSA Recovered After Retry"
            in page.locator('[data-stub-panel="tsa"]').inner_text()
        )

        # Return to Departures works cleanly after recovery.
        page.click(".nav-back-btn")
        assert page.locator("#board-section").is_visible()
        assert not errors, errors
        browser.close()


def test_file_protocol_lazy_load_and_direct_hash(tmp_path: Path) -> None:
    _write_harness(
        tmp_path,
        available_sections=[
            "departures",
            "tsa",
            "lostfound",
            "complaints",
            "sponsors",
            "rewards",
            "about",
        ],
    )

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        harness_uri = (tmp_path / "harness.html").resolve().as_uri()
        page.goto(f"{harness_uri}#ads", wait_until="load")

        # Legacy #ads hash maps cleanly to sponsors and mounts sponsors.js.
        page.locator('[data-stub-panel="sponsors"]').wait_for(state="visible")
        assert (
            page.locator('[data-nav-section="sponsors"]').get_attribute("aria-current")
            == "page"
        )
        assert page.evaluate("window.IDGAFNav.normalizeSectionId('#ads')") == "sponsors"
        assert (
            page.evaluate("window.IDGAFNav.normalizeSectionId('#section=ads')")
            == "sponsors"
        )
        assert page.locator("#board-section").is_hidden()

        # Switch to Rewards, then Complaints, then back to Departures over file://.
        page.click('[data-nav-section="rewards"]')
        page.locator('[data-stub-panel="rewards"]').wait_for(state="visible")
        assert (
            page.locator('[data-nav-section="rewards"]').get_attribute("aria-current")
            == "page"
        )
        assert page.evaluate("window.__navTestState.destroys") == ["sponsors"]

        page.click('[data-nav-section="complaints"]')
        page.locator('[data-stub-panel="complaints"]').wait_for(state="visible")
        assert page.evaluate("window.__navTestState.destroys") == [
            "sponsors",
            "rewards",
        ]

        page.click('[data-nav-section="departures"]')
        assert page.locator("#board-section").is_visible()
        assert page.locator("#nav-stage").is_hidden()
        assert not errors, errors
        browser.close()


def test_keyboard_navigation_reduced_motion_and_touch_targets(tmp_path: Path) -> None:
    _write_harness(
        tmp_path, available_sections=["departures", "tsa", "lostfound", "about"]
    )
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        page.emulate_media(reduced_motion="reduce")
        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Verify transitions disabled under prefers-reduced-motion: reduce.
        transition_duration = page.evaluate(
            "getComputedStyle(document.querySelector('[data-nav-section=\"departures\"]')).transitionDuration"
        )
        assert transition_duration in ("0s", "0ms")

        # Verify 44px+ minimum touch target heights on all nav buttons.
        heights = page.evaluate(
            "Array.from(document.querySelectorAll('.nav-btn')).map(el => el.getBoundingClientRect().height)"
        )
        assert all(h >= 44 for h in heights), (
            f"Expected 44px+ nav targets, got {heights}"
        )

        # Keyboard ArrowRight / ArrowLeft / Home / End navigation across directory.
        page.locator('[data-nav-section="departures"]').focus()
        page.keyboard.press("ArrowRight")
        assert page.evaluate("document.activeElement.dataset.navSection") == "tsa"
        page.keyboard.press("End")
        assert page.evaluate("document.activeElement.dataset.navSection") == "about"
        page.keyboard.press("Home")
        assert (
            page.evaluate("document.activeElement.dataset.navSection") == "departures"
        )
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Enter")

        # Opening TSA moves focus cleanly into stage title heading.
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert page.evaluate(
            "document.activeElement.classList.contains('nav-stage-title')"
        )

        # Activating Back to Departures returns focus to Departures button.
        page.locator(".nav-back-btn").focus()
        page.keyboard.press("Enter")
        assert page.locator("#board-section").is_visible()
        assert (
            page.evaluate("document.activeElement.dataset.navSection") == "departures"
        )

        # Print media hides nav shell cleanly.
        page.emulate_media(media="print")
        assert (
            page.evaluate(
                "getComputedStyle(document.querySelector('.nav-shell')).display"
            )
            == "none"
        )

        assert not errors, errors
        browser.close()


@pytest.mark.parametrize("width", [320, 390, 768, 1280])
def test_responsive_zero_overflow_nav_and_about(tmp_path: Path, width: int) -> None:
    _write_harness(
        tmp_path,
        available_sections=[
            "departures",
            "tsa",
            "lostfound",
            "complaints",
            "sponsors",
            "rewards",
            "about",
        ],
    )
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": width, "height": 900})
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

        page.click('[data-nav-section="tsa"]')
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

        page.goto(f"{server.base_url}/about.html", wait_until="networkidle")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

        assert not errors, errors
        browser.close()


def test_default_available_sections_and_remount_cleanup(tmp_path: Path) -> None:
    _write_harness(tmp_path, available_sections=None)
    headers = parse_public_headers()

    with _LocalCSPServer(tmp_path, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Default mount shows only departures and about (hides unfinished attractions).
        visible = page.evaluate(
            "Array.from(document.querySelectorAll('[data-nav-section]')).map(el => el.dataset.navSection)"
        )
        assert visible == ["departures", "about"]

        # Remounting on same container auto-destroys prior instance cleanly; destroy() restores board.
        page.evaluate(
            """() => {
              var host = document.getElementById('nav-container');
              var stage = document.getElementById('nav-stage');
              var board = document.getElementById('board-section');
              window.__navCtrl2 = window.IDGAFNav.mount(host, {
                availableSections: ['departures', 'tsa'],
                mountHostEl: stage,
                boardEl: board,
                syncHash: false
              });
            }"""
        )
        page.click('[data-nav-section="tsa"]')
        page.locator('[data-stub-panel="tsa"]').wait_for(state="visible")
        assert page.locator("#board-section").is_hidden()

        page.evaluate("window.__navCtrl2.destroy()")
        assert page.locator("#board-section").is_visible()
        assert page.locator("#nav-stage").is_hidden()
        assert page.evaluate("window.__navTestState.destroys") == ["tsa"]
        assert not errors, errors
        browser.close()


def test_about_page_http_csp_and_file_protocol() -> None:
    headers = parse_public_headers()

    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page()
        errors: list[str] = []
        console_errors: list[str] = []
        external_requests: list[str] = []

        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        page.on(
            "request",
            lambda req: (
                external_requests.append(req.url)
                if not req.url.startswith(server.base_url)
                else None
            ),
        )

        # 1. HTTP with strict _headers CSP.
        page.goto(f"{server.base_url}/about.html", wait_until="networkidle")
        assert "ABOUT THIS TERMINAL." in page.locator("h1").inner_text().upper()
        assert (
            page.locator('[data-nav-section="about"]').get_attribute("aria-current")
            == "page"
        )
        # Verify full 9-item Terminal Wayfinding bar matches nav.js SECTIONS.
        nav_sections = page.eval_on_selector_all(
            ".nav-shell [data-nav-section]",
            "els => els.map(el => el.getAttribute('data-nav-section'))",
        )
        assert nav_sections == [
            "departures",
            "arrivals",
            "checkin",
            "tsa",
            "lostfound",
            "complaints",
            "sponsors",
            "rewards",
            "about",
        ]
        main_text = page.locator("main").inner_text()
        assert "ZERO TRACKING POLICY" in main_text.upper()
        assert "Apache License, Version 2.0" in main_text
        assert "prefers-reduced-motion: reduce" in main_text

        # Verify GitHub source code link in Code, Font, and Brand Terms section.
        source_item = page.locator(
            'section[aria-labelledby="about-license-title"] .nav-about-list li'
        ).first
        assert "Site source code:" in source_item.inner_text()
        github_link = source_item.locator("a.nav-about-inline-link")
        assert github_link.count() == 1
        assert (
            github_link.get_attribute("href")
            == "https://github.com/ChiefGyk3D/thisisnotanairport.com"
        )
        assert github_link.get_attribute("target") == "_blank"
        assert github_link.get_attribute("rel") == "noopener noreferrer"
        github_style = github_link.evaluate(
            """el => {
              const cs = getComputedStyle(el);
              return {
                display: cs.display,
                backgroundColor: cs.backgroundColor,
                borderTopStyle: cs.borderTopStyle,
                textDecorationLine: cs.textDecorationLine,
                height: el.getBoundingClientRect().height,
              };
            }"""
        )
        assert github_style["display"] == "inline"
        assert github_style["backgroundColor"] == "rgba(0, 0, 0, 0)"
        assert github_style["borderTopStyle"] == "none"
        assert "underline" in github_style["textDecorationLine"]
        assert github_style["height"] < 36, (
            f"Expected inline link height <36px, got {github_style['height']}"
        )

        # Home link navigates cleanly back to index.html and renders the 258-tile board.
        page.click(".nav-home-cta")
        page.wait_for_url(f"{server.base_url}/index.html")
        assert page.locator(".tile i").count() == 258

        assert not errors, errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests

        # 2. Direct file:// check on public/about.html.
        file_errors: list[str] = []
        file_console_errors: list[str] = []
        file_page = browser.new_page()
        file_page.on("pageerror", lambda err: file_errors.append(str(err)))
        file_page.on(
            "console",
            lambda msg: (
                file_console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        file_page.goto(ABOUT_HTML.resolve().as_uri(), wait_until="load")
        assert "ABOUT THIS TERMINAL." in file_page.locator("h1").inner_text().upper()
        file_page.click('[data-nav-section="departures"]')
        file_page.wait_for_url(f"{(PUBLIC_DIR / 'index.html').resolve().as_uri()}")
        assert file_page.locator(".tile i").count() == 258

        assert not file_errors, file_errors
        assert not file_console_errors, file_console_errors
        browser.close()
