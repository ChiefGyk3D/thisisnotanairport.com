/*
 * Apache-2.0 License
 * ChiefGyk3D International - Full Terminal Integration Glue
 *
 * Coordinates all approved Phase 1-5 modules cleanly:
 * - #10 Arrivals tab switch + Arrival-cannot-issue-departing-pass guard
 * - #7 Accessible flight row selection (disabled on Arrivals, 3rd-row fallback)
 * - #11/#12 Gate PA player with clatter ducking and #50 achievement hook
 * - #8 URL #<flightId> fragment sharing + #18 companion fallback routes
 * - #13/#14/#15 Optional Check-in, Baggage & Seats (lazy-loaded on demand)
 * - #16/#17 Personalized QR Pass & Story/Feed/Landscape PNG exports
 * - #20 Overhead Wayfinding signage strictly lazy-loading #21-#25 on demand
 * - #26 Easter eggs (Konami Tux, 5x Unix clock, Arch BTW, maintenance shell)
 */
(function initTerminalApp(root) {
  'use strict';

  var board = root.IDGAFBoard;
  if (!board) {
    return;
  }

  var doc = root.document;
  var arrivalsApi = root.IDGAFArrivals || null;
  var selectApi = root.IDGAFSelect || null;
  var paApi = root.IDGAFPA || null;
  var announcementsApi = root.IDGAFAnnouncements || null;
  var shareApi = root.IDGAFShare || null;
  var qrApi = root.IDGAFQR || null;
  var navApi = root.IDGAFNav || null;
  var eggsApi = root.IDGAFEggs || null;
  var seasonalApi = root.IDGAFSeasonal || null;

  var CANONICAL_ORIGIN = 'https://thisisnotanairport.com';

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

  // Companion reply-route flights from #18 that map onto base schedule rows.
  var COMPANION_ROUTES = Object.freeze({
    'cope-001-acceptance': Object.freeze({
      id: 'cope-001-acceptance',
      boardFallbackId: 'cry-247-therapy',
      airline: 'IDGAF Airlines',
      flight: 'COPE 001',
      dest: 'ACCEPTANCE',
      fullDest: 'Acceptance',
      gate: 'D08',
      status: 'SEETHING',
      fullStatus: 'Seething'
    }),
    'git-600-read-the-docs': Object.freeze({
      id: 'git-600-read-the-docs',
      boardFallbackId: 'fafo-666-find-out',
      airline: 'IDGAF Airlines',
      flight: 'GIT 600',
      dest: 'READ THE DOCS',
      fullDest: 'Read The Docs',
      gate: 'M01',
      status: 'SKILL ISSUE',
      fullStatus: 'Skill Issue'
    }),
    'ack-400-the-replies': Object.freeze({
      id: 'ack-400-the-replies',
      boardFallbackId: 'lmao-007-the-comments',
      airline: 'IDGAF Airlines',
      flight: 'ACK 400',
      dest: 'THE REPLIES',
      fullDest: 'The Replies',
      gate: 'U01',
      status: 'PEDANTIC',
      fullStatus: 'Pedantic'
    }),
    'btw-001-the-arch-wiki': Object.freeze({
      id: 'btw-001-the-arch-wiki',
      boardFallbackId: 'dns-053-localhost',
      airline: 'IDGAF Airlines',
      flight: 'BTW 001',
      dest: 'THE ARCH WIKI',
      fullDest: 'The Arch Wiki',
      gate: 'A77',
      status: 'PACMAN -SYU',
      fullStatus: 'Pacman -Syu'
    }),
    'ai-999-artificial-incompetence': Object.freeze({
      id: 'ai-999-artificial-incompetence',
      boardFallbackId: 'ai-999-my-sources',
      airline: 'IDGAF Airlines',
      flight: 'AI  999',
      dest: 'AI INCOMPETENCE',
      fullDest: 'Artificial Incompetence International',
      gate: 'GPU',
      status: 'HALLUCINATED',
      fullStatus: 'Hallucinated'
    }),
    'idgaf-404-gate-not-found': Object.freeze({
      id: 'idgaf-404-gate-not-found',
      boardFallbackId: 'idgaf-404-somewhere-else',
      airline: 'IDGAF Airlines',
      flight: 'IDGAF404',
      dest: 'GATE NOT FOUND',
      fullDest: 'Gate Not Found',
      gate: '404',
      status: 'NOT FOUND',
      fullStatus: 'Not Found'
    })
  });

  var FALLBACK_REASONS = Object.freeze([
    { id: 'disagreement', label: 'Someone disagreed with me online' },
    { id: 'oppression', label: 'Mistaking disagreement for oppression' },
    { id: 'years_of_loyalty', label: 'I followed you for years (no contract)' },
    { id: 'ai_use', label: 'AI opinion violated my worldview' },
    { id: 'linux_distro', label: 'Linux distro superiority (I use Arch, btw)' },
    { id: 'politics', label: 'Politics appeared in my feed' },
    { id: 'free_support', label: 'Free tech support did not reply fast enough' },
    { id: 'six_seconds', label: 'Watched six seconds and formed a thesis' },
    { id: 'customer_service', label: 'Expected customer service from a free account' },
    { id: 'other', label: 'Unsolicited eight-paragraph goodbye' }
  ]);

  // Lightweight in-memory queue for allowlisted reward events before rewards.js lazy-loads.
  var pendingRewardEvents = [];
  var seenPendingActionKeys = Object.create(null);
  function emitRewardEvent(eventName, meta) {
    var payload = meta || {};
    if (root.IDGAFRewards && typeof root.IDGAFRewards.recordEvent === 'function') {
      try {
        root.IDGAFRewards.recordEvent(eventName, payload);
      } catch (_err) {
        // Never disrupt UI if rewards storage is restricted.
      }
      return;
    }
    if (typeof payload.actionId === 'string' && payload.actionId) {
      var dedupeKey = eventName + ':' + payload.actionId;
      if (seenPendingActionKeys[dedupeKey]) {
        return;
      }
      seenPendingActionKeys[dedupeKey] = true;
    }
    if (pendingRewardEvents.length < 64) {
      pendingRewardEvents.push({ eventName: eventName, meta: payload });
    }
  }

  function flushPendingRewards() {
    if (!root.IDGAFRewards || typeof root.IDGAFRewards.recordEvent !== 'function') {
      return;
    }
    while (pendingRewardEvents.length > 0) {
      var next = pendingRewardEvents.shift();
      try {
        root.IDGAFRewards.recordEvent(next.eventName, next.meta);
      } catch (_err) {
        // Ignore storage errors.
      }
    }
  }

  // Lazy-load helper for optional check-in / baggage / seats assets (strictly same-origin).
  var loadedAssets = Object.create(null);
  var inFlightAssets = Object.create(null);

  function loadLocalStyle(href) {
    var key = 'css:' + href;
    if (loadedAssets[key]) {
      return Promise.resolve();
    }
    if (inFlightAssets[key]) {
      return inFlightAssets[key];
    }
    var links = doc.querySelectorAll('link[rel="stylesheet"]');
    for (var i = 0; i < links.length; i += 1) {
      if (links[i].getAttribute('href') === href) {
        loadedAssets[key] = true;
        return Promise.resolve();
      }
    }
    var pending = new Promise(function (resolve) {
      var link = doc.createElement('link');
      link.rel = 'stylesheet';
      link.href = href;
      link.addEventListener('load', function () {
        delete inFlightAssets[key];
        loadedAssets[key] = true;
        resolve();
      });
      link.addEventListener('error', function () {
        delete inFlightAssets[key];
        if (link.parentNode) {
          link.parentNode.removeChild(link);
        }
        resolve();
      });
      (doc.head || doc.documentElement).appendChild(link);
    });
    inFlightAssets[key] = pending;
    return pending;
  }

  function loadLocalScript(src, globalCheck) {
    var key = 'js:' + src;
    if (typeof globalCheck === 'function' && globalCheck()) {
      loadedAssets[key] = true;
      return Promise.resolve(true);
    }
    if (inFlightAssets[key]) {
      return inFlightAssets[key];
    }
    if (loadedAssets[key]) {
      return Promise.resolve(Boolean(typeof globalCheck === 'function' ? globalCheck() : true));
    }
    var pending = new Promise(function (resolve) {
      var script = doc.createElement('script');
      script.src = src;
      script.async = true;
      script.addEventListener('load', function () {
        delete inFlightAssets[key];
        loadedAssets[key] = true;
        resolve(Boolean(typeof globalCheck === 'function' ? globalCheck() : true));
      });
      script.addEventListener('error', function () {
        delete inFlightAssets[key];
        if (script.parentNode) {
          script.parentNode.removeChild(script);
        }
        resolve(false);
      });
      (doc.head || doc.documentElement).appendChild(script);
    });
    inFlightAssets[key] = pending;
    return pending;
  }

  // ---------------------------------------------------------------------------
  // 1. Departures / Arrivals Tab Chrome (#10) - ZERO double-binding on board.js
  // ---------------------------------------------------------------------------
  var boardSection = doc.getElementById('board-section');
  var boardShell = doc.getElementById('board-shell');
  var headingEl = boardSection ? boardSection.querySelector('.bar h2') : null;
  var colPlaceEl = doc.getElementById('col-place');
  var taglineEl = doc.querySelector('header p');
  var defaultTagline = taglineEl ? taglineEl.textContent : "There's no need to announce your departure.";
  var tabDeparturesBtn = doc.getElementById('tab-departures');
  var tabArrivalsBtn = doc.getElementById('tab-arrivals');
  var tablistEl = doc.querySelector('#board-tabs [role="tablist"]');
  var modeBadgeEl = doc.getElementById('board-mode-badge');
  var boardSrStatusEl = doc.getElementById('board-sr-status');
  var arrivalsNoticeEl = doc.getElementById('arrivals-notice');
  var arrivalsNoticeBodyEl = doc.getElementById('arrivals-notice-body');
  var arrivalsSwitchBtn = doc.getElementById('arrivals-switch-btn');
  var arrivalsDismissBtn = doc.getElementById('arrivals-dismiss-btn');
  var footerCopyEl = doc.querySelector('#board-footer > div');
  var leaveBtn = doc.getElementById('leave');
  var customizeBtn = doc.getElementById('customize-checkin');
  var noticeReturnFocus = null;

  function hideArrivalsNotice(restoreFocus) {
    if (!arrivalsNoticeEl || arrivalsNoticeEl.hidden) {
      return;
    }
    arrivalsNoticeEl.hidden = true;
    if (restoreFocus && noticeReturnFocus && noticeReturnFocus.isConnected) {
      var target = noticeReturnFocus;
      noticeReturnFocus = null;
      focusWithoutScroll(target);
    }
  }

  function showArrivalsNotice(row) {
    if (!arrivalsNoticeEl || !arrivalsNoticeBodyEl) {
      return;
    }
    noticeReturnFocus = leaveBtn;
    var flightText = row && row.flight ? row.flight : 'INBOUND';
    var originText = row ? row.fullOrigin || row.origin || row.dest || 'Unknown Origin' : 'Unknown Origin';
    arrivalsNoticeBodyEl.textContent =
      'Flight ' +
      flightText +
      ' from ' +
      originText +
      ' is an arrival, not a departure. Boarding passes are only issued from the Departures board.';
    arrivalsNoticeEl.hidden = false;
    if (boardSrStatusEl) {
      boardSrStatusEl.textContent =
        'No departure boarding pass issued for arrival ' +
        flightText +
        '. Switch to Departures to issue a boarding pass.';
    }
    focusWithoutScroll(arrivalsSwitchBtn);
  }

  function syncBoardChrome() {
    var mode = board.getMode();
    var isArrivals = mode === 'arrivals';
    if (tabDeparturesBtn) {
      tabDeparturesBtn.setAttribute('aria-selected', String(!isArrivals));
      tabDeparturesBtn.tabIndex = isArrivals ? -1 : 0;
    }
    if (tabArrivalsBtn) {
      tabArrivalsBtn.setAttribute('aria-selected', String(isArrivals));
      tabArrivalsBtn.tabIndex = isArrivals ? 0 : -1;
    }
    if (boardSection) {
      boardSection.setAttribute('aria-label', isArrivals ? 'Arrivals board' : 'Departures board');
      boardSection.dataset.boardTab = mode;
    }
    if (headingEl) {
      headingEl.textContent = isArrivals ? 'ARRIVALS' : 'DEPARTURES';
    }
    if (colPlaceEl) {
      colPlaceEl.textContent = isArrivals ? 'Origin' : 'Destination';
    }
    if (taglineEl) {
      taglineEl.textContent = isArrivals && arrivalsApi ? arrivalsApi.TAGLINE : defaultTagline;
    }
    if (modeBadgeEl) {
      modeBadgeEl.textContent = isArrivals ? 'INBOUND ONLY' : 'OUTBOUND BOARD';
      modeBadgeEl.classList.toggle('arrivals-mode-badge--active', isArrivals);
    }
    if (footerCopyEl) {
      footerCopyEl.replaceChildren();
      var strongEl = doc.createElement('strong');
      strongEl.textContent = isArrivals ? 'Back already?' : 'Still leaving?';
      footerCopyEl.append(
        strongEl,
        doc.createTextNode(
          isArrivals
            ? ' Arrivals do not get a departure boarding pass.'
            : ' Your boarding pass is ready.'
        )
      );
    }
    if (leaveBtn) {
      leaveBtn.dataset.boardMode = mode;
      leaveBtn.replaceChildren();
      if (isArrivals) {
        leaveBtn.append(doc.createTextNode('Arrivals Desk Info'));
      } else {
        leaveBtn.append(doc.createTextNode('Proceed to Fuck Off '));
        var arrow = doc.createElement('span');
        arrow.textContent = '\u279c';
        leaveBtn.append(arrow);
      }
    }
    if (customizeBtn) {
      customizeBtn.hidden = isArrivals;
    }
    if (!isArrivals) {
      hideArrivalsNotice(false);
    }
  }

  function switchBoardMode(nextMode, opts) {
    var cfg = opts || {};
    var prev = board.getMode();
    board.setMode(nextMode);
    syncBoardChrome();
    if (selectController) {
      selectController.refresh();
    }
    if (boardSrStatusEl && prev !== nextMode) {
      boardSrStatusEl.textContent =
        nextMode === 'arrivals'
          ? 'Arrivals board. ' + (arrivalsApi ? arrivalsApi.TAGLINE : '')
          : 'Departures board.';
    }
    if (cfg.focusTab) {
      var targetBtn = nextMode === 'arrivals' ? tabArrivalsBtn : tabDeparturesBtn;
      focusWithoutScroll(targetBtn);
    }
    syncNavBoardButtons();
  }

  if (tabDeparturesBtn) {
    tabDeparturesBtn.addEventListener('click', function () {
      switchBoardMode('departures');
    });
  }
  if (tabArrivalsBtn) {
    tabArrivalsBtn.addEventListener('click', function () {
      switchBoardMode('arrivals');
    });
  }
  if (tablistEl) {
    tablistEl.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowRight' || event.key === 'ArrowDown' || event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
        event.preventDefault();
        switchBoardMode(board.getMode() === 'departures' ? 'arrivals' : 'departures', { focusTab: true });
      } else if (event.key === 'Home') {
        event.preventDefault();
        switchBoardMode('departures', { focusTab: true });
      } else if (event.key === 'End') {
        event.preventDefault();
        switchBoardMode('arrivals', { focusTab: true });
      }
    });
  }
  if (arrivalsSwitchBtn) {
    arrivalsSwitchBtn.addEventListener('click', function () {
      hideArrivalsNotice(false);
      switchBoardMode('departures', { focusTab: true });
    });
  }
  if (arrivalsDismissBtn) {
    arrivalsDismissBtn.addEventListener('click', function () {
      hideArrivalsNotice(true);
    });
  }
  board.setArrivalsLeaveHandler(showArrivalsNotice);

  // ---------------------------------------------------------------------------
  // 2. Flight Row Selection (#7)
  // ---------------------------------------------------------------------------
  var activeCompanionFlight = null;
  var selectController = null;
  if (selectApi && typeof selectApi.mount === 'function' && boardSection) {
    selectController = selectApi.mount(boardSection, {
      getVisibleFlights: function () {
        return board.getVisibleFlights();
      },
      getDefaultIndex: function () {
        return 2;
      },
      isSelectionAllowed: function () {
        return board.getMode() === 'departures';
      },
      onSelect: function (snapshot) {
        activeCompanionFlight = null;
        if (shareController && snapshot && snapshot.isExplicit) {
          shareController.setFlightHash(snapshot.id, { replace: true });
        }
      },
      onOpenPass: function (snapshot, meta) {
        activeCompanionFlight = null;
        board.openPassForFlight(snapshot, { triggerEl: meta && meta.trigger ? meta.trigger : leaveBtn });
      }
    });

    board.setSelectedFlightResolver(function () {
      if (activeCompanionFlight) {
        return activeCompanionFlight;
      }
      if (!selectController) {
        return null;
      }
      var snap = selectController.getSelected();
      if (snap && snap.isExplicit) {
        return snap;
      }
      return null;
    });

    board.onRender(function () {
      syncBoardChrome();
      if (selectController) {
        selectController.refresh();
      }
    });
  }

  function getActiveDepartureFlight() {
    if (activeCompanionFlight) {
      return activeCompanionFlight;
    }
    if (selectController) {
      var snap = selectController.getSelected();
      if (snap) {
        return snap;
      }
    }
    return board.getDefaultFlight();
  }

  // ---------------------------------------------------------------------------
  // 3. Gate PA System (#11 + #12 + #35) synced 1:1 with top-right #sound button
  // ---------------------------------------------------------------------------
  var paRoot = doc.getElementById('pa-root');
  var soundBtn = doc.getElementById('sound');
  var soundWavesEl = doc.getElementById('waves');
  var paController = null;

  function syncHeaderSoundButton(enabled) {
    var on = Boolean(enabled);
    if (soundBtn) {
      soundBtn.setAttribute('aria-pressed', String(on));
      soundBtn.setAttribute(
        'aria-label',
        on ? 'Mute PA announcements' : 'Enable PA announcements'
      );
      soundBtn.setAttribute(
        'title',
        on ? 'Mute PA announcements' : 'Enable PA announcements'
      );
    }
    if (soundWavesEl) {
      soundWavesEl.setAttribute(
        'd',
        on
          ? 'M16 9Q19 12 16 15M19 6Q25 12 19 18'
          : 'M16 10L21 15M16 15L21 10'
      );
    }
  }

  if (paApi && typeof paApi.mount === 'function' && paRoot) {
    paController = paApi.mount(paRoot, {
      catalog: announcementsApi || undefined,
      autoStart: true,
      gatePrompt: true,
      gateReturnFocusEl: soundBtn,
      openingAnnouncementId: 'pa-01-welcome',
      getSelectedFlightId: function () {
        var f = getActiveDepartureFlight();
        return f ? f.id : null;
      },
      onEnabledChange: function (enabled) {
        syncHeaderSoundButton(enabled);
      },
      isMuteTarget: function (target) {
        return Boolean(
          soundBtn &&
            target &&
            (target === soundBtn || (soundBtn.contains && soundBtn.contains(target)))
        );
      },
      onAnnouncementPlayed: function (item) {
        if (item && item.achievementId) {
          emitRewardEvent('pa_announcement', {
            announcementId: item.id,
            achievementId: item.achievementId
          });
        }
      }
    });
    syncHeaderSoundButton(paController.getState().enabled);
  }

  if (soundBtn) {
    soundBtn.addEventListener('click', function () {
      if (paController) {
        paController.toggle();
      }
    });
  }

  // ---------------------------------------------------------------------------
  // 4. URL Fragment Deep-Link & Copy Flight Link (#8 + #18 companion fallback)
  // ---------------------------------------------------------------------------
  function isArrivalCandidate(candidate) {
    if (!candidate) {
      return false;
    }
    if (typeof candidate === 'string') {
      return Boolean(arrivalsApi && typeof arrivalsApi.isArrivalId === 'function' && arrivalsApi.isArrivalId(candidate));
    }
    if (typeof candidate === 'object') {
      if (candidate.kind === 'arrival') {
        return true;
      }
      if (arrivalsApi && typeof arrivalsApi.isArrivalEntry === 'function' && arrivalsApi.isArrivalEntry(candidate)) {
        return true;
      }
    }
    return false;
  }

  function buildDepartureOnlyMap() {
    var map = Object.create(null);
    var deps =
      typeof SCHEDULE !== 'undefined' && SCHEDULE && Array.isArray(SCHEDULE.departures)
        ? SCHEDULE.departures
        : board.getAllDepartures();
    for (var i = 0; i < deps.length; i += 1) {
      var entry = deps[i];
      if (entry && typeof entry.id === 'string' && !isArrivalCandidate(entry)) {
        map[entry.id] = entry;
      }
    }
    return Object.freeze(map);
  }

  var shareRoot = doc.getElementById('share-root');
  var shareController = null;
  if (shareApi && typeof shareApi.mount === 'function' && shareRoot) {
    var departureOnlyById = buildDepartureOnlyMap();
    var seasonalById = seasonalApi && seasonalApi.FLIGHTS_BY_ID ? seasonalApi.FLIGHTS_BY_ID : null;
    shareController = shareApi.mount(shareRoot, {
      compact: true,
      canonicalOrigin: CANONICAL_ORIGIN,
      resolveFlight: {
        flightsById: departureOnlyById,
        seasonalById: seasonalById,
        companionById: COMPANION_ROUTES
      },
      getCurrentFlightId: function () {
        var f = getActiveDepartureFlight();
        return f ? f.id : null;
      },
      onFlightResolved: function (flight, result) {
        if (
          !flight ||
          isArrivalCandidate(flight) ||
          (result && isArrivalCandidate(result.flightId))
        ) {
          activeCompanionFlight = null;
          return;
        }
        if (result && result.source === 'companionById' && flight.boardFallbackId) {
          var fbRes = board.goToFlightById(flight.boardFallbackId);
          if (fbRes.found && selectController) {
            selectController.selectByIndex(fbRes.rowIndex, { silent: true });
          }
          activeCompanionFlight = flight;
          return;
        }
        activeCompanionFlight = null;
        var navRes = board.goToFlightById(flight.id);
        if (navRes.found && selectController) {
          selectController.selectById(flight.id, { silent: true });
        } else {
          // Off-season seasonal departure resolved cleanly without breaking board.
          activeCompanionFlight = flight;
        }
      }
    });
  }

  // ---------------------------------------------------------------------------
  // 5. Instant Pass Inline QR (#16) + Pass Studio (#13/#14/#15/#16/#17)
  // ---------------------------------------------------------------------------
  var passQrInlineEl = doc.getElementById('pass-qr-inline');
  var openPassStudioBtn = doc.getElementById('open-pass-studio');
  var openCheckinFromPassBtn = doc.getElementById('open-checkin-from-pass');

  var studioOverlay = doc.getElementById('pass-studio');
  var studioCloseBtn = doc.getElementById('pass-studio-close');
  var studioTabPassBtn = doc.getElementById('studio-tab-pass');
  var studioTabCheckinBtn = doc.getElementById('studio-tab-checkin');
  var studioPanelPass = doc.getElementById('studio-panel-pass');
  var studioPanelCheckin = doc.getElementById('studio-panel-checkin');
  var studioPassSlot = doc.getElementById('studio-pass-slot');
  var studioExportSlot = doc.getElementById('studio-export-slot');
  var studioCheckinSlot = doc.getElementById('studio-checkin-slot');
  var studioBaggageSlot = doc.getElementById('studio-baggage-slot');
  var studioSeatsSlot = doc.getElementById('studio-seats-slot');
  var studioIssuePassBtn = doc.getElementById('studio-issue-pass');
  var studioResetCheckinBtn = doc.getElementById('studio-reset-checkin');

  var checkinState = {
    passengerName: '',
    reasonId: 'other',
    reasonLabel: 'Unsolicited departure announcement',
    baggage: null,
    seat: null
  };
  var passController = null;
  var exportController = null;
  var fallbackFormMounted = false;
  var checkinLoadPromise = null;
  var checkinCtrl = null;
  var baggageCtrl = null;
  var seatsCtrl = null;
  var fallbackAliasInput = null;
  var fallbackReasonSelect = null;
  var studioReturnFocus = null;

  function renderQuickPassQr(flight) {
    if (!passQrInlineEl || !qrApi || typeof qrApi.renderSvg !== 'function') {
      return;
    }
    var passMod = root.IDGAFPass || null;
    var shareUrl =
      passMod && typeof passMod.buildShareUrl === 'function'
        ? passMod.buildShareUrl(CANONICAL_ORIGIN, flight.id)
        : CANONICAL_ORIGIN + '/#' + (flight.id || 'stfu-69-fuck-off');
    passQrInlineEl.replaceChildren();
    var svg = qrApi.renderSvg(shareUrl, {
      document: doc,
      quietZone: 4,
      label: 'Scannable QR code for ' + (flight.flight || 'STFU 69') + ' at ' + shareUrl
    });
    var meta = doc.createElement('div');
    meta.className = 'app-pass-qr-meta';
    var lbl = doc.createElement('span');
    lbl.className = 'app-pass-qr-label';
    lbl.textContent = 'SCAN FOR THIS FLIGHT';
    var urlSpan = doc.createElement('span');
    urlSpan.textContent = shareUrl.replace(/^https?:\/\//i, '');
    meta.append(lbl, urlSpan);
    passQrInlineEl.append(svg, meta);
  }

  board.onPassOpen(function (flight) {
    renderQuickPassQr(flight);
    var quickActionId = 'quick-pass:' + (flight && flight.id ? flight.id : 'default');
    emitRewardEvent('pass', {
      reasonId: checkinState.reasonId || 'other',
      actionId: quickActionId
    });
    emitRewardEvent('departure', {
      reasonId: checkinState.reasonId || 'other',
      actionId: quickActionId
    });
  });

  function buildStudioPassData() {
    var f = getActiveDepartureFlight() || {};
    var data = {
      flightId: f.id || 'stfu-69-fuck-off',
      airline: f.airline || 'IDGAF AIRLINES',
      flight: f.flight || 'STFU 69',
      destination: f.dest || f.fullDest || 'FUCK OFF',
      gate: f.gate || 'F69',
      time: f.time || 'NOW',
      status: f.status || 'FINAL CALL',
      passengerName: checkinState.passengerName || '',
      reason: checkinState.reasonLabel || 'Unsolicited departure announcement',
      baseUrl: CANONICAL_ORIGIN,
      tuxSrc: 'tux.png'
    };
    if (checkinState.baggage) {
      data.baggage = checkinState.baggage;
    }
    if (checkinState.seat) {
      data.seat = checkinState.seat;
    }
    return data;
  }

  function ensurePassExportLoaded() {
    return Promise.all([
      loadLocalStyle('pass.css'),
      loadLocalStyle('export.css'),
      loadLocalScript('pass.js', function () {
        return Boolean(root.IDGAFPass);
      }),
      loadLocalScript('export.js', function () {
        return Boolean(root.IDGAFExport);
      })
    ]);
  }

  function renderStudioPassAndExport() {
    return ensurePassExportLoaded().then(function () {
      var data = buildStudioPassData();
      var passMod = root.IDGAFPass || null;
      var exportMod = root.IDGAFExport || null;
      if (passMod && typeof passMod.render === 'function' && studioPassSlot) {
        if (passController) {
          passController.update(data);
        } else {
          passController = passMod.render(studioPassSlot, data);
        }
      }
      if (exportMod && typeof exportMod.mount === 'function' && studioExportSlot) {
        if (exportController) {
          exportController.refresh();
        } else {
          exportController = exportMod.mount(studioExportSlot, {
            getPassData: buildStudioPassData,
            baseUrl: CANONICAL_ORIGIN,
            tuxSrc: 'tux.png'
          });
        }
      }
    });
  }

  function mountFallbackCheckinForm() {
    if (!studioCheckinSlot) {
      return;
    }
    studioCheckinSlot.replaceChildren();
    var box = doc.createElement('div');
    box.className = 'app-studio-fallback-form';

    var aliasWrap = doc.createElement('div');
    aliasWrap.className = 'app-studio-field';
    var aliasLabel = doc.createElement('label');
    aliasLabel.setAttribute('for', 'studio-alias-input');
    aliasLabel.textContent = 'Passenger Alias (Local Only, Optional)';
    var aliasInput = doc.createElement('input');
    aliasInput.id = 'studio-alias-input';
    aliasInput.type = 'text';
    aliasInput.maxLength = 64;
    aliasInput.placeholder = 'Anonymous Passenger';
    aliasInput.value = checkinState.passengerName;
    aliasInput.addEventListener('input', function () {
      checkinState.passengerName = aliasInput.value.trim();
    });
    aliasWrap.append(aliasLabel, aliasInput);

    var reasonWrap = doc.createElement('div');
    reasonWrap.className = 'app-studio-field';
    var reasonLabel = doc.createElement('label');
    reasonLabel.setAttribute('for', 'studio-reason-select');
    reasonLabel.textContent = 'Reason for Departure (Economy Minus - $0.00)';
    var reasonSelect = doc.createElement('select');
    reasonSelect.id = 'studio-reason-select';
    FALLBACK_REASONS.forEach(function (item) {
      var opt = doc.createElement('option');
      opt.value = item.id;
      opt.textContent = item.label;
      if (item.id === checkinState.reasonId) {
        opt.selected = true;
      }
      reasonSelect.appendChild(opt);
    });
    reasonSelect.addEventListener('change', function () {
      var selectedId = reasonSelect.value;
      checkinState.reasonId = selectedId;
      for (var i = 0; i < FALLBACK_REASONS.length; i += 1) {
        if (FALLBACK_REASONS[i].id === selectedId) {
          checkinState.reasonLabel = FALLBACK_REASONS[i].label;
          break;
        }
      }
    });
    reasonWrap.append(reasonLabel, reasonSelect);

    var privacyNote = doc.createElement('p');
    privacyNote.className = 'app-studio-privacy-note';
    privacyNote.textContent =
      'Local-only check-in: your alias stays strictly in memory and never enters any URL, QR code, or storage.';

    box.append(aliasWrap, reasonWrap, privacyNote);
    studioCheckinSlot.appendChild(box);
    fallbackAliasInput = aliasInput;
    fallbackReasonSelect = reasonSelect;
  }

  function ensureCheckinModulesLoaded() {
    if (!fallbackFormMounted) {
      mountFallbackCheckinForm();
      fallbackFormMounted = true;
    }
    if (baggageCtrl && seatsCtrl) {
      return Promise.resolve();
    }
    if (checkinLoadPromise) {
      return checkinLoadPromise;
    }
    checkinLoadPromise = Promise.all([
      loadLocalStyle('baggage.css'),
      loadLocalStyle('seats.css'),
      loadLocalScript('baggage.js', function () {
        return Boolean(root.IDGAFBaggage);
      }),
      loadLocalScript('seats.js', function () {
        return Boolean(root.IDGAFSeats);
      })
    ]).then(function () {
      checkinLoadPromise = null;
      if (!baggageCtrl && root.IDGAFBaggage && typeof root.IDGAFBaggage.mount === 'function' && studioBaggageSlot) {
        baggageCtrl = root.IDGAFBaggage.mount(studioBaggageSlot, {
          onChange: function (bagState) {
            checkinState.baggage = bagState;
            if (bagState && typeof bagState.totalKg === 'number' && bagState.totalKg > 0) {
              emitRewardEvent('baggage', { weightKg: bagState.totalKg });
            }
          }
        });
      }
      if (!seatsCtrl && root.IDGAFSeats && typeof root.IDGAFSeats.mount === 'function' && studioSeatsSlot) {
        var handleSeatUpdate = function (stateSnap, passSummary) {
          if (passSummary && typeof passSummary === 'object') {
            checkinState.seat = passSummary;
          }
          if (
            stateSnap &&
            (stateSnap.acknowledged69B || stateSnap.requestedSeat === '69B')
          ) {
            emitRewardEvent('seat', { seat: '69B' });
          } else if (passSummary && passSummary.seat) {
            emitRewardEvent('seat', { seat: passSummary.seat });
          }
        };
        seatsCtrl = root.IDGAFSeats.mount(studioSeatsSlot, {
          onChange: handleSeatUpdate,
          onAssign: function (passSummary, stateSnap) {
            handleSeatUpdate(stateSnap, passSummary);
          }
        });
      }
    });
    return checkinLoadPromise;
  }

  function resetCheckinState() {
    checkinState.passengerName = '';
    checkinState.reasonId = 'other';
    checkinState.reasonLabel = 'Unsolicited departure announcement';
    checkinState.baggage = null;
    checkinState.seat = null;
    if (fallbackAliasInput) fallbackAliasInput.value = '';
    if (fallbackReasonSelect) fallbackReasonSelect.value = 'other';
    if (checkinCtrl && typeof checkinCtrl.reset === 'function') checkinCtrl.reset();
    if (baggageCtrl && typeof baggageCtrl.reset === 'function') baggageCtrl.reset();
    if (seatsCtrl && typeof seatsCtrl.reset === 'function') seatsCtrl.reset();
    renderStudioPassAndExport();
  }

  function setStudioTab(tabName) {
    var showCheckin = tabName === 'checkin';
    if (studioTabPassBtn) {
      studioTabPassBtn.classList.toggle('is-active', !showCheckin);
      studioTabPassBtn.setAttribute('aria-selected', String(!showCheckin));
    }
    if (studioTabCheckinBtn) {
      studioTabCheckinBtn.classList.toggle('is-active', showCheckin);
      studioTabCheckinBtn.setAttribute('aria-selected', String(showCheckin));
    }
    if (studioPanelPass) studioPanelPass.hidden = showCheckin;
    if (studioPanelCheckin) studioPanelCheckin.hidden = !showCheckin;
    if (showCheckin) {
      ensureCheckinModulesLoaded();
    } else {
      renderStudioPassAndExport();
    }
  }

  var mainEl = doc.querySelector('main');
  var FOCUSABLE_SELECTOR =
    'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  function getStudioFocusables() {
    if (!studioOverlay) {
      return [];
    }
    var candidates = studioOverlay.querySelectorAll(FOCUSABLE_SELECTOR);
    var visible = [];
    for (var i = 0; i < candidates.length; i += 1) {
      var el = candidates[i];
      if (!el.closest('[hidden]') && el.offsetParent !== null) {
        visible.push(el);
      }
    }
    return visible;
  }

  function setBackgroundInert(isInert) {
    if (mainEl && (!studioOverlay || !mainEl.contains(studioOverlay))) {
      mainEl.inert = isInert;
      if (isInert) {
        mainEl.setAttribute('aria-hidden', 'true');
      } else {
        mainEl.removeAttribute('aria-hidden');
      }
    }
    var eggsDock = doc.querySelector('.eggs-dock');
    if (eggsDock) {
      eggsDock.inert = isInert;
    }
  }

  function openPassStudio(initialTab, triggerEl) {
    if (!studioOverlay) {
      return;
    }
    board.closePass();
    studioReturnFocus = triggerEl || leaveBtn;
    studioOverlay.hidden = false;
    setBackgroundInert(true);
    setStudioTab(initialTab === 'checkin' ? 'checkin' : 'pass');
    focusWithoutScroll(studioCloseBtn);
  }

  function closePassStudio() {
    if (!studioOverlay || studioOverlay.hidden) {
      return;
    }
    studioOverlay.hidden = true;
    setBackgroundInert(false);
    if (studioReturnFocus && studioReturnFocus.isConnected) {
      focusWithoutScroll(studioReturnFocus);
    }
    studioReturnFocus = null;
  }

  if (studioOverlay) {
    doc.addEventListener('keydown', function (event) {
      if (event.key !== 'Tab' || studioOverlay.hidden) {
        return;
      }
      var focusables = getStudioFocusables();
      if (focusables.length === 0) {
        event.preventDefault();
        return;
      }
      var first = focusables[0];
      var last = focusables[focusables.length - 1];
      var active = doc.activeElement;
      if (event.shiftKey) {
        if (active === first || !studioOverlay.contains(active)) {
          event.preventDefault();
          last.focus();
        }
      } else if (active === last || !studioOverlay.contains(active)) {
        event.preventDefault();
        first.focus();
      }
    });
  }

  var checkinHostEl = null;
  function getCheckinHost() {
    if (!checkinHostEl) {
      checkinHostEl = doc.createElement('div');
      checkinHostEl.id = 'checkin-modal-host';
      doc.body.appendChild(checkinHostEl);
    }
    return checkinHostEl;
  }

  function openCheckinFlow(triggerEl) {
    board.closePass();
    closePassStudio();
    return Promise.all([
      ensurePassExportLoaded(),
      loadLocalStyle('baggage.css'),
      loadLocalStyle('seats.css'),
      loadLocalStyle('checkin.css'),
      loadLocalScript('baggage.js', function () {
        return Boolean(root.IDGAFBaggage);
      }),
      loadLocalScript('seats.js', function () {
        return Boolean(root.IDGAFSeats);
      }),
      loadLocalScript('checkin.js', function () {
        return Boolean(root.IDGAFCheckin);
      })
    ]).then(function () {
      var checkinMod = root.IDGAFCheckin || null;
      if (checkinMod && typeof checkinMod.mount === 'function') {
        if (checkinCtrl && typeof checkinCtrl.destroy === 'function') {
          checkinCtrl.destroy();
          checkinCtrl = null;
        }
        var flight = getActiveDepartureFlight();
        checkinCtrl = checkinMod.mount(getCheckinHost(), {
          flight: flight,
          onComplete: function (snapshot) {
            if (snapshot && typeof snapshot === 'object') {
              checkinState.passengerName = snapshot.alias || '';
              checkinState.reasonId = snapshot.reasonId || 'other';
              checkinState.reasonLabel = snapshot.reasonLabel || checkinState.reasonLabel;
              if (snapshot.baggage) checkinState.baggage = snapshot.baggage;
              if (snapshot.seat) checkinState.seat = snapshot.seat;
            }
            // checkin.js emits directly when IDGAFRewards is already loaded; queue only when unloaded.
            if (!root.IDGAFRewards) {
              emitRewardEvent('departure', { reasonId: checkinState.reasonId });
              emitRewardEvent('pass', { reasonId: checkinState.reasonId });
              if (
                checkinState.baggage &&
                typeof checkinState.baggage.totalKg === 'number' &&
                checkinState.baggage.totalKg > 0
              ) {
                emitRewardEvent('baggage', { weightKg: checkinState.baggage.totalKg });
              }
              if (snapshot && snapshot.attempted69B) {
                emitRewardEvent('seat', { seat: '69B' });
              } else if (checkinState.seat && checkinState.seat.seat) {
                emitRewardEvent('seat', { seat: checkinState.seat.seat });
              }
            }
          },
          onCancel: function () {
            if (checkinCtrl && typeof checkinCtrl.destroy === 'function') {
              checkinCtrl.destroy();
              checkinCtrl = null;
            }
            if (triggerEl && triggerEl.isConnected) {
              focusWithoutScroll(triggerEl);
            }
          },
          onReset: function () {
            checkinState.passengerName = '';
            checkinState.reasonId = 'other';
            checkinState.reasonLabel = 'Unsolicited departure announcement';
            checkinState.baggage = null;
            checkinState.seat = null;
          }
        });
        if (checkinCtrl && typeof checkinCtrl.open === 'function') {
          checkinCtrl.open(flight);
        }
        return;
      }
      openPassStudio('checkin', triggerEl || customizeBtn);
    });
  }

  if (customizeBtn) {
    customizeBtn.addEventListener('click', function () {
      openCheckinFlow(customizeBtn);
    });
  }
  if (openPassStudioBtn) {
    openPassStudioBtn.addEventListener('click', function () {
      openPassStudio('pass', leaveBtn);
    });
  }
  if (openCheckinFromPassBtn) {
    openCheckinFromPassBtn.addEventListener('click', function () {
      openCheckinFlow(leaveBtn);
    });
  }
  if (studioCloseBtn) {
    studioCloseBtn.addEventListener('click', closePassStudio);
  }
  if (studioOverlay) {
    studioOverlay.addEventListener('click', function (event) {
      if (event.target === studioOverlay) {
        closePassStudio();
      }
    });
  }
  if (studioTabPassBtn) {
    studioTabPassBtn.addEventListener('click', function () {
      setStudioTab('pass');
    });
  }
  if (studioTabCheckinBtn) {
    studioTabCheckinBtn.addEventListener('click', function () {
      setStudioTab('checkin');
    });
  }
  if (studioIssuePassBtn) {
    studioIssuePassBtn.addEventListener('click', function () {
      emitRewardEvent('departure', { reasonId: checkinState.reasonId });
      emitRewardEvent('pass', { reasonId: checkinState.reasonId });
      setStudioTab('pass');
    });
  }
  if (studioResetCheckinBtn) {
    studioResetCheckinBtn.addEventListener('click', resetCheckinState);
  }
  doc.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      if (studioOverlay && !studioOverlay.hidden) {
        event.preventDefault();
        closePassStudio();
      } else if (arrivalsNoticeEl && !arrivalsNoticeEl.hidden) {
        event.preventDefault();
        hideArrivalsNotice(true);
      }
    }
  });

  // ---------------------------------------------------------------------------
  // 6. Overhead Wayfinding Signage (#20) - STRICTLY LAZY-LOADING #21-#25
  // ---------------------------------------------------------------------------
  var navRoot = doc.getElementById('nav-root');
  var navStage = doc.getElementById('nav-stage');
  var navController = null;

  function syncNavBoardButtons() {
    if (!navRoot || !navController) {
      return;
    }
    var state = navController.getState();
    if (state.activeSection !== 'departures') {
      return;
    }
    var mode = board.getMode();
    var depBtn = navRoot.querySelector('[data-nav-section="departures"]');
    var arrBtn = navRoot.querySelector('[data-nav-section="arrivals"]');
    if (depBtn) {
      var depOn = mode === 'departures';
      depBtn.classList.toggle('nav-btn-active', depOn);
      if (depOn) depBtn.setAttribute('aria-current', 'page');
      else depBtn.removeAttribute('aria-current');
    }
    if (arrBtn) {
      var arrOn = mode === 'arrivals';
      arrBtn.classList.toggle('nav-btn-active', arrOn);
      if (arrOn) arrBtn.setAttribute('aria-current', 'page');
      else arrBtn.removeAttribute('aria-current');
    }
  }

  if (navApi && typeof navApi.mount === 'function' && navRoot) {
    var rawInitHash = root.location && typeof root.location.hash === 'string' ? root.location.hash : '';
    var normalizedInitSec =
      typeof navApi.normalizeSectionId === 'function'
        ? navApi.normalizeSectionId(rawInitHash)
        : null;
    var startOnArrivals = normalizedInitSec === 'arrivals';
    var startOnCheckin = normalizedInitSec === 'checkin';

    navController = navApi.mount(navRoot, {
      availableSections: [
        'departures',
        'arrivals',
        'checkin',
        'tsa',
        'lostfound',
        'complaints',
        'sponsors',
        'rewards',
        'about'
      ],
      customSections: ['arrivals', 'checkin'],
      boardEl: boardShell || boardSection,
      mountHostEl: navStage || undefined,
      initialSection: startOnArrivals || startOnCheckin ? 'departures' : undefined,
      syncHash: true,
      getContext: function (sectionId) {
        if (sectionId === 'rewards') {
          flushPendingRewards();
        }
        return {
          flight: getActiveDepartureFlight()
        };
      },
      onSectionChange: function (detail) {
        if (detail.id === 'departures') {
          syncNavBoardButtons();
        } else if (detail.id === 'rewards' && detail.status === 'ready') {
          flushPendingRewards();
        }
      }
    });

    // Coordinate Departures / Arrivals / Check-In overhead signs cleanly without double-mount.
    navRoot.addEventListener(
      'click',
      function (event) {
        var btn = event.target && event.target.closest ? event.target.closest('[data-nav-section]') : null;
        if (!btn) {
          return;
        }
        var targetSec = btn.getAttribute('data-nav-section');
        if (targetSec === 'arrivals') {
          event.preventDefault();
          event.stopImmediatePropagation();
          navController.returnToBoard().then(function () {
            switchBoardMode('arrivals');
          });
        } else if (targetSec === 'checkin') {
          event.preventDefault();
          event.stopImmediatePropagation();
          if (navController.getState().activeSection !== 'departures') {
            navController.returnToBoard({ updateHash: false, focusNav: false });
          }
          openCheckinFlow(btn);
        } else if (targetSec === 'departures') {
          switchBoardMode('departures');
        }
      },
      true
    );

    if (root && typeof root.addEventListener === 'function') {
      root.addEventListener('hashchange', function () {
        var sec =
          typeof navApi.normalizeSectionId === 'function'
            ? navApi.normalizeSectionId(root.location.hash)
            : null;
        if (sec === 'arrivals') {
          navController.returnToBoard({ updateHash: false, focusNav: false }).then(function () {
            switchBoardMode('arrivals');
          });
        } else if (sec === 'checkin') {
          if (navController.getState().activeSection !== 'departures') {
            navController.returnToBoard({ updateHash: false, focusNav: false });
          }
          openCheckinFlow(customizeBtn || leaveBtn);
        }
      });
    }

    if (startOnArrivals) {
      switchBoardMode('arrivals');
    } else if (startOnCheckin) {
      openCheckinFlow(customizeBtn || leaveBtn);
    }
    syncNavBoardButtons();
  }

  root.IDGAFTerminal = Object.freeze({
    pa: paController,
    nav: navController
  });

  // ---------------------------------------------------------------------------
  // 7. Easter Eggs (#26) + Renegade Tux Mascot Tap Hook (#25)
  // ---------------------------------------------------------------------------
  if (eggsApi && typeof eggsApi.mount === 'function') {
    eggsApi.mount({
      clockSelector: '.clock',
      tuxSrc: 'tux.png',
      maintenanceHref: 'maintenance.html'
    });
  }

  var tuxImg = doc.getElementById('tux-mascot');
  if (tuxImg) {
    tuxImg.addEventListener('click', function () {
      emitRewardEvent('tux_tap', {});
    });
  }

  syncBoardChrome();
})(typeof window !== 'undefined' ? window : globalThis);
