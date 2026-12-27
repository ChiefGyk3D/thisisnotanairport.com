(() => {
  'use strict';

  const KONAMI = Object.freeze([
    'ArrowUp',
    'ArrowUp',
    'ArrowDown',
    'ArrowDown',
    'ArrowLeft',
    'ArrowRight',
    'ArrowLeft',
    'ArrowRight',
    'b',
    'a',
  ]);

  const DEFAULT_CLOCK_TAPS = 5;
  const CLOCK_TAP_WINDOW_MS = 3000;
  const MAX_INPUT_LEN = 120;
  const MAX_OUTPUT_LINES = 80;
  const DEFAULT_LINUX_PATTERN =
    /\b(LINUX|ARCH|LNX|TUX|UNIX|KERNEL|PACMAN|DISTRO)\b|\/DEV\/NULL/i;

  const CAT_FILES = Object.freeze(
    Object.assign(Object.create(null), {
      'motd.txt':
        'CHIEFGYK3D INTERNATIONAL // MAINTENANCE CONSOLE\n' +
        'Rule 1: The infrastructure is fine. The users are experiencing difficulties.\n' +
        'Rule 2: Nobody needed an eight-paragraph goodbye.',
      'incident-report.txt':
        'INCIDENT #0000: Passenger announced departure in comments.\n' +
        'ROOT CAUSE: Main character syndrome.\n' +
        'MITIGATION: Issued Economy Minus boarding pass. Ticket closed as WONTFIX.',
      'luggage-manifest.txt':
        'CARRY-ON LIMIT: 23 kg emotional baggage.\n' +
        'EXCESS ITEMS: Unsolicited opinions, dramatic farewells, 14-post threads.\n' +
        'ROUTING: /dev/null.',
      'arch-badge.txt':
        'I use Arch BTW.\n' +
        '(Filed automatically by Gate Linux ground crew.)',
      'maintenance.html':
        'Maintenance Department notice: The infrastructure is fine. ' +
        'The users are experiencing difficulties. Open maintenance.html directly.',
    })
  );

  function createCommandMap(handlers) {
    const map = Object.create(null);
    Object.keys(handlers).forEach((key) => {
      map[key] = handlers[key];
    });
    return Object.freeze(map);
  }

  function isSafeRelativeAsset(value, fallback) {
    if (typeof value !== 'string') return fallback;
    const trimmed = value.trim();
    if (!trimmed) return fallback;
    if (/^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(trimmed)) return fallback;
    return trimmed;
  }

  function isEditableTarget(target) {
    if (!target || typeof target !== 'object') return false;
    let node = target;
    if (node.nodeType === 3 && node.parentElement) {
      node = node.parentElement;
    }
    if (node.nodeType !== 1) return false;
    const tag = node.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
    if (node.isContentEditable) return true;
    if (typeof node.closest === 'function') {
      const editable = node.closest(
        'input, textarea, select, [contenteditable=""], [contenteditable="true"], [contenteditable="plaintext-only"]'
      );
      if (editable) return true;
    }
    return false;
  }

  function hasOpenNativeDialog() {
    return Boolean(document.querySelector('dialog[open]'));
  }

  function focusWithoutScroll(el) {
    if (!el || typeof el.focus !== 'function' || el.isConnected === false) return;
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

  function readVisibleBoardSummary() {
    const rows = document.querySelectorAll('#rows .row[aria-label]');
    if (!rows.length) {
      return (
        'BOARD TELEMETRY: 48 scheduled departures across 8 pages.\n' +
        'FEATURED: STFU 69 -> FUCK OFF (Gate F69, FINAL CALL).\n' +
        'DIVERSION: /dev/null accepting unlimited unsolicited farewells.'
      );
    }
    const lines = ['ACTIVE DEPARTURE BOARD SNAPSHOT:'];
    for (let i = 0; i < rows.length && i < 6; i += 1) {
      lines.push('  ' + rows[i].getAttribute('aria-label'));
    }
    return lines.join('\n');
  }

  const state = {
    mounted: false,
    shellOpen: false,
    penguinActive: false,
    archActive: false,
    unixClock: false,
    drawerOpen: false,
    options: null,
    konamiBuffer: [],
    clockTapTimes: [],
    unixTimer: null,
    clockContainer: null,
    originalTimeEl: null,
    unixClockEl: null,
    lastFocus: null,
    nodes: {
      dock: null,
      launcherBtn: null,
      drawer: null,
      clockToggleBtn: null,
      unixFallbackEl: null,
      stageHost: null,
      penguinBanner: null,
      archBanner: null,
      shellOverlay: null,
      shellPanel: null,
      shellOutput: null,
      shellInput: null,
      srLive: null,
    },
    listeners: [],
  };

  function addTrackedListener(target, type, handler, options) {
    if (!target || typeof target.addEventListener !== 'function') return;
    target.addEventListener(type, handler, options);
    state.listeners.push({ target, type, handler, options });
  }

  function removeAllListeners() {
    while (state.listeners.length > 0) {
      const item = state.listeners.pop();
      item.target.removeEventListener(item.type, item.handler, item.options);
    }
  }

  function announce(message) {
    const live = state.nodes.srLive;
    if (!live) return;
    live.textContent = '';
    live.textContent = String(message);
  }

  function appendShellLine(text, kind) {
    const out = state.nodes.shellOutput;
    if (!out) return;
    const line = document.createElement('div');
    line.className = 'eggs-shell-line' + (kind ? ' eggs-shell-line-' + kind : '');
    line.textContent = String(text);
    out.append(line);
    while (out.childNodes.length > MAX_OUTPUT_LINES) {
      out.firstChild.remove();
    }
    out.scrollTop = out.scrollHeight;
  }

  function seedShellBanner() {
    const out = state.nodes.shellOutput;
    if (!out) return;
    out.replaceChildren();
    appendShellLine(
      'CHIEFGYK3D INTERNATIONAL // AIRLINE MAINTENANCE SHELL (READ-ONLY SIMULATOR)',
      'ok'
    );
    appendShellLine(
      'Type "help" for allowed commands, "sudo fuckoff" for gate clearance, or "exit" to close.',
      ''
    );
  }

  const COMMANDS = createCommandMap({
    help: () => ({
      kind: '',
      text: [
        'ALLOWED COMMANDS (fixed allowlist, no real shell access):',
        '  help          Show this command list',
        '  status        Check airport infrastructure health',
        '  whoami        Identify current terminal operator',
        '  ls            List maintenance directory contents',
        '  cat <file>    Read a maintenance file (try: cat motd.txt)',
        '  uname         Print airport OS kernel info',
        '  uptime        Show time since last dramatic departure',
        '  flights       Show active departure board telemetry',
        '  sudo fuckoff  Escalate departure clearance',
        '  arch          Trigger Gate Linux announcement',
        '  clear         Clear terminal output',
        '  exit          Close maintenance terminal',
      ].join('\n'),
    }),
    status: () => ({
      kind: 'ok',
      text: [
        'IDGAF-OPS INFRASTRUCTURE STATUS: NOMINAL',
        '  Split-flap solenoids : OK',
        '  Boarding pass press  : OK',
        '  Complaint shredder   : OK (98% full)',
        '  Summary              : The infrastructure is fine. The users are experiencing difficulties.',
      ].join('\n'),
    }),
    whoami: () => ({
      kind: '',
      text: 'passenger@idgaf-terminal-01 (uid=404 gid=69 groups=economy-minus,unsolicited-announcements)',
    }),
    ls: () => ({
      kind: '',
      text: 'motd.txt  incident-report.txt  luggage-manifest.txt  arch-badge.txt  maintenance.html',
    }),
    cat: (arg) => {
      if (!arg) {
        return {
          kind: '',
          text: 'Usage: cat <file>. Files: motd.txt, incident-report.txt, luggage-manifest.txt, arch-badge.txt, maintenance.html',
        };
      }
      if (Object.prototype.hasOwnProperty.call(CAT_FILES, arg)) {
        return { kind: '', text: CAT_FILES[arg] };
      }
      return {
        kind: 'err',
        text: 'cat: file not found in maintenance manifest. Run "ls" for available files.',
      };
    },
    uname: () => ({
      kind: '',
      text: 'IDGAF-OS 6.9.0-tux-arch #1 SMP PREEMPT_DYNAMIC ChiefGyk3D International x86_64 GNU/Linux',
    }),
    'uname -a': () => ({
      kind: '',
      text: 'IDGAF-OS 6.9.0-tux-arch #1 SMP PREEMPT_DYNAMIC ChiefGyk3D International x86_64 GNU/Linux',
    }),
    uptime: () => ({
      kind: '',
      text: 'up 404 days, 00:00, 1 passenger announcing departure, load average: 0.00, 0.00, 0.00',
    }),
    flights: () => ({
      kind: '',
      text: readVisibleBoardSummary(),
    }),
    'sudo fuckoff': () => ({
      kind: 'ok',
      text: [
        '[sudo] password for passenger: ********',
        'Authorization granted by ChiefGyk3D International Gate Control.',
        'CLEARANCE: ONE-WAY ECONOMY MINUS TO FUCK OFF (GATE F69).',
        'Emotional baggage routed directly to /dev/null. Have a safe flight.',
      ].join('\n'),
    }),
    sudo: () => ({
      kind: 'err',
      text: 'sudo: command not in /etc/sudoers.d/idgaf-airlines. Try "sudo fuckoff" or "help".',
    }),
    arch: () => {
      triggerArch();
      return {
        kind: 'ok',
        text: 'I use Arch BTW. Gate Linux acknowledges your rolling release.',
      };
    },
    clear: () => ({ action: 'clear', kind: '', text: '' }),
    exit: () => ({ action: 'exit', kind: '', text: '' }),
  });

  function runCommand(rawInput) {
    const clean = String(rawInput == null ? '' : rawInput)
      .slice(0, MAX_INPUT_LEN)
      .trim();
    if (!clean) {
      return '';
    }

    if (state.mounted) {
      appendShellLine('$ ' + clean, 'cmd');
    }

    const normalized = clean.replace(/\s+/g, ' ').toLowerCase();
    let result;

    if (Object.prototype.hasOwnProperty.call(COMMANDS, normalized)) {
      result = COMMANDS[normalized]('');
    } else if (normalized.startsWith('cat ')) {
      const targetFile = clean.replace(/\s+/g, ' ').slice(4).trim();
      result = COMMANDS.cat(targetFile);
    } else if (normalized.startsWith('sudo ')) {
      result = COMMANDS.sudo();
    } else {
      result = {
        kind: 'err',
        text:
          'idgaf-sh: command not found: ' +
          clean +
          '. Type "help" for allowed commands.',
      };
    }

    if (result.action === 'clear') {
      if (state.nodes.shellOutput) {
        state.nodes.shellOutput.replaceChildren();
      }
      announce('Terminal output cleared.');
      return '';
    }

    if (result.action === 'exit') {
      closeShell();
      return '';
    }

    if (state.mounted && result.text) {
      appendShellLine(result.text, result.kind);
    }
    return result.text;
  }

  function updateUnixClockDisplay() {
    const epoch = String(Math.floor(Date.now() / 1000));
    if (state.unixClockEl) {
      state.unixClockEl.textContent = epoch;
    }
    if (state.nodes.unixFallbackEl && !state.unixClockEl) {
      state.nodes.unixFallbackEl.textContent = 'UNIX TIME ' + epoch;
      state.nodes.unixFallbackEl.hidden = false;
    }
  }

  function stopUnixClock() {
    if (state.unixTimer !== null) {
      clearInterval(state.unixTimer);
      state.unixTimer = null;
    }
    if (state.unixClockEl) {
      state.unixClockEl.remove();
      state.unixClockEl = null;
    }
    if (state.originalTimeEl) {
      state.originalTimeEl.classList.remove('eggs-clock-suppressed');
      state.originalTimeEl = null;
    }
    if (state.clockContainer) {
      state.clockContainer.classList.remove('eggs-unix-active');
    }
    if (state.nodes.unixFallbackEl) {
      state.nodes.unixFallbackEl.hidden = true;
      state.nodes.unixFallbackEl.textContent = '';
    }
    state.unixClock = false;
    if (state.nodes.clockToggleBtn) {
      state.nodes.clockToggleBtn.setAttribute('aria-pressed', 'false');
    }
  }

  function toggleUnixClock(forceState) {
    if (!state.mounted) mount();
    const next = typeof forceState === 'boolean' ? forceState : !state.unixClock;
    if (!next) {
      stopUnixClock();
      announce('Local clock restored.');
      return false;
    }

    stopUnixClock();
    state.unixClock = true;

    const clockEl = findClockContainer();
    state.clockContainer = clockEl;
    const timeEl = clockEl
      ? clockEl.tagName === 'TIME'
        ? clockEl
        : clockEl.querySelector('time')
      : document.querySelector('time');

    if (timeEl && timeEl.parentNode) {
      state.originalTimeEl = timeEl;
      timeEl.classList.add('eggs-clock-suppressed');
      const unixSpan = document.createElement('span');
      unixSpan.className = 'eggs-unix-clock';
      unixSpan.setAttribute('data-eggs-unix-clock', 'true');
      unixSpan.setAttribute('aria-label', 'Unix epoch timestamp');
      timeEl.parentNode.insertBefore(unixSpan, timeEl.nextSibling);
      state.unixClockEl = unixSpan;
      if (clockEl) {
        clockEl.classList.add('eggs-unix-active');
      }
    }

    updateUnixClockDisplay();
    state.unixTimer = setInterval(updateUnixClockDisplay, 1000);
    if (state.nodes.clockToggleBtn) {
      state.nodes.clockToggleBtn.setAttribute('aria-pressed', 'true');
    }
    announce('Unix epoch clock enabled.');
    return true;
  }

  function findClockContainer() {
    const selector =
      state.options && state.options.clockSelector
        ? state.options.clockSelector
        : '.clock';
    return document.querySelector(selector) || document.querySelector('time');
  }

  function triggerPenguin() {
    if (!state.mounted) mount();
    state.penguinActive = true;
    if (state.nodes.penguinBanner) {
      state.nodes.penguinBanner.hidden = false;
    }
    announce('Penguin mode activated. Renegade Tux is on the tarmac.');
  }

  function dismissPenguin() {
    const wasInside =
      state.nodes.penguinBanner &&
      state.nodes.penguinBanner.contains(document.activeElement);
    state.penguinActive = false;
    if (state.nodes.penguinBanner) {
      state.nodes.penguinBanner.hidden = true;
    }
    if (wasInside && state.nodes.launcherBtn) {
      focusWithoutScroll(state.nodes.launcherBtn);
    }
  }

  function triggerArch() {
    if (!state.mounted) mount();
    state.archActive = true;
    if (state.nodes.archBanner) {
      state.nodes.archBanner.hidden = false;
    }
    announce('I use Arch BTW. Gate Linux announcement displayed.');
  }

  function dismissArch() {
    const wasInside =
      state.nodes.archBanner &&
      state.nodes.archBanner.contains(document.activeElement);
    state.archActive = false;
    if (state.nodes.archBanner) {
      state.nodes.archBanner.hidden = true;
    }
    if (wasInside && state.nodes.launcherBtn) {
      focusWithoutScroll(state.nodes.launcherBtn);
    }
  }

  function openShell() {
    if (!state.mounted) mount();
    if (!state.shellOpen) {
      state.lastFocus =
        document.activeElement && typeof document.activeElement.focus === 'function'
          ? document.activeElement
          : null;
    }
    state.shellOpen = true;
    if (state.nodes.shellOverlay) {
      state.nodes.shellOverlay.hidden = false;
    }
    if (state.nodes.shellInput) {
      focusWithoutScroll(state.nodes.shellInput);
    }
    announce('Maintenance terminal opened.');
  }

  function closeShell() {
    if (!state.shellOpen) return;
    state.shellOpen = false;
    if (state.nodes.shellOverlay) {
      state.nodes.shellOverlay.hidden = true;
    }
    const target = state.lastFocus;
    state.lastFocus = null;
    if (target && document.contains(target) && typeof target.focus === 'function') {
      focusWithoutScroll(target);
    } else if (state.nodes.launcherBtn && document.contains(state.nodes.launcherBtn)) {
      focusWithoutScroll(state.nodes.launcherBtn);
    }
    announce('Maintenance terminal closed.');
  }

  function setDrawerOpen(open) {
    state.drawerOpen = Boolean(open);
    if (state.nodes.drawer) {
      state.nodes.drawer.hidden = !state.drawerOpen;
    }
    if (state.nodes.launcherBtn) {
      state.nodes.launcherBtn.setAttribute('aria-expanded', String(state.drawerOpen));
    }
  }

  function reset() {
    state.konamiBuffer = [];
    state.clockTapTimes = [];
    dismissPenguin();
    dismissArch();
    stopUnixClock();
    if (state.shellOpen) {
      closeShell();
    }
    if (state.nodes.shellInput) {
      state.nodes.shellInput.value = '';
    }
    seedShellBanner();
    announce('All airport extras reset.');
  }

  function getFocusableInShell() {
    if (!state.nodes.shellPanel) return [];
    const list = state.nodes.shellPanel.querySelectorAll(
      'button:not([disabled]), input:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])'
    );
    return Array.prototype.slice.call(list);
  }

  function handleKeydown(event) {
    if (event.key === 'Escape') {
      if (state.shellOpen) {
        event.preventDefault();
        closeShell();
        return;
      }
      if (hasOpenNativeDialog()) return;
      if (state.penguinActive) {
        event.preventDefault();
        dismissPenguin();
        return;
      }
      if (state.archActive) {
        event.preventDefault();
        dismissArch();
        return;
      }
      if (state.drawerOpen) {
        event.preventDefault();
        setDrawerOpen(false);
        if (state.nodes.launcherBtn) focusWithoutScroll(state.nodes.launcherBtn);
      }
      return;
    }

    if (state.shellOpen && event.key === 'Tab') {
      const focusable = getFocusableInShell();
      if (focusable.length > 0) {
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
      return;
    }

    if (state.shellOpen || hasOpenNativeDialog()) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (isEditableTarget(event.target) || isEditableTarget(document.activeElement)) {
      return;
    }

    if (event.key === '`' || event.key === '~') {
      event.preventDefault();
      openShell();
      return;
    }

    const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    state.konamiBuffer.push(key);
    if (state.konamiBuffer.length > KONAMI.length) {
      state.konamiBuffer.shift();
    }
    if (state.konamiBuffer.length === KONAMI.length) {
      let matched = true;
      for (let i = 0; i < KONAMI.length; i += 1) {
        if (state.konamiBuffer[i] !== KONAMI[i]) {
          matched = false;
          break;
        }
      }
      if (matched) {
        state.konamiBuffer = [];
        triggerPenguin();
      }
    }
  }

  function handleDocumentClick(event) {
    const target = event.target;
    if (!target || typeof target.closest !== 'function') return;

    const clockEl = findClockContainer();
    if (
      clockEl &&
      (clockEl === target ||
        clockEl.contains(target) ||
        target.closest('[data-eggs-unix-clock="true"]'))
    ) {
      const now = Date.now();
      state.clockTapTimes = state.clockTapTimes.filter(
        (ts) => now - ts <= CLOCK_TAP_WINDOW_MS
      );
      state.clockTapTimes.push(now);
      const threshold =
        state.options && state.options.clockTaps
          ? state.options.clockTaps
          : DEFAULT_CLOCK_TAPS;
      if (state.clockTapTimes.length >= threshold) {
        state.clockTapTimes = [];
        toggleUnixClock();
      }
      return;
    }

    const flightRow = target.closest(
      '#rows .row, [data-eggs-flight], [data-eggs-linux]'
    );
    if (flightRow) {
      const pattern =
        state.options && state.options.linuxPattern instanceof RegExp
          ? state.options.linuxPattern
          : DEFAULT_LINUX_PATTERN;
      const candidateText = [
        flightRow.getAttribute('aria-label') || '',
        flightRow.getAttribute('data-eggs-flight') || '',
        flightRow.hasAttribute('data-eggs-linux') ? 'LINUX' : '',
        flightRow.textContent || '',
      ].join(' ');
      if (pattern.test(candidateText)) {
        triggerArch();
      }
    }
  }

  function buildUI(opts) {
    const container =
      typeof opts.container === 'string'
        ? document.querySelector(opts.container)
        : opts.container;
    const mountParent = container || document.querySelector('main') || document.body;

    // Screen-reader live region
    const srLive = document.createElement('div');
    srLive.className = 'eggs-sr-only';
    srLive.setAttribute('role', 'status');
    srLive.setAttribute('aria-live', 'polite');
    srLive.setAttribute('aria-atomic', 'true');
    document.body.append(srLive);

    // Subtle Airport Maintenance & Extras dock
    const dock = document.createElement('aside');
    dock.className = 'eggs-dock';
    dock.setAttribute('data-eggs-dock', 'true');
    dock.setAttribute('aria-label', 'Airport maintenance and extras');

    const dockBar = document.createElement('div');
    dockBar.className = 'eggs-dock-bar';

    const label = document.createElement('span');
    label.className = 'eggs-dock-label';
    const accent = document.createElement('span');
    accent.className = 'eggs-accent';
    accent.textContent = 'OPS // ';
    label.append(accent, document.createTextNode('Terminal Utilities'));

    const launcherBtn = document.createElement('button');
    launcherBtn.type = 'button';
    launcherBtn.className = 'eggs-btn eggs-btn-subtle';
    launcherBtn.setAttribute('aria-expanded', 'false');
    launcherBtn.setAttribute('aria-controls', 'eggs-drawer');
    launcherBtn.setAttribute('data-eggs-launcher', 'true');
    launcherBtn.textContent = 'Maintenance & Extras';

    dockBar.append(label, launcherBtn);

    const drawer = document.createElement('div');
    drawer.id = 'eggs-drawer';
    drawer.className = 'eggs-drawer';
    drawer.hidden = true;

    const actions = document.createElement('div');
    actions.className = 'eggs-drawer-actions';

    const makeActionBtn = (action, text) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'eggs-btn';
      btn.setAttribute('data-eggs-action', action);
      btn.textContent = text;
      return btn;
    };

    const penguinBtn = makeActionBtn('penguin', 'Penguin Mode');
    const shellBtn = makeActionBtn('shell', 'Maintenance Shell');
    const clockBtn = makeActionBtn('clock', 'Unix Clock');
    clockBtn.setAttribute('aria-pressed', 'false');
    const archBtn = makeActionBtn('arch', 'Gate Linux Note');
    const maintLink = document.createElement('a');
    maintLink.className = 'eggs-link';
    maintLink.href = opts.maintenanceHref;
    maintLink.setAttribute('data-eggs-action', 'maintenance');
    maintLink.textContent = 'Maintenance Dept.';
    const resetBtn = makeActionBtn('reset', 'Reset Extras');

    actions.append(penguinBtn, shellBtn, clockBtn, archBtn, maintLink, resetBtn);

    const hint = document.createElement('p');
    hint.className = 'eggs-drawer-hint';
    hint.textContent =
      'Shortcuts (outside text fields): Konami code for Tux, backtick (`) for shell, tap clock 5x for Unix time, Escape to close.';

    const unixFallbackEl = document.createElement('div');
    unixFallbackEl.className = 'eggs-unix-fallback';
    unixFallbackEl.setAttribute('data-eggs-unix-fallback', 'true');
    unixFallbackEl.hidden = true;

    drawer.append(actions, unixFallbackEl, hint);
    dock.append(dockBar, drawer);
    mountParent.append(dock);

    // Stage host for Penguin & Arch announcements
    const stageHost = document.createElement('div');
    stageHost.className = 'eggs-stage-host';

    const penguinBanner = document.createElement('div');
    penguinBanner.className = 'eggs-banner eggs-penguin-banner';
    penguinBanner.setAttribute('role', 'status');
    penguinBanner.setAttribute('aria-live', 'polite');
    penguinBanner.setAttribute('data-eggs-penguin', 'true');
    penguinBanner.hidden = true;

    const tuxImg = document.createElement('img');
    tuxImg.className = 'eggs-penguin-img';
    tuxImg.src = opts.tuxSrc;
    tuxImg.alt = 'Renegade Tux on the tarmac';

    const penguinBody = document.createElement('div');
    penguinBody.className = 'eggs-banner-body';
    const penguinKicker = document.createElement('p');
    penguinKicker.className = 'eggs-banner-kicker';
    penguinKicker.textContent = 'KONAMI CLEARANCE // TUX ON THE TARMAC';
    const penguinTitle = document.createElement('p');
    penguinTitle.className = 'eggs-banner-title';
    penguinTitle.textContent = 'Penguin mode engaged. Boarding delayed indefinitely.';
    const penguinCopy = document.createElement('p');
    penguinCopy.className = 'eggs-banner-copy';
    penguinCopy.textContent =
      'Renegade Tux has seized Gate F69. All further complaints are routed directly to /dev/null.';
    penguinBody.append(penguinKicker, penguinTitle, penguinCopy);

    const penguinDismiss = document.createElement('button');
    penguinDismiss.type = 'button';
    penguinDismiss.className = 'eggs-btn';
    penguinDismiss.setAttribute('aria-label', 'Dismiss penguin mode');
    penguinDismiss.setAttribute('data-eggs-dismiss', 'penguin');
    penguinDismiss.textContent = 'Dismiss';

    penguinBanner.append(tuxImg, penguinBody, penguinDismiss);

    const archBanner = document.createElement('div');
    archBanner.className = 'eggs-banner eggs-arch-banner';
    archBanner.setAttribute('role', 'status');
    archBanner.setAttribute('aria-live', 'polite');
    archBanner.setAttribute('data-eggs-arch', 'true');
    archBanner.hidden = true;

    const archBadge = document.createElement('span');
    archBadge.className = 'eggs-arch-badge';
    archBadge.setAttribute('aria-hidden', 'true');
    archBadge.textContent = 'ARCH';

    const archBody = document.createElement('div');
    archBody.className = 'eggs-banner-body';
    const archKicker = document.createElement('p');
    archKicker.className = 'eggs-banner-kicker';
    archKicker.textContent = 'GATE LINUX // UNPROMPTED DISPATCH';
    const archTitle = document.createElement('p');
    archTitle.className = 'eggs-banner-title';
    archTitle.textContent = 'I use Arch BTW.';
    const archCopy = document.createElement('p');
    archCopy.className = 'eggs-banner-copy';
    archCopy.textContent =
      'Nobody at the gate asked which distribution you run, yet rolling release boarding is now underway.';
    archBody.append(archKicker, archTitle, archCopy);

    const archDismiss = document.createElement('button');
    archDismiss.type = 'button';
    archDismiss.className = 'eggs-btn';
    archDismiss.setAttribute('aria-label', 'Dismiss Arch announcement');
    archDismiss.setAttribute('data-eggs-dismiss', 'arch');
    archDismiss.textContent = 'Dismiss';

    archBanner.append(archBadge, archBody, archDismiss);

    stageHost.append(penguinBanner, archBanner);
    document.body.append(stageHost);

    // Fake maintenance shell modal
    const shellOverlay = document.createElement('div');
    shellOverlay.className = 'eggs-shell-overlay';
    shellOverlay.setAttribute('data-eggs-shell-overlay', 'true');
    shellOverlay.hidden = true;

    const shellPanel = document.createElement('div');
    shellPanel.className = 'eggs-shell';
    shellPanel.setAttribute('role', 'dialog');
    shellPanel.setAttribute('aria-modal', 'true');
    shellPanel.setAttribute('aria-labelledby', 'eggs-shell-title');

    const shellHeader = document.createElement('div');
    shellHeader.className = 'eggs-shell-header';

    const shellHeading = document.createElement('div');
    shellHeading.className = 'eggs-shell-heading';
    const shellKicker = document.createElement('span');
    shellKicker.className = 'eggs-shell-kicker';
    shellKicker.textContent = 'CHIEFGYK3D INTERNATIONAL // OPS CONSOLE';
    const shellTitle = document.createElement('h2');
    shellTitle.id = 'eggs-shell-title';
    shellTitle.className = 'eggs-shell-title';
    shellTitle.textContent = 'IDGAF AIRLINES MAINTENANCE SHELL';
    shellHeading.append(shellKicker, shellTitle);

    const shellHeaderActions = document.createElement('div');
    shellHeaderActions.className = 'eggs-shell-header-actions';

    const shellResetBtn = document.createElement('button');
    shellResetBtn.type = 'button';
    shellResetBtn.className = 'eggs-btn eggs-btn-subtle';
    shellResetBtn.setAttribute('data-eggs-shell-reset', 'true');
    shellResetBtn.textContent = 'Reset';

    const shellCloseBtn = document.createElement('button');
    shellCloseBtn.type = 'button';
    shellCloseBtn.className = 'eggs-btn';
    shellCloseBtn.setAttribute('aria-label', 'Close maintenance shell');
    shellCloseBtn.setAttribute('data-eggs-shell-close', 'true');
    shellCloseBtn.textContent = 'Close';

    shellHeaderActions.append(shellResetBtn, shellCloseBtn);
    shellHeader.append(shellHeading, shellHeaderActions);

    const shellOutput = document.createElement('div');
    shellOutput.className = 'eggs-shell-output';
    shellOutput.setAttribute('role', 'log');
    shellOutput.setAttribute('aria-live', 'polite');
    shellOutput.setAttribute('aria-label', 'Maintenance shell output');
    shellOutput.setAttribute('data-eggs-shell-output', 'true');

    const shellForm = document.createElement('form');
    shellForm.className = 'eggs-shell-form';
    shellForm.setAttribute('autocomplete', 'off');

    const shellPrompt = document.createElement('label');
    shellPrompt.className = 'eggs-shell-prompt';
    shellPrompt.setAttribute('for', 'eggs-shell-input');
    shellPrompt.textContent = 'idgaf@ops:~$';

    const shellInput = document.createElement('input');
    shellInput.id = 'eggs-shell-input';
    shellInput.type = 'text';
    shellInput.className = 'eggs-shell-input';
    shellInput.maxLength = MAX_INPUT_LEN;
    shellInput.placeholder = 'Type help or sudo fuckoff';
    shellInput.setAttribute('spellcheck', 'false');
    shellInput.setAttribute('autocapitalize', 'off');
    shellInput.setAttribute('autocomplete', 'off');

    const shellRunBtn = document.createElement('button');
    shellRunBtn.type = 'submit';
    shellRunBtn.className = 'eggs-btn eggs-btn-primary';
    shellRunBtn.textContent = 'Run';

    shellForm.append(shellPrompt, shellInput, shellRunBtn);

    const shellFooter = document.createElement('div');
    shellFooter.className = 'eggs-shell-footer';
    const shellFooterLeft = document.createElement('span');
    shellFooterLeft.textContent = 'Fixed allowlist only. Plain-text local simulation.';
    const shellFooterRight = document.createElement('span');
    shellFooterRight.textContent = 'Press Escape or type exit to close.';
    shellFooter.append(shellFooterLeft, shellFooterRight);

    shellPanel.append(shellHeader, shellOutput, shellForm, shellFooter);
    shellOverlay.append(shellPanel);
    document.body.append(shellOverlay);

    state.nodes = {
      dock,
      launcherBtn,
      drawer,
      clockToggleBtn: clockBtn,
      unixFallbackEl,
      stageHost,
      penguinBanner,
      archBanner,
      shellOverlay,
      shellPanel,
      shellOutput,
      shellInput,
      srLive,
    };

    seedShellBanner();

    addTrackedListener(launcherBtn, 'click', () => {
      setDrawerOpen(!state.drawerOpen);
    });
    addTrackedListener(penguinBtn, 'click', () => {
      triggerPenguin();
    });
    addTrackedListener(shellBtn, 'click', () => {
      openShell();
    });
    addTrackedListener(clockBtn, 'click', () => {
      toggleUnixClock();
    });
    addTrackedListener(archBtn, 'click', () => {
      triggerArch();
    });
    addTrackedListener(resetBtn, 'click', () => {
      reset();
    });
    addTrackedListener(penguinDismiss, 'click', () => {
      dismissPenguin();
    });
    addTrackedListener(archDismiss, 'click', () => {
      dismissArch();
    });
    addTrackedListener(shellCloseBtn, 'click', () => {
      closeShell();
    });
    addTrackedListener(shellResetBtn, 'click', () => {
      seedShellBanner();
      if (state.nodes.shellInput) {
        state.nodes.shellInput.value = '';
        state.nodes.shellInput.focus();
      }
      announce('Maintenance shell reset.');
    });
    addTrackedListener(shellOverlay, 'click', (event) => {
      if (event.target === shellOverlay) {
        closeShell();
      }
    });
    addTrackedListener(shellForm, 'submit', (event) => {
      event.preventDefault();
      const value = shellInput.value;
      shellInput.value = '';
      runCommand(value);
      if (state.shellOpen) {
        shellInput.focus();
      }
    });
    addTrackedListener(document, 'keydown', handleKeydown);
    addTrackedListener(document, 'click', handleDocumentClick);
  }

  function mount(rawOptions) {
    if (state.mounted) {
      destroy();
    }
    const input = rawOptions && typeof rawOptions === 'object' ? rawOptions : {};
    const parsedTaps = Number(input.clockTaps);
    const opts = {
      container: input.container || null,
      clockSelector:
        typeof input.clockSelector === 'string' && input.clockSelector.trim()
          ? input.clockSelector.trim()
          : '.clock',
      clockTaps:
        Number.isInteger(parsedTaps) && parsedTaps >= 2
          ? parsedTaps
          : DEFAULT_CLOCK_TAPS,
      tuxSrc: isSafeRelativeAsset(input.tuxSrc, 'tux.png'),
      maintenanceHref: isSafeRelativeAsset(
        input.maintenanceHref,
        'maintenance.html'
      ),
      linuxPattern:
        input.linuxPattern instanceof RegExp
          ? input.linuxPattern
          : DEFAULT_LINUX_PATTERN,
    };

    state.options = opts;
    state.mounted = true;
    buildUI(opts);
    return api;
  }

  function destroy() {
    if (!state.mounted) return;
    stopUnixClock();
    removeAllListeners();

    const toRemove = [
      state.nodes.dock,
      state.nodes.stageHost,
      state.nodes.shellOverlay,
      state.nodes.srLive,
    ];
    toRemove.forEach((node) => {
      if (node && node.parentNode) {
        node.parentNode.removeChild(node);
      }
    });

    const restore = state.lastFocus;
    state.mounted = false;
    state.shellOpen = false;
    state.penguinActive = false;
    state.archActive = false;
    state.unixClock = false;
    state.drawerOpen = false;
    state.options = null;
    state.konamiBuffer = [];
    state.clockTapTimes = [];
    state.clockContainer = null;
    state.originalTimeEl = null;
    state.unixClockEl = null;
    state.lastFocus = null;
    state.nodes = {
      dock: null,
      launcherBtn: null,
      drawer: null,
      clockToggleBtn: null,
      unixFallbackEl: null,
      stageHost: null,
      penguinBanner: null,
      archBanner: null,
      shellOverlay: null,
      shellPanel: null,
      shellOutput: null,
      shellInput: null,
      srLive: null,
    };

    if (restore && document.contains(restore) && typeof restore.focus === 'function') {
      focusWithoutScroll(restore);
    }
  }

  function getState() {
    return Object.freeze({
      mounted: state.mounted,
      shellOpen: state.shellOpen,
      penguinActive: state.penguinActive,
      archActive: state.archActive,
      unixClock: state.unixClock,
      drawerOpen: state.drawerOpen,
    });
  }

  const api = Object.freeze({
    mount,
    destroy,
    openShell,
    closeShell,
    triggerPenguin,
    dismissPenguin,
    triggerArch,
    dismissArch,
    toggleUnixClock,
    runCommand,
    reset,
    getState,
  });

  Object.defineProperty(window, 'IDGAFEggs', {
    value: api,
    writable: false,
    configurable: false,
    enumerable: true,
  });

  const currentScript = document.currentScript;
  const skipAutoMount =
    window.IDGAFEggsNoAutoMount === true ||
    (currentScript && currentScript.getAttribute('data-auto-mount') === 'false');

  if (!skipAutoMount) {
    if (document.readyState === 'loading') {
      document.addEventListener(
        'DOMContentLoaded',
        () => {
          if (!state.mounted) mount();
        },
        { once: true }
      );
    } else if (!state.mounted) {
      mount();
    }
  }
})();
