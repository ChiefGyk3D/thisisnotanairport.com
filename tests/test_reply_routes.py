"""Verification and Playwright tests for scripted reply routes (#18)."""

from __future__ import annotations

import functools
import http.server
import json
import re
import socketserver
import subprocess
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import build_reply_routes as br

DATA_PATH = REPO_ROOT / "data" / "reply-routes.json"
PUBLIC_DIR = REPO_ROOT / "public"
DOCS_PATH = REPO_ROOT / "docs" / "reply-routes.md"
GENERATOR_PATH = REPO_ROOT / "scripts" / "build_reply_routes.py"
HEADERS_PATH = PUBLIC_DIR / "_headers"

EXPECTED_SLUGS = [
    "unfollow",
    "fuckoff",
    "nobodyasked",
    "cope",
    "skillissue",
    "touchgrass",
    "actually",
    "archbtw",
    "ai",
    "404",
]


class _RouteHTMLInspector(HTMLParser):
    """Parse generated HTML to inspect metadata, links, scripts, and CSP compliance."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: list[str] = []
        self.in_script = False
        self.script_bodies: list[str] = []
        self.meta_by_name: dict[str, str] = {}
        self.meta_by_prop: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.anchors: list[dict[str, str]] = []
        self.scripts: list[dict[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.style_tags = 0
        self.inline_style_attrs: list[str] = []
        self.event_handler_attrs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        for key in attr_map:
            if key == "style":
                self.inline_style_attrs.append(tag)
            if key.startswith("on"):
                self.event_handler_attrs.append(f"{tag}.{key}")

        low = tag.lower()
        if low == "title":
            self.in_title = True
        elif low == "style":
            self.style_tags += 1
        elif low == "meta":
            if "name" in attr_map and "content" in attr_map:
                self.meta_by_name[attr_map["name"]] = attr_map["content"]
            if "property" in attr_map and "content" in attr_map:
                self.meta_by_prop[attr_map["property"]] = attr_map["content"]
        elif low == "link":
            self.links.append(attr_map)
        elif low == "a":
            self.anchors.append(attr_map)
        elif low == "script":
            self.scripts.append(attr_map)
            self.in_script = True
        elif low == "img":
            self.images.append(attr_map)

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low == "title":
            self.in_title = False
        elif low == "script":
            self.in_script = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.in_script:
            self.script_bodies.append(data)

    @property
    def title(self) -> str:
        return "".join(self.title_parts).strip()


def _parse_headers_file() -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in HEADERS_PATH.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped == "/*" or stripped.startswith("#"):
            continue
        if ":" in stripped:
            name, value = stripped.split(":", 1)
            headers[name.strip()] = value.strip()
    return headers


class _PagesHandler(http.server.SimpleHTTPRequestHandler):
    """Serve public/ with _headers CSP and Cloudflare Pages clean-URL resolution."""

    security_headers: ClassVar[dict[str, str]] = {}

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def end_headers(self) -> None:
        for name, value in self.security_headers.items():
            self.send_header(name, value)
        super().end_headers()

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        clean_path = parsed.path
        root = Path(str(self.directory))

        # Simulate Cloudflare Pages serving /<slug> directly from public/<slug>/index.html
        # without requiring a trailing slash, while unknown paths return a real HTTP 404.
        if clean_path != "/" and not clean_path.endswith("/"):
            candidate_dir = (root / clean_path.lstrip("/")).resolve()
            if (
                root.resolve() in candidate_dir.parents
                and candidate_dir.is_dir()
                and (candidate_dir / "index.html").is_file()
            ):
                self.path = f"{clean_path}/index.html"
                if parsed.query:
                    self.path = f"{self.path}?{parsed.query}"
        super().do_GET()


class _ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


@pytest.fixture(scope="module")
def pages_server() -> Any:
    """Start a local HTTP server mimicking Cloudflare Pages clean URLs + _headers CSP."""
    sec_headers = _parse_headers_file()
    assert "Content-Security-Policy" in sec_headers

    class BoundHandler(_PagesHandler):
        security_headers = sec_headers

    handler = functools.partial(BoundHandler, directory=str(PUBLIC_DIR))
    server = _ThreadedServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_manifest_docs_and_static_assets_hygiene() -> None:
    """Verify schema, zero em/en dashes, /ai destination, and privacy-safe JS."""
    for path in (
        DATA_PATH,
        DOCS_PATH,
        PUBLIC_DIR / "route.css",
        PUBLIC_DIR / "route.js",
        GENERATOR_PATH,
    ):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Em dash found in {path}"
        assert "\u2013" not in text, f"En dash found in {path}"

    manifest = br.load_manifest(DATA_PATH)
    assert br.validate_manifest(manifest) == []
    routes = manifest["routes"]
    assert [r["slug"] for r in routes] == EXPECTED_SLUGS

    by_slug = {r["slug"]: r for r in routes}
    assert by_slug["ai"]["fullDestination"] == "Artificial Incompetence International"
    assert "Artificial Incompetence International" in by_slug["ai"]["title"]

    doc_text = DOCS_PATH.read_text(encoding="utf-8")
    for route in routes:
        assert route["path"] in doc_text
        assert route["scheduleId"] in doc_text
        assert route["flight"] in doc_text
        assert route["punchline"] in doc_text
        assert route["announcement"] in doc_text

    # Privacy and DOM-XSS invariant: route.js must never read URL params/hash or use innerHTML.
    route_js = (PUBLIC_DIR / "route.js").read_text(encoding="utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "location.search",
        "URLSearchParams",
        "location.hash",
        "document.URL",
        "document.referrer",
    ):
        assert forbidden not in route_js, (
            f"Forbidden token {forbidden!r} in public/route.js"
        )

    # Zero external URLs in route.css.
    route_css = (PUBLIC_DIR / "route.css").read_text(encoding="utf-8")
    assert "http://" not in route_css and "https://" not in route_css


def test_cli_check_and_tmp_drift_detection(tmp_path: Path) -> None:
    """Verify --check passes on shipped pages and detects drift in a temp copy."""
    proc = subprocess.run(
        [sys.executable, str(GENERATOR_PATH), "--check"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK: verified 10 reply route page(s)" in proc.stdout

    write_proc = subprocess.run(
        [
            sys.executable,
            str(GENERATOR_PATH),
            "--write",
            "--output-dir",
            str(tmp_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert write_proc.returncode == 0, write_proc.stderr

    for slug in EXPECTED_SLUGS:
        assert (tmp_path / slug / "index.html").read_text(encoding="utf-8") == (
            PUBLIC_DIR / slug / "index.html"
        ).read_text(encoding="utf-8")

    # Seed drift in one file and confirm --check fails non-zero.
    drifted = tmp_path / "ai" / "index.html"
    drifted.write_text(
        drifted.read_text(encoding="utf-8") + "<!-- drift -->\n", encoding="utf-8"
    )
    drift_proc = subprocess.run(
        [
            sys.executable,
            str(GENERATOR_PATH),
            "--check",
            "--output-dir",
            str(tmp_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert drift_proc.returncode != 0
    assert "DRIFT:" in drift_proc.stderr


def test_validator_rejects_bad_manifest_inputs(tmp_path: Path) -> None:
    """Confirm strict validation rejects duplicate keys, bad widths, and em dashes."""
    dup_path = tmp_path / "dup.json"
    dup_path.write_text('{"version": 1, "version": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        br.load_manifest(dup_path)

    bad = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    bad["routes"][0]["flight"] = "TOOLONG999"
    bad["routes"][1]["punchline"] = "Bad \u2014 em dash"
    bad["routes"][8]["fullDestination"] = "Wrong Place"
    errs = br.validate_manifest(bad)
    assert any("exceeding max 8" in e for e in errs)
    assert any("em/en dashes are forbidden" in e for e in errs)
    assert any("Artificial Incompetence International" in e for e in errs)


@pytest.mark.parametrize("slug", EXPECTED_SLUGS)
def test_generated_html_metadata_and_strict_csp_compliance(slug: str) -> None:
    """Check canonical, OG, Twitter tags, links, zero inline scripts/styles, zero em dashes."""
    manifest = br.load_manifest(DATA_PATH)
    route = next(r for r in manifest["routes"] if r["slug"] == slug)
    html_path = PUBLIC_DIR / slug / "index.html"
    assert html_path.is_file(), f"Missing generated page: {html_path}"

    raw = html_path.read_text(encoding="utf-8")
    assert "\u2014" not in raw
    assert "\u2013" not in raw
    assert all(ord(ch) < 128 for ch in raw), f"Non-ASCII character in {html_path}"

    parser = _RouteHTMLInspector()
    parser.feed(raw)

    assert parser.title == route["title"]
    assert parser.meta_by_name["description"] == route["description"]

    canonicals = [
        link["href"] for link in parser.links if link.get("rel") == "canonical"
    ]
    assert canonicals == [f"https://thisisnotanairport.com/{slug}"]

    assert parser.meta_by_prop["og:type"] == "website"
    assert parser.meta_by_prop["og:site_name"] == "ChiefGyk3D International"
    assert parser.meta_by_prop["og:title"] == route["title"]
    assert parser.meta_by_prop["og:description"] == route["description"]
    assert parser.meta_by_prop["og:url"] == f"https://thisisnotanairport.com/{slug}"
    assert (
        parser.meta_by_prop["og:image"]
        == f"https://thisisnotanairport.com/og/{slug}.png"
    )
    assert parser.meta_by_prop["og:image:type"] == "image/png"
    assert parser.meta_by_prop["og:image:width"] == "1200"
    assert parser.meta_by_prop["og:image:height"] == "630"
    assert parser.meta_by_prop["og:image:alt"] == route["alt"]

    assert parser.meta_by_name["twitter:card"] == "summary_large_image"
    assert parser.meta_by_name["twitter:title"] == route["title"]
    assert parser.meta_by_name["twitter:description"] == route["description"]
    assert (
        parser.meta_by_name["twitter:image"]
        == f"https://thisisnotanairport.com/og/{slug}.png"
    )
    assert parser.meta_by_name["twitter:image:alt"] == route["alt"]

    # Strict CSP hygiene: zero inline <script>, zero <style>, zero style= or on* attrs.
    assert parser.style_tags == 0
    assert parser.inline_style_attrs == []
    assert parser.event_handler_attrs == []
    assert len(parser.scripts) == 1
    assert parser.scripts[0].get("src") == "../route.js"
    assert "".join(parser.script_bodies).strip() == ""

    # Local assets only (no external runtime dependencies).
    for link in parser.links:
        if link.get("rel") in ("stylesheet", "icon"):
            assert not re.match(r"^https?://", link.get("href", ""))
    for img in parser.images:
        assert img.get("src") == "../tux.png"

    # Terminal links work over both HTTP and file://.
    hrefs = {a.get("href") for a in parser.anchors}
    assert f"../index.html#{route['scheduleId']}" in hrefs
    assert "../index.html" in hrefs

    # Deliberate /404 page is distinct from root 404.html.
    if slug == "404":
        assert "Deliberate Gate 404" in raw
        assert "IDGAF404" in raw
        root_404 = PUBLIC_DIR / "404.html"
        if root_404.is_file():
            assert raw != root_404.read_text(encoding="utf-8")


def test_playwright_all_routes_csp_xss_reload_and_viewports(
    pages_server: str,
) -> None:
    """Verify all 10 routes over HTTP with strict CSP, XSS immunity, reload, and viewports."""
    manifest = br.load_manifest(DATA_PATH)
    routes = manifest["routes"]

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(8000)

        for route in routes:
            slug = route["slug"]
            page_errors: list[str] = []
            console_errors: list[str] = []
            external_requests: list[str] = []
            audio_requests: list[str] = []
            failed_responses: list[str] = []

            def _on_pageerror(err: Any, bucket: list[str] = page_errors) -> None:
                bucket.append(str(err))

            def _on_console(msg: Any, bucket: list[str] = console_errors) -> None:
                if msg.type == "error":
                    bucket.append(msg.text)

            def _on_request(
                req: Any,
                ext: list[str] = external_requests,
                aud: list[str] = audio_requests,
            ) -> None:
                if not req.url.startswith(pages_server):
                    ext.append(req.url)
                if req.resource_type == "media" or "/audio/" in req.url:
                    aud.append(req.url)

            def _on_response(res: Any, bucket: list[str] = failed_responses) -> None:
                if res.status >= 400:
                    bucket.append(f"{res.status} {res.url}")

            page.on("pageerror", _on_pageerror)
            page.on("console", _on_console)
            page.on("request", _on_request)
            page.on("response", _on_response)

            poisoned_url = (
                f"{pages_server}/{slug}"
                "?name=%3Cscript%3Ealert(1)%3C/script%3E"
                "&nickname=InjectedVictim"
                "&complaint=NeverEchoThis"
            )
            resp = page.goto(poisoned_url, wait_until="networkidle")
            assert resp is not None and resp.status == 200
            assert "default-src 'self'" in resp.headers.get(
                "content-security-policy", ""
            )

            # Verify zero XSS and zero query-parameter reflection.
            body_text = page.locator("body").inner_text()
            full_html = page.content()
            for needle in ("alert(1)", "InjectedVictim", "NeverEchoThis"):
                assert needle not in body_text, (
                    f"Query param leaked into body on /{slug}"
                )
                assert needle not in full_html, (
                    f"Query param leaked into DOM on /{slug}"
                )

            # Verify immediate punchline, boarding pass, and default-silent PA.
            assert route["fullDestination"] in body_text
            assert route["punchline"] in body_text
            assert route["announcement"] in body_text
            assert page.locator("#route-pa-play").get_attribute("aria-pressed") == (
                "false"
            )
            assert page.locator(".route-mascot").evaluate(
                "el => el.complete && el.naturalWidth > 0"
            )

            # Verify refresh/reload survives cleanly.
            reload_resp = page.reload(wait_until="networkidle")
            assert reload_resp is not None and reload_resp.status == 200

            # Verify zero horizontal overflow across all target viewports.
            for width in (320, 390, 768, 1280):
                page.set_viewport_size({"width": width, "height": 900})
                overflow = page.evaluate(
                    "document.documentElement.scrollWidth > window.innerWidth"
                )
                assert not overflow, (
                    f"Horizontal overflow on /{slug} at viewport width {width}px"
                )

            assert not page_errors, f"Page errors on /{slug}: {page_errors}"
            assert not console_errors, f"Console errors on /{slug}: {console_errors}"
            assert not external_requests, (
                f"External requests on /{slug}: {external_requests}"
            )
            assert not audio_requests, (
                f"Unexpected audio fetch on load for /{slug}: {audio_requests}"
            )
            assert not failed_responses, (
                f"Failed asset responses on /{slug}: {failed_responses}"
            )

            page.remove_listener("pageerror", _on_pageerror)
            page.remove_listener("console", _on_console)
            page.remove_listener("request", _on_request)
            page.remove_listener("response", _on_response)

        browser.close()


def test_playwright_history_navigation_deliberate_404_and_audio_fallback(
    pages_server: str,
) -> None:
    """Verify history back/forward, deliberate /404 vs real 404, audio fallback, and file://."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(8000)

        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        # 1. Deliberate /404 returns HTTP 200; unrelated unknown path returns real HTTP 404.
        r404 = page.goto(f"{pages_server}/404", wait_until="networkidle")
        assert r404 is not None and r404.status == 200
        assert "404: CARE NOT FOUND." in page.locator("h1").inner_text()

        r_missing = page.goto(
            f"{pages_server}/this-gate-does-not-exist", wait_until="domcontentloaded"
        )
        assert r_missing is not None and r_missing.status == 404

        # 2. Trailing-slash navigation, fragment handoff to main terminal, and browser history.
        r_unf = page.goto(f"{pages_server}/unfollow/", wait_until="networkidle")
        assert r_unf is not None and r_unf.status == 200
        page.click("#route-open-board")
        page.wait_for_load_state("networkidle")
        assert page.evaluate("window.location.hash") == "#unf-001-your-big-exit"
        assert "THIS IS NOT AN AIRPORT." in page.locator("h1").inner_text()

        page.go_back(wait_until="networkidle")
        assert page.url.endswith("/unfollow/")
        assert "UNFOLLOW ANNOUNCED." in page.locator("h1").inner_text()

        # 3. Opt-in PA audio fallback when audio clips are absent + reduced motion.
        r_fk = page.goto(f"{pages_server}/fuckoff", wait_until="networkidle")
        assert r_fk is not None and r_fk.status == 200
        page.emulate_media(reduced_motion="reduce")
        pa_btn = page.locator("#route-pa-play")
        assert pa_btn.get_attribute("aria-pressed") == "false"
        pa_btn.click()
        assert pa_btn.get_attribute("aria-pressed") == "true"
        status_text = page.locator("#route-pa-status").inner_text()
        assert "transcript" in status_text.lower()
        pa_btn.click()
        assert pa_btn.get_attribute("aria-pressed") == "false"
        assert "stopped" in page.locator("#route-pa-status").inner_text().lower()

        # 4. Direct file:// open works for assets and terminal navigation with zero external requests.
        file_ext: list[str] = []
        page.on(
            "request",
            lambda req: (
                file_ext.append(req.url) if not req.url.startswith("file://") else None
            ),
        )
        ai_uri = (PUBLIC_DIR / "ai" / "index.html").resolve().as_uri()
        page.goto(ai_uri, wait_until="load")
        assert (
            "Artificial Incompetence International"
            in page.locator(".route-pass-dest").inner_text()
        )
        assert page.locator(".route-mascot").evaluate(
            "el => el.complete && el.naturalWidth > 0"
        )
        page.click("#route-open-board")
        page.wait_for_load_state("load")
        assert (
            page.evaluate("window.location.hash") == "#ai-999-artificial-incompetence"
        )
        assert not file_ext, f"Unexpected non-file request under file://: {file_ext}"

        assert not errors, f"Unexpected page errors: {errors}"
        browser.close()
