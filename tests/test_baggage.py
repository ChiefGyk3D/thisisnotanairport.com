"""Playwright and contract tests for emotional baggage scale (issue #14)."""

from __future__ import annotations

import functools
import http.server
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
BAGGAGE_JS = PUBLIC_DIR / "baggage.js"
BAGGAGE_CSS = PUBLIC_DIR / "baggage.css"
OVERLOAD_QUOTE = "Unfortunately, your emotional baggage exceeds the structural limitations of the aircraft."

EXPECTED_ITEMS = [
    ("fragile-ego", "Fragile ego", 45),
    ("unsolicited-opinions", "Unsolicited opinions", 28),
    ("main-character-syndrome", "Main character syndrome", 72),
    ("unresolved-childhood-issues", "Unresolved childhood issues", 36),
    ("distro-superiority", "Distro superiority", 64),
    ("linkedin-thought-leadership", "LinkedIn thought leadership", 120),
    ("podcast-mic", "Podcast mic", 2),
    ("political-identity", "Political identity", 180),
]

HARNESS_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Baggage Scale Harness</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="baggage.css">
  <style>
    .harness-shell {
      width: min(94%, 960px);
      margin: 20px auto;
      display: grid;
      gap: 16px;
    }
    .harness-pass {
      padding: 14px;
      border: 1px solid #767676;
      border-radius: 8px;
      background: #181818;
      color: #f8f6f1;
    }
    .harness-proceed {
      min-height: 44px;
      padding: 8px 16px;
      background: #fbb03b;
      color: #101010;
      border: 0;
      border-radius: 5px;
      font: 700 15px Arial, sans-serif;
      cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="harness-shell">
    <div id="baggage-root"></div>
    <div class="harness-pass" id="pass-preview">
      <div id="pass-line">BAGGAGE: 0 KG / 23 KG ALLOWANCE</div>
      <div id="pass-weight">0 kg / 23 kg</div>
      <button type="button" class="harness-proceed" id="proceed-checkin">
        Proceed to Check-in
      </button>
    </div>
    <div id="boundary-root"></div>
  </div>
  <script src="baggage.js"></script>
  <script>
    window.__changes = [];
    window.__resets = 0;
    window.__proceedClicks = 0;
    const passLine = document.getElementById('pass-line');
    const passWeight = document.getElementById('pass-weight');
    const proceedBtn = document.getElementById('proceed-checkin');

    proceedBtn.addEventListener('click', () => {
      window.__proceedClicks += 1;
    });

    window.__controller = window.IDGAFBaggage.mount(
      document.getElementById('baggage-root'),
      {
        onChange(snapshot) {
          window.__changes.push(snapshot);
          passLine.textContent = snapshot.passSummary.line;
          passWeight.textContent = snapshot.passSummary.weightText;
          proceedBtn.disabled = !snapshot.canCheckIn;
        },
        onReset() {
          window.__resets += 1;
        },
      }
    );
  </script>
</body>
</html>
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """HTTP handler that suppresses access log noise during tests."""

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True)
        yield launched
        launched.close()


@pytest.fixture()
def harness_dir(tmp_path: Path) -> Path:
    for filename in (
        "baggage.js",
        "baggage.css",
        "style.css",
        "BarlowCondensed_700Bold.ttf",
    ):
        src = PUBLIC_DIR / filename
        if src.exists():
            shutil.copy2(src, tmp_path / filename)
    (tmp_path / "harness.html").write_text(HARNESS_HTML, encoding="utf-8")
    return tmp_path


