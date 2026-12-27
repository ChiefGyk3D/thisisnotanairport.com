"""Playwright tests for the Exit terminal link and boarding pass dialog."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from playwright.sync_api import Page, Route, sync_playwright

PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
EXPECTED_EXIT_URL = "https://github.com/ChiefGyk3D"


class QuietStaticHandler(SimpleHTTPRequestHandler):
    """Serve static files from public/ without noisy access logs."""

    def log_message(self, format: str, *args: object) -> None:
        return


@contextmanager
def local_static_server(directory: Path = PUBLIC_DIR) -> Iterator[str]:
    """Serve the static site on an ephemeral localhost port."""
    handler = partial(QuietStaticHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}/index.html"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _verify_boarding_pass_and_exit_link(page: Page, start_url: str) -> None:
    """Verify boarding pass stay-on-site flows and keyboard activation of #exit."""
    page_errors: list[str] = []
    external_requests: list[str] = []
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.set_default_timeout(5000)

    def intercept_external(route: Route) -> None:
        url = route.request.url
        parsed = urlparse(url)
        if parsed.scheme in {"http", "https"} and parsed.hostname not in {
            "127.0.0.1",
            "localhost",
        }:
            external_requests.append(url)
            route.fulfill(
                status=200,
                content_type="text/html",
                body="<!doctype html><title>Stub Exit</title><p>Intercepted</p>",
            )
            return
        route.continue_()

    page.route("**/*", intercept_external)
    page.goto(start_url)
    gate_overlay = page.locator("[data-pa-gate-overlay]")
    if gate_overlay.count() > 0 and gate_overlay.is_visible():
        page.click('[data-pa-gate-action="enter"]')
    initial_url = page.url

    # Verify configured EXIT_URL is the expected HTTPS GitHub profile.
    exit_url_js = page.evaluate("EXIT_URL")
    assert exit_url_js == EXPECTED_EXIT_URL
    parsed_exit = urlparse(exit_url_js)
    assert parsed_exit.scheme == "https"
    assert parsed_exit.netloc == "github.com"

    # Opening the boarding pass stays on the site.
    page.click("#leave")
    assert page.eval_on_selector("dialog", "el => el.open") is True
    assert page.url == initial_url

    # Clicking #print invokes window.print() and stays on the site.
    page.evaluate(
        """() => {
            window.__printCalls = 0;
            window.print = () => {
                window.__printCalls += 1;
            };
        }"""
    )
    page.click("#print")
    assert page.evaluate("window.__printCalls") == 1
    assert page.eval_on_selector("dialog", "el => el.open") is True
    assert page.url == initial_url

    # Closing via Escape stays on the site.
    page.keyboard.press("Escape")
    assert page.eval_on_selector("dialog", "el => el.open") is False
    assert page.url == initial_url

    # Reopening and closing via #close stays on the site.
    page.click("#leave")
    assert page.eval_on_selector("dialog", "el => el.open") is True
    page.click("#close")
    assert page.eval_on_selector("dialog", "el => el.open") is False
    assert page.url == initial_url

    # No external network requests should occur before activating #exit.
    assert external_requests == []

    # Reopen and verify #exit href, HTTPS scheme, keyboard focusability, and Enter activation.
    page.click("#leave")
    assert page.eval_on_selector("dialog", "el => el.open") is True

    exit_link = page.locator("#exit")
    href_attr = exit_link.get_attribute("href")
    href_prop = page.eval_on_selector("#exit", "el => el.href")
    assert href_attr == EXPECTED_EXIT_URL
    assert href_prop == EXPECTED_EXIT_URL
    assert href_prop.startswith("https://")

    # Verify keyboard Tab navigation reaches #exit inside the modal dialog.
    focused_ids: list[str] = []
    for _ in range(5):
        active_id = page.evaluate(
            "document.activeElement ? document.activeElement.id : ''"
        )
        focused_ids.append(active_id)
        if active_id == "exit":
            break
        page.keyboard.press("Tab")
    assert focused_ids[-1] == "exit", (
        f"Failed to focus #exit via Tab; saw {focused_ids}"
    )

    with page.expect_navigation(url=EXPECTED_EXIT_URL):
        page.keyboard.press("Enter")

    assert external_requests == [EXPECTED_EXIT_URL]
    assert page.url == EXPECTED_EXIT_URL
    assert not page_errors, f"Unexpected page errors: {page_errors}"


def test_exit_link_over_local_http() -> None:
    """Verify Exit terminal behavior when served over local HTTP."""
    with local_static_server() as base_url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            _verify_boarding_pass_and_exit_link(page, base_url)
        finally:
            browser.close()


def test_exit_link_over_file_uri() -> None:
    """Verify Exit terminal behavior when opened directly via file://."""
    file_url = (PUBLIC_DIR / "index.html").resolve().as_uri()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            _verify_boarding_pass_and_exit_link(page, file_url)
        finally:
            browser.close()


if __name__ == "__main__":
    test_exit_link_over_local_http()
    test_exit_link_over_file_uri()
    print("Exit terminal link tests passed (HTTP and file://).")
