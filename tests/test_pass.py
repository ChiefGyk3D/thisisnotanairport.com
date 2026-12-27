"""Playwright and ISO/IEC 18004 QR round-trip tests for personalized boarding pass (issue #16)."""

from __future__ import annotations

import functools
import http.server
import re
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

import pytest
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
QR_JS = PUBLIC_DIR / "qr.js"
PASS_JS = PUBLIC_DIR / "pass.js"
PASS_CSS = PUBLIC_DIR / "pass.css"
STYLE_CSS = PUBLIC_DIR / "style.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

# ISO/IEC 18004 Table 9 specs for Error Correction Level M, Versions 1-6:
# (size, total_cw, data_cw, ec_per_block, blocks, data_per_block, alignments)
QR_SPECS: dict[int, tuple[int, int, int, int, int, int, tuple[int, ...]]] = {
    1: (21, 26, 16, 10, 1, 16, ()),
    2: (25, 44, 28, 16, 1, 28, (6, 18)),
    3: (29, 70, 44, 26, 1, 44, (6, 22)),
    4: (33, 100, 64, 18, 2, 32, (6, 26)),
    5: (37, 134, 86, 24, 2, 43, (6, 30)),
    6: (41, 172, 108, 16, 4, 27, (6, 34)),
}


def _gf_tables() -> tuple[list[int], list[int]]:
    exp = [0] * 512
    log = [0] * 256
    val = 1
    for i in range(255):
        exp[i] = val
        log[val] = i
        val <<= 1
        if val & 0x100:
            val ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


GF_EXP, GF_LOG = _gf_tables()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return GF_EXP[GF_LOG[a] + GF_LOG[b]]


def _verify_rs_block(codewords: list[int], ec_len: int) -> None:
    """Verify Reed-Solomon syndromes evaluate to zero for alpha^0..alpha^(ec_len-1)."""
    for power in range(ec_len):
        root = GF_EXP[power]
        acc = 0
        for cw in codewords:
            acc = _gf_mul(acc, root) ^ cw
        assert acc == 0, f"RS syndrome failed at alpha^{power}: {acc}"


def _mask_cond(mask: int, r: int, c: int) -> bool:
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    if mask == 7:
        return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0
    raise AssertionError(f"Invalid mask {mask}")


