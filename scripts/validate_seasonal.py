#!/usr/bin/env python3
"""Validate data/seasonal.json and generate/verify public/seasonal.js."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "seasonal.json"
DEFAULT_OUTPUT = REPO_ROOT / "public" / "seasonal.js"
DEFAULT_BASE_SCHEDULE = REPO_ROOT / "data" / "schedule.json"

PAGE_SIZE = 6
BOARD_WIDTHS: dict[str, int] = {
    "flight": 8,
    "dest": 15,
    "gate": 3,
    "status": 12,
}
REQUIRED_TOP_KEYS = {"version", "packSize", "timezonePolicy", "packs"}
ALLOWED_TOP_KEYS = REQUIRED_TOP_KEYS
REQUIRED_PACK_KEYS = {"id", "name", "description", "activation", "window", "flights"}
ALLOWED_PACK_KEYS = REQUIRED_PACK_KEYS
REQUIRED_WINDOW_KEYS = {"startMonth", "startDay", "endMonth", "endDay"}
ALLOWED_ACTIVATIONS = {"date", "opt-in"}
REQUIRED_FLIGHT_KEYS = {"id", "airline", "flight", "dest", "gate", "status"}
OPTIONAL_FLIGHT_KEYS = {"fullDest", "fullStatus", "note"}
ALLOWED_FLIGHT_KEYS = REQUIRED_FLIGHT_KEYS | OPTIONAL_FLIGHT_KEYS
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_DAY_BY_MONTH: dict[int, int] = {
    1: 31,
    2: 29,
    3: 31,
    4: 30,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 31,
}

# Canonical 48 base departure IDs from issue #9 (data/schedule.json) so
# seasonal flight IDs are checked against collisions even before #9 merges.
KNOWN_BASE_FLIGHT_IDS: frozenset[str] = frozenset(
    {
        "idgaf-404-somewhere-else",
        "bye-420-nobody-asked",
        "stfu-69-fuck-off",
        "fafo-666-find-out",
        "cry-247-therapy",
        "gras-101-outside",
        "hr-911-my-office",
        "cc-800-all-employees",
        "pto-000-vacation",
        "ceo-001-record-profits",
        "pay-002-your-raise",
        "rto-005-zoom-at-work",
        "dad-001-the-milk-aisle",
        "ex-013-closure",
        "ily-143-your-moms-house",
        "dm-003-her-inbox",
        "std-069-the-clinic",
        "dna-050-maury-studios",
        "dns-053-localhost",
        "ai-999-my-sources",
        "ram-064-chrome-tab-two",
        "pr-042-production",
        "it-404-the-ticket",
        "cab-500-rollback",
        "oy-018-promised-lan",
        "sea-040-the-red-sea",
        "ark-002-mount-ararat",
        "mohl-008-just-the-tip",
        "ham-001-the-deli",
        "bush-003-mount-sinai",
        "adhd-001-the-kitchen",
        "adhd-002-back-upstairs",
        "adhd-003-the-kitchen",
        "foc-025-one-quick-task",
        "diy-500-hardware-store",
        "bed-030-just-one-video",
        "lmao-007-the-comments",
        "src-001-trust-me-bro",
        "bot-008-your-followers",
        "caps-100-a-calm-debate",
        "fan-001-my-block-list",
        "unf-001-your-big-exit",
        "taco-005-gas-station",
        "gut-911-nearest-toilet",
        "tp-000-last-stall",
        "sht-002-clean-pants",
        "rip-001-my-dignity",
        "uber-050-home",
    }
)


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        obj[key] = value
    return obj


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_printable_ascii(text: str) -> bool:
    return all(32 <= ord(ch) <= 126 for ch in text)


def load_json_strict(path: Path) -> dict[str, Any]:
    """Load JSON while rejecting duplicate keys and non-object roots."""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(data, dict):
        raise TypeError(f"{path}: top-level JSON value must be an object.")
    return data


def load_base_flight_ids(base_schedule_path: Path | None) -> set[str]:
    """Combine known base IDs with any IDs present in a base schedule JSON."""
    base_ids = set(KNOWN_BASE_FLIGHT_IDS)
    if base_schedule_path is not None and base_schedule_path.exists():
        schedule = load_json_strict(base_schedule_path)
        for section in ("departures", "arrivals"):
            entries = schedule.get(section, [])
            if isinstance(entries, list):
                for entry in entries:
                    if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                        base_ids.add(entry["id"])
    return base_ids


def _validate_window(
    window: Any,
    activation: Any,
    loc: str,
    errors: list[str],
) -> None:
    if activation == "opt-in":
        if window is not None:
            errors.append(f"{loc}.window: opt-in packs must set window to null.")
        return

    if not isinstance(window, dict):
        errors.append(f"{loc}.window: date-driven packs must define a window object.")
        return

    keys = set(window.keys())
    missing = sorted(REQUIRED_WINDOW_KEYS - keys)
    unknown = sorted(keys - REQUIRED_WINDOW_KEYS)
    if missing:
        errors.append(f"{loc}.window: missing field(s): {', '.join(missing)}.")
    if unknown:
        errors.append(f"{loc}.window: unknown field(s): {', '.join(unknown)}.")

    for prefix in ("start", "end"):
        month_key = f"{prefix}Month"
        day_key = f"{prefix}Day"
        month = window.get(month_key)
        day = window.get(day_key)
        if not _is_int(month) or month not in MAX_DAY_BY_MONTH:
            errors.append(
                f"{loc}.window.{month_key}: must be an integer between 1 and 12."
            )
            continue
        max_day = MAX_DAY_BY_MONTH[month]
        if not _is_int(day) or day < 1 or day > max_day:
            errors.append(
                f"{loc}.window.{day_key}: must be an integer between 1 and {max_day} "
                f"for month {month}."
            )


def _validate_flight(
    entry: Any,
    loc: str,
    *,
    seen_flight_ids: dict[str, str],
    base_flight_ids: set[str],
    errors: list[str],
) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{loc}: must be a JSON object.")
        return

    keys = set(entry.keys())
    missing = sorted(REQUIRED_FLIGHT_KEYS - keys)
    unknown = sorted(keys - ALLOWED_FLIGHT_KEYS)
    if missing:
        errors.append(f"{loc}: missing required field(s): {', '.join(missing)}.")
    if unknown:
        errors.append(f"{loc}: unknown field(s): {', '.join(unknown)}.")

    flight_id = entry.get("id")
    if not isinstance(flight_id, str) or not flight_id:
        errors.append(f"{loc}.id: must be a non-empty string.")
    else:
        if len(flight_id) > 64 or not SLUG_RE.match(flight_id):
            errors.append(
                f"{loc}.id: {flight_id!r} must be a lowercase ASCII slug "
                "(matching ^[a-z0-9]+(?:-[a-z0-9]+)*$, max 64 chars)."
            )
        elif flight_id in base_flight_ids:
            errors.append(
                f"{loc}.id: {flight_id!r} collides with a base schedule flight ID."
            )
        elif flight_id in seen_flight_ids:
            errors.append(
                f"{loc}.id: duplicate seasonal flight ID {flight_id!r} "
                f"(already defined at {seen_flight_ids[flight_id]})."
            )
        else:
            seen_flight_ids[flight_id] = loc

    airline = entry.get("airline")
    if not isinstance(airline, str) or not airline.strip():
        errors.append(f"{loc}.airline: must be a non-empty string.")
    elif (
        "\u2014" in airline
        or not _is_printable_ascii(airline)
        or airline != airline.strip()
    ):
        errors.append(
            f"{loc}.airline: {airline!r} must be trimmed printable ASCII with no em dashes."
        )

    for field, max_width in BOARD_WIDTHS.items():
        value = entry.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{loc}.{field}: must be a non-empty string.")
            continue
        if value != value.strip():
            errors.append(
                f"{loc}.{field}: {value!r} must not have leading or trailing spaces."
            )
        if "\u2014" in value:
            errors.append(f"{loc}.{field}: em dashes are not allowed.")
        if not _is_printable_ascii(value):
            errors.append(
                f"{loc}.{field}: {value!r} must contain printable ASCII characters only."
            )
        if value != value.upper():
            errors.append(
                f"{loc}.{field}: {value!r} must be uppercase ASCII for board tiles."
            )
        if len(value) > max_width:
            errors.append(
                f"{loc}.{field}: {value!r} is {len(value)} chars, exceeding limit of {max_width}."
            )

    for opt_field in sorted(OPTIONAL_FLIGHT_KEYS):
        if opt_field not in entry:
            continue
        opt_val = entry[opt_field]
        if not isinstance(opt_val, str) or not opt_val.strip():
            errors.append(
                f"{loc}.{opt_field}: must be a non-empty string when present."
            )
            continue
        if opt_val != opt_val.strip():
            errors.append(
                f"{loc}.{opt_field}: must not have leading or trailing spaces."
            )
        if "\u2014" in opt_val:
            errors.append(f"{loc}.{opt_field}: em dashes are not allowed.")
        if not _is_printable_ascii(opt_val):
            errors.append(
                f"{loc}.{opt_field}: {opt_val!r} must contain printable ASCII characters only."
            )


def validate_seasonal(
    data: dict[str, Any],
    *,
    base_flight_ids: set[str] | None = None,
) -> list[str]:
    """Validate seasonal packs JSON and return a list of error messages."""
    errors: list[str] = []
    if base_flight_ids is None:
        base_flight_ids = set(KNOWN_BASE_FLIGHT_IDS)

    if not isinstance(data, dict):
        return ["Top-level seasonal document must be a JSON object."]

    keys = set(data.keys())
    missing = sorted(REQUIRED_TOP_KEYS - keys)
    unknown = sorted(keys - ALLOWED_TOP_KEYS)
    if missing:
        errors.append(f"Top-level missing required key(s): {', '.join(missing)}.")
    if unknown:
        errors.append(f"Top-level unknown key(s): {', '.join(unknown)}.")

    if not _is_int(data.get("version")) or data["version"] < 1:
        errors.append("version: must be a positive integer.")

    if not _is_int(data.get("packSize")) or data["packSize"] != PAGE_SIZE:
        errors.append(f"packSize: must be {PAGE_SIZE}.")

    if data.get("timezonePolicy") != "local":
        errors.append("timezonePolicy: must be 'local'.")

    packs = data.get("packs")
    if not isinstance(packs, list) or len(packs) == 0:
        errors.append("packs: must be a non-empty JSON array.")
        return errors

    seen_pack_ids: dict[str, int] = {}
    seen_flight_ids: dict[str, str] = {}

    for pack_index, pack in enumerate(packs):
        loc = f"packs[{pack_index}]"
        if not isinstance(pack, dict):
            errors.append(f"{loc}: must be a JSON object.")
            continue

        p_keys = set(pack.keys())
        p_missing = sorted(REQUIRED_PACK_KEYS - p_keys)
        p_unknown = sorted(p_keys - ALLOWED_PACK_KEYS)
        if p_missing:
            errors.append(f"{loc}: missing required field(s): {', '.join(p_missing)}.")
        if p_unknown:
            errors.append(f"{loc}: unknown field(s): {', '.join(p_unknown)}.")

        pack_id = pack.get("id")
        if not isinstance(pack_id, str) or not pack_id:
            errors.append(f"{loc}.id: must be a non-empty string.")
        elif len(pack_id) > 64 or not SLUG_RE.match(pack_id):
            errors.append(
                f"{loc}.id: {pack_id!r} must be a lowercase ASCII slug "
                "(matching ^[a-z0-9]+(?:-[a-z0-9]+)*$, max 64 chars)."
            )
        elif pack_id in seen_pack_ids:
            errors.append(
                f"{loc}.id: duplicate pack ID {pack_id!r} "
                f"(already defined at packs[{seen_pack_ids[pack_id]}])."
            )
        else:
            seen_pack_ids[pack_id] = pack_index

        for text_field in ("name", "description"):
            text_val = pack.get(text_field)
            if not isinstance(text_val, str) or not text_val.strip():
                errors.append(f"{loc}.{text_field}: must be a non-empty string.")
            elif (
                text_val != text_val.strip()
                or "\u2014" in text_val
                or not _is_printable_ascii(text_val)
            ):
                errors.append(
                    f"{loc}.{text_field}: must be trimmed printable ASCII with no em dashes."
                )

        activation = pack.get("activation")
        if activation not in ALLOWED_ACTIVATIONS:
            errors.append(
                f"{loc}.activation: must be one of {sorted(ALLOWED_ACTIVATIONS)}."
            )
        else:
            _validate_window(pack.get("window"), activation, loc, errors)

        flights = pack.get("flights")
        if not isinstance(flights, list) or len(flights) == 0:
            errors.append(
                f"{loc}.flights: must be a non-empty array of {PAGE_SIZE}-row pages."
            )
            continue

        if len(flights) % PAGE_SIZE != 0:
            errors.append(
                f"{loc}.flights: count {len(flights)} is not a multiple of {PAGE_SIZE} "
                f"(complete {PAGE_SIZE}-row packs required)."
            )

        for flight_index, flight in enumerate(flights):
            _validate_flight(
                flight,
                f"{loc}.flights[{flight_index}]",
                seen_flight_ids=seen_flight_ids,
                base_flight_ids=base_flight_ids,
                errors=errors,
            )

    return errors


def _canonical_seasonal(data: dict[str, Any]) -> dict[str, Any]:
    def _clean_flight(entry: dict[str, Any]) -> dict[str, str]:
        ordered: dict[str, str] = {
            "id": entry["id"],
            "airline": entry["airline"],
            "flight": entry["flight"],
            "dest": entry["dest"],
            "gate": entry["gate"],
            "status": entry["status"],
        }
        for opt in ("fullDest", "fullStatus", "note"):
            if opt in entry:
                ordered[opt] = entry[opt]
        return ordered

    def _clean_window(window: dict[str, int] | None) -> dict[str, int] | None:
        if window is None:
            return None
        return {
            "startMonth": window["startMonth"],
            "startDay": window["startDay"],
            "endMonth": window["endMonth"],
            "endDay": window["endDay"],
        }

    def _clean_pack(pack: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": pack["id"],
            "name": pack["name"],
            "description": pack["description"],
            "activation": pack["activation"],
            "window": _clean_window(pack["window"]),
            "flights": [_clean_flight(item) for item in pack["flights"]],
        }

    return {
        "version": data["version"],
        "packSize": data["packSize"],
        "timezonePolicy": data["timezonePolicy"],
        "packs": [_clean_pack(pack) for pack in data["packs"]],
    }


def render_seasonal_js(data: dict[str, Any]) -> str:
    """Deterministically render public/seasonal.js from validated seasonal data."""
    canonical = _canonical_seasonal(data)
    payload_json = json.dumps(canonical, indent=2, ensure_ascii=True)
    indented_payload = "\n".join(
        f"  {line}" if idx > 0 else line
        for idx, line in enumerate(payload_json.splitlines())
    )

    script = f"""// GENERATED FILE - DO NOT EDIT DIRECTLY.
