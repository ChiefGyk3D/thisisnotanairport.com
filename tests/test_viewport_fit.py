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
    pytest.param(1440, 900, id="laptop-1440x900"),
    pytest.param(1920, 920, id="1080p-chrome-1920x920"),
    pytest.param(1920, 1080, id="1080p-full-1920x1080"),
    pytest.param(2560, 1300, id="1440p-chrome-2560x1300"),
    pytest.param(2560, 1440, id="1440p-full-2560x1440"),
]

MOBILE_VIEWPORTS = [
    pytest.param(390, 844, id="mobile-390x844"),
    pytest.param(375, 667, id="mobile-375x667"),
]

HEADER_FIT_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (320, 568),
    (375, 667),
    (390, 844),
    (760, 800),
    (768, 1024),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1920, 840),
    (1920, 920),
    (1920, 1080),
    (2560, 1300),
    (2560, 1440),
)

HEADER_CLIP_CHECK_JS = """async () => {
  await document.fonts.ready;
  const header = document.querySelector('header');
  if (!header) return { missing: ['header'] };
  const hr = header.getBoundingClientRect();
  const selectors = [
    ['div', 'header > div'],
    ['small', 'header small'],
    ['b', 'header small b'],
    ['h1', 'header h1'],
    ['p', 'header p'],
  ];
  const children = {};
  const missing = [];
  for (const [name, sel] of selectors) {
    const el = document.querySelector(sel);
    if (!el) {
      missing.push(sel);
      continue;
    }
    const r = el.getBoundingClientRect();
    children[name] = {
      top: r.top,
      bottom: r.bottom,
      left: r.left,
      right: r.right,
      topGap: r.top - hr.top,
      bottomGap: hr.bottom - r.bottom,
    };
  }
  const imgEl = document.querySelector('header img');
  let img = null;
  if (!imgEl) {
    missing.push('header img');
  } else {
    const ir = imgEl.getBoundingClientRect();
    img = {
      left: ir.left,
      right: ir.right,
      top: ir.top,
      bottom: ir.bottom,
    };
  }
  return {
    missing,
    headerTop: hr.top,
    headerBottom: hr.bottom,
    headerHeight: hr.height,
    children,
    img,
  };
}"""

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


def _assert_header_children_unclipped(
    page, *, engine: str, page_name: str, width: int, height: int
) -> None:
    metrics = page.evaluate(HEADER_CLIP_CHECK_JS)
    assert not metrics["missing"], (
        f"Missing header elements in {engine} {page_name} at {width}x{height}: "
        f"{metrics['missing']}"
    )
    for name, box in metrics["children"].items():
        assert box["top"] >= metrics["headerTop"] + 2, (
            f"Header {name} top clipped in {engine} {page_name} at {width}x{height}: "
            f"topGap={box['topGap']:.2f}px (headerHeight={metrics['headerHeight']:.1f}px)"
        )
        assert box["bottom"] <= metrics["headerBottom"] - 2, (
            f"Header {name} bottom clipped in {engine} {page_name} at {width}x{height}: "
            f"bottomGap={box['bottomGap']:.2f}px (headerHeight={metrics['headerHeight']:.1f}px)"
        )
    div_box = metrics["children"]["div"]
    img_box = metrics["img"]
    assert div_box["right"] <= img_box["left"] + 0.5, (
        f"Header text container overlaps mascot in {engine} {page_name} at {width}x{height}: "
        f"div.right={div_box['right']:.2f}px > img.left={img_box['left']:.2f}px"
    )


def test_header_no_vertical_clipping_chromium() -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            for page_name in ("index.html", "about.html", "404.html"):
                page = browser.new_page()
                errors: list[str] = []
                console_errors: list[str] = []
                page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                page.on(
                    "console",
                    lambda msg, buf=console_errors: (
                        buf.append(msg.text) if msg.type == "error" else None
                    ),
                )
                page.goto(f"{server.base_url}/{page_name}", wait_until="networkidle")
                for width, height in HEADER_FIT_VIEWPORTS:
                    page.set_viewport_size({"width": width, "height": height})
                    _assert_header_children_unclipped(
                        page,
                        engine="chromium",
                        page_name=page_name,
                        width=width,
                        height=height,
                    )
                assert not errors, errors
                assert not console_errors, console_errors
                page.close()
        finally:
            browser.close()


