const $ = id => document.getElementById(id);
const widths = [5, 8, 15, 3, 12];
const baseDepartures =
  typeof SCHEDULE !== 'undefined' && Array.isArray(SCHEDULE.departures)
    ? SCHEDULE.departures.slice()
    : flights.map(([flight, dest, gate, status], i) => ({
        id: 'flight-' + (i + 1),
        airline: 'IDGAF Airlines',
        flight,
        dest,
        gate,
        status
      }));
if (Array.isArray(flights) && flights.length > baseDepartures.length) {
  for (let i = baseDepartures.length; i < flights.length; i++) {
    const [flight, dest, gate, status] = flights[i];
    baseDepartures.push({
      id: 'flight-' + (i + 1),
      airline: 'IDGAF Airlines',
      flight,
      dest,
      gate,
      status
    });
  }
}
const seasonalApi = typeof window !== 'undefined' ? window.IDGAFSeasonal : null;
const departures =
  seasonalApi && typeof seasonalApi.mergeSchedule === 'function'
    ? seasonalApi.mergeSchedule(
        baseDepartures,
        undefined,
        typeof seasonalApi.resolvePreviewOptions === 'function'
          ? seasonalApi.resolvePreviewOptions()
          : undefined
      )
    : baseDepartures;
let pages = departures.length / 6;
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const compact = matchMedia('(max-width: 760px)');
const pass = document.querySelector('dialog');
let userPaused = false;
let paused = motion.matches;
let page = 0;
let timer = null;
let audio = null;
let noise = null;
let clatterFilter = null;
let clatterGain = null;
let clatterDucked = false;
let clicks = [];
let lastFocus = null;
let boardMode = 'departures';
const pageByMode = { departures: 0, arrivals: 0 };
let arrivalsEntries = null;
let arrivalsSchedule = null;
let selectedFlightResolver = null;
let arrivalsLeaveHandler = null;
const renderListeners = [];
const passOpenListeners = [];
const tileState = new WeakMap();
const pad2 = n => String(n).padStart(2, '0');
const clock = new Intl.DateTimeFormat('en-GB', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23'
});
const tick = () => {
  const timeEl = document.querySelector('time');
  if (timeEl) timeEl.textContent = clock.format(new Date());
};
tick();
setInterval(tick, 1000);
const start = Math.ceil(Date.now() / 300000) * 300000 - 900000;
const schedule = departures.map((entry, i) => [
  clock.format(start + i * 300000).slice(0, 5),
  entry.flight,
  entry.dest.toUpperCase(),
  entry.gate,
  entry.status.toUpperCase()
]);

function ensureArrivalsData() {
  if (arrivalsEntries && arrivalsSchedule) return true;
  const api = typeof window !== 'undefined' ? window.IDGAFArrivals : null;
  if (!api || !Array.isArray(api.ARRIVALS) || api.ARRIVALS.length < 6) {
    return false;
  }
  arrivalsEntries = api.ARRIVALS.slice();
  arrivalsSchedule = arrivalsEntries.map((entry, i) => [
    clock.format(start + i * 300000).slice(0, 5),
    entry.flight,
    entry.origin.toUpperCase(),
    entry.gate,
    entry.status.toUpperCase()
  ]);
  return true;
}

function getActiveEntries() {
  if (boardMode === 'arrivals' && ensureArrivalsData()) {
    return arrivalsEntries;
  }
  return departures;
}

function getActiveSchedule() {
  if (boardMode === 'arrivals' && ensureArrivalsData()) {
    return arrivalsSchedule;
  }
  return schedule;
}

function element(parent, type, cls) {
  const el = document.createElement(type);
  el.className = cls;
  parent.append(el);
  return el;
}

const rows = Array.from({ length: 6 }, () => {
  const row = element($('rows'), 'div', 'grid row');
  row.setAttribute('role', 'img');
  const cells = widths.map(width => {
    const field = element(row, 'div', 'field');
    field.setAttribute('aria-hidden', 'true');
    return Array.from({ length: width }, () => element(field, 'span', 'tile'));
  });
  return { row, cells };
});
let dots = Array.from({ length: pages }, () => element($('dots'), 'i', ''));

