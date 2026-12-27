"""Playwright and unit verification for the standalone PA player (#12)."""

from __future__ import annotations

import functools
import http.server
import json
import math
import shutil
import struct
import threading
import wave
from pathlib import Path
from typing import Self

import pytest
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
HEADERS_FILE = PUBLIC_DIR / "_headers"

STANDARD_ITEMS = [
    ("pa-01-welcome", 1, "Welcome Announcement", None, None, None),
    (
        "pa-02-final-boarding",
        2,
        "Final Boarding Call",
        "STFU 69",
        "stfu-69-fuck-off",
        "F69",
    ),
    ("pa-03-emotional-baggage", 3, "Emotional Baggage", None, None, None),
    (
        "pa-04-lost-and-found",
        4,
        "Lost and Found",
        "BYE 420",
        "bye-420-nobody-asked",
        "B12",
    ),
    ("pa-05-security-screening", 5, "Security Screening", None, None, None),
    ("pa-06-unexpected-delays", 6, "Unexpected Delays", None, None, None),
    ("pa-07-linux-passengers", 7, "Linux Passengers", None, None, None),
    ("pa-08-artificial-intelligence", 8, "Artificial Intelligence", None, None, "A12"),
    (
        "pa-09-frequent-fucker-rewards",
        9,
        "Frequent Fucker Rewards",
        None,
        None,
        None,
    ),
    (
        "pa-10-connecting-flights",
        10,
        "Connecting Flights",
        "FAFO 666",
        "fafo-666-find-out",
        "C04",
    ),
    ("pa-11-medical-assistance", 11, "Medical Assistance", None, None, "C14"),
    ("pa-12-airport-security", 12, "Airport Security", None, None, None),
    ("pa-13-customer-service", 13, "Customer Service", None, None, None),
    (
        "pa-14-flight-cancellation",
        14,
        "Flight Cancellation",
        "BYE 420",
        "bye-420-nobody-asked",
        "B12",
    ),
    (
        "pa-15-adhd-airlines",
        15,
        "ADHD Airlines",
        "ADHD 001",
        "adhd-001-the-kitchen",
        "K01",
    ),
    (
        "pa-16-oy-vey-airways",
        16,
        "Oy Vey Airways",
        "OY  018",
        "oy-018-promised-lan",
        "613",
    ),
    ("pa-17-priority-boarding", 17, "Priority Boarding", None, None, None),
    ("pa-18-weather-advisory", 18, "Weather Advisory", None, None, None),
    ("pa-19-cybersecurity-advisory", 19, "Cybersecurity Advisory", None, None, None),
    ("pa-20-final-announcement", 20, "The Final Announcement", None, None, None),
]

RARE_ITEMS = [
    (
        "pa-21-missing-father",
        21,
        "The Missing Father",
        4,
        "DAD 001",
        "dad-001-the-milk-aisle",
        "M01",
    ),
    ("pa-22-def-con-special", 22, "DEF CON Special", 4, None, None, None),
    ("pa-23-microsoft-advisory", 23, "Microsoft Advisory", 4, None, None, None),
    ("pa-24-the-homelab", 24, "The Homelab", 4, None, None, None),
    ("pa-25-management", 25, "Management", 1, None, None, None),
]


def parse_headers_file() -> dict[str, str]:
    headers: dict[str, str] = {}
    for raw_line in HEADERS_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("/*") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip()] = value.strip()
    return headers


def write_test_wav(path: Path, duration_ms: int = 140, freq_hz: float = 523.25) -> None:
    sample_rate = 16000
    total_frames = max(1, int(sample_rate * duration_ms / 1000))
    frames = bytearray()
    for idx in range(total_frames):
        env = math.exp(-4.0 * idx / total_frames)
        val = int(12000 * env * math.sin(2.0 * math.pi * freq_hz * idx / sample_rate))
        frames.extend(struct.pack("<h", val))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(bytes(frames))


def build_catalog_data(
    *,
    ready_ids: set[str] | None = None,
    chime_available: bool = True,
    chime_sources: list[dict[str, str]] | None = None,
) -> dict:
    ready = ready_ids or set()
    items = []
    for item_id, num, title, flight_code, flight_id, gate in STANDARD_ITEMS:
        sources = [
            {"type": "audio/wav", "src": f"audio/{item_id}.wav"},
        ]
        items.append(
            {
                "id": item_id,
                "number": num,
                "pool": "standard",
                "weight": 1,
                "topic": item_id.replace("-", "_"),
                "title": title,
                "flightCode": flight_code,
                "flightId": flight_id,
                "scheduleId": flight_id,
                "gate": gate,
                "transcript": (
                    f"Announcement {num}: {title} for ChiefGyk3D International."
                ),
                "audioReady": item_id in ready,
                "sources": sources,
            }
        )
    for item_id, num, title, weight, flight_code, flight_id, gate in RARE_ITEMS:
        sources = [
            {"type": "audio/wav", "src": f"audio/{item_id}.wav"},
        ]
        items.append(
            {
                "id": item_id,
                "number": num,
                "pool": "rare",
                "weight": weight,
                "topic": item_id.replace("-", "_"),
                "title": title,
                "flightCode": flight_code,
                "flightId": flight_id,
                "scheduleId": flight_id,
                "gate": gate,
                "transcript": (
                    f"Rare announcement {num}: {title} at ChiefGyk3D International."
                ),
                "audioReady": item_id in ready,
                "sources": sources,
            }
        )
    return {
        "schemaVersion": 1,
        "airline": "IDGAF Airlines",
        "airport": "ChiefGyk3D International",
        "playback": {
            "intervalSeconds": {"min": 45, "max": 90},
            "noRepeatUntilExhausted": True,
            "rarePoolChance": 0.05,
            "chimePauseMs": 250,
        },
        "chime": {
            "id": "pa-chime",
            "durationMs": 140,
            "postPauseMs": 250,
            "noteCount": 4,
            "available": chime_available,
            "sources": chime_sources
            if chime_sources is not None
            else [{"type": "audio/wav", "src": "audio/chime.wav"}],
        },
        "items": items,
    }


def render_announcements_js(catalog_data: dict) -> str:
    payload = json.dumps(catalog_data, indent=2)
    return f"""(function (root) {{
  'use strict';
  var data = {payload};
  function normalizeKey(value) {{
    if (typeof value !== 'string') return '';
    return value.trim().toLowerCase().replace(/\\s+/g, '');
  }}
  function byId(id) {{
    for (var i = 0; i < data.items.length; i += 1) {{
      if (data.items[i].id === id) return data.items[i];
    }}
    return null;
  }}
  function byPool(pool) {{
    return data.items.filter(function (item) {{ return item.pool === pool; }});
  }}
  function allForFlight(key) {{
    var needle = normalizeKey(key);
    if (!needle) return [];
    return data.items.filter(function (item) {{
      return normalizeKey(item.scheduleId) === needle ||
        normalizeKey(item.flightCode) === needle;
    }});
  }}
  function forFlight(key) {{
    var matches = allForFlight(key);
    return matches.length > 0 ? matches[0] : null;
  }}
  function listReady() {{
    return data.items.filter(function (item) {{ return item.audioReady === true; }});
  }}
  function pickWeighted(items, rng) {{
    var total = 0;
    for (var i = 0; i < items.length; i += 1) total += items[i].weight || 1;
    var cursor = rng() * total;
    for (var j = 0; j < items.length; j += 1) {{
      cursor -= items[j].weight || 1;
      if (cursor < 0) return items[j];
    }}
    return items[items.length - 1];
  }}
  function createScheduler(rngFn) {{
    var rng = typeof rngFn === 'function' ? rngFn : Math.random;
    var standard = byPool('standard');
    var rare = byPool('rare');
    var remainingStandard = [];
    function refillStandard() {{
      remainingStandard = standard.slice();
      for (var i = remainingStandard.length - 1; i > 0; i -= 1) {{
        var swap = Math.floor(rng() * (i + 1));
        var tmp = remainingStandard[i];
        remainingStandard[i] = remainingStandard[swap];
        remainingStandard[swap] = tmp;
      }}
    }}
    function nextDelayMs() {{
      var minS = data.playback.intervalSeconds.min;
      var maxS = data.playback.intervalSeconds.max;
      return Math.round((minS + rng() * (maxS - minS)) * 1000);
    }}
    function next() {{
      if (rare.length > 0 && rng() < data.playback.rarePoolChance) {{
        return pickWeighted(rare, rng);
      }}
      if (remainingStandard.length === 0) refillStandard();
      return remainingStandard.pop() || null;
    }}
    function reset() {{ remainingStandard = []; }}
    return Object.freeze({{
      next: next,
      nextDelayMs: nextDelayMs,
      reset: reset
    }});
  }}
  root.IDGAFAnnouncements = Object.freeze({{
    schemaVersion: data.schemaVersion,
    airline: data.airline,
    airport: data.airport,
    playback: data.playback,
    chime: data.chime,
    items: data.items,
    byId: byId,
    byPool: byPool,
    allForFlight: allForFlight,
    forFlight: forFlight,
    listReady: listReady,
    createScheduler: createScheduler
  }});
}})(typeof window !== 'undefined' ? window : globalThis);
"""


def build_harness_site(
    tmp_path: Path,
    *,
    ready_ids: set[str] | None = None,
    chime_available: bool = True,
    write_chime_wav: bool = True,
    write_voice_wavs: set[str] | None = None,
    transcript_duration_ms: int = 350,
    auto_start: bool = False,
    opening_id: str | None = None,
    gate_prompt: bool = False,
) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for asset in ("pa.js", "pa.css", "style.css", "BarlowCondensed_700Bold.ttf"):
        shutil.copy2(PUBLIC_DIR / asset, site / asset)

    catalog = build_catalog_data(
        ready_ids=ready_ids,
        chime_available=chime_available,
    )
    (site / "announcements.js").write_text(
        render_announcements_js(catalog),
        encoding="utf-8",
    )

    if write_chime_wav:
        write_test_wav(site / "audio" / "chime.wav", duration_ms=120, freq_hz=587.33)
    for clip_id in write_voice_wavs or set():
        write_test_wav(
            site / "audio" / f"{clip_id}.wav", duration_ms=160, freq_hz=440.0
        )

    harness_html = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PA Player Harness | ChiefGyk3D International</title>
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="pa.css">
<main>
  <section aria-label="Test board header">
    <div class="bar">
      <h2>DEPARTURES</h2>
      <button id="sound" type="button" aria-label="Flap sound" aria-pressed="false">Clatter</button>
    </div>
    <div id="pa-mount"></div>
  </section>
</main>
<script src="announcements.js"></script>
<script src="pa.js"></script>
<script src="harness.js"></script>
</html>
"""
    auto_start_js = "true" if auto_start else "false"
    gate_prompt_js = "true" if gate_prompt else "false"
    opening_id_js = json.dumps(opening_id)
    harness_js = f"""(function () {{
  'use strict';
  window.__paEvents = [];
  window.__paPlayedIds = [];
  window.__selectedFlightId = 'stfu-69-fuck-off';
  var soundBtn = document.getElementById('sound');
  soundBtn.addEventListener('click', function () {{
    var on = soundBtn.getAttribute('aria-pressed') !== 'true';
    soundBtn.setAttribute('aria-pressed', String(on));
  }});
  window.__pa = window.IDGAFPA.mount(document.getElementById('pa-mount'), {{
    catalog: window.IDGAFAnnouncements,
    autoStart: {auto_start_js},
    gatePrompt: {gate_prompt_js},
    openingAnnouncementId: {opening_id_js},
    transcriptDurationMs: {transcript_duration_ms},
    isMuteTarget: function (target) {{
      return Boolean(
        soundBtn && target && (target === soundBtn || soundBtn.contains(target))
      );
    }},
    onAnnouncementPlayed: function (item) {{
      window.__paPlayedIds.push(item ? item.id : null);
    }},
    onSpeechStateChange: function (speaking, item) {{
      window.__paEvents.push({{
        speaking: speaking,
        id: item ? item.id : null
      }});
    }},
    getSelectedFlightId: function () {{
      return window.__selectedFlightId;
    }}
  }});
}})();
"""
    (site / "index.html").write_text(harness_html, encoding="utf-8")
    (site / "harness.js").write_text(harness_js, encoding="utf-8")
    return site


class StrictCspServer:
    """Serve static site with exact public/_headers and request log."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.headers = parse_headers_file()
        self.requests: list[tuple[str, int]] = []
        self._server: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def __enter__(self) -> Self:
        outer = self

        class Handler(http.server.SimpleHTTPRequestHandler):
            def end_headers(self) -> None:
                for key, val in outer.headers.items():
                    self.send_header(key, val)
                super().end_headers()

            def log_message(self, format: str, *args: object) -> None:
                return

            def send_response(self, code: int, message: str | None = None) -> None:
                outer.requests.append((self.path, code))
                super().send_response(code, message)

        handler_cls = functools.partial(Handler, directory=str(self.directory))
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        launched = pw.chromium.launch(headless=True)
        yield launched
        launched.close()