def test_header_no_vertical_clipping_and_desktop_fit_firefox() -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        if not Path(pw.firefox.executable_path).is_file():
            pytest.skip("Playwright Firefox browser not installed")
        browser = pw.firefox.launch(headless=True)

        try:
            for page_name in ("index.html", "about.html", "404.html"):
                page = browser.new_page()
                errors: list[str] = []
                console_errors: list[str] = []
                page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                page.on(
                    "console",
                    lambda msg, buf=console_errors: (
                        buf.append(msg.text) if msg.type == "error" else None
                    ),
                )
                page.goto(f"{server.base_url}/{page_name}", wait_until="networkidle")
                for width, height in HEADER_FIT_VIEWPORTS:
                    page.set_viewport_size({"width": width, "height": height})
                    _assert_header_children_unclipped(
                        page,
                        engine="firefox",
                        page_name=page_name,
                        width=width,
                        height=height,
                    )
                    if page_name == "index.html" and (width, height) in (
                        (1920, 920),
                        (1920, 1080),
                        (2560, 1300),
                        (2560, 1440),
                    ):
                        assert page.evaluate(
                            "document.documentElement.scrollHeight <= window.innerHeight"
                        ), f"Firefox vertical overflow at {width}x{height}"
                        assert page.evaluate(
                            "document.documentElement.scrollWidth <= window.innerWidth"
                        ), f"Firefox horizontal overflow at {width}x{height}"
                assert not errors, errors
                assert not console_errors, console_errors
                page.close()
        finally:
            browser.close()


AUTOPLAY_BLOCK_INIT_SCRIPT = """
(() => {
  window.__allowPlay = false;
  const origPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    if (!window.__allowPlay) {
      return Promise.reject(
        new DOMException('play() blocked by autoplay policy', 'NotAllowedError')
      );
    }
    return origPlay ? origPlay.apply(this, arguments) : Promise.resolve();
  };
  const OrigAudioCtx = window.AudioContext || window.webkitAudioContext;
  if (typeof OrigAudioCtx === 'function') {
    const WrappedAudioCtx = function () {
      const ctx = new OrigAudioCtx();
      try {
        Object.defineProperty(ctx, 'state', {
          configurable: true,
          get: () => (window.__allowPlay ? 'running' : 'suspended'),
        });
      } catch (_err) {}
      const origResume = ctx.resume.bind(ctx);
      ctx.resume = function () {
        if (!window.__allowPlay) {
          return Promise.reject(
            new DOMException('AudioContext blocked', 'NotAllowedError')
          );
        }
        return origResume();
      };
      return ctx;
    };
    window.AudioContext = WrappedAudioCtx;
    window.webkitAudioContext = WrappedAudioCtx;
  }
})();
"""

GATE_SCROLL_VIEWPORTS: tuple[tuple[int, int, str], ...] = (
    (320, 568, "portrait"),
    (375, 667, "portrait"),
    (390, 844, "portrait"),
    (430, 932, "portrait"),
    (568, 320, "landscape"),
    (667, 375, "landscape"),
    (844, 390, "landscape"),
    (768, 1024, "tablet"),
    (1024, 768, "tablet"),
    (1280, 720, "desktop"),
    (1920, 920, "desktop"),
)

DESKTOP_NAV_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (1024, 768),
    (1280, 720),
    (1920, 920),
    (2560, 1440),
)