function syncDots(totalPages) {
  const dotsEl = $('dots');
  if (!dotsEl) return;
  if (dots.length !== totalPages) {
    dotsEl.replaceChildren();
    dots = Array.from({ length: totalPages }, () => element(dotsEl, 'i', ''));
  }
  dots.forEach((dot, i) => {
    dot.className = i === page ? 'on' : '';
  });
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
  state.anims.forEach(anim => {
    anim.onfinish = null;
    anim.oncancel = null;
    try {
      anim.cancel();
    } catch {}
  });
  state.anims = [];
  if (typeof tile.getAnimations === 'function') {
    tile.getAnimations({ subtree: true }).forEach(anim => {
      anim.onfinish = null;
      anim.oncancel = null;
      try {
        anim.cancel();
      } catch {}
    });
  }
}

function makeFace(tile, letter, cls = '') {
  const part = element(tile, 'i', cls);
  part.textContent = letter;
  return part;
}

function isFieldVisible(field) {
  if (document.hidden || !field) return false;
  if (typeof field.getClientRects === 'function' && field.getClientRects().length === 0) {
    return false;
  }
  return getComputedStyle(field).display !== 'none';
}

function settleTile(tile) {
  const state = getTileState(tile);
  state.token += 1;
  cancelTileAnimations(tile, state);
  const letter = tile.dataset.letter === undefined ? ' ' : tile.dataset.letter;
  if (
    tile.childElementCount === 1 &&
    tile.firstElementChild.tagName === 'I' &&
    tile.firstElementChild.className === '' &&
    tile.firstElementChild.textContent === letter
  ) {
    return;
  }
  tile.replaceChildren();
  makeFace(tile, letter);
}

function settleAll() {
  rows.forEach(({ cells }) => {
    cells.forEach(list => list.forEach(settleTile));
  });
}

function settleHiddenTiles() {
  rows.forEach(({ cells }) => {
    cells.forEach(list => {
      if (list.length && !isFieldVisible(list[0].parentElement)) {
        list.forEach(settleTile);
      }
    });
  });
}

function flap(tile, ch, delay, visible) {
  const state = getTileState(tile);
  const old = tile.dataset.letter;
  if (old === ch) {
    if (motion.matches || !visible) {
      settleTile(tile);
    }
    return;
  }
  state.token += 1;
  const token = state.token;
  cancelTileAnimations(tile, state);
  tile.dataset.letter = ch;
  tile.replaceChildren();
  makeFace(tile, ch);
  if (old === undefined || motion.matches || !visible || typeof tile.animate !== 'function') {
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
      makeFace(tile, tile.dataset.letter);
    }
  };
  bottomAnim.onfinish = cleanup;
  bottomAnim.oncancel = cleanup;
  topAnim.oncancel = cleanup;
}

function isSoundOn() {
  return $('sound').getAttribute('aria-pressed') === 'true';
}

function setSoundUI(on) {
  $('sound').setAttribute('aria-pressed', String(on));
  $('waves').setAttribute(
    'd',
    on ? 'M16 9Q19 12 16 15M19 6Q25 12 19 18' : 'M16 10L21 15M16 15L21 10'
  );
}

function clearClatter() {
  clicks.forEach(clearTimeout);
  clicks = [];
}

function applyClatterGain() {
  if (!audio || !clatterGain) return;
  const target = clatterDucked ? 0.14 : 0.72;
  try {
    const now = audio.currentTime;
    clatterGain.gain.cancelScheduledValues(now);
    clatterGain.gain.setTargetAtTime(target, now, 0.04);
  } catch {
    try {
      clatterGain.gain.value = target;
    } catch {}
  }
}

function setClatterDucked(ducked) {
  clatterDucked = Boolean(ducked);
  applyClatterGain();
}

