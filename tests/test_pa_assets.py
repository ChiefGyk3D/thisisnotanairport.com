"""Verification suite for offline PA announcement catalog, generator, and assets."""

from __future__ import annotations

import http.server
import importlib
import json
import math
import os
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import threading
import wave
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

pa_gen = importlib.import_module("scripts.generate_pa_audio")

CATALOG_PATH = REPO_ROOT / "data" / "announcements.json"
PUBLIC_DIR = REPO_ROOT / "public"
PUBLIC_JS_PATH = PUBLIC_DIR / "announcements.js"
FLIGHTS_JS_PATH = PUBLIC_DIR / "flights.js"
DOCS_PATH = REPO_ROOT / "docs" / "pa-audio.md"
SCRIPT_PATH = REPO_ROOT / "scripts" / "generate_pa_audio.py"

EXPECTED_IDS = (
    "pa-01-welcome",
    "pa-02-final-boarding",
    "pa-03-emotional-baggage",
    "pa-04-lost-and-found",
    "pa-05-security-screening",
    "pa-06-unexpected-delays",
    "pa-07-linux-passengers",
    "pa-08-artificial-intelligence",
    "pa-09-frequent-fucker-rewards",
    "pa-10-connecting-flights",
    "pa-11-medical-assistance",
    "pa-12-airport-security",
    "pa-13-customer-service",
    "pa-14-flight-cancellation",
    "pa-15-adhd-airlines",
    "pa-16-oy-vey-airways",
    "pa-17-priority-boarding",
    "pa-18-weather-advisory",
    "pa-19-cybersecurity-advisory",
    "pa-20-final-announcement",
    "pa-21-missing-father",
    "pa-22-def-con-special",
    "pa-23-microsoft-advisory",
    "pa-24-the-homelab",
    "pa-25-management",
    "pa-26-linkedin-premium",
    "pa-27-main-character-syndrome",
    "pa-28-the-algorithm",
    "pa-29-complimentary-beverages",
    "pa-30-flat-earth-airways",
    "pa-31-password-reset",
    "pa-32-the-influencer",
    "pa-33-spiritually-bankrupt-airlines",
    "pa-34-unattended-children",
    "pa-35-technical-difficulties",
    "pa-36-emergency-exits",
    "pa-37-cybersecurity-bootcamp",
    "pa-38-boarding-group-karen",
    "pa-39-the-podcast",
    "pa-40-cloud-migration",
    "pa-41-emotional-support-animals",
    "pa-42-meaning-of-life",
    "pa-43-comment-section-expert",
    "pa-44-open-source",
    "pa-45-wifi-password",
    "pa-46-gym-bro",
    "pa-47-cryptocurrency-exchange",
    "pa-48-corporate-restructuring",
    "pa-49-yubikey",
    "pa-50-formal-apology",
)


def _extract_flight_codes_from_flights_js() -> set[str]:
    schedule_path = REPO_ROOT / "data" / "schedule.json"
    if schedule_path.is_file():
        data = json.loads(schedule_path.read_text(encoding="utf-8"))
        return {
            str(entry["flight"])
            for entry in data.get("departures", [])
            if isinstance(entry, dict) and "flight" in entry
        }
    text = FLIGHTS_JS_PATH.read_text(encoding="utf-8")
    return set(re.findall(r"\['([^']+)','[^']+','[^']+','[^']+'\]", text))


