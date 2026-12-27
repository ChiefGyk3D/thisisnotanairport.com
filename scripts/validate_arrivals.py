#!/usr/bin/env python3
"""Validate data/arrivals.json and deterministically generate public/arrivals.js."""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "data" / "arrivals.json"
DEFAULT_OUTPUT = REPO_ROOT / "public" / "arrivals.js"
DEFAULT_SCHEDULE = REPO_ROOT / "data" / "schedule.json"

PAGE_SIZE = 6
MAX_JSON_BYTES = 1_048_576
BOARD_WIDTHS: dict[str, int] = {
    "flight": 8,
    "origin": 15,
    "gate": 3,
    "status": 12,
}
REQUIRED_TOP_KEYS = {"version", "tagline", "arrivals"}
ALLOWED_TOP_KEYS = REQUIRED_TOP_KEYS
REQUIRED_ARRIVAL_KEYS = {
    "id",
    "airline",
    "flight",
    "origin",
    "gate",
    "status",
    "fullOrigin",
    "fullStatus",
}
OPTIONAL_ARRIVAL_KEYS = {"note"}
ALLOWED_ARRIVAL_KEYS = REQUIRED_ARRIVAL_KEYS | OPTIONAL_ARRIVAL_KEYS
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FORBIDDEN_DASHES = ("\u2014", "\u2013")


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        obj[key] = value
    return obj


def _reject_non_finite(token: str) -> Any:
    raise ValueError(f"Non-standard JSON numeric constant is not allowed: {token!r}")


def _is_printable_ascii(text: str) -> bool:
    return all(32 <= ord(ch) <= 126 for ch in text)


def _has_forbidden_dash(text: str) -> bool:
    return any(ch in text for ch in FORBIDDEN_DASHES)


def _is_positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def load_json_strict(path: Path) -> dict[str, Any]:
    """Load a regular JSON file while rejecting duplicate keys and non-finite constants."""
    if not path.is_file():
        raise OSError(f"Path is not a regular file: {path}")
    size = path.stat().st_size
    if size > MAX_JSON_BYTES:
        raise ValueError(
            f"JSON file exceeds size limit ({size} > {MAX_JSON_BYTES} bytes): {path}"
        )
    raw = path.read_text(encoding="utf-8")
    data = json.loads(
        raw,
        object_pairs_hook=_reject_duplicate_keys,
        parse_constant=_reject_non_finite,
    )
    if not isinstance(data, dict):
        raise TypeError("Top-level JSON document must be an object.")
    return data


def load_arrivals(path: Path) -> dict[str, Any]:
    """Load arrivals catalog JSON strictly."""
    return load_json_strict(path)


def _load_departure_ids(schedule_path: Path | None) -> set[str]:
    if schedule_path is None or not schedule_path.is_file():
        return set()
    schedule_data = load_json_strict(schedule_path)
    departures = schedule_data.get("departures", [])
    if not isinstance(departures, list):
        return set()
    return {
        entry["id"]
        for entry in departures
        if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    }


def validate_arrivals(
    data: dict[str, Any],
    *,
    reserved_ids: set[str] | None = None,
) -> list[str]:
    """Validate canonical arrivals data and return a list of error strings."""
    errors: list[str] = []
    reserved = reserved_ids or set()

    if not isinstance(data, dict):
        return ["Top-level arrivals document must be a JSON object."]

    keys = set(data.keys())
    missing = sorted(REQUIRED_TOP_KEYS - keys)
    unknown = sorted(keys - ALLOWED_TOP_KEYS)
    if missing:
        errors.append(f"Top-level missing required key(s): {', '.join(missing)}.")
    if unknown:
        errors.append(f"Top-level unknown key(s): {', '.join(unknown)}.")

    if not _is_positive_int(data.get("version")):
        errors.append("version: must be a positive integer.")

    tagline = data.get("tagline")
    if not isinstance(tagline, str) or not tagline.strip():
        errors.append("tagline: must be a non-empty string.")
    else:
        if _has_forbidden_dash(tagline):
            errors.append("tagline: em/en dashes are not allowed.")
        if tagline != tagline.strip() or not _is_printable_ascii(tagline):
            errors.append("tagline: must be trimmed printable ASCII.")

    entries = data.get("arrivals")
    if not isinstance(entries, list):
        errors.append("arrivals: must be a JSON array.")
        return errors

    if len(entries) == 0:
        errors.append(
            f"arrivals: must contain at least one complete page ({PAGE_SIZE} rows)."
        )
        return errors

    if len(entries) % PAGE_SIZE != 0:
        errors.append(
            f"arrivals: count {len(entries)} is not a multiple of {PAGE_SIZE} "
            f"(complete {PAGE_SIZE}-row pages required)."
        )

    seen_ids: dict[str, str] = {}
    for index, entry in enumerate(entries):
        loc = f"arrivals[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{loc}: must be a JSON object.")
            continue

        entry_keys = set(entry.keys())
        missing_fields = sorted(REQUIRED_ARRIVAL_KEYS - entry_keys)
        unknown_fields = sorted(entry_keys - ALLOWED_ARRIVAL_KEYS)
        if missing_fields:
            errors.append(
                f"{loc}: missing required field(s): {', '.join(missing_fields)}."
            )
        if unknown_fields:
            errors.append(f"{loc}: unknown field(s): {', '.join(unknown_fields)}.")

        arrival_id = entry.get("id")
        if not isinstance(arrival_id, str) or not arrival_id:
            errors.append(f"{loc}.id: must be a non-empty string.")
        elif len(arrival_id) > 64 or not SLUG_RE.match(arrival_id):
            errors.append(
                f"{loc}.id: {arrival_id!r} must be a lowercase ASCII slug "
                "(matching ^[a-z0-9]+(?:-[a-z0-9]+)*$, max 64 chars)."
            )
        elif arrival_id in seen_ids:
            errors.append(
                f"{loc}.id: duplicate arrival ID {arrival_id!r} "
                f"(already defined at {seen_ids[arrival_id]})."
            )
        elif arrival_id in reserved:
            errors.append(
                f"{loc}.id: arrival ID {arrival_id!r} collides with a departure ID."
            )
        else:
            seen_ids[arrival_id] = loc

        airline = entry.get("airline")
        if not isinstance(airline, str) or not airline.strip():
            errors.append(f"{loc}.airline: must be a non-empty string.")
        elif _has_forbidden_dash(airline):
            errors.append(f"{loc}.airline: em/en dashes are not allowed.")
        elif not _is_printable_ascii(airline) or airline != airline.strip():
            errors.append(
                f"{loc}.airline: {airline!r} must be trimmed printable ASCII."
            )

        for field, max_width in BOARD_WIDTHS.items():
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{loc}.{field}: must be a non-empty string.")
                continue
            if _has_forbidden_dash(value):
                errors.append(f"{loc}.{field}: em/en dashes are not allowed.")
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

        for text_field in ("fullOrigin", "fullStatus", "note"):
            if text_field not in entry:
                continue
            text_val = entry[text_field]
            if not isinstance(text_val, str) or not text_val.strip():
                errors.append(f"{loc}.{text_field}: must be a non-empty string.")
                continue
            if _has_forbidden_dash(text_val):
                errors.append(f"{loc}.{text_field}: em/en dashes are not allowed.")
            if text_val != text_val.strip() or not _is_printable_ascii(text_val):
                errors.append(
                    f"{loc}.{text_field}: {text_val!r} must be trimmed printable ASCII."
                )

    return errors


