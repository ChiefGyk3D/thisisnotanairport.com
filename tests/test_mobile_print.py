"""Automated mobile viewport and print media checks for issue #2.

These Playwright Chromium tests verify layout, dialog behavior, focus return,
muted-by-default sound state, and @media print / PDF output. They complement
but do not replace physical iOS Safari and Android Chrome QA in docs/mobile-qa.md.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
INDEX_URI = (REPO_ROOT / "public" / "index.html").as_uri()

MUTED_WAVES_PATH = "M16 10L21 15M16 15L21 10"
UNMUTED_WAVES_PATH = "M16 9Q19 12 16 15M19 6Q25 12 19 18"

# CSS pixel sizes at 96 DPI:
# - US Letter: 8.5in x 11in = 816px x 1056px (0.5in margins -> 720px x 960px)
# - ISO A4: 210mm x 297mm ~= 794px x 1123px (0.5in margins -> 698px x 1027px)
PAPER_FORMATS = [
    pytest.param("Letter", 816, 1056, 720, 960, id="letter"),
    pytest.param("A4", 794, 1123, 698, 1027, id="a4"),
]

MOBILE_VIEWPORTS = [
    pytest.param(390, 844, id="mobile-portrait-390x844"),
    pytest.param(844, 390, id="mobile-landscape-844x390"),
]


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Launch one headless Chromium instance for the test module."""
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True, args=["--mute-audio"])
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture()
def page_with_errors(browser: Browser) -> Iterator[tuple[Page, list[str]]]:
    """Provide an isolated page and collect uncaught page errors."""
    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(5000)
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    try:
        yield page, errors
    finally:
        context.close()


def _dismiss_gate_overlay(page: Page) -> None:
    """Dismiss the Gate Entry checkpoint if headless Chromium blocked autoplay."""
    overlay = page.locator("[data-pa-gate-overlay]")
    if overlay.count() > 0 and overlay.is_visible():
        page.click('[data-pa-gate-action="enter"]')


def _advance_to_page(page: Page, target_page: int) -> None:
    """Advance the departures board from page 0 to target_page."""
    for _ in range(target_page):
        page.click("#next")
    assert page.evaluate("page") == target_page


@pytest.mark.parametrize(("width", "height"), MOBILE_VIEWPORTS)
def test_mobile_viewport_dialog_pause_and_focus_return(
    page_with_errors: tuple[Page, list[str]],
    width: int,
    height: int,
) -> None:
    """Verify portrait/landscape overflow, dialog pause, and focus return."""
    page, errors = page_with_errors
    page.set_viewport_size({"width": width, "height": height})
    page.emulate_media(reduced_motion="no-preference")
    page.clock.install()
    page.goto(INDEX_URI)

    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert page.evaluate("page") == 0

    _dismiss_gate_overlay(page)

    # Open boarding pass and verify it displays the third visible flight.
    page.click("#leave")
    dialog = page.locator("dialog")
    assert dialog.evaluate("el => el.open") is True

    expected_dest = page.evaluate("schedule[page * 6 + 2][2]")
    expected_details = page.evaluate(
        "(() => {"
        "  const [time, flight, , gate] = schedule[page * 6 + 2];"
        "  return flight + '  /  GATE ' + gate + '  /  ' + time;"
        "})()"
    )
    assert page.locator("#dest").inner_text() == expected_dest
    assert page.locator("#details").text_content() == expected_details

    # Dialog stays inside horizontal viewport bounds with no horizontal clipping.
    dialog_box = dialog.bounding_box()
    assert dialog_box is not None
    assert dialog_box["x"] >= 0
    assert dialog_box["x"] + dialog_box["width"] <= width + 1
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth") is True

    # Rotation remains paused while the dialog is open (> 14s interval).
    page.clock.run_for(20_000)
    assert page.evaluate("page") == 0

    # Closing via the close button returns focus to #leave and resumes rotation.
    page.click("#close")
    assert dialog.evaluate("el => el.open") is False
    assert (
        page.evaluate("document.activeElement && document.activeElement.id") == "leave"
    )

    page.clock.run_for(15_000)
    assert page.evaluate("page") == 1

    # Re-open and verify Escape also closes cleanly and restores focus to #leave.
    page.click("#leave")
    assert dialog.evaluate("el => el.open") is True
    page.keyboard.press("Escape")
    assert dialog.evaluate("el => el.open") is False
    assert (
        page.evaluate("document.activeElement && document.activeElement.id") == "leave"
    )
    assert not errors, errors


