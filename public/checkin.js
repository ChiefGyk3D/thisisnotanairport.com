(function (root) {
  'use strict';

  var FARE_CLASS = 'Economy Minus';
  var DEFAULT_CABIN_ID = 'economy_minus';
  var DEFAULT_SEAT_CODE = '42E';
  var MAX_ALIAS_LEN = 48;
  var instanceCounter = 0;

  function deepFreeze(value) {
    if (!value || typeof value !== 'object') {
      return value;
    }
    if (Object.isFrozen(value)) {
      return value;
    }
    Object.freeze(value);
    var keys = Object.keys(value);
    for (var i = 0; i < keys.length; i += 1) {
      deepFreeze(value[keys[i]]);
    }
    return value;
  }

  var REASONS = deepFreeze([
    {
      id: 'disagreement',
      label: 'Disagreement',
      summary: 'Someone disagreed with me in public and I require an exit ramp.'
    },
    {
      id: 'oppression',
      label: 'Mistaking disagreement for oppression',
      summary: 'Being told no in a comment thread constitutes historical persecution.'
    },
    {
      id: 'years_of_loyalty',
      label: 'Years of loyalty',
      summary: 'After years of free content, I expected a formal apology and a plaque.'
    },
    {
      id: 'ai_use',
      label: 'AI use or nonuse',
      summary: 'Too much AI, not enough AI, or the wrong opinion about AI.'
    },
    {
      id: 'linux_distro',
      label: 'Linux distro choices',
      summary: 'Your operating system choice has personally invalidated my afternoon.'
    },
    {
      id: 'politics',
      label: 'Too much or too little politics',
      summary: 'Your feed does not match my exact ideological thermostat.'
    },
    {
      id: 'free_support',
      label: 'Free support',
      summary: 'You declined to provide unlimited free tech support in the replies.'
    },
    {
      id: 'six_seconds',
      label: 'Six seconds watched',
      summary: 'I watched six seconds and still drafted a nine-paragraph farewell.'
    },
    {
      id: 'customer_service',
      label: 'Customer service',
      summary: 'Unacceptable customer service for an unpaid post on the internet.'
    },
    {
      id: 'other',
      label: "Other (we still don't care)",
      summary: 'A bespoke grievance not listed above. We still do not care.'
    }
  ]);

  var REASON_IDS = deepFreeze(
    REASONS.map(function (item) {
      return item.id;
    })
  );

  var REASON_BY_ID = Object.create(null);
  for (var rIdx = 0; rIdx < REASONS.length; rIdx += 1) {
    REASON_BY_ID[REASONS[rIdx].id] = REASONS[rIdx];
  }

  var CABINS = deepFreeze([
    {
      id: 'economy_minus',
      label: 'Economy Minus',
      priceText: '$0.00',
      badge: 'DEFAULT',
      available: true,
      summary: 'No legroom, no applause, no refunds. Guaranteed departure for $0.00.'
    },
    {
      id: 'economy',
      label: 'Economy',
      priceText: '$0.00',
      badge: 'AVAILABLE',
      available: true,
      summary: 'Identical middle seat with slightly politer boarding copy. Still $0.00.'
    },
    {
      id: 'business',
      label: 'Business',
      priceText: 'Unavailable',
      badge: 'UNAVAILABLE',
      available: false,
      summary: 'Cabin permanently closed. Nobody here is doing business with your goodbye post.'
    },
    {
      id: 'first_class',
      label: 'First Class',
      priceText: 'Sold out',
      badge: 'SOLD OUT',
      available: false,
      summary: 'Someone gives a fuck (sold out indefinitely).'
    },
    {
      id: 'influencer',
      label: 'Influencer',
      priceText: 'Exposure',
      badge: '$0.00 CASH',
      available: true,
      summary: 'Payable strictly in exposure (cash value $0.00). No billing collected.'
    },
    {
      id: 'reddit_platinum',
      label: 'Reddit Platinum',
      priceText: '10,000 karma',
      badge: '$0.00 CASH',
      available: true,
      summary: '10,000 imaginary internet points ($0.00 cash value). No card or account required.'
    }
  ]);

  var CABIN_BY_ID = Object.create(null);
  for (var cIdx = 0; cIdx < CABINS.length; cIdx += 1) {
    CABIN_BY_ID[CABINS[cIdx].id] = CABINS[cIdx];
  }

  var STEPS = deepFreeze([
    { id: 'details', number: 1, label: 'Reason & Cabin' },
    { id: 'baggage', number: 2, label: 'Baggage' },
    { id: 'seats', number: 3, label: 'Seat' },
    { id: 'review', number: 4, label: 'Boarding Pass' }
  ]);

  var DEFAULT_FLIGHT = deepFreeze({
    id: 'stfu-69-fuck-off',
    flightId: 'stfu-69-fuck-off',
    airline: 'IDGAF Airlines',
    flight: 'STFU 69',
    destination: 'FUCK OFF',
    gate: 'F69',
    time: 'NOW',
    status: 'FINAL CALL',
    note: 'Emotional baggage exceeds the carry-on limit. Please check your ego at the gate.'
  });

  var FALLBACK_BAGGAGE_ITEMS = deepFreeze([
    { id: 'fragile-ego', label: 'Fragile ego', kg: 45 },
    { id: 'unsolicited-opinions', label: 'Unsolicited opinions', kg: 28 },
    { id: 'political-identity', label: 'Political identity', kg: 180 }
  ]);

  var FALLBACK_SEATS = deepFreeze([
    {
      id: '1A',
      label: '1A Window (Front Cabin)',
      rejectMessage: 'Seat 1A is reserved for passengers who quietly unfollowed. Reassigned to 42E.'
    },
    {
      id: '69B',
      label: '69B Middle (Nice)',
      rejectMessage: 'Nice. Seat 69B is still unavailable. Reassigned to 42E beside the aft lavatory.'
    },
    {
      id: '42E',
      label: '42E Last Middle Seat (Aft Lavatory)',
      assignMessage: 'Confirmed for 42E, the last middle seat beside the aft lavatory.'
    }
  ]);

  function cleanText(raw, maxLen, fallback) {
    var fb = typeof fallback === 'string' ? fallback : '';
    if (typeof raw !== 'string') {
      return fb;
    }
    var cleaned = raw
      .replace(/[\x00-\x1f\x7f]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    if (!cleaned) {
      return fb;
    }
    if (typeof maxLen === 'number' && maxLen > 0 && cleaned.length > maxLen) {
      cleaned = cleaned.slice(0, maxLen).trim();
    }
    return cleaned || fb;
  }

  function slugify(value) {
    var text = cleanText(value, 64, '').toLowerCase();
    var slug = text.replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    return slug || DEFAULT_FLIGHT.id;
  }

  function normalizeFlight(input) {
    if (Array.isArray(input)) {
      if (input.length >= 5) {
        var fCode5 = cleanText(String(input[1] || ''), 16, DEFAULT_FLIGHT.flight).toUpperCase();
        var fDest5 = cleanText(String(input[2] || ''), 36, DEFAULT_FLIGHT.destination).toUpperCase();
        var id5 = slugify(fCode5 + '-' + fDest5);
        return deepFreeze({
          id: id5,
          flightId: id5,
          airline: DEFAULT_FLIGHT.airline,
          flight: fCode5,
          destination: fDest5,
          gate: cleanText(String(input[3] || ''), 10, DEFAULT_FLIGHT.gate).toUpperCase(),
          time: cleanText(String(input[0] || ''), 16, DEFAULT_FLIGHT.time).toUpperCase(),
          status: cleanText(String(input[4] || ''), 24, DEFAULT_FLIGHT.status).toUpperCase(),
          note: DEFAULT_FLIGHT.note
        });
      }
      if (input.length >= 4) {
        var fCode4 = cleanText(String(input[0] || ''), 16, DEFAULT_FLIGHT.flight).toUpperCase();
        var fDest4 = cleanText(String(input[1] || ''), 36, DEFAULT_FLIGHT.destination).toUpperCase();
        var id4 = slugify(fCode4 + '-' + fDest4);
        return deepFreeze({
          id: id4,
          flightId: id4,
          airline: DEFAULT_FLIGHT.airline,
          flight: fCode4,
          destination: fDest4,
          gate: cleanText(String(input[2] || ''), 10, DEFAULT_FLIGHT.gate).toUpperCase(),
          time: DEFAULT_FLIGHT.time,
          status: cleanText(String(input[3] || ''), 24, DEFAULT_FLIGHT.status).toUpperCase(),
          note: DEFAULT_FLIGHT.note
        });
      }
    }

    var src = input && typeof input === 'object' ? input : {};
    var flight = cleanText(src.flight, 16, DEFAULT_FLIGHT.flight).toUpperCase();
    var destination = cleanText(
      src.destination || src.fullDest || src.dest,
      36,
      DEFAULT_FLIGHT.destination
    ).toUpperCase();
    var rawId = cleanText(src.flightId || src.id, 64, '');
    var id = rawId ? slugify(rawId) : slugify(flight + '-' + destination);
    return deepFreeze({
      id: id,
      flightId: id,
      airline: cleanText(src.airline, 32, DEFAULT_FLIGHT.airline),
      flight: flight,
      destination: destination,
      gate: cleanText(src.gate, 10, DEFAULT_FLIGHT.gate).toUpperCase(),
      time: cleanText(src.time || src.departureTime, 16, DEFAULT_FLIGHT.time).toUpperCase(),
      status: cleanText(src.status || src.fullStatus, 24, DEFAULT_FLIGHT.status).toUpperCase(),
      note: cleanText(src.note || src.notice, 140, DEFAULT_FLIGHT.note)
    });
  }

  function sanitizeSeatCode(raw) {
    if (typeof raw !== 'string') {
      return '';
    }
    var trimmed = raw.trim().toUpperCase();
    return /^[0-9]{1,3}[A-Z]?$/.test(trimmed) ? trimmed : '';
  }

  function normalizeBaggageSnapshot(raw) {
    if (!raw || typeof raw !== 'object') {
      return null;
    }
    var allowanceKg =
      typeof raw.allowanceKg === 'number' && Number.isFinite(raw.allowanceKg) && raw.allowanceKg > 0
        ? raw.allowanceKg
        : 23;
    var totalKg =
      typeof raw.totalKg === 'number' && Number.isFinite(raw.totalKg) && raw.totalKg >= 0
        ? Math.min(Math.round(raw.totalKg * 10) / 10, 99999)
        : 0;
    var selectedIds = Array.isArray(raw.selectedIds)
      ? raw.selectedIds
          .filter(function (id) {
            return typeof id === 'string' && id.trim().length > 0;
          })
          .map(function (id) {
            return id.trim();
          })
      : [];
    var itemCount =
      typeof raw.itemCount === 'number' && Number.isFinite(raw.itemCount) && raw.itemCount >= 0
        ? Math.floor(raw.itemCount)
        : selectedIds.length;
    var overweight = totalKg > allowanceKg;
    var passLine =
      raw.passSummary && typeof raw.passSummary.line === 'string' && raw.passSummary.line.trim()
        ? cleanText(raw.passSummary.line, 120, '')
        : 'BAGGAGE: ' + totalKg + ' KG / ' + allowanceKg + ' KG ALLOWANCE';
    var feeText = cleanText(
      raw.feeText,
      120,
      overweight ? 'Overweight emotional baggage accepted ($0.00 fee).' : 'Within allowance ($0.00).'
    );
    return deepFreeze({
      totalKg: totalKg,
      allowanceKg: allowanceKg,
      overweight: overweight,
      itemCount: itemCount,
      selectedIds: selectedIds,
      line: passLine,
      feeText: feeText,
      canCheckIn: true
    });
  }

  function normalizeSeatSnapshot(rawState, rawPass) {
    var st = rawState && typeof rawState === 'object' ? rawState : {};
    var ps = rawPass && typeof rawPass === 'object' ? rawPass : {};
    var seatCode = sanitizeSeatCode(st.assignedSeat || ps.seat || st.seat || '');
    var requestedCode = sanitizeSeatCode(st.requestedSeat || ps.requestedSeat || '');
    var rejectedList = Array.isArray(st.rejectedSeats) ? st.rejectedSeats : [];
    var attempted69B =
      Boolean(st.acknowledged69B || st.attempted69B) ||
      requestedCode === '69B' ||
      seatCode === '69B' ||
      rejectedList.indexOf('69B') !== -1;
    var rejections =
      typeof st.rejectionCount === 'number' && Number.isFinite(st.rejectionCount)
        ? Math.min(Math.max(0, Math.floor(st.rejectionCount)), 1)
        : typeof st.rejections === 'number' && Number.isFinite(st.rejections)
          ? Math.min(Math.max(0, Math.floor(st.rejections)), 1)
          : 0;
    var skipped = Boolean(st.skipped || ps.skipped);
    var assigned = Boolean(seatCode) || Boolean(ps.assigned);
    var effectiveSeat = seatCode || (assigned || skipped ? DEFAULT_SEAT_CODE : '');
    if (!effectiveSeat && !attempted69B && !skipped) {
      return null;
    }
    return deepFreeze({
      seat: effectiveSeat || DEFAULT_SEAT_CODE,
      position: cleanText(ps.position || st.position, 24, 'middle'),
      label: cleanText(ps.label || st.label, 48, 'Last middle seat beside the aft lavatory'),
      assigned: Boolean(effectiveSeat),
      skipped: skipped,
      rejections: rejections,
      attempted69B: attempted69B
    });
  }

  function createState(initialOptions) {
    var opts = initialOptions && typeof initialOptions === 'object' ? initialOptions : {};
    var state = {
      isOpen: false,
      stepIndex: 0,
      flight: normalizeFlight(opts.flight || opts),
      alias: '',
      reasonId: null,
      cabinId: DEFAULT_CABIN_ID,
      baggage: null,
      seat: null,
      skippedSteps: [],
      completed: false,
      mode: 'idle'
    };

    function getCabinObj() {
      return CABIN_BY_ID[state.cabinId] || CABIN_BY_ID[DEFAULT_CABIN_ID];
    }

    function getReasonObj() {
      return state.reasonId && REASON_BY_ID[state.reasonId] ? REASON_BY_ID[state.reasonId] : null;
    }

    function buildPassData(extra) {
      var ex = extra && typeof extra === 'object' ? extra : {};
      var cabin = getCabinObj();
      var reasonObj = getReasonObj();
      var payload = {
        flightId: state.flight.flightId,
        id: state.flight.id,
        airline: state.flight.airline,
        flight: state.flight.flight,
        destination: state.flight.destination,
        gate: state.flight.gate,
        time: state.flight.time,
        status: state.flight.status,
        note: state.flight.note,
        cabinClass: cabin.label,
        cabin: cabin.label,
        passengerName: state.alias,
        reason: reasonObj ? reasonObj.label : '',
        reasonId: reasonObj ? reasonObj.id : null
      };
      if (state.baggage) {
        payload.baggage = {
          totalKg: state.baggage.totalKg,
          allowanceKg: state.baggage.allowanceKg,
          overweight: state.baggage.overweight,
          itemCount: state.baggage.itemCount,
          passSummary: {
            line: state.baggage.line
          }
        };
        payload.baggageKg = state.baggage.totalKg;
      }
      if (state.seat) {
        payload.seat = {
          seat: state.seat.seat,
          position: state.seat.position,
          label: state.seat.label,
          cabin: cabin.label,
          assigned: state.seat.assigned
        };
      }
      if (typeof ex.baseUrl === 'string' && ex.baseUrl.trim()) {
        payload.baseUrl = ex.baseUrl.trim();
      }
      if (typeof ex.tuxSrc === 'string' && ex.tuxSrc.trim()) {
        payload.tuxSrc = ex.tuxSrc.trim();
      }
      return deepFreeze(payload);
    }

    function getSnapshot(extra) {
      var cabin = getCabinObj();
      var reasonObj = getReasonObj();
      var step = STEPS[state.stepIndex] || STEPS[0];
      return deepFreeze({
        isOpen: state.isOpen,
        stepIndex: state.stepIndex,
        stepId: step.id,
        flight: state.flight,
        alias: state.alias,
        reasonId: reasonObj ? reasonObj.id : null,
        reasonLabel: reasonObj ? reasonObj.label : '',
        cabinId: cabin.id,
        cabinLabel: cabin.label,
        fareClass: cabin.label,
        fareTotal: cabin.priceText,
        baggage: state.baggage,
        seat: state.seat,
        skippedSteps: state.skippedSteps.slice(),
        completed: state.completed,
        mode: state.mode,
        passData: buildPassData(extra)
      });
    }

    function addSkipped(stepId) {
      if (state.skippedSteps.indexOf(stepId) === -1) {
        state.skippedSteps.push(stepId);
      }
    }

    function removeSkipped(stepId) {
      var idx = state.skippedSteps.indexOf(stepId);
      if (idx !== -1) {
        state.skippedSteps.splice(idx, 1);
      }
    }

    function setFlight(nextFlight) {
      state.flight = normalizeFlight(nextFlight);
      return getSnapshot();
    }

    function setOpen(flag) {
      state.isOpen = Boolean(flag);
      if (state.isOpen && state.mode === 'idle') {
        state.mode = 'in-progress';
      }
      return getSnapshot();
    }

    function setAlias(rawAlias) {
      state.alias = cleanText(rawAlias, MAX_ALIAS_LEN, '');
      if (state.alias) {
        removeSkipped('details');
      }
      return getSnapshot();
    }

    function setReason(reasonId) {
      if (reasonId === null || reasonId === undefined || reasonId === '') {
        state.reasonId = null;
        return getSnapshot();
      }
      var key = String(reasonId).trim();
      if (!REASON_BY_ID[key]) {
        return getSnapshot();
      }
      state.reasonId = key;
      removeSkipped('details');
      return getSnapshot();
    }

    function setCabin(cabinId) {
      var key = typeof cabinId === 'string' ? cabinId.trim() : '';
      var cabin = CABIN_BY_ID[key];
      if (!cabin || !cabin.available) {
        return deepFreeze({
          accepted: false,
          requestedCabin: cabin || null,
          snapshot: getSnapshot()
        });
      }
      state.cabinId = cabin.id;
      return deepFreeze({
        accepted: true,
        requestedCabin: cabin,
        snapshot: getSnapshot()
      });
    }

    function setBaggage(baggageSnapshot) {
      state.baggage = normalizeBaggageSnapshot(baggageSnapshot);
      if (state.baggage) {
        removeSkipped('baggage');
      }
      return getSnapshot();
    }

    function setSeat(seatState, seatPass) {
      state.seat = normalizeSeatSnapshot(seatState, seatPass);
      if (state.seat && !state.seat.skipped) {
        removeSkipped('seats');
      }
      return getSnapshot();
    }

    function setStep(indexOrId) {
      if (typeof indexOrId === 'number' && Number.isFinite(indexOrId)) {
        var clamped = Math.max(0, Math.min(STEPS.length - 1, Math.floor(indexOrId)));
        state.stepIndex = clamped;
        return getSnapshot();
      }
      if (typeof indexOrId === 'string') {
        for (var i = 0; i < STEPS.length; i += 1) {
          if (STEPS[i].id === indexOrId) {
            state.stepIndex = i;
            break;
          }
        }
      }
      return getSnapshot();
    }

    function skipStep(stepId) {
      if (stepId === 'details') {
        state.alias = '';
        state.reasonId = null;
        addSkipped('details');
        state.stepIndex = 1;
      } else if (stepId === 'baggage') {
        state.baggage = null;
        addSkipped('baggage');
        state.stepIndex = 2;
      } else if (stepId === 'seats') {
        state.seat = deepFreeze({
          seat: DEFAULT_SEAT_CODE,
          position: 'middle',
          label: 'Last middle seat beside the aft lavatory',
          assigned: true,
          skipped: true,
          rejections: 0,
          attempted69B: false
        });
        addSkipped('seats');
        state.stepIndex = 3;
      }
      return getSnapshot();
    }

    function quickSkip() {
      state.alias = '';
      state.reasonId = null;
      state.baggage = null;
      state.seat = null;
      state.skippedSteps = ['details', 'baggage', 'seats'];
      state.completed = true;
      state.mode = 'quick-skip';
      state.stepIndex = 3;
      return getSnapshot();
    }

    function markComplete() {
      state.completed = true;
      state.mode = 'completed';
      state.stepIndex = 3;
      return getSnapshot();
    }

    function reset(nextFlight) {
      if (nextFlight) {
        state.flight = normalizeFlight(nextFlight);
      }
      state.stepIndex = 0;
      state.alias = '';
      state.reasonId = null;
      state.cabinId = DEFAULT_CABIN_ID;
      state.baggage = null;
      state.seat = null;
      state.skippedSteps = [];
      state.completed = false;
      state.mode = state.isOpen ? 'in-progress' : 'idle';
      return getSnapshot();
    }

    return deepFreeze({
      getSnapshot: getSnapshot,
      buildPassData: buildPassData,
      setFlight: setFlight,
      setOpen: setOpen,
      setAlias: setAlias,
      setReason: setReason,
      setCabin: setCabin,
      setBaggage: setBaggage,
      setSeat: setSeat,
      setStep: setStep,
      skipStep: skipStep,
      quickSkip: quickSkip,
      markComplete: markComplete,
      reset: reset
    });
  }

  function el(doc, tag, className, text) {
    var node = doc.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (typeof text === 'string') {
      node.textContent = text;
    }
    return node;
  }

  function focusWithoutScroll(node) {
    if (!node || typeof node.focus !== 'function' || node.isConnected === false) {
      return;
    }
    try {
      node.focus({ preventScroll: true });
    } catch (_err) {
      try {
        node.focus();
      } catch (_err2) {
        // Ignore focus errors.
      }
    }
  }

  function emitRewardsTelemetry(win, instanceId, completionSeq, mode, snapshot) {
    if (!win || !win.IDGAFRewards || typeof win.IDGAFRewards.recordEvent !== 'function') {
      return;
    }
    var rewards = win.IDGAFRewards;
    var canonicalReason =
      snapshot.reasonId && REASON_BY_ID[snapshot.reasonId] ? snapshot.reasonId : null;
    var numericBaggageKg =
      snapshot.baggage &&
      typeof snapshot.baggage.totalKg === 'number' &&
      Number.isFinite(snapshot.baggage.totalKg) &&
      snapshot.baggage.totalKg >= 0
        ? snapshot.baggage.totalKg
        : null;
    var canonicalSeat = snapshot.seat ? sanitizeSeatCode(snapshot.seat.seat) : '';
    var attempted69B = Boolean(snapshot.seat && snapshot.seat.attempted69B);

    function safeRecord(eventType, meta) {
      try {
        rewards.recordEvent(eventType, meta);
      } catch (_err) {
        // External rewards hook errors must never block check-in.
      }
    }

    if (mode === 'quick-skip') {
      safeRecord('pass', {
        actionId: 'checkin-' + instanceId + '-' + completionSeq + '-quickpass'
      });
      return;
    }

    if (attempted69B) {
      safeRecord('seat', {
        seat: '69B',
        actionId: 'checkin-' + instanceId + '-' + completionSeq + '-seat69b'
      });
    }

    var departureMeta = {
      actionId: 'checkin-' + instanceId + '-' + completionSeq + '-departure'
    };
    var passMeta = {
      actionId: 'checkin-' + instanceId + '-' + completionSeq + '-pass'
    };

    if (canonicalReason) {
      departureMeta.reasonId = canonicalReason;
      passMeta.reasonId = canonicalReason;
    }
    if (numericBaggageKg !== null) {
      departureMeta.baggageKg = numericBaggageKg;
      passMeta.baggageKg = numericBaggageKg;
    }
    if (canonicalSeat) {
      departureMeta.seat = canonicalSeat;
      passMeta.seat = canonicalSeat;
    }

    safeRecord('departure', departureMeta);
    safeRecord('pass', passMeta);
  }

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFCheckin.mount requires a valid DOM element.');
    }
    var opts = options && typeof options === 'object' ? options : {};
    var doc = containerEl.ownerDocument || (typeof document !== 'undefined' ? document : null);
    if (!doc) {
      throw new Error('IDGAFCheckin.mount requires a DOM document.');
    }
    var win = doc.defaultView || root;
    var onComplete = typeof opts.onComplete === 'function' ? opts.onComplete : null;
    var onCancel = typeof opts.onCancel === 'function' ? opts.onCancel : null;
    var onReset = typeof opts.onReset === 'function' ? opts.onReset : null;
    var passExtras = {
      baseUrl: typeof opts.baseUrl === 'string' ? opts.baseUrl : '',
      tuxSrc: typeof opts.tuxSrc === 'string' ? opts.tuxSrc : ''
    };

    instanceCounter += 1;
    var uid = 'checkin-' + instanceCounter;
    var myInstanceId = instanceCounter;
    var completionSeq = 0;
    var destroyed = false;
    var returnFocusEl = null;
    var closingReason = '';
    var closeHandled = false;

    var store = createState({ flight: opts.flight });

    var baggageController = null;
    var seatsController = null;
    var passController = null;
    var exportController = null;

    var fallbackBaggageSelected = Object.create(null);
    var fallbackSeatRejections = 0;
    var fallbackSeatAttempted69B = false;

    var listeners = [];
    function listen(target, type, handler) {
      target.addEventListener(type, handler);
      listeners.push({ target: target, type: type, handler: handler });
    }

    // Root dialog
    var dialog = el(doc, 'dialog', 'checkin-dialog');
    dialog.id = uid + '-dialog';
    dialog.setAttribute('aria-labelledby', uid + '-title');
    dialog.setAttribute('aria-describedby', uid + '-subtitle');
    dialog.setAttribute('data-checkin-dialog', '');

    var shell = el(doc, 'div', 'checkin-shell');
    dialog.appendChild(shell);

    // Header
    var header = el(doc, 'header', 'checkin-header');
    var headerCopy = el(doc, 'div', 'checkin-header-copy');
    headerCopy.appendChild(
      el(doc, 'div', 'checkin-eyebrow', '/// CHIEFGYK3D INTERNATIONAL / OPTIONAL CHECK-IN')
    );
    var titleEl = el(doc, 'h2', 'checkin-title', 'DEPARTURE CHECK-IN');
    titleEl.id = uid + '-title';
    titleEl.setAttribute('tabindex', '-1');
    headerCopy.appendChild(titleEl);
    var subtitleEl = el(
      doc,
      'p',
      'checkin-subtitle',
      'Check-in is completely optional. Skip anytime for an instant anonymous pass.'
    );
    subtitleEl.id = uid + '-subtitle';
    headerCopy.appendChild(subtitleEl);
    header.appendChild(headerCopy);

    var closeBtn = el(doc, 'button', 'checkin-btn checkin-close', 'X');
    closeBtn.type = 'button';
    closeBtn.setAttribute('aria-label', 'Close check-in dialog');
    closeBtn.setAttribute('data-checkin-close', '');
    header.appendChild(closeBtn);
    shell.appendChild(header);

    // Selected flight strip + quick anonymous pass bar
    var flightBar = el(doc, 'div', 'checkin-flight-bar');
    var flightSummary = el(doc, 'div', 'checkin-flight-summary');
    var flightCodeEl = el(doc, 'span', 'checkin-flight-code', '');
    var flightDestEl = el(doc, 'span', 'checkin-flight-dest', '');
    var flightMetaEl = el(doc, 'span', 'checkin-flight-meta', '');
    var flightCabinBadge = el(doc, 'span', 'checkin-cabin-badge', '');
    flightSummary.appendChild(flightCodeEl);
    flightSummary.appendChild(flightDestEl);
    flightSummary.appendChild(flightMetaEl);
    flightSummary.appendChild(flightCabinBadge);
    flightBar.appendChild(flightSummary);

    var quickPassBtn = el(
      doc,
      'button',
      'checkin-btn checkin-btn-ghost checkin-quick-btn',
      'Skip Check-in: Quick Anonymous Pass'
    );
    quickPassBtn.type = 'button';
    quickPassBtn.setAttribute('data-checkin-quick-pass', '');
    flightBar.appendChild(quickPassBtn);
    shell.appendChild(flightBar);

    // Stepper indicator
    var stepper = el(doc, 'ol', 'checkin-stepper');
    stepper.setAttribute('aria-label', 'Check-in steps');
    var stepItems = [];
    for (var sIdx = 0; sIdx < STEPS.length; sIdx += 1) {
      var stDef = STEPS[sIdx];
      var li = el(doc, 'li', 'checkin-step-pill');
      li.setAttribute('data-step-id', stDef.id);
      li.appendChild(el(doc, 'span', 'checkin-step-num', String(stDef.number)));
      li.appendChild(el(doc, 'span', 'checkin-step-label', stDef.label));
      stepper.appendChild(li);
      stepItems.push(li);
    }
    shell.appendChild(stepper);

    // Live status announcements
    var statusRegion = el(doc, 'div', 'checkin-status');
    statusRegion.setAttribute('role', 'status');
    statusRegion.setAttribute('aria-live', 'polite');
    statusRegion.setAttribute('aria-atomic', 'true');
    statusRegion.setAttribute('data-checkin-status', '');
    shell.appendChild(statusRegion);

    function announce(message) {
      statusRegion.textContent = message;
    }

    // Body container holding step panels
    var body = el(doc, 'div', 'checkin-body');
    shell.appendChild(body);

    // =========================================================================
    // STEP 1: DETAILS (ALIAS, 10 REASONS, 6 CABINS)
    // =========================================================================
    var stepDetails = el(doc, 'section', 'checkin-panel');
    stepDetails.setAttribute('data-checkin-step', 'details');
    stepDetails.setAttribute('aria-label', 'Step 1: Passenger alias, reason, and cabin');

    // Alias input
    var aliasBlock = el(doc, 'div', 'checkin-field-block');
    var aliasLabel = el(
      doc,
      'label',
      'checkin-label',
      'Passenger alias (optional, local-only)'
    );
    aliasLabel.htmlFor = uid + '-alias';
    aliasBlock.appendChild(aliasLabel);

    var aliasInput = el(doc, 'input', 'checkin-input');
    aliasInput.type = 'text';
    aliasInput.id = uid + '-alias';
    aliasInput.name = 'passenger_alias';
    aliasInput.maxLength = MAX_ALIAS_LEN;
    aliasInput.autocomplete = 'off';
    aliasInput.placeholder = 'Optional alias (stays in memory only)';
    aliasInput.setAttribute('aria-describedby', uid + '-alias-help');
    aliasInput.setAttribute('data-checkin-alias', '');
    aliasBlock.appendChild(aliasInput);

    var aliasHelp = el(
      doc,
      'p',
      'checkin-help',
      'Local-only: never placed in URLs, QR codes, browser storage, rewards, or network requests.'
    );
    aliasHelp.id = uid + '-alias-help';
    aliasBlock.appendChild(aliasHelp);
    stepDetails.appendChild(aliasBlock);

    // Departure reason selector (10 canonical reasons)
    var reasonFieldset = el(doc, 'fieldset', 'checkin-fieldset');
    var reasonLegend = el(
      doc,
      'legend',
      'checkin-legend',
      'Why are you announcing your departure? (optional)'
    );
    reasonFieldset.appendChild(reasonLegend);

    var reasonGrid = el(doc, 'div', 'checkin-reason-grid');
    var reasonInputs = Object.create(null);
    var reasonCards = Object.create(null);
    for (var i = 0; i < REASONS.length; i += 1) {
      var reason = REASONS[i];
      var rCard = el(doc, 'label', 'checkin-option-card checkin-reason-card');
      rCard.setAttribute('data-reason-card', reason.id);
      var rRadio = el(doc, 'input', 'checkin-radio');
      rRadio.type = 'radio';
      rRadio.name = uid + '-reason';
      rRadio.value = reason.id;
      rRadio.id = uid + '-reason-' + reason.id;
      rRadio.setAttribute('data-reason-id', reason.id);
      rCard.appendChild(rRadio);

      var rCopy = el(doc, 'span', 'checkin-option-copy');
      rCopy.appendChild(el(doc, 'span', 'checkin-option-title', reason.label));
      rCopy.appendChild(el(doc, 'span', 'checkin-option-desc', reason.summary));
      rCard.appendChild(rCopy);

      reasonGrid.appendChild(rCard);
      reasonInputs[reason.id] = rRadio;
      reasonCards[reason.id] = rCard;

      (function (id, inputEl) {
        listen(inputEl, 'change', function () {
          if (inputEl.checked) {
            store.setReason(id);
            syncDetailsUI();
            announce('Departure reason selected: ' + REASON_BY_ID[id].label + '.');
          }
        });
      })(reason.id, rRadio);
    }
    reasonFieldset.appendChild(reasonGrid);
    stepDetails.appendChild(reasonFieldset);

    // Cabin / Fare Tier Selector (6 cabins, zero payment)
    var cabinFieldset = el(doc, 'fieldset', 'checkin-fieldset');
    cabinFieldset.setAttribute('role', 'radiogroup');
    cabinFieldset.setAttribute('aria-label', 'Select cabin tier');
    var cabinLegend = el(
      doc,
      'legend',
      'checkin-legend',
      'Choose cabin tier (no payment is ever collected)'
    );
    cabinFieldset.appendChild(cabinLegend);

    var cabinGrid = el(doc, 'div', 'checkin-cabin-grid');
    var cabinButtons = Object.create(null);
    for (var j = 0; j < CABINS.length; j += 1) {
      var cabin = CABINS[j];
      var cBtn = el(
        doc,
        'button',
        cabin.available ? 'checkin-cabin-card' : 'checkin-cabin-card checkin-cabin-unavailable'
      );
      cBtn.type = 'button';
      cBtn.setAttribute('role', 'radio');
      cBtn.setAttribute('aria-checked', cabin.id === DEFAULT_CABIN_ID ? 'true' : 'false');
      cBtn.setAttribute('data-cabin-id', cabin.id);
      if (!cabin.available) {
        cBtn.setAttribute('aria-disabled', 'true');
      }

      var cTop = el(doc, 'span', 'checkin-cabin-top');
      cTop.appendChild(el(doc, 'span', 'checkin-cabin-name', cabin.label));
      cTop.appendChild(el(doc, 'span', 'checkin-cabin-price', cabin.priceText));
      cBtn.appendChild(cTop);
      cBtn.appendChild(el(doc, 'span', 'checkin-cabin-badge-tag', cabin.badge));
      cBtn.appendChild(el(doc, 'span', 'checkin-cabin-summary', cabin.summary));

      cabinGrid.appendChild(cBtn);
      cabinButtons[cabin.id] = cBtn;

      (function (cab) {
        listen(cBtn, 'click', function () {
          var res = store.setCabin(cab.id);
          if (!res.accepted) {
            announce(
              cab.label +
                ' (' +
                cab.priceText +
                ') is not available. Keeping ' +
                res.snapshot.cabinLabel +
                ' (' +
                res.snapshot.fareTotal +
                ').'
            );
            return;
          }
          syncAllUI();
          announce(
            'Cabin selected: ' +
              res.snapshot.cabinLabel +
              ' (' +
              res.snapshot.fareTotal +
              '). No payment collected.'
          );
        });
      })(cabin);
    }
    cabinFieldset.appendChild(cabinGrid);

    var fareSummaryBox = el(doc, 'div', 'checkin-fare-summary');
    fareSummaryBox.setAttribute('data-checkin-fare-summary', '');
    var fareLineEl = el(doc, 'div', 'checkin-fare-line', '');
    var fareNoteEl = el(
      doc,
      'p',
      'checkin-fare-note',
      'Total real charge: $0.00. No credit card, billing form, or payment is ever collected.'
    );
    fareSummaryBox.appendChild(fareLineEl);
    fareSummaryBox.appendChild(fareNoteEl);
    cabinFieldset.appendChild(fareSummaryBox);
    stepDetails.appendChild(cabinFieldset);

    // Step 1 Actions
    var detailsActions = el(doc, 'div', 'checkin-actions');
    var detailsResetBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Reset');
    detailsResetBtn.type = 'button';
    detailsResetBtn.setAttribute('data-checkin-reset', '');
    var detailsSkipBtn = el(doc, 'button', 'checkin-btn checkin-btn-ghost', 'Skip Details');
    detailsSkipBtn.type = 'button';
    detailsSkipBtn.setAttribute('data-checkin-skip-details', '');
    var detailsNextBtn = el(
      doc,
      'button',
      'checkin-btn checkin-btn-primary',
      'Continue to Baggage'
    );
    detailsNextBtn.type = 'button';
    detailsNextBtn.setAttribute('data-checkin-next-baggage', '');
    detailsActions.appendChild(detailsResetBtn);
    detailsActions.appendChild(detailsSkipBtn);
    detailsActions.appendChild(detailsNextBtn);
    stepDetails.appendChild(detailsActions);
    body.appendChild(stepDetails);

    // =========================================================================
    // STEP 2: BAGGAGE (IDGAFBaggage HOOK + STANDALONE FALLBACK)
    // =========================================================================
    var stepBaggage = el(doc, 'section', 'checkin-panel');
    stepBaggage.setAttribute('data-checkin-step', 'baggage');
    stepBaggage.setAttribute('aria-label', 'Step 2: Emotional baggage');
    stepBaggage.hidden = true;

    var baggageIntro = el(
      doc,
      'p',
      'checkin-panel-intro',
      'Optional emotional baggage scale. Excess weight triggers a dry warning and never blocks check-in.'
    );
    stepBaggage.appendChild(baggageIntro);

    var baggageSlot = el(doc, 'div', 'checkin-module-slot');
    baggageSlot.setAttribute('data-checkin-baggage-slot', '');
    stepBaggage.appendChild(baggageSlot);

    var baggageActions = el(doc, 'div', 'checkin-actions');
    var baggageBackBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Back');
    baggageBackBtn.type = 'button';
    baggageBackBtn.setAttribute('data-checkin-back', 'details');
    var baggageResetBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Reset');
    baggageResetBtn.type = 'button';
    baggageResetBtn.setAttribute('data-checkin-reset', '');
    var baggageSkipBtn = el(doc, 'button', 'checkin-btn checkin-btn-ghost', 'Skip Baggage');
    baggageSkipBtn.type = 'button';
    baggageSkipBtn.setAttribute('data-checkin-skip-baggage', '');
    var baggageNextBtn = el(doc, 'button', 'checkin-btn checkin-btn-primary', 'Continue to Seat');
    baggageNextBtn.type = 'button';
    baggageNextBtn.setAttribute('data-checkin-next-seats', '');
    baggageActions.appendChild(baggageBackBtn);
    baggageActions.appendChild(baggageResetBtn);
    baggageActions.appendChild(baggageSkipBtn);
    baggageActions.appendChild(baggageNextBtn);
    stepBaggage.appendChild(baggageActions);
    body.appendChild(stepBaggage);

    // =========================================================================
    // STEP 3: SEATS (IDGAFSeats HOOK + STANDALONE FALLBACK)
    // =========================================================================
    var stepSeats = el(doc, 'section', 'checkin-panel');
    stepSeats.setAttribute('data-checkin-step', 'seats');
    stepSeats.setAttribute('aria-label', 'Step 3: Seat assignment');
    stepSeats.hidden = true;

    var seatsIntro = el(
      doc,
      'p',
      'checkin-panel-intro',
      'Select your seat. One rejection gag max before Economy Minus confirms seat 42E.'
    );
    stepSeats.appendChild(seatsIntro);

    var seatsSlot = el(doc, 'div', 'checkin-module-slot');
    seatsSlot.setAttribute('data-checkin-seats-slot', '');
    stepSeats.appendChild(seatsSlot);

    var seatsActions = el(doc, 'div', 'checkin-actions');
    var seatsBackBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Back');
    seatsBackBtn.type = 'button';
    seatsBackBtn.setAttribute('data-checkin-back', 'baggage');
    var seatsResetBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Reset');
    seatsResetBtn.type = 'button';
    seatsResetBtn.setAttribute('data-checkin-reset', '');
    var seatsSkipBtn = el(doc, 'button', 'checkin-btn checkin-btn-ghost', 'Skip Seat');
    seatsSkipBtn.type = 'button';
    seatsSkipBtn.setAttribute('data-checkin-skip-seats', '');
    var seatsNextBtn = el(
      doc,
      'button',
      'checkin-btn checkin-btn-primary',
      'Issue Boarding Pass'
    );
    seatsNextBtn.type = 'button';
    seatsNextBtn.setAttribute('data-checkin-next-review', '');
    seatsActions.appendChild(seatsBackBtn);
    seatsActions.appendChild(seatsResetBtn);
    seatsActions.appendChild(seatsSkipBtn);
    seatsActions.appendChild(seatsNextBtn);
    stepSeats.appendChild(seatsActions);
    body.appendChild(stepSeats);

    // =========================================================================
    // STEP 4: REVIEW / PASS / EXPORT (IDGAFPass + IDGAFExport + IDGAFRewards)
    // =========================================================================
    var stepReview = el(doc, 'section', 'checkin-panel');
    stepReview.setAttribute('data-checkin-step', 'review');
    stepReview.setAttribute('aria-label', 'Step 4: Boarding pass and export');
    stepReview.hidden = true;

    var reviewSummaryEl = el(doc, 'dl', 'checkin-review-summary');
    reviewSummaryEl.setAttribute('data-checkin-review-summary', '');
    stepReview.appendChild(reviewSummaryEl);

    var passSlot = el(doc, 'div', 'checkin-module-slot checkin-pass-slot');
    passSlot.setAttribute('data-checkin-pass-slot', '');
    stepReview.appendChild(passSlot);

    var exportSlot = el(doc, 'div', 'checkin-module-slot checkin-export-slot');
    exportSlot.setAttribute('data-checkin-export-slot', '');
    stepReview.appendChild(exportSlot);

    var reviewActions = el(doc, 'div', 'checkin-actions');
    var reviewBackBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', 'Back');
    reviewBackBtn.type = 'button';
    reviewBackBtn.setAttribute('data-checkin-back', 'seats');
    var reviewResetBtn = el(
      doc,
      'button',
      'checkin-btn checkin-btn-secondary',
      'Start Over / Reset'
    );
    reviewResetBtn.type = 'button';
    reviewResetBtn.setAttribute('data-checkin-reset', '');
    var reviewPrintBtn = el(doc, 'button', 'checkin-btn checkin-btn-primary', 'Print Pass');
    reviewPrintBtn.type = 'button';
    reviewPrintBtn.setAttribute('data-checkin-print', '');
    var reviewDoneBtn = el(doc, 'button', 'checkin-btn checkin-btn-ghost', 'Done');
    reviewDoneBtn.type = 'button';
    reviewDoneBtn.setAttribute('data-checkin-done', '');
    reviewActions.appendChild(reviewBackBtn);
    reviewActions.appendChild(reviewResetBtn);
    reviewActions.appendChild(reviewPrintBtn);
    reviewActions.appendChild(reviewDoneBtn);
    stepReview.appendChild(reviewActions);
    body.appendChild(stepReview);

    var stepPanels = [stepDetails, stepBaggage, stepSeats, stepReview];

    // =========================================================================
    // SIBLING MODULE MOUNTING + FALLBACK RENDERERS
    // =========================================================================
    function renderFallbackBaggage() {
      baggageSlot.replaceChildren();
      var box = el(doc, 'div', 'checkin-fallback-box');
      box.setAttribute('data-checkin-fallback-baggage', '');
      box.appendChild(el(doc, 'h3', 'checkin-fallback-title', 'EMOTIONAL BAGGAGE ALLOWANCE: 23 KG'));

      var totalDisplay = el(doc, 'p', 'checkin-fallback-readout', 'Selected: 0 kg / 23 kg allowance.');
      box.appendChild(totalDisplay);

      var list = el(doc, 'div', 'checkin-fallback-list');
      function recomputeFallbackBaggage() {
        var ids = [];
        var total = 0;
        for (var k = 0; k < FALLBACK_BAGGAGE_ITEMS.length; k += 1) {
          var it = FALLBACK_BAGGAGE_ITEMS[k];
          if (fallbackBaggageSelected[it.id]) {
            ids.push(it.id);
            total += it.kg;
          }
        }
        var over = total > 23;
        totalDisplay.textContent = over
          ? 'Selected: ' +
            total +
            ' kg / 23 kg allowance. Excess baggage noted ($0.00 fee; check-in still allowed).'
          : 'Selected: ' + total + ' kg / 23 kg allowance ($0.00).';
        store.setBaggage({
          totalKg: total,
          allowanceKg: 23,
          selectedIds: ids,
          itemCount: ids.length,
          passSummary: {
            line: 'BAGGAGE: ' + total + ' KG / 23 KG ALLOWANCE'
          },
          feeText: over
            ? 'Overweight emotional baggage accepted ($0.00 fee).'
            : 'Within 23 kg allowance ($0.00).'
        });
      }

      for (var bIdx = 0; bIdx < FALLBACK_BAGGAGE_ITEMS.length; bIdx += 1) {
        var item = FALLBACK_BAGGAGE_ITEMS[bIdx];
        var lbl = el(doc, 'label', 'checkin-option-card checkin-fallback-check');
        var cb = el(doc, 'input', 'checkin-checkbox');
        cb.type = 'checkbox';
        cb.value = item.id;
        cb.checked = Boolean(fallbackBaggageSelected[item.id]);
        cb.setAttribute('data-fallback-baggage-id', item.id);
        lbl.appendChild(cb);
        lbl.appendChild(
          el(doc, 'span', 'checkin-option-title', item.label + ' (' + item.kg + ' kg)')
        );
        list.appendChild(lbl);
        (function (bagItem, checkboxEl) {
          checkboxEl.addEventListener('change', function () {
            fallbackBaggageSelected[bagItem.id] = checkboxEl.checked;
            recomputeFallbackBaggage();
          });
        })(item, cb);
      }
      box.appendChild(list);
      baggageSlot.appendChild(box);
    }

    function ensureBaggageMounted() {
      var bagApi = win && win.IDGAFBaggage;
      if (bagApi && typeof bagApi.mount === 'function') {
        if (!baggageController) {
          baggageSlot.replaceChildren();
          baggageController = bagApi.mount(baggageSlot, {
            onChange: function (bagSnap) {
              store.setBaggage(bagSnap);
            },
            onReset: function () {
              store.setBaggage(null);
            }
          });
        }
        return;
      }
      if (!baggageSlot.querySelector('[data-checkin-fallback-baggage]')) {
        renderFallbackBaggage();
      }
    }

    function renderFallbackSeats() {
      seatsSlot.replaceChildren();
      var box = el(doc, 'div', 'checkin-fallback-box');
      box.setAttribute('data-checkin-fallback-seats', '');
      box.appendChild(el(doc, 'h3', 'checkin-fallback-title', 'ECONOMY MINUS SEAT ASSIGNMENT'));
      var msgEl = el(
        doc,
        'p',
        'checkin-fallback-readout',
        'Pick a seat below. Maximum one rejection gag before 42E is confirmed.'
      );
      msgEl.setAttribute('data-fallback-seat-msg', '');
      box.appendChild(msgEl);

      var btnRow = el(doc, 'div', 'checkin-fallback-seat-row');
      for (var k = 0; k < FALLBACK_SEATS.length; k += 1) {
        var sItem = FALLBACK_SEATS[k];
        var sBtn = el(doc, 'button', 'checkin-btn checkin-btn-secondary', sItem.label);
        sBtn.type = 'button';
        sBtn.setAttribute('data-fallback-seat-id', sItem.id);
        btnRow.appendChild(sBtn);
        (function (seatDef) {
          sBtn.addEventListener('click', function () {
            if (seatDef.id === '69B') {
              fallbackSeatAttempted69B = true;
            }
            if (seatDef.id === DEFAULT_SEAT_CODE) {
              msgEl.textContent = seatDef.assignMessage;
              store.setSeat(
                {
                  assignedSeat: DEFAULT_SEAT_CODE,
                  requestedSeat: DEFAULT_SEAT_CODE,
                  rejectionCount: fallbackSeatRejections,
                  acknowledged69B: fallbackSeatAttempted69B,
                  skipped: false
                },
                {
                  seat: DEFAULT_SEAT_CODE,
                  position: 'middle',
                  label: 'Last middle seat beside the aft lavatory',
                  assigned: true
                }
              );
            } else {
              if (fallbackSeatRejections < 1) {
                fallbackSeatRejections = 1;
                msgEl.textContent = seatDef.rejectMessage;
              } else {
                msgEl.textContent =
                  'Rejection gag cap reached (1 max). Seat 42E beside the aft lavatory is confirmed.';
              }
              store.setSeat(
                {
                  assignedSeat: DEFAULT_SEAT_CODE,
                  requestedSeat: seatDef.id,
                  rejectedSeats: [seatDef.id],
                  rejectionCount: fallbackSeatRejections,
                  acknowledged69B: fallbackSeatAttempted69B,
                  skipped: false
                },
                {
                  seat: DEFAULT_SEAT_CODE,
                  position: 'middle',
                  label: 'Last middle seat beside the aft lavatory',
                  assigned: true
                }
              );
            }
            announce(msgEl.textContent);
          });
        })(sItem);
      }
      box.appendChild(btnRow);
      seatsSlot.appendChild(box);
    }

    function ensureSeatsMounted() {
      var seatsApi = win && win.IDGAFSeats;
      if (seatsApi && typeof seatsApi.mount === 'function') {
        if (!seatsController) {
          seatsSlot.replaceChildren();
          seatsController = seatsApi.mount(seatsSlot, {
            onChange: function (seatState, seatPass) {
              store.setSeat(seatState, seatPass);
            },
            onAssign: function (seatPass, seatState) {
              store.setSeat(seatState, seatPass);
            },
            onProceed: function (seatPass, seatState) {
              store.setSeat(seatState, seatPass);
              completeCheckin('completed');
            },
            onSkip: function (seatPass, seatState) {
              store.setSeat(seatState, seatPass);
            },
            onReset: function () {
              store.setSeat(null, null);
            }
          });
        }
        return;
      }
      if (!seatsSlot.querySelector('[data-checkin-fallback-seats]')) {
        renderFallbackSeats();
      }
    }

    function destroyPassAndExport() {
      if (passController && typeof passController.destroy === 'function') {
        passController.destroy();
      }
      passController = null;
      passSlot.replaceChildren();

      if (exportController && typeof exportController.destroy === 'function') {
        exportController.destroy();
      }
      exportController = null;
      exportSlot.replaceChildren();
    }

    function renderFallbackPass(snapshot) {
      var card = el(doc, 'article', 'checkin-fallback-pass');
      card.setAttribute('data-checkin-fallback-pass', '');
      card.appendChild(el(doc, 'div', 'checkin-pass-eyebrow', 'CHIEFGYK3D INTERNATIONAL / BOARDING PASS'));
      card.appendChild(el(doc, 'h3', 'checkin-pass-dest', snapshot.flight.destination));

      var meta = el(doc, 'dl', 'checkin-pass-grid');
      function addItem(dtText, ddText, cls) {
        var wrap = el(doc, 'div', 'checkin-pass-item' + (cls ? ' ' + cls : ''));
        wrap.appendChild(el(doc, 'dt', 'checkin-pass-dt', dtText));
        wrap.appendChild(el(doc, 'dd', 'checkin-pass-dd', ddText));
        meta.appendChild(wrap);
      }

      addItem('FLIGHT', snapshot.flight.flight);
      addItem('GATE', snapshot.flight.gate);
      addItem('TIME', snapshot.flight.time);
      addItem('CABIN', snapshot.cabinLabel.toUpperCase());
      addItem('PASSENGER', snapshot.alias || 'ANONYMOUS PASSENGER', 'checkin-pass-passenger');
      addItem(
        'DEPARTURE REASON',
        snapshot.reasonLabel || 'UNSOLICITED DEPARTURE ANNOUNCEMENT',
        'checkin-pass-reason'
      );
      addItem(
        'EMOTIONAL BAGGAGE',
        snapshot.baggage ? snapshot.baggage.line : 'UNWEIGHED (23 KG ALLOWANCE)',
        'checkin-pass-baggage'
      );
      addItem(
        'SEAT',
        snapshot.seat ? snapshot.seat.seat : DEFAULT_SEAT_CODE,
        'checkin-pass-seat'
      );
      card.appendChild(meta);
      card.appendChild(
        el(
          doc,
          'p',
          'checkin-pass-privacy',
          'LOCAL ONLY: Alias stays in memory on this device. No payment collected ($0.00).'
        )
      );
      passSlot.replaceChildren(card);
    }

    function renderReviewStep() {
      var snap = store.getSnapshot(passExtras);

      // Summary strip
      reviewSummaryEl.replaceChildren();
      var items = [
        ['FLIGHT', snap.flight.flight + ' -> ' + snap.flight.destination],
        ['CABIN', snap.cabinLabel + ' (' + snap.fareTotal + ')'],
        ['PASSENGER', snap.alias || 'Anonymous (local-only)'],
        ['REASON', snap.reasonLabel || 'Skipped'],
        [
          'BAGGAGE',
          snap.baggage ? snap.baggage.totalKg + ' kg / ' + snap.baggage.allowanceKg + ' kg' : 'Skipped'
        ],
        ['SEAT', snap.seat ? snap.seat.seat : DEFAULT_SEAT_CODE]
      ];
      for (var k = 0; k < items.length; k += 1) {
        var box = el(doc, 'div', 'checkin-summary-item');
        box.appendChild(el(doc, 'dt', 'checkin-summary-dt', items[k][0]));
        box.appendChild(el(doc, 'dd', 'checkin-summary-dd', items[k][1]));
        reviewSummaryEl.appendChild(box);
      }

      // Mount or update IDGAFPass
      var passApi = win && win.IDGAFPass;
      if (passApi && typeof passApi.render === 'function') {
        if (passController && typeof passController.update === 'function') {
          passController.update(snap.passData);
        } else {
          passSlot.replaceChildren();
          passController = passApi.render(passSlot, snap.passData);
        }
      } else {
        passController = null;
        renderFallbackPass(snap);
      }

      // Mount or refresh IDGAFExport
      var exportApi = win && win.IDGAFExport;
      if (exportApi && typeof exportApi.mount === 'function') {
        if (exportController && typeof exportController.refresh === 'function') {
          exportController.refresh();
        } else {
          exportSlot.replaceChildren();
          exportController = exportApi.mount(exportSlot, {
            getPassData: function () {
              return store.buildPassData(passExtras);
            },
            baseUrl: passExtras.baseUrl || undefined,
            tuxSrc: passExtras.tuxSrc || undefined
          });
        }
      } else {
        exportController = null;
        exportSlot.replaceChildren();
      }
    }

    // =========================================================================
    // UI SYNC
    // =========================================================================
    function syncDetailsUI() {
      var snap = store.getSnapshot(passExtras);
      if (aliasInput.value !== snap.alias) {
        aliasInput.value = snap.alias;
      }
      for (var idx = 0; idx < REASONS.length; idx += 1) {
        var rId = REASONS[idx].id;
        var isChecked = snap.reasonId === rId;
        reasonInputs[rId].checked = isChecked;
        reasonCards[rId].setAttribute('data-selected', isChecked ? 'true' : 'false');
      }
      for (var c = 0; c < CABINS.length; c += 1) {
        var cId = CABINS[c].id;
        var isSel = snap.cabinId === cId;
        cabinButtons[cId].setAttribute('aria-checked', isSel ? 'true' : 'false');
        cabinButtons[cId].setAttribute('data-selected', isSel ? 'true' : 'false');
      }
      fareLineEl.textContent =
        'FARE TIER: ' + snap.cabinLabel.toUpperCase() + ' / DISPLAY PRICE: ' + snap.fareTotal.toUpperCase();
    }

    function syncAllUI() {
      var snap = store.getSnapshot(passExtras);
      flightCodeEl.textContent = snap.flight.flight;
      flightDestEl.textContent = snap.flight.destination;
      flightMetaEl.textContent = 'GATE ' + snap.flight.gate + ' / ' + snap.flight.time;
      flightCabinBadge.textContent = snap.cabinLabel.toUpperCase();

      for (var p = 0; p < stepPanels.length; p += 1) {
        var active = p === snap.stepIndex;
        stepPanels[p].hidden = !active;
        stepItems[p].setAttribute('data-active', active ? 'true' : 'false');
        stepItems[p].setAttribute('data-complete', p < snap.stepIndex ? 'true' : 'false');
        if (active) {
          stepItems[p].setAttribute('aria-current', 'step');
        } else {
          stepItems[p].removeAttribute('aria-current');
        }
      }

      syncDetailsUI();
      if (snap.stepId === 'baggage') {
        ensureBaggageMounted();
      } else if (snap.stepId === 'seats') {
        ensureSeatsMounted();
      } else if (snap.stepId === 'review') {
        renderReviewStep();
      }
    }

    function completeCheckin(mode) {
      var snap = mode === 'quick-skip' ? store.quickSkip() : store.markComplete();
      if (mode === 'quick-skip') {
        if (baggageController && typeof baggageController.reset === 'function') {
          baggageController.reset();
        }
        if (seatsController && typeof seatsController.reset === 'function') {
          seatsController.reset();
        }
        fallbackBaggageSelected = Object.create(null);
        fallbackSeatRejections = 0;
        fallbackSeatAttempted69B = false;
        // Re-apply quickSkip in case sibling reset callbacks ran
        snap = store.quickSkip();
      }
      completionSeq += 1;
      syncAllUI();
      var finalSnap = store.getSnapshot(passExtras);
      emitRewardsTelemetry(win, myInstanceId, completionSeq, finalSnap.mode, finalSnap);
      announce(
        finalSnap.mode === 'quick-skip'
          ? 'Check-in skipped. Anonymous boarding pass ready for ' + finalSnap.flight.flight + '.'
          : 'Boarding pass issued for ' +
              finalSnap.flight.flight +
              ' in ' +
              finalSnap.cabinLabel +
              '.'
      );
      if (onComplete) {
        onComplete(finalSnap);
      }
      return finalSnap;
    }

    function performReset(nextFlight, silent) {
      if (baggageController && typeof baggageController.reset === 'function') {
        baggageController.reset();
      }
      if (seatsController && typeof seatsController.reset === 'function') {
        seatsController.reset();
      }
      fallbackBaggageSelected = Object.create(null);
      fallbackSeatRejections = 0;
      fallbackSeatAttempted69B = false;
      destroyPassAndExport();
      if (baggageSlot.querySelector('[data-checkin-fallback-baggage]')) {
        renderFallbackBaggage();
      }
      if (seatsSlot.querySelector('[data-checkin-fallback-seats]')) {
        renderFallbackSeats();
      }
      store.reset(nextFlight);
      syncAllUI();
      var snap = store.getSnapshot(passExtras);
      if (!silent) {
        announce('Check-in reset. All personal inputs, reason, baggage, and seat cleared.');
        if (onReset) {
          onReset(snap);
        }
      }
      return snap;
    }

    function openDialog(flightOrOpts) {
      if (destroyed) {
        return store.getSnapshot(passExtras);
      }
      var currentSnap = store.getSnapshot(passExtras);
      var nextFlight = null;
      var forceFresh = false;
      var opener = null;

      if (flightOrOpts && typeof flightOrOpts === 'object' && !Array.isArray(flightOrOpts)) {
        if ('flight' in flightOrOpts && typeof flightOrOpts.flight === 'object') {
          nextFlight = flightOrOpts.flight;
        } else if (
          'flight' in flightOrOpts ||
          'destination' in flightOrOpts ||
          'dest' in flightOrOpts ||
          'id' in flightOrOpts
        ) {
          nextFlight = flightOrOpts;
        }
        if (flightOrOpts.fresh === true) {
          forceFresh = true;
        }
        if (flightOrOpts.opener && typeof flightOrOpts.opener.focus === 'function') {
          opener = flightOrOpts.opener;
        }
      } else if (Array.isArray(flightOrOpts)) {
        nextFlight = flightOrOpts;
      }

      var normalizedNext = nextFlight ? normalizeFlight(nextFlight) : null;
      var flightChanged = Boolean(normalizedNext && normalizedNext.id !== currentSnap.flight.id);
      if (forceFresh || currentSnap.completed || flightChanged) {
        performReset(normalizedNext || undefined, true);
      } else if (normalizedNext) {
        store.setFlight(normalizedNext);
      }

      returnFocusEl = opener || doc.activeElement;
      store.setOpen(true);
      syncAllUI();

      if (!dialog.open) {
        if (typeof dialog.showModal === 'function') {
          dialog.showModal();
        } else {
          dialog.setAttribute('open', '');
        }
      }
      focusWithoutScroll(titleEl);
      announce('Optional departure check-in opened for ' + store.getSnapshot(passExtras).flight.flight + '.');
      return store.getSnapshot(passExtras);
    }

    function closeDialog(reason) {
      if (destroyed) {
        return store.getSnapshot(passExtras);
      }
      var wasOpen = dialog.open || store.getSnapshot(passExtras).isOpen;
      closingReason = typeof reason === 'string' ? reason : 'close';
      closeHandled = true;
      store.setOpen(false);
      if (dialog.open) {
        if (typeof dialog.close === 'function') {
          dialog.close();
        } else {
          dialog.removeAttribute('open');
        }
      }
      if (returnFocusEl && doc.contains(returnFocusEl)) {
        focusWithoutScroll(returnFocusEl);
      }
      returnFocusEl = null;
      if (wasOpen && closingReason !== 'done' && closingReason !== 'destroy' && onCancel) {
        onCancel(store.getSnapshot(passExtras));
      }
      return store.getSnapshot(passExtras);
    }

    // =========================================================================
    // EVENT LISTENERS
    // =========================================================================
    listen(aliasInput, 'input', function () {
      store.setAlias(aliasInput.value);
    });

    listen(closeBtn, 'click', function () {
      closeDialog('cancel');
    });

    listen(quickPassBtn, 'click', function () {
      completeCheckin('quick-skip');
    });

    listen(detailsNextBtn, 'click', function () {
      store.setAlias(aliasInput.value);
      store.setStep('baggage');
      syncAllUI();
      announce('Step 2 of 4: Optional emotional baggage.');
    });

    listen(detailsSkipBtn, 'click', function () {
      store.skipStep('details');
      syncAllUI();
      announce('Details skipped with no personal answers saved. Step 2 of 4: Baggage.');
    });

    listen(baggageNextBtn, 'click', function () {
      store.setStep('seats');
      syncAllUI();
      announce('Step 3 of 4: Economy Minus seat assignment.');
    });

    listen(baggageSkipBtn, 'click', function () {
      if (baggageController && typeof baggageController.reset === 'function') {
        baggageController.reset();
      }
      fallbackBaggageSelected = Object.create(null);
      if (baggageSlot.querySelector('[data-checkin-fallback-baggage]')) {
        renderFallbackBaggage();
      }
      store.skipStep('baggage');
      syncAllUI();
      announce('Baggage step skipped. Step 3 of 4: Seat assignment.');
    });

    listen(seatsNextBtn, 'click', function () {
      completeCheckin('completed');
    });

    listen(seatsSkipBtn, 'click', function () {
      if (seatsController && typeof seatsController.reset === 'function') {
        seatsController.reset();
      }
      fallbackSeatRejections = 0;
      fallbackSeatAttempted69B = false;
      if (seatsSlot.querySelector('[data-checkin-fallback-seats]')) {
        renderFallbackSeats();
      }
      store.skipStep('seats');
      completeCheckin('completed');
    });

    var backButtons = [baggageBackBtn, seatsBackBtn, reviewBackBtn];
    for (var b = 0; b < backButtons.length; b += 1) {
      (function (btn) {
        listen(btn, 'click', function () {
          var targetStep = btn.getAttribute('data-checkin-back');
          store.setStep(targetStep);
          syncAllUI();
          announce('Returned to ' + targetStep + ' step.');
        });
      })(backButtons[b]);
    }

    var resetButtons = [detailsResetBtn, baggageResetBtn, seatsResetBtn, reviewResetBtn];
    for (var r = 0; r < resetButtons.length; r += 1) {
      listen(resetButtons[r], 'click', function () {
        performReset(undefined, false);
      });
    }

    listen(reviewPrintBtn, 'click', function () {
      if (win && typeof win.print === 'function') {
        win.print();
      }
      announce('Print dialog requested for your Economy Minus boarding pass.');
    });

    listen(reviewDoneBtn, 'click', function () {
      closeDialog('done');
    });

    listen(dialog, 'cancel', function (ev) {
      ev.preventDefault();
      closeDialog('escape');
    });

    listen(dialog, 'close', function () {
      var handled = closeHandled;
      var reason = closingReason || 'cancel';
      closeHandled = false;
      closingReason = '';
      store.setOpen(false);
      if (returnFocusEl && doc.contains(returnFocusEl)) {
        focusWithoutScroll(returnFocusEl);
      }
      returnFocusEl = null;
      if (!handled && reason !== 'done' && reason !== 'destroy' && onCancel) {
        onCancel(store.getSnapshot(passExtras));
      }
    });

    containerEl.replaceChildren(dialog);
    syncAllUI();

    return deepFreeze({
      open: openDialog,
      close: function () {
        return closeDialog('close');
      },
      reset: function () {
        return performReset(undefined, false);
      },
      getState: function () {
        return store.getSnapshot(passExtras);
      },
      destroy: function () {
        if (destroyed) {
          return;
        }
        destroyed = true;
        closingReason = 'destroy';
        if (dialog.open && typeof dialog.close === 'function') {
          dialog.close();
        }
        for (var l = 0; l < listeners.length; l += 1) {
          listeners[l].target.removeEventListener(listeners[l].type, listeners[l].handler);
        }
        listeners.length = 0;
        if (baggageController && typeof baggageController.destroy === 'function') {
          baggageController.destroy();
        }
        baggageController = null;
        if (seatsController && typeof seatsController.destroy === 'function') {
          seatsController.destroy();
        }
        seatsController = null;
        destroyPassAndExport();
        store.reset();
        containerEl.replaceChildren();
      }
    });
  }

  var api = deepFreeze({
    FARE_CLASS: FARE_CLASS,
    REASONS: REASONS,
    REASON_IDS: REASON_IDS,
    CABINS: CABINS,
    STEPS: STEPS,
    DEFAULT_FLIGHT: DEFAULT_FLIGHT,
    createState: createState,
    mount: mount
  });

  if (root && typeof root === 'object') {
    Object.defineProperty(root, 'IDGAFCheckin', {
      value: api,
      writable: false,
      enumerable: true,
      configurable: false
    });
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