function ensureAudio() {
  if (audio && noise) return true;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return false;
  try {
    audio = new AudioCtx();
    const rate = audio.sampleRate;
    const len = Math.max(128, Math.floor(rate * 0.024));
    noise = audio.createBuffer(1, len, rate);
    const data = noise.getChannelData(0);
    // Warm mechanical Solari flap click: smoothed transient + damped woody thump.
    let lp1 = 0;
    let lp2 = 0;
    for (let i = 0; i < len; i++) {
      const t = i / rate;
      const white = Math.random() * 2 - 1;
      lp1 += 0.24 * (white - lp1);
      lp2 += 0.24 * (lp1 - lp2);
      const clickEnv = Math.exp(-t * 280);
      const thump =
        0.38 * Math.sin(2 * Math.PI * 680 * t) * Math.exp(-t * 210) +
        0.22 * Math.sin(2 * Math.PI * 1420 * t) * Math.exp(-t * 320);
      const fadeIn = i < 16 ? i / 16 : 1;
      data[i] = fadeIn * 0.16 * (lp2 * 1.15 * clickEnv + thump);
    }
    try {
      clatterFilter = audio.createBiquadFilter();
      clatterFilter.type = 'lowpass';
      clatterFilter.frequency.value = 1850;
      clatterFilter.Q.value = 0.7;
      clatterGain = audio.createGain();
      clatterGain.gain.value = clatterDucked ? 0.14 : 0.72;
      clatterFilter.connect(clatterGain);
      clatterGain.connect(audio.destination);
    } catch {
      clatterFilter = null;
      clatterGain = null;
    }
    return true;
  } catch {
    audio = null;
    noise = null;
    clatterFilter = null;
    clatterGain = null;
    return false;
  }
}

function clatter() {
  clearClatter();
  if (!isSoundOn() || !audio || !noise || motion.matches || document.hidden) return;
  for (let i = 0; i < 28; i++) {
    clicks.push(
      setTimeout(() => {
        if (!isSoundOn() || !audio || !noise || motion.matches || document.hidden) return;
        try {
          const src = audio.createBufferSource();
          src.buffer = noise;
          src.playbackRate.value = 0.82 + Math.random() * 0.36;
          src.connect(clatterFilter || audio.destination);
          src.start();
        } catch {}
      }, 75 + i * 26 + Math.random() * 18)
    );
  }
}

$('sound').onclick = () => {
  const on = !isSoundOn();
  if (!on) {
    setSoundUI(false);
    clearClatter();
    return;
  }
  if (!ensureAudio()) {
    setSoundUI(false);
    clearClatter();
    return;
  }
  setSoundUI(true);
  try {
    const resumed = audio.resume();
    if (resumed && typeof resumed.catch === 'function') {
      resumed.catch(() => {});
    }
  } catch {}
  clatter();
};

function arm() {
  clearTimeout(timer);
  timer = null;
  if (!paused && !document.hidden && !pass.open) {
    timer = setTimeout(() => show(1), SECONDS * 1000);
  }
}

function notifyRender() {
  const detail = Object.freeze({
    mode: boardMode,
    page,
    pages
  });
  for (let i = 0; i < renderListeners.length; i++) {
    try {
      renderListeners[i](detail);
    } catch {}
  }
}

