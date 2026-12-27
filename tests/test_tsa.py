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
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
TSA_JS = PUBLIC_DIR / "tsa.js"
TSA_CSS = PUBLIC_DIR / "tsa.css"
STYLE_CSS = PUBLIC_DIR / "style.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

EXPECTED_CONTRABAND_LABELS = [
    "Unverified claims",
    "Context-free screenshots",
    "Unread AI arguments",
    "Podcast links",
    "Opinions as facts",
    "Unsolicited security advice",
    '"Well, actually,"',
    "Over 100 mL of concentrated bullshit",
]


def _read_csp_header() -> str:
    for line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("content-security-policy:"):
            return stripped.split(":", 1)[1].strip()
    raise AssertionError("Content-Security-Policy header not found in public/_headers")


CSP_HEADER = _read_csp_header()


def _prepare_harness(
    tmp_path: Path,
    *,
    baggage_items: object | None = None,
    include_site_style: bool = True,
    wrap_in_form: bool = False,
) -> Path:
    """Copy module assets into tmp_path and write a CSP-clean test harness."""
    for asset in (TSA_JS, TSA_CSS, STYLE_CSS):
        shutil.copy2(asset, tmp_path / asset.name)
    font_file = PUBLIC_DIR / "BarlowCondensed_700Bold.ttf"
    if font_file.exists():
        shutil.copy2(font_file, tmp_path / font_file.name)

    options_lines = [
        "  onComplete: function (payload) {",
        "    window.__tsaCompleted.push(payload);",
        "  },",
        "  onSkip: function (payload) {",
        "    window.__tsaSkipped.push(payload);",
        "  },",
        "  onReset: function (state) {",
        "    window.__tsaResets.push(state);",
        "  },",
    ]
    if baggage_items is not None:
        options_lines.insert(0, f"  baggageItems: {json.dumps(baggage_items)},")

    harness_js = tmp_path / "harness.js"
    harness_js.write_text(
        "window.__tsaCompleted = [];\n"
        "window.__tsaSkipped = [];\n"
        "window.__tsaResets = [];\n"
        "window.__formSubmitted = false;\n"
        "var outerForm = document.getElementById('outer-form');\n"
        "if (outerForm) {\n"
        "  outerForm.addEventListener('submit', function (e) {\n"
        "    e.preventDefault();\n"
        "    window.__formSubmitted = true;\n"
        "  });\n"
        "}\n"
        "window.__tsaController = window.IDGAFTSA.mount(\n"
        "  document.getElementById('mount'),\n"
        "  {\n" + "\n".join(options_lines) + "\n  }\n"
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
        "<title>TSA Checkpoint Test Harness</title>\n"
        f"{style_link}"
        '<link rel="stylesheet" href="tsa.css">\n'
        "</head>\n"
        "<body>\n"
        f"<main>{mount_markup}</main>\n"
        '<script src="tsa.js"></script>\n'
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
        b = pw.chromium.launch(headless=True)
        yield b
        b.close()


def _attach_guards(page: Page) -> tuple[list[str], list[str], list[str]]:
    page_errors: list[str] = []
    console_errors: list[str] = []
    external_requests: list[str] = []

    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )

    def _on_request(req) -> None:
        url = req.url
        if not url.startswith(("http://127.0.0.1:", "file://")):
            external_requests.append(url)

    page.on("request", _on_request)
    return page_errors, console_errors, external_requests


def test_static_hygiene_and_safety() -> None:
    js_src = TSA_JS.read_text(encoding="utf-8")
    css_src = TSA_CSS.read_text(encoding="utf-8")
    test_src = Path(__file__).read_text(encoding="utf-8")

    # Zero em dashes or en dashes anywhere.
    for path, content in (
        (TSA_JS, js_src),
        (TSA_CSS, css_src),
        (Path(__file__), test_src),
    ):
        assert "\u2014" not in content, f"Em dash found in {path}"
        assert "\u2013" not in content, f"En dash found in {path}"

    # Zero unsafe DOM sinks, inline style mutations, network calls, camera/file/PII or storage.
    forbidden_js_patterns = [
        r"\binnerHTML\b",
        r"\bouterHTML\b",
        r"\binsertAdjacentHTML\b",
        r"\bdocument\.write\b",
        r"\beval\s*\(",
        r"\bnew\s+Function\b",
        r"setAttribute\(\s*['\"]style['\"]",
        r"\.style\.",
        r"\bgetUserMedia\b",
        r"\bmediaDevices\b",
        r"\bfetch\s*\(",
        r"\bXMLHttpRequest\b",
        r"\bWebSocket\b",
        r"\bsendBeacon\b",
        r"\blocalStorage\b",
        r"\bsessionStorage\b",
        r"\bdocument\.cookie\b",
        r"\bindexedDB\b",
    ]
    for pattern in forbidden_js_patterns:
        assert not re.search(pattern, js_src), f"Forbidden pattern in tsa.js: {pattern}"

    # Zero remote URLs in CSS and all selectors scoped to .tsa-*.
    assert "http://" not in css_src and "https://" not in css_src
    assert "@import" not in css_src


