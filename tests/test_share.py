"""Playwright tests for privacy-preserving URL fragment sharing (issue #8)."""

from __future__ import annotations

import functools
import http.server
import re
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlparse

import pytest
from playwright.sync_api import Browser, ConsoleMessage, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
SHARE_JS = PUBLIC_DIR / "share.js"
SHARE_CSS = PUBLIC_DIR / "share.css"
STYLE_CSS = PUBLIC_DIR / "style.css"
FONT_FILE = PUBLIC_DIR / "BarlowCondensed_700Bold.ttf"
HEADERS_FILE = PUBLIC_DIR / "_headers"

HARNESS_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Share Harness | ChiefGyk3D International</title>
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="share.css">
</head>
<body>
<main>
  <section aria-label="Test harness">
    <h1 id="board-title">DEPARTURES BOARD</h1>
    <p id="board-mode">NORMAL_BOARD</p>
    <p id="selected-flight-id">NONE</p>
    <p id="selected-flight-code">NONE</p>
    <p id="selected-flight-dest">NONE</p>
    <p id="selected-flight-gate">NONE</p>
    <p id="selected-flight-source">NONE</p>
    <p id="invalid-count">0</p>
    <div id="share-mount"></div>
  </section>
</main>
<script src="share.js"></script>
<script src="harness.js"></script>
</body>
</html>
"""

HARNESS_JS = """(function () {
  'use strict';

  var BASE_FLIGHTS = [
    {
      id: 'idgaf-404-somewhere-else',
      flight: 'IDGAF404',
      dest: 'SOMEWHERE ELSE',
      gate: 'A01',
      status: 'DEPARTED',
      tier: 'base',
    },
    {
      id: 'bye-420-nobody-asked',
      flight: 'BYE 420',
      dest: 'NOBODY ASKED',
      gate: 'B12',
      status: 'BOARDING',
      tier: 'base',
    },
    {
      id: 'stfu-69-fuck-off',
      flight: 'STFU 69',
      dest: 'FUCK OFF',
      gate: 'F69',
      status: 'FINAL CALL',
      tier: 'base',
    },
    {
      id: 'dns-053-localhost',
      flight: 'DNS 053',
      dest: 'LOCALHOST',
      gate: '127',
      status: 'UNRESOLVED',
      tier: 'base',
    },
  ];

  var SEASONAL_FLIGHTS = {
    'oy-018-promised-lan': {
      id: 'oy-018-promised-lan',
      flight: 'OY  018',
      dest: 'PROMISED LAN',
      gate: '613',
      status: 'SHALOM',
      tier: 'seasonal',
    },
    'devnull-404-void': {
      id: 'devnull-404-void',
      flight: 'NULL 404',
      dest: '/DEV/NULL',
      gate: 'N00',
      status: 'DIVERTED',
      tier: 'seasonal',
    },
  };

  var COMPANION_FLIGHTS = {
    unfollow: {
      id: 'unfollow',
      flight: 'UNF 001',
      dest: 'YOUR BIG EXIT',
      gate: 'BYE',
      status: 'NO APPLAUSE',
      tier: 'companion',
    },
    fuckoff: {
      id: 'fuckoff',
      flight: 'STFU 69',
      dest: 'FUCK OFF',
      gate: 'F69',
      status: 'FINAL CALL',
      tier: 'companion',
    },
    touchgrass: {
      id: 'touchgrass',
      flight: 'GRAS 101',
      dest: 'OUTSIDE',
      gate: 'G01',
      status: 'TOUCH GRASS',
      tier: 'companion',
    },
  };

  var params = new URLSearchParams(window.location.search || '');
  var reorder = params.get('reorder') === '1';
  var useCurrentOrigin = params.get('useCurrentOrigin') === '1';

  var orderedBase = reorder ? BASE_FLIGHTS.slice().reverse() : BASE_FLIGHTS.slice();
  var baseById = Object.create(null);
  orderedBase.forEach(function (entry) {
    baseById[entry.id] = entry;
  });

  var currentFlight = null;
  var resolvedEvents = [];
  var invalidEvents = [];
  var cspViolations = [];

  document.addEventListener('securitypolicyviolation', function (ev) {
    cspViolations.push({
      violatedDirective: ev.violatedDirective,
      blockedURI: ev.blockedURI,
    });
  });

  function renderBoard(flight, source) {
    var modeEl = document.getElementById('board-mode');
    var idEl = document.getElementById('selected-flight-id');
    var codeEl = document.getElementById('selected-flight-code');
    var destEl = document.getElementById('selected-flight-dest');
    var gateEl = document.getElementById('selected-flight-gate');
    var sourceEl = document.getElementById('selected-flight-source');

    if (flight) {
      modeEl.textContent = 'FLIGHT_OPEN';
      idEl.textContent = flight.id;
      codeEl.textContent = flight.flight;
      destEl.textContent = flight.dest;
      gateEl.textContent = flight.gate;
      sourceEl.textContent = source || flight.tier || 'resolved';
    } else {
      modeEl.textContent = 'NORMAL_BOARD';
      idEl.textContent = 'NONE';
      codeEl.textContent = 'NONE';
      destEl.textContent = 'NONE';
      gateEl.textContent = 'NONE';
      sourceEl.textContent = 'NONE';
    }
  }

  function resolveFlight(slug) {
    if (Object.prototype.hasOwnProperty.call(baseById, slug)) {
      return baseById[slug];
    }
    if (Object.prototype.hasOwnProperty.call(SEASONAL_FLIGHTS, slug)) {
      return SEASONAL_FLIGHTS[slug];
    }
    if (Object.prototype.hasOwnProperty.call(COMPANION_FLIGHTS, slug)) {
      return COMPANION_FLIGHTS[slug];
    }
    return null;
  }

  var controller = window.IDGAFShare.mount(document.getElementById('share-mount'), {
    useCurrentOrigin: useCurrentOrigin,
    getCurrentFlightId: function () {
      return currentFlight ? currentFlight.id : null;
    },
    resolveFlight: resolveFlight,
    onFlightResolved: function (flight, meta) {
      currentFlight = flight;
      resolvedEvents.push({ id: flight.id, source: meta.source, tier: flight.tier });
      renderBoard(flight, flight.tier);
    },
    onInvalidFragment: function (meta) {
      currentFlight = null;
      invalidEvents.push({ status: meta.status });
      document.getElementById('invalid-count').textContent = String(invalidEvents.length);
      renderBoard(null, null);
    },
    syncHash: true,
  });

  window.__harness = {
    controller: controller,
    orderedBase: orderedBase,
    baseById: baseById,
    seasonalFlights: SEASONAL_FLIGHTS,
    companionFlights: COMPANION_FLIGHTS,
    resolveFlight: resolveFlight,
    getResolvedEvents: function () {
      return resolvedEvents.slice();
    },
    getInvalidEvents: function () {
      return invalidEvents.slice();
    },
    getCspViolations: function () {
      return cspViolations.slice();
    },
    selectFlight: function (flightId) {
      var found = resolveFlight(flightId);
      currentFlight = found;
      renderBoard(found, found ? found.tier : null);
      return controller.setFlightHash(flightId);
    },
  };
})();
"""


def parse_public_headers(headers_path: Path) -> list[tuple[str, str]]:
    """Extract response headers verbatim from public/_headers."""
    parsed: list[tuple[str, str]] = []
    for raw_line in headers_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*"):
            continue
        if ":" in line:
            name, value = line.split(":", 1)
            parsed.append((name.strip(), value.strip()))
    return parsed


def build_harness_dir(tmp_path: Path) -> Path:
    """Create a self-contained harness directory under tmp_path."""
    site_dir = tmp_path / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    for asset in (SHARE_JS, SHARE_CSS, STYLE_CSS, FONT_FILE):
        shutil.copy2(asset, site_dir / asset.name)
    (site_dir / "harness.html").write_text(HARNESS_HTML, encoding="utf-8")
    (site_dir / "harness.js").write_text(HARNESS_JS, encoding="utf-8")
    return site_dir


class _CspRequestHandler(http.server.SimpleHTTPRequestHandler):
    response_headers: ClassVar[list[tuple[str, str]]] = []

    def end_headers(self) -> None:
        for name, value in self.response_headers:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        return


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True)
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture()
def harness_site(tmp_path: Path) -> Iterator[dict[str, Any]]:
    site_dir = build_harness_dir(tmp_path)
    headers = parse_public_headers(HEADERS_FILE)

    class Handler(_CspRequestHandler):
        response_headers = headers

    bound = functools.partial(Handler, directory=str(site_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), bound)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "site_dir": site_dir,
            "base_url": f"http://127.0.0.1:{port}",
            "headers": dict(headers),
        }
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _attach_error_collectors(page: Page) -> tuple[list[str], list[str], list[str]]:
    page_errors: list[str] = []
    console_errors: list[str] = []
    request_urls: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))

    def _on_console(msg: ConsoleMessage) -> None:
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", _on_console)
    page.on("request", lambda req: request_urls.append(req.url))
    return page_errors, console_errors, request_urls


def test_static_hygiene_ascii_no_em_dash_no_unsafe_sinks() -> None:
    """Verify ASCII purity, zero em dashes, zero unsafe DOM sinks or storage."""
    for path in (SHARE_JS, SHARE_CSS):
        content = path.read_text(encoding="utf-8")
        assert content.isascii(), f"Non-ASCII character found in {path.name}"
        assert "\u2014" not in content, f"Em dash found in {path.name}"
        assert "\u2013" not in content, f"En dash found in {path.name}"

    js_source = SHARE_JS.read_text(encoding="utf-8")
    forbidden_patterns = [
        r"\binnerHTML\b",
        r"\bouterHTML\b",
        r"\binsertAdjacentHTML\b",
        r"\bdocument\.write\b",
        r"\beval\s*\(",
        r"\bnew\s+Function\b",
        r"\blocalStorage\b",
        r"\bsessionStorage\b",
        r"\bdocument\.cookie\b",
        r"\bindexedDB\b",
        r"\.style\.",
        r"setAttribute\s*\(\s*['\"]style['\"]",
    ]
    for pattern in forbidden_patterns:
        assert not re.search(pattern, js_source), f"Forbidden pattern {pattern} matched"


def test_api_surface_and_deep_freeze(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify window.IDGAFShare exposes the required API and is deep-frozen."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.goto(f"{harness_site['base_url']}/harness.html", wait_until="networkidle")
        info = page.evaluate(
            """() => {
              'use strict';
              const api = window.IDGAFShare;
              let threwOnWrite = false;
              try {
                api.CANONICAL_ORIGIN = 'https://evil.example';
              } catch (_err) {
                threwOnWrite = true;
              }
              return {
                exists: Boolean(api),
                frozen: Object.isFrozen(api),
                threwOnWrite,
                origin: api.CANONICAL_ORIGIN,
                maxLen: api.MAX_SLUG_LENGTH,
                methods: [
                  typeof api.parseFlightFragment,
                  typeof api.buildCanonicalShareUrl,
                  typeof api.resolveFlightFromHash,
                  typeof api.copyFlightLink,
                  typeof api.mount,
                ],
                controllerFrozen: Object.isFrozen(window.__harness.controller),
                controllerMethods: [
                  typeof window.__harness.controller.syncFromLocation,
                  typeof window.__harness.controller.setFlightHash,
                  typeof window.__harness.controller.copyCurrentLink,
                  typeof window.__harness.controller.getState,
                  typeof window.__harness.controller.destroy,
                ],
              };
            }"""
        )
        assert info["exists"] is True
        assert info["frozen"] is True
        assert info["threwOnWrite"] is True
        assert info["origin"] == "https://thisisnotanairport.com"
        assert info["maxLen"] == 64
        assert info["methods"] == ["function"] * 5
        assert info["controllerFrozen"] is True
        assert info["controllerMethods"] == ["function"] * 5
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_strict_fragment_grammar_and_prototype_rejection(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify strict slug grammar rejects malformed, XSS, and prototype keys."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.goto(f"{harness_site['base_url']}/harness.html", wait_until="networkidle")
        results = page.evaluate(
            """() => {
              const parse = window.IDGAFShare.parseFlightFragment;
              const max64 = 'a'.repeat(64);
              const over65 = 'a'.repeat(65);
              return {
                validHash: parse('#stfu-69-fuck-off'),
                validPrefix: parse('#flight=stfu-69-fuck-off'),
                validBare: parse('bye-420-nobody-asked'),
                validSingle: parse('#a'),
                validMax64: parse('#' + max64),
                invalidOver65: parse('#' + over65),
                invalidEmpty: parse(''),
                invalidHashOnly: parse('#'),
                invalidEmptyPrefix: parse('#flight='),
                invalidUpper: parse('#STFU-69-FUCK-OFF'),
                invalidUnderscore: parse('#stfu_69'),
                invalidDoubleDash: parse('#stfu--69'),
                invalidLeadingDash: parse('#-stfu-69'),
                invalidTrailingDash: parse('#stfu-69-'),
                invalidSpaces: parse('# stfu-69-fuck-off '),
                invalidQuery: parse('#stfu-69-fuck-off?name=Alice'),
                invalidAmp: parse('#flight=stfu-69-fuck-off&name=Alice'),
                invalidDoubleHash: parse('##stfu-69-fuck-off'),
                invalidEncoded: parse('#%73tfu-69-fuck-off'),
                invalidSlash: parse('#stfu/69'),
                invalidXssImg: parse('#<img src=x onerror=1>'),
                invalidXssScript: parse('#<script>alert(1)</script>'),
                invalidJsUri: parse('#javascript:alert(1)'),
                invalidProto: parse('#__proto__'),
                invalidConstructor: parse('#constructor'),
                invalidPrototype: parse('#prototype'),
                invalidToString: parse('#toString'),
                invalidPrefixedProto: parse('#flight=__proto__'),
                invalidPrefixedConstructor: parse('#flight=constructor'),
                invalidNull: parse(null),
                invalidNumber: parse(123),
              };
            }"""
        )
        assert results["validHash"] == "stfu-69-fuck-off"
        assert results["validPrefix"] == "stfu-69-fuck-off"
        assert results["validBare"] == "bye-420-nobody-asked"
        assert results["validSingle"] == "a"
        assert results["validMax64"] == "a" * 64

        for key, value in results.items():
            if key.startswith("invalid"):
                assert value is None, f"Expected None for {key}, got {value!r}"

        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_canonical_url_privacy_and_stripping(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify buildCanonicalShareUrl strips query strings, paths, and unsafe schemes."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.goto(f"{harness_site['base_url']}/harness.html", wait_until="networkidle")
        results = page.evaluate(
            """() => {
              const build = window.IDGAFShare.buildCanonicalShareUrl;
              return {
                defaultUrl: build('stfu-69-fuck-off'),
                ignoresPersonalOpts: build('stfu-69-fuck-off', {
                  passengerName: 'Alice',
                  complaint: 'terrible service',
                  baggageKg: 99,
                  reason: 'unfollowing forever',
                  query: '?name=Alice',
                }),
                stripsQueryAndPath: build('stfu-69-fuck-off', {
                  baseUrl: 'http://127.0.0.1:8080/check-in?name=Alice&complaint=bad#old',
                }),
                rejectsFileScheme: build('stfu-69-fuck-off', {
                  baseUrl: 'file:///tmp/private-dir/index.html?name=Alice',
                }),
                rejectsJsScheme: build('stfu-69-fuck-off', {
                  baseUrl: 'javascript:alert(1)',
                }),
                rejectsDataScheme: build('stfu-69-fuck-off', {
                  baseUrl: 'data:text/html,<h1>hi</h1>',
                }),
                rejectsInvalidSlug: build('<img src=x onerror=1>'),
                rejectsProtoSlug: build('constructor'),
                rejectsQueryInSlug: build('stfu-69-fuck-off?name=Alice'),
              };
            }"""
        )
        assert (
            results["defaultUrl"] == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert (
            results["ignoresPersonalOpts"]
            == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert (
            results["stripsQueryAndPath"] == "http://127.0.0.1:8080/#stfu-69-fuck-off"
        )
        assert (
            results["rejectsFileScheme"]
            == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert (
            results["rejectsJsScheme"]
            == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert (
            results["rejectsDataScheme"]
            == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert results["rejectsInvalidSlug"] is None
        assert results["rejectsProtoSlug"] is None
        assert results["rejectsQueryInSlug"] is None
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_fresh_browser_direct_load_and_schedule_reordering(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify fresh visits open the exact flight even when the schedule is reordered."""
    # Visit 1: direct fragment on normal order
    ctx1 = browser.new_context()
    page1 = ctx1.new_page()
    page_errors1, console_errors1, _ = _attach_error_collectors(page1)
    try:
        page1.goto(
            f"{harness_site['base_url']}/harness.html#stfu-69-fuck-off",
            wait_until="networkidle",
        )
        assert page1.locator("#board-mode").inner_text() == "FLIGHT_OPEN"
        assert page1.locator("#selected-flight-id").inner_text() == "stfu-69-fuck-off"
        assert page1.locator("#selected-flight-code").inner_text() == "STFU 69"
        assert page1.locator("#selected-flight-dest").inner_text() == "FUCK OFF"
        assert page1.locator("#selected-flight-gate").inner_text() == "F69"
        assert page_errors1 == []
        assert console_errors1 == []
    finally:
        ctx1.close()

    # Visit 2: fresh browser with reversed schedule order
    ctx2 = browser.new_context()
    page2 = ctx2.new_page()
    page_errors2, console_errors2, _ = _attach_error_collectors(page2)
    try:
        page2.goto(
            f"{harness_site['base_url']}/harness.html?reorder=1#stfu-69-fuck-off",
            wait_until="networkidle",
        )
        first_id = page2.evaluate("() => window.__harness.orderedBase[0].id")
        assert first_id == "dns-053-localhost"
        assert page2.locator("#board-mode").inner_text() == "FLIGHT_OPEN"
        assert page2.locator("#selected-flight-id").inner_text() == "stfu-69-fuck-off"
        assert page2.locator("#selected-flight-code").inner_text() == "STFU 69"
        assert page2.locator("#selected-flight-dest").inner_text() == "FUCK OFF"
        assert page2.locator("#selected-flight-gate").inner_text() == "F69"
        assert page_errors2 == []
        assert console_errors2 == []
    finally:
        ctx2.close()

    # Visit 3: explicit #flight=<slug> prefix normalizes to #<slug>
    ctx3 = browser.new_context()
    page3 = ctx3.new_page()
    page_errors3, console_errors3, _ = _attach_error_collectors(page3)
    try:
        page3.goto(
            f"{harness_site['base_url']}/harness.html#flight=bye-420-nobody-asked",
            wait_until="networkidle",
        )
        assert (
            page3.locator("#selected-flight-id").inner_text() == "bye-420-nobody-asked"
        )
        assert page3.locator("#selected-flight-dest").inner_text() == "NOBODY ASKED"
        assert page3.evaluate("() => window.location.hash") == "#bye-420-nobody-asked"
        assert page_errors3 == []
        assert console_errors3 == []
    finally:
        ctx3.close()


