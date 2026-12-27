"""Playwright and contract tests for Economy Minus optional check-in (issue #13)."""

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
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
CHECKIN_JS = PUBLIC_DIR / "checkin.js"
CHECKIN_CSS = PUBLIC_DIR / "checkin.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"

EXPECTED_REASON_IDS = [
    "disagreement",
    "oppression",
    "years_of_loyalty",
    "ai_use",
    "linux_distro",
    "politics",
    "free_support",
    "six_seconds",
    "customer_service",
    "other",
]

EXPECTED_CABIN_IDS = [
    "economy_minus",
    "economy",
    "business",
    "first_class",
    "influencer",
    "reddit_platinum",
]

HARNESS_CSS = """
.harness-main {
  width: min(94%, 960px);
  margin: 24px auto;
  display: grid;
  gap: 16px;
}
.harness-trigger {
  min-height: 44px;
  padding: 10px 18px;
  background: #fbb03b;
  color: #101010;
  border: 0;
  border-radius: 6px;
  font: 700 16px Arial, sans-serif;
  cursor: pointer;
}
"""

HARNESS_HTML_WITH_MOCKS = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Check-in Harness (Mock Siblings)</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="checkin.css">
  <link rel="stylesheet" href="harness.css">
</head>
<body>
  <main class="harness-main">
    <button type="button" id="open-checkin" class="harness-trigger">
      Customize Check-in
    </button>
    <div id="checkin-mount"></div>
  </main>
  <script src="mocks.js"></script>
  <script src="checkin.js"></script>
  <script src="harness.js"></script>
</body>
</html>
"""

HARNESS_HTML_STANDALONE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Check-in Harness (Standalone)</title>
  <link rel="stylesheet" href="style.css">
  <link rel="stylesheet" href="checkin.css">
  <link rel="stylesheet" href="harness.css">
</head>
<body>
  <main class="harness-main">
    <button type="button" id="open-checkin" class="harness-trigger">
      Customize Check-in
    </button>
    <div id="checkin-mount"></div>
  </main>
  <script src="checkin.js"></script>
  <script src="harness.js"></script>
</body>
</html>
"""

