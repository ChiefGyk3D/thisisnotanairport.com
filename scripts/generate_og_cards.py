#!/usr/bin/env python3
"""Deterministic offline generator for ChiefGyk3D International OG social cards.

Licensed under the Apache License, Version 2.0 (see LICENSE).

Reads canonical route metadata from data/og-cards.json and renders 1200x630 PNG
preview cards into public/og/<slug>.png using local Playwright Chromium and
local repo assets (public/BarlowCondensed_700Bold.ttf, public/tux.png,
public/sky.svg). Zero network access is permitted during rendering, and all
non-critical PNG chunks (EXIF, GPS, text, timestamps) are stripped.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CRITICAL_CHUNKS = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}
REQUIRED_CARD_FIELDS = (
    "slug",
    "path",
    "canonicalUrl",
    "title",
    "description",
    "headline",
    "subline",
    "flight",
    "destination",
    "fullDestination",
    "gate",
    "status",
    "scheduleId",
    "ogImage",
    "imagePath",
    "alt",
)
FIELD_LIMITS = {
    "flight": 8,
    "destination": 15,
    "gate": 3,
    "status": 12,
}
FORBIDDEN_DASHES = ("\u2014", "\u2013")
EXPECTED_WIDTH = 1200
EXPECTED_HEIGHT = 630
DEFAULT_MAX_BYTES = 122880  # 120 KiB

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_PATH = REPO_ROOT / "data" / "og-cards.json"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "public" / "og"


def load_manifest(data_path: Path) -> dict[str, Any]:
    """Load and validate data/og-cards.json."""
    raw = data_path.read_text(encoding="utf-8")
    for dash in FORBIDDEN_DASHES:
        if dash in raw:
            raise ValueError(
                f"Forbidden dash character U+{ord(dash):04X} found in {data_path}"
            )

    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("cards"), list):
        raise TypeError(f"Invalid manifest structure in {data_path}")

    dims = data.get("dimensions", {})
    if dims.get("width") != EXPECTED_WIDTH or dims.get("height") != EXPECTED_HEIGHT:
        raise ValueError(
            f"Manifest dimensions must be {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}, got {dims}"
        )

    seen_slugs: set[str] = set()
    seen_paths: set[str] = set()
    base_url = str(data.get("baseUrl", "")).rstrip("/")
    if not base_url.startswith("https://"):
        raise ValueError(f"Manifest baseUrl must start with https://, got {base_url!r}")

    for idx, card in enumerate(data["cards"]):
        if not isinstance(card, dict):
            raise TypeError(f"Card index {idx} is not an object")
        for field in REQUIRED_CARD_FIELDS:
            val = card.get(field)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(
                    f"Card index {idx} missing non-empty string field {field!r}"
                )
            for dash in FORBIDDEN_DASHES:
                if dash in val:
                    raise ValueError(
                        f"Card {card.get('slug', idx)} field {field!r} contains forbidden dash"
                    )

        slug = card["slug"]
        if not slug.isascii() or any(
            ch not in "abcdefghijklmnopqrstuvwxyz0123456789-" for ch in slug
        ):
            raise ValueError(f"Invalid slug {slug!r}")
        if slug in seen_slugs:
            raise ValueError(f"Duplicate slug {slug!r}")
        seen_slugs.add(slug)

        path = card["path"]
        if not path.startswith("/"):
            raise ValueError(f"Card {slug} path must start with '/': {path!r}")
        if path in seen_paths:
            raise ValueError(f"Duplicate path {path!r}")
        seen_paths.add(path)

        expected_image_path = f"/og/{slug}.png"
        if card["imagePath"] != expected_image_path:
            raise ValueError(
                f"Card {slug} imagePath must be {expected_image_path!r}, got {card['imagePath']!r}"
            )
        expected_og_image = f"{base_url}{expected_image_path}"
        if card["ogImage"] != expected_og_image:
            raise ValueError(
                f"Card {slug} ogImage must be {expected_og_image!r}, got {card['ogImage']!r}"
            )

        for field, max_len in FIELD_LIMITS.items():
            val = card[field]
            if not val.isascii():
                raise ValueError(f"Card {slug} field {field!r} must be ASCII: {val!r}")
            if val != val.upper():
                raise ValueError(
                    f"Card {slug} field {field!r} must be uppercase: {val!r}"
                )
            if len(val) > max_len:
                raise ValueError(
                    f"Card {slug} field {field!r} exceeds {max_len} chars ({len(val)}): {val!r}"
                )

    return data


def parse_png_chunks(png_bytes: bytes) -> list[tuple[bytes, bytes]]:
    """Parse raw PNG bytes into a list of (chunk_type, chunk_data) tuples."""
    if len(png_bytes) < 8 or png_bytes[:8] != PNG_SIGNATURE:
        raise ValueError("Invalid PNG signature")

    chunks: list[tuple[bytes, bytes]] = []
    offset = 8
    total = len(png_bytes)
    while offset < total:
        if offset + 12 > total:
            raise ValueError("Truncated PNG chunk header")
        length = struct.unpack(">I", png_bytes[offset : offset + 4])[0]
        chunk_type = png_bytes[offset + 4 : offset + 8]
        data_start = offset + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > total:
            raise ValueError(f"Truncated PNG chunk {chunk_type!r}")
        chunk_data = png_bytes[data_start:data_end]
        stored_crc = struct.unpack(">I", png_bytes[data_end:crc_end])[0]
        computed_crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
        if stored_crc != computed_crc:
            raise ValueError(f"CRC mismatch in PNG chunk {chunk_type!r}")
        chunks.append((chunk_type, chunk_data))
        offset = crc_end
        if chunk_type == b"IEND":
            break

    if not chunks or chunks[0][0] != b"IHDR" or chunks[-1][0] != b"IEND":
        raise ValueError("PNG missing IHDR or IEND")
    return chunks


def inspect_png(png_path: Path) -> dict[str, Any]:
    """Read PNG metadata, dimensions, chunk types, and basic pixel variance."""
    raw = png_path.read_bytes()
    chunks = parse_png_chunks(raw)
    ihdr = chunks[0][1]
    if len(ihdr) != 13:
        raise ValueError(f"Malformed IHDR chunk in {png_path}")
    width, height, bit_depth, color_type, compression, filter_method, interlace = (
        struct.unpack(">IIBBBBB", ihdr)
    )
    chunk_types = [ctype.decode("ascii", errors="replace") for ctype, _ in chunks]
    ancillary = [ctype for ctype, _ in chunks if ctype not in CRITICAL_CHUNKS]

    idat = b"".join(data for ctype, data in chunks if ctype == b"IDAT")
    decompressed = zlib.decompress(idat)
    sample_stride = max(1, len(decompressed) // 4096)
    unique_sample_bytes = len(set(decompressed[::sample_stride]))

    return {
        "path": str(png_path),
        "bytes": len(raw),
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "compression": compression,
        "filter_method": filter_method,
        "interlace": interlace,
        "chunk_types": chunk_types,
        "ancillary_chunks": [c.decode("ascii", errors="replace") for c in ancillary],
        "unique_sample_bytes": unique_sample_bytes,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def _pack_chunk(chunk_type: bytes, chunk_data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF
    return (
        struct.pack(">I", len(chunk_data))
        + chunk_type
        + chunk_data
        + struct.pack(">I", crc)
    )


def strip_and_recompress_png(png_bytes: bytes) -> bytes:
    """Strip all non-critical PNG chunks and recompress IDAT at zlib level 9."""
    chunks = parse_png_chunks(png_bytes)
    ihdr_data = chunks[0][1]
    plte_data = next((data for ctype, data in chunks if ctype == b"PLTE"), None)
    trns_data = next((data for ctype, data in chunks if ctype == b"tRNS"), None)
    idat_raw = zlib.decompress(
        b"".join(data for ctype, data in chunks if ctype == b"IDAT")
    )

    compressor = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=15, memLevel=9)
    recompressed = compressor.compress(idat_raw) + compressor.flush()

    out = bytearray(PNG_SIGNATURE)
    out.extend(_pack_chunk(b"IHDR", ihdr_data))
    if plte_data is not None:
        out.extend(_pack_chunk(b"PLTE", plte_data))
    if trns_data is not None:
        out.extend(_pack_chunk(b"tRNS", trns_data))
    out.extend(_pack_chunk(b"IDAT", recompressed))
    out.extend(_pack_chunk(b"IEND", b""))
    return bytes(out)


def maybe_optimize_png(png_path: Path, max_bytes: int) -> None:
    """Optionally run optipng if PNG exceeds target max_bytes and optipng is present."""
    if png_path.stat().st_size <= max_bytes:
        return
    optipng_bin = shutil.which("optipng")
    if not optipng_bin:
        return
    subprocess.run(
        [optipng_bin, "-o2", "-strip", "all", "-quiet", str(png_path)],
        check=True,
        timeout=30,
    )
    cleaned = strip_and_recompress_png(png_path.read_bytes())
    png_path.write_bytes(cleaned)


def _split_flap_tiles(text: str, width: int, is_gold: bool = False) -> str:
    padded = text.upper().ljust(width)[:width]
    field_cls = "field gold" if is_gold else "field"
    tiles = "".join(
        f'<span class="tile"><i>{html.escape(ch)}</i></span>' for ch in padded
    )
    return f'<div class="{field_cls}">{tiles}</div>'


def _format_headline(headline: str, accent: str | None) -> str:
    escaped = html.escape(headline)
    if accent and headline.endswith(accent):
        prefix = html.escape(headline[: len(headline) - len(accent)])
        accent_html = html.escape(accent)
        return f"{prefix}<em>{accent_html}</em>"
    return escaped


def build_card_html(
    card: dict[str, Any],
    font_b64: str,
    tux_b64: str,
    sky_b64: str,
    site_name: str,
) -> str:
    """Build deterministic self-contained HTML for a single 1200x630 OG card."""
    headline_html = _format_headline(card["headline"], card.get("headlineAccent"))
    headline_size = 66 if len(card["headline"]) > 20 else 76
    subline_html = html.escape(card["subline"])
    site_upper = html.escape(site_name.upper())
    path = card["path"]
    route_display = (
        "thisisnotanairport.com" if path == "/" else f"thisisnotanairport.com{path}"
    )
    route_html = html.escape(route_display)
    full_dest = card["fullDestination"]
    footer_note = (
        f"DEST: {full_dest.upper()}  /  ECONOMY MINUS"
        if full_dest.upper() != card["destination"].upper()
        else "ONE WAY  /  ECONOMY MINUS  /  NO APPLAUSE"
    )
    footer_note_html = html.escape(footer_note)

    flight_tiles = _split_flap_tiles(
        card["flight"], FIELD_LIMITS["flight"], is_gold=False
    )
    dest_tiles = _split_flap_tiles(
        card["destination"], FIELD_LIMITS["destination"], is_gold=True
    )
    gate_tiles = _split_flap_tiles(card["gate"], FIELD_LIMITS["gate"], is_gold=False)
    status_tiles = _split_flap_tiles(
        card["status"], FIELD_LIMITS["status"], is_gold=False
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
@font-face {{
  font-family: "BarlowCondensed";
  src: url("data:font/ttf;base64,{font_b64}") format("truetype");
  font-weight: 700;
  font-style: normal;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 1200px;
  height: 630px;
  overflow: hidden;
  background: #0f0f0f;
  color: #f8f6f1;
  font-family: "Liberation Sans", "DejaVu Sans", Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.canvas {{
  position: relative;
  width: 1200px;
  height: 630px;
  padding: 36px 52px 42px;
  background: #0f0f0f;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}}
.top-accent {{
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 6px;
  background: #fbb03b;
}}
.sky-art {{
  position: absolute;
  right: 26px;
  top: 86px;
  width: 420px;
  height: 154px;
  pointer-events: none;
  z-index: 1;
}}
.tux {{
  position: absolute;
  right: 54px;
  top: 24px;
  height: 248px;
  width: auto;
  z-index: 3;
}}
header {{
  position: relative;
  z-index: 2;
  max-width: 780px;
  padding-top: 6px;
}}
.eyebrow {{
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-weight: 700;
  font-size: 16px;
  letter-spacing: 2.2px;
  color: #fbb03b;
  margin-bottom: 10px;
}}
.eyebrow b {{
  font-family: "Liberation Sans", Arial, sans-serif;
  font-style: italic;
  font-weight: 900;
  font-size: 20px;
  letter-spacing: -1px;
}}
h1 {{
  font-family: "BarlowCondensed", sans-serif;
  font-weight: 700;
  font-size: {headline_size}px;
  line-height: 0.96;
  letter-spacing: -0.5px;
  color: #f8f6f1;
  text-transform: uppercase;
  margin-bottom: 14px;
}}
h1 em {{
  color: #fbb03b;
  font-style: normal;
}}
.subline {{
  font-size: 22px;
  line-height: 1.35;
  color: #d6d2c9;
  max-width: 685px;
}}
.board {{
  position: relative;
  z-index: 2;
  border: 1px solid #525252;
  border-radius: 14px;
  padding: 18px 26px 20px;
  background: #171717;
  box-shadow: inset 0 2px 0 rgba(255, 255, 255, 0.08), 0 0 0 4px #080808;
}}
.bar {{
  display: flex;
  align-items: center;
  gap: 14px;
  padding-bottom: 13px;
  border-bottom: 2px solid #fbb03b;
}}
.plane-icon {{
  width: 38px;
  height: 38px;
  flex-shrink: 0;
}}
.bar h2 {{
  font-family: "BarlowCondensed", sans-serif;
  font-weight: 700;
  font-size: 36px;
  line-height: 1;
  letter-spacing: 0.8px;
  color: #f8f6f1;
}}
.airline-tag {{
  margin-left: auto;
  font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-weight: 700;
  font-size: 14px;
  letter-spacing: 1.6px;
  color: #cccccc;
  text-transform: uppercase;
}}
.airline-tag span {{
  color: #fbb03b;
}}
.grid {{
  display: grid;
  grid-template-columns: 8fr 15fr 3fr 12fr;
  gap: 18px;
}}
.labels {{
  padding: 14px 0 8px;
  font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-weight: 700;
  font-size: 14px;
  letter-spacing: 1.8px;
  text-transform: uppercase;
  color: #fbb03b;
}}
.row {{
  padding: 6px 0 18px;
  border-bottom: 1px solid #303030;
}}
.field {{
  display: flex;
  gap: 2px;
  color: #f8f6f1;
}}
.field.gold {{
  color: #fbb03b;
}}
.tile {{
  flex: 1;
  position: relative;
  height: 58px;
  box-shadow: 0 2px 3px rgba(0, 0, 0, 0.85);
  white-space: pre;
}}
.tile i {{
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(180deg, #404040 0%, #303030 48%, #101010 49%, #141414 51%, #252525 52%, #323232 100%);
  border-radius: 4px;
  font-family: "BarlowCondensed", sans-serif;
  font-style: normal;
  font-weight: 700;
  font-size: 40px;
  line-height: 1;
  text-shadow: 0 1px 2px #000000;
}}
.tile::after {{
  content: "";
  position: absolute;
  top: 50%;
  left: 0;
  right: 0;
  height: 1.5px;
  background: rgba(0, 0, 0, 0.55);
}}
.board-footer {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 16px;
  gap: 16px;
}}
.footer-note {{
  font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
  font-weight: 700;
  font-size: 15px;
  letter-spacing: 1.3px;
  color: #d0ccc4;
  text-transform: uppercase;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}}
.route-pill {{
  background: #fbb03b;
  color: #101010;
  font-family: "BarlowCondensed", sans-serif;
  font-weight: 700;
  font-size: 24px;
  letter-spacing: 0.6px;
  padding: 7px 18px;
  border-radius: 6px;
  box-shadow: 0 3px 0 #946012;
  white-space: nowrap;
  flex-shrink: 0;
}}
</style>
</head>
<body>
<div class="canvas">
  <div class="top-accent"></div>
  <img class="sky-art" src="data:image/svg+xml;base64,{sky_b64}" alt="">
  <img class="tux" src="data:image/png;base64,{tux_b64}" alt="">
  <header>
    <div class="eyebrow"><b>///</b> {site_upper}</div>
    <h1>{headline_html}</h1>
    <p class="subline">{subline_html}</p>
  </header>
  <section class="board">
    <div class="bar">
      <svg class="plane-icon" viewBox="0 0 36 36" aria-hidden="true">
        <rect width="36" height="36" rx="4" fill="#fbb03b"/>
        <path fill="#101010" d="M4 27H32V30H4ZM4 15L7 14L12 17L17 15L10 7L14 6L24 12L30 10Q35 10 31 14L10 23Z"/>
      </svg>
      <h2>DEPARTURES</h2>
      <div class="airline-tag">IDGAF AIRLINES <span>//</span> BOARDING PASS READY</div>
    </div>
    <div class="grid labels">
      <span>Flight</span>
      <span>Destination</span>
      <span>Gate</span>
      <span>Status</span>
    </div>
    <div class="grid row">
      {flight_tiles}
      {dest_tiles}
      {gate_tiles}
      {status_tiles}
    </div>
    <div class="board-footer">
      <div class="footer-note">{footer_note_html}</div>
      <div class="route-pill">{route_html}</div>
    </div>
  </section>
</div>
</body>
</html>
"""


