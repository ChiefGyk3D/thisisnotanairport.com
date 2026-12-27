(function (global) {
  'use strict';

  var DEFAULT_LOAD_TIMEOUT_MS = 8000;
  var MIN_LOAD_TIMEOUT_MS = 500;
  var MAX_LOAD_TIMEOUT_MS = 30000;
  var MAX_PATH_LENGTH = 128;
  var MAX_HASH_LENGTH = 64;

  var SAFE_FILENAME_RE = /^[a-z0-9][a-z0-9._-]*\.(js|css)$/;
  var SAFE_BASE_PATH_RE = /^(?:[a-zA-Z0-9_-]+\/)*$/;
  var CONTROL_OR_SPACE_RE = /[\u0000-\u0020\u007f]/;

  var RAW_SECTIONS = [
    {
      id: 'departures',
      code: 'DEP',
      label: 'Departures',
      title: 'Terminal Board',
      description: 'Live departures board and Economy Minus boarding pass terminal.',
      kind: 'board',
      issue: 20,
      script: null,
      style: null,
      globalName: null,
      href: null,
    },
    {
      id: 'arrivals',
      code: 'ARR',
      label: 'Arrivals',
      title: 'Arrivals Board',
      description: 'Returning passengers who swore they were never coming back.',
      kind: 'module',
      issue: 10,
      script: 'arrivals.js',
      style: 'arrivals.css',
      globalName: 'IDGAFArrivals',
      href: null,
    },
    {
      id: 'checkin',
      code: 'CHK',
      label: 'Check-In',
      title: 'Check-In Desk',
      description: 'Explain your departure and claim your middle seat in Economy Minus.',
      kind: 'module',
      issue: 13,
      script: 'checkin.js',
      style: 'checkin.css',
      globalName: 'IDGAFCheckin',
      href: null,
    },
    {
      id: 'tsa',
      code: 'TSA',
      label: 'TSA Security',
      title: 'Transportation Shitposting Administration',
      description: 'Carry-on contraband screening and mandatory secondary inspection.',
      kind: 'module',
      issue: 21,
      script: 'tsa.js',
      style: 'tsa.css',
      globalName: 'IDGAFTSA',
      href: null,
    },
    {
      id: 'lostfound',
      code: 'BAG',
      label: 'Lost & Found',
      title: 'Baggage Claim & Lost & Found',
      description: 'Emotional baggage carousel and unclaimed common sense inventory.',
      kind: 'module',
      issue: 22,
      script: 'lostfound.js',
      style: 'lostfound.css',
      globalName: 'IDGAFLostFound',
      href: null,
    },
    {
      id: 'complaints',
      code: 'SHR',
      label: 'Complaints',
      title: 'Complaint Shredder',
      description: 'Submit customer feedback directly into the local paper shredder.',
      kind: 'module',
      issue: 23,
      script: 'complaints.js',
      style: 'complaints.css',
      globalName: 'IDGAFComplaints',
      href: null,
    },
    {
      id: 'sponsors',
      code: 'SPN',
      label: 'Sponsors',
      title: 'Parody Sponsors',
      description: 'Fictional terminal wall posters with zero tracking.',
      kind: 'module',
      issue: 24,
      script: 'sponsors.js',
      style: 'sponsors.css',
      globalName: 'IDGAFSponsors',
      href: null,
    },
    {
      id: 'rewards',
      code: 'FFR',
      label: 'Rewards',
      title: 'Frequent Fucker Rewards',
      description: 'Local-only loyalty milestones with zero actual benefits.',
      kind: 'module',
      issue: 25,
      script: 'rewards.js',
      style: 'rewards.css',
      globalName: 'IDGAFRewards',
      href: null,
    },
    {
      id: 'about',
      code: 'INF',
      label: 'About',
      title: 'About This Terminal',
      description: 'Terminal facts, zero-tracking privacy policy, and licensing.',
      kind: 'link',
      issue: 20,
      script: null,
      style: null,
      globalName: null,
      href: 'about.html',
    },
  ];

  var SECTIONS = Object.freeze(
    RAW_SECTIONS.map(function (entry) {
      return Object.freeze({
        id: entry.id,
        code: entry.code,
        label: entry.label,
        title: entry.title,
        description: entry.description,
        kind: entry.kind,
        issue: entry.issue,
        script: entry.script,
        style: entry.style,
        globalName: entry.globalName,
        href: entry.href,
      });
    })
  );

  var SECTIONS_BY_ID = Object.create(null);
  var SECTION_ALIASES = Object.freeze({
    ads: 'sponsors',
  });
  var ALLOWED_ASSETS = Object.create(null);
  var ALLOWED_LINKS = Object.create(null);

  SECTIONS.forEach(function (sec) {
    SECTIONS_BY_ID[sec.id] = sec;
    if (sec.script) {
      ALLOWED_ASSETS[sec.script] = 'js';
    }
    if (sec.style) {
      ALLOWED_ASSETS[sec.style] = 'css';
    }
    if (sec.href) {
      ALLOWED_LINKS[sec.href] = true;
    }
  });

  var DEFAULT_AVAILABLE_SECTIONS = Object.freeze(['departures', 'about']);
  var ACTIVE_INSTANCES = new WeakMap();
  var DOC_ASSET_CACHES = new WeakMap();

  function getDocCache(doc) {
    var cache = DOC_ASSET_CACHES.get(doc);
    if (!cache) {
      cache = {
        loadedStyles: new Set(),
        inFlightStyles: new Map(),
        loadedScripts: new Set(),
        inFlightScripts: new Map(),
      };
      DOC_ASSET_CACHES.set(doc, cache);
    }
    return cache;
  }

  function validateBasePath(rawBasePath) {
    if (rawBasePath === undefined || rawBasePath === null || rawBasePath === '') {
      return '';
    }
    if (typeof rawBasePath !== 'string' || rawBasePath.length > MAX_PATH_LENGTH) {
      return null;
    }
    if (CONTROL_OR_SPACE_RE.test(rawBasePath)) {
      return null;
    }
    if (
      rawBasePath.indexOf('..') !== -1 ||
      rawBasePath.indexOf('\\') !== -1 ||
      rawBasePath.indexOf(':') !== -1 ||
      rawBasePath.indexOf('?') !== -1 ||
      rawBasePath.indexOf('#') !== -1 ||
      rawBasePath.indexOf('//') !== -1 ||
      rawBasePath.charAt(0) === '/'
    ) {
      return null;
    }
    var cleaned = rawBasePath;
    if (cleaned.slice(0, 2) === './') {
      cleaned = cleaned.slice(2);
    }
    if (cleaned === '' || cleaned === '.') {
      return '';
    }
    if (cleaned.charAt(cleaned.length - 1) !== '/') {
      cleaned = cleaned + '/';
    }
    if (!SAFE_BASE_PATH_RE.test(cleaned)) {
      return null;
    }
    return cleaned;
  }

  function validateAssetPath(rawPath, expectedExt) {
    if (typeof rawPath !== 'string' || rawPath.length === 0 || rawPath.length > MAX_PATH_LENGTH) {
      return null;
    }
    if (CONTROL_OR_SPACE_RE.test(rawPath)) {
      return null;
    }
    if (
      rawPath.indexOf('..') !== -1 ||
      rawPath.indexOf('\\') !== -1 ||
      rawPath.indexOf(':') !== -1 ||
      rawPath.indexOf('?') !== -1 ||
      rawPath.indexOf('#') !== -1 ||
      rawPath.indexOf('//') !== -1 ||
      rawPath.charAt(0) === '/'
    ) {
      return null;
    }
    var cleaned = rawPath;
    if (cleaned.slice(0, 2) === './') {
      cleaned = cleaned.slice(2);
    }
    if (cleaned.indexOf('/') !== -1) {
      return null;
    }
    if (!SAFE_FILENAME_RE.test(cleaned)) {
      return null;
    }
    var allowedExt = ALLOWED_ASSETS[cleaned];
    if (!allowedExt) {
      return null;
    }
    if (expectedExt !== undefined && expectedExt !== null && allowedExt !== expectedExt) {
      return null;
    }
    return cleaned;
  }

  function validateLinkHref(rawHref) {
    if (typeof rawHref !== 'string' || !ALLOWED_LINKS[rawHref]) {
      return null;
    }
    return rawHref;
  }

  function resolveSafeAssetPath(rawFilename, expectedExt, basePath, win) {
    var safeFile = validateAssetPath(rawFilename, expectedExt);
    var safeBase = validateBasePath(basePath);
    if (!safeFile || safeBase === null) {
      return null;
    }
    var relPath = safeBase + safeFile;
    if (win && win.location && typeof win.location.href === 'string') {
      try {
        var proto = win.location.protocol;
        var resolved = new URL(relPath, win.location.href);
        if (proto === 'http:' || proto === 'https:') {
          if (resolved.origin !== win.location.origin) {
            return null;
          }
          if (resolved.protocol !== 'http:' && resolved.protocol !== 'https:') {
            return null;
          }
        } else if (proto === 'file:') {
          if (resolved.protocol !== 'file:') {
            return null;
          }
        } else {
          return null;
        }
      } catch (_err) {
        return null;
      }
    }
    return relPath;
  }

  function normalizeSectionId(raw) {
    if (typeof raw !== 'string') {
      return null;
    }
    var trimmed = raw.trim();
    if (trimmed.length === 0 || trimmed.length > MAX_HASH_LENGTH) {
      return null;
    }
    if (trimmed.charAt(0) === '#') {
      trimmed = trimmed.slice(1).trim();
    }
    if (trimmed.slice(0, 8).toLowerCase() === 'section=') {
      trimmed = trimmed.slice(8).trim();
    }
    if (trimmed.length === 0 || trimmed.length > 32) {
      return null;
    }
    var lowered = trimmed.toLowerCase();
    if (Object.prototype.hasOwnProperty.call(SECTION_ALIASES, lowered)) {
      lowered = SECTION_ALIASES[lowered];
    }
    if (!SECTIONS_BY_ID[lowered]) {
      return null;
    }
    return lowered;
  }

  function getSection(rawId) {
    var id = normalizeSectionId(rawId);
    return id ? SECTIONS_BY_ID[id] : null;
  }

  function resolveAvailableSections(rawAvailable) {
    var enabled = Object.create(null);

    if (rawAvailable === undefined || rawAvailable === null) {
      DEFAULT_AVAILABLE_SECTIONS.forEach(function (id) {
        enabled[id] = true;
      });
    } else if (Array.isArray(rawAvailable)) {
      rawAvailable.forEach(function (entry) {
        var id = normalizeSectionId(entry);
        if (id) {
          enabled[id] = true;
        }
      });
    } else if (typeof Set !== 'undefined' && rawAvailable instanceof Set) {
      rawAvailable.forEach(function (entry) {
        var id = normalizeSectionId(entry);
        if (id) {
          enabled[id] = true;
        }
      });
    } else if (typeof rawAvailable === 'object') {
      SECTIONS.forEach(function (sec) {
        if (Object.prototype.hasOwnProperty.call(rawAvailable, sec.id) && rawAvailable[sec.id] === true) {
          enabled[sec.id] = true;
        }
      });
    }

    var ordered = [];
    SECTIONS.forEach(function (sec) {
      if (enabled[sec.id]) {
        ordered.push(sec.id);
      }
    });

    if (ordered.length === 0) {
      ordered.push('departures');
    } else if (!enabled.departures) {
      var hasModule = ordered.some(function (id) {
        return SECTIONS_BY_ID[id].kind === 'module';
      });
      if (hasModule) {
        ordered.unshift('departures');
      }
    }

    return Object.freeze(ordered);
  }

  function clampTimeoutMs(rawMs) {
    if (typeof rawMs !== 'number' || !isFinite(rawMs)) {
      return DEFAULT_LOAD_TIMEOUT_MS;
    }
    if (rawMs < MIN_LOAD_TIMEOUT_MS) {
      return MIN_LOAD_TIMEOUT_MS;
    }
    if (rawMs > MAX_LOAD_TIMEOUT_MS) {
      return MAX_LOAD_TIMEOUT_MS;
    }
    return Math.floor(rawMs);
  }

  function hasExistingStylesheet(doc, relPath) {
    var links = doc.querySelectorAll('link[rel="stylesheet"]');
    for (var i = 0; i < links.length; i += 1) {
      if (links[i].getAttribute('href') === relPath) {
        return true;
      }
    }
    return false;
  }

  function loadStylesheet(doc, win, rawFilename, basePath, timeoutMs) {
    var relPath = resolveSafeAssetPath(rawFilename, 'css', basePath, win);
    if (!relPath) {
      return Promise.reject(new Error('Rejected unsafe stylesheet path'));
    }

    var cache = getDocCache(doc);
    if (cache.loadedStyles.has(relPath) || hasExistingStylesheet(doc, relPath)) {
      cache.loadedStyles.add(relPath);
      return Promise.resolve(relPath);
    }

    var existingPromise = cache.inFlightStyles.get(relPath);
    if (existingPromise) {
      return existingPromise;
    }

    var promise = new Promise(function (resolve, reject) {
      var head = doc.head || doc.documentElement;
      if (!head) {
        reject(new Error('Document head unavailable'));
        return;
      }

      var link = doc.createElement('link');
      link.rel = 'stylesheet';
      link.href = relPath;
      link.setAttribute('data-nav-asset', relPath);

      var settled = false;
      var timerId = null;

      function cleanup() {
        link.removeEventListener('load', onLoad);
        link.removeEventListener('error', onError);
        if (timerId !== null) {
          win.clearTimeout(timerId);
          timerId = null;
        }
        cache.inFlightStyles.delete(relPath);
      }

      function onLoad() {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        cache.loadedStyles.add(relPath);
        resolve(relPath);
      }

      function onError() {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if (link.parentNode) {
          link.parentNode.removeChild(link);
        }
        reject(new Error('Failed to load stylesheet'));
      }

      link.addEventListener('load', onLoad);
      link.addEventListener('error', onError);
      timerId = win.setTimeout(function () {
        onError();
      }, timeoutMs);

      head.appendChild(link);
    });

    cache.inFlightStyles.set(relPath, promise);
    return promise;
  }

  function getMountedModule(win, globalName) {
    if (!win || !globalName) {
      return null;
    }
    var candidate = win[globalName];
    if (candidate && typeof candidate.mount === 'function') {
      return candidate;
    }
    return null;
  }

  function loadScript(doc, win, rawFilename, globalName, basePath, timeoutMs) {
    var relPath = resolveSafeAssetPath(rawFilename, 'js', basePath, win);
    if (!relPath) {
      return Promise.reject(new Error('Rejected unsafe script path'));
    }

    var existingModule = getMountedModule(win, globalName);
    if (existingModule) {
      return Promise.resolve(existingModule);
    }

    var cache = getDocCache(doc);
    var existingPromise = cache.inFlightScripts.get(relPath);
    if (existingPromise) {
      return existingPromise;
    }

    var promise = new Promise(function (resolve, reject) {
      var head = doc.head || doc.documentElement;
      if (!head) {
        reject(new Error('Document head unavailable'));
        return;
      }

      var script = doc.createElement('script');
      script.src = relPath;
      script.async = true;
      script.setAttribute('data-nav-asset', relPath);

      var settled = false;
      var timerId = null;

      function cleanup() {
        script.removeEventListener('load', onLoad);
        script.removeEventListener('error', onError);
        if (timerId !== null) {
          win.clearTimeout(timerId);
          timerId = null;
        }
        cache.inFlightScripts.delete(relPath);
      }

      function onLoad() {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        var loadedMod = getMountedModule(win, globalName);
        if (!loadedMod) {
          if (script.parentNode) {
            script.parentNode.removeChild(script);
          }
          reject(new Error('Module loaded without expected mount API'));
          return;
        }
        cache.loadedScripts.add(relPath);
        resolve(loadedMod);
      }

      function onError() {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if (script.parentNode) {
          script.parentNode.removeChild(script);
        }
        reject(new Error('Failed to load script'));
      }

      script.addEventListener('load', onLoad);
      script.addEventListener('error', onError);
      timerId = win.setTimeout(function () {
        onError();
      }, timeoutMs);

      head.appendChild(script);
    });

    cache.inFlightScripts.set(relPath, promise);
    return promise;
  }

  function isPlainContext(value) {
    return value !== null && typeof value === 'object' && !Array.isArray(value);
  }

  function mount(containerEl, options) {
    if (!containerEl || typeof containerEl.appendChild !== 'function') {
      throw new TypeError('IDGAFNav.mount requires a valid container element');
    }

    var opts = options && typeof options === 'object' ? options : {};
    var doc = opts.documentRef || containerEl.ownerDocument || global.document;
    var win = opts.windowRef || (doc && doc.defaultView) || global;

    var basePath = validateBasePath(opts.basePath);
    if (basePath === null) {
      throw new TypeError('IDGAFNav.mount received an unsafe basePath');
    }

    var previousInstance = ACTIVE_INSTANCES.get(containerEl);
    if (previousInstance && typeof previousInstance.destroy === 'function') {
      previousInstance.destroy();
    }

    var availableList = resolveAvailableSections(opts.availableSections);
    var availableSet = new Set(availableList);
    var customSectionSet = new Set();
    if (Array.isArray(opts.customSections)) {
      opts.customSections.forEach(function (entry) {
        var normalizedCustom = normalizeSectionId(entry);
        if (normalizedCustom && normalizedCustom !== 'departures') {
          customSectionSet.add(normalizedCustom);
        }
      });
    }
    var boardEl = opts.boardEl && typeof opts.boardEl.setAttribute === 'function' ? opts.boardEl : null;
    var getContext = typeof opts.getContext === 'function' ? opts.getContext : null;
    var onSectionChange = typeof opts.onSectionChange === 'function' ? opts.onSectionChange : null;
    var syncHash = opts.syncHash !== false;
    var loadTimeoutMs = clampTimeoutMs(opts.loadTimeoutMs);

    var ownedStageEl = false;
    var stageHostEl = opts.mountHostEl && typeof opts.mountHostEl.appendChild === 'function' ? opts.mountHostEl : null;
    if (!stageHostEl) {
      stageHostEl = doc.createElement('section');
      stageHostEl.className = 'nav-stage';
      stageHostEl.hidden = true;
      if (containerEl.parentNode) {
        containerEl.parentNode.insertBefore(stageHostEl, containerEl.nextSibling);
      } else {
        containerEl.appendChild(stageHostEl);
      }
      ownedStageEl = true;
    } else {
      stageHostEl.classList.add('nav-stage');
      stageHostEl.hidden = true;
    }

    var navEl = doc.createElement('nav');
    navEl.className = 'nav-shell nav-print-hide';
    navEl.setAttribute('aria-label', 'Terminal directory');

    var signBar = doc.createElement('div');
    signBar.className = 'nav-signbar';

    var signMark = doc.createElement('span');
    signMark.className = 'nav-signbar-mark';
    signMark.setAttribute('aria-hidden', 'true');
    signMark.textContent = '///';

    var signTitle = doc.createElement('span');
    signTitle.className = 'nav-signbar-title';
    signTitle.textContent = 'TERMINAL WAYFINDING';

    var signSub = doc.createElement('span');
    signSub.className = 'nav-signbar-sub';
    signSub.textContent = 'GATE DIRECTORY';

    signBar.appendChild(signMark);
    signBar.appendChild(signTitle);
    signBar.appendChild(signSub);
    navEl.appendChild(signBar);

    var listEl = doc.createElement('ul');
    listEl.className = 'nav-list';

    var controlById = Object.create(null);
    var focusableControls = [];

    availableList.forEach(function (secId) {
      var sec = SECTIONS_BY_ID[secId];
      var li = doc.createElement('li');
      li.className = 'nav-item';

      var codeBadge = doc.createElement('span');
      codeBadge.className = 'nav-code';
      codeBadge.setAttribute('aria-hidden', 'true');
      codeBadge.textContent = sec.code;

      var labelSpan = doc.createElement('span');
      labelSpan.className = 'nav-label';
      labelSpan.textContent = sec.label;

      var ctrlEl;
      if (sec.kind === 'link') {
        var safeHref = validateLinkHref(sec.href);
        if (!safeHref) {
          return;
        }
        ctrlEl = doc.createElement('a');
        ctrlEl.className = 'nav-btn nav-link';
        ctrlEl.href = basePath + safeHref;
      } else {
        ctrlEl = doc.createElement('button');
        ctrlEl.type = 'button';
        ctrlEl.className = 'nav-btn';
        ctrlEl.addEventListener('click', function () {
          activate(sec.id, { updateHash: true, focusPanel: sec.id !== 'departures' });
        });
      }

      ctrlEl.setAttribute('data-nav-section', sec.id);
      ctrlEl.appendChild(codeBadge);
      ctrlEl.appendChild(labelSpan);
      li.appendChild(ctrlEl);
      listEl.appendChild(li);

      controlById[sec.id] = ctrlEl;
      focusableControls.push(ctrlEl);
    });

    navEl.appendChild(listEl);

    var liveStatusEl = doc.createElement('div');
    liveStatusEl.className = 'nav-sr-only';
    liveStatusEl.setAttribute('role', 'status');
    liveStatusEl.setAttribute('aria-live', 'polite');
    liveStatusEl.setAttribute('aria-atomic', 'true');
    navEl.appendChild(liveStatusEl);

    containerEl.replaceChildren();
    containerEl.appendChild(navEl);

    var stageHeader = doc.createElement('div');
    stageHeader.className = 'nav-stage-header nav-print-hide';

    var stageMeta = doc.createElement('div');
    stageMeta.className = 'nav-stage-meta';

    var stageCodeEl = doc.createElement('span');
    stageCodeEl.className = 'nav-stage-code';
    stageCodeEl.setAttribute('aria-hidden', 'true');

    var stageTitleWrap = doc.createElement('div');
    stageTitleWrap.className = 'nav-stage-titles';

    var stageTitleEl = doc.createElement('h2');
    stageTitleEl.className = 'nav-stage-title';
    stageTitleEl.tabIndex = -1;

    var stageDescEl = doc.createElement('p');
    stageDescEl.className = 'nav-stage-desc';

    stageTitleWrap.appendChild(stageTitleEl);
    stageTitleWrap.appendChild(stageDescEl);
    stageMeta.appendChild(stageCodeEl);
    stageMeta.appendChild(stageTitleWrap);

    var backBtn = doc.createElement('button');
    backBtn.type = 'button';
    backBtn.className = 'nav-back-btn';
    backBtn.textContent = 'Back to Departures';
    backBtn.addEventListener('click', function () {
      activate('departures', { updateHash: true, focusNav: true });
    });

    stageHeader.appendChild(stageMeta);
    stageHeader.appendChild(backBtn);

    var stageBodyEl = doc.createElement('div');
    stageBodyEl.className = 'nav-stage-body';

    stageHostEl.replaceChildren();
    stageHostEl.appendChild(stageHeader);
    stageHostEl.appendChild(stageBodyEl);

    var currentSectionId = 'departures';
    var currentStatus = 'ready';
    var activeModuleController = null;
    var activationSeq = 0;
    var destroyed = false;

    function announce(message) {
      liveStatusEl.textContent = '';
      liveStatusEl.textContent = message;
    }

    function updateNavCurrent(activeId) {
      availableList.forEach(function (secId) {
        var el = controlById[secId];
        if (!el) {
          return;
        }
        if (secId === activeId) {
          el.setAttribute('aria-current', 'page');
          el.classList.add('nav-btn-active');
        } else {
          el.removeAttribute('aria-current');
          el.classList.remove('nav-btn-active');
        }
      });
    }

    function destroyActiveModule() {
      if (activeModuleController) {
        var ctrl = activeModuleController;
        activeModuleController = null;
        if (typeof ctrl.destroy === 'function') {
          try {
            ctrl.destroy();
          } catch (_err) {
            // Keep navigation resilient even if an attraction destroy throws.
          }
        }
      }
      stageBodyEl.replaceChildren();
    }

    function notifyChange(detail) {
      if (!onSectionChange) {
        return;
      }
      try {
        onSectionChange(Object.freeze(detail));
      } catch (_err) {
        // Never allow an external listener exception to corrupt nav state.
      }
    }

    function syncUrlHash(secId) {
      if (!syncHash || !win || !win.location) {
        return;
      }
      var desired = '#section=' + secId;
      if (win.location.hash === desired) {
        return;
      }
      if (secId === 'departures' && (win.location.hash === '' || win.location.hash === '#')) {
        return;
      }
      try {
        win.location.hash = desired;
      } catch (_err) {
        // Ignore restricted location writes.
      }
    }

    function renderFallback(sec) {
      stageBodyEl.replaceChildren();

      var panel = doc.createElement('div');
      panel.className = 'nav-fallback';
      panel.setAttribute('role', 'alert');

      var heading = doc.createElement('h3');
      heading.className = 'nav-fallback-title';
      heading.textContent = 'Section Temporarily Closed';

      var msg = doc.createElement('p');
      msg.className = 'nav-fallback-msg';
      msg.textContent =
        'Unable to load ' +
        sec.title +
        '. The terminal asset failed to arrive at the gate. Return to Departures or try again.';

      var actions = doc.createElement('div');
      actions.className = 'nav-fallback-actions';

      var retryBtn = doc.createElement('button');
      retryBtn.type = 'button';
      retryBtn.className = 'nav-action-btn nav-action-retry';
      retryBtn.textContent = 'Try Again';
      retryBtn.addEventListener('click', function () {
        activate(sec.id, { updateHash: false, focusPanel: true });
      });

      var returnBtn = doc.createElement('button');
      returnBtn.type = 'button';
      returnBtn.className = 'nav-action-btn nav-action-home';
      returnBtn.textContent = 'Return to Departures';
      returnBtn.addEventListener('click', function () {
        activate('departures', { updateHash: true, focusNav: true });
      });

      actions.appendChild(retryBtn);
      actions.appendChild(returnBtn);
      panel.appendChild(heading);
      panel.appendChild(msg);
      panel.appendChild(actions);
      stageBodyEl.appendChild(panel);
    }

    function focusElementSafely(el) {
      if (!el || typeof el.focus !== 'function') {
        return;
      }
      try {
        el.focus({ preventScroll: true });
      } catch (_err) {
        el.focus();
      }
    }

    function activate(rawId, activateOpts) {
      var cfg = activateOpts && typeof activateOpts === 'object' ? activateOpts : {};
      if (destroyed) {
        return Promise.resolve({ ok: false, id: currentSectionId, status: 'destroyed' });
      }

      var id = normalizeSectionId(rawId);
      if (!id || !availableSet.has(id)) {
        return Promise.resolve({ ok: false, id: currentSectionId, status: 'unavailable' });
      }

      var sec = SECTIONS_BY_ID[id];
      if (sec.kind === 'link') {
        return Promise.resolve({ ok: false, id: currentSectionId, status: 'link' });
      }
      if (customSectionSet.has(id)) {
        return Promise.resolve({ ok: false, id: currentSectionId, status: 'custom' });
      }

      var previousId = currentSectionId;
      var mySeq = ++activationSeq;

      destroyActiveModule();
      currentSectionId = id;
      updateNavCurrent(id);

      if (cfg.updateHash !== false) {
        syncUrlHash(id);
      }

      if (sec.kind === 'board') {
        currentStatus = 'ready';
        stageHostEl.hidden = true;
        if (boardEl) {
          boardEl.hidden = false;
          boardEl.classList.remove('nav-board-hidden');
        }
        announce('Showing Departures board.');
        if (cfg.focusNav && controlById.departures) {
          focusElementSafely(controlById.departures);
        }
        notifyChange({
          id: id,
          previousId: previousId,
          section: sec,
          status: 'ready',
          error: null,
        });
        return Promise.resolve({ ok: true, id: id, status: 'ready' });
      }

      currentStatus = 'loading';
      stageCodeEl.textContent = sec.code;
      stageTitleEl.textContent = sec.title;
      stageDescEl.textContent = sec.description;
      stageHostEl.setAttribute('aria-label', sec.title);

      var loadingEl = doc.createElement('p');
      loadingEl.className = 'nav-loading';
      loadingEl.textContent = 'Loading ' + sec.title + '...';
      stageBodyEl.appendChild(loadingEl);

      stageHostEl.hidden = false;
      if (boardEl) {
        boardEl.hidden = true;
        boardEl.classList.add('nav-board-hidden');
      }
      announce('Loading ' + sec.title + '.');

      var styleTask = sec.style
        ? loadStylesheet(doc, win, sec.style, basePath, loadTimeoutMs).catch(function () {
            return null;
          })
        : Promise.resolve(null);

      var scriptTask = sec.script
        ? loadScript(doc, win, sec.script, sec.globalName, basePath, loadTimeoutMs)
        : Promise.reject(new Error('Missing script descriptor'));

      return Promise.all([styleTask, scriptTask]).then(
        function (results) {
          if (destroyed || mySeq !== activationSeq) {
            return { ok: false, id: currentSectionId, status: 'aborted' };
          }
          var mod = results[1];
          stageBodyEl.replaceChildren();

          var ctx = {};
          if (getContext) {
            try {
              var provided = getContext(id);
              if (isPlainContext(provided)) {
                ctx = provided;
              }
            } catch (_err) {
              ctx = {};
            }
          }

          try {
            var ctrl = mod.mount(stageBodyEl, ctx);
            activeModuleController = ctrl || null;
          } catch (_mountErr) {
            currentStatus = 'error';
            renderFallback(sec);
            announce('Unable to open ' + sec.title + '.');
            if (cfg.focusPanel) {
              focusElementSafely(stageTitleEl);
            }
            notifyChange({
              id: id,
              previousId: previousId,
              section: sec,
              status: 'error',
              error: 'mount-failed',
            });
            return { ok: false, id: id, status: 'error' };
          }

          currentStatus = 'ready';
          announce('Now showing ' + sec.title + '.');
          if (cfg.focusPanel) {
            focusElementSafely(stageTitleEl);
          }
          notifyChange({
            id: id,
            previousId: previousId,
            section: sec,
            status: 'ready',
            error: null,
          });
          return { ok: true, id: id, status: 'ready' };
        },
        function () {
          if (destroyed || mySeq !== activationSeq) {
            return { ok: false, id: currentSectionId, status: 'aborted' };
          }
          currentStatus = 'error';
          renderFallback(sec);
          announce('Unable to load ' + sec.title + '.');
          if (cfg.focusPanel) {
            focusElementSafely(stageTitleEl);
          }
          notifyChange({
            id: id,
            previousId: previousId,
            section: sec,
            status: 'error',
            error: 'load-failed',
          });
          return { ok: false, id: id, status: 'error' };
        }
      );
    }

    function onListKeyDown(event) {
      if (destroyed || focusableControls.length < 2) {
        return;
      }
      var idx = focusableControls.indexOf(doc.activeElement);
      if (idx === -1) {
        return;
      }
      var nextIdx = -1;
      if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
        nextIdx = (idx + 1) % focusableControls.length;
      } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
        nextIdx = (idx - 1 + focusableControls.length) % focusableControls.length;
      } else if (event.key === 'Home') {
        nextIdx = 0;
      } else if (event.key === 'End') {
        nextIdx = focusableControls.length - 1;
      }
      if (nextIdx !== -1) {
        event.preventDefault();
        focusElementSafely(focusableControls[nextIdx]);
      }
    }

    function readHashSection() {
      if (!syncHash || !win || !win.location || typeof win.location.hash !== 'string') {
        return null;
      }
      if (win.location.hash === '' || win.location.hash === '#') {
        return 'departures';
      }
      var normalized = normalizeSectionId(win.location.hash);
      if (
        normalized &&
        availableSet.has(normalized) &&
        !customSectionSet.has(normalized) &&
        SECTIONS_BY_ID[normalized].kind !== 'link'
      ) {
        return normalized;
      }
      return null;
    }

    function onHashChange() {
      if (destroyed) {
        return;
      }
      var target = readHashSection();
      if (!target || target === currentSectionId) {
        return;
      }
      activate(target, { updateHash: false, focusPanel: target !== 'departures' });
    }

    listEl.addEventListener('keydown', onListKeyDown);
    if (syncHash && win && typeof win.addEventListener === 'function') {
      win.addEventListener('hashchange', onHashChange);
    }

    updateNavCurrent('departures');

    var initialTarget = null;
    if (opts.initialSection) {
      var normalizedInit = normalizeSectionId(opts.initialSection);
      if (normalizedInit && availableSet.has(normalizedInit) && SECTIONS_BY_ID[normalizedInit].kind !== 'link') {
        initialTarget = normalizedInit;
      }
    } else if (syncHash && win && win.location && win.location.hash) {
      var hashTarget = readHashSection();
      if (hashTarget && hashTarget !== 'departures') {
        initialTarget = hashTarget;
      }
    }

    if (initialTarget && initialTarget !== 'departures') {
      activate(initialTarget, { updateHash: false, focusPanel: false });
    }

    function destroy() {
      if (destroyed) {
        return;
      }
      destroyed = true;
      activationSeq += 1;
      destroyActiveModule();
      listEl.removeEventListener('keydown', onListKeyDown);
      if (syncHash && win && typeof win.removeEventListener === 'function') {
        win.removeEventListener('hashchange', onHashChange);
      }
      containerEl.replaceChildren();
      stageHostEl.replaceChildren();
      stageHostEl.hidden = true;
      if (ownedStageEl && stageHostEl.parentNode) {
        stageHostEl.parentNode.removeChild(stageHostEl);
      }
      if (boardEl) {
        boardEl.hidden = false;
        boardEl.classList.remove('nav-board-hidden');
      }
      if (ACTIVE_INSTANCES.get(containerEl) === controller) {
        ACTIVE_INSTANCES.delete(containerEl);
      }
    }

    var controller = Object.freeze({
      getState: function () {
        return Object.freeze({
          activeSection: currentSectionId,
          availableSections: availableList,
          status: currentStatus,
          basePath: basePath,
        });
      },
      selectSection: function (id) {
        return activate(id, { updateHash: true, focusPanel: id !== 'departures' });
      },
      returnToBoard: function (returnOpts) {
        var rCfg = returnOpts && typeof returnOpts === 'object' ? returnOpts : {};
        return activate('departures', {
          updateHash: rCfg.updateHash !== false,
          focusNav: rCfg.focusNav !== false,
        });
      },
      getAvailableSections: function () {
        return availableList;
      },
      destroy: destroy,
    });

    ACTIVE_INSTANCES.set(containerEl, controller);
    return controller;
  }

  var api = Object.freeze({
    SECTIONS: SECTIONS,
    DEFAULT_AVAILABLE_SECTIONS: DEFAULT_AVAILABLE_SECTIONS,
    getSection: getSection,
    normalizeSectionId: normalizeSectionId,
    validateAssetPath: validateAssetPath,
    validateBasePath: validateBasePath,
    mount: mount,
  });

  if (global) {
    global.IDGAFNav = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