MOCKS_JS = """(function () {
  'use strict';

  window.__mockLog = {
    baggageMounts: 0,
    baggageResets: 0,
    seatsMounts: 0,
    seatsResets: 0,
    passRenders: [],
    exportMounts: 0,
    rewardsEvents: [],
    printCalls: 0
  };

  window.print = function () {
    window.__mockLog.printCalls += 1;
  };

  window.IDGAFBaggage = Object.freeze({
    mount: function (containerEl, opts) {
      window.__mockLog.baggageMounts += 1;
      var currentKg = 0;
      var box = document.createElement('div');
      box.setAttribute('data-mock-baggage', '');

      var readout = document.createElement('div');
      readout.setAttribute('data-mock-baggage-readout', '');
      readout.textContent = '0 kg / 23 kg';

      var heavyBtn = document.createElement('button');
      heavyBtn.type = 'button';
      heavyBtn.setAttribute('data-mock-baggage-heavy', '');
      heavyBtn.textContent = 'Add 620 kg emotional baggage';
      heavyBtn.addEventListener('click', function () {
        currentKg = 620;
        readout.textContent = '620 kg / 23 kg';
        if (opts && typeof opts.onChange === 'function') {
          opts.onChange({
            totalKg: 620,
            allowanceKg: 23,
            overweight: true,
            itemCount: 3,
            selectedIds: ['fragile-ego', 'political-identity', 'linkedin-thought-leadership'],
            canCheckIn: true,
            feeText: 'Excess baggage noted ($0.00).',
            passSummary: { line: 'BAGGAGE: 620 KG / 23 KG ALLOWANCE' }
          });
        }
      });

      box.appendChild(readout);
      box.appendChild(heavyBtn);
      containerEl.replaceChildren(box);

      return {
        reset: function () {
          window.__mockLog.baggageResets += 1;
          currentKg = 0;
          readout.textContent = '0 kg / 23 kg';
          if (opts && typeof opts.onReset === 'function') {
            opts.onReset({ totalKg: 0, allowanceKg: 23 });
          }
        },
        destroy: function () {
          containerEl.replaceChildren();
        },
        getState: function () {
          return { totalKg: currentKg, allowanceKg: 23, canCheckIn: true };
        }
      };
    }
  });

  window.IDGAFSeats = Object.freeze({
    mount: function (containerEl, opts) {
      window.__mockLog.seatsMounts += 1;
      var rejections = 0;
      var acknowledged69B = false;
      var assignedSeat = null;

      var box = document.createElement('div');
      box.setAttribute('data-mock-seats', '');

      var msg = document.createElement('div');
      msg.setAttribute('data-mock-seat-msg', '');
      msg.textContent = 'Pick a seat';

      var btn69B = document.createElement('button');
      btn69B.type = 'button';
      btn69B.setAttribute('data-mock-seat-69b', '');
      btn69B.textContent = 'Select 69B';
      btn69B.addEventListener('click', function () {
        acknowledged69B = true;
        rejections = Math.min(1, rejections + 1);
        assignedSeat = '42E';
        msg.textContent = 'Nice. Reassigned to 42E.';
        var st = {
          assignedSeat: '42E',
          requestedSeat: '69B',
          rejectedSeats: ['69B'],
          rejectionCount: rejections,
          acknowledged69B: true,
          skipped: false
        };
        var pass = {
          seat: '42E',
          position: 'middle',
          label: 'Last middle seat beside the aft lavatory',
          assigned: true
        };
        if (opts && typeof opts.onChange === 'function') {
          opts.onChange(st, pass);
        }
      });

      var btn42E = document.createElement('button');
      btn42E.type = 'button';
      btn42E.setAttribute('data-mock-seat-42e', '');
      btn42E.textContent = 'Select 42E';
      btn42E.addEventListener('click', function () {
        assignedSeat = '42E';
        msg.textContent = 'Confirmed 42E.';
        var st = {
          assignedSeat: '42E',
          requestedSeat: '42E',
          rejectedSeats: [],
          rejectionCount: rejections,
          acknowledged69B: acknowledged69B,
          skipped: false
        };
        var pass = {
          seat: '42E',
          position: 'middle',
          label: 'Last middle seat beside the aft lavatory',
          assigned: true
        };
        if (opts && typeof opts.onAssign === 'function') {
          opts.onAssign(pass, st);
        }
      });

      box.appendChild(msg);
      box.appendChild(btn69B);
      box.appendChild(btn42E);
      containerEl.replaceChildren(box);

      return {
        reset: function () {
          window.__mockLog.seatsResets += 1;
          rejections = 0;
          acknowledged69B = false;
          assignedSeat = null;
          msg.textContent = 'Pick a seat';
          if (opts && typeof opts.onReset === 'function') {
            opts.onReset();
          }
        },
        destroy: function () {
          containerEl.replaceChildren();
        },
        getState: function () {
          return {
            assignedSeat: assignedSeat,
            rejectionCount: rejections,
            acknowledged69B: acknowledged69B
          };
        }
      };
    }
  });

  window.IDGAFPass = Object.freeze({
    render: function (containerEl, passData) {
      var rendered = passData;
      window.__mockLog.passRenders.push(passData);

      function draw(data) {
        var card = document.createElement('article');
        card.setAttribute('data-mock-pass', '');

        var pax = document.createElement('div');
        pax.setAttribute('data-mock-pass-passenger', '');
        pax.textContent = data.passengerName || 'ANONYMOUS PASSENGER';

        var flight = document.createElement('div');
        flight.setAttribute('data-mock-pass-flight', '');
        flight.textContent = data.flight + ' / ' + data.destination;

        var cabin = document.createElement('div');
        cabin.setAttribute('data-mock-pass-cabin', '');
        cabin.textContent = data.cabinClass || 'Economy Minus';

        var reason = document.createElement('div');
        reason.setAttribute('data-mock-pass-reason', '');
        reason.textContent = data.reason || 'UNSOLICITED DEPARTURE ANNOUNCEMENT';

        var qrUrl = document.createElement('div');
        qrUrl.setAttribute('data-mock-pass-qr-url', '');
        qrUrl.textContent = 'https://thisisnotanairport.com/#' + encodeURIComponent(data.flightId);

        card.appendChild(flight);
        card.appendChild(cabin);
        card.appendChild(pax);
        card.appendChild(reason);
        card.appendChild(qrUrl);
        containerEl.replaceChildren(card);
      }

      draw(rendered);

      return Object.freeze({
        update: function (nextData) {
          rendered = nextData;
          window.__mockLog.passRenders.push(nextData);
          draw(rendered);
          return rendered;
        },
        getPassData: function () {
          return rendered;
        },
        destroy: function () {
          containerEl.replaceChildren();
        }
      });
    }
  });

  window.IDGAFExport = Object.freeze({
    mount: function (containerEl, opts) {
      window.__mockLog.exportMounts += 1;
      var wrap = document.createElement('div');
      wrap.setAttribute('data-mock-export', '');

      var info = document.createElement('span');
      info.setAttribute('data-mock-export-flight', '');

      function refresh() {
        var pd = opts && typeof opts.getPassData === 'function' ? opts.getPassData() : {};
        info.textContent = 'EXPORT READY: ' + (pd.flight || '') + ' / ' + (pd.cabinClass || '');
      }

      wrap.appendChild(info);
      containerEl.replaceChildren(wrap);
      refresh();

      return Object.freeze({
        refresh: refresh,
        destroy: function () {
          containerEl.replaceChildren();
        }
      });
    }
  });

  window.IDGAFRewards = Object.freeze({
    recordEvent: function (type, meta) {
      window.__mockLog.rewardsEvents.push({
        type: type,
        meta: JSON.parse(JSON.stringify(meta || {}))
      });
      return Object.freeze({ recorded: true, newlyUnlocked: Object.freeze([]) });
    }
  });
})();
"""

