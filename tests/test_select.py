"""Playwright and static verification tests for flight row selection (#7)."""

from __future__ import annotations

import re
import shutil
import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
SELECT_JS = PUBLIC_DIR / "select.js"
SELECT_CSS = PUBLIC_DIR / "select.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

VIEWPORT_WIDTHS = (320, 390, 768, 1280)


def parse_public_headers() -> list[tuple[str, str]]:
    """Parse exact response headers from public/_headers."""
    headers: list[tuple[str, str]] = []
    for raw_line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        name, value = line.split(":", 1)
        headers.append((name.strip(), value.strip()))
    return headers


def build_harness_html() -> str:
    """Build a strict-CSP HTML harness with zero inline scripts or styles."""
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Flight Selection Test Harness</title>
  <link rel="icon" href="tux.png">
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="select.css">
</head>
<body>
  <main>
    <header>
      <div>
        <small><b>///</b> CHIEFGYK3D INTERNATIONAL</small>
        <h1>THIS IS NOT AN <em>AIRPORT.</em></h1>
        <p>There is no need to announce your departure.</p>
      </div>
      <img src="tux.png" alt="Renegade Tux giving you the finger">
    </header>
    <section id="board" aria-label="Departures board">
      <div class="bar">
        <h2>DEPARTURES</h2>
        <span class="clock">LOCAL TIME <time>14:15:00</time></span>
      </div>
      <div class="grid labels">
        <span>Time</span><span>Flight</span><span>Destination</span><span>Gate</span><span>Status</span>
      </div>
      <div id="rows"></div>
      <div class="controls">
        <span id="page">PAGE 01 / 02</span>
        <button id="tab-departures" type="button" aria-label="Departures tab">D</button>
        <button id="tab-arrivals" type="button" aria-label="Arrivals tab">A</button>
        <button id="prev" type="button" aria-label="Previous flights">&lsaquo;</button>
        <button id="next" type="button" aria-label="Next flights">&rsaquo;</button>
      </div>
    </section>
    <footer>
      <div><strong>Still leaving?</strong> Your boarding pass is ready.</div>
      <button id="leave" type="button">Proceed to Fuck Off</button>
    </footer>
  </main>
  <dialog id="pass-dialog" aria-labelledby="passTitle">
    <button id="close" type="button" aria-label="Close">&times;</button>
    <small>CHIEFGYK3D INTERNATIONAL</small>
    <h2 id="passTitle">BOARDING PASS</h2>
    <p>ONE WAY / ECONOMY MINUS</p>
    <h2 id="dest"></h2>
    <div id="details"></div>
    <p id="pass-id"></p>
    <button id="print" type="button">Print pass</button>
  </dialog>
  <script src="flights.js"></script>
  <script src="select.js"></script>
  <script src="harness.js"></script>
