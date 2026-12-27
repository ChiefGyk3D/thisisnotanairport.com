(function (global) {
  'use strict';

  var DEFAULT_SEAT_ID = '42E';
  var MAX_REJECTIONS = 1;
  var CABIN_COLS = ['A', 'B', 'C', 'D', 'E', 'F'];

  var SEATS = Object.freeze([
    Object.freeze({
      id: '1A',
      row: 1,
      col: 'A',
      position: 'Window',
      tier: 'preferred',
      label: 'Early Followers',
      blurb: 'Reserved for early followers who showed up before the thread went viral.',
      rejectMessage:
        'Seat 1A is no longer available. An early follower who has been here since day one claimed it at the gate. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '6B',
      row: 6,
      col: 'B',
      position: 'Middle',
      tier: 'standard',
      label: 'Between Crypto Evangelists',
      blurb: 'Between two crypto evangelists pitching competing hardware wallets without headphones.',
      rejectMessage:
        'Seat 6B is no longer available. Both neighboring crypto evangelists booked the middle seat for their whitepapers. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '13C',
      row: 13,
      col: 'C',
      position: 'Aisle',
      tier: 'preferred',
      label: 'Beside Arch Guy',
      blurb: 'Beside Arch Guy, who is already preparing to tell you what he uses, btw.',
      rejectMessage:
        'Seat 13C is no longer available. Arch Guy compiled a custom seating layout from source and claimed the aisle. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '22A',
      row: 22,
      col: 'A',
      position: 'Window',
      tier: 'preferred',
      label: 'Without a Window',
      blurb: 'Listed as a window seat. Features a solid plastic bulkhead wall with zero view.',
      rejectMessage:
        'Seat 22A is no longer available. The windowless bulkhead wall was upgraded to a passenger with higher status. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '33E',
      row: 33,
      col: 'E',
      position: 'Middle',
      tier: 'standard',
      label: 'Between LinkedIn Influencers',
      blurb: 'Between two LinkedIn influencers drafting what a delayed flight taught them about B2B sales.',
      rejectMessage:
        'Seat 33E is no longer available. Both LinkedIn influencers reserved the center seat for a keynote selfie. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '42E',
      row: 42,
      col: 'E',
      position: 'Middle',
      tier: 'fallback',
      label: 'Last Middle Seat Beside Lavatory',
      blurb: 'Last-row middle seat directly ahead of the aft lavatory. Recline disabled. Door latch audible.',
      assignMessage:
        'Seat 42E confirmed. Last middle seat beside the aft lavatory. Recline is permanently disabled, and you are cleared to proceed.'
    }),
    Object.freeze({
      id: '42F',
      row: 42,
      col: 'F',
      position: 'Window',
      tier: 'preferred',
      label: 'Beside the Toilet',
      blurb: 'Window seat right beside the aft toilet bulkhead. Premium ventilation acoustics.',
      rejectMessage:
        'Seat 42F is no longer available. The window beside the toilet is reserved for senior frequent complainers. You have been reassigned to 42E, the last middle seat beside the aft lavatory.'
    }),
    Object.freeze({
      id: '69B',
      row: 69,
      col: 'B',
      position: 'Middle',
      tier: 'easter_egg',
      label: '69B (Nice)',
      blurb: 'Legacy Economy Minus seat 69B (nice). Subject to cabin professionalism review.',
      rejectMessage:
        'Seat 69B noted. Nice. Per ChiefGyk3D International Cabin Policy 69.B, this seat is unavailable for departure. You have been reassigned to 42E, the last middle seat beside the aft lavatory.',
      postCapMessage:
        'Seat 69B noted. Nice. Your confirmed assignment remains 42E, the last middle seat beside the aft lavatory. You are cleared to proceed.'
    }),
    Object.freeze({
      id: '404',
      row: 404,
      col: null,
      position: 'Unmapped',
      tier: 'error',
      label: 'Seat Not Found',
      blurb: 'Row 404 is not present on this aircraft manifest. Cabin inventory returned status 404.',
      rejectMessage:
        'Error 404: Seat Not Found. Row 404 does not exist on this airframe. You have been reassigned to 42E, the last middle seat beside the aft lavatory.',
      postCapMessage:
        'Error 404: Seat Not Found. Your confirmed assignment remains 42E, the last middle seat beside the aft lavatory. You are cleared to proceed.'
    })
  ]);

  var CABIN_ROWS = Object.freeze([
    Object.freeze({ row: 1, tag: 'PRIORITY', seatIds: Object.freeze(['1A']) }),
    Object.freeze({ row: 6, tag: 'CRYPTO ROW', seatIds: Object.freeze(['6B']) }),
    Object.freeze({ row: 13, tag: 'EXIT ROW (NO EXIT)', seatIds: Object.freeze(['13C']) }),
    Object.freeze({ row: 22, tag: 'OVERWING WALL', seatIds: Object.freeze(['22A']) }),
    Object.freeze({ row: 33, tag: 'THOUGHT LEADERSHIP', seatIds: Object.freeze(['33E']) }),
    Object.freeze({ row: 42, tag: 'AFT LAVATORY BULKHEAD', seatIds: Object.freeze(['42E', '42F']), lavatoryAfter: true }),
    Object.freeze({ row: 69, tag: 'LEGACY INVENTORY', seatIds: Object.freeze(['69B']) }),
    Object.freeze({ row: 404, tag: 'MANIFEST ERROR', seatIds: Object.freeze(['404']), unmapped: true })
  ]);

  var SEAT_MAP = {};
  for (var i = 0; i < SEATS.length; i++) {
    SEAT_MAP[SEATS[i].id] = SEATS[i];
  }

  var INITIAL_MESSAGE =
    'Select a seat on the Economy Minus cabin map, or skip directly to your guaranteed last-row middle seat (42E).';

  var instanceCounter = 0;

  function getSeatById(seatId) {
    if (typeof seatId !== 'string') {
      return null;
    }
    var key = seatId.trim().toUpperCase();
    return Object.prototype.hasOwnProperty.call(SEAT_MAP, key) ? SEAT_MAP[key] : null;
  }

  function createState() {
    return {
      assignedSeat: null,
      requestedSeat: null,
      rejectedSeats: [],
      rejectionCount: 0,
      gagCapped: false,
      acknowledged69B: false,
      skipped: false,
      reassigned: false,
      tone: 'neutral',
      lastEvent: 'init',
      lastMessage: INITIAL_MESSAGE
    };
  }

  function cloneState(state) {
    return {
      assignedSeat: state.assignedSeat,
      requestedSeat: state.requestedSeat,
      rejectedSeats: state.rejectedSeats.slice(),
      rejectionCount: state.rejectionCount,
      gagCapped: state.gagCapped,
      acknowledged69B: state.acknowledged69B,
      skipped: state.skipped,
      reassigned: state.reassigned,
      tone: state.tone,
      lastEvent: state.lastEvent,
      lastMessage: state.lastMessage
    };
  }

  function addUnique(list, value) {
    if (list.indexOf(value) === -1) {
      list.push(value);
    }
  }

  function selectSeat(state, seatId) {
    var base = state ? cloneState(state) : createState();
    var seat = getSeatById(seatId);
    if (!seat) {
      base.lastEvent = 'invalid';
      base.tone = 'rejected';
      base.lastMessage =
        'Requested seat is not on the aircraft manifest. Guaranteed seat 42E remains available.';
      return base;
    }

    if (seat.id === DEFAULT_SEAT_ID) {
      base.assignedSeat = DEFAULT_SEAT_ID;
      if (!base.requestedSeat) {
        base.requestedSeat = DEFAULT_SEAT_ID;
      }
      base.gagCapped = true;
      base.tone = 'assigned';
      base.lastEvent = 'assigned_direct';
      base.lastMessage = seat.assignMessage;
      return base;
    }

    if (seat.id === '69B') {
      base.acknowledged69B = true;
      addUnique(base.rejectedSeats, '69B');
      if (!base.gagCapped) {
        base.requestedSeat = '69B';
        base.rejectionCount = Math.min(MAX_REJECTIONS, base.rejectionCount + 1);
        base.gagCapped = true;
        base.assignedSeat = DEFAULT_SEAT_ID;
        base.reassigned = true;
        base.tone = 'nice';
        base.lastEvent = 'rejected_69b';
        base.lastMessage = seat.rejectMessage;
      } else {
        base.assignedSeat = DEFAULT_SEAT_ID;
        base.tone = 'nice';
        base.lastEvent = 'acknowledged_69b_post_cap';
        base.lastMessage = seat.postCapMessage;
      }
      return base;
    }

    if (seat.id === '404') {
      addUnique(base.rejectedSeats, '404');
      if (!base.gagCapped) {
        base.requestedSeat = '404';
        base.rejectionCount = Math.min(MAX_REJECTIONS, base.rejectionCount + 1);
        base.gagCapped = true;
        base.assignedSeat = DEFAULT_SEAT_ID;
        base.reassigned = true;
        base.tone = 'rejected';
        base.lastEvent = 'rejected_404';
        base.lastMessage = seat.rejectMessage;
      } else {
        base.assignedSeat = DEFAULT_SEAT_ID;
        base.tone = 'assigned';
        base.lastEvent = 'capped_notice';
        base.lastMessage = seat.postCapMessage;
      }
      return base;
    }

    if (!base.gagCapped) {
      addUnique(base.rejectedSeats, seat.id);
      base.requestedSeat = seat.id;
      base.rejectionCount = Math.min(MAX_REJECTIONS, base.rejectionCount + 1);
      base.gagCapped = true;
      base.assignedSeat = DEFAULT_SEAT_ID;
      base.reassigned = true;
      base.tone = 'rejected';
      base.lastEvent = 'rejected_reassigned';
      base.lastMessage = seat.rejectMessage;
      return base;
    }

    base.assignedSeat = DEFAULT_SEAT_ID;
    base.tone = 'assigned';
    base.lastEvent = 'capped_notice';
    base.lastMessage =
      'Cabin assignment is already finalized at 42E (last middle seat beside the aft lavatory). No further seat changes are required to proceed.';
    return base;
  }

  function skipSelection(state) {
    var base = state ? cloneState(state) : createState();
    base.assignedSeat = DEFAULT_SEAT_ID;
    base.requestedSeat = base.requestedSeat || DEFAULT_SEAT_ID;
    base.gagCapped = true;
    base.skipped = true;
    base.tone = 'assigned';
    base.lastEvent = 'skipped';
    base.lastMessage =
      'Seat selection skipped. Automatically assigned to 42E, the last middle seat beside the aft lavatory. You are cleared to proceed.';
    return base;
  }

  function resetState() {
    return createState();
  }

  function formatPassSummary(state) {
    var assigned = Boolean(state && state.assignedSeat);
    var seatObj = assigned ? getSeatById(state.assignedSeat) : null;
    if (!seatObj) {
      return {
        assigned: false,
        seat: null,
        row: null,
        column: null,
        position: null,
        label: null,
        cabin: 'ECONOMY MINUS',
        passLine: 'SEAT UNASSIGNED',
        requestedSeat: state ? state.requestedSeat : null,
        reassigned: false,
        skipped: false,
        acknowledged69B: Boolean(state && state.acknowledged69B)
      };
    }
    return {
      assigned: true,
      seat: seatObj.id,
      row: seatObj.row,
      column: seatObj.col,
      position: seatObj.position,
      label: seatObj.label,
      cabin: 'ECONOMY MINUS',
      passLine: 'SEAT ' + seatObj.id + ' / ' + seatObj.position.toUpperCase() + ' (AFT LAVATORY)',
      requestedSeat: state.requestedSeat,
      reassigned: Boolean(state.reassigned),
      skipped: Boolean(state.skipped),
      acknowledged69B: Boolean(state.acknowledged69B)
    };
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function isReducedMotion() {
    if (typeof global.matchMedia !== 'function') {
      return false;
    }
    return global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function getSeatStatus(state, seat) {
    if (state.assignedSeat === seat.id) {
      return 'assigned';
    }
    if (state.rejectedSeats.indexOf(seat.id) !== -1) {
      return 'unavailable';
    }
    if (seat.id === DEFAULT_SEAT_ID) {
      return 'guaranteed';
    }
    if (state.gagCapped) {
      return 'locked';
    }
    if (seat.id === '404') {
      return 'error';
    }
    return 'available';
  }

  function statusLabelText(status) {
    if (status === 'assigned') {
      return 'ASSIGNED';
    }
    if (status === 'unavailable') {
      return 'UNAVAILABLE';
    }
    if (status === 'guaranteed') {
      return 'GUARANTEED';
    }
    if (status === 'locked') {
      return 'CLOSED';
    }
    if (status === 'error') {
      return '404';
    }
    return 'AVAILABLE';
  }

  function shortStatusText(status) {
    if (status === 'assigned') {
      return 'YOURS';
    }
    if (status === 'unavailable') {
      return 'GONE';
    }
    if (status === 'guaranteed') {
      return 'SAFE';
    }
    if (status === 'locked') {
      return 'LOCK';
    }
    if (status === 'error') {
      return '404';
    }
    return 'OPEN';
  }

  function shortPositionText(position) {
    if (position === 'Window') {
      return 'WIN';
    }
    if (position === 'Middle') {
      return 'MID';
    }
    if (position === 'Aisle') {
      return 'AIS';
    }
    return 'ERR';
  }

  function seatAriaLabel(seat, status) {
    var parts = ['Seat ' + seat.id, seat.position, seat.label, statusLabelText(status)];
    return parts.join(', ') + '. ' + seat.blurb;
  }

  function mount(containerEl, options) {
    if (!containerEl || typeof containerEl.appendChild !== 'function') {
      throw new TypeError('IDGAFSeats.mount requires a valid DOM container element.');
    }

    var opts = options || {};
    var onAssign = typeof opts.onAssign === 'function' ? opts.onAssign : null;
    var onProceed = typeof opts.onProceed === 'function' ? opts.onProceed : null;
    var onChange = typeof opts.onChange === 'function' ? opts.onChange : null;
    var onSkip = typeof opts.onSkip === 'function' ? opts.onSkip : null;
    var onReset = typeof opts.onReset === 'function' ? opts.onReset : null;

    instanceCounter += 1;
    var uid = 'seats-' + instanceCounter;
    var state = createState();
    var viewMode = opts.initialView === 'list' ? 'list' : 'map';
    var destroyed = false;

    containerEl.replaceChildren();

    var root = el('div', 'seats-root');
    root.setAttribute('role', 'region');
    root.setAttribute('aria-labelledby', uid + '-title');
    root.dataset.seatsView = viewMode;
    root.dataset.reducedMotion = isReducedMotion() ? 'true' : 'false';

    // Header
    var header = el('div', 'seats-header');
    var titleGroup = el('div', 'seats-title-group');
    titleGroup.appendChild(el('span', 'seats-eyebrow', 'CHIEFGYK3D INTERNATIONAL / ECONOMY MINUS'));
    var title = el('h3', 'seats-title', 'SEAT ASSIGNMENT');
    title.id = uid + '-title';
    titleGroup.appendChild(title);
    header.appendChild(titleGroup);

    var badge = el('span', 'seats-badge', 'SEAT: UNASSIGNED');
    badge.dataset.state = 'unassigned';
    header.appendChild(badge);
    root.appendChild(header);

    // Toolbar
    var toolbar = el('div', 'seats-toolbar');

    var viewGroup = el('div', 'seats-view-group');
    viewGroup.setAttribute('role', 'group');
    viewGroup.setAttribute('aria-label', 'Seat map display mode');

    var mapViewBtn = el('button', 'seats-tab', 'Cabin map');
    mapViewBtn.type = 'button';
    mapViewBtn.dataset.view = 'map';

    var listViewBtn = el('button', 'seats-tab', 'Seat list');
    listViewBtn.type = 'button';
    listViewBtn.dataset.view = 'list';

    viewGroup.appendChild(mapViewBtn);
    viewGroup.appendChild(listViewBtn);
    toolbar.appendChild(viewGroup);

    var actionGroup = el('div', 'seats-actions');
    var skipBtn = el('button', 'seats-btn seats-btn-skip', 'Skip (Assign 42E)');
    skipBtn.type = 'button';
    skipBtn.dataset.seatsAction = 'skip';

    var resetBtn = el('button', 'seats-btn seats-btn-reset', 'Reset');
    resetBtn.type = 'button';
    resetBtn.dataset.seatsAction = 'reset';

    actionGroup.appendChild(skipBtn);
    actionGroup.appendChild(resetBtn);
    toolbar.appendChild(actionGroup);
    root.appendChild(toolbar);

    // Status announcement region
    var statusRegion = el('div', 'seats-status', state.lastMessage);
    statusRegion.setAttribute('role', 'status');
    statusRegion.setAttribute('aria-live', 'polite');
    statusRegion.setAttribute('aria-atomic', 'true');
    statusRegion.dataset.tone = state.tone;
    root.appendChild(statusRegion);

    // Legend
    var legend = el('div', 'seats-legend');
    legend.setAttribute('aria-hidden', 'true');
    var legendItems = [
      ['available', 'Available'],
      ['guaranteed', 'Guaranteed (42E)'],
      ['unavailable', 'Unavailable'],
      ['assigned', 'Assigned'],
      ['occupied', 'Occupied']
    ];
    for (var l = 0; l < legendItems.length; l++) {
      var lItem = el('span', 'seats-legend-item');
      var swatch = el('span', 'seats-swatch seats-swatch-' + legendItems[l][0]);
      lItem.appendChild(swatch);
      lItem.appendChild(el('span', 'seats-legend-text', legendItems[l][1]));
      legend.appendChild(lItem);
    }
    root.appendChild(legend);

    // Fuselage container (renders map or accessible list)
    var cabin = el('div', 'seats-cabin');
    root.appendChild(cabin);

    // Assignment footer summary
    var summary = el('div', 'seats-summary');
    var summaryMeta = el('div', 'seats-summary-meta');
    var summaryLabel = el('span', 'seats-summary-label', 'BOARDING PASS SEAT');
    var summaryValue = el('span', 'seats-summary-value', 'UNASSIGNED');
    var summaryNote = el('span', 'seats-summary-note', 'Pick any seat above or skip to accept 42E.');
    summaryMeta.appendChild(summaryLabel);
    summaryMeta.appendChild(summaryValue);
    summaryMeta.appendChild(summaryNote);
    summary.appendChild(summaryMeta);

    var proceedBtn = el('button', 'seats-btn seats-btn-proceed', 'Proceed with 42E');
    proceedBtn.type = 'button';
    proceedBtn.dataset.seatsAction = 'proceed';
    proceedBtn.hidden = true;
    summary.appendChild(proceedBtn);
    root.appendChild(summary);

    containerEl.appendChild(root);

    var seatButtons = {};
    var noteStatusBadges = {};
    var orderedSeatIds = SEATS.map(function (s) {
      return s.id;
    });

    function buildSeatButton(seat, compact) {
      var btn = el('button', compact ? 'seats-seat-btn seats-seat-btn-grid' : 'seats-seat-btn seats-seat-btn-list');
      btn.type = 'button';
      btn.dataset.seatId = seat.id;
      btn.dataset.seatTier = seat.tier;

      if (compact) {
        btn.appendChild(el('span', 'seats-code', seat.id));
        btn.appendChild(el('span', 'seats-mini-pos', shortPositionText(seat.position)));
        btn.appendChild(el('span', 'seats-mini-status', ''));
      } else {
        var topLine = el('span', 'seats-list-top');
        topLine.appendChild(el('span', 'seats-code', seat.id));
        topLine.appendChild(el('span', 'seats-list-title', seat.label));
        topLine.appendChild(el('span', 'seats-list-pos', seat.position));
        topLine.appendChild(el('span', 'seats-list-status', ''));
        btn.appendChild(topLine);
        btn.appendChild(el('span', 'seats-list-blurb', seat.blurb));
      }

      btn.addEventListener('click', function () {
        handleSelect(seat.id);
      });

      btn.addEventListener('keydown', function (evt) {
        var idx = orderedSeatIds.indexOf(seat.id);
        if (idx === -1) {
          return;
        }
        var targetIdx = -1;
        if (evt.key === 'ArrowDown' || evt.key === 'ArrowRight') {
          targetIdx = (idx + 1) % orderedSeatIds.length;
        } else if (evt.key === 'ArrowUp' || evt.key === 'ArrowLeft') {
          targetIdx = (idx - 1 + orderedSeatIds.length) % orderedSeatIds.length;
        } else if (evt.key === 'Home') {
          targetIdx = 0;
        } else if (evt.key === 'End') {
          targetIdx = orderedSeatIds.length - 1;
        }
        if (targetIdx !== -1) {
          evt.preventDefault();
          var nextBtn = seatButtons[orderedSeatIds[targetIdx]];
          if (nextBtn) {
            nextBtn.focus();
          }
        }
      });

      seatButtons[seat.id] = btn;
      return btn;
    }

    function renderCabinStructure() {
      cabin.replaceChildren();
      seatButtons = {};
      noteStatusBadges = {};
      root.dataset.seatsView = viewMode;
      mapViewBtn.setAttribute('aria-pressed', viewMode === 'map' ? 'true' : 'false');
      listViewBtn.setAttribute('aria-pressed', viewMode === 'list' ? 'true' : 'false');

      if (viewMode === 'list') {
        var list = el('ul', 'seats-dir-list');
        list.setAttribute('aria-label', 'Selectable Economy Minus seats');
        for (var s = 0; s < SEATS.length; s++) {
          var li = el('li', 'seats-dir-item');
          li.appendChild(buildSeatButton(SEATS[s], false));
          list.appendChild(li);
        }
        cabin.appendChild(list);
        syncUI();
        return;
      }

      // Cabin map view
      var nose = el('div', 'seats-bulkhead seats-bulkhead-front', 'FORWARD CABIN / FLIGHT DECK (LOCKED)');
      cabin.appendChild(nose);

      var colHeader = el('div', 'seats-col-header');
      colHeader.setAttribute('aria-hidden', 'true');
      colHeader.appendChild(el('span', 'seats-col-rowlbl', 'ROW'));
      var colTrack = el('div', 'seats-col-track');
      for (var c = 0; c < CABIN_COLS.length; c++) {
        if (c === 3) {
          colTrack.appendChild(el('span', 'seats-col-aisle', 'AISLE'));
        }
        colTrack.appendChild(el('span', 'seats-col-letter', CABIN_COLS[c]));
      }
      colHeader.appendChild(colTrack);
      colHeader.appendChild(el('span', 'seats-col-notelbl', 'CABIN NOTES'));
      cabin.appendChild(colHeader);

      var rowsWrap = el('div', 'seats-rows');
      rowsWrap.setAttribute('role', 'list');
      rowsWrap.setAttribute('aria-label', 'Aircraft cabin rows');

      for (var r = 0; r < CABIN_ROWS.length; r++) {
        var rowSpec = CABIN_ROWS[r];
        var rowEl = el('div', 'seats-row');
        rowEl.setAttribute('role', 'listitem');
        rowEl.dataset.row = String(rowSpec.row);

        var rowHead = el('div', 'seats-row-num');
        rowHead.appendChild(el('span', 'seats-row-digits', String(rowSpec.row).padStart(2, '0')));
        rowHead.appendChild(el('span', 'seats-row-tag', rowSpec.tag));
        rowEl.appendChild(rowHead);

        var rowSeatsByCol = {};
        for (var k = 0; k < rowSpec.seatIds.length; k++) {
          var featuredSeat = SEAT_MAP[rowSpec.seatIds[k]];
          if (featuredSeat && featuredSeat.col) {
            rowSeatsByCol[featuredSeat.col] = featuredSeat;
          }
        }

        if (rowSpec.unmapped) {
          var errorTrack = el('div', 'seats-track seats-track-unmapped');
          errorTrack.appendChild(buildSeatButton(SEAT_MAP['404'], true));
          rowEl.appendChild(errorTrack);
        } else {
          var track = el('div', 'seats-track');
          for (var colIdx = 0; colIdx < CABIN_COLS.length; colIdx++) {
            if (colIdx === 3) {
              var aisle = el('span', 'seats-aisle', '');
              aisle.setAttribute('aria-hidden', 'true');
              track.appendChild(aisle);
            }
            var colLetter = CABIN_COLS[colIdx];
            if (Object.prototype.hasOwnProperty.call(rowSeatsByCol, colLetter)) {
              track.appendChild(buildSeatButton(rowSeatsByCol[colLetter], true));
            } else {
              var dummy = el('span', 'seats-dummy', rowSpec.row + colLetter);
              dummy.setAttribute('aria-hidden', 'true');
              track.appendChild(dummy);
            }
          }
          rowEl.appendChild(track);
        }

        var notesPanel = el('div', 'seats-row-notes');
        for (var n = 0; n < rowSpec.seatIds.length; n++) {
          var noteSeat = SEAT_MAP[rowSpec.seatIds[n]];
          var noteItem = el('div', 'seats-note-item');
          noteItem.dataset.noteSeatId = noteSeat.id;
          var noteTitleRow = el('div', 'seats-note-row');
          noteTitleRow.appendChild(el('span', 'seats-note-head', noteSeat.id + ' - ' + noteSeat.label));
          var noteStatus = el('span', 'seats-note-status', '');
          noteStatusBadges[noteSeat.id] = noteStatus;
          noteTitleRow.appendChild(noteStatus);
          var noteBody = el('span', 'seats-note-body', noteSeat.blurb);
          noteItem.appendChild(noteTitleRow);
          noteItem.appendChild(noteBody);
          notesPanel.appendChild(noteItem);
        }
        rowEl.appendChild(notesPanel);
        rowsWrap.appendChild(rowEl);

        if (rowSpec.lavatoryAfter) {
          var lav = el('div', 'seats-bulkhead seats-bulkhead-lav', 'AFT LAVATORY / GALLEY (NO RECLINE BEYOND ROW 42)');
          rowsWrap.appendChild(lav);
        }
      }

      cabin.appendChild(rowsWrap);
      syncUI();
    }

    function syncUI() {
      var pass = formatPassSummary(state);

      badge.textContent = pass.assigned ? 'SEAT: ' + pass.seat : 'SEAT: UNASSIGNED';
      badge.dataset.state = pass.assigned ? 'assigned' : 'unassigned';

      statusRegion.textContent = state.lastMessage;
      statusRegion.dataset.tone = state.tone;

      summaryValue.textContent = pass.assigned ? pass.passLine : 'UNASSIGNED';
      summaryValue.dataset.state = pass.assigned ? 'assigned' : 'unassigned';

      if (pass.assigned) {
        summaryNote.textContent = state.skipped
          ? 'Skipped cabin map. Ready for boarding pass.'
          : state.reassigned
            ? 'Reassigned after unavailable seat selection. Ready for boarding pass.'
            : 'Confirmed directly. Ready for boarding pass.';
        proceedBtn.hidden = false;
        proceedBtn.textContent = 'Confirm Seat ' + pass.seat;
      } else {
        summaryNote.textContent = 'Pick any seat above or skip to accept 42E.';
        proceedBtn.hidden = true;
      }

      for (var i = 0; i < SEATS.length; i++) {
        var seat = SEATS[i];
        var btn = seatButtons[seat.id];
        if (!btn) {
          continue;
        }
        var status = getSeatStatus(state, seat);
        btn.dataset.status = status;
        btn.setAttribute('aria-label', seatAriaLabel(seat, status));
        btn.setAttribute('aria-pressed', status === 'assigned' ? 'true' : 'false');
        if (status === 'unavailable') {
          btn.setAttribute('aria-disabled', 'true');
        } else {
          btn.removeAttribute('aria-disabled');
        }
        var miniStatusEl = btn.querySelector('.seats-mini-status');
        if (miniStatusEl) {
          miniStatusEl.textContent = shortStatusText(status);
        }
        var listStatusEl = btn.querySelector('.seats-list-status');
        if (listStatusEl) {
          listStatusEl.textContent = statusLabelText(status);
        }
        var noteStatusEl = noteStatusBadges[seat.id];
        if (noteStatusEl) {
          noteStatusEl.textContent = statusLabelText(status);
          noteStatusEl.dataset.status = status;
        }
      }
    }

    function notify(prevAssigned) {
      var pass = formatPassSummary(state);
      var stateSnapshot = cloneState(state);
      if (onChange) {
        onChange(stateSnapshot, pass);
      }
      if (pass.assigned && !prevAssigned && onAssign) {
        onAssign(pass, stateSnapshot);
      }
    }

    function handleSelect(seatId) {
      if (destroyed) {
        return;
      }
      var prevAssigned = state.assignedSeat;
      state = selectSeat(state, seatId);
      syncUI();
      notify(prevAssigned);
    }

    function handleSkip() {
      if (destroyed) {
        return;
      }
      var prevAssigned = state.assignedSeat;
      state = skipSelection(state);
      syncUI();
      var pass = formatPassSummary(state);
      var stateSnapshot = cloneState(state);
      if (onChange) {
        onChange(stateSnapshot, pass);
      }
      if (onAssign && !prevAssigned) {
        onAssign(pass, stateSnapshot);
      }
      if (onSkip) {
        onSkip(pass, stateSnapshot);
      }
    }

    function handleReset() {
      if (destroyed) {
        return;
      }
      state = resetState();
      syncUI();
      var pass = formatPassSummary(state);
      var stateSnapshot = cloneState(state);
      if (onChange) {
        onChange(stateSnapshot, pass);
      }
      if (onReset) {
        onReset(stateSnapshot, pass);
      }
    }

    function handleProceed() {
      if (destroyed || !state.assignedSeat) {
        return;
      }
      var pass = formatPassSummary(state);
      var stateSnapshot = cloneState(state);
      statusRegion.textContent =
        'Boarding pass updated with seat ' + pass.seat + ' (last middle seat beside the aft lavatory).';
      statusRegion.dataset.tone = 'assigned';
      if (onProceed) {
        onProceed(pass, stateSnapshot);
      } else if (onAssign) {
        onAssign(pass, stateSnapshot);
      }
    }

    function setView(nextView) {
      if (destroyed) {
        return;
      }
      var normalized = nextView === 'list' ? 'list' : 'map';
      if (normalized === viewMode) {
        return;
      }
      viewMode = normalized;
      renderCabinStructure();
    }

    mapViewBtn.addEventListener('click', function () {
      setView('map');
    });
    listViewBtn.addEventListener('click', function () {
      setView('list');
    });
    skipBtn.addEventListener('click', handleSkip);
    resetBtn.addEventListener('click', handleReset);
    proceedBtn.addEventListener('click', handleProceed);

    var mq = typeof global.matchMedia === 'function' ? global.matchMedia('(prefers-reduced-motion: reduce)') : null;
    function handleMotionChange() {
      root.dataset.reducedMotion = mq && mq.matches ? 'true' : 'false';
    }
    if (mq && typeof mq.addEventListener === 'function') {
      mq.addEventListener('change', handleMotionChange);
    }

    renderCabinStructure();

    return {
      getState: function () {
        return cloneState(state);
      },
      getPassData: function () {
        return formatPassSummary(state);
      },
      selectSeat: function (seatId) {
        handleSelect(seatId);
        return cloneState(state);
      },
      skip: function () {
        handleSkip();
        return cloneState(state);
      },
      reset: function () {
        handleReset();
        return cloneState(state);
      },
      setView: setView,
      destroy: function () {
        destroyed = true;
        if (mq && typeof mq.removeEventListener === 'function') {
          mq.removeEventListener('change', handleMotionChange);
        }
        containerEl.replaceChildren();
      }
    };
  }

  global.IDGAFSeats = Object.freeze({
    DEFAULT_SEAT_ID: DEFAULT_SEAT_ID,
    MAX_REJECTIONS: MAX_REJECTIONS,
    SEATS: SEATS,
    CABIN_ROWS: CABIN_ROWS,
    createState: createState,
    getSeatById: getSeatById,
    selectSeat: selectSeat,
    skipSelection: skipSelection,
    resetState: resetState,
    formatPassSummary: formatPassSummary,
    mount: mount
  });
})(typeof window !== 'undefined' ? window : globalThis);
