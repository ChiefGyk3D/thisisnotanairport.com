from __future__ import annotations

import functools
import http.server
import re
import shutil
import threading
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
POSTERS_DIR = PUBLIC_DIR / "posters"

REQUIRED_SPONSORS = (
    "BetterHelpDesk",
    "OnlyVLANs",
    "NordVenting",
    "LinkedOut",
    "CrowdStrife",
    "Dunning-Kruger University",
    "Emotional Support VPN",
    "Spiritually Bankrupt",
    "Gate Spring",
    "Milk Run Airways",
    "GrassPass",
    "Bagabond",
    "Rackonomics",
    "Oy Vey Airways",
    "Mic Check Rentals",
)

EXPECTED_SVGS = (
    "onlyvlans.svg",
    "nordventing.svg",
    "betterhelpdesk.svg",
    "linkedout.svg",
    "crowdstrife.svg",
    "dunning-kruger-u.svg",
    "emotional-support-vpn.svg",
    "spiritually-bankrupt.svg",
    "gate-spring.svg",
    "milk-run.svg",
    "grass-pass.svg",
    "bagabond.svg",
    "rackonomics.svg",
    "oy-vey-airways.svg",
    "mic-check.svg",
)

SVG_NS = "{http://www.w3.org/2000/svg}"
STRICT_CSP = (
    "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
)


class _StrictCSPHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Content-Security-Policy", STRICT_CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


