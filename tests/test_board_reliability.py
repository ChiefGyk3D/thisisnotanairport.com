"""Multi-browser reliability tests for the split-flap departures board.

Covers Issue #3 acceptance criteria across Chromium, Firefox, and WebKit:
- Rapid prev/next clicking (A -> B -> A and multi-step A -> B -> B/C) settling
  all 258 cells (including spaces) with zero stuck flip layers and zero errors.
- Mobile viewport display:none tiles and mid-flight viewport resize cleanup.
- Keyboard navigation (Tab, Enter, Space, Escape) and focus return to #leave.
- Readable aria-label row descriptions (including Time and Gate on mobile).
- Manual navigation and instant settling under prefers-reduced-motion: reduce.
- Pause state preservation across visibilitychange, dialog open/close, and
  prefers-reduced-motion changes.
- Page counter zero-padding for double-digit page counts (pages >= 10).
- Audio clatter cleanup on rapid clicks, mute, hidden tab, and AudioContext errors.
- Direct file:// loading with zero external network requests.
"""

from __future__ import annotations

import functools
import http.server
import os
import threading
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
INDEX_URI = (PUBLIC_DIR / "index.html").resolve().as_uri()
EXPECTED_TILE_COUNT = 258  # 6 rows * (5 + 8 + 15 + 3 + 12)
BROWSER_NAMES = ("chromium", "firefox", "webkit")


def _missing_host_deps(exc: Exception) -> bool:
    msg = str(exc)
    return (
        "Host system is missing dependencies" in msg
        or "error while loading shared libraries" in msg
    )


@pytest.fixture(scope="module")
def playwright_instance() -> Playwright:
    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="module", params=BROWSER_NAMES)
def browser_engine(
    request: pytest.FixtureRequest, playwright_instance: Playwright
) -> tuple[str, Browser]:
    name: str = request.param
    launcher = getattr(playwright_instance, name)
    try:
        launch_kwargs = {"headless": True}
        if name == "chromium":
            launch_kwargs["args"] = ["--mute-audio"]
        browser = launcher.launch(**launch_kwargs)
    except Exception as exc:
        if (
            _missing_host_deps(exc)
            and os.environ.get("PLAYWRIGHT_REQUIRE_ALL_BROWSERS") != "1"
        ):
            pytest.skip(
                f"{name} unavailable on this host due to missing system libs: {exc}"
            )
        raise
    yield name, browser
    browser.close()


def _new_tracked_page(
    browser: Browser,
    *,
    viewport: dict[str, int] | None = None,
    reduced_motion: str = "no-preference",
    init_script: str | None = None,
) -> tuple[BrowserContext, Page, list[str], list[str], list[str]]:
    context = browser.new_context(
        viewport=viewport or {"width": 1280, "height": 900},
        reduced_motion=reduced_motion,
    )
    if init_script:
        context.add_init_script(init_script)
    page = context.new_page()
    page.set_default_timeout(5000)
    page_errors: list[str] = []
    console_errors: list[str] = []
    external_requests: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )
    page.on(
        "request",
        lambda req: (
            external_requests.append(req.url)
            if req.url.startswith(("http://", "https://"))
            and not req.url.startswith(("http://127.0.0.1:", "http://localhost:"))
            else None
        ),
    )
    return context, page, page_errors, console_errors, external_requests


def _wait_for_board_settled(page: Page, timeout_ms: int = 3000) -> None:
    page.wait_for_function(
        """() => {
            const tiles = document.querySelectorAll('.tile');
            if (tiles.length !== 258) return false;
            for (const tile of tiles) {
                if (tile.childElementCount !== 1) return false;
                if (typeof tile.getAnimations === 'function'
                    && tile.getAnimations({ subtree: true }).length > 0) {
                    return false;
                }
            }
            return true;
        }""",
        timeout=timeout_ms,
    )


