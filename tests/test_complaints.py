from __future__ import annotations

import functools
import http.server
import json
import shutil
import socketserver
import threading
from pathlib import Path
from typing import ClassVar, Self

import pytest
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
COMPLAINTS_JS = PUBLIC_DIR / "complaints.js"
COMPLAINTS_CSS = PUBLIC_DIR / "complaints.css"
STYLE_CSS = PUBLIC_DIR / "style.css"
CSP_HEADER = (
    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
)


def _prepare_harness(
    tmp_path: Path,
    *,
    wrap_in_form: bool = False,
    include_site_style: bool = True,
) -> Path:
    """Copy module assets into tmp_path and write a CSP-clean test harness."""
    for asset in (COMPLAINTS_JS, COMPLAINTS_CSS, STYLE_CSS):
        shutil.copy2(asset, tmp_path / asset.name)
    font_file = PUBLIC_DIR / "BarlowCondensed_700Bold.ttf"
    if font_file.exists():
        shutil.copy2(font_file, tmp_path / font_file.name)

    harness_js = tmp_path / "harness.js"
    harness_js.write_text(
        "window.__shredEvents = [];\n"
        "window.__controller = window.IDGAFComplaints.mount(\n"
        "  document.getElementById('mount'),\n"
        "  {\n"
        "    onShred: function (payload) {\n"
        "      window.__shredEvents.push(payload);\n"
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
        "<title>Complaint Desk Test Harness</title>\n"
        f"{style_link}"
        '<link rel="stylesheet" href="complaints.css">\n'
        "</head>\n"
        "<body>\n"
        f"<main>{mount_markup}</main>\n"
        '<script src="complaints.js"></script>\n'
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


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True)
        yield launched
        launched.close()


def _assert_zero_canary_leak(
    page: Page,
    canary: str,
    console_messages: list[str],
    post_load_requests: list[str],
    *,
    check_web_storage: bool = True,
) -> None:
    assert post_load_requests == [], (
        f"Unexpected network requests: {post_load_requests}"
    )
    assert canary not in page.url
    assert all(canary not in msg for msg in console_messages), console_messages

    snapshot = page.evaluate(
        """(checkStorage) => {
          const result = {
            href: window.location.href,
            cookie: document.cookie,
            html: document.documentElement.innerHTML,
            text: document.body.innerText,
            xss: window.__xss === undefined ? null : window.__xss,
            events: JSON.stringify(window.__shredEvents || []),
            localStorage: "",
            sessionStorage: ""
          };
          if (checkStorage) {
            result.localStorage = JSON.stringify(window.localStorage);
            result.sessionStorage = JSON.stringify(window.sessionStorage);
          }
          return result;
        }""",
        check_web_storage,
    )

    assert snapshot["xss"] is None, f"XSS executed: {snapshot['xss']}"
    for field in (
        "href",
        "cookie",
        "html",
        "text",
        "events",
        "localStorage",
        "sessionStorage",
    ):
        assert canary not in snapshot[field], f"Canary leaked into {field}"


def test_static_invariants_no_em_dash_and_safe_dom_apis() -> None:
    js_text = COMPLAINTS_JS.read_text(encoding="utf-8")
    css_text = COMPLAINTS_CSS.read_text(encoding="utf-8")
    test_text = Path(__file__).read_text(encoding="utf-8")

    assert "\u2014" not in js_text
    assert "\u2014" not in css_text
    assert "\u2014" not in test_text

    forbidden_tokens = (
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
        "navigator.sendBeacon",
        "console.",
    )
    for token in forbidden_tokens:
        assert token not in js_text, f"Forbidden token {token!r} found in complaints.js"


def test_shred_canary_and_xss_isolation_http(browser, tmp_path: Path) -> None:
    _prepare_harness(tmp_path)
    canary = "CANARY_SHRED_9f8e7d"
    payload = (
        f"{canary} <img src=x onerror=window.__xss=1><script>window.__xss=2</script>"
    )

    with _LocalServer(tmp_path) as server:
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(5000)

        console_messages: list[str] = []
        page_errors: list[str] = []
        post_load_requests: list[str] = []

        page.on("console", lambda msg: console_messages.append(msg.text))
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Up-front privacy notice must be visible before any interaction.
        privacy_text = page.locator(".complaints-privacy").inner_text().lower()
        assert "stays in your browser" in privacy_text
        assert "discarded" in privacy_text

        server_requests_before = len(server.request_log)
        page.on("request", lambda req: post_load_requests.append(req.url))

        textarea = page.locator(".complaints-textarea")
        textarea.fill(payload)
        page.locator('[data-action="shred"]').click()

        # Input must be cleared immediately, even before animation completes.
        assert textarea.input_value() == ""

        page.wait_for_selector(
            '.complaints-shredder[data-state="shredded"]', timeout=3000
        )
        assert page.locator('[data-field="ticket"]').inner_text() == "IDGAF-404"
        assert (
            "heat death of the universe"
            in page.locator('[data-field="eta"]').inner_text().lower()
        )
        assert page.locator('[data-field="count"]').inner_text() == "1"

        events = page.evaluate("window.__shredEvents")
        assert events == [{"shredded": True, "count": 1, "ticketId": "IDGAF-404"}]
        assert len(server.request_log) == server_requests_before
        assert page_errors == []

        _assert_zero_canary_leak(page, canary, console_messages, post_load_requests)
        context.close()