</body>
</html>
"""


def build_harness_js() -> str:
    """Build external harness JS (strict CSP default-src 'self' compliant)."""
    return """(function initHarness() {
  'use strict';

  var widths = [5, 8, 15, 3, 12];
  var pageIndex = 0;
  var activeTab = 'departures';
  var selectEvents = [];
  var openPassEvents = [];
  var activeRestoreFocus = null;

  var pagesData = [
    [
      { id: 'idgaf-404-somewhere-else', time: '14:05', flight: 'IDGAF404', dest: 'SOMEWHERE ELSE', gate: 'A01', status: 'DEPARTED' },
      { id: 'bye-420-nobody-asked', time: '14:10', flight: 'BYE 420', dest: 'NOBODY ASKED', gate: 'B12', status: 'BOARDING' },
      { id: 'stfu-69-fuck-off', time: '14:15', flight: 'STFU 69', dest: 'FUCK OFF', gate: 'F69', status: 'FINAL CALL' },
      { id: 'fafo-666-find-out', time: '14:20', flight: 'FAFO 666', dest: 'FIND OUT', gate: 'C04', status: 'DELAYED' },
      { id: 'cry-247-therapy', time: '14:25', flight: 'CRY 247', dest: 'THERAPY', gate: 'D08', status: 'CANCELLED' },
      { id: 'gras-101-outside', time: '14:30', flight: 'GRAS 101', dest: 'OUTSIDE', gate: 'G01', status: 'TOUCH GRASS' }
    ],
    [
      { id: 'hr-911-my-office', time: '14:35', flight: 'HR  911', dest: 'MY OFFICE', gate: 'HR1', status: 'BRING ID' },
      { id: 'cc-800-all-employees', time: '14:40', flight: 'CC  800', dest: 'ALL EMPLOYEES', gate: 'B02', status: 'REPLY ALL' },
      { id: 'pto-000-vacation', time: '14:45', flight: 'PTO 000', dest: 'VACATION', gate: 'C30', status: 'DENIED' },
      { id: 'ceo-001-record-profits', time: '14:50', flight: 'CEO 001', dest: 'RECORD PROFITS', gate: 'A01', status: 'ON TIME' },
      { id: 'pay-002-your-raise', time: '14:55', flight: 'PAY 002', dest: 'YOUR RAISE', gate: 'A02', status: 'DIVERTED' },
      { id: 'rto-005-zoom-at-work', time: '15:00', flight: 'RTO 005', dest: 'ZOOM AT WORK', gate: 'E09', status: 'MANDATORY' }
    ]
  ];

  var arrivalsData = [
    { id: 'alt-002-burner-account', time: '14:05', flight: 'ALT 002', dest: 'BURNER ACCOUNT', gate: 'B02', status: 'LANDED' },
    { id: 'lurk-001-block-list', time: '14:10', flight: 'LURK 001', dest: 'YOUR BLOCK LIST', gate: 'L01', status: 'INCOGNITO' },
    { id: 'vpn-443-def-not-me', time: '14:15', flight: 'VPN 443', dest: 'DEF NOT ME', gate: '443', status: 'REROUTED' },
    { id: 'mute-404-still-here', time: '14:20', flight: 'MUTE 404', dest: 'STILL HERE', gate: 'M04', status: 'ARRIVED' },
    { id: 'sub-009-came-back', time: '14:25', flight: 'SUB 009', dest: 'CAME BACK', gate: 'S09', status: 'AT GATE' },
    { id: 'echo-007-last-word', time: '14:30', flight: 'ECHO 007', dest: 'LAST WORD', gate: 'E07', status: 'BOARDING' }
  ];

  var boardEl = document.getElementById('board');
  var rowsEl = document.getElementById('rows');
  var pageEl = document.getElementById('page');
  var passDialog = document.getElementById('pass-dialog');
  var destEl = document.getElementById('dest');
  var detailsEl = document.getElementById('details');
  var passIdEl = document.getElementById('pass-id');
  var leaveBtn = document.getElementById('leave');
  var closeBtn = document.getElementById('close');

  function makeEl(parent, tag, cls) {
    var el = document.createElement(tag);
    if (cls) {
      el.className = cls;
    }
    parent.appendChild(el);
    return el;
  }

  var rowViews = [];
  for (var r = 0; r < 6; r += 1) {
    var row = makeEl(rowsEl, 'div', 'grid row');
    row.setAttribute('role', 'img');
    var fields = [];
    for (var c = 0; c < widths.length; c += 1) {
      var field = makeEl(row, 'div', 'field');
      field.setAttribute('aria-hidden', 'true');
      var tiles = [];
      for (var t = 0; t < widths[c]; t += 1) {
        var tile = makeEl(field, 'span', 'tile');
        makeEl(tile, 'i', '');
        tiles.push(tile);
      }
      fields.push(tiles);
    }
    rowViews.push({ row: row, fields: fields });
  }

  function currentList() {
    return activeTab === 'arrivals' ? arrivalsData : pagesData[pageIndex];
  }

  function renderBoardRows() {
    var list = currentList();
    for (var r = 0; r < rowViews.length; r += 1) {
      var f = list[r];
      var vals = [f.time, f.flight, f.dest, f.gate, f.status];
      rowViews[r].row.setAttribute(
        'aria-label',
        'Time ' + f.time + ', Flight ' + f.flight + ', Destination ' + f.dest + ', Gate ' + f.gate + ', Status ' + f.status
      );
      for (var c = 0; c < widths.length; c += 1) {
        var text = vals[c];
        var tiles = rowViews[r].fields[c];
        for (var t = 0; t < tiles.length; t += 1) {
          tiles[t].firstChild.textContent = text[t] || ' ';
        }
      }
    }
    pageEl.textContent = activeTab === 'arrivals'
      ? 'ARRIVALS 01 / 01'
      : 'PAGE 0' + (pageIndex + 1) + ' / 0' + pagesData.length;
  }

  function openPassModal(flight, restoreFn) {
    if (!flight) {
      return;
    }
    destEl.textContent = flight.dest;
    detailsEl.textContent = flight.flight + '  /  GATE ' + flight.gate + '  /  ' + flight.time;
    passIdEl.textContent = flight.id;
    activeRestoreFocus = restoreFn || null;
    if (!passDialog.open) {
      passDialog.showModal();
    }
  }

  renderBoardRows();

  var controller = window.IDGAFSelect.mount(boardEl, {
    getVisibleFlights: function getVisibleFlights() {
      return currentList();
    },
    getDefaultIndex: function getDefaultIndex() {
      return 2;
    },
    isSelectionAllowed: function isSelectionAllowed() {
      return activeTab === 'departures';
    },
    onSelect: function onSelect(flight, meta) {
      selectEvents.push({ id: flight.id, dest: flight.dest, source: meta.source, isDefault: meta.isDefault });
    },
    onOpenPass: function onOpenPass(flight, meta) {
      openPassEvents.push({ id: flight.id, dest: flight.dest, source: meta.source });
      openPassModal(flight, meta.restoreFocus);
    }
  });

  leaveBtn.addEventListener('click', function onLeaveClick() {
    var chosen = controller.getSelected();
    openPassModal(chosen, function restoreLeave() {
      leaveBtn.focus();
    });
  });

  closeBtn.addEventListener('click', function onCloseClick() {
    passDialog.close();
  });

  passDialog.addEventListener('close', function onDialogClose() {
    if (typeof activeRestoreFocus === 'function') {
      var restore = activeRestoreFocus;
      activeRestoreFocus = null;
      restore();
    }
  });

  document.getElementById('next').addEventListener('click', function onNext() {
    pageIndex = (pageIndex + 1) % pagesData.length;
    renderBoardRows();
    controller.refresh();
  });

  document.getElementById('prev').addEventListener('click', function onPrev() {
    pageIndex = (pageIndex - 1 + pagesData.length) % pagesData.length;
    renderBoardRows();
    controller.refresh();
  });

  document.getElementById('tab-arrivals').addEventListener('click', function onArrivals() {
    activeTab = 'arrivals';
    renderBoardRows();
    controller.refresh();
  });

  document.getElementById('tab-departures').addEventListener('click', function onDepartures() {
    activeTab = 'departures';
    renderBoardRows();
    controller.refresh();
  });

  window.__harness = {
    controller: controller,
    getSelectEvents: function () {
      return selectEvents.slice();
    },
    getOpenPassEvents: function () {
      return openPassEvents.slice();
    },
    getActiveTab: function () {
      return activeTab;
    },
    getPageIndex: function () {
      return pageIndex;
    }
  };
})();
"""


def create_harness_dir(tmp_path: Path) -> Path:
    """Copy public assets into tmp_path and write the standalone test harness."""
    site_dir = tmp_path / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    for asset in (
        "style.css",
        "select.css",
        "select.js",
        "flights.js",
        "tux.png",
        "sky.svg",
        "BarlowCondensed_700Bold.ttf",
    ):
        src = PUBLIC_DIR / asset
        if src.exists():
            shutil.copy2(src, site_dir / asset)
    (site_dir / "index.html").write_text(build_harness_html(), encoding="utf-8")
    (site_dir / "harness.js").write_text(build_harness_js(), encoding="utf-8")
    return site_dir


class CSPHandler(SimpleHTTPRequestHandler):
    """HTTP handler serving exact public/_headers headers and suppressing logs."""

    extra_headers: ClassVar[list[tuple[str, str]]] = []

    def end_headers(self) -> None:
        for name, value in self.extra_headers:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture()
def harness_site(tmp_path: Path) -> Path:
    return create_harness_dir(tmp_path)


@pytest.fixture()
def http_server_url(harness_site: Path) -> Iterator[str]:
    headers = parse_public_headers()

    class BoundHandler(CSPHandler):
        extra_headers = headers

    handler = partial(BoundHandler, directory=str(harness_site))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/index.html"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as pw:
        instance = pw.chromium.launch(headless=True)
        try:
            yield instance
        finally:
            instance.close()


def attach_error_collectors(page: Page) -> tuple[list[str], list[str], list[str]]:
    page_errors: list[str] = []
    console_errors: list[str] = []
    external_requests: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )

    def on_request(req) -> None:
        url = req.url
        if not url.startswith(("http://127.0.0.1:", "file://")):
            external_requests.append(url)

    page.on("request", on_request)
    return page_errors, console_errors, external_requests


def test_static_hygiene_and_csp_safety() -> None:
    """Verify pure ASCII, zero em dashes, zero unsafe DOM/storage/network APIs."""
    js_text = SELECT_JS.read_text(encoding="utf-8")
    css_text = SELECT_CSS.read_text(encoding="utf-8")
    test_text = Path(__file__).read_text(encoding="utf-8")

    for label, text in (("select.js", js_text), ("select.css", css_text)):
        assert "\u2014" not in text, f"Em dash found in {label}"
        assert "\u2013" not in text, f"En dash found in {label}"
        non_ascii = [ch for ch in text if ord(ch) > 127]
        assert not non_ascii, f"Non-ASCII characters in {label}: {non_ascii[:5]}"

    forbidden_js_patterns = (
        r"\binnerHTML\b",
        r"\bouterHTML\b",
        r"\binsertAdjacentHTML\b",
        r"\bdocument\.write\b",
        r"\beval\s*\(",
        r"\bnew\s+Function\b",
        r"\.style\.",
        r"\bsetAttribute\s*\(\s*['\"]style['\"]",
        r"\blocalStorage\b",
        r"\bsessionStorage\b",
        r"\bdocument\.cookie\b",
        r"\bindexedDB\b",
        r"\bfetch\s*\(",
        r"\bXMLHttpRequest\b",
        r"\bWebSocket\b",
        r"\bsendBeacon\b",
        r"/home/",
    )
    for pattern in forbidden_js_patterns:
        assert not re.search(pattern, js_text), (
            f"Forbidden pattern in select.js: {pattern}"
        )

    assert "/home/" not in css_text
    assert "/home/" not in test_text.replace('"/home/"', "")


def test_default_fallback_and_frozen_api_over_strict_csp(
    browser: Browser, http_server_url: str
) -> None:
    """Verify default index 2 fallback, strict CSP headers, and deep-frozen API."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        response = page.goto(http_server_url, wait_until="load")
        assert response is not None
        csp = response.headers.get("content-security-policy", "")
        assert "default-src 'self'" in csp
        assert "object-src 'none'" in csp

        api_checks = page.evaluate("""() => {
          const api = window.IDGAFSelect;
          const ctrl = window.__harness.controller;
          const sel = ctrl.getSelected();
          return {
            apiFrozen: Object.isFrozen(api),
            ctrlFrozen: Object.isFrozen(ctrl),
            selFrozen: Object.isFrozen(sel),
            selected: sel,
            storageEmpty: localStorage.length === 0 && sessionStorage.length === 0 && document.cookie === ''
          };
        }""")
        assert api_checks["apiFrozen"] is True
        assert api_checks["ctrlFrozen"] is True
        assert api_checks["selFrozen"] is True
        assert api_checks["storageEmpty"] is True

        selected = api_checks["selected"]
        assert selected["index"] == 2
        assert selected["id"] == "stfu-69-fuck-off"
        assert selected["flight"] == "STFU 69"
        assert selected["dest"] == "FUCK OFF"
        assert selected["gate"] == "F69"
        assert selected["time"] == "14:15"
        assert selected["isDefault"] is True
        assert selected["isExplicit"] is False

        # Verify default row has aria-selected="true" and .is-selected, others false
        rows = page.locator("#rows .row")
        assert rows.count() == 6
        for idx in range(6):
            expected = "true" if idx == 2 else "false"
            assert rows.nth(idx).get_attribute("aria-selected") == expected
            assert rows.nth(idx).get_attribute("role") == "option"

        # Individual letters/tiles must never be focusable
        focusable_children = page.locator("#rows .row [tabindex]").count()
        assert focusable_children == 0
        hidden_fields = page.locator("#rows .row .field[aria-hidden='true']").count()
        assert hidden_fields == 30

        # One-click "Proceed to Fuck Off" still opens the 3rd visible flight
        page.click("#leave")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is True
        assert page.locator("#dest").inner_text() == "FUCK OFF"
        assert page.locator("#details").inner_text() == "STFU 69 / GATE F69 / 14:15"

        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False
        assert page.evaluate("document.activeElement.id") == "leave"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


