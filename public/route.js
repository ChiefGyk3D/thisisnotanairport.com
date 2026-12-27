(() => {
  'use strict';

  const CHIME_FREQS_HZ = [392.0, 493.88, 587.33, 783.99];
  const PA_ID_RE = /^pa-[0-9]{2}-[a-z0-9-]+$/;

  const printBtn = document.getElementById('route-print');
  if (printBtn) {
    printBtn.addEventListener('click', () => {
      if (typeof window.print === 'function') {
        window.print();
      }
    });
  }

  const paBtn = document.getElementById('route-pa-play');
  const paStatus = document.getElementById('route-pa-status');
  const paSection = paBtn ? paBtn.closest('.route-pa') : null;
  if (!paBtn || !paStatus) {
    return;
  }

  let playbackToken = 0;
  let activeCtx = null;
  let activeAudio = null;
  let activeTimer = null;

  function setStatus(text) {
    paStatus.textContent = text;
  }

  function clearActiveResources() {
    if (activeTimer !== null) {
      window.clearTimeout(activeTimer);
      activeTimer = null;
    }
    if (activeAudio) {
      try {
        activeAudio.pause();
        activeAudio.removeAttribute('src');
        activeAudio.load();
      } catch (_err) {
        // Ignore teardown errors on already-stopped audio elements.
      }
      activeAudio = null;
    }
    if (activeCtx) {
      try {
        activeCtx.close();
      } catch (_err) {
        // Ignore context close errors if already closed.
      }
      activeCtx = null;
    }
  }

  function stopPlayback(statusMessage) {
    playbackToken += 1;
    clearActiveResources();
    paBtn.setAttribute('aria-pressed', 'false');
    paBtn.textContent = 'Play Gate PA Chime';
    if (paSection) {
      paSection.classList.remove('is-active');
    }
    if (statusMessage) {
      setStatus(statusMessage);
    }
  }

  function playChime() {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (typeof AudioCtx !== 'function') {
      return false;
    }
    try {
      const ctx = new AudioCtx();
      activeCtx = ctx;
      const now = ctx.currentTime + 0.02;
      CHIME_FREQS_HZ.forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const start = now + idx * 0.22;
        const end = start + 0.42;
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, start);
        gain.gain.setValueAtTime(0.0001, start);
        gain.gain.exponentialRampToValueAtTime(0.14, start + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, end);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(start);
        osc.stop(end + 0.02);
      });
      return true;
    } catch (_err) {
      return false;
    }
  }

  function startPlayback() {
    const token = playbackToken + 1;
    playbackToken = token;
    clearActiveResources();

    paBtn.setAttribute('aria-pressed', 'true');
    paBtn.textContent = 'Stop Gate PA';
    if (paSection) {
      paSection.classList.add('is-active');
    }

    const chimePlayed = playChime();
    const paId = paBtn.getAttribute('data-pa-id') || '';
    const audioReady = paBtn.getAttribute('data-audio-ready') === 'true';

    if (audioReady && PA_ID_RE.test(paId) && typeof window.Audio === 'function') {
      setStatus('Playing gate PA chime and announcement...');
      activeTimer = window.setTimeout(() => {
        if (playbackToken !== token) {
          return;
        }
        const clip = new window.Audio(`../audio/${paId}.mp3`);
        activeAudio = clip;
        clip.addEventListener('ended', () => {
          if (playbackToken === token) {
            stopPlayback('Gate PA announcement complete. Transcript remains visible above.');
          }
        });
        clip.addEventListener('error', () => {
          if (playbackToken === token) {
            stopPlayback('Voice clip unavailable; full gate PA transcript remains visible above.');
          }
        });
        const maybePromise = clip.play();
        if (maybePromise && typeof maybePromise.catch === 'function') {
          maybePromise.catch(() => {
            if (playbackToken === token) {
              stopPlayback('Audio playback blocked or unavailable; full gate PA transcript remains visible above.');
            }
          });
        }
      }, 1150);
      return;
    }

    if (chimePlayed) {
      setStatus('Gate PA chime sounded. Voice clip unavailable in this build; full transcript shown above.');
    } else {
      setStatus('Audio unavailable in this browser. Full gate PA transcript shown above.');
    }

    activeTimer = window.setTimeout(() => {
      if (playbackToken === token) {
        stopPlayback('Gate PA chime complete. Full transcript remains visible above.');
      }
    }, 3500);
  }

  paBtn.addEventListener('click', () => {
    if (paBtn.getAttribute('aria-pressed') === 'true') {
      stopPlayback('Gate PA stopped. Transcript remains visible above.');
    } else {
      startPlayback();
    }
  });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden && paBtn.getAttribute('aria-pressed') === 'true') {
      stopPlayback('Gate PA paused when tab went to background.');
    }
  });

  window.addEventListener('pagehide', () => {
    if (paBtn.getAttribute('aria-pressed') === 'true') {
      stopPlayback();
    }
  });
})();
