from __future__ import annotations

import functools
import http.server
import re
import shutil
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

import pytest
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
HEADERS_FILE = PUBLIC_DIR / "_headers"

KONAMI_KEYS = [
    "ArrowUp",
    "ArrowUp",
    "ArrowDown",
    "ArrowDown",
    "ArrowLeft",
    "ArrowRight",
    "ArrowLeft",
    "ArrowRight",
    "b",
    "a",
]

VIEWPORTS = [320, 390, 768, 1280]

HARNESS_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Eggs Harness | ChiefGyk3D International</title>
<link rel="icon" href="tux.png">
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="eggs.css">
</head>
<body>
<main>
<header>
<div><small><b>///</b> CHIEFGYK3D INTERNATIONAL</small>
<h1>THIS IS NOT AN <em>AIRPORT.</em></h1>
<p>There's no need to announce your departure.</p></div>
<img src="tux.png" alt="Renegade Tux giving you the finger">
</header>
<section aria-label="Departures board">
<div class="bar">
<h2>DEPARTURES</h2>
<span class="clock">LOCAL TIME <time></time></span>
<button id="sound" type="button" aria-label="Flap sound" aria-pressed="false">S</button>
</div>
<div class="grid labels"><span>Time</span><span>Flight</span><span>Destination</span><span>Gate</span><span>Status</span></div>
<div id="rows"></div>
<div class="controls"><span id="page"></span><div id="dots"></div>
<button id="prev" type="button" aria-label="Previous flights">Prev</button>
<button id="pause" type="button" aria-label="Pause rotation">II</button>
<button id="next" type="button" aria-label="Next flights">Next</button></div>
</section>
<div id="linux-fixture" data-eggs-linux="true" data-eggs-flight="LNX 001 LINUX /DEV/NULL">
  <span>Flight LNX 001 / Destination LINUX / Gate TUX</span>
</div>
<div id="editable-fixtures">
  <label for="test-input">Input</label>
  <input id="test-input" type="text">
  <label for="test-textarea">Textarea</label>
  <textarea id="test-textarea"></textarea>
  <label for="test-select">Select</label>
  <select id="test-select"><option value="a">A</option><option value="b">B</option></select>
  <div id="test-ce" contenteditable="true" tabindex="0">editable</div>