def decode_qr_matrix(matrix: list[list[int]]) -> tuple[int, int, str]:
    """Independent ISO/IEC 18004 decoder for Versions 1-6, EC Level M, Byte mode.

    Validates finder patterns, separators, timing patterns, alignment patterns,
    dark module, both BCH(15,5) format info copies, Reed-Solomon syndromes,
    and decodes the exact UTF-8 byte-mode payload.
    """
    size = len(matrix)
    assert all(len(row) == size for row in matrix), "Non-square QR matrix"
    version = (size - 17) // 4
    assert version in QR_SPECS and QR_SPECS[version][0] == size, (
        f"Unexpected QR size {size}"
    )
    _, total_cw, data_cw, ec_per_block, blocks, data_per_block, alignments = QR_SPECS[
        version
    ]

    # Build function mask and verify structural patterns
    is_func = [[False] * size for _ in range(size)]

    def check_finder(top: int, left: int) -> None:
        for dr in range(-1, 8):
            r = top + dr
            if not (0 <= r < size):
                continue
            for dc in range(-1, 8):
                c = left + dc
                if not (0 <= c < size):
                    continue
                in_box = 0 <= dr <= 6 and 0 <= dc <= 6
                dist = max(abs(dr - 3), abs(dc - 3))
                expected = 1 if (in_box and (dist == 3 or dist <= 1)) else 0
                assert matrix[r][c] == expected, f"Finder mismatch at ({r},{c})"
                is_func[r][c] = True

    check_finder(0, 0)
    check_finder(0, size - 7)
    check_finder(size - 7, 0)

    # Timing patterns
    for t in range(8, size - 8):
        expected = 1 if (t % 2 == 0) else 0
        assert matrix[6][t] == expected, f"Horizontal timing mismatch at col {t}"
        assert matrix[t][6] == expected, f"Vertical timing mismatch at row {t}"
        is_func[6][t] = True
        is_func[t][6] = True

    # Alignment patterns
    for ai, cr in enumerate(alignments):
        for aj, cc in enumerate(alignments):
            if (
                (ai == 0 and aj == 0)
                or (ai == 0 and aj == len(alignments) - 1)
                or (ai == len(alignments) - 1 and aj == 0)
            ):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    expected = 1 if max(abs(dr), abs(dc)) != 1 else 0
                    assert matrix[cr + dr][cc + dc] == expected, (
                        f"Alignment mismatch at ({cr + dr},{cc + dc})"
                    )
                    is_func[cr + dr][cc + dc] = True

    # Dark module
    assert matrix[size - 8][8] == 1, "Fixed dark module must be 1"
    is_func[size - 8][8] = True

    # Read and verify both format info copies
    tl_coords = [
        (8, 0),
        (8, 1),
        (8, 2),
        (8, 3),
        (8, 4),
        (8, 5),
        (8, 7),
        (8, 8),
        (7, 8),
        (5, 8),
        (4, 8),
        (3, 8),
        (2, 8),
        (1, 8),
        (0, 8),
    ]
    br_coords = [(size - 1 - k, 8) for k in range(7)] + [
        (8, size - 8 + m) for m in range(8)
    ]

    fmt1 = 0
    for r, c in tl_coords:
        fmt1 = (fmt1 << 1) | matrix[r][c]
        is_func[r][c] = True
    fmt2 = 0
    for r, c in br_coords:
        fmt2 = (fmt2 << 1) | matrix[r][c]
        is_func[r][c] = True
    assert fmt1 == fmt2, f"Format info copies disagree: {fmt1:#x} vs {fmt2:#x}"

    raw_fmt = fmt1 ^ 0x5412
    # Verify BCH(15, 5) remainder == 0
    rem = raw_fmt
    for bit_pos in range(14, 9, -1):
        if (rem >> bit_pos) & 1:
            rem ^= 0x537 << (bit_pos - 10)
    assert rem == 0, f"Invalid format BCH remainder: {rem:#x}"

    ec_bits = (raw_fmt >> 13) & 0x3
    mask = (raw_fmt >> 10) & 0x7
    assert ec_bits == 0, f"Expected EC Level M (00), got {ec_bits:02b}"

    # Read unmasked data bits in zigzag order
    bits: list[int] = []
    upward = True
    right_col = size - 1
    while right_col >= 1:
        if right_col == 6:
            right_col = 5
        for step in range(size):
            row = (size - 1 - step) if upward else step
            for offset in range(2):
                col = right_col - offset
                if not is_func[row][col]:
                    val = matrix[row][col]
                    if _mask_cond(mask, row, col):
                        val ^= 1
                    bits.append(val)
        upward = not upward
        right_col -= 2

    # Convert to codewords
    codewords = [
        int("".join(str(b) for b in bits[i : i + 8]), 2)
        for i in range(0, total_cw * 8, 8)
    ]

    # De-interleave data and EC blocks
    data_blocks = [[] for _ in range(blocks)]
    ec_blocks = [[] for _ in range(blocks)]
    idx = 0
    for _ in range(data_per_block):
        for b in range(blocks):
            data_blocks[b].append(codewords[idx])
            idx += 1
    for _ in range(ec_per_block):
        for b in range(blocks):
            ec_blocks[b].append(codewords[idx])
            idx += 1

    # Verify Reed-Solomon syndromes on every block
    full_data_cw: list[int] = []
    for b in range(blocks):
        _verify_rs_block(data_blocks[b] + ec_blocks[b], ec_per_block)
        full_data_cw.extend(data_blocks[b])
    assert len(full_data_cw) == data_cw

    # Decode byte-mode bitstream
    data_bits = "".join(f"{cw:08b}" for cw in full_data_cw)
    mode = int(data_bits[0:4], 2)
    assert mode == 0b0100, f"Expected Byte mode (0100), got {mode:04b}"
    char_count = int(data_bits[4:12], 2)
    payload_bytes = bytes(
        int(data_bits[12 + i * 8 : 20 + i * 8], 2) for i in range(char_count)
    )
    return version, mask, payload_bytes.decode("utf-8")