function show(step) {
  const activeEntries = getActiveEntries();
  const activeSched = getActiveSchedule();
  pages = Math.max(1, Math.floor(activeEntries.length / 6));
  page = (page + step + pages) % pages;
  pageByMode[boardMode] = page;
  const arrivalsApi = typeof window !== 'undefined' ? window.IDGAFArrivals : null;
  rows.forEach(({ row, cells }, r) => {
    const idx = page * 6 + r;
    const entry = activeEntries[idx];
    const values = activeSched[idx];
    row.dataset.flightId = entry.id;
    row.dataset.boardKind = boardMode === 'arrivals' ? 'arrival' : 'departure';
    if (
      boardMode === 'arrivals' &&
      arrivalsApi &&
      typeof arrivalsApi.formatRowAriaLabel === 'function'
    ) {
      row.setAttribute('aria-label', arrivalsApi.formatRowAriaLabel('arrival', entry, values[0]));
    } else {
      row.setAttribute(
        'aria-label',
        values
          .map((v, i) => ['Time', 'Flight', 'Destination', 'Gate', 'Status'][i] + ' ' + v)
          .join(', ')
      );
    }
    cells.forEach((list, c) => {
      const visible = list.length ? isFieldVisible(list[0].parentElement) : false;
      list.forEach((tile, i) => {
        flap(tile, values[c][i] || ' ', r * 85 + c * 55 + i * 13 + Math.random() * 65, visible);
      });
    });
  });
  syncDots(pages);
  $('page').textContent = 'PAGE ' + pad2(page + 1) + ' / ' + pad2(pages);
  clatter();
  arm();
  notifyRender();
}

function pause(value) {
  paused = Boolean(value);
  $('pause').textContent = paused ? '' : 'II';
  $('pause').classList.toggle('play', paused);
  $('pause').setAttribute('aria-label', paused ? 'Resume rotation' : 'Pause rotation');
  arm();
}

function onMotionChange() {
  if (motion.matches) {
    settleAll();
    clearClatter();
    pause(true);
  } else if (!userPaused && paused) {
    pause(false);
  }
}

function onVisibilityChange() {
  if (document.hidden) {
    clearClatter();
    settleAll();
  }
  arm();
}

$('pause').onclick = () => {
  userPaused = !paused;
  pause(userPaused);
};
$('prev').onclick = () => show(-1);
$('next').onclick = () => show(1);
if (typeof motion.addEventListener === 'function') {
  motion.addEventListener('change', onMotionChange);
} else {
  motion.onchange = onMotionChange;
}
if (typeof compact.addEventListener === 'function') {
  compact.addEventListener('change', settleHiddenTiles);
} else {
  compact.onchange = settleHiddenTiles;
}
window.addEventListener('resize', settleHiddenTiles);
document.addEventListener('visibilitychange', onVisibilityChange);

function restorePassFocus() {
  const target = lastFocus && lastFocus.isConnected ? lastFocus : $('leave');
  lastFocus = null;
  if (target && typeof target.focus === 'function') {
    target.focus();
  }
}

function closePass() {
  if (!pass.open) return;
  pass.close();
  arm();
  restorePassFocus();
}

function getVisibleFlights() {
  const activeEntries = getActiveEntries();
  const activeSched = getActiveSchedule();
  const out = [];
  for (let r = 0; r < 6; r++) {
    const idx = page * 6 + r;
    const entry = activeEntries[idx];
    const values = activeSched[idx];
    if (!entry || !values) continue;
    out.push({
      id: entry.id,
      airline: entry.airline || 'IDGAF Airlines',
      time: values[0],
      flight: values[1],
      dest: values[2],
      origin: entry.origin || '',
      gate: values[3],
      status: values[4],
      fullDest: entry.fullDest || values[2],
      fullOrigin: entry.fullOrigin || entry.origin || '',
      fullStatus: entry.fullStatus || values[4],
      note: entry.note || '',
      kind: boardMode === 'arrivals' ? 'arrival' : 'departure'
    });
  }
  return out;
}

function buildFlightRecordByIndex(idx) {
  const entry = departures[idx];
  const values = schedule[idx];
  if (!entry || !values) return null;
  return {
    id: entry.id,
    airline: entry.airline || 'IDGAF Airlines',
    time: values[0],
    flight: values[1],
    dest: values[2],
    gate: values[3],
    status: values[4],
    fullDest: entry.fullDest || values[2],
    fullStatus: entry.fullStatus || values[4],
    note: entry.note || '',
    kind: 'departure'
  };
}

