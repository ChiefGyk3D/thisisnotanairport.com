"""End-to-end Playwright integration tests across all 27 wired terminal modules."""

from __future__ import annotations

import functools
import http.server
import threading
import urllib.parse
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
HEADERS_PATH = PUBLIC_DIR / "_headers"
INDEX_URI = (PUBLIC_DIR / "index.html").resolve().as_uri()


def _load_headers() -> list[tuple[str, str]]:
    headers: list[tuple[str, str]] = []
    for raw_line in HEADERS_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("/*", "#")):
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            headers.append((key.strip(), val.strip()))
    return headers


class _CspStaticHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(
        self,
        *args: Any,
        directory: str,
        extra_headers: list[tuple[str, str]],
        **kwargs: Any,
    ) -> None:
        self._extra_headers = extra_headers
        super().__init__(*args, directory=directory, **kwargs)

    def end_headers(self) -> None:
        for key, val in self._extra_headers:
            self.send_header(key, val)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


@contextmanager
def _serve_public_with_csp() -> Iterator[str]:
    handler = functools.partial(
        _CspStaticHandler,
        directory=str(PUBLIC_DIR),
        extra_headers=_load_headers(),
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _dismiss_gate_overlay(page: Any) -> None:
    """Dismiss the Gate Entry checkpoint if headless Chromium blocked autoplay."""
    overlay = page.locator("[data-pa-gate-overlay]")
    if overlay.count() > 0 and overlay.is_visible():
        page.click('[data-pa-gate-action="enter"]')


def test_homepage_static_og_and_twitter_meta_tags() -> None:
    html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
    assert (
        'property="og:image" content="https://thisisnotanairport.com/og/default.png"'
        in html
    )
    assert 'property="og:image:width" content="1200"' in html
    assert 'property="og:image:height" content="630"' in html
    assert 'name="twitter:card" content="summary_large_image"' in html
    assert (
        'name="twitter:image" content="https://thisisnotanairport.com/og/default.png"'
        in html
    )
    assert "\u2014" not in html
    assert "\u2013" not in html


@pytest.mark.parametrize("mode", ["http", "file"])
def test_full_terminal_lazy_loading_tabs_selection_pa_checkin_and_eggs(
    mode: str,
) -> None:
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()
            page_errors: list[str] = []
            console_errors: list[str] = []
            external_requests: list[str] = []
            requested_paths: list[str] = []

            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on(
                "console",
                lambda msg: (
                    console_errors.append(msg.text) if msg.type == "error" else None
                ),
            )

            base_parsed = urllib.parse.urlparse(base_url)

            def _on_request(req: Any) -> None:
                url = str(req.url)
                parsed = urllib.parse.urlparse(url)
                if parsed.scheme in ("http", "https"):
                    if (parsed.scheme, parsed.netloc) != (
                        base_parsed.scheme,
                        base_parsed.netloc,
                    ):
                        external_requests.append(url)
                    else:
                        requested_paths.append(parsed.path)

            page.on("request", _on_request)

            target_url = (
                f"{base_url}/index.html?seasonal=off"
                if mode == "http"
                else f"{INDEX_URI}?seasonal=off"
            )
            page.goto(target_url, wait_until="load")

            # 1. Instant first screen intact: PA armed/on, 258 tiles, zero lazy modules loaded,
            # and Terminal Wayfinding sits above the board.
            assert page.locator("#sound").get_attribute("aria-pressed") == "true"
            assert page.evaluate("() => typeof audio === 'undefined'") is True
            nav_box = page.locator("#nav-root").bounding_box()
            board_box = page.locator("#board-shell").bounding_box()
            assert nav_box is not None and board_box is not None
            assert nav_box["y"] < board_box["y"], (
                f"Expected #nav-root above #board-shell, got {nav_box['y']} >= {board_box['y']}"
            )
            nav_sections = page.eval_on_selector_all(
                "#nav-root [data-nav-section]",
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
            assert page.locator("#rows .row").count() == 6
            assert page.locator("dialog").count() == 1
            for lazy_global in (
                "IDGAFPass",
                "IDGAFExport",
                "IDGAFTSA",
                "IDGAFLostFound",
                "IDGAFComplaints",
                "IDGAFSponsors",
                "IDGAFRewards",
                "IDGAFCheckin",
                "IDGAFBaggage",
                "IDGAFSeats",
            ):
                assert page.evaluate(f"typeof window.{lazy_global}") == "undefined", (
                    f"{lazy_global} must stay lazy-loaded on initial page load"
                )
            if mode == "http":
                for lazy_asset in (
                    "/pass.js",
                    "/export.js",
                    "/tsa.js",
                    "/lostfound.js",
                    "/complaints.js",
                    "/sponsors.js",
                    "/rewards.js",
                    "/checkin.js",
                    "/baggage.js",
                    "/seats.js",
                ):
                    assert lazy_asset not in requested_paths, (
                        f"Lazy asset {lazy_asset} loaded upfront!"
                    )

            # 2. Departures <-> Arrivals tab switch + Arrival-cannot-issue-pass guard.
            _dismiss_gate_overlay(page)
            page.click("#pause")
            page.click("#tab-arrivals")
            assert page.locator("#board-section .bar h2").text_content() == "ARRIVALS"
            assert page.locator("#col-place").text_content() == "Origin"
            page.click("#leave")
            assert page.locator("dialog").evaluate("el => el.open") is False
            assert page.locator("#arrivals-notice").is_visible()
            page.click("#arrivals-switch-btn")
            assert page.locator("#board-section .bar h2").text_content() == "DEPARTURES"
            assert page.locator("#col-place").text_content() == "Destination"

            # 3. Row selection (#7) updates 1-click pass + inline QR SVG (#16).
            # Reopening the same flight's quick pass must deduplicate reward counts.
            page.locator("#rows .row").nth(1).click()
            page.click("#leave")
            assert page.locator("dialog").evaluate("el => el.open") is True
            assert page.locator("#dest").inner_text() == "NOBODY ASKED"
            assert page.locator("#pass-qr-inline svg").count() == 1
            page.keyboard.press("Escape")
            page.click("#leave")
            assert page.locator("dialog").evaluate("el => el.open") is True

            page.click("#open-pass-studio")
            page.wait_for_function("() => typeof window.IDGAFPass === 'object'")
            page.wait_for_function("() => typeof window.IDGAFExport === 'object'")
            assert page.locator("#pass-studio").is_visible()
            assert (
                page.evaluate(
                    "() => !document.querySelector('main').contains(document.getElementById('pass-studio'))"
                )
                is True
            )
            assert page.locator("#studio-pass-slot .pass-qr-svg").count() == 1
            assert page.locator("#studio-export-slot button").count() >= 3

            # Verify R1-5 / r5064467332: <main> is inert while #pass-studio is NOT inert
            # and remains interactively clickable without force=True.
            assert page.evaluate("() => document.querySelector('main').inert") is True
            assert (
                page.evaluate("() => document.getElementById('pass-studio').inert")
                is False
            )
            page.locator('#studio-export-slot [data-export-action="copy-link"]').click()
            page.keyboard.press("Shift+Tab")
            assert (
                page.evaluate(
                    "() => document.getElementById('pass-studio').contains(document.activeElement)"
                )
                is True
            )

            # Verify #studio-tab-checkin renders live interactive check-in, baggage, and seats
            # and concurrent double-clicks deduplicate lazy <script> loads (R1-3).
            page.locator("#studio-tab-checkin").dblclick()
            page.wait_for_function("() => typeof window.IDGAFBaggage === 'object'")
            page.wait_for_function("() => typeof window.IDGAFSeats === 'object'")
            assert (
                page.evaluate(
                    "() => document.querySelectorAll('script[src=\"baggage.js\"]').length"
                )
                == 1
            )
            assert (
                page.evaluate(
                    "() => document.querySelectorAll('script[src=\"seats.js\"]').length"
                )
                == 1
            )
            assert page.locator("#studio-alias-input").is_visible()
            assert page.locator("#studio-reason-select").is_visible()
            assert (
                page.locator("#studio-baggage-slot input[type='checkbox']").count() >= 1
            )
            assert page.locator("#studio-seats-slot button").count() >= 1
            page.fill("#studio-alias-input", "Dramatic Unfollower")
            page.select_option("#studio-reason-select", "linux_distro")
            page.click("#studio-issue-pass")
            assert page.locator("#studio-panel-pass").is_visible()
            assert (
                "Dramatic Unfollower" in page.locator("#studio-pass-slot").inner_text()
            )

            page.click("#pass-studio-close")
            assert not page.locator("#pass-studio").is_visible()
            assert page.evaluate("() => document.querySelector('main').inert") is False

            # Distinct second flight increments quick-pass rewards cleanly (r5064467317).
            page.locator("#rows .row").nth(0).click()
            page.click("#leave")
            assert page.locator("dialog").evaluate("el => el.open") is True
            assert page.locator("#dest").inner_text() == "SOMEWHERE ELSE"
            page.keyboard.press("Escape")

            # 4. Optional Check-in (#13 + #14 + #15) lazy-loads cleanly on demand.
            page.click("#customize-checkin")
            page.wait_for_function("() => typeof window.IDGAFCheckin === 'object'")
            assert page.evaluate("() => typeof window.IDGAFBaggage") == "object"
            assert page.evaluate("() => typeof window.IDGAFSeats") == "object"
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => document.querySelectorAll('dialog').length === 1"
            )

            # 5. Overhead wayfinding signage (#20 + #35) stays at exact top position and
            # strictly lazy-loads #21-#25.
            dep_nav_y = page.evaluate(
                "() => document.getElementById('nav-root').getBoundingClientRect().top + window.scrollY"
            )
            for section_id, global_name in (
                ("tsa", "IDGAFTSA"),
                ("lostfound", "IDGAFLostFound"),
                ("complaints", "IDGAFComplaints"),
                ("sponsors", "IDGAFSponsors"),
                ("rewards", "IDGAFRewards"),
            ):
                page.click(f'#nav-root [data-nav-section="{section_id}"]')
                page.wait_for_function(
                    "(name) => typeof window[name] === 'object'", arg=global_name
                )
                assert page.locator("#nav-stage").is_visible()
                wing_nav_y = page.evaluate(
                    "() => document.getElementById('nav-root').getBoundingClientRect().top + window.scrollY"
                )
                assert abs(wing_nav_y - dep_nav_y) <= 2, (
                    f"Nav bar shifted vertically on {section_id}: {dep_nav_y} -> {wing_nav_y}"
                )
                if section_id == "sponsors":
                    assert page.locator(".poster-module").is_visible()
                    assert page.locator(".poster-img").count() == 15
                    assert (
                        page.evaluate(
                            "() => Array.from(document.querySelectorAll('.poster-img')).every(img => img.complete && img.naturalWidth === 800)"
                        )
                        is True
                    )

            # Verify queued 1-click passes (row 1 deduped across reopen -> 1, row 0 -> 1) + studio pass (1) = exact 3.
            rewards_state = page.evaluate("() => window.IDGAFRewards.getState()")
            assert rewards_state["counters"]["passes"] == 3
            assert rewards_state["counters"]["departures"] == 3
            assert rewards_state["achievements"]["first_class_asshole"] is True
            assert rewards_state["achievements"]["arch_angel"] is True

            # Verify #50 PA achievement hook unlocks Fiscal Irresponsibility in #25.
            unlocked = page.evaluate(
                """() => {
                    window.IDGAFRewards.recordEvent('pa_announcement', {
                        announcementId: 'pa-50-formal-apology',
                        achievementId: 'fiscal_irresponsibility',
                    });
                    return Boolean(
                        window.IDGAFRewards.getState().achievements.fiscal_irresponsibility
                    );
                }"""
            )
            assert unlocked is True

            page.click('#nav-root [data-nav-section="departures"]')
            assert page.locator("#board-section").is_visible()

            # 6. Companion reply-route deep-link (#8 + #18) resolves cleanly,
            # while arrival IDs are rejected from departure hash/pass paths (R1-1).
            page.evaluate("() => { window.location.hash = '#cope-001-acceptance'; }")
            page.wait_for_timeout(100)
            page.click("#leave")
            assert page.locator("#dest").inner_text() == "ACCEPTANCE"
            page.keyboard.press("Escape")

            page.evaluate("() => { window.location.hash = '#alt-002-burner-account'; }")
            page.wait_for_timeout(100)
            page.click("#leave")
            assert page.locator("#dest").inner_text() != "BURNER ACCOUNT"
            assert (
                page.locator("dialog").get_attribute("data-flight-id")
                != "alt-002-burner-account"
            )
            page.keyboard.press("Escape")

            # 7. Easter eggs (#26): maintenance shell opens and executes status.
            page.evaluate("() => window.IDGAFEggs.openShell()")
            assert page.evaluate("() => window.IDGAFEggs.getState().shellOpen") is True
            page.evaluate("() => window.IDGAFEggs.runCommand('status')")
            page.evaluate("() => window.IDGAFEggs.closeShell()")

            assert not page_errors, f"Page errors ({mode}): {page_errors}"
            assert not console_errors, f"Console errors ({mode}): {console_errors}"
            assert not external_requests, (
                f"External requests ({mode}): {external_requests}"
            )
            context.close()
        finally:
            browser.close()


@pytest.mark.parametrize("mode", ["http", "file"])
def test_pa_autostart_welcome_first_gesture_unlock_and_mute_guard(mode: str) -> None:
    """Verify #35: PA arms on autoplay block, opens with pa-01-welcome, no-repeat, and Mute-first guard."""
    # Simulate browser autoplay block before first user gesture, then allow play() after gesture.
    autoplay_block_script = """
        (() => {
            let unlocked = false;
            window.addEventListener('pointerdown', () => { unlocked = true; }, true);
            window.addEventListener('keydown', () => { unlocked = true; }, true);
            const origPlay = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () {
                if (!unlocked) {
                    const err = new Error('play() failed because the user did not interact');
                    err.name = 'NotAllowedError';
                    return Promise.reject(err);
                }
                return origPlay ? origPlay.apply(this, arguments) : Promise.resolve();
            };
        })();
    """
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            target_url = (
                f"{base_url}/index.html?seasonal=off"
                if mode == "http"
                else f"{INDEX_URI}?seasonal=off"
            )

            # Case 1: Autoplay blocked -> armed as PA Ready -> first click plays pa-01-welcome
            # without repeating pa-01-welcome across the remaining 43 standard items.
            ctx1 = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx1.add_init_script(autoplay_block_script)
            p1 = ctx1.new_page()
            errors1: list[str] = []
            p1.on("pageerror", lambda exc: errors1.append(str(exc)))
            p1.goto(target_url, wait_until="load")
            p1.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            st_armed = p1.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_armed["enabled"] is True
            assert st_armed["playCount"] == 0
            assert "PA READY" in p1.locator("[data-pa-transcript]").inner_text()
            assert p1.locator("#sound").get_attribute("aria-pressed") == "true"

            # First interaction anywhere on page unlocks and plays pa-01-welcome FIRST.
            p1.click("header h1")
            p1.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1"
            )
            st_first = p1.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_first["currentId"] == "pa-01-welcome"
            assert st_first["armedForGesture"] is False
            assert "WELCOME ANNOUNCEMENT" in p1.locator("[data-pa-title]").inner_text()
            assert p1.evaluate("() => typeof audio === 'undefined'") is True

            # Subsequent picks from standard pool do NOT repeat pa-01-welcome until exhausted.
            subsequent_ids = p1.evaluate(
                """() => {
                    const seen = [];
                    let standardDrawn = 0;
                    for (let i = 0; i < 60 && standardDrawn < 43; i += 1) {
                        const item = window.IDGAFTerminal.pa.playNow();
                        if (!item) break;
                        seen.push(item.id);
                        if (item.pool === 'standard') {
                            standardDrawn += 1;
                        }
                    }
                    window.IDGAFTerminal.pa.stop();
                    return seen;
                }"""
            )
            assert "pa-01-welcome" not in subsequent_ids, (
                "pa-01-welcome repeated before remaining 43 standard items were exhausted"
            )
            assert not errors1, errors1
            ctx1.close()

            # Case 2: First click directly on #sound mutes PA without playing any announcement.
            ctx2 = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx2.add_init_script(autoplay_block_script)
            p2 = ctx2.new_page()
            errors2: list[str] = []
            p2.on("pageerror", lambda exc: errors2.append(str(exc)))
            p2.goto(target_url, wait_until="load")
            p2.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            p2.click("#sound")
            p2.wait_for_timeout(120)
            st_muted = p2.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_muted["enabled"] is False
            assert st_muted["armedForGesture"] is False
            assert st_muted["playCount"] == 0
            assert p2.locator("#sound").get_attribute("aria-pressed") == "false"
            assert p2.evaluate("() => typeof audio === 'undefined'") is True

            # Clicking #sound back ON starts pa-01-welcome cleanly (zero flap clatter).
            p2.click("#sound")
            p2.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1"
            )
            assert (
                p2.evaluate("() => window.IDGAFTerminal.pa.getState().currentId")
                == "pa-01-welcome"
            )
            assert p2.locator("#sound").get_attribute("aria-pressed") == "true"
            assert p2.evaluate("() => typeof audio === 'undefined'") is True
            assert not errors2, errors2
            ctx2.close()
        finally:
            browser.close()