def _assert_board_matches_page(page: Page, expected_page: int) -> None:
    snapshot: dict[str, Any] = page.evaluate(
        """() => {
            const rows = Array.from(document.querySelectorAll('#rows .row'));
            const tileCount = document.querySelectorAll('.tile').length;
            const faceCount = document.querySelectorAll('.tile i').length;
            const activeAnims = document
                .querySelectorAll('.tile')
                .length
                ? Array.from(document.querySelectorAll('.tile')).reduce(
                    (sum, tile) => sum + (
                        typeof tile.getAnimations === 'function'
                            ? tile.getAnimations({ subtree: true }).length
                            : 0
                    ),
                    0
                )
                : 0;
            const mismatches = [];
            rows.forEach((row, r) => {
                const expectedRow = schedule[page * 6 + r];
                const fields = Array.from(row.querySelectorAll('.field'));
                fields.forEach((field, c) => {
                    const tiles = Array.from(field.querySelectorAll('.tile'));
                    tiles.forEach((tile, i) => {
                        const expectedChar = expectedRow[c][i] || ' ';
                        const children = Array.from(tile.children);
                        const actualText = children.length === 1 ? children[0].textContent : null;
                        const actualClass = children.length === 1 ? children[0].className : null;
                        if (
                            tile.dataset.letter !== expectedChar ||
                            children.length !== 1 ||
                            children[0].tagName !== 'I' ||
                            actualClass !== '' ||
                            actualText !== expectedChar
                        ) {
                            mismatches.push({
                                r,
                                c,
                                i,
                                expectedChar,
                                datasetLetter: tile.dataset.letter,
                                childCount: children.length,
                                actualText,
                                actualClass,
                            });
                        }
                    });
                });
            });
            return {
                page,
                pages,
                pageLabel: document.getElementById('page').textContent,
                tileCount,
                faceCount,
                activeAnims,
                mismatches,
            };
        }"""
    )
    assert snapshot["page"] == expected_page
    assert snapshot["tileCount"] == EXPECTED_TILE_COUNT
    assert snapshot["faceCount"] == EXPECTED_TILE_COUNT
    assert snapshot["activeAnims"] == 0
    assert snapshot["mismatches"] == []
    expected_label = f"PAGE {expected_page + 1:02d} / {snapshot['pages']:02d}"
    assert snapshot["pageLabel"] == expected_label


def _dismiss_gate_overlay(page: Page) -> None:
    """Dismiss the Gate Entry checkpoint if headless autoplay was blocked."""
    overlay = page.locator("[data-pa-gate-overlay]")
    if overlay.count() > 0 and overlay.is_visible():
        page.click('[data-pa-gate-action="enter"]')


def test_rapid_prev_next_settles_exact_258_tiles_and_spaces(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)
        page.click("#pause")
        _assert_board_matches_page(page, 0)

        # Mix rapid A -> B -> A alternation and multi-step A -> B -> C bursts
        # with 10-30ms jitter so in-flight Web Animations overlap constantly.
        actions = [
            ("#next", 12),
            ("#prev", 15),
            ("#next", 10),
            ("#prev", 22),
            ("#next", 14),
            ("#next", 18),
            ("#prev", 11),
            ("#next", 25),
            ("#next", 12),
            ("#next", 15),
            ("#prev", 10),
            ("#prev", 20),
            ("#next", 13),
            ("#prev", 17),
            ("#next", 28),
            ("#prev", 12),
            ("#next", 14),
            ("#next", 11),
            ("#next", 19),
            ("#prev", 16),
            ("#next", 12),
            ("#prev", 24),
            ("#prev", 15),
            ("#next", 10),
        ]
        expected_page = 0
        pages_count = page.evaluate("pages")
        for selector, jitter_ms in actions:
            page.click(selector)
            expected_page = (
                expected_page + (1 if selector == "#next" else -1) + pages_count
            ) % pages_count
            page.wait_for_timeout(jitter_ms)

        _wait_for_board_settled(page)
        _assert_board_matches_page(page, expected_page)

        # Explicitly verify spaces are preserved on a page with short fields and
        # double-spaced flight numbers (page 1 has 'HR  911', 'PTO 000', 'Vacation').
        for _ in range(pages_count):
            if page.evaluate("page") == 1:
                break
            page.click("#next")
            page.wait_for_timeout(15)
        assert page.evaluate("page") == 1, (
            "Failed to reach page 1 within one full cycle"
        )
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 1)

        # Rapid A -> B -> A back to page 1 from page 2 and verify spaces remain exact.
        page.click("#next")
        page.wait_for_timeout(15)
        page.click("#prev")
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 1)

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()


