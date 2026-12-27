from __future__ import annotations

import functools
import http.server
import json
import re
import shutil
import socketserver
import threading
from pathlib import Path
from typing import ClassVar, Self

import pytest
from playwright.sync_api import Page, expect, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
LOSTFOUND_JS = PUBLIC_DIR / "lostfound.js"
LOSTFOUND_CSS = PUBLIC_DIR / "lostfound.css"
STYLE_CSS = PUBLIC_DIR / "style.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

REQUIRED_ITEMS = (
    "Common sense",
    "Reading comprehension",
    "The last brain cell",
    "The point of the video",
    "Dignity",
    "Media literacy",
    "Context",
    "The fucking manual",
)

SAMPLE_BAGGAGE = [
    {
        "id": "fragile-ego",
        "label": "Fragile ego",
        "weightKg": 45,
        "tsaFlag": "HANDLE WITH CARE",
        "category": "personal",
    },
    {
        "id": "main-character-syndrome",
        "label": "Main character syndrome",
        "weightKg": 72,
        "tsaFlag": "OVERSIZED PROTAGONIST",
        "category": "identity",
    },
    "Unsolicited opinions",
]


def _read_csp_header() -> str:
    for line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("Content-Security-Policy:"):
            return stripped.split(":", 1)[1].strip()
    raise AssertionError("Content-Security-Policy missing from public/_headers")


CSP_HEADER = _read_csp_header()


def _prepare_harness(
    tmp_path: Path,
    *,
    baggage_items: list[object] | None = None,
    wrap_in_form: bool = False,
    include_site_style: bool = True,
) -> Path:
    """Copy module assets into tmp_path and write a CSP-clean test harness."""
    for asset in (LOSTFOUND_JS, LOSTFOUND_CSS, STYLE_CSS):
        shutil.copy2(asset, tmp_path / asset.name)
    font_file = PUBLIC_DIR / "BarlowCondensed_700Bold.ttf"
    if font_file.exists():
        shutil.copy2(font_file, tmp_path / font_file.name)

    baggage_json = (
        json.dumps(baggage_items) if baggage_items is not None else "undefined"
    )

    harness_js = tmp_path / "harness.js"
    harness_js.write_text(
        "window.__claimEvents = [];\n"
        "window.__resetEvents = [];\n"
        "window.__formSubmitted = false;\n"
        "var outerForm = document.getElementById('outer-form');\n"
        "if (outerForm) {\n"
        "  outerForm.addEventListener('submit', function (ev) {\n"
        "    ev.preventDefault();\n"
        "    window.__formSubmitted = true;\n"
        "  });\n"
        "}\n"
        "window.__controller = window.IDGAFLostFound.mount(\n"
        "  document.getElementById('mount'),\n"
        "  {\n"
        f"    baggageItems: {baggage_json},\n"
        "    onClaim: function (payload) {\n"
        "      window.__claimEvents.push(payload);\n"
        "    },\n"
        "    onReset: function (snapshot) {\n"
        "      window.__resetEvents.push(snapshot);\n"
        "    }\n"
        "  }\n"
        ");\n",
        encoding="utf-8",
    )

    style_link = (
        '<link rel="stylesheet" href="style.css">\n' if include_site_style else ""
    )
    if wrap_in_form:
        mount_markup = (
            '<form id="outer-form" action="/should-not-submit" method="get">'
            '<div id="mount"></div>'
            "</form>"
        )
    else:
        mount_markup = '<div id="mount"></div>'

    harness_html = tmp_path / "harness.html"
    harness_html.write_text(
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>Lost and Found Test Harness</title>\n"
        f"{style_link}"
        '<link rel="stylesheet" href="lostfound.css">\n'
        "</head>\n"
        "<body>\n"
        f"<main>{mount_markup}</main>\n"
        '<script src="lostfound.js"></script>\n'
        '<script src="harness.js"></script>\n'
        "</body>\n"
        "</html>\n",
        encoding="utf-8",
    )
    return harness_html


