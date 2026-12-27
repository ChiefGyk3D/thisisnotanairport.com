"""Unit, validator, and Playwright tests for the Arrivals board (#10)."""

from __future__ import annotations

import copy
import functools
import http.server
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "arrivals.json"
SCRIPT_PATH = REPO_ROOT / "scripts" / "validate_arrivals.py"
PUBLIC_DIR = REPO_ROOT / "public"
ARRIVALS_JS_PATH = PUBLIC_DIR / "arrivals.js"
ARRIVALS_CSS_PATH = PUBLIC_DIR / "arrivals.css"
HEADERS_PATH = PUBLIC_DIR / "_headers"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import validate_arrivals

EXPECTED_TAGLINE = "Welcome back. We knew you couldn't stay away."
MANDATORY_ARRIVALS = [
    ("ALT 002", "Burner Account"),
    ("LURK 001", "Your Block List"),
    ("VPN 443", "Definitely Not Me"),
    ("BYE 420", "Last Goodbye"),
    ("EX 007", "Three Weeks Ago"),
]
KNOWN_DEPARTURE_IDS = {
    "idgaf-404-somewhere-else",
    "bye-420-nobody-asked",
    "stfu-69-fuck-off",
    "fafo-666-find-out",
    "cry-247-therapy",
    "gras-101-outside",
    "ex-013-closure",
    "fan-001-my-block-list",
    "unf-001-your-big-exit",
}
EM_DASH = chr(0x2014)
EN_DASH = chr(0x2013)


def _parse_headers_file() -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw_line in HEADERS_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()
    return headers