</div>
<footer><div><strong>Still leaving?</strong> Your boarding pass is ready.</div>
<button id="leave" type="button">Proceed to Fuck Off</button></footer>
</main>
<dialog aria-labelledby="passTitle">
<button id="close" type="button" aria-label="Close">x</button>
<small>CHIEFGYK3D INTERNATIONAL</small><h2 id="passTitle">BOARDING PASS</h2>
<p>ONE WAY / ECONOMY MINUS</p>
<h2 id="dest"></h2><div id="details"></div>
<button id="print" type="button">Print pass</button> <a id="exit" href="index.html">Exit terminal</a>
</dialog>
<script src="flights.js"></script>
<script src="board.js"></script>
<script src="eggs.js"></script>
</body>
</html>
"""


def parse_headers_file(headers_path: Path) -> list[tuple[str, str]]:
    headers: list[tuple[str, str]] = []
    for raw_line in headers_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        name, value = line.split(":", 1)
        headers.append((name.strip(), value.strip()))
    return headers


class _CSPStaticHandler(http.server.SimpleHTTPRequestHandler):
    csp_headers: ClassVar[tuple[tuple[str, str], ...]] = ()

    def end_headers(self) -> None:
        for name, value in self.csp_headers:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


def _build_site_copy(tmp_path: Path) -> Path:
    site_dir = tmp_path / "site"
    shutil.copytree(PUBLIC_DIR, site_dir)
    (site_dir / "harness.html").write_text(HARNESS_HTML, encoding="utf-8")
    return site_dir


@pytest.fixture(scope="module")
def site_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _build_site_copy(tmp_path_factory.mktemp("eggs_site"))


@pytest.fixture(scope="module")
def http_base_url(site_root: Path) -> Iterator[str]:
    parsed = parse_headers_file(HEADERS_FILE)
    handler_cls = type(
        "EggsCSPHandler",
        (_CSPStaticHandler,),
        {"csp_headers": tuple(parsed)},
    )
    handler = functools.partial(handler_cls, directory=str(site_root))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        try:
            yield b
        finally:
            b.close()


def _attach_watchers(page: Page, allowed_origin: str | None) -> dict[str, list[str]]:
    logs: dict[str, list[str]] = {
        "pageerrors": [],
        "console_errors": [],
        "failed_requests": [],
        "external_requests": [],
    }
    page.on("pageerror", lambda exc: logs["pageerrors"].append(str(exc)))
    page.on(
        "console",
        lambda msg: (
            logs["console_errors"].append(msg.text) if msg.type == "error" else None
        ),
    )
    page.on(
        "requestfailed",
        lambda req: logs["failed_requests"].append(f"{req.url}: {req.failure}"),
    )

    def _check_request(req) -> None:
        url = req.url
        if url.startswith(("data:", "blob:")):
            return
        if allowed_origin is None:
            if not url.startswith("file://"):
                logs["external_requests"].append(url)
        elif not url.startswith(allowed_origin):
            logs["external_requests"].append(url)

    page.on("request", _check_request)
    return logs


def _assert_clean_logs(logs: dict[str, list[str]]) -> None:
    assert not logs["pageerrors"], f"Page errors: {logs['pageerrors']}"
    assert not logs["console_errors"], f"Console errors: {logs['console_errors']}"
    assert not logs["failed_requests"], f"Failed requests: {logs['failed_requests']}"
    assert not logs["external_requests"], (
        f"External requests: {logs['external_requests']}"
    )


def test_static_hygiene_security_and_no_em_dashes() -> None:
    eggs_js = (PUBLIC_DIR / "eggs.js").read_text(encoding="utf-8")
    eggs_css = (PUBLIC_DIR / "eggs.css").read_text(encoding="utf-8")
    maint_html = (PUBLIC_DIR / "maintenance.html").read_text(encoding="utf-8")

    for name, content in [
        ("public/eggs.js", eggs_js),
        ("public/eggs.css", eggs_css),
        ("public/maintenance.html", maint_html),
    ]:
        assert "\u2014" not in content, f"Em dash found in {name}"

    forbidden_js = [
        "eval(",
        "new Function",
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "fetch(",
        "XMLHttpRequest",
        "WebSocket",
        "setAttribute('style'",
        'setAttribute("style"',
    ]
    for token in forbidden_js:
        assert token not in eggs_js, f"Forbidden JS pattern {token!r} in eggs.js"

    assert not re.search(r"<script\b", maint_html, re.IGNORECASE)
    assert not re.search(r"<style\b", maint_html, re.IGNORECASE)
    assert not re.search(r"\sstyle\s*=", maint_html, re.IGNORECASE)
    assert not re.search(r"\son[a-z]+\s*=", maint_html, re.IGNORECASE)
    assert not re.search(r"https?://", maint_html, re.IGNORECASE)
    assert not re.search(r"url\(\s*['\"]?https?://", eggs_css, re.IGNORECASE)

    assert (
        "The infrastructure is fine. The users are experiencing difficulties."
        in maint_html
    )
    assert "404" in maint_html
    assert 'href="style.css"' in maint_html
    assert 'href="eggs.css"' in maint_html
    assert 'href="index.html"' in maint_html


def test_api_penguin_clock_arch_shell_and_xss_http_csp(
    browser, http_base_url: str
) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    logs = _attach_watchers(page, http_base_url)

    try:
        resp = page.goto(f"{http_base_url}/harness.html", wait_until="networkidle")
        assert resp is not None and resp.status == 200
        assert "default-src 'self'" in resp.headers.get("content-security-policy", "")

        # Verify frozen window.IDGAFEggs API
        api_check = page.evaluate(
            """() => ({
                frozen: Object.isFrozen(window.IDGAFEggs),
                mount: typeof window.IDGAFEggs.mount,
                openShell: typeof window.IDGAFEggs.openShell,
                triggerPenguin: typeof window.IDGAFEggs.triggerPenguin,
                destroy: typeof window.IDGAFEggs.destroy,
                mounted: window.IDGAFEggs.getState().mounted,
            })"""
        )
        assert api_check == {
            "frozen": True,
            "mount": "function",
            "openShell": "function",
            "triggerPenguin": "function",
            "destroy": "function",
            "mounted": True,
        }

        # Konami penguin mode
        penguin = page.locator('[data-eggs-penguin="true"]')
        assert not penguin.is_visible()
        for key in KONAMI_KEYS:
            page.keyboard.press(key)
        assert penguin.is_visible()
        tux_loaded = page.evaluate(
            """() => {
                const img = document.querySelector('.eggs-penguin-img');
                return Boolean(img && img.complete && img.naturalWidth > 0);
            }"""
        )
        assert tux_loaded, "Local tux.png failed to load in penguin mode"
        page.keyboard.press("Escape")
        assert not penguin.is_visible()

        # Unix clock on 5 repeated taps on .clock
        clock = page.locator(".clock")
        for _ in range(5):
            clock.click()
        unix_clock = page.locator('[data-eggs-unix-clock="true"]')
        assert unix_clock.is_visible()
        epoch_text = unix_clock.inner_text().strip()
        assert epoch_text.isdigit()
        assert abs(int(epoch_text) - int(time.time())) < 10
        # Ensure board.js 1s tick does not clobber Unix clock
        page.wait_for_timeout(1200)
        assert unix_clock.is_visible()
        assert unix_clock.inner_text().strip().isdigit()
        # 5 more taps restores local time
        for _ in range(5):
            clock.click()
        assert unix_clock.count() == 0
        assert page.locator("time").is_visible()

        # "I use Arch BTW" on Linux flight click
        arch_banner = page.locator('[data-eggs-arch="true"]')
        assert not arch_banner.is_visible()
        page.locator("#linux-fixture").click()
        assert arch_banner.is_visible()
        assert "I use Arch BTW." in arch_banner.inner_text()
        page.keyboard.press("Escape")
        assert not arch_banner.is_visible()

        # Accessible alternate triggers in drawer + Escape focus return
        launcher = page.locator('[data-eggs-launcher="true"]')
        launcher.click()
        assert launcher.get_attribute("aria-expanded") == "true"

        shell_trigger = page.locator('[data-eggs-action="shell"]')
        shell_trigger.focus()
        shell_trigger.click()

        overlay = page.locator('[data-eggs-shell-overlay="true"]')
        shell_input = page.locator("#eggs-shell-input")
        shell_output = page.locator('[data-eggs-shell-output="true"]')
        assert overlay.is_visible()
        assert page.evaluate("document.activeElement.id") == "eggs-shell-input"

        # Fixed allowlisted commands
        expected_commands = [
            ("help", "ALLOWED COMMANDS"),
            ("status", "The infrastructure is fine."),
            ("whoami", "passenger@idgaf-terminal-01"),
            ("ls", "motd.txt"),
            ("cat", "Usage: cat <file>"),
            ("cat motd.txt", "CHIEFGYK3D INTERNATIONAL"),
            ("cat ../../etc/passwd", "file not found"),
            ("uname", "IDGAF-OS"),
            ("uptime", "up 404 days"),
            ("flights", "ACTIVE DEPARTURE BOARD SNAPSHOT"),
            ("sudo fuckoff", "ONE-WAY ECONOMY MINUS TO FUCK OFF"),
            ("sudo rm -rf /", "not in /etc/sudoers.d/idgaf-airlines"),
            ("constructor", "command not found"),
            ("__proto__", "command not found"),
        ]
        for cmd, expected in expected_commands:
            shell_input.fill(cmd)
            shell_input.press("Enter")
            assert expected in shell_output.inner_text(), (
                f"Missing {expected!r} for {cmd!r}"
            )

        # XSS payload must remain inert plain text
        xss_payload = "<img src=x onerror=window.__xss=1>"
        shell_input.fill(xss_payload)
        shell_input.press("Enter")
        assert xss_payload in shell_output.inner_text()
        xss_state = page.evaluate(
            """() => ({
                xss: window.__xss ?? null,
                injectedImgs: document.querySelectorAll('[data-eggs-shell-output] img').length,
                injectedScripts: document.querySelectorAll('[data-eggs-shell-output] script').length,
            })"""
        )
        assert xss_state == {"xss": None, "injectedImgs": 0, "injectedScripts": 0}

        # Clear command
        shell_input.fill("clear")
        shell_input.press("Enter")
        assert shell_output.inner_text().strip() == ""

        # Escape closes shell and returns focus to trigger button
        page.keyboard.press("Escape")
        assert not overlay.is_visible()
        assert (
            page.evaluate("document.activeElement.getAttribute('data-eggs-action')")
            == "shell"
        )

        # Open via backtick shortcut and close via `exit`
        page.locator("h1").click()
        page.keyboard.press("`")
        assert overlay.is_visible()
        shell_input.fill("exit")
        shell_input.press("Enter")
        assert not overlay.is_visible()

        # Destroy and re-mount cleanly
        page.evaluate("window.IDGAFEggs.destroy()")
        assert page.locator('[data-eggs-dock="true"]').count() == 0
        assert page.locator('[data-eggs-shell-overlay="true"]').count() == 0
        page.evaluate("window.IDGAFEggs.mount()")
        assert page.locator('[data-eggs-dock="true"]').count() == 1
        page.evaluate("window.IDGAFEggs.triggerPenguin()")
        assert page.locator('[data-eggs-penguin="true"]').is_visible()
        page.evaluate("window.IDGAFEggs.reset()")
        assert not page.locator('[data-eggs-penguin="true"]').is_visible()

        _assert_clean_logs(logs)
    finally:
        context.close()


def test_shortcuts_ignored_inside_editable_fields(browser, http_base_url: str) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    logs = _attach_watchers(page, http_base_url)

    try:
        page.goto(f"{http_base_url}/harness.html", wait_until="networkidle")
        overlay = page.locator('[data-eggs-shell-overlay="true"]')
        penguin = page.locator('[data-eggs-penguin="true"]')

        # <input>
        inp = page.locator("#test-input")
        inp.focus()
        page.keyboard.press("`")
        for key in KONAMI_KEYS:
            page.keyboard.press(key)
        assert not overlay.is_visible()
        assert not penguin.is_visible()
        assert "`" in inp.input_value()

        # <textarea>
        ta = page.locator("#test-textarea")
        ta.focus()
        page.keyboard.press("`")
        for key in KONAMI_KEYS:
            page.keyboard.press(key)
        assert not overlay.is_visible()
        assert not penguin.is_visible()
        assert "`" in ta.input_value()

        # <select>
        sel = page.locator("#test-select")
        sel.focus()
        page.keyboard.press("`")
        assert not overlay.is_visible()

        # [contenteditable]
        ce = page.locator("#test-ce")
        ce.click()
        page.keyboard.press("`")
        for key in KONAMI_KEYS:
            page.keyboard.press(key)
        assert not overlay.is_visible()
        assert not penguin.is_visible()

        _assert_clean_logs(logs)
    finally:
        context.close()


def test_reduced_motion_and_responsive_viewports(browser, http_base_url: str) -> None:
    context = browser.new_context(
        viewport={"width": 1280, "height": 900},
        reduced_motion="reduce",
    )
    page = context.new_page()
    logs = _attach_watchers(page, http_base_url)

    try:
        page.goto(f"{http_base_url}/harness.html", wait_until="networkidle")
        page.evaluate("window.IDGAFEggs.triggerPenguin()")
        anim_name = page.evaluate(
            "getComputedStyle(document.querySelector('.eggs-penguin-img')).animationName"
        )
        assert anim_name == "none"

        page.locator('[data-eggs-launcher="true"]').click()

        for width in VIEWPORTS:
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert overflow, f"Harness horizontal overflow at {width}px"

        page.evaluate("window.IDGAFEggs.openShell()")
        for width in VIEWPORTS:
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert overflow, f"Shell horizontal overflow at {width}px"

        _assert_clean_logs(logs)
    finally:
        context.close()


def test_harness_works_over_file_protocol(browser, site_root: Path) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    logs = _attach_watchers(page, allowed_origin=None)

    try:
        page.goto((site_root / "harness.html").resolve().as_uri(), wait_until="load")
        page.evaluate("window.IDGAFEggs.triggerPenguin()")
        assert page.locator('[data-eggs-penguin="true"]').is_visible()
        page.evaluate("window.IDGAFEggs.openShell()")
        shell_input = page.locator("#eggs-shell-input")
        shell_input.fill("sudo fuckoff")
        shell_input.press("Enter")
        assert (
            "ONE-WAY ECONOMY MINUS TO FUCK OFF"
            in page.locator('[data-eggs-shell-output="true"]').inner_text()
        )
        _assert_clean_logs(logs)
    finally:
        context.close()


@pytest.mark.parametrize("mode", ["http", "file"])
def test_maintenance_page_http_and_file(
    browser, http_base_url: str, site_root: Path, mode: str
) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    allowed_origin = http_base_url if mode == "http" else None
    logs = _attach_watchers(page, allowed_origin=allowed_origin)

    try:
        if mode == "http":
            url = f"{http_base_url}/maintenance.html"
        else:
            url = (site_root / "maintenance.html").resolve().as_uri()

        resp = page.goto(url, wait_until="load")
        if mode == "http":
            assert resp is not None and resp.status == 200
            assert "default-src 'self'" in resp.headers.get(
                "content-security-policy", ""
            )

        body_text = page.locator("main").inner_text()
        assert (
            "The infrastructure is fine. The users are experiencing difficulties."
            in body_text
        )

        tux_ok = page.evaluate(
            """() => {
                const img = document.querySelector('.eggs-maint-tux');
                return Boolean(img && img.complete && img.naturalWidth > 0);
            }"""
        )
        assert tux_ok, f"tux.png failed to load on maintenance.html ({mode})"

        for width in VIEWPORTS:
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            ), f"maintenance.html horizontal overflow at {width}px ({mode})"

        # Return link navigates cleanly back to the departures board
        back_link = page.locator('a[href="index.html"]')
        assert back_link.is_visible()
        back_link.click()
        page.wait_for_load_state("load")
        assert "THIS IS NOT AN AIRPORT." in page.locator("h1").inner_text()

        _assert_clean_logs(logs)
    finally:
        context.close()
