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
