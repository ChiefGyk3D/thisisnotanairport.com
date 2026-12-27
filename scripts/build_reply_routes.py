#!/usr/bin/env python3
"""Validate data/reply-routes.json and deterministically build static reply route pages."""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "reply-routes.json"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "public"

EXPECTED_SLUGS: tuple[str, ...] = (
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
)
BOARD_WIDTHS: dict[str, int] = {
    "flight": 8,
    "destination": 15,
    "gate": 3,
    "status": 12,
}
REQUIRED_TOP_KEYS = {"version", "siteName", "baseUrl", "ogImageDimensions", "routes"}
REQUIRED_ROUTE_KEYS = {
    "slug",
    "path",
    "canonicalUrl",
    "title",
    "description",
    "headline",
    "headlineAccent",
    "subline",
    "punchline",
    "airline",
    "flight",
    "destination",
    "fullDestination",
    "gate",
    "status",
    "scheduleId",
    "boardFallbackId",
    "boardingClass",
    "seat",
    "baggageNote",
    "paId",
    "paTitle",
    "announcement",
    "ogImage",
    "imagePath",
    "alt",
}
SLUG_RE = re.compile(r"^[a-z0-9]+$")
SCHEDULE_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PA_ID_RE = re.compile(r"^pa-[0-9]{2}-[a-z0-9-]+$")
MAX_INPUT_BYTES = 256 * 1024


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        obj[key] = value
    return obj


def _is_printable_ascii(text: str) -> bool:
    return all(32 <= ord(ch) <= 126 for ch in text)


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def load_manifest(path: Path) -> dict[str, Any]:
    """Load reply routes JSON safely, rejecting oversized files and duplicate keys."""
    raw_bytes = path.read_bytes()
    if len(raw_bytes) > MAX_INPUT_BYTES:
        raise ValueError(
            f"Manifest {path} is {len(raw_bytes)} bytes, exceeding {MAX_INPUT_BYTES} byte cap."
        )
    raw = raw_bytes.decode("utf-8")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(data, dict):
        raise TypeError("Top-level reply-routes manifest must be a JSON object.")
    return data