// Source: data/seasonal.json
// Regenerate: python3 scripts/validate_seasonal.py --write
(function (root) {{
  'use strict';

  const PAGE_SIZE = 6;
  const ISO_DATE_ONLY_RE = /^(\\d{{4}})-(\\d{{2}})-(\\d{{2}})$/;
  const RAW_DATA = {indented_payload};

  function deepFreeze(value) {{
    if (value === null || typeof value !== 'object') {{
      return value;
    }}
    if (Array.isArray(value)) {{
      for (let i = 0; i < value.length; i += 1) {{
        deepFreeze(value[i]);
      }}
      return Object.freeze(value);
    }}
    const keys = Object.keys(value);
    for (let i = 0; i < keys.length; i += 1) {{
      deepFreeze(value[keys[i]]);
    }}
    return Object.freeze(value);
  }}

  const PACKS = deepFreeze(
    RAW_DATA.packs.map((pack) => ({{
      id: pack.id,
      name: pack.name,
      description: pack.description,
      activation: pack.activation,
      window: pack.window ? {{ ...pack.window }} : null,
      flights: pack.flights.map((flight) => ({{
        ...flight,
        seasonalPackId: pack.id,
      }})),
    }}))
  );

  const PACKS_BY_ID = Object.freeze(
    Object.fromEntries(PACKS.map((pack) => [pack.id, pack]))
  );

  const ALL_FLIGHTS = Object.freeze(
    PACKS.reduce((acc, pack) => acc.concat(pack.flights), [])
  );

  const FLIGHTS_BY_ID = Object.freeze(
    Object.fromEntries(ALL_FLIGHTS.map((flight) => [flight.id, flight]))
  );

  function hasOwn(obj, key) {{
    return Boolean(obj) && Object.prototype.hasOwnProperty.call(obj, key);
  }}

  function isValidCalendarDate(year, month, day) {{
    if (
      !Number.isInteger(year) ||
      !Number.isInteger(month) ||
      !Number.isInteger(day) ||
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > 31
    ) {{
      return false;
    }}
    const probe = new Date(year, month - 1, day, 12, 0, 0, 0);
    return (
      probe.getFullYear() === year &&
      probe.getMonth() === month - 1 &&
      probe.getDate() === day
    );
  }}

  function parseLocalDate(input) {{
    if (input === undefined || input === null) {{
      const now = new Date();
      return Object.freeze({{
        year: now.getFullYear(),
        month: now.getMonth() + 1,
        day: now.getDate(),
      }});
    }}
    if (input instanceof Date) {{
      if (Number.isNaN(input.getTime())) {{
        return null;
      }}
      return Object.freeze({{
        year: input.getFullYear(),
        month: input.getMonth() + 1,
        day: input.getDate(),
      }});
    }}
    if (typeof input === 'string') {{
      const trimmed = input.trim();
      const match = ISO_DATE_ONLY_RE.exec(trimmed);
      if (match) {{
        const year = Number(match[1]);
        const month = Number(match[2]);
        const day = Number(match[3]);
        if (!isValidCalendarDate(year, month, day)) {{
          return null;
        }}
        return Object.freeze({{ year, month, day }});
      }}
      const parsed = new Date(trimmed);
      if (Number.isNaN(parsed.getTime())) {{
        return null;
      }}
      return Object.freeze({{
        year: parsed.getFullYear(),
        month: parsed.getMonth() + 1,
        day: parsed.getDate(),
      }});
    }}
    if (typeof input === 'number' && Number.isFinite(input)) {{
      const parsed = new Date(input);
      if (Number.isNaN(parsed.getTime())) {{
        return null;
      }}
      return Object.freeze({{
        year: parsed.getFullYear(),
        month: parsed.getMonth() + 1,
        day: parsed.getDate(),
      }});
    }}
    if (
      typeof input === 'object' &&
      Number.isInteger(input.year) &&
      Number.isInteger(input.month) &&
      Number.isInteger(input.day)
    ) {{
      if (!isValidCalendarDate(input.year, input.month, input.day)) {{
        return null;
      }}
      return Object.freeze({{
        year: input.year,
        month: input.month,
        day: input.day,
      }});
    }}
    return null;
  }}

  function isWindowActive(win, parts) {{
    if (!win || !parts) {{
      return false;
    }}
    const currentMd = parts.month * 100 + parts.day;
    const startMd = win.startMonth * 100 + win.startDay;
    const endMd = win.endMonth * 100 + win.endDay;
    if (startMd <= endMd) {{
      return currentMd >= startMd && currentMd <= endMd;
    }}
    return currentMd >= startMd || currentMd <= endMd;
  }}

  function normalizePackIdSet(ids) {{
    const set = new Set();
    if (!Array.isArray(ids)) {{
      return set;
    }}
    for (let i = 0; i < ids.length; i += 1) {{
      const candidate = ids[i];
      if (typeof candidate === 'string' && hasOwn(PACKS_BY_ID, candidate)) {{
        set.add(candidate);
      }}
    }}
    return set;
  }}

  function getActivePacks(date, options) {{
    const opts = options && typeof options === 'object' ? options : {{}};
    if (Array.isArray(opts.onlyPackIds)) {{
      const allowed = normalizePackIdSet(opts.onlyPackIds);
      return PACKS.filter((pack) => allowed.has(pack.id));
    }}

    const includeSet = normalizePackIdSet(opts.includePackIds);
    const disableAuto = Boolean(opts.disableAuto);
    const effectiveDate = opts.previewDate !== undefined ? opts.previewDate : date;
    const parts = disableAuto ? null : parseLocalDate(effectiveDate);

    const active = [];
    for (let i = 0; i < PACKS.length; i += 1) {{
      const pack = PACKS[i];
      const autoActive =
        !disableAuto &&
        pack.activation === 'date' &&
        isWindowActive(pack.window, parts);
      if (autoActive || includeSet.has(pack.id)) {{
        active.push(pack);
      }}
    }}
    return active;
  }}

  function toBoardRow(flight) {{
    return [flight.flight, flight.dest, flight.gate, flight.status];
  }}

  function mergeSchedule(baseDepartures, date, options) {{
    const base = Array.isArray(baseDepartures) ? baseDepartures.slice() : [];
    const activePacks = getActivePacks(date, options);
    if (activePacks.length === 0) {{
      return base;
    }}

    const legacyTupleMode = base.length > 0 && Array.isArray(base[0]);
    const existingIds = new Set();
    if (!legacyTupleMode) {{
      for (let i = 0; i < base.length; i += 1) {{
        const item = base[i];
        if (item && typeof item === 'object' && typeof item.id === 'string') {{
          existingIds.add(item.id);
        }}
      }}
    }}

    // Keep the entire base schedule (including opening page indices 0-5)
    // intact and append complete 6-row seasonal packs after it.
    const merged = base.slice();
    for (let i = 0; i < activePacks.length; i += 1) {{
      const pack = activePacks[i];
      if (!legacyTupleMode) {{
        const collides = pack.flights.some((flight) => existingIds.has(flight.id));
        if (collides) {{
          continue;
        }}
      }}
      for (let j = 0; j < pack.flights.length; j += 1) {{
        const flight = pack.flights[j];
        if (legacyTupleMode) {{
          merged.push(toBoardRow(flight));
        }} else {{
          merged.push(flight);
          existingIds.add(flight.id);
        }}
      }}
    }}
    return merged;
  }}

  function findFlightById(id, baseFlights) {{
    if (typeof id !== 'string' || id.length === 0) {{
      return null;
    }}
    if (hasOwn(FLIGHTS_BY_ID, id)) {{
      return FLIGHTS_BY_ID[id];
    }}
    if (Array.isArray(baseFlights)) {{
      for (let i = 0; i < baseFlights.length; i += 1) {{
        const entry = baseFlights[i];
        if (entry && typeof entry === 'object' && entry.id === id) {{
          return entry;
        }}
      }}
      return null;
    }}
    if (baseFlights && typeof baseFlights === 'object' && hasOwn(baseFlights, id)) {{
      return baseFlights[id];
    }}
    return null;
  }}

  function getPackById(packId) {{
    if (typeof packId !== 'string' || !hasOwn(PACKS_BY_ID, packId)) {{
      return null;
    }}
    return PACKS_BY_ID[packId];
  }}

  function getPackForFlightId(flightId) {{
    const flight = findFlightById(flightId);
    if (!flight || !hasOwn(PACKS_BY_ID, flight.seasonalPackId)) {{
      return null;
    }}
    return PACKS_BY_ID[flight.seasonalPackId];
  }}

  function splitPackParam(raw) {{
    if (typeof raw !== 'string') {{
      return [];
    }}
    return raw
      .split(',')
      .map((item) => item.trim().toLowerCase())
      .filter((item) => item.length > 0 && hasOwn(PACKS_BY_ID, item));
  }}

  function resolvePreviewOptions(searchString) {{
    const raw =
      typeof searchString === 'string'
        ? searchString
        : root && root.location && typeof root.location.search === 'string'
          ? root.location.search
          : '';
    const params = new URLSearchParams(raw.startsWith('?') ? raw.slice(1) : raw);
    const result = {{}};

    const seasonalParam = params.get('seasonal');
    if (seasonalParam !== null) {{
      const normalized = seasonalParam.trim().toLowerCase();
      if (normalized === 'off' || normalized === 'none') {{
        result.disableAuto = true;
      }} else {{
        const onlyIds = splitPackParam(normalized);
        if (onlyIds.length > 0) {{
          result.onlyPackIds = onlyIds;
        }}
      }}
    }}

    const packParam = params.get('seasonalPack');
    if (packParam !== null && !result.disableAuto) {{
      const onlyIds = splitPackParam(packParam);
      if (onlyIds.length > 0) {{
        result.onlyPackIds = onlyIds;
      }}
    }}

    const optInParam = params.get('seasonalOptIn');
    if (optInParam !== null) {{
      const includeIds = splitPackParam(optInParam);
      if (includeIds.length > 0) {{
        result.includePackIds = includeIds;
      }}
    }}

    const dateParam = params.get('seasonalDate');
    if (dateParam !== null) {{
      const trimmedDate = dateParam.trim();
      if (ISO_DATE_ONLY_RE.test(trimmedDate) && parseLocalDate(trimmedDate)) {{
        result.previewDate = trimmedDate;
      }}
    }}

    return Object.freeze(result);
  }}

  const IDGAFSeasonal = Object.freeze({{
    VERSION: RAW_DATA.version,
    PAGE_SIZE,
    TIMEZONE_POLICY: RAW_DATA.timezonePolicy,
    PACKS,
    PACKS_BY_ID,
    ALL_FLIGHTS,
    FLIGHTS_BY_ID,
    parseLocalDate,
    getActivePacks,
    mergeSchedule,
    findFlightById,
    getPackById,
    getPackForFlightId,
    resolvePreviewOptions,
  }});

  if (root && typeof root === 'object') {{
    root.IDGAFSeasonal = IDGAFSeasonal;
  }}
  if (typeof module !== 'undefined' && module.exports) {{
    module.exports = IDGAFSeasonal;
  }}
}})(typeof window !== 'undefined' ? window : globalThis);
"""
    if "\u2014" in script:
        raise ValueError("Rendered seasonal.js must not contain em dashes.")
    return script


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate data/seasonal.json and generate/verify public/seasonal.js."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to seasonal packs JSON (default: data/seasonal.json).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path to generated JS module (default: public/seasonal.js).",
    )
    parser.add_argument(
        "--base-schedule",
        type=Path,
        default=DEFAULT_BASE_SCHEDULE,
        help="Optional path to base data/schedule.json for extra ID collision checking.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help="Validate JSON and fail non-zero if public/seasonal.js is missing or drifted.",
    )
    mode.add_argument(
        "--write",
        action="store_true",
        help="Validate JSON and write public/seasonal.js deterministically.",
    )
    mode.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate seasonal JSON only without reading or writing public/seasonal.js.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        data = load_json_strict(args.input)
        base_flight_ids = load_base_flight_ids(args.base_schedule)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: failed to load input: {exc}", file=sys.stderr)
        return 1

    errors = validate_seasonal(data, base_flight_ids=base_flight_ids)
    if errors:
        print(
            f"ERROR: seasonal validation failed ({len(errors)} error(s)):",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    total_flights = sum(len(pack["flights"]) for pack in data["packs"])
    if args.validate_only:
        print(
            f"OK: {args.input} valid "
            f"({len(data['packs'])} packs, {total_flights} seasonal flights)."
        )
        return 0

    rendered = render_seasonal_js(data)

    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(
            f"WROTE: {args.output} from {args.input} "
            f"({len(data['packs'])} packs, {total_flights} seasonal flights)."
        )
        return 0

    # Default and --check both verify zero drift without mutating files.
    if not args.output.exists():
        print(
            f"DRIFT: {args.output} does not exist. "
            "Run: python3 scripts/validate_seasonal.py --write",
            file=sys.stderr,
        )
        return 1

    actual = args.output.read_text(encoding="utf-8")
    if actual != rendered:
        diff = "".join(
            difflib.unified_diff(
                actual.splitlines(keepends=True),
                rendered.splitlines(keepends=True),
                fromfile=str(args.output),
                tofile=f"{args.output} (expected from {args.input})",
                n=2,
            )
        )
        print(
            f"DRIFT: {args.output} is out of date with {args.input}. "
            "Run: python3 scripts/validate_seasonal.py --write",
            file=sys.stderr,
        )
        if diff:
            print(diff[:4000], file=sys.stderr)
        return 1

    print(
        f"OK: {args.output} matches {args.input} "
        f"({len(data['packs'])} packs, {total_flights} seasonal flights)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
