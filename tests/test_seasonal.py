"""Tests for seasonal flight packs (issue #27)."""

from __future__ import annotations

import copy
import datetime as dt
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = REPO_ROOT / "data" / "seasonal.json"
JS_PATH = REPO_ROOT / "public" / "seasonal.js"
SCRIPT_PATH = REPO_ROOT / "scripts" / "validate_seasonal.py"
DOC_PATH = REPO_ROOT / "docs" / "seasonal-packs.md"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import validate_seasonal


def _run_node(code: str) -> Any:
    """Execute a short Node.js script that prints JSON to stdout."""
    proc = subprocess.run(
        ["node", "-e", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, (
        f"node failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    return json.loads(proc.stdout)


def _start_static_server(
    directory: Path,
) -> tuple[http.server.ThreadingHTTPServer, int]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

    handler = functools.partial(QuietHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_seasonal_json_valid_and_complete() -> None:
    data = validate_seasonal.load_json_strict(DATA_PATH)
    errors = validate_seasonal.validate_seasonal(data)
    assert errors == []

    packs = data["packs"]
    assert len(packs) >= 5
    pack_ids = {pack["id"] for pack in packs}
    assert "oy-vey-promised-lan" in pack_ids
    assert "festivus-spiritually-bankrupt" in pack_ids
    assert "new-year-dev-null" in pack_ids
    assert "leap-day-limbo" in pack_ids
    assert "april-fools-diversions" in pack_ids
    assert "dev-null-overflow" in pack_ids

    all_flights = [flight for pack in packs for flight in pack["flights"]]
    for pack in packs:
        assert len(pack["flights"]) == 6
        assert len(pack["flights"]) % 6 == 0

    airlines = {f["airline"] for f in all_flights}
    assert "Oy Vey Airways" in airlines
    assert "Spiritually Bankrupt Airlines" in airlines
    assert "IDGAF Airlines" in airlines

    all_text = json.dumps(data).lower()
    assert "promised lan" in all_text
    assert "/dev/null" in all_text
    assert "festivus" in all_text
    assert "grievance" in all_text
    assert "christmas eve" in all_text
    assert "chinese" in all_text

    # Exact board field widths and uppercase printable ASCII
    widths = {"flight": 8, "dest": 15, "gate": 3, "status": 12}
    seen_ids: set[str] = set()
    for flight in all_flights:
        fid = flight["id"]
        assert fid not in seen_ids
        assert fid not in validate_seasonal.KNOWN_BASE_FLIGHT_IDS
        seen_ids.add(fid)
        for field, max_len in widths.items():
            val = flight[field]
            assert 1 <= len(val) <= max_len
            assert val == val.upper()
            assert val == val.strip()
            assert all(32 <= ord(ch) <= 126 for ch in val)


def test_zero_em_dashes_across_deliverables() -> None:
    for path in (DATA_PATH, JS_PATH, SCRIPT_PATH, DOC_PATH):
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Em dash found in {path}"


def test_cli_check_and_drift_detection(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--check"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK:" in proc.stdout

    proc_val = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--validate-only"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc_val.returncode == 0, proc_val.stderr

    # Missing output file fails non-zero
    missing_js = tmp_path / "missing.js"
    proc_missing = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--check", "--output", str(missing_js)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc_missing.returncode != 0
    assert "DRIFT:" in proc_missing.stderr

    # Drifted output file fails non-zero
    drifted_js = tmp_path / "drifted.js"
    drifted_js.write_text(
        JS_PATH.read_text(encoding="utf-8") + "\n// drift\n", encoding="utf-8"
    )
    proc_drift = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--check", "--output", str(drifted_js)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc_drift.returncode != 0
    assert "DRIFT:" in proc_drift.stderr


def test_validator_rejects_invalid_inputs(tmp_path: Path) -> None:
    base = validate_seasonal.load_json_strict(DATA_PATH)

    # Non-6-row pack
    bad_count = copy.deepcopy(base)
    bad_count["packs"][0]["flights"].pop()
    assert any(
        "multiple of 6" in e for e in validate_seasonal.validate_seasonal(bad_count)
    )

    # Oversized fields
    for field, bad_val in (
        ("flight", "TOOLONG99"),
        ("dest", "SIXTEEN CHARS XY"),
        ("gate", "ABCD"),
        ("status", "THIRTEEN CHAR"),
    ):
        bad_width = copy.deepcopy(base)
        bad_width["packs"][0]["flights"][0][field] = bad_val
        errs = validate_seasonal.validate_seasonal(bad_width)
        assert any("exceeding limit" in e for e in errs), (
            f"Expected width error for {field}"
        )

    # Lowercase board field
    bad_case = copy.deepcopy(base)
    bad_case["packs"][0]["flights"][0]["dest"] = "Promised LAN"
    assert any(
        "uppercase ASCII" in e for e in validate_seasonal.validate_seasonal(bad_case)
    )

    # Collision with base ID from #9
    bad_base_collision = copy.deepcopy(base)
    bad_base_collision["packs"][0]["flights"][0]["id"] = "oy-018-promised-lan"
    assert any(
        "collides with a base schedule" in e
        for e in validate_seasonal.validate_seasonal(bad_base_collision)
    )

    # Duplicate seasonal ID
    bad_dup = copy.deepcopy(base)
    bad_dup["packs"][1]["flights"][0]["id"] = bad_dup["packs"][0]["flights"][0]["id"]
    assert any(
        "duplicate seasonal flight ID" in e
        for e in validate_seasonal.validate_seasonal(bad_dup)
    )

    # Em dash rejected
    bad_em = copy.deepcopy(base)
    bad_em["packs"][0]["flights"][0]["note"] = "Bad \u2014 dash"
    assert any("em dashes" in e for e in validate_seasonal.validate_seasonal(bad_em))

    # Invalid Feb 30 window rejected
    bad_win = copy.deepcopy(base)
    bad_win["packs"][3]["window"]["startDay"] = 30
    assert any(
        "between 1 and 29" in e for e in validate_seasonal.validate_seasonal(bad_win)
    )

    # Opt-in pack with non-null window rejected
    bad_opt = copy.deepcopy(base)
    bad_opt["packs"][-1]["window"] = {
        "startMonth": 1,
        "startDay": 1,
        "endMonth": 1,
        "endDay": 1,
    }
    assert any(
        "must set window to null" in e
        for e in validate_seasonal.validate_seasonal(bad_opt)
    )

    # Duplicate JSON keys rejected
    dup_json = tmp_path / "dup.json"
    dup_json.write_text('{"version": 1, "version": 2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        validate_seasonal.load_json_strict(dup_json)


def test_node_syntax_and_frozen_api() -> None:
    check_proc = subprocess.run(
        ["node", "--check", str(JS_PATH)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert check_proc.returncode == 0, check_proc.stderr

    result = _run_node(
        """
        const S = require('./public/seasonal.js');
        const allFrozen =
          Object.isFrozen(S) &&
          Object.isFrozen(S.PACKS) &&
          Object.isFrozen(S.PACKS_BY_ID) &&
          Object.isFrozen(S.ALL_FLIGHTS) &&
          Object.isFrozen(S.FLIGHTS_BY_ID) &&
          S.PACKS.every(
            (p) =>
              Object.isFrozen(p) &&
              Object.isFrozen(p.flights) &&
              (p.window === null || Object.isFrozen(p.window)) &&
              p.flights.every((f) => Object.isFrozen(f))
          );
        console.log(JSON.stringify({
          allFrozen,
          packCount: S.PACKS.length,
          flightCount: S.ALL_FLIGHTS.length,
          byIdCount: Object.keys(S.FLIGHTS_BY_ID).length,
          globalAttached: globalThis.IDGAFSeasonal === S
        }));
        """
    )
    assert result["allFrozen"] is True
    assert result["packCount"] == 6
    assert result["flightCount"] == 36
    assert result["byIdCount"] == 36
    assert result["globalAttached"] is True


def test_date_boundaries_leap_years_and_year_wrap() -> None:
    cases = _run_node(
        """
        const S = require('./public/seasonal.js');
        const dates = [
          '2026-07-15',
          '2026-12-21',
          '2026-12-22',
          '2026-12-23',
          '2026-12-24',
          '2026-12-25',
          '2026-12-26',
          '2026-12-27',
          '2026-12-28',
          '2026-12-29',
          '2026-12-31',
          '2027-01-01',
          '2027-01-03',
          '2027-01-04',
          '2024-02-28',
          '2024-02-29',
          '2024-03-01',
          '2028-02-28',
          '2028-02-29',
          '2028-03-01',
          '2025-02-28',
          '2025-02-29',
          '2025-03-01',
          '2100-02-29',
          '2000-02-29',
          '2026-03-31',
          '2026-04-01',
          '2026-04-02'
        ];
        const out = {};
        for (const d of dates) {
          out[d] = S.getActivePacks(d).map((p) => p.id);
        }
        // Also verify local Date objects at midnight and 23:59:59
        out.localStart = S.getActivePacks(new Date(2026, 11, 24, 0, 0, 0)).map((p) => p.id);
        out.localEnd = S.getActivePacks(new Date(2026, 11, 26, 23, 59, 59)).map((p) => p.id);
        out.localAfter = S.getActivePacks(new Date(2026, 11, 27, 0, 0, 0)).map((p) => p.id);
        console.log(JSON.stringify(out));
        """
    )

    # Mid-summer: predictable base schedule (zero seasonal packs)
    assert cases["2026-07-15"] == []

    # Festivus (Dec 22 - Dec 24) and Oy Vey (Dec 24 - Dec 26)
    assert cases["2026-12-21"] == []
    assert cases["2026-12-22"] == ["festivus-spiritually-bankrupt"]
    assert cases["2026-12-23"] == ["festivus-spiritually-bankrupt"]
    assert cases["2026-12-24"] == [
        "oy-vey-promised-lan",
        "festivus-spiritually-bankrupt",
    ]
    assert cases["2026-12-25"] == ["oy-vey-promised-lan"]
    assert cases["2026-12-26"] == ["oy-vey-promised-lan"]
    assert cases["2026-12-27"] == []

    # Year-boundary wrap (Dec 29 -> Dec 31 -> Jan 1 -> Jan 3, off Jan 4)
    assert cases["2026-12-28"] == []
    assert cases["2026-12-29"] == ["new-year-dev-null"]
    assert cases["2026-12-31"] == ["new-year-dev-null"]
    assert cases["2027-01-01"] == ["new-year-dev-null"]
    assert cases["2027-01-03"] == ["new-year-dev-null"]
    assert cases["2027-01-04"] == []

    # Leap years (2024, 2028, 2000 active on Feb 29; non-leap 2025 & 2100 fail closed)
    assert cases["2024-02-28"] == []
    assert cases["2024-02-29"] == ["leap-day-limbo"]
    assert cases["2024-03-01"] == []
    assert cases["2028-02-28"] == []
    assert cases["2028-02-29"] == ["leap-day-limbo"]
    assert cases["2028-03-01"] == []
    assert cases["2025-02-28"] == []
    assert cases["2025-02-29"] == []
    assert cases["2025-03-01"] == []
    assert cases["2100-02-29"] == []
    assert cases["2000-02-29"] == ["leap-day-limbo"]

    # April Fools
    assert cases["2026-03-31"] == []
    assert cases["2026-04-01"] == ["april-fools-diversions"]
    assert cases["2026-04-02"] == []

    # Local Date object boundaries
    assert cases["localStart"] == [
        "oy-vey-promised-lan",
        "festivus-spiritually-bankrupt",
    ]
    assert cases["localEnd"] == ["oy-vey-promised-lan"]
    assert cases["localAfter"] == []


def test_opening_page_never_displaced_across_entire_regular_and_leap_years() -> None:
    # Build every single date of 2024 (366 days) and 2026 (365 days)
    all_dates: list[str] = []
    for year in (2024, 2026):
        cursor = dt.date(year, 1, 1)
        while cursor.year == year:
            all_dates.append(cursor.isoformat())
            cursor += dt.timedelta(days=1)

    result = _run_node(
        f"""
        const S = require('./public/seasonal.js');
        const openingSix = [
          {{ id: 'idgaf-404-somewhere-else', flight: 'IDGAF404', dest: 'SOMEWHERE ELSE', gate: 'A01', status: 'DEPARTED' }},
          {{ id: 'bye-420-nobody-asked', flight: 'BYE 420', dest: 'NOBODY ASKED', gate: 'B12', status: 'BOARDING' }},
          {{ id: 'stfu-69-fuck-off', flight: 'STFU 69', dest: 'FUCK OFF', gate: 'F69', status: 'FINAL CALL' }},
          {{ id: 'fafo-666-find-out', flight: 'FAFO 666', dest: 'FIND OUT', gate: 'C04', status: 'DELAYED' }},
          {{ id: 'cry-247-therapy', flight: 'CRY 247', dest: 'THERAPY', gate: 'D08', status: 'CANCELLED' }},
          {{ id: 'gras-101-outside', flight: 'GRAS 101', dest: 'OUTSIDE', gate: 'G01', status: 'TOUCH GRASS' }}
        ];
        const base = [];
        for (let page = 0; page < 8; page += 1) {{
          for (let i = 0; i < 6; i += 1) {{
            if (page === 0) {{
              base.push(openingSix[i]);
            }} else {{
              base.push({{
                id: 'base-p' + page + '-r' + i,
                flight: 'BASE ' + page + i,
                dest: 'BASE DEST ' + page + i,
                gate: 'G' + page + i,
                status: 'ON TIME'
              }});
            }}
          }}
        }}
        const dates = {json.dumps(all_dates)};
        let failures = [];
        let optInAutoTriggered = false;
        for (const d of dates) {{
          const active = S.getActivePacks(d);
          if (active.some((p) => p.id === 'dev-null-overflow')) {{
            optInAutoTriggered = true;
          }}
          const merged = S.mergeSchedule(base, d);
          if (merged.length !== base.length + active.length * 6) {{
            failures.push('length mismatch on ' + d);
          }}
          if (merged.length % 6 !== 0) {{
            failures.push('non-6 multiple on ' + d);
          }}
          for (let i = 0; i < 6; i += 1) {{
            if (merged[i].id !== openingSix[i].id) {{
              failures.push('opening row ' + i + ' displaced on ' + d);
            }}
          }}
        }}
        // Also verify legacy 4-tuple mode keeps opening 6 intact
        const legacyBase = openingSix.map((f) => [f.flight, f.dest, f.gate, f.status]);
        const legacyMerged = S.mergeSchedule(legacyBase, '2026-12-24');
        const legacyOk =
          legacyMerged.length === 18 &&
          legacyBase.length === 6 &&
          legacyMerged.slice(0, 6).every((row, idx) => row[0] === legacyBase[idx][0]) &&
          legacyMerged.slice(6).every((row) => Array.isArray(row) && row.length === 4);
        console.log(JSON.stringify({{
          checkedDates: dates.length,
          failures,
          optInAutoTriggered,
          baseUnmutated: base.length === 48,
          legacyOk
        }}));
        """
    )

    assert result["checkedDates"] == 731
    assert result["failures"] == []
    assert result["optInAutoTriggered"] is False
    assert result["baseUnmutated"] is True
    assert result["legacyOk"] is True


def test_out_of_season_direct_lookup_and_manual_preview() -> None:
    result = _run_node(
        """
        const S = require('./public/seasonal.js');
        const offSeasonDate = '2026-07-15';
        const offSeasonActive = S.getActivePacks(offSeasonDate);

        // Every seasonal flight remains permanently resolvable year-round
        const allResolvable = S.ALL_FLIGHTS.every((f) => {
          const found = S.findFlightById(f.id);
          const pack = S.getPackForFlightId(f.id);
          return found === f && pack !== null && pack.id === f.seasonalPackId;
        });

        // Base fallback lookup works, and prototype keys never match
        const baseFallback = S.findFlightById('stfu-69-fuck-off', [
          { id: 'stfu-69-fuck-off', flight: 'STFU 69', dest: 'FUCK OFF', gate: 'F69', status: 'FINAL CALL' }
        ]);
        const protoSafe =
          S.findFlightById('toString') === null &&
          S.findFlightById('__proto__') === null &&
          S.findFlightById('constructor') === null &&
          S.getPackById('toString') === null;

        // Manual preview & opt-in query helpers
        const optOff = S.resolvePreviewOptions('?seasonal=off');
        const activeWhenOff = S.getActivePacks('2026-12-24', optOff).map((p) => p.id);

        const optPreviewLeap = S.resolvePreviewOptions('?seasonal=leap-day-limbo');
        const activePreviewLeap = S.getActivePacks(offSeasonDate, optPreviewLeap).map((p) => p.id);

        const optDatePreview = S.resolvePreviewOptions('?seasonalDate=2024-02-29');
        const activeDatePreview = S.getActivePacks(offSeasonDate, optDatePreview).map((p) => p.id);

        const optInExtra = S.resolvePreviewOptions('?seasonalOptIn=dev-null-overflow');
        const activeWithOptIn = S.getActivePacks('2026-12-24', optInExtra).map((p) => p.id);

        const optInvalid = S.resolvePreviewOptions('?seasonal=unknown-pack&seasonalDate=2025-02-29');
        const activeWithInvalid = S.getActivePacks('2026-12-25', optInvalid).map((p) => p.id);

        console.log(JSON.stringify({
          offSeasonCount: offSeasonActive.length,
          allResolvable,
          baseFallbackId: baseFallback ? baseFallback.id : null,
          protoSafe,
          activeWhenOff,
          activePreviewLeap,
          activeDatePreview,
          activeWithOptIn,
          activeWithInvalid
        }));
        """
    )

    assert result["offSeasonCount"] == 0
    assert result["allResolvable"] is True
    assert result["baseFallbackId"] == "stfu-69-fuck-off"
    assert result["protoSafe"] is True
    assert result["activeWhenOff"] == []
    assert result["activePreviewLeap"] == ["leap-day-limbo"]
    assert result["activeDatePreview"] == ["leap-day-limbo"]
    assert result["activeWithOptIn"] == [
        "oy-vey-promised-lan",
        "festivus-spiritually-bankrupt",
        "dev-null-overflow",
    ]
    assert result["activeWithInvalid"] == ["oy-vey-promised-lan"]


def test_playwright_http_and_file_uri(tmp_path: Path) -> None:
    playwright_sync = pytest.importorskip("playwright.sync_api")

    # Build a temporary standalone test harness HTML outside public/ so
    # public/index.html stays completely untouched.
    harness_dir = tmp_path / "harness"
    harness_dir.mkdir()
    (harness_dir / "flights.js").write_text(
        (REPO_ROOT / "public" / "flights.js").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (harness_dir / "seasonal.js").write_text(
        JS_PATH.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    harness_html = harness_dir / "seasonal-harness.html"
    harness_html.write_text(
        """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Seasonal Harness</title></head>
<body>
<script src="flights.js"></script>
<script src="seasonal.js"></script>
</body>
</html>
""",
        encoding="utf-8",
    )

    server, port = _start_static_server(harness_dir)
    try:
        targets = [
            (
                "http",
                f"http://127.0.0.1:{port}/seasonal-harness.html?seasonalOptIn=dev-null-overflow",
            ),
            ("file", f"{harness_html.resolve().as_uri()}?seasonal=leap-day-limbo"),
        ]
        with playwright_sync.sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                for mode, url in targets:
                    page = browser.new_page()
                    page_errors: list[str] = []
                    console_errors: list[str] = []
                    requests: list[str] = []
                    page.on(
                        "pageerror",
                        lambda exc, errs=page_errors: errs.append(str(exc)),
                    )
                    page.on(
                        "console",
                        lambda msg, errs=console_errors: (
                            errs.append(msg.text) if msg.type == "error" else None
                        ),
                    )
                    page.on(
                        "request",
                        lambda req, reqs=requests: reqs.append(req.url),
                    )

                    page.goto(url, wait_until="load", timeout=10000)

                    snapshot = page.evaluate(
                        """() => {
                          const S = window.IDGAFSeasonal;
                          const preview = S.resolvePreviewOptions();
                          const dec24 = S.mergeSchedule(flights, '2026-12-24');
                          const jul15 = S.mergeSchedule(flights, '2026-07-15');
                          const feb29 = S.mergeSchedule(flights, '2024-02-29');
                          const dec31 = S.mergeSchedule(flights, '2026-12-31');
                          const jan01 = S.mergeSchedule(flights, '2027-01-01');
                          const withPreview = S.mergeSchedule(flights, '2026-07-15', preview);
                          const widthsOk = dec24.every(
                            (row) =>
                              row[0].length <= 8 &&
                              row[1].length <= 15 &&
                              row[2].length <= 3 &&
                              row[3].length <= 12
                          );
                          const openingIntact = [dec24, jul15, feb29, dec31, jan01, withPreview].every(
                            (sched) =>
                              sched.slice(0, 6).every(
                                (row, idx) => row[0] === flights[idx][0] && row[1] === flights[idx][1]
                              )
                          );
                          return {
                            frozen: Object.isFrozen(S),
                            dec24Len: dec24.length,
                            jul15Len: jul15.length,
                            feb29Len: feb29.length,
                            dec31Len: dec31.length,
                            jan01Len: jan01.length,
                            withPreviewLen: withPreview.length,
                            widthsOk,
                            openingIntact,
                            leapLookupDest: S.findFlightById('leap-229-bonus-day-void').dest,
                            takeoutLookupDest: S.findFlightById('oy-1224-chinese-takeout').dest
                          };
                        }"""
                    )

                    assert page_errors == [], f"{mode} page errors: {page_errors}"
                    assert console_errors == [], (
                        f"{mode} console errors: {console_errors}"
                    )
                    if mode == "http":
                        assert all(
                            r.startswith(f"http://127.0.0.1:{port}/") for r in requests
                        )
                        assert len(requests) == 3
                        assert snapshot["withPreviewLen"] == 54
                    else:
                        assert all(r.startswith("file://") for r in requests)
                        assert snapshot["withPreviewLen"] == 54

                    assert snapshot["frozen"] is True
                    assert snapshot["dec24Len"] == 60
                    assert snapshot["jul15Len"] == 48
                    assert snapshot["feb29Len"] == 54
                    assert snapshot["dec31Len"] == 54
                    assert snapshot["jan01Len"] == 54
                    assert snapshot["widthsOk"] is True
                    assert snapshot["openingIntact"] is True
                    assert snapshot["leapLookupDest"] == "/DEV/NULL FEB29"
                    assert snapshot["takeoutLookupDest"] == "CHINESE TAKEOUT"
                    page.close()
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
