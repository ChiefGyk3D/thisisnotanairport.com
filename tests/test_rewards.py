from __future__ import annotations

import functools
import http.server
import json
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, ClassVar, Self

import pytest
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"
REWARDS_JS = PUBLIC_DIR / "rewards.js"
REWARDS_CSS = PUBLIC_DIR / "rewards.css"
HEADERS_FILE = PUBLIC_DIR / "_headers"
STORAGE_KEY = "idgaf_rewards_v1"

ALL_REASON_IDS = [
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

ALL_ACHIEVEMENT_IDS = [
    "first_class_asshole",
    "frequent_fucker",
    "hotel_california",
    "main_character",
    "baggage_handler",
    "mile_high_club",
    "arch_angel",
    "certified_professional",
    "terminally_online",
    "i_know_the_owner",
    "fiscal_irresponsibility",
]


def _parse_headers_file(path: Path) -> list[tuple[str, str]]:
    headers: list[tuple[str, str]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("/*", "#")):
            continue
        if ":" in line:
            key, val = line.split(":", 1)
            headers.append((key.strip(), val.strip()))
    return headers


def _create_harness_dir(tmp_path: Path, include_board: bool = False) -> Path:
    site_dir = tmp_path / "site"
    shutil.copytree(PUBLIC_DIR, site_dir)

    if include_board:
        index_html = (site_dir / "index.html").read_text(encoding="utf-8")
        injected = (
            index_html.replace(
                '<link rel="stylesheet" href="style.css">',
                '<link rel="stylesheet" href="style.css"><link rel="stylesheet" href="rewards.css">',
            )
            .replace(
                "</main>",
                '<div id="rewards-root"></div></main>',
            )
            .replace(
                '<script src="board.js"></script>',
                '<script src="board.js"></script><script src="rewards.js"></script><script src="harness.js"></script>',
            )
        )
        (site_dir / "harness.html").write_text(injected, encoding="utf-8")
    else:
        harness_html = (
            "<!doctype html>\n"
            '<html lang="en">\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            "<title>Rewards Harness</title>\n"
            '<link rel="stylesheet" href="style.css">\n'
            '<link rel="stylesheet" href="rewards.css">\n'
            "<body>\n"
            "<main>\n"
            '<div id="rewards-root"></div>\n'
            "</main>\n"
            '<script src="rewards.js"></script>\n'
            '<script src="harness.js"></script>\n'
            "</body>\n"
            "</html>\n"
        )
        (site_dir / "harness.html").write_text(harness_html, encoding="utf-8")

    harness_js = (
        "(function () {\n"
        "  'use strict';\n"
        "  var root = document.getElementById('rewards-root');\n"
        "  if (window.IDGAFRewards && root) {\n"
        "    window.__rewardsHandle = window.IDGAFRewards.mount(root);\n"
        "  }\n"
        "})();\n"
    )
    (site_dir / "harness.js").write_text(harness_js, encoding="utf-8")
    return site_dir


class _CspHandler(http.server.SimpleHTTPRequestHandler):
    extra_headers: ClassVar[list[tuple[str, str]]] = []

    def end_headers(self) -> None:
        for name, value in self.extra_headers:
            self.send_header(name, value)
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        return


class _LocalCspServer:
    def __init__(self, directory: Path, headers: list[tuple[str, str]]) -> None:
        handler_cls = type(
            "BoundCspHandler",
            (_CspHandler,),
            {"extra_headers": headers},
        )
        bound = functools.partial(handler_cls, directory=str(directory))
        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), bound)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser() -> Any:
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        yield b
        b.close()


def _attach_watchers(page: Page) -> tuple[list[str], list[str], list[str]]:
    page_errors: list[str] = []
    console_errors: list[str] = []
    external_requests: list[str] = []

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on(
        "console",
        lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
    )

    def _on_request(req: Any) -> None:
        url = req.url
        if not url.startswith(("http://127.0.0.1:", "file://", "data:")):
            external_requests.append(url)

    page.on("request", _on_request)
    return page_errors, console_errors, external_requests


