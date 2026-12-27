// Standalone Terminal PA Player for ChiefGyk3D International (IDGAF Airlines).
// Independent of split-flap clatter (#sound). Default silent, audio loaded on demand.
(function (root) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var DEFAULT_MIN_SECONDS = 45;
  var DEFAULT_MAX_SECONDS = 90;
  var DEFAULT_RARE_CHANCE = 0.05;
  var DEFAULT_CHIME_PAUSE_MS = 250;
  var CHIME_NOTES_HZ = [392.0, 493.88, 587.33, 783.99];
  var IDLE_TRANSCRIPT =
    'PA is silent. Turn on Gate PA or press Play Next for terminal announcements.';
  var ARMED_TRANSCRIPT =
    'PA READY: Click or tap anywhere to start terminal audio.';

  function isAutoplayBlockedError(err) {
    if (!err) {
      return false;
    }
    var name = typeof err.name === 'string' ? err.name : '';
    if (name === 'NotAllowedError') {
      return true;
    }
    var msg = typeof err.message === 'string' ? err.message : String(err);
    return /notallowed|user didn't interact|user gesture|autoplay|play\(\) failed/i.test(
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
    if (/\\/.test(trimmed) || /(^|\/)\.\.(\/|$)/.test(trimmed)) {
      return false;
    }
    if (/[\u0000-\u001f\u007f]/.test(trimmed)) {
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
    if (catalog && catalog.chime && typeof catalog.chime.postPauseMs === 'number') {
      return Math.max(0, Math.min(2000, Math.round(catalog.chime.postPauseMs)));
    }
    if (
      catalog &&
      catalog.playback &&
      typeof catalog.playback.chimePauseMs === 'number'
    ) {
      return Math.max(0, Math.min(2000, Math.round(catalog.playback.chimePauseMs)));
    }
    return DEFAULT_CHIME_PAUSE_MS;
  }

  function computeTranscriptDurationMs(transcript, overrideMs) {
    if (typeof overrideMs === 'number' && overrideMs >= 0) {
      return Math.round(overrideMs);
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
    var deferredItem = null;
    var playbackToken = 0;
    var activeAudio = null;
    var activeAudioCleanup = null;
    var audioContext = null;
    var activeWebNodes = [];
    var chimePauseTimer = null;
    var chimeFallbackTimer = null;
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

    function handleFirstGesture(event) {
      if (state.destroyed || !state.armedForGesture || !state.enabled) {
        disarmFirstGestureUnlock();
        return;
      }
      var target = event && event.target ? event.target : null;
      // If the user's first gesture is directly on Mute / Stop / #sound, do NOT play!
      if (
        isInsideNode(toggleBtn, target) ||
        isInsideNode(stopBtn, target) ||
        (isMuteTarget && isMuteTarget(target))
      ) {
        disarmFirstGestureUnlock();
        return;
      }
      // If clicking Play Next or Flight Call directly, let that button play ONCE cleanly.
      if (isInsideNode(playNextBtn, target) || isInsideNode(playFlightBtn, target)) {
        disarmFirstGestureUnlock();
        state.armedForGesture = false;
        return;
      }
      disarmFirstGestureUnlock();
      state.armedForGesture = false;
      playNow();
    }

    function armFirstGestureUnlock() {
      if (gestureListenersAttached || state.destroyed) {
        return;
      }
      gestureListenersAttached = true;
      document.addEventListener('pointerdown', handleFirstGesture, true);
      document.addEventListener('keydown', handleFirstGesture, true);
    }

    function disarmFirstGestureUnlock() {
      if (!gestureListenersAttached) {
        return;
      }
      gestureListenersAttached = false;
      document.removeEventListener('pointerdown', handleFirstGesture, true);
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
      delayMs = Math.round(delayMs);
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

    function playAudioFile(src, myToken, watchdogMs, onSuccess, onFailure, onAutoplayBlocked) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      if (!isSafeLocalSrc(src)) {
        onFailure();
        return;
      }
      stopActiveAudioElement();
      var el;
      try {
        el = new Audio();
      } catch (_err) {
        onFailure();
        return;
      }
      el.preload = 'auto';
      activeAudio = el;
      state.audioRequestsAttempted += 1;

      var settled = false;
      function cleanup() {
        el.removeEventListener('ended', handleEnded);
        el.removeEventListener('error', handleError);
        if (watchdogTimer !== null) {
          clearTimeout(watchdogTimer);
          watchdogTimer = null;
        }
      }
      function handleEnded() {
        if (settled) {
          return;
        }
        settled = true;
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
        settled = true;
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
          onAutoplayBlocked(err);
          return;
        }
        onFailure();
      }

      activeAudioCleanup = cleanup;
      el.addEventListener('ended', handleEnded);
      el.addEventListener('error', handleError);
      el.src = src;

      if (watchdogMs > 0) {
        watchdogTimer = setTimeout(handleError, watchdogMs);
      }

      try {
        var playPromise = el.play();
        if (playPromise && typeof playPromise.then === 'function') {
          playPromise.then(function () {
            if (myToken !== playbackToken || state.destroyed) {
              try {
                el.pause();
              } catch (_err) {
                // Ignore pause on stale playback.
              }
            }
          }, handleError);
        }
      } catch (err) {
        handleError(err);
      }
    }

    function playSourceList(sources, myToken, watchdogMs, onSuccess, onAllFailed, onAutoplayBlocked) {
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
        playAudioFile(current.src, myToken, watchdogMs, onSuccess, tryNext, onAutoplayBlocked);
      }
      tryNext();
    }

    function playWebAudioChime(myToken, onComplete) {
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

            osc.start(startAt);
            overtone.start(startAt);
            osc.stop(startAt + noteDuration + 0.02);
            overtone.stop(startAt + noteDuration + 0.02);

            activeWebNodes.push(osc, overtone, gain, overtoneGain);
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
        } catch (_err) {
          stopWebAudioNodes();
          onComplete('unavailable');
        }
      }

      if (audioContext.state === 'running') {
        scheduleNotes();
        return;
      }

      var resumeGuard = setTimeout(function () {
        if (!started && myToken === playbackToken && !state.destroyed) {
          started = true;
          onComplete(
            audioContext && audioContext.state === 'suspended'
              ? 'blocked'
              : 'unavailable'
          );
        }
      }, 120);

      try {
        var resumePromise = audioContext.resume();
        if (resumePromise && typeof resumePromise.then === 'function') {
          resumePromise.then(
            function () {
              clearTimeout(resumeGuard);
              scheduleNotes();
            },
            function (err) {
              clearTimeout(resumeGuard);
              if (!started && myToken === playbackToken && !state.destroyed) {
                started = true;
                onComplete(
                  isAutoplayBlockedError(err) ? 'blocked' : 'unavailable'
                );
              }
            }
          );
        } else {
          clearTimeout(resumeGuard);
          scheduleNotes();
        }
      } catch (err) {
        clearTimeout(resumeGuard);
        onComplete(isAutoplayBlockedError(err) ? 'blocked' : 'unavailable');
      }
    }

    function playChimeThenVoice(item, myToken, onAutoplayBlocked) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      state.phase = 'chime';
      render();

      function afterChime(chimeMode) {
        if (myToken !== playbackToken || state.destroyed) {
          return;
        }
        if (onAutoplayBlocked && chimeMode === 'blocked') {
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
          playVoiceOrTranscript(item, myToken, chimeMode, onAutoplayBlocked);
        }, pauseMs);
      }

      var chime = catalog && catalog.chime;
      if (chime && chime.available === true && Array.isArray(chime.sources)) {
        var chimeWatchdogMs = Math.max(3000, (chime.durationMs || 1200) + 2500);
        playSourceList(
          chime.sources,
          myToken,
          chimeWatchdogMs,
          function () {
            afterChime('file');
          },
          function () {
            playWebAudioChime(myToken, afterChime);
          },
          onAutoplayBlocked
        );
        return;
      }
      playWebAudioChime(myToken, afterChime);
    }

    function runTranscriptHold(item, myToken, modeLabel) {
      if (myToken !== playbackToken || state.destroyed) {
        return;
      }
      state.phase = 'transcript';
      state.audioMode = modeLabel;
      render();
      var holdMs = computeTranscriptDurationMs(
        item.transcript,
        transcriptDurationOverride
      );
      transcriptTimer = setTimeout(function () {
        transcriptTimer = null;
        finishPlayback(myToken);
      }, holdMs);
    }

    function playVoiceOrTranscript(item, myToken, chimeMode, onAutoplayBlocked) {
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
              runTranscriptHold(item, myToken, 'unavailable');
            },
            onAutoplayBlocked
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
      runTranscriptHold(item, myToken, fallbackMode);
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

      var onAutoplayBlocked = null;
      if (isAutoAttempt) {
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
        notifyAnnouncementPlayed(item);
      }

      playChimeThenVoice(item, myToken, onAutoplayBlocked);
      if (isAutoAttempt && myToken === playbackToken && !state.armedForGesture) {
        notifyAnnouncementPlayed(item);
      }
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
        clearScheduleTimer();
        cancelActivePlayback();
        notifySpeech(false);
        render();
      } else if (state.enabled && state.armedForGesture) {
        armFirstGestureUnlock();
        render();
      } else if (state.enabled && !state.speaking) {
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
      state.destroyed = true;
      state.enabled = false;
      state.armedForGesture = false;
      disarmFirstGestureUnlock();
      clearScheduleTimer();
      cancelActivePlayback();
      notifySpeech(false);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      if (audioContext && audioContext.state !== 'closed') {
        try {
          audioContext.close();
        } catch (_err) {
          // Ignore close error.
        }
        audioContext = null;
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
    document.addEventListener('visibilitychange', handleVisibilityChange);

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
