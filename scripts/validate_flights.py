#!/usr/bin/env python3
"""Static validator for public/flights.js board capacity and field rules."""

from __future__ import annotations

import argparse
import json
import math
import os
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

ROWS_PER_PAGE: Final[int] = 6
FIELD_SPECS: Final[tuple[tuple[str, int], ...]] = (
    ("flight", 8),
    ("destination", 15),
    ("gate", 3),
    ("status", 12),
)
MIN_SECONDS: Final[float] = 1.0
MAX_SECONDS: Final[float] = 20.0
ALLOWED_DECLARATIONS: Final[frozenset[str]] = frozenset(
    {"EXIT_URL", "SECONDS", "flights"}
)
MAX_FILE_BYTES: Final[int] = 1_048_576
MAX_NESTING_DEPTH: Final[int] = 4
MAX_GENERATED_JSON_DEPTH: Final[int] = 16
MAX_NUMBER_CHARS: Final[int] = 32
DEFAULT_FLIGHTS_PATH: Final[Path] = Path("public/flights.js")


class FlightsParseError(ValueError):
    """Raised when flights.js cannot be safely parsed into a flights array."""


@dataclass(frozen=True)
class _Token:
    kind: str
    value: object
    line: int


_SIMPLE_ESCAPES: Final[dict[str, str]] = {
    "'": "'",
    '"': '"',
    "\\": "\\",
    "/": "/",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "b": "\b",
    "f": "\f",
    "v": "\v",
}
_HEX_DIGITS: Final[str] = "0123456789abcdefABCDEF"
_ASCII_DIGITS: Final[str] = "0123456789"


def _safe_repr(value: str, limit: int = 80) -> str:
    """Escape untrusted text into a single-line JSON string for logs."""
    escaped = json.dumps(value, ensure_ascii=True)
    if len(escaped) > limit:
        return escaped[: limit - 4] + '..."'
    return escaped


def _utf16_len(value: str) -> int:
    """Return JavaScript UTF-16 code-unit length for a string."""
    return len(value.encode("utf-16-le")) // 2


