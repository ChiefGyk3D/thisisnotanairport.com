const $ = id => document.getElementById(id);
const widths = [5, 8, 15, 3, 12];
const pages = flights.length / 6;
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const compact = matchMedia('(max-width: 760px)');
const pass = document.querySelector('dialog');
let paused = motion.matches;
let page = 0;
let timer = null;
let audio = null;
let noise = null;
let clicks = [];
let lastFocus = null;
const tileState = new WeakMap();
const pad2 = n => String(n).padStart(2, '0');
const clock = new Intl.DateTimeFormat('en-GB', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23'
});
const tick = () => {
  document.querySelector('time').textContent = clock.format(new Date());
};
tick();
setInterval(tick, 1000);
const start = Math.ceil(Date.now() / 300000) * 300000 - 900000;
const schedule = flights.map(([flight, dest, gate, status], i) => [
  clock.format(start + i * 300000).slice(0, 5),
  flight,
  dest.toUpperCase(),
  gate,
  status.toUpperCase()
]);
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
const dots = Array.from({ length: pages }, () => element($('dots'), 'i', ''));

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

function ensureAudio() {
  if (audio && noise) return true;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return false;
  try {
    audio = new AudioCtx();
    noise = audio.createBuffer(1, Math.floor(audio.sampleRate * 0.04), audio.sampleRate);
    const data = noise.getChannelData(0);
    for (let i = 0; i < data.length; i++) {
      data[i] = (Math.random() - 0.5) * 0.29 * Math.exp((-i * 8) / data.length);
    }
    return true;
  } catch {
    audio = null;
    noise = null;
    return false;
  }
}

function clatter() {
  clearClatter();
  if (!isSoundOn() || !audio || !noise || motion.matches || document.hidden) return;
  for (let i = 0; i < 32; i++) {
    clicks.push(
      setTimeout(() => {
        if (!isSoundOn() || !audio || !noise || motion.matches || document.hidden) return;
        try {
          const src = audio.createBufferSource();
          src.buffer = noise;
          src.playbackRate.value = 0.65 + Math.random();
          src.connect(audio.destination);
          src.start();
        } catch {}
      }, 80 + i * 25 + Math.random() * 20)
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

function show(step) {
  page = (page + step + pages) % pages;
  rows.forEach(({ row, cells }, r) => {
    const values = schedule[page * 6 + r];
    row.setAttribute(
      'aria-label',
      values
        .map((v, i) => ['Time', 'Flight', 'Destination', 'Gate', 'Status'][i] + ' ' + v)
        .join(', ')
    );
    cells.forEach((list, c) => {
      const visible = list.length ? isFieldVisible(list[0].parentElement) : false;
      list.forEach((tile, i) => {
        flap(tile, values[c][i] || ' ', r * 85 + c * 55 + i * 13 + Math.random() * 65, visible);
      });
    });
  });
  dots.forEach((dot, i) => {
    dot.className = i === page ? 'on' : '';
  });
  $('page').textContent = 'PAGE ' + pad2(page + 1) + ' / ' + pad2(pages);
  clatter();
  arm();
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
  }
}

function onVisibilityChange() {
  if (document.hidden) {
    clearClatter();
    settleAll();
  }
  arm();
}

$('pause').onclick = () => pause(!paused);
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

$('leave').onclick = () => {
  lastFocus =
    document.activeElement instanceof HTMLElement && document.activeElement !== document.body
      ? document.activeElement
      : $('leave');
  const [time, flight, dest, gate] = schedule[page * 6 + 2];
  $('dest').textContent = dest;
  $('details').textContent = flight + '  /  GATE ' + gate + '  /  ' + time;
  if (!pass.open) pass.showModal();
  arm();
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
pause(paused);
show(0);