def parse_svg_qr_to_matrix(
    viewbox: str, path_d: str, quiet_zone: int
) -> list[list[int]]:
    """Parse rendered QR SVG path into a module matrix and assert clean quiet zone."""
    parts = [int(p) for p in viewbox.split()]
    assert len(parts) == 4 and parts[0] == 0 and parts[1] == 0 and parts[2] == parts[3]
    total = parts[2]
    assert quiet_zone >= 4, f"Quiet zone must be >= 4 modules, got {quiet_zone}"
    size = total - 2 * quiet_zone
    full = [[0] * total for _ in range(total)]

    for match in re.finditer(r"M(\d+)\s+(\d+)h(\d+)v1h-\3z", path_d):
        x = int(match.group(1))
        y = int(match.group(2))
        span = int(match.group(3))
        for dx in range(span):
            full[y][x + dx] = 1

    # Verify quiet zone is completely clear on all 4 sides
    for r in range(total):
        for c in range(total):
            in_inner = (
                quiet_zone <= r < quiet_zone + size
                and quiet_zone <= c < quiet_zone + size
            )
            if not in_inner:
                assert full[r][c] == 0, (
                    f"Dark module found inside quiet zone at ({r},{c})"
                )

    return [
        row[quiet_zone : quiet_zone + size]
        for row in full[quiet_zone : quiet_zone + size]
    ]