class _CSPHandler(http.server.SimpleHTTPRequestHandler):
    request_log: ClassVar[list[str]] = []

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP_HEADER)
        super().end_headers()

    def do_GET(self) -> None:
        self.request_log.append(f"GET {self.path}")
        super().do_GET()

    def do_POST(self) -> None:
        self.request_log.append(f"POST {self.path}")
        self.send_error(405)

    def log_message(self, format: str, *args: object) -> None:
        return


class _LocalServer:
    def __init__(self, directory: Path) -> None:
        self.request_log: list[str] = []

        class BoundHandler(_CSPHandler):
            request_log: ClassVar[list[str]] = self.request_log

        handler = functools.partial(BoundHandler, directory=str(directory))
        socketserver.TCPServer.allow_reuse_address = True
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"


def _attach_monitors(page: Page) -> tuple[list[str], list[str], list[str]]:
    page_errors: list[str] = []
    console_errors: list[str] = []
    external_requests: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )

    def _on_request(req: object) -> None:
        url = getattr(req, "url", "")
        if not url.startswith(("http://127.0.0.1:", "file://", "data:")):
            external_requests.append(url)

    page.on("request", _on_request)
    return page_errors, console_errors, external_requests


def test_static_hygiene_and_safety() -> None:
    js_text = LOSTFOUND_JS.read_text(encoding="utf-8")
    css_text = LOSTFOUND_CSS.read_text(encoding="utf-8")

    for label, text in (("lostfound.js", js_text), ("lostfound.css", css_text)):
        assert "\u2014" not in text, f"Em dash found in {label}"
        assert "\u2013" not in text, f"En dash found in {label}"
        assert "http://" not in text, f"External HTTP URL found in {label}"
        assert "https://" not in text, f"External HTTPS URL found in {label}"

    forbidden_js = (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "fetch(",
        "XMLHttpRequest",
        "sendBeacon",
        "WebSocket",
        "localStorage",
        "sessionStorage",
        "document.cookie",
    )
    for token in forbidden_js:
        assert token not in js_text, f"Forbidden JS construct {token!r} in lostfound.js"

    # Confirm zero inline style attributes are constructed in JS.
    assert "setAttribute('style'" not in js_text
    assert 'setAttribute("style"' not in js_text


