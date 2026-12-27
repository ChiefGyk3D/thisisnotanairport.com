"""Verification tests for static Open Graph social preview cards (#19)."""

from __future__ import annotations

import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import generate_og_cards as og

EXPECTED_SLUGS = [
    "default",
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
EXPECTED_PATHS = {
    "default": "/",
    "unfollow": "/unfollow",
    "fuckoff": "/fuckoff",
    "nobodyasked": "/nobodyasked",
    "cope": "/cope",
    "skillissue": "/skillissue",
    "touchgrass": "/touchgrass",
    "actually": "/actually",
    "archbtw": "/archbtw",
    "ai": "/ai",
    "404": "/404",
}
MAX_SIZE_BYTES = 150 * 1024
TARGET_COMPACT_BYTES = 120 * 1024
DATA_PATH = REPO_ROOT / "data" / "og-cards.json"
OG_DIR = REPO_ROOT / "public" / "og"
DOCS_PATH = REPO_ROOT / "docs" / "og-cards.md"
GENERATOR_PATH = REPO_ROOT / "scripts" / "generate_og_cards.py"


def _make_minimal_png(
    width: int,
    height: int,
    extra_chunks: list[tuple[bytes, bytes]] | None = None,
) -> bytes:
    """Create a minimal valid PNG in pure Python for negative testing."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    row = b"\x00" + (b"\x10\x20\x30" * width)
    raw = row * height
    idat = zlib.compress(raw, level=6)

    def pack(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    buf = bytearray(og.PNG_SIGNATURE)
    buf.extend(pack(b"IHDR", ihdr))
    for ctype, data in extra_chunks or []:
        buf.extend(pack(ctype, data))
    buf.extend(pack(b"IDAT", idat))
    buf.extend(pack(b"IEND", b""))
    return bytes(buf)


def test_manifest_schema_and_routes() -> None:
    """Validate data/og-cards.json covers default plus all 10 #18 reply routes cleanly."""
    raw = DATA_PATH.read_text(encoding="utf-8")
    assert "\u2014" not in raw, "Em dash found in data/og-cards.json"
    assert "\u2013" not in raw, "En dash found in data/og-cards.json"

    manifest = og.load_manifest(DATA_PATH)
    cards = manifest["cards"]
    slugs = [card["slug"] for card in cards]
    assert slugs == EXPECTED_SLUGS

    by_slug = {card["slug"]: card for card in cards}
    for slug, expected_path in EXPECTED_PATHS.items():
        card = by_slug[slug]
        assert card["path"] == expected_path
        expected_canonical = (
            "https://thisisnotanairport.com/"
            if expected_path == "/"
            else f"https://thisisnotanairport.com{expected_path}"
        )
        assert card["canonicalUrl"] == expected_canonical
        assert card["ogImage"] == f"https://thisisnotanairport.com/og/{slug}.png"
        assert card["imagePath"] == f"/og/{slug}.png"
        assert len(card["alt"]) >= 30
        assert len(card["flight"]) <= 8
        assert len(card["destination"]) <= 15
        assert len(card["gate"]) <= 3
        assert len(card["status"]) <= 12

    # Issue #18 explicit requirement: /ai goes to Artificial Incompetence International.
    ai_card = by_slug["ai"]
    assert "Artificial Incompetence International" in ai_card["fullDestination"]
    assert "Artificial Incompetence International" in ai_card["title"]
    assert "Artificial Incompetence International" in ai_card["alt"]

    # Ensure titles and descriptions are distinct across all 11 cards.
    assert len({card["title"] for card in cards}) == len(cards)
    assert len({card["description"] for card in cards}) == len(cards)


def test_docs_clean_and_complete() -> None:
    """Ensure docs/og-cards.md documents all routes, dimensions, and has zero em dashes."""
    doc_text = DOCS_PATH.read_text(encoding="utf-8")
    assert "\u2014" not in doc_text, "Em dash found in docs/og-cards.md"
    assert "\u2013" not in doc_text, "En dash found in docs/og-cards.md"
    assert "1200x630" in doc_text
    assert "og:image:alt" in doc_text
    assert "scripts/generate_og_cards.py" in doc_text
    for slug in EXPECTED_SLUGS:
        assert f"/og/{slug}.png" in doc_text


@pytest.mark.parametrize("slug", EXPECTED_SLUGS)
def test_generated_png_headers_size_variance_and_clean_chunks(slug: str) -> None:
    """Verify each static PNG has 1200x630 IHDR, compact size, variance, and zero leak chunks."""
    png_path = OG_DIR / f"{slug}.png"
    assert png_path.is_file(), f"Missing generated OG image: {png_path}"

    info = og.inspect_png(png_path)
    assert info["width"] == 1200
    assert info["height"] == 630
    assert info["bytes"] < MAX_SIZE_BYTES, (
        f"{png_path} exceeds 150 KB ({info['bytes']} bytes)"
    )
    assert info["bytes"] <= TARGET_COMPACT_BYTES, (
        f"{png_path} exceeds compact 120 KiB target ({info['bytes']} bytes)"
    )
    assert info["ancillary_chunks"] == [], (
        f"{png_path} contains disallowed ancillary chunks: {info['ancillary_chunks']}"
    )
    for forbidden in ("eXIf", "tEXt", "zTXt", "iTXt", "tIME", "JUMD"):
        assert forbidden not in info["chunk_types"]
    assert info["unique_sample_bytes"] >= 32, (
        f"{png_path} pixel variance too low ({info['unique_sample_bytes']})"
    )


def test_all_eleven_pngs_are_distinct() -> None:
    """Confirm every route renders a distinct image hash and no stray PNGs exist."""
    png_files = sorted(p.name for p in OG_DIR.glob("*.png"))
    expected_files = sorted(f"{slug}.png" for slug in EXPECTED_SLUGS)
    assert png_files == expected_files

    hashes = {
        og.inspect_png(OG_DIR / f"{slug}.png")["sha256"] for slug in EXPECTED_SLUGS
    }
    assert len(hashes) == len(EXPECTED_SLUGS)


def test_check_catches_wrong_dimensions_and_metadata_chunks(tmp_path: Path) -> None:
    """Verify validator rejects seeded wrong-dimension PNGs and PNGs with EXIF/tEXt chunks."""
    manifest = og.load_manifest(DATA_PATH)
    default_card = og.select_cards(manifest, ["default"])

    bad_size = tmp_path / "default.png"
    bad_size.write_bytes(_make_minimal_png(600, 315))
    size_errors = og.check_cards(manifest, default_card, tmp_path)
    assert any("expected 1200x630" in err for err in size_errors)

    bad_meta = tmp_path / "default.png"
    bad_meta.write_bytes(
        _make_minimal_png(
            1200,
            630,
            extra_chunks=[
                (b"tEXt", b"Software\x00LeakedHost"),
                (b"eXIf", b"Exif\x00\x00MM\x00*"),
            ],
        )
    )
    meta_errors = og.check_cards(manifest, default_card, tmp_path)
    assert any("disallowed ancillary chunks" in err for err in meta_errors)


def test_cli_check_passes_on_shipped_assets() -> None:
    """Run scripts/generate_og_cards.py --check against shipped public/og assets."""
    proc = subprocess.run(
        [sys.executable, str(GENERATOR_PATH), "--check"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK: verified 11 OG card(s)" in proc.stdout


def test_cli_end_to_end_only_default_output_dir(tmp_path: Path) -> None:
    """Run scripts/generate_og_cards.py --only default --output-dir <tmp_path> end-to-end."""
    proc = subprocess.run(
        [
            sys.executable,
            str(GENERATOR_PATH),
            "--only",
            "default",
            "--output-dir",
            str(tmp_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    out_png = tmp_path / "default.png"
    assert out_png.is_file()
    info = og.inspect_png(out_png)
    assert info["width"] == 1200
    assert info["height"] == 630
    assert info["bytes"] <= TARGET_COMPACT_BYTES
    assert info["ancillary_chunks"] == []
    assert info["unique_sample_bytes"] >= 32

    shipped_info = og.inspect_png(OG_DIR / "default.png")
    assert info["sha256"] == shipped_info["sha256"]

    # Confirm valid JSON serializability of manifest as well.
    parsed = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    assert len(parsed["cards"]) == 11