def parse_csp_headers() -> list[tuple[str, str]]:
    headers: list[tuple[str, str]] = []
    for raw in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("/*"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            headers.append((k.strip(), v.strip()))
    return headers


HARNESS_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Boarding Pass Harness</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="pass.css">
  <link rel="stylesheet" href="harness.css">
</head>
<body>
  <div class="harness-shell">
    <div id="pass-root"></div>
    <canvas id="qr-canvas" width="200" height="200"></canvas>
  </div>
  <script src="qr.js"></script>
  <script src="pass.js"></script>
  <script src="harness.js"></script>
</body>
</html>
"""

HARNESS_CSS = """.harness-shell {
  width: min(94%, 920px);
  margin: 16px auto;
}
#qr-canvas {
  display: none;
}
@media print {
  .harness-shell {
    width: 100%;
    margin: 0;
  }
}
"""

HARNESS_JS = """(function () {
  'use strict';
  window.__passController = window.IDGAFPass.render(
    document.getElementById('pass-root'),
    {}
  );
})();
"""


def build_harness_dir(tmp_path: Path) -> Path:
    for name in (
        "BarlowCondensed_700Bold.ttf",
        "tux.png",
        "style.css",
        "qr.js",
        "pass.js",
        "pass.css",
    ):
        shutil.copy2(PUBLIC_DIR / name, tmp_path / name)
    (tmp_path / "harness.html").write_text(HARNESS_HTML, encoding="utf-8")
    (tmp_path / "harness.css").write_text(HARNESS_CSS, encoding="utf-8")
    (tmp_path / "harness.js").write_text(HARNESS_JS, encoding="utf-8")
    return tmp_path


class _CspHandler(http.server.SimpleHTTPRequestHandler):
    extra_headers: ClassVar[list[tuple[str, str]]] = []

    def end_headers(self) -> None:
        for key, value in self.extra_headers:
            self.send_header(key, value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


@pytest.fixture
def harness_site(tmp_path: Path) -> Iterator[tuple[Path, str]]:
    site_dir = build_harness_dir(tmp_path)
    headers = parse_csp_headers()

    class Handler(_CspHandler):
        extra_headers = headers

    handler_cls = functools.partial(Handler, directory=str(site_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield site_dir, f"http://127.0.0.1:{port}/harness.html"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser_page() -> Iterator[Page]:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.set_default_timeout(5000)
        yield page
        context.close()
        browser.close()


def _extract_svg_qr(page: Page) -> tuple[int, int, str, int]:
    info = page.evaluate(
        """() => {
          const svg = document.querySelector('#pass-root .pass-qr-svg');
          const path = svg ? svg.querySelector('path') : null;
          return {
            viewBox: svg ? svg.getAttribute('viewBox') : null,
            quietZone: svg ? Number(svg.getAttribute('data-qr-quiet-zone')) : 0,
            pathD: path ? path.getAttribute('d') : null,
            wrapUrl: document.querySelector('#pass-root .pass-qr-wrap')?.getAttribute('data-qr-url') || null,
          };
        }"""
    )
    assert info["viewBox"] and info["pathD"], "QR SVG did not render"
    matrix = parse_svg_qr_to_matrix(info["viewBox"], info["pathD"], info["quietZone"])
    version, mask, payload = decode_qr_matrix(matrix)
    assert info["wrapUrl"] == payload
    return version, mask, payload, info["quietZone"]


def test_static_hygiene_and_zero_em_dashes() -> None:
    em_dash = "\u2014"
    for path in (QR_JS, PASS_JS, PASS_CSS, Path(__file__)):
        text = path.read_text(encoding="utf-8")
        assert em_dash not in text, f"Found forbidden em dash in {path}"

    for js_path in (QR_JS, PASS_JS):
        source = js_path.read_text(encoding="utf-8")
        for forbidden in (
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
            "sendBeacon",
        ):
            assert forbidden not in source, (
                f"Forbidden pattern {forbidden!r} in {js_path.name}"
            )


def test_qr_encoder_all_versions_and_canvas_roundtrip(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    _, url = harness_site
    page = browser_page
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(url, wait_until="networkidle")

    assert page.evaluate("Object.isFrozen(window.IDGAFQR)")
    assert page.evaluate("Object.isFrozen(window.IDGAFPass)")

    # Test payloads spanning QR Versions 1 through 6 (14, 26, 42, 62, 84, 106 bytes)
    payloads = [
        (1, "https://a.co/1"),
        (2, "https://a.co/#stfu-69-go"),
        (3, "https://thisisnotanairport.com/#stfu-69"),
        (4, "https://thisisnotanairport.com/#stfu-69-fuck-off"),
        (
            5,
            "https://thisisnotanairport.com/#adhd-003-forgot-again-went-back-to-the-kitchen",
        ),
        (6, "https://thisisnotanairport.com/#" + "a" * 74),
    ]
    for expected_version, text in payloads:
        result = page.evaluate(
            """(payload) => {
              const qr = window.IDGAFQR.encode(payload);
              return {
                version: qr.version,
                size: qr.size,
                ecLevel: qr.ecLevel,
                quietZone: qr.quietZone,
                modules: qr.modules.map(row => row.map(v => (v ? 1 : 0))),
              };
            }""",
            text,
        )
        assert result["version"] == expected_version
        assert result["ecLevel"] == "M"
        assert result["quietZone"] == 4
        decoded_ver, _, decoded_text = decode_qr_matrix(result["modules"])
        assert decoded_ver == expected_version
        assert decoded_text == text

    # Test Canvas pixel-level round-trip decode including quiet zone border
    canvas_url = "https://thisisnotanairport.com/#fafo-666-find-out"
    canvas_data = page.evaluate(
        """(payload) => {
          const canvas = document.getElementById('qr-canvas');
          const scale = 4;
          const qz = 4;
          const qr = window.IDGAFQR.renderCanvas(canvas, payload, { scale, quietZone: qz });
          const ctx = canvas.getContext('2d');
          const total = qr.size + qz * 2;
          const img = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
          const grid = [];
          for (let r = 0; r < total; r++) {
            const row = [];
            for (let c = 0; c < total; c++) {
              const px = ((r * scale + 1) * canvas.width + (c * scale + 1)) * 4;
              row.push(img[px] < 128 ? 1 : 0);
            }
            grid.push(row);
          }
          return { size: qr.size, qz, grid };
        }""",
        canvas_url,
    )
    qz = canvas_data["qz"]
    size = canvas_data["size"]
    full_grid = canvas_data["grid"]
    for r in range(len(full_grid)):
        for c in range(len(full_grid)):
            if not (qz <= r < qz + size and qz <= c < qz + size):
                assert full_grid[r][c] == 0
    inner = [row[qz : qz + size] for row in full_grid[qz : qz + size]]
    _, _, decoded_canvas = decode_qr_matrix(inner)
    assert decoded_canvas == canvas_url

    # Fail-closed validation: empty, oversized (>106 bytes), and non-string reject
    rejected = page.evaluate(
        """() => {
          const cases = ['', 'x'.repeat(107), null, 42];
          return cases.map(val => {
            try {
              window.IDGAFQR.encode(val);
              return false;
            } catch (_e) {
              return true;
            }
          });
        }"""
    )
    assert all(rejected)
    assert not errors, errors


def test_privacy_invariant_and_share_url_sanitization(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    _, url = harness_site
    page = browser_page
    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    def on_console(msg: object) -> None:
        if getattr(msg, "type", "") == "error":
            console_errors.append(getattr(msg, "text", ""))

    def on_request(req: object) -> None:
        req_url = getattr(req, "url", "")
        if not req_url.startswith("http://127.0.0.1:"):
            external_requests.append(req_url)

    page.on("console", on_console)
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on("request", on_request)

    try:
        page.goto(url, wait_until="networkidle")

        # Render full check-in with sensitive local-only fields + hostile baseUrl
        pass_data = page.evaluate(
            """() => {
              const ctrl = window.IDGAFPass.render(document.getElementById('pass-root'), {
                flightId: 'stfu-69-fuck-off',
                airline: 'IDGAF Airlines',
                flight: 'STFU 69',
                destination: 'Fuck Off',
                gate: 'F69',
                time: '21:15',
                status: 'Final Call',
                passengerName: 'DramaQueen_9000',
                reason: 'My unfollow manifesto has nine paragraphs and zero self-awareness',
                baggage: {
                  totalKg: 145,
                  allowanceKg: 23,
                  overweightKg: 122,
                  isOverweight: true,
                },
                seat: {
                  assigned: true,
                  seat: '69B',
                  position: 'middle',
                  label: 'Aft Lavatory',
                  cabin: 'ECONOMY MINUS',
                },
                boardingGroup: 'GROUP 99',
                baseUrl: 'https://thisisnotanairport.com/evil?nick=DramaQueen_9000#wrong',
              });
              return ctrl.getPassData();
            }"""
        )

        assert (
            pass_data["shareUrl"] == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        )
        assert pass_data["mode"] == "full"

        # Decode rendered SVG QR directly from DOM and verify zero PII leaks
        _, _, decoded_url, quiet_zone = _extract_svg_qr(page)
        assert quiet_zone >= 4
        assert decoded_url == "https://thisisnotanairport.com/#stfu-69-fuck-off"
        for personal_token in (
            "DramaQueen",
            "9000",
            "manifesto",
            "145",
            "69B",
            "evil",
            "nick",
            "wrong",
        ):
            assert personal_token not in decoded_url

        # Verify buildShareUrl rejects unsafe protocols and file:// URLs
        safe_urls = page.evaluate(
            """() => ({
              js: window.IDGAFPass.buildShareUrl('javascript:alert(1)', 'bye-420-nobody-asked'),
              data: window.IDGAFPass.buildShareUrl('data:text/html,hi', 'bye-420-nobody-asked'),
              file: window.IDGAFPass.buildShareUrl('file:///tmp/index.html', 'bye-420-nobody-asked'),
              empty: window.IDGAFPass.buildShareUrl('', 'FAFO 666!'),
              custom: window.IDGAFPass.buildShareUrl('https://preview.pages.dev/a/b?x=1#y', 'cry-247-therapy'),
            })"""
        )
        assert safe_urls["js"] == "https://thisisnotanairport.com/#bye-420-nobody-asked"
        assert (
            safe_urls["data"] == "https://thisisnotanairport.com/#bye-420-nobody-asked"
        )
        assert (
            safe_urls["file"] == "https://thisisnotanairport.com/#bye-420-nobody-asked"
        )
        assert safe_urls["empty"] == "https://thisisnotanairport.com/#fafo-666"
        assert safe_urls["custom"] == "https://preview.pages.dev/#cry-247-therapy"

        # Verify zero storage, zero inline style attributes, zero CSP/console errors
        storage = page.evaluate(
            """() => ({
              localLen: window.localStorage.length,
              sessionLen: window.sessionStorage.length,
              cookies: document.cookie,
              inlineStyles: document.querySelectorAll('#pass-root [style]').length,
              tuxLoaded: (() => {
                const img = document.querySelector('#pass-root .pass-tux');
                return Boolean(img && img.complete && img.naturalWidth > 0);
              })(),
            })"""
        )
        assert storage["localLen"] == 0
        assert storage["sessionLen"] == 0
        assert storage["cookies"] == ""
        assert storage["inlineStyles"] == 0
        assert storage["tuxLoaded"] is True
        assert not external_requests, external_requests
        assert not console_errors, console_errors
        assert not page_errors, page_errors
    finally:
        page.remove_listener("console", on_console)
        page.remove_listener("request", on_request)


def test_xss_unicode_quick_full_and_reset(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    _, url = harness_site
    page = browser_page
    page.goto(url, wait_until="networkidle")

    # Quick check-in anonymous defaults
    quick = page.evaluate(
        """() => {
          const ctrl = window.IDGAFPass.render(document.getElementById('pass-root'), {});
          return {
            data: ctrl.getPassData(),
            modeAttr: document.querySelector('#pass-root .pass-card').getAttribute('data-pass-mode'),
            passengerText: document.querySelector('#pass-root .pass-field-passenger .pass-value').textContent,
          };
        }"""
    )
    assert quick["modeAttr"] == "quick"
    assert quick["data"]["isAnonymous"] is True
    assert quick["passengerText"] == "ANONYMOUS PASSENGER"

    # XSS payloads + hostile tuxSrc + long Unicode/bidi-override passenger name
    xss_payload = '<script>window.__xss=1</script><img src=x onerror="window.__xss=2">'
    long_unicode = "Captain \u202eDrama \u65e5\u672c\u8a9e " + "\U0001f525" * 40
    result = page.evaluate(
        """([xss, uni]) => {
          window.__xss = 0;
          const ctrl = window.IDGAFPass.render(document.getElementById('pass-root'), {
            flightId: 'idgaf-404-somewhere-else',
            flight: 'IDGAF404',
            destination: 'Somewhere Else',
            gate: 'A01',
            time: '19:45',
            status: 'Departed',
            passengerName: xss,
            reason: uni,
            baggageKg: 64,
            seat: '69B',
            tuxSrc: 'https://evil.example/tracker.png',
          });
          const root = document.getElementById('pass-root');
          return {
            xssTriggered: window.__xss,
            scriptCount: root.querySelectorAll('script').length,
            imgCount: root.querySelectorAll('img').length,
            tuxAttr: root.querySelector('.pass-tux').getAttribute('src'),
            passengerText: root.querySelector('.pass-field-passenger .pass-value').textContent,
            reasonText: root.querySelector('.pass-field-reason .pass-value').textContent,
            data: ctrl.getPassData(),
          };
        }""",
        [xss_payload, long_unicode],
    )
    assert result["xssTriggered"] == 0
    assert result["scriptCount"] == 0
    assert result["imgCount"] == 1
    assert result["tuxAttr"] == "tux.png"
    assert result["passengerText"] == xss_payload[:64]
    assert "\u202e" not in result["reasonText"]

    # Reset clears personal details back to anonymous defaults while keeping flight
    after_reset = page.evaluate(
        """() => {
          const ctrl = window.IDGAFPass.render(document.getElementById('pass-root'), {
            flightId: 'idgaf-404-somewhere-else',
            flight: 'IDGAF404',
            destination: 'Somewhere Else',
            gate: 'A01',
            time: '19:45',
            passengerName: 'LoudLeaver',
            reason: 'I am deleting my account forever (see you Tuesday)',
            baggageKg: 180,
          });
          ctrl.reset();
          return {
            data: ctrl.getPassData(),
            cardText: document.getElementById('pass-root').textContent,
          };
        }"""
    )
    assert after_reset["data"]["isAnonymous"] is True
    assert after_reset["data"]["flightId"] == "idgaf-404-somewhere-else"
    assert after_reset["data"]["flight"] == "IDGAF404"
    assert "LoudLeaver" not in after_reset["cardText"]
    assert "deleting my account" not in after_reset["cardText"]
    assert "180 KG" not in after_reset["cardText"]
    _, _, reset_qr_url, _ = _extract_svg_qr(page)
    assert reset_qr_url == "https://thisisnotanairport.com/#idgaf-404-somewhere-else"


def test_responsive_viewports_and_print_layout(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    _, url = harness_site
    page = browser_page
    page.goto(url, wait_until="networkidle")

    page.evaluate(
        """() => {
          window.IDGAFPass.render(document.getElementById('pass-root'), {
            flightId: 'stfu-69-fuck-off',
            airline: 'IDGAF Airlines',
            flight: 'STFU 69',
            destination: 'Fuck Off',
            gate: 'F69',
            time: '21:15',
            status: 'Final Call',
            passengerName: 'SuperLongUnbreakableHandleWithoutSpaces_2026_FinalDeparture',
            reason: 'Announcing an eight-paragraph departure in a comment section nobody asked about',
            baggageKg: 145,
            seat: '69B',
            boardingGroup: 'GROUP 99',
          });
        }"""
    )

    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 900})
        metrics = page.evaluate(
            """() => {
              const qr = document.querySelector('#pass-root .pass-qr-svg');
              const rect = qr.getBoundingClientRect();
              return {
                overflow: document.documentElement.scrollWidth > window.innerWidth,
                scrollWidth: document.documentElement.scrollWidth,
                innerWidth: window.innerWidth,
                qrWidth: rect.width,
                qrHeight: rect.height,
              };
            }"""
        )
        assert not metrics["overflow"], f"Overflow at {width}px: {metrics}"
        assert metrics["qrWidth"] >= 100 and metrics["qrHeight"] >= 100

    # Verify @media print single-page fit for Letter (8.5x11in) and A4 (210x297mm) at 96dpi
    page.emulate_media(media="print")
    try:
        for paper_name, width, height in (("Letter", 816, 1056), ("A4", 794, 1123)):
            page.set_viewport_size({"width": width, "height": height})
            print_metrics = page.evaluate(
                """() => {
                  const card = document.querySelector('#pass-root .pass-card');
                  const rect = card.getBoundingClientRect();
                  const qr = document.querySelector('#pass-root .pass-qr-svg').getBoundingClientRect();
                  return {
                    overflowX: document.documentElement.scrollWidth > window.innerWidth,
                    cardHeight: rect.height,
                    qrWidth: qr.width,
                    qrHeight: qr.height,
                  };
                }"""
            )
            assert not print_metrics["overflowX"], (
                f"Print horizontal overflow on {paper_name}"
            )
            assert print_metrics["cardHeight"] <= height - 60, (
                f"Card overflows single {paper_name} page"
            )
            assert print_metrics["qrWidth"] >= 90 and print_metrics["qrHeight"] >= 90
    finally:
        page.emulate_media(media="screen")
        page.set_viewport_size({"width": 1280, "height": 900})


def test_file_protocol_direct_open(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    site_dir, _ = harness_site
    page = browser_page
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto((site_dir / "harness.html").resolve().as_uri(), wait_until="load")

    page.evaluate(
        """() => {
          window.IDGAFPass.render(document.getElementById('pass-root'), {
            flightId: 'gras-101-outside',
            flight: 'GRAS 101',
            destination: 'Outside',
            gate: 'G01',
            time: '14:00',
            status: 'Touch Grass',
            passengerName: 'KeyboardWarrior',
            baggageKg: 72,
            baseUrl: window.location.href,
          });
        }"""
    )

    _, _, decoded_url, quiet_zone = _extract_svg_qr(page)
    assert quiet_zone >= 4
    # Even on file://, QR encodes canonical https://thisisnotanairport.com/#<flightId>
    assert decoded_url == "https://thisisnotanairport.com/#gras-101-outside"
    assert not errors, errors
