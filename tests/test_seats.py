"""Playwright and static verification tests for the Economy Minus seat map (#15)."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
SEATS_JS = PUBLIC_DIR / "seats.js"
SEATS_CSS = PUBLIC_DIR / "seats.css"
STYLE_CSS = PUBLIC_DIR / "style.css"

REQUIRED_SEATS = ("1A", "6B", "13C", "22A", "33E", "42E", "42F", "69B", "404")
VIEWPORT_WIDTHS = (320, 390, 768, 1280)


class QuietHandler(SimpleHTTPRequestHandler):
    """HTTP handler that suppresses access log noise during tests."""

    def log_message(self, format: str, *args: object) -> None:
        return


def build_harness_html(css_prefix: str) -> str:
    """Create a standalone HTML harness mounting IDGAFSeats alongside style.css."""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Seat Map Test Harness</title>
  <link rel="stylesheet" href="{css_prefix}style.css">
  <link rel="stylesheet" href="{css_prefix}seats.css">
</head>
<body>
  <main>
    <div id="seat-mount"></div>
    <aside id="pass-preview" aria-label="Mock boarding pass">
      <div id="pass-seat">UNASSIGNED</div>
      <div id="pass-line">SEAT UNASSIGNED</div>
      <div id="assign-count">0</div>
      <div id="skip-count">0</div>
    </aside>
  </main>
  <script src="{css_prefix}seats.js"></script>
  <script>
    (function () {{
      var assignCalls = 0;
      var skipCalls = 0;
      var passSeat = document.getElementById('pass-seat');
      var passLine = document.getElementById('pass-line');
      var assignCount = document.getElementById('assign-count');
      var skipCount = document.getElementById('skip-count');

      window.__seatEvents = [];
      window.__seatsController = window.IDGAFSeats.mount(
        document.getElementById('seat-mount'),
        {{
          onAssign: function (passData, state) {{
            assignCalls += 1;
            passSeat.textContent = passData.seat || 'UNASSIGNED';
            passLine.textContent = passData.passLine;
            assignCount.textContent = String(assignCalls);
            window.__seatEvents.push({{ type: 'assign', pass: passData, state: state }});
          }},
          onSkip: function (passData, state) {{
            skipCalls += 1;
            skipCount.textContent = String(skipCalls);
            window.__seatEvents.push({{ type: 'skip', pass: passData, state: state }});
          }},
          onChange: function (state, passData) {{
            passSeat.textContent = passData.seat || 'UNASSIGNED';
            passLine.textContent = passData.passLine;
            window.__seatEvents.push({{ type: 'change', pass: passData, state: state }});
          }}
        }}
      );
    }})();
  </script>
</body>
</html>
"""


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Launch a single headless Chromium instance for this test module."""
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True)
        yield launched
        launched.close()


@pytest.fixture()
def harness_site(tmp_path: Path) -> Iterator[dict[str, str]]:
    """Copy required static files into tmp_path and expose both HTTP and file:// URLs."""
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    for asset_name in (
        "seats.js",
        "seats.css",
        "style.css",
        "BarlowCondensed_700Bold.ttf",
    ):
        src = PUBLIC_DIR / asset_name
        if src.exists():
            shutil.copy2(src, site_dir / asset_name)

    harness_file = site_dir / "harness.html"
    harness_file.write_text(build_harness_html("./"), encoding="utf-8")

    handler = partial(QuietHandler, directory=str(site_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield {
            "http_url": f"http://127.0.0.1:{port}/harness.html",
            "file_url": harness_file.resolve().as_uri(),
        }
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def open_harness(browser: Browser, url: str) -> tuple[Page, list[str], list[str]]:
    """Open a harness URL with error and network request listeners attached."""
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.set_default_timeout(5000)
    page_errors: list[str] = []
    requests: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("request", lambda req: requests.append(req.url))
    page.goto(url, wait_until="load")
    return page, page_errors, requests


def test_static_hygiene_and_safety() -> None:
    """Ensure zero em/en dashes, zero unsafe DOM sinks, and zero storage/network calls."""
    js_text = SEATS_JS.read_text(encoding="utf-8")
    css_text = SEATS_CSS.read_text(encoding="utf-8")

    for path_label, content in (("seats.js", js_text), ("seats.css", css_text)):
        assert "\u2014" not in content, f"Em dash found in {path_label}"
        assert "\u2013" not in content, f"En dash found in {path_label}"

    forbidden_js_tokens = (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "fetch(",
        "XMLHttpRequest",
    )
    for token in forbidden_js_tokens:
        assert token not in js_text, (
            f"Forbidden token {token!r} found in public/seats.js"
        )


def test_required_seats_and_pure_state_logic(
    browser: Browser, harness_site: dict[str, str]
) -> None:
    """Verify all required seats exist and pure state transitions never mutate inputs."""
    page, page_errors, requests = open_harness(browser, harness_site["http_url"])
    try:
        seat_ids = page.evaluate("window.IDGAFSeats.SEATS.map(s => s.id)")
        for seat_id in REQUIRED_SEATS:
            assert seat_id in seat_ids
            assert page.locator(f'button[data-seat-id="{seat_id}"]').count() == 1

        cabin_text = page.locator(".seats-root").inner_text().lower()
        for expected_phrase in (
            "early followers",
            "crypto evangelists",
            "arch guy",
            "without a window",
            "linkedin influencers",
            "beside the toilet",
            "69b (nice)",
            "seat not found",
            "aft lavatory",
        ):
            assert expected_phrase in cabin_text

        pure_check = page.evaluate(
            """() => {
              const api = window.IDGAFSeats;
              const s0 = api.createState();
              const s1 = api.selectSeat(s0, '1A');
              const s2 = api.selectSeat(s1, '13C');
              const s3 = api.resetState();
              return {
                s0Assigned: s0.assignedSeat,
                s0RejectedLen: s0.rejectedSeats.length,
                s1Assigned: s1.assignedSeat,
                s1Rejections: s1.rejectionCount,
                s1Capped: s1.gagCapped,
                s2Assigned: s2.assignedSeat,
                s2Rejections: s2.rejectionCount,
                s3Assigned: s3.assignedSeat,
                s3RejectedLen: s3.rejectedSeats.length,
              };
            }"""
        )
        assert pure_check["s0Assigned"] is None
        assert pure_check["s0RejectedLen"] == 0
        assert pure_check["s1Assigned"] == "42E"
        assert pure_check["s1Rejections"] == 1
        assert pure_check["s1Capped"] is True
        assert pure_check["s2Assigned"] == "42E"
        assert pure_check["s2Rejections"] == 1
        assert pure_check["s3Assigned"] is None
        assert pure_check["s3RejectedLen"] == 0
        assert not page_errors
        assert all(req.startswith("http://127.0.0.1:") for req in requests)
    finally:
        page.close()


def test_first_rejection_gag_cap_and_pass_persistence(
    browser: Browser, harness_site: dict[str, str]
) -> None:
    """First preferred seat becomes unavailable, assigns 42E, caps gag, and persists to pass."""
    page, page_errors, _ = open_harness(browser, harness_site["http_url"])
    try:
        seat_1a = page.locator('button[data-seat-id="1A"]')
        seat_42e = page.locator('button[data-seat-id="42E"]')
        status = page.locator('.seats-status[role="status"]')

        assert seat_1a.get_attribute("data-status") == "available"
        assert not page.locator('[data-seats-action="proceed"]').is_visible()
        seat_1a.click()

        assert seat_1a.get_attribute("data-status") == "unavailable"
        assert seat_1a.get_attribute("aria-disabled") == "true"
        assert seat_42e.get_attribute("data-status") == "assigned"
        assert seat_42e.get_attribute("aria-pressed") == "true"
        assert "1A" in status.inner_text()
        assert "42E" in status.inner_text()

        # Pass immediately persists 42E
        assert page.locator("#pass-seat").inner_text() == "42E"
        assert "SEAT 42E" in page.locator("#pass-line").inner_text()
        assert "AFT LAVATORY" in page.locator("#pass-line").inner_text()
        assert page.locator('[data-seats-action="proceed"]').is_visible()

        # Clicking another preferred seat after first rejection must NOT trap the user
        page.locator('button[data-seat-id="13C"]').click()
        page.locator('button[data-seat-id="22A"]').click()
        state = page.evaluate("window.__seatsController.getState()")
        assert state["rejectionCount"] == 1
        assert state["gagCapped"] is True
        assert state["assignedSeat"] == "42E"
        assert page.locator("#pass-seat").inner_text() == "42E"
        assert page.locator('[data-seats-action="proceed"]').is_visible()
        assert not page_errors
    finally:
        page.close()


def test_69b_acknowledgment_before_reassignment_and_post_cap(
    browser: Browser, harness_site: dict[str, str]
) -> None:
    """69B gets a deadpan airline acknowledgment before reassigning to 42E."""
    page, page_errors, _ = open_harness(browser, harness_site["http_url"])
    try:
        status = page.locator('.seats-status[role="status"]')
        seat_69b = page.locator('button[data-seat-id="69B"]')

        seat_69b.click()
        status_text = status.inner_text()
        assert "69B" in status_text
        assert "Nice." in status_text
        assert "42E" in status_text
        assert status_text.index("Nice.") < status_text.index("42E")
        assert seat_69b.get_attribute("data-status") == "unavailable"

        state = page.evaluate("window.__seatsController.getState()")
        assert state["acknowledged69B"] is True
        assert state["assignedSeat"] == "42E"
        assert state["rejectionCount"] == 1
        assert page.locator("#pass-seat").inner_text() == "42E"

        # Reset, trigger 1A rejection first, then click 69B: still acknowledges Nice without trapping
        page.locator('[data-seats-action="reset"]').click()
        page.locator('button[data-seat-id="1A"]').click()
        seat_69b.click()
        post_cap_text = status.inner_text()
        assert "69B" in post_cap_text
        assert "Nice." in post_cap_text
        assert "42E" in post_cap_text
        post_state = page.evaluate("window.__seatsController.getState()")
        assert post_state["acknowledged69B"] is True
        assert post_state["assignedSeat"] == "42E"
        assert post_state["rejectionCount"] == 1
        assert not page_errors
    finally:
        page.close()


def test_404_skip_direct_42e_and_reset(
    browser: Browser, harness_site: dict[str, str]
) -> None:
    """Verify 404 error seat, skip button, direct 42E selection, and full state reset."""
    page, page_errors, _ = open_harness(browser, harness_site["http_url"])
    try:
        status = page.locator('.seats-status[role="status"]')

        # 404 seat
        page.locator('button[data-seat-id="404"]').click()
        assert "404" in status.inner_text()
        assert "Not Found" in status.inner_text()
        assert page.locator("#pass-seat").inner_text() == "42E"

        # Reset clears everything cleanly
        page.locator('[data-seats-action="reset"]').click()
        reset_state = page.evaluate("window.__seatsController.getState()")
        assert reset_state["assignedSeat"] is None
        assert reset_state["rejectedSeats"] == []
        assert reset_state["rejectionCount"] == 0
        assert reset_state["gagCapped"] is False
        assert reset_state["acknowledged69B"] is False
        assert reset_state["skipped"] is False
        assert page.locator("#pass-seat").inner_text() == "UNASSIGNED"
        assert not page.locator('[data-seats-action="proceed"]').is_visible()

        # Skip button assigns 42E deterministically
        page.locator('[data-seats-action="skip"]').click()
        skip_state = page.evaluate("window.__seatsController.getState()")
        assert skip_state["assignedSeat"] == "42E"
        assert skip_state["skipped"] is True
        assert page.locator("#pass-seat").inner_text() == "42E"
        assert int(page.locator("#skip-count").inner_text()) == 1

        # Reset then select 42E directly
        page.locator('[data-seats-action="reset"]').click()
        page.locator('button[data-seat-id="42E"]').click()
        direct_state = page.evaluate("window.__seatsController.getState()")
        assert direct_state["assignedSeat"] == "42E"
        assert direct_state["rejectionCount"] == 0
        assert direct_state["reassigned"] is False
        assert page.locator("#pass-seat").inner_text() == "42E"
        assert not page_errors
    finally:
        page.close()


def test_keyboard_navigation_list_view_aria_and_reduced_motion(
    browser: Browser, harness_site: dict[str, str]
) -> None:
    """Verify arrow-key navigation, Enter selection, screen reader list view, and reduced motion."""
    page, page_errors, _ = open_harness(browser, harness_site["http_url"])
    try:
        # Switch to accessible list view
        list_tab = page.locator('button.seats-tab[data-view="list"]')
        list_tab.click()
        assert list_tab.get_attribute("aria-pressed") == "true"
        assert page.locator("ul.seats-dir-list > li").count() == len(REQUIRED_SEATS)

        # Keyboard arrow navigation + Enter selection
        seat_1a = page.locator('button[data-seat-id="1A"]')
        seat_1a.focus()
        page.keyboard.press("ArrowDown")
        assert page.evaluate("document.activeElement.dataset.seatId") == "6B"

        page.keyboard.press("End")
        assert page.evaluate("document.activeElement.dataset.seatId") == "404"

        page.keyboard.press("Home")
        assert page.evaluate("document.activeElement.dataset.seatId") == "1A"

        page.keyboard.press("Enter")
        assert page.locator("#pass-seat").inner_text() == "42E"
        aria_live = page.locator('.seats-status[role="status"]')
        assert aria_live.get_attribute("aria-live") == "polite"
        assert "42E" in aria_live.inner_text()
        assert "UNAVAILABLE" in (seat_1a.get_attribute("aria-label") or "")

        # Emulate prefers-reduced-motion: reduce
        page.emulate_media(reduced_motion="reduce")
        page.locator('[data-seats-action="reset"]').click()
        assert (
            page.locator(".seats-root").get_attribute("data-reduced-motion") == "true"
        )
        page.locator('button[data-seat-id="69B"]').click()
        assert page.locator("#pass-seat").inner_text() == "42E"
        assert not page_errors
    finally:
        page.close()


@pytest.mark.parametrize("url_key", ("http_url", "file_url"))
def test_responsive_no_overflow_touch_targets_and_zero_storage(
    browser: Browser, harness_site: dict[str, str], url_key: str
) -> None:
    """Verify HTTP and file:// operation, zero overflow at 320/390/768/1280px, and zero storage."""
    page, page_errors, requests = open_harness(browser, harness_site[url_key])
    try:
        for view_name in ("map", "list"):
            page.locator(f'button.seats-tab[data-view="{view_name}"]').click()
            for width in VIEWPORT_WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                overflow = page.evaluate(
                    """() => ({
                      docOverflow: document.documentElement.scrollWidth > window.innerWidth,
                      docScrollWidth: document.documentElement.scrollWidth,
                      innerWidth: window.innerWidth,
                      rootOverflow: (() => {
                        const r = document.querySelector('.seats-root').getBoundingClientRect();
                        return r.right > window.innerWidth + 1;
                      })()
                    })"""
                )
                assert not overflow["docOverflow"], (
                    f"Horizontal overflow in {view_name} view at {width}px ({url_key}): {overflow}"
                )
                assert not overflow["rootOverflow"], (
                    f"Root panel clipped in {view_name} view at {width}px ({url_key}): {overflow}"
                )

        # Verify touch target heights (>= 44px) at mobile width (390px)
        page.set_viewport_size({"width": 390, "height": 900})
        page.locator('button.seats-tab[data-view="map"]').click()
        min_height = page.evaluate(
            """() => {
              const btns = Array.from(document.querySelectorAll('.seats-root button:not([hidden])'));
              return Math.min(...btns.map(b => b.getBoundingClientRect().height));
            }"""
        )
        assert min_height >= 44, f"Touch target below 44px: {min_height}px"

        # Trigger full flow and verify zero storage and zero external requests
        page.locator('button[data-seat-id="69B"]').click()
        assert page.locator("#pass-seat").inner_text() == "42E"
        storage = page.evaluate(
            """() => ({
              local: window.localStorage.length,
              session: window.sessionStorage.length,
              cookie: document.cookie
            })"""
        )
        assert storage == {"local": 0, "session": 0, "cookie": ""}

        if url_key == "http_url":
            assert all(req.startswith("http://127.0.0.1:") for req in requests), (
                requests
            )
        else:
            assert all(req.startswith("file://") for req in requests), requests

        assert not page_errors
    finally:
        page.close()
