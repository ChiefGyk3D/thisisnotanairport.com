// Standalone Terminal PA Player for ChiefGyk3D International (IDGAF Airlines).
// Independent of split-flap clatter (#sound). Default silent, audio loaded on demand.
(function (root) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var DEFAULT_MIN_SECONDS = 45;
  var DEFAULT_MAX_SECONDS = 90;
  var DEFAULT_RARE_CHANCE = 0.05;
  var DEFAULT_CHIME_PAUSE_MS = 250;
  var MAX_TIMEOUT_MS = 2147483647;
  var CHIME_NOTES_HZ = [392.0, 493.88, 587.33, 783.99];
  var IDLE_TRANSCRIPT =
    'PA is silent. Turn on Gate PA or press Play Next for terminal announcements.';
  var ARMED_TRANSCRIPT =
    'PA READY: Click or tap anywhere to start terminal audio.';

  var IGNORED_GESTURE_KEYS = Object.create(null);
  [
    'Shift',
    'Control',
    'Alt',
    'Meta',
    'CapsLock',
    'NumLock',
    'ScrollLock',
    'AltGraph',
    'Tab',
    'Escape',
    'ArrowUp',
    'ArrowDown',
    'ArrowLeft',
    'ArrowRight',
    'PageUp',
    'PageDown',
    'Home',
    'End',
    'Dead',
    'Unidentified'
  ].forEach(function (k) {
    IGNORED_GESTURE_KEYS[k] = true;
  });

  function isIgnoredGestureKey(event) {
    if (!event) {
      return true;
    }
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) {
      return true;
    }
    var key = typeof event.key === 'string' ? event.key : '';
    if (!key) {
      return false;
    }
    if (IGNORED_GESTURE_KEYS[key]) {
      return true;
    }
    if (/^F([1-9]|1[0-9]|2[0-4])$/.test(key)) {
      return true;
    }
    if (/^(AudioVolume|Media)/.test(key)) {
      return true;
    }
    return false;
  }

  function isAutoplayBlockedError(err) {
    if (!err) {
      return false;
    }
    var name = typeof err.name === 'string' ? err.name : '';
    if (name === 'NotSupportedError' || name === 'AbortError') {
      return false;
    }
    if (name === 'NotAllowedError') {
      return true;
    }
    var msg = typeof err.message === 'string' ? err.message : String(err);
    return /notallowed|not allowed|user didn't interact|user gesture|autoplay|play\(\) failed/i.test(
      msg
    );
  }

  function normalizeKey(value) {
    if (typeof value !== 'string') {
      return '';
    }
    return value.trim().toLowerCase().replace(/\s+/g, '');
  }

  function isSafeLocalSrc(src) {
    if (typeof src !== 'string') {
      return false;
    }
    var trimmed = src.trim();
    if (!trimmed) {
      return false;
    }
    if (/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(trimmed) || /^\/\//.test(trimmed)) {
      return false;
    }
    if (
      /\\/.test(trimmed) ||
      /(^|\/)\.\.(\/|\?|#|$)/.test(trimmed) ||
      /%2e|%2f|%5c/i.test(trimmed)
    ) {
      return false;
    }
    if (/[\u0000-\u001f\u007f]/.test(trimmed)) {
      return false;
    }
    if (!/^(?:\.\/)?audio\/.+/.test(trimmed)) {
      return false;
    }
    return true;
  }

  function pickWeighted(items, rng) {
    var total = 0;
    for (var i = 0; i < items.length; i += 1) {
      total += items[i].weight || 1;
    }
    var cursor = rng() * total;
    for (var j = 0; j < items.length; j += 1) {
      cursor -= items[j].weight || 1;
      if (cursor < 0) {
        return items[j];
      }
    }
    return items[items.length - 1] || null;
  }

  function createFallbackScheduler(catalog, rngFn) {
    var rng = typeof rngFn === 'function' ? rngFn : Math.random;
    var items = Array.isArray(catalog && catalog.items) ? catalog.items : [];
    var standard = items.filter(function (item) {
      return item && item.pool !== 'rare';
    });
    var rare = items.filter(function (item) {
      return item && item.pool === 'rare';
    });
    var remainingStandard = [];
    var playback = (catalog && catalog.playback) || {};
    var interval = playback.intervalSeconds || {};
    var minS =
      typeof interval.min === 'number' && interval.min > 0
        ? interval.min
        : DEFAULT_MIN_SECONDS;
    var maxS =
      typeof interval.max === 'number' && interval.max >= minS
        ? interval.max
        : DEFAULT_MAX_SECONDS;
    var rareChance =
      typeof playback.rarePoolChance === 'number'
        ? playback.rarePoolChance
        : DEFAULT_RARE_CHANCE;

    function refillStandard() {
      remainingStandard = standard.slice();
      for (var i = remainingStandard.length - 1; i > 0; i -= 1) {
        var swap = Math.floor(rng() * (i + 1));
        var tmp = remainingStandard[i];
        remainingStandard[i] = remainingStandard[swap];
        remainingStandard[swap] = tmp;
      }
    }

    function nextDelayMs() {
      return Math.round((minS + rng() * (maxS - minS)) * 1000);
    }

    function next() {
      if (rare.length > 0 && rng() < rareChance) {
        return pickWeighted(rare, rng);
      }
      if (remainingStandard.length === 0) {
        refillStandard();
      }
      return remainingStandard.pop() || null;
    }

    function reset() {
      remainingStandard = [];
    }

    return Object.freeze({
      next: next,
      nextDelayMs: nextDelayMs,
      reset: reset
    });
  }

  function getChimePauseMs(catalog) {
    if (
      catalog &&
      catalog.chime &&
      typeof catalog.chime.postPauseMs === 'number' &&
      isFinite(catalog.chime.postPauseMs)
    ) {
      return Math.max(0, Math.min(2000, Math.round(catalog.chime.postPauseMs)));
    }
    if (
      catalog &&
      catalog.playback &&
      typeof catalog.playback.chimePauseMs === 'number' &&
      isFinite(catalog.playback.chimePauseMs)
    ) {
      return Math.max(0, Math.min(2000, Math.round(catalog.playback.chimePauseMs)));
    }
    return DEFAULT_CHIME_PAUSE_MS;
  }

  function computeTranscriptDurationMs(transcript, overrideMs) {
    if (
      typeof overrideMs === 'number' &&
      isFinite(overrideMs) &&
      overrideMs >= 0
    ) {
      return Math.min(Math.round(overrideMs), MAX_TIMEOUT_MS);
    }
    if (typeof transcript !== 'string' || !transcript.trim()) {
      return 3000;
    }
    var words = transcript.trim().split(/\s+/).length;
    return Math.min(12000, Math.max(3500, Math.round(words * 240)));
  }

  function findById(catalog, id) {
    if (!catalog || !id) {
      return null;
    }
    if (typeof catalog.byId === 'function') {
      return catalog.byId(id);
    }
    var items = Array.isArray(catalog.items) ? catalog.items : [];
    for (var i = 0; i < items.length; i += 1) {
      if (items[i] && items[i].id === id) {
        return items[i];
      }
    }
    return null;
  }

  function findAllForFlight(catalog, key) {
    var needle = normalizeKey(key);
    if (!catalog || !needle) {
      return [];
    }
    if (typeof catalog.allForFlight === 'function') {
      var direct = catalog.allForFlight(key);
      if (Array.isArray(direct) && direct.length > 0) {
        return direct;
      }
    }
    var items = Array.isArray(catalog.items) ? catalog.items : [];
    return items.filter(function (item) {
      if (!item) {
        return false;
      }
      return (
        normalizeKey(item.scheduleId) === needle ||
        normalizeKey(item.flightId) === needle ||
        normalizeKey(item.flightCode) === needle
      );
    });
  }

  function createSvgIcon(paths) {
    var svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'pa-icon');
    for (var i = 0; i < paths.length; i += 1) {
      var path = document.createElementNS(SVG_NS, 'path');
      path.setAttribute('d', paths[i]);
      svg.appendChild(path);
    }
    return svg;
  }

  function createEl(tag, className, text) {
    var el = document.createElement(tag);
    if (className) {
      el.className = className;
    }
    if (typeof text === 'string') {
      el.textContent = text;
    }
    return el;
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
        // Ignore focus handoff errors.
      }
    }
  }

  function getOrderedPlayableSources(sources) {
    if (!Array.isArray(sources) || sources.length === 0) {
      return [];
    }
    var probe = document.createElement('audio');
    var probably = [];
    var maybe = [];
    var other = [];
    for (var i = 0; i < sources.length; i += 1) {
      var entry = sources[i];
      if (!entry || !isSafeLocalSrc(entry.src)) {
        continue;
      }
      var support =
        typeof probe.canPlayType === 'function' && entry.type
          ? probe.canPlayType(entry.type)
          : '';
      if (support === 'probably') {
        probably.push(entry);
      } else if (support === 'maybe') {
        maybe.push(entry);
      } else {
        other.push(entry);
      }
    }
    return probably.concat(maybe, other);
  }

  var mountedInstances = typeof WeakMap === 'function' ? new WeakMap() : null;

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFPA.mount requires a DOM Element container');
    }

    if (mountedInstances && mountedInstances.has(containerEl)) {
      try {
        mountedInstances.get(containerEl).destroy();
      } catch (_err) {
        // Ignore teardown error from previous mount.
      }
    }

    var opts = options || {};
    var catalog = opts.catalog || root.IDGAFAnnouncements || { items: [] };
    var autoStart = Boolean(opts.autoStart);
    var gatePrompt = Boolean(opts.gatePrompt);
    var gateReturnFocusEl =
      opts.gateReturnFocusEl &&
      opts.gateReturnFocusEl.nodeType === 1 &&
      typeof opts.gateReturnFocusEl.focus === 'function'
        ? opts.gateReturnFocusEl
        : null;
    var openingAnnouncementId =
      typeof opts.openingAnnouncementId === 'string' &&
      opts.openingAnnouncementId.trim()
        ? opts.openingAnnouncementId.trim()
        : null;
    var onSpeechStateChange =
      typeof opts.onSpeechStateChange === 'function' ? opts.onSpeechStateChange : null;
    var onEnabledChange =
      typeof opts.onEnabledChange === 'function' ? opts.onEnabledChange : null;
    var isMuteTarget =
      typeof opts.isMuteTarget === 'function' ? opts.isMuteTarget : null;
    var onAnnouncementPlayed =
      typeof opts.onAnnouncementPlayed === 'function' ? opts.onAnnouncementPlayed : null;
    var getSelectedFlightId =
      typeof opts.getSelectedFlightId === 'function' ? opts.getSelectedFlightId : null;
    var rngFn = typeof opts.rng === 'function' ? opts.rng : undefined;
    var transcriptDurationOverride =
      typeof opts.transcriptDurationMs === 'number' ? opts.transcriptDurationMs : null;

    var scheduler =
      typeof catalog.createScheduler === 'function'
        ? catalog.createScheduler(rngFn)
        : createFallbackScheduler(catalog, rngFn);

    var state = {
      enabled: false,
      armedForGesture: false,
      speaking: false,
      phase: 'idle',
      audioMode: 'idle',
      currentItem: null,
      lastPlayedId: null,
      lastMatchType: 'none',
      playCount: 0,
      audioRequestsAttempted: 0,
      timerActive: false,
      nextDelayMs: null,
      destroyed: false
    };

    var openingPendingId = openingAnnouncementId;
    var skipStandardOnceId = null;
    var gestureListenersAttached = false;
    var pendingTouchStart = null;
    var autoStartAttemptedWhileVisible = false;
    var restoreGateFocusOnRearm = false;
    var deferredItem = null;
    var playbackToken = 0;
    var sharedAudio = null;
    var activeAudio = null;
    var activeAudioCleanup = null;
    var audioContext = null;
    var activeWebNodes = [];
    var chimePauseTimer = null;
    var chimeFallbackTimer = null;
    var webAudioResumeTimer = null;
    var transcriptTimer = null;
    var scheduleTimer = null;
    var watchdogTimer = null;

    // Build safe DOM using createElement and textContent only (strict CSP compatible).
    containerEl.replaceChildren();
    var rootEl = createEl('div', 'pa-console');
    rootEl.setAttribute('role', 'region');
    rootEl.setAttribute('aria-label', 'Terminal PA system');

    var headerEl = createEl('div', 'pa-header');
    var brandEl = createEl('div', 'pa-brand');
    var micIcon = createSvgIcon([
      'M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z',
      'M19 10v2a7 7 0 0 1-14 0v-2',
      'M12 19v3',
      'M8 22h8'
    ]);
    var headingEl = createEl('span', 'pa-heading', 'GATE PA');
    var statusDotEl = createEl('span', 'pa-dot');
    statusDotEl.setAttribute('aria-hidden', 'true');
    var statusEl = createEl('span', 'pa-status', 'Silent');
    statusEl.setAttribute('data-pa-status', '');
    brandEl.append(micIcon, headingEl, statusDotEl, statusEl);

    var actionsEl = createEl('div', 'pa-actions');

    var toggleBtn = createEl('button', 'pa-btn pa-btn-toggle', 'PA: Off');
    toggleBtn.type = 'button';
    toggleBtn.setAttribute('aria-pressed', 'false');
    toggleBtn.setAttribute('aria-label', 'Enable terminal PA announcements');
    toggleBtn.setAttribute('data-pa-action', 'toggle');

    var playNextBtn = createEl('button', 'pa-btn pa-btn-play', 'Play Next');
    playNextBtn.type = 'button';
    playNextBtn.setAttribute('aria-label', 'Play next PA announcement');
    playNextBtn.setAttribute('data-pa-action', 'play-next');

    var playFlightBtn = null;
    if (getSelectedFlightId) {
      playFlightBtn = createEl('button', 'pa-btn pa-btn-flight', 'Flight Call');
      playFlightBtn.type = 'button';
      playFlightBtn.setAttribute('aria-label', 'Play announcement for selected flight');
      playFlightBtn.setAttribute('data-pa-action', 'play-flight');
    }

    var stopBtn = createEl('button', 'pa-btn pa-btn-stop', 'Stop');
    stopBtn.type = 'button';
    stopBtn.setAttribute('aria-label', 'Stop PA announcement');
    stopBtn.setAttribute('data-pa-action', 'stop');
    stopBtn.disabled = true;

    actionsEl.append(toggleBtn, playNextBtn);
    if (playFlightBtn) {
      actionsEl.append(playFlightBtn);
    }
    actionsEl.append(stopBtn);
    headerEl.append(brandEl, actionsEl);

    var transcriptWrapEl = createEl('div', 'pa-transcript-wrap');
    var metaEl = createEl('div', 'pa-meta');
    var titleEl = createEl('span', 'pa-title', 'TERMINAL STANDING BY');
    titleEl.setAttribute('data-pa-title', '');
    var flightBadgeEl = createEl('span', 'pa-badge pa-badge-flight pa-hidden', '');
    flightBadgeEl.setAttribute('data-pa-flight', '');
    var rareBadgeEl = createEl('span', 'pa-badge pa-badge-rare pa-hidden', 'RARE');
    rareBadgeEl.setAttribute('data-pa-rare', '');
    var modeNoteEl = createEl('span', 'pa-mode-note', 'Audio loads on demand');
    modeNoteEl.setAttribute('data-pa-mode', '');
    metaEl.append(titleEl, flightBadgeEl, rareBadgeEl, modeNoteEl);

    var transcriptEl = createEl('p', 'pa-transcript', IDLE_TRANSCRIPT);
    transcriptEl.setAttribute('aria-live', 'polite');
    transcriptEl.setAttribute('aria-atomic', 'true');
    transcriptEl.setAttribute('data-pa-transcript', '');

    transcriptWrapEl.append(metaEl, transcriptEl);
    rootEl.append(headerEl, transcriptWrapEl);
    containerEl.append(rootEl);

    var gateOverlayEl = null;
    var gateCardEl = null;
    var gateEnterBtn = null;
    var gateMuteBtn = null;
    if (gatePrompt && document.body) {
      gateOverlayEl = createEl('div', 'pa-gate-overlay');
      gateOverlayEl.setAttribute('role', 'region');
      gateOverlayEl.setAttribute('aria-label', 'Terminal audio checkpoint');
      gateOverlayEl.setAttribute('data-pa-gate-overlay', '');
      gateOverlayEl.hidden = true;

      var gateBackdropEl = createEl('div', 'pa-gate-backdrop');
      gateBackdropEl.setAttribute('aria-hidden', 'true');

      gateCardEl = createEl('div', 'pa-gate-card');
      var gateKickerEl = createEl(
        'p',
        'pa-gate-kicker',
        '/// CHIEFGYK3D INTERNATIONAL / GATE F69'
      );
      var gateHeadingEl = createEl(
        'h2',
        'pa-gate-heading',
        'TERMINAL PA READY'
      );
      var gateCopyEl = createEl(
        'p',
        'pa-gate-copy',
        'Your browser muted the gate announcements. Click anywhere or enter the terminal below to turn on Gate PA.'
      );
      var gateActionsEl = createEl('div', 'pa-gate-actions');

      gateEnterBtn = createEl(
        'button',
        'pa-gate-btn pa-gate-btn-enter',
        'Enter Terminal (Sound On)'
      );
      gateEnterBtn.type = 'button';
      gateEnterBtn.setAttribute('data-pa-gate-action', 'enter');

      gateMuteBtn = createEl(
        'button',
        'pa-gate-btn pa-gate-btn-mute',
        'Enter Silently (Mute PA)'
      );
      gateMuteBtn.type = 'button';
      gateMuteBtn.setAttribute('data-pa-gate-action', 'mute');

      gateActionsEl.append(gateEnterBtn, gateMuteBtn);
      gateCardEl.append(gateKickerEl, gateHeadingEl, gateCopyEl, gateActionsEl);
      gateOverlayEl.append(gateBackdropEl, gateCardEl);
      document.body.append(gateOverlayEl);
    }

    function notifyEnabled() {
      if (onEnabledChange) {
        try {
          onEnabledChange(state.enabled, getState());
        } catch (_err) {
          // Consumer callback errors must not break PA invariants.
        }
      }
    }

    function isInsideNode(parent, target) {
      return Boolean(parent && target && (parent === target || (parent.contains && parent.contains(target))));
    }

    function isIgnoredGestureTarget(target) {
      return Boolean(
        isInsideNode(toggleBtn, target) ||
          isInsideNode(stopBtn, target) ||
          (isMuteTarget && isMuteTarget(target)) ||
          isInsideNode(playNextBtn, target) ||
          isInsideNode(playFlightBtn, target) ||
          isInsideNode(gateCardEl, target) ||
          isInsideNode(gateEnterBtn, target) ||
          isInsideNode(gateMuteBtn, target)
      );
    }

    function handleFirstGesture(event) {
      if (state.destroyed || !state.armedForGesture || !state.enabled) {
        disarmFirstGestureUnlock();
        return;
      }
      if (!event) {
        return;
      }
      var type = event.type;
      var target = event.target || null;

      if (type === 'touchcancel') {
        pendingTouchStart = null;
        return;
      }

      if (type === 'touchstart') {
        if (!event.touches || event.touches.length !== 1) {
          pendingTouchStart = null;
          return;
        }
        var touch = event.touches[0];
        pendingTouchStart = {
          x: touch.clientX,
          y: touch.clientY,
          target: target
        };
        return;
      }

      if (type === 'touchend') {
        var touchStart = pendingTouchStart;
        pendingTouchStart = null;
        if (!touchStart) {
          return;
        }
        if (event.touches && event.touches.length > 0) {
          return;
        }
        var changed =
          event.changedTouches && event.changedTouches.length > 0
            ? event.changedTouches[0]
            : null;
        if (
          !changed ||
          typeof touchStart.x !== 'number' ||
          typeof touchStart.y !== 'number' ||
          typeof changed.clientX !== 'number' ||
          typeof changed.clientY !== 'number'
        ) {
          return;
        }
        var dx = changed.clientX - touchStart.x;
        var dy = changed.clientY - touchStart.y;
        if (dx * dx + dy * dy >= 144) {
          return;
        }
        if (
          isIgnoredGestureTarget(target) ||
          isIgnoredGestureTarget(touchStart.target)
        ) {
          return;
        }
      } else if (type === 'click') {
        if (typeof event.button === 'number' && event.button !== 0) {
          return;
        }
        if (isIgnoredGestureTarget(target)) {
          return;
        }
      } else if (type === 'keydown') {
        if (isIgnoredGestureKey(event)) {
          return;
        }
        if (isIgnoredGestureTarget(target)) {
          return;
        }
      } else {
        return;
      }

      if (gateOverlayEl && !gateOverlayEl.hidden) {
        if (typeof event.preventDefault === 'function') {
          event.preventDefault();
        }
        if (typeof event.stopImmediatePropagation === 'function') {
          event.stopImmediatePropagation();
        }
        if (typeof event.stopPropagation === 'function') {
          event.stopPropagation();
        }
      }

      disarmFirstGestureUnlock();
      state.armedForGesture = false;
      playNow({ rearmOnBlock: true });
    }

    function armFirstGestureUnlock() {
      if (gestureListenersAttached || state.destroyed) {
        return;
      }
      gestureListenersAttached = true;
      document.addEventListener('touchstart', handleFirstGesture, true);
      document.addEventListener('touchend', handleFirstGesture, {
        capture: true,
        passive: false
      });
      document.addEventListener('touchcancel', handleFirstGesture, true);
      document.addEventListener('click', handleFirstGesture, true);
      document.addEventListener('keydown', handleFirstGesture, true);
    }

    function disarmFirstGestureUnlock() {
      pendingTouchStart = null;
      if (!gestureListenersAttached) {
        return;
      }
      gestureListenersAttached = false;
      document.removeEventListener('touchstart', handleFirstGesture, true);
      document.removeEventListener('touchend', handleFirstGesture, true);
      document.removeEventListener('touchcancel', handleFirstGesture, true);
      document.removeEventListener('click', handleFirstGesture, true);
      document.removeEventListener('keydown', handleFirstGesture, true);
    }

    function notifySpeech(isSpeaking) {
      if (state.speaking === isSpeaking) {
        return;
      }
      state.speaking = isSpeaking;
      if (onSpeechStateChange) {
        try {
          onSpeechStateChange(isSpeaking, state.currentItem);
        } catch (_err) {
          // Consumer callback errors must not break PA stop invariants.
        }
      }
    }

    function clearScheduleTimer() {
      if (scheduleTimer !== null) {
        clearTimeout(scheduleTimer);
        scheduleTimer = null;
      }
      state.timerActive = false;
      state.nextDelayMs = null;
    }

    function stopActiveAudioElement() {
      if (watchdogTimer !== null) {
        clearTimeout(watchdogTimer);
        watchdogTimer = null;
      }
      if (activeAudioCleanup) {
        try {
          activeAudioCleanup();
        } catch (_err) {
          // Ignore cleanup error.
        }
        activeAudioCleanup = null;
      }
      if (activeAudio) {
        var el = activeAudio;
        activeAudio = null;
        try {
          el.pause();
        } catch (_err) {
          // Ignore pause error.
        }
        try {
          el.currentTime = 0;
        } catch (_err) {
          // Ignore seek error on unloaded media.
        }
      }
    }

    function stopWebAudioNodes() {
      for (var i = 0; i < activeWebNodes.length; i += 1) {
        var node = activeWebNodes[i];
        try {
          if (typeof node.stop === 'function') {
            node.stop();
          }
        } catch (_err) {
          // Ignore already stopped oscillator.
        }
        try {
          if (typeof node.disconnect === 'function') {
            node.disconnect();
          }
        } catch (_err) {
          // Ignore disconnect error.
        }
      }
      activeWebNodes = [];
    }

    function cancelActivePlayback() {
      playbackToken += 1;
      if (chimePauseTimer !== null) {
        clearTimeout(chimePauseTimer);
        chimePauseTimer = null;
      }
      if (chimeFallbackTimer !== null) {
        clearTimeout(chimeFallbackTimer);
        chimeFallbackTimer = null;
      }
      if (webAudioResumeTimer !== null) {
        clearTimeout(webAudioResumeTimer);
        webAudioResumeTimer = null;
      }
      if (transcriptTimer !== null) {
        clearTimeout(transcriptTimer);
        transcriptTimer = null;
      }
      stopActiveAudioElement();
      stopWebAudioNodes();
      state.phase = 'idle';
    }

    function render() {
      var isUltraRare = Boolean(
        state.currentItem &&
          (state.currentItem.pool === 'ultra_rare' ||
            state.currentItem.pool === 'ultra-rare')
      );
      var isRare = Boolean(
        state.currentItem && (state.currentItem.pool === 'rare' || isUltraRare)
      );
      rootEl.classList.toggle('is-enabled', state.enabled);
      rootEl.classList.toggle('is-speaking', state.speaking);
      rootEl.classList.toggle('is-rare', isRare);
      rootEl.classList.toggle(
        'is-degraded',
        state.audioMode === 'transcript-only' || state.audioMode === 'unavailable'
      );

      toggleBtn.classList.toggle('is-enabled', state.enabled);
      toggleBtn.setAttribute('aria-pressed', String(state.enabled));
      toggleBtn.textContent = state.enabled ? 'PA: On' : 'PA: Off';
      toggleBtn.setAttribute(
        'aria-label',
        state.enabled
          ? 'Mute terminal PA announcements'
          : 'Enable terminal PA announcements'
      );

      stopBtn.disabled = !(state.speaking || state.enabled || state.timerActive);

      if (state.speaking) {
        statusEl.textContent =
          state.phase === 'chime' || state.phase === 'pause' ? 'Chime' : 'On Air';
      } else if (state.enabled && state.armedForGesture) {
        statusEl.textContent = document.hidden ? 'Paused' : 'PA Ready';
      } else if (state.enabled) {
        statusEl.textContent = document.hidden ? 'Paused' : 'Standby';
      } else {
        statusEl.textContent = 'Silent';
      }
      statusEl.classList.toggle('is-speaking', state.speaking);

      if (state.currentItem) {
        var titleText = state.currentItem.title
          ? state.currentItem.title.toUpperCase()
          : 'TERMINAL ANNOUNCEMENT';
        titleEl.textContent = titleText;

        var badgeParts = [];
        if (state.currentItem.flightCode) {
          badgeParts.push(state.currentItem.flightCode);
        }
        if (state.currentItem.gate) {
          badgeParts.push('GATE ' + state.currentItem.gate);
        }
        if (badgeParts.length > 0) {
          flightBadgeEl.textContent = badgeParts.join(' / ');
          flightBadgeEl.classList.remove('pa-hidden');
        } else {
          flightBadgeEl.textContent = '';
          flightBadgeEl.classList.add('pa-hidden');
        }

        if (isRare) {
          rareBadgeEl.textContent = isUltraRare ? 'ULTRA RARE' : 'RARE';
          rareBadgeEl.classList.remove('pa-hidden');
        } else {
          rareBadgeEl.textContent = 'RARE';
          rareBadgeEl.classList.add('pa-hidden');
        }

        if (state.audioMode === 'unavailable') {
          modeNoteEl.textContent = 'Transcript only (audio unavailable)';
        } else if (state.audioMode === 'transcript-only') {
          modeNoteEl.textContent = 'Transcript mode';
        } else if (state.audioMode === 'webaudio') {
          modeNoteEl.textContent = 'Chime synth + transcript';
        } else if (state.audioMode === 'file') {
          modeNoteEl.textContent = 'Local PA audio';
        } else {
          modeNoteEl.textContent = state.enabled ? 'Next call scheduled' : 'PA standing by';
        }

        transcriptEl.textContent = state.currentItem.transcript || '';
      } else if (state.enabled && state.armedForGesture) {
        titleEl.textContent = 'PA READY';
        flightBadgeEl.textContent = '';
        flightBadgeEl.classList.add('pa-hidden');
        rareBadgeEl.classList.add('pa-hidden');
        modeNoteEl.textContent = 'Click or tap anywhere';
        transcriptEl.textContent = ARMED_TRANSCRIPT;
      } else {
        titleEl.textContent = 'TERMINAL STANDING BY';
        flightBadgeEl.textContent = '';
        flightBadgeEl.classList.add('pa-hidden');
        rareBadgeEl.classList.add('pa-hidden');
        modeNoteEl.textContent = 'Audio loads on demand';
        transcriptEl.textContent = IDLE_TRANSCRIPT;
      }

      if (gateOverlayEl) {
        var wasGateHidden = gateOverlayEl.hidden;
        var showGateOverlay = Boolean(
          !state.destroyed &&
            state.enabled &&
            state.armedForGesture &&
            !state.speaking &&
            !document.hidden
        );
        if (
          !showGateOverlay &&
          !wasGateHidden &&
          document.activeElement &&
          isInsideNode(gateOverlayEl, document.activeElement)
        ) {
          if (state.enabled && state.speaking) {
            restoreGateFocusOnRearm = true;
          }
          var returnTarget =
            gateReturnFocusEl &&
            gateReturnFocusEl.isConnected &&
            !isInsideNode(gateOverlayEl, gateReturnFocusEl) &&
            !gateReturnFocusEl.hidden &&
            !gateReturnFocusEl.disabled
              ? gateReturnFocusEl
              : toggleBtn;
          focusWithoutScroll(returnTarget);
        }
        gateOverlayEl.hidden = !showGateOverlay;
        gateOverlayEl.classList.toggle('is-visible', showGateOverlay);
        if (
          showGateOverlay &&
          wasGateHidden &&
          restoreGateFocusOnRearm &&
          gateEnterBtn
        ) {
          restoreGateFocusOnRearm = false;
          focusWithoutScroll(gateEnterBtn);
        }
      }
    }

    function armScheduleTimer() {
      clearScheduleTimer();
      if (!state.enabled || document.hidden || state.destroyed) {
        render();
        return;
      }
      var delayMs =
        typeof scheduler.nextDelayMs === 'function'
          ? scheduler.nextDelayMs()
          : DEFAULT_MIN_SECONDS * 1000;
      if (typeof delayMs !== 'number' || !isFinite(delayMs) || delayMs < 100) {
        delayMs = DEFAULT_MIN_SECONDS * 1000;
      }
      delayMs = Math.min(Math.round(delayMs), MAX_TIMEOUT_MS);
      state.timerActive = true;
      state.nextDelayMs = delayMs;
      scheduleTimer = setTimeout(function () {
        scheduleTimer = null;
        state.timerActive = false;
        state.nextDelayMs = null;
        if (!state.enabled || document.hidden || state.destroyed) {
          render();
          return;
        }
        playNow();
      }, delayMs);
      render();
    }

    function finishPlayback(myToken) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      cancelActivePlayback();
      notifySpeech(false);
      if (state.enabled && !document.hidden) {
        armScheduleTimer();
      } else {
        render();
      }
    }

    function playAudioFile(
      src,
      myToken,
      watchdogMs,
      onSuccess,
      onFailure,
      onAutoplayBlocked,
      onPlayStarted
    ) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      if (!isSafeLocalSrc(src)) {
        onFailure();
        return;
      }
      stopActiveAudioElement();
      if (!sharedAudio) {
        try {
          sharedAudio = new Audio();
        } catch (_err) {
          onFailure();
          return;
        }
      }
      var el = sharedAudio;
      el.preload = 'auto';
      activeAudio = el;
      state.audioRequestsAttempted += 1;

      var boundedWatchdogMs =
        typeof watchdogMs === 'number' && isFinite(watchdogMs) && watchdogMs > 0
          ? Math.min(Math.round(watchdogMs), MAX_TIMEOUT_MS)
          : 0;

      var settled = false;
      var playStartedNotified = false;
      function notifyStarted() {
        if (
          playStartedNotified ||
          settled ||
          myToken !== playbackToken ||
          state.destroyed
        ) {
          return;
        }
        playStartedNotified = true;
        if (onPlayStarted) {
          onPlayStarted();
        }
      }
      function cleanup() {
        settled = true;
        el.removeEventListener('ended', handleEnded);
        el.removeEventListener('error', handleError);
        el.removeEventListener('loadedmetadata', handleDurationUpdate);
        el.removeEventListener('playing', handlePlaying);
        if (watchdogTimer !== null) {
          clearTimeout(watchdogTimer);
          watchdogTimer = null;
        }
      }
      function handleDurationUpdate() {
        if (
          settled ||
          myToken !== playbackToken ||
          state.destroyed ||
          !(boundedWatchdogMs > 0)
        ) {
          return;
        }
        if (
          typeof el.duration === 'number' &&
          isFinite(el.duration) &&
          el.duration > 0
        ) {
          var extendedMs = Math.min(
            Math.max(boundedWatchdogMs, Math.round(el.duration * 1000) + 2500),
            MAX_TIMEOUT_MS
          );
          if (watchdogTimer !== null) {
            clearTimeout(watchdogTimer);
          }
          watchdogTimer = setTimeout(handleError, extendedMs);
        }
      }
      function handlePlaying() {
        handleDurationUpdate();
        notifyStarted();
      }
      function handleEnded() {
        if (settled) {
          return;
        }
        notifyStarted();
        cleanup();
        if (activeAudio === el) {
          activeAudio = null;
          activeAudioCleanup = null;
        }
        if (myToken !== playbackToken || state.destroyed) {
          return;
        }
        onSuccess();
      }
      function handleError(err) {
        if (settled) {
          return;
        }
        cleanup();
        if (activeAudio === el) {
          activeAudio = null;
          activeAudioCleanup = null;
        }
        try {
          el.pause();
        } catch (_err) {
          // Ignore pause failure.
        }
        if (myToken !== playbackToken || state.destroyed) {
          return;
        }
        if (onAutoplayBlocked && isAutoplayBlockedError(err)) {
          if (onAutoplayBlocked(err) !== false) {
            return;
          }
        }
        onFailure();
      }

      activeAudioCleanup = cleanup;
      el.addEventListener('ended', handleEnded);
      el.addEventListener('error', handleError);
      el.addEventListener('loadedmetadata', handleDurationUpdate);
      el.addEventListener('playing', handlePlaying);
      el.src = src;

      if (boundedWatchdogMs > 0) {
        watchdogTimer = setTimeout(handleError, boundedWatchdogMs);
      }

      try {
        var playPromise = el.play();
        if (playPromise && typeof playPromise.then === 'function') {
          playPromise.then(function () {
            if (settled || myToken !== playbackToken || state.destroyed) {
              if (activeAudio !== el) {
                try {
                  el.pause();
                } catch (_err) {
                  // Ignore pause on stale playback.
                }
              }
              return;
            }
            notifyStarted();
          }, handleError);
        } else {
          notifyStarted();
        }
      } catch (err) {
        handleError(err);
      }
    }

    function playSourceList(
      sources,
      myToken,
      watchdogMs,
      onSuccess,
      onAllFailed,
      onAutoplayBlocked,
      onPlayStarted
    ) {
      var ordered = getOrderedPlayableSources(sources);
      if (ordered.length === 0) {
        onAllFailed();
        return;
      }
      var index = 0;
      function tryNext() {
        if (myToken !== playbackToken || state.destroyed) {
          return;
        }
        if (index >= ordered.length) {
          onAllFailed();
          return;
        }
        var current = ordered[index];
        index += 1;
        playAudioFile(
          current.src,
          myToken,
          watchdogMs,
          onSuccess,
          tryNext,
          onAutoplayBlocked,
          onPlayStarted
        );
      }
      tryNext();
    }

    function playWebAudioChime(myToken, isAutoAttempt, onPlayStarted, onComplete) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      var AudioCtx = root.AudioContext || root.webkitAudioContext;
      if (typeof AudioCtx !== 'function') {
        onComplete('unavailable');
        return;
      }
      try {
        if (!audioContext || audioContext.state === 'closed') {
          audioContext = new AudioCtx();
        }
      } catch (_err) {
        onComplete('unavailable');
        return;
      }

      var started = false;
      function scheduleNotes() {
        if (started || myToken !== playbackToken || state.destroyed) {
          return;
        }
        started = true;
        if (!audioContext || audioContext.state !== 'running') {
          onComplete(
            audioContext && audioContext.state === 'suspended'
              ? 'blocked'
              : 'unavailable'
          );
          return;
        }
        try {
          var now = audioContext.currentTime + 0.02;
          var noteSpacing = 0.19;
          var noteDuration = 0.42;
          for (var i = 0; i < CHIME_NOTES_HZ.length; i += 1) {
            var startAt = now + i * noteSpacing;
            var freq = CHIME_NOTES_HZ[i];
            var osc = audioContext.createOscillator();
            var overtone = audioContext.createOscillator();
            var gain = audioContext.createGain();
            var overtoneGain = audioContext.createGain();

            osc.type = 'sine';
            osc.frequency.setValueAtTime(freq, startAt);
            overtone.type = 'triangle';
            overtone.frequency.setValueAtTime(freq * 2, startAt);

            gain.gain.setValueAtTime(0.0001, startAt);
            gain.gain.exponentialRampToValueAtTime(0.16, startAt + 0.015);
            gain.gain.exponentialRampToValueAtTime(0.0001, startAt + noteDuration);

            overtoneGain.gain.setValueAtTime(0.0001, startAt);
            overtoneGain.gain.exponentialRampToValueAtTime(0.04, startAt + 0.015);
            overtoneGain.gain.exponentialRampToValueAtTime(
              0.0001,
              startAt + noteDuration * 0.75
            );

            osc.connect(gain);
            overtone.connect(overtoneGain);
            gain.connect(audioContext.destination);
            overtoneGain.connect(audioContext.destination);

            activeWebNodes.push(osc, overtone, gain, overtoneGain);

            osc.start(startAt);
            overtone.start(startAt);
            osc.stop(startAt + noteDuration + 0.02);
            overtone.stop(startAt + noteDuration + 0.02);
          }

          var totalMs = Math.round(
            ((CHIME_NOTES_HZ.length - 1) * noteSpacing + noteDuration) * 1000
          );
          chimeFallbackTimer = setTimeout(function () {
            chimeFallbackTimer = null;
            stopWebAudioNodes();
            if (myToken !== playbackToken || state.destroyed) {
              return;
            }
            onComplete('webaudio');
          }, totalMs);
          if (onPlayStarted) {
            onPlayStarted();
          }
        } catch (_err) {
          stopWebAudioNodes();
          onComplete('unavailable');
        }
      }

      if (audioContext.state === 'running') {
        scheduleNotes();
        return;
      }

      var localResumeTimer = null;
      function clearResumeGuard() {
        if (localResumeTimer !== null) {
          clearTimeout(localResumeTimer);
          if (webAudioResumeTimer === localResumeTimer) {
            webAudioResumeTimer = null;
          }
          localResumeTimer = null;
        }
      }

      if (webAudioResumeTimer !== null) {
        clearTimeout(webAudioResumeTimer);
        webAudioResumeTimer = null;
      }
      var resumeGuardMs = isAutoAttempt ? 150 : 350;
      localResumeTimer = setTimeout(function () {
        if (webAudioResumeTimer === localResumeTimer) {
          webAudioResumeTimer = null;
        }
        localResumeTimer = null;
        if (!started && myToken === playbackToken && !state.destroyed) {
          started = true;
          onComplete(
            audioContext && audioContext.state === 'suspended'
              ? 'blocked'
              : 'unavailable'
          );
        }
      }, resumeGuardMs);
      webAudioResumeTimer = localResumeTimer;

      try {
        var resumePromise = audioContext.resume();
        if (resumePromise && typeof resumePromise.then === 'function') {
          resumePromise.then(
            function () {
              clearResumeGuard();
              scheduleNotes();
            },
            function (err) {
              clearResumeGuard();
              if (!started && myToken === playbackToken && !state.destroyed) {
                started = true;
                onComplete(
                  isAutoplayBlockedError(err) ? 'blocked' : 'unavailable'
                );
              }
            }
          );
        } else {
          clearResumeGuard();
          scheduleNotes();
        }
      } catch (err) {
        clearResumeGuard();
        onComplete(isAutoplayBlockedError(err) ? 'blocked' : 'unavailable');
      }
    }

    function playChimeThenVoice(
      item,
      myToken,
      isAutoAttempt,
      onAutoplayBlocked,
      onPlayStarted
    ) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      state.phase = 'chime';
      render();

      var playedConfirmed = false;
      function handlePlayStarted() {
        playedConfirmed = true;
        if (onPlayStarted) {
          onPlayStarted();
        }
      }

      var onGuardedAutoplayBlocked = onAutoplayBlocked
        ? function (err) {
            if (playedConfirmed) {
              return false;
            }
            onAutoplayBlocked(err);
            return true;
          }
        : null;

      function afterChime(chimeMode) {
        if (myToken !== playbackToken || state.destroyed) {
          return;
        }
        if (onAutoplayBlocked && chimeMode === 'blocked' && !playedConfirmed) {
          onAutoplayBlocked();
          return;
        }
        state.phase = 'pause';
        if (chimeMode === 'unavailable' || chimeMode === 'blocked') {
          state.audioMode = 'unavailable';
        } else if (chimeMode === 'webaudio') {
          state.audioMode = 'webaudio';
        } else {
          state.audioMode = 'file';
        }
        render();

        var pauseMs = getChimePauseMs(catalog);
        chimePauseTimer = setTimeout(function () {
          chimePauseTimer = null;
          if (myToken !== playbackToken || state.destroyed) {
            return;
          }
          playVoiceOrTranscript(
            item,
            myToken,
            chimeMode,
            chimeMode === 'unavailable' && !playedConfirmed
              ? onGuardedAutoplayBlocked
              : null,
            handlePlayStarted
          );
        }, pauseMs);
      }

      var chime = catalog && catalog.chime;
      if (chime && chime.available === true && Array.isArray(chime.sources)) {
        var chimeDurationMs =
          typeof chime.durationMs === 'number' &&
          isFinite(chime.durationMs) &&
          chime.durationMs > 0
            ? chime.durationMs
            : 1200;
        var chimeWatchdogMs = Math.min(
          Math.max(5000, Math.round(chimeDurationMs + 2500)),
          MAX_TIMEOUT_MS
        );
        playSourceList(
          chime.sources,
          myToken,
          chimeWatchdogMs,
          function () {
            afterChime('file');
          },
          function () {
            playWebAudioChime(myToken, isAutoAttempt, handlePlayStarted, afterChime);
          },
          onGuardedAutoplayBlocked,
          handlePlayStarted
        );
        return;
      }
      playWebAudioChime(myToken, isAutoAttempt, handlePlayStarted, afterChime);
    }

    function runTranscriptHold(item, myToken, modeLabel, onPlayStarted) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      state.phase = 'transcript';
      state.audioMode = modeLabel;
      render();
      if (onPlayStarted) {
        onPlayStarted();
      }
      var holdMs = computeTranscriptDurationMs(
        item.transcript,
        transcriptDurationOverride
      );
      transcriptTimer = setTimeout(function () {
        transcriptTimer = null;
        finishPlayback(myToken);
      }, holdMs);
    }

    function playVoiceOrTranscript(
      item,
      myToken,
      chimeMode,
      onAutoplayBlocked,
      onPlayStarted
    ) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      if (item.audioReady === true && Array.isArray(item.sources)) {
        var voiceSources = getOrderedPlayableSources(item.sources);
        if (voiceSources.length > 0) {
          state.phase = 'voice';
          state.audioMode = 'file';
          render();
          playSourceList(
            voiceSources,
            myToken,
            30000,
            function () {
              finishPlayback(myToken);
            },
            function () {
              runTranscriptHold(item, myToken, 'unavailable', onPlayStarted);
            },
            onAutoplayBlocked,
            onPlayStarted
          );
          return;
        }
      }

      var fallbackMode =
        chimeMode === 'unavailable'
          ? 'unavailable'
          : chimeMode === 'webaudio'
            ? 'webaudio'
            : 'transcript-only';
      runTranscriptHold(item, myToken, fallbackMode, onPlayStarted);
    }

    function drawFromScheduler() {
      var candidate = scheduler.next();
      if (candidate && skipStandardOnceId && candidate.id === skipStandardOnceId) {
        skipStandardOnceId = null;
        candidate = scheduler.next();
      }
      return candidate;
    }

    function pickNextScheduledItem() {
      var totalItems = Array.isArray(catalog.items) ? catalog.items.length : 0;
      if (totalItems === 0) {
        return null;
      }
      if (openingPendingId) {
        var openingItem = findById(catalog, openingPendingId);
        if (openingItem) {
          openingPendingId = null;
          skipStandardOnceId = openingItem.id;
          return openingItem;
        }
        openingPendingId = null;
      }
      if (deferredItem && deferredItem.id !== state.lastPlayedId) {
        var readyDeferred = deferredItem;
        deferredItem = null;
        return readyDeferred;
      }
      var candidate = drawFromScheduler();
      if (!candidate) {
        return null;
      }
      if (candidate.id === state.lastPlayedId && totalItems > 1) {
        deferredItem = candidate;
        for (var attempt = 0; attempt < 4; attempt += 1) {
          var retry = drawFromScheduler();
          if (retry && retry.id !== state.lastPlayedId) {
            return retry;
          }
        }
      }
      return candidate;
    }

    function pickGeneralFallbackItem() {
      var items = Array.isArray(catalog.items) ? catalog.items : [];
      if (items.length === 0) {
        return null;
      }
      var generalItems = items.filter(function (item) {
        return item && !item.flightId && !item.scheduleId && !item.flightCode;
      });
      if (generalItems.length === 0) {
        return pickNextScheduledItem();
      }
      for (var tries = 0; tries < 6; tries += 1) {
        var draw = pickNextScheduledItem();
        if (
          draw &&
          !draw.flightId &&
          !draw.scheduleId &&
          !draw.flightCode &&
          draw.id !== state.lastPlayedId
        ) {
          return draw;
        }
      }
      for (var i = 0; i < generalItems.length; i += 1) {
        if (generalItems[i].id !== state.lastPlayedId) {
          return generalItems[i];
        }
      }
      return generalItems[0];
    }

    function notifyAnnouncementPlayed(item) {
      if (!item) {
        return;
      }
      if (onAnnouncementPlayed) {
        try {
          onAnnouncementPlayed(item);
        } catch (_err) {
          // Consumer callback errors must not break PA playback.
        }
      }
      if (
        typeof item.achievementId === 'string' &&
        item.achievementId.trim() &&
        root.IDGAFRewards &&
        typeof root.IDGAFRewards.recordEvent === 'function'
      ) {
        try {
          root.IDGAFRewards.recordEvent('pa_announcement', {
            announcementId: item.id,
            achievementId: item.achievementId
          });
        } catch (_err) {
          // Rewards hook errors must not break PA playback.
        }
      }
    }

    function startItem(item, matchType, startOpts) {
      if (state.destroyed || !item || document.hidden) {
        return null;
      }
      var sOpts = startOpts || {};
      var isAutoAttempt = Boolean(sOpts.autoStartAttempt);
      var shouldRearmOnBlock = Boolean(sOpts.rearmOnBlock || isAutoAttempt);
      var prevLastPlayedId = state.lastPlayedId;
      var prevLastMatchType = state.lastMatchType;
      var prevPlayCount = state.playCount;
      var prevCurrentItem = state.currentItem;
      var usedOpeningId = sOpts.usedOpeningId || null;

      clearScheduleTimer();
      cancelActivePlayback();
      disarmFirstGestureUnlock();
      state.armedForGesture = false;

      var myToken = playbackToken;
      state.currentItem = item;
      state.lastPlayedId = item.id;
      state.lastMatchType = matchType;
      state.playCount += 1;
      notifySpeech(true);

      var playedConfirmed = false;
      function confirmAnnouncementPlayed() {
        if (playedConfirmed || myToken !== playbackToken || state.destroyed) {
          return;
        }
        playedConfirmed = true;
        restoreGateFocusOnRearm = false;
        notifyAnnouncementPlayed(item);
      }

      var onAutoplayBlocked = null;
      var onPlayStarted = null;
      if (shouldRearmOnBlock) {
        onPlayStarted = confirmAnnouncementPlayed;
        onAutoplayBlocked = function () {
          if (myToken !== playbackToken || state.destroyed) {
            return;
          }
          cancelActivePlayback();
          state.currentItem = prevCurrentItem;
          state.lastPlayedId = prevLastPlayedId;
          state.lastMatchType = prevLastMatchType;
          state.playCount = prevPlayCount;
          if (usedOpeningId) {
            openingPendingId = usedOpeningId;
            skipStandardOnceId = null;
          } else {
            deferredItem = item;
          }
          state.audioMode = 'idle';
          notifySpeech(false);
          if (state.enabled) {
            state.armedForGesture = true;
            armFirstGestureUnlock();
          }
          render();
          notifyEnabled();
        };
      } else {
        confirmAnnouncementPlayed();
      }

      playChimeThenVoice(
        item,
        myToken,
        isAutoAttempt,
        onAutoplayBlocked,
        onPlayStarted
      );
      return item;
    }

    function playNow(playOptions) {
      if (state.destroyed || document.hidden) {
        return null;
      }
      var pOpts = playOptions || {};
      var hadOpeningId = openingPendingId;
      var item = null;
      if (pOpts.announcementId) {
        item = findById(catalog, pOpts.announcementId);
      }
      if (!item) {
        item = pickNextScheduledItem();
      }
      return startItem(item, 'scheduled', {
        autoStartAttempt: Boolean(pOpts.autoStartAttempt),
        rearmOnBlock: Boolean(pOpts.rearmOnBlock || pOpts.autoStartAttempt),
        usedOpeningId:
          hadOpeningId && item && item.id === hadOpeningId ? hadOpeningId : null
      });
    }

    function tryAutoStart() {
      if (state.destroyed) {
        return getState();
      }
      state.enabled = true;
      notifyEnabled();
      if (document.hidden) {
        state.armedForGesture = true;
        armFirstGestureUnlock();
        render();
        return getState();
      }
      autoStartAttemptedWhileVisible = true;
      playNow({ autoStartAttempt: true });
      return getState();
    }

    function playForFlight(flightId) {
      if (state.destroyed || document.hidden) {
        return null;
      }
      var target =
        flightId || (getSelectedFlightId ? getSelectedFlightId() : null);
      var matches = findAllForFlight(catalog, target);
      if (matches.length > 0) {
        var chosen = matches[0];
        if (matches.length > 1) {
          for (var i = 0; i < matches.length; i += 1) {
            if (matches[i].id !== state.lastPlayedId) {
              chosen = matches[i];
              break;
            }
          }
        }
        return startItem(chosen, 'flight');
      }
      var fallback = pickGeneralFallbackItem();
      return startItem(fallback, 'general');
    }

    function stop() {
      if (state.destroyed) {
        return getState();
      }
      restoreGateFocusOnRearm = false;
      state.enabled = false;
      state.armedForGesture = false;
      disarmFirstGestureUnlock();
      clearScheduleTimer();
      cancelActivePlayback();
      notifySpeech(false);
      render();
      notifyEnabled();
      return getState();
    }

    function disable() {
      return stop();
    }

    function enable(enableOptions) {
      if (state.destroyed) {
        return getState();
      }
      restoreGateFocusOnRearm = false;
      state.enabled = true;
      state.armedForGesture = false;
      disarmFirstGestureUnlock();
      notifyEnabled();
      var immediate =
        !enableOptions || enableOptions.immediate !== false;
      if (document.hidden) {
        clearScheduleTimer();
        cancelActivePlayback();
        notifySpeech(false);
        render();
        return getState();
      }
      if (immediate) {
        playNow();
      } else if (!state.speaking) {
        armScheduleTimer();
      } else {
        render();
      }
      return getState();
    }

    function toggle() {
      if (state.destroyed) {
        return getState();
      }
      return state.enabled ? disable() : enable();
    }

    function handleVisibilityChange() {
      if (state.destroyed) {
        return;
      }
      if (document.hidden) {
        restoreGateFocusOnRearm = false;
        clearScheduleTimer();
        cancelActivePlayback();
        notifySpeech(false);
        render();
      } else if (state.enabled && state.armedForGesture) {
        if (!autoStartAttemptedWhileVisible) {
          autoStartAttemptedWhileVisible = true;
          playNow({ autoStartAttempt: true });
        } else {
          armFirstGestureUnlock();
          render();
        }
      } else if (state.enabled && !state.speaking) {
        armScheduleTimer();
      }
    }

    function handlePageShow(event) {
      if (state.destroyed || !event || !event.persisted) {
        return;
      }
      if (!state.enabled || document.hidden) {
        return;
      }
      clearScheduleTimer();
      cancelActivePlayback();
      notifySpeech(false);
      if (state.armedForGesture) {
        autoStartAttemptedWhileVisible = true;
        playNow({ autoStartAttempt: true });
      } else if (!state.speaking) {
        armScheduleTimer();
      }
    }

    function getState() {
      return Object.freeze({
        enabled: state.enabled,
        armedForGesture: state.armedForGesture,
        speaking: state.speaking,
        phase: state.phase,
        audioMode: state.audioMode,
        currentId: state.currentItem ? state.currentItem.id : null,
        currentTitle: state.currentItem ? state.currentItem.title : null,
        currentTranscript: state.currentItem
          ? state.currentItem.transcript
          : state.enabled && state.armedForGesture
            ? ARMED_TRANSCRIPT
            : IDLE_TRANSCRIPT,
        currentFlightId: state.currentItem
          ? state.currentItem.flightId || state.currentItem.scheduleId || null
          : null,
        currentGate: state.currentItem ? state.currentItem.gate || null : null,
        currentPool: state.currentItem ? state.currentItem.pool || null : null,
        lastPlayedId: state.lastPlayedId,
        lastMatchType: state.lastMatchType,
        playCount: state.playCount,
        audioRequestsAttempted: state.audioRequestsAttempted,
        timerActive: state.timerActive,
        nextDelayMs: state.nextDelayMs,
        destroyed: state.destroyed
      });
    }

    function destroy() {
      if (state.destroyed) {
        return;
      }
      restoreGateFocusOnRearm = false;
      state.destroyed = true;
      state.enabled = false;
      state.armedForGesture = false;
      disarmFirstGestureUnlock();
      clearScheduleTimer();
      cancelActivePlayback();
      notifySpeech(false);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      if (
        typeof window !== 'undefined' &&
        typeof window.removeEventListener === 'function'
      ) {
        window.removeEventListener('pageshow', handlePageShow);
      }
      if (sharedAudio) {
        var audioToRelease = sharedAudio;
        sharedAudio = null;
        try {
          audioToRelease.pause();
        } catch (_err) {
          // Ignore pause error during destroy.
        }
        try {
          audioToRelease.removeAttribute('src');
          audioToRelease.load();
        } catch (_err) {
          // Ignore media reset error during destroy.
        }
      }
      if (audioContext && audioContext.state !== 'closed') {
        try {
          audioContext.close();
        } catch (_err) {
          // Ignore close error.
        }
        audioContext = null;
      }
      if (gateOverlayEl) {
        if (gateOverlayEl.parentNode) {
          gateOverlayEl.parentNode.removeChild(gateOverlayEl);
        }
        gateOverlayEl = null;
        gateCardEl = null;
        gateEnterBtn = null;
        gateMuteBtn = null;
      }
      containerEl.replaceChildren();
      if (mountedInstances && mountedInstances.get(containerEl) === instance) {
        mountedInstances.delete(containerEl);
      }
    }

    toggleBtn.addEventListener('click', function () {
      toggle();
    });
    playNextBtn.addEventListener('click', function () {
      playNow();
    });
    if (playFlightBtn) {
      playFlightBtn.addEventListener('click', function () {
        playForFlight();
      });
    }
    stopBtn.addEventListener('click', function () {
      stop();
    });
    if (gateCardEl) {
      gateCardEl.addEventListener('click', function (event) {
        if (
          state.destroyed ||
          !state.armedForGesture ||
          !state.enabled ||
          isInsideNode(gateEnterBtn, event.target) ||
          isInsideNode(gateMuteBtn, event.target)
        ) {
          return;
        }
        if (
          gateOverlayEl &&
          document.activeElement &&
          isInsideNode(gateOverlayEl, document.activeElement)
        ) {
          restoreGateFocusOnRearm = true;
        }
        state.armedForGesture = false;
        disarmFirstGestureUnlock();
        render();
        if (!playNow({ rearmOnBlock: true })) {
          restoreGateFocusOnRearm = false;
        }
      });
    }
    if (gateEnterBtn) {
      gateEnterBtn.addEventListener('click', function () {
        if (state.destroyed || !state.armedForGesture || !state.enabled) {
          return;
        }
        if (
          gateOverlayEl &&
          document.activeElement &&
          isInsideNode(gateOverlayEl, document.activeElement)
        ) {
          restoreGateFocusOnRearm = true;
        }
        state.armedForGesture = false;
        disarmFirstGestureUnlock();
        render();
        if (!playNow({ rearmOnBlock: true })) {
          restoreGateFocusOnRearm = false;
        }
      });
    }
    if (gateMuteBtn) {
      gateMuteBtn.addEventListener('click', function () {
        stop();
      });
    }
    document.addEventListener('visibilitychange', handleVisibilityChange);
    if (
      typeof window !== 'undefined' &&
      typeof window.addEventListener === 'function'
    ) {
      window.addEventListener('pageshow', handlePageShow);
    }

    render();

    var instance = Object.freeze({
      enable: enable,
      disable: disable,
      toggle: toggle,
      tryAutoStart: tryAutoStart,
      playNow: playNow,
      playForFlight: playForFlight,
      stop: stop,
      getState: getState,
      destroy: destroy
    });

    if (mountedInstances) {
      mountedInstances.set(containerEl, instance);
    }
    if (autoStart) {
      tryAutoStart();
    }
    return instance;
  }

  root.IDGAFPA = Object.freeze({
    version: 1,
    mount: mount
  });
})(typeof window !== 'undefined' ? window : globalThis);