def test_click_selection_and_pass_stability_across_rotation(
    browser: Browser, http_server_url: str
) -> None:
    """Clicking any row selects it and keeps flight stable even if board rotates."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        page.goto(http_server_url, wait_until="load")

        # Click first row (index 0)
        page.locator("#rows .row").nth(0).click()
        selected = page.evaluate("window.__harness.controller.getSelected()")
        assert selected["id"] == "idgaf-404-somewhere-else"
        assert selected["flight"] == "IDGAF404"
        assert selected["dest"] == "SOMEWHERE ELSE"
        assert selected["gate"] == "A01"
        assert selected["time"] == "14:05"
        assert selected["isExplicit"] is True
        assert selected["isDefault"] is False

        assert (
            page.locator("#rows .row").nth(0).get_attribute("aria-selected") == "true"
        )
        assert (
            page.locator("#rows .row").nth(2).get_attribute("aria-selected") == "false"
        )
        assert (
            "IDGAF404 to SOMEWHERE ELSE" in page.locator(".select-status").inner_text()
        )

        # Open boarding pass via #leave
        page.click("#leave")
        assert page.locator("#dest").inner_text() == "SOMEWHERE ELSE"
        assert page.locator("#details").inner_text() == "IDGAF404 / GATE A01 / 14:05"

        # Simulate board paging to page 2 while pass is open
        page.evaluate("document.getElementById('next').click()")
        assert page.evaluate("window.__harness.getPageIndex()") == 1
        still_selected = page.evaluate("window.__harness.controller.getSelected()")
        assert still_selected["id"] == "idgaf-404-somewhere-else"
        assert still_selected["flight"] == "IDGAF404"
        assert still_selected["dest"] == "SOMEWHERE ELSE"
        assert still_selected["gate"] == "A01"
        assert still_selected["time"] == "14:05"
        assert still_selected["visible"] is False
        assert page.locator("#dest").inner_text() == "SOMEWHERE ELSE"
        assert page.locator("#details").inner_text() == "IDGAF404 / GATE A01 / 14:05"

        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False

        # Clicking Reset button restores default 3rd visible flight on current page (page 2 -> PTO 000)
        page.click(".select-clear-btn")
        reset_selected = page.evaluate("window.__harness.controller.getSelected()")
        assert reset_selected["index"] == 2
        assert reset_selected["id"] == "pto-000-vacation"
        assert reset_selected["dest"] == "VACATION"
        assert reset_selected["isDefault"] is True
        assert reset_selected["isExplicit"] is False
        assert page.locator(".select-clear-btn").is_hidden()

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


def test_keyboard_navigation_and_direct_open_pass(
    browser: Browser, http_server_url: str
) -> None:
    """Verify Tab, ArrowDown/Up, Home/End, Space/Enter selection and direct open-pass."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        page.goto(http_server_url, wait_until="load")

        # Verify roving tabindex starts on row 2
        tab_indices = page.evaluate(
            "Array.from(document.querySelectorAll('#rows .row')).map(r => r.getAttribute('tabindex'))"
        )
        assert tab_indices == ["-1", "-1", "0", "-1", "-1", "-1"]

        # Tab from top of document lands directly on the active row (row 2), never on a tile
        page.keyboard.press("Tab")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "2"
        )

        # Move down with ArrowDown -> row 3, select with Space
        page.keyboard.press("ArrowDown")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "3"
        )
        page.keyboard.press("Space")
        sel = page.evaluate("window.__harness.controller.getSelected()")
        assert sel["id"] == "fafo-666-find-out"
        assert sel["isExplicit"] is True

        # Move up twice with ArrowUp -> row 1, select with Enter
        page.keyboard.press("ArrowUp")
        page.keyboard.press("ArrowUp")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "1"
        )
        page.keyboard.press("Enter")
        sel = page.evaluate("window.__harness.controller.getSelected()")
        assert sel["id"] == "bye-420-nobody-asked"
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False

        # Pressing Enter again on already-explicitly-selected row triggers direct open-pass
        page.keyboard.press("Enter")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is True
        assert page.locator("#dest").inner_text() == "NOBODY ASKED"
        assert page.locator("#details").inner_text() == "BYE 420 / GATE B12 / 14:10"

        # Escape closes dialog and restores focus to row 1
        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "1"
        )

        # End jumps to last row (index 5); Home jumps to first row (index 0)
        page.keyboard.press("End")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "5"
        )
        page.keyboard.press("Space")
        assert (
            page.evaluate("window.__harness.controller.getSelected().id")
            == "gras-101-outside"
        )

        page.keyboard.press("Home")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-row-index')")
            == "0"
        )
        page.keyboard.press("Enter")
        assert (
            page.evaluate("window.__harness.controller.getSelected().id")
            == "idgaf-404-somewhere-else"
        )

        # Direct open-pass button in selection bar opens pass and restores focus on Escape
        page.click(".select-open-btn")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is True
        assert page.locator("#dest").inner_text() == "SOMEWHERE ELSE"
        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False
        assert (
            page.evaluate(
                "document.activeElement.classList.contains('select-open-btn')"
            )
            is True
        )

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