def select_cards(
    manifest: dict[str, Any], only: list[str] | None
) -> list[dict[str, Any]]:
    """Filter manifest cards by --only slugs if provided."""
    cards: list[dict[str, Any]] = manifest["cards"]
    if not only:
        return cards
    requested: list[str] = []
    for item in only:
        for slug in item.split(","):
            cleaned = slug.strip()
            if cleaned:
                requested.append(cleaned)
    by_slug = {card["slug"]: card for card in cards}
    unknown = [slug for slug in requested if slug not in by_slug]
    if unknown:
        raise ValueError(f"Unknown card slug(s): {', '.join(unknown)}")
    return [by_slug[slug] for slug in requested]


def render_cards(
    manifest: dict[str, Any],
    cards: list[dict[str, Any]],
    output_dir: Path,
) -> list[dict[str, Any]]:
    """Render selected OG cards offline using Playwright Chromium."""
    from playwright.sync_api import sync_playwright

    assets = manifest.get("assets", {})
    font_path = (
        REPO_ROOT / assets.get("font", "public/BarlowCondensed_700Bold.ttf")
    ).resolve()
    tux_path = (REPO_ROOT / assets.get("mascot", "public/tux.png")).resolve()
    sky_path = (REPO_ROOT / assets.get("sky", "public/sky.svg")).resolve()

    for asset_path in (font_path, tux_path, sky_path):
        if not asset_path.is_file():
            raise FileNotFoundError(f"Required local asset missing: {asset_path}")

    font_b64 = base64.b64encode(font_path.read_bytes()).decode("ascii")
    tux_b64 = base64.b64encode(tux_path.read_bytes()).decode("ascii")
    sky_b64 = base64.b64encode(sky_path.read_bytes()).decode("ascii")
    site_name = str(manifest.get("siteName", "ChiefGyk3D International"))
    max_bytes = int(manifest.get("maxBytes", DEFAULT_MAX_BYTES))

    output_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": EXPECTED_WIDTH, "height": EXPECTED_HEIGHT},
            device_scale_factor=1,
            reduced_motion="reduce",
        )
        page = context.new_page()
        page.set_default_timeout(15000)
        # Strictly offline: abort any external HTTP(S) requests.
        page.route("http://**", lambda route: route.abort())
        page.route("https://**", lambda route: route.abort())

        try:
            for card in cards:
                html_doc = build_card_html(
                    card=card,
                    font_b64=font_b64,
                    tux_b64=tux_b64,
                    sky_b64=sky_b64,
                    site_name=site_name,
                )
                page.set_content(html_doc, wait_until="load")
                page.evaluate("() => document.fonts.ready")
                raw_png = page.screenshot(type="png", full_page=False)
                clean_png = strip_and_recompress_png(raw_png)

                out_path = output_dir / f"{card['slug']}.png"
                out_path.write_bytes(clean_png)
                maybe_optimize_png(out_path, max_bytes=max_bytes)

                info = inspect_png(out_path)
                if info["width"] != EXPECTED_WIDTH or info["height"] != EXPECTED_HEIGHT:
                    raise RuntimeError(
                        f"Rendered {out_path} has wrong size {info['width']}x{info['height']}"
                    )
                if info["ancillary_chunks"]:
                    raise RuntimeError(
                        f"Rendered {out_path} retained ancillary chunks: {info['ancillary_chunks']}"
                    )
                if info["bytes"] > max_bytes:
                    raise RuntimeError(
                        f"Rendered {out_path} is {info['bytes']} bytes (exceeds {max_bytes})"
                    )
                results.append(info)
        finally:
            context.close()
            browser.close()

    return results


