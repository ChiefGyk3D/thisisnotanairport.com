/*
 * ChiefGyk3D International - Accessible Flight Row Selection Controller (#7)
 * Self-contained, CSP-safe (default-src 'self'), in-memory only, zero storage.
 */
(function initIDGAFSelect(globalScope) {
  'use strict';

  var DEFAULT_FALLBACK_INDEX = 2;
  var VERSION = 1;
  var EMPTY_STR = '';

  var CLASS_ROW = 'select-row';
  var CLASS_SELECTED = 'is-selected';
  var CLASS_DEFAULT = 'is-default';
  var CLASS_BOARD = 'select-board';
  var CLASS_LISTBOX = 'select-listbox';
  var CLASS_BAR = 'select-bar';
  var CLASS_BAR_HIDDEN = 'select-bar-hidden';
  var CLASS_STATUS = 'select-status';
  var CLASS_BADGE = 'select-badge';
  var CLASS_TEXT = 'select-text';
  var CLASS_ACTIONS = 'select-actions';
  var CLASS_OPEN_BTN = 'select-open-btn';
  var CLASS_CLEAR_BTN = 'select-clear-btn';

  function deepFreeze(value, seen) {
    if (value === null || (typeof value !== 'object' && typeof value !== 'function')) {
      return value;
    }
    var visited = seen || new WeakSet();
    if (visited.has(value)) {
      return value;
    }
    visited.add(value);
    var keys = Object.getOwnPropertyNames(value);
    for (var i = 0; i < keys.length; i += 1) {
      var prop = value[keys[i]];
      if (prop !== null && (typeof prop === 'object' || typeof prop === 'function')) {
        deepFreeze(prop, visited);
      }
    }
    return Object.freeze(value);
  }

  function toText(value) {
    if (value === null || value === undefined) {
      return EMPTY_STR;
    }
    return String(value).trim();
  }

  function slugify(value) {
    var raw = toText(value).toLowerCase();
    var out = raw.replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    return out || 'flight';
  }

  function normalizeFlight(raw, index) {
    if (Array.isArray(raw)) {
      var timeVal = toText(raw[0]);
      var flightVal = toText(raw[1]);
      var destVal = toText(raw[2]).toUpperCase();
      var gateVal = toText(raw[3]);
      var statusVal = toText(raw[4]).toUpperCase();
      var derivedId = slugify(flightVal + '-' + destVal);
      return deepFreeze({
        id: derivedId || ('row-' + index),
        airline: 'IDGAF Airlines',
        time: timeVal,
        flight: flightVal,
        dest: destVal,
        gate: gateVal,
        status: statusVal,
        fullDest: toText(raw[2]) || destVal,
        fullStatus: toText(raw[4]) || statusVal,
        note: EMPTY_STR,
        index: index
      });
    }

    if (raw && typeof raw === 'object') {
      var objFlight = toText(raw.flight);
      var objDestRaw = toText(raw.dest !== undefined ? raw.dest : raw.destination);
      var objDest = objDestRaw.toUpperCase();
      var objGate = toText(raw.gate);
      var objStatusRaw = toText(raw.status);
      var objStatus = objStatusRaw.toUpperCase();
      var objTime = toText(raw.time);
      var objId = toText(raw.id) || slugify(objFlight + '-' + objDest) || ('row-' + index);
      var objFullDest = toText(raw.fullDest) || objDestRaw || objDest;
      var objFullStatus = toText(raw.fullStatus) || objStatusRaw || objStatus;
      return deepFreeze({
        id: objId,
        airline: toText(raw.airline) || 'IDGAF Airlines',
        time: objTime,
        flight: objFlight,
        dest: objDest,
        gate: objGate,
        status: objStatus,
        fullDest: objFullDest,
        fullStatus: objFullStatus,
        note: toText(raw.note),
        index: index
      });
    }

    return deepFreeze({
      id: 'row-' + index,
      airline: 'IDGAF Airlines',
      time: EMPTY_STR,
      flight: EMPTY_STR,
      dest: EMPTY_STR,
      gate: EMPTY_STR,
      status: EMPTY_STR,
      fullDest: EMPTY_STR,
      fullStatus: EMPTY_STR,
      note: EMPTY_STR,
      index: index
    });
  }

  function buildSelectionSnapshot(flight, flags) {
    if (!flight) {
      return null;
    }
    return deepFreeze({
      id: flight.id,
      airline: flight.airline,
      time: flight.time,
      flight: flight.flight,
      dest: flight.dest,
      gate: flight.gate,
      status: flight.status,
      fullDest: flight.fullDest,
      fullStatus: flight.fullStatus,
      note: flight.note,
      index: flags.index,
      visible: Boolean(flags.visible),
      isDefault: Boolean(flags.isDefault),
      isExplicit: Boolean(flags.isExplicit)
    });
  }

  function formatRowAriaLabel(flight) {
    var parts = [];
    if (flight.time) {
      parts.push('Time ' + flight.time);
    }
    if (flight.flight) {
      parts.push('Flight ' + flight.flight);
    }
    if (flight.dest) {
      parts.push('Destination ' + flight.dest);
    }
    if (flight.gate) {
      parts.push('Gate ' + flight.gate);
    }
    if (flight.status) {
      parts.push('Status ' + flight.status);
    }
    return parts.join(', ');
  }

  function formatStatusText(snapshot) {
    if (!snapshot) {
      return 'No departure flights available to select.';
    }
    var summary = snapshot.flight + ' to ' + snapshot.dest;
    var details = [];
    if (snapshot.gate) {
      details.push('Gate ' + snapshot.gate);
    }
    if (snapshot.time) {
      details.push(snapshot.time);
    }
    var detailSuffix = details.length > 0 ? ' (' + details.join(', ') + ')' : EMPTY_STR;

    if (snapshot.isExplicit) {
      if (!snapshot.visible) {
        return 'Selected flight (off page): ' + summary + detailSuffix + '.';
      }
      return 'Selected flight: ' + summary + detailSuffix + '.';
    }
    return 'Default flight: ' + summary + detailSuffix + '. Pick any row to switch.';
  }

  function isElement(node) {
    return Boolean(node && typeof node === 'object' && node.nodeType === 1);
  }

  function focusWithoutScroll(el) {
    if (!el || typeof el.focus !== 'function' || el.isConnected === false) {
      return;
    }
    try {
      el.focus({ preventScroll: true });
    } catch (_err) {
      try {
        el.focus();
      } catch (_err2) {
        // Ignore focus errors.
      }
    }
  }

  function saveAttr(el, name) {
    return el.hasAttribute(name) ? el.getAttribute(name) : null;
  }

  function restoreAttr(el, name, saved) {
    if (saved === null) {
      el.removeAttribute(name);
    } else {
      el.setAttribute(name, saved);
    }
  }

  function mount(boardEl, rawOptions) {
    if (!isElement(boardEl)) {
      throw new TypeError('IDGAFSelect.mount requires a valid DOM Element for boardEl.');
    }

    var opts = rawOptions && typeof rawOptions === 'object' ? rawOptions : {};
    var getVisibleFlights = typeof opts.getVisibleFlights === 'function'
      ? opts.getVisibleFlights
      : function fallbackVisibleFlights() {
        return [];
      };
    var getDefaultIndex = typeof opts.getDefaultIndex === 'function'
      ? opts.getDefaultIndex
      : function fallbackDefaultIndex() {
        return DEFAULT_FALLBACK_INDEX;
      };
    var onSelect = typeof opts.onSelect === 'function' ? opts.onSelect : null;
    var onOpenPass = typeof opts.onOpenPass === 'function' ? opts.onOpenPass : null;
    var isSelectionAllowed = typeof opts.isSelectionAllowed === 'function'
      ? opts.isSelectionAllowed
      : function fallbackAllowed() {
        return true;
      };

    var doc = boardEl.ownerDocument || document;
    var rowsContainer = boardEl.querySelector('#rows, [data-select-rows]') || boardEl;

    var destroyed = false;
    var explicitFlight = null;
    var visibleFlights = [];
    var rowElements = [];
    var focusedIndex = DEFAULT_FALLBACK_INDEX;
    var lastAnnouncedText = EMPTY_STR;

    var savedContainerAttrs = {
      role: saveAttr(rowsContainer, 'role'),
      ariaLabel: saveAttr(rowsContainer, 'aria-label'),
      ariaOrientation: saveAttr(rowsContainer, 'aria-orientation')
    };
    var savedRowState = new WeakMap();

    var barEl = doc.createElement('div');
    barEl.className = CLASS_BAR;
    barEl.setAttribute('data-select-bar', 'true');

    var statusEl = doc.createElement('p');
    statusEl.className = CLASS_STATUS;
    statusEl.setAttribute('role', 'status');
    statusEl.setAttribute('aria-live', 'polite');
    statusEl.setAttribute('aria-atomic', 'true');

    var badgeEl = doc.createElement('span');
    badgeEl.className = CLASS_BADGE;
    badgeEl.textContent = 'READY';

    var textEl = doc.createElement('span');
    textEl.className = CLASS_TEXT;

    statusEl.appendChild(badgeEl);
    statusEl.appendChild(doc.createTextNode(' '));
    statusEl.appendChild(textEl);

    var actionsEl = doc.createElement('div');
    actionsEl.className = CLASS_ACTIONS;

    var openBtn = doc.createElement('button');
    openBtn.type = 'button';
    openBtn.className = CLASS_OPEN_BTN;
    openBtn.textContent = 'Issue pass';
    openBtn.setAttribute('data-select-action', 'open-pass');

    var clearBtn = doc.createElement('button');
    clearBtn.type = 'button';
    clearBtn.className = CLASS_CLEAR_BTN;
    clearBtn.textContent = 'Reset';
    clearBtn.setAttribute('data-select-action', 'clear');
    clearBtn.hidden = true;

    if (onOpenPass) {
      actionsEl.appendChild(openBtn);
    }
    actionsEl.appendChild(clearBtn);

    barEl.appendChild(statusEl);
    barEl.appendChild(actionsEl);

    boardEl.classList.add(CLASS_BOARD);
    if (rowsContainer !== boardEl && rowsContainer.parentNode === boardEl) {
      boardEl.insertBefore(barEl, rowsContainer.nextSibling);
    } else {
      boardEl.appendChild(barEl);
    }

    function readAllowed() {
      if (destroyed) {
        return false;
      }
      return Boolean(isSelectionAllowed());
    }

    function readVisibleFlights() {
      var list = getVisibleFlights();
      if (!Array.isArray(list)) {
        return [];
      }
      var normalized = [];
      for (var i = 0; i < list.length; i += 1) {
        normalized.push(normalizeFlight(list[i], i));
      }
      return normalized;
    }

    function resolveDefaultIndex(flightsList) {
      if (!flightsList.length) {
        return -1;
      }
      var candidate = getDefaultIndex(flightsList);
      if (typeof candidate === 'number' && Number.isInteger(candidate)) {
        if (candidate >= 0 && candidate < flightsList.length) {
          return candidate;
        }
      }
      return flightsList.length > DEFAULT_FALLBACK_INDEX
        ? DEFAULT_FALLBACK_INDEX
        : flightsList.length - 1;
    }

    function findVisibleIndexById(targetId) {
      for (var i = 0; i < visibleFlights.length; i += 1) {
        if (visibleFlights[i].id === targetId) {
          return i;
        }
      }
      return -1;
    }

    function getCurrentSnapshot() {
      if (destroyed || !readAllowed()) {
        return null;
      }
      var currentVisible = readVisibleFlights();
      visibleFlights = currentVisible;
      if (explicitFlight) {
        var visibleIdx = findVisibleIndexById(explicitFlight.id);
        return buildSelectionSnapshot(explicitFlight, {
          index: visibleIdx,
          visible: visibleIdx >= 0,
          isDefault: false,
          isExplicit: true
        });
      }
      var defaultIdx = resolveDefaultIndex(currentVisible);
      if (defaultIdx < 0) {
        return null;
      }
      return buildSelectionSnapshot(currentVisible[defaultIdx], {
        index: defaultIdx,
        visible: true,
        isDefault: true,
        isExplicit: false
      });
    }

    function captureRowOriginalState(row) {
      if (!savedRowState.has(row)) {
        savedRowState.set(row, {
          role: saveAttr(row, 'role'),
          tabindex: saveAttr(row, 'tabindex'),
          ariaSelected: saveAttr(row, 'aria-selected'),
          ariaLabel: saveAttr(row, 'aria-label'),
          dataFlightId: saveAttr(row, 'data-flight-id'),
          dataRowIndex: saveAttr(row, 'data-row-index')
        });
      }
    }

    function restoreRowOriginalState(row) {
      var saved = savedRowState.get(row);
      var hadGeneratedLabel = row.getAttribute('data-select-generated-label') === 'true';
      row.classList.remove(CLASS_ROW, CLASS_SELECTED, CLASS_DEFAULT);
      row.removeAttribute('data-select-default');
      row.removeAttribute('data-select-explicit');
      row.removeAttribute('data-select-generated-label');
      if (saved) {
        restoreAttr(row, 'role', saved.role);
        restoreAttr(row, 'tabindex', saved.tabindex);
        restoreAttr(row, 'aria-selected', saved.ariaSelected);
        if (hadGeneratedLabel) {
          restoreAttr(row, 'aria-label', saved.ariaLabel);
        }
        restoreAttr(row, 'data-flight-id', saved.dataFlightId);
        restoreAttr(row, 'data-row-index', saved.dataRowIndex);
      } else {
        row.removeAttribute('tabindex');
        row.removeAttribute('aria-selected');
        row.removeAttribute('data-flight-id');
        row.removeAttribute('data-row-index');
      }
    }

    function restoreContainerOriginalState() {
      rowsContainer.classList.remove(CLASS_LISTBOX);
      restoreAttr(rowsContainer, 'role', savedContainerAttrs.role);
      restoreAttr(rowsContainer, 'aria-label', savedContainerAttrs.ariaLabel);
      restoreAttr(rowsContainer, 'aria-orientation', savedContainerAttrs.ariaOrientation);
    }

    function ensureNonFocusableTiles(row) {
      var fields = row.querySelectorAll('.field');
      for (var i = 0; i < fields.length; i += 1) {
        if (!fields[i].hasAttribute('aria-hidden')) {
          fields[i].setAttribute('aria-hidden', 'true');
        }
      }
      var descendants = row.querySelectorAll('[tabindex]');
      for (var j = 0; j < descendants.length; j += 1) {
        descendants[j].removeAttribute('tabindex');
      }
    }

    function getRowsFromDom() {
      return Array.prototype.slice.call(rowsContainer.querySelectorAll('.row'));
    }

    function updateStatusCue(snapshot, customAnnouncement) {
      if (!snapshot) {
        barEl.hidden = true;
        barEl.classList.add(CLASS_BAR_HIDDEN);
        textEl.textContent = EMPTY_STR;
        lastAnnouncedText = EMPTY_STR;
        clearBtn.hidden = true;
        openBtn.disabled = true;
        return;
      }

      barEl.hidden = false;
      barEl.classList.remove(CLASS_BAR_HIDDEN);
      badgeEl.textContent = snapshot.isExplicit ? 'SELECTED' : 'DEFAULT';

      var nextText = customAnnouncement || formatStatusText(snapshot);
      if (nextText !== lastAnnouncedText) {
        textEl.textContent = nextText;
        lastAnnouncedText = nextText;
      }

      clearBtn.hidden = !snapshot.isExplicit;
      if (onOpenPass) {
        openBtn.disabled = false;
        openBtn.setAttribute(
          'aria-label',
          'Issue boarding pass for ' + snapshot.flight + ' to ' + snapshot.dest
        );
      }
    }

    function syncRovingTabindex(targetIndex) {
      if (!rowElements.length) {
        return;
      }
      var clamped = targetIndex;
      if (clamped < 0 || clamped >= rowElements.length) {
        clamped = 0;
      }
      focusedIndex = clamped;
      for (var i = 0; i < rowElements.length; i += 1) {
        rowElements[i].setAttribute('tabindex', i === clamped ? '0' : '-1');
      }
    }

    function render(customAnnouncement) {
      if (destroyed) {
        return null;
      }
      rowElements = getRowsFromDom();
      var allowed = readAllowed();

      if (!allowed) {
        restoreContainerOriginalState();
        for (var r = 0; r < rowElements.length; r += 1) {
          restoreRowOriginalState(rowElements[r]);
        }
        updateStatusCue(null);
        return null;
      }

      visibleFlights = readVisibleFlights();
      var snapshot = getCurrentSnapshot();
      var activeVisibleIndex = snapshot && snapshot.visible ? snapshot.index : -1;

      rowsContainer.classList.add(CLASS_LISTBOX);
      rowsContainer.setAttribute('role', 'listbox');
      if (!savedContainerAttrs.ariaLabel) {
        rowsContainer.setAttribute('aria-label', 'Departure flights');
      }
      rowsContainer.setAttribute('aria-orientation', 'vertical');

      var activeEl = doc.activeElement;
      var focusedRowIdx = rowElements.indexOf(activeEl);
      var rovingTarget = focusedRowIdx >= 0
        ? focusedRowIdx
        : (activeVisibleIndex >= 0
          ? activeVisibleIndex
          : (focusedIndex >= 0 && focusedIndex < rowElements.length ? focusedIndex : 0));

      for (var i = 0; i < rowElements.length; i += 1) {
        var row = rowElements[i];
        var flight = visibleFlights[i];
        captureRowOriginalState(row);
        ensureNonFocusableTiles(row);

        if (!flight) {
          restoreRowOriginalState(row);
          continue;
        }

        var isSelectedRow = activeVisibleIndex === i;
        var isDefaultSelected = isSelectedRow && snapshot && snapshot.isDefault;

        row.classList.add(CLASS_ROW);
        row.classList.toggle(CLASS_SELECTED, isSelectedRow);
        row.classList.toggle(CLASS_DEFAULT, Boolean(isDefaultSelected));
        row.setAttribute('role', 'option');
        row.setAttribute('aria-selected', isSelectedRow ? 'true' : 'false');
        row.setAttribute('data-flight-id', flight.id);
        row.setAttribute('data-row-index', String(i));

        if (isDefaultSelected) {
          row.setAttribute('data-select-default', 'true');
          row.removeAttribute('data-select-explicit');
        } else if (isSelectedRow) {
          row.setAttribute('data-select-explicit', 'true');
          row.removeAttribute('data-select-default');
        } else {
          row.removeAttribute('data-select-default');
          row.removeAttribute('data-select-explicit');
        }

        if (!row.getAttribute('aria-label') || row.getAttribute('data-select-generated-label') === 'true') {
          row.setAttribute('aria-label', formatRowAriaLabel(flight));
          row.setAttribute('data-select-generated-label', 'true');
        }
      }

      syncRovingTabindex(rovingTarget);
      updateStatusCue(snapshot, customAnnouncement);
      return snapshot;
    }

    function notifySelect(snapshot, source) {
      if (!onSelect || !snapshot) {
        return;
      }
      onSelect(snapshot, deepFreeze({
        source: source,
        index: snapshot.index,
        isDefault: snapshot.isDefault,
        isExplicit: snapshot.isExplicit
      }));
    }

    function createFocusRestorer(triggerEl, preferredIndex) {
      return function restoreFocus() {
        if (destroyed) {
          return;
        }
        if (isElement(triggerEl) && triggerEl.isConnected && !triggerEl.hidden && !triggerEl.disabled) {
          focusWithoutScroll(triggerEl);
          return;
        }
        if (preferredIndex >= 0 && preferredIndex < rowElements.length && rowElements[preferredIndex].isConnected) {
          syncRovingTabindex(preferredIndex);
          focusWithoutScroll(rowElements[preferredIndex]);
          return;
        }
        if (rowElements.length > 0 && rowElements[0].isConnected) {
          syncRovingTabindex(0);
          focusWithoutScroll(rowElements[0]);
        }
      };
    }

    function triggerOpenPass(triggerEl, source) {
      if (destroyed || !onOpenPass || !readAllowed()) {
        return null;
      }
      var snapshot = getCurrentSnapshot();
      if (!snapshot) {
        return null;
      }
      var restoreFocus = createFocusRestorer(triggerEl, snapshot.index);
      onOpenPass(snapshot, deepFreeze({
        source: source,
        trigger: triggerEl || null,
        restoreFocus: restoreFocus
      }));
      return snapshot;
    }

    function selectByIndex(index, callOpts) {
      if (destroyed || !readAllowed()) {
        return null;
      }
      visibleFlights = readVisibleFlights();
      if (typeof index !== 'number' || !Number.isInteger(index)) {
        return null;
      }
      if (index < 0 || index >= visibleFlights.length) {
        return null;
      }
      var options = callOpts && typeof callOpts === 'object' ? callOpts : {};
      explicitFlight = visibleFlights[index];
      focusedIndex = index;
      var snapshot = render();
      if (options.focus && rowElements[index]) {
        if (options.preventScroll) {
          focusWithoutScroll(rowElements[index]);
        } else {
          rowElements[index].focus();
        }
      }
      if (!options.silent) {
        notifySelect(snapshot, options.source || 'api');
      }
      return snapshot;
    }

    function selectById(flightId, callOpts) {
      if (destroyed || !readAllowed()) {
        return null;
      }
      var idText = toText(flightId);
      if (!idText) {
        return null;
      }
      visibleFlights = readVisibleFlights();
      var idx = findVisibleIndexById(idText);
      if (idx < 0) {
        return null;
      }
      return selectByIndex(idx, callOpts);
    }

    function clearSelection(callOpts) {
      if (destroyed) {
        return null;
      }
      var options = callOpts && typeof callOpts === 'object' ? callOpts : {};
      explicitFlight = null;
      var allowed = readAllowed();
      if (!allowed) {
        render();
        return null;
      }
      visibleFlights = readVisibleFlights();
      var defaultIdx = resolveDefaultIndex(visibleFlights);
      focusedIndex = defaultIdx >= 0 ? defaultIdx : 0;
      var previewSnapshot = getCurrentSnapshot();
      var resetAnnouncement = previewSnapshot
        ? 'Selection reset to default flight ' + previewSnapshot.flight + ' to ' + previewSnapshot.dest + '.'
        : 'Selection reset.';
      var snapshot = render(options.silent ? EMPTY_STR : resetAnnouncement);
      if (options.focus && defaultIdx >= 0 && rowElements[defaultIdx]) {
        if (options.preventScroll) {
          focusWithoutScroll(rowElements[defaultIdx]);
        } else {
          rowElements[defaultIdx].focus();
        }
      }
      if (!options.silent) {
        notifySelect(snapshot, options.source || 'clear');
      }
      return snapshot;
    }

    function findRowFromTarget(target) {
      if (!isElement(target) || !rowsContainer.contains(target)) {
        return null;
      }
      var row = target.closest('.row');
      if (!row || !rowsContainer.contains(row)) {
        return null;
      }
      return row;
    }

    function handleContainerClick(event) {
      if (destroyed || !readAllowed()) {
        return;
      }
      var row = findRowFromTarget(event.target);
      if (!row) {
        return;
      }
      var idx = rowElements.indexOf(row);
      if (idx < 0) {
        rowElements = getRowsFromDom();
        idx = rowElements.indexOf(row);
      }
      if (idx < 0) {
        return;
      }
      selectByIndex(idx, { source: 'click', focus: true, preventScroll: true });
    }

    function handleContainerDblClick(event) {
      if (destroyed || !onOpenPass || !readAllowed()) {
        return;
      }
      var row = findRowFromTarget(event.target);
      if (!row) {
        return;
      }
      var idx = rowElements.indexOf(row);
      if (idx < 0) {
        return;
      }
      selectByIndex(idx, { source: 'dblclick', focus: true, preventScroll: true });
      triggerOpenPass(row, 'dblclick');
    }

    function handleContainerKeyDown(event) {
      if (destroyed || !readAllowed()) {
        return;
      }
      var row = findRowFromTarget(event.target);
      if (!row) {
        return;
      }
      rowElements = getRowsFromDom();
      var idx = rowElements.indexOf(row);
      if (idx < 0 || !rowElements.length) {
        return;
      }

      var key = event.key;
      if (key === 'ArrowDown') {
        event.preventDefault();
        var nextIdx = (idx + 1) % rowElements.length;
        syncRovingTabindex(nextIdx);
        rowElements[nextIdx].focus();
        return;
      }
      if (key === 'ArrowUp') {
        event.preventDefault();
        var prevIdx = (idx - 1 + rowElements.length) % rowElements.length;
        syncRovingTabindex(prevIdx);
        rowElements[prevIdx].focus();
        return;
      }
      if (key === 'Home') {
        event.preventDefault();
        syncRovingTabindex(0);
        rowElements[0].focus();
        return;
      }
      if (key === 'End') {
        event.preventDefault();
        var lastIdx = rowElements.length - 1;
        syncRovingTabindex(lastIdx);
        rowElements[lastIdx].focus();
        return;
      }
      if (key === ' ' || key === 'Spacebar') {
        event.preventDefault();
        selectByIndex(idx, { source: 'keyboard', focus: true });
        return;
      }
      if (key === 'Enter') {
        event.preventDefault();
        var alreadyExplicitSame = Boolean(
          explicitFlight &&
          visibleFlights[idx] &&
          explicitFlight.id === visibleFlights[idx].id
        );
        if (alreadyExplicitSame && onOpenPass) {
          triggerOpenPass(row, 'keyboard-enter');
        } else {
          selectByIndex(idx, { source: 'keyboard', focus: true });
        }
      }
    }

    function handleOpenBtnClick() {
      triggerOpenPass(openBtn, 'button');
    }

    function handleClearBtnClick() {
      clearSelection({ source: 'clear-button', focus: true, preventScroll: true });
    }

    rowsContainer.addEventListener('click', handleContainerClick);
    rowsContainer.addEventListener('dblclick', handleContainerDblClick);
    rowsContainer.addEventListener('keydown', handleContainerKeyDown);
    openBtn.addEventListener('click', handleOpenBtnClick);
    clearBtn.addEventListener('click', handleClearBtnClick);

    render();

    function destroy() {
      if (destroyed) {
        return;
      }
      destroyed = true;
      rowsContainer.removeEventListener('click', handleContainerClick);
      rowsContainer.removeEventListener('dblclick', handleContainerDblClick);
      rowsContainer.removeEventListener('keydown', handleContainerKeyDown);
      openBtn.removeEventListener('click', handleOpenBtnClick);
      clearBtn.removeEventListener('click', handleClearBtnClick);

      rowElements = getRowsFromDom();
      for (var i = 0; i < rowElements.length; i += 1) {
        restoreRowOriginalState(rowElements[i]);
      }
      restoreContainerOriginalState();
      boardEl.classList.remove(CLASS_BOARD);
      if (barEl.parentNode) {
        barEl.parentNode.removeChild(barEl);
      }

      explicitFlight = null;
      visibleFlights = [];
      rowElements = [];
      lastAnnouncedText = EMPTY_STR;
    }

    return deepFreeze({
      selectById: selectById,
      selectByIndex: selectByIndex,
      clearSelection: clearSelection,
      getSelected: function getSelected() {
        return getCurrentSnapshot();
      },
      refresh: function refresh() {
        return render();
      },
      destroy: destroy
    });
  }

  var api = deepFreeze({
    VERSION: VERSION,
    DEFAULT_INDEX: DEFAULT_FALLBACK_INDEX,
    mount: mount
  });

  if (globalScope && typeof globalScope === 'object') {
    Object.defineProperty(globalScope, 'IDGAFSelect', {
      value: api,
      writable: false,
      enumerable: true,
      configurable: false
    });
  }
})(typeof window !== 'undefined' ? window : globalThis);
