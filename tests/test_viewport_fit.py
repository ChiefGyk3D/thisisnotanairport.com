from __future__ import annotations

import functools
import http.server
import socketserver
import threading
from pathlib import Path
from typing import Self

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
HEADERS_FILE = PUBLIC_DIR / "_headers"

DESKTOP_VIEWPORTS = [
    pytest.param(1920, 920, id="1080p-chrome-1920x920"),
    pytest.param(1920, 1080, id="1080p-full-1920x1080"),
    pytest.param(2560, 1300, id="1440p-chrome-2560x1300"),
    pytest.param(2560, 1440, id="1440p-full-2560x1440"),
]

MOBILE_VIEWPORTS = [
    pytest.param(390, 844, id="mobile-390x844"),
    pytest.param(375, 667, id="mobile-375x667"),
]

LONG_PA_TRANSCRIPT = (
    "Attention all passengers departing on Flight STFU 69 to Fuck Off at Gate F69. "
    "Please finish paragraph eight of your dramatic unfollow announcement before boarding "
    "Group Nine in Economy Minus. Carry-on audacity exceeding 23 kilograms will be gate-checked "
    "directly to Lost & Found, and any remaining complaints will be routed straight into the "
    "terminal paper shredder. Thank you for flying IDGAF Airlines."
)


def parse_public_headers() -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw_line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()
    assert "Content-Security-Policy" in headers
    return headers


class _ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


def _make_csp_handler(directory: Path, response_headers: dict[str, str]):
    class _CSPHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self) -> None:
            for key, value in response_headers.items():
                self.send_header(key, value)
            super().end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return

    return functools.partial(_CSPHandler, directory=str(directory))


class _LocalCSPServer:
    def __init__(self, root: Path, headers: dict[str, str]) -> None:
        self.root = root
        self.headers = headers
        self._server: _ReusableTCPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> Self:
        handler = _make_csp_handler(self.root, self.headers)
        self._server = _ReusableTCPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    @property
    def base_url(self) -> str:
        assert self._server is not None
        port = self._server.server_address[1]
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *args: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)


@pytest.mark.parametrize(("width", "height"), DESKTOP_VIEWPORTS)
def test_desktop_viewports_fit_without_vertical_or_horizontal_scroll(
    width: int, height: int
) -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": width, "height": height})
        errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )

        page.goto(f"{server.base_url}/index.html", wait_until="networkidle")
        page.locator("#rows .row").first.wait_for(state="visible")

        metrics = page.evaluate(
            """() => {
              const docEl = document.documentElement;
              const navBtns = Array.from(document.querySelectorAll('#nav-root .nav-btn'));
              const navRows = new Set(navBtns.map(el => Math.round(el.getBoundingClientRect().top))).size;
              const paRect = document.querySelector('#pa-root').getBoundingClientRect();
              const shareRect = document.querySelector('#share-root').getBoundingClientRect();
              const touchEls = Array.from(document.querySelectorAll(
                '#nav-root .nav-btn, #board-tabs .arrivals-tab, #board-footer #leave, #board-footer .app-secondary-btn, #pa-root .pa-btn, #share-root .share-copy-btn'
              ));
              const minBtnHeight = Math.min(...touchEls.map(el => el.getBoundingClientRect().height));
              return {
                scrollHeight: docEl.scrollHeight,
                innerHeight: window.innerHeight,
                scrollWidth: docEl.scrollWidth,
                innerWidth: window.innerWidth,
                navRows: navRows,
                paTop: paRect.top,
                paLeft: paRect.left,
                shareTop: shareRect.top,
                shareLeft: shareRect.left,
                minBtnHeight: minBtnHeight,
              };
            }"""
        )

        assert metrics["scrollHeight"] <= metrics["innerHeight"], (
            f"Vertical overflow at {width}x{height}: "
            f"scrollHeight={metrics['scrollHeight']} > innerHeight={metrics['innerHeight']}"
        )
        assert metrics["scrollWidth"] <= metrics["innerWidth"], (
            f"Horizontal overflow at {width}x{height}: "
            f"scrollWidth={metrics['scrollWidth']} > innerWidth={metrics['innerWidth']}"
        )
        assert metrics["navRows"] == 1, (
            f"Expected single-row desktop nav at {width}x{height}, got {metrics['navRows']} rows"
        )
        assert abs(metrics["paTop"] - metrics["shareTop"]) <= 2, (
            f"Expected side-by-side PA and Share cards at {width}x{height}: {metrics}"
        )
        assert metrics["shareLeft"] > metrics["paLeft"], (
            f"Expected Share card to the right of PA card at {width}x{height}"
        )
        assert metrics["minBtnHeight"] >= 44, (
            f"Expected >=44px primary buttons at {width}x{height}, got {metrics['minBtnHeight']}"
        )

        # Inject a long PA transcript and verify vertical viewport fit still holds.
        page.evaluate(
            """(text) => {
              const el = document.querySelector('#pa-root .pa-transcript');
              if (el) el.textContent = text;
            }""",
            LONG_PA_TRANSCRIPT,
        )
        long_scroll_height = page.evaluate("document.documentElement.scrollHeight")
        assert long_scroll_height <= height, (
            f"Long PA transcript caused vertical overflow at {width}x{height}: "
            f"{long_scroll_height} > {height}"
        )

        assert not errors, errors
        assert not console_errors, console_errors
        browser.close()