def test_static_hygiene_and_syntax() -> None:
    em_dash = chr(0x2014)
    for path in (REWARDS_JS, REWARDS_CSS, Path(__file__)):
        text = path.read_text(encoding="utf-8")
        assert em_dash not in text, f"Found forbidden em dash in {path}"

    js_text = REWARDS_JS.read_text(encoding="utf-8")
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "http://",
        "https://",
        "fetch(",
        "XMLHttpRequest",
        "sendBeacon",
    ):
        assert forbidden not in js_text, (
            f"Forbidden pattern {forbidden!r} in rewards.js"
        )

    css_text = REWARDS_CSS.read_text(encoding="utf-8")
    assert "http://" not in css_text and "https://" not in css_text

    check = subprocess.run(
        ["node", "--check", str(REWARDS_JS)],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert check.returncode == 0, check.stderr


def test_api_frozen_initial_state_and_csp_over_http(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)

        resp = page.goto(f"{srv.base_url}/harness.html", wait_until="load")
        assert resp is not None
        assert "default-src 'self'" in resp.headers.get("content-security-policy", "")

        info = page.evaluate(
            """() => ({
                frozen: Object.isFrozen(window.IDGAFRewards),
                achievementCount: window.IDGAFRewards.ACHIEVEMENT_COUNT,
                methods: ['recordEvent', 'getState', 'reset', 'getAchievements', 'mount'].every(
                    k => typeof window.IDGAFRewards[k] === 'function'
                ),
                state: window.IDGAFRewards.getState(),
                achievements: window.IDGAFRewards.getAchievements(),
            })"""
        )
        assert info["frozen"] is True
        assert info["achievementCount"] == 11
        assert info["methods"] is True
        assert info["state"]["storageMode"] == "localStorage"
        assert info["state"]["counters"]["visits"] == 1
        assert info["state"]["unlockedCount"] == 0
        assert info["state"]["totalCount"] == 11
        assert info["state"]["tier"]["name"] == "Standby Nobody"
        assert info["state"]["tier"]["actualBenefits"] == 0
        assert len(info["achievements"]) == 11

        assert page.locator(".rewards-disclosure").is_visible()
        assert STORAGE_KEY in page.locator(".rewards-disclosure").inner_text()
        assert page.locator(".rewards-reset-btn").is_visible()
        assert chr(0x2014) not in page.locator(".rewards-panel").inner_text()

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_all_eleven_achievements_tier_progression_and_refresh(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        # 1. First Class Asshole (1st departure) + discrete action deduplication
        res = page.evaluate(
            """() => {
                const r1 = IDGAFRewards.recordEvent('departure', { actionId: 'dep-1' });
                const r2 = IDGAFRewards.recordEvent('departure', { actionId: 'dep-1' });
                return { r1, r2 };
            }"""
        )
        assert res["r1"]["recorded"] is True
        assert res["r1"]["newlyUnlocked"] == ["first_class_asshole"]
        assert res["r2"]["recorded"] is False
        assert res["r2"]["state"]["counters"]["departures"] == 1
        assert res["r2"]["state"]["tier"]["name"] == "Bronze Bystander"
        assert res["r2"]["state"]["tier"]["actualBenefits"] == 0

        # 2. Frequent Fucker (5 departures)
        dep_state = page.evaluate(
            """() => {
                for (let i = 0; i < 3; i++) IDGAFRewards.recordEvent('departure');
                const atFour = IDGAFRewards.getState();
                const fifth = IDGAFRewards.recordEvent('departure');
                return { atFour, fifth };
            }"""
        )
        assert dep_state["atFour"]["achievements"]["frequent_fucker"] is False
        assert dep_state["fifth"]["state"]["counters"]["departures"] == 5
        assert dep_state["fifth"]["state"]["achievements"]["frequent_fucker"] is True

        # 3. Baggage Handler (strictly > 500 kg) -> 3rd achievement => Silver Sigh
        bag = page.evaluate(
            """() => {
                const exact500 = IDGAFRewards.recordEvent('baggage', { weightKg: 500 });
                const over500 = IDGAFRewards.recordEvent('baggage', { weightKg: 500.5 });
                return { exact500, over500 };
            }"""
        )
        assert bag["exact500"]["state"]["achievements"]["baggage_handler"] is False
        assert bag["over500"]["state"]["achievements"]["baggage_handler"] is True
        assert bag["over500"]["state"]["tier"]["name"] == "Silver Sigh"
        assert bag["over500"]["state"]["tier"]["actualBenefits"] == 0

        # 4. Mile High Club (seat 69B only)
        seat = page.evaluate(
            """() => {
                const other = IDGAFRewards.recordEvent('seat', { seat: '42F' });
                const nice = IDGAFRewards.recordEvent('seat', { seat: '69b' });
                return { other, nice };
            }"""
        )
        assert seat["other"]["state"]["achievements"]["mile_high_club"] is False
        assert seat["nice"]["state"]["achievements"]["mile_high_club"] is True

        # 5. Arch Angel (Linux reason)
        arch = page.evaluate(
            """() => {
                const first = IDGAFRewards.recordEvent('reason', { reasonId: 'disagreement' });
                const linux = IDGAFRewards.recordEvent('reason', { reasonId: 'linux_distro' });
                return { first, linux };
            }"""
        )
        assert arch["first"]["state"]["achievements"]["arch_angel"] is False
        assert arch["linux"]["state"]["achievements"]["arch_angel"] is True

        # 6. I Know The Owner (10 Tux taps) -> 6th achievement => Gold Grievance
        tux = page.evaluate(
            """() => {
                for (let i = 0; i < 9; i++) IDGAFRewards.recordEvent('tux_tap');
                const atNine = IDGAFRewards.getState();
                const tenth = IDGAFRewards.recordEvent('tux_tap');
                return { atNine, tenth };
            }"""
        )
        assert tux["atNine"]["achievements"]["i_know_the_owner"] is False
        assert tux["tenth"]["state"]["achievements"]["i_know_the_owner"] is True
        assert tux["tenth"]["state"]["tier"]["name"] == "Gold Grievance"
        assert tux["tenth"]["state"]["tier"]["actualBenefits"] == 0

        # 7. Main Character (10 passes)
        passes = page.evaluate(
            """() => {
                for (let i = 0; i < 9; i++) IDGAFRewards.recordEvent('pass');
                const atNine = IDGAFRewards.getState();
                const tenth = IDGAFRewards.recordEvent('pass');
                return { atNine, tenth };
            }"""
        )
        assert passes["atNine"]["achievements"]["main_character"] is False
        assert passes["tenth"]["state"]["achievements"]["main_character"] is True

        # 8. Certified Professional (all 10 unique reasons; duplicates do not count)
        reasons = page.evaluate(
            """(allReasons) => {
                IDGAFRewards.recordEvent('reason', { reasonId: 'linux_distro' });
                for (let i = 0; i < allReasons.length - 1; i++) {
                    IDGAFRewards.recordEvent('reason', { reasonId: allReasons[i] });
                }
                const atNine = IDGAFRewards.getState();
                const last = IDGAFRewards.recordEvent('reason', { reasonId: allReasons[allReasons.length - 1] });
                return { atNine, last };
            }""",
            ALL_REASON_IDS,
        )
        assert reasons["atNine"]["achievements"]["certified_professional"] is False
        assert len(reasons["atNine"]["reasonIds"]) == 9
        assert (
            reasons["last"]["state"]["achievements"]["certified_professional"] is True
        )
        assert len(reasons["last"]["state"]["reasonIds"]) == 10

        # 9. Terminally Online (30 active minutes = 1800 seconds)
        active = page.evaluate(
            """() => {
                const almost = IDGAFRewards.recordEvent('active_time', { seconds: 1799 });
                const done = IDGAFRewards.recordEvent('active_time', { seconds: 1 });
                return { almost, done };
            }"""
        )
        assert active["almost"]["state"]["achievements"]["terminally_online"] is False
        assert active["done"]["state"]["achievements"]["terminally_online"] is True
        assert active["done"]["state"]["unlockedCount"] == 9
        assert active["done"]["state"]["achievements"]["hotel_california"] is False

        # 10. Hotel California (return visit on refresh) -> 10/11 => Platinum Frequent Fucker
        page.reload(wait_until="load")
        after_reload = page.evaluate("() => IDGAFRewards.getState()")
        assert after_reload["counters"]["visits"] == 2
        assert after_reload["counters"]["departures"] == 5
        assert after_reload["counters"]["passes"] == 10
        assert after_reload["counters"]["tuxTaps"] == 10
        assert after_reload["counters"]["maxBaggageKg"] == 500.5
        assert after_reload["counters"]["activeSeconds"] >= 1800
        assert after_reload["unlockedCount"] == 10
        assert after_reload["achievements"]["fiscal_irresponsibility"] is False
        assert after_reload["tier"]["name"] == "Platinum Frequent Fucker"
        assert after_reload["tier"]["actualBenefits"] == 0
        assert after_reload["nextTier"] is None

        # 11. Fiscal Irresponsibility (ultra-rare PA #50) -> 11/11
        pa_res = page.evaluate(
            """() => IDGAFRewards.recordEvent('pa_announcement', {
                announcementId: 'pa-50-formal-apology',
                achievementId: 'fiscal_irresponsibility'
            })"""
        )
        assert pa_res["recorded"] is True
        assert pa_res["newlyUnlocked"] == ["fiscal_irresponsibility"]
        assert pa_res["state"]["unlockedCount"] == 11
        for ach_id in ALL_ACHIEVEMENT_IDS:
            assert pa_res["state"]["achievements"][ach_id] is True

        unlocked_cards = page.locator('.rewards-card[data-unlocked="true"]').count()
        assert unlocked_cards == 11
        assert (
            "Platinum Frequent Fucker"
            in page.locator(".rewards-tier-name").inner_text()
        )

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_hidden_tab_suppresses_active_time(browser: Browser, tmp_path: Path) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.clock.install()
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        # 3 visible seconds should accumulate
        page.clock.run_for(3500)
        visible_secs = page.evaluate(
            "() => IDGAFRewards.getState().counters.activeSeconds"
        )
        assert visible_secs >= 3

        # Emulate tab going hidden
        page.evaluate(
            """() => {
                window.__fakeHidden = true;
                Object.defineProperty(document, 'hidden', {
                    configurable: true,
                    get() { return window.__fakeHidden; }
                });
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        baseline = page.evaluate("() => IDGAFRewards.getState().counters.activeSeconds")

        # Advance fake clock by 40 minutes while hidden and attempt explicit active_time event
        page.clock.run_for(40 * 60 * 1000)
        blocked = page.evaluate(
            "() => IDGAFRewards.recordEvent('active_time', { seconds: 1800 })"
        )
        assert blocked["recorded"] is False
        after_hidden = page.evaluate("() => IDGAFRewards.getState()")
        assert after_hidden["counters"]["activeSeconds"] == baseline
        assert after_hidden["achievements"]["terminally_online"] is False

        # Return tab to visible; active time resumes without counting hidden duration
        page.evaluate(
            """() => {
                window.__fakeHidden = false;
                document.dispatchEvent(new Event('visibilitychange'));
            }"""
        )
        page.clock.run_for(2500)
        resumed = page.evaluate("() => IDGAFRewards.getState().counters.activeSeconds")
        assert baseline + 1 <= resumed <= baseline + 4

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_strict_privacy_schema_and_poisoned_storage_sanitization(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        hostile_strings = [
            "KarenFromHR",
            "ParagraphEightComplaint",
            "karen@example.com",
            "<img src=x onerror=alert(1)>",
            "FreeFormReasonString",
            "SECRET_SEAT_PAYLOAD",
            "PrivateBioText",
        ]

        page.evaluate(
            """() => {
                IDGAFRewards.recordEvent('departure', {
                    nickname: 'KarenFromHR',
                    complaint: 'ParagraphEightComplaint',
                    email: 'karen@example.com',
                    text: '<img src=x onerror=alert(1)>',
                    reasonId: 'FreeFormReasonString'
                });
                IDGAFRewards.recordEvent('reason', {
                    reasonId: 'FreeFormReasonString',
                    complaint: 'PrivateBioText'
                });
                IDGAFRewards.recordEvent('reason', { reasonId: '__proto__' });
                IDGAFRewards.recordEvent('reason', { reasonId: 'constructor' });
                IDGAFRewards.recordEvent('seat', { seat: 'SECRET_SEAT_PAYLOAD' });
                IDGAFRewards.recordEvent('pass', {
                    passenger: 'KarenFromHR',
                    bio: 'PrivateBioText',
                    reasonId: 'linux_distro'
                });
            }"""
        )

        raw_storage = page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY)
        assert raw_storage is not None
        dom_text = page.locator(".rewards-panel").inner_text()
        for bad in hostile_strings:
            assert bad not in raw_storage
            assert bad not in dom_text

        parsed = json.loads(raw_storage)
        assert set(parsed.keys()) == {"v", "counters", "reasonIds", "achievements"}
        assert parsed["v"] == 1
        assert set(parsed["counters"].keys()) == {
            "visits",
            "departures",
            "passes",
            "tuxTaps",
            "activeSeconds",
            "maxBaggageKg",
        }
        assert all(
            isinstance(v, (int, float)) and v >= 0 for v in parsed["counters"].values()
        )
        assert parsed["reasonIds"] == ["linux_distro"]
        assert set(parsed["achievements"].keys()) == set(ALL_ACHIEVEMENT_IDS)
        assert all(isinstance(v, bool) for v in parsed["achievements"].values())

        # Pre-poison localStorage with unknown keys and free-form reasonIds, reload, verify scrub
        page.evaluate(
            """(k) => {
                localStorage.setItem(k, JSON.stringify({
                    v: 1,
                    nickname: 'PoisonedUser',
                    complaint: 'PoisonedComplaint',
                    counters: { visits: 1, departures: -99, passes: 'bad', tuxTaps: 3, activeSeconds: 0, maxBaggageKg: 10 },
                    reasonIds: ['PoisonedReason', 'politics', '__proto__'],
                    achievements: { arch_angel: 'yes', mile_high_club: true, fake_flag: true }
                }));
            }""",
            STORAGE_KEY,
        )
        page.reload(wait_until="load")
        cleaned_raw = page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY)
        assert cleaned_raw is not None
        assert "PoisonedUser" not in cleaned_raw
        assert "PoisonedComplaint" not in cleaned_raw
        assert "PoisonedReason" not in cleaned_raw
        assert "fake_flag" not in cleaned_raw
        cleaned = json.loads(cleaned_raw)
        assert cleaned["reasonIds"] == ["politics"]
        assert cleaned["counters"]["departures"] == 0
        assert cleaned["counters"]["passes"] == 0
        assert cleaned["counters"]["tuxTaps"] == 3
        assert cleaned["achievements"]["mile_high_club"] is True
        assert cleaned["achievements"]["arch_angel"] is False

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_one_click_reset_via_keyboard_clears_storage_and_ui(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        page.evaluate(
            """() => {
                IDGAFRewards.recordEvent('departure', { reasonId: 'linux_distro', baggageKg: 600, seat: '69B' });
            }"""
        )
        assert page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY) is not None
        assert page.locator('.rewards-card[data-unlocked="true"]').count() == 4

        reset_btn = page.locator(".rewards-reset-btn")
        reset_btn.focus()
        page.keyboard.press("Enter")

        # Wait past one passive active-time tick to verify storage stays cleared
        page.wait_for_timeout(1300)
        assert page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY) is None

        state = page.evaluate("() => IDGAFRewards.getState()")
        assert state["unlockedCount"] == 0
        assert state["counters"] == {
            "visits": 0,
            "departures": 0,
            "passes": 0,
            "tuxTaps": 0,
            "activeSeconds": state["counters"]["activeSeconds"],
            "maxBaggageKg": 0,
        }
        assert state["reasonIds"] == []
        assert page.locator('.rewards-card[data-unlocked="true"]').count() == 0
        assert "Standby Nobody" in page.locator(".rewards-tier-name").inner_text()
        assert "cleared" in page.locator(".rewards-live").inner_text().lower()
        assert (
            page.evaluate("() => document.activeElement.className")
            == "rewards-reset-btn"
        )

        # Reload after reset starts fresh as visit 1 (not Hotel California)
        page.reload(wait_until="load")
        fresh = page.evaluate("() => IDGAFRewards.getState()")
        assert fresh["counters"]["visits"] == 1
        assert fresh["achievements"]["hotel_california"] is False

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


@pytest.mark.parametrize(
    "block_script",
    [
        """
        Storage.prototype.setItem = function () {
            throw new DOMException('Blocked setItem', 'SecurityError');
        };
        """,
        """
        Object.defineProperty(window, 'localStorage', {
            configurable: true,
            get() {
                throw new DOMException('Blocked localStorage getter', 'SecurityError');
            }
        });
        """,
    ],
)
def test_memory_fallback_when_localstorage_throws_does_not_break_board(
    browser: Browser, tmp_path: Path, block_script: str
) -> None:
    site_dir = _create_harness_dir(tmp_path, include_board=True)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.add_init_script(block_script)

        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        # Main departures board still renders 258 tiles cleanly
        assert page.locator(".tile i").count() == 258

        # Rewards fell back to memory without throwing
        state = page.evaluate("() => IDGAFRewards.getState()")
        assert state["storageMode"] == "memory"
        assert "MEMORY ONLY" in page.locator(".rewards-storage-badge").inner_text()
        assert "memory" in page.locator(".rewards-disclosure").inner_text().lower()

        # Recording events and resetting still work in memory
        updated = page.evaluate(
            "() => IDGAFRewards.recordEvent('departure', { reasonId: 'linux_distro' }).state"
        )
        assert updated["storageMode"] == "memory"
        assert updated["achievements"]["first_class_asshole"] is True
        assert updated["achievements"]["arch_angel"] is True
        assert page.locator('.rewards-card[data-unlocked="true"]').count() == 2

        page.locator(".rewards-reset-btn").click()
        after_reset = page.evaluate("() => IDGAFRewards.getState()")
        assert after_reset["unlockedCount"] == 0
        assert after_reset["storageMode"] == "memory"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_file_url_compatibility(browser: Browser, tmp_path: Path) -> None:
    site_dir = _create_harness_dir(tmp_path)
    context = browser.new_context()
    page = context.new_page()
    page_errors, console_errors, external_requests = _attach_watchers(page)

    page.goto((site_dir / "harness.html").resolve().as_uri(), wait_until="load")
    res = page.evaluate("() => IDGAFRewards.recordEvent('seat', { seat: '69B' })")
    assert res["state"]["achievements"]["mile_high_club"] is True
    assert (
        page.locator(
            '.rewards-card[data-achievement-id="mile_high_club"]'
        ).get_attribute("data-unlocked")
        == "true"
    )

    page.locator(".rewards-reset-btn").click()
    assert page.evaluate("() => IDGAFRewards.getState().unlockedCount") == 0

    assert not page_errors, page_errors
    assert not console_errors, console_errors
    assert not external_requests, external_requests
    context.close()


def test_responsive_viewports_and_reduced_motion(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path, include_board=True)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        for width in (320, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth <= window.innerWidth"
            )
            assert overflow is True, f"Horizontal overflow detected at {width}px"
            box = page.locator(".rewards-reset-btn").bounding_box()
            assert box is not None
            assert box["height"] >= 44
            assert box["x"] + box["width"] <= width + 1

        page.emulate_media(reduced_motion="reduce")
        transition_duration = page.evaluate(
            "() => getComputedStyle(document.querySelector('.rewards-card')).transitionDuration"
        )
        assert transition_duration == "0s"

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_corrupted_storage_recovery_immutability_and_mount_lifecycle(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)

        page.goto(f"{srv.base_url}/harness.html", wait_until="load")
        page.evaluate("(k) => localStorage.setItem(k, '{broken-json')", STORAGE_KEY)
        page.reload(wait_until="load")

        check = page.evaluate(
            """() => {
                const s = IDGAFRewards.getState();
                const a = IDGAFRewards.getAchievements();
                const frozenAll = Object.isFrozen(s)
                    && Object.isFrozen(s.counters)
                    && Object.isFrozen(s.reasonIds)
                    && Object.isFrozen(s.achievements)
                    && Object.isFrozen(a)
                    && Object.isFrozen(a[0]);
                const root = document.getElementById('rewards-root');
                const handle = IDGAFRewards.mount(root);
                const mountedOnce = root.querySelectorAll('.rewards-panel').length === 1;
                handle.unmount();
                const unmounted = root.querySelectorAll('.rewards-panel').length === 0;
                IDGAFRewards.mount(root);
                return {
                    visits: s.counters.visits,
                    storageMode: s.storageMode,
                    frozenAll,
                    mountedOnce,
                    unmounted,
                    remounted: root.querySelectorAll('.rewards-panel').length === 1,
                };
            }"""
        )
        assert check == {
            "visits": 1,
            "storageMode": "localStorage",
            "frozenAll": True,
            "mountedOnce": True,
            "unmounted": True,
            "remounted": True,
        }

        mid_fail = page.evaluate(
            """() => {
                Storage.prototype.setItem = function () {
                    throw new DOMException('Quota exceeded', 'QuotaExceededError');
                };
                return IDGAFRewards.recordEvent('tux_tap').state;
            }"""
        )
        assert mid_fail["storageMode"] == "memory"
        assert mid_fail["counters"]["tuxTaps"] == 1
        assert "MEMORY ONLY" in page.locator(".rewards-storage-badge").inner_text()

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()


def test_fiscal_irresponsibility_pa_announcement_privacy_persistence_and_reset(
    browser: Browser, tmp_path: Path
) -> None:
    site_dir = _create_harness_dir(tmp_path)
    headers = _parse_headers_file(HEADERS_FILE)
    with _LocalCspServer(site_dir, headers) as srv:
        context = browser.new_context()
        page = context.new_page()
        page_errors, console_errors, external_requests = _attach_watchers(page)
        page.goto(f"{srv.base_url}/harness.html", wait_until="load")

        # Reject arbitrary, non-allowlisted, and poisoned announcementId/achievementId strings
        rejected = page.evaluate(
            """() => {
                const r1 = IDGAFRewards.recordEvent('pa_announcement', {
                    announcementId: 'pa-01-boarding',
                    achievementId: 'not_an_achievement',
                    transcript: 'ArbitraryPaTranscriptText'
                });
                const r2 = IDGAFRewards.recordEvent('pa_announcement', {
                    announcementId: 'PoisonedAnnouncementString',
                    complaint: 'SecretPaComplaint'
                });
                const r3 = IDGAFRewards.recordEvent('pa_announcement', {
                    announcementId: '__proto__',
                    achievementId: 'constructor'
                });
                return { r1, r2, r3 };
            }"""
        )
        assert rejected["r1"]["recorded"] is False
        assert rejected["r2"]["recorded"] is False
        assert rejected["r3"]["recorded"] is False
        assert (
            rejected["r3"]["state"]["achievements"]["fiscal_irresponsibility"] is False
        )

        # Unlock via allowlisted announcementId (dropping any extra text fields)
        unlocked = page.evaluate(
            """() => {
                const first = IDGAFRewards.recordEvent('pa_announcement', {
                    announcementId: 'pa-50-formal-apology',
                    transcript: 'SecretTerminalTwoTranscript'
                });
                const dup = IDGAFRewards.recordEvent('pa_announcement', {
                    announcementId: 'pa-50-formal-apology'
                });
                return { first, dup };
            }"""
        )
        assert unlocked["first"]["recorded"] is True
        assert unlocked["first"]["newlyUnlocked"] == ["fiscal_irresponsibility"]
        assert (
            unlocked["first"]["state"]["achievements"]["fiscal_irresponsibility"]
            is True
        )
        assert unlocked["dup"]["recorded"] is False
        assert unlocked["dup"]["newlyUnlocked"] == []

        raw_storage = page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY)
        assert raw_storage is not None
        for forbidden in (
            "pa-50-formal-apology",
            "pa-01-boarding",
            "ArbitraryPaTranscriptText",
            "PoisonedAnnouncementString",
            "SecretPaComplaint",
            "SecretTerminalTwoTranscript",
        ):
            assert forbidden not in raw_storage
        parsed = json.loads(raw_storage)
        assert set(parsed.keys()) == {"v", "counters", "reasonIds", "achievements"}
        assert parsed["achievements"]["fiscal_irresponsibility"] is True

        # Persists across reload
        page.reload(wait_until="load")
        reloaded = page.evaluate("() => IDGAFRewards.getState()")
        assert reloaded["achievements"]["fiscal_irresponsibility"] is True
        assert (
            page.locator(
                '.rewards-card[data-achievement-id="fiscal_irresponsibility"]'
            ).get_attribute("data-unlocked")
            == "true"
        )

        # Full reset wipes localStorage and resets fiscal_irresponsibility
        page.locator(".rewards-reset-btn").click()
        assert page.evaluate("(k) => localStorage.getItem(k)", STORAGE_KEY) is None
        after_reset = page.evaluate("() => IDGAFRewards.getState()")
        assert after_reset["achievements"]["fiscal_irresponsibility"] is False

        # Also unlocks via allowlisted achievementId alone
        by_id = page.evaluate(
            """() => IDGAFRewards.recordEvent('pa_announcement', {
                achievementId: 'fiscal_irresponsibility'
            })"""
        )
        assert by_id["recorded"] is True
        assert by_id["newlyUnlocked"] == ["fiscal_irresponsibility"]
        assert by_id["state"]["achievements"]["fiscal_irresponsibility"] is True

        assert not page_errors, page_errors
        assert not console_errors, console_errors
        assert not external_requests, external_requests
        context.close()