HARNESS_JS = """(function () {
  'use strict';

  window.__events = {
    completes: [],
    cancels: [],
    resets: []
  };

  if (typeof window.__mockLog === 'undefined') {
    window.__printCalls = 0;
    window.print = function () {
      window.__printCalls += 1;
    };
  }

  var sampleFlight = {
    id: 'fafo-666-find-out',
    airline: 'IDGAF Airlines',
    flight: 'FAFO 666',
    dest: 'FIND OUT',
    gate: 'C04',
    time: '14:20',
    status: 'DELAYED',
    note: 'Boarding immediately after your manifesto.'
  };

  var mountEl = document.getElementById('checkin-mount');
  var triggerBtn = document.getElementById('open-checkin');

  window.__controller = window.IDGAFCheckin.mount(mountEl, {
    flight: sampleFlight,
    onComplete: function (snap) {
      window.__events.completes.push(snap);
    },
    onCancel: function (snap) {
      window.__events.cancels.push(snap);
    },
    onReset: function (snap) {
      window.__events.resets.push(snap);
    }
  });

  triggerBtn.addEventListener('click', function () {
    window.__controller.open({ opener: triggerBtn });
  });
})();
"""


def parse_headers_file(headers_path: Path) -> dict[str, str]:
    """Parse response headers from public/_headers."""
    parsed: dict[str, str] = {}
    for raw_line in headers_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        parsed[key.strip()] = val.strip()
    return parsed


class CspStaticHandler(http.server.SimpleHTTPRequestHandler):
    """Static HTTP handler enforcing exact public/_headers security headers."""

    security_headers: ClassVar[dict[str, str]] = {}

    def end_headers(self) -> None:
        for header_name, header_value in self.security_headers.items():
            self.send_header(header_name, header_value)
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


def prepare_harness_dir(target_dir: Path) -> None:
    """Copy required static assets and test harness scripts into target_dir."""
    for name in (
        "style.css",
        "BarlowCondensed_700Bold.ttf",
        "sky.svg",
        "checkin.js",
        "checkin.css",
    ):
        shutil.copy2(PUBLIC_DIR / name, target_dir / name)
    (target_dir / "harness.css").write_text(HARNESS_CSS, encoding="utf-8")
    (target_dir / "mocks.js").write_text(MOCKS_JS, encoding="utf-8")
    (target_dir / "harness.js").write_text(HARNESS_JS, encoding="utf-8")
    (target_dir / "harness.html").write_text(HARNESS_HTML_WITH_MOCKS, encoding="utf-8")
    (target_dir / "standalone.html").write_text(
        HARNESS_HTML_STANDALONE, encoding="utf-8"
    )


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as pw:
        launched = pw.chromium.launch()
        yield launched
        launched.close()