@pytest.mark.parametrize(
    (
        "paper_format",
        "sheet_width",
        "sheet_height",
        "printable_width",
        "printable_height",
    ),
    PAPER_FORMATS,
)
@pytest.mark.parametrize(
    ("board_page", "expected_flight", "expected_dest"),
    [
        pytest.param(0, "STFU 69", "FUCK OFF", id="page-1-default"),
        pytest.param(2, "ILY 143", "YOUR MOMS HOUSE", id="page-3-max-dest"),
        pytest.param(5, "ADHD 003", "THE KITCHEN", id="page-6-max-flight"),
    ],
)
def test_print_media_shows_only_unclipped_boarding_pass(
    page_with_errors: tuple[Page, list[str]],
    paper_format: str,
    sheet_width: int,
    sheet_height: int,
    printable_width: int,
    printable_height: int,
    board_page: int,
    expected_flight: str,
    expected_dest: str,
) -> None:
    """Verify @media print hides board/buttons and keeps pass legible within Letter/A4."""
    page, errors = page_with_errors
    page.set_viewport_size({"width": sheet_width, "height": sheet_height})
    page.goto(INDEX_URI)
    _dismiss_gate_overlay(page)
    page.click("#pause")
    _advance_to_page(page, board_page)

    page.click("#leave")
    assert page.locator("#dest").inner_text() == expected_dest
    assert expected_flight in page.locator("#details").inner_text()

    page.emulate_media(media="print")

    # Main board, header, controls, footer, and dialog buttons/links must be hidden.
    hidden_state = page.evaluate(
        """() => {
            const hiddenSelectors = [
                'main',
                'header',
                'section',
                '.controls',
                'footer',
                'dialog #close',
                'dialog #print',
                'dialog #exit',
            ];
            return Object.fromEntries(
                hiddenSelectors.map((sel) => {
                    const el = document.querySelector(sel);
                    const rect = el.getBoundingClientRect();
                    return [sel, {
                        display: getComputedStyle(el).display,
                        width: rect.width,
                        height: rect.height,
                    }];
                })
            );
        }"""
    )
    assert hidden_state["main"]["display"] == "none"
    assert hidden_state["dialog #close"]["display"] == "none"
    assert hidden_state["dialog #print"]["display"] == "none"
    assert hidden_state["dialog #exit"]["display"] == "none"
    for selector, info in hidden_state.items():
        assert info["width"] == 0 and info["height"] == 0, (
            f"{selector} remained visible: {info}"
        )

    # Dialog prints with black ink on white background and fits within printable bounds.
    dialog_style = page.evaluate(
        """() => {
            const dlg = document.querySelector('dialog');
            const cs = getComputedStyle(dlg);
            return {
                display: cs.display,
                color: cs.color,
                backgroundColor: cs.backgroundColor,
                scrollWidth: dlg.scrollWidth,
                clientWidth: dlg.clientWidth,
                scrollHeight: dlg.scrollHeight,
                clientHeight: dlg.clientHeight,
            };
        }"""
    )
    assert dialog_style["display"] != "none"
    assert dialog_style["color"] == "rgb(0, 0, 0)"
    assert dialog_style["backgroundColor"] == "rgb(255, 255, 255)"
    assert dialog_style["scrollWidth"] <= dialog_style["clientWidth"]
    assert dialog_style["scrollHeight"] <= dialog_style["clientHeight"]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")

    dialog_box = page.locator("dialog").bounding_box()
    assert dialog_box is not None
    assert dialog_box["width"] <= printable_width, (
        f"{paper_format} pass width {dialog_box['width']} exceeds {printable_width}"
    )
    assert dialog_box["height"] <= printable_height, (
        f"{paper_format} pass height {dialog_box['height']} exceeds {printable_height}"
    )

    # Every text field inside the pass must be visible and unclipped inside dialog bounds.
    field_checks = page.evaluate(
        """() => {
            const dlg = document.querySelector('dialog');
            const dlgRect = dlg.getBoundingClientRect();
            const nodes = Array.from(dlg.querySelectorAll('small, #passTitle, #dest, #details, p'));
            return nodes.map((el) => {
                const r = el.getBoundingClientRect();
                const cs = getComputedStyle(el);
                return {
                    tag: el.tagName.toLowerCase(),
                    id: el.id || null,
                    text: el.textContent.trim(),
                    color: cs.color,
                    width: r.width,
                    height: r.height,
                    scrollWidth: el.scrollWidth,
                    clientWidth: el.clientWidth,
                    insideX: r.left >= dlgRect.left - 1 && r.right <= dlgRect.right + 1,
                    insideY: r.top >= dlgRect.top - 1 && r.bottom <= dlgRect.bottom + 1,
                };
            });
        }"""
    )
    assert len(field_checks) == 6
    for field in field_checks:
        assert field["text"], f"Empty pass field: {field}"
        assert field["color"] == "rgb(0, 0, 0)", f"Non-black print text: {field}"
        assert field["width"] > 0 and field["height"] > 0, f"Zero-size field: {field}"
        assert field["scrollWidth"] <= field["clientWidth"] + 1, (
            f"Clipped field: {field}"
        )
        assert field["insideX"] and field["insideY"], (
            f"Field outside dialog bounds: {field}"
        )

    assert not errors, errors