def check_cards(
    manifest: dict[str, Any],
    cards: list[dict[str, Any]],
    output_dir: Path,
    verify_render: bool = False,
) -> list[str]:
    """Validate generated PNG assets against manifest rules and optionally re-render."""
    errors: list[str] = []
    max_bytes = int(manifest.get("maxBytes", DEFAULT_MAX_BYTES))
    existing_hashes: dict[str, str] = {}

    for card in cards:
        slug = card["slug"]
        png_path = output_dir / f"{slug}.png"
        if not png_path.is_file():
            errors.append(f"Missing PNG: {png_path}")
            continue
        try:
            info = inspect_png(png_path)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Invalid PNG {png_path}: {exc}")
            continue

        if info["width"] != EXPECTED_WIDTH or info["height"] != EXPECTED_HEIGHT:
            errors.append(
                f"{png_path}: expected {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}, "
                f"got {info['width']}x{info['height']}"
            )
        if info["bytes"] > max_bytes:
            errors.append(
                f"{png_path}: size {info['bytes']} bytes exceeds limit {max_bytes}"
            )
        if info["ancillary_chunks"]:
            errors.append(
                f"{png_path}: disallowed ancillary chunks present: {info['ancillary_chunks']}"
            )
        if info["unique_sample_bytes"] < 8:
            errors.append(
                f"{png_path}: appears blank/uniform (unique sample bytes={info['unique_sample_bytes']})"
            )
        existing_hashes[slug] = info["sha256"]

    if verify_render and not errors:
        with tempfile.TemporaryDirectory(prefix="og-check-") as tmp_str:
            tmp_dir = Path(tmp_str)
            rendered = render_cards(manifest, cards, tmp_dir)
            for info in rendered:
                slug = Path(info["path"]).stem
                if existing_hashes.get(slug) != info["sha256"]:
                    errors.append(
                        f"{output_dir / f'{slug}.png'}: rendered hash {info['sha256'][:12]} "
                        f"differs from on-disk hash {existing_hashes.get(slug, '')[:12]}"
                    )

    return errors


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Generate or verify deterministic 1200x630 Open Graph PNG social cards."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_PATH,
        help="Path to og-cards.json manifest (default: data/og-cards.json).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output directory for generated PNGs (default: public/og).",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        default=None,
        help="Optional slug filter (space- or comma-separated), e.g. --only default fuckoff.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate manifest and existing PNGs in --output-dir without writing.",
    )
    parser.add_argument(
        "--verify-render",
        action="store_true",
        help="With --check, also re-render into a temp dir and verify byte-for-byte determinism.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    manifest = load_manifest(args.data)
    cards = select_cards(manifest, args.only)

    if args.check:
        errors = check_cards(
            manifest=manifest,
            cards=cards,
            output_dir=args.output_dir,
            verify_render=args.verify_render,
        )
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(f"OK: verified {len(cards)} OG card(s) in {args.output_dir}")
        return 0

    results = render_cards(manifest=manifest, cards=cards, output_dir=args.output_dir)
    for info in results:
        print(
            f"WROTE {info['path']} ({info['width']}x{info['height']}, "
            f"{info['bytes']} bytes, sha256={info['sha256'][:12]})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