class _CspHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(
        self,
        *args: Any,
        directory: str,
        response_headers: dict[str, str],
        **kwargs: Any,
    ) -> None:
        self._response_headers = response_headers
        super().__init__(*args, directory=directory, **kwargs)

    def end_headers(self) -> None:
        for key, value in self._response_headers.items():
            self.send_header(key, value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


def _serve_with_headers(
    directory: Path,
) -> tuple[http.server.ThreadingHTTPServer, str]:
    headers = _parse_headers_file()
    handler = functools.partial(
        _CspHandler,
        directory=str(directory),
        response_headers=headers,
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/index.html"


def _build_harness_dir(tmp_path: Path) -> Path:
    site_dir = tmp_path / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    for asset in (
        "style.css",
        "arrivals.css",
        "flights.js",
        "arrivals.js",
        "BarlowCondensed_700Bold.ttf",
        "sky.svg",
        "tux.png",
    ):
        shutil.copy2(PUBLIC_DIR / asset, site_dir / asset)

    mount_js = (
        "(function () {\n"
        "  'use strict';\n"
        "  window.__controller = window.IDGAFArrivals.mountTabController({\n"
        "    seconds: 14,\n"
        "  });\n"
        "})();\n"
    )
    (site_dir / "mount.js").write_text(mount_js, encoding="utf-8")

    html = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>This Is Not an Airport | ChiefGyk3D</title>\n"
        '<link rel="icon" href="tux.png">\n'
        '<link rel="stylesheet" href="style.css">\n'
        '<link rel="stylesheet" href="arrivals.css">\n'
        "<main>\n"
        "<header>\n"
        "<div><small><b>///</b> CHIEFGYK3D INTERNATIONAL</small>\n"
        "<h1>THIS IS NOT AN <em>AIRPORT.</em></h1>\n"
        "<p>There's no need to announce your departure.</p></div>\n"
        '<img src="tux.png" alt="Renegade Tux giving you the finger">\n'
        "</header>\n"
        '<section aria-label="Departures board">\n'
        '<div class="bar">\n'
        '<svg viewBox="0 0 36 36" aria-hidden="true">'
        '<rect width="36" height="36" rx="4" fill="#fbb03b"/>'
        '<path d="M4 27H32V30H4ZM4 15L7 14L12 17L17 15L10 7L14 6L24 12L30 10Q35 10 31 14L10 23Z"/>'
        "</svg>\n"
        "<h2>DEPARTURES</h2>\n"
        '<span class="clock">LOCAL TIME <time></time></span>\n'
        '<button id="sound" aria-label="Flap sound" aria-pressed="false" title="Toggle flap sound">'
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 9H7L12 5V19L7 15H3Z"/>'
        '<path id="waves" d="M16 10L21 15M16 15L21 10"/></svg></button>\n'
        "</div>\n"
        '<div class="grid labels">'
        "<span>Time</span><span>Flight</span><span>Destination</span>"
        "<span>Gate</span><span>Status</span></div>\n"
        '<div id="rows"></div>\n'
        '<div class="controls"><span id="page"></span><div id="dots"></div>\n'
        '<button id="prev" aria-label="Previous flights">&#8249;</button>\n'
        '<button id="pause" aria-label="Pause rotation">II</button>\n'
        '<button id="next" aria-label="Next flights">&#8250;</button></div>\n'
        "</section>\n"
        "<footer><div><strong>Still leaving?</strong> Your boarding pass is ready.</div>\n"
        '<button id="leave">Proceed to Fuck Off <span>&#10140;</span></button></footer>\n'
        "</main>\n"
        '<dialog aria-labelledby="passTitle">\n'
        '<button id="close" aria-label="Close">&times;</button>\n'
        '<small>CHIEFGYK3D INTERNATIONAL</small><h2 id="passTitle">BOARDING PASS</h2>\n'
        "<p>ONE WAY &nbsp; / &nbsp; ECONOMY MINUS</p>\n"
        '<h2 id="dest"></h2><div id="details"></div>\n'
        "<p>Emotional baggage exceeds the carry-on limit. Please check your ego at the gate.</p>\n"
        '<button id="print">Print pass</button> <a id="exit">Exit terminal &#8599;</a>\n'
        "</dialog>\n"
        '<script src="flights.js"></script>\n'
        '<script src="arrivals.js"></script>\n'
        '<script src="mount.js"></script>\n'
        "</html>\n"
    )
    (site_dir / "index.html").write_text(html, encoding="utf-8")
    return site_dir


def test_arrivals_catalog_schema_mandatory_rows_and_widths() -> None:
    data = validate_arrivals.load_arrivals(DATA_PATH)
    assert (
        validate_arrivals.validate_arrivals(data, reserved_ids=KNOWN_DEPARTURE_IDS)
        == []
    )

    assert data["version"] == 1
    assert data["tagline"] == EXPECTED_TAGLINE

    arrivals = data["arrivals"]
    assert len(arrivals) == 12
    assert len(arrivals) % 6 == 0

    ids = [row["id"] for row in arrivals]
    assert len(set(ids)) == 12
    assert KNOWN_DEPARTURE_IDS.isdisjoint(ids)

    by_flight = {row["flight"]: row for row in arrivals}
    for flight_code, expected_origin in MANDATORY_ARRIVALS:
        assert flight_code in by_flight, f"Missing mandatory arrival {flight_code}"
        assert by_flight[flight_code]["fullOrigin"] == expected_origin

    # VPN 443 must use a short board alias (<= 15) while retaining fullOrigin
    vpn_row = by_flight["VPN 443"]
    assert len(vpn_row["origin"]) <= 15
    assert vpn_row["origin"] != vpn_row["fullOrigin"].upper()
    assert vpn_row["fullOrigin"] == "Definitely Not Me"

    for row in arrivals:
        assert len(row["flight"]) <= 8
        assert len(row["origin"]) <= 15
        assert len(row["gate"]) <= 3
        assert len(row["status"]) <= 12
        for field in ("flight", "origin", "gate", "status"):
            assert row[field] == row[field].upper()
            assert row[field].isascii()
        assert row["fullOrigin"].strip()
        assert row["fullStatus"].strip()


def test_validator_cli_check_write_validate_only_and_drift(tmp_path: Path) -> None:
    check_proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert check_proc.returncode == 0, check_proc.stderr
    assert "12 arrivals across 2 pages" in check_proc.stdout

    val_proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--validate-only"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert val_proc.returncode == 0, val_proc.stderr

    out_js = tmp_path / "arrivals.js"
    write_proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--write", "--output", str(out_js)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert write_proc.returncode == 0, write_proc.stderr
    assert out_js.read_text(encoding="utf-8") == ARRIVALS_JS_PATH.read_text(
        encoding="utf-8"
    )

    out_js.write_text("// tampered\n", encoding="utf-8")
    drift_proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--check", "--output", str(out_js)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert drift_proc.returncode == 1
    assert "DRIFT:" in drift_proc.stderr


def test_validator_rejects_bad_inputs_duplicates_widths_pages_and_dashes(
    tmp_path: Path,
) -> None:
    base = validate_arrivals.load_arrivals(DATA_PATH)

    # Duplicate JSON keys rejected
    dup_json = tmp_path / "dup.json"
    dup_json.write_text('{"version": 1, "version": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        validate_arrivals.load_arrivals(dup_json)

    # Non-finite constant rejected
    nan_json = tmp_path / "nan.json"
    nan_json.write_text('{"version": NaN}', encoding="utf-8")
    with pytest.raises(ValueError, match="Non-standard JSON numeric constant"):
        validate_arrivals.load_arrivals(nan_json)

    # Incomplete page rejected
    short_page = copy.deepcopy(base)
    short_page["arrivals"] = short_page["arrivals"][:5]
    errors = validate_arrivals.validate_arrivals(short_page)
    assert any("multiple of 6" in err for err in errors)

    # Width violations rejected (8 / 15 / 3 / 12)
    wide = copy.deepcopy(base)
    wide["arrivals"][0]["flight"] = "TOO LONG9"
    wide["arrivals"][1]["origin"] = "SIXTEEN CHARS 16"
    wide["arrivals"][2]["gate"] = "G100"
    wide["arrivals"][3]["status"] = "THIRTEEN CHAR"
    errors = validate_arrivals.validate_arrivals(wide)
    assert any(".flight:" in err and "exceeding limit of 8" in err for err in errors)
    assert any(".origin:" in err and "exceeding limit of 15" in err for err in errors)
    assert any(".gate:" in err and "exceeding limit of 3" in err for err in errors)
    assert any(".status:" in err and "exceeding limit of 12" in err for err in errors)

    # Duplicate arrival ID and collision with departure ID
    dup_id = copy.deepcopy(base)
    dup_id["arrivals"][1]["id"] = dup_id["arrivals"][0]["id"]
    assert any(
        "duplicate arrival ID" in err
        for err in validate_arrivals.validate_arrivals(dup_id)
    )

    collide = copy.deepcopy(base)
    collide["arrivals"][0]["id"] = "bye-420-nobody-asked"
    errors = validate_arrivals.validate_arrivals(
        collide, reserved_ids={"bye-420-nobody-asked"}
    )
    assert any("collides with a departure ID" in err for err in errors)

    # Em dash rejected
    dashed = copy.deepcopy(base)
    dashed["tagline"] = f"Welcome back {EM_DASH} again"
    dashed["arrivals"][0]["fullOrigin"] = f"Burner {EN_DASH} Account"
    errors = validate_arrivals.validate_arrivals(dashed)
    assert any("tagline:" in err and "em/en dashes" in err for err in errors)
    assert any("fullOrigin:" in err and "em/en dashes" in err for err in errors)


def test_zero_em_dashes_and_no_tracking_or_identity_inference() -> None:
    issue_files = (
        DATA_PATH,
        SCRIPT_PATH,
        ARRIVALS_JS_PATH,
        ARRIVALS_CSS_PATH,
        Path(__file__),
    )
    for file_path in issue_files:
        text = file_path.read_text(encoding="utf-8")
        assert EM_DASH not in text, f"Em dash found in {file_path}"
        assert EN_DASH not in text, f"En dash found in {file_path}"

    js_text = ARRIVALS_JS_PATH.read_text(encoding="utf-8")
    css_text = ARRIVALS_CSS_PATH.read_text(encoding="utf-8")
    forbidden_apis = (
        "document.cookie",
        "localStorage",
        "sessionStorage",
        "indexedDB",
        "RTCPeerConnection",
        "webkitRTCPeerConnection",
        "fetch(",
        "XMLHttpRequest",
        "sendBeacon",
        "WebSocket",
        "EventSource",
        "navigator.geolocation",
        "navigator.userAgent",
        "innerHTML",
        "outerHTML",
        "eval(",
        "new Function",
    )
    for token in forbidden_apis:
        assert token not in js_text, f"Forbidden token {token!r} found in arrivals.js"
    assert not re.search(r"https?://[A-Za-z0-9]", js_text)
    assert not re.search(r"https?://[A-Za-z0-9]", css_text)


def test_playwright_tabs_header_tagline_independent_pages_and_aria_labels(
    tmp_path: Path,
) -> None:
    site_dir = _build_harness_dir(tmp_path)
    server, url = _serve_with_headers(site_dir)
    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.on(
                "console",
                lambda msg: (
                    console_errors.append(msg.text) if msg.type == "error" else None
                ),
            )
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "request",
                lambda req: (
                    external_requests.append(req.url)
                    if not req.url.startswith("http://127.0.0.1:")
                    and not req.url.startswith("data:")
                    else None
                ),
            )

            page.goto(url, wait_until="networkidle")

            # Frozen exports check
            frozen_check = page.evaluate(
                """() => ({
                  apiFrozen: Object.isFrozen(window.IDGAFArrivals),
                  listFrozen: Object.isFrozen(window.IDGAFArrivals.ARRIVALS),
                  rowFrozen: Object.isFrozen(window.IDGAFArrivals.ARRIVALS[0]),
                  mapFrozen: Object.isFrozen(window.IDGAFArrivals.ARRIVALS_BY_ID),
                  count: window.IDGAFArrivals.ARRIVALS.length,
                  tagline: window.IDGAFArrivals.TAGLINE,
                })"""
            )
            assert frozen_check == {
                "apiFrozen": True,
                "listFrozen": True,
                "rowFrozen": True,
                "mapFrozen": True,
                "count": 12,
                "tagline": EXPECTED_TAGLINE,
            }

            # Initial Departures state
            assert page.locator(".bar h2").inner_text() == "DEPARTURES"
            assert (
                page.locator(".labels span:nth-child(3)").inner_text().upper()
                == "DESTINATION"
            )
            assert (
                page.locator("header p").inner_text()
                == "There's no need to announce your departure."
            )
            assert page.locator("#page").inner_text() == "PAGE 01 / 08"
            assert page.locator("#dots i").count() == 8

            # Move Departures to Page 3
            page.click("#next")
            page.click("#next")
            assert page.locator("#page").inner_text() == "PAGE 03 / 08"

            # Switch to Arrivals
            page.click("#tab-arrivals")
            assert page.locator(".bar h2").inner_text() == "ARRIVALS"
            assert (
                page.locator(".labels span:nth-child(3)").inner_text().upper()
                == "ORIGIN"
            )
            assert page.locator("header p").inner_text() == EXPECTED_TAGLINE
            assert (
                page.locator("section").get_attribute("aria-label") == "Arrivals board"
            )
            assert page.locator("#page").inner_text() == "PAGE 01 / 02"
            assert page.locator("#dots i").count() == 2

            # Verify full accessible aria-label text on Page 1 rows (incl. VPN 443)
            aria_labels = page.locator("#rows .row").evaluate_all(
                "els => els.map(el => el.getAttribute('aria-label'))"
            )
            assert len(aria_labels) == 6
            assert "Flight ALT 002, Origin Burner Account," in aria_labels[0]
            assert "Flight LURK 001, Origin Your Block List," in aria_labels[1]
            assert (
                "Flight VPN 443, Origin Definitely Not Me, Gate 443, Status Rerouted through a different exit"
                in aria_labels[2]
            )
            assert "Flight BYE 420, Origin Last Goodbye," in aria_labels[3]
            assert "Flight EX 007, Origin Three Weeks Ago," in aria_labels[4]
            assert "Flight COPE 404, Origin Pure Copium," in aria_labels[5]

            # Verify short board alias rendered in tiles for VPN 443
            vpn_origin_tiles = page.locator(
                "#rows .row:nth-child(3) .field:nth-child(3) .tile"
            ).evaluate_all("els => els.map(el => el.dataset.letter).join('').trim()")
            assert vpn_origin_tiles == "DEF NOT ME"

            # Advance Arrivals to Page 2
            page.click("#next")
            assert page.locator("#page").inner_text() == "PAGE 02 / 02"
            page2_labels = page.locator("#rows .row").evaluate_all(
                "els => els.map(el => el.getAttribute('aria-label'))"
            )
            assert "Flight DEL 410, Origin Deleted Comment Thread," in page2_labels[0]
            assert "Flight HATE 001, Origin Hate Follow," in page2_labels[1]
            assert "Flight EDIT 003, Origin One Last Thing," in page2_labels[5]

            # Independent page memory across tab switches
            page.click("#tab-departures")
            assert page.locator("#page").inner_text() == "PAGE 03 / 08"
            assert (
                page.locator(".labels span:nth-child(3)").inner_text().upper()
                == "DESTINATION"
            )
            assert (
                page.locator("header p").inner_text()
                == "There's no need to announce your departure."
            )

            page.click("#tab-arrivals")
            assert page.locator("#page").inner_text() == "PAGE 02 / 02"

            # Zero cookies / storage touched
            storage_counts = page.evaluate(
                """() => ({
                  cookie: document.cookie,
                  ls: window.localStorage.length,
                  ss: window.sessionStorage.length,
                })"""
            )
            assert storage_counts == {"cookie": "", "ls": 0, "ss": 0}

            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    assert console_errors == []
    assert page_errors == []
    assert external_requests == []


def test_playwright_tab_switch_mid_flip_settles_cleanly(tmp_path: Path) -> None:
    site_dir = _build_harness_dir(tmp_path)
    server, url = _serve_with_headers(site_dir)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.emulate_media(reduced_motion="no-preference")
            page.goto(url, wait_until="networkidle")

            # Start a Departures flip, interrupt mid-flip to Arrivals, interrupt back and forth
            page.click("#next")
            page.wait_for_timeout(45)
            mid_flip_layers = page.locator(
                "#rows .tile .top, #rows .tile .bottom"
            ).count()
            assert mid_flip_layers > 0, "Expected active split-flap layers during flip"

            page.click("#tab-arrivals")
            page.wait_for_timeout(40)
            page.click("#tab-departures")
            page.wait_for_timeout(40)
            page.click("#tab-arrivals")

            # Wait until all Web Animations finish
            page.wait_for_function(
                "() => document.getAnimations().length === 0",
                timeout=5000,
            )

            tile_audit = page.evaluate(
                """() => {
                  const tiles = Array.from(document.querySelectorAll('#rows .tile'));
                  const stuckLayers = document.querySelectorAll('#rows .tile .top, #rows .tile .bottom').length;
                  const badChildCounts = tiles.filter(t => t.childElementCount !== 1).length;
                  const textMismatches = tiles.filter(
                    t => t.firstElementChild.textContent !== t.dataset.letter
                  ).length;
                  const flightsOnBoard = Array.from(document.querySelectorAll('#rows .row')).map(row => {
                    const flightField = row.querySelectorAll('.field')[1];
                    return Array.from(flightField.querySelectorAll('.tile'))
                      .map(t => t.firstElementChild.textContent)
                      .join('')
                      .trim();
                  });
                  return {
                    totalTiles: tiles.length,
                    stuckLayers,
                    badChildCounts,
                    textMismatches,
                    flightsOnBoard,
                  };
                }"""
            )
            assert tile_audit == {
                "totalTiles": 258,
                "stuckLayers": 0,
                "badChildCounts": 0,
                "textMismatches": 0,
                "flightsOnBoard": [
                    "ALT 002",
                    "LURK 001",
                    "VPN 443",
                    "BYE 420",
                    "EX 007",
                    "COPE 404",
                ],
            }

            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def test_playwright_arrival_cannot_issue_departing_boarding_pass(
    tmp_path: Path,
) -> None:
    site_dir = _build_harness_dir(tmp_path)
    server, url = _serve_with_headers(site_dir)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page.goto(url, wait_until="networkidle")

            # Switch to Arrivals and click footer action button (#leave)
            page.click("#tab-arrivals")
            page.click("#leave")

            dialog_open = page.evaluate("() => document.querySelector('dialog').open")
            assert dialog_open is False

            notice = page.locator("#arrivals-notice")
            assert notice.is_visible()
            assert "NO DEPARTURE PASS ISSUED" in notice.inner_text()
            assert "VPN 443" in notice.inner_text()
            assert "Definitely Not Me" in notice.inner_text()

            # Direct programmatic attempt with an arrival ID is also rejected even after switching back
            page.click('[data-action="switch-departures"]')
            assert page.locator(".bar h2").inner_text() == "DEPARTURES"
            assert not notice.is_visible()

            programmatic = page.evaluate(
                "() => window.__controller.requestBoardingPass('alt-002-burner-account')"
            )
            assert programmatic["allowed"] is False
            assert programmatic["reason"] == "arrivals-no-boarding-pass"
            assert page.evaluate("() => document.querySelector('dialog').open") is False
            assert notice.is_visible()

            # Dismiss notice via Escape and verify Departure pass still works on Departures
            page.keyboard.press("Escape")
            assert not notice.is_visible()

            page.click("#leave")
            assert page.evaluate("() => document.querySelector('dialog').open") is True
            assert page.locator("#dest").inner_text() == "FUCK OFF"
            assert "STFU 69" in page.locator("#details").inner_text()

            # Switching to Arrivals while dialog is open closes the departing pass dialog
            page.evaluate("() => window.__controller.switchTab('arrivals')")
            assert page.evaluate("() => document.querySelector('dialog').open") is False

            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def test_playwright_pause_reduced_motion_and_keyboard_navigation(
    tmp_path: Path,
) -> None:
    site_dir = _build_harness_dir(tmp_path)
    server, url = _serve_with_headers(site_dir)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
                reduced_motion="reduce",
            )
            page = context.new_page()
            page.goto(url, wait_until="networkidle")

            # Starts paused under reduced motion
            assert (
                page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
            )

            # Keyboard tab navigation: ArrowRight, Home, End, ArrowLeft
            page.focus("#tab-departures")
            page.keyboard.press("ArrowRight")
            assert (
                page.locator("#tab-arrivals").get_attribute("aria-selected") == "true"
            )
            assert page.evaluate("() => document.activeElement.id") == "tab-arrivals"
            assert page.locator("#rows .tile .top, #rows .tile .bottom").count() == 0

            page.keyboard.press("Home")
            assert (
                page.locator("#tab-departures").get_attribute("aria-selected") == "true"
            )
            assert page.evaluate("() => document.activeElement.id") == "tab-departures"

            page.keyboard.press("End")
            assert (
                page.locator("#tab-arrivals").get_attribute("aria-selected") == "true"
            )

            page.keyboard.press("ArrowLeft")
            assert (
                page.locator("#tab-departures").get_attribute("aria-selected") == "true"
            )

            # Pause button toggles cleanly via keyboard
            page.focus("#pause")
            page.keyboard.press("Enter")
            assert (
                page.locator("#pause").get_attribute("aria-label") == "Pause rotation"
            )
            page.keyboard.press("Space")
            assert (
                page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
            )

            browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (320, 568),
        (390, 844),
        (768, 1024),
        (1280, 800),
    ],
)
def test_playwright_responsive_viewports_and_touch_targets(
    tmp_path: Path,
    width: int,
    height: int,
) -> None:
    site_dir = _build_harness_dir(tmp_path)
    server, url = _serve_with_headers(site_dir)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.goto(url, wait_until="networkidle")

            for tab_id in ("#tab-departures", "#tab-arrivals"):
                page.click(tab_id)
                overflow = page.evaluate(
                    "() => document.documentElement.scrollWidth > document.documentElement.clientWidth"
                )
                assert overflow is False, (
                    f"Horizontal overflow at {width}x{height} on {tab_id}"
                )

                # Touch targets >= 44px on tab buttons
                for btn_sel in ("#tab-departures", "#tab-arrivals"):
                    box = page.locator(btn_sel).bounding_box()
                    assert box is not None
                    assert box["height"] >= 44, (
                        f"{btn_sel} height {box['height']} < 44 at {width}px"
                    )
                    assert box["width"] >= 44, (
                        f"{btn_sel} width {box['width']} < 44 at {width}px"
                    )

            # Open Arrivals notice and verify zero overflow + >= 44px notice buttons
            page.click("#leave")
            assert page.locator("#arrivals-notice").is_visible()
            overflow_notice = page.evaluate(
                "() => document.documentElement.scrollWidth > document.documentElement.clientWidth"
            )
            assert overflow_notice is False, (
                f"Overflow with notice open at {width}x{height}"
            )
            for btn_sel in (
                '[data-action="switch-departures"]',
                '[data-action="dismiss-notice"]',
            ):
                box = page.locator(btn_sel).bounding_box()
                assert box is not None
                assert box["height"] >= 44
                assert box["width"] >= 44

            browser.close()
    finally:
        server.shutdown()
        server.server_close()


def test_playwright_file_protocol_support(tmp_path: Path) -> None:
    site_dir = _build_harness_dir(tmp_path)
    file_url = (site_dir / "index.html").resolve().as_uri()
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(file_url, wait_until="load")
        assert page.locator(".bar h2").inner_text() == "DEPARTURES"

        page.click("#tab-arrivals")
        assert page.locator(".bar h2").inner_text() == "ARRIVALS"
        assert (
            page.locator(".labels span:nth-child(3)").inner_text().upper() == "ORIGIN"
        )
        assert page.locator("header p").inner_text() == EXPECTED_TAGLINE

        page.click("#leave")
        assert page.evaluate("() => document.querySelector('dialog').open") is False
        assert page.locator("#arrivals-notice").is_visible()

        browser.close()

    assert console_errors == []
    assert page_errors == []