def test_checkin_hashchange_stays_modal_only_and_keeps_board_visible() -> None:
    """Regression test for PR #39 r5064672218: #checkin must never mount in #nav-stage or hide #board-shell."""
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))

            page.goto(f"{base_url}/index.html?seasonal=off", wait_until="load")
            assert page.locator("#board-shell").is_visible()
            assert page.locator("#nav-stage").is_hidden()

            # Trigger live hashchange to #checkin while on Departures.
            page.evaluate("() => { window.location.hash = '#checkin'; }")
            page.wait_for_function(
                "() => typeof window.IDGAFCheckin === 'object' && document.querySelectorAll('dialog').length >= 2"
            )
            assert page.locator("#nav-stage").is_hidden()
            assert page.locator("#board-shell").is_visible()
            assert (
                page.evaluate("() => window.IDGAFTerminal.nav.getState().activeSection")
                == "departures"
            )

            # Closing the Check-in modal leaves #board-shell visible and #nav-stage hidden.
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => document.querySelectorAll('dialog').length === 1"
            )
            assert page.locator("#nav-stage").is_hidden()
            assert page.locator("#board-shell").is_visible()

            # Also verify hashchange to #checkin from an attraction wing restores #board-shell.
            _dismiss_gate_overlay(page)
            page.click('#nav-root [data-nav-section="tsa"]')
            page.wait_for_function("() => typeof window.IDGAFTSA === 'object'")
            assert page.locator("#nav-stage").is_visible()
            page.evaluate("() => { window.location.hash = '#checkin'; }")
            page.wait_for_function(
                "() => document.querySelectorAll('dialog').length >= 2"
            )
            assert page.locator("#nav-stage").is_hidden()
            assert page.locator("#board-shell").is_visible()
            page.keyboard.press("Escape")
            page.wait_for_function(
                "() => document.querySelectorAll('dialog').length === 1"
            )
            assert page.locator("#nav-stage").is_hidden()
            assert page.locator("#board-shell").is_visible()
            assert not errors, errors
            ctx.close()
        finally:
            browser.close()