def validate_manifest(data: dict[str, Any]) -> list[str]:
    """Validate reply-routes manifest schema, OG contract, board limits, and hygiene."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Top-level manifest must be a JSON object."]

    keys = set(data.keys())
    missing_top = sorted(REQUIRED_TOP_KEYS - keys)
    unknown_top = sorted(keys - REQUIRED_TOP_KEYS)
    if missing_top:
        errors.append(f"Top-level missing key(s): {', '.join(missing_top)}.")
    if unknown_top:
        errors.append(f"Top-level unknown key(s): {', '.join(unknown_top)}.")

    if not _is_positive_int(data.get("version")):
        errors.append("version: must be a positive integer.")

    site_name = data.get("siteName")
    if (
        not isinstance(site_name, str)
        or not site_name.strip()
        or not _is_printable_ascii(site_name)
    ):
        errors.append("siteName: must be a non-empty printable ASCII string.")

    base_url = data.get("baseUrl")
    if (
        not isinstance(base_url, str)
        or not base_url.startswith("https://")
        or base_url.endswith("/")
        or any(ch.isspace() for ch in base_url)
        or not _is_printable_ascii(base_url)
    ):
        errors.append(
            "baseUrl: must be a printable ASCII https:// URL with no trailing slash."
        )

    dims = data.get("ogImageDimensions")
    if not isinstance(dims, dict) or set(dims.keys()) != {"width", "height"}:
        errors.append("ogImageDimensions: must be an object with width and height.")
    else:
        if dims.get("width") != 1200 or dims.get("height") != 630:
            errors.append(
                f"ogImageDimensions: expected 1200x630, got {dims.get('width')}x{dims.get('height')}."
            )

    routes = data.get("routes")
    if not isinstance(routes, list):
        errors.append("routes: must be a JSON array.")
        return errors

    seen_slugs: set[str] = set()
    seen_titles: set[str] = set()
    seen_descriptions: set[str] = set()
    seen_schedule_ids: set[str] = set()

    for idx, route in enumerate(routes):
        loc = f"routes[{idx}]"
        if not isinstance(route, dict):
            errors.append(f"{loc}: must be a JSON object.")
            continue

        rkeys = set(route.keys())
        missing = sorted(REQUIRED_ROUTE_KEYS - rkeys)
        unknown = sorted(rkeys - REQUIRED_ROUTE_KEYS)
        if missing:
            errors.append(f"{loc}: missing field(s): {', '.join(missing)}.")
        if unknown:
            errors.append(f"{loc}: unknown field(s): {', '.join(unknown)}.")

        for field in sorted(REQUIRED_ROUTE_KEYS & rkeys):
            val = route[field]
            if not isinstance(val, str) or not val.strip():
                errors.append(f"{loc}.{field}: must be a non-empty string.")
                continue
            if "\u2014" in val or "\u2013" in val:
                errors.append(f"{loc}.{field}: em/en dashes are forbidden.")
            if not _is_printable_ascii(val):
                errors.append(f"{loc}.{field}: must contain printable ASCII only.")
            if val != val.strip():
                errors.append(
                    f"{loc}.{field}: must not have leading or trailing whitespace."
                )

        slug = route.get("slug", "")
        if isinstance(slug, str):
            if not SLUG_RE.match(slug):
                errors.append(f"{loc}.slug: {slug!r} must match ^[a-z0-9]+$.")
            elif slug in seen_slugs:
                errors.append(f"{loc}.slug: duplicate slug {slug!r}.")
            else:
                seen_slugs.add(slug)

        if isinstance(slug, str) and isinstance(base_url, str):
            expected_path = f"/{slug}"
            expected_canonical = f"{base_url}/{slug}"
            expected_og_image = f"{base_url}/og/{slug}.png"
            expected_image_path = f"/og/{slug}.png"
            if route.get("path") != expected_path:
                errors.append(
                    f"{loc}.path: expected {expected_path!r}, got {route.get('path')!r}."
                )
            if route.get("canonicalUrl") != expected_canonical:
                errors.append(
                    f"{loc}.canonicalUrl: expected {expected_canonical!r}, got {route.get('canonicalUrl')!r}."
                )
            if route.get("ogImage") != expected_og_image:
                errors.append(
                    f"{loc}.ogImage: expected {expected_og_image!r}, got {route.get('ogImage')!r}."
                )
            if route.get("imagePath") != expected_image_path:
                errors.append(
                    f"{loc}.imagePath: expected {expected_image_path!r}, got {route.get('imagePath')!r}."
                )

        headline = route.get("headline", "")
        accent = route.get("headlineAccent", "")
        if (
            isinstance(headline, str)
            and isinstance(accent, str)
            and accent not in headline
        ):
            errors.append(
                f"{loc}.headlineAccent: {accent!r} must appear inside headline {headline!r}."
            )

        for field, max_width in BOARD_WIDTHS.items():
            val = route.get(field, "")
            if not isinstance(val, str):
                continue
            if val != val.upper():
                errors.append(f"{loc}.{field}: {val!r} must be uppercase ASCII.")
            if len(val) > max_width:
                errors.append(
                    f"{loc}.{field}: {val!r} is {len(val)} chars, exceeding max {max_width}."
                )

        for id_field in ("scheduleId", "boardFallbackId"):
            val = route.get(id_field, "")
            if isinstance(val, str) and (
                len(val) > 64 or not SCHEDULE_ID_RE.match(val)
            ):
                errors.append(f"{loc}.{id_field}: invalid schedule ID slug {val!r}.")

        sched_id = route.get("scheduleId", "")
        if isinstance(sched_id, str):
            if sched_id in seen_schedule_ids:
                errors.append(f"{loc}.scheduleId: duplicate scheduleId {sched_id!r}.")
            seen_schedule_ids.add(sched_id)

        pa_id = route.get("paId", "")
        if isinstance(pa_id, str) and not PA_ID_RE.match(pa_id):
            errors.append(f"{loc}.paId: invalid PA track ID {pa_id!r}.")

        title = route.get("title", "")
        if isinstance(title, str):
            if title in seen_titles:
                errors.append(f"{loc}.title: duplicate title {title!r}.")
            seen_titles.add(title)

        desc = route.get("description", "")
        if isinstance(desc, str):
            if desc in seen_descriptions:
                errors.append(f"{loc}.description: duplicate description {desc!r}.")
            seen_descriptions.add(desc)

        if slug == "ai":
            full_dest = route.get("fullDestination", "")
            if full_dest != "Artificial Incompetence International":
                errors.append(
                    f"{loc}.fullDestination: /ai must route to 'Artificial Incompetence International'."
                )

    actual_slugs = tuple(r.get("slug") for r in routes if isinstance(r, dict))
    if actual_slugs != EXPECTED_SLUGS:
        errors.append(
            f"routes: expected exact 10 slugs {EXPECTED_SLUGS!r}, got {actual_slugs!r}."
        )

    return errors


def _render_headline(headline: str, accent: str) -> str:
    idx = headline.find(accent)
    if idx < 0:
        return html.escape(headline, quote=True)
    before = html.escape(headline[:idx], quote=True)
    highlighted = html.escape(accent, quote=True)
    after = html.escape(headline[idx + len(accent) :], quote=True)
    return f"{before}<em>{highlighted}</em>{after}"


def _render_flap_field(value: str, width: int, extra_class: str = "") -> str:
    padded = value.ljust(width)
    tiles = []
    for ch in padded:
        escaped_ch = html.escape(ch, quote=True)
        tiles.append(f'<span class="route-tile"><i>{escaped_ch}</i></span>')
    cls = f"route-field {extra_class}".strip()
    return f'<span class="{cls}" aria-hidden="true">{"".join(tiles)}</span>'


def render_route_html(manifest: dict[str, Any], route: dict[str, Any]) -> str:
    """Deterministically render one strict-CSP static reply route HTML page."""

    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    site_name = esc(manifest["siteName"])
    og_w = int(manifest["ogImageDimensions"]["width"])
    og_h = int(manifest["ogImageDimensions"]["height"])

    slug = route["slug"]
    path = esc(route["path"])
    canonical_url = esc(route["canonicalUrl"])
    title = esc(route["title"])
    description = esc(route["description"])
    og_image = esc(route["ogImage"])
    alt_text = esc(route["alt"])

    headline_html = _render_headline(route["headline"], route["headlineAccent"])
    subline = esc(route["subline"])
    punchline = esc(route["punchline"])

    airline = esc(route["airline"])
    flight_display = esc(" ".join(route["flight"].split()))
    full_dest = esc(route["fullDestination"])
    gate = esc(route["gate"])
    status = esc(route["status"])
    schedule_id = esc(route["scheduleId"])
    boarding_class = esc(route["boardingClass"])
    seat = esc(route["seat"])
    baggage_note = esc(route["baggageNote"])
    pa_id = esc(route["paId"])
    pa_title = esc(route["paTitle"])
    announcement = esc(route["announcement"])

    board_sr_summary = esc(
        f"Flight {' '.join(route['flight'].split())} to {route['fullDestination']}, "
        f"Gate {route['gate']}, Status {route['status']}."
    )

    flight_tiles = _render_flap_field(route["flight"], BOARD_WIDTHS["flight"])
    dest_tiles = _render_flap_field(
        route["destination"], BOARD_WIDTHS["destination"], "route-field-dest"
    )
    gate_tiles = _render_flap_field(route["gate"], BOARD_WIDTHS["gate"])
    status_tiles = _render_flap_field(route["status"], BOARD_WIDTHS["status"])

    terminal_flight_href = esc(f"../index.html#{route['scheduleId']}")

    lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{title}</title>",
        f'<meta name="description" content="{description}">',
        f'<link rel="canonical" href="{canonical_url}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{site_name}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{description}">',
        f'<meta property="og:url" content="{canonical_url}">',
        f'<meta property="og:image" content="{og_image}">',
        '<meta property="og:image:type" content="image/png">',
        f'<meta property="og:image:width" content="{og_w}">',
        f'<meta property="og:image:height" content="{og_h}">',
        f'<meta property="og:image:alt" content="{alt_text}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{description}">',
        f'<meta name="twitter:image" content="{og_image}">',
        f'<meta name="twitter:image:alt" content="{alt_text}">',
        '<link rel="icon" href="../tux.png">',
        '<link rel="stylesheet" href="../route.css">',
        "</head>",
        f'<body data-route-slug="{esc(slug)}" data-schedule-id="{schedule_id}">',
        '<main class="route-main">',
        '<header class="route-header">',
        '<div class="route-header-copy">',
        '<small class="route-eyebrow"><b>///</b> CHIEFGYK3D INTERNATIONAL</small>',
        f"<h1>{headline_html}</h1>",
        f'<p class="route-subline">{subline}</p>',
        "</div>",
        '<img class="route-mascot" src="../tux.png" alt="Renegade Tux giving you the finger" width="1191" height="1321">',
        "</header>",
        '<section class="route-board" aria-labelledby="route-board-title">',
        '<div class="route-bar">',
        (
            '<svg class="route-plane" viewBox="0 0 36 36" aria-hidden="true">'
            '<rect width="36" height="36" rx="4" fill="#fbb03b"/>'
            '<path d="M4 27H32V30H4ZM4 15L7 14L12 17L17 15L10 7L14 6L24 12L30 10Q35 10 31 14L10 23Z" fill="#0f0f0f"/>'
            "</svg>"
        ),
        f'<h2 id="route-board-title">GATE {gate} DEPARTURE</h2>',
        f'<span class="route-badge">ROUTE {path}</span>',
        "</div>",
        f'<p class="sr-only">{board_sr_summary}</p>',
        '<div class="route-flight-grid">',
        '<div class="route-cell route-cell-flight">',
        '<span class="route-col-label" aria-hidden="true">Flight</span>',
        flight_tiles,
        "</div>",
        '<div class="route-cell route-cell-dest">',
        '<span class="route-col-label" aria-hidden="true">Destination</span>',
        dest_tiles,
        "</div>",
        '<div class="route-cell route-cell-gate">',
        '<span class="route-col-label" aria-hidden="true">Gate</span>',
        gate_tiles,
        "</div>",
        '<div class="route-cell route-cell-status">',
        '<span class="route-col-label" aria-hidden="true">Status</span>',
        status_tiles,
        "</div>",
        "</div>",
        f'<p class="route-punchline">{punchline}</p>',
        "</section>",
        '<div class="route-cards">',
        '<section class="route-pass" aria-labelledby="route-pass-title">',
        f'<p class="route-pass-kicker">{airline} / CHIEFGYK3D INTERNATIONAL</p>',
        '<h2 id="route-pass-title">BOARDING PASS</h2>',
        f'<p class="route-pass-class">{boarding_class}</p>',
        f'<p class="route-pass-dest">{full_dest}</p>',
        '<dl class="route-pass-details">',
        f"<div><dt>Flight</dt><dd>{flight_display}</dd></div>",
        f"<div><dt>Gate</dt><dd>{gate}</dd></div>",
        f"<div><dt>Status</dt><dd>{status}</dd></div>",
        f"<div><dt>Seat</dt><dd>{seat}</dd></div>",
        f'<div><dt>Schedule ID</dt><dd class="route-mono">{schedule_id}</dd></div>',
        "</dl>",
        f'<p class="route-pass-note">{baggage_note}</p>',
        '<div class="route-actions">',
        f'<a class="route-btn route-btn-primary" id="route-open-board" href="{terminal_flight_href}">Open Flight on Board</a>',
        '<a class="route-btn" id="route-all-departures" href="../index.html">All Departures</a>',
        '<button type="button" class="route-btn" id="route-print">Print Pass</button>',
        "</div>",
        "</section>",
        '<section class="route-pa" aria-labelledby="route-pa-heading">',
        '<div class="route-pa-head">',
        '<span class="route-pa-pill">GATE PA TRANSCRIPT</span>',
        f'<h2 id="route-pa-heading">{pa_title}</h2>',
        "</div>",
        f'<blockquote class="route-pa-transcript" id="route-pa-transcript">{announcement}</blockquote>',
        '<div class="route-pa-controls">',
        f'<button type="button" class="route-btn route-pa-btn" id="route-pa-play" aria-pressed="false" data-pa-id="{pa_id}" data-audio-ready="false">Play Gate PA Chime</button>',
        "</div>",
        '<p class="route-pa-status" id="route-pa-status" role="status" aria-live="polite">Audio is off by default. Full gate announcement transcript shown above.</p>',
        "</section>",
        "</div>",
        '<footer class="route-footer">',
        '<p class="route-privacy">Static scripted gate. No tracking, cookies, or passenger data collected.</p>',
        '<a class="route-footer-link" href="../index.html">Return to Main Departures Terminal</a>',
        "</footer>",
        "</main>",
        '<script src="../route.js" defer></script>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines) + "\n"


def check_routes(manifest: dict[str, Any], output_dir: Path) -> list[str]:
    """Verify all 10 generated route pages exist and match deterministic output byte-for-byte."""
    errors: list[str] = []
    for route in manifest["routes"]:
        slug = route["slug"]
        out_path = output_dir / slug / "index.html"
        expected = render_route_html(manifest, route)
        if not out_path.is_file():
            errors.append(f"DRIFT: missing {out_path}")
            continue
        actual = out_path.read_text(encoding="utf-8")
        if actual != expected:
            diff = "".join(
                difflib.unified_diff(
                    actual.splitlines(keepends=True),
                    expected.splitlines(keepends=True),
                    fromfile=str(out_path),
                    tofile=f"{out_path} (expected)",
                    n=2,
                )
            )
            errors.append(f"DRIFT: {out_path} is out of date.\n{diff[:2000]}")
    return errors


def write_routes(manifest: dict[str, Any], output_dir: Path) -> list[Path]:
    """Generate all 10 static clean-URL reply route pages under output_dir/<slug>/index.html."""
    written: list[Path] = []
    for route in manifest["routes"]:
        slug = route["slug"]
        out_path = output_dir / slug / "index.html"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_route_html(manifest, route), encoding="utf-8")
        written.append(out_path)
    return written


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate data/reply-routes.json and build static reply route pages."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to reply routes JSON manifest (default: data/reply-routes.json).",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Output web root directory (default: public).",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--write",
        action="store_true",
        help="Write all 10 static reply route pages (default when --check is omitted).",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Fail non-zero if any generated reply route page is missing or drifted.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        manifest = load_manifest(args.input)
    except (OSError, UnicodeDecodeError, ValueError, TypeError) as exc:
        print(f"ERROR: failed to load {args.input}: {exc}", file=sys.stderr)
        return 1

    errors = validate_manifest(manifest)
    if errors:
        print(
            f"ERROR: reply-routes validation failed ({len(errors)} error(s)):",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if args.check:
        drift_errors = check_routes(manifest, args.output_dir)
        if drift_errors:
            for err in drift_errors:
                print(err, file=sys.stderr)
            print(
                "Run: python3 scripts/build_reply_routes.py --write",
                file=sys.stderr,
            )
            return 1
        print(
            f"OK: verified {len(manifest['routes'])} reply route page(s) match {args.input}."
        )
        return 0

    written = write_routes(manifest, args.output_dir)
    print(f"WROTE: {len(written)} reply route page(s) under {args.output_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
