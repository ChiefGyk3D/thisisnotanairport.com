(function (global) {
  'use strict';

  const INTERVAL_MS = 10000;
  const MIN_INTERVAL_MS = 150;

  const POSTERS = Object.freeze([
    Object.freeze({
      id: 'onlyvlans',
      sponsor: 'OnlyVLANs',
      tagline: 'OnlyVLANs. Exclusive content. Strictly segmented.',
      detail: '802.1Q trunk access sold separately. Broadcast domains never mingle in this lounge.',
      concourse: 'Concourse B / Tag 404',
      image: 'posters/onlyvlans.svg',
      alt: 'Parody airport poster for OnlyVLANs showing segmented VLAN 10, VLAN 20, and VLAN 69 rack slots with tagline Exclusive content. Strictly segmented.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'nordventing',
      sponsor: 'NordVenting',
      tagline: 'Route your eight-paragraph rant through 64 countries.',
      detail: 'Military-grade oversharing with a strict no-logs policy. Nobody read paragraph two anyway.',
      concourse: 'International Departures / Gate 64',
      image: 'posters/nordventing.svg',
      alt: 'Parody airport poster for NordVenting showing mountain peaks inside a shield and a 64-hop tunnel to /dev/null.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'betterhelpdesk',
      sponsor: 'BetterHelpDesk',
      tagline: 'Have you tried turning your feelings off and on again?',
      detail: 'Ticket #404992 closed as Working as Intended. Please take our 14-question satisfaction survey.',
      concourse: 'Concourse A / Tier 1 Support',
      image: 'posters/betterhelpdesk.svg',
      alt: 'Parody airport poster for BetterHelpDesk showing a support headset and checked boxes for cleared cache and closed wontfix.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'linkedout',
      sponsor: 'LinkedOut',
      tagline: 'Thrilled to announce I am leaving this thread forever.',
      detail: 'What missing my flight taught me about B2B SaaS synergy and resilience. Agree?',
      concourse: 'Executive Lounge / Thought Leadership',
      image: 'posters/linkedout.svg',
      alt: 'Parody airport poster for LinkedOut with an amber out badge and a bar chart comparing Ego +420% to Cares 0%.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'crowdstrife',
      sponsor: 'CrowdStrife',
      tagline: 'One Friday update. Every departure board in the terminal.',
      detail: 'Kernel-level disruption at 35,000 feet. Recovery key packed in your lost luggage.',
      concourse: 'Terminal Ops / Friday 4:59 PM',
      image: 'posters/crowdstrife.svg',
      alt: 'Parody airport poster for CrowdStrife showing a crashed terminal monitor stuck at rebooting 0 percent.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'dunning-kruger-u',
      sponsor: 'Dunning-Kruger University',
      tagline: 'Online PhD in whatever headline you just skimmed.',
      detail: 'Zero prerequisites. Immediate certainty. Free tuition if you start with "Actually..."',
      concourse: 'Concourse C / Higher Confidence',
      image: 'posters/dunning-kruger-u.svg',
      alt: 'Parody airport poster for Dunning-Kruger University with a graduation cap and a confidence curve pointing to You Are Here at the first peak.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'emotional-support-vpn',
      sponsor: 'Emotional Support VPN',
      tagline: 'Pretend you are in a timezone where nobody tagged you.',
      detail: 'Split-tunnel accountability at altitude. Certified for carry-on drama up to 23 kg.',
      concourse: 'Carry-On Compliance / Max 23 kg',
      image: 'posters/emotional-support-vpn.svg',
      alt: 'Parody airport poster for Emotional Support VPN showing concentric tunnel rings around an amber padlock connected to Not Here.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'spiritually-bankrupt',
      sponsor: 'Spiritually Bankrupt',
      tagline: 'Breathe in. Tap to pay.',
      detail: 'Please secure your own payment method before assisting other passengers.',
      concourse: 'Cabin Services / Row 0',
      image: 'posters/spiritually-bankrupt.svg',
      alt: 'Spiritually Bankrupt. Breathe in. Tap to pay. An oxygen mask accepts contactless payments.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'gate-spring',
      sponsor: 'Gate Spring',
      tagline: 'Same water. Now past security.',
      detail: 'You poured it out at 6:03. We sold it back to you at 6:07. Would you like to leave a tip?',
      concourse: 'Concourse H / H2O',
      image: 'posters/gate-spring.svg',
      alt: 'Gate Spring. Same water. Now past security. A nine-dollar price tag on a water bottle.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'milk-run',
      sponsor: 'Milk Run Airways',
      tagline: 'Dad left for milk? Earn miles.',
      detail: 'Family pooling is available as soon as the other account holder returns. Your balance has been pending since 1998.',
      concourse: 'Gate DAD / Departures only',
      image: 'posters/milk-run.svg',
      alt: 'Milk Run Airways. Dad left for milk? Earn miles. A missing dad notice on a milk carton.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'grass-pass',
      sponsor: 'GrassPass',
      tagline: 'Touch grass. Without going out.',
      detail: 'Your first blade is free. Cancel anytime by calling us from a landline during the vernal equinox.',
      concourse: 'Gate G01 / Indoor meadow',
      image: 'posters/grass-pass.svg',
      alt: 'GrassPass. Touch grass. Without going out. A tuft of lawn bursts through a phone.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'bagabond',
      sponsor: 'Bagabond',
      tagline: 'See the world. Separately.',
      detail: 'You landed in Columbus. Your bag just posted a photo from Lisbon with the caption "Needed this."',
      concourse: 'Carousel 6 / Eventually',
      image: 'posters/bagabond.svg',
      alt: 'Bagabond. See the world. Separately. A suitcase in sunglasses sports a Lisbon sticker.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'rackonomics',
      sponsor: 'Rackonomics',
      tagline: 'Save $9 a month. Spend $8K.',
      detail: 'My homelab pays for itself in 74 years, assuming electricity becomes free this afternoon.',
      concourse: 'Basement Level / Rack 42',
      image: 'posters/rackonomics.svg',
      alt: 'Rackonomics. Save $9 a month. Spend $8K. A gold coin leans against a server rack.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'oy-vey-airways',
      sponsor: 'Oy Vey Airways',
      tagline: 'Nonstop. For forty years.',
      detail: 'We are beginning our final descent into the Promised LAN. Please return your tablets to their original stone configuration.',
      concourse: 'Gate 613 / Desert Terminal',
      image: 'posters/oy-vey-airways.svg',
      alt: 'Oy Vey Airways. Nonstop. For forty years. A looping flight path over pyramids.',
      width: 800,
      height: 450,
    }),
    Object.freeze({
      id: 'mic-check',
      sponsor: 'Mic Check Rentals',
      tagline: 'Two mics. One shared brain cell.',
      detail: 'Our relationship advice studio seats two divorced men and the one woman they keep interrupting.',
      concourse: 'Food Court / Podcast Row',
      image: 'posters/mic-check.svg',
      alt: 'Mic Check Rentals. Two mics. One shared brain cell. Two microphones at the food court.',
      width: 800,
      height: 450,
    }),
  ]);

  function normalizeBasePath(basePath) {
    if (typeof basePath !== 'string' || basePath.length === 0) {
      return '';
    }
    const trimmed = basePath.trim();
    if (/^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(trimmed)) {
      throw new RangeError('IDGAFSponsors basePath must be a local relative or root-relative path.');
    }
    return trimmed.endsWith('/') ? trimmed : trimmed + '/';
  }

  function resolveContainer(containerEl) {
    if (typeof containerEl === 'string') {
      const found = document.querySelector(containerEl);
      if (!found) {
        throw new TypeError('IDGAFSponsors.mount: container selector did not match any element.');
      }
      return found;
    }
    if (containerEl && containerEl.nodeType === 1) {
      return containerEl;
    }
    throw new TypeError('IDGAFSponsors.mount requires an HTMLElement or valid CSS selector.');
  }

  function formatCounter(index, total) {
    const current = String(index + 1).padStart(2, '0');
    const max = String(total).padStart(2, '0');
    return 'POSTER ' + current + ' / ' + max;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (typeof text === 'string') {
      node.textContent = text;
    }
    return node;
  }

  function mount(containerEl, options) {
    const host = resolveContainer(containerEl);
    const opts = options && typeof options === 'object' ? options : {};
    const basePath = normalizeBasePath(opts.basePath || '');
    const intervalMs =
      typeof opts.intervalMs === 'number' && Number.isFinite(opts.intervalMs) && opts.intervalMs >= MIN_INTERVAL_MS
        ? opts.intervalMs
        : INTERVAL_MS;
    const total = POSTERS.length;

    const motionQuery =
      typeof global.matchMedia === 'function'
        ? global.matchMedia('(prefers-reduced-motion: reduce)')
        : { matches: false };

    let reducedMotion = Boolean(motionQuery.matches);
    let userPaused = false;
    let paused = reducedMotion;
    let view = opts.view === 'wall' ? 'wall' : 'carousel';
    let index =
      typeof opts.startIndex === 'number' && Number.isInteger(opts.startIndex)
        ? ((opts.startIndex % total) + total) % total
        : 0;
    let timerId = null;
    let destroyed = false;

    const root = el('div', 'poster-module');
    root.setAttribute('role', 'region');
    root.setAttribute('aria-roledescription', 'carousel');
    root.setAttribute('aria-label', 'Parody terminal sponsor posters');

    const header = el('div', 'poster-header');
    const badge = el('span', 'poster-badge', 'Parody Advertisement');
    const title = el('h2', 'poster-title', 'Terminal Concourse Sponsors');
    const counter = el('span', 'poster-counter', formatCounter(index, total));
    header.append(badge, title, counter);

    const disclaimer = el(
      'p',
      'poster-disclaimer',
      'Parody posters rendered locally. Strictly separate from genuine project links. Zero ad networks, tracking, or external requests.'
    );

    const stage = el('div', 'poster-stage');
    stage.setAttribute('aria-live', 'off');

    const slideNodes = POSTERS.map(function (poster, i) {
      const figure = el('figure', 'poster-slide');
      figure.setAttribute('data-poster-id', poster.id);
      figure.setAttribute('aria-roledescription', 'slide');
      figure.setAttribute('aria-label', String(i + 1) + ' of ' + String(total) + ': ' + poster.sponsor);

      const frame = el('div', 'poster-frame');
      const img = el('img', 'poster-img');
      img.setAttribute('src', basePath + poster.image);
      img.setAttribute('alt', poster.alt);
      img.setAttribute('width', String(poster.width));
      img.setAttribute('height', String(poster.height));
      img.setAttribute('decoding', 'async');
      frame.append(img);

      const caption = el('figcaption', 'poster-caption');
      const captionTop = el('div', 'poster-caption-top');
      const sponsor = el('h3', 'poster-sponsor', poster.sponsor);
      const meta = el('span', 'poster-meta', poster.concourse);
      captionTop.append(sponsor, meta);

      const tagline = el('p', 'poster-tagline', poster.tagline);
      const copy = el('p', 'poster-copy', poster.detail);
      caption.append(captionTop, tagline, copy);

      figure.append(frame, caption);
      stage.append(figure);
      return figure;
    });

    const controls = el('div', 'poster-controls');
    const navGroup = el('div', 'poster-nav-group');

    const prevBtn = el('button', 'poster-btn', 'Prev');
    prevBtn.setAttribute('type', 'button');
    prevBtn.setAttribute('aria-label', 'Previous parody poster');

    const pauseBtn = el('button', 'poster-btn', 'Pause');
    pauseBtn.setAttribute('type', 'button');

    const nextBtn = el('button', 'poster-btn', 'Next');
    nextBtn.setAttribute('type', 'button');
    nextBtn.setAttribute('aria-label', 'Next parody poster');

    const viewBtn = el('button', 'poster-btn', 'All ' + String(total) + ' posters');
    viewBtn.setAttribute('type', 'button');
    viewBtn.setAttribute('aria-pressed', 'false');

    navGroup.append(prevBtn, pauseBtn, nextBtn, viewBtn);

    const dotsWrap = el('div', 'poster-dots');
    dotsWrap.setAttribute('role', 'group');
    dotsWrap.setAttribute('aria-label', 'Select parody poster');

    const dotButtons = POSTERS.map(function (poster, i) {
      const dot = el('button', 'poster-dot');
      dot.setAttribute('type', 'button');
      dot.setAttribute('aria-label', 'Show poster ' + String(i + 1) + ' of ' + String(total) + ': ' + poster.sponsor);
      const pip = el('span', 'poster-dot-pip');
      pip.setAttribute('aria-hidden', 'true');
      dot.append(pip);
      dot.addEventListener('click', function () {
        if (view === 'wall') {
          view = 'carousel';
        }
        goTo(i, true);
      });
      dotsWrap.append(dot);
      return dot;
    });

    const stateNote = el('span', 'poster-state-note', '');
    const srStatus = el('div', 'poster-sr-only');
    srStatus.setAttribute('role', 'status');
    srStatus.setAttribute('aria-live', 'polite');
    srStatus.setAttribute('aria-atomic', 'true');

    controls.append(navGroup, dotsWrap, stateNote);
    root.append(header, disclaimer, stage, controls, srStatus);
    host.replaceChildren(root);

    function clearTimer() {
      if (timerId !== null) {
        global.clearTimeout(timerId);
        timerId = null;
      }
    }

    function armTimer() {
      clearTimer();
      if (destroyed || paused || view !== 'carousel' || document.hidden) {
        return;
      }
      timerId = global.setTimeout(function () {
        index = (index + 1) % total;
        render(false);
        armTimer();
      }, intervalMs);
    }

    function announce(message) {
      srStatus.textContent = '';
      srStatus.textContent = message;
    }

    function render(announceChange) {
      const isWall = view === 'wall';
      stage.classList.toggle('poster-stage--wall', isWall);
      counter.textContent = isWall ? 'ALL ' + String(total) + ' POSTERS' : formatCounter(index, total);

      slideNodes.forEach(function (slide, i) {
        const active = isWall || i === index;
        slide.classList.toggle('poster-slide--active', active);
        slide.setAttribute('aria-hidden', active ? 'false' : 'true');
      });

      dotButtons.forEach(function (dot, i) {
        const current = !isWall && i === index;
        dot.classList.toggle('poster-dot--active', current);
        if (current) {
          dot.setAttribute('aria-current', 'true');
        } else {
          dot.removeAttribute('aria-current');
        }
      });

      pauseBtn.textContent = paused ? 'Resume' : 'Pause';
      pauseBtn.setAttribute('aria-pressed', paused ? 'true' : 'false');
      pauseBtn.setAttribute('aria-label', paused ? 'Resume parody poster rotation' : 'Pause parody poster rotation');

      viewBtn.textContent = isWall ? 'Single billboard' : 'All ' + String(total) + ' posters';
      viewBtn.setAttribute('aria-pressed', isWall ? 'true' : 'false');

      if (isWall) {
        stateNote.textContent = 'GALLERY VIEW';
      } else if (paused && reducedMotion && !userPaused) {
        stateNote.textContent = 'PAUSED (REDUCED MOTION)';
      } else if (paused) {
        stateNote.textContent = 'PAUSED';
      } else if (document.hidden) {
        stateNote.textContent = 'PAUSED (TAB HIDDEN)';
      } else {
        stateNote.textContent = 'ROTATING';
      }

      if (announceChange) {
        if (isWall) {
          announce('Showing all ' + String(total) + ' parody sponsor posters.');
        } else {
          const activePoster = POSTERS[index];
          announce(
            'Parody poster ' +
              String(index + 1) +
              ' of ' +
              String(total) +
              ': ' +
              activePoster.sponsor +
              '. ' +
              activePoster.tagline
          );
        }
      }
    }

    function goTo(targetIndex, announceChange) {
      if (destroyed) {
        return;
      }
      index = ((targetIndex % total) + total) % total;
      render(Boolean(announceChange));
      armTimer();
    }

    function next(announceChange) {
      goTo(index + 1, announceChange);
    }

    function prev(announceChange) {
      goTo(index - 1, announceChange);
    }

    function setPaused(value, fromUser) {
      if (destroyed) {
        return;
      }
      paused = Boolean(value);
      if (fromUser) {
        userPaused = paused;
      }
      render(false);
      if (fromUser) {
        announce(paused ? 'Parody poster rotation paused.' : 'Parody poster rotation resumed.');
      }
      armTimer();
    }

    function setView(nextView) {
      if (destroyed) {
        return;
      }
      view = nextView === 'wall' ? 'wall' : 'carousel';
      render(true);
      armTimer();
    }

    function onVisibilityChange() {
      if (destroyed) {
        return;
      }
      render(false);
      armTimer();
    }

    function onMotionChange(event) {
      if (destroyed) {
        return;
      }
      reducedMotion = Boolean(event.matches);
      if (reducedMotion) {
        paused = true;
      } else if (!userPaused) {
        paused = false;
      }
      render(false);
      armTimer();
    }

    function onKeyDown(event) {
      if (destroyed || view !== 'carousel') {
        return;
      }
      if (event.altKey || event.ctrlKey || event.metaKey) {
        return;
      }
      if (event.key === 'ArrowRight') {
        event.preventDefault();
        next(true);
      } else if (event.key === 'ArrowLeft') {
        event.preventDefault();
        prev(true);
      } else if (event.key === 'Home') {
        event.preventDefault();
        goTo(0, true);
      } else if (event.key === 'End') {
        event.preventDefault();
        goTo(total - 1, true);
      }
    }

    prevBtn.addEventListener('click', function () {
      if (view === 'wall') {
        view = 'carousel';
      }
      prev(true);
    });

    nextBtn.addEventListener('click', function () {
      if (view === 'wall') {
        view = 'carousel';
      }
      next(true);
    });

    pauseBtn.addEventListener('click', function () {
      setPaused(!paused, true);
    });

    viewBtn.addEventListener('click', function () {
      setView(view === 'wall' ? 'carousel' : 'wall');
    });

    root.addEventListener('keydown', onKeyDown);
    document.addEventListener('visibilitychange', onVisibilityChange);
    if (typeof motionQuery.addEventListener === 'function') {
      motionQuery.addEventListener('change', onMotionChange);
    } else if (typeof motionQuery.addListener === 'function') {
      motionQuery.addListener(onMotionChange);
    }

    render(false);
    armTimer();

    return {
      next: function () {
        next(false);
      },
      prev: function () {
        prev(false);
      },
      goTo: function (i) {
        goTo(i, false);
      },
      pause: function () {
        setPaused(true, true);
      },
      resume: function () {
        setPaused(false, true);
      },
      togglePause: function () {
        setPaused(!paused, true);
      },
      setView: setView,
      getState: function () {
        return {
          index: index,
          total: total,
          sponsor: POSTERS[index].sponsor,
          id: POSTERS[index].id,
          paused: paused,
          reducedMotion: reducedMotion,
          view: view,
          timerArmed: timerId !== null,
          destroyed: destroyed,
        };
      },
      destroy: function () {
        if (destroyed) {
          return;
        }
        destroyed = true;
        clearTimer();
        root.removeEventListener('keydown', onKeyDown);
        document.removeEventListener('visibilitychange', onVisibilityChange);
        if (typeof motionQuery.removeEventListener === 'function') {
          motionQuery.removeEventListener('change', onMotionChange);
        } else if (typeof motionQuery.removeListener === 'function') {
          motionQuery.removeListener(onMotionChange);
        }
        host.replaceChildren();
      },
    };
  }

  global.IDGAFSponsors = Object.freeze({
    POSTERS: POSTERS,
    INTERVAL_MS: INTERVAL_MS,
    mount: mount,
  });
})(window);
