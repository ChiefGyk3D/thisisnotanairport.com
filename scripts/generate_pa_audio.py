#!/usr/bin/env python3
"""Offline PA announcement audio and static catalog generator.

Generates:
1. An original deterministic four-note airport PA chime (with trailing pause)
   in pure Python.
2. Offline Kokoro TTS voice clips via an OpenAI-compatible HTTP endpoint or a
   local Kokoro Python interpreter, with optional subtle terminal PA speaker
   filtering (300Hz-3400Hz bandpass + soft room tail), EBU R128 -16 LUFS
   loudness normalization, and MP3 + M4A/AAC encoding via ffmpeg.
3. The static browser catalog in public/announcements.js from
   data/announcements.json, including playback scheduler configuration and
   weighted rare-pool selection metadata for #12.

No TTS server, model weights, or runtime inference are ever shipped to the site.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CATALOG_PATH = REPO_ROOT / "data" / "announcements.json"
DEFAULT_PUBLIC_DIR = REPO_ROOT / "public"
DEFAULT_AUDIO_DIR = DEFAULT_PUBLIC_DIR / "audio"
DEFAULT_JS_PATH = DEFAULT_PUBLIC_DIR / "announcements.js"

MAX_CATALOG_BYTES = 512 * 1024
MAX_JSON_DEPTH = 16
MAX_HTTP_RESPONSE_BYTES = 10 * 1024 * 1024
CHIME_MAX_WAV_BYTES = 40_000
VOICE_TARGET_MAX_BYTES = 160_000
EM_DASH = "\u2014"

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
TOPIC_RE = re.compile(r"^[a-z0-9][a-z0-9_]{1,63}$")
BITRATE_RE = re.compile(r"^[1-9][0-9]{1,2}k$")
AECHO_RE = re.compile(r"^[0-9.|:=]{3,64}$")
SAFE_AUDIO_REL_RE = re.compile(r"^audio/[a-z0-9][a-z0-9-]{0,63}\.(wav|mp3|m4a)$")

TOP_LEVEL_KEYS = frozenset(
    {
        "schema_version",
        "airline",
        "airport",
        "defaults",
        "playback",
        "chime",
        "announcements",
    }
)
DEFAULTS_KEYS = frozenset(
    {
        "voice",
        "speed",
        "sample_rate_hz",
        "target_lufs",
        "true_peak_dbtp",
        "loudness_range_lu",
        "pa_effect",
        "mp3_bitrate",
        "aac_bitrate",
    }
)
PA_EFFECT_KEYS = frozenset({"enabled", "highpass_hz", "lowpass_hz", "aecho"})
PLAYBACK_KEYS = frozenset(
    {
        "interval_seconds",
        "no_repeat_until_exhausted",
        "rare_pool_chance",
        "chime_pause_ms",
    }
)
INTERVAL_KEYS = frozenset({"min", "max"})
CHIME_KEYS = frozenset(
    {
        "id",
        "description",
        "frequencies_hz",
        "duration_ms",
        "post_pause_ms",
        "sample_rate_hz",
        "files",
    }
)
ITEM_KEYS = frozenset(
    {
        "id",
        "number",
        "pool",
        "weight",
        "topic",
        "title",
        "flight_code",
        "schedule_id",
        "gate",
        "transcript",
        "tts_text",
        "pronunciation_notes",
        "files",
    }
)
OPTIONAL_ITEM_KEYS = frozenset({"achievement_id"})
VALID_POOLS = frozenset({"standard", "rare"})


class PAAudioError(Exception):
    """Typed error raised for catalog, file, encoding, or TTS failures."""


@dataclass(frozen=True)
class PAEffectSpec:
    enabled: bool
    highpass_hz: int
    lowpass_hz: int
    aecho: str


@dataclass(frozen=True)
class DefaultsSpec:
    voice: str
    speed: float
    sample_rate_hz: int
    target_lufs: float
    true_peak_dbtp: float
    loudness_range_lu: float
    pa_effect: PAEffectSpec
    mp3_bitrate: str
    aac_bitrate: str


@dataclass(frozen=True)
class PlaybackSpec:
    interval_min_s: int
    interval_max_s: int
    no_repeat_until_exhausted: bool
    rare_pool_chance: float
    chime_pause_ms: int


@dataclass(frozen=True)
class ChimeSpec:
    id: str
    description: str
    frequencies_hz: tuple[float, ...]
    duration_ms: int
    post_pause_ms: int
    sample_rate_hz: int
    files: dict[str, str]


@dataclass(frozen=True)
class AnnouncementSpec:
    id: str
    number: int
    pool: str
    weight: int
    topic: str
    title: str
    flight_code: str | None
    schedule_id: str | None
    gate: str | None
    transcript: str
    tts_text: str
    pronunciation_notes: str
    files: dict[str, str]
    achievement_id: str | None = None


@dataclass(frozen=True)
class Catalog:
    schema_version: int
    airline: str
    airport: str
    defaults: DefaultsSpec
    playback: PlaybackSpec
    chime: ChimeSpec
    announcements: tuple[AnnouncementSpec, ...]


def _clean_log_text(text: str) -> str:
    """Strip control characters from text before printing to stdout or stderr."""
    return "".join(ch if (ch == "\n" or ord(ch) >= 32) else " " for ch in text)


def _open_regular_file_bytes(path: Path, max_bytes: int) -> bytes:
    """Open a regular non-symlink file safely and read up to max_bytes."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(os.fspath(path), flags)
    except OSError as exc:
        raise PAAudioError(f"Cannot open {path}: {exc}") from exc

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PAAudioError(f"Refusing non-regular file: {path}")
        if st.st_size > max_bytes:
            raise PAAudioError(
                f"File exceeds size cap ({st.st_size} > {max_bytes} bytes): {path}"
            )
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            data = handle.read(max_bytes + 1)
    finally:
        if fd >= 0:
            os.close(fd)

    if len(data) > max_bytes:
        raise PAAudioError(f"File exceeded size cap while reading: {path}")
    return data


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise PAAudioError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def _check_json_depth(value: Any, max_depth: int, depth: int = 0) -> None:
    if depth > max_depth:
        raise PAAudioError(f"JSON nesting depth exceeded limit ({max_depth})")
    if isinstance(value, dict):
        for child in value.values():
            _check_json_depth(child, max_depth, depth + 1)
    elif isinstance(value, list):
        for child in value:
            _check_json_depth(child, max_depth, depth + 1)


