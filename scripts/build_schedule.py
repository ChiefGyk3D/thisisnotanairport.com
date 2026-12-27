#!/usr/bin/env python3
"""Validate data/schedule.json and deterministically generate public/flights.js."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "schedule.json"
DEFAULT_OUTPUT = REPO_ROOT / "public" / "flights.js"

PAGE_SIZE = 6
BOARD_WIDTHS: dict[str, int] = {
    "flight": 8,
    "dest": 15,
    "gate": 3,
    "status": 12,
}
REQUIRED_TOP_KEYS = {"version", "seconds", "exitUrl", "departures", "arrivals"}
ALLOWED_TOP_KEYS = REQUIRED_TOP_KEYS | {"announcements"}
REQUIRED_FLIGHT_KEYS = {"id", "airline", "flight", "dest", "gate", "status"}
OPTIONAL_FLIGHT_KEYS = {"fullDest", "fullStatus", "note"}
ALLOWED_FLIGHT_KEYS = REQUIRED_FLIGHT_KEYS | OPTIONAL_FLIGHT_KEYS
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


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


def load_schedule(path: Path) -> dict[str, Any]:
    """Load schedule JSON while rejecting duplicate keys and invalid JSON."""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(data, dict):
        raise TypeError("Top-level schedule document must be a JSON object.")
    return data


def _validate_flight_list(
    entries: Any,
    section: str,
    *,
    allow_empty: bool,
    seen_ids: dict[str, str],
    errors: list[str],
) -> None:
    if not isinstance(entries, list):
        errors.append(f"{section}: must be a JSON array.")
        return

    if not allow_empty and len(entries) == 0:
        errors.append(
            f"{section}: must contain at least one page ({PAGE_SIZE} flights)."
        )
        return

    if len(entries) % PAGE_SIZE != 0:
        errors.append(
            f"{section}: count {len(entries)} is not a multiple of {PAGE_SIZE} "
            f"(complete {PAGE_SIZE}-row pages required)."
        )

    for index, entry in enumerate(entries):
        loc = f"{section}[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{loc}: must be a JSON object.")
            continue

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
            elif flight_id in seen_ids:
                errors.append(
                    f"{loc}.id: duplicate flight ID {flight_id!r} "
                    f"(already defined at {seen_ids[flight_id]})."
                )
            else:
                seen_ids[flight_id] = loc

        airline = entry.get("airline")
        if not isinstance(airline, str) or not airline.strip():
            errors.append(f"{loc}.airline: must be a non-empty string.")
        elif not _is_printable_ascii(airline) or airline != airline.strip():
            errors.append(
                f"{loc}.airline: {airline!r} must be trimmed printable ASCII."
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
            if "\u2014" in opt_val:
                errors.append(f"{loc}.{opt_field}: em dashes are not allowed.")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in opt_val):
                errors.append(f"{loc}.{opt_field}: control characters are not allowed.")


def validate_schedule(data: dict[str, Any]) -> list[str]:
    """Validate canonical schedule data and return a list of error strings."""
    errors: list[str] = []

    if not isinstance(data, dict):
        return ["Top-level schedule document must be a JSON object."]

    keys = set(data.keys())
    missing = sorted(REQUIRED_TOP_KEYS - keys)
    unknown = sorted(keys - ALLOWED_TOP_KEYS)
    if missing:
        errors.append(f"Top-level missing required key(s): {', '.join(missing)}.")
    if unknown:
        errors.append(f"Top-level unknown key(s): {', '.join(unknown)}.")

    if not _is_positive_int(data.get("version")):
        errors.append("version: must be a positive integer.")

    if not _is_positive_int(data.get("seconds")):
        errors.append("seconds: must be a positive integer.")

    exit_url = data.get("exitUrl")
    if (
        not isinstance(exit_url, str)
        or not exit_url.startswith("https://")
        or any(ch.isspace() for ch in exit_url)
        or not _is_printable_ascii(exit_url)
    ):
        errors.append("exitUrl: must be a valid https:// ASCII URL with no whitespace.")

    seen_ids: dict[str, str] = {}
    if "departures" in data:
        _validate_flight_list(
            data["departures"],
            "departures",
            allow_empty=False,
            seen_ids=seen_ids,
            errors=errors,
        )
    if "arrivals" in data:
        _validate_flight_list(
            data["arrivals"],
            "arrivals",
            allow_empty=True,
            seen_ids=seen_ids,
            errors=errors,
        )

    if "announcements" in data:
        announcements = data["announcements"]
        if not isinstance(announcements, list):
            errors.append("announcements: must be a JSON array.")
        else:
            seen_ann_ids: dict[str, int] = {}
            for idx, item in enumerate(announcements):
                loc = f"announcements[{idx}]"
                if not isinstance(item, dict):
                    errors.append(f"{loc}: must be a JSON object.")
                    continue
                ann_id = item.get("id")
                if not isinstance(ann_id, str) or not SLUG_RE.match(ann_id):
                    errors.append(f"{loc}.id: must be a lowercase ASCII slug.")
                elif ann_id in seen_ann_ids:
                    errors.append(
                        f"{loc}.id: duplicate announcement ID {ann_id!r} "
                        f"(already defined at announcements[{seen_ann_ids[ann_id]}])."
                    )
                else:
                    seen_ann_ids[ann_id] = idx
                flight_ref = item.get("flightId")
                if flight_ref is not None and (
                    not isinstance(flight_ref, str) or flight_ref not in seen_ids
                ):
                    errors.append(
                        f"{loc}.flightId: {flight_ref!r} does not match any departure or arrival ID."
                    )

    return errors


def _canonical_schedule(data: dict[str, Any]) -> dict[str, Any]:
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

    return {
        "version": data["version"],
        "seconds": data["seconds"],
        "exitUrl": data["exitUrl"],
        "departures": [_clean_flight(item) for item in data["departures"]],
        "arrivals": [_clean_flight(item) for item in data["arrivals"]],
        "announcements": data.get("announcements", []),
    }


def render_flights_js(data: dict[str, Any]) -> str:
    """Deterministically render public/flights.js from validated schedule data."""
    canonical = _canonical_schedule(data)
    exit_url_js = json.dumps(canonical["exitUrl"], ensure_ascii=True)
    # Match single-quoted JS string style for EXIT_URL while keeping escaping safe.
    if "'" not in canonical["exitUrl"] and "\\" not in canonical["exitUrl"]:
        exit_url_js = f"'{canonical['exitUrl']}'"
    schedule_json = json.dumps(canonical, indent=2, ensure_ascii=True)

    lines = [
        "// GENERATED FILE - DO NOT EDIT DIRECTLY.",
        "// Source: data/schedule.json",
        "// Regenerate: python3 scripts/build_schedule.py",
        f"const EXIT_URL = {exit_url_js};",
        f"const SECONDS = {canonical['seconds']};",
        f"const SCHEDULE = {schedule_json};",
        "const FLIGHTS_BY_ID = Object.freeze(",
        "  Object.fromEntries(",
        "    [...SCHEDULE.departures, ...SCHEDULE.arrivals].map((entry) => [",
        "      entry.id,",
        "      Object.freeze({ ...entry }),",
        "    ])",
        "  )",
        ");",
        "const flights = SCHEDULE.departures.map((entry) => [",
        "  entry.flight,",
        "  entry.dest,",
        "  entry.gate,",
        "  entry.status,",
        "]);",
    ]
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate data/schedule.json and build public/flights.js."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to canonical schedule JSON (default: data/schedule.json).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path to generated JS bundle (default: public/flights.js).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Fail non-zero if the output JS file is missing or drifted from the JSON source.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the input JSON only without reading or writing the output JS file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        data = load_schedule(args.input)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: failed to load {args.input}: {exc}", file=sys.stderr)
        return 1

    errors = validate_schedule(data)
    if errors:
        print(
            f"ERROR: schedule validation failed ({len(errors)} error(s)):",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if args.validate_only:
        print(
            f"OK: {args.input} valid "
            f"({len(data['departures'])} departures, {len(data['arrivals'])} arrivals)."
        )
        return 0

    rendered = render_flights_js(data)

    if args.check:
        if not args.output.exists():
            print(
                f"DRIFT: {args.output} does not exist. Run: python3 scripts/build_schedule.py",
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
                "Run: python3 scripts/build_schedule.py",
                file=sys.stderr,
            )
            if diff:
                print(diff[:4000], file=sys.stderr)
            return 1
        print(
            f"OK: {args.output} matches {args.input} "
            f"({len(data['departures'])} departures, {len(data['arrivals'])} arrivals)."
        )
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(
        f"WROTE: {args.output} from {args.input} "
        f"({len(data['departures'])} departures, {len(data['arrivals'])} arrivals)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