@pytest.fixture()
def http_harness_url(harness_dir: Path) -> Iterator[str]:
    handler = functools.partial(QuietHandler, directory=str(harness_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/harness.html"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def _open_monitored_page(browser, url: str) -> tuple[Page, list[str], list[str]]:
    page = browser.new_page()
    page.set_default_timeout(5000)
    errors: list[str] = []
    requests: list[str] = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("request", lambda req: requests.append(req.url))
    page.goto(url, wait_until="load")
    return page, errors, requests


def _assert_no_external_requests(requests: list[str], mode: str) -> None:
    for req_url in requests:
        if mode == "http":
            assert req_url.startswith("http://127.0.0.1:"), (
                f"Unexpected request: {req_url}"
            )
        else:
            assert req_url.startswith("file://"), (
                f"Unexpected file-mode request: {req_url}"
            )


def _assert_zero_storage(page: Page) -> None:
    storage_state = page.evaluate(
        """() => ({
            localLen: window.localStorage.length,
            sessionLen: window.sessionStorage.length,
            cookie: document.cookie,
        })"""
    )
    assert storage_state == {"localLen": 0, "sessionLen": 0, "cookie": ""}


def test_static_hygiene_and_privacy_guards() -> None:
    js_text = BAGGAGE_JS.read_text(encoding="utf-8")
    css_text = BAGGAGE_CSS.read_text(encoding="utf-8")
    test_text = Path(__file__).read_text(encoding="utf-8")

    # Zero em dashes across deliverables.
    assert "\u2014" not in js_text
    assert "\u2014" not in css_text
    assert "\u2014" not in test_text

    # No unsafe DOM sinks, storage APIs, or network calls in baggage.js.
    forbidden_js = (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "indexedDB",
        "fetch(",
        "XMLHttpRequest",
        "sendBeacon",
        "http://",
        "https://",
    )
    for token in forbidden_js:
        assert token not in js_text, f"Forbidden token {token!r} found in baggage.js"

    # No external URLs in baggage.css.
    assert "http://" not in css_text
    assert "https://" not in css_text


def test_pure_api_catalog_and_boundaries(browser, http_harness_url: str) -> None:
    page, errors, requests = _open_monitored_page(browser, http_harness_url)
    try:
        items = page.evaluate("() => window.IDGAFBaggage.ITEMS")
        actual = [(item["id"], item["label"], item["weightKg"]) for item in items]
        assert actual == EXPECTED_ITEMS
        assert sum(weight for _, _, weight in EXPECTED_ITEMS) == 547

        allowance = page.evaluate("() => window.IDGAFBaggage.ALLOWANCE_KG")
        assert allowance == 23

        # Exact boundary checks: 0, 2, 23, 24, 500, 501, 547 kg.
        boundaries = page.evaluate(
            """() => [0, 2, 23, 24, 500, 501, 547, -10, NaN].map(
                (kg) => window.IDGAFBaggage.assessWeight(kg)
            )"""
        )

        # 0 kg
        assert boundaries[0]["totalKg"] == 0
        assert boundaries[0]["remainingKg"] == 23
        assert boundaries[0]["overweightKg"] == 0
        assert boundaries[0]["isOverweight"] is False
        assert boundaries[0]["canCheckIn"] is True
        assert boundaries[0]["blocksCheckIn"] is False

        # 2 kg
        assert boundaries[1]["totalKg"] == 2
        assert boundaries[1]["remainingKg"] == 21
        assert boundaries[1]["overweightKg"] == 0
        assert boundaries[1]["isOverweight"] is False
        assert boundaries[1]["canCheckIn"] is True

        # 23 kg exact allowance (not overweight)
        assert boundaries[2]["totalKg"] == 23
        assert boundaries[2]["remainingKg"] == 0
        assert boundaries[2]["overweightKg"] == 0
        assert boundaries[2]["isOverweight"] is False
        assert boundaries[2]["isExactAllowance"] is True
        assert boundaries[2]["canCheckIn"] is True
        assert OVERLOAD_QUOTE not in boundaries[2]["message"]

        # 24 kg (1 kg overweight)
        assert boundaries[3]["totalKg"] == 24
        assert boundaries[3]["remainingKg"] == 0
        assert boundaries[3]["overweightKg"] == 1
        assert boundaries[3]["isOverweight"] is True
        assert boundaries[3]["canCheckIn"] is True
        assert boundaries[3]["blocksCheckIn"] is False
        assert OVERLOAD_QUOTE in boundaries[3]["message"]

        # 500 kg (heavy, not absurd yet)
        assert boundaries[4]["isOverweight"] is True
        assert boundaries[4]["isAbsurdOverweight"] is False
        assert boundaries[4]["canCheckIn"] is True
        assert OVERLOAD_QUOTE in boundaries[4]["message"]

        # 501 kg & 547 kg (absurd overweight, still allows check-in)
        for snap in (boundaries[5], boundaries[6]):
            assert snap["isOverweight"] is True
            assert snap["isAbsurdOverweight"] is True
            assert snap["canCheckIn"] is True
            assert snap["blocksCheckIn"] is False
            assert OVERLOAD_QUOTE in snap["message"]

        # Negative and NaN clamp cleanly to 0 kg
        assert boundaries[7]["totalKg"] == 0
        assert boundaries[8]["totalKg"] == 0

        # Deduplication, unknown ID filtering, passSummary (#16), and tsaSummary (#21)
        calc = page.evaluate(
            """() => window.IDGAFBaggage.calculate([
                'podcast-mic',
                'podcast-mic',
                'fragile-ego',
                'unknown-id'
            ])"""
        )
        assert calc["totalKg"] == 47
        assert calc["overweightKg"] == 24
        assert calc["isOverweight"] is True
        assert calc["canCheckIn"] is True
        assert calc["selectedIds"] == ["fragile-ego", "podcast-mic"]
        assert calc["passSummary"]["line"] == "BAGGAGE: 47 KG (+24 KG OVER 23 KG LIMIT)"
        assert calc["passSummary"]["labels"] == ["Fragile ego", "Podcast mic"]
        assert calc["tsaSummary"]["itemCount"] == 2
        assert calc["tsaSummary"]["inspectionRequired"] is True
        assert len(calc["tsaSummary"]["flaggedItems"]) == 2

        # Pure in-memory state controller (createState)
        state_trace = page.evaluate(
            """() => {
                const st = window.IDGAFBaggage.createState();
                const s0 = st.getSnapshot().totalKg;
                const s1 = st.toggle('podcast-mic').totalKg;
                const s2 = st.select('distro-superiority').totalKg;
                const s3 = st.deselect('podcast-mic').totalKg;
                const s4 = st.reset().totalKg;
                return [s0, s1, s2, s3, s4];
            }"""
        )
        assert state_trace == [0, 2, 66, 64, 0]

        assert not errors, errors
        _assert_no_external_requests(requests, "http")
        _assert_zero_storage(page)
    finally:
        page.close()


@pytest.mark.parametrize("mode", ["http", "file"])
def test_interactive_flow_http_and_file(
    browser, harness_dir: Path, http_harness_url: str, mode: str
) -> None:
    url = (
        http_harness_url
        if mode == "http"
        else (harness_dir / "harness.html").resolve().as_uri()
    )
    page, errors, requests = _open_monitored_page(browser, url)
    try:
        root = page.locator("#baggage-root [data-baggage-widget]")
        assert root.get_attribute("data-overweight") == "false"
        assert root.get_attribute("data-can-check-in") == "true"
        assert root.locator("[data-baggage-total]").inner_text() == "0 kg"
        assert root.locator("[data-baggage-delta]").inner_text() == "23 kg remaining"
        assert (
            page.locator("#pass-line").inner_text() == "BAGGAGE: 0 KG / 23 KG ALLOWANCE"
        )

        # 2 kg: Podcast mic (within 23 kg allowance)
        root.locator('input[data-baggage-item="podcast-mic"]').check()
        assert root.locator("[data-baggage-total]").inner_text() == "2 kg"
        assert root.locator("[data-baggage-delta]").inner_text() == "21 kg remaining"
        assert root.get_attribute("data-overweight") == "false"
        assert (
            page.locator("#pass-line").inner_text() == "BAGGAGE: 2 KG / 23 KG ALLOWANCE"
        )
        assert page.locator("#pass-weight").inner_text() == "2 kg / 23 kg"

        # Deselection returns to 0 kg
        root.locator('input[data-baggage-item="podcast-mic"]').uncheck()
        assert root.locator("[data-baggage-total]").inner_text() == "0 kg"
        assert root.get_attribute("data-overweight") == "false"
        assert (
            page.locator("#pass-line").inner_text() == "BAGGAGE: 0 KG / 23 KG ALLOWANCE"
        )

        # Select all 8 items -> 547 kg (> 500 kg absurd overweight)
        for item_id, _, _ in EXPECTED_ITEMS:
            root.locator(f'input[data-baggage-item="{item_id}"]').check()

        assert root.locator("[data-baggage-total]").inner_text() == "547 kg"
        assert root.locator("[data-baggage-delta]").inner_text() == "+524 kg over limit"
        assert root.get_attribute("data-overweight") == "true"
        assert root.get_attribute("data-tier") == "absurd"
        assert root.get_attribute("data-can-check-in") == "true"
        assert OVERLOAD_QUOTE in root.locator("[data-baggage-message]").inner_text()
        assert (
            page.locator("#pass-line").inner_text()
            == "BAGGAGE: 547 KG (+524 KG OVER 23 KG LIMIT)"
        )

        # Overweight MUST NEVER block check-in
        proceed_btn = page.locator("#proceed-checkin")
        assert proceed_btn.is_enabled()
        proceed_btn.click()
        assert page.evaluate("() => window.__proceedClicks") == 1

        # Partial deselection from > 500 kg
        root.locator('input[data-baggage-item="political-identity"]').uncheck()
        assert root.locator("[data-baggage-total]").inner_text() == "367 kg"
        root.locator('input[data-baggage-item="podcast-mic"]').uncheck()
        assert root.locator("[data-baggage-total]").inner_text() == "365 kg"

        # Reset clears all state and unchecks all boxes
        root.locator("[data-baggage-reset]").click()
        assert root.locator("[data-baggage-total]").inner_text() == "0 kg"
        assert root.get_attribute("data-overweight") == "false"
        assert root.locator("input[type='checkbox']:checked").count() == 0
        assert (
            page.locator("#pass-line").inner_text() == "BAGGAGE: 0 KG / 23 KG ALLOWANCE"
        )
        assert page.evaluate("() => window.__resets") == 1
        assert page.evaluate("() => window.__controller.getState().totalKg") == 0

        assert not errors, errors
        _assert_no_external_requests(requests, mode)
        if mode == "http":
            _assert_zero_storage(page)
    finally:
        page.close()


def test_exact_23kg_and_24kg_dom_boundary(browser, http_harness_url: str) -> None:
    page, errors, requests = _open_monitored_page(browser, http_harness_url)
    try:
        # Mount custom boundary items in #boundary-root to verify live DOM at 23 kg and 24 kg
        page.evaluate(
            """() => {
                window.__boundaryController = window.IDGAFBaggage.mount(
                    document.getElementById('boundary-root'),
                    {
                        heading: 'BOUNDARY CHECK SCALE',
                        items: [
                            { id: 'heavy-carryon', label: 'Passive-aggressive reply draft', weightKg: 21 },
                            { id: 'podcast-mic', label: 'Podcast mic', weightKg: 2 },
                            { id: 'extra-sigh', label: 'Dramatic sigh', weightKg: 1 },
                        ],
                    }
                );
            }"""
        )

        widget = page.locator("#boundary-root [data-baggage-widget]")
        meter = widget.locator("[data-baggage-meter]")

        # 21 + 2 = 23 kg exact allowance
        widget.locator('input[data-baggage-item="heavy-carryon"]').check()
        widget.locator('input[data-baggage-item="podcast-mic"]').check()
        assert widget.locator("[data-baggage-total]").inner_text() == "23 kg"
        assert widget.get_attribute("data-overweight") == "false"
        assert widget.get_attribute("data-can-check-in") == "true"
        assert "exact limit" in widget.locator("[data-baggage-delta]").inner_text()
        assert meter.get_attribute("aria-valuenow") == "23"
        assert meter.get_attribute("aria-valuemax") == "23"
        assert (
            OVERLOAD_QUOTE not in widget.locator("[data-baggage-message]").inner_text()
        )

        # + 1 = 24 kg (immediately crosses into overweight)
        widget.locator('input[data-baggage-item="extra-sigh"]').check()
        assert widget.locator("[data-baggage-total]").inner_text() == "24 kg"
        assert widget.get_attribute("data-overweight") == "true"
        assert widget.get_attribute("data-can-check-in") == "true"
        assert widget.locator("[data-baggage-delta]").inner_text() == "+1 kg over limit"
        assert meter.get_attribute("aria-valuenow") == "23"
        assert "24 kg of 23 kg" in (meter.get_attribute("aria-valuetext") or "")
        assert OVERLOAD_QUOTE in widget.locator("[data-baggage-message]").inner_text()

        # Deselect 1 kg -> returns cleanly to exact 23 kg
        widget.locator('input[data-baggage-item="extra-sigh"]').uncheck()
        assert widget.locator("[data-baggage-total]").inner_text() == "23 kg"
        assert widget.get_attribute("data-overweight") == "false"

        # destroy() cleanly clears the mounted DOM and state
        page.evaluate("() => window.__boundaryController.destroy()")
        assert page.locator("#boundary-root").inner_html() == ""

        assert not errors, errors
        _assert_no_external_requests(requests, "http")
        _assert_zero_storage(page)
    finally:
        page.close()


def test_keyboard_navigation_reduced_motion_and_xss_safety(
    browser, http_harness_url: str
) -> None:
    page, errors, requests = _open_monitored_page(browser, http_harness_url)
    try:
        root = page.locator("#baggage-root [data-baggage-widget]")

        # Keyboard toggle via Space on checkboxes and Enter on Reset button
        first_box = root.locator('input[data-baggage-item="fragile-ego"]')
        first_box.focus()
        page.keyboard.press("Space")
        assert root.locator("[data-baggage-total]").inner_text() == "45 kg"
        assert root.get_attribute("data-overweight") == "true"

        # Tab across remaining 7 checkboxes to reach the Reset button
        for _ in range(7):
            page.keyboard.press("Tab")
        # Now focused on the 8th checkbox (political-identity); toggle it with Space
        page.keyboard.press("Space")
        assert root.locator("[data-baggage-total]").inner_text() == "225 kg"

        # One more Tab reaches Reset scale button
        page.keyboard.press("Tab")
        focused_reset = page.evaluate(
            "() => document.activeElement && document.activeElement.hasAttribute('data-baggage-reset')"
        )
        assert focused_reset is True
        page.keyboard.press("Enter")
        assert root.locator("[data-baggage-total]").inner_text() == "0 kg"
        assert root.get_attribute("data-overweight") == "false"

        # Reduced-motion disables CSS transitions cleanly
        page.emulate_media(reduced_motion="reduce")
        transition_duration = page.evaluate(
            """() => getComputedStyle(
                document.querySelector('#baggage-root .baggage-meter-fill')
            ).transitionDuration"""
        )
        assert transition_duration == "0s"

        # XSS safety with untrusted heading and item labels (strict textContent rendering)
        page.evaluate(
            """() => {
                window.IDGAFBaggage.mount(
                    document.getElementById('boundary-root'),
                    {
                        heading: '<img src=x onerror="window.__xss=1">SCALE',
                        items: [
                            {
                                id: 'xss-item',
                                label: '<script>window.__xss=2</script><img src=x onerror="window.__xss=3">',
                                weightKg: 10,
                            },
                        ],
                    }
                );
            }"""
        )
        assert page.evaluate("() => typeof window.__xss") == "undefined"
        rendered_label = page.locator(
            '#boundary-root [data-baggage-card="xss-item"]'
        ).inner_text()
        assert "<script>" in rendered_label

        # Ensure zero payment/card inputs exist
        assert page.locator("input:not([type='checkbox'])").count() == 0

        assert not errors, errors
        _assert_no_external_requests(requests, "http")
        _assert_zero_storage(page)
    finally:
        page.close()


def test_responsive_layout_no_horizontal_overflow(
    browser, http_harness_url: str
) -> None:
    page, errors, requests = _open_monitored_page(browser, http_harness_url)
    try:
        root = page.locator("#baggage-root [data-baggage-widget]")
        viewports = [320, 390, 768, 1280]

        for state_name in ("empty", "overweight"):
            if state_name == "overweight":
                for item_id, _, _ in EXPECTED_ITEMS:
                    root.locator(f'input[data-baggage-item="{item_id}"]').check()

            for width in viewports:
                page.set_viewport_size({"width": width, "height": 900})
                metrics = page.evaluate(
                    """() => {
                        const rect = document
                            .querySelector('#baggage-root [data-baggage-widget]')
                            .getBoundingClientRect();
                        return {
                            scrollWidth: document.documentElement.scrollWidth,
                            innerWidth: window.innerWidth,
                            right: rect.right,
                            left: rect.left,
                        };
                    }"""
                )
                assert metrics["scrollWidth"] <= metrics["innerWidth"], (
                    f"Overflow at {width}px ({state_name}): {metrics}"
                )
                assert metrics["left"] >= 0, f"Clipped left at {width}px: {metrics}"
                assert metrics["right"] <= metrics["innerWidth"] + 1, (
                    f"Widget exceeds viewport at {width}px ({state_name}): {metrics}"
                )

        assert not errors, errors
        _assert_no_external_requests(requests, "http")
    finally:
        page.close()