def test_shred_works_over_file_protocol(browser, tmp_path: Path) -> None:
    harness_html = _prepare_harness(tmp_path)
    canary = "CANARY_FILE_PROTO_7a6b5c"
    payload = f"{canary} <img src=x onerror=window.__xss=1>"

    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(5000)

    console_messages: list[str] = []
    page_errors: list[str] = []
    post_load_requests: list[str] = []

    page.on("console", lambda msg: console_messages.append(msg.text))
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    page.goto(harness_html.resolve().as_uri(), wait_until="load")
    page.on("request", lambda req: post_load_requests.append(req.url))

    textarea = page.locator(".complaints-textarea")
    textarea.fill(payload)
    page.locator('[data-action="shred"]').click()

    assert textarea.input_value() == ""
    page.wait_for_selector('.complaints-shredder[data-state="shredded"]', timeout=3000)
    assert page.locator('[data-field="ticket"]').inner_text() == "IDGAF-404"
    assert (
        "heat death of the universe"
        in page.locator('[data-field="eta"]').inner_text().lower()
    )
    assert page_errors == []

    _assert_zero_canary_leak(
        page,
        canary,
        console_messages,
        post_load_requests,
        check_web_storage=False,
    )
    context.close()


def test_empty_input_clear_and_second_complaint(browser, tmp_path: Path) -> None:
    _prepare_harness(tmp_path)

    with _LocalServer(tmp_path) as server:
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(5000)

        console_messages: list[str] = []
        post_load_requests: list[str] = []
        page.on("console", lambda msg: console_messages.append(msg.text))
        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        page.on("request", lambda req: post_load_requests.append(req.url))

        textarea = page.locator(".complaints-textarea")
        shred_btn = page.locator('[data-action="shred"]')
        receipt = page.locator('[data-receipt="true"]')
        status = page.locator(".complaints-status")

        # Empty submission should warn without shredding.
        shred_btn.click()
        assert textarea.get_attribute("aria-invalid") == "true"
        assert "nothing to shred" in status.inner_text().lower()
        assert receipt.is_hidden()
        assert page.evaluate("window.__shredEvents") == []

        # Whitespace-only input also rejected cleanly.
        textarea.fill("   \n\t   ")
        shred_btn.click()
        assert textarea.input_value() == ""
        assert textarea.get_attribute("aria-invalid") == "true"
        assert receipt.is_hidden()

        # Clear Desk discards without shredding.
        clear_canary = "CANARY_CLEAR_3333"
        textarea.fill(clear_canary)
        page.locator('[data-action="clear"]').click()
        assert textarea.input_value() == ""
        assert receipt.is_hidden()
        _assert_zero_canary_leak(
            page, clear_canary, console_messages, post_load_requests
        )

        # First complaint.
        canary_1 = "CANARY_FIRST_1111"
        textarea.fill(f"{canary_1} too many announcements")
        shred_btn.click()
        page.wait_for_selector(
            '.complaints-shredder[data-state="shredded"]', timeout=3000
        )
        assert page.locator('[data-field="ticket"]').inner_text() == "IDGAF-404"
        assert page.locator('[data-field="count"]').inner_text() == "1"
        _assert_zero_canary_leak(page, canary_1, console_messages, post_load_requests)

        # File Another Complaint button resets stage and focuses textarea.
        page.locator('[data-action="another"]').click()
        assert (
            page.locator(".complaints-shredder").get_attribute("data-state") == "ready"
        )
        assert (
            page.evaluate("document.activeElement.className") == "complaints-textarea"
        )

        # Second complaint with XSS payload.
        canary_2 = "CANARY_SECOND_2222"
        textarea.fill(f"{canary_2} <svg onload=window.__xss=3>")
        shred_btn.click()
        assert textarea.input_value() == ""
        page.wait_for_selector(
            '.complaints-shredder[data-state="shredded"]', timeout=3000
        )
        assert page.locator('[data-field="ticket"]').inner_text() == "IDGAF-404"
        assert page.locator('[data-field="count"]').inner_text() == "2"

        events = page.evaluate("window.__shredEvents")
        assert events == [
            {"shredded": True, "count": 1, "ticketId": "IDGAF-404"},
            {"shredded": True, "count": 2, "ticketId": "IDGAF-404"},
        ]
        _assert_zero_canary_leak(page, canary_1, console_messages, post_load_requests)
        _assert_zero_canary_leak(page, canary_2, console_messages, post_load_requests)
        context.close()