def test_resolves_base_seasonal_and_companion_ids(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify #9 base, #27 seasonal, and #18 companion IDs all resolve cleanly."""
    cases = [
        ("stfu-69-fuck-off", "STFU 69", "FUCK OFF", "base"),
        ("oy-018-promised-lan", "OY  018", "PROMISED LAN", "seasonal"),
        ("devnull-404-void", "NULL 404", "/DEV/NULL", "seasonal"),
        ("unfollow", "UNF 001", "YOUR BIG EXIT", "companion"),
        ("touchgrass", "GRAS 101", "OUTSIDE", "companion"),
    ]
    for slug, expected_code, expected_dest, expected_tier in cases:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, _ = _attach_error_collectors(page)
        try:
            page.goto(
                f"{harness_site['base_url']}/harness.html#{slug}",
                wait_until="networkidle",
            )
            assert page.locator("#board-mode").inner_text() == "FLIGHT_OPEN"
            assert page.locator("#selected-flight-id").inner_text() == slug
            assert page.locator("#selected-flight-code").text_content() == expected_code
            assert page.locator("#selected-flight-dest").inner_text() == expected_dest
            assert page.locator("#selected-flight-source").inner_text() == expected_tier
            assert page_errors == []
            assert console_errors == []
        finally:
            context.close()


def test_hashchange_back_forward_navigation(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify hashchange and browser back/forward navigation update active flight."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.goto(
            f"{harness_site['base_url']}/harness.html#stfu-69-fuck-off",
            wait_until="networkidle",
        )
        assert page.locator("#selected-flight-id").inner_text() == "stfu-69-fuck-off"

        # Programmatic selections push distinct hash entries
        assert page.evaluate(
            "() => window.__harness.selectFlight('oy-018-promised-lan')"
        )
        page.wait_for_timeout(50)
        assert page.evaluate("() => window.location.hash") == "#oy-018-promised-lan"
        assert page.locator("#selected-flight-id").inner_text() == "oy-018-promised-lan"

        assert page.evaluate("() => window.__harness.selectFlight('unfollow')")
        page.wait_for_timeout(50)
        assert page.evaluate("() => window.location.hash") == "#unfollow"
        assert page.locator("#selected-flight-id").inner_text() == "unfollow"

        # Browser Back -> #oy-018-promised-lan
        page.go_back()
        page.wait_for_function(
            "() => document.getElementById('selected-flight-id').textContent === 'oy-018-promised-lan'"
        )
        assert page.locator("#selected-flight-dest").inner_text() == "PROMISED LAN"

        # Browser Back -> #stfu-69-fuck-off
        page.go_back()
        page.wait_for_function(
            "() => document.getElementById('selected-flight-id').textContent === 'stfu-69-fuck-off'"
        )
        assert page.locator("#selected-flight-dest").inner_text() == "FUCK OFF"

        # Browser Forward -> #oy-018-promised-lan
        page.go_forward()
        page.wait_for_function(
            "() => document.getElementById('selected-flight-id').textContent === 'oy-018-promised-lan'"
        )
        assert page.locator("#selected-flight-dest").inner_text() == "PROMISED LAN"

        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


@pytest.mark.parametrize(
    ("raw_fragment", "forbidden_marker"),
    [
        ("#does-not-exist-999", "does-not-exist-999"),
        ("#<img src=x onerror=window.__xss=1>", "onerror"),
        ("#%3Cscript%3Ewindow.__xss%3D1%3C/script%3E", "%3Cscript%3E"),
        ("#__proto__", "__proto__"),
        ("#constructor", "constructor"),
        ("#stfu-69-fuck-off?name=Alice&complaint=bad", "Alice"),
    ],
)
def test_unknown_xss_and_prototype_fragments_fail_closed(
    browser: Browser,
    harness_site: dict[str, Any],
    raw_fragment: str,
    forbidden_marker: str,
) -> None:
    """Verify unknown, XSS, and prototype fragments fall back with zero reflection."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.goto(
            f"{harness_site['base_url']}/harness.html{raw_fragment}",
            wait_until="networkidle",
        )
        assert page.locator("#board-mode").inner_text() == "NORMAL_BOARD"
        assert page.locator("#selected-flight-id").inner_text() == "NONE"
        assert int(page.locator("#invalid-count").inner_text()) >= 1

        snapshot = page.evaluate(
            """() => ({
              xssTriggered: Boolean(window.__xss),
              bodyHtml: document.body.innerHTML,
              bodyText: document.body.textContent || '',
              state: window.__harness.controller.getState(),
            })"""
        )
        assert snapshot["xssTriggered"] is False
        assert forbidden_marker not in snapshot["bodyHtml"]
        assert forbidden_marker not in snapshot["bodyText"]
        assert snapshot["state"]["activeFlightId"] is None
        assert snapshot["state"]["lastStatus"] in ("invalid", "unknown")
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_query_params_stripped_from_copied_share_url(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify ?name=Alice&complaint=bad query params are stripped from copied links."""
    for use_current_origin, expected_url in [
        (False, "https://thisisnotanairport.com/#stfu-69-fuck-off"),
        (True, f"{harness_site['base_url']}/#stfu-69-fuck-off"),
    ]:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, _ = _attach_error_collectors(page)
        try:
            page.add_init_script(
                """(() => {
                  window.__copiedTexts = [];
                  Object.defineProperty(navigator, 'clipboard', {
                    configurable: true,
                    value: {
                      writeText: (text) => {
                        window.__copiedTexts.push(text);
                        return Promise.resolve();
                      },
                    },
                  });
                })();"""
            )
            query = "name=Alice&complaint=bad&baggage=99"
            if use_current_origin:
                query += "&useCurrentOrigin=1"
            page.goto(
                f"{harness_site['base_url']}/harness.html?{query}#stfu-69-fuck-off",
                wait_until="networkidle",
            )
            page.click(".share-copy-btn")
            page.wait_for_function("() => window.__copiedTexts.length === 1")

            copied = page.evaluate("() => window.__copiedTexts[0]")
            assert copied == expected_url
            for leak in ("Alice", "complaint", "bad", "baggage", "?"):
                assert leak not in copied

            status_text = page.locator(".share-status").inner_text()
            assert "copied" in status_text.lower()
            assert page.locator(".share-fallback").is_hidden()
            assert page_errors == []
            assert console_errors == []
        finally:
            context.close()


def test_blocked_clipboard_fallback_and_manual_select(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify blocked or unavailable clipboard falls back to a read-only copy input."""
    for mode in ("rejected", "missing", "exec_fallback"):
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, _ = _attach_error_collectors(page)
        try:
            if mode == "rejected":
                page.add_init_script(
                    """(() => {
                      Object.defineProperty(navigator, 'clipboard', {
                        configurable: true,
                        value: {
                          writeText: () => Promise.reject(
                            new DOMException('Permission denied', 'NotAllowedError')
                          ),
                        },
                      });
                      document.execCommand = () => false;
                    })();"""
                )
            elif mode == "missing":
                page.add_init_script(
                    """(() => {
                      Object.defineProperty(navigator, 'clipboard', {
                        configurable: true,
                        value: undefined,
                      });
                      document.execCommand = () => false;
                    })();"""
                )
            else:
                page.add_init_script(
                    """(() => {
                      Object.defineProperty(navigator, 'clipboard', {
                        configurable: true,
                        value: {
                          writeText: () => Promise.reject(
                            new DOMException('Permission denied', 'NotAllowedError')
                          ),
                        },
                      });
                      document.execCommand = () => true;
                    })();"""
                )

            page.goto(
                f"{harness_site['base_url']}/harness.html?name=Alice&complaint=bad#stfu-69-fuck-off",
                wait_until="networkidle",
            )
            page.click(".share-copy-btn")
            page.wait_for_selector(".share-fallback.is-visible")

            fallback_input = page.locator(".share-fallback-input")
            assert fallback_input.is_visible()
            assert (
                fallback_input.input_value()
                == "https://thisisnotanairport.com/#stfu-69-fuck-off"
            )
            assert fallback_input.get_attribute("readonly") is not None

            selection = page.evaluate(
                """() => {
                  const el = document.querySelector('.share-fallback-input');
                  return {
                    isActive: document.activeElement === el,
                    start: el.selectionStart,
                    end: el.selectionEnd,
                    len: el.value.length,
                  };
                }"""
            )
            assert selection["isActive"] is True
            assert selection["start"] == 0
            assert selection["end"] == selection["len"]

            status_text = page.locator(".share-status").inner_text()
            if mode == "exec_fallback":
                assert "copied" in status_text.lower()
            else:
                assert "unavailable" in status_text.lower()

            # Clicking "Select link" keeps selection intact
            page.click(".share-select-btn")
            assert "selected" in page.locator(".share-status").inner_text().lower()
            assert page_errors == []
            assert console_errors == []
        finally:
            context.close()


def test_file_protocol_direct_open_and_share(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify file:// works cleanly and never leaks local filesystem paths."""
    harness_uri = (harness_site["site_dir"] / "harness.html").resolve().as_uri()
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.add_init_script(
            """(() => {
              Object.defineProperty(navigator, 'clipboard', {
                configurable: true,
                value: undefined,
              });
              document.execCommand = () => false;
            })();"""
        )
        page.goto(
            f"{harness_uri}?name=Alice&complaint=bad&useCurrentOrigin=1#stfu-69-fuck-off",
            wait_until="load",
        )
        assert page.locator("#board-mode").inner_text() == "FLIGHT_OPEN"
        assert page.locator("#selected-flight-id").inner_text() == "stfu-69-fuck-off"

        page.click(".share-copy-btn")
        page.wait_for_selector(".share-fallback.is-visible")
        val = page.locator(".share-fallback-input").input_value()
        assert val == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        assert "file://" not in val

        # Trigger hashchange over file://
        page.evaluate("() => { window.location.hash = '#oy-018-promised-lan'; }")
        page.wait_for_function(
            "() => document.getElementById('selected-flight-id').textContent === 'oy-018-promised-lan'"
        )
        assert page.locator("#selected-flight-dest").inner_text() == "PROMISED LAN"
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_responsive_touch_targets_reduced_motion_and_destroy(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify zero overflow at 320/390/768/1280px, 44px+ controls, reduced motion, destroy."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, _ = _attach_error_collectors(page)
    try:
        page.add_init_script(
            """(() => {
              Object.defineProperty(navigator, 'clipboard', {
                configurable: true,
                value: undefined,
              });
              document.execCommand = () => false;
            })();"""
        )
        page.goto(
            f"{harness_site['base_url']}/harness.html#stfu-69-fuck-off",
            wait_until="networkidle",
        )
        # Trigger fallback so all controls are visible during layout checks
        page.click(".share-copy-btn")
        page.wait_for_selector(".share-fallback.is-visible")

        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow is False, f"Horizontal overflow at {width}px"

            for selector in (
                ".share-copy-btn",
                ".share-select-btn",
                ".share-fallback-input",
            ):
                box = page.locator(selector).bounding_box()
                assert box is not None
                assert box["height"] >= 44, f"{selector} height < 44px at {width}px"
                assert box["width"] >= 44, f"{selector} width < 44px at {width}px"

        # Reduced motion disables transitions
        page.emulate_media(reduced_motion="reduce")
        duration = page.evaluate(
            "() => getComputedStyle(document.querySelector('.share-copy-btn')).transitionDuration"
        )
        assert duration == "0s"

        # Destroy cleans up DOM and listeners
        resolved_before = page.evaluate(
            "() => window.__harness.getResolvedEvents().length"
        )
        page.evaluate("() => window.__harness.controller.destroy()")
        assert page.locator(".share-widget").count() == 0
        assert (
            page.evaluate("() => window.__harness.controller.getState().destroyed")
            is True
        )
        page.evaluate("() => { window.location.hash = '#unfollow'; }")
        page.wait_for_timeout(80)
        resolved_after = page.evaluate(
            "() => window.__harness.getResolvedEvents().length"
        )
        assert resolved_after == resolved_before
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()


def test_zero_external_requests_zero_storage_strict_csp(
    browser: Browser, harness_site: dict[str, Any]
) -> None:
    """Verify strict CSP headers, zero CSP violations, zero external calls, zero storage."""
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, request_urls = _attach_error_collectors(page)
    try:
        response = page.goto(
            f"{harness_site['base_url']}/harness.html#stfu-69-fuck-off",
            wait_until="networkidle",
        )
        assert response is not None
        expected_headers = harness_site["headers"]
        for header_name, expected_value in expected_headers.items():
            actual_value = response.header_value(header_name.lower())
            assert actual_value == expected_value, (
                f"Header mismatch for {header_name}: {actual_value!r} != {expected_value!r}"
            )

        page.click(".share-copy-btn")
        page.wait_for_timeout(100)

        for req_url in request_urls:
            parsed = urlparse(req_url)
            assert parsed.hostname == "127.0.0.1", (
                f"External request detected: {req_url}"
            )

        storage_and_csp = page.evaluate(
            """() => ({
              localLen: window.localStorage.length,
              sessionLen: window.sessionStorage.length,
              cookies: document.cookie,
              cspViolations: window.__harness.getCspViolations(),
            })"""
        )
        assert storage_and_csp["localLen"] == 0
        assert storage_and_csp["sessionLen"] == 0
        assert storage_and_csp["cookies"] == ""
        assert storage_and_csp["cspViolations"] == []
        assert page_errors == []
        assert console_errors == []
    finally:
        context.close()