function openPassForFlight(flightRecord, opts) {
  const options = opts && typeof opts === 'object' ? opts : {};
  if (options.triggerEl) {
    lastFocus = options.triggerEl;
  }
  const target = flightRecord || buildFlightRecordByIndex(page * 6 + 2);
  if (!target) return null;
  const destUpper = String(target.dest || target.destination || '').toUpperCase();
  const flightCode = String(target.flight || '');
  const gateCode = String(target.gate || '');
  const timeCode = String(target.time || clock.format(new Date()).slice(0, 5));
  pass.dataset.flightId = target.id || '';
  $('dest').textContent = destUpper;
  $('details').textContent = flightCode + '  /  GATE ' + gateCode + '  /  ' + timeCode;
  for (let i = 0; i < passOpenListeners.length; i++) {
    try {
      passOpenListeners[i](target);
    } catch {}
  }
  if (!pass.open) pass.showModal();
  arm();
  return target;
}

function setMode(nextMode) {
  const targetMode = nextMode === 'arrivals' ? 'arrivals' : 'departures';
  if (targetMode === 'arrivals' && !ensureArrivalsData()) {
    return boardMode;
  }
  if (boardMode === targetMode) {
    return boardMode;
  }
  pageByMode[boardMode] = page;
  boardMode = targetMode;
  page = pageByMode[boardMode] || 0;
  clearClatter();
  settleAll();
  if (boardMode === 'arrivals' && pass.open) {
    pass.close();
  }
  show(0);
  return boardMode;
}

function goToFlightById(flightId) {
  if (typeof flightId !== 'string' || !flightId) {
    return { found: false, page: -1, rowIndex: -1, flight: null };
  }
  if (boardMode !== 'departures') {
    setMode('departures');
  }
  for (let i = 0; i < departures.length; i++) {
    if (departures[i] && departures[i].id === flightId) {
      const targetPage = Math.floor(i / 6);
      const rowIndex = i % 6;
      if (page !== targetPage) {
        page = targetPage;
        pageByMode.departures = page;
        show(0);
      }
      return {
        found: true,
        page: targetPage,
        rowIndex,
        flight: buildFlightRecordByIndex(i)
      };
    }
  }
  return { found: false, page: -1, rowIndex: -1, flight: null };
}

$('leave').onclick = () => {
  lastFocus = $('leave');
  if (boardMode === 'arrivals') {
    if (typeof arrivalsLeaveHandler === 'function') {
      const visible = getVisibleFlights();
      arrivalsLeaveHandler(visible[2] || visible[0] || null);
    }
    return;
  }
  let chosen = null;
  if (typeof selectedFlightResolver === 'function') {
    try {
      chosen = selectedFlightResolver();
    } catch {
      chosen = null;
    }
  }
  openPassForFlight(chosen || buildFlightRecordByIndex(page * 6 + 2), {
    triggerEl: $('leave')
  });
};
$('exit').href = EXIT_URL;
$('close').onclick = closePass;
pass.addEventListener('cancel', event => {
  event.preventDefault();
  closePass();
});
pass.addEventListener('close', () => {
  arm();
  if (lastFocus) restorePassFocus();
});
$('print').onclick = () => window.print();

window.IDGAFBoard = Object.freeze({
  getMode: () => boardMode,
  setMode,
  getPage: () => page,
  getPages: () => pages,
  getVisibleFlights,
  getAllDepartures: () => departures.slice(),
  getDefaultFlight: () => buildFlightRecordByIndex(page * 6 + 2),
  goToFlightById,
  openPassForFlight,
  closePass,
  setClatterDucked,
  setSelectedFlightResolver: fn => {
    selectedFlightResolver = typeof fn === 'function' ? fn : null;
  },
  setArrivalsLeaveHandler: fn => {
    arrivalsLeaveHandler = typeof fn === 'function' ? fn : null;
  },
  onRender: fn => {
    if (typeof fn === 'function') renderListeners.push(fn);
  },
  onPassOpen: fn => {
    if (typeof fn === 'function') passOpenListeners.push(fn);
  },
  settleAll
});

pause(paused);
show(0);