@pytest.mark.parametrize("engine", ["chromium", "firefox"])
def test_gate_entry_zero_scroll_jump_and_card_positioning(engine: str) -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        if engine == "firefox":
            if not Path(pw.firefox.executable_path).is_file():
                pytest.skip("Playwright Firefox browser not installed")
            browser = pw.firefox.launch(headless=True)
        else:
            browser = pw.chromium.launch(headless=True, args=["--mute-audio"])

        try:
            for width, height, kind in GATE_SCROLL_VIEWPORTS:
                for action in ("enter", "mute"):
                    ctx_kwargs: dict[str, object] = {
                        "viewport": {"width": width, "height": height}
                    }
                    if engine == "chromium" and kind in ("portrait", "landscape"):
                        ctx_kwargs["has_touch"] = True
                    ctx = browser.new_context(**ctx_kwargs)
                    ctx.add_init_script(AUTOPLAY_BLOCK_INIT_SCRIPT)
                    page = ctx.new_page()
                    errors: list[str] = []
                    page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                    page.goto(f"{server.base_url}/index.html", wait_until="load")
                    page.wait_for_function(
                        "() => window.IDGAFTerminal && "
                        "window.IDGAFTerminal.pa.getState().armedForGesture === true"
                    )
                    page.locator("[data-pa-gate-overlay]").wait_for(state="visible")

                    assert page.evaluate("() => window.scrollY") == 0, (
                        f"{engine} initial scrollY != 0 at {width}x{height}"
                    )
                    assert page.evaluate(
                        "() => document.documentElement.scrollWidth <= window.innerWidth"
                    ), f"{engine} horizontal overflow at {width}x{height}"

                    card_metrics = page.evaluate(
                        """() => {
                          const card = document.querySelector('.pa-gate-card');
                          const enterBtn = document.querySelector('[data-pa-gate-action="enter"]');
                          const muteBtn = document.querySelector('[data-pa-gate-action="mute"]');
                          const cr = card.getBoundingClientRect();
                          const er = enterBtn.getBoundingClientRect();
                          const mr = muteBtn.getBoundingClientRect();
                          return {
                            top: cr.top,
                            bottom: cr.bottom,
                            left: cr.left,
                            right: cr.right,
                            scrollHeight: card.scrollHeight,
                            clientHeight: card.clientHeight,
                            enterH: er.height,
                            muteH: mr.height,
                          };
                        }"""
                    )
                    assert card_metrics["enterH"] >= 44, (
                        f"{engine} enter button < 44px at {width}x{height}: {card_metrics}"
                    )
                    assert card_metrics["muteH"] >= 44, (
                        f"{engine} mute button < 44px at {width}x{height}: {card_metrics}"
                    )
                    if kind == "portrait":
                        assert card_metrics["top"] <= height * 0.25, (
                            f"{engine} portrait Gate Entry card not top-anchored at {width}x{height}: {card_metrics}"
                        )
                    elif kind == "landscape":
                        assert card_metrics["bottom"] <= height - 6, (
                            f"{engine} landscape Gate Entry card too tall at {width}x{height}: {card_metrics}"
                        )
                        assert (
                            card_metrics["scrollHeight"]
                            <= card_metrics["clientHeight"] + 1
                        ), (
                            f"{engine} landscape Gate Entry card scrolled internally at {width}x{height}: {card_metrics}"
                        )

                    page.evaluate("() => { window.__allowPlay = true; }")
                    page.click(f'[data-pa-gate-action="{action}"]')
                    page.locator("[data-pa-gate-overlay]").wait_for(state="hidden")
                    page.wait_for_timeout(60)
                    scroll_after = page.evaluate("() => window.scrollY")
                    assert scroll_after == 0, (
                        f"{engine} scrollY jumped to {scroll_after} after gate '{action}' at {width}x{height}"
                    )
                    assert not errors, errors
                    ctx.close()
        finally:
            browser.close()


