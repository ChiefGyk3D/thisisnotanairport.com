"""Tests for canonical schedule schema, deterministic generator, and stable flight IDs (#9)."""

from __future__ import annotations

import copy
import functools
import http.server
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEDULE_PATH = REPO_ROOT / "data" / "schedule.json"
FLIGHTS_JS_PATH = REPO_ROOT / "public" / "flights.js"
BUILD_SCRIPT = REPO_ROOT / "scripts" / "build_schedule.py"
PUBLIC_DIR = REPO_ROOT / "public"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import build_schedule

OPENING_SIX = [
    ("idgaf-404-somewhere-else", "IDGAF404", "SOMEWHERE ELSE", "A01", "DEPARTED"),
    ("bye-420-nobody-asked", "BYE 420", "NOBODY ASKED", "B12", "BOARDING"),
    ("stfu-69-fuck-off", "STFU 69", "FUCK OFF", "F69", "FINAL CALL"),
    ("fafo-666-find-out", "FAFO 666", "FIND OUT", "C04", "DELAYED"),
    ("cry-247-therapy", "CRY 247", "THERAPY", "D08", "CANCELLED"),
    ("gras-101-outside", "GRAS 101", "OUTSIDE", "G01", "TOUCH GRASS"),
]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _serve_directory(directory: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    handler = functools.partial(_QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/index.html"


def test_canonical_schedule_schema_and_opening_joke() -> None:
    data = build_schedule.load_schedule(SCHEDULE_PATH)
    assert build_schedule.validate_schedule(data) == []

    assert data["version"] == 1
    assert data["seconds"] == 14
    assert data["exitUrl"] == "https://github.com/ChiefGyk3D"
    assert data["arrivals"] == []
    assert data["announcements"] == []

    departures = data["departures"]
    assert len(departures) == 48
    assert len(departures) % 6 == 0

    ids = [entry["id"] for entry in departures]
    assert len(set(ids)) == 48

    actual_opening = [
        (entry["id"], entry["flight"], entry["dest"], entry["gate"], entry["status"])
        for entry in departures[:6]
    ]
    assert actual_opening == OPENING_SIX

    for entry in departures:
        assert entry["airline"]
        assert len(entry["flight"]) <= 8
        assert len(entry["dest"]) <= 15
        assert len(entry["gate"]) <= 3
        assert len(entry["status"]) <= 12
        for field in ("flight", "dest", "gate", "status"):
            assert entry[field] == entry[field].upper()
            assert entry[field].isascii()


def test_zero_em_dashes_in_issue_files() -> None:
    for rel_path in (
        "data/schedule.json",
        "public/flights.js",
        "public/board.js",
        "scripts/build_schedule.py",
        "README.md",
        "tests/test_schedule_ids.py",
    ):
        text = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found em dash in {rel_path}"


def test_validator_rejects_duplicates_bad_pages_and_width_violations() -> None:
    base = build_schedule.load_schedule(SCHEDULE_PATH)

    # Duplicate ID within departures
    dup = copy.deepcopy(base)
    dup["departures"][1]["id"] = dup["departures"][0]["id"]
    errors = build_schedule.validate_schedule(dup)
    assert any("duplicate flight ID" in err for err in errors)

    # Duplicate ID across departures and arrivals
    cross_dup = copy.deepcopy(base)
    cross_dup["arrivals"] = copy.deepcopy(base["departures"][:6])
    errors = build_schedule.validate_schedule(cross_dup)
    assert any("duplicate flight ID" in err for err in errors)

    # Valid 6-row arrivals pass
    valid_arrivals = copy.deepcopy(base)
    valid_arrivals["arrivals"] = [
        {
            "id": f"arr-00{i}-back-again",
            "airline": "IDGAF Airlines",
            "flight": f"ARR 00{i}",
            "dest": "BACK AGAIN",
            "gate": f"A0{i}",
            "status": "LANDED",
        }
        for i in range(1, 7)
    ]
    assert build_schedule.validate_schedule(valid_arrivals) == []

    # Incomplete page (5 departures)
    short_page = copy.deepcopy(base)
    short_page["departures"] = short_page["departures"][:5]
    errors = build_schedule.validate_schedule(short_page)
    assert any("multiple of 6" in err for err in errors)

    # Incomplete arrivals page (2 arrivals)
    short_arr = copy.deepcopy(base)
    short_arr["arrivals"] = valid_arrivals["arrivals"][:2]
    errors = build_schedule.validate_schedule(short_arr)
    assert any("arrivals: count 2 is not a multiple of 6" in err for err in errors)

    # Field width limits (8 / 15 / 3 / 12)
    for field, exact_len in (("flight", 8), ("dest", 15), ("gate", 3), ("status", 12)):
        exact = copy.deepcopy(base)
        exact["departures"][0][field] = "A" * exact_len
        assert build_schedule.validate_schedule(exact) == []

        over = copy.deepcopy(base)
        over["departures"][0][field] = "A" * (exact_len + 1)
        errors = build_schedule.validate_schedule(over)
        assert any(f".{field}:" in err and "exceeding limit" in err for err in errors)

    # Lowercase board field rejected
    lower = copy.deepcopy(base)
    lower["departures"][0]["dest"] = "Somewhere Else"
    errors = build_schedule.validate_schedule(lower)
    assert any("must be uppercase ASCII" in err for err in errors)

    # Invalid slug ID rejected
    bad_slug = copy.deepcopy(base)
    bad_slug["departures"][0]["id"] = "STFU_69"
    errors = build_schedule.validate_schedule(bad_slug)
    assert any("lowercase ASCII slug" in err for err in errors)

    # Missing required field rejected
    missing = copy.deepcopy(base)
    del missing["departures"][0]["airline"]
    errors = build_schedule.validate_schedule(missing)
    assert any("missing required field(s): airline" in err for err in errors)

    # Unknown announcement flightId rejected
    bad_ann = copy.deepcopy(base)
    bad_ann["announcements"] = [{"id": "pa-gate-change", "flightId": "does-not-exist"}]
    errors = build_schedule.validate_schedule(bad_ann)
    assert any("does not match any departure or arrival ID" in err for err in errors)


def test_load_schedule_rejects_duplicate_json_keys(tmp_path: Path) -> None:
    bad_json = tmp_path / "dup.json"
    bad_json.write_text('{"version": 1, "version": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        build_schedule.load_schedule(bad_json)


def test_build_script_check_mode_and_drift_detection(tmp_path: Path) -> None:
    # Clean repo files pass --check
    clean = subprocess.run(
        [sys.executable, str(BUILD_SCRIPT), "--check"],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert clean.returncode == 0, clean.stderr
    assert "OK:" in clean.stdout

    # Determinism check
    data = build_schedule.load_schedule(SCHEDULE_PATH)
    assert build_schedule.render_flights_js(data) == build_schedule.render_flights_js(
        data
    )

    # Missing target fails --check
    missing_out = tmp_path / "flights.js"
    missing_res = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--input",
            str(SCHEDULE_PATH),
            "--output",
            str(missing_out),
            "--check",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert missing_res.returncode != 0
    assert "DRIFT:" in missing_res.stderr

    # Generate into tmp_path then verify --check passes
    gen_res = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--input",
            str(SCHEDULE_PATH),
            "--output",
            str(missing_out),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert gen_res.returncode == 0, gen_res.stderr

    ok_res = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--input",
            str(SCHEDULE_PATH),
            "--output",
            str(missing_out),
            "--check",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert ok_res.returncode == 0, ok_res.stderr

    # Introduce drift and verify --check fails non-zero
    missing_out.write_text(
        missing_out.read_text(encoding="utf-8") + "\n// manual drift\n",
        encoding="utf-8",
    )
    drift_res = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--input",
            str(SCHEDULE_PATH),
            "--output",
            str(missing_out),
            "--check",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert drift_res.returncode != 0
    assert "DRIFT:" in drift_res.stderr


def test_reordering_flights_preserves_stable_ids(tmp_path: Path) -> None:
    data = build_schedule.load_schedule(SCHEDULE_PATH)
    # Move page 1 to the end and reverse the remaining pages
    reshuffled = copy.deepcopy(data)
    reshuffled["departures"] = data["departures"][6:] + data["departures"][:6]

    reordered_json = tmp_path / "schedule.json"
    reordered_json.write_text(json.dumps(reshuffled, indent=2) + "\n", encoding="utf-8")

    site_copy = tmp_path / "public"
    shutil.copytree(PUBLIC_DIR, site_copy)
    rebuilt_js = site_copy / "flights.js"

    res = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            "--input",
            str(reordered_json),
            "--output",
            str(rebuilt_js),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert res.returncode == 0, res.stderr

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto((site_copy / "index.html").resolve().as_uri() + "?seasonal=off")

        # Stable lookup by ID still resolves stfu-69-fuck-off to the exact same flight
        stfu = page.evaluate("FLIGHTS_BY_ID['stfu-69-fuck-off']")
        assert stfu["flight"] == "STFU 69"
        assert stfu["dest"] == "FUCK OFF"
        assert stfu["gate"] == "F69"
        assert stfu["status"] == "FINAL CALL"

        # Page 1 now shows what used to be page 2, with preserved IDs
        first_page_ids = page.eval_on_selector_all(
            "#rows .row", "els => els.map(el => el.dataset.flightId)"
        )
        assert first_page_ids == [entry["id"] for entry in reshuffled["departures"][:6]]

        # Navigate backward once to reach page 8, which holds the moved opening six
        page.click("#pause")
        page.click("#prev")
        moved_ids = page.eval_on_selector_all(
            "#rows .row", "els => els.map(el => el.dataset.flightId)"
        )
        assert moved_ids == [row[0] for row in OPENING_SIX]

        assert not errors, errors
        browser.close()


@pytest.mark.parametrize("mode", ["http", "file"])
def test_index_loads_cleanly_with_data_flight_ids(mode: str) -> None:
    expected_data = build_schedule.load_schedule(SCHEDULE_PATH)
    expected_ids = [entry["id"] for entry in expected_data["departures"]]

    server: http.server.ThreadingHTTPServer | None = None
    if mode == "http":
        server, url = _serve_directory(PUBLIC_DIR)
    else:
        url = (PUBLIC_DIR / "index.html").resolve().as_uri()

    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page_errors: list[str] = []
            console_errors: list[str] = []
            external_requests: list[str] = []

            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on(
                "console",
                lambda msg: (
                    console_errors.append(msg.text) if msg.type == "error" else None
                ),
            )

            def _track_request(req: object) -> None:
                req_url = getattr(req, "url", "")
                if req_url.startswith(
                    ("http://", "https://")
                ) and not req_url.startswith("http://127.0.0.1:"):
                    external_requests.append(req_url)

            page.on("request", _track_request)

            page.goto(url)

            assert page.evaluate("EXIT_URL") == "https://github.com/ChiefGyk3D"
            assert page.evaluate("SECONDS") == 14
            assert page.evaluate("SCHEDULE.departures.length") == 48
            assert page.evaluate("SCHEDULE.arrivals.length") == 0
            assert page.evaluate("Object.keys(FLIGHTS_BY_ID).length") == 48
            assert not page.evaluate(
                "flights.filter(row => row.some((s, i) => s.length > widths[i + 1]))"
            )

            page.click("#pause")
            seen_ids: list[str] = []
            for page_idx in range(8):
                row_ids = page.eval_on_selector_all(
                    "#rows .row", "els => els.map(el => el.dataset.flightId)"
                )
                assert row_ids == expected_ids[page_idx * 6 : (page_idx + 1) * 6]
                seen_ids.extend(row_ids)

                page.click("#leave")
                assert (
                    page.locator("dialog").get_attribute("data-flight-id") == row_ids[2]
                )
                assert (
                    page.locator("#dest").inner_text()
                    == expected_data["departures"][page_idx * 6 + 2]["dest"]
                )
                page.keyboard.press("Escape")

                if page_idx < 7:
                    page.click("#next")

            assert seen_ids == expected_ids
            assert len(set(seen_ids)) == 48
            assert not external_requests, (
                f"Unexpected external requests: {external_requests}"
            )
            assert not page_errors, page_errors
            assert not console_errors, console_errors
            browser.close()
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