@pytest.mark.parametrize(("width", "height"), MOBILE_VIEWPORTS)
def test_mobile_viewports_zero_horizontal_overflow_and_touch_targets(
    width: int, height: int
) -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": width, "height": height})
        errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )

        page.goto(f"{server.base_url}/index.html", wait_until="networkidle")
        page.locator("#rows .row").first.wait_for(state="visible")

        metrics = page.evaluate(
            """() => {
              const docEl = document.documentElement;
              const navShell = document.querySelector('#nav-root .nav-shell');
              const navBtns = Array.from(document.querySelectorAll('#nav-root .nav-btn'));
              const navRows = new Set(navBtns.map(el => Math.round(el.getBoundingClientRect().top))).size;
              const touchEls = Array.from(document.querySelectorAll(
                '#nav-root .nav-btn, #board-tabs .arrivals-tab, #board-footer #leave, #board-footer .app-secondary-btn, #pa-root .pa-btn, #share-root .share-copy-btn'
              ));
              const minBtnHeight = Math.min(...touchEls.map(el => el.getBoundingClientRect().height));
              return {
                scrollWidth: docEl.scrollWidth,
                innerWidth: window.innerWidth,
                navHeight: navShell ? navShell.getBoundingClientRect().height : 0,
                navRows: navRows,
                minBtnHeight: minBtnHeight,
              };
            }"""
        )

        assert metrics["scrollWidth"] <= metrics["innerWidth"], (
            f"Mobile horizontal overflow at {width}x{height}: {metrics}"
        )
        assert metrics["navRows"] == 1, (
            f"Expected single-row horizontal-scroll mobile nav strip at {width}x{height}, got {metrics['navRows']} rows"
        )
        assert metrics["navHeight"] <= 120, (
            f"Expected compact mobile nav height <=120px, got {metrics['navHeight']}px"
        )
        assert metrics["minBtnHeight"] >= 44, (
            f"Expected >=44px mobile touch targets at {width}x{height}, got {metrics['minBtnHeight']}"
        )

        assert not errors, errors
        assert not console_errors, console_errors
        browser.close()


def test_about_and_attractions_overhead_nav_consistency() -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])

        for width, height in ((1920, 920), (2560, 1300), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height})
            errors: list[str] = []
            page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))

            page.goto(f"{server.base_url}/about.html", wait_until="networkidle")
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            if width >= 1024:
                nav_rows = page.evaluate(
                    "new Set(Array.from(document.querySelectorAll('.nav-btn')).map(el => Math.round(el.getBoundingClientRect().top))).size"
                )
                assert nav_rows == 1
            assert not errors, errors
            page.close()

        # Switching to an attraction wing at 1920x920 preserves zero horizontal overflow.
        page = browser.new_page(viewport={"width": 1920, "height": 920})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(f"{server.base_url}/index.html#section=tsa", wait_until="networkidle")
        page.locator("#nav-stage").wait_for(state="visible")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        assert not errors, errors
        browser.close()


def test_file_protocol_viewport_fit_zero_errors() -> None:
    index_uri = (PUBLIC_DIR / "index.html").resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        page = browser.new_page(viewport={"width": 1920, "height": 920})
        errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )

        page.goto(index_uri, wait_until="load")
        page.locator(".tile i").first.wait_for(state="visible")
        assert page.evaluate(
            "document.documentElement.scrollHeight <= window.innerHeight"
        )
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )

        assert not errors, errors
        assert not console_errors, console_errors
        browser.close()