@pytest.mark.parametrize(
    (
        "viewport_width",
        "row_index",
        "expected_flight",
        "expected_dest",
        "expected_gate",
        "expected_time",
    ),
    [
        (1280, 0, "IDGAF404", "SOMEWHERE ELSE", "A01", "14:05"),
        (1280, 5, "GRAS 101", "OUTSIDE", "G01", "14:30"),
        (390, 0, "IDGAF404", "SOMEWHERE ELSE", "A01", "14:05"),
        (390, 5, "GRAS 101", "OUTSIDE", "G01", "14:30"),
    ],
)
def test_first_and_last_rows_desktop_and_mobile_escape_focus(
    browser: Browser,
    http_server_url: str,
    viewport_width: int,
    row_index: int,
    expected_flight: str,
    expected_dest: str,
    expected_gate: str,
    expected_time: str,
) -> None:
    """Test first and last rows on desktop and mobile, including Escape and focus restoration."""
    page = browser.new_page(viewport={"width": viewport_width, "height": 844})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        page.goto(http_server_url, wait_until="load")

        row = page.locator("#rows .row").nth(row_index)
        row.click()
        assert row.get_attribute("aria-selected") == "true"

        # Screen-reader label retains time and gate even on mobile where columns hide
        aria_label = row.get_attribute("aria-label") or ""
        assert expected_time in aria_label
        assert expected_gate in aria_label
        assert expected_flight in aria_label
        assert expected_dest in aria_label

        # Open pass via primary CTA and verify all four fields match selected row
        page.click("#leave")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is True
        assert page.locator("#dest").inner_text() == expected_dest
        assert page.locator("#details").inner_text() == (
            f"{expected_flight} / GATE {expected_gate} / {expected_time}"
        )

        # Escape closes dialog and restores focus to #leave
        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False
        assert page.evaluate("document.activeElement.id") == "leave"
        assert row.get_attribute("aria-selected") == "true"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