@pytest.fixture()
def harness_site(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    prepare_harness_dir(tmp_path)
    headers = parse_headers_file(HEADERS_FILE)

    class BoundHandler(CspStaticHandler):
        security_headers = headers

    handler_cls = functools.partial(BoundHandler, directory=str(tmp_path))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}", tmp_path
    finally:
        server.shutdown()
        server.server_close()


def attach_error_collectors(page: Page) -> tuple[list[str], list[str], list[str]]:
    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "request",
        lambda req: (
            external_requests.append(req.url)
            if not (
                req.url.startswith("http://127.0.0.1:") or req.url.startswith("file://")
            )
            else None
        ),
    )
    return console_errors, page_errors, external_requests


def test_static_hygiene_and_security_invariants() -> None:
    """Verify pure ASCII, zero em dashes, zero innerHTML/inline styles/storage/network."""
    js_src = CHECKIN_JS.read_text(encoding="utf-8")
    css_src = CHECKIN_CSS.read_text(encoding="utf-8")

    for label, content in (("checkin.js", js_src), ("checkin.css", css_src)):
        assert "\u2014" not in content, f"Em dash found in {label}"
        assert "\u2013" not in content, f"En dash found in {label}"
        assert all(ord(ch) < 128 for ch in content), (
            f"Non-ASCII character found in {label}"
        )

    forbidden_patterns = [
        r"\binnerHTML\b",
        r"\bouterHTML\b",
        r"\binsertAdjacentHTML\b",
        r"\bdocument\.write\b",
        r"\beval\s*\(",
        r"\bnew\s+Function\b",
        r"\blocalStorage\b",
        r"\bsessionStorage\b",
        r"\bindexedDB\b",
        r"\bdocument\.cookie\b",
        r"\bfetch\s*\(",
        r"\bXMLHttpRequest\b",
        r"\.style\.",
        r"setAttribute\s*\(\s*['\"]style['\"]",
    ]
    for pattern in forbidden_patterns:
        assert not re.search(pattern, js_src), (
            f"Forbidden pattern {pattern} found in checkin.js"
        )


def test_api_contract_reasons_cabins_and_zero_billing_inputs(
    browser: Browser, harness_site: tuple[str, Path]
) -> None:
    """Verify deep-frozen API, 10 reasons, 6 cabins, and strictly zero payment inputs."""
    base_url, _ = harness_site
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    console_errors, page_errors, external_requests = attach_error_collectors(page)

    try:
        page.goto(f"{base_url}/harness.html", wait_until="networkidle")
        contract = page.evaluate(
            """() => {
                const api = window.IDGAFCheckin;
                const ctrl = window.__controller;
                return {
                    apiFrozen: Object.isFrozen(api),
                    reasonsFrozen: Object.isFrozen(api.REASONS) && api.REASONS.every(r => Object.isFrozen(r)),
                    cabinsFrozen: Object.isFrozen(api.CABINS) && api.CABINS.every(c => Object.isFrozen(c)),
                    ctrlFrozen: Object.isFrozen(ctrl),
                    fareClass: api.FARE_CLASS,
                    reasonIds: api.REASONS.map(r => r.id),
                    cabinIds: api.CABINS.map(c => c.id),
                    ctrlMethods: ['open', 'close', 'reset', 'getState', 'destroy'].every(
                        k => typeof ctrl[k] === 'function'
                    )
                };
            }"""
        )
        assert contract["apiFrozen"] is True
        assert contract["reasonsFrozen"] is True
        assert contract["cabinsFrozen"] is True
        assert contract["ctrlFrozen"] is True
        assert contract["fareClass"] == "Economy Minus"
        assert contract["reasonIds"] == EXPECTED_REASON_IDS
        assert contract["cabinIds"] == EXPECTED_CABIN_IDS
        assert contract["ctrlMethods"] is True

        page.click("#open-checkin")
        assert page.locator("dialog.checkin-dialog[open]").is_visible()

        # Verify zero billing/card/checkout inputs exist anywhere inside dialog
        input_audit = page.evaluate(
            """() => {
                const dlg = document.querySelector('dialog.checkin-dialog');
                const inputs = Array.from(dlg.querySelectorAll('input, select, textarea'));
                const textLike = inputs.filter(i => i.type !== 'radio' && i.type !== 'checkbox');
                const suspicious = inputs.filter(i => {
                    const hay = (i.name + ' ' + i.id + ' ' + (i.autocomplete || '') + ' ' + i.type).toLowerCase();
                    return /(card|cc-|cvv|cvc|expir|billing|payment|email|phone|password|address|zip|postal)/.test(hay);
                });
                return {
                    textLikeCount: textLike.length,
                    textLikeName: textLike.map(i => i.name),
                    suspiciousCount: suspicious.length
                };
            }"""
        )
        assert input_audit["textLikeCount"] == 1
        assert input_audit["textLikeName"] == ["passenger_alias"]
        assert input_audit["suspiciousCount"] == 0

        # Clicking unavailable Business and sold-out First Class keeps Economy Minus
        page.locator('[data-cabin-id="business"]').click(force=True)
        assert (
            page.evaluate("() => window.__controller.getState().cabinId")
            == "economy_minus"
        )
        assert (
            "not available"
            in page.locator("[data-checkin-status]").inner_text().lower()
        )

        page.locator('[data-cabin-id="first_class"]').click(force=True)
        assert (
            page.evaluate("() => window.__controller.getState().cabinId")
            == "economy_minus"
        )
        assert "sold out" in page.locator("[data-checkin-status]").inner_text().lower()

        # Selectable cabins work
        for selectable in ("economy", "influencer", "reddit_platinum", "economy_minus"):
            page.click(f'[data-cabin-id="{selectable}"]')
            assert (
                page.evaluate("() => window.__controller.getState().cabinId")
                == selectable
            )

        assert console_errors == []
        assert page_errors == []
        assert external_requests == []
    finally:
        context.close()