def test_pa_autostart_falls_back_to_transcript_when_audio_genuinely_unavailable() -> (
    None
):
    """Regression test for PR #39 r5064672241: genuine audio unavailability must fall back to transcript mode."""
    unavailable_audio_script = """
        (() => {
            window.AudioContext = undefined;
            window.webkitAudioContext = undefined;
            HTMLMediaElement.prototype.play = function () {
                const err = new Error('The media resource is not supported');
                err.name = 'NotSupportedError';
                return Promise.reject(err);
            };
        })();
    """
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.add_init_script(unavailable_audio_script)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))

            page.goto(f"{base_url}/index.html?seasonal=off", wait_until="load")
            page.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().phase === 'transcript'"
            )
            st = page.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st["armedForGesture"] is False
            assert st["audioMode"] == "unavailable"
            assert st["currentId"] == "pa-01-welcome"
            assert st["playCount"] == 1
            assert (
                "WELCOME ANNOUNCEMENT" in page.locator("[data-pa-title]").inner_text()
            )
            assert "PA READY" not in page.locator("[data-pa-transcript]").inner_text()
            assert not errors, errors
            ctx.close()
        finally:
            browser.close()


def test_pa_gesture_hardening_safari_click_backstop_and_drag_off_integration() -> None:
    """Regression test for #40: full terminal PA stays PA Ready across non-activation keys, drag-off, and blocked pointerdown."""
    safari_block_script = """
        (() => {
            let clickUnlocked = false;
            window.addEventListener('click', () => { clickUnlocked = true; }, true);
            const origPlay = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () {
                if (!clickUnlocked) {
                    return Promise.reject(
                        new DOMException(
                            'The request is not allowed by the user agent',
                            'NotAllowedError'
                        )
                    );
                }
                return origPlay ? origPlay.apply(this, arguments) : Promise.resolve();
            };
        })();
    """
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.add_init_script(safari_block_script)
            page = ctx.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))

            page.goto(f"{base_url}/index.html?seasonal=off", wait_until="load")
            page.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )

            # Non-activation keys do not disarm PA Ready.
            for key in ("Tab", "Shift", "Escape", "Alt", "ArrowDown"):
                page.keyboard.press(key)
            page.wait_for_timeout(60)
            assert (
                page.evaluate(
                    "() => window.IDGAFTerminal.pa.getState().armedForGesture"
                )
                is True
            )

            # Pointerdown drag-off on #sound and Play Next keeps PA Ready armed.
            for sel in ("#sound", '[data-pa-action="play-next"]'):
                page.evaluate(
                    """(s) => {
                        const el = document.querySelector(s);
                        el.dispatchEvent(new PointerEvent('pointerdown', {
                            bubbles: true,
                            button: 0,
                            pointerType: 'mouse'
                        }));
                    }""",
                    sel,
                )
            page.wait_for_timeout(60)
            assert (
                page.evaluate(
                    "() => window.IDGAFTerminal.pa.getState().armedForGesture"
                )
                is True
            )

            # Stray pointerdown on header h1 does not disarm PA Ready or trigger a probe,
            # then click unlocks pa-01-welcome cleanly.
            attempts_before_pd = page.evaluate(
                "() => window.IDGAFTerminal.pa.getState().audioRequestsAttempted"
            )
            page.evaluate(
                """() => {
                    document.querySelector('header h1').dispatchEvent(
                        new PointerEvent('pointerdown', {
                            bubbles: true,
                            button: 0,
                            pointerType: 'mouse'
                        })
                    );
                }"""
            )
            page.wait_for_timeout(60)
            st_before_click = page.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_before_click["armedForGesture"] is True
            assert st_before_click["playCount"] == 0
            assert st_before_click["audioRequestsAttempted"] == attempts_before_pd

            page.click("header h1")
            page.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            st_after = page.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_after["currentId"] == "pa-01-welcome"
            assert st_after["armedForGesture"] is False
            assert not errors, errors
            ctx.close()
        finally:
            browser.close()


