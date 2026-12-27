"""Unit tests for scripts/validate_flights.py, test.py, and CI hardening."""

from __future__ import annotations

import importlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_validate_flights = importlib.import_module("scripts.validate_flights")
ROWS_PER_PAGE = _validate_flights.ROWS_PER_PAGE
main = _validate_flights.main
validate_flights_file = _validate_flights.validate_flights_file

_smoke_test = importlib.import_module("test")
MAX_ROTATION_TIMEOUT_MS = _smoke_test.MAX_ROTATION_TIMEOUT_MS
_assert_browser_flights_match = _smoke_test._assert_browser_flights_match
_compute_rotation_timeout_ms = _smoke_test._compute_rotation_timeout_ms
_prepare_screenshots_dir = _smoke_test._prepare_screenshots_dir

VALID_SIX_ROWS: list[tuple[str, str, str, str]] = [
    ("IDGAF404", "Somewhere Else", "A01", "Departed"),
    ("BYE 420", "Nobody Asked", "B12", "Boarding"),
    ("STFU 69", "Fuck Off", "F69", "Final Call"),
    ("FAFO 666", "Find Out", "C04", "Delayed"),
    ("CRY 247", "Therapy", "D08", "Cancelled"),
    ("GRAS 101", "Outside", "G01", "Touch Grass"),
]


def _render_flights_js(
    rows: list[tuple[object, ...]],
    seconds: object = 14,
) -> str:
    lines = [
        "// Test fixture",
        "const EXIT_URL = 'https://github.com/ChiefGyk3D';",
        f"const SECONDS = {seconds};",
        "const flights = [",
    ]
    for row in rows:
        formatted = ", ".join(
            f"'{item}'" if isinstance(item, str) else str(item) for item in row
        )
        lines.append(f"  [{formatted}],")
    lines.append("];")
    return "\n".join(lines) + "\n"


