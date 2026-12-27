"""End-to-end Playwright integration tests across all 27 wired terminal modules."""

from __future__ import annotations

import functools
import http.server
import threading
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

            def _on_request(req: Any) -> None:
                url = str(req.url)
                if url.startswith(("http://", "https://")):
                    if not url.startswith(base_url):
                        external_requests.append(url)
                    else:
                        requested_paths.append(url[len(base_url) :])

            page.on("request", _on_request)

            target_url = (
                f"{base_url}/index.html?seasonal=off"
                if mode == "http"
                else f"{INDEX_URI}?seasonal=off"
            )
            page.goto(target_url, wait_until="load")

            # 1. Instant first screen intact: silent, 258 tiles, zero lazy modules loaded.
            assert page.locator("#sound").get_attribute("aria-pressed") == "false"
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

            # 5. Overhead wayfinding signage (#20) strictly lazy-loads #21-#25.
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