def _build_harness_site(tmp_path: Path, interval_ms: int = 400) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    shutil.copytree(POSTERS_DIR, site / "posters", dirs_exist_ok=True)
    for asset in (
        "sponsors.css",
        "sponsors.js",
        "style.css",
        "BarlowCondensed_700Bold.ttf",
    ):
        src = PUBLIC_DIR / asset
        if src.exists():
            shutil.copy2(src, site / asset)

    (site / "harness.js").write_text(
        f"""(function () {{
  'use strict';
  var host = document.getElementById('poster-slot');
  window.__sponsorsCtrl = window.IDGAFSponsors.mount(host, {{ intervalMs: {interval_ms} }});
}})();
""",
        encoding="utf-8",
    )

    (site / "harness.html").write_text(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Parody Sponsors Test Harness</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="sponsors.css">
</head>
<body>
  <main>
    <div id="poster-slot"></div>
  </main>
  <script src="sponsors.js"></script>
  <script src="harness.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )
    return site


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture
def http_harness(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    site = _build_harness_site(tmp_path, interval_ms=400)
    handler = functools.partial(_StrictCSPHandler, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}", site
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_svg_assets_exist_valid_and_hygienic() -> None:
    svg_files = sorted(p.name for p in POSTERS_DIR.glob("*.svg"))
    assert len(svg_files) == len(EXPECTED_SVGS)
    assert set(svg_files) == set(EXPECTED_SVGS)

    remote_url_re = re.compile(r"(?:https?:)?//[a-z0-9]", re.IGNORECASE)
    remote_css_url_re = re.compile(r"url\(\s*['\"]?[^#)'\"\s]", re.IGNORECASE)

    for filename in EXPECTED_SVGS:
        svg_path = POSTERS_DIR / filename
        raw = svg_path.read_text(encoding="utf-8")
        assert len(raw.encode("utf-8")) < 16384, f"{filename} exceeds 16 KB"
        assert "\u2014" not in raw, f"Em dash found in {filename}"
        assert "\u2013" not in raw, f"En dash found in {filename}"

        # Strip only the standard XML namespace before checking external URLs.
        stripped = raw.replace('xmlns="http://www.w3.org/2000/svg"', "")
        assert not remote_url_re.search(stripped), f"External URL found in {filename}"
        assert "@import" not in stripped.lower(), f"@import found in {filename}"
        assert not remote_css_url_re.search(stripped), f"Remote url() in {filename}"

        root = ET.fromstring(raw)
        assert root.tag == f"{SVG_NS}svg"
        assert root.get("viewBox") == "0 0 800 450"
        assert root.get("width") == "800"
        assert root.get("height") == "450"

        for elem in root.iter():
            local_tag = elem.tag.split("}", 1)[-1].lower()
            assert local_tag not in {"script", "style", "foreignobject"}, (
                f"Disallowed tag <{local_tag}> in {filename}"
            )
            for attr_name, attr_val in elem.attrib.items():
                attr_local = attr_name.split("}", 1)[-1].lower()
                assert not attr_local.startswith("on"), (
                    f"Event handler attribute {attr_name} in {filename}"
                )
                assert attr_local != "style", f"Inline style attribute in {filename}"
                if attr_local in {"href", "src"}:
                    assert attr_val.startswith("#"), (
                        f"External {attr_name}={attr_val} in {filename}"
                    )


def test_module_files_no_em_or_en_dashes() -> None:
    for rel in ("sponsors.js", "sponsors.css"):
        text = (PUBLIC_DIR / rel).read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Em dash found in public/{rel}"
        assert "\u2013" not in text, f"En dash found in public/{rel}"


def test_no_easylist_ads_paths_or_selectors_in_public() -> None:
    assert not (PUBLIC_DIR / "ads").exists(), "Legacy public/ads/ dir must be removed"
    assert not (PUBLIC_DIR / "ads.js").exists(), "Legacy public/ads.js must be removed"
    assert not (PUBLIC_DIR / "ads.css").exists(), (
        "Legacy public/ads.css must be removed"
    )

    forbidden_re = re.compile(
        r"(?:/ads\.js|/ads\.css|['\"]ads\.js['\"]|['\"]ads\.css['\"]|/ads/|['\"]ads/|\.ads-[a-z0-9_-]+)"
    )
    for asset in sorted(PUBLIC_DIR.rglob("*")):
        if not asset.is_file() or asset.suffix.lower() not in {
            ".html",
            ".css",
            ".js",
            ".svg",
        }:
            continue
        text = asset.read_text(encoding="utf-8")
        match = forbidden_re.search(text)
        assert match is None, (
            f"EasyList-triggering pattern {match.group(0)!r} found in "
            f"{asset.relative_to(PUBLIC_DIR)}"
        )


def _attach_request_and_error_guards(
    page: Page, allowed_prefix: str
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    bad_requests: list[str] = []

    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "console",
        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
    )

    def on_request(req: object) -> None:
        url = getattr(req, "url", "")
        if not url.startswith(allowed_prefix):
            bad_requests.append(url)

    page.on("request", on_request)
    return errors, bad_requests


def test_http_carousel_controls_layout_and_accessibility(
    browser: Browser, http_harness: tuple[str, Path]
) -> None:
    base_url, _ = http_harness
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    errors, bad_requests = _attach_request_and_error_guards(page, base_url)
    page.set_default_timeout(5000)

    try:
        page.goto(f"{base_url}/harness.html", wait_until="networkidle")

        sponsors = page.evaluate("window.IDGAFSponsors.POSTERS.map(p => p.sponsor)")
        assert len(sponsors) == len(EXPECTED_SVGS)
        assert set(sponsors) == set(REQUIRED_SPONSORS)

        onlyvlans = page.evaluate(
            "window.IDGAFSponsors.POSTERS.find(p => p.sponsor === 'OnlyVLANs').tagline"
        )
        assert "Exclusive content. Strictly segmented." in onlyvlans

        # Clear parody label and zero outbound links inside sponsor module.
        badge_text = page.locator(".poster-badge").inner_text()
        assert "PARODY ADVERTISEMENT" in badge_text.upper()
        assert page.locator(".poster-module a").count() == 0
        assert page.locator(".poster-slide[data-poster-id]").count() == len(
            EXPECTED_SVGS
        )

        # Verify all 15 images loaded cleanly as 800x450 local SVGs.
        img_metrics = page.evaluate(
            """() => Array.from(document.querySelectorAll('.poster-img')).map(img => ({
                complete: img.complete,
                naturalWidth: img.naturalWidth,
                naturalHeight: img.naturalHeight,
                width: img.getBoundingClientRect().width,
                height: img.getBoundingClientRect().height
            }))"""
        )
        assert len(img_metrics) == len(EXPECTED_SVGS)
        for metric in img_metrics:
            assert metric["complete"] is True
            assert metric["naturalWidth"] == 800
            assert metric["naturalHeight"] == 450
            assert metric["width"] > 0
            assert metric["height"] > 0

        # Auto-rotation advances when unpaused.
        page.wait_for_function(
            "window.__sponsorsCtrl.getState().index > 0", timeout=3000
        )

        # Pause stops rotation.
        pause_btn = page.get_by_role("button", name="Pause parody poster rotation")
        pause_btn.click()
        assert page.evaluate("window.__sponsorsCtrl.getState().paused") is True
        idx_paused = page.evaluate("window.__sponsorsCtrl.getState().index")
        page.wait_for_timeout(700)
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == idx_paused

        # Next / Prev controls work.
        page.get_by_role("button", name="Next parody poster").click()
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == (
            idx_paused + 1
        ) % len(EXPECTED_SVGS)
        page.get_by_role("button", name="Previous parody poster").click()
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == idx_paused

        # Keyboard navigation inside the region.
        page.locator(".poster-btn").first.focus()
        page.keyboard.press("End")
        assert (
            page.evaluate("window.__sponsorsCtrl.getState().index")
            == len(EXPECTED_SVGS) - 1
        )
        page.keyboard.press("Home")
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == 0
        page.keyboard.press("ArrowRight")
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == 1
        page.keyboard.press("ArrowLeft")
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == 0

        # Responsive overflow and zero layout shift across all slides.
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            heights: list[float] = []
            for idx in range(len(EXPECTED_SVGS)):
                page.evaluate(f"window.__sponsorsCtrl.goTo({idx})")
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth > window.innerWidth"
                )
                assert not overflow, f"Horizontal overflow in carousel at {width}px"
                box = page.locator(".poster-module").bounding_box()
                assert box is not None and box["height"] > 0
                heights.append(box["height"])
            assert max(heights) - min(heights) <= 1.0, (
                f"Layout shift detected at {width}px: {heights}"
            )

        # Gallery wall view shows all 15 posters with non-zero boxes and zero overflow.
        page.get_by_role("button", name=f"All {len(EXPECTED_SVGS)} posters").click()
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > window.innerWidth"
            )
            assert not overflow, f"Horizontal overflow in wall view at {width}px"
        visible_boxes = page.evaluate(
            """() => Array.from(document.querySelectorAll('.poster-slide')).map(el => {
                const style = getComputedStyle(el);
                const rect = el.getBoundingClientRect();
                return {
                    visibility: style.visibility,
                    width: rect.width,
                    height: rect.height
                };
            })"""
        )
        assert len(visible_boxes) == len(EXPECTED_SVGS)
        for box in visible_boxes:
            assert box["visibility"] == "visible"
            assert box["width"] > 0
            assert box["height"] > 0

        # Resume and verify visibilitychange pauses when tab is hidden.
        page.get_by_role("button", name="Single billboard").click()
        page.get_by_role("button", name="Resume parody poster rotation").click()
        assert page.evaluate("window.__sponsorsCtrl.getState().timerArmed") is True
        page.evaluate(
            """() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert page.evaluate("window.__sponsorsCtrl.getState().timerArmed") is False
        page.evaluate(
            """() => {
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert page.evaluate("window.__sponsorsCtrl.getState().timerArmed") is True

        # Destroy cleans up DOM cleanly.
        page.evaluate("window.__sponsorsCtrl.destroy()")
        assert page.locator(".poster-module").count() == 0

        assert not bad_requests, f"External requests detected: {bad_requests}"
        assert not errors, f"Console or page errors detected: {errors}"
    finally:
        context.close()


def test_reduced_motion_starts_paused(
    browser: Browser, http_harness: tuple[str, Path]
) -> None:
    base_url, _ = http_harness
    context = browser.new_context(
        viewport={"width": 1280, "height": 900},
        reduced_motion="reduce",
    )
    page = context.new_page()
    errors, bad_requests = _attach_request_and_error_guards(page, base_url)
    page.set_default_timeout(5000)

    try:
        page.goto(f"{base_url}/harness.html", wait_until="networkidle")
        state = page.evaluate("window.__sponsorsCtrl.getState()")
        assert state["reducedMotion"] is True
        assert state["paused"] is True
        assert state["timerArmed"] is False
        assert (
            "REDUCED MOTION" in page.locator(".poster-state-note").inner_text().upper()
        )

        page.wait_for_timeout(700)
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == 0
        assert not bad_requests, f"External requests detected: {bad_requests}"
        assert not errors, f"Console or page errors detected: {errors}"
    finally:
        context.close()


def test_file_protocol_works_offline(browser: Browser, tmp_path: Path) -> None:
    site = _build_harness_site(tmp_path, interval_ms=500)
    file_uri = (site / "harness.html").resolve().as_uri()
    file_prefix = site.resolve().as_uri()

    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    errors, bad_requests = _attach_request_and_error_guards(page, file_prefix)
    page.set_default_timeout(5000)

    try:
        page.goto(file_uri, wait_until="load")
        assert page.evaluate("window.IDGAFSponsors.POSTERS.length") == len(
            EXPECTED_SVGS
        )
        assert page.locator(".poster-badge").is_visible()

        loaded = page.evaluate(
            """() => Array.from(document.querySelectorAll('.poster-img')).every(
                img => img.complete && img.naturalWidth === 800 && img.naturalHeight === 450
            )"""
        )
        assert loaded is True

        page.get_by_role("button", name="Next parody poster").click()
        assert page.evaluate("window.__sponsorsCtrl.getState().index") == 1
        assert not bad_requests, f"Unexpected requests under file://: {bad_requests}"
        assert not errors, f"Errors under file://: {errors}"
    finally:
        context.close()