def test_full_flow_with_siblings_rewards_privacy_and_print(
    browser: Browser, harness_site: tuple[str, Path]
) -> None:
    """Verify full flow -> overweight baggage never blocks -> 69B/42E -> pass/export/rewards."""
    base_url, _ = harness_site
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    console_errors, page_errors, external_requests = attach_error_collectors(page)

    try:
        page.goto(f"{base_url}/harness.html", wait_until="networkidle")
        page.click("#open-checkin")

        secret_alias = "Captain Dramatic Exit 9000"
        page.fill("[data-checkin-alias]", secret_alias)
        page.locator('[data-reason-card="linux_distro"]').click()
        page.click('[data-cabin-id="economy_minus"]')
        page.click("[data-checkin-next-baggage]")

        # Step 2: Overweight baggage (620 kg) must NEVER block advancing
        assert page.locator("[data-mock-baggage]").is_visible()
        page.click("[data-mock-baggage-heavy]")
        next_seats_btn = page.locator("[data-checkin-next-seats]")
        assert next_seats_btn.is_enabled()
        next_seats_btn.click()

        # Step 3: Seat 69B gag cap reassigns to 42E
        assert page.locator("[data-mock-seats]").is_visible()
        page.click("[data-mock-seat-69b]")
        page.click("[data-checkin-next-review]")

        # Step 4: Pass + Export + Rewards handoff
        assert page.locator("[data-mock-pass]").is_visible()
        assert page.locator("[data-mock-pass-passenger]").inner_text() == secret_alias
        assert "FAFO 666" in page.locator("[data-mock-pass-flight]").inner_text()
        assert "Economy Minus" in page.locator("[data-mock-pass-cabin]").inner_text()
        assert (
            "Linux distro choices"
            in page.locator("[data-mock-pass-reason]").inner_text()
        )
        assert secret_alias not in page.locator("[data-mock-pass-qr-url]").inner_text()
        assert page.locator("[data-mock-export]").is_visible()
        assert "FAFO 666" in page.locator("[data-mock-export-flight]").inner_text()

        # Print pass
        page.click("[data-checkin-print]")
        telemetry = page.evaluate(
            """() => ({
                state: window.__controller.getState(),
                mockLog: window.__mockLog,
                completes: window.__events.completes.length,
                localStorageLen: window.localStorage.length,
                sessionStorageLen: window.sessionStorage.length,
                cookies: document.cookie,
                href: window.location.href
            })"""
        )
        assert telemetry["completes"] == 1
        assert telemetry["mockLog"]["printCalls"] == 1
        assert telemetry["localStorageLen"] == 0
        assert telemetry["sessionStorageLen"] == 0
        assert telemetry["cookies"] == ""
        assert secret_alias not in telemetry["href"]

        # Rewards MUST receive canonical reasonId, numeric baggageKg, canonical seat codes ONLY
        events = telemetry["mockLog"]["rewardsEvents"]
        assert len(events) == 3
        serialized_events = str(events)
        assert secret_alias not in serialized_events
        assert "passengerName" not in serialized_events
        assert "alias" not in serialized_events

        by_type = {ev["type"]: ev["meta"] for ev in events}
        assert by_type["seat"]["seat"] == "69B"
        assert by_type["departure"]["reasonId"] == "linux_distro"
        assert by_type["departure"]["baggageKg"] == 620
        assert by_type["departure"]["seat"] == "42E"
        assert by_type["pass"]["reasonId"] == "linux_distro"
        assert by_type["pass"]["baggageKg"] == 620
        assert by_type["pass"]["seat"] == "42E"

        assert console_errors == []
        assert page_errors == []
        assert external_requests == []
    finally:
        context.close()