def _read_regular_file_utf8(path: Path) -> str:
    """Read a regular UTF-8 file safely with no-follow and a hard byte cap."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise FlightsParseError(f"{path} is not a regular file")
        if st.st_size > MAX_FILE_BYTES:
            raise FlightsParseError(
                f"{path} exceeds max size of {MAX_FILE_BYTES} bytes"
            )
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            raw = handle.read(MAX_FILE_BYTES + 1)
    finally:
        if fd != -1:
            os.close(fd)

    if len(raw) > MAX_FILE_BYTES:
        raise FlightsParseError(f"{path} exceeds max size of {MAX_FILE_BYTES} bytes")
    if b"\x00" in raw:
        raise FlightsParseError(f"{path} contains NUL byte(s)")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FlightsParseError(f"{path} is not valid UTF-8: {exc}") from exc


def _read_js_string(source: str, start: int, line: int) -> tuple[str, int, int]:
    """Read a single- or double-quoted JS string literal starting at start."""
    quote = source[start]
    i = start + 1
    n = len(source)
    chars: list[str] = []

    while i < n:
        ch = source[i]
        if ch == quote:
            return "".join(chars), i + 1, line
        if ch in ("\n", "\r"):
            raise FlightsParseError(f"Line {line}: unterminated string literal")
        if ch == "\\":
            i += 1
            if i >= n:
                raise FlightsParseError(f"Line {line}: unterminated escape sequence")
            esc = source[i]
            if esc == "0":
                if i + 1 < n and source[i + 1] in _ASCII_DIGITS:
                    raise FlightsParseError(
                        f"Line {line}: legacy octal/decimal escape sequence "
                        f"'\\0{source[i + 1]}' is not allowed"
                    )
                chars.append("\0")
                i += 1
            elif esc in "123456789":
                raise FlightsParseError(
                    f"Line {line}: legacy octal/decimal escape sequence "
                    f"'\\{esc}' is not allowed"
                )
            elif esc in _SIMPLE_ESCAPES:
                chars.append(_SIMPLE_ESCAPES[esc])
                i += 1
            elif esc == "x":
                hex_part = source[i + 1 : i + 3]
                if len(hex_part) != 2 or not all(c in _HEX_DIGITS for c in hex_part):
                    raise FlightsParseError(f"Line {line}: invalid \\x escape sequence")
                chars.append(chr(int(hex_part, 16)))
                i += 3
            elif esc == "u":
                if i + 1 < n and source[i + 1] == "{":
                    end_brace = source.find("}", i + 2)
                    if end_brace == -1:
                        raise FlightsParseError(
                            f"Line {line}: unterminated \\u{{...}} escape"
                        )
                    hex_part = source[i + 2 : end_brace]
                    if not hex_part or not all(c in _HEX_DIGITS for c in hex_part):
                        raise FlightsParseError(
                            f"Line {line}: invalid \\u{{...}} escape"
                        )
                    codepoint = int(hex_part, 16)
                    if codepoint > 0x10FFFF or 0xD800 <= codepoint <= 0xDFFF:
                        raise FlightsParseError(
                            f"Line {line}: Unicode codepoint out of range"
                        )
                    chars.append(chr(codepoint))
                    i = end_brace + 1
                else:
                    hex_part = source[i + 1 : i + 5]
                    if len(hex_part) != 4 or not all(
                        c in _HEX_DIGITS for c in hex_part
                    ):
                        raise FlightsParseError(
                            f"Line {line}: invalid \\u escape sequence"
                        )
                    codepoint = int(hex_part, 16)
                    if 0xD800 <= codepoint <= 0xDFFF:
                        raise FlightsParseError(
                            f"Line {line}: lone UTF-16 surrogate escape is not allowed"
                        )
                    chars.append(chr(codepoint))
                    i += 5
            elif esc == "\n":
                line += 1
                i += 1
            elif esc == "\r":
                line += 1
                i += 2 if i + 1 < n and source[i + 1] == "\n" else 1
            else:
                raise FlightsParseError(
                    f"Line {line}: unsupported escape sequence '\\{esc}'"
                )
            continue
        chars.append(ch)
        i += 1

    raise FlightsParseError(f"Line {line}: unterminated string literal")


def _is_ident_start(ch: str) -> bool:
    return ("a" <= ch <= "z") or ("A" <= ch <= "Z") or ch in ("_", "$")


def _is_ident_part(ch: str) -> bool:
    return _is_ident_start(ch) or ("0" <= ch <= "9")


def _tokenize_js(source: str) -> list[_Token]:
    """Tokenize declaration-only JS source while stripping comments."""
    tokens: list[_Token] = []
    i = 0
    n = len(source)
    line = 1

    while i < n:
        ch = source[i]
        if ch in (" ", "\t", "\r", "\f", "\v"):
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch == "/":
            if i + 1 < n and source[i + 1] == "/":
                i += 2
                while i < n and source[i] != "\n":
                    i += 1
                continue
            if i + 1 < n and source[i + 1] == "*":
                start_line = line
                i += 2
                closed = False
                while i + 1 < n:
                    if source[i] == "*" and source[i + 1] == "/":
                        i += 2
                        closed = True
                        break
                    if source[i] == "\n":
                        line += 1
                    i += 1
                if not closed:
                    raise FlightsParseError(
                        f"Line {start_line}: unterminated block comment"
                    )
                continue
            raise FlightsParseError(
                f"Line {line}: unexpected '/' outside comment "
                "(regex literals and division are not supported)"
            )
        if ch == "`":
            raise FlightsParseError(
                f"Line {line}: template literals ('`') are not supported"
            )
        if ch in ("'", '"'):
            text, i, line = _read_js_string(source, i, line)
            tokens.append(_Token("STRING", text, line))
            continue
        if _is_ident_start(ch):
            start = i
            i += 1
            while i < n and _is_ident_part(source[i]):
                i += 1
            tokens.append(_Token("IDENT", source[start:i], line))
            continue
        if ch in _ASCII_DIGITS or (
            ch == "-" and i + 1 < n and source[i + 1] in _ASCII_DIGITS
        ):
            start = i
            i += 1
            has_dot = False
            while i < n and (
                source[i] in _ASCII_DIGITS or (source[i] == "." and not has_dot)
            ):
                if source[i] == ".":
                    has_dot = True
                i += 1
            raw_num = source[start:i]
            if len(raw_num) > MAX_NUMBER_CHARS:
                raise FlightsParseError(
                    f"Line {line}: numeric literal exceeds max length "
                    f"of {MAX_NUMBER_CHARS} characters"
                )
            if raw_num.endswith("."):
                raise FlightsParseError(
                    f"Line {line}: invalid numeric literal {raw_num!r}"
                )
            unsigned = raw_num.removeprefix("-")
            if (
                len(unsigned) > 1
                and unsigned[0] == "0"
                and unsigned[1] in _ASCII_DIGITS
            ):
                raise FlightsParseError(
                    f"Line {line}: leading-zero numeric literal {raw_num!r} "
                    "is not allowed"
                )
            if i < n and (_is_ident_start(source[i]) or source[i] == "."):
                raise FlightsParseError(
                    f"Line {line}: invalid numeric literal starting with {raw_num!r}"
                )
            try:
                num_val: int | float = float(raw_num) if has_dot else int(raw_num)
            except ValueError as exc:
                raise FlightsParseError(
                    f"Line {line}: invalid numeric literal {raw_num!r}"
                ) from exc
            if isinstance(num_val, float) and not math.isfinite(num_val):
                raise FlightsParseError(
                    f"Line {line}: non-finite numeric literal {raw_num!r}"
                )
            tokens.append(_Token("NUMBER", num_val, line))
            continue
        if ch in "[]=,;":
            tokens.append(_Token("PUNCT", ch, line))
            i += 1
            continue
        raise FlightsParseError(f"Line {line}: unexpected character {ch!r}")

    return tokens


def _parse_js_value(tokens: list[_Token], pos: int, depth: int) -> tuple[object, int]:
    """Parse a literal JS value (array, string, number, bool, null) safely."""
    if depth > MAX_NESTING_DEPTH:
        line = tokens[pos].line if pos < len(tokens) else 0
        raise FlightsParseError(
            f"Line {line}: nesting depth exceeds max of {MAX_NESTING_DEPTH}"
        )
    if pos >= len(tokens):
        raise FlightsParseError("Unexpected end of file while parsing value")

    tok = tokens[pos]
    if tok.kind == "STRING":
        return tok.value, pos + 1
    if tok.kind == "NUMBER":
        return tok.value, pos + 1
    if tok.kind == "IDENT":
        if tok.value == "true":
            return True, pos + 1
        if tok.value == "false":
            return False, pos + 1
        if tok.value == "null":
            return None, pos + 1
        raise FlightsParseError(
            f"Line {tok.line}: unsupported identifier {tok.value!r} in value"
        )
    if tok.kind == "PUNCT" and tok.value == "[":
        return _parse_js_array(tokens, pos, depth)

    raise FlightsParseError(f"Line {tok.line}: unexpected token {tok.value!r} in value")


def _parse_js_array(
    tokens: list[_Token], pos: int, depth: int
) -> tuple[list[object], int]:
    """Parse a JS array literal starting at '['."""
    if pos >= len(tokens) or tokens[pos].kind != "PUNCT" or tokens[pos].value != "[":
        line = tokens[pos].line if pos < len(tokens) else 0
        raise FlightsParseError(f"Line {line}: expected '[' to start array")

    items: list[object] = []
    pos += 1

    while pos < len(tokens):
        tok = tokens[pos]
        if tok.kind == "PUNCT" and tok.value == "]":
            return items, pos + 1
        if tok.kind == "PUNCT" and tok.value == ",":
            raise FlightsParseError(
                f"Line {tok.line}: unexpected empty array slot before ','"
            )
        value, pos = _parse_js_value(tokens, pos, depth + 1)
        items.append(value)

        if pos >= len(tokens):
            raise FlightsParseError("Unexpected end of file inside array literal")
        sep = tokens[pos]
        if sep.kind == "PUNCT" and sep.value == ",":
            pos += 1
            continue
        if sep.kind == "PUNCT" and sep.value == "]":
            return items, pos + 1
        raise FlightsParseError(
            f"Line {sep.line}: expected ',' or ']' in array literal, got {sep.value!r}"
        )

    raise FlightsParseError("Unexpected end of file before closing ']'")


_GENERATED_HEADER_PREFIX: Final[str] = (
    "// GENERATED FILE - DO NOT EDIT DIRECTLY.\n"
    "// Source: data/schedule.json\n"
    "// Regenerate: python3 scripts/build_schedule.py\n"
)
_GENERATED_TAIL: Final[str] = (
    ";\n"
    "const FLIGHTS_BY_ID = Object.freeze(\n"
    "  Object.fromEntries(\n"
    "    [...SCHEDULE.departures, ...SCHEDULE.arrivals].map((entry) => [\n"
    "      entry.id,\n"
    "      Object.freeze({ ...entry }),\n"
    "    ])\n"
    "  )\n"
    ");\n"
    "const flights = SCHEDULE.departures.map((entry) => [\n"
    "  entry.flight,\n"
    "  entry.dest,\n"
    "  entry.gate,\n"
    "  entry.status,\n"
    "]);\n"
)


def _reject_duplicate_json_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, val in pairs:
        if key in out:
            raise FlightsParseError(f"Duplicate JSON key {key!r} in SCHEDULE")
        out[key] = val
    return out


def _reject_json_constant(token: str) -> object:
    raise FlightsParseError(f"Non-standard JSON constant {token!r} in SCHEDULE")


def _check_json_nesting_depth(
    raw: str, max_depth: int = MAX_GENERATED_JSON_DEPTH
) -> None:
    """Enforce a hard bracket/brace nesting ceiling before calling json.loads."""
    depth = 0
    in_string = False
    escaped = False
    for ch in raw:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in "{[":
            depth += 1
            if depth > max_depth:
                raise FlightsParseError(
                    f"SCHEDULE JSON nesting depth exceeds max of {max_depth}"
                )
        elif ch in "}]":
            depth = max(0, depth - 1)


def _parse_generated_schedule_config(source: str) -> dict[str, object] | None:
    """Parse canonical generated public/flights.js emitted by build_schedule.py."""
    if not source.startswith(_GENERATED_HEADER_PREFIX):
        return None
    marker = "const SCHEDULE = "
    sched_pos = source.find(marker)
    if sched_pos == -1 or not source.endswith(_GENERATED_TAIL):
        raise FlightsParseError(
            "Generated flights.js does not match canonical build_schedule.py format"
        )
    preamble = source[:sched_pos]
    schedule_json = source[sched_pos + len(marker) : -len(_GENERATED_TAIL)]
    preamble_tokens = _tokenize_js(preamble)
    preamble_decls: dict[str, object] = {}
    pos = 0
    total = len(preamble_tokens)
    while pos < total:
        kw_tok = preamble_tokens[pos]
        if kw_tok.kind != "IDENT" or kw_tok.value != "const":
            raise FlightsParseError(
                f"Line {kw_tok.line}: unexpected token {kw_tok.value!r} in generated header"
            )
        pos += 1
        if pos >= total or preamble_tokens[pos].kind != "IDENT":
            raise FlightsParseError("Expected declaration name in generated header")
        name = str(preamble_tokens[pos].value)
        if name not in ("EXIT_URL", "SECONDS") or name in preamble_decls:
            raise FlightsParseError(
                f"Unexpected or duplicate declaration {name!r} in generated header"
            )
        pos += 1
        if (
            pos >= total
            or preamble_tokens[pos].kind != "PUNCT"
            or preamble_tokens[pos].value != "="
        ):
            raise FlightsParseError(f"Expected '=' after {name!r} in generated header")
        pos += 1
        value, pos = _parse_js_value(preamble_tokens, pos, depth=0)
        preamble_decls[name] = value
        if (
            pos < total
            and preamble_tokens[pos].kind == "PUNCT"
            and preamble_tokens[pos].value == ";"
        ):
            pos += 1
    if "EXIT_URL" not in preamble_decls or "SECONDS" not in preamble_decls:
        raise FlightsParseError(
            "Generated flights.js must declare EXIT_URL and SECONDS before SCHEDULE"
        )

    _check_json_nesting_depth(schedule_json)
    try:
        schedule = json.loads(
            schedule_json,
            object_pairs_hook=_reject_duplicate_json_keys,
            parse_constant=_reject_json_constant,
        )
    except (json.JSONDecodeError, RecursionError) as exc:
        raise FlightsParseError(f"Invalid JSON in SCHEDULE declaration: {exc}") from exc

    if not isinstance(schedule, dict):
        raise FlightsParseError("SCHEDULE must be a JSON object")
    if schedule.get("exitUrl") != preamble_decls["EXIT_URL"]:
        raise FlightsParseError("EXIT_URL does not match SCHEDULE.exitUrl")
    if schedule.get("seconds") != preamble_decls["SECONDS"]:
        raise FlightsParseError("SECONDS does not match SCHEDULE.seconds")

    departures = schedule.get("departures")
    if not isinstance(departures, list):
        raise FlightsParseError("SCHEDULE.departures must be an array")

    flights_rows: list[object] = []
    for idx, entry in enumerate(departures, start=1):
        if not isinstance(entry, dict):
            raise FlightsParseError(
                f"SCHEDULE.departures[{idx}] must be an object, got {type(entry).__name__}"
            )
        flights_rows.append(
            [
                entry.get("flight"),
                entry.get("dest"),
                entry.get("gate"),
                entry.get("status"),
            ]
        )

    return {
        "EXIT_URL": preamble_decls["EXIT_URL"],
        "SECONDS": preamble_decls["SECONDS"],
        "flights": flights_rows,
    }


def parse_flights_config(source: str) -> dict[str, object]:
    """Parse declaration-only flights.js source into a validated config mapping."""
    generated = _parse_generated_schedule_config(source)
    if generated is not None:
        return generated
    tokens = _tokenize_js(source)
    declarations: dict[str, object] = {}
    pos = 0
    total = len(tokens)

    while pos < total:
        kw_tok = tokens[pos]
        if kw_tok.kind != "IDENT" or kw_tok.value not in ("const", "let", "var"):
            raise FlightsParseError(
                f"Line {kw_tok.line}: unexpected token {kw_tok.value!r}; "
                "only top-level EXIT_URL, SECONDS, and flights declarations "
                "are allowed"
            )
        pos += 1
        if pos >= total or tokens[pos].kind != "IDENT":
            line = tokens[pos].line if pos < total else kw_tok.line
            raise FlightsParseError(
                f"Line {line}: expected declaration name after {kw_tok.value!r}"
            )
        name_tok = tokens[pos]
        name = str(name_tok.value)
        if name not in ALLOWED_DECLARATIONS:
            raise FlightsParseError(
                f"Line {name_tok.line}: unsupported top-level declaration "
                f"{name!r}; allowed declarations are EXIT_URL, SECONDS, flights"
            )
        if name in declarations:
            raise FlightsParseError(
                f"Line {name_tok.line}: Duplicate top-level '{name}' declarations found"
            )

        pos += 1
        if pos >= total or tokens[pos].kind != "PUNCT" or tokens[pos].value != "=":
            line = tokens[pos].line if pos < total else name_tok.line
            raise FlightsParseError(f"Line {line}: expected '=' after '{name}'")
        pos += 1

        if name == "flights":
            if pos >= total or tokens[pos].kind != "PUNCT" or tokens[pos].value != "[":
                line = tokens[pos].line if pos < total else name_tok.line
                raise FlightsParseError(
                    f"Line {line}: 'flights' declaration must assign an array literal"
                )
            value, pos = _parse_js_array(tokens, pos, depth=0)
        else:
            value, pos = _parse_js_value(tokens, pos, depth=0)

        declarations[name] = value

        if pos < total and tokens[pos].kind == "PUNCT" and tokens[pos].value == ";":
            pos += 1

    for required in ("EXIT_URL", "SECONDS", "flights"):
        if required not in declarations:
            raise FlightsParseError(f"Missing top-level '{required}' declaration")

    return declarations


def parse_flights_js(source: str) -> list[object]:
    """Extract and parse the top-level flights array from flights.js source."""
    config = parse_flights_config(source)
    flights = config["flights"]
    if not isinstance(flights, list):
        raise FlightsParseError("'flights' declaration must assign an array literal")
    return flights


def validate_seconds_value(value: object) -> list[str]:
    """Validate the SECONDS rotation interval against finite positive bounds."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return [
            (
                f"SECONDS must be a finite number between {MIN_SECONDS:g} and "
                f"{MAX_SECONDS:g}, got {type(value).__name__}"
            )
        ]
    if not math.isfinite(value):
        return [
            (
                f"SECONDS must be a finite number between {MIN_SECONDS:g} and "
                f"{MAX_SECONDS:g}"
            )
        ]
    if value < MIN_SECONDS or value > MAX_SECONDS:
        return [
            (
                f"SECONDS value {value} is outside allowed bounds "
                f"[{MIN_SECONDS:g}, {MAX_SECONDS:g}]"
            )
        ]
    return []