def _canonical_arrivals(data: dict[str, Any]) -> dict[str, Any]:
    def _clean_row(entry: dict[str, Any]) -> dict[str, str]:
        ordered: dict[str, str] = {
            "id": entry["id"],
            "airline": entry["airline"],
            "flight": entry["flight"],
            "origin": entry["origin"],
            "gate": entry["gate"],
            "status": entry["status"],
            "fullOrigin": entry["fullOrigin"],
            "fullStatus": entry["fullStatus"],
        }
        if "note" in entry:
            ordered["note"] = entry["note"]
        return ordered

    return {
        "version": data["version"],
        "tagline": data["tagline"],
        "arrivals": [_clean_row(item) for item in data["arrivals"]],
    }


def _safe_json_for_js(obj: Any) -> str:
    rendered = json.dumps(obj, indent=2, ensure_ascii=True)
    return rendered.replace("</", "<\\/")


_ARRIVALS_JS_TEMPLATE = r"""// GENERATED FILE - DO NOT EDIT DIRECTLY.
// Source: data/arrivals.json
// Regenerate: python3 scripts/validate_arrivals.py --write
(function initIDGAFArrivals(globalScope) {
  'use strict';

  const PAGE_SIZE = 6;
  const WIDTHS = Object.freeze([5, 8, 15, 3, 12]);
  const TABS = Object.freeze({
    DEPARTURES: 'departures',
    ARRIVALS: 'arrivals',
  });
  const DEPARTURES_TAGLINE = "There's no need to announce your departure.";

  const RAW_CATALOG = __CATALOG_JSON__;

  const TAGLINE = RAW_CATALOG.tagline;
  const ARRIVALS = Object.freeze(
    RAW_CATALOG.arrivals.map((entry) =>
      Object.freeze({
        id: entry.id,
        airline: entry.airline,
        flight: entry.flight,
        origin: entry.origin,
        gate: entry.gate,
        status: entry.status,
        fullOrigin: entry.fullOrigin,
        fullStatus: entry.fullStatus,
        note: entry.note || '',
        kind: 'arrival',
      })
    )
  );

  const ARRIVALS_BY_ID = Object.freeze(
    Object.fromEntries(ARRIVALS.map((entry) => [entry.id, entry]))
  );

  const ARRIVAL_BOARD_ROWS = Object.freeze(
    ARRIVALS.map((entry) =>
      Object.freeze([entry.flight, entry.origin, entry.gate, entry.status])
    )
  );

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function isArrivalId(id) {
    return (
      typeof id === 'string' &&
      Object.prototype.hasOwnProperty.call(ARRIVALS_BY_ID, id)
    );
  }

  function isArrivalEntry(entry) {
    if (!entry) return false;
    if (typeof entry === 'string') return isArrivalId(entry);
    if (typeof entry !== 'object') return false;
    if (entry.kind === 'arrival') return true;
    if (typeof entry.id === 'string' && isArrivalId(entry.id)) return true;
    return typeof entry.origin === 'string' && typeof entry.dest !== 'string';
  }

  function formatRowAriaLabel(kind, entry, timeText) {
    const isArrival = kind === 'arrival' || isArrivalEntry(entry);
    const timeVal = timeText || entry.time || '00:00';
    const flightVal = String(entry.flight || '');
    const gateVal = String(entry.gate || '');
    if (isArrival) {
      const originVal = String(entry.fullOrigin || entry.origin || '');
      const statusVal = String(entry.fullStatus || entry.status || '');
      return (
        'Time ' +
        timeVal +
        ', Flight ' +
        flightVal +
        ', Origin ' +
        originVal +
        ', Gate ' +
        gateVal +
        ', Status ' +
        statusVal
      );
    }
    const destVal = String(entry.fullDest || entry.dest || '');
    const statusVal = String(entry.fullStatus || entry.status || '');
    return (
      'Time ' +
      timeVal +
      ', Flight ' +
      flightVal +
      ', Destination ' +
      destVal +
      ', Gate ' +
      gateVal +
      ', Status ' +
      statusVal
    );
  }

  function normalizeDeparture(entry, index, timeText) {
    if (Array.isArray(entry)) {
      const flight = String(entry[0] || '');
      const dest = String(entry[1] || '');
      const gate = String(entry[2] || '');
      const status = String(entry[3] || '');
      return Object.freeze({
        id: 'departure-' + index,
        airline: 'IDGAF Airlines',
        flight,
        dest: dest.toUpperCase(),
        gate,
        status: status.toUpperCase(),
        fullDest: dest,
        fullStatus: status,
        time: timeText,
        kind: 'departure',
      });
    }
    const flight = String(entry.flight || '');
    const dest = String(entry.dest || '');
    const gate = String(entry.gate || '');
    const status = String(entry.status || '');
    return Object.freeze({
      id: String(entry.id || 'departure-' + index),
      airline: String(entry.airline || 'IDGAF Airlines'),
      flight,
      dest: dest.toUpperCase(),
      gate,
      status: status.toUpperCase(),
      fullDest: String(entry.fullDest || dest),
      fullStatus: String(entry.fullStatus || status),
      time: timeText,
      kind: 'departure',
    });
  }

  function normalizeArrival(entry, index, timeText) {
    const flight = String(entry.flight || '');
    const origin = String(entry.origin || '');
    const gate = String(entry.gate || '');
    const status = String(entry.status || '');
    return Object.freeze({
      id: String(entry.id || 'arrival-' + index),
      airline: String(entry.airline || 'IDGAF Airlines'),
      flight,
      origin: origin.toUpperCase(),
      gate,
      status: status.toUpperCase(),
      fullOrigin: String(entry.fullOrigin || origin),
      fullStatus: String(entry.fullStatus || status),
      note: String(entry.note || ''),
      time: timeText,
      kind: 'arrival',
    });
  }

  function resolveDefaultDepartures() {
    if (
      globalScope.SCHEDULE &&
      Array.isArray(globalScope.SCHEDULE.departures) &&
      globalScope.SCHEDULE.departures.length >= PAGE_SIZE
    ) {
      return globalScope.SCHEDULE.departures;
    }
    if (typeof flights !== 'undefined' && Array.isArray(flights)) {
      return flights;
    }
    return [];
  }

  function resolveSeconds(rawSeconds) {
    const candidate =
      rawSeconds !== undefined
        ? rawSeconds
        : typeof SECONDS !== 'undefined'
          ? SECONDS
          : 14;
    const numeric = Number(candidate);
    if (!Number.isFinite(numeric) || numeric < 1 || numeric > 60) {
      return 14;
    }
    return numeric;
  }

  function resolveExitUrl(rawExitUrl) {
    if (typeof rawExitUrl === 'string' && rawExitUrl.startsWith('https://')) {
      return rawExitUrl;
    }
    if (typeof EXIT_URL !== 'undefined' && typeof EXIT_URL === 'string') {
      return EXIT_URL;
    }
    return '';
  }

  function createEl(doc, parent, tag, cls) {
    const el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (parent) parent.append(el);
    return el;
  }

  function mountTabController(options) {
    const opts = options || {};
    const doc = opts.root || globalScope.document;
    const boardSection = opts.boardSection || doc.querySelector('section');
    const barEl =
      opts.barEl || (boardSection ? boardSection.querySelector('.bar') : null);
    const headingEl =
      opts.headingEl || (barEl ? barEl.querySelector('h2') : null);
    const taglineEl = opts.taglineEl || doc.querySelector('header p');
    const columnHeaderEl =
      opts.columnHeaderEl ||
      (boardSection
        ? boardSection.querySelector('.labels span:nth-child(3)')
        : null);
    const rowsContainer = opts.rowsContainer || doc.getElementById('rows');
    const dotsContainer = opts.dotsContainer || doc.getElementById('dots');
    const pageEl = opts.pageEl || doc.getElementById('page');
    const prevBtn = opts.prevBtn || doc.getElementById('prev');
    const nextBtn = opts.nextBtn || doc.getElementById('next');
    const pauseBtn = opts.pauseBtn || doc.getElementById('pause');
    const leaveBtn = opts.leaveBtn || doc.getElementById('leave');
    const footerCopyEl =
      opts.footerCopyEl || doc.querySelector('footer > div');
    const passDialog = opts.passDialog || doc.querySelector('dialog');
    const passDestEl = opts.passDestEl || doc.getElementById('dest');
    const passDetailsEl = opts.passDetailsEl || doc.getElementById('details');
    const closePassBtn = opts.closePassBtn || doc.getElementById('close');
    const printPassBtn = opts.printPassBtn || doc.getElementById('print');
    const exitLinkEl = opts.exitLinkEl || doc.getElementById('exit');
    const timeEl = opts.timeEl || doc.querySelector('time');

    const seconds = resolveSeconds(opts.seconds);
    const exitUrl = resolveExitUrl(opts.exitUrl);
    if (exitLinkEl && exitUrl && !exitLinkEl.getAttribute('href')) {
      exitLinkEl.setAttribute('href', exitUrl);
    }

    const clockFormatter = new Intl.DateTimeFormat('en-GB', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hourCycle: 'h23',
    });

    let clockTimer = null;
    const manageClock =
      opts.manageClock !== undefined
        ? Boolean(opts.manageClock)
        : Boolean(timeEl && !timeEl.textContent);
    if (manageClock && timeEl) {
      const updateClock = () => {
        timeEl.textContent = clockFormatter.format(new Date());
      };
      updateClock();
      clockTimer = globalScope.setInterval(updateClock, 1000);
    }

    const baseStart = Math.ceil(Date.now() / 300000) * 300000 - 900000;
    const rawDepartures =
      Array.isArray(opts.departures) && opts.departures.length >= PAGE_SIZE
        ? opts.departures
        : resolveDefaultDepartures();
    const rawArrivals =
      Array.isArray(opts.arrivals) && opts.arrivals.length >= PAGE_SIZE
        ? opts.arrivals
        : ARRIVALS;

    const departuresData = rawDepartures.map((entry, idx) =>
      normalizeDeparture(
        entry,
        idx,
        clockFormatter.format(baseStart + idx * 300000).slice(0, 5)
      )
    );
    const arrivalsData = rawArrivals.map((entry, idx) =>
      normalizeArrival(
        entry,
        idx,
        clockFormatter.format(baseStart + idx * 300000).slice(0, 5)
      )
    );

    const motion = globalScope.matchMedia('(prefers-reduced-motion: reduce)');
    const compact = globalScope.matchMedia('(max-width: 760px)');
    const tileState = new WeakMap();

    const departuresTagline =
      opts.departuresTagline ||
      (taglineEl && taglineEl.textContent.trim()) ||
      DEPARTURES_TAGLINE;

    let activeTab =
      opts.initialTab === TABS.ARRIVALS ? TABS.ARRIVALS : TABS.DEPARTURES;
    let paused = motion.matches;
    let timer = null;
    let lastFocus = null;
    let destroyed = false;
    const pageByTab = {
      departures: 0,
      arrivals: 0,
    };

    // Build or adopt the 6 split-flap board rows (258 cells).
    let rows = [];
    if (rowsContainer) {
      const existingRows = Array.from(rowsContainer.querySelectorAll('.row'));
      if (existingRows.length === PAGE_SIZE) {
        rows = existingRows.map((row) => {
          row.setAttribute('role', 'img');
          const fields = Array.from(row.querySelectorAll('.field'));
          const cells = fields.map((field) => {
            field.setAttribute('aria-hidden', 'true');
            return Array.from(field.querySelectorAll('.tile'));
          });
          return { row, cells };
        });
      } else {
        rowsContainer.replaceChildren();
        rows = Array.from({ length: PAGE_SIZE }, () => {
          const row = createEl(doc, rowsContainer, 'div', 'grid row');
          row.setAttribute('role', 'img');
          const cells = WIDTHS.map((width) => {
            const field = createEl(doc, row, 'div', 'field');
            field.setAttribute('aria-hidden', 'true');
            return Array.from({ length: width }, () =>
              createEl(doc, field, 'span', 'tile')
            );
          });
          return { row, cells };
        });
      }
    }

    // Build scoped toolbar (role="tablist") and accessible status/notice elements.
    const toolbarEl = createEl(doc, null, 'div', 'arrivals-toolbar');
    const tablistEl = createEl(doc, toolbarEl, 'div', 'arrivals-tablist');
    tablistEl.setAttribute('role', 'tablist');
    tablistEl.setAttribute('aria-label', 'Flight board view');

    const tabDeparturesBtn = createEl(
      doc,
      tablistEl,
      'button',
      'arrivals-tab'
    );
    tabDeparturesBtn.type = 'button';
    tabDeparturesBtn.id = 'tab-departures';
    tabDeparturesBtn.setAttribute('role', 'tab');
    tabDeparturesBtn.dataset.tab = TABS.DEPARTURES;
    tabDeparturesBtn.textContent = 'Departures';

    const tabArrivalsBtn = createEl(doc, tablistEl, 'button', 'arrivals-tab');
    tabArrivalsBtn.type = 'button';
    tabArrivalsBtn.id = 'tab-arrivals';
    tabArrivalsBtn.setAttribute('role', 'tab');
    tabArrivalsBtn.dataset.tab = TABS.ARRIVALS;
    tabArrivalsBtn.textContent = 'Arrivals';

    const modeBadgeEl = createEl(doc, toolbarEl, 'span', 'arrivals-mode-badge');
    modeBadgeEl.setAttribute('aria-hidden', 'true');

    let fallbackTaglineEl = null;
    if (!taglineEl) {
      fallbackTaglineEl = createEl(doc, toolbarEl, 'p', 'arrivals-tagline');
      fallbackTaglineEl.hidden = true;
    }

    const srStatusEl = createEl(doc, toolbarEl, 'div', 'arrivals-sr-only');
    srStatusEl.setAttribute('role', 'status');
    srStatusEl.setAttribute('aria-live', 'polite');
    srStatusEl.setAttribute('aria-atomic', 'true');

    if (boardSection) {
      if (barEl && barEl.parentElement === boardSection) {
        barEl.insertAdjacentElement('afterend', toolbarEl);
      } else {
        boardSection.prepend(toolbarEl);
      }
    }

    const noticeEl = createEl(doc, null, 'div', 'arrivals-notice');
    noticeEl.id = 'arrivals-notice';
    noticeEl.setAttribute('role', 'region');
    noticeEl.setAttribute('aria-labelledby', 'arrivals-notice-title');
    noticeEl.hidden = true;

    const noticeTitleEl = createEl(
      doc,
      noticeEl,
      'h3',
      'arrivals-notice-title'
    );
    noticeTitleEl.id = 'arrivals-notice-title';

    const noticeBodyEl = createEl(doc, noticeEl, 'p', 'arrivals-notice-body');
    const noticeActionsEl = createEl(
      doc,
      noticeEl,
      'div',
      'arrivals-notice-actions'
    );

    const noticeSwitchBtn = createEl(
      doc,
      noticeActionsEl,
      'button',
      'arrivals-notice-btn arrivals-notice-btn--primary'
    );
    noticeSwitchBtn.type = 'button';
    noticeSwitchBtn.dataset.action = 'switch-departures';
    noticeSwitchBtn.textContent = 'Switch to Departures';

    const noticeDismissBtn = createEl(
      doc,
      noticeActionsEl,
      'button',
      'arrivals-notice-btn arrivals-notice-btn--secondary'
    );
    noticeDismissBtn.type = 'button';
    noticeDismissBtn.dataset.action = 'dismiss-notice';
    noticeDismissBtn.textContent = 'Stay on Arrivals';

    if (boardSection) {
      boardSection.append(noticeEl);
    }

    function getTileState(tile) {
      let state = tileState.get(tile);
      if (!state) {
        state = { token: 0, anims: [] };
        tileState.set(tile, state);
      }
      return state;
    }

    function cancelTileAnimations(tile, state) {
      state.anims.forEach((anim) => {
        anim.onfinish = null;
        anim.oncancel = null;
        try {
          anim.cancel();
        } catch {}
      });
      state.anims = [];
      if (typeof tile.getAnimations === 'function') {
        tile.getAnimations({ subtree: true }).forEach((anim) => {
          anim.onfinish = null;
          anim.oncancel = null;
          try {
            anim.cancel();
          } catch {}
        });
      }
    }

    function makeFace(tile, letter, cls) {
      const part = createEl(doc, tile, 'i', cls || '');
      part.textContent = letter;
      return part;
    }

    function isFieldVisible(field) {
      if (doc.hidden || !field) return false;
      if (
        typeof field.getClientRects === 'function' &&
        field.getClientRects().length === 0
      ) {
        return false;
      }
      return globalScope.getComputedStyle(field).display !== 'none';
    }

    function settleTile(tile) {
      const state = getTileState(tile);
      state.token += 1;
      cancelTileAnimations(tile, state);
      const letter =
        tile.dataset.letter === undefined ? ' ' : tile.dataset.letter;
      if (
        tile.childElementCount === 1 &&
        tile.firstElementChild.tagName === 'I' &&
        tile.firstElementChild.className === '' &&
        tile.firstElementChild.textContent === letter
      ) {
        return;
      }
      tile.replaceChildren();
      makeFace(tile, letter, '');
    }

    function settleAll() {
      rows.forEach(({ cells }) => {
        cells.forEach((list) => list.forEach(settleTile));
      });
    }

    function settleHiddenTiles() {
      rows.forEach(({ cells }) => {
        cells.forEach((list) => {
          if (list.length && !isFieldVisible(list[0].parentElement)) {
            list.forEach(settleTile);
          }
        });
      });
    }

    function flap(tile, ch, delay, visible, allowAnimate) {
      const state = getTileState(tile);
      const old = tile.dataset.letter;
      if (old === ch) {
        if (
          motion.matches ||
          !visible ||
          !allowAnimate ||
          tile.childElementCount !== 1
        ) {
          settleTile(tile);
        }
        return;
      }
      state.token += 1;
      const token = state.token;
      cancelTileAnimations(tile, state);
      tile.dataset.letter = ch;
      tile.replaceChildren();
      makeFace(tile, ch, '');
      if (
        old === undefined ||
        motion.matches ||
        !visible ||
        !allowAnimate ||
        typeof tile.animate !== 'function'
      ) {
        return;
      }
      const base = makeFace(tile, old, 'bottom');
      const top = makeFace(tile, old, 'top');
      const bottom = makeFace(tile, ch, 'bottom');
      let topAnim;
      let bottomAnim;
      try {
        topAnim = top.animate(
          [{ transform: 'rotateX(0deg)' }, { transform: 'rotateX(-90deg)' }],
          { duration: 130, delay, fill: 'both', easing: 'ease-in' }
        );
        bottomAnim = bottom.animate(
          [{ transform: 'rotateX(90deg)' }, { transform: 'rotateX(0deg)' }],
          { duration: 165, delay: delay + 130, fill: 'both', easing: 'ease-out' }
        );
      } catch {
        settleTile(tile);
        return;
      }
      state.anims = [topAnim, bottomAnim];
      const cleanup = () => {
        if (state.token !== token) return;
        cancelTileAnimations(tile, state);
        base.remove();
        top.remove();
        bottom.remove();
        if (
          tile.childElementCount !== 1 ||
          tile.firstElementChild.tagName !== 'I' ||
          tile.firstElementChild.className !== '' ||
          tile.firstElementChild.textContent !== tile.dataset.letter
        ) {
          tile.replaceChildren();
          makeFace(tile, tile.dataset.letter, '');
        }
      };
      bottomAnim.onfinish = cleanup;
      bottomAnim.oncancel = cleanup;
      topAnim.oncancel = cleanup;
    }

    function getActiveData(tab) {
      const targetTab = tab || activeTab;
      return targetTab === TABS.ARRIVALS ? arrivalsData : departuresData;
    }

    function getActivePages(tab) {
      const data = getActiveData(tab);
      return Math.max(1, Math.floor(data.length / PAGE_SIZE));
    }

    function getCurrentPageRows(tab) {
      const targetTab = tab || activeTab;
      const data = getActiveData(targetTab);
      const totalPages = getActivePages(targetTab);
      const pageIndex = ((pageByTab[targetTab] % totalPages) + totalPages) % totalPages;
      return data.slice(pageIndex * PAGE_SIZE, (pageIndex + 1) * PAGE_SIZE);
    }

    function rebuildDots() {
      if (!dotsContainer) return [];
      const totalPages = getActivePages(activeTab);
      const currentPage = pageByTab[activeTab];
      dotsContainer.replaceChildren();
      return Array.from({ length: totalPages }, (_, idx) => {
        const dot = createEl(doc, dotsContainer, 'i', idx === currentPage ? 'on' : '');
        return dot;
      });
    }

    function updateDots() {
      if (!dotsContainer) return;
      const totalPages = getActivePages(activeTab);
      if (dotsContainer.childElementCount !== totalPages) {
        rebuildDots();
        return;
      }
      const currentPage = pageByTab[activeTab];
      Array.from(dotsContainer.children).forEach((dot, idx) => {
        dot.className = idx === currentPage ? 'on' : '';
      });
    }

    function isDialogOpen() {
      return Boolean(passDialog && passDialog.open);
    }

    function arm() {
      globalScope.clearTimeout(timer);
      timer = null;
      if (destroyed) return;
      if (!paused && !doc.hidden && !isDialogOpen()) {
        timer = globalScope.setTimeout(() => show(1), seconds * 1000);
      }
    }

    function renderFooterChrome() {
      const isArrivals = activeTab === TABS.ARRIVALS;
      if (footerCopyEl) {
        footerCopyEl.replaceChildren();
        const strong = createEl(doc, footerCopyEl, 'strong', '');
        strong.textContent = isArrivals ? 'Back already?' : 'Still leaving?';
        footerCopyEl.append(
          doc.createTextNode(
            isArrivals
              ? ' Arrivals do not get a departure boarding pass.'
              : ' Your boarding pass is ready.'
          )
        );
      }
      if (leaveBtn) {
        leaveBtn.dataset.boardMode = activeTab;
        leaveBtn.replaceChildren();
        if (isArrivals) {
          leaveBtn.append(doc.createTextNode('Arrivals Desk Info'));
        } else {
          leaveBtn.append(doc.createTextNode('Proceed to Fuck Off '));
          const arrow = createEl(doc, leaveBtn, 'span', '');
          arrow.textContent = '\u279c';
        }
      }
    }

    function renderChrome() {
      const isArrivals = activeTab === TABS.ARRIVALS;
      tabDeparturesBtn.setAttribute('aria-selected', String(!isArrivals));
      tabDeparturesBtn.tabIndex = isArrivals ? -1 : 0;
      tabArrivalsBtn.setAttribute('aria-selected', String(isArrivals));
      tabArrivalsBtn.tabIndex = isArrivals ? 0 : -1;

      if (boardSection) {
        boardSection.setAttribute(
          'aria-label',
          isArrivals ? 'Arrivals board' : 'Departures board'
        );
        boardSection.dataset.boardTab = activeTab;
      }
      if (headingEl) {
        headingEl.textContent = isArrivals ? 'ARRIVALS' : 'DEPARTURES';
      }
      if (columnHeaderEl) {
        columnHeaderEl.textContent = isArrivals ? 'Origin' : 'Destination';
      }
      if (taglineEl) {
        taglineEl.textContent = isArrivals ? TAGLINE : departuresTagline;
      } else if (fallbackTaglineEl) {
        fallbackTaglineEl.textContent = TAGLINE;
        fallbackTaglineEl.hidden = !isArrivals;
      }

      modeBadgeEl.textContent = isArrivals
        ? 'INBOUND ONLY'
        : 'OUTBOUND BOARD';
      modeBadgeEl.classList.toggle('arrivals-mode-badge--active', isArrivals);

      renderFooterChrome();
    }

    function show(step, renderOpts) {
      if (destroyed) return;
      const totalPages = getActivePages(activeTab);
      pageByTab[activeTab] =
        (pageByTab[activeTab] + step + totalPages) % totalPages;
      const currentPage = pageByTab[activeTab];
      const pageRows = getCurrentPageRows(activeTab);
      const allowAnimate =
        renderOpts && renderOpts.animate !== undefined
          ? Boolean(renderOpts.animate)
          : !motion.matches;

      rows.forEach(({ row, cells }, r) => {
        const entry = pageRows[r];
        if (!entry) return;
        const place =
          activeTab === TABS.ARRIVALS ? entry.origin : entry.dest;
        const values = [
          entry.time,
          entry.flight,
          place,
          entry.gate,
          entry.status,
        ];
        row.dataset.flightId = entry.id;
        row.dataset.boardKind = entry.kind;
        row.setAttribute(
          'aria-label',
          formatRowAriaLabel(entry.kind, entry, entry.time)
        );
        cells.forEach((list, c) => {
          const visible = list.length
            ? isFieldVisible(list[0].parentElement)
            : false;
          list.forEach((tile, i) => {
            const delay = r * 85 + c * 55 + i * 13 + Math.random() * 65;
            flap(tile, values[c][i] || ' ', delay, visible, allowAnimate);
          });
        });
      });

      updateDots();
      if (pageEl) {
        pageEl.textContent =
          'PAGE ' + pad2(currentPage + 1) + ' / ' + pad2(totalPages);
      }
      if (typeof opts.clatter === 'function' && allowAnimate) {
        opts.clatter();
      }
      arm();
    }

    function setPaused(value) {
      paused = Boolean(value);
      if (pauseBtn) {
        pauseBtn.textContent = paused ? '' : 'II';
        pauseBtn.classList.toggle('play', paused);
        pauseBtn.setAttribute(
          'aria-label',
          paused ? 'Resume rotation' : 'Pause rotation'
        );
      }
      arm();
    }

    function hideNotice(restoreFocus) {
      if (noticeEl.hidden) return;
      noticeEl.hidden = true;
      if (restoreFocus && lastFocus && lastFocus.isConnected) {
        const target = lastFocus;
        lastFocus = null;
        if (typeof target.focus === 'function') target.focus();
      }
    }

    function showArrivalsNotice(row, focusAction) {
      const flightText = row ? row.flight : 'INBOUND';
      const originText = row ? row.fullOrigin || row.origin : 'Unknown Origin';
      noticeTitleEl.textContent = 'ARRIVALS DESK: NO DEPARTURE PASS ISSUED';
      noticeBodyEl.textContent =
        'Flight ' +
        flightText +
        ' from ' +
        originText +
        ' is an arrival, not a departure. Boarding passes are only issued from the Departures board.';
      noticeEl.hidden = false;
      srStatusEl.textContent =
        'No departure boarding pass issued for arrival ' +
        flightText +
        '. Switch to Departures to issue a boarding pass.';
      if (focusAction && typeof noticeSwitchBtn.focus === 'function') {
        noticeSwitchBtn.focus();
      }
    }

    function restorePassFocus() {
      const target =
        lastFocus && lastFocus.isConnected ? lastFocus : leaveBtn;
      lastFocus = null;
      if (target && typeof target.focus === 'function') {
        target.focus();
      }
    }

    function closePass() {
      if (!isDialogOpen()) return;
      passDialog.close();
      arm();
      restorePassFocus();
    }

    function requestBoardingPass(explicitEntry) {
      const isExplicitArrival = explicitEntry
        ? isArrivalEntry(explicitEntry)
        : false;
      if (activeTab === TABS.ARRIVALS || isExplicitArrival) {
        if (isDialogOpen()) {
          passDialog.close();
        }
        let targetRow = null;
        if (typeof explicitEntry === 'string' && isArrivalId(explicitEntry)) {
          targetRow = ARRIVALS_BY_ID[explicitEntry];
        } else if (explicitEntry && typeof explicitEntry === 'object') {
          targetRow = explicitEntry;
        } else {
          const currentRows = getCurrentPageRows(TABS.ARRIVALS);
          targetRow = currentRows[2] || currentRows[0] || ARRIVALS[0];
        }
        showArrivalsNotice(targetRow, true);
        return {
          allowed: false,
          reason: 'arrivals-no-boarding-pass',
          tab: activeTab,
          row: targetRow,
        };
      }

      hideNotice(false);
      const currentRows = getCurrentPageRows(TABS.DEPARTURES);
      const row =
        explicitEntry && typeof explicitEntry === 'object'
          ? explicitEntry
          : currentRows[2] || currentRows[0];

      if (!row || isArrivalEntry(row)) {
        showArrivalsNotice(row, true);
        return {
          allowed: false,
          reason: 'arrivals-no-boarding-pass',
          tab: activeTab,
          row,
        };
      }

      if (typeof opts.onDeparturePass === 'function') {
        opts.onDeparturePass(row);
      } else if (passDialog) {
        if (passDestEl) passDestEl.textContent = row.dest;
        if (passDetailsEl) {
          passDetailsEl.textContent =
            row.flight + '  /  GATE ' + row.gate + '  /  ' + row.time;
        }
        if (!passDialog.open && typeof passDialog.showModal === 'function') {
          passDialog.showModal();
        }
        arm();
      }
      return {
        allowed: true,
        reason: 'departure-pass-issued',
        tab: activeTab,
        row,
      };
    }

    function switchTab(nextTab, switchOpts) {
      const sOpts = switchOpts || {};
      if (nextTab !== TABS.DEPARTURES && nextTab !== TABS.ARRIVALS) {
        throw new RangeError('Unsupported board tab: ' + String(nextTab));
      }
      const prevTab = activeTab;
      if (prevTab === nextTab && !sOpts.force) {
        if (sOpts.focusTab) {
          const btn =
            nextTab === TABS.ARRIVALS ? tabArrivalsBtn : tabDeparturesBtn;
          btn.focus();
        }
        return getState();
      }

      globalScope.clearTimeout(timer);
      timer = null;

      if (typeof opts.onCancelAnimations === 'function') {
        opts.onCancelAnimations();
      }
      settleAll();

      if (nextTab === TABS.ARRIVALS && isDialogOpen()) {
        passDialog.close();
      }
      if (nextTab === TABS.DEPARTURES) {
        hideNotice(false);
      }

      activeTab = nextTab;
      renderChrome();
      rebuildDots();

      const animate =
        sOpts.animate !== undefined
          ? Boolean(sOpts.animate)
          : !motion.matches && !sOpts.initial;
      show(0, { animate });

      const totalPages = getActivePages(activeTab);
      const currentPage = pageByTab[activeTab];
      srStatusEl.textContent =
        activeTab === TABS.ARRIVALS
          ? 'Arrivals board. ' +
            TAGLINE +
            ' Page ' +
            (currentPage + 1) +
            ' of ' +
            totalPages +
            '.'
          : 'Departures board. Page ' +
            (currentPage + 1) +
            ' of ' +
            totalPages +
            '.';

      if (sOpts.focusTab) {
        const btn =
          activeTab === TABS.ARRIVALS ? tabArrivalsBtn : tabDeparturesBtn;
        btn.focus();
      }
      if (typeof opts.onTabChange === 'function') {
        opts.onTabChange({
          tab: activeTab,
          prevTab,
          page: currentPage,
          pages: totalPages,
        });
      }
      return getState();
    }

    function getState() {
      return Object.freeze({
        tab: activeTab,
        page: pageByTab[activeTab],
        pages: getActivePages(activeTab),
        pageByTab: Object.freeze({
          departures: pageByTab.departures,
          arrivals: pageByTab.arrivals,
        }),
        paused,
        noticeOpen: !noticeEl.hidden,
      });
    }

    // Event listeners
    const onTabDeparturesClick = () => switchTab(TABS.DEPARTURES);
    const onTabArrivalsClick = () => switchTab(TABS.ARRIVALS);
    const onTablistKeydown = (event) => {
      if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
        event.preventDefault();
        switchTab(
          activeTab === TABS.DEPARTURES ? TABS.ARRIVALS : TABS.DEPARTURES,
          { focusTab: true }
        );
      } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
        event.preventDefault();
        switchTab(
          activeTab === TABS.DEPARTURES ? TABS.ARRIVALS : TABS.DEPARTURES,
          { focusTab: true }
        );
      } else if (event.key === 'Home') {
        event.preventDefault();
        switchTab(TABS.DEPARTURES, { focusTab: true });
      } else if (event.key === 'End') {
        event.preventDefault();
        switchTab(TABS.ARRIVALS, { focusTab: true });
      }
    };
    const onPrevClick = () => show(-1);
    const onNextClick = () => show(1);
    const onPauseClick = () => setPaused(!paused);
    const onLeaveClick = () => {
      lastFocus =
        doc.activeElement instanceof globalScope.HTMLElement &&
        doc.activeElement !== doc.body
          ? doc.activeElement
          : leaveBtn;
      requestBoardingPass();
    };
    const onNoticeSwitchClick = () => {
      hideNotice(false);
      switchTab(TABS.DEPARTURES, { focusTab: true });
    };
    const onNoticeDismissClick = () => hideNotice(true);
    const onDocKeydown = (event) => {
      if (event.key === 'Escape' && !noticeEl.hidden) {
        event.preventDefault();
        hideNotice(true);
      }
    };
    const onMotionChange = () => {
      if (motion.matches) {
        settleAll();
        setPaused(true);
      }
    };
    const onVisibilityChange = () => {
      if (doc.hidden) {
        settleAll();
      }
      arm();
    };
    const onPassCancel = (event) => {
      event.preventDefault();
      closePass();
    };
    const onPassClose = () => {
      arm();
      if (lastFocus) restorePassFocus();
    };
    const onPrintClick = () => {
      if (typeof globalScope.print === 'function') globalScope.print();
    };

    tabDeparturesBtn.addEventListener('click', onTabDeparturesClick);
    tabArrivalsBtn.addEventListener('click', onTabArrivalsClick);
    tablistEl.addEventListener('keydown', onTablistKeydown);
    noticeSwitchBtn.addEventListener('click', onNoticeSwitchClick);
    noticeDismissBtn.addEventListener('click', onNoticeDismissClick);
    doc.addEventListener('keydown', onDocKeydown);

    if (prevBtn) prevBtn.addEventListener('click', onPrevClick);
    if (nextBtn) nextBtn.addEventListener('click', onNextClick);
    if (pauseBtn) pauseBtn.addEventListener('click', onPauseClick);
    if (leaveBtn) leaveBtn.addEventListener('click', onLeaveClick);
    if (closePassBtn) closePassBtn.addEventListener('click', closePass);
    if (printPassBtn) printPassBtn.addEventListener('click', onPrintClick);
    if (passDialog) {
      passDialog.addEventListener('cancel', onPassCancel);
      passDialog.addEventListener('close', onPassClose);
    }

    if (typeof motion.addEventListener === 'function') {
      motion.addEventListener('change', onMotionChange);
    }
    if (typeof compact.addEventListener === 'function') {
      compact.addEventListener('change', settleHiddenTiles);
    }
    globalScope.addEventListener('resize', settleHiddenTiles);
    doc.addEventListener('visibilitychange', onVisibilityChange);

    // Initial render
    setPaused(paused);
    switchTab(activeTab, { force: true, initial: true, animate: false });

    function destroy() {
      destroyed = true;
      globalScope.clearTimeout(timer);
      timer = null;
      if (clockTimer !== null) {
        globalScope.clearInterval(clockTimer);
        clockTimer = null;
      }
      settleAll();
      tabDeparturesBtn.removeEventListener('click', onTabDeparturesClick);
      tabArrivalsBtn.removeEventListener('click', onTabArrivalsClick);
      tablistEl.removeEventListener('keydown', onTablistKeydown);
      noticeSwitchBtn.removeEventListener('click', onNoticeSwitchClick);
      noticeDismissBtn.removeEventListener('click', onNoticeDismissClick);
      doc.removeEventListener('keydown', onDocKeydown);
      if (prevBtn) prevBtn.removeEventListener('click', onPrevClick);
      if (nextBtn) nextBtn.removeEventListener('click', onNextClick);
      if (pauseBtn) pauseBtn.removeEventListener('click', onPauseClick);
      if (leaveBtn) leaveBtn.removeEventListener('click', onLeaveClick);
      if (closePassBtn) closePassBtn.removeEventListener('click', closePass);
      if (printPassBtn) printPassBtn.removeEventListener('click', onPrintClick);
      if (passDialog) {
        passDialog.removeEventListener('cancel', onPassCancel);
        passDialog.removeEventListener('close', onPassClose);
      }
      if (typeof motion.removeEventListener === 'function') {
        motion.removeEventListener('change', onMotionChange);
      }
      if (typeof compact.removeEventListener === 'function') {
        compact.removeEventListener('change', settleHiddenTiles);
      }
      globalScope.removeEventListener('resize', settleHiddenTiles);
      doc.removeEventListener('visibilitychange', onVisibilityChange);
      toolbarEl.remove();
      noticeEl.remove();
    }

    return Object.freeze({
      switchTab,
      show,
      setPaused,
      settleAll,
      requestBoardingPass,
      getState,
      getCurrentPageRows,
      destroy,
    });
  }

  globalScope.IDGAFArrivals = Object.freeze({
    VERSION: RAW_CATALOG.version,
    PAGE_SIZE,
    TAGLINE,
    DEPARTURES_TAGLINE,
    TABS,
    ARRIVALS,
    ARRIVALS_BY_ID,
    ARRIVAL_BOARD_ROWS,
    isArrivalId,
    isArrivalEntry,
    formatRowAriaLabel,
    mountTabController,
  });
})(typeof window !== 'undefined' ? window : globalThis);
"""