def test_default_silent_zero_audio_requests_and_strict_csp(browser, tmp_path: Path):
    site = build_harness_site(tmp_path)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )

        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_timeout(150)

        audio_requests = [
            req for req in server.requests if req[0].startswith("/audio/")
        ]
        assert audio_requests == [], f"Audio fetched before user tap: {audio_requests}"
        assert page_errors == []
        assert console_errors == []

        state = page.evaluate("window.__pa.getState()")
        assert state["enabled"] is False
        assert state["speaking"] is False
        assert state["timerActive"] is False
        assert state["audioRequestsAttempted"] == 0
        assert page.get_attribute('[data-pa-action="toggle"]', "aria-pressed") == (
            "false"
        )
        assert page.get_attribute("#sound", "aria-pressed") == "false"
        assert page.evaluate("Object.isFrozen(window.IDGAFPA)") is True
        assert page.evaluate("Object.isFrozen(window.__pa)") is True
        assert page.evaluate("Object.isFrozen(window.__pa.getState())") is True
        assert page.get_attribute("[data-pa-transcript]", "aria-live") == "polite"
        page.close()


def test_enable_play_stop_mute_transcript_and_clatter_ducking(browser, tmp_path: Path):
    site = build_harness_site(tmp_path, transcript_duration_ms=800)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # Clatter control remains independent from PA toggle.
        page.click("#sound")
        assert page.get_attribute("#sound", "aria-pressed") == "true"
        assert page.get_attribute('[data-pa-action="toggle"]', "aria-pressed") == (
            "false"
        )

        # Enable PA via toggle button.
        page.click('[data-pa-action="toggle"]')
        page.wait_for_function("() => window.__pa.getState().speaking === true")

        state = page.evaluate("window.__pa.getState()")
        assert state["enabled"] is True
        assert state["speaking"] is True
        assert page.get_attribute('[data-pa-action="toggle"]', "aria-pressed") == "true"
        assert page.get_attribute("#sound", "aria-pressed") == "true"

        transcript = page.locator("[data-pa-transcript]").inner_text()
        assert "ChiefGyk3D International." in transcript

        # Confirm onSpeechStateChange(true) notified board clatter ducker.
        events = page.evaluate("window.__paEvents")
        assert events[0]["speaking"] is True

        # Wait briefly so chime loads; confirm zero 404 voice requests when audioReady=false.
        page.wait_for_timeout(200)
        not_found = [req for req in server.requests if req[1] == 404]
        assert not_found == [], f"Unexpected 404 requests: {not_found}"
        chime_reqs = [req for req in server.requests if "/audio/chime.wav" in req[0]]
        assert len(chime_reqs) >= 1

        # Stop immediately halts playback and clears timers.
        page.click('[data-pa-action="stop"]')
        stopped = page.evaluate("window.__pa.getState()")
        assert stopped["speaking"] is False
        assert stopped["enabled"] is False
        assert stopped["timerActive"] is False
        assert page.get_attribute('[data-pa-action="toggle"]', "aria-pressed") == (
            "false"
        )
        events = page.evaluate("window.__paEvents")
        assert events[-1]["speaking"] is False

        # Re-enable and mute via toggle button.
        page.click('[data-pa-action="toggle"]')
        page.wait_for_function("() => window.__pa.getState().speaking === true")
        page.click('[data-pa-action="toggle"]')
        muted = page.evaluate("window.__pa.getState()")
        assert muted["speaking"] is False
        assert muted["enabled"] is False
        assert muted["timerActive"] is False
        assert page_errors == []
        page.close()


def test_chime_pause_then_voice_when_audio_ready(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-02-final-boarding"},
        write_chime_wav=True,
        write_voice_wavs={"pa-02-final-boarding"},
        transcript_duration_ms=400,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        page.evaluate(
            """() => {
              window.__pa.enable({ immediate: false });
              window.__pa.playForFlight('stfu-69-fuck-off');
            }"""
        )

        # Wait for full chime -> 250ms pause -> voice -> finish -> schedule timer armed.
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false && "
            "window.__pa.getState().timerActive === true",
            timeout=5000,
        )

        state = page.evaluate("window.__pa.getState()")
        assert state["currentId"] == "pa-02-final-boarding"
        assert state["lastMatchType"] == "flight"
        assert 45000 <= state["nextDelayMs"] <= 90000

        audio_paths = [
            req[0] for req in server.requests if req[0].startswith("/audio/")
        ]
        assert "/audio/chime.wav" in audio_paths
        assert "/audio/pa-02-final-boarding.wav" in audio_paths
        assert audio_paths.index("/audio/chime.wav") < audio_paths.index(
            "/audio/pa-02-final-boarding.wav"
        )
        assert page_errors == []
        page.close()