def test_catalog_search_filter_claim_reset_over_http_with_csp(tmp_path: Path) -> None:
    _prepare_harness(tmp_path, baggage_items=SAMPLE_BAGGAGE, wrap_in_form=True)

    with _LocalServer(tmp_path) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_monitors(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Frozen API & controller guarantees.
        assert page.evaluate("Object.isFrozen(window.IDGAFLostFound)") is True
        assert page.evaluate("Object.isFrozen(window.IDGAFLostFound.ITEMS)") is True
        assert page.evaluate("Object.isFrozen(window.__controller)") is True

        # Verify all 8 required items are rendered.
        titles = page.locator(".lostfound-item-title").all_inner_texts()
        assert len(titles) == 8
        for required in REQUIRED_ITEMS:
            assert required in titles

        # Verify zero contact-info inputs exist anywhere in the mounted UI.
        input_audit = page.evaluate(
            """() => {
                const root = document.querySelector('.lostfound-root');
                const inputs = Array.from(root.querySelectorAll('input, textarea, select'));
                return inputs.map(el => ({
                    tag: el.tagName.toLowerCase(),
                    type: (el.getAttribute('type') || '').toLowerCase(),
                    name: (el.getAttribute('name') || '').toLowerCase(),
                    autocomplete: (el.getAttribute('autocomplete') || '').toLowerCase(),
                    placeholder: (el.getAttribute('placeholder') || '').toLowerCase(),
                }));
            }"""
        )
        assert len(input_audit) == 1
        assert input_audit[0]["tag"] == "input"
        assert input_audit[0]["type"] == "search"
        assert input_audit[0]["autocomplete"] == "off"
        forbidden_contact_words = (
            "email",
            "phone",
            "tel",
            "address",
            "street",
            "zip",
            "postal",
            "contact",
        )
        for field in input_audit:
            combined = " ".join(field.values())
            for word in forbidden_contact_words:
                assert not re.search(rf"\b{word}\b", combined), (
                    f"Unexpected contact field token {word!r} in {field}"
                )

        # Search by title and by keyword.
        search_box = page.locator(".lostfound-search-input")
        clear_btn = page.locator(".lostfound-clear-btn")
        assert clear_btn.is_hidden()
        search_box.fill("manual")
        assert clear_btn.is_visible()
        assert page.locator(".lostfound-item-title").all_inner_texts() == [
            "The fucking manual"
        ]
        clear_btn.click()
        assert search_box.input_value() == ""
        assert clear_btn.is_hidden()
        assert page.locator(".lostfound-card").count() == 8

        search_box.fill("rtfm")
        assert page.locator(".lostfound-item-title").all_inner_texts() == [
            "The fucking manual"
        ]

        # Enter inside search must not submit outer form.
        search_box.press("Enter")
        assert page.evaluate("window.__formSubmitted") is False

        # No-match state and recovery.
        search_box.fill("quantum toaster warranty")
        assert page.locator("[data-empty-search='true']").is_visible()
        assert page.locator(".lostfound-card").count() == 0
        page.locator(".lostfound-clear-all-btn").click()
        assert page.locator(".lostfound-card").count() == 8
        assert page.evaluate(
            "document.activeElement === document.querySelector('.lostfound-search-input')"
        )

        # Category filter.
        page.locator(".lostfound-chip[data-category='cognition']").click()
        cognition_titles = page.locator(".lostfound-item-title").all_inner_texts()
        assert set(cognition_titles) == {
            "Common sense",
            "Reading comprehension",
            "The last brain cell",
        }
        page.locator(".lostfound-chip[data-category='all']").click()
        assert page.locator(".lostfound-card").count() == 8

        # Claiming flow (local only, triggers onClaim, updates slip & card).
        dignity_btn = page.locator("button[data-claim-id='dignity']")
        dignity_btn.click()
        assert (
            page.locator(".lostfound-card[data-item-id='dignity']").get_attribute(
                "data-claimed"
            )
            == "true"
        )
        slip_text = page.locator(".lostfound-slip").inner_text()
        assert "LF-05" in slip_text
        assert "Dignity" in slip_text
        assert "1 of 8 claimed locally" in slip_text

        claim_events = page.evaluate("window.__claimEvents")
        assert len(claim_events) == 1
        assert claim_events[0]["itemId"] == "dignity"
        assert claim_events[0]["alreadyClaimed"] is False
        assert claim_events[0]["claimedCount"] == 1

        # Re-clicking claimed item shows slip again without inflating count.
        page.locator("button[data-claim-id='dignity']").click()
        claim_events_after = page.evaluate("window.__claimEvents")
        assert len(claim_events_after) == 2
        assert claim_events_after[1]["alreadyClaimed"] is True
        assert claim_events_after[1]["claimedCount"] == 1

        # Reset clears search, filter, claims, and slip.
        search_box.fill("dignity")
        page.locator(".lostfound-reset-btn").click()
        assert search_box.input_value() == ""
        assert page.locator(".lostfound-card").count() == 8
        assert page.locator(".lostfound-card[data-claimed='true']").count() == 0
        assert (
            page.locator(".lostfound-slip").get_attribute("data-slip-state")
            == "standby"
        )
        assert "Counter reset" in page.locator(".lostfound-slip").inner_text()
        assert page.evaluate("window.__resetEvents.length") == 1
        assert page.evaluate("window.__formSubmitted") is False

        # Zero POSTs, zero external requests, zero errors.
        assert not [r for r in server.request_log if r.startswith("POST ")]
        assert not external_requests, external_requests
        assert not page_errors, page_errors
        assert not console_errors, console_errors
        browser.close()


def test_baggage_empty_state_carousel_reduced_motion_and_xss(tmp_path: Path) -> None:
    _prepare_harness(tmp_path, baggage_items=[])

    with _LocalServer(tmp_path) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_monitors(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Empty state for passengers who skipped check-in.
        stage = page.locator(".lostfound-baggage-stage")
        assert stage.get_attribute("data-baggage-state") == "empty"
        assert stage.get_attribute("data-view-mode") == "empty"
        empty_text = page.locator(".lostfound-baggage-empty").inner_text()
        assert "skipped check-in" in empty_text
        assert page.locator(".lostfound-belt-toggle").is_hidden()

        # Populate with #14 items plus an untrusted XSS payload string.
        xss_payload = '<img src=x onerror="window.__xssTriggered=true">'
        page.evaluate(
            """(items) => window.__controller.setBaggageItems(items)""",
            [*SAMPLE_BAGGAGE, {"id": "xss-bag", "label": xss_payload, "weightKg": 9}],
        )

        # Normal motion renders animated carousel with pause toggle.
        assert stage.get_attribute("data-baggage-state") == "populated"
        assert stage.get_attribute("data-view-mode") == "carousel"
        assert page.locator(".lostfound-carousel-viewport").is_visible()
        assert page.locator(".lostfound-baggage-textlist").count() == 0
        assert page.evaluate("Boolean(window.__xssTriggered)") is False
        assert (
            xss_payload in page.locator(".lostfound-carousel-list").first.inner_text()
        )

        # Pause/Resume belt toggle works.
        toggle = page.locator(".lostfound-belt-toggle")
        assert toggle.is_visible()
        assert toggle.get_attribute("aria-pressed") == "false"
        toggle.click()
        assert toggle.get_attribute("aria-pressed") == "true"
        assert (
            page.locator(".lostfound-carousel-viewport").get_attribute("data-paused")
            == "true"
        )
        toggle.click()
        assert toggle.get_attribute("aria-pressed") == "false"

        # Reduced motion switches carousel to accessible text list.
        page.emulate_media(reduced_motion="reduce")
        expect(stage).to_have_attribute("data-view-mode", "text-list")
        assert page.locator(".lostfound-baggage-textlist").is_visible()
        assert page.locator(".lostfound-carousel-viewport").count() == 0
        assert toggle.is_hidden()
        text_items = page.locator(".lostfound-baggage-textitem").all_inner_texts()
        assert len(text_items) == 4
        assert "Fragile ego" in text_items[0]
        assert "45 kg" in text_items[0]
        assert xss_payload in text_items[3]

        # Restoring motion brings carousel back.
        page.emulate_media(reduced_motion="no-preference")
        expect(stage).to_have_attribute("data-view-mode", "carousel")
        assert page.locator(".lostfound-carousel-viewport").is_visible()

        # Verify initial mount under reduced-motion starts directly in text-list mode.
        rm_page = browser.new_page()
        rm_page.set_default_timeout(5000)
        rm_page.emulate_media(reduced_motion="reduce")
        rm_page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        rm_page.evaluate(
            "(items) => window.__controller.setBaggageItems(items)",
            SAMPLE_BAGGAGE,
        )
        assert (
            rm_page.locator(".lostfound-baggage-stage").get_attribute("data-view-mode")
            == "text-list"
        )
        assert rm_page.locator(".lostfound-baggage-textlist").is_visible()
        assert rm_page.locator(".lostfound-carousel-viewport").count() == 0
        rm_page.close()

        assert not external_requests, external_requests
        assert not page_errors, page_errors
        assert not console_errors, console_errors
        browser.close()


def test_keyboard_access_and_responsive_viewports(tmp_path: Path) -> None:
    _prepare_harness(tmp_path, baggage_items=SAMPLE_BAGGAGE, include_site_style=True)

    with _LocalServer(tmp_path) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, _ = _attach_monitors(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Keyboard search + Escape clear.
        search_box = page.locator(".lostfound-search-input")
        search_box.focus()
        page.keyboard.type("common sense")
        assert page.locator(".lostfound-card").count() == 1
        page.keyboard.press("Escape")
        assert search_box.input_value() == ""
        assert page.locator(".lostfound-card").count() == 8

        # Keyboard claim preserves focus on the claimed button.
        claim_btn = page.locator("button[data-claim-id='common-sense']")
        claim_btn.focus()
        page.keyboard.press("Enter")
        assert (
            page.locator(".lostfound-card[data-item-id='common-sense']").get_attribute(
                "data-claimed"
            )
            == "true"
        )
        assert page.evaluate(
            "document.activeElement && "
            "document.activeElement.getAttribute('data-claim-id') === 'common-sense'"
        )

        # Responsive zero-overflow check across 320, 390, 768, 1280px.
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            page.emulate_media(reduced_motion="no-preference")
            overflow = page.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth"
            )
            assert overflow <= 0, (
                f"Horizontal overflow {overflow}px at {width}px (carousel)"
            )

            page.emulate_media(reduced_motion="reduce")
            overflow_rm = page.evaluate(
                "document.documentElement.scrollWidth - window.innerWidth"
            )
            assert overflow_rm <= 0, (
                f"Horizontal overflow {overflow_rm}px at {width}px (reduced motion)"
            )

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        browser.close()


def test_file_protocol_direct_use(tmp_path: Path) -> None:
    harness_html = _prepare_harness(tmp_path, baggage_items=SAMPLE_BAGGAGE)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_monitors(page)

        page.goto(harness_html.resolve().as_uri(), wait_until="load")

        assert page.locator(".lostfound-card").count() == 8
        assert page.locator(".lostfound-carousel-viewport").is_visible()

        page.locator(".lostfound-search-input").fill("media literacy")
        assert page.locator(".lostfound-item-title").all_inner_texts() == [
            "Media literacy"
        ]
        page.locator("button[data-claim-id='media-literacy']").click()
        assert "LF-06" in page.locator(".lostfound-slip").inner_text()

        page.locator(".lostfound-reset-btn").click()
        assert page.locator(".lostfound-card").count() == 8
        assert page.locator(".lostfound-card[data-claimed='true']").count() == 0

        assert not external_requests, external_requests
        assert not page_errors, page_errors
        assert not console_errors, console_errors
        browser.close()


def test_remount_and_destroy_lifecycle(tmp_path: Path) -> None:
    _prepare_harness(tmp_path, baggage_items=None)

    with _LocalServer(tmp_path) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, _ = _attach_monitors(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Invalid container throws TypeError.
        threw = page.evaluate(
            """() => {
                try {
                    window.IDGAFLostFound.mount(null);
                    return false;
                } catch (err) {
                    return err instanceof TypeError;
                }
            }"""
        )
        assert threw is True

        # Re-mounting on the same container cleans up prior instance without duplicating DOM.
        page.evaluate(
            """() => {
                window.__controller2 = window.IDGAFLostFound.mount(
                    document.getElementById('mount'),
                    { baggageItems: ['Fragile ego'] }
                );
            }"""
        )
        assert page.locator(".lostfound-root").count() == 1
        assert (
            page.locator(".lostfound-baggage-stage").get_attribute("data-baggage-state")
            == "populated"
        )

        # Destroy removes all rendered nodes cleanly.
        page.evaluate("window.__controller2.destroy()")
        assert page.locator(".lostfound-root").count() == 0
        assert page.evaluate("document.getElementById('mount').children.length") == 0

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        browser.close()


@pytest.mark.parametrize(
    "query,expected_ids",
    [
        ("common sense", ["common-sense"]),
        ("brain cell", ["the-last-brain-cell"]),
        ("point of the video", ["the-point-of-the-video"]),
        ("context", ["context"]),
        ("reading comprehension", ["reading-comprehension"]),
    ],
)
def test_search_helper_matches_required_items(
    tmp_path: Path, query: str, expected_ids: list[str]
) -> None:
    harness_html = _prepare_harness(tmp_path, baggage_items=[])

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.goto(harness_html.resolve().as_uri(), wait_until="load")

        ids = page.evaluate(
            "(q) => window.IDGAFLostFound.searchItems(q, 'all').map(i => i.id)",
            query,
        )
        assert ids == expected_ids
        browser.close()