@pytest.mark.parametrize("engine", ["chromium", "firefox"])
def test_wayfinding_nav_and_boarding_pass_dialog_regression(engine: str) -> None:
    headers = parse_public_headers()
    with _LocalCSPServer(PUBLIC_DIR, headers) as server, sync_playwright() as pw:
        if engine == "firefox":
            if not Path(pw.firefox.executable_path).is_file():
                pytest.skip("Playwright Firefox browser not installed")
            browser = pw.firefox.launch(headless=True)
        else:
            browser = pw.chromium.launch(headless=True, args=["--mute-audio"])

        try:
            # 1. Desktop wayfinding nav: single-row with ZERO horizontal overflow on index.html and about.html.
            for page_name in ("index.html", "about.html"):
                page = browser.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                page.goto(f"{server.base_url}/{page_name}", wait_until="networkidle")
                for width, height in DESKTOP_NAV_VIEWPORTS:
                    page.set_viewport_size({"width": width, "height": height})
                    page.wait_for_timeout(30)
                    nav_metrics = page.evaluate(
                        """async () => {
                          await document.fonts.ready;
                          const navList = document.querySelector('.nav-list');
                          const btns = Array.from(document.querySelectorAll('.nav-btn'));
                          const rows = new Set(btns.map(el => Math.round(el.getBoundingClientRect().top))).size;
                          return {
                            rows,
                            overflow: navList ? Math.max(0, navList.scrollWidth - navList.clientWidth) : -1,
                            pageOverflow: document.documentElement.scrollWidth - window.innerWidth,
                          };
                        }"""
                    )
                    assert nav_metrics["rows"] == 1, (
                        f"{engine} {page_name} nav wrapped at {width}x{height}: {nav_metrics}"
                    )
                    assert nav_metrics["overflow"] == 0, (
                        f"{engine} {page_name} nav clipped ({nav_metrics['overflow']}px) at {width}x{height}"
                    )
                    assert nav_metrics["pageOverflow"] <= 0, (
                        f"{engine} {page_name} page horizontal overflow at {width}x{height}: {nav_metrics}"
                    )
                assert not errors, errors
                page.close()

            # 2. Compact nav strip at 768x1024 tablet and 844x390 landscape (no 3-row 205px dead zone).
            for width, height in ((768, 1024), (844, 390)):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                page.goto(f"{server.base_url}/index.html", wait_until="networkidle")
                compact_nav = page.evaluate(
                    """async () => {
                      await document.fonts.ready;
                      const shell = document.querySelector('#nav-root .nav-shell');
                      const btns = Array.from(document.querySelectorAll('#nav-root .nav-btn'));
                      const rows = new Set(btns.map(el => Math.round(el.getBoundingClientRect().top))).size;
                      return {
                        rows,
                        height: shell ? shell.getBoundingClientRect().height : 0,
                        pageOverflow: document.documentElement.scrollWidth - window.innerWidth,
                      };
                    }"""
                )
                assert compact_nav["rows"] == 1, (
                    f"{engine} nav wrapped at {width}x{height}: {compact_nav}"
                )
                assert compact_nav["height"] <= 105, (
                    f"{engine} nav height {compact_nav['height']}px > 105px at {width}x{height}"
                )
                assert compact_nav["pageOverflow"] <= 0, (
                    f"{engine} page overflow at {width}x{height}: {compact_nav}"
                )
                assert not errors, errors
                page.close()

            # 3. Boarding Pass <dialog> buttons >= 44px and cleanly accessible on 390x844 and 844x390.
            for width, height in ((390, 844), (844, 390)):
                ctx_kwargs = {"viewport": {"width": width, "height": height}}
                if engine == "chromium":
                    ctx_kwargs["has_touch"] = True
                ctx = browser.new_context(**ctx_kwargs)
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda err, buf=errors: buf.append(str(err)))
                page.goto(f"{server.base_url}/index.html", wait_until="networkidle")
                page.wait_for_function(
                    "() => !window.IDGAFTerminal || !window.IDGAFTerminal.pa || "
                    "window.IDGAFTerminal.pa.getState().armedForGesture || "
                    "window.IDGAFTerminal.pa.getState().playCount > 0"
                )
                overlay = page.locator("[data-pa-gate-overlay]")
                if overlay.count() > 0 and overlay.is_visible():
                    page.click('[data-pa-gate-action="mute"]')
                    overlay.wait_for(state="hidden")
                page.click("#leave")
                page.locator("dialog").wait_for(state="visible")
                dlg_metrics = page.evaluate(
                    """() => {
                      const dlg = document.querySelector('dialog');
                      const dr = dlg.getBoundingClientRect();
                      const closeR = document.querySelector('#close').getBoundingClientRect();
                      const printR = document.querySelector('#print').getBoundingClientRect();
                      const exitR = document.querySelector('#exit').getBoundingClientRect();
                      return {
                        open: dlg.open,
                        x: dr.x,
                        y: dr.y,
                        width: dr.width,
                        height: dr.height,
                        scrollWidth: dlg.scrollWidth,
                        clientWidth: dlg.clientWidth,
                        closeW: closeR.width,
                        closeH: closeR.height,
                        printH: printR.height,
                        exitH: exitR.height,
                      };
                    }"""
                )
                assert dlg_metrics["open"] is True
                assert dlg_metrics["scrollWidth"] <= dlg_metrics["clientWidth"] + 1
                assert dlg_metrics["x"] >= 0
                assert dlg_metrics["x"] + dlg_metrics["width"] <= width + 1
                assert dlg_metrics["y"] >= 0
                assert dlg_metrics["y"] + dlg_metrics["height"] <= height + 1
                assert dlg_metrics["closeW"] >= 44 and dlg_metrics["closeH"] >= 44, (
                    f"{engine} #close < 44x44 at {width}x{height}: {dlg_metrics}"
                )
                assert dlg_metrics["printH"] >= 44, (
                    f"{engine} #print < 44px at {width}x{height}: {dlg_metrics}"
                )
                assert dlg_metrics["exitH"] >= 44, (
                    f"{engine} #exit < 44px at {width}x{height}: {dlg_metrics}"
                )
                page.click("#close")
                assert page.locator("dialog").evaluate("el => el.open") is False
                assert not errors, errors
                ctx.close()
        finally:
            browser.close()
