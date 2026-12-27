#!/usr/bin/env python3
"""Playwright preflight smoke test for This Is Not an Airport."""

from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Final

from scripts.validate_flights import (
    DEFAULT_FLIGHTS_PATH,
    MAX_SECONDS,
    MIN_SECONDS,
    ROWS_PER_PAGE,
    validate_flights_file,
)

DEFAULT_INDEX_PATH: Final[Path] = Path("public/index.html")
REPO_PUBLIC_DIR: Final[Path] = (Path(__file__).resolve().parent / "public").resolve()
VIEWPORT_WIDTHS: Final[tuple[int, ...]] = (1280, 390, 320, 768)
VIEWPORT_HEIGHT: Final[int] = 900
EXPECTED_TILE_FACES: Final[int] = 258
MAX_ROTATION_TIMEOUT_MS: Final[int] = 25_000


def _is_inside(candidate: Path, parent: Path) -> bool:
    """Return True when candidate resolves inside or equal to parent."""
    try:
        candidate.resolve().relative_to(parent.resolve())
    except ValueError:
        return False
    return True


def _prepare_screenshots_dir(
    screenshots_dir: Path | None,
    index_path: Path,
    repo_public_dir: Path = REPO_PUBLIC_DIR,
) -> Path:
    """Create a fresh run-specific screenshot directory outside public/."""
    if screenshots_dir is None:
        return Path(tempfile.mkdtemp(prefix="airport-smoke-"))

    if screenshots_dir.is_symlink():
        raise ValueError(
            f"screenshots directory must not be a symlink: {screenshots_dir}"
        )

    index_dir = index_path.resolve().parent
    resolved_base = screenshots_dir.resolve()
    if _is_inside(resolved_base, repo_public_dir):
        raise ValueError(
            f"screenshots directory must be outside repository public "
            f"directory ({repo_public_dir})"
        )
    if _is_inside(resolved_base, index_dir):
        raise ValueError(
            f"screenshots directory must be outside index directory ({index_dir})"
        )
    if screenshots_dir.exists() and not screenshots_dir.is_dir():
        raise ValueError(f"screenshots path is not a directory: {screenshots_dir}")

    resolved_base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="airport-smoke-", dir=resolved_base))


def _assert_browser_flights_match(
    browser_flights: object, validated_flights: list[list[str]]
) -> None:
    """Verify browser-evaluated flights match validated_flights element-for-element."""
    if not isinstance(browser_flights, list):
        raise TypeError(
            f"Browser flights must be a list, got {type(browser_flights).__name__}"
        )
    if len(browser_flights) != len(validated_flights):
        raise AssertionError(
            f"Browser loaded {len(browser_flights)} flights, "
            f"expected {len(validated_flights)}"
        )
    for idx, (actual_row, expected_row) in enumerate(
        zip(browser_flights, validated_flights, strict=True), start=1
    ):
        if actual_row != expected_row:
            raise AssertionError(
                f"Browser flights row {idx} does not match validated flights: "
                f"browser={actual_row!r}, expected={expected_row!r}"
            )


def _compute_rotation_timeout_ms(raw_seconds: object) -> int:
    """Validate browser SECONDS bounds and cap the Playwright wait timeout."""
    if isinstance(raw_seconds, bool) or not isinstance(raw_seconds, (int, float)):
        raise TypeError(f"Browser SECONDS must be a finite number, got {raw_seconds!r}")
    seconds = float(raw_seconds)
    if not math.isfinite(seconds):
        raise ValueError(f"Browser SECONDS must be finite, got {raw_seconds!r}")
    if seconds < MIN_SECONDS or seconds > MAX_SECONDS:
        raise ValueError(
            f"Browser SECONDS={seconds} is outside allowed bounds "
            f"[{MIN_SECONDS:g}, {MAX_SECONDS:g}]"
        )
    return min(int((seconds + 4) * 1000), MAX_ROTATION_TIMEOUT_MS)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate public/flights.js statically, then run the Chromium "
            "Playwright smoke test against public/index.html."
        )
    )
    parser.add_argument(
        "--flights-file",
        type=Path,
        default=DEFAULT_FLIGHTS_PATH,
        help="Path to flights.js to validate before launching Chromium.",
    )
    parser.add_argument(
        "--index-file",
        type=Path,
        default=DEFAULT_INDEX_PATH,
        help="Path to index.html to open in Chromium.",
    )
    parser.add_argument(
        "--keep-screenshots",
        action="store_true",
        help="Keep temporary viewport screenshots after the run finishes.",
    )
    parser.add_argument(
        "--screenshots-dir",
        type=Path,
        default=None,
        help=(
            "Parent directory outside repository public/ and the index "
            "directory; each run writes screenshots into a fresh subdirectory "
            "(defaults to the system temporary directory)."
        ),
    )
    return parser