def test_back_skip_reset_and_fresh_start_without_stale_answers(
    browser: Browser, harness_site: tuple[str, Path]
) -> None:
    """Verify flight, reason, cabin carry through back/skip/reset with zero stale answers."""
    base_url, _ = harness_site
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    console_errors, page_errors, external_requests = attach_error_collectors(page)

    try:
        page.goto(f"{base_url}/harness.html", wait_until="networkidle")
        page.click("#open-checkin")

        # Enter answers and go forward, then back -> answers preserved
        page.fill("[data-checkin-alias]", "Stale Candidate")
        page.locator('[data-reason-card="years_of_loyalty"]').click()
        page.click('[data-cabin-id="influencer"]')
        page.click("[data-checkin-next-baggage]")
        page.click('[data-checkin-back="details"]')

        preserved = page.evaluate("() => window.__controller.getState()")
        assert preserved["alias"] == "Stale Candidate"
        assert preserved["reasonId"] == "years_of_loyalty"
        assert preserved["cabinId"] == "influencer"
        assert preserved["flight"]["flight"] == "FAFO 666"

        # Skip details -> clears alias and reason so no stale answers carry over, keeps cabin+flight
        page.click("[data-checkin-skip-details]")
        after_skip_details = page.evaluate("() => window.__controller.getState()")
        assert after_skip_details["stepId"] == "baggage"
        assert after_skip_details["alias"] == ""
        assert after_skip_details["reasonId"] is None
        assert after_skip_details["cabinId"] == "influencer"
        assert "details" in after_skip_details["skippedSteps"]

        # Select heavy baggage then skip baggage -> baggage cleared cleanly
        page.click("[data-mock-baggage-heavy]")
        page.click("[data-checkin-skip-baggage]")
        after_skip_baggage = page.evaluate("() => window.__controller.getState()")
        assert after_skip_baggage["stepId"] == "seats"
        assert after_skip_baggage["baggage"] is None
        assert "baggage" in after_skip_baggage["skippedSteps"]

        # Select 69B then skip seat -> seat reset to skipped 42E without stale 69B
        page.click("[data-mock-seat-69b]")
        page.click("[data-checkin-skip-seats]")
        after_skip_seats = page.evaluate("() => window.__controller.getState()")
        assert after_skip_seats["stepId"] == "review"
        assert after_skip_seats["completed"] is True
        assert after_skip_seats["alias"] == ""
        assert after_skip_seats["reasonId"] is None
        assert after_skip_seats["baggage"] is None
        assert after_skip_seats["seat"]["seat"] == "42E"
        assert after_skip_seats["seat"]["skipped"] is True
        assert after_skip_seats["seat"]["attempted69B"] is False
        assert after_skip_seats["cabinId"] == "influencer"

        # Reset clears everything back to step 1 and fires onReset
        page.locator('[data-checkin-step="review"] [data-checkin-reset]').click()
        after_reset = page.evaluate(
            """() => ({
                state: window.__controller.getState(),
                resets: window.__events.resets.length,
                aliasVal: document.querySelector('[data-checkin-alias]').value,
                checkedReasons: document.querySelectorAll('[data-reason-id]:checked').length
            })"""
        )
        assert after_reset["resets"] == 1
        assert after_reset["state"]["stepId"] == "details"
        assert after_reset["state"]["alias"] == ""
        assert after_reset["state"]["reasonId"] is None
        assert after_reset["state"]["cabinId"] == "economy_minus"
        assert after_reset["state"]["baggage"] is None
        assert after_reset["state"]["seat"] is None
        assert after_reset["state"]["completed"] is False
        assert after_reset["aliasVal"] == ""
        assert after_reset["checkedReasons"] == 0

        # Quick skip path clears half-entered answers immediately
        page.fill("[data-checkin-alias]", "Half Typed Ghost")
        page.locator('[data-reason-card="other"]').click()
        page.click("[data-checkin-quick-pass]")
        quick_state = page.evaluate("() => window.__controller.getState()")
        assert quick_state["mode"] == "quick-skip"
        assert quick_state["completed"] is True
        assert quick_state["alias"] == ""
        assert quick_state["reasonId"] is None
        assert quick_state["baggage"] is None
        assert quick_state["seat"] is None
        assert (
            page.locator("[data-mock-pass-passenger]").inner_text()
            == "ANONYMOUS PASSENGER"
        )

        # Fresh start after closing and re-opening for a new flight has zero stale answers
        page.click("[data-checkin-done]")
        fresh_state = page.evaluate(
            """() => window.__controller.open({
                flight: {
                    id: 'bye-420-nobody-asked',
                    flight: 'BYE 420',
                    dest: 'NOBODY ASKED',
                    gate: 'B12',
                    time: '15:00'
                },
                fresh: true
            })"""
        )
        assert fresh_state["stepId"] == "details"
        assert fresh_state["flight"]["flight"] == "BYE 420"
        assert fresh_state["alias"] == ""
        assert fresh_state["reasonId"] is None
        assert fresh_state["cabinId"] == "economy_minus"
        assert fresh_state["completed"] is False

        assert console_errors == []
        assert page_errors == []
        assert external_requests == []
    finally:
        context.close()