def test_missing_or_blocked_audio_keeps_transcript_and_controls_usable(
    browser, tmp_path: Path
):
    # Chime file missing (404) AND voice clip marked ready but missing (404).
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-02-final-boarding"},
        write_chime_wav=False,
        write_voice_wavs=set(),
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        # Simulate strict autoplay block + unavailable AudioContext.
        page.add_init_script(
            """
            HTMLMediaElement.prototype.play = function () {
              return Promise.reject(new DOMException('Autoplay blocked', 'NotAllowedError'));
            };
            window.AudioContext = undefined;
            window.webkitAudioContext = undefined;
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        page.click('[data-pa-action="play-flight"]')
        page.wait_for_function(
            "() => window.__pa.getState().currentId === 'pa-02-final-boarding'"
        )
        transcript_text = page.locator("[data-pa-transcript]").inner_text()
        assert "Final Boarding Call" in transcript_text

        # Wait until fallback hold finishes cleanly.
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false", timeout=4000
        )
        state = page.evaluate("window.__pa.getState()")
        assert state["audioMode"] == "unavailable"

        # Controls remain 100% usable after blocked/missing audio.
        page.click('[data-pa-action="play-next"]')
        page.wait_for_function("() => window.__pa.getState().playCount === 2")
        page.click('[data-pa-action="stop"]')
        assert page.evaluate("window.__pa.getState().speaking") is False
        assert page_errors == []
        page.close()


def test_rapid_taps_never_overlap_speech(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-02-final-boarding"},
        write_chime_wav=True,
        write_voice_wavs={"pa-02-final-boarding"},
        transcript_duration_ms=600,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              var NativeAudio = window.Audio;
              window.__audioTracker = { active: 0, maxActive: 0, created: 0 };
              window.Audio = function () {
                var el = new NativeAudio();
                var isActive = false;
                window.__audioTracker.created += 1;
                var origPlay = el.play.bind(el);
                var origPause = el.pause.bind(el);
                function markStopped() {
                  if (isActive) {
                    isActive = false;
                    window.__audioTracker.active = Math.max(0, window.__audioTracker.active - 1);
                  }
                }
                el.addEventListener('ended', markStopped);
                el.addEventListener('error', markStopped);
                el.play = function () {
                  if (!isActive) {
                    isActive = true;
                    window.__audioTracker.active += 1;
                    if (window.__audioTracker.active > window.__audioTracker.maxActive) {
                      window.__audioTracker.maxActive = window.__audioTracker.active;
                    }
                  }
                  return origPlay();
                };
                el.pause = function () {
                  markStopped();
                  return origPause();
                };
                return el;
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        for idx in range(12):
            action = "play-next" if idx % 2 == 0 else "play-flight"
            page.click(f'[data-pa-action="{action}"]')
            page.wait_for_timeout(20)

        tracker = page.evaluate("window.__audioTracker")
        assert tracker["maxActive"] <= 1, f"Overlapping audio detected: {tracker}"
        assert page.evaluate("window.__pa.getState().playCount") == 12

        page.click('[data-pa-action="stop"]')
        tracker_after = page.evaluate("window.__audioTracker")
        assert tracker_after["active"] == 0
        assert page.evaluate("window.__pa.getState().speaking") is False
        assert page_errors == []
        page.close()


def test_hidden_tab_visibilitychange_stops_playback_and_clears_timers(
    browser, tmp_path: Path
):
    site = build_harness_site(tmp_path, transcript_duration_ms=2500)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # Case 1: Active playback stops immediately when tab hides.
        page.click('[data-pa-action="toggle"]')
        page.wait_for_function("() => window.__pa.getState().speaking === true")

        page.evaluate(
            """() => {
              window.__mockHidden = true;
              Object.defineProperty(document, 'hidden', {
                configurable: true,
                get: function () { return window.__mockHidden; }
              });
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )

        hidden_state = page.evaluate("window.__pa.getState()")
        assert hidden_state["speaking"] is False
        assert hidden_state["timerActive"] is False
        assert hidden_state["nextDelayMs"] is None
        events = page.evaluate("window.__paEvents")
        assert events[-1]["speaking"] is False

        # Case 2: Returning to visible while enabled re-arms 45-90s timer without blasting.
        page.evaluate(
            """() => {
              window.__mockHidden = false;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        resumed = page.evaluate("window.__pa.getState()")
        assert resumed["speaking"] is False
        assert resumed["timerActive"] is True
        assert 45000 <= resumed["nextDelayMs"] <= 90000

        # Hiding again clears the pending timer immediately.
        page.evaluate(
            """() => {
              window.__mockHidden = true;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        cleared = page.evaluate("window.__pa.getState()")
        assert cleared["timerActive"] is False
        assert cleared["nextDelayMs"] is None
        assert page_errors == []
        page.close()


def test_flight_matched_announcement_and_general_fallback(browser, tmp_path: Path):
    site = build_harness_site(tmp_path, transcript_duration_ms=500)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # Selected flight stfu-69-fuck-off matches pa-02-final-boarding.
        page.click('[data-pa-action="play-flight"]')
        state = page.evaluate("window.__pa.getState()")
        assert state["currentId"] == "pa-02-final-boarding"
        assert state["lastMatchType"] == "flight"
        badge = page.locator("[data-pa-flight]").inner_text()
        assert "STFU 69" in badge
        assert "GATE F69" in badge

        # BYE 420 has two matching announcements (pa-04 and pa-14): rotates without repeat.
        first_bye = page.evaluate(
            "window.__pa.playForFlight('bye-420-nobody-asked').id"
        )
        second_bye = page.evaluate("window.__pa.playForFlight('BYE 420').id")
        assert {first_bye, second_bye} == {
            "pa-04-lost-and-found",
            "pa-14-flight-cancellation",
        }
        assert first_bye != second_bye

        # Unmatched flight falls back to a general notice (not a different flight's call).
        page.evaluate("window.__pa.playForFlight('unknown-999-nowhere')")
        fallback = page.evaluate("window.__pa.getState()")
        assert fallback["lastMatchType"] == "general"
        assert fallback["currentFlightId"] is None
        assert page_errors == []
        page.close()


def test_scheduler_bounds_no_repeat_and_rare_pool_weights(browser, tmp_path: Path):
    site = build_harness_site(tmp_path, transcript_duration_ms=50)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        result = page.evaluate(
            """() => {
              var host = document.createElement('div');
              document.body.appendChild(host);

              // Deterministic standard-only RNG (always >= 0.05) to test 20-item exhaustion.
              var seed = 1337;
              function standardRng() {
                seed = (seed * 16807) % 2147483647;
                return 0.1 + ((seed - 1) / 2147483646) * 0.85;
              }
              var inst = window.IDGAFPA.mount(host, {
                catalog: window.IDGAFAnnouncements,
                rng: standardRng,
                transcriptDurationMs: 50
              });

              var ids = [];
              for (var i = 0; i < 40; i += 1) {
                var item = inst.playNow();
                ids.push(item.id);
              }
              inst.stop();

              // Verify 45-90s delay bounds across 100 timer arms.
              var delays = [];
              for (var j = 0; j < 100; j += 1) {
                inst.enable({ immediate: false });
                delays.push(inst.getState().nextDelayMs);
                inst.stop();
              }
              inst.destroy();
              host.remove();

              // Verify rare pool (~5%) and #25 Management rarest weight (1 vs 4).
              var seed2 = 424242;
              function fullRng() {
                seed2 = (seed2 * 16807) % 2147483647;
                return (seed2 - 1) / 2147483646;
              }
              var sched = window.IDGAFAnnouncements.createScheduler(fullRng);
              var counts = {};
              var rareTotal = 0;
              var draws = 20000;
              for (var k = 0; k < draws; k += 1) {
                var picked = sched.next();
                counts[picked.id] = (counts[picked.id] || 0) + 1;
                if (picked.pool === 'rare') rareTotal += 1;
              }

              return {
                ids: ids,
                delays: delays,
                rareRate: rareTotal / draws,
                rareCounts: {
                  r21: counts['pa-21-missing-father'] || 0,
                  r22: counts['pa-22-def-con-special'] || 0,
                  r23: counts['pa-23-microsoft-advisory'] || 0,
                  r24: counts['pa-24-the-homelab'] || 0,
                  r25: counts['pa-25-management'] || 0
                }
              };
            }"""
        )

        ids = result["ids"]
        assert len(set(ids[:20])) == 20, "Standard pool repeated before exhausting 20"
        assert len(set(ids[20:40])) == 20, "Second cycle did not cover all 20 unique"
        for idx in range(1, len(ids)):
            assert ids[idx] != ids[idx - 1], (
                f"Immediate repeat at index {idx}: {ids[idx]}"
            )

        delays = result["delays"]
        assert min(delays) >= 45000
        assert max(delays) <= 90000
        assert len(set(delays)) > 10

        assert 0.04 <= result["rareRate"] <= 0.06
        rc = result["rareCounts"]
        assert rc["r25"] > 0
        assert rc["r25"] < min(rc["r21"], rc["r22"], rc["r23"], rc["r24"])
        page.close()


def test_keyboard_navigation_accessibility_and_responsive_viewports(
    browser, tmp_path: Path
):
    site = build_harness_site(tmp_path, transcript_duration_ms=500)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # Keyboard operation on toggle, play-next, flight-call, and stop.
        page.focus('[data-pa-action="toggle"]')
        page.keyboard.press("Enter")
        page.wait_for_function("() => window.__pa.getState().enabled === true")
        assert page.get_attribute('[data-pa-action="toggle"]', "aria-pressed") == "true"

        page.focus('[data-pa-action="play-next"]')
        page.keyboard.press("Space")
        page.wait_for_function("() => window.__pa.getState().playCount >= 2")

        page.focus('[data-pa-action="stop"]')
        page.keyboard.press("Enter")
        assert page.evaluate("window.__pa.getState().speaking") is False
        assert page.evaluate("window.__pa.getState().enabled") is False

        # Responsive overflow and 44px+ touch target checks at 320, 390, 768, 1280.
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            page.wait_for_timeout(40)
            overflow = page.evaluate(
                "document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow is False, f"Horizontal overflow at viewport {width}px"
            boxes = page.evaluate(
                """() => Array.from(document.querySelectorAll('.pa-console .pa-btn')).map(function (btn) {
                  var r = btn.getBoundingClientRect();
                  return { action: btn.getAttribute('data-pa-action'), w: r.width, h: r.height };
                })"""
            )
            assert len(boxes) == 4
            for box in boxes:
                assert box["h"] >= 44, f"Button {box} under 44px height at {width}px"
                assert box["w"] >= 44, f"Button {box} under 44px width at {width}px"

        # Reduced motion disables pulse animation and button transitions.
        page.emulate_media(reduced_motion="reduce")
        page.click('[data-pa-action="toggle"]')
        page.wait_for_function("() => window.__pa.getState().speaking === true")
        anim = page.evaluate(
            "getComputedStyle(document.querySelector('.pa-dot')).animationName"
        )
        assert anim == "none"
        page.click('[data-pa-action="stop"]')
        assert page_errors == []
        page.close()


def test_announcement_played_callback_and_rewards_achievement_hook(
    browser, tmp_path: Path
):
    site = build_harness_site(tmp_path, transcript_duration_ms=200)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        result = page.evaluate(
            """() => {
              var apology = {
                id: 'pa-50-formal-apology',
                number: 50,
                pool: 'ultra_rare',
                weight: 1,
                topic: 'formal_apology',
                title: 'The Formal Apology',
                flightCode: null,
                flightId: null,
                scheduleId: null,
                gate: null,
                achievementId: 'fiscal_irresponsibility',
                transcript: 'We apologize for building Terminal 2 in response to one comment.',
                audioReady: false,
                sources: []
              };
              var items = window.IDGAFAnnouncements.items.concat([apology]);
              var catalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: { available: false, postPauseMs: 25, sources: [] },
                items: items,
                byId: function (id) {
                  for (var i = 0; i < items.length; i += 1) {
                    if (items[i].id === id) return items[i];
                  }
                  return null;
                }
              };

              var playedIds = [];
              var rewardCalls = [];
              window.IDGAFRewards = {
                recordEvent: function (eventName, meta) {
                  rewardCalls.push({ eventName: eventName, meta: meta });
                }
              };

              var host = document.createElement('div');
              document.body.appendChild(host);
              var inst = window.IDGAFPA.mount(host, {
                catalog: catalog,
                transcriptDurationMs: 200,
                onAnnouncementPlayed: function (item) {
                  playedIds.push(item.id);
                }
              });

              // Standard announcement without achievementId: callback fires, rewards does not.
              inst.playNow({ announcementId: 'pa-01-welcome' });
              var afterStandard = rewardCalls.length;

              // Ultra-rare #50 with achievementId triggers IDGAFRewards.recordEvent.
              inst.playNow({ announcementId: 'pa-50-formal-apology' });
              var badgeText = host.querySelector('[data-pa-rare]').textContent;
              var badgeVisible = !host.querySelector('[data-pa-rare]').classList.contains('pa-hidden');
              var transcriptWithRewards = host.querySelector('[data-pa-transcript]').textContent;
              inst.stop();

              // Safe when IDGAFRewards is undefined.
              delete window.IDGAFRewards;
              inst.playNow({ announcementId: 'pa-50-formal-apology' });
              var stateWithoutRewards = inst.getState();
              inst.stop();

              // Safe when callbacks throw.
              window.IDGAFRewards = {
                recordEvent: function () {
                  throw new Error('simulated rewards failure');
                }
              };
              var throwingInst = window.IDGAFPA.mount(host, {
                catalog: catalog,
                transcriptDurationMs: 200,
                onAnnouncementPlayed: function () {
                  throw new Error('simulated callback failure');
                }
              });
              throwingInst.playNow({ announcementId: 'pa-50-formal-apology' });
              var stateAfterThrow = throwingInst.getState();
              throwingInst.destroy();
              delete window.IDGAFRewards;
              host.remove();

              return {
                playedIds: playedIds,
                afterStandard: afterStandard,
                rewardCalls: rewardCalls,
                badgeText: badgeText,
                badgeVisible: badgeVisible,
                transcriptWithRewards: transcriptWithRewards,
                stateWithoutRewards: stateWithoutRewards,
                stateAfterThrow: stateAfterThrow
              };
            }"""
        )

        assert result["playedIds"] == [
            "pa-01-welcome",
            "pa-50-formal-apology",
            "pa-50-formal-apology",
        ]
        assert result["afterStandard"] == 0
        assert result["rewardCalls"] == [
            {
                "eventName": "pa_announcement",
                "meta": {
                    "announcementId": "pa-50-formal-apology",
                    "achievementId": "fiscal_irresponsibility",
                },
            }
        ]
        assert result["badgeVisible"] is True
        assert result["badgeText"] == "ULTRA RARE"
        assert "Terminal 2" in result["transcriptWithRewards"]
        assert result["stateWithoutRewards"]["currentId"] == "pa-50-formal-apology"
        assert result["stateAfterThrow"]["currentId"] == "pa-50-formal-apology"
        assert result["stateAfterThrow"]["speaking"] is True
        assert page_errors == []
        page.close()


def test_file_protocol_direct_use(browser, tmp_path: Path):
    site = build_harness_site(tmp_path, transcript_duration_ms=400)
    page = browser.new_page()
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.goto((site / "index.html").resolve().as_uri(), wait_until="load")

    assert page.evaluate("window.__pa.getState().enabled") is False
    page.click('[data-pa-action="play-flight"]')
    page.wait_for_function(
        "() => window.__pa.getState().currentId === 'pa-02-final-boarding'"
    )
    assert "Final Boarding Call" in page.locator("[data-pa-transcript]").inner_text()
    page.click('[data-pa-action="stop"]')
    assert page.evaluate("window.__pa.getState().speaking") is False
    assert page_errors == []
    page.close()


def test_single_audio_element_reuse_across_chime_voice_and_next_clip(
    browser, tmp_path: Path
):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome", "pa-02-final-boarding"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome", "pa-02-final-boarding"},
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              var NativeAudio = window.Audio;
              window.__audioTracker = { created: 0, srcs: [] };
              window.Audio = function () {
                var el = new NativeAudio();
                window.__audioTracker.created += 1;
                var origPlay = el.play.bind(el);
                el.play = function () {
                  window.__audioTracker.srcs.push(el.getAttribute('src') || el.src);
                  return origPlay();
                };
                return el;
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # Lazy instantiation: zero HTMLAudioElement created while silent.
        assert page.evaluate("window.__audioTracker.created") == 0

        # Play first clip (chime -> 250ms pause -> voice), wait until finished.
        page.evaluate(
            """() => {
              window.__pa.enable({ immediate: false });
              window.__pa.playNow({ announcementId: 'pa-01-welcome' });
            }"""
        )
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false && "
            "window.__pa.getState().timerActive === true",
            timeout=5000,
        )

        # Play second clip (chime -> 250ms pause -> voice), wait until finished.
        page.evaluate(
            "() => window.__pa.playNow({ announcementId: 'pa-02-final-boarding' })"
        )
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 2 && "
            "window.__pa.getState().speaking === false",
            timeout=5000,
        )

        tracker = page.evaluate("window.__audioTracker")
        assert tracker["created"] == 1, (
            f"Expected single reused Audio element: {tracker}"
        )
        assert len(tracker["srcs"]) == 4
        assert any("chime.wav" in s for s in tracker["srcs"])
        assert any("pa-01-welcome.wav" in s for s in tracker["srcs"])
        assert any("pa-02-final-boarding.wav" in s for s in tracker["srcs"])
        assert page_errors == []
        page.close()


def test_blocked_autostart_defers_on_announcement_played_until_unlock(
    browser, tmp_path: Path
):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowPlay = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException(
                      'The request is not allowed by the user agent',
                      'NotAllowedError'
                    )
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        # Blocked autoStartAttempt must call onAnnouncementPlayed 0 times.
        assert page.evaluate("window.__paPlayedIds") == []
        assert page.evaluate("window.__pa.getState().playCount") == 0

        # Allow playback and unlock with a click: onAnnouncementPlayed fires exactly once
        # across the full chime -> pause -> voice lifecycle.
        page.evaluate("() => { window.__allowPlay = true; }")
        page.click("h2")
        page.wait_for_function(
            "() => window.__paPlayedIds.length === 1 && "
            "window.__pa.getState().speaking === false",
            timeout=5000,
        )
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page.evaluate("window.__pa.getState().currentId") == "pa-01-welcome"
        assert page.evaluate("window.__pa.getState().playCount") == 1
        assert page_errors == []
        page.close()


def test_non_activation_keys_do_not_disarm_and_enter_unlocks(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowPlay = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        # Non-activation keys must NOT disarm or fall into Standby.
        for key in ("Tab", "Shift", "Escape", "Alt", "ArrowDown"):
            page.keyboard.press(key)
            page.wait_for_timeout(30)
            st = page.evaluate("window.__pa.getState()")
            assert st["armedForGesture"] is True, f"Key {key} disarmed PA Ready"
            assert st["playCount"] == 0, f"Key {key} incremented playCount"
            assert page.locator("[data-pa-status]").text_content() == "PA Ready"

        # Now focus non-button body/heading and press Enter to unlock pa-01-welcome.
        page.evaluate(
            "() => { document.activeElement && document.activeElement.blur(); window.__allowPlay = true; }"
        )
        page.keyboard.press("Enter")
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        st = page.evaluate("window.__pa.getState()")
        assert st["currentId"] == "pa-01-welcome"
        assert st["armedForGesture"] is False
        assert page_errors == []
        page.close()


def test_pointerdown_blocked_then_click_allowed_unlocks_without_standby(
    browser, tmp_path: Path
):
    """Stray or blocked pointerdown never disarms PA Ready; click unlocks cleanly (file + WebAudio)."""
    # Case 1: File chime available.
    site_file = build_harness_site(
        tmp_path / "file_chime",
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site_file) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__clickSeen = false;
              window.addEventListener('click', function () {
                window.__clickSeen = true;
              }, true);
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__clickSeen) {
                  return Promise.reject(
                    new DOMException(
                      'The request is not allowed by the user agent',
                      'NotAllowedError'
                    )
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        attempts_before_pd = page.evaluate(
            "window.__pa.getState().audioRequestsAttempted"
        )

        # Stray pointerdown (without click) must not disarm PA Ready or issue an audio probe.
        page.evaluate(
            """() => {
              var h2 = document.querySelector('h2');
              h2.dispatchEvent(new PointerEvent('pointerdown', {
                bubbles: true,
                cancelable: true,
                button: 0,
                pointerType: 'mouse'
              }));
            }"""
        )
        page.wait_for_timeout(80)
        after_pd = page.evaluate("window.__pa.getState()")
        assert after_pd["armedForGesture"] is True
        assert after_pd["playCount"] == 0
        assert after_pd["audioMode"] == "idle"
        assert after_pd["audioRequestsAttempted"] == attempts_before_pd
        assert page.locator("[data-pa-status]").text_content() == "PA Ready"
        assert page.evaluate("window.__paPlayedIds") == []

        # Following click unlocks and plays pa-01-welcome cleanly.
        page.click("h2")
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1 && "
            "window.__paPlayedIds.length === 1",
            timeout=4000,
        )
        after_click = page.evaluate("window.__pa.getState()")
        assert after_click["currentId"] == "pa-01-welcome"
        assert after_click["armedForGesture"] is False
        assert after_click["audioMode"] != "transcript-only"
        assert page_errors == []
        page.close()

    # Case 2: WebAudio chime fallback (chime_available=False) with suspended AudioContext until click.
    site_web = build_harness_site(
        tmp_path / "webaudio_chime",
        ready_ids={"pa-01-welcome"},
        chime_available=False,
        write_chime_wav=False,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=250,
    )
    with StrictCspServer(site_web) as server:
        page = browser.new_page()
        page_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__clickSeen = false;
              window.__resumeCalls = 0;
              window.addEventListener('click', function () {
                window.__clickSeen = true;
              }, true);
              function MockAudioContext() {
                this.state = 'suspended';
                this.currentTime = 0;
                this.destination = {};
              }
              MockAudioContext.prototype.resume = function () {
                window.__resumeCalls += 1;
                var self = this;
                if (!window.__clickSeen) {
                  return Promise.reject(
                    new DOMException('AudioContext resume blocked', 'NotAllowedError')
                  );
                }
                self.state = 'running';
                return Promise.resolve();
              };
              MockAudioContext.prototype.createOscillator = function () {
                return {
                  type: 'sine',
                  frequency: { setValueAtTime: function () {} },
                  connect: function () {},
                  start: function () {},
                  stop: function () {},
                  disconnect: function () {}
                };
              };
              MockAudioContext.prototype.createGain = function () {
                return {
                  gain: {
                    setValueAtTime: function () {},
                    exponentialRampToValueAtTime: function () {}
                  },
                  connect: function () {},
                  disconnect: function () {}
                };
              };
              MockAudioContext.prototype.close = function () {
                this.state = 'closed';
                return Promise.resolve();
              };
              window.AudioContext = MockAudioContext;
              window.webkitAudioContext = MockAudioContext;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__clickSeen) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        resumes_before_pd = page.evaluate("window.__resumeCalls")

        # Stray pointerdown does not disarm PA Ready or call AudioContext.resume().
        page.evaluate(
            """() => {
              document.querySelector('h2').dispatchEvent(
                new PointerEvent('pointerdown', {
                  bubbles: true,
                  cancelable: true,
                  button: 0,
                  pointerType: 'mouse'
                })
              );
            }"""
        )
        page.wait_for_timeout(80)
        assert page.evaluate("window.__pa.getState().armedForGesture") is True
        assert page.evaluate("window.__resumeCalls") == resumes_before_pd

        # Real click resumes WebAudio chime and unlocks pa-01-welcome cleanly.
        page.click("h2")
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1 && "
            "window.__paPlayedIds.length === 1 && "
            "window.__pa.getState().speaking === false",
            timeout=5000,
        )
        st_web = page.evaluate("window.__pa.getState()")
        assert st_web["currentId"] == "pa-01-welcome"
        assert st_web["armedForGesture"] is False
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page_errors == []
        page.close()


def test_touch_scroll_does_not_disarm_and_clean_tap_unlocks(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        context = browser.new_context(has_touch=True)
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowPlay = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        # Touch pointerdown + scroll (> 12px delta) must NOT disarm or fire play.
        page.evaluate(
            """() => {
              window.__allowPlay = true;
              var h2 = document.querySelector('h2');
              h2.dispatchEvent(new PointerEvent('pointerdown', {
                bubbles: true,
                pointerType: 'touch',
                button: 0
              }));
              var ts = new Event('touchstart', { bubbles: true });
              Object.defineProperty(ts, 'touches', { value: [{ clientX: 100, clientY: 200 }] });
              h2.dispatchEvent(ts);
              var te = new Event('touchend', { bubbles: true });
              Object.defineProperty(te, 'touches', { value: [] });
              Object.defineProperty(te, 'changedTouches', { value: [{ clientX: 100, clientY: 230 }] });
              h2.dispatchEvent(te);
            }"""
        )
        page.wait_for_timeout(80)
        after_scroll = page.evaluate("window.__pa.getState()")
        assert after_scroll["armedForGesture"] is True
        assert after_scroll["playCount"] == 0
        assert page.locator("[data-pa-status]").text_content() == "PA Ready"

        # Clean touch tap (< 12px delta) followed by mobile synthetic click unlocks once
        # with zero double-trigger.
        page.evaluate(
            """() => {
              var h2 = document.querySelector('h2');
              var ts = new Event('touchstart', { bubbles: true });
              Object.defineProperty(ts, 'touches', { value: [{ clientX: 100, clientY: 200 }] });
              h2.dispatchEvent(ts);
              var te = new Event('touchend', { bubbles: true });
              Object.defineProperty(te, 'touches', { value: [] });
              Object.defineProperty(te, 'changedTouches', { value: [{ clientX: 103, clientY: 204 }] });
              h2.dispatchEvent(te);
              h2.dispatchEvent(new MouseEvent('click', {
                bubbles: true,
                cancelable: true,
                button: 0
              }));
            }"""
        )
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1 && "
            "window.__pa.getState().speaking === false",
            timeout=5000,
        )
        after_tap = page.evaluate("window.__pa.getState()")
        assert after_tap["currentId"] == "pa-01-welcome"
        assert after_tap["armedForGesture"] is False
        assert after_tap["playCount"] == 1
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page_errors == []
        context.close()


def test_drag_off_and_tab_on_controls_keep_pa_ready_armed(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowPlay = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        # Drag-off (pointerdown without click) and Tab on #sound and Play Next must keep PA Ready armed.
        for selector in ("#sound", '[data-pa-action="play-next"]'):
            page.evaluate(
                """(sel) => {
                  var el = document.querySelector(sel);
                  el.focus();
                  el.dispatchEvent(new PointerEvent('pointerdown', {
                    bubbles: true,
                    button: 0,
                    pointerType: 'mouse'
                  }));
                }""",
                selector,
            )
            page.keyboard.press("Tab")
            page.wait_for_timeout(40)
            st = page.evaluate("window.__pa.getState()")
            assert st["armedForGesture"] is True, f"Control {selector} wedged PA Ready"
            assert st["playCount"] == 0
            assert page.locator("[data-pa-status]").text_content() == "PA Ready"

        # Subsequent normal click on heading unlocks cleanly.
        page.evaluate("() => { window.__allowPlay = true; }")
        page.click("h2")
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert page.evaluate("window.__pa.getState().currentId") == "pa-01-welcome"
        assert page.evaluate("window.__pa.getState().armedForGesture") is False
        assert page_errors == []
        page.close()


def test_background_tab_reveal_and_pageshow_recovery(browser, tmp_path: Path):
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=300,
    )
    with StrictCspServer(site) as server:
        # Case A: Background-tab load -> reveal when autoplay is allowed plays immediately.
        page_ok = browser.new_page()
        errors_ok: list[str] = []
        page_ok.on("pageerror", lambda err: errors_ok.append(str(err)))
        page_ok.add_init_script(
            """
            window.__mockHidden = true;
            Object.defineProperty(document, 'hidden', {
              configurable: true,
              get: function () { return window.__mockHidden; }
            });
            """
        )
        page_ok.goto(f"{server.url}/index.html", wait_until="networkidle")
        st_hidden = page_ok.evaluate("window.__pa.getState()")
        assert st_hidden["enabled"] is True
        assert st_hidden["armedForGesture"] is True
        assert st_hidden["playCount"] == 0
        assert page_ok.locator("[data-pa-status]").text_content() == "Paused"

        page_ok.evaluate(
            """() => {
              window.__mockHidden = false;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        page_ok.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        st_revealed = page_ok.evaluate("window.__pa.getState()")
        assert st_revealed["currentId"] == "pa-01-welcome"
        assert st_revealed["armedForGesture"] is False
        assert errors_ok == []
        page_ok.close()

        # Case B: Background-tab load -> reveal when autoplay is blocked stays PA Ready;
        # pageshow (persisted: true) retries auto-start and plays once allowed.
        page_blk = browser.new_page()
        errors_blk: list[str] = []
        page_blk.on("pageerror", lambda err: errors_blk.append(str(err)))
        page_blk.add_init_script(
            """
            window.__mockHidden = true;
            window.__allowPlay = false;
            Object.defineProperty(document, 'hidden', {
              configurable: true,
              get: function () { return window.__mockHidden; }
            });
            var origPlay = HTMLMediaElement.prototype.play;
            HTMLMediaElement.prototype.play = function () {
              if (!window.__allowPlay) {
                return Promise.reject(
                  new DOMException('Autoplay blocked', 'NotAllowedError')
                );
              }
              return origPlay.apply(this, arguments);
            };
            """
        )
        page_blk.goto(f"{server.url}/index.html", wait_until="networkidle")
        page_blk.evaluate(
            """() => {
              window.__mockHidden = false;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        page_blk.wait_for_timeout(120)
        st_blocked = page_blk.evaluate("window.__pa.getState()")
        assert st_blocked["enabled"] is True
        assert st_blocked["armedForGesture"] is True
        assert st_blocked["playCount"] == 0
        assert page_blk.locator("[data-pa-status]").text_content() == "PA Ready"

        # Simulate bfcache pageshow restore (persisted: true) once autoplay is allowed.
        page_blk.evaluate(
            """() => {
              window.__allowPlay = true;
              window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
            }"""
        )
        page_blk.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        st_restored = page_blk.evaluate("window.__pa.getState()")
        assert st_restored["currentId"] == "pa-01-welcome"
        assert st_restored["armedForGesture"] is False

        # Second pageshow (persisted: true) while active cancels stale playback and re-arms schedule timer.
        page_blk.evaluate(
            """() => {
              window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
            }"""
        )
        st_rearmed = page_blk.evaluate("window.__pa.getState()")
        assert st_rearmed["speaking"] is False
        assert st_rearmed["timerActive"] is True
        assert 45000 <= st_rearmed["nextDelayMs"] <= 90000
        assert errors_blk == []
        page_blk.close()


def test_chime_success_with_voice_not_allowed_degrades_without_rollback_or_double_fire(
    browser, tmp_path: Path
):
    """Chime success + voice NotAllowedError degrades to transcript hold without rollback or double-fire."""
    # Case 1: File chime succeeds, voice rejects with NotAllowedError.
    site_file = build_harness_site(
        tmp_path / "file_chime_voice_blocked",
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=250,
    )
    with StrictCspServer(site_file) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowChime = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                var src = this.getAttribute('src') || this.src || '';
                if (!window.__allowChime || src.indexOf('pa-01-welcome') !== -1) {
                  return Promise.reject(
                    new DOMException(
                      'The request is not allowed by the user agent',
                      'NotAllowedError'
                    )
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        page.evaluate("() => { window.__allowChime = true; }")
        page.click("h2")
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false && "
            "window.__pa.getState().timerActive === true",
            timeout=5000,
        )
        st = page.evaluate("window.__pa.getState()")
        assert st["armedForGesture"] is False
        assert st["currentId"] == "pa-01-welcome"
        assert st["playCount"] == 1
        assert st["audioMode"] == "unavailable"
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page_errors == []
        page.close()

    # Case 2: WebAudio chime succeeds, voice rejects with NotAllowedError.
    site_web = build_harness_site(
        tmp_path / "webaudio_chime_voice_blocked",
        ready_ids={"pa-01-welcome"},
        chime_available=False,
        write_chime_wav=False,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=250,
    )
    with StrictCspServer(site_web) as server:
        page = browser.new_page()
        page_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowWebAudio = false;
              function MockAudioContext() {
                this.state = 'suspended';
                this.currentTime = 0;
                this.destination = {};
              }
              MockAudioContext.prototype.resume = function () {
                if (!window.__allowWebAudio) {
                  return Promise.reject(
                    new DOMException('AudioContext blocked', 'NotAllowedError')
                  );
                }
                this.state = 'running';
                return Promise.resolve();
              };
              MockAudioContext.prototype.createOscillator = function () {
                return {
                  type: 'sine',
                  frequency: { setValueAtTime: function () {} },
                  connect: function () {},
                  start: function () {},
                  stop: function () {},
                  disconnect: function () {}
                };
              };
              MockAudioContext.prototype.createGain = function () {
                return {
                  gain: {
                    setValueAtTime: function () {},
                    exponentialRampToValueAtTime: function () {}
                  },
                  connect: function () {},
                  disconnect: function () {}
                };
              };
              MockAudioContext.prototype.close = function () {
                this.state = 'closed';
                return Promise.resolve();
              };
              window.AudioContext = MockAudioContext;
              window.webkitAudioContext = MockAudioContext;
              HTMLMediaElement.prototype.play = function () {
                return Promise.reject(
                  new DOMException('Voice blocked', 'NotAllowedError')
                );
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        page.evaluate("() => { window.__allowWebAudio = true; }")
        page.click("h2")
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false && "
            "window.__pa.getState().timerActive === true",
            timeout=5000,
        )
        st_web = page.evaluate("window.__pa.getState()")
        assert st_web["armedForGesture"] is False
        assert st_web["currentId"] == "pa-01-welcome"
        assert st_web["playCount"] == 1
        assert st_web["audioMode"] == "unavailable"
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page_errors == []
        page.close()


def test_repeated_tab_switches_and_window_focus_do_not_spam_or_flicker(
    browser, tmp_path: Path
):
    """Repeated hidden -> visible switches and window focus after initial visible probe do not spam or flicker."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=250,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__mockHidden = false;
              Object.defineProperty(document, 'hidden', {
                configurable: true,
                get: function () { return window.__mockHidden; }
              });
              Object.defineProperty(navigator, 'userActivation', {
                configurable: true,
                get: function () { return { hasBeenActive: true, isActive: false }; }
              });
              HTMLMediaElement.prototype.play = function () {
                return Promise.reject(
                  new DOMException('Autoplay blocked', 'NotAllowedError')
                );
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        baseline = page.evaluate(
            """() => {
              window.__statusHistory = [];
              var statusNode = document.querySelector('[data-pa-status]');
              window.__statusObserver = new MutationObserver(function () {
                window.__statusHistory.push(statusNode.textContent);
              });
              window.__statusObserver.observe(statusNode, {
                childList: true,
                characterData: true,
                subtree: true
              });
              return {
                attempts: window.__pa.getState().audioRequestsAttempted,
                eventsLen: window.__paEvents.length
              };
            }"""
        )

        # Fire window focus events and 3 hidden -> visible cycles.
        page.evaluate(
            """() => {
              window.dispatchEvent(new Event('focus'));
              for (var i = 0; i < 3; i += 1) {
                window.__mockHidden = true;
                document.dispatchEvent(new Event('visibilitychange'));
                window.__mockHidden = false;
                document.dispatchEvent(new Event('visibilitychange'));
                window.dispatchEvent(new Event('focus'));
              }
            }"""
        )
        page.wait_for_timeout(120)

        after = page.evaluate(
            """() => {
              window.__statusObserver.disconnect();
              return {
                state: window.__pa.getState(),
                eventsLen: window.__paEvents.length,
                statusText: document.querySelector('[data-pa-status]').textContent,
                statusHistory: window.__statusHistory
              };
            }"""
        )
        assert after["state"]["audioRequestsAttempted"] == baseline["attempts"]
        assert after["state"]["armedForGesture"] is True
        assert after["state"]["playCount"] == 0
        assert after["eventsLen"] == baseline["eventsLen"]
        assert after["statusText"] == "PA Ready"
        assert "Chime" not in after["statusHistory"]
        assert "On Air" not in after["statusHistory"]
        assert page_errors == []
        page.close()


def test_destroy_while_armed_or_mid_playback_cleans_listeners_timers_and_audio(
    browser, tmp_path: Path
):
    """destroy() while armed or mid-playback removes listeners, clears timers, and releases sharedAudio."""
    # Case 1: destroy() while armed for gesture.
    site_armed = build_harness_site(
        tmp_path / "destroy_armed",
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=250,
    )
    with StrictCspServer(site_armed) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__allowPlay = false;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        attempts_before = page.evaluate("window.__pa.getState().audioRequestsAttempted")

        page.evaluate("() => { window.__pa.destroy(); }")
        st_destroyed = page.evaluate("window.__pa.getState()")
        assert st_destroyed["destroyed"] is True
        assert st_destroyed["enabled"] is False
        assert st_destroyed["armedForGesture"] is False
        assert page.locator("#pa-mount").evaluate("el => el.childNodes.length") == 0

        # Subsequent gestures, visibilitychange, and pageshow must be complete no-ops.
        page.evaluate(
            """() => {
              window.__allowPlay = true;
              var h2 = document.querySelector('h2');
              h2.click();
              document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
              document.dispatchEvent(new Event('visibilitychange'));
              window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true }));
            }"""
        )
        page.wait_for_timeout(120)
        st_after = page.evaluate("window.__pa.getState()")
        assert st_after["audioRequestsAttempted"] == attempts_before
        assert st_after["playCount"] == 0
        assert page.evaluate("window.__paPlayedIds") == []
        assert page_errors == []
        page.close()

    # Case 2: destroy() mid-playback releases sharedAudio and cancels pending timers.
    site_playing = build_harness_site(
        tmp_path / "destroy_playing",
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=False,
        transcript_duration_ms=300,
    )
    with StrictCspServer(site_playing) as server:
        page = browser.new_page()
        page_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              var NativeAudio = window.Audio;
              window.__audioCleanup = { paused: 0, removedSrc: 0, loaded: 0 };
              window.Audio = function () {
                var el = new NativeAudio();
                var origPause = el.pause.bind(el);
                var origRemoveAttr = el.removeAttribute.bind(el);
                var origLoad = el.load.bind(el);
                el.pause = function () {
                  window.__audioCleanup.paused += 1;
                  return origPause();
                };
                el.removeAttribute = function (name) {
                  if (name === 'src') {
                    window.__audioCleanup.removedSrc += 1;
                  }
                  return origRemoveAttr(name);
                };
                el.load = function () {
                  window.__audioCleanup.loaded += 1;
                  return origLoad();
                };
                return el;
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.evaluate(
            """() => {
              window.__pa.enable({ immediate: false });
              window.__pa.playNow({ announcementId: 'pa-01-welcome' });
            }"""
        )
        page.wait_for_function("() => window.__pa.getState().speaking === true")

        events_before = page.evaluate(
            """() => {
              window.__pa.destroy();
              return window.__paEvents.length;
            }"""
        )
        cleanup_info = page.evaluate("window.__audioCleanup")
        assert cleanup_info["paused"] >= 1
        assert cleanup_info["removedSrc"] >= 1
        assert cleanup_info["loaded"] >= 1

        # Wait past chime + pause + voice durations to verify no stray timer fires.
        page.wait_for_timeout(450)
        st_done = page.evaluate("window.__pa.getState()")
        assert st_done["destroyed"] is True
        assert st_done["speaking"] is False
        assert st_done["timerActive"] is False
        assert page.evaluate("window.__paEvents.length") == events_before
        assert page_errors == []
        page.close()

    # Case 3: destroy() mid-WebAudio resume clears webAudioResumeTimer and closes AudioContext.
    site_web_destroy = build_harness_site(
        tmp_path / "destroy_webaudio_resume",
        ready_ids={"pa-01-welcome"},
        chime_available=False,
        write_chime_wav=False,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=False,
        transcript_duration_ms=200,
    )
    with StrictCspServer(site_web_destroy) as server:
        page = browser.new_page()
        page_errors = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__webAudioClosed = false;
              function HangingAudioContext() {
                this.state = 'suspended';
                this.currentTime = 0;
                this.destination = {};
              }
              HangingAudioContext.prototype.resume = function () {
                return new Promise(function () {});
              };
              HangingAudioContext.prototype.close = function () {
                this.state = 'closed';
                window.__webAudioClosed = true;
                return Promise.resolve();
              };
              window.AudioContext = HangingAudioContext;
              window.webkitAudioContext = HangingAudioContext;
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        events_before = page.evaluate(
            """() => {
              window.__pa.playNow({ announcementId: 'pa-01-welcome' });
              window.__pa.destroy();
              return window.__paEvents.length;
            }"""
        )
        assert page.evaluate("window.__webAudioClosed") is True
        # Wait past 350ms webAudioResumeTimer guard to confirm it was cleared cleanly.
        page.wait_for_timeout(450)
        st_web_done = page.evaluate("window.__pa.getState()")
        assert st_web_done["destroyed"] is True
        assert st_web_done["speaking"] is False
        assert st_web_done["timerActive"] is False
        assert page.evaluate("window.__paEvents.length") == events_before
        assert page_errors == []
        page.close()


def test_unsafe_audio_sources_rejected_with_zero_http_requests(browser, tmp_path: Path):
    """isSafeLocalSrc rejects traversal, percent-encoded, root, and external sources with zero requests."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        chime_available=False,
        write_chime_wav=False,
        write_voice_wavs={"pa-01-welcome"},
        transcript_duration_ms=120,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        external_requests: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "request",
            lambda req: (
                external_requests.append(req.url) if "evil.example" in req.url else None
            ),
        )
        page.add_init_script(
            """
            window.AudioContext = undefined;
            window.webkitAudioContext = undefined;
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        requests_before = len(server.requests)

        result = page.evaluate(
            """() => {
              var unsafeSrcs = [
                'audio/%2e%2e/index.html',
                'audio/%2f..%2findex.html',
                '/index.html',
                'https://evil.example/a.mp3',
                '//evil.example/a.mp3',
                '../secret.wav'
              ];
              var host = document.createElement('div');
              document.body.appendChild(host);
              var item = {
                id: 'pa-unsafe-test',
                number: 99,
                pool: 'standard',
                weight: 1,
                topic: 'unsafe_test',
                title: 'Unsafe Source Test',
                flightCode: null,
                flightId: null,
                scheduleId: null,
                gate: null,
                transcript: 'Testing unsafe source rejection.',
                audioReady: true,
                sources: unsafeSrcs.map(function (src) {
                  return { type: 'audio/mpeg', src: src };
                })
              };
              var catalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: {
                  available: true,
                  postPauseMs: 10,
                  sources: unsafeSrcs.map(function (src) {
                    return { type: 'audio/mpeg', src: src };
                  })
                },
                items: [item],
                byId: function (id) {
                  return id === item.id ? item : null;
                }
              };
              var inst = window.IDGAFPA.mount(host, {
                catalog: catalog,
                transcriptDurationMs: 120
              });
              inst.playNow({ announcementId: item.id });
              var st = inst.getState();
              inst.destroy();
              host.remove();
              return st;
            }"""
        )
        page.wait_for_timeout(150)

        assert result["audioRequestsAttempted"] == 0
        assert result["audioMode"] == "unavailable"
        assert external_requests == []
        assert server.requests[requests_before:] == []
        assert page_errors == []
        page.close()


def test_webaudio_schedule_notes_stops_osc_when_overtone_start_throws(
    browser, tmp_path: Path
):
    """scheduleNotes() stops and disconnects osc if overtone.start() throws."""
    site = build_harness_site(
        tmp_path,
        ready_ids=set(),
        chime_available=False,
        write_chime_wav=False,
        transcript_duration_ms=150,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__oscRecords = [];
              window.__gainRecords = [];
              function FaultyAudioContext() {
                this.state = 'running';
                this.currentTime = 1;
                this.destination = {};
              }
              FaultyAudioContext.prototype.createOscillator = function () {
                var idx = window.__oscRecords.length;
                var rec = {
                  index: idx,
                  started: 0,
                  stopped: 0,
                  disconnected: 0
                };
                window.__oscRecords.push(rec);
                return {
                  type: 'sine',
                  frequency: { setValueAtTime: function () {} },
                  connect: function () {},
                  start: function () {
                    rec.started += 1;
                    if (idx === 1) {
                      throw new Error('simulated overtone.start failure');
                    }
                  },
                  stop: function () {
                    rec.stopped += 1;
                  },
                  disconnect: function () {
                    rec.disconnected += 1;
                  }
                };
              };
              FaultyAudioContext.prototype.createGain = function () {
                var rec = { disconnected: 0 };
                window.__gainRecords.push(rec);
                return {
                  gain: {
                    setValueAtTime: function () {},
                    exponentialRampToValueAtTime: function () {}
                  },
                  connect: function () {},
                  disconnect: function () {
                    rec.disconnected += 1;
                  }
                };
              };
              FaultyAudioContext.prototype.close = function () {
                this.state = 'closed';
                return Promise.resolve();
              };
              window.AudioContext = FaultyAudioContext;
              window.webkitAudioContext = FaultyAudioContext;
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        page.evaluate(
            "() => { window.__pa.playNow({ announcementId: 'pa-01-welcome' }); }"
        )
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false", timeout=4000
        )

        osc_records = page.evaluate("window.__oscRecords")
        gain_records = page.evaluate("window.__gainRecords")
        assert len(osc_records) == 2
        assert osc_records[0]["started"] == 1
        assert osc_records[0]["stopped"] >= 1
        assert osc_records[0]["disconnected"] >= 1
        assert osc_records[1]["started"] == 1
        assert osc_records[1]["disconnected"] >= 1
        assert len(gain_records) == 2
        assert all(rec["disconnected"] >= 1 for rec in gain_records)
        assert page.evaluate("window.__pa.getState().audioMode") == "unavailable"
        assert page_errors == []
        page.close()


def test_arm_schedule_timer_clamps_delay_to_max_32bit_timeout(browser, tmp_path: Path):
    """armScheduleTimer() clamps nextDelayMs above 2147483647 to 2147483647."""
    site = build_harness_site(tmp_path, transcript_duration_ms=120)
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        result = page.evaluate(
            """() => {
              var recordedDelays = [];
              var origSetTimeout = window.setTimeout;
              window.setTimeout = function (fn, delay) {
                recordedDelays.push(delay);
                return origSetTimeout.apply(window, arguments);
              };
              var host = document.createElement('div');
              document.body.appendChild(host);
              var baseItems = window.IDGAFAnnouncements.items;
              var catalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: { available: false, postPauseMs: 10, sources: [] },
                items: baseItems,
                byId: window.IDGAFAnnouncements.byId,
                createScheduler: function () {
                  return {
                    next: function () { return baseItems[0]; },
                    nextDelayMs: function () { return 2147483648 + 50000; },
                    reset: function () {}
                  };
                }
              };
              var inst = window.IDGAFPA.mount(host, {
                catalog: catalog,
                transcriptDurationMs: 120
              });
              inst.enable({ immediate: false });
              var st = inst.getState();
              inst.destroy();
              host.remove();
              window.setTimeout = origSetTimeout;
              return {
                state: st,
                recordedDelays: recordedDelays
              };
            }"""
        )

        assert result["state"]["timerActive"] is True
        assert result["state"]["nextDelayMs"] == 2147483647
        assert result["recordedDelays"] == [2147483647]
        assert page_errors == []
        page.close()


def test_gate_prompt_hidden_when_autoplay_succeeds(browser, tmp_path: Path):
    """When autoplay succeeds with gatePrompt=true, the Gate Entry overlay is never shown."""
    site = build_harness_site(
        tmp_path / "gate_ok",
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              HTMLMediaElement.prototype.play = function () {
                var el = this;
                el.dispatchEvent(new Event('playing'));
                setTimeout(function () {
                  el.dispatchEvent(new Event('ended'));
                }, 20);
                return Promise.resolve();
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().playCount === 1")

        overlay = page.locator("[data-pa-gate-overlay]")
        assert overlay.count() == 1
        assert overlay.is_hidden() is True
        assert overlay.evaluate("el => el.hidden") is True
        assert overlay.evaluate("el => el.classList.contains('is-visible')") is False
        st = page.evaluate("window.__pa.getState()")
        assert st["armedForGesture"] is False
        assert st["currentId"] == "pa-01-welcome"
        assert page.evaluate("Object.isFrozen(window.IDGAFPA)") is True
        assert page.evaluate("Object.isFrozen(window.__pa)") is True
        assert page.evaluate("Object.isFrozen(window.__pa.getState())") is True
        assert page_errors == []
        page.close()

    # Default gatePrompt=false mounts no overlay node at all.
    site_default = build_harness_site(
        tmp_path / "gate_off",
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=False,
    )
    with StrictCspServer(site_default) as server:
        page = browser.new_page()
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        assert page.locator("[data-pa-gate-overlay]").count() == 0
        page.close()


def test_gate_prompt_enter_mute_backdrop_visibility_and_destroy(
    browser, tmp_path: Path
):
    """Gate Entry overlay shows on autoplay block, handles Enter/Mute/page-click/visibility/destroy cleanly."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    block_script = """
        (function () {
          window.__allowPlay = false;
          window.__mockHidden = false;
          Object.defineProperty(document, 'hidden', {
            configurable: true,
            get: function () { return window.__mockHidden; }
          });
          var origPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            if (!window.__allowPlay) {
              return Promise.reject(
                new DOMException('Autoplay blocked', 'NotAllowedError')
              );
            }
            return origPlay.apply(this, arguments);
          };
        })();
    """
    with StrictCspServer(site) as server:
        # Case 1: Enter Terminal (Sound On) + responsive layout + visibilitychange.
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page_errors: list[str] = []
        console_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: (
                console_errors.append(msg.text) if msg.type == "error" else None
            ),
        )
        page.add_init_script(block_script)
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")

        overlay = page.locator("[data-pa-gate-overlay]")
        assert overlay.is_visible() is True
        assert overlay.evaluate("el => el.hidden") is False
        assert overlay.evaluate("el => el.classList.contains('is-visible')") is True
        assert overlay.get_attribute("role") == "region"
        assert overlay.get_attribute("aria-label") == "Terminal audio checkpoint"
        assert (
            page.locator('[data-pa-gate-action="enter"]').text_content()
            == "Enter Terminal (Sound On)"
        )
        assert (
            page.locator('[data-pa-gate-action="mute"]').text_content()
            == "Enter Silently (Mute PA)"
        )
        assert (
            page.evaluate(
                "() => getComputedStyle(document.querySelector('.pa-gate-backdrop')).pointerEvents"
            )
            == "none"
        )

        # Verify >=44px button targets and 0px horizontal overflow at 320, 390, 1280.
        for width, height in ((320, 568), (390, 844), (1280, 800)):
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(30)
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            ), f"Horizontal overflow with gate overlay at {width}x{height}"
            boxes = page.evaluate(
                """() => Array.from(document.querySelectorAll('.pa-gate-btn')).map(function (btn) {
                  var r = btn.getBoundingClientRect();
                  return { action: btn.getAttribute('data-pa-gate-action'), w: r.width, h: r.height };
                })"""
            )
            assert len(boxes) == 2
            for box in boxes:
                assert box["h"] >= 44, f"Gate button under 44px height: {box}"
                assert box["w"] >= 44, f"Gate button under 44px width: {box}"

        # Tab hidden hides overlay; visible again while armed restores overlay.
        page.evaluate(
            """() => {
              window.__mockHidden = true;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert overlay.is_hidden() is True
        page.evaluate(
            """() => {
              window.__mockHidden = false;
              document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        assert overlay.is_visible() is True

        # Clicking Enter Terminal hides overlay immediately and plays pa-01-welcome once.
        page.evaluate("() => { window.__allowPlay = true; }")
        page.click('[data-pa-gate-action="enter"]')
        assert overlay.is_hidden() is True
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1 && "
            "window.__pa.getState().speaking === false",
            timeout=5000,
        )
        st_enter = page.evaluate("window.__pa.getState()")
        assert st_enter["currentId"] == "pa-01-welcome"
        assert st_enter["playCount"] == 1
        assert st_enter["armedForGesture"] is False
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]
        assert page_errors == []
        assert console_errors == []
        page.close()

        # Case 2: Enter Silently (Mute PA) hides overlay and mutes with zero audio.
        page2 = browser.new_page(viewport={"width": 1280, "height": 800})
        errors2: list[str] = []
        page2.on("pageerror", lambda err: errors2.append(str(err)))
        page2.add_init_script(block_script)
        page2.goto(f"{server.url}/index.html", wait_until="networkidle")
        page2.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        assert page2.locator("[data-pa-gate-overlay]").is_visible() is True

        page2.evaluate("() => { window.__allowPlay = true; }")
        page2.click('[data-pa-gate-action="mute"]')
        page2.wait_for_timeout(120)
        assert page2.locator("[data-pa-gate-overlay]").is_hidden() is True
        st_mute = page2.evaluate("window.__pa.getState()")
        assert st_mute["enabled"] is False
        assert st_mute["armedForGesture"] is False
        assert st_mute["playCount"] == 0
        assert page2.evaluate("window.__paPlayedIds") == []
        assert errors2 == []
        page2.close()

        # Case 3: Clicking page heading outside card unlocks and hides overlay; destroy() removes node.
        page3 = browser.new_page(viewport={"width": 1280, "height": 800})
        errors3: list[str] = []
        page3.on("pageerror", lambda err: errors3.append(str(err)))
        page3.add_init_script(block_script)
        page3.goto(f"{server.url}/index.html", wait_until="networkidle")
        page3.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        assert page3.locator("[data-pa-gate-overlay]").is_visible() is True

        page3.evaluate("() => { window.__allowPlay = true; }")
        page3.click(".bar h2")
        page3.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert page3.locator("[data-pa-gate-overlay]").is_hidden() is True
        assert page3.evaluate("window.__pa.getState().currentId") == "pa-01-welcome"

        page3.evaluate("() => { window.__pa.destroy(); }")
        assert page3.locator("[data-pa-gate-overlay]").count() == 0
        assert errors3 == []
        page3.close()


def test_file_chime_mid_error_then_suspended_webaudio_and_watchdog_clamp(
    browser, tmp_path: Path
):
    """Hardening regressions: mid-chime error + suspended WebAudio never duplicates played; watchdog clamps."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        transcript_duration_ms=200,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__recordedTimeouts = [];
              var origSetTimeout = window.setTimeout;
              window.setTimeout = function (fn, delay) {
                window.__recordedTimeouts.push(delay);
                return origSetTimeout.apply(window, arguments);
              };

              function SuspendedAudioContext() {
                this.state = 'suspended';
                this.currentTime = 0;
                this.destination = {};
              }
              SuspendedAudioContext.prototype.resume = function () {
                return Promise.reject(
                  new DOMException('AudioContext blocked', 'NotAllowedError')
                );
              };
              SuspendedAudioContext.prototype.close = function () {
                this.state = 'closed';
                return Promise.resolve();
              };
              window.AudioContext = SuspendedAudioContext;
              window.webkitAudioContext = SuspendedAudioContext;

              var chimePlayCount = 0;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                var el = this;
                var src = el.getAttribute('src') || el.src || '';
                if (src.indexOf('chime.wav') !== -1 && chimePlayCount === 0) {
                  chimePlayCount += 1;
                  Object.defineProperty(el, 'duration', {
                    configurable: true,
                    get: function () { return 1e9; }
                  });
                  el.dispatchEvent(new Event('loadedmetadata'));
                  return Promise.resolve().then(function () {
                    origSetTimeout(function () {
                      el.dispatchEvent(new Event('error'));
                    }, 20);
                  });
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function(
            "() => window.__pa.getState().speaking === false && "
            "window.__pa.getState().timerActive === true",
            timeout=5000,
        )

        st = page.evaluate("window.__pa.getState()")
        assert st["armedForGesture"] is False
        assert st["playCount"] == 1
        assert st["currentId"] == "pa-01-welcome"
        assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"]

        timeouts = page.evaluate("window.__recordedTimeouts")
        assert 2147483647 in timeouts, f"Expected clamped watchdog timeout: {timeouts}"
        assert all(
            (not isinstance(t, (int, float))) or t <= 2147483647 for t in timeouts
        ), f"Unclamped timeout found: {timeouts}"
        assert page_errors == []
        page.close()


def test_gate_prompt_mobile_touch_no_ghost_click_through(browser, tmp_path: Path):
    """Mobile touch on .pa-gate-card background, Enter, and Mute absorbs trailing click with zero ghost click-through."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    # Add CSP-safe underlay button CSS into the temporary harness stylesheet.
    with (site / "pa.css").open("a", encoding="utf-8") as css_file:
        css_file.write(
            "\n.test-under-card { position: fixed; inset: 0; z-index: 10; "
            "width: 100vw; height: 100vh; opacity: 0; border: 0; padding: 0; }\n"
        )

    block_script = """
        (function () {
          window.__allowPlay = false;
          var origPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            if (!window.__allowPlay) {
              return Promise.reject(
                new DOMException('Autoplay blocked', 'NotAllowedError')
              );
            }
            return origPlay.apply(this, arguments);
          };
        })();
    """
    install_underlay_js = """() => {
      window.__underCardClicks = 0;
      var btn = document.createElement('button');
      btn.id = 'under-card-target';
      btn.type = 'button';
      btn.className = 'test-under-card';
      btn.textContent = 'Underlying Board Row';
      btn.addEventListener('click', function () {
        window.__underCardClicks += 1;
      });
      document.querySelector('main').appendChild(btn);
    }"""

    def _run_touch_sequence(page, selector: str) -> dict:
        return page.evaluate(
            """(sel) => {
              var target = document.querySelector(sel);
              var rect = target.getBoundingClientRect();
              var x = rect.left + rect.width / 2;
              var y = rect.top + rect.height / 2;
              var touchInit = {
                identifier: 1,
                target: target,
                clientX: x,
                clientY: y,
                pageX: x,
                pageY: y
              };
              var touch = typeof Touch === 'function'
                ? new Touch(touchInit)
                : touchInit;
              var ts = new Event('touchstart', { bubbles: true, cancelable: true });
              Object.defineProperty(ts, 'touches', { value: [touch] });
              Object.defineProperty(ts, 'changedTouches', { value: [touch] });
              target.dispatchEvent(ts);

              var te = new Event('touchend', { bubbles: true, cancelable: true });
              Object.defineProperty(te, 'touches', { value: [] });
              Object.defineProperty(te, 'changedTouches', { value: [touch] });
              target.dispatchEvent(te);

              var overlay = document.querySelector('[data-pa-gate-overlay]');
              var hiddenAfterTouchend = overlay ? overlay.hidden : true;
              var playCountAfterTouchend = window.__pa.getState().playCount;
              var hitAfterTouchend = document.elementFromPoint(x, y);
              var hitIdAfterTouchend = hitAfterTouchend ? hitAfterTouchend.id : '';
              var hitInsideCardAfterTouchend = Boolean(
                hitAfterTouchend &&
                document.querySelector('.pa-gate-card') &&
                document.querySelector('.pa-gate-card').contains(hitAfterTouchend)
              );

              window.__allowPlay = true;
              if (hitAfterTouchend) {
                hitAfterTouchend.dispatchEvent(
                  new MouseEvent('click', {
                    bubbles: true,
                    cancelable: true,
                    button: 0,
                    clientX: x,
                    clientY: y
                  })
                );
              }
              return {
                hiddenAfterTouchend: hiddenAfterTouchend,
                playCountAfterTouchend: playCountAfterTouchend,
                hitIdAfterTouchend: hitIdAfterTouchend,
                hitInsideCardAfterTouchend: hitInsideCardAfterTouchend,
                underCardClicks: window.__underCardClicks
              };
            }""",
            selector,
        )

    with StrictCspServer(site) as server:
        # 1. Tap on .pa-gate-card background (.pa-gate-heading): zero ghost click-through, single unlock.
        ctx1 = browser.new_context(
            viewport={"width": 390, "height": 844}, has_touch=True
        )
        ctx1.add_init_script(block_script)
        p1 = ctx1.new_page()
        errors1: list[str] = []
        p1.on("pageerror", lambda err: errors1.append(str(err)))
        p1.goto(f"{server.url}/index.html", wait_until="networkidle")
        p1.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        p1.evaluate(install_underlay_js)

        res_card = _run_touch_sequence(p1, ".pa-gate-heading")
        assert res_card["hiddenAfterTouchend"] is False
        assert res_card["playCountAfterTouchend"] == 0
        assert res_card["hitInsideCardAfterTouchend"] is True
        assert res_card["hitIdAfterTouchend"] != "under-card-target"
        assert res_card["underCardClicks"] == 0

        p1.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert p1.locator("[data-pa-gate-overlay]").is_hidden() is True
        st1 = p1.evaluate("window.__pa.getState()")
        assert st1["playCount"] == 1
        assert st1["currentId"] == "pa-01-welcome"
        assert p1.evaluate("window.__underCardClicks") == 0
        assert errors1 == []
        ctx1.close()

        # 2. Tap on gateEnterBtn: zero ghost click-through, single unlock.
        ctx2 = browser.new_context(
            viewport={"width": 390, "height": 844}, has_touch=True
        )
        ctx2.add_init_script(block_script)
        p2 = ctx2.new_page()
        errors2: list[str] = []
        p2.on("pageerror", lambda err: errors2.append(str(err)))
        p2.goto(f"{server.url}/index.html", wait_until="networkidle")
        p2.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        p2.evaluate(install_underlay_js)

        res_enter = _run_touch_sequence(p2, '[data-pa-gate-action="enter"]')
        assert res_enter["hiddenAfterTouchend"] is False
        assert res_enter["playCountAfterTouchend"] == 0
        assert res_enter["hitInsideCardAfterTouchend"] is True
        assert res_enter["underCardClicks"] == 0

        p2.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert p2.locator("[data-pa-gate-overlay]").is_hidden() is True
        assert p2.evaluate("window.__pa.getState().playCount") == 1
        assert p2.evaluate("window.__pa.getState().currentId") == "pa-01-welcome"
        assert p2.evaluate("window.__underCardClicks") == 0
        assert errors2 == []
        ctx2.close()

        # 3. Tap on gateMuteBtn: zero ghost click-through, muted with zero playback.
        ctx3 = browser.new_context(
            viewport={"width": 390, "height": 844}, has_touch=True
        )
        ctx3.add_init_script(block_script)
        p3 = ctx3.new_page()
        errors3: list[str] = []
        p3.on("pageerror", lambda err: errors3.append(str(err)))
        p3.goto(f"{server.url}/index.html", wait_until="networkidle")
        p3.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        p3.evaluate(install_underlay_js)

        res_mute = _run_touch_sequence(p3, '[data-pa-gate-action="mute"]')
        assert res_mute["hiddenAfterTouchend"] is False
        assert res_mute["playCountAfterTouchend"] == 0
        assert res_mute["hitInsideCardAfterTouchend"] is True
        assert res_mute["underCardClicks"] == 0

        p3.wait_for_timeout(120)
        assert p3.locator("[data-pa-gate-overlay]").is_hidden() is True
        st3 = p3.evaluate("window.__pa.getState()")
        assert st3["enabled"] is False
        assert st3["armedForGesture"] is False
        assert st3["playCount"] == 0
        assert p3.evaluate("window.__underCardClicks") == 0
        assert errors3 == []
        ctx3.close()


def test_gate_prompt_keyboard_activation_relocates_focus(browser, tmp_path: Path):
    """Keyboard Enter and Space on gateEnterBtn and gateMuteBtn trigger once and hand focus to toggleBtn."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    block_script = """
        (function () {
          window.__allowPlay = false;
          var origPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            if (!window.__allowPlay) {
              return Promise.reject(
                new DOMException('Autoplay blocked', 'NotAllowedError')
              );
            }
            return origPlay.apply(this, arguments);
          };
        })();
    """
    with StrictCspServer(site) as server:
        for action, key, expect_enabled, expect_plays in (
            ("enter", "Enter", True, 1),
            ("enter", "Space", True, 1),
            ("mute", "Enter", False, 0),
            ("mute", "Space", False, 0),
        ):
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            errors: list[str] = []
            page.on("pageerror", lambda err, bucket=errors: bucket.append(str(err)))
            page.add_init_script(block_script)
            page.goto(f"{server.url}/index.html", wait_until="networkidle")
            page.wait_for_function(
                "() => window.__pa.getState().armedForGesture === true"
            )

            btn_sel = f'[data-pa-gate-action="{action}"]'
            page.focus(btn_sel)
            assert (
                page.evaluate(
                    "(s) => document.activeElement === document.querySelector(s)",
                    btn_sel,
                )
                is True
            )

            page.evaluate("() => { window.__allowPlay = true; }")
            page.keyboard.press(key)
            if expect_plays == 1:
                page.wait_for_function(
                    "() => window.__pa.getState().playCount === 1", timeout=4000
                )
            else:
                page.wait_for_timeout(120)

            assert page.locator("[data-pa-gate-overlay]").is_hidden() is True
            st = page.evaluate("window.__pa.getState()")
            assert st["enabled"] is expect_enabled
            assert st["playCount"] == expect_plays
            active_info = page.evaluate(
                """() => ({
                  tag: document.activeElement ? document.activeElement.tagName : null,
                  action: document.activeElement
                    ? document.activeElement.getAttribute('data-pa-action')
                    : null
                })"""
            )
            assert active_info["tag"] != "BODY", (
                f"Focus dropped to BODY after {key} on {action}: {active_info}"
            )
            assert active_info["action"] == "toggle", (
                f"Expected focus on toggleBtn after {key} on {action}: {active_info}"
            )
            assert errors == []
            page.close()


def test_gate_prompt_enter_when_audio_unavailable_and_double_mount(
    browser, tmp_path: Path
):
    """Clicking gateEnterBtn with NotSupportedError hides overlay cleanly; double mount keeps 1 overlay."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=False,
        write_voice_wavs=set(),
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    with StrictCspServer(site) as server:
        # Part 1: Autoplay blocked on load, then audio genuinely unavailable on gateEnterBtn click.
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__failMode = 'blocked';
              window.AudioContext = undefined;
              window.webkitAudioContext = undefined;
              HTMLMediaElement.prototype.play = function () {
                if (window.__failMode === 'blocked') {
                  return Promise.reject(
                    new DOMException('Autoplay blocked', 'NotAllowedError')
                  );
                }
                return Promise.reject(
                  new DOMException('Media not supported', 'NotSupportedError')
                );
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        assert page.locator("[data-pa-gate-overlay]").is_visible() is True

        page.evaluate("() => { window.__failMode = 'unsupported'; }")
        page.click('[data-pa-gate-action="enter"]')
        assert page.locator("[data-pa-gate-overlay]").is_hidden() is True

        page.wait_for_function(
            "() => window.__pa.getState().phase === 'transcript'", timeout=4000
        )
        st = page.evaluate("window.__pa.getState()")
        assert st["armedForGesture"] is False
        assert st["audioMode"] == "unavailable"
        assert st["currentId"] == "pa-01-welcome"
        assert st["playCount"] == 1
        assert (
            "Welcome Announcement" in page.locator("[data-pa-transcript]").inner_text()
        )
        assert errors == []

        # Part 2: Double mount() on same container with gatePrompt=true leaves exactly 1 overlay in body.
        overlay_count = page.evaluate(
            """() => {
              var container = document.getElementById('pa-mount');
              window.__pa2 = window.IDGAFPA.mount(container, {
                catalog: window.IDGAFAnnouncements,
                autoStart: false,
                gatePrompt: true,
                transcriptDurationMs: 250
              });
              window.__pa3 = window.IDGAFPA.mount(container, {
                catalog: window.IDGAFAnnouncements,
                autoStart: false,
                gatePrompt: true,
                transcriptDurationMs: 250
              });
              return document.body.querySelectorAll('[data-pa-gate-overlay]').length;
            }"""
        )
        assert overlay_count == 1
        page.evaluate("() => { window.__pa3.destroy(); }")
        assert page.locator("[data-pa-gate-overlay]").count() == 0
        assert errors == []
        page.close()


def test_gate_prompt_click_preserves_blocked_retry_path(browser, tmp_path: Path):
    """Clicking gateEnterBtn or .pa-gate-card while still blocked rolls back, preserves opening item, and retries cleanly."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    cases = [
        (
            "enter-btn-no-audiocontext",
            '[data-pa-gate-action="enter"]',
            """
            (function () {
              window.__allowPlay = false;
              window.AudioContext = undefined;
              window.webkitAudioContext = undefined;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay still blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """,
        ),
        (
            "gate-card-suspended-audiocontext",
            ".pa-gate-heading",
            """
            (function () {
              window.__allowPlay = false;
              function SuspendedAudioContext() {
                this.state = 'suspended';
                this.currentTime = 0;
                this.destination = {};
              }
              SuspendedAudioContext.prototype.resume = function () {
                return Promise.reject(
                  new DOMException('AudioContext blocked', 'NotAllowedError')
                );
              };
              SuspendedAudioContext.prototype.close = function () {
                this.state = 'closed';
                return Promise.resolve();
              };
              window.AudioContext = SuspendedAudioContext;
              window.webkitAudioContext = SuspendedAudioContext;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                if (!window.__allowPlay) {
                  return Promise.reject(
                    new DOMException('Autoplay still blocked', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
            })();
            """,
        ),
    ]
    with StrictCspServer(site) as server:
        for label, click_selector, init_script in cases:
            page = browser.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda err, bucket=errors: bucket.append(str(err)))
            page.add_init_script(init_script)
            page.goto(f"{server.url}/index.html", wait_until="networkidle")
            page.wait_for_function(
                "() => window.__pa.getState().armedForGesture === true",
                timeout=4000,
            )
            assert page.locator("[data-pa-gate-overlay]").is_visible() is True

            # Click while browser still rejects playback with NotAllowedError.
            page.click(click_selector)
            page.wait_for_function(
                "() => window.__pa.getState().armedForGesture === true && "
                "window.__pa.getState().speaking === false",
                timeout=4000,
            )
            page.wait_for_timeout(120)

            blocked_state = page.evaluate("window.__pa.getState()")
            assert blocked_state["playCount"] == 0, f"{label}: {blocked_state}"
            assert blocked_state["currentId"] is None, f"{label}: {blocked_state}"
            assert blocked_state["armedForGesture"] is True, f"{label}: {blocked_state}"
            assert blocked_state["enabled"] is True, f"{label}: {blocked_state}"
            assert blocked_state["speaking"] is False, f"{label}: {blocked_state}"
            assert page.evaluate("window.__paPlayedIds") == [], f"{label}"
            assert page.locator("[data-pa-gate-overlay]").is_visible() is True, (
                f"{label}: overlay must stay visible for retry"
            )

            # Once playback is allowed, clicking again plays pa-01-welcome once and hides overlay.
            page.evaluate("() => { window.__allowPlay = true; }")
            page.click(click_selector)
            page.wait_for_function(
                "() => window.__pa.getState().playCount === 1 && "
                "window.__paPlayedIds.length === 1",
                timeout=4000,
            )
            unblocked_state = page.evaluate("window.__pa.getState()")
            assert unblocked_state["playCount"] == 1, f"{label}: {unblocked_state}"
            assert unblocked_state["currentId"] == "pa-01-welcome", (
                f"{label}: openingPendingId was not preserved: {unblocked_state}"
            )
            assert unblocked_state["armedForGesture"] is False, (
                f"{label}: {unblocked_state}"
            )
            assert page.evaluate("window.__paPlayedIds") == ["pa-01-welcome"], (
                f"{label}"
            )
            assert page.locator("[data-pa-gate-overlay]").is_hidden() is True, (
                f"{label}: overlay must hide after playback starts"
            )
            assert errors == [], f"{label}: {errors}"
            page.close()


def test_oversized_chime_duration_and_multi_source_chime_guard(browser, tmp_path: Path):
    """Oversized chime.durationMs (1e12 / Infinity) and transcriptDurationMs clamp to MAX_TIMEOUT_MS; multi-source chime after playedConfirmed never rolls back."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=False,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=200,
    )
    with StrictCspServer(site) as server:
        page = browser.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.add_init_script(
            """
            (function () {
              window.__recordedDelays = [];
              var origSetTimeout = window.setTimeout;
              window.setTimeout = function (fn, delay) {
                window.__recordedDelays.push(delay);
                return origSetTimeout.apply(window, arguments);
              };
            })();
            """
        )
        page.goto(f"{server.url}/index.html", wait_until="networkidle")

        # 1. chime.durationMs = 1e12 clamps chimeWatchdogMs cleanly to MAX_TIMEOUT_MS (2147483647).
        res_huge = page.evaluate(
            """() => {
              window.__recordedDelays = [];
              var hugeCatalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: {
                  id: 'pa-chime',
                  durationMs: 1e12,
                  postPauseMs: 50,
                  available: true,
                  sources: [{ type: 'audio/wav', src: 'audio/chime.wav' }]
                },
                items: window.IDGAFAnnouncements.items
              };
              var inst = window.IDGAFPA.mount(document.getElementById('pa-mount'), {
                catalog: hugeCatalog,
                autoStart: false,
                transcriptDurationMs: 1e12
              });
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                return new Promise(function () {});
              };
              inst.playNow({ announcementId: 'pa-01-welcome' });
              var delays = window.__recordedDelays.slice();
              inst.destroy();
              HTMLMediaElement.prototype.play = origPlay;
              return delays;
            }"""
        )
        assert 2147483647 in res_huge, f"Expected 2147483647 clamp for 1e12: {res_huge}"
        assert all(
            isinstance(d, (int, float)) and math.isfinite(d) and 0 <= d <= 2147483647
            for d in res_huge
        ), f"Out-of-bounds timeout for 1e12: {res_huge}"

        # 2. chime.durationMs = Infinity falls back cleanly to finite watchdog (5000ms), never Infinity/NaN.
        res_inf = page.evaluate(
            """() => {
              window.__recordedDelays = [];
              var infCatalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: {
                  id: 'pa-chime',
                  durationMs: Infinity,
                  postPauseMs: NaN,
                  available: true,
                  sources: [{ type: 'audio/wav', src: 'audio/chime.wav' }]
                },
                items: window.IDGAFAnnouncements.items
              };
              var inst = window.IDGAFPA.mount(document.getElementById('pa-mount'), {
                catalog: infCatalog,
                autoStart: false,
                transcriptDurationMs: Infinity
              });
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                return new Promise(function () {});
              };
              inst.playNow({ announcementId: 'pa-01-welcome' });
              var delays = window.__recordedDelays.slice();
              inst.destroy();
              HTMLMediaElement.prototype.play = origPlay;
              return delays;
            }"""
        )
        assert 5000 in res_inf, (
            f"Expected finite 5000ms fallback for Infinity: {res_inf}"
        )
        assert all(
            isinstance(d, (int, float)) and math.isfinite(d) and 0 <= d <= 2147483647
            for d in res_inf
        ), f"Out-of-bounds timeout for Infinity: {res_inf}"

        # 3. Multi-source chime: source 0 confirms playback then errors, source 1 throws NotAllowedError.
        # Must NOT roll back or duplicate onAnnouncementPlayed.
        page.evaluate(
            """() => {
              window.__multiPlayed = [];
              var multiCatalog = {
                playback: window.IDGAFAnnouncements.playback,
                chime: {
                  id: 'pa-chime',
                  durationMs: 140,
                  postPauseMs: 50,
                  available: true,
                  sources: [
                    { type: 'audio/wav', src: 'audio/chime-a.wav' },
                    { type: 'audio/wav', src: 'audio/chime-b.wav' }
                  ]
                },
                items: window.IDGAFAnnouncements.items
              };
              window.AudioContext = undefined;
              window.webkitAudioContext = undefined;
              var origPlay = HTMLMediaElement.prototype.play;
              HTMLMediaElement.prototype.play = function () {
                var el = this;
                var src = el.getAttribute('src') || el.src || '';
                if (src.indexOf('chime-a.wav') !== -1) {
                  el.dispatchEvent(new Event('playing'));
                  return Promise.resolve().then(function () {
                    setTimeout(function () {
                      el.dispatchEvent(new Event('error'));
                    }, 15);
                  });
                }
                if (src.indexOf('chime-b.wav') !== -1) {
                  return Promise.reject(
                    new DOMException('Autoplay blocked on secondary source', 'NotAllowedError')
                  );
                }
                return origPlay.apply(this, arguments);
              };
              window.__multiPa = window.IDGAFPA.mount(
                document.getElementById('pa-mount'),
                {
                  catalog: multiCatalog,
                  autoStart: true,
                  openingAnnouncementId: 'pa-01-welcome',
                  gatePrompt: true,
                  transcriptDurationMs: 120,
                  onAnnouncementPlayed: function (item) {
                    window.__multiPlayed.push(item ? item.id : null);
                  }
                }
              );
            }"""
        )
        page.wait_for_function(
            "() => window.__multiPa.getState().speaking === false && "
            "window.__multiPa.getState().timerActive === true",
            timeout=5000,
        )
        st_multi = page.evaluate("window.__multiPa.getState()")
        assert st_multi["armedForGesture"] is False
        assert st_multi["playCount"] == 1
        assert st_multi["currentId"] == "pa-01-welcome"
        assert page.evaluate("window.__multiPlayed") == ["pa-01-welcome"]
        assert page.locator("[data-pa-gate-overlay]").is_hidden() is True
        page.evaluate("() => { window.__multiPa.destroy(); }")
        assert errors == []
        page.close()


def test_gate_prompt_consumes_outside_activation_and_preserves_sound_mute(
    browser, tmp_path: Path
):
    """R2-1: Click, touch-tap, or Enter outside gate card unlocks PA without activating underlying controls; #sound still mutes."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    block_script = """
        (function () {
          window.__allowPlay = false;
          var origPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            if (!window.__allowPlay) {
              return Promise.reject(
                new DOMException('Autoplay blocked', 'NotAllowedError')
              );
            }
            return origPlay.apply(this, arguments);
          };
        })();
    """
    install_target_js = """(mountSelector) => {
      window.__outsideActionClicks = 0;
      var btn = document.createElement('button');
      btn.id = 'outside-action-btn';
      btn.type = 'button';
      btn.textContent = 'Outside Action';
      btn.addEventListener('click', function () {
        window.__outsideActionClicks += 1;
      });
      var host = document.querySelector(mountSelector || '.bar');
      if (mountSelector === 'main') {
        var footer = document.createElement('footer');
        footer.appendChild(btn);
        host.appendChild(footer);
      } else {
        host.appendChild(btn);
      }
    }"""

    with StrictCspServer(site) as server:
        # 1. Mouse click on an underlying action button dismisses gate and starts PA without firing button click.
        p_click = browser.new_page(viewport={"width": 1280, "height": 800})
        errors_click: list[str] = []
        p_click.on("pageerror", lambda err: errors_click.append(str(err)))
        p_click.add_init_script(block_script)
        p_click.goto(f"{server.url}/index.html", wait_until="networkidle")
        p_click.wait_for_function(
            "() => window.__pa.getState().armedForGesture === true"
        )
        assert p_click.locator("[data-pa-gate-overlay]").is_visible() is True
        p_click.evaluate(install_target_js, ".bar")
        p_click.evaluate("() => { window.__allowPlay = true; }")

        p_click.click("#outside-action-btn")
        p_click.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert p_click.locator("[data-pa-gate-overlay]").is_hidden() is True
        st_click = p_click.evaluate("window.__pa.getState()")
        assert st_click["currentId"] == "pa-01-welcome"
        assert st_click["armedForGesture"] is False
        assert p_click.evaluate("window.__outsideActionClicks") == 0
        assert errors_click == []
        p_click.close()

        # 2. Touch tap (touchstart + touchend) outside gate card suppresses synthetic click and starts PA.
        ctx_touch = browser.new_context(
            viewport={"width": 390, "height": 844}, has_touch=True
        )
        ctx_touch.add_init_script(block_script)
        p_touch = ctx_touch.new_page()
        errors_touch: list[str] = []
        p_touch.on("pageerror", lambda err: errors_touch.append(str(err)))
        p_touch.goto(f"{server.url}/index.html", wait_until="networkidle")
        p_touch.wait_for_function(
            "() => window.__pa.getState().armedForGesture === true"
        )
        assert p_touch.locator("[data-pa-gate-overlay]").is_visible() is True
        p_touch.evaluate(install_target_js, "main")
        p_touch.evaluate("() => { window.__allowPlay = true; }")

        p_touch.locator("#outside-action-btn").tap()
        p_touch.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        p_touch.wait_for_timeout(120)
        assert p_touch.locator("[data-pa-gate-overlay]").is_hidden() is True
        st_touch = p_touch.evaluate("window.__pa.getState()")
        assert st_touch["currentId"] == "pa-01-welcome"
        assert st_touch["armedForGesture"] is False
        assert p_touch.evaluate("window.__outsideActionClicks") == 0
        assert errors_touch == []
        ctx_touch.close()

        # 3. Direct touchstart + touchend dispatch verifies defaultPrevented is true on touchend.
        ctx_ev = browser.new_context(
            viewport={"width": 390, "height": 844}, has_touch=True
        )
        ctx_ev.add_init_script(block_script)
        p_ev = ctx_ev.new_page()
        errors_ev: list[str] = []
        p_ev.on("pageerror", lambda err: errors_ev.append(str(err)))
        p_ev.goto(f"{server.url}/index.html", wait_until="networkidle")
        p_ev.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        p_ev.evaluate(install_target_js, "main")
        p_ev.evaluate("() => { window.__allowPlay = true; }")
        touchend_prevented = p_ev.evaluate(
            """() => {
              var target = document.getElementById('outside-action-btn');
              var rect = target.getBoundingClientRect();
              var x = rect.left + rect.width / 2;
              var y = rect.top + rect.height / 2;
              var touchInit = {
                identifier: 2,
                target: target,
                clientX: x,
                clientY: y,
                pageX: x,
                pageY: y
              };
              var touch = typeof Touch === 'function' ? new Touch(touchInit) : touchInit;
              var ts = new Event('touchstart', { bubbles: true, cancelable: true });
              Object.defineProperty(ts, 'touches', { value: [touch] });
              Object.defineProperty(ts, 'changedTouches', { value: [touch] });
              target.dispatchEvent(ts);

              var te = new Event('touchend', { bubbles: true, cancelable: true });
              Object.defineProperty(te, 'touches', { value: [] });
              Object.defineProperty(te, 'changedTouches', { value: [touch] });
              target.dispatchEvent(te);
              return te.defaultPrevented;
            }"""
        )
        assert touchend_prevented is True
        p_ev.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )
        assert p_ev.locator("[data-pa-gate-overlay]").is_hidden() is True
        assert p_ev.evaluate("window.__outsideActionClicks") == 0
        assert errors_ev == []
        ctx_ev.close()

        # 4. #sound remains directly clickable on first click without interception.
        p_sound = browser.new_page(viewport={"width": 1280, "height": 800})
        errors_sound: list[str] = []
        p_sound.on("pageerror", lambda err: errors_sound.append(str(err)))
        p_sound.add_init_script(block_script)
        p_sound.goto(f"{server.url}/index.html", wait_until="networkidle")
        p_sound.wait_for_function(
            "() => window.__pa.getState().armedForGesture === true"
        )
        assert p_sound.get_attribute("#sound", "aria-pressed") == "false"
        p_sound.click("#sound")
        p_sound.wait_for_timeout(120)
        assert p_sound.get_attribute("#sound", "aria-pressed") == "true"
        assert p_sound.evaluate("window.__pa.getState().playCount") == 0
        assert errors_sound == []
        p_sound.close()


def test_gate_prompt_restores_focus_to_enter_btn_on_blocked_rearm(
    browser, tmp_path: Path
):
    """R2-2: Pressing Enter on gateEnterBtn while still blocked restores focus to gateEnterBtn for keyboard retry."""
    site = build_harness_site(
        tmp_path,
        ready_ids={"pa-01-welcome"},
        write_chime_wav=True,
        write_voice_wavs={"pa-01-welcome"},
        auto_start=True,
        opening_id="pa-01-welcome",
        gate_prompt=True,
        transcript_duration_ms=250,
    )
    block_script = """
        (function () {
          window.__allowPlay = false;
          window.AudioContext = undefined;
          window.webkitAudioContext = undefined;
          var origPlay = HTMLMediaElement.prototype.play;
          HTMLMediaElement.prototype.play = function () {
            if (!window.__allowPlay) {
              return Promise.reject(
                new DOMException('Autoplay still blocked', 'NotAllowedError')
              );
            }
            return origPlay.apply(this, arguments);
          };
        })();
    """
    with StrictCspServer(site) as server:
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        errors: list[str] = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.add_init_script(block_script)
        page.goto(f"{server.url}/index.html", wait_until="networkidle")
        page.wait_for_function("() => window.__pa.getState().armedForGesture === true")
        assert page.locator("[data-pa-gate-overlay]").is_visible() is True

        # Focus gateEnterBtn and press Enter while NotAllowedError still blocks playback.
        page.focus('[data-pa-gate-action="enter"]')
        page.keyboard.press("Enter")
        page.wait_for_function(
            "() => window.__pa.getState().armedForGesture === true && "
            "window.__pa.getState().speaking === false",
            timeout=4000,
        )
        page.wait_for_timeout(80)

        assert page.locator("[data-pa-gate-overlay]").is_visible() is True
        active_after_block = page.evaluate(
            """() => ({
              gateAction: document.activeElement
                ? document.activeElement.getAttribute('data-pa-gate-action')
                : null,
              paAction: document.activeElement
                ? document.activeElement.getAttribute('data-pa-action')
                : null
            })"""
        )
        assert active_after_block["gateAction"] == "enter", (
            f"Expected focus restored to gateEnterBtn, got {active_after_block}"
        )
        assert active_after_block["paAction"] is None

        # Allow playback and press Enter again: retries Sound On (does not mute toggleBtn).
        page.evaluate("() => { window.__allowPlay = true; }")
        page.keyboard.press("Enter")
        page.wait_for_function(
            "() => window.__pa.getState().playCount === 1", timeout=4000
        )

        st_ok = page.evaluate("window.__pa.getState()")
        assert st_ok["enabled"] is True
        assert st_ok["playCount"] == 1
        assert st_ok["currentId"] == "pa-01-welcome"
        assert st_ok["armedForGesture"] is False
        assert page.locator("[data-pa-gate-overlay]").is_hidden() is True
        assert (
            page.evaluate(
                "() => document.activeElement && document.activeElement.getAttribute('data-pa-action')"
            )
            == "toggle"
        )
        assert errors == []
        page.close()


def test_static_hygiene_zero_em_dashes_no_innerhtml_no_inline_styles():
    pa_js = (PUBLIC_DIR / "pa.js").read_text(encoding="utf-8")
    pa_css = (PUBLIC_DIR / "pa.css").read_text(encoding="utf-8")
    test_py = Path(__file__).read_text(encoding="utf-8")

    for label, text in (
        ("public/pa.js", pa_js),
        ("public/pa.css", pa_css),
        ("tests/test_pa_player.py", test_py),
    ):
        assert "\u2014" not in text, f"Em dash found in {label}"
        assert "\u2013" not in text, f"En dash found in {label}"

    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        ".style.",
        "setAttribute('style'",
        'setAttribute("style"',
    ):
        assert forbidden not in pa_js, f"Forbidden DOM pattern {forbidden} in pa.js"
