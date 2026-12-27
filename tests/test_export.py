"""Playwright and PNG/QR verification tests for boarding pass exports (issue #17)."""

from __future__ import annotations

import functools
import http.server
import os
import re
import shutil
import struct
import threading
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import ClassVar

import pytest
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
EXPORT_JS = PUBLIC_DIR / "export.js"
EXPORT_CSS = PUBLIC_DIR / "export.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

# Optional pre-merge override pointing at #16's public/ directory before integration.
PASS_16_ENV_VAR = "IDGAF_PASS_16_PUBLIC"

EXPECTED_FORMATS: dict[str, tuple[int, int]] = {
    "story": (1080, 1920),
    "feed": (1080, 1350),
    "landscape": (1600, 900),
}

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


def _resolve_asset(filename: str) -> Path:
    local = PUBLIC_DIR / filename
    if local.exists():
        return local
    override = os.environ.get(PASS_16_ENV_VAR, "").strip()
    if override:
        candidate = Path(override) / filename
        if candidate.exists():
            return candidate
    pytest.skip(
        f"Required #16 asset {filename} not found in {PUBLIC_DIR}; "
        f"set {PASS_16_ENV_VAR} to run pre-merge."
    )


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
    """Independent ISO/IEC 18004 decoder for Versions 1-6, EC Level M, Byte mode."""
    size = len(matrix)
    assert all(len(row) == size for row in matrix), "Non-square QR matrix"
    version = (size - 17) // 4
    assert version in QR_SPECS and QR_SPECS[version][0] == size
    _, total_cw, data_cw, ec_per_block, blocks, data_per_block, alignments = QR_SPECS[
        version
    ]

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

    for t in range(8, size - 8):
        expected = 1 if (t % 2 == 0) else 0
        assert matrix[6][t] == expected
        assert matrix[t][6] == expected
        is_func[6][t] = True
        is_func[t][6] = True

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
                    assert matrix[cr + dr][cc + dc] == expected
                    is_func[cr + dr][cc + dc] = True

    assert matrix[size - 8][8] == 1
    is_func[size - 8][8] = True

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
    assert fmt1 == fmt2

    raw_fmt = fmt1 ^ 0x5412
    rem = raw_fmt
    for bit_pos in range(14, 9, -1):
        if (rem >> bit_pos) & 1:
            rem ^= 0x537 << (bit_pos - 10)
    assert rem == 0

    ec_bits = (raw_fmt >> 13) & 0x3
    mask = (raw_fmt >> 10) & 0x7
    assert ec_bits == 0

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

    codewords = [
        int("".join(str(b) for b in bits[i : i + 8]), 2)
        for i in range(0, total_cw * 8, 8)
    ]
    data_blocks: list[list[int]] = [[] for _ in range(blocks)]
    ec_blocks: list[list[int]] = [[] for _ in range(blocks)]
    idx = 0
    for _ in range(data_per_block):
        for b in range(blocks):
            data_blocks[b].append(codewords[idx])
            idx += 1
    for _ in range(ec_per_block):
        for b in range(blocks):
            ec_blocks[b].append(codewords[idx])
            idx += 1

    full_data_cw: list[int] = []
    for b in range(blocks):
        _verify_rs_block(data_blocks[b] + ec_blocks[b], ec_per_block)
        full_data_cw.extend(data_blocks[b])
    assert len(full_data_cw) == data_cw

    data_bits = "".join(f"{cw:08b}" for cw in full_data_cw)
    assert int(data_bits[0:4], 2) == 0b0100
    char_count = int(data_bits[4:12], 2)
    payload_bytes = bytes(
        int(data_bits[12 + i * 8 : 20 + i * 8], 2) for i in range(char_count)
    )
    return version, mask, payload_bytes.decode("utf-8")