def test_xss_alias_inert_and_standalone_fallback_mode(
    browser: Browser, harness_site: tuple[str, Path]
) -> None:
    """Verify XSS payloads remain inert literal text and standalone mode works cleanly."""
    base_url, _ = harness_site
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    console_errors, page_errors, external_requests = attach_error_collectors(page)

    try:
        page.goto(f"{base_url}/standalone.html", wait_until="networkidle")
        page.click("#open-checkin")

        xss_payload = '<img src=x onerror="window.__xss=1"><b>hi</b>'
        page.fill("[data-checkin-alias]", xss_payload)
        page.locator('[data-reason-card="free_support"]').click()
        page.click("[data-checkin-next-baggage]")

        # Standalone baggage overweight never blocks
        page.locator('[data-fallback-baggage-id="political-identity"]').check()
        assert page.locator("[data-checkin-next-seats]").is_enabled()
        page.click("[data-checkin-next-seats]")

        # Standalone seat 1-rejection gag cap: 1A then 69B -> cap stays at 1, assigned 42E
        page.click('[data-fallback-seat-id="1A"]')
        page.click('[data-fallback-seat-id="69B"]')
        seat_state = page.evaluate("() => window.__controller.getState().seat")
        assert seat_state["seat"] == "42E"
        assert seat_state["rejections"] == 1
        assert seat_state["attempted69B"] is True

        page.click("[data-checkin-next-review]")
        assert page.locator("[data-checkin-fallback-pass]").is_visible()

        xss_check = page.evaluate(
            """() => {
                const dlg = document.querySelector('dialog.checkin-dialog');
                return {
                    xssGlobal: window.__xss || null,
                    injectedImgs: dlg.querySelectorAll('img').length,
                    injectedScripts: dlg.querySelectorAll('script').length,
                    injectedBolds: dlg.querySelectorAll('b').length,
                    passPassenger: dlg.querySelector('.checkin-pass-passenger .checkin-pass-dd').textContent
                };
            }"""
        )
        assert xss_check["xssGlobal"] is None
        assert xss_check["injectedImgs"] == 0
        assert xss_check["injectedScripts"] == 0
        assert xss_check["injectedBolds"] == 0
        assert xss_check["passPassenger"] == xss_payload

        assert console_errors == []
        assert page_errors == []
        assert external_requests == []
    finally:
        context.close()