def test_mobile_hidden_columns_and_midflight_resize_never_leave_stuck_tiles(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser, viewport={"width": 390, "height": 900}
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)
        page.click("#pause")

        # On mobile (<= 760px), Time and Gate columns are display:none.
        # Rapidly paging must still settle all 258 tiles with zero stuck flip layers.
        for selector in ("#next", "#next", "#prev", "#next", "#prev"):
            page.click(selector)
            page.wait_for_timeout(20)
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 1)

        # Resize desktop -> mobile mid-animation and verify zero stuck flip layers.
        page.set_viewport_size({"width": 1280, "height": 900})
        page.click("#next")
        page.wait_for_timeout(25)
        page.set_viewport_size({"width": 390, "height": 900})
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 2)

        # Resize mobile -> desktop mid-animation and verify all 258 tiles settle.
        page.click("#prev")
        page.wait_for_timeout(25)
        page.set_viewport_size({"width": 1280, "height": 900})
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 1)

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()


def test_keyboard_controls_focus_return_and_row_aria_labels(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)

        # Verify Tab order reaches main interactive controls in reading order.
        page.focus("#sound")
        assert page.evaluate("document.activeElement.id") == "sound"
        seen_ids: list[str] = []
        target_order = ["prev", "pause", "next", "leave"]
        for _ in range(16):
            page.keyboard.press("Tab")
            active_id = page.evaluate("document.activeElement.id")
            if active_id in target_order and active_id not in seen_ids:
                seen_ids.append(active_id)
            if seen_ids == target_order:
                break
        assert seen_ids == target_order, (
            f"Expected controls {target_order} in Tab order, saw {seen_ids}"
        )

        # Verify keyboard activation on #pause (Enter then Space).
        page.focus("#pause")
        page.keyboard.press("Enter")
        assert page.evaluate("paused") is True
        assert page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
        page.keyboard.press("Space")
        assert page.evaluate("paused") is False
        assert page.locator("#pause").get_attribute("aria-label") == "Pause rotation"
        page.keyboard.press("Enter")
        assert page.evaluate("paused") is True

        # Verify keyboard navigation on #next and #prev (Enter and Space).
        page.focus("#next")
        page.keyboard.press("Enter")
        assert page.evaluate("page") == 1
        page.keyboard.press("Space")
        assert page.evaluate("page") == 2

        page.focus("#prev")
        page.keyboard.press("Enter")
        assert page.evaluate("page") == 1
        page.keyboard.press("Space")
        assert page.evaluate("page") == 0
        _wait_for_board_settled(page)
        _assert_board_matches_page(page, 0)

        # Verify #leave keyboard open, dialog contents, Escape close, and focus return.
        page.focus("#leave")
        page.keyboard.press("Enter")
        assert page.evaluate("document.querySelector('dialog').open") is True
        expected_row = page.evaluate("schedule[page * 6 + 2]")
        assert page.locator("#dest").inner_text() == expected_row[2]
        assert expected_row[1] in page.locator("#details").inner_text()
        assert expected_row[3] in page.locator("#details").inner_text()
        assert expected_row[0] in page.locator("#details").inner_text()

        page.keyboard.press("Escape")
        assert page.evaluate("document.querySelector('dialog').open") is False
        assert page.evaluate("document.activeElement.id") == "leave"

        # Verify Space open and #close button Enter close also return focus to #leave.
        page.focus("#leave")
        page.keyboard.press("Space")
        assert page.evaluate("document.querySelector('dialog').open") is True
        page.focus("#close")
        page.keyboard.press("Enter")
        assert page.evaluate("document.querySelector('dialog').open") is False
        assert page.evaluate("document.activeElement.id") == "leave"

        # Verify pointer-like click on #leave while another control holds focus
        # still deterministically restores focus to #leave on close.
        page.focus("#pause")
        assert page.evaluate("document.activeElement.id") == "pause"
        page.locator("#leave").dispatch_event("click")
        assert page.evaluate("document.querySelector('dialog').open") is True
        page.keyboard.press("Escape")
        assert page.evaluate("document.querySelector('dialog').open") is False
        assert page.evaluate("document.activeElement.id") == "leave"

        # Verify readable row aria-labels on both desktop and mobile viewports.
        for width in (1280, 390):
            page.set_viewport_size({"width": width, "height": 900})
            labels = page.evaluate(
                """() => Array.from(document.querySelectorAll('#rows .row')).map((row, r) => ({
                    role: row.getAttribute('role'),
                    label: row.getAttribute('aria-label'),
                    hiddenFields: Array.from(row.querySelectorAll('.field')).every(
                        f => f.getAttribute('aria-hidden') === 'true'
                    ),
                    expected: schedule[page * 6 + r],
                }))"""
            )
            assert len(labels) == 6
            for item in labels:
                assert item["role"] in ("img", "option")
                assert item["hiddenFields"] is True
                time_val, flight_val, dest_val, gate_val, status_val = item["expected"]
                label = item["label"]
                assert f"Time {time_val}" in label
                assert f"Flight {flight_val}" in label
                assert f"Destination {dest_val}" in label
                assert f"Gate {gate_val}" in label
                assert f"Status {status_val}" in label

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()