def parse_png_rgba(png_bytes: bytes) -> tuple[int, int, bytes]:
    """Pure-Python PNG parser verifying signature, IHDR, CRC, and decoding RGBA pixels."""
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n"), "Invalid PNG signature"
    pos = 8
    width = 0
    height = 0
    bit_depth = 0
    color_type = 0
    idat_chunks: list[bytes] = []
    saw_iend = False

    while pos < len(png_bytes):
        length = struct.unpack(">I", png_bytes[pos : pos + 4])[0]
        chunk_type = png_bytes[pos + 4 : pos + 8]
        data = png_bytes[pos + 8 : pos + 8 + length]
        crc_actual = struct.unpack(
            ">I", png_bytes[pos + 8 + length : pos + 12 + length]
        )[0]
        crc_expected = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        assert crc_actual == crc_expected, f"PNG CRC mismatch on chunk {chunk_type!r}"
        pos += 12 + length

        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(
                ">IIBBBBB", data
            )
            assert bit_depth == 8, f"Expected 8-bit PNG, got {bit_depth}"
            assert color_type in (2, 6), f"Unexpected PNG color type {color_type}"
            assert comp == 0 and filt == 0 and interlace == 0
        elif chunk_type == b"IDAT":
            idat_chunks.append(data)
        elif chunk_type == b"IEND":
            saw_iend = True
            break

    assert saw_iend, "PNG missing IEND chunk"
    assert width > 0 and height > 0
    raw = zlib.decompress(b"".join(idat_chunks))
    bpp = 4 if color_type == 6 else 3
    stride = width * bpp
    recon = bytearray(height * stride)

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa = abs(p - a)
        pb = abs(p - b)
        pc = abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        if pb <= pc:
            return b
        return c

    in_pos = 0
    for y in range(height):
        ftype = raw[in_pos]
        in_pos += 1
        row_start = y * stride
        prev_start = (y - 1) * stride
        for x in range(stride):
            byte = raw[in_pos]
            in_pos += 1
            a = recon[row_start + x - bpp] if x >= bpp else 0
            b = recon[prev_start + x] if y > 0 else 0
            c = recon[prev_start + x - bpp] if (x >= bpp and y > 0) else 0
            if ftype == 0:
                val = byte
            elif ftype == 1:
                val = (byte + a) & 0xFF
            elif ftype == 2:
                val = (byte + b) & 0xFF
            elif ftype == 3:
                val = (byte + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                val = (byte + paeth(a, b, c)) & 0xFF
            else:
                raise AssertionError(f"Unknown PNG filter {ftype}")
            recon[row_start + x] = val

    if bpp == 4:
        return width, height, bytes(recon)

    rgba = bytearray(width * height * 4)
    for i in range(width * height):
        rgba[i * 4 : i * 4 + 3] = recon[i * 3 : i * 3 + 3]
        rgba[i * 4 + 3] = 255
    return width, height, bytes(rgba)


def decode_qr_from_png_pixels(
    png_bytes: bytes,
    qr_x: int,
    qr_y: int,
    scale: int,
    modules: int,
    quiet_zone: int,
) -> str:
    """Read QR pixels directly from an exported PNG, verify quiet zone, and decode."""
    width, height, rgba = parse_png_rgba(png_bytes)
    total = modules + quiet_zone * 2
    assert qr_x >= 0 and qr_y >= 0
    assert qr_x + total * scale <= width
    assert qr_y + total * scale <= height

    def is_dark(mod_r: int, mod_c: int) -> int:
        px = qr_x + mod_c * scale + scale // 2
        py = qr_y + mod_r * scale + scale // 2
        offset = (py * width + px) * 4
        r, g, b = rgba[offset], rgba[offset + 1], rgba[offset + 2]
        luma = (r + g + b) // 3
        assert luma < 40 or luma > 215, (
            f"Blurry QR pixel at module ({mod_r},{mod_c}): RGB=({r},{g},{b})"
        )
        return 1 if luma < 128 else 0

    # Assert 4-module quiet zone is pure white on all 4 sides
    for r in range(total):
        for c in range(total):
            in_inner = (
                quiet_zone <= r < quiet_zone + modules
                and quiet_zone <= c < quiet_zone + modules
            )
            if not in_inner:
                assert is_dark(r, c) == 0, (
                    f"Non-white module inside QR quiet zone at ({r},{c})"
                )

    matrix = [
        [is_dark(quiet_zone + r, quiet_zone + c) for c in range(modules)]
        for r in range(modules)
    ]
    _, _, payload = decode_qr_matrix(matrix)
    return payload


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
  <title>Boarding Pass Export Harness</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="pass.css">
  <link rel="stylesheet" href="export.css">
  <link rel="stylesheet" href="harness.css">
</head>
<body>
  <div class="harness-shell">
    <div id="pass-root"></div>
    <div id="export-root"></div>
  </div>
  <script src="qr.js"></script>
  <script src="pass.js"></script>
  <script src="export.js"></script>
  <script src="harness.js"></script>
</body>
</html>
"""

HARNESS_CSS = """.harness-shell {
  width: min(94%, 920px);
  margin: 16px auto;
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
  window.__exportEvents = [];
  window.__passController = window.IDGAFPass.render(
    document.getElementById('pass-root'),
    {
      flightId: 'stfu-69-fuck-off',
      flight: 'STFU 69',
      destination: 'FUCK OFF',
      gate: 'F69',
      time: '14:20',
      status: 'FINAL CALL',
      passengerName: 'Captain Dramatic',
      reason: 'Announcing an unfollow in eight paragraphs instead of closing the tab.',
      seat: { seat: '69B', position: 'middle', label: 'Aft Lavatory', assigned: true },
      baggage: { totalKg: 87, allowanceKg: 23 }
    }
  );
  window.__exportController = window.IDGAFExport.mount(
    document.getElementById('export-root'),
    {
      getPassData: function () {
        return window.__passController.getPassData();
      },
      onExport: function (evt) {
        window.__exportEvents.push(evt);
      }
    }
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
        "export.js",
        "export.css",
    ):
        shutil.copy2(_resolve_asset(name), tmp_path / name)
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
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        yield page
        context.close()
        browser.close()


def _attach_watchers(page: Page) -> tuple[list[str], list[str], list[str]]:
    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    def on_console(msg: object) -> None:
        if getattr(msg, "type", "") == "error":
            console_errors.append(str(getattr(msg, "text", "")))

    def on_pageerror(err: object) -> None:
        page_errors.append(str(err))

    def on_request(req: object) -> None:
        url = str(getattr(req, "url", ""))
        if url.startswith(("http://", "https://")) and not url.startswith(
            ("http://127.0.0.1:", "http://localhost:")
        ):
            external_requests.append(url)

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("request", on_request)
    return console_errors, page_errors, external_requests


def test_static_hygiene_and_zero_em_dashes() -> None:
    """Verify safe DOM APIs, zero network calls, zero inline styles, zero em dashes."""
    js_src = EXPORT_JS.read_text(encoding="utf-8")
    css_src = EXPORT_CSS.read_text(encoding="utf-8")

    assert "\u2014" not in js_src, "Em dash found in public/export.js"
    assert "\u2014" not in css_src, "Em dash found in public/export.css"

    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "fetch(",
        "XMLHttpRequest",
        "sendBeacon",
        ".style.",
        "setAttribute('style'",
        'setAttribute("style"',
    ):
        assert forbidden not in js_src, (
            f"Forbidden pattern {forbidden!r} found in public/export.js"
        )


def test_api_contract_and_frozen_formats(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    _, url = harness_site
    console_errors, page_errors, external_requests = _attach_watchers(browser_page)

    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    contract = browser_page.evaluate(
        """() => {
          const api = window.IDGAFExport;
          return {
            frozenApi: Object.isFrozen(api),
            frozenFormats: Object.isFrozen(api.FORMATS),
            storyFrozen: Object.isFrozen(api.FORMATS.story),
            feedFrozen: Object.isFrozen(api.FORMATS.feed),
            landscapeFrozen: Object.isFrozen(api.FORMATS.landscape),
            printFrozen: Object.isFrozen(api.FORMATS.print),
            formats: {
              story: [api.FORMATS.story.width, api.FORMATS.story.height, api.FORMATS.story.kind],
              feed: [api.FORMATS.feed.width, api.FORMATS.feed.height, api.FORMATS.feed.kind],
              landscape: [api.FORMATS.landscape.width, api.FORMATS.landscape.height, api.FORMATS.landscape.kind],
              print: [api.FORMATS.print.width, api.FORMATS.print.height, api.FORMATS.print.kind],
            },
            methods: [
              typeof api.renderToCanvas,
              typeof api.exportPngBlob,
              typeof api.downloadPng,
              typeof api.copyShareLink,
              typeof api.nativeShare,
              typeof api.triggerPrint,
              typeof api.mount,
            ],
            bodyText: document.body.innerText,
          };
        }"""
    )

    assert contract["frozenApi"] is True
    assert contract["frozenFormats"] is True
    assert contract["storyFrozen"] is True
    assert contract["feedFrozen"] is True
    assert contract["landscapeFrozen"] is True
    assert contract["printFrozen"] is True
    assert contract["formats"]["story"] == [1080, 1920, "png"]
    assert contract["formats"]["feed"] == [1080, 1350, "png"]
    assert contract["formats"]["landscape"] == [1600, 900, "png"]
    assert contract["formats"]["print"] == [0, 0, "print"]
    assert all(m == "function" for m in contract["methods"])
    assert "\u2014" not in contract["bodyText"]

    # Verify normalizePassData is idempotent (preserves baggage weight/text across passes)
    idempotent = browser_page.evaluate(
        """() => {
          const passData = window.__passController.getPassData();
          const once = window.IDGAFExport.normalizePassData(passData);
          const twice = window.IDGAFExport.normalizePassData(once);
          return {
            baggageOnce: once.baggageText,
            baggageTwice: twice.baggageText,
            kgOnce: once.baggageKg,
            kgTwice: twice.baggageKg,
            shareOnce: once.shareUrl,
            shareTwice: twice.shareUrl,
          };
        }"""
    )
    assert idempotent["baggageOnce"] == "87 KG (+64 KG OVER 23 KG LIMIT)"
    assert idempotent["baggageTwice"] == idempotent["baggageOnce"]
    assert idempotent["kgOnce"] == 87
    assert idempotent["kgTwice"] == 87
    assert idempotent["shareTwice"] == idempotent["shareOnce"]
    assert console_errors == []
    assert page_errors == []
    assert external_requests == []


def test_all_png_formats_dimensions_artwork_fonts_and_qr_decode(
    harness_site: tuple[Path, str], browser_page: Page, tmp_path: Path
) -> None:
    """Export all 3 formats via UI downloads under _headers CSP and decode QR from raw PNG."""
    _, url = harness_site
    console_errors, page_errors, external_requests = _attach_watchers(browser_page)

    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    # Verify local Barlow font loaded cleanly
    barlow_loaded = browser_page.evaluate(
        """async () => {
          await document.fonts.load('700 48px Barlow');
          return Array.from(document.fonts).some(
            (f) => f.family.replace(/['"]/g, '') === 'Barlow' && f.status === 'loaded'
          );
        }"""
    )
    assert barlow_loaded is True, "Local Barlow font did not load"

    expected_url = "https://thisisnotanairport.com/#stfu-69-fuck-off"
    download_dir = tmp_path / "downloads"
    download_dir.mkdir()

    for fmt_id, (exp_w, exp_h) in EXPECTED_FORMATS.items():
        # Switch format via UI button
        browser_page.locator(f'button[data-export-format="{fmt_id}"]').click()
        # Wait for preview canvas to reflect selected format
        browser_page.wait_for_function(
            """(fmt) => {
              const c = document.querySelector('.export-preview-canvas');
              return c && c.getAttribute('data-export-format') === fmt;
            }""",
            arg=fmt_id,
        )

        canvas_meta = browser_page.evaluate(
            """() => {
              const c = document.querySelector('.export-preview-canvas');
              return {
                width: c.width,
                height: c.height,
                artwork: c.getAttribute('data-export-artwork'),
                qrUrl: c.getAttribute('data-export-qr-url'),
                qrX: Number(c.getAttribute('data-export-qr-x')),
                qrY: Number(c.getAttribute('data-export-qr-y')),
                qrSize: Number(c.getAttribute('data-export-qr-size')),
                qrScale: Number(c.getAttribute('data-export-qr-scale')),
                qrModules: Number(c.getAttribute('data-export-qr-modules')),
                qrQuietZone: Number(c.getAttribute('data-export-qr-quiet-zone')),
              };
            }"""
        )

        assert (canvas_meta["width"], canvas_meta["height"]) == (exp_w, exp_h)
        assert canvas_meta["artwork"] == "tux", (
            f"Expected approved tux.png artwork on {fmt_id}"
        )
        assert canvas_meta["qrUrl"] == expected_url
        assert canvas_meta["qrQuietZone"] >= 4

        # Trigger local browser download under strict _headers CSP
        with browser_page.expect_download() as dl_info:
            browser_page.locator('button[data-export-action="download"]').click()
        download = dl_info.value

        expected_filename = f"idgaf-pass-stfu-69-fuck-off-{fmt_id}.png"
        assert download.suggested_filename == expected_filename

        saved_path = download_dir / expected_filename
        download.save_as(str(saved_path))
        png_bytes = saved_path.read_bytes()
        assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        assert len(png_bytes) > 10_000

        # Decode actual PNG dimensions and scan QR straight from exported PNG pixels
        png_w, png_h, _ = parse_png_rgba(png_bytes)
        assert (png_w, png_h) == (exp_w, exp_h)

        decoded_qr = decode_qr_from_png_pixels(
            png_bytes,
            qr_x=canvas_meta["qrX"],
            qr_y=canvas_meta["qrY"],
            scale=canvas_meta["qrScale"],
            modules=canvas_meta["qrModules"],
            quiet_zone=canvas_meta["qrQuietZone"],
        )
        assert decoded_qr == expected_url
        assert "Captain" not in decoded_qr
        assert "Dramatic" not in decoded_qr
        assert "87" not in decoded_qr
        assert "paragraph" not in decoded_qr

    # Verify onExport callback recorded all 3 downloads
    events = browser_page.evaluate("() => window.__exportEvents")
    download_events = [e for e in events if e["action"] == "download"]
    assert [e["formatId"] for e in download_events] == ["story", "feed", "landscape"]
    assert console_errors == []
    assert page_errors == []
    assert external_requests == []


def test_personal_preview_xss_safety_copy_link_and_native_share(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    """Verify personal preview box, XSS safety, copy-link PII exclusion, and native share."""
    _, url = harness_site
    console_errors, page_errors, external_requests = _attach_watchers(browser_page)

    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    # Inject XSS-like personal details via pass update and refresh export panel
    browser_page.evaluate(
        """async () => {
          window.__xssTriggered = false;
          window.__passController.update({
            flightId: 'bye-404-nobody-asked',
            flight: 'BYE 404',
            destination: 'NOBODY ASKED',
            gate: 'G04',
            passengerName: '<img src=x onerror="window.__xssTriggered=true"> Karen',
            reason: '<script>window.__xssTriggered=true</script> Quitting loudly forever',
            baggage: { totalKg: 42, allowanceKg: 23 },
            seat: { seat: '42B', position: 'middle', label: 'Aft Lavatory', assigned: true }
          });
          await window.__exportController.refresh();
        }"""
    )

    review = browser_page.evaluate(
        """() => ({
          xss: window.__xssTriggered,
          injectedImgs: document.querySelectorAll('#export-root img').length,
          injectedScripts: document.querySelectorAll('#export-root script').length,
          passenger: document.querySelector('.export-review-passenger .export-review-value').textContent,
          reason: document.querySelector('.export-review-reason .export-review-value').textContent,
          shareUrl: document.querySelector('.export-review-shareUrl .export-review-value').textContent,
          shareBtnHidden: document.querySelector('button[data-export-action="share"]').hidden,
        })"""
    )

    assert review["xss"] is False
    assert review["injectedImgs"] == 0
    assert review["injectedScripts"] == 0
    assert "Karen" in review["passenger"]
    assert "Quitting loudly forever" in review["reason"]
    assert review["shareUrl"] == "https://thisisnotanairport.com/#bye-404-nobody-asked"
    assert "Karen" not in review["shareUrl"]
    # Headless Chromium has no navigator.share by default -> native share hidden
    assert review["shareBtnHidden"] is True

    # Test Copy flight link with mocked clipboard API
    copied = browser_page.evaluate(
        """async () => {
          let lastCopied = null;
          Object.defineProperty(navigator, 'clipboard', {
            configurable: true,
            value: {
              writeText: async (text) => { lastCopied = text; }
            }
          });
          await window.__exportController.copyLink();
          return {
            lastCopied,
            status: document.querySelector('.export-status').textContent,
          };
        }"""
    )
    assert (
        copied["lastCopied"] == "https://thisisnotanairport.com/#bye-404-nobody-asked"
    )
    assert "Karen" not in copied["lastCopied"]
    assert "Copied clean flight link" in copied["status"]

    # Test Native Share when browser supports navigator.share + navigator.canShare
    share_result = browser_page.evaluate(
        """async () => {
          let captured = null;
          Object.defineProperty(navigator, 'canShare', {
            configurable: true,
            value: (data) => Boolean(data && Array.isArray(data.files) && data.files.length === 1),
          });
          Object.defineProperty(navigator, 'share', {
            configurable: true,
            value: async (payload) => {
              captured = {
                title: payload.title,
                text: payload.text,
                url: payload.url,
                fileCount: payload.files ? payload.files.length : 0,
                fileName: payload.files && payload.files[0] ? payload.files[0].name : null,
                fileType: payload.files && payload.files[0] ? payload.files[0].type : null,
                fileSize: payload.files && payload.files[0] ? payload.files[0].size : 0,
              };
            },
          });

          const host = document.createElement('div');
          document.body.appendChild(host);
          const ctrl = window.IDGAFExport.mount(host, {
            getPassData: () => window.__passController.getPassData(),
          });
          await ctrl.ready;
          const shareButton = host.querySelector('button[data-export-action="share"]');
          const visible = !shareButton.hidden;
          const res = await ctrl.shareCurrent();
          ctrl.destroy();
          host.remove();
          return { visible, res, captured };
        }"""
    )
    assert share_result["visible"] is True
    assert share_result["res"]["shared"] is True
    assert share_result["res"]["method"] == "native-file"
    assert (
        share_result["captured"]["url"]
        == "https://thisisnotanairport.com/#bye-404-nobody-asked"
    )
    assert share_result["captured"]["fileCount"] == 1
    assert (
        share_result["captured"]["fileName"]
        == "idgaf-pass-bye-404-nobody-asked-feed.png"
    )
    assert share_result["captured"]["fileType"] == "image/png"
    assert share_result["captured"]["fileSize"] > 10_000
    assert console_errors == []
    assert page_errors == []
    assert external_requests == []


def test_print_trigger_and_one_page_print_layout(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    """Verify Print button triggers window.print() and export UI hides in print media."""
    _, url = harness_site
    console_errors, page_errors, external_requests = _attach_watchers(browser_page)

    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    browser_page.evaluate(
        """() => {
          window.__printCalls = 0;
          window.print = function () { window.__printCalls += 1; };
        }"""
    )
    browser_page.locator('button[data-export-action="print"]').click()

    print_state = browser_page.evaluate(
        """() => ({
          calls: window.__printCalls,
          status: document.querySelector('.export-status').textContent,
        })"""
    )
    assert print_state["calls"] == 1
    assert "print" in print_state["status"].lower()

    # Emulate print media and verify export panel hides while pass card fits one page
    browser_page.emulate_media(media="print")
    print_layout = browser_page.evaluate(
        """() => {
          const panel = document.querySelector('.export-panel');
          const pass = document.querySelector('.pass-card');
          return {
            exportDisplay: getComputedStyle(panel).display,
            passDisplay: getComputedStyle(pass).display,
            passHeight: Math.round(pass.getBoundingClientRect().height),
          };
        }"""
    )
    browser_page.emulate_media(media="screen")

    assert print_layout["exportDisplay"] == "none"
    assert print_layout["passDisplay"] != "none"
    # Standard US Letter / A4 printable content area is ~980px+ tall at 96dpi
    assert 150 < print_layout["passHeight"] < 900
    assert console_errors == []
    assert page_errors == []
    assert external_requests == []


def test_canvas_taint_resilience_fallback(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    """Verify file:// canvas taint SecurityError falls back cleanly without throwing."""
    _, url = harness_site
    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    result = browser_page.evaluate(
        """async () => {
          const origToBlob = HTMLCanvasElement.prototype.toBlob;
          let calls = 0;
          HTMLCanvasElement.prototype.toBlob = function (cb, type) {
            calls += 1;
            if (calls === 1) {
              throw new DOMException(
                'Tainted canvases may not be exported.',
                'SecurityError'
              );
            }
            return origToBlob.call(this, cb, type);
          };
          try {
            const blob = await window.IDGAFExport.exportPngBlob('feed', {
              flightId: 'taint-safe-test',
              flight: 'SAFE 01',
              destination: 'UNTAMPERED',
            });
            const head = new Uint8Array(await blob.slice(0, 8).arrayBuffer());
            return {
              calls,
              size: blob.size,
              type: blob.type,
              sig: Array.from(head),
            };
          } finally {
            HTMLCanvasElement.prototype.toBlob = origToBlob;
          }
        }"""
    )

    assert result["calls"] == 2
    assert result["type"] == "image/png"
    assert result["size"] > 5000
    assert result["sig"] == [137, 80, 78, 71, 13, 10, 26, 10]


def test_keyboard_navigation_responsive_and_reduced_motion(
    harness_site: tuple[Path, str], browser_page: Page
) -> None:
    """Check keyboard controls, zero overflow at 320/390/768/1280px, and reduced motion."""
    _, url = harness_site
    console_errors, page_errors, external_requests = _attach_watchers(browser_page)

    browser_page.goto(url, wait_until="networkidle")
    browser_page.evaluate("() => window.__exportController.ready")

    # Keyboard activation of Story format button via focus + Enter
    story_btn = browser_page.locator('button[data-export-format="story"]')
    story_btn.focus()
    browser_page.keyboard.press("Enter")
    assert story_btn.get_attribute("aria-pressed") == "true"

    # Tab to Feed format button and activate with Space
    browser_page.keyboard.press("Tab")
    browser_page.keyboard.press("Space")
    feed_btn = browser_page.locator('button[data-export-format="feed"]')
    assert feed_btn.get_attribute("aria-pressed") == "true"

    # Check zero horizontal overflow and >=44px touch targets across all 4 viewports
    for width in (320, 390, 768, 1280):
        browser_page.set_viewport_size({"width": width, "height": 900})
        metrics = browser_page.evaluate(
            """() => {
              const buttons = Array.from(
                document.querySelectorAll('#export-root button:not([hidden])')
              );
              return {
                overflow: document.documentElement.scrollWidth - window.innerWidth,
                minBtnHeight: Math.min(
                  ...buttons.map((b) => Math.round(b.getBoundingClientRect().height))
                ),
              };
            }"""
        )
        assert metrics["overflow"] <= 0, (
            f"Horizontal overflow at {width}px: {metrics['overflow']}px"
        )
        assert metrics["minBtnHeight"] >= 44, (
            f"Touch target below 44px at {width}px: {metrics['minBtnHeight']}px"
        )

    # Reduced motion check
    browser_page.emulate_media(reduced_motion="reduce")
    transition_dur = browser_page.evaluate(
        """() => getComputedStyle(
          document.querySelector('button[data-export-action="download"]')
        ).transitionDuration"""
    )
    browser_page.emulate_media(reduced_motion="no-preference")
    assert re.fullmatch(r"0s(?:,\s*0s)*", transition_dur.strip())
    assert console_errors == []
    assert page_errors == []
    assert external_requests == []