def test_keyboard_focus_reduced_motion_and_responsive_viewports(
    browser: Browser, harness_site: tuple[str, Path]
) -> None:
    """Verify Escape focus return, 44px controls, reduced motion, and 320/390/768/1280px layout."""
    base_url, _ = harness_site
    for width, height in ((320, 568), (390, 844), (768, 1024), (1280, 800)):
        context = browser.new_context(
            viewport={"width": width, "height": height},
            reduced_motion="reduce" if width == 390 else "no-preference",
        )
        page = context.new_page()
        console_errors, page_errors, external_requests = attach_error_collectors(page)
        try:
            page.goto(f"{base_url}/harness.html", wait_until="networkidle")
            page.focus("#open-checkin")
            page.keyboard.press("Enter")
            assert page.locator("dialog.checkin-dialog[open]").is_visible()

            metrics = page.evaluate(
                """() => {
                    const dlg = document.querySelector('dialog.checkin-dialog');
                    const btns = Array.from(dlg.querySelectorAll('button')).filter(
                        b => b.offsetParent !== null
                    );
                    const minHeight = Math.min(...btns.map(b => b.getBoundingClientRect().height));
                    const minWidth = Math.min(...btns.map(b => b.getBoundingClientRect().width));
                    return {
                        docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                        dlgOverflow: dlg.scrollWidth - dlg.clientWidth,
                        minBtnHeight: minHeight,
                        minBtnWidth: minWidth
                    };
                }"""
            )
            assert metrics["docOverflow"] <= 1, (
                f"Doc horizontal overflow at {width}px: {metrics}"
            )
            assert metrics["dlgOverflow"] <= 1, (
                f"Dialog horizontal overflow at {width}px: {metrics}"
            )
            assert metrics["minBtnHeight"] >= 44, (
                f"Control height <44px at {width}px: {metrics}"
            )
            assert metrics["minBtnWidth"] >= 44, (
                f"Control width <44px at {width}px: {metrics}"
            )

            # Escape closes dialog, fires onCancel, and returns focus to trigger button
            page.keyboard.press("Escape")
            assert not page.locator("dialog.checkin-dialog[open]").is_visible()
            focus_check = page.evaluate(
                """() => ({
                    activeId: document.activeElement ? document.activeElement.id : null,
                    cancels: window.__events.cancels.length
                })"""
            )
            assert focus_check["activeId"] == "open-checkin"
            assert focus_check["cancels"] == 1

            assert console_errors == []
            assert page_errors == []
            assert external_requests == []
        finally:
            context.close()


def test_file_protocol_direct_open_works(browser: Browser, tmp_path: Path) -> None:
    """Verify check-in works cleanly when opened directly over file:// without a server."""
    prepare_harness_dir(tmp_path)
    file_url = (tmp_path / "standalone.html").as_uri()
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    console_errors, page_errors, external_requests = attach_error_collectors(page)

    try:
        page.goto(file_url, wait_until="load")
        page.click("#open-checkin")
        page.fill("[data-checkin-alias]", "Offline Passenger")
        page.locator('[data-reason-card="disagreement"]').click()
        page.click("[data-checkin-next-baggage]")
        page.click("[data-checkin-next-seats]")
        page.click('[data-fallback-seat-id="42E"]')
        page.click("[data-checkin-next-review]")

        assert page.locator("[data-checkin-fallback-pass]").is_visible()
        assert (
            "Offline Passenger"
            in page.locator("[data-checkin-fallback-pass]").inner_text()
        )
        assert (
            "Disagreement" in page.locator("[data-checkin-fallback-pass]").inner_text()
        )

        page.locator('[data-checkin-step="review"] [data-checkin-reset]').click()
        assert page.evaluate("() => window.__controller.getState().alias") == ""
        assert console_errors == []
        assert page_errors == []
        assert external_requests == []
    finally:
        context.close()