def test_gate_entry_overlay_full_terminal_integration() -> None:
    """Regression test for #42: Gate Entry overlay on full terminal across desktop and mobile viewports."""
    autoplay_block_script = """
        (() => {
            window.__allowPlay = false;
            const origPlay = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                    return Promise.reject(
                        new DOMException(
                            'play() failed because the user did not interact',
                            'NotAllowedError'
                        )
                    );
                }
                return origPlay ? origPlay.apply(this, arguments) : Promise.resolve();
            };
        })();
    """
    with _serve_public_with_csp() as base_url, sync_playwright() as pw:
        url = f"{base_url}/index.html?seasonal=off"

        # Case 1: Autoplay succeeds -> overlay is never shown.
        browser_ok = pw.chromium.launch(
            headless=True,
            args=["--mute-audio", "--autoplay-policy=no-user-gesture-required"],
        )
        try:
            ctx_ok = browser_ok.new_context(viewport={"width": 1280, "height": 800})
            p_ok = ctx_ok.new_page()
            errors_ok: list[str] = []
            p_ok.on("pageerror", lambda exc: errors_ok.append(str(exc)))
            p_ok.goto(url, wait_until="load")
            p_ok.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().playCount === 1"
            )
            assert p_ok.locator("[data-pa-gate-overlay]").count() == 1
            assert p_ok.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert not errors_ok, errors_ok
            ctx_ok.close()
        finally:
            browser_ok.close()

        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            # Case 2: Autoplay blocked -> overlay visible, zero overlap with header h1 / #sound,
            # zero overflow across viewports, Enter Terminal plays pa-01-welcome once.
            ctx_enter = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_enter.add_init_script(autoplay_block_script)
            p_enter = ctx_enter.new_page()
            errors_enter: list[str] = []
            p_enter.on("pageerror", lambda exc: errors_enter.append(str(exc)))
            p_enter.goto(url, wait_until="load")
            p_enter.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_enter.locator("[data-pa-gate-overlay]").is_visible() is True

            def _boxes_overlap(a: dict[str, float], b: dict[str, float]) -> bool:
                return not (
                    a["x"] + a["width"] <= b["x"]
                    or b["x"] + b["width"] <= a["x"]
                    or a["y"] + a["height"] <= b["y"]
                    or b["y"] + b["height"] <= a["y"]
                )

            for width, height in (
                (1280, 800),
                (1920, 920),
                (390, 844),
                (320, 568),
            ):
                p_enter.set_viewport_size({"width": width, "height": height})
                p_enter.wait_for_timeout(40)
                assert p_enter.evaluate(
                    "document.documentElement.scrollWidth <= window.innerWidth"
                ), f"Horizontal overflow at {width}x{height}"
                if (width, height) == (1920, 920):
                    assert p_enter.evaluate(
                        "document.documentElement.scrollHeight <= window.innerHeight"
                    ), f"Vertical overflow at {width}x{height}"
                card_box = p_enter.locator(".pa-gate-card").bounding_box()
                assert card_box is not None
                assert card_box["x"] >= 0
                assert card_box["x"] + card_box["width"] <= width + 1
                assert card_box["y"] >= 0
                assert card_box["y"] + card_box["height"] <= height + 1
                enter_box = p_enter.locator(
                    '[data-pa-gate-action="enter"]'
                ).bounding_box()
                mute_box = p_enter.locator(
                    '[data-pa-gate-action="mute"]'
                ).bounding_box()
                assert enter_box is not None and enter_box["height"] >= 44
                assert mute_box is not None and mute_box["height"] >= 44
                if width >= 1280:
                    h1_box = p_enter.locator("header h1").bounding_box()
                    sound_box = p_enter.locator("#sound").bounding_box()
                    assert h1_box is not None and sound_box is not None
                    assert not _boxes_overlap(card_box, h1_box), (
                        f"Gate card overlaps header h1 at {width}x{height}: {card_box} vs {h1_box}"
                    )
                    assert not _boxes_overlap(card_box, sound_box), (
                        f"Gate card overlaps #sound at {width}x{height}: {card_box} vs {sound_box}"
                    )

            p_enter.set_viewport_size({"width": 1280, "height": 800})
            p_enter.evaluate("() => { window.__allowPlay = true; }")
            p_enter.click('[data-pa-gate-action="enter"]')
            assert p_enter.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert p_enter.evaluate("() => window.scrollY") == 0
            p_enter.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            st_enter = p_enter.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_enter["currentId"] == "pa-01-welcome"
            assert st_enter["playCount"] == 1
            assert st_enter["armedForGesture"] is False
            assert p_enter.locator("#sound").get_attribute("aria-pressed") == "true"
            assert not errors_enter, errors_enter
            ctx_enter.close()

            # Case 3: Autoplay blocked -> Enter Silently mutes with zero audio & syncs #sound.
            ctx_mute = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_mute.add_init_script(autoplay_block_script)
            p_mute = ctx_mute.new_page()
            errors_mute: list[str] = []
            p_mute.on("pageerror", lambda exc: errors_mute.append(str(exc)))
            p_mute.goto(url, wait_until="load")
            p_mute.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_mute.locator("[data-pa-gate-overlay]").is_visible() is True
            p_mute.evaluate("() => { window.__allowPlay = true; }")
            p_mute.click('[data-pa-gate-action="mute"]')
            p_mute.wait_for_timeout(120)
            assert p_mute.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert p_mute.evaluate("() => window.scrollY") == 0
            st_mute = p_mute.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_mute["enabled"] is False
            assert st_mute["armedForGesture"] is False
            assert st_mute["playCount"] == 0
            assert p_mute.locator("#sound").get_attribute("aria-pressed") == "false"
            assert not errors_mute, errors_mute
            ctx_mute.close()

            # Case 4: Autoplay blocked -> clicking header h1 unlocks and hides overlay; destroy removes it.
            ctx_hdr = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_hdr.add_init_script(autoplay_block_script)
            p_hdr = ctx_hdr.new_page()
            errors_hdr: list[str] = []
            p_hdr.on("pageerror", lambda exc: errors_hdr.append(str(exc)))
            p_hdr.goto(url, wait_until="load")
            p_hdr.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_hdr.locator("[data-pa-gate-overlay]").is_visible() is True
            p_hdr.evaluate("() => { window.__allowPlay = true; }")
            p_hdr.click("header h1")
            p_hdr.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            assert p_hdr.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert (
                p_hdr.evaluate("() => window.IDGAFTerminal.pa.getState().currentId")
                == "pa-01-welcome"
            )
            p_hdr.evaluate("() => window.IDGAFTerminal.pa.destroy()")
            assert p_hdr.locator("[data-pa-gate-overlay]").count() == 0
            assert not errors_hdr, errors_hdr
            ctx_hdr.close()

            # Case 5: Mobile touch tap on .pa-gate-card background unlocks without ghost click-through onto board rows.
            ctx_mob = browser.new_context(
                viewport={"width": 390, "height": 844}, has_touch=True
            )
            ctx_mob.add_init_script(autoplay_block_script)
            p_mob = ctx_mob.new_page()
            errors_mob: list[str] = []
            p_mob.on("pageerror", lambda exc: errors_mob.append(str(exc)))
            p_mob.goto(url, wait_until="load")
            p_mob.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_mob.locator("[data-pa-gate-overlay]").is_visible() is True
            p_mob.evaluate(
                """() => {
                    window.__rowClicks = 0;
                    document.querySelectorAll('#rows .row').forEach((row) => {
                        row.addEventListener('click', () => {
                            window.__rowClicks += 1;
                        });
                    });
                    window.__allowPlay = true;
                }"""
            )
            p_mob.locator(".pa-gate-heading").tap()
            p_mob.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            assert p_mob.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert p_mob.evaluate("() => window.scrollY") == 0
            assert p_mob.evaluate("() => window.__rowClicks") == 0
            assert (
                p_mob.evaluate("() => window.IDGAFTerminal.pa.getState().currentId")
                == "pa-01-welcome"
            )
            assert not errors_mob, errors_mob
            ctx_mob.close()

            # Case 6: Keyboard Enter on Enter Terminal relocates focus to #sound at top of page with zero scroll jump.
            ctx_kbd = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_kbd.add_init_script(autoplay_block_script)
            p_kbd = ctx_kbd.new_page()
            errors_kbd: list[str] = []
            p_kbd.on("pageerror", lambda exc: errors_kbd.append(str(exc)))
            p_kbd.goto(url, wait_until="load")
            p_kbd.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            p_kbd.focus('[data-pa-gate-action="enter"]')
            p_kbd.evaluate("() => { window.__allowPlay = true; }")
            p_kbd.keyboard.press("Enter")
            p_kbd.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            assert p_kbd.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert p_kbd.evaluate("() => window.scrollY") == 0
            assert (
                p_kbd.evaluate(
                    "() => document.activeElement && document.activeElement.id"
                )
                == "sound"
            )
            assert not errors_kbd, errors_kbd
            ctx_kbd.close()

            # Case 7 (R2-1): Clicking or touch-tapping #leave while gate overlay is visible
            # consumes activation so <dialog> stays closed while PA unlocks pa-01-welcome,
            # and #sound still mutes directly on first click.
            ctx_r21_click = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_r21_click.add_init_script(autoplay_block_script)
            p_r21_click = ctx_r21_click.new_page()
            errors_r21_click: list[str] = []
            p_r21_click.on("pageerror", lambda exc: errors_r21_click.append(str(exc)))
            p_r21_click.goto(url, wait_until="load")
            p_r21_click.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_r21_click.locator("[data-pa-gate-overlay]").is_visible() is True
            p_r21_click.evaluate("() => { window.__allowPlay = true; }")
            p_r21_click.click("#leave")
            p_r21_click.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            assert p_r21_click.locator("dialog").evaluate("el => el.open") is False
            assert p_r21_click.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert (
                p_r21_click.evaluate(
                    "() => window.IDGAFTerminal.pa.getState().currentId"
                )
                == "pa-01-welcome"
            )
            assert not errors_r21_click, errors_r21_click
            ctx_r21_click.close()

            ctx_r21_touch = browser.new_context(
                viewport={"width": 390, "height": 844}, has_touch=True
            )
            ctx_r21_touch.add_init_script(autoplay_block_script)
            p_r21_touch = ctx_r21_touch.new_page()
            errors_r21_touch: list[str] = []
            p_r21_touch.on("pageerror", lambda exc: errors_r21_touch.append(str(exc)))
            p_r21_touch.goto(url, wait_until="load")
            p_r21_touch.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_r21_touch.locator("[data-pa-gate-overlay]").is_visible() is True
            p_r21_touch.evaluate("() => { window.__allowPlay = true; }")
            p_r21_touch.locator("#leave").tap()
            p_r21_touch.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            p_r21_touch.wait_for_timeout(120)
            assert p_r21_touch.locator("dialog").evaluate("el => el.open") is False
            assert p_r21_touch.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert (
                p_r21_touch.evaluate(
                    "() => window.IDGAFTerminal.pa.getState().currentId"
                )
                == "pa-01-welcome"
            )
            assert not errors_r21_touch, errors_r21_touch
            ctx_r21_touch.close()

            ctx_r21_sound = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_r21_sound.add_init_script(autoplay_block_script)
            p_r21_sound = ctx_r21_sound.new_page()
            errors_r21_sound: list[str] = []
            p_r21_sound.on("pageerror", lambda exc: errors_r21_sound.append(str(exc)))
            p_r21_sound.goto(url, wait_until="load")
            p_r21_sound.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            assert p_r21_sound.locator("[data-pa-gate-overlay]").is_visible() is True
            p_r21_sound.click("#sound")
            p_r21_sound.wait_for_timeout(120)
            st_r21_sound = p_r21_sound.evaluate(
                "() => window.IDGAFTerminal.pa.getState()"
            )
            assert st_r21_sound["enabled"] is False
            assert st_r21_sound["playCount"] == 0
            assert p_r21_sound.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert (
                p_r21_sound.locator("#sound").get_attribute("aria-pressed") == "false"
            )
            assert not errors_r21_sound, errors_r21_sound
            ctx_r21_sound.close()

            # Case 8 (R2-2): Blocked keyboard Enter on gateEnterBtn restores focus to gateEnterBtn
            # on re-arm; pressing Enter again after unlock plays pa-01-welcome and focuses #sound.
            blocked_no_ctx_script = """
                (() => {
                    window.__allowPlay = false;
                    window.AudioContext = undefined;
                    window.webkitAudioContext = undefined;
                    const origPlay = HTMLMediaElement.prototype.play;
                    HTMLMediaElement.prototype.play = function () {
                        if (!window.__allowPlay) {
                            return Promise.reject(
                                new DOMException(
                                    'play() failed because the user did not interact',
                                    'NotAllowedError'
                                )
                            );
                        }
                        return origPlay ? origPlay.apply(this, arguments) : Promise.resolve();
                    };
                })();
            """
            ctx_r22 = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx_r22.add_init_script(blocked_no_ctx_script)
            p_r22 = ctx_r22.new_page()
            errors_r22: list[str] = []
            p_r22.on("pageerror", lambda exc: errors_r22.append(str(exc)))
            p_r22.goto(url, wait_until="load")
            p_r22.wait_for_function(
                "() => window.IDGAFTerminal && window.IDGAFTerminal.pa.getState().armedForGesture === true"
            )
            p_r22.focus('[data-pa-gate-action="enter"]')
            p_r22.keyboard.press("Enter")
            p_r22.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().armedForGesture === true && "
                "window.IDGAFTerminal.pa.getState().speaking === false",
                timeout=4000,
            )
            p_r22.wait_for_timeout(80)
            assert p_r22.locator("[data-pa-gate-overlay]").is_visible() is True
            assert (
                p_r22.evaluate(
                    "() => document.activeElement && document.activeElement.getAttribute('data-pa-gate-action')"
                )
                == "enter"
            )
            p_r22.evaluate("() => { window.__allowPlay = true; }")
            p_r22.keyboard.press("Enter")
            p_r22.wait_for_function(
                "() => window.IDGAFTerminal.pa.getState().playCount === 1",
                timeout=4000,
            )
            st_r22 = p_r22.evaluate("() => window.IDGAFTerminal.pa.getState()")
            assert st_r22["enabled"] is True
            assert st_r22["playCount"] == 1
            assert st_r22["currentId"] == "pa-01-welcome"
            assert p_r22.locator("[data-pa-gate-overlay]").is_hidden() is True
            assert p_r22.evaluate("() => window.scrollY") == 0
            assert (
                p_r22.evaluate(
                    "() => document.activeElement && document.activeElement.id"
                )
                == "sound"
            )
            assert not errors_r22, errors_r22
            ctx_r22.close()
        finally:
            browser.close()