def _require_keys(
    obj: Any,
    expected: frozenset[str],
    label: str,
    optional: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise PAAudioError(f"{label} must be a JSON object")
    keys = set(obj.keys())
    missing = sorted(expected - keys)
    extra = sorted(keys - (expected | optional))
    if missing:
        raise PAAudioError(f"{label} missing required keys: {', '.join(missing)}")
    if extra:
        raise PAAudioError(f"{label} contains unknown keys: {', '.join(extra)}")
    return obj


def _require_nonempty_str(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PAAudioError(f"{label} must be a non-empty string")
    if "\x00" in value:
        raise PAAudioError(f"{label} contains a NUL byte")
    if EM_DASH in value:
        raise PAAudioError(f"{label} contains a disallowed em dash")
    return value


def _require_optional_str(value: Any, label: str) -> str | None:
    if value is None:
        return None
    return _require_nonempty_str(value, label)


def _require_bool(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise PAAudioError(f"{label} must be a boolean")
    return value


def _require_int(value: Any, label: str, min_val: int, max_val: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PAAudioError(f"{label} must be an integer")
    if not (min_val <= value <= max_val):
        raise PAAudioError(f"{label} out of range [{min_val}, {max_val}]: {value}")
    return value


def _require_number(value: Any, label: str, min_val: float, max_val: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PAAudioError(f"{label} must be a finite number")
    num = float(value)
    if not math.isfinite(num) or num < min_val or num > max_val:
        raise PAAudioError(f"{label} out of range [{min_val}, {max_val}]: {num}")
    return num


def _validate_audio_files(
    files: Any, required_formats: tuple[str, ...], label: str
) -> dict[str, str]:
    if not isinstance(files, dict):
        raise PAAudioError(f"{label} must be an object mapping format to relative path")
    allowed = {"wav", "mp3", "m4a"}
    extra = sorted(set(files.keys()) - allowed)
    if extra:
        raise PAAudioError(f"{label} has unsupported formats: {', '.join(extra)}")
    for fmt in required_formats:
        if fmt not in files:
            raise PAAudioError(f"{label} missing required format: {fmt}")
    validated: dict[str, str] = {}
    for fmt, rel in files.items():
        rel_str = _require_nonempty_str(rel, f"{label}.{fmt}")
        if not SAFE_AUDIO_REL_RE.match(rel_str):
            raise PAAudioError(
                f"{label}.{fmt} must match audio/<slug>.<ext>, got: {rel_str!r}"
            )
        if not rel_str.endswith(f".{fmt}"):
            raise PAAudioError(
                f"{label}.{fmt} extension mismatch for path: {rel_str!r}"
            )
        validated[fmt] = rel_str
    return validated


def load_announcements_catalog(path: Path = DEFAULT_CATALOG_PATH) -> Catalog:
    """Load and strictly validate data/announcements.json."""
    raw_bytes = _open_regular_file_bytes(path, MAX_CATALOG_BYTES)
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PAAudioError(f"Catalog is not valid UTF-8: {exc}") from exc

    try:
        parsed = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise PAAudioError(f"Invalid catalog JSON: {exc}") from exc

    _check_json_depth(parsed, MAX_JSON_DEPTH)
    root = _require_keys(parsed, TOP_LEVEL_KEYS, "catalog")

    schema_version = _require_int(
        root["schema_version"], "catalog.schema_version", 1, 1
    )
    airline = _require_nonempty_str(root["airline"], "catalog.airline")
    airport = _require_nonempty_str(root["airport"], "catalog.airport")

    d_raw = _require_keys(root["defaults"], DEFAULTS_KEYS, "catalog.defaults")
    sample_rate = _require_int(
        d_raw["sample_rate_hz"], "catalog.defaults.sample_rate_hz", 8000, 48000
    )
    if sample_rate not in (16000, 22050, 24000, 44100, 48000):
        raise PAAudioError(
            f"catalog.defaults.sample_rate_hz unsupported: {sample_rate}"
        )

    pa_raw = _require_keys(
        d_raw["pa_effect"], PA_EFFECT_KEYS, "catalog.defaults.pa_effect"
    )
    highpass_hz = _require_int(
        pa_raw["highpass_hz"], "catalog.defaults.pa_effect.highpass_hz", 80, 1000
    )
    lowpass_hz = _require_int(
        pa_raw["lowpass_hz"], "catalog.defaults.pa_effect.lowpass_hz", 1500, 8000
    )
    if highpass_hz >= lowpass_hz:
        raise PAAudioError("catalog.defaults.pa_effect highpass must be < lowpass")
    aecho = _require_nonempty_str(pa_raw["aecho"], "catalog.defaults.pa_effect.aecho")
    if not AECHO_RE.match(aecho):
        raise PAAudioError(f"Invalid aecho filter parameters: {aecho!r}")
    pa_effect = PAEffectSpec(
        enabled=_require_bool(pa_raw["enabled"], "catalog.defaults.pa_effect.enabled"),
        highpass_hz=highpass_hz,
        lowpass_hz=lowpass_hz,
        aecho=aecho,
    )

    mp3_bitrate = _require_nonempty_str(
        d_raw["mp3_bitrate"], "catalog.defaults.mp3_bitrate"
    )
    aac_bitrate = _require_nonempty_str(
        d_raw["aac_bitrate"], "catalog.defaults.aac_bitrate"
    )
    if not BITRATE_RE.match(mp3_bitrate):
        raise PAAudioError(f"Invalid mp3_bitrate: {mp3_bitrate!r}")
    if not BITRATE_RE.match(aac_bitrate):
        raise PAAudioError(f"Invalid aac_bitrate: {aac_bitrate!r}")

    defaults = DefaultsSpec(
        voice=_require_nonempty_str(d_raw["voice"], "catalog.defaults.voice"),
        speed=_require_number(d_raw["speed"], "catalog.defaults.speed", 0.5, 2.0),
        sample_rate_hz=sample_rate,
        target_lufs=_require_number(
            d_raw["target_lufs"], "catalog.defaults.target_lufs", -30.0, -6.0
        ),
        true_peak_dbtp=_require_number(
            d_raw["true_peak_dbtp"], "catalog.defaults.true_peak_dbtp", -9.0, 0.0
        ),
        loudness_range_lu=_require_number(
            d_raw["loudness_range_lu"], "catalog.defaults.loudness_range_lu", 1.0, 30.0
        ),
        pa_effect=pa_effect,
        mp3_bitrate=mp3_bitrate,
        aac_bitrate=aac_bitrate,
    )

    p_raw = _require_keys(root["playback"], PLAYBACK_KEYS, "catalog.playback")
    iv_raw = _require_keys(
        p_raw["interval_seconds"], INTERVAL_KEYS, "catalog.playback.interval_seconds"
    )
    iv_min = _require_int(
        iv_raw["min"], "catalog.playback.interval_seconds.min", 5, 600
    )
    iv_max = _require_int(
        iv_raw["max"], "catalog.playback.interval_seconds.max", 5, 600
    )
    if iv_min > iv_max:
        raise PAAudioError("catalog.playback.interval_seconds min must be <= max")
    playback = PlaybackSpec(
        interval_min_s=iv_min,
        interval_max_s=iv_max,
        no_repeat_until_exhausted=_require_bool(
            p_raw["no_repeat_until_exhausted"],
            "catalog.playback.no_repeat_until_exhausted",
        ),
        rare_pool_chance=_require_number(
            p_raw["rare_pool_chance"], "catalog.playback.rare_pool_chance", 0.0, 1.0
        ),
        chime_pause_ms=_require_int(
            p_raw["chime_pause_ms"], "catalog.playback.chime_pause_ms", 0, 2000
        ),
    )

    c_raw = _require_keys(root["chime"], CHIME_KEYS, "catalog.chime")
    chime_id = _require_nonempty_str(c_raw["id"], "catalog.chime.id")
    if not ID_RE.match(chime_id):
        raise PAAudioError(f"Invalid chime id: {chime_id!r}")
    freqs = c_raw["frequencies_hz"]
    if not isinstance(freqs, list) or len(freqs) != 4:
        raise PAAudioError("catalog.chime.frequencies_hz must be a four-note list")
    freq_tuple = tuple(
        _require_number(f, f"catalog.chime.frequencies_hz[{i}]", 100.0, 4000.0)
        for i, f in enumerate(freqs)
    )
    duration_ms = _require_int(
        c_raw["duration_ms"], "catalog.chime.duration_ms", 400, 3000
    )
    post_pause_ms = _require_int(
        c_raw["post_pause_ms"], "catalog.chime.post_pause_ms", 0, 1000
    )
    if post_pause_ms >= duration_ms:
        raise PAAudioError("catalog.chime.post_pause_ms must be < duration_ms")
    chime_rate = _require_int(
        c_raw["sample_rate_hz"], "catalog.chime.sample_rate_hz", 8000, 48000
    )
    if chime_rate not in (16000, 22050, 24000, 44100, 48000):
        raise PAAudioError(f"catalog.chime.sample_rate_hz unsupported: {chime_rate}")

    chime = ChimeSpec(
        id=chime_id,
        description=_require_nonempty_str(
            c_raw["description"], "catalog.chime.description"
        ),
        frequencies_hz=freq_tuple,
        duration_ms=duration_ms,
        post_pause_ms=post_pause_ms,
        sample_rate_hz=chime_rate,
        files=_validate_audio_files(
            c_raw["files"], ("wav", "mp3", "m4a"), "catalog.chime.files"
        ),
    )

    items_raw = root["announcements"]
    if not isinstance(items_raw, list) or not items_raw:
        raise PAAudioError("catalog.announcements must be a non-empty list")

    seen_ids: set[str] = {chime.id}
    seen_numbers: set[int] = set()
    items: list[AnnouncementSpec] = []
    for idx, entry in enumerate(items_raw):
        label = f"catalog.announcements[{idx}]"
        item = _require_keys(entry, ITEM_KEYS, label, optional=OPTIONAL_ITEM_KEYS)
        item_id = _require_nonempty_str(item["id"], f"{label}.id")
        if not ID_RE.match(item_id):
            raise PAAudioError(f"{label}.id invalid slug: {item_id!r}")
        if item_id in seen_ids:
            raise PAAudioError(f"Duplicate announcement id: {item_id!r}")
        seen_ids.add(item_id)

        number = _require_int(item["number"], f"{label}.number", 1, 999)
        if number in seen_numbers:
            raise PAAudioError(f"Duplicate announcement number: {number}")
        seen_numbers.add(number)

        pool = _require_nonempty_str(item["pool"], f"{label}.pool")
        if pool not in VALID_POOLS:
            raise PAAudioError(f"{label}.pool must be standard or rare: {pool!r}")

        weight = _require_int(item["weight"], f"{label}.weight", 1, 100)

        topic = _require_nonempty_str(item["topic"], f"{label}.topic")
        if not TOPIC_RE.match(topic):
            raise PAAudioError(f"{label}.topic invalid identifier: {topic!r}")

        schedule_id = _require_optional_str(item["schedule_id"], f"{label}.schedule_id")
        if schedule_id is not None and not ID_RE.match(schedule_id):
            raise PAAudioError(f"{label}.schedule_id invalid slug: {schedule_id!r}")

        achievement_id = _require_optional_str(
            item.get("achievement_id"), f"{label}.achievement_id"
        )
        if achievement_id is not None and not TOPIC_RE.match(achievement_id):
            raise PAAudioError(
                f"{label}.achievement_id invalid identifier: {achievement_id!r}"
            )

        files = _validate_audio_files(item["files"], ("mp3", "m4a"), f"{label}.files")
        items.append(
            AnnouncementSpec(
                id=item_id,
                number=number,
                pool=pool,
                weight=weight,
                topic=topic,
                title=_require_nonempty_str(item["title"], f"{label}.title"),
                flight_code=_require_optional_str(
                    item["flight_code"], f"{label}.flight_code"
                ),
                schedule_id=schedule_id,
                gate=_require_optional_str(item["gate"], f"{label}.gate"),
                transcript=_require_nonempty_str(
                    item["transcript"], f"{label}.transcript"
                ),
                tts_text=_require_nonempty_str(item["tts_text"], f"{label}.tts_text"),
                pronunciation_notes=_require_nonempty_str(
                    item["pronunciation_notes"], f"{label}.pronunciation_notes"
                ),
                files=files,
                achievement_id=achievement_id,
            )
        )

    return Catalog(
        schema_version=schema_version,
        airline=airline,
        airport=airport,
        defaults=defaults,
        playback=playback,
        chime=chime,
        announcements=tuple(items),
    )


def _ensure_confined_output_path(output_dir: Path, rel_audio_path: str) -> Path:
    """Resolve an audio/<name>.<ext> path strictly inside output_dir."""
    if not SAFE_AUDIO_REL_RE.match(rel_audio_path):
        raise PAAudioError(f"Refusing unsafe relative audio path: {rel_audio_path!r}")
    filename = rel_audio_path.split("/", 1)[1]
    resolved_dir = output_dir.resolve()
    target = (resolved_dir / filename).resolve()
    if target.parent != resolved_dir:
        raise PAAudioError(f"Path escaped output directory: {target}")
    if target.is_symlink():
        raise PAAudioError(f"Refusing to overwrite symlink: {target}")
    return target


def _atomic_write_bytes(target: Path, payload: bytes, mode: int = 0o644) -> None:
    """Write bytes atomically via temp file in same directory + fsync + replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise PAAudioError(f"Refusing to overwrite symlink: {target}")
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=os.fspath(target.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            fd = -1
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except Exception:
        if fd >= 0:
            os.close(fd)
        tmp_path.unlink(missing_ok=True)
        raise


def synthesize_chime_samples(
    frequencies_hz: tuple[float, ...],
    duration_ms: int,
    post_pause_ms: int,
    sample_rate_hz: int,
) -> list[int]:
    """Synthesize a deterministic four-note airport chime plus trailing pause.

    Renders four overlapping warm harmonic bell notes (default G4-B4-D5-G5)
    with gentle overtones, smooth 6 ms cosine attack, natural exponential decay,
    clean fade-out, and a brief silent pause before speech begins.
    """
    total_samples = max(1, round(sample_rate_hz * duration_ms / 1000.0))
    active_ms = max(200, duration_ms - post_pause_ms)
    active_s = active_ms / 1000.0
    note_count = len(frequencies_hz)
    step_s = (active_s * 0.62) / float(max(1, note_count))
    attack_s = 0.006
    fade_out_s = 0.055

    def bell(t_local: float, freq: float, decay_rate: float) -> float:
        if t_local < 0.0:
            return 0.0
        if t_local < attack_s:
            attack = 0.5 * (1.0 - math.cos(math.pi * t_local / attack_s))
        else:
            attack = 1.0
        env = attack * math.exp(-decay_rate * t_local)
        fundamental = math.sin(2.0 * math.pi * freq * t_local)
        overtone2 = 0.16 * math.sin(2.0 * math.pi * (freq * 2.0) * t_local)
        overtone3 = 0.04 * math.sin(2.0 * math.pi * (freq * 3.0) * t_local)
        return env * (fundamental + overtone2 + overtone3)

    raw = [0.0] * total_samples
    peak = 0.0
    for i in range(total_samples):
        t = i / float(sample_rate_hz)
        if t >= active_s:
            raw[i] = 0.0
            continue
        sample = 0.0
        for idx, freq in enumerate(frequencies_hz):
            onset = idx * step_s
            is_last = idx == note_count - 1
            decay = 5.2 if is_last else 7.6
            weight = 1.05 if is_last else 0.90
            sample += weight * bell(t - onset, freq, decay)
        remaining = active_s - t
        if remaining < fade_out_s:
            sample *= 0.5 * (1.0 - math.cos(math.pi * max(0.0, remaining) / fade_out_s))
        raw[i] = sample
        peak = max(peak, abs(sample))

    target_amp = 0.707 * 32767.0  # -3.0 dBFS headroom
    scale = (target_amp / peak) if peak > 1e-9 else 0.0
    return [max(-32767, min(32767, round(v * scale))) for v in raw]


def write_chime_wav(target: Path, chime: ChimeSpec) -> Path:
    """Write the synthesized four-note chime to target WAV atomically."""
    samples = synthesize_chime_samples(
        chime.frequencies_hz,
        chime.duration_ms,
        chime.post_pause_ms,
        chime.sample_rate_hz,
    )
    pcm = struct.pack(f"<{len(samples)}h", *samples)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink():
        raise PAAudioError(f"Refusing to overwrite symlink: {target}")
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=os.fspath(target.parent)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with wave.open(os.fspath(tmp_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(chime.sample_rate_hz)
            wf.writeframes(pcm)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return target


def _minimal_subprocess_env() -> dict[str, str]:
    allow = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR")
    return {k: os.environ[k] for k in allow if k in os.environ}


def _run_bounded(
    argv: list[str], timeout_s: int, label: str
) -> subprocess.CompletedProcess[str]:
    """Run a resolved binary with bounded timeout, no shell, and closed stdin."""
    if not argv or not os.path.isabs(argv[0]):
        raise PAAudioError(f"{label} requires an absolute binary path")
    timeout_bin = shutil.which("timeout")
    cmd = (
        [timeout_bin, "-k", "5", str(timeout_s), *argv]
        if timeout_bin is not None
        else argv
    )
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_s + 10,
            env=_minimal_subprocess_env(),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise PAAudioError(f"{label} timed out after {timeout_s}s") from exc
    except OSError as exc:
        raise PAAudioError(f"{label} failed to launch: {exc}") from exc

    if proc.returncode != 0:
        err_tail = _clean_log_text((proc.stderr or proc.stdout or "").strip())[-400:]
        raise PAAudioError(
            f"{label} exited with code {proc.returncode}: {err_tail or 'no output'}"
        )
    return proc


def build_audio_filter_chain(
    defaults: DefaultsSpec,
    normalize: bool,
    pa_effect: bool,
) -> str | None:
    """Build the verified ffmpeg audio filter chain for PA speaker effect + loudness."""
    filters: list[str] = []
    if pa_effect:
        filters.append(f"highpass=f={defaults.pa_effect.highpass_hz}")
        filters.append(f"lowpass=f={defaults.pa_effect.lowpass_hz}")
        filters.append(f"aecho={defaults.pa_effect.aecho}")
    if normalize:
        filters.append(
            f"loudnorm=I={defaults.target_lufs:.1f}"
            f":TP={defaults.true_peak_dbtp:.1f}"
            f":LRA={defaults.loudness_range_lu:.1f}"
        )
    return ",".join(filters) if filters else None


def encode_with_ffmpeg(
    ffmpeg_bin: str,
    input_wav: Path,
    output_path: Path,
    fmt: str,
    defaults: DefaultsSpec,
    sample_rate_hz: int,
    normalize: bool,
    pa_effect: bool,
    timeout_s: int,
) -> Path:
    """Transcode input_wav to mp3 or m4a atomically using verified ffmpeg flags."""
    if fmt not in ("mp3", "m4a"):
        raise PAAudioError(f"Unsupported ffmpeg target format: {fmt}")
    if output_path.is_symlink():
        raise PAAudioError(f"Refusing to overwrite symlink: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{output_path.stem}.",
        suffix=f".{fmt}",
        dir=os.fspath(output_path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    argv: list[str] = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        os.fspath(input_wav),
        "-vn",
        "-map_metadata",
        "-1",
        "-ac",
        "1",
        "-ar",
        str(sample_rate_hz),
    ]
    af_chain = build_audio_filter_chain(
        defaults=defaults, normalize=normalize, pa_effect=pa_effect
    )
    if af_chain is not None:
        argv.extend(["-af", af_chain])

    if fmt == "mp3":
        argv.extend(["-c:a", "libmp3lame", "-b:a", defaults.mp3_bitrate])
    else:
        argv.extend(
            [
                "-c:a",
                "aac",
                "-b:a",
                defaults.aac_bitrate,
                "-movflags",
                "+faststart",
            ]
        )

    argv.append(os.fspath(tmp_path))

    try:
        _run_bounded(argv, timeout_s=timeout_s, label=f"ffmpeg ({fmt})")
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, output_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return output_path


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Fail closed on HTTP redirects so credentials never cross hosts or ports."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> urllib.request.Request | None:
        raise PAAudioError(
            f"Refusing HTTP {code} redirect from TTS endpoint (no redirect follow)"
        )


def _validate_kokoro_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise PAAudioError(f"Invalid --kokoro-url (expected http/https URL): {url!r}")
    return url


def synthesize_via_kokoro_http(
    url: str,
    text: str,
    voice: str,
    speed: float,
    timeout_s: int,
) -> bytes:
    """Request WAV audio from a local OpenAI-compatible Kokoro HTTP server."""
    clean_url = _validate_kokoro_url(url)
    payload = json.dumps(
        {
            "model": "kokoro",
            "input": text,
            "voice": voice,
            "response_format": "wav",
            "speed": speed,
        }
    ).encode("utf-8")

    headers = {
        "Content-Type": "application/json",
        "Accept": "audio/wav",
    }
    api_key = os.environ.get("KOKORO_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request = urllib.request.Request(
        clean_url, data=payload, headers=headers, method="POST"
    )
    opener = urllib.request.build_opener(_NoRedirectHandler())
    try:
        with opener.open(request, timeout=timeout_s) as response:
            status = getattr(response, "status", response.getcode())
            if status != 200:
                raise PAAudioError(f"Kokoro HTTP endpoint returned status {status}")
            audio_bytes = response.read(MAX_HTTP_RESPONSE_BYTES + 1)
    except PAAudioError:
        raise
    except urllib.error.HTTPError as exc:
        raise PAAudioError(f"Kokoro HTTP error {exc.code}: {exc.reason}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise PAAudioError(f"Kokoro HTTP request failed: {exc}") from exc

    if len(audio_bytes) > MAX_HTTP_RESPONSE_BYTES:
        raise PAAudioError(
            f"Kokoro response exceeded size cap ({MAX_HTTP_RESPONSE_BYTES} bytes)"
        )
    if len(audio_bytes) < 44 or audio_bytes[:4] != b"RIFF":
        raise PAAudioError("Kokoro HTTP response was not a valid RIFF/WAV file")
    return audio_bytes


def synthesize_via_kokoro_python(
    python_bin: Path,
    text: str,
    voice: str,
    speed: float,
    output_wav: Path,
    timeout_s: int,
) -> None:
    """Invoke a local Python interpreter that has kokoro + soundfile installed."""
    resolved = python_bin.resolve()
    if not resolved.is_file() or not os.access(resolved, os.X_OK):
        raise PAAudioError(f"--kokoro-python is not executable: {python_bin}")

    runner_code = (
        "import json, sys, numpy as np, soundfile as sf\n"
        "from kokoro import KPipeline\n"
        "cfg = json.loads(sys.argv[1])\n"
        "pipe = KPipeline(lang_code='a')\n"
        "chunks = [audio for _, _, audio in pipe("
        "cfg['text'], voice=cfg['voice'], speed=cfg['speed'])]\n"
        "if not chunks:\n"
        "    raise SystemExit('Kokoro produced zero audio chunks')\n"
        "sf.write(cfg['out'], np.concatenate(chunks), 24000, subtype='PCM_16')\n"
    )
    cfg_json = json.dumps(
        {
            "text": text,
            "voice": voice,
            "speed": speed,
            "out": os.fspath(output_wav),
        }
    )
    _run_bounded(
        [os.fspath(resolved), "-c", runner_code, cfg_json],
        timeout_s=timeout_s,
        label="kokoro-python",
    )


def _format_mime(fmt: str) -> str:
    return {
        "m4a": "audio/mp4",
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
    }[fmt]


def render_announcements_js(catalog: Catalog, public_dir: Path) -> str:
    """Render deterministic public/announcements.js from catalog and audio files."""
    chime_sources = [
        {"type": _format_mime(fmt), "src": catalog.chime.files[fmt]}
        for fmt in ("m4a", "mp3", "wav")
        if fmt in catalog.chime.files
    ]
    chime_available = any((public_dir / src["src"]).is_file() for src in chime_sources)

    items_payload = []
    for item in catalog.announcements:
        sources = [
            {"type": _format_mime(fmt), "src": item.files[fmt]}
            for fmt in ("m4a", "mp3")
            if fmt in item.files
        ]
        ready = any((public_dir / src["src"]).is_file() for src in sources)
        items_payload.append(
            {
                "id": item.id,
                "number": item.number,
                "pool": item.pool,
                "weight": item.weight,
                "topic": item.topic,
                "title": item.title,
                "flightCode": item.flight_code,
                "flightId": item.schedule_id,
                "scheduleId": item.schedule_id,
                "gate": item.gate,
                "achievementId": item.achievement_id,
                "transcript": item.transcript,
                "audioReady": ready,
                "sources": sources,
            }
        )

    data_block = {
        "schemaVersion": catalog.schema_version,
        "airline": catalog.airline,
        "airport": catalog.airport,
        "playback": {
            "intervalSeconds": {
                "min": catalog.playback.interval_min_s,
                "max": catalog.playback.interval_max_s,
            },
            "noRepeatUntilExhausted": catalog.playback.no_repeat_until_exhausted,
            "rarePoolChance": catalog.playback.rare_pool_chance,
            "chimePauseMs": catalog.playback.chime_pause_ms,
        },
        "chime": {
            "id": catalog.chime.id,
            "durationMs": catalog.chime.duration_ms,
            "postPauseMs": catalog.chime.post_pause_ms,
            "noteCount": len(catalog.chime.frequencies_hz),
            "available": chime_available,
            "sources": chime_sources,
        },
        "items": items_payload,
    }
    encoded = json.dumps(data_block, indent=2, ensure_ascii=True)
    return (
        "// Generated from data/announcements.json by scripts/generate_pa_audio.py.\n"
        "// Static offline PA catalog: no live TTS server or remote requests.\n"
        "(function (root) {\n"
        "  'use strict';\n"
        f"  var data = {encoded};\n\n"
        "  function normalizeKey(value) {\n"
        "    if (typeof value !== 'string') {\n"
        "      return '';\n"
        "    }\n"
        "    return value.trim().toLowerCase().replace(/\\s+/g, '');\n"
        "  }\n\n"
        "  function byId(id) {\n"
        "    for (var i = 0; i < data.items.length; i += 1) {\n"
        "      if (data.items[i].id === id) {\n"
        "        return data.items[i];\n"
        "      }\n"
        "    }\n"
        "    return null;\n"
        "  }\n\n"
        "  function byPool(pool) {\n"
        "    return data.items.filter(function (item) {\n"
        "      return item.pool === pool;\n"
        "    });\n"
        "  }\n\n"
        "  function allForFlight(key) {\n"
        "    var needle = normalizeKey(key);\n"
        "    if (!needle) {\n"
        "      return [];\n"
        "    }\n"
        "    return data.items.filter(function (item) {\n"
        "      return (\n"
        "        normalizeKey(item.scheduleId) === needle ||\n"
        "        normalizeKey(item.flightCode) === needle\n"
        "      );\n"
        "    });\n"
        "  }\n\n"
        "  function forFlight(key) {\n"
        "    var matches = allForFlight(key);\n"
        "    return matches.length > 0 ? matches[0] : null;\n"
        "  }\n\n"
        "  function listReady() {\n"
        "    return data.items.filter(function (item) {\n"
        "      return item.audioReady === true;\n"
        "    });\n"
        "  }\n\n"
        "  function pickWeighted(items, rng) {\n"
        "    var total = 0;\n"
        "    for (var i = 0; i < items.length; i += 1) {\n"
        "      total += items[i].weight || 1;\n"
        "    }\n"
        "    var cursor = rng() * total;\n"
        "    for (var j = 0; j < items.length; j += 1) {\n"
        "      cursor -= items[j].weight || 1;\n"
        "      if (cursor < 0) {\n"
        "        return items[j];\n"
        "      }\n"
        "    }\n"
        "    return items[items.length - 1];\n"
        "  }\n\n"
        "  function createScheduler(rngFn) {\n"
        "    var rng = typeof rngFn === 'function' ? rngFn : Math.random;\n"
        "    var standard = byPool('standard');\n"
        "    var rare = byPool('rare');\n"
        "    var remainingStandard = [];\n\n"
        "    function refillStandard() {\n"
        "      remainingStandard = standard.slice();\n"
        "      for (var i = remainingStandard.length - 1; i > 0; i -= 1) {\n"
        "        var swap = Math.floor(rng() * (i + 1));\n"
        "        var tmp = remainingStandard[i];\n"
        "        remainingStandard[i] = remainingStandard[swap];\n"
        "        remainingStandard[swap] = tmp;\n"
        "      }\n"
        "    }\n\n"
        "    function nextDelayMs() {\n"
        "      var minS = data.playback.intervalSeconds.min;\n"
        "      var maxS = data.playback.intervalSeconds.max;\n"
        "      return Math.round((minS + rng() * (maxS - minS)) * 1000);\n"
        "    }\n\n"
        "    function next() {\n"
        "      if (rare.length > 0 && rng() < data.playback.rarePoolChance) {\n"
        "        return pickWeighted(rare, rng);\n"
        "      }\n"
        "      if (remainingStandard.length === 0) {\n"
        "        refillStandard();\n"
        "      }\n"
        "      return remainingStandard.pop() || null;\n"
        "    }\n\n"
        "    function reset() {\n"
        "      remainingStandard = [];\n"
        "    }\n\n"
        "    return Object.freeze({\n"
        "      next: next,\n"
        "      nextDelayMs: nextDelayMs,\n"
        "      reset: reset\n"
        "    });\n"
        "  }\n\n"
        "  var api = {\n"
        "    schemaVersion: data.schemaVersion,\n"
        "    airline: data.airline,\n"
        "    airport: data.airport,\n"
        "    playback: data.playback,\n"
        "    chime: data.chime,\n"
        "    items: data.items,\n"
        "    byId: byId,\n"
        "    byPool: byPool,\n"
        "    allForFlight: allForFlight,\n"
        "    forFlight: forFlight,\n"
        "    listReady: listReady,\n"
        "    createScheduler: createScheduler\n"
        "  };\n\n"
        "  root.IDGAFAnnouncements = Object.freeze(api);\n"
        "})(typeof window !== 'undefined' ? window : globalThis);\n"
    )


def _file_manifest_entry(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"path": os.fspath(path), "exists": False, "bytes": 0, "sha256": None}
    data = path.read_bytes()
    return {
        "path": os.fspath(path),
        "exists": True,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest()[:16],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Offline Kokoro PA announcement and four-note chime generator for "
            "IDGAF Airlines."
        )
    )
    parser.add_argument(
        "--catalog",
        type=Path,
        default=DEFAULT_CATALOG_PATH,
        help="Path to announcements JSON catalog (default: data/announcements.json).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_AUDIO_DIR,
        help="Directory for static audio files (default: public/audio).",
    )
    parser.add_argument(
        "--js-out",
        type=Path,
        default=DEFAULT_JS_PATH,
        help="Path to generated static JS catalog (default: public/announcements.js).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate catalog and print generation plan without writing files.",
    )
    parser.add_argument(
        "--chime-only",
        action="store_true",
        help="Generate only the four-note PA chime (no Kokoro TTS calls).",
    )
    parser.add_argument(
        "--sync-catalog",
        action="store_true",
        help="Write public/announcements.js from data/announcements.json.",
    )
    parser.add_argument(
        "--kokoro-url",
        type=str,
        default=None,
        help=(
            "Offline Kokoro OpenAI-compatible speech endpoint URL "
            "(for example http://127.0.0.1:8880/v1/audio/speech). "
            "Optional auth token is read from KOKORO_API_KEY env var."
        ),
    )
    parser.add_argument(
        "--kokoro-python",
        type=Path,
        default=None,
        help="Path to a local Python binary with kokoro and soundfile installed.",
    )
    parser.add_argument(
        "--voice",
        type=str,
        default=None,
        help="Override Kokoro voice name from catalog defaults.",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=None,
        help="Override Kokoro speech speed (0.5 to 2.0).",
    )
    parser.add_argument(
        "--normalize",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Apply ffmpeg EBU R128 loudness normalization (-16 LUFS target) "
            "to voice clips (default: enabled)."
        ),
    )
    parser.add_argument(
        "--pa-effect",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Apply subtle terminal PA speaker EQ (300Hz-3400Hz bandpass + "
            "soft room tail) to voice clips (default: enabled)."
        ),
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        help="Generate only the specified announcement ID (repeatable).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Per-clip timeout in seconds for TTS and ffmpeg (default: 60).",
    )
    parser.add_argument(
        "--json-manifest",
        action="store_true",
        help="Print the resulting asset manifest as JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.timeout < 5 or args.timeout > 600:
        print("Error: --timeout must be between 5 and 600 seconds", file=sys.stderr)
        return 2
    if args.kokoro_url and args.kokoro_python:
        print(
            "Error: specify at most one of --kokoro-url or --kokoro-python",
            file=sys.stderr,
        )
        return 2
    if args.speed is not None and not (0.5 <= args.speed <= 2.0):
        print("Error: --speed must be between 0.5 and 2.0", file=sys.stderr)
        return 2

    try:
        catalog = load_announcements_catalog(args.catalog)
    except PAAudioError as exc:
        print(f"Catalog error: {_clean_log_text(str(exc))}", file=sys.stderr)
        return 1

    voice = args.voice or catalog.defaults.voice
    speed = args.speed if args.speed is not None else catalog.defaults.speed
    use_pa_effect = bool(args.pa_effect and catalog.defaults.pa_effect.enabled)
    ffmpeg_bin = shutil.which("ffmpeg")

    selected = list(catalog.announcements)
    if args.only:
        requested = set(args.only)
        known = {item.id for item in catalog.announcements}
        unknown = sorted(requested - known)
        if unknown:
            print(
                f"Error: unknown --only announcement ID(s): {', '.join(unknown)}",
                file=sys.stderr,
            )
            return 2
        selected = [item for item in catalog.announcements if item.id in requested]

    manifest: dict[str, Any] = {
        "mode": "dry-run" if args.dry_run else "generate",
        "catalog": os.fspath(args.catalog),
        "output_dir": os.fspath(args.output_dir),
        "voice": voice,
        "speed": speed,
        "normalize": args.normalize,
        "pa_effect": use_pa_effect,
        "target_lufs": catalog.defaults.target_lufs,
        "ffmpeg": ffmpeg_bin,
        "chime": {},
        "announcements": [],
    }

    if args.dry_run:
        chime_targets = {
            fmt: os.fspath(_ensure_confined_output_path(args.output_dir, rel))
            for fmt, rel in catalog.chime.files.items()
        }
        manifest["chime"] = {
            "id": catalog.chime.id,
            "duration_ms": catalog.chime.duration_ms,
            "post_pause_ms": catalog.chime.post_pause_ms,
            "frequencies_hz": list(catalog.chime.frequencies_hz),
            "targets": chime_targets,
        }
        for item in selected:
            manifest["announcements"].append(
                {
                    "id": item.id,
                    "number": item.number,
                    "pool": item.pool,
                    "weight": item.weight,
                    "topic": item.topic,
                    "flight_code": item.flight_code,
                    "schedule_id": item.schedule_id,
                    "gate": item.gate,
                    "targets": {
                        fmt: os.fspath(
                            _ensure_confined_output_path(args.output_dir, rel)
                        )
                        for fmt, rel in item.files.items()
                    },
                }
            )
        if args.json_manifest:
            print(json.dumps(manifest, indent=2))
        else:
            print(
                f"DRY RUN: {len(selected)} announcement(s) + 4-note chime "
                f"(voice={voice}, speed={speed}, pa_effect={use_pa_effect}, "
                f"normalize={args.normalize}, "
                f"target_lufs={catalog.defaults.target_lufs}, "
                f"ffmpeg={'found' if ffmpeg_bin else 'missing'})"
            )
            print(
                f"  chime [{catalog.chime.id}]: "
                f"{', '.join(catalog.chime.files.values())}"
            )
            for item in selected:
                flight_tag = item.flight_code or "terminal"
                print(
                    f"  clip [{item.id}] ({item.pool}, w={item.weight}, "
                    f"{flight_tag}): {', '.join(item.files.values())}"
                )
        return 0

    generate_tts = bool(args.kokoro_url or args.kokoro_python)
    generate_chime = bool(args.chime_only or generate_tts)
    if not generate_chime and not args.sync_catalog:
        print(
            "Error: specify --dry-run, --chime-only, --sync-catalog, "
            "--kokoro-url, or --kokoro-python",
            file=sys.stderr,
        )
        return 2

    try:
        if generate_chime:
            chime_wav = _ensure_confined_output_path(
                args.output_dir, catalog.chime.files["wav"]
            )
            write_chime_wav(chime_wav, catalog.chime)
            chime_entries = {"wav": _file_manifest_entry(chime_wav)}

            if ffmpeg_bin is not None:
                for fmt in ("mp3", "m4a"):
                    if fmt in catalog.chime.files:
                        target = _ensure_confined_output_path(
                            args.output_dir, catalog.chime.files[fmt]
                        )
                        encode_with_ffmpeg(
                            ffmpeg_bin=ffmpeg_bin,
                            input_wav=chime_wav,
                            output_path=target,
                            fmt=fmt,
                            defaults=catalog.defaults,
                            sample_rate_hz=catalog.chime.sample_rate_hz,
                            normalize=False,
                            pa_effect=False,
                            timeout_s=args.timeout,
                        )
                        chime_entries[fmt] = _file_manifest_entry(target)
            manifest["chime"] = chime_entries

        if generate_tts and not args.chime_only:
            if ffmpeg_bin is None:
                raise PAAudioError(
                    "ffmpeg is required to normalize and encode MP3/M4A voice clips"
                )
            for item in selected:
                with tempfile.TemporaryDirectory(prefix="pa-tts-") as tmp_dir:
                    raw_wav = Path(tmp_dir) / f"{item.id}.wav"
                    if args.kokoro_url:
                        wav_bytes = synthesize_via_kokoro_http(
                            url=args.kokoro_url,
                            text=item.tts_text,
                            voice=voice,
                            speed=speed,
                            timeout_s=args.timeout,
                        )
                        _atomic_write_bytes(raw_wav, wav_bytes, mode=0o600)
                    else:
                        if args.kokoro_python is None:
                            raise PAAudioError("Missing --kokoro-python path")
                        synthesize_via_kokoro_python(
                            python_bin=args.kokoro_python,
                            text=item.tts_text,
                            voice=voice,
                            speed=speed,
                            output_wav=raw_wav,
                            timeout_s=args.timeout,
                        )
                    clip_files: dict[str, Any] = {}
                    for fmt in ("mp3", "m4a"):
                        out_path = _ensure_confined_output_path(
                            args.output_dir, item.files[fmt]
                        )
                        encode_with_ffmpeg(
                            ffmpeg_bin=ffmpeg_bin,
                            input_wav=raw_wav,
                            output_path=out_path,
                            fmt=fmt,
                            defaults=catalog.defaults,
                            sample_rate_hz=catalog.defaults.sample_rate_hz,
                            normalize=args.normalize,
                            pa_effect=use_pa_effect,
                            timeout_s=args.timeout,
                        )
                        clip_files[fmt] = _file_manifest_entry(out_path)
                    manifest["announcements"].append(
                        {"id": item.id, "files": clip_files}
                    )

        if args.sync_catalog:
            public_dir = args.js_out.resolve().parent
            js_text = render_announcements_js(catalog, public_dir)
            _atomic_write_bytes(args.js_out, js_text.encode("utf-8"), mode=0o644)
            manifest["js_catalog"] = _file_manifest_entry(args.js_out)
    except PAAudioError as exc:
        print(f"Error: {_clean_log_text(str(exc))}", file=sys.stderr)
        return 1

    if args.json_manifest:
        print(json.dumps(manifest, indent=2))
    else:
        print(f"Generated PA assets in {args.output_dir}:")
        for fmt, info in manifest["chime"].items():
            warn = (
                " [WARN > 40KB]"
                if fmt == "wav" and info["bytes"] > CHIME_MAX_WAV_BYTES
                else ""
            )
            print(
                f"  chime.{fmt}: {info['bytes']} bytes (sha256:{info['sha256']}){warn}"
            )
        for clip in manifest["announcements"]:
            for fmt, info in clip["files"].items():
                warn = (
                    f" [WARN > {VOICE_TARGET_MAX_BYTES}B]"
                    if info["bytes"] > VOICE_TARGET_MAX_BYTES
                    else ""
                )
                print(
                    f"  {clip['id']}.{fmt}: {info['bytes']} bytes "
                    f"(sha256:{info['sha256']}){warn}"
                )
        if "js_catalog" in manifest:
            js_info = manifest["js_catalog"]
            print(
                f"  announcements.js: {js_info['bytes']} bytes "
                f"(sha256:{js_info['sha256']})"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