def render_arrivals_js(data: dict[str, Any]) -> str:
    """Deterministically render public/arrivals.js from validated arrivals data."""
    canonical = _canonical_arrivals(data)
    catalog_json = _safe_json_for_js(canonical)
    indented = "\n".join(
        ("  " + line if idx > 0 else line)
        for idx, line in enumerate(catalog_json.splitlines())
    )
    return _ARRIVALS_JS_TEMPLATE.replace("__CATALOG_JSON__", indented)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate data/arrivals.json and generate public/arrivals.js."
    )
    parser.add_argument(
        "--input",
        "-i",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to canonical arrivals JSON (default: data/arrivals.json).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path to generated JS bundle (default: public/arrivals.js).",
    )
    parser.add_argument(
        "--schedule",
        type=Path,
        default=DEFAULT_SCHEDULE,
        help="Optional schedule JSON path for cross-file departure ID collision checks.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--write",
        action="store_true",
        help="Write deterministically generated public/arrivals.js (default mode).",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Fail non-zero if public/arrivals.js is missing or drifted from data/arrivals.json.",
    )
    mode.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate data/arrivals.json only without reading or writing public/arrivals.js.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    try:
        data = load_arrivals(args.input)
        reserved_ids = _load_departure_ids(args.schedule)
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: failed to load input: {exc}", file=sys.stderr)
        return 1

    errors = validate_arrivals(data, reserved_ids=reserved_ids)
    if errors:
        print(
            f"ERROR: arrivals validation failed ({len(errors)} error(s)):",
            file=sys.stderr,
        )
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    count = len(data["arrivals"])
    pages = count // PAGE_SIZE

    if args.validate_only:
        print(f"OK: {args.input} valid ({count} arrivals across {pages} pages).")
        return 0

    rendered = render_arrivals_js(data)

    if args.check:
        if not args.output.is_file():
            print(
                f"DRIFT: {args.output} does not exist. "
                "Run: python3 scripts/validate_arrivals.py --write",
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
                "Run: python3 scripts/validate_arrivals.py --write",
                file=sys.stderr,
            )
            if diff:
                print(diff[:4000], file=sys.stderr)
            return 1
        print(
            f"OK: {args.output} matches {args.input} "
            f"({count} arrivals across {pages} pages)."
        )
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(
        f"WROTE: {args.output} from {args.input} "
        f"({count} arrivals across {pages} pages)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