class TestValidateFlights(unittest.TestCase):
    """Covers valid flights.js, invalid fixtures, and Round 1 security regressions."""

    def _write_fixture(self, content: str) -> Path:
        tmp = tempfile.TemporaryDirectory(prefix="airport-flight-test-")
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "flights.js"
        path.write_text(content, encoding="utf-8")
        return path

    def test_repo_public_flights_js_is_valid(self) -> None:
        flights_path = REPO_ROOT / "public" / "flights.js"
        flights, errors = validate_flights_file(flights_path)
        self.assertEqual(errors, [])
        self.assertGreater(len(flights), 0)
        self.assertEqual(len(flights) % ROWS_PER_PAGE, 0)

    def test_cli_passes_on_public_flights_js(self) -> None:
        script = REPO_ROOT / "scripts" / "validate_flights.py"
        flights_path = REPO_ROOT / "public" / "flights.js"
        proc = subprocess.run(
            [sys.executable, str(script), "--file", str(flights_path)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("OK:", proc.stdout)

    def test_exact_max_field_lengths_pass(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[0] = ("12345678", "123456789012345", "123", "123456789012")
        path = self._write_fixture(_render_flights_js(rows))
        flights, errors = validate_flights_file(path)
        self.assertEqual(errors, [])
        self.assertEqual(len(flights), 6)

    def test_double_quotes_comments_and_slashes_in_strings_pass(self) -> None:
        content = (
            "// const flights = [];\n"
            '/* const flights = [["BAD"]]; */\n'
            'const EXIT_URL = "https://example.com/a//b";\n'
            "const SECONDS = 14;\n"
            "const flights = [\n"
            '  ["DEV/NULL", "https://bye.io", "A01", "Routed"],\n'
            '  ["BYE 420", "Nobody Asked", "B12", "Boarding"], // inline comment\n'
            '  ["STFU 69", "Fuck Off", "F69", "Final Call"],\n'
            '  ["FAFO 666", "Find Out", "C04", "Delayed"],\n'
            '  ["CRY 247", "Therapy", "D08", "Cancelled"],\n'
            '  ["GRAS 101", "Outside", "G01", "Touch Grass"],\n'
            "];\n"
        )
        path = self._write_fixture(content)
        flights, errors = validate_flights_file(path)
        self.assertEqual(errors, [])
        self.assertEqual(flights[0][1], "https://bye.io")

    def test_overlong_flight_fails(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[0] = ("TOOLONG09", "Somewhere Else", "A01", "Departed")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 1" in e and "flight" in e and "max 8" in e for e in errors),
            msg=errors,
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_overlong_destination_fails(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[2] = ("STFU 69", "Sixteen Charss!!", "F69", "Final Call")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 3" in e and "destination" in e and "max 15" in e for e in errors),
            msg=errors,
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_overlong_gate_fails(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[3] = ("FAFO 666", "Find Out", "C044", "Delayed")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 4" in e and "gate" in e and "max 3" in e for e in errors),
            msg=errors,
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_overlong_status_fails(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[5] = ("GRAS 101", "Outside", "G01", "ThirteenChars")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 6" in e and "status" in e and "max 12" in e for e in errors),
            msg=errors,
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_empty_and_whitespace_fields_fail(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[1] = ("", "Nobody Asked", "   ", "Boarding")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 2" in e and "flight" in e and "non-empty" in e for e in errors),
            msg=errors,
        )
        self.assertTrue(
            any("Row 2" in e and "gate" in e and "non-empty" in e for e in errors),
            msg=errors,
        )

    def test_incomplete_page_not_divisible_by_six_fails(self) -> None:
        for count in (5, 7):
            rows = (VALID_SIX_ROWS * 2)[:count]
            path = self._write_fixture(_render_flights_js(rows))
            _, errors = validate_flights_file(path)
            self.assertTrue(
                any("not divisible by 6" in e for e in errors),
                msg=f"count={count}, errors={errors}",
            )
            self.assertEqual(main(["--file", str(path)]), 1)

    def test_empty_flights_array_fails(self) -> None:
        path = self._write_fixture(_render_flights_js([]))
        _, errors = validate_flights_file(path)
        self.assertTrue(any("0 rows" in e for e in errors), msg=errors)
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_missing_flights_array_fails(self) -> None:
        path = self._write_fixture(
            "const EXIT_URL = 'https://example.com';\nconst SECONDS = 14;\n"
        )
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Missing" in e and "flights" in e for e in errors), msg=errors
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_missing_seconds_or_exit_url_declaration_fails(self) -> None:
        base = _render_flights_js(VALID_SIX_ROWS)
        without_seconds = "\n".join(
            line for line in base.splitlines() if not line.startswith("const SECONDS")
        )
        _, sec_errors = validate_flights_file(self._write_fixture(without_seconds))
        self.assertTrue(
            any("Missing" in e and "SECONDS" in e for e in sec_errors),
            msg=sec_errors,
        )

        without_exit_url = "\n".join(
            line for line in base.splitlines() if not line.startswith("const EXIT_URL")
        )
        _, url_errors = validate_flights_file(self._write_fixture(without_exit_url))
        self.assertTrue(
            any("Missing" in e and "EXIT_URL" in e for e in url_errors),
            msg=url_errors,
        )

    def test_invalid_exit_url_scheme_or_host_fails(self) -> None:
        base = _render_flights_js(VALID_SIX_ROWS)
        bad_urls = (
            "http://example.com",
            "javascript:alert(1)",
            "data:text/html,hi",
            "/relative/path",
            "https://",
            "https:///no-host",
            "https://user:pass@example.com",
            "https://example.com/has space",
        )
        for bad_url in bad_urls:
            content = base.replace("https://github.com/ChiefGyk3D", bad_url)
            _, errors = validate_flights_file(self._write_fixture(content))
            self.assertNotEqual(
                errors,
                [],
                msg=f"expected EXIT_URL failure for {bad_url!r}",
            )

    def test_non_ascii_character_in_field_fails(self) -> None:
        for bad_text in ("Caf\\u00e9", "Bye\\u2014Now"):
            content = _render_flights_js(VALID_SIX_ROWS).replace(
                "'Departed'", f"'{bad_text}'"
            )
            path = self._write_fixture(content)
            _, errors = validate_flights_file(path)
            self.assertTrue(
                any("Row 1" in e and "non-ASCII" in e for e in errors),
                msg=f"bad_text={bad_text}, errors={errors}",
            )

    def test_wrong_field_count_fails(self) -> None:
        rows: list[tuple[object, ...]] = list(VALID_SIX_ROWS)
        rows[0] = ("IDGAF404", "Somewhere Else", "A01")
        rows[1] = ("BYE 420", "Nobody Asked", "B12", "Boarding", "Extra")
        path = self._write_fixture(_render_flights_js(rows))
        _, errors = validate_flights_file(path)
        self.assertTrue(any("Row 1" in e and "got 3" in e for e in errors), msg=errors)
        self.assertTrue(any("Row 2" in e and "got 5" in e for e in errors), msg=errors)

    def test_non_string_field_fails(self) -> None:
        rows: list[tuple[object, ...]] = list(VALID_SIX_ROWS)
        rows[0] = (404, "Somewhere Else", "null", "Departed")
        content = _render_flights_js(rows).replace("'null'", "null")
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any(
                "Row 1" in e and "flight" in e and "expected string" in e
                for e in errors
            ),
            msg=errors,
        )
        self.assertTrue(
            any(
                "Row 1" in e and "gate" in e and "expected string" in e for e in errors
            ),
            msg=errors,
        )

    def test_duplicate_flights_declaration_fails(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS) + "\nconst flights = [];\n"
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(any("Duplicate" in e for e in errors), msg=errors)

    def test_control_character_in_field_fails(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS).replace(
            "'Departed'", r"'Dep\narted'"
        )
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 1" in e and "control character" in e for e in errors), msg=errors
        )

    def test_missing_file_fails_cli(self) -> None:
        script = REPO_ROOT / "scripts" / "validate_flights.py"
        missing = REPO_ROOT / "tests" / "does_not_exist_flights.js"
        proc = subprocess.run(
            [sys.executable, str(script), "--file", str(missing)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ERROR:", proc.stderr)

    def test_smoke_script_rejects_overlong_fixture_before_browser(self) -> None:
        rows = list(VALID_SIX_ROWS)
        rows[2] = ("STFU 69", "Sixteen Charss!!", "F69", "Final Call")
        path = self._write_fixture(_render_flights_js(rows))
        smoke_script = REPO_ROOT / "test.py"
        proc = subprocess.run(
            [sys.executable, str(smoke_script), "--flights-file", str(path)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("ERROR:", proc.stderr)
        self.assertIn("max 15", proc.stderr)

    # --- R1-1: Strict declaration-only grammar & browser flights equality ---

    def test_r1_1_trailing_mutation_statement_fails(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS) + 'flights[0][1] = "";\n'
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("unexpected token" in e for e in errors),
            msg=errors,
        )
        self.assertEqual(main(["--file", str(path)]), 1)

    def test_r1_1_unknown_top_level_declaration_fails(self) -> None:
        content = "const probe = 'extra';\n" + _render_flights_js(VALID_SIX_ROWS)
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("unsupported top-level declaration" in e for e in errors),
            msg=errors,
        )

    def test_r1_1_browser_flights_match_rejects_mutated_row(self) -> None:
        validated = [list(row) for row in VALID_SIX_ROWS]
        _assert_browser_flights_match([list(row) for row in VALID_SIX_ROWS], validated)

        mutated = [list(row) for row in VALID_SIX_ROWS]
        mutated[0][1] = ""
        with self.assertRaisesRegex(AssertionError, "row 1 does not match"):
            _assert_browser_flights_match(mutated, validated)

    # --- R1-2: Reject legacy octal/decimal escapes ---

    def test_r1_2_legacy_octal_and_decimal_escapes_fail(self) -> None:
        for bad_escape in (r"\1", r"\7", r"\01", r"\07", r"\08", r"\8", r"\9"):
            content = _render_flights_js(VALID_SIX_ROWS).replace(
                "'Departed'", f"'Dep{bad_escape}art'"
            )
            path = self._write_fixture(content)
            _, errors = validate_flights_file(path)
            self.assertTrue(
                any("legacy octal/decimal escape" in e for e in errors),
                msg=f"escape={bad_escape}, errors={errors}",
            )

    def test_r1_2_plain_nul_escape_caught_as_control_char(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS).replace(
            "'Departed'", r"'Dep\0art'"
        )
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("Row 1" in e and "control character" in e for e in errors),
            msg=errors,
        )

    def test_r1_2_unsupported_escape_sequence_fails(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS).replace(
            "'Departed'", r"'Dep\aart'"
        )
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("unsupported escape sequence" in e for e in errors),
            msg=errors,
        )

    # --- R1-3: Fresh screenshot subdir & repo public/ rejection ---

    def test_r1_3_prepare_screenshots_dir_rejects_repo_public_and_index_parent(
        self,
    ) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="airport-shot-test-")
        self.addCleanup(tmp.cleanup)
        custom_index_dir = Path(tmp.name) / "site"
        custom_index_dir.mkdir()
        custom_index = custom_index_dir / "index.html"
        custom_index.write_text("<!doctype html>\n", encoding="utf-8")

        repo_public = REPO_ROOT / "public"
        with self.assertRaisesRegex(ValueError, "repository public directory"):
            _prepare_screenshots_dir(repo_public, custom_index)

        with self.assertRaisesRegex(ValueError, "index directory"):
            _prepare_screenshots_dir(custom_index_dir, custom_index)

    def test_r1_3_prepare_screenshots_dir_rejects_symlink_dir(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="airport-shot-symlink-")
        self.addCleanup(tmp.cleanup)
        real_dir = Path(tmp.name) / "real"
        real_dir.mkdir()
        link_dir = Path(tmp.name) / "link"
        link_dir.symlink_to(real_dir)

        with self.assertRaisesRegex(ValueError, "must not be a symlink"):
            _prepare_screenshots_dir(link_dir, REPO_ROOT / "public" / "index.html")

    def test_r1_3_prepare_screenshots_dir_isolates_caller_files(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="airport-shot-caller-")
        self.addCleanup(tmp.cleanup)
        caller_dir = Path(tmp.name) / "shots"
        caller_dir.mkdir()
        sentinel = caller_dir / "airport-1280.png"
        sentinel.write_bytes(b"do-not-overwrite")
        victim = Path(tmp.name) / "victim.txt"
        victim.write_bytes(b"keep-me")
        symlink_trap = caller_dir / "airport-390.png"
        symlink_trap.symlink_to(victim)

        run_dir = _prepare_screenshots_dir(
            caller_dir, REPO_ROOT / "public" / "index.html"
        )
        self.assertEqual(run_dir.parent, caller_dir.resolve())
        self.assertNotEqual(run_dir, caller_dir.resolve())
        self.assertFalse((run_dir / "airport-1280.png").exists())
        self.assertEqual(sentinel.read_bytes(), b"do-not-overwrite")
        self.assertTrue(symlink_trap.is_symlink())
        self.assertEqual(victim.read_bytes(), b"keep-me")

    def test_r1_3_smoke_cli_rejects_public_dir_with_custom_index(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="airport-shot-cli-")
        self.addCleanup(tmp.cleanup)
        custom_index = Path(tmp.name) / "index.html"
        custom_index.write_text("<!doctype html>\n", encoding="utf-8")
        flights_path = self._write_fixture(_render_flights_js(VALID_SIX_ROWS))
        smoke_script = REPO_ROOT / "test.py"
        proc = subprocess.run(
            [
                sys.executable,
                str(smoke_script),
                "--flights-file",
                str(flights_path),
                "--index-file",
                str(custom_index),
                "--screenshots-dir",
                str(REPO_ROOT / "public"),
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("repository public directory", proc.stderr)

    # --- R1-4: Reject regex literals / unexpected '/' and template literals ---

    def test_r1_4_regex_literal_and_unexpected_slash_fail(self) -> None:
        content = "const probe = /const flights = /;\n" + _render_flights_js(
            VALID_SIX_ROWS
        )
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("unexpected '/'" in e and "regex" in e for e in errors),
            msg=errors,
        )

    def test_r1_4_template_literal_backtick_fails(self) -> None:
        content = _render_flights_js(VALID_SIX_ROWS).replace(
            "'Somewhere Else'", "`Somewhere Else`"
        )
        path = self._write_fixture(content)
        _, errors = validate_flights_file(path)
        self.assertTrue(
            any("template literals" in e for e in errors),
            msg=errors,
        )

    # --- R1-5: SECONDS finite positive bounds and rotation timeout cap ---

    def test_r1_5_seconds_out_of_bounds_or_invalid_fails(self) -> None:
        for bad_seconds in (10000, 21, 0, -5, "'14'", "true", "Infinity", "014"):
            path = self._write_fixture(
                _render_flights_js(VALID_SIX_ROWS, seconds=bad_seconds)
            )
            _, errors = validate_flights_file(path)
            self.assertNotEqual(
                errors,
                [],
                msg=f"expected failure for SECONDS={bad_seconds}",
            )

    def test_r1_5_seconds_boundary_values_pass(self) -> None:
        for valid_seconds in (1, 14, 20):
            path = self._write_fixture(
                _render_flights_js(VALID_SIX_ROWS, seconds=valid_seconds)
            )
            _, errors = validate_flights_file(path)
            self.assertEqual(
                errors,
                [],
                msg=f"expected pass for SECONDS={valid_seconds}, got {errors}",
            )

    def test_r1_5_rotation_timeout_caps_and_validates_seconds(self) -> None:
        self.assertEqual(_compute_rotation_timeout_ms(14), 18_000)
        self.assertEqual(_compute_rotation_timeout_ms(20), 24_000)
        self.assertLessEqual(_compute_rotation_timeout_ms(20), MAX_ROTATION_TIMEOUT_MS)
        for bad_val in (10000, 21, 0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError, msg=f"bad SECONDS={bad_val!r}"):
                _compute_rotation_timeout_ms(bad_val)
        for bad_type in (True, "14", None):
            with self.assertRaises(TypeError, msg=f"bad SECONDS={bad_type!r}"):
                _compute_rotation_timeout_ms(bad_type)

    # --- R1-6 & R1-7: CI workflow locked installs and explicit runner pinning ---

    def test_r1_6_and_r1_7_ci_workflow_hardening(self) -> None:
        ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
        ci_text = ci_path.read_text(encoding="utf-8")

        # R1-6: no floating pip upgrade; hash-locked requirements used.
        self.assertNotIn("install --upgrade pip", ci_text)
        for req_rel in (
            ".github/requirements/test.txt",
            ".github/requirements/smoke.txt",
        ):
            self.assertIn(f"--require-hashes --no-deps -r {req_rel}", ci_text)
            req_path = REPO_ROOT / req_rel
            self.assertTrue(req_path.is_file(), msg=f"Missing {req_rel}")
            req_text = req_path.read_text(encoding="utf-8")
            self.assertIn("--hash=sha256:", req_text)
            self.assertNotIn("pygments==2.21.1", req_text.lower())

        # R1-7: explicit runs-on pinned on both GYST reusable workflow calls.
        runs_on_matches = re.findall(
            r"^\s+runs-on:\s+'\"ubuntu-24\.04\"'$", ci_text, re.MULTILINE
        )
        self.assertEqual(len(runs_on_matches), 2, msg=runs_on_matches)

        # Every uses: reference is SHA-pinned with a version comment.
        uses_lines = re.findall(r"uses:\s+(.+)", ci_text)
        self.assertGreaterEqual(len(uses_lines), 3)
        for ref in uses_lines:
            self.assertRegex(ref, r"@[0-9a-f]{40}\s+#\s+v\d+\.\d+\.\d+")

    def test_generated_schedule_rejects_deep_nesting_and_non_standard_constants(
        self,
    ) -> None:
        header = (
            "// GENERATED FILE - DO NOT EDIT DIRECTLY.\n"
            "// Source: data/schedule.json\n"
            "// Regenerate: python3 scripts/build_schedule.py\n"
            "const EXIT_URL = 'https://github.com/ChiefGyk3D';\n"
            "const SECONDS = 14;\n"
            "const SCHEDULE = "
        )
        tail = (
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
        deeply_nested = '{"a":' * 25 + "1" + "}" * 25
        deep_path = self._write_fixture(header + deeply_nested + tail)
        _, deep_errors = validate_flights_file(deep_path)
        self.assertTrue(
            any("nesting depth" in err for err in deep_errors), msg=deep_errors
        )

        nan_payload = '{"version":1,"seconds":NaN,"exitUrl":"https://github.com/ChiefGyk3D","departures":[]}'
        nan_path = self._write_fixture(header + nan_payload + tail)
        _, nan_errors = validate_flights_file(nan_path)
        self.assertTrue(
            any("Non-standard JSON constant" in err for err in nan_errors),
            msg=nan_errors,
        )


if __name__ == "__main__":
    unittest.main()