def validate_exit_url_value(value: object) -> list[str]:
    """Validate EXIT_URL as a clean https:// URL with a non-empty host."""
    if not isinstance(value, str):
        return [f"EXIT_URL must be a string, got {type(value).__name__}"]
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return [f"EXIT_URL contains control character(s) ({_safe_repr(value)})"]
    if not value.strip():
        return ["EXIT_URL must be non-empty"]
    if any(ch.isspace() for ch in value):
        return [f"EXIT_URL must not contain whitespace ({_safe_repr(value)})"]
    parsed = urlsplit(value)
    if parsed.scheme != "https":
        return [f"EXIT_URL must use the https:// scheme ({_safe_repr(value)})"]
    if not parsed.netloc or not parsed.hostname:
        return [f"EXIT_URL must include a non-empty host ({_safe_repr(value)})"]
    if parsed.username is not None or parsed.password is not None:
        return [f"EXIT_URL must not include credentials ({_safe_repr(value)})"]
    try:
        _ = parsed.port
    except ValueError:
        return [f"EXIT_URL has an invalid port ({_safe_repr(value)})"]
    return []


def validate_flights_data(flights: object) -> list[str]:
    """Validate parsed flights data and return a list of violation messages."""
    errors: list[str] = []
    if not isinstance(flights, list):
        return [f"flights must be an array, got {type(flights).__name__}"]

    total_rows = len(flights)
    if total_rows == 0:
        return [
            (
                "flights array must contain at least one complete "
                f"{ROWS_PER_PAGE}-row page (found 0 rows)"
            )
        ]
    if total_rows % ROWS_PER_PAGE != 0:
        remainder = total_rows % ROWS_PER_PAGE
        errors.append(
            f"flights array has {total_rows} rows, which is not divisible by "
            f"{ROWS_PER_PAGE} (incomplete page: {remainder} trailing row(s))"
        )

    expected_cols = len(FIELD_SPECS)
    for row_idx, row in enumerate(flights, start=1):
        page_num = (row_idx - 1) // ROWS_PER_PAGE + 1
        slot_num = (row_idx - 1) % ROWS_PER_PAGE + 1
        prefix = f"Row {row_idx} (page {page_num}, slot {slot_num})"

        if not isinstance(row, list):
            errors.append(
                f"{prefix}: expected an array of {expected_cols} strings, "
                f"got {type(row).__name__}"
            )
            continue

        if len(row) != expected_cols:
            errors.append(
                f"{prefix}: expected exactly {expected_cols} fields "
                f"(flight, destination, gate, status), got {len(row)}"
            )
            continue

        for (field_name, max_len), value in zip(FIELD_SPECS, row, strict=True):
            if not isinstance(value, str):
                errors.append(
                    f"{prefix} field '{field_name}': expected string, "
                    f"got {type(value).__name__}"
                )
                continue
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
                errors.append(
                    f"{prefix} field '{field_name}': contains control character(s) "
                    f"({_safe_repr(value)})"
                )
            if any(ord(ch) > 0x7E for ch in value):
                errors.append(
                    f"{prefix} field '{field_name}': contains non-ASCII character(s) "
                    f"({_safe_repr(value)})"
                )
            if not value.strip():
                errors.append(
                    f"{prefix} field '{field_name}': must be non-empty "
                    f"({_safe_repr(value)})"
                )
            js_len = _utf16_len(value)
            if js_len > max_len:
                errors.append(
                    f"{prefix} field '{field_name}': length {js_len} exceeds "
                    f"max {max_len} ({_safe_repr(value)})"
                )

    return errors


def validate_flights_file(path: Path) -> tuple[list[list[str]], list[str]]:
    """Load and validate a flights.js file, failing closed on any error."""
    try:
        source = _read_regular_file_utf8(path)
        config = parse_flights_config(source)
    except (OSError, FlightsParseError) as exc:
        return [], [f"{path}: {exc}"]

    errors: list[str] = []
    errors.extend(validate_seconds_value(config["SECONDS"]))
    errors.extend(validate_exit_url_value(config["EXIT_URL"]))
    parsed = config["flights"]
    errors.extend(validate_flights_data(parsed))
    if errors:
        return [], errors

    validated: list[list[str]] = [
        [str(field) for field in row]
        for row in parsed
        if isinstance(parsed, list) and isinstance(row, list)
    ]
    return validated, []


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate a flights.js file against page-count, SECONDS bounds, "
            "declaration-only grammar, and split-flap field length rules."
        )
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FLIGHTS_PATH,
        help="Path to flights.js file (default: public/flights.js).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for validating flights.js."""
    args = _build_parser().parse_args(argv)
    flights, errors = validate_flights_file(args.file)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    pages = len(flights) // ROWS_PER_PAGE
    print(f"OK: {args.file} ({len(flights)} flights across {pages} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