def test_accidental_form_navigation_disabled(browser, tmp_path: Path) -> None:
    _prepare_harness(tmp_path, wrap_in_form=True)
    canary = "CANARY_NO_SUBMIT_4444"

    with _LocalServer(tmp_path) as server:
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(5000)

        console_messages: list[str] = []
        post_load_requests: list[str] = []
        page.on("console", lambda msg: console_messages.append(msg.text))

        start_url = f"{server.base_url}/harness.html"
        page.goto(start_url, wait_until="networkidle")
        page.on("request", lambda req: post_load_requests.append(req.url))

        textarea = page.locator(".complaints-textarea")
        textarea.fill(canary)

        # Attempt programmatic form submit event and verify it is cancelled.
        submit_cancelled = page.evaluate(
            """() => {
              const form = document.getElementById('outer-form');
              const evt = new Event('submit', { bubbles: true, cancelable: true });
              return !form.dispatchEvent(evt);
            }"""
        )
        assert submit_cancelled is True
        assert page.url == start_url

        # Trigger shred via Ctrl+Enter keyboard shortcut inside textarea.
        textarea.focus()
        page.keyboard.press("Control+Enter")
        assert textarea.input_value() == ""
        page.wait_for_selector(
            '.complaints-shredder[data-state="shredded"]', timeout=3000
        )
        assert page.url == start_url

        _assert_zero_canary_leak(page, canary, console_messages, post_load_requests)
        context.close()


def test_reduced_motion_and_keyboard_operability(browser, tmp_path: Path) -> None:
    _prepare_harness(tmp_path)
    canary = "CANARY_REDUCED_5555"

    with _LocalServer(tmp_path) as server:
        context = browser.new_context(reduced_motion="reduce")
        page = context.new_page()
        page.set_default_timeout(5000)

        console_messages: list[str] = []
        post_load_requests: list[str] = []
        page.on("console", lambda msg: console_messages.append(msg.text))
        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        page.on("request", lambda req: post_load_requests.append(req.url))

        textarea = page.locator(".complaints-textarea")
        textarea.focus()
        page.keyboard.type(canary)

        # Tab from textarea to Submit to Shredder button and activate via Enter.
        page.keyboard.press("Tab")
        assert (
            page.evaluate("document.activeElement.getAttribute('data-action')")
            == "shred"
        )
        page.keyboard.press("Enter")

        # Reduced motion must finish instantaneously without waiting on timers.
        assert (
            page.locator(".complaints-shredder").get_attribute("data-state")
            == "shredded"
        )
        assert textarea.input_value() == ""
        assert page.locator('[data-receipt="true"]').is_visible()
        assert page.locator('[data-field="ticket"]').inner_text() == "IDGAF-404"
        status_text = page.locator(".complaints-status").inner_text()
        assert "IDGAF-404" in status_text
        assert "heat death of the universe" in status_text.lower()

        _assert_zero_canary_leak(page, canary, console_messages, post_load_requests)
        context.close()


def test_responsive_no_overflow_all_viewports(browser, tmp_path: Path) -> None:
    _prepare_harness(tmp_path, include_site_style=True)

    with _LocalServer(tmp_path) as server:
        context = browser.new_context(reduced_motion="reduce")
        page = context.new_page()
        page.set_default_timeout(5000)
        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "({ scroll: document.documentElement.scrollWidth, inner: window.innerWidth })"
            )
            assert overflow["scroll"] <= overflow["inner"], (
                f"Horizontal overflow at {width}px before shred: {json.dumps(overflow)}"
            )

        # Shred a complaint so the receipt card is also visible, then re-check all viewports.
        page.locator(".complaints-textarea").fill("Testing responsive receipt layout")
        page.locator('[data-action="shred"]').click()
        assert page.locator('[data-receipt="true"]').is_visible()

        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "({ scroll: document.documentElement.scrollWidth, inner: window.innerWidth })"
            )
            assert overflow["scroll"] <= overflow["inner"], (
                f"Horizontal overflow at {width}px after shred: {json.dumps(overflow)}"
            )

        context.close()