def run_smoke_test(
    flights_path: Path,
    index_path: Path,
    keep_screenshots: bool = False,
    screenshots_dir: Path | None = None,
) -> int:
    """Run static flight validation followed by Playwright browser checks."""
    validated_flights, errors = validate_flights_file(flights_path)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    expected_pages = len(validated_flights) // ROWS_PER_PAGE
    if not index_path.is_file():
        print(f"ERROR: index file not found: {index_path}", file=sys.stderr)
        return 1

    try:
        run_screenshots_dir = _prepare_screenshots_dir(screenshots_dir, index_path)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    created_files: list[Path] = []
    page_errors: list[str] = []
    console_errors: list[str] = []

    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--mute-audio"])
            try:
                page = browser.new_page()
                page.on("pageerror", lambda exc: page_errors.append(str(exc)))
                page.on(
                    "console",
                    lambda msg: (
                        console_errors.append(msg.text) if msg.type == "error" else None
                    ),
                )
                page.set_default_timeout(5000)
                page.goto(index_path.resolve().as_uri())

                browser_flights = page.evaluate("flights")
                _assert_browser_flights_match(browser_flights, validated_flights)
                browser_flights_len = len(validated_flights)
                assert browser_flights_len % ROWS_PER_PAGE == 0, (
                    f"Browser flights length {browser_flights_len} is not divisible by "
                    f"{ROWS_PER_PAGE}"
                )
                base_page_count = browser_flights_len // ROWS_PER_PAGE
                assert base_page_count == expected_pages, (
                    f"Derived page_count={base_page_count} != expected {expected_pages}"
                )
                board_pages = int(page.evaluate("pages"))
                assert board_pages >= base_page_count, (
                    f"Board pages={board_pages} < base {base_page_count}"
                )
                page_count = board_pages

                overflow_rows = page.evaluate(
                    "flights.filter(r => r.some((s, i) => s.length > widths[i + 1]))"
                )
                assert not overflow_rows, f"Overlong flight rows: {overflow_rows}"

                for width in VIEWPORT_WIDTHS:
                    page.set_viewport_size({"width": width, "height": VIEWPORT_HEIGHT})
                    shot_path = run_screenshots_dir / f"airport-{width}.png"
                    if os.path.lexists(shot_path):
                        raise RuntimeError(
                            f"Refusing to overwrite existing screenshot path: "
                            f"{shot_path}"
                        )
                    page.screenshot(path=str(shot_path), full_page=True)
                    created_files.append(shot_path)
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    ), f"Horizontal overflow at width {width}px"

                gate_overlay = page.locator("[data-pa-gate-overlay]")
                if gate_overlay.count() > 0 and gate_overlay.is_visible():
                    page.click('[data-pa-gate-action="enter"]')

                page.click("#pause")
                assert int(page.evaluate("page")) == 0, (
                    f"Expected initial page 0, got {page.evaluate('page')}"
                )

                # Verify dynamic wraparound: 0 -> last on Prev, last -> 0 on Next.
                page.click("#prev")
                assert int(page.evaluate("page")) == page_count - 1, (
                    f"Prev from page 0 expected {page_count - 1}, "
                    f"got {page.evaluate('page')}"
                )
                page.click("#next")
                assert int(page.evaluate("page")) == 0, (
                    f"Next from page {page_count - 1} expected 0, "
                    f"got {page.evaluate('page')}"
                )

                # Step through every page and wrap to 0, checking boarding pass.
                for step in range(1, page_count + 1):
                    page.click("#next")
                    expected_page = step % page_count
                    actual_page = int(page.evaluate("page"))
                    assert actual_page == expected_page, (
                        f"Step {step}: expected page {expected_page}, got {actual_page}"
                    )

                    page.click("#leave")
                    dialog = page.locator("dialog")
                    assert dialog.is_visible(), (
                        f"Boarding pass dialog did not open on page {actual_page}"
                    )
                    time_val, flight_val, dest_val, gate_val, _status = page.evaluate(
                        "schedule[page * 6 + 2]"
                    )
                    assert page.locator("#dest").text_content() == dest_val, (
                        f"Page {actual_page}: #dest mismatch "
                        f"({page.locator('#dest').text_content()!r} != {dest_val!r})"
                    )
                    expected_details = (
                        f"{flight_val}  /  GATE {gate_val}  /  {time_val}"
                    )
                    actual_details = page.locator("#details").text_content()
                    assert actual_details == expected_details, (
                        f"Page {actual_page}: #details mismatch "
                        f"({actual_details!r} != {expected_details!r})"
                    )
                    page.keyboard.press("Escape")
                    assert not dialog.is_visible(), (
                        f"Boarding pass dialog did not close on page {actual_page}"
                    )

                page.click("#sound")
                page.click("#prev")
                assert int(page.evaluate("page")) == page_count - 1
                page.wait_for_timeout(1200)
                print(
                    page.locator(".tile i").count(),
                    page.locator("#page").inner_text(),
                )

                page.emulate_media(reduced_motion="reduce")
                page.click("#next")
                assert int(page.evaluate("page")) == 0
                assert page.locator(".tile i").count() == EXPECTED_TILE_FACES

                assert not page_errors, f"Uncaught page errors: {page_errors}"
                assert not console_errors, f"Console errors: {console_errors}"

                rotation_timeout_ms = _compute_rotation_timeout_ms(
                    page.evaluate("SECONDS")
                )
                page.emulate_media(reduced_motion="no-preference")
                # Flush two animation frames plus a short settle so any async
                # MediaQueryList onchange handler fires before checking #pause
                # (keeps main and #3 both deterministic with zero click race).
                page.evaluate(
                    "() => new Promise(r => requestAnimationFrame(() => "
                    "requestAnimationFrame(() => setTimeout(r, 50))))"
                )
                pause_btn = page.locator("#pause")
                if pause_btn.get_attribute("aria-label") == "Resume rotation":
                    pause_btn.click()
                assert pause_btn.get_attribute("aria-label") == "Pause rotation", (
                    "Board remained paused before waiting for timed rotation"
                )
                page.wait_for_function("page === 1", timeout=rotation_timeout_ms)

                assert not page_errors, f"Uncaught page errors: {page_errors}"
                assert not console_errors, f"Console errors: {console_errors}"
                print(f"Preflight smoke test passed ({page_count} pages verified)")
            finally:
                browser.close()
    finally:
        if keep_screenshots:
            print(f"Screenshots kept in: {run_screenshots_dir}")
        else:
            for file_path in created_files:
                if file_path.exists() and not file_path.is_symlink():
                    file_path.unlink()
            if run_screenshots_dir.exists():
                try:
                    run_screenshots_dir.rmdir()
                except OSError:
                    pass

    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for the Playwright smoke test."""
    args = _build_parser().parse_args(argv)
    return run_smoke_test(
        flights_path=args.flights_file,
        index_path=args.index_file,
        keep_screenshots=args.keep_screenshots,
        screenshots_dir=args.screenshots_dir,
    )


if __name__ == "__main__":
    raise SystemExit(main())