def test_arrivals_disables_selection_and_api_guardrails(
    browser: Browser, http_server_url: str
) -> None:
    """isSelectionAllowed: () => false disables selection cleanly on Arrivals."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        page.goto(http_server_url, wait_until="load")

        # Programmatic selectById and invalid input guardrails on Departures
        assert (
            page.evaluate(
                "window.__harness.controller.selectById('cry-247-therapy').dest"
            )
            == "THERAPY"
        )
        assert (
            page.evaluate("window.__harness.controller.selectById('nonexistent-id')")
            is None
        )
        assert page.evaluate("window.__harness.controller.selectByIndex(99)") is None
        assert page.evaluate("window.__harness.controller.selectByIndex(-1)") is None
        assert (
            page.evaluate("window.__harness.controller.getSelected().id")
            == "cry-247-therapy"
        )

        # Switch to Arrivals tab -> isSelectionAllowed() returns false
        events_before = page.evaluate("window.__harness.getSelectEvents().length")
        page.click("#tab-arrivals")

        assert page.evaluate("window.__harness.controller.getSelected()") is None
        assert page.locator(".select-bar").is_hidden()
        assert page.locator("#rows .row.is-selected").count() == 0
        assert page.locator("#rows .row[aria-selected='true']").count() == 0
        assert page.locator("#rows .row[role='option']").count() == 0
        assert page.locator("#rows .row[tabindex]").count() == 0

        # Clicking an arrival row or calling API must never select an arrival
        page.locator("#rows .row").nth(0).click()
        assert page.evaluate("window.__harness.controller.selectByIndex(0)") is None
        assert (
            page.evaluate(
                "window.__harness.controller.selectById('alt-002-burner-account')"
            )
            is None
        )
        assert page.evaluate("window.__harness.controller.getSelected()") is None
        assert (
            page.evaluate("window.__harness.getSelectEvents().length") == events_before
        )

        # Switch back to Departures -> selection cleanly resumes
        page.click("#tab-departures")
        resumed = page.evaluate("window.__harness.controller.getSelected()")
        assert resumed is not None
        assert resumed["id"] == "cry-247-therapy"
        assert page.locator(".select-bar").is_visible()

        # destroy() restores DOM cleanly and becomes a safe no-op
        page.evaluate("window.__harness.controller.destroy()")
        assert page.locator(".select-bar").count() == 0
        assert page.locator("#rows .row.is-selected").count() == 0
        assert page.locator("#rows .row[role='img']").count() == 6
        assert page.evaluate("window.__harness.controller.getSelected()") is None
        assert page.evaluate("window.__harness.controller.selectByIndex(0)") is None

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


def test_responsive_zero_overflow_hit_targets_and_reduced_motion(
    browser: Browser, http_server_url: str
) -> None:
    """Verify zero overflow and 44px+ hit targets at 320/390/768/1280px and reduced motion."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        page.goto(http_server_url, wait_until="load")
        page.locator("#rows .row").nth(
            0
        ).click()  # Show both Issue pass and Reset buttons

        for width in VIEWPORT_WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow is False, f"Horizontal overflow detected at {width}px"

            row_heights = page.evaluate(
                "Array.from(document.querySelectorAll('#rows .row')).map(r => r.getBoundingClientRect().height)"
            )
            assert all(h >= 43.5 for h in row_heights), (
                f"Row height < 44px at {width}px: {row_heights}"
            )

            btn_boxes = page.evaluate("""() => {
              return ['.select-open-btn', '.select-clear-btn'].map(sel => {
                const rect = document.querySelector(sel).getBoundingClientRect();
                return { sel, width: rect.width, height: rect.height };
              });
            }""")
            for box in btn_boxes:
                assert box["height"] >= 43.5, (
                    f"{box['sel']} height < 44px at {width}px: {box}"
                )
                assert box["width"] >= 43.5, (
                    f"{box['sel']} width < 44px at {width}px: {box}"
                )

        # prefers-reduced-motion disables transitions
        page.emulate_media(reduced_motion="reduce")
        row_transition = page.evaluate(
            "getComputedStyle(document.querySelector('#rows .row')).transitionDuration"
        )
        assert row_transition == "0s"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()


def test_file_uri_direct_open_works(browser: Browser, harness_site: Path) -> None:
    """Verify direct file:// usage works cleanly with zero external requests."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page_errors, console_errors, external_requests = attach_error_collectors(page)
    try:
        file_url = (harness_site / "index.html").resolve().as_uri()
        page.goto(file_url, wait_until="load")

        default_sel = page.evaluate("window.__harness.controller.getSelected()")
        assert default_sel["index"] == 2
        assert default_sel["dest"] == "FUCK OFF"

        # Click last row and verify pass updates
        page.locator("#rows .row").nth(5).click()
        page.click("#leave")
        assert page.locator("#dest").inner_text() == "OUTSIDE"
        assert page.locator("#details").inner_text() == "GRAS 101 / GATE G01 / 14:30"
        page.keyboard.press("Escape")
        assert page.locator("#pass-dialog").evaluate("el => el.open") is False

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
    finally:
        page.close()