def _assert_valid_four_note_chime_wav(wav_path: Path, max_bytes: int) -> None:
    assert wav_path.is_file(), f"Missing WAV file: {wav_path}"
    size = wav_path.stat().st_size
    assert 44 < size <= max_bytes, f"Unexpected WAV size {size} (limit {max_bytes})"
    with wave.open(os.fspath(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        rate = wf.getframerate()
        assert rate == 16000
        frames = wf.getnframes()
        duration = frames / float(rate)
        assert 0.9 <= duration <= 1.8, f"Unexpected chime duration: {duration}s"
        pcm = wf.readframes(frames)
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    peak = max(abs(s) for s in samples)
    assert peak > 5000, f"Chime audio appears silent or near-silent (peak={peak})"
    tail_samples = samples[-int(rate * 0.2) :]
    assert max(abs(s) for s in tail_samples) == 0, "Expected silent pause after chime"


def test_catalog_official_50_clips_pools_weights_and_flights() -> None:
    catalog = pa_gen.load_announcements_catalog(CATALOG_PATH)
    assert catalog.schema_version == 1
    assert len(catalog.announcements) == 50
    assert tuple(item.id for item in catalog.announcements) == EXPECTED_IDS
    assert [item.number for item in catalog.announcements] == list(range(1, 51))

    assert catalog.playback.interval_min_s == 45
    assert catalog.playback.interval_max_s == 90
    assert catalog.playback.no_repeat_until_exhausted is True
    assert math.isclose(catalog.playback.rare_pool_chance, 0.05)
    assert catalog.playback.chime_pause_ms == 250

    assert len(catalog.chime.frequencies_hz) == 4
    assert catalog.chime.post_pause_ms == 250

    standard = [item for item in catalog.announcements if item.pool == "standard"]
    rare = [item for item in catalog.announcements if item.pool == "rare"]
    assert len(standard) == 44
    assert len(rare) == 6
    assert all(item.weight == 1 for item in standard)

    rare_weights = {item.id: item.weight for item in rare}
    assert rare_weights == {
        "pa-21-missing-father": 4,
        "pa-22-def-con-special": 4,
        "pa-23-microsoft-advisory": 4,
        "pa-24-the-homelab": 4,
        "pa-25-management": 1,
        "pa-50-formal-apology": 1,
    }
    ultra_rare_prob = catalog.playback.rare_pool_chance * (
        1 / sum(rare_weights.values())
    )
    assert math.isclose(ultra_rare_prob, 0.05 / 18.0)

    by_id = {item.id: item for item in catalog.announcements}
    assert by_id["pa-02-final-boarding"].flight_code == "STFU 69"
    assert by_id["pa-02-final-boarding"].schedule_id == "stfu-69-fuck-off"
    assert "Sierra Tango Foxtrot Uniform sixty-nine" in (
        by_id["pa-02-final-boarding"].transcript
    )
    assert "seventeen fucking paragraphs ago" in (
        by_id["pa-02-final-boarding"].transcript
    )
    assert by_id["pa-04-lost-and-found"].gate == "B12"
    assert "Gate B twelve" in by_id["pa-04-lost-and-found"].transcript
    assert by_id["pa-15-adhd-airlines"].schedule_id == "adhd-001-the-kitchen"
    assert by_id["pa-16-oy-vey-airways"].schedule_id == "oy-018-promised-lan"
    assert by_id["pa-21-missing-father"].schedule_id == "dad-001-the-milk-aisle"
    assert "Those allegations are entirely accurate." in (
        by_id["pa-25-management"].transcript
    )
    assert "canceled" in by_id["pa-30-flat-earth-airways"].transcript
    assert by_id["pa-35-technical-difficulties"].schedule_id == "dns-053-localhost"
    assert "resume." in by_id["pa-43-comment-section-expert"].transcript
    assert "rez-oo-may." in by_id["pa-43-comment-section-expert"].tts_text
    assert by_id["pa-48-corporate-restructuring"].schedule_id == (
        "ceo-001-record-profits"
    )
    assert "construction of a second terminal." in (
        by_id["pa-50-formal-apology"].transcript
    )
    assert by_id["pa-50-formal-apology"].achievement_id == "fiscal_irresponsibility"
    assert by_id["pa-25-management"].achievement_id is None

    known_flights = _extract_flight_codes_from_flights_js()
    assert known_flights, "Failed to collect flights from public/flights.js"
    for item in catalog.announcements:
        if item.flight_code is not None:
            assert item.flight_code in known_flights, (
                f"Announcement {item.id} references unknown flight {item.flight_code!r}"
            )


def test_pa_speaker_filter_chain() -> None:
    catalog = pa_gen.load_announcements_catalog(CATALOG_PATH)
    chain = pa_gen.build_audio_filter_chain(
        catalog.defaults, normalize=True, pa_effect=True
    )
    assert chain is not None
    assert "highpass=f=300" in chain
    assert "lowpass=f=3400" in chain
    assert "aecho=" in chain
    assert "loudnorm=I=-16.0:TP=-1.5:LRA=11.0" in chain

    no_pa = pa_gen.build_audio_filter_chain(
        catalog.defaults, normalize=True, pa_effect=False
    )
    assert no_pa == "loudnorm=I=-16.0:TP=-1.5:LRA=11.0"


def test_zero_em_dashes_and_pure_ascii_across_pa_deliverables() -> None:
    files = (
        CATALOG_PATH,
        PUBLIC_JS_PATH,
        DOCS_PATH,
        SCRIPT_PATH,
        Path(__file__).resolve(),
    )
    for file_path in files:
        text = file_path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Em dash found in {file_path}"
    for ascii_path in (CATALOG_PATH, PUBLIC_JS_PATH, DOCS_PATH):
        ascii_path.read_text(encoding="utf-8").encode("ascii")


def test_public_announcements_js_matches_catalog_without_drift() -> None:
    catalog = pa_gen.load_announcements_catalog(CATALOG_PATH)
    expected = pa_gen.render_announcements_js(catalog, PUBLIC_DIR)
    actual = PUBLIC_JS_PATH.read_text(encoding="utf-8")
    assert actual == expected, (
        "public/announcements.js drifted from data/announcements.json; "
        "run scripts/generate_pa_audio.py --sync-catalog"
    )


def test_public_announcements_js_runtime_api_and_scheduler_in_node() -> None:
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not installed")

    probe = (
        "const fs = require('fs');\n"
        "const vm = require('vm');\n"
        "const ctx = { window: {} };\n"
        "ctx.globalThis = ctx;\n"
        "vm.runInNewContext("
        f"fs.readFileSync({json.dumps(str(PUBLIC_JS_PATH))}, 'utf8'), ctx);\n"
        "const api = ctx.window.IDGAFAnnouncements;\n"
        "if (!api || !Object.isFrozen(api)) throw new Error('API not frozen');\n"
        "if (!api.chime.available || api.chime.noteCount !== 4) "
        "throw new Error('4-note chime metadata mismatch');\n"
        "if (api.items.length !== 50) throw new Error('Expected 50 clips');\n"
        "if (api.byPool('standard').length !== 44) throw new Error('Std != 44');\n"
        "if (api.byPool('rare').length !== 6) throw new Error('Rare != 6');\n"
        "if (api.playback.intervalSeconds.min !== 45 || "
        "api.playback.intervalSeconds.max !== 90) throw new Error('Interval bad');\n"
        "if (api.playback.rarePoolChance !== 0.05) throw new Error('Rare % bad');\n"
        "const stfu = api.forFlight('stfu-69-fuck-off');\n"
        "if (!stfu || stfu.id !== 'pa-02-final-boarding' || "
        "stfu.flightId !== 'stfu-69-fuck-off') throw new Error('STFU lookup bad');\n"
        "const schedNoRare = api.createScheduler(() => 0.5);\n"
        "const seen = new Set();\n"
        "for (let i = 0; i < 44; i += 1) {\n"
        "  const pick = schedNoRare.next();\n"
        "  if (pick.pool !== 'standard') throw new Error('Unexpected rare pick');\n"
        "  seen.add(pick.id);\n"
        "  const delay = schedNoRare.nextDelayMs();\n"
        "  if (delay < 45000 || delay > 90000) throw new Error('Delay out of range');\n"
        "}\n"
        "if (seen.size !== 44) throw new Error('Standard pool repeated early');\n"
        "let call = 0;\n"
        "const seq = [0.01, 16.5 / 18, 0.01, 17.5 / 18];\n"
        "const schedRare = api.createScheduler(() => seq[call++ % seq.length]);\n"
        "const rarest = schedRare.next();\n"
        "const apology = schedRare.next();\n"
        "if (rarest.id !== 'pa-25-management') "
        "throw new Error('Expected pa-25-management in weight-1 slot');\n"
        "if (apology.id !== 'pa-50-formal-apology') "
        "throw new Error('Expected pa-50-formal-apology in weight-1 slot');\n"
        "if (apology.achievementId !== 'fiscal_irresponsibility') "
        "throw new Error('Expected fiscal_irresponsibility achievementId on #50');\n"
        "if (rarest.achievementId !== null) "
        "throw new Error('Expected null achievementId on #25');\n"
        "console.log('JS_API_OK:' + api.items.length);\n"
    )
    proc = subprocess.run(
        [node_bin, "-e", probe],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "JS_API_OK:50" in proc.stdout


def test_committed_chime_assets_exist_and_are_compact() -> None:
    audio_dir = PUBLIC_DIR / "audio"
    _assert_valid_four_note_chime_wav(
        audio_dir / "chime.wav", max_bytes=pa_gen.CHIME_MAX_WAV_BYTES
    )

    for ext in ("mp3", "m4a"):
        compressed = audio_dir / f"chime.{ext}"
        assert compressed.is_file(), f"Missing compressed chime asset: {compressed}"
        size = compressed.stat().st_size
        assert 500 < size < 20_000, f"Unexpected chime.{ext} size: {size} bytes"


def test_cli_dry_run_writes_nothing_and_lists_all_50_clips(tmp_path: Path) -> None:
    out_dir = tmp_path / "audio"
    js_out = tmp_path / "announcements.js"
    proc = subprocess.run(
        [
            sys.executable,
            os.fspath(SCRIPT_PATH),
            "--dry-run",
            "--output-dir",
            os.fspath(out_dir),
            "--js-out",
            os.fspath(js_out),
            "--json-manifest",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert not out_dir.exists()
    assert not js_out.exists()
    manifest = json.loads(proc.stdout)
    assert manifest["mode"] == "dry-run"
    assert manifest["pa_effect"] is True
    assert len(manifest["chime"]["frequencies_hz"]) == 4
    assert len(manifest["announcements"]) == 50
    ids = [entry["id"] for entry in manifest["announcements"]]
    assert tuple(ids) == EXPECTED_IDS


def test_cli_chime_only_generates_valid_audio_in_tmp_path(tmp_path: Path) -> None:
    out_dir = tmp_path / "audio"
    js_out = tmp_path / "announcements.js"
    proc = subprocess.run(
        [
            sys.executable,
            os.fspath(SCRIPT_PATH),
            "--chime-only",
            "--sync-catalog",
            "--output-dir",
            os.fspath(out_dir),
            "--js-out",
            os.fspath(js_out),
            "--json-manifest",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    _assert_valid_four_note_chime_wav(
        out_dir / "chime.wav", max_bytes=pa_gen.CHIME_MAX_WAV_BYTES
    )
    assert js_out.is_file()
    if shutil.which("ffmpeg") is not None:
        assert (out_dir / "chime.mp3").stat().st_size > 500
        assert (out_dir / "chime.m4a").stat().st_size > 500


def test_loader_rejects_duplicate_keys(tmp_path: Path) -> None:
    bad = tmp_path / "dup.json"
    bad.write_text('{"schema_version": 1, "schema_version": 1}', encoding="utf-8")
    with pytest.raises(pa_gen.PAAudioError, match="Duplicate JSON key"):
        pa_gen.load_announcements_catalog(bad)


def test_loader_rejects_em_dash_in_transcript(tmp_path: Path) -> None:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    data["announcements"][0]["transcript"] += " \u2014 nope"
    bad = tmp_path / "emdash.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(pa_gen.PAAudioError, match="em dash"):
        pa_gen.load_announcements_catalog(bad)


def test_loader_rejects_unknown_field_and_path_traversal(tmp_path: Path) -> None:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    data["extra_untrusted"] = True
    bad_extra = tmp_path / "extra.json"
    bad_extra.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(pa_gen.PAAudioError, match="unknown keys"):
        pa_gen.load_announcements_catalog(bad_extra)

    data2 = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    data2["announcements"][0]["files"]["mp3"] = "audio/../../evil.mp3"
    bad_path = tmp_path / "traversal.json"
    bad_path.write_text(json.dumps(data2), encoding="utf-8")
    with pytest.raises(pa_gen.PAAudioError, match="must match audio/"):
        pa_gen.load_announcements_catalog(bad_path)


def test_loader_rejects_symlink_and_oversized_file(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(CATALOG_PATH)
    with pytest.raises(pa_gen.PAAudioError, match="Cannot open"):
        pa_gen.load_announcements_catalog(link)

    big = tmp_path / "big.json"
    big.write_bytes(b" " * (pa_gen.MAX_CATALOG_BYTES + 16))
    with pytest.raises(pa_gen.PAAudioError, match="exceeds size cap"):
        pa_gen.load_announcements_catalog(big)


def test_http_client_refuses_redirect_and_never_leaks_auth_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prove 302 redirect fails closed and never leaks auth header to server B."""
    b_headers: list[str | None] = []

    class ServerBHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            b_headers.append(self.headers.get("Authorization"))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"RIFF" + b"\x00" * 60)

        def do_GET(self) -> None:
            b_headers.append(self.headers.get("Authorization"))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"RIFF" + b"\x00" * 60)

        def log_message(self, format: str, *args: object) -> None:
            return

    server_b = socketserver.TCPServer(("127.0.0.1", 0), ServerBHandler)
    b_port = server_b.server_address[1]

    class ServerAHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{b_port}/steal")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            return

    server_a = socketserver.TCPServer(("127.0.0.1", 0), ServerAHandler)
    a_port = server_a.server_address[1]

    thread_a = threading.Thread(target=server_a.serve_forever, daemon=True)
    thread_b = threading.Thread(target=server_b.serve_forever, daemon=True)
    thread_a.start()
    thread_b.start()
    try:
        monkeypatch.setenv("KOKORO_API_KEY", "test-secret-token")
        with pytest.raises(pa_gen.PAAudioError, match="Refusing HTTP 302 redirect"):
            pa_gen.synthesize_via_kokoro_http(
                url=f"http://127.0.0.1:{a_port}/v1/audio/speech",
                text="Test boarding call.",
                voice="af_heart",
                speed=0.94,
                timeout_s=5,
            )
    finally:
        server_a.shutdown()
        server_b.shutdown()
        server_a.server_close()
        server_b.server_close()

    assert b_headers == [], f"Server B received redirected request headers: {b_headers}"


def test_cli_kokoro_http_end_to_end_pa_effect_normalize_and_sync(
    tmp_path: Path,
) -> None:
    """Prove --kokoro-url + --only + --pa-effect + --normalize + --sync-catalog."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")

    sample_wav = PUBLIC_DIR / "audio" / "chime.wav"
    wav_payload = sample_wav.read_bytes()
    seen_payloads: list[dict[str, object]] = []

    class KokoroStubHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            seen_payloads.append(json.loads(body.decode("utf-8")))
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            self.send_header("Content-Length", str(len(wav_payload)))
            self.end_headers()
            self.wfile.write(wav_payload)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = socketserver.TCPServer(("127.0.0.1", 0), KokoroStubHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        out_dir = tmp_path / "audio"
        js_out = tmp_path / "announcements.js"
        proc = subprocess.run(
            [
                sys.executable,
                os.fspath(SCRIPT_PATH),
                "--kokoro-url",
                f"http://127.0.0.1:{port}/v1/audio/speech",
                "--only",
                "pa-02-final-boarding",
                "--pa-effect",
                "--normalize",
                "--sync-catalog",
                "--output-dir",
                os.fspath(out_dir),
                "--js-out",
                os.fspath(js_out),
                "--json-manifest",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
    finally:
        server.shutdown()
        server.server_close()

    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert len(seen_payloads) == 1
    assert seen_payloads[0]["voice"] == "af_heart"
    assert "Sierra Tango Foxtrot Uniform sixty-nine" in str(seen_payloads[0]["input"])
    assert (out_dir / "pa-02-final-boarding.mp3").stat().st_size > 500
    assert (out_dir / "pa-02-final-boarding.m4a").stat().st_size > 500
    js_text = js_out.read_text(encoding="utf-8")
    assert '"audioReady": true' in js_text
