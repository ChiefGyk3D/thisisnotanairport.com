/*
 * Apache-2.0 License
 * Standalone privacy-preserving URL fragment sharing module (issue #8).
 *
 * Security and privacy invariants:
 * - Share URLs contain ONLY the canonical allowlisted flight ID fragment.
 * - Never includes passenger nicknames, complaints, baggage weight, reason,
 *   or query parameters.
 * - Unknown, malformed, prototype-key, or XSS fragments fail closed to the
 *   normal board with zero console errors and zero raw hash reflection.
 * - Safe DOM APIs only (createElement and textContent), zero inline styles,
 *   strict CSP safe, zero external requests, zero storage writes, works over
 *   HTTP and file://.
 */
(function (root) {
  'use strict';

  var VERSION = 1;
  var CANONICAL_ORIGIN = 'https://thisisnotanairport.com';
  var MAX_SLUG_LENGTH = 64;
  var SLUG_PATTERN = '^[a-z0-9]+(?:-[a-z0-9]+)*$';
  var SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
  var FLIGHT_PREFIX = 'flight=';
  var SVG_NS = 'http://www.w3.org/2000/svg';
  var COPIED_RESET_MS = 2400;

  var FORBIDDEN_SLUGS = Object.create(null);
  [
    '__proto__',
    'constructor',
    'prototype',
    'tostring',
    'valueof',
    'hasownproperty',
    'isprototypeof',
    'propertyisenumerable',
    'tolocalestring',
    'definegetter',
    'definesetter',
    'lookupgetter',
    'lookupsetter',
  ].forEach(function (key) {
    FORBIDDEN_SLUGS[key] = true;
  });
  Object.freeze(FORBIDDEN_SLUGS);

  var instanceCounter = 0;

  function hasOwn(obj, key) {
    return (
      obj !== null &&
      typeof obj === 'object' &&
      Object.prototype.hasOwnProperty.call(obj, key)
    );
  }

  function isForbiddenSlug(value) {
    return typeof value !== 'string' || FORBIDDEN_SLUGS[value] === true;
  }

  function isValidFlightSlug(value) {
    if (typeof value !== 'string') {
      return false;
    }
    if (value.length === 0 || value.length > MAX_SLUG_LENGTH) {
      return false;
    }
    if (!SLUG_RE.test(value)) {
      return false;
    }
    return !isForbiddenSlug(value);
  }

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

  /**
   * Strictly parse a URL fragment into an allowlisted ASCII flight slug.
   * Accepts ONLY #<slug>, <slug>, or #flight=<slug> where <slug> matches
   * ^[a-z0-9]+(?:-[a-z0-9]+)*$ (max 64 chars) and is not a prototype key.
   * Returns null for empty, malformed, uppercase, query-bearing, or unsafe values.
   */
  function parseFlightFragment(hash) {
    if (typeof hash !== 'string' || hash.length === 0) {
      return null;
    }
    var body = hash.charCodeAt(0) === 35 ? hash.slice(1) : hash;
    if (body.length === 0) {
      return null;
    }
    if (body.indexOf(FLIGHT_PREFIX) === 0) {
      body = body.slice(FLIGHT_PREFIX.length);
    }
    if (!isValidFlightSlug(body)) {
      return null;
    }
    return body;
  }

  function isEmptyFragment(hash) {
    return hash === null || hash === undefined || hash === '' || hash === '#';
  }

  function resolveCleanOrigin(options, win) {
    var candidate = null;
    if (options && typeof options === 'object') {
      if (typeof options.baseUrl === 'string' && options.baseUrl.trim()) {
        candidate = options.baseUrl.trim();
      } else if (typeof options.origin === 'string' && options.origin.trim()) {
        candidate = options.origin.trim();
      } else if (typeof options.canonicalOrigin === 'string' && options.canonicalOrigin.trim()) {
        candidate = options.canonicalOrigin.trim();
      } else if (options.useCurrentOrigin === true) {
        var loc = win && win.location ? win.location : null;
        if (loc && typeof loc.href === 'string') {
          candidate = loc.href;
        }
      }
    }
    if (!candidate) {
      return CANONICAL_ORIGIN;
    }
    try {
      var parsed = new URL(candidate);
      if (
        (parsed.protocol === 'https:' || parsed.protocol === 'http:') &&
        parsed.origin &&
        parsed.origin !== 'null'
      ) {
        return parsed.origin;
      }
    } catch (_err) {
      // Fall back to canonical origin when URL cannot be parsed.
    }
    return CANONICAL_ORIGIN;
  }

  /**
   * Build a canonical privacy-preserving share URL containing ONLY the
   * clean HTTP(S) origin and /#<flightId>. Query parameters, path segments,
   * credentials, and personal options are always excluded.
   */
  function buildCanonicalShareUrl(flightId, options) {
    if (!isValidFlightSlug(flightId)) {
      return null;
    }
    var win =
      options && options.windowRef
        ? options.windowRef
        : typeof window !== 'undefined'
          ? window
          : root;
    var origin = resolveCleanOrigin(options, win);
    return origin + '/#' + flightId;
  }

  function lookupInCollection(collection, slug) {
    if (!collection || !isValidFlightSlug(slug)) {
      return null;
    }
    if (typeof collection === 'function') {
      try {
        var found = collection(slug);
        return found && typeof found === 'object' ? found : null;
      } catch (_err) {
        return null;
      }
    }
    if (typeof Map === 'function' && collection instanceof Map) {
      if (collection.has(slug)) {
        var entry = collection.get(slug);
        return entry && typeof entry === 'object' ? entry : null;
      }
      return null;
    }
    if (Array.isArray(collection)) {
      for (var i = 0; i < collection.length; i += 1) {
        var item = collection[i];
        if (item && typeof item === 'object' && hasOwn(item, 'id') && item.id === slug) {
          return item;
        }
      }
      return null;
    }
    if (typeof collection === 'object') {
      if (hasOwn(collection, slug)) {
        var record = collection[slug];
        if (record && typeof record === 'object') {
          return record;
        }
      }
    }
    return null;
  }

  function resolveWithSource(slug, resolvers) {
    if (resolvers === undefined) {
      if (root && typeof root === 'object') {
        if (root.FLIGHTS_BY_ID) {
          var globalFlight = lookupInCollection(root.FLIGHTS_BY_ID, slug);
          if (globalFlight) {
            return { flight: globalFlight, source: 'global:FLIGHTS_BY_ID' };
          }
        }
        if (root.IDGAFSeasonal && typeof root.IDGAFSeasonal.findFlightById === 'function') {
          var seasonalFlight = lookupInCollection(root.IDGAFSeasonal.findFlightById, slug);
          if (seasonalFlight) {
            return { flight: seasonalFlight, source: 'global:IDGAFSeasonal' };
          }
        }
      }
      return null;
    }

    if (resolvers === null) {
      return null;
    }

    if (typeof resolvers === 'function') {
      var direct = lookupInCollection(resolvers, slug);
      return direct ? { flight: direct, source: 'resolver' } : null;
    }

    if (typeof Map === 'function' && resolvers instanceof Map) {
      var mapped = lookupInCollection(resolvers, slug);
      return mapped ? { flight: mapped, source: 'map' } : null;
    }

    if (Array.isArray(resolvers)) {
      for (var i = 0; i < resolvers.length; i += 1) {
        var entry = resolvers[i];
        if (!entry) {
          continue;
        }
        if (typeof entry === 'object' && hasOwn(entry, 'id') && entry.id === slug) {
          return { flight: entry, source: 'list' };
        }
        var resolved = resolveWithSource(slug, entry);
        if (resolved) {
          return resolved;
        }
      }
      return null;
    }

    if (typeof resolvers === 'object') {
      var configKeys = [
        ['resolveFlight', 'resolveFlight'],
        ['resolve', 'resolve'],
        ['resolvers', 'resolvers'],
        ['flightsById', 'flightsById'],
        ['seasonalById', 'seasonalById'],
        ['seasonalFlightsById', 'seasonalFlightsById'],
        ['companionById', 'companionById'],
        ['companionFlightsById', 'companionFlightsById'],
        ['flights', 'flights'],
      ];
      var hasConfigKey = false;
      for (var k = 0; k < configKeys.length; k += 1) {
        var propName = configKeys[k][0];
        if (hasOwn(resolvers, propName)) {
          hasConfigKey = true;
          var subResult = resolveWithSource(slug, resolvers[propName]);
          if (subResult) {
            return { flight: subResult.flight, source: configKeys[k][1] };
          }
        }
      }
      if (hasOwn(resolvers, 'schedule') && resolvers.schedule && typeof resolvers.schedule === 'object') {
        hasConfigKey = true;
        var sched = resolvers.schedule;
        var sections = ['departures', 'arrivals'];
        for (var s = 0; s < sections.length; s += 1) {
          if (hasOwn(sched, sections[s]) && Array.isArray(sched[sections[s]])) {
            var schedFlight = lookupInCollection(sched[sections[s]], slug);
            if (schedFlight) {
              return { flight: schedFlight, source: 'schedule:' + sections[s] };
            }
          }
        }
      }
      if (!hasConfigKey) {
        var mapFlight = lookupInCollection(resolvers, slug);
        if (mapFlight) {
          return { flight: mapFlight, source: 'map' };
        }
      }
    }

    return null;
  }

  /**
   * Parse a hash fragment and resolve it against allowlisted flight resolvers.
   * Never echoes untrusted raw hash strings in the returned object.
   */
  function resolveFlightFromHash(hash, resolvers, options) {
    if (isEmptyFragment(hash)) {
      return Object.freeze({
        status: 'empty',
        ok: false,
        flightId: null,
        flight: null,
        source: null,
        canonicalUrl: null,
      });
    }

    var slug = parseFlightFragment(hash);
    if (!slug) {
      return Object.freeze({
        status: 'invalid',
        ok: false,
        flightId: null,
        flight: null,
        source: null,
        canonicalUrl: null,
      });
    }

    var match = resolveWithSource(slug, resolvers);
    if (!match) {
      return Object.freeze({
        status: 'unknown',
        ok: false,
        flightId: null,
        flight: null,
        source: null,
        canonicalUrl: null,
      });
    }

    return Object.freeze({
      status: 'resolved',
      ok: true,
      flightId: slug,
      flight: match.flight,
      source: match.source,
      canonicalUrl: buildCanonicalShareUrl(slug, options),
    });
  }

  function selectInputValue(inputEl, text) {
    if (!inputEl) {
      return;
    }
    inputEl.value = text;
    try {
      try {
        inputEl.focus({ preventScroll: true });
      } catch (_focusErr) {
        inputEl.focus();
      }
      inputEl.select();
      if (typeof inputEl.setSelectionRange === 'function') {
        inputEl.setSelectionRange(0, text.length);
      }
    } catch (_err) {
      // Ignore selection errors in detached or hidden contexts.
    }
  }

  function tryExecCommandCopy(doc) {
    if (!doc || typeof doc.execCommand !== 'function') {
      return false;
    }
    try {
      return doc.execCommand('copy') === true;
    } catch (_err) {
      return false;
    }
  }

  /**
   * Copy a canonical flight link to the clipboard using navigator.clipboard.writeText,
   * with a graceful read-only text-input copy fallback when clipboard access is
   * blocked or unavailable.
   */
  function copyFlightLink(flightId, options) {
    var opts = options && typeof options === 'object' ? options : {};
    var url = buildCanonicalShareUrl(flightId, opts);
    if (!url) {
      return Promise.resolve(
        Object.freeze({
          ok: false,
          method: 'none',
          url: null,
          message: 'No valid flight selected to share.',
        })
      );
    }

    var win = opts.windowRef || (typeof window !== 'undefined' ? window : root);
    var doc = opts.documentRef || (typeof document !== 'undefined' ? document : null);
    var nav = win && win.navigator ? win.navigator : null;

    var runFallback = function () {
      var fallbackInput = opts.fallbackInput || null;
      if (fallbackInput) {
        if (typeof opts.onFallback === 'function') {
          try {
            opts.onFallback(url);
          } catch (_err) {
            // Keep copy flow resilient to observer errors.
          }
        }
        selectInputValue(fallbackInput, url);
        var copiedWithFallback =
          opts.allowExecCommandFallback !== false && tryExecCommandCopy(doc);
        if (copiedWithFallback) {
          return Object.freeze({
            ok: true,
            method: 'fallback',
            url: url,
            message: 'Flight link copied using the manual link box.',
          });
        }
        return Object.freeze({
          ok: false,
          method: 'manual',
          url: url,
          message: 'Clipboard access is unavailable. Copy the selected link below.',
        });
      }

      if (doc && doc.body && opts.allowExecCommandFallback !== false) {
        var tempInput = doc.createElement('input');
        tempInput.type = 'text';
        tempInput.readOnly = true;
        tempInput.className = 'share-sr-input';
        tempInput.setAttribute('aria-hidden', 'true');
        tempInput.tabIndex = -1;
        tempInput.value = url;
        doc.body.appendChild(tempInput);
        var tempCopied = false;
        try {
          selectInputValue(tempInput, url);
          tempCopied = tryExecCommandCopy(doc);
        } finally {
          if (tempInput.parentNode) {
            tempInput.parentNode.removeChild(tempInput);
          }
        }
        if (tempCopied) {
          return Object.freeze({
            ok: true,
            method: 'fallback',
            url: url,
            message: 'Flight link copied to clipboard.',
          });
        }
      }

      return Object.freeze({
        ok: false,
        method: 'manual',
        url: url,
        message: 'Clipboard access is unavailable. Copy this link manually.',
      });
    };

    if (nav && nav.clipboard && typeof nav.clipboard.writeText === 'function') {
      try {
        var writeResult = nav.clipboard.writeText(url);
        return Promise.resolve(writeResult).then(
          function () {
            return Object.freeze({
              ok: true,
              method: 'clipboard',
              url: url,
              message: 'Flight link copied to clipboard.',
            });
          },
          function () {
            return runFallback();
          }
        );
      } catch (_err) {
        return Promise.resolve(runFallback());
      }
    }

    return Promise.resolve(runFallback());
  }

  function createLinkIcon(doc) {
    var svg = doc.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('class', 'share-icon');

    var pathA = doc.createElementNS(SVG_NS, 'path');
    pathA.setAttribute('d', 'M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71');
    var pathB = doc.createElementNS(SVG_NS, 'path');
    pathB.setAttribute('d', 'M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71');
    svg.appendChild(pathA);
    svg.appendChild(pathB);
    return svg;
  }

  /**
   * Mount the standalone share widget and hash navigation controller into containerEl.
   */
  function mount(containerEl, options) {
    if (!containerEl || typeof containerEl.appendChild !== 'function') {
      throw new TypeError('IDGAFShare.mount requires a valid DOM container element.');
    }

    var opts = options && typeof options === 'object' ? options : {};
    var doc = opts.documentRef || containerEl.ownerDocument || document;
    var win = opts.windowRef || (doc && doc.defaultView) || window;
    var getCurrentFlightId =
      typeof opts.getCurrentFlightId === 'function' ? opts.getCurrentFlightId : null;
    var hasResolveFlight = hasOwn(opts, 'resolveFlight') && opts.resolveFlight !== undefined;
    var resolveFlight = hasResolveFlight ? opts.resolveFlight : undefined;
    var onFlightResolved =
      typeof opts.onFlightResolved === 'function' ? opts.onFlightResolved : null;
    var onInvalidFragment =
      typeof opts.onInvalidFragment === 'function' ? opts.onInvalidFragment : null;
    var syncHash = opts.syncHash !== false;
    var buttonLabel =
      typeof opts.buttonLabel === 'string' && opts.buttonLabel.trim()
        ? opts.buttonLabel.trim()
        : 'Copy flight link';
    var urlOptions = {
      baseUrl: opts.baseUrl,
      origin: opts.origin,
      canonicalOrigin: opts.canonicalOrigin,
      useCurrentOrigin: opts.useCurrentOrigin === true,
      windowRef: win,
    };

    instanceCounter += 1;
    var fallbackInputId = 'share-fallback-input-' + String(instanceCounter);

    var state = {
      activeFlightId: null,
      lastStatus: 'empty',
      lastShareUrl: null,
      lastCopyMethod: null,
      fallbackVisible: false,
      destroyed: false,
    };

    var pendingProgrammaticHash = null;
    var copiedTimer = null;

    // Build accessible DOM with safe APIs only.
    containerEl.replaceChildren();

    var wrapper = doc.createElement('div');
    wrapper.className = 'share-widget' + (opts.compact ? ' share-widget-compact' : '');
    wrapper.setAttribute('role', 'region');
    wrapper.setAttribute('aria-label', 'Share flight link');

    var actionsRow = doc.createElement('div');
    actionsRow.className = 'share-actions';

    var copyBtn = doc.createElement('button');
    copyBtn.type = 'button';
    copyBtn.className = 'share-copy-btn';
    copyBtn.appendChild(createLinkIcon(doc));
    var copyBtnLabel = doc.createElement('span');
    copyBtnLabel.className = 'share-copy-label';
    copyBtnLabel.textContent = buttonLabel;
    copyBtn.appendChild(copyBtnLabel);
    actionsRow.appendChild(copyBtn);

    var privacyNote = doc.createElement('span');
    privacyNote.className = 'share-privacy-note';
    privacyNote.textContent = 'Shares only the flight ID. No passenger data.';
    actionsRow.appendChild(privacyNote);

    wrapper.appendChild(actionsRow);

    var statusEl = doc.createElement('p');
    statusEl.className = 'share-status';
    statusEl.setAttribute('role', 'status');
    statusEl.setAttribute('aria-live', 'polite');
    statusEl.setAttribute('aria-atomic', 'true');
    wrapper.appendChild(statusEl);

    var fallbackBox = doc.createElement('div');
    fallbackBox.className = 'share-fallback';
    fallbackBox.hidden = true;

    var fallbackLabel = doc.createElement('label');
    fallbackLabel.className = 'share-fallback-label';
    fallbackLabel.setAttribute('for', fallbackInputId);
    fallbackLabel.textContent = 'Copy this flight link manually:';
    fallbackBox.appendChild(fallbackLabel);

    var fallbackRow = doc.createElement('div');
    fallbackRow.className = 'share-fallback-row';

    var fallbackInput = doc.createElement('input');
    fallbackInput.type = 'text';
    fallbackInput.id = fallbackInputId;
    fallbackInput.className = 'share-fallback-input';
    fallbackInput.readOnly = true;
    fallbackInput.setAttribute('aria-label', 'Canonical flight link');
    fallbackInput.setAttribute('spellcheck', 'false');
    fallbackInput.setAttribute('autocomplete', 'off');
    fallbackRow.appendChild(fallbackInput);

    var selectBtn = doc.createElement('button');
    selectBtn.type = 'button';
    selectBtn.className = 'share-select-btn';
    selectBtn.textContent = 'Select link';
    fallbackRow.appendChild(selectBtn);

    fallbackBox.appendChild(fallbackRow);
    wrapper.appendChild(fallbackBox);

    containerEl.appendChild(wrapper);

    function setStatusMessage(message, kind) {
      statusEl.textContent = message || '';
      statusEl.classList.remove('is-success', 'is-warning');
      if (kind === 'success') {
        statusEl.classList.add('is-success');
      } else if (kind === 'warning') {
        statusEl.classList.add('is-warning');
      }
    }

    function showFallback(url) {
      fallbackInput.value = url;
      fallbackBox.hidden = false;
      fallbackBox.classList.add('is-visible');
      state.fallbackVisible = true;
    }

    function hideFallback() {
      fallbackInput.value = '';
      fallbackBox.hidden = true;
      fallbackBox.classList.remove('is-visible');
      state.fallbackVisible = false;
    }

    function flashCopiedButton() {
      if (copiedTimer !== null) {
        win.clearTimeout(copiedTimer);
        copiedTimer = null;
      }
      copyBtn.classList.add('is-copied');
      copiedTimer = win.setTimeout(function () {
        copiedTimer = null;
        if (!state.destroyed) {
          copyBtn.classList.remove('is-copied');
        }
      }, COPIED_RESET_MS);
    }

    function safeReplaceHash(newHash) {
      if (!win || !win.location) {
        return;
      }
      if (win.history && typeof win.history.replaceState === 'function') {
        try {
          var target = newHash
            ? newHash
            : (win.location.pathname || '') + (win.location.search || '');
          win.history.replaceState(null, '', target);
          return;
        } catch (_err) {
          // On file:// or restricted origins, fall back gracefully without console noise.
        }
      }
      if (newHash && win.location.hash !== newHash) {
        pendingProgrammaticHash = newHash;
        win.location.hash = newHash;
      }
    }

    function syncFromLocation() {
      if (state.destroyed) {
        return Object.freeze({
          status: 'empty',
          ok: false,
          flightId: null,
          flight: null,
          source: null,
          canonicalUrl: null,
        });
      }

      var rawHash = win && win.location ? win.location.hash : '';
      var result = resolveFlightFromHash(rawHash, resolveFlight, urlOptions);

      if (result.status === 'resolved') {
        state.activeFlightId = result.flightId;
        state.lastStatus = 'resolved';
        state.lastShareUrl = result.canonicalUrl;

        var canonicalHash = '#' + result.flightId;
        if (syncHash && rawHash !== canonicalHash) {
          safeReplaceHash(canonicalHash);
        }

        if (onFlightResolved) {
          try {
            onFlightResolved(result.flight, result);
          } catch (_err) {
            // Do not break navigation if host callback fails.
          }
        }
        return result;
      }

      state.activeFlightId = null;
      state.lastStatus = result.status;
      state.lastShareUrl = null;

      if (result.status === 'invalid' || result.status === 'unknown') {
        if (onInvalidFragment) {
          try {
            onInvalidFragment(result);
          } catch (_err) {
            // Keep fail-closed fallback quiet.
          }
        }
      }

      return result;
    }

    function setFlightHash(flightId, setOptions) {
      if (state.destroyed) {
        return false;
      }
      var sOpts = setOptions && typeof setOptions === 'object' ? setOptions : {};

      if (flightId === null || flightId === undefined || flightId === '') {
        state.activeFlightId = null;
        state.lastStatus = 'empty';
        state.lastShareUrl = null;
        if (syncHash && win && win.location && win.location.hash) {
          safeReplaceHash('');
        }
        return true;
      }

      if (!isValidFlightSlug(flightId)) {
        return false;
      }

      if (hasResolveFlight && sOpts.allowUnresolved !== true) {
        var check = resolveFlightFromHash('#' + flightId, resolveFlight, urlOptions);
        if (!check.ok) {
          return false;
        }
      }

      state.activeFlightId = flightId;
      state.lastStatus = 'resolved';
      state.lastShareUrl = buildCanonicalShareUrl(flightId, urlOptions);

      if (syncHash && win && win.location) {
        var nextHash = '#' + flightId;
        if (win.location.hash !== nextHash) {
          if (sOpts.replace === true) {
            safeReplaceHash(nextHash);
          } else {
            pendingProgrammaticHash = nextHash;
            win.location.hash = nextHash;
          }
        }
      }

      return true;
    }

    function resolveCandidateFlightId() {
      var candidate = null;
      if (getCurrentFlightId) {
        try {
          candidate = getCurrentFlightId();
        } catch (_err) {
          candidate = null;
        }
      }
      if (!candidate) {
        candidate = state.activeFlightId;
      }
      if (!isValidFlightSlug(candidate)) {
        return null;
      }
      if (hasResolveFlight) {
        var check = resolveFlightFromHash('#' + candidate, resolveFlight, urlOptions);
        if (!check.ok) {
          return null;
        }
      }
      return candidate;
    }

    function copyCurrentLink() {
      if (state.destroyed) {
        return Promise.resolve(
          Object.freeze({
            ok: false,
            method: 'none',
            url: null,
            message: 'Share control is inactive.',
          })
        );
      }

      var flightId = resolveCandidateFlightId();
      if (!flightId) {
        hideFallback();
        state.lastCopyMethod = 'none';
        var noFlightMsg = 'Select a valid flight before copying a link.';
        setStatusMessage(noFlightMsg, 'warning');
        return Promise.resolve(
          Object.freeze({
            ok: false,
            method: 'none',
            url: null,
            message: noFlightMsg,
          })
        );
      }

      return copyFlightLink(flightId, {
        baseUrl: urlOptions.baseUrl,
        origin: urlOptions.origin,
        canonicalOrigin: urlOptions.canonicalOrigin,
        useCurrentOrigin: urlOptions.useCurrentOrigin,
        windowRef: win,
        documentRef: doc,
        fallbackInput: fallbackInput,
        onFallback: showFallback,
      }).then(function (result) {
        if (state.destroyed) {
          return result;
        }
        state.lastShareUrl = result.url;
        state.lastCopyMethod = result.method;

        if (result.method === 'clipboard') {
          hideFallback();
          flashCopiedButton();
          setStatusMessage(result.message, 'success');
        } else if (result.method === 'fallback') {
          showFallback(result.url);
          selectInputValue(fallbackInput, result.url);
          flashCopiedButton();
          setStatusMessage(result.message, 'success');
        } else if (result.method === 'manual') {
          showFallback(result.url);
          selectInputValue(fallbackInput, result.url);
          setStatusMessage(result.message, 'warning');
        } else {
          hideFallback();
          setStatusMessage(result.message, 'warning');
        }
        return result;
      });
    }

    function handleHashChange() {
      if (state.destroyed) {
        return;
      }
      var currentHash = win && win.location ? win.location.hash : '';
      if (pendingProgrammaticHash !== null && currentHash === pendingProgrammaticHash) {
        pendingProgrammaticHash = null;
        return;
      }
      pendingProgrammaticHash = null;
      syncFromLocation();
    }

    function handleCopyClick() {
      copyCurrentLink();
    }

    function handleSelectClick() {
      if (state.destroyed || !fallbackInput.value) {
        return;
      }
      selectInputValue(fallbackInput, fallbackInput.value);
      setStatusMessage('Flight link selected. Press Ctrl+C or Cmd+C to copy.', 'success');
    }

    copyBtn.addEventListener('click', handleCopyClick);
    selectBtn.addEventListener('click', handleSelectClick);
    if (win && typeof win.addEventListener === 'function') {
      win.addEventListener('hashchange', handleHashChange);
    }

    if (opts.autoSync !== false) {
      syncFromLocation();
    }

    function getState() {
      return Object.freeze({
        activeFlightId: state.activeFlightId,
        lastStatus: state.lastStatus,
        lastShareUrl: state.lastShareUrl,
        lastCopyMethod: state.lastCopyMethod,
        fallbackVisible: state.fallbackVisible,
        destroyed: state.destroyed,
      });
    }

    function destroy() {
      if (state.destroyed) {
        return;
      }
      state.destroyed = true;
      if (copiedTimer !== null) {
        win.clearTimeout(copiedTimer);
        copiedTimer = null;
      }
      copyBtn.removeEventListener('click', handleCopyClick);
      selectBtn.removeEventListener('click', handleSelectClick);
      if (win && typeof win.removeEventListener === 'function') {
        win.removeEventListener('hashchange', handleHashChange);
      }
      containerEl.replaceChildren();
    }

    return Object.freeze({
      syncFromLocation: syncFromLocation,
      setFlightHash: setFlightHash,
      copyCurrentLink: copyCurrentLink,
      getState: getState,
      destroy: destroy,
    });
  }

  var IDGAFShare = deepFreeze({
    VERSION: VERSION,
    CANONICAL_ORIGIN: CANONICAL_ORIGIN,
    MAX_SLUG_LENGTH: MAX_SLUG_LENGTH,
    SLUG_PATTERN: SLUG_PATTERN,
    parseFlightFragment: parseFlightFragment,
    buildCanonicalShareUrl: buildCanonicalShareUrl,
    resolveFlightFromHash: resolveFlightFromHash,
    copyFlightLink: copyFlightLink,
    mount: mount,
  });

  if (root && typeof root === 'object') {
    root.IDGAFShare = IDGAFShare;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = IDGAFShare;
  }
})(typeof window !== 'undefined' ? window : globalThis);