@pytest.mark.parametrize(
    ("paper_format", "sheet_width", "sheet_height", "_pw", "_ph"),
    PAPER_FORMATS,
)
def test_print_pdf_renders_single_page(
    page_with_errors: tuple[Page, list[str]],
    paper_format: str,
    sheet_width: int,
    sheet_height: int,
    _pw: int,
    _ph: int,
) -> None:
    """Verify Chromium PDF export produces exactly one page for Letter and A4."""
    page, errors = page_with_errors
    page.set_viewport_size({"width": sheet_width, "height": sheet_height})
    page.goto(INDEX_URI)
    _dismiss_gate_overlay(page)
    page.click("#pause")
    _advance_to_page(page, 2)  # Max-length 15-char destination (YOUR MOMS HOUSE).
    page.click("#leave")

    pdf_bytes = page.pdf(format=paper_format, print_background=True)
    assert pdf_bytes.startswith(b"%PDF-")
    page_count = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
    assert page_count == 1, f"Expected 1 {paper_format} PDF page, got {page_count}"
    assert not errors, errors


def test_sound_toggles_pa_without_board_flap_clatter(
    page_with_errors: tuple[Page, list[str]],
) -> None:
    """Verify #sound starts armed for PA, toggles PA on/off, and never triggers flap clatter."""
    page, errors = page_with_errors
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(INDEX_URI)
    _dismiss_gate_overlay(page)
    page.click("#pause")

    sound_btn = page.locator("#sound")
    waves = page.locator("#waves")

    # PA starts enabled/armed; board has zero Web Audio flap synthesis.
    assert sound_btn.get_attribute("aria-pressed") == "true"
    assert waves.get_attribute("d") == UNMUTED_WAVES_PATH
    assert page.evaluate("typeof audio === 'undefined'") is True

    # Instrument AudioContext.prototype.createBufferSource to verify zero flap clatter.
    page.evaluate(
        """() => {
            window.__playCount = 0;
            const orig = AudioContext.prototype.createBufferSource;
            AudioContext.prototype.createBufferSource = function(...args) {
                const src = orig.apply(this, args);
                const origStart = src.start.bind(src);
                src.start = (...startArgs) => {
                    window.__playCount += 1;
                    return origStart(...startArgs);
                };
                return src;
            };
        }"""
    )

    # Page flip never triggers board flap clatter even while PA is enabled.
    page.click("#next")
    page.wait_for_timeout(200)
    assert page.evaluate("window.__playCount") == 0

    # Tap #sound to mute PA: aria-pressed becomes false, waves switch to muted, PA disables.
    page.click("#sound")
    assert sound_btn.get_attribute("aria-pressed") == "false"
    assert waves.get_attribute("d") == MUTED_WAVES_PATH
    assert page.evaluate("window.IDGAFTerminal.pa.getState().enabled") is False

    # Tap #sound again to re-enable PA: still zero board flap clatter.
    page.click("#sound")
    assert sound_btn.get_attribute("aria-pressed") == "true"
    assert waves.get_attribute("d") == UNMUTED_WAVES_PATH
    assert page.evaluate("window.IDGAFTerminal.pa.getState().enabled") is True
    page.click("#next")
    page.wait_for_timeout(200)
    assert page.evaluate("window.__playCount") == 0
    assert not errors, errors