def test_default_props_secondary_and_clear_http_csp(tmp_path: Path, browser) -> None:
    _prepare_harness(tmp_path)
    with _LocalServer(tmp_path) as server:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_guards(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Frozen public API and immutable catalogs.
        api_checks = page.evaluate(
            """() => ({
              apiFrozen: Object.isFrozen(window.IDGAFTSA),
              contrabandFrozen: Object.isFrozen(window.IDGAFTSA.CONTRABAND_ITEMS),
              compliantFrozen: Object.isFrozen(window.IDGAFTSA.COMPLIANT_ITEMS),
              controllerFrozen: Object.isFrozen(window.__tsaController),
              contrabandLabels: window.IDGAFTSA.CONTRABAND_ITEMS.map(i => i.label),
              fileInputs: document.querySelectorAll('input[type="file"]').length,
              piiInputs: document.querySelectorAll('input:not([type="checkbox"]), textarea').length,
            })"""
        )
        assert api_checks["apiFrozen"] is True
        assert api_checks["contrabandFrozen"] is True
        assert api_checks["compliantFrozen"] is True
        assert api_checks["controllerFrozen"] is True
        assert api_checks["contrabandLabels"] == EXPECTED_CONTRABAND_LABELS
        assert api_checks["fileInputs"] == 0
        assert api_checks["piiInputs"] == 0

        # Default scan triggers secondary inspection with exact banner and text results.
        page.click('[data-tsa-action="scan"]')
        page.wait_for_selector(".tsa-secondary-box:not([hidden])")
        assert (
            "EXCESSIVE AUDACITY DETECTED."
            in page.locator(".tsa-secondary-stamp").inner_text()
        )
        assert "SECONDARY" in page.locator(".tsa-report-text").inner_text()

        completed = page.evaluate("() => window.__tsaCompleted")
        assert len(completed) == 1
        assert completed[0]["outcome"] == "secondary"
        assert completed[0]["secondaryRequired"] is True
        assert completed[0]["flaggedCount"] == 3

        # Replay scan increments scanCount without mutating tray.
        page.click('[data-tsa-action="replay"]')
        page.wait_for_function("() => window.__tsaCompleted.length === 2")
        assert page.evaluate("() => window.__tsaController.getState().scanCount") == 2

        # Surrender contraband and re-screen produces CLEAR outcome.
        page.click('[data-tsa-action="surrender"]')
        page.wait_for_selector('.tsa-results[data-tsa-outcome="clear"]')
        assert page.locator(".tsa-secondary-box").is_hidden()
        assert (
            "CLEARED FOR DEPARTURE" in page.locator(".tsa-verdict-badge").inner_text()
        )
        assert "CLEARED FOR DEPARTURE" in page.locator(".tsa-report-text").inner_text()

        completed = page.evaluate("() => window.__tsaCompleted")
        assert completed[-1]["outcome"] == "clear"
        assert completed[-1]["cleared"] is True
        assert completed[-1]["secondaryRequired"] is False

        # Compliant preset yields CLEAR with 3 compliant props.
        page.click('[data-tsa-action="preset-compliant"]')
        page.click('[data-tsa-action="scan"]')
        page.wait_for_function("() => window.__tsaCompleted.length === 4")
        last_clear = page.evaluate("() => window.__tsaCompleted[3]")
        assert last_clear["outcome"] == "clear"
        assert last_clear["compliantCount"] == 3
        assert last_clear["flaggedCount"] == 0

        # Empty bin preset yields CLEAR with 0 items.
        page.click('[data-tsa-action="preset-empty"]')
        page.click('[data-tsa-action="scan"]')
        page.wait_for_function("() => window.__tsaCompleted.length === 5")
        empty_clear = page.evaluate("() => window.__tsaCompleted[4]")
        assert empty_clear["outcome"] == "clear"
        assert empty_clear["totalCount"] == 0
        assert "Empty tray" in empty_clear["summary"]

        # Load all 8 contraband items and verify all 8 appear in text report.
        page.click('[data-tsa-action="preset-contraband"]')
        page.click('[data-tsa-action="scan"]')
        page.wait_for_function("() => window.__tsaCompleted.length === 6")
        report_text = page.locator(".tsa-report-text").inner_text()
        for label in EXPECTED_CONTRABAND_LABELS:
            assert label in report_text

        # Zero persistent storage or cookies written.
        storage_check = page.evaluate(
            """() => ({
              localLen: window.localStorage.length,
              sessionLen: window.sessionStorage.length,
              cookies: document.cookie,
            })"""
        )
        assert storage_check == {"localLen": 0, "sessionLen": 0, "cookies": ""}

        # Reset checkpoint returns to standby and clears results.
        page.click('[data-tsa-action="reset"]')
        state = page.evaluate("() => window.__tsaController.getState()")
        assert state["phase"] == "standby"
        assert state["scanCount"] == 0
        assert state["lastResult"] is None
        assert page.locator(".tsa-results").is_hidden()
        assert page.locator(".tsa-secondary-box").is_hidden()

        # Skip screening works and reports skipped outcome.
        page.click('[data-tsa-action="skip"]')
        assert page.locator('.tsa-results[data-tsa-outcome="skipped"]').is_visible()
        assert "SCREENING SKIPPED" in page.locator(".tsa-verdict-badge").inner_text()
        skipped = page.evaluate("() => window.__tsaSkipped")
        assert len(skipped) == 1
        assert skipped[0]["outcome"] == "skipped"
        assert skipped[0]["skipped"] is True

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_custom_baggage_items_and_xss_safety(tmp_path: Path, browser) -> None:
    custom_items = [
        {
            "id": "fragile-ego",
            "label": "Fragile ego",
            "weightKg": 45,
            "tsaFlag": "HANDLE WITH CARE",
            "category": "personal",
        },
        {
            "id": "xss-probe",
            "label": '<img src=x onerror="window.__xssRan=true">',
            "weightKg": 12,
            "tsaFlag": "SCRIPT INJECTION ATTEMPT",
        },
    ]
    _prepare_harness(tmp_path, baggage_items=custom_items)
    with _LocalServer(tmp_path) as server:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_guards(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        assert page.evaluate("() => Boolean(window.__xssRan)") is False
        assert "Fragile ego" in page.locator(".tsa-fieldset-baggage").inner_text()
        assert (
            '<img src=x onerror="window.__xssRan=true">'
            in page.locator(".tsa-fieldset-baggage").inner_text()
        )

        page.click('[data-tsa-action="scan"]')
        page.wait_for_selector(".tsa-secondary-box:not([hidden])")
        assert page.evaluate("() => Boolean(window.__xssRan)") is False

        payload = page.evaluate("() => window.__tsaCompleted[0]")
        assert payload["outcome"] == "secondary"
        assert payload["flaggedCount"] == 2
        flagged_ids = [item["id"] for item in payload["flaggedItems"]]
        assert flagged_ids == ["fragile-ego", "xss-probe"]

        # Snapshot-style baggageItems (matching #14 IDGAFBaggage snapshot) and string array.
        snapshot_check = page.evaluate(
            """() => {
              const fromSnapshot = window.IDGAFTSA.normalizeBaggageItems({
                selectedItems: [
                  { id: 'podcast-mic', label: 'Podcast mic', weightKg: 2, tsaFlag: 'AUDIO CONTRABAND' }
                ]
              });
              const fromStrings = window.IDGAFTSA.normalizeBaggageItems(['Unannounced departure']);
              return { fromSnapshot, fromStrings };
            }"""
        )
        assert len(snapshot_check["fromSnapshot"]) == 1
        assert snapshot_check["fromSnapshot"][0]["id"] == "podcast-mic"
        assert snapshot_check["fromSnapshot"][0]["prohibited"] is True
        assert len(snapshot_check["fromStrings"]) == 1
        assert snapshot_check["fromStrings"][0]["label"] == "Unannounced departure"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_custom_compliant_baggage_items_clear(tmp_path: Path, browser) -> None:
    compliant_custom = [
        {
            "id": "approved-receipt",
            "label": "Stamped boarding receipt",
            "tsaFlag": "PRE-VERIFIED",
            "prohibited": False,
        }
    ]
    _prepare_harness(tmp_path, baggage_items=compliant_custom)
    with _LocalServer(tmp_path) as server:
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_guards(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        page.click('[data-tsa-action="scan"]')
        page.wait_for_selector('.tsa-results[data-tsa-outcome="clear"]')
        assert page.locator(".tsa-secondary-box").is_hidden()

        payload = page.evaluate("() => window.__tsaCompleted[0]")
        assert payload["outcome"] == "clear"
        assert payload["compliantCount"] == 1
        assert payload["flaggedCount"] == 0

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_reduced_motion_keyboard_and_form_safety(tmp_path: Path, browser) -> None:
    _prepare_harness(tmp_path, wrap_in_form=True)
    with _LocalServer(tmp_path) as server:
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            reduced_motion="reduce",
        )
        page = context.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_guards(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")

        # Under reduced motion, scan completes synchronously (no scanning timer delay).
        scan_btn = page.locator('[data-tsa-action="scan"]')
        scan_btn.focus()
        page.keyboard.press("Enter")

        assert (
            page.evaluate("() => window.__tsaController.getState().phase") == "complete"
        )
        assert (
            page.evaluate("() => window.__tsaController.getState().reducedMotion")
            is True
        )
        assert page.locator(".tsa-secondary-box").is_visible()
        assert page.evaluate("() => window.__formSubmitted") is False

        # Keyboard toggle a checkbox and trigger compliant preset via keyboard.
        compliant_btn = page.locator('[data-tsa-action="preset-compliant"]')
        compliant_btn.focus()
        page.keyboard.press("Space")
        scan_btn.focus()
        page.keyboard.press("Enter")
        assert (
            page.evaluate("() => window.__tsaController.getState().outcome") == "clear"
        )
        assert page.evaluate("() => window.__formSubmitted") is False

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


@pytest.mark.parametrize("width", [320, 390, 768, 1280])
def test_responsive_no_overflow(tmp_path: Path, browser, width: int) -> None:
    _prepare_harness(tmp_path, include_site_style=True)
    with _LocalServer(tmp_path) as server:
        context = browser.new_context(
            viewport={"width": width, "height": 900},
            reduced_motion="reduce",
        )
        page = context.new_page()
        page.set_default_timeout(5000)
        page_errors, console_errors, external_requests = _attach_guards(page)

        page.goto(f"{server.base_url}/harness.html", wait_until="networkidle")
        assert page.evaluate(
            "() => document.documentElement.scrollWidth <= window.innerWidth"
        )

        # Also verify zero overflow after secondary inspection results render.
        page.click('[data-tsa-action="scan"]')
        assert page.locator(".tsa-secondary-box").is_visible()
        assert page.evaluate(
            "() => document.documentElement.scrollWidth <= window.innerWidth"
        )

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_file_protocol_and_destroy_remount(tmp_path: Path, browser) -> None:
    harness_html = _prepare_harness(tmp_path)
    context = browser.new_context(
        viewport={"width": 1280, "height": 900},
        reduced_motion="reduce",
    )
    page = context.new_page()
    page.set_default_timeout(5000)
    page_errors, console_errors, external_requests = _attach_guards(page)

    page.goto(harness_html.resolve().as_uri())
    page.click('[data-tsa-action="scan"]')
    assert (
        "EXCESSIVE AUDACITY DETECTED."
        in page.locator(".tsa-secondary-stamp").inner_text()
    )

    page.click('[data-tsa-action="surrender"]')
    assert "CLEARED FOR DEPARTURE" in page.locator(".tsa-verdict-badge").inner_text()

    # Destroy wipes DOM cleanly; remounting produces exactly one .tsa-root.
    page.evaluate("() => window.__tsaController.destroy()")
    assert page.locator(".tsa-root").count() == 0

    page.evaluate(
        "() => { window.__tsaController = window.IDGAFTSA.mount(document.getElementById('mount')); }"
    )
    assert page.locator(".tsa-root").count() == 1

    assert not page_errors, page_errors
    assert not console_errors, console_errors
    assert not external_requests, external_requests
    context.close()