def test_reduced_motion_manual_navigation_settles_immediately(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser, reduced_motion="reduce"
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)
        assert page.evaluate("paused") is True
        assert page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
        _assert_board_matches_page(page, 0)

        # Manual navigation under reduced motion must settle immediately (no wait).
        page.click("#next")
        _assert_board_matches_page(page, 1)
        page.click("#next")
        _assert_board_matches_page(page, 2)
        page.click("#prev")
        _assert_board_matches_page(page, 1)

        # Also verify switching to reduced motion mid-flight settles active flips
        # on the media-change frame (well before the ~1.15s full animation ends).
        page.emulate_media(reduced_motion="no-preference")
        page.click("#next")
        page.wait_for_timeout(15)
        page.emulate_media(reduced_motion="reduce")
        _wait_for_board_settled(page, timeout_ms=250)
        _assert_board_matches_page(page, 2)
        page.click("#prev")
        _assert_board_matches_page(page, 1)

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()


def test_paused_board_never_restarts_on_visibility_dialog_or_motion_changes(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    timer_spy_script = """
        (() => {
            const origSetTimeout = window.setTimeout.bind(window);
            const origClearTimeout = window.clearTimeout.bind(window);
            const rotationTimers = new Set();
            window.__rotationTimers = rotationTimers;
            window.setTimeout = (fn, delay, ...args) => {
                const id = origSetTimeout(() => {
                    rotationTimers.delete(id);
                    if (typeof fn === 'function') fn(...args);
                }, delay);
                if (Number(delay) >= 10000 && Number(delay) <= 25000) {
                    rotationTimers.add(id);
                }
                return id;
            };
            window.clearTimeout = (id) => {
                rotationTimers.delete(id);
                return origClearTimeout(id);
            };
        })();
    """
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser, init_script=timer_spy_script
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)

        # Initially unpaused: rotation timer is armed.
        assert page.evaluate("paused") is False
        assert page.evaluate("window.__rotationTimers.size") == 1

        # Opening dialog pauses rotation while open, closing resumes when unpaused.
        page.click("#leave")
        assert page.evaluate("window.__rotationTimers.size") == 0
        page.keyboard.press("Escape")
        assert page.evaluate("window.__rotationTimers.size") == 1

        # Reduced motion auto-pauses a rotating board, and switching back to
        # no-preference resumes rotation when the user has not manually paused.
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("matchMedia('(prefers-reduced-motion: reduce)').matches")
        page.wait_for_function("paused === true", timeout=2000)
        assert page.evaluate("paused") is True
        assert page.evaluate("userPaused") is False
        assert page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
        assert page.evaluate("window.__rotationTimers.size") == 0

        page.emulate_media(reduced_motion="no-preference")
        page.wait_for_function(
            "!matchMedia('(prefers-reduced-motion: reduce)').matches"
        )
        page.wait_for_function("paused === false", timeout=2000)
        assert page.evaluate("paused") is False
        assert page.evaluate("userPaused") is False
        assert page.locator("#pause").get_attribute("aria-label") == "Pause rotation"
        assert page.evaluate("window.__rotationTimers.size") == 1

        # Manually pause the board.
        page.click("#pause")
        assert page.evaluate("paused") is True
        assert page.evaluate("userPaused") is True
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Simulate visibilitychange (hidden -> visible): must remain paused!
        page.evaluate(
            """() => {
                let hiddenState = true;
                Object.defineProperty(document, 'hidden', {
                    configurable: true,
                    get: () => hiddenState,
                });
                document.dispatchEvent(new Event('visibilitychange'));
                hiddenState = false;
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert page.evaluate("paused") is True
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Open and close boarding pass dialog: must remain paused!
        page.click("#leave")
        assert page.evaluate("document.querySelector('dialog').open") is True
        assert page.evaluate("window.__rotationTimers.size") == 0
        page.click("#close")
        assert page.evaluate("document.querySelector('dialog').open") is False
        assert page.evaluate("paused") is True
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Open dialog and close via Escape: must remain paused!
        page.click("#leave")
        page.keyboard.press("Escape")
        assert page.evaluate("paused") is True
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Toggle prefers-reduced-motion reduce -> no-preference: must remain paused!
        page.emulate_media(reduced_motion="reduce")
        page.wait_for_function("matchMedia('(prefers-reduced-motion: reduce)').matches")
        page.wait_for_timeout(50)
        page.emulate_media(reduced_motion="no-preference")
        page.wait_for_function(
            "!matchMedia('(prefers-reduced-motion: reduce)').matches"
        )
        page.wait_for_timeout(50)
        assert page.evaluate("paused") is True
        assert page.evaluate("userPaused") is True
        assert page.locator("#pause").get_attribute("aria-label") == "Resume rotation"
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Manual navigation while paused must also keep board paused.
        page.click("#next")
        page.click("#prev")
        assert page.evaluate("paused") is True
        assert page.evaluate("userPaused") is True
        assert page.evaluate("window.__rotationTimers.size") == 0

        # Explicitly resuming via #pause re-arms the rotation timer.
        page.click("#pause")
        assert page.evaluate("paused") is False
        assert page.evaluate("userPaused") is False
        assert page.evaluate("window.__rotationTimers.size") == 1

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()


def test_audio_clatter_cleanup_and_error_resilience(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    timer_spy_script = """
        (() => {
            const origSetTimeout = window.setTimeout.bind(window);
            const origClearTimeout = window.clearTimeout.bind(window);
            const shortTimers = new Set();
            window.__shortTimers = shortTimers;
            window.setTimeout = (fn, delay, ...args) => {
                const id = origSetTimeout(() => {
                    shortTimers.delete(id);
                    if (typeof fn === 'function') fn(...args);
                }, delay);
                if (Number(delay) < 5000) {
                    shortTimers.add(id);
                }
                return id;
            };
            window.clearTimeout = (id) => {
                shortTimers.delete(id);
                return origClearTimeout(id);
            };
        })();
    """
    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser, init_script=timer_spy_script
    )
    try:
        page.goto(INDEX_URI)
        _dismiss_gate_overlay(page)
        page.click("#pause")

        # #sound toggles PA announcements; board has zero synthetic flap clatter timers.
        assert page.locator("#sound").get_attribute("aria-pressed") == "true"
        assert page.evaluate("typeof audio === 'undefined'") is True
        page.click("#sound")
        assert page.locator("#sound").get_attribute("aria-pressed") == "false"
        assert page.evaluate("window.__shortTimers.size") == 0

        # Rapid page flips never schedule any synthetic flap clatter timers.
        for i in range(10):
            page.click("#next" if i % 2 == 0 else "#prev")
            page.wait_for_timeout(15)
        assert page.evaluate("window.__shortTimers.size") == 0

        # Re-enabling PA and hiding the tab leaves zero short timers pending.
        page.click("#sound")
        assert page.locator("#sound").get_attribute("aria-pressed") == "true"
        page.evaluate(
            """() => {
                Object.defineProperty(document, 'hidden', {
                    configurable: true,
                    get: () => true,
                });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert page.evaluate("window.__shortTimers.size") == 0

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()

    # Also verify broken/unavailable AudioContext never raises uncaught page errors.
    broken_audio_script = """
        window.AudioContext = function() { throw new Error('Audio disabled'); };
        window.webkitAudioContext = window.AudioContext;
    """
    context2, page2, page_errors2, console_errors2, _ = _new_tracked_page(
        browser, init_script=broken_audio_script
    )
    try:
        page2.goto(INDEX_URI)
        _dismiss_gate_overlay(page2)
        page2.click("#pause")
        page2.click("#sound")
        page2.click("#next")
        page2.click("#sound")
        _wait_for_board_settled(page2)
        assert not page_errors2, f"Page errors with broken AudioContext: {page_errors2}"
        assert not console_errors2, f"Console errors: {console_errors2}"
    finally:
        context2.close()


def test_page_counter_formats_double_digit_pages_cleanly(
    browser_engine: tuple[str, Browser],
) -> None:
    _, browser = browser_engine
    flights_js_src = (PUBLIC_DIR / "flights.js").read_text(encoding="utf-8")
    # Append 4 copies of the first 6 flights (24 rows) so total = 72 flights = 12 pages.
    extra_flights_script = (
        flights_js_src
        + "\nfor (let i = 0; i < 4; i++) flights.push(...flights.slice(0, 6));\n"
    )

    class TwelvePageHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/flights.js":
                payload = extra_flights_script.encode("utf-8")
                self.send_response(200)
                self.send_header(
                    "Content-Type", "application/javascript; charset=utf-8"
                )
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            super().do_GET()

    handler_cls = functools.partial(TwelvePageHandler, directory=str(PUBLIC_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    context, page, page_errors, console_errors, external_requests = _new_tracked_page(
        browser, reduced_motion="reduce"
    )
    try:
        page.goto(f"http://127.0.0.1:{port}/index.html?seasonal=off")
        _dismiss_gate_overlay(page)
        assert page.evaluate("pages") == 12
        assert page.locator("#page").inner_text() == "PAGE 01 / 12"

        for expected_idx in range(1, 12):
            page.click("#next")
            expected_label = f"PAGE {expected_idx + 1:02d} / 12"
            assert page.locator("#page").inner_text() == expected_label

        # Wrapping from page 12 back to page 01.
        page.click("#next")
        assert page.locator("#page").inner_text() == "PAGE 01 / 12"
        # Stepping backward from page 01 to page 12.
        page.click("#prev")
        assert page.locator("#page").inner_text() == "PAGE 12 / 12"

        assert not page_errors, f"Page errors: {page_errors}"
        assert not console_errors, f"Console errors: {console_errors}"
        assert not external_requests, (
            f"Unexpected external requests: {external_requests}"
        )
    finally:
        context.close()
        server.shutdown()
        server.server_close()
