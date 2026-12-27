(function (global) {
  'use strict';

  var STORAGE_KEY = 'idgaf_rewards_v1';
  var SCHEMA_VERSION = 1;
  var MAX_BAGGAGE_KG = 1000000;
  var MAX_COUNTER = 1000000000;
  var MAX_ACTIVE_TICK_SECONDS = 5;
  var MAX_SINGLE_ACTIVE_EVENT_SECONDS = 86400;
  var ACTIVE_TIME_TARGET_SECONDS = 1800;
  var ACTIVE_PERSIST_INTERVAL_SECONDS = 15;
  var MAX_SEEN_ACTION_IDS = 1000;

  var REASON_IDS = Object.freeze([
    'disagreement',
    'oppression',
    'years_of_loyalty',
    'ai_use',
    'linux_distro',
    'politics',
    'free_support',
    'six_seconds',
    'customer_service',
    'other'
  ]);

  var REASON_ALIASES = Object.create(null);
  REASON_ALIASES.disagreement = 'disagreement';
  REASON_ALIASES.oppression = 'oppression';
  REASON_ALIASES.mistaking_disagreement_for_oppression = 'oppression';
  REASON_ALIASES['mistaking-disagreement-for-oppression'] = 'oppression';
  REASON_ALIASES.years_of_loyalty = 'years_of_loyalty';
  REASON_ALIASES['years-of-loyalty'] = 'years_of_loyalty';
  REASON_ALIASES.loyalty = 'years_of_loyalty';
  REASON_ALIASES.ai_use = 'ai_use';
  REASON_ALIASES['ai-use'] = 'ai_use';
  REASON_ALIASES.ai = 'ai_use';
  REASON_ALIASES.linux_distro = 'linux_distro';
  REASON_ALIASES['linux-distro'] = 'linux_distro';
  REASON_ALIASES.linux = 'linux_distro';
  REASON_ALIASES.politics = 'politics';
  REASON_ALIASES.free_support = 'free_support';
  REASON_ALIASES['free-support'] = 'free_support';
  REASON_ALIASES.six_seconds = 'six_seconds';
  REASON_ALIASES['six-seconds'] = 'six_seconds';
  REASON_ALIASES.customer_service = 'customer_service';
  REASON_ALIASES['customer-service'] = 'customer_service';
  REASON_ALIASES.other = 'other';

  var ACHIEVEMENT_DEFS = Object.freeze([
    Object.freeze({
      id: 'first_class_asshole',
      title: 'First Class Asshole',
      requirement: 'Complete your first departure',
      flavor: 'Announced your exit with full ceremony.',
      target: 1
    }),
    Object.freeze({
      id: 'frequent_fucker',
      title: 'Frequent Fucker',
      requirement: 'Complete 5 departures',
      flavor: 'Five dramatic exits and still looking for an audience.',
      target: 5
    }),
    Object.freeze({
      id: 'hotel_california',
      title: 'Hotel California',
      requirement: 'Return after swearing you left',
      flavor: 'You can check out any time you like, yet here you are.',
      target: 2
    }),
    Object.freeze({
      id: 'main_character',
      title: 'Main Character',
      requirement: 'Generate 10 boarding passes',
      flavor: 'Ten passes issued for an audience of zero.',
      target: 10
    }),
    Object.freeze({
      id: 'baggage_handler',
      title: 'Baggage Handler',
      requirement: 'Check over 500 kg of emotional baggage',
      flavor: 'Exceeded the 23 kg allowance by a compact sedan.',
      target: 501
    }),
    Object.freeze({
      id: 'mile_high_club',
      title: 'Mile High Club',
      requirement: 'Select seat 69B',
      flavor: 'Nice. Still reassigned to the last middle seat.',
      target: 1
    }),
    Object.freeze({
      id: 'arch_angel',
      title: 'Arch Angel',
      requirement: 'Leave over Linux distro choices',
      flavor: 'I use Arch, btw, and I am unfollowing.',
      target: 1
    }),
    Object.freeze({
      id: 'certified_professional',
      title: 'Certified Professional',
      requirement: 'Use all 10 departure reasons',
      flavor: 'Mastered every approved excuse for storming out.',
      target: REASON_IDS.length
    }),
    Object.freeze({
      id: 'terminally_online',
      title: 'Terminally Online',
      requirement: 'Spend 30 active minutes in the terminal',
      flavor: 'Half an hour in a fake airport. Touch grass at Gate G01.',
      target: ACTIVE_TIME_TARGET_SECONDS
    }),
    Object.freeze({
      id: 'i_know_the_owner',
      title: 'I Know The Owner',
      requirement: 'Tap Renegade Tux 10 times',
      flavor: 'He still is not upgrading you out of Economy Minus.',
      target: 10
    }),
    Object.freeze({
      id: 'fiscal_irresponsibility',
      title: 'Fiscal Irresponsibility',
      requirement: 'Heard the ultra-rare Formal Apology announcing Terminal 2.',
      flavor: 'You caught the legendary PA apology. Still zero actual benefits.',
      target: 1
    })
  ]);

  var TIERS = Object.freeze([
    Object.freeze({
      id: 'standby_nobody',
      name: 'Standby Nobody',
      minAchievements: 0,
      actualBenefits: 0,
      tagline: 'Basic boarding privileges: none.',
      benefits: Object.freeze([
        'Priority access to the exit you already found.',
        'Zero miles earned per dramatic paragraph.'
      ])
    }),
    Object.freeze({
      id: 'bronze_bystander',
      name: 'Bronze Bystander',
      minAchievements: 1,
      actualBenefits: 0,
      tagline: 'You announced it once. Nobody clapped.',
      benefits: Object.freeze([
        'Complimentary permission to keep scrolling.',
        'Unupgraded middle seat eligibility beside the lavatory.'
      ])
    }),
    Object.freeze({
      id: 'silver_sigh',
      name: 'Silver Sigh',
      minAchievements: 3,
      actualBenefits: 0,
      tagline: 'Recognized by gate staff as that person again.',
      benefits: Object.freeze([
        'Expedited routing directly to the complaint shredder.',
        'Same-day confirmation that nobody asked.'
      ])
    }),
    Object.freeze({
      id: 'gold_grievance',
      name: 'Gold Grievance',
      minAchievements: 6,
      actualBenefits: 0,
      tagline: 'High-volume departure announcer.',
      benefits: Object.freeze([
        'Guaranteed boarding group 99 (last).',
        'Dedicated imaginary lounge with zero chairs.'
      ])
    }),
    Object.freeze({
      id: 'platinum_frequent_fucker',
      name: 'Platinum Frequent Fucker',
      minAchievements: 10,
      actualBenefits: 0,
      tagline: 'Top loyalty tier reached. Still zero actual benefits.',
      benefits: Object.freeze([
        'Lifetime status worth $0.00 in cash or sympathy.',
        'Permanent standby reserve on Flight STFU 69.'
      ])
    })
  ]);

  function hasOwn(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function createEmptyAchievements() {
    var map = Object.create(null);
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      map[ACHIEVEMENT_DEFS[i].id] = false;
    }
    return map;
  }

  function createDefaultState() {
    return {
      v: SCHEMA_VERSION,
      counters: {
        visits: 0,
        departures: 0,
        passes: 0,
        tuxTaps: 0,
        activeSeconds: 0,
        maxBaggageKg: 0
      },
      reasonIds: [],
      achievements: createEmptyAchievements()
    };
  }

  function sanitizeInt(value, maxVal) {
    if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) {
      return 0;
    }
    return Math.min(Math.floor(value), maxVal);
  }

  function sanitizeBaggage(value) {
    if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) {
      return 0;
    }
    var bounded = Math.min(value, MAX_BAGGAGE_KG);
    return Math.round(bounded * 100) / 100;
  }

  function normalizeReasonId(raw) {
    if (typeof raw !== 'string') {
      return null;
    }
    var key = raw.trim().toLowerCase();
    if (!key || key.length > 64) {
      return null;
    }
    return hasOwn(REASON_ALIASES, key) ? REASON_ALIASES[key] : null;
  }

  function normalizeSeatCode(raw) {
    if (typeof raw !== 'string') {
      return null;
    }
    var trimmed = raw.trim().toUpperCase();
    return trimmed === '69B' ? '69B' : null;
  }

  function sanitizeReasonList(rawList) {
    var seen = Object.create(null);
    if (Array.isArray(rawList)) {
      for (var i = 0; i < rawList.length; i++) {
        var canonical = normalizeReasonId(rawList[i]);
        if (canonical) {
          seen[canonical] = true;
        }
      }
    }
    var ordered = [];
    for (var j = 0; j < REASON_IDS.length; j++) {
      if (seen[REASON_IDS[j]]) {
        ordered.push(REASON_IDS[j]);
      }
    }
    return ordered;
  }

  function sanitizePersistedState(raw) {
    var clean = createDefaultState();
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
      return clean;
    }
    var counters = raw.counters && typeof raw.counters === 'object' ? raw.counters : {};
    clean.counters.visits = sanitizeInt(counters.visits, MAX_COUNTER);
    clean.counters.departures = sanitizeInt(counters.departures, MAX_COUNTER);
    clean.counters.passes = sanitizeInt(counters.passes, MAX_COUNTER);
    clean.counters.tuxTaps = sanitizeInt(counters.tuxTaps, MAX_COUNTER);
    clean.counters.activeSeconds = sanitizeInt(counters.activeSeconds, MAX_COUNTER);
    clean.counters.maxBaggageKg = sanitizeBaggage(counters.maxBaggageKg);
    clean.reasonIds = sanitizeReasonList(raw.reasonIds);

    var rawAch = raw.achievements && typeof raw.achievements === 'object' ? raw.achievements : {};
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      var id = ACHIEVEMENT_DEFS[i].id;
      clean.achievements[id] = rawAch[id] === true;
    }
    return clean;
  }

  function serializeForStorage(current) {
    var safeAchievements = {};
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      var id = ACHIEVEMENT_DEFS[i].id;
      safeAchievements[id] = current.achievements[id] === true;
    }
    return JSON.stringify({
      v: SCHEMA_VERSION,
      counters: {
        visits: sanitizeInt(current.counters.visits, MAX_COUNTER),
        departures: sanitizeInt(current.counters.departures, MAX_COUNTER),
        passes: sanitizeInt(current.counters.passes, MAX_COUNTER),
        tuxTaps: sanitizeInt(current.counters.tuxTaps, MAX_COUNTER),
        activeSeconds: sanitizeInt(current.counters.activeSeconds, MAX_COUNTER),
        maxBaggageKg: sanitizeBaggage(current.counters.maxBaggageKg)
      },
      reasonIds: sanitizeReasonList(current.reasonIds),
      achievements: safeAchievements
    });
  }

  function getLocalStorageHandle() {
    try {
      var storage = global.localStorage;
      if (
        !storage ||
        typeof storage.getItem !== 'function' ||
        typeof storage.setItem !== 'function' ||
        typeof storage.removeItem !== 'function'
      ) {
        return null;
      }
      return storage;
    } catch (_err) {
      return null;
    }
  }

  var storageMode = 'localStorage';
  var state = createDefaultState();
  var sessionVisitCounted = false;
  var sessionReturnCounted = false;
  var resetClean = false;
  var lastPersistedActiveSeconds = 0;
  var seenActionIds = [];
  var seenActionMap = Object.create(null);
  var mountedViews = [];
  var mountCounter = 0;
  var lastVisibleTickMs = null;

  function loadInitialState() {
    var storage = getLocalStorageHandle();
    if (!storage) {
      storageMode = 'memory';
      return createDefaultState();
    }
    try {
      var rawText = storage.getItem(STORAGE_KEY);
      if (rawText === null || rawText === undefined || rawText === '') {
        storageMode = 'localStorage';
        return createDefaultState();
      }
      var parsed = JSON.parse(rawText);
      storageMode = 'localStorage';
      return sanitizePersistedState(parsed);
    } catch (_err) {
      if (_err instanceof SyntaxError) {
        return createDefaultState();
      }
      storageMode = 'memory';
      return createDefaultState();
    }
  }

  function persistState() {
    var storage = getLocalStorageHandle();
    if (!storage) {
      storageMode = 'memory';
      return false;
    }
    try {
      storage.setItem(STORAGE_KEY, serializeForStorage(state));
      storageMode = 'localStorage';
      lastPersistedActiveSeconds = state.counters.activeSeconds;
      return true;
    } catch (_err) {
      storageMode = 'memory';
      return false;
    }
  }

  function removePersistedState() {
    var storage = getLocalStorageHandle();
    if (!storage) {
      storageMode = 'memory';
      return false;
    }
    try {
      storage.removeItem(STORAGE_KEY);
      return true;
    } catch (_err) {
      storageMode = 'memory';
      return false;
    }
  }

  function evaluateAchievements() {
    var newlyUnlocked = [];
    var checks = {
      first_class_asshole: state.counters.departures >= 1,
      frequent_fucker: state.counters.departures >= 5,
      hotel_california: state.counters.visits >= 2,
      main_character: state.counters.passes >= 10,
      baggage_handler: state.counters.maxBaggageKg > 500,
      mile_high_club: state.achievements.mile_high_club === true,
      arch_angel: state.reasonIds.indexOf('linux_distro') !== -1,
      certified_professional: state.reasonIds.length >= REASON_IDS.length,
      terminally_online: state.counters.activeSeconds >= ACTIVE_TIME_TARGET_SECONDS,
      i_know_the_owner: state.counters.tuxTaps >= 10,
      fiscal_irresponsibility: state.achievements.fiscal_irresponsibility === true
    };

    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      var id = ACHIEVEMENT_DEFS[i].id;
      if (!state.achievements[id] && checks[id]) {
        state.achievements[id] = true;
        newlyUnlocked.push(id);
      }
    }
    return newlyUnlocked;
  }

  function countUnlocked() {
    var total = 0;
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      if (state.achievements[ACHIEVEMENT_DEFS[i].id]) {
        total += 1;
      }
    }
    return total;
  }

  function resolveTier(unlockedCount) {
    var currentIndex = 0;
    for (var i = 0; i < TIERS.length; i++) {
      if (unlockedCount >= TIERS[i].minAchievements) {
        currentIndex = i;
      }
    }
    var current = TIERS[currentIndex];
    var next = currentIndex + 1 < TIERS.length ? TIERS[currentIndex + 1] : null;
    return {
      tier: Object.freeze({
        id: current.id,
        name: current.name,
        minAchievements: current.minAchievements,
        actualBenefits: 0,
        tagline: current.tagline,
        benefits: current.benefits.slice()
      }),
      nextTier: next
        ? Object.freeze({
            id: next.id,
            name: next.name,
            minAchievements: next.minAchievements,
            remaining: Math.max(0, next.minAchievements - unlockedCount)
          })
        : null
    };
  }

  function buildAchievementSnapshots() {
    var list = [];
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      var def = ACHIEVEMENT_DEFS[i];
      var unlocked = state.achievements[def.id] === true;
      var progress = 0;
      var progressText = '';

      if (def.id === 'first_class_asshole') {
        progress = Math.min(state.counters.departures, 1);
        progressText = progress + ' / 1 departure';
      } else if (def.id === 'frequent_fucker') {
        progress = Math.min(state.counters.departures, 5);
        progressText = progress + ' / 5 departures';
      } else if (def.id === 'hotel_california') {
        progress = unlocked ? 2 : Math.min(state.counters.visits, 2);
        progressText = progress + ' / 2 visits';
      } else if (def.id === 'main_character') {
        progress = Math.min(state.counters.passes, 10);
        progressText = progress + ' / 10 passes';
      } else if (def.id === 'baggage_handler') {
        progress = unlocked ? 501 : Math.min(state.counters.maxBaggageKg, 500);
        progressText = state.counters.maxBaggageKg + ' / >500 kg';
      } else if (def.id === 'mile_high_club') {
        progress = unlocked ? 1 : 0;
        progressText = unlocked ? 'Seat 69B logged' : '0 / 1 (seat 69B)';
      } else if (def.id === 'arch_angel') {
        progress = unlocked ? 1 : 0;
        progressText = unlocked ? 'Linux reason logged' : '0 / 1 (Linux reason)';
      } else if (def.id === 'certified_professional') {
        progress = state.reasonIds.length;
        progressText = progress + ' / ' + REASON_IDS.length + ' reasons';
      } else if (def.id === 'terminally_online') {
        progress = Math.min(state.counters.activeSeconds, ACTIVE_TIME_TARGET_SECONDS);
        var activeMinutes = Math.floor(state.counters.activeSeconds / 60);
        progressText = Math.min(activeMinutes, 30) + ' / 30 active min';
      } else if (def.id === 'i_know_the_owner') {
        progress = Math.min(state.counters.tuxTaps, 10);
        progressText = progress + ' / 10 Tux taps';
      } else if (def.id === 'fiscal_irresponsibility') {
        progress = unlocked ? 1 : 0;
        progressText = unlocked ? 'Formal Apology heard' : '0 / 1 (ultra-rare PA)';
      }

      list.push(
        Object.freeze({
          id: def.id,
          title: def.title,
          requirement: def.requirement,
          flavor: def.flavor,
          unlocked: unlocked,
          progress: progress,
          target: def.target,
          progressText: progressText
        })
      );
    }
    return Object.freeze(list);
  }

  function getState() {
    var unlockedCount = countUnlocked();
    var tierInfo = resolveTier(unlockedCount);
    var achCopy = {};
    for (var i = 0; i < ACHIEVEMENT_DEFS.length; i++) {
      var id = ACHIEVEMENT_DEFS[i].id;
      achCopy[id] = state.achievements[id] === true;
    }

    return Object.freeze({
      version: SCHEMA_VERSION,
      storageKey: STORAGE_KEY,
      storageMode: storageMode,
      counters: Object.freeze({
        visits: state.counters.visits,
        departures: state.counters.departures,
        passes: state.counters.passes,
        tuxTaps: state.counters.tuxTaps,
        activeSeconds: state.counters.activeSeconds,
        maxBaggageKg: state.counters.maxBaggageKg
      }),
      reasonIds: Object.freeze(state.reasonIds.slice()),
      achievements: Object.freeze(achCopy),
      unlockedCount: unlockedCount,
      totalCount: ACHIEVEMENT_DEFS.length,
      tier: tierInfo.tier,
      nextTier: tierInfo.nextTier
    });
  }

  function getAchievements() {
    return buildAchievementSnapshots();
  }

  function isDuplicateAction(type, meta) {
    if (!meta || typeof meta !== 'object') {
      return false;
    }
    if (typeof meta.actionId !== 'string') {
      return false;
    }
    var trimmed = meta.actionId.trim();
    if (!trimmed) {
      return false;
    }
    var dedupeKey = type + ':' + trimmed;
    if (hasOwn(seenActionMap, dedupeKey)) {
      return true;
    }
    seenActionMap[dedupeKey] = true;
    seenActionIds.push(dedupeKey);
    if (seenActionIds.length > MAX_SEEN_ACTION_IDS) {
      var evicted = seenActionIds.shift();
      delete seenActionMap[evicted];
    }
    return false;
  }

  function applyReasonFromMeta(meta) {
    if (!meta || typeof meta !== 'object') {
      return false;
    }
    var candidate = typeof meta.reasonId === 'string' ? meta.reasonId : meta.reason;
    var canonical = normalizeReasonId(candidate);
    if (!canonical) {
      return false;
    }
    if (state.reasonIds.indexOf(canonical) === -1) {
      state.reasonIds = sanitizeReasonList(state.reasonIds.concat(canonical));
      return true;
    }
    return false;
  }

  function applyBaggageFromMeta(meta) {
    if (!meta || typeof meta !== 'object') {
      return false;
    }
    var rawWeight =
      typeof meta.weightKg === 'number'
        ? meta.weightKg
        : typeof meta.baggageKg === 'number'
          ? meta.baggageKg
          : null;
    if (rawWeight === null || !Number.isFinite(rawWeight) || rawWeight < 0) {
      return false;
    }
    var sanitized = sanitizeBaggage(rawWeight);
    if (sanitized > state.counters.maxBaggageKg) {
      state.counters.maxBaggageKg = sanitized;
    }
    return true;
  }

  function applySeatFromMeta(meta) {
    if (!meta || typeof meta !== 'object') {
      return false;
    }
    if (typeof meta.seat !== 'string' || !meta.seat.trim()) {
      return false;
    }
    if (normalizeSeatCode(meta.seat) === '69B') {
      state.achievements.mile_high_club = true;
    }
    return true;
  }

  function applyPaAnnouncementFromMeta(meta) {
    if (!meta || typeof meta !== 'object') {
      return false;
    }
    var rawAnnouncementId =
      typeof meta.announcementId === 'string' ? meta.announcementId.trim().toLowerCase() : '';
    var rawAchievementId =
      typeof meta.achievementId === 'string' ? meta.achievementId.trim().toLowerCase() : '';
    var matched =
      rawAnnouncementId === 'pa-50-formal-apology' ||
      rawAchievementId === 'fiscal_irresponsibility';
    if (!matched) {
      return false;
    }
    if (state.achievements.fiscal_irresponsibility === true) {
      return false;
    }
    state.achievements.fiscal_irresponsibility = true;
    return true;
  }

  function isDocumentHidden() {
    return Boolean(typeof document !== 'undefined' && document && document.hidden === true);
  }

  function recordEvent(type, meta) {
    if (typeof type !== 'string') {
      return Object.freeze({ recorded: false, newlyUnlocked: Object.freeze([]), state: getState() });
    }
    var eventType = type.trim().toLowerCase();
    var payload = meta && typeof meta === 'object' && !Array.isArray(meta) ? meta : {};

    if (isDuplicateAction(eventType, payload)) {
      return Object.freeze({ recorded: false, newlyUnlocked: Object.freeze([]), state: getState() });
    }

    var recorded = false;
    var hadMileHighBefore = state.achievements.mile_high_club === true;
    var hadFiscalBefore = state.achievements.fiscal_irresponsibility === true;

    if (eventType === 'visit') {
      if (!sessionVisitCounted || (typeof payload.actionId === 'string' && payload.actionId.trim())) {
        state.counters.visits = sanitizeInt(state.counters.visits + 1, MAX_COUNTER);
        sessionVisitCounted = true;
        recorded = true;
      }
    } else if (eventType === 'return') {
      if (!sessionReturnCounted || (typeof payload.actionId === 'string' && payload.actionId.trim())) {
        state.counters.visits = sanitizeInt(Math.max(state.counters.visits + 1, 2), MAX_COUNTER);
        sessionReturnCounted = true;
        sessionVisitCounted = true;
        recorded = true;
      }
    } else if (eventType === 'departure') {
      state.counters.departures = sanitizeInt(state.counters.departures + 1, MAX_COUNTER);
      applyReasonFromMeta(payload);
      applyBaggageFromMeta(payload);
      applySeatFromMeta(payload);
      recorded = true;
    } else if (eventType === 'pass') {
      state.counters.passes = sanitizeInt(state.counters.passes + 1, MAX_COUNTER);
      applyReasonFromMeta(payload);
      applyBaggageFromMeta(payload);
      applySeatFromMeta(payload);
      recorded = true;
    } else if (eventType === 'baggage') {
      recorded = applyBaggageFromMeta(payload);
    } else if (eventType === 'seat') {
      recorded = applySeatFromMeta(payload);
    } else if (eventType === 'reason') {
      recorded = applyReasonFromMeta(payload);
    } else if (eventType === 'tux_tap') {
      state.counters.tuxTaps = sanitizeInt(state.counters.tuxTaps + 1, MAX_COUNTER);
      recorded = true;
    } else if (eventType === 'pa_announcement') {
      recorded = applyPaAnnouncementFromMeta(payload);
    } else if (eventType === 'active_time') {
      if (!isDocumentHidden()) {
        var rawSeconds = null;
        if (typeof payload.seconds === 'number' && Number.isFinite(payload.seconds) && payload.seconds > 0) {
          rawSeconds = payload.seconds;
        } else if (typeof payload.minutes === 'number' && Number.isFinite(payload.minutes) && payload.minutes > 0) {
          rawSeconds = payload.minutes * 60;
        }
        if (rawSeconds !== null) {
          var boundedSec = Math.min(Math.floor(rawSeconds), MAX_SINGLE_ACTIVE_EVENT_SECONDS);
          if (boundedSec > 0) {
            state.counters.activeSeconds = sanitizeInt(state.counters.activeSeconds + boundedSec, MAX_COUNTER);
            recorded = true;
          }
        }
      }
    }

    if (!recorded) {
      return Object.freeze({ recorded: false, newlyUnlocked: Object.freeze([]), state: getState() });
    }

    resetClean = false;
    var newlyUnlocked = evaluateAchievements();
    if (!hadMileHighBefore && state.achievements.mile_high_club && newlyUnlocked.indexOf('mile_high_club') === -1) {
      newlyUnlocked.push('mile_high_club');
    }
    if (
      !hadFiscalBefore &&
      state.achievements.fiscal_irresponsibility &&
      newlyUnlocked.indexOf('fiscal_irresponsibility') === -1
    ) {
      newlyUnlocked.push('fiscal_irresponsibility');
    }

    persistState();

    var announcement = '';
    if (newlyUnlocked.length > 0) {
      var titles = [];
      for (var i = 0; i < newlyUnlocked.length; i++) {
        for (var j = 0; j < ACHIEVEMENT_DEFS.length; j++) {
          if (ACHIEVEMENT_DEFS[j].id === newlyUnlocked[i]) {
            titles.push(ACHIEVEMENT_DEFS[j].title);
            break;
          }
        }
      }
      announcement = 'Achievement unlocked: ' + titles.join(', ') + '. Still zero actual benefits.';
    }
    refreshAllMounts(announcement);

    return Object.freeze({
      recorded: true,
      newlyUnlocked: Object.freeze(newlyUnlocked.slice()),
      state: getState()
    });
  }

  function reset() {
    removePersistedState();
    state = createDefaultState();
    seenActionIds = [];
    seenActionMap = Object.create(null);
    sessionVisitCounted = true;
    sessionReturnCounted = false;
    resetClean = true;
    lastPersistedActiveSeconds = 0;
    lastVisibleTickMs = isDocumentHidden() ? null : Date.now();
    refreshAllMounts('All local rewards data has been cleared from this device.');
    return getState();
  }

  function flushActiveDelta() {
    if (isDocumentHidden()) {
      lastVisibleTickMs = null;
      return false;
    }
    var now = Date.now();
    if (lastVisibleTickMs === null) {
      lastVisibleTickMs = now;
      return false;
    }
    var elapsedSec = Math.floor((now - lastVisibleTickMs) / 1000);
    if (elapsedSec <= 0) {
      return false;
    }
    lastVisibleTickMs += elapsedSec * 1000;
    var delta = Math.min(elapsedSec, MAX_ACTIVE_TICK_SECONDS);
    var prevMinutes = Math.floor(state.counters.activeSeconds / 60);
    state.counters.activeSeconds = sanitizeInt(state.counters.activeSeconds + delta, MAX_COUNTER);
    var newlyUnlocked = evaluateAchievements();
    var nextMinutes = Math.floor(state.counters.activeSeconds / 60);

    if (newlyUnlocked.length > 0) {
      resetClean = false;
      persistState();
      refreshAllMounts('Achievement unlocked: Terminally Online. Still zero actual benefits.');
      return true;
    }

    if (!resetClean && state.counters.activeSeconds - lastPersistedActiveSeconds >= ACTIVE_PERSIST_INTERVAL_SECONDS) {
      persistState();
    }

    if (nextMinutes !== prevMinutes) {
      refreshAllMounts('');
    }
    return true;
  }

  function initActiveTimeTracking() {
    if (typeof document === 'undefined' || !document) {
      return;
    }
    lastVisibleTickMs = isDocumentHidden() ? null : Date.now();

    document.addEventListener('visibilitychange', function () {
      if (isDocumentHidden()) {
        if (lastVisibleTickMs !== null) {
          var now = Date.now();
          var elapsed = Math.floor((now - lastVisibleTickMs) / 1000);
          if (elapsed > 0) {
            state.counters.activeSeconds = sanitizeInt(
              state.counters.activeSeconds + Math.min(elapsed, MAX_ACTIVE_TICK_SECONDS),
              MAX_COUNTER
            );
            evaluateAchievements();
          }
          lastVisibleTickMs = null;
        }
        if (!resetClean && state.counters.activeSeconds > lastPersistedActiveSeconds) {
          persistState();
        }
      } else {
        lastVisibleTickMs = Date.now();
      }
    });

    if (typeof global.addEventListener === 'function') {
      global.addEventListener('pagehide', function () {
        flushActiveDelta();
        if (!resetClean && state.counters.activeSeconds > lastPersistedActiveSeconds) {
          persistState();
        }
      });
    }

    if (typeof global.setInterval === 'function') {
      global.setInterval(flushActiveDelta, 1000);
    }
  }

  function makeEl(tag, className, text) {
    var el = document.createElement(tag);
    if (className) {
      el.className = className;
    }
    if (text !== undefined && text !== null) {
      el.textContent = String(text);
    }
    return el;
  }

  function renderMountedView(view, liveMessage) {
    var snapshot = getState();
    var achievements = getAchievements();

    view.tierName.textContent = snapshot.tier.name;
    view.tierTagline.textContent = snapshot.tier.tagline;
    view.tierBadge.textContent = 'ACTUAL BENEFITS: ' + snapshot.tier.actualBenefits;
    view.summaryCount.textContent = snapshot.unlockedCount + ' / ' + snapshot.totalCount + ' achievements unlocked';
    view.overallProgress.max = snapshot.totalCount;
    view.overallProgress.value = snapshot.unlockedCount;
    view.overallProgress.setAttribute(
      'aria-label',
      'Overall achievements unlocked: ' + snapshot.unlockedCount + ' of ' + snapshot.totalCount
    );

    if (snapshot.nextTier) {
      view.nextTierText.textContent =
        'Next tier: ' +
        snapshot.nextTier.name +
        ' (' +
        snapshot.nextTier.remaining +
        ' more ' +
        (snapshot.nextTier.remaining === 1 ? 'achievement' : 'achievements') +
        ', still 0 benefits).';
    } else {
      view.nextTierText.textContent = 'Maximum tier reached. You have achieved total loyalty with zero benefits.';
    }

    view.benefitsList.replaceChildren();
    for (var b = 0; b < snapshot.tier.benefits.length; b++) {
      view.benefitsList.appendChild(makeEl('li', 'rewards-benefit-item', snapshot.tier.benefits[b]));
    }

    view.statValues.departures.textContent = String(snapshot.counters.departures);
    view.statValues.passes.textContent = String(snapshot.counters.passes);
    view.statValues.visits.textContent = String(snapshot.counters.visits);
    view.statValues.baggage.textContent = snapshot.counters.maxBaggageKg + ' kg';
    view.statValues.reasons.textContent = snapshot.reasonIds.length + ' / ' + REASON_IDS.length;
    view.statValues.activeTime.textContent = Math.floor(snapshot.counters.activeSeconds / 60) + ' min';
    view.statValues.tuxTaps.textContent = String(snapshot.counters.tuxTaps);

    for (var i = 0; i < achievements.length; i++) {
      var item = achievements[i];
      var cardRefs = view.cards[item.id];
      if (!cardRefs) {
        continue;
      }
      cardRefs.item.setAttribute('data-unlocked', item.unlocked ? 'true' : 'false');
      cardRefs.status.textContent = item.unlocked ? 'UNLOCKED' : 'LOCKED';
      cardRefs.progressText.textContent = item.progressText;
      cardRefs.progressBar.max = item.target;
      cardRefs.progressBar.value = Math.min(item.progress, item.target);
      cardRefs.progressBar.setAttribute(
        'aria-label',
        item.title + ' progress: ' + item.progressText
      );
    }

    if (snapshot.storageMode === 'localStorage') {
      view.storageBadge.textContent = 'STORAGE: THIS DEVICE ONLY';
      view.storageBadge.setAttribute('data-mode', 'localStorage');
      view.disclosureText.textContent =
        'Stored on this device only in browser localStorage (' +
        STORAGE_KEY +
        '): numeric counters, allowlisted departure reason IDs, and ' +
        ACHIEVEMENT_DEFS.length +
        ' achievement flags. ' +
        'Passenger nicknames, complaints, and free-form text are never saved or sent anywhere.';
    } else {
      view.storageBadge.textContent = 'STORAGE: MEMORY ONLY (FALLBACK)';
      view.storageBadge.setAttribute('data-mode', 'memory');
      view.disclosureText.textContent =
        'Browser localStorage is unavailable on this device or session. ' +
        'Progress is held in memory for this tab only and clears when you close or reload. ' +
        'Passenger nicknames, complaints, and free-form text are never saved or sent anywhere.';
    }

    if (typeof liveMessage === 'string' && liveMessage.length > 0) {
      view.liveRegion.textContent = liveMessage;
    }
  }

  function refreshAllMounts(liveMessage) {
    for (var i = mountedViews.length - 1; i >= 0; i--) {
      var view = mountedViews[i];
      if (!view.container || !view.root.parentNode) {
        mountedViews.splice(i, 1);
        continue;
      }
      renderMountedView(view, liveMessage);
    }
  }

  function unmountContainer(containerEl) {
    for (var i = mountedViews.length - 1; i >= 0; i--) {
      if (mountedViews[i].container === containerEl) {
        if (mountedViews[i].root.parentNode === containerEl) {
          containerEl.removeChild(mountedViews[i].root);
        }
        mountedViews.splice(i, 1);
      }
    }
  }

  function mount(containerEl) {
    if (!containerEl || typeof containerEl.appendChild !== 'function' || typeof document === 'undefined') {
      return null;
    }

    unmountContainer(containerEl);
    mountCounter += 1;
    var headingId = 'rewards-heading-' + mountCounter;
    var achievementsHeadingId = 'rewards-achievements-heading-' + mountCounter;
    var privacyHeadingId = 'rewards-privacy-heading-' + mountCounter;

    var root = makeEl('div', 'rewards-panel');
    root.setAttribute('role', 'region');
    root.setAttribute('aria-labelledby', headingId);

    var header = makeEl('div', 'rewards-header');
    var headerCopy = makeEl('div', 'rewards-header-copy');
    headerCopy.appendChild(makeEl('p', 'rewards-eyebrow', '/// IDGAF AIRLINES LOYALTY PROGRAM'));
    var heading = makeEl('h2', 'rewards-title', 'FREQUENT FUCKER REWARDS');
    heading.id = headingId;
    headerCopy.appendChild(heading);
    headerCopy.appendChild(
      makeEl('p', 'rewards-subtitle', 'Earn prestigious fictional status on this device with zero actual benefits.')
    );
    header.appendChild(headerCopy);

    var tierBadge = makeEl('span', 'rewards-zero-badge', 'ACTUAL BENEFITS: 0');
    header.appendChild(tierBadge);
    root.appendChild(header);

    var statusCard = makeEl('div', 'rewards-status-card');
    var tierRow = makeEl('div', 'rewards-tier-row');
    var tierMeta = makeEl('div', 'rewards-tier-meta');
    tierMeta.appendChild(makeEl('span', 'rewards-label', 'CURRENT TIER'));
    var tierName = makeEl('p', 'rewards-tier-name', '');
    var tierTagline = makeEl('p', 'rewards-tier-tagline', '');
    tierMeta.appendChild(tierName);
    tierMeta.appendChild(tierTagline);
    tierRow.appendChild(tierMeta);

    var progressWrap = makeEl('div', 'rewards-progress-wrap');
    var summaryCount = makeEl('span', 'rewards-progress-count', '');
    var overallProgress = makeEl('progress', 'rewards-meter');
    overallProgress.max = ACHIEVEMENT_DEFS.length;
    overallProgress.value = 0;
    var nextTierText = makeEl('p', 'rewards-next-tier', '');
    progressWrap.appendChild(summaryCount);
    progressWrap.appendChild(overallProgress);
    progressWrap.appendChild(nextTierText);
    tierRow.appendChild(progressWrap);
    statusCard.appendChild(tierRow);

    var benefitsHeading = makeEl('p', 'rewards-benefits-heading', 'INCLUDED NON-BENEFITS');
    var benefitsList = makeEl('ul', 'rewards-benefits-list');
    statusCard.appendChild(benefitsHeading);
    statusCard.appendChild(benefitsList);
    root.appendChild(statusCard);

    var statsList = makeEl('dl', 'rewards-stats');
    var statDefs = [
      ['departures', 'Departures'],
      ['passes', 'Passes'],
      ['visits', 'Visits'],
      ['baggage', 'Max baggage'],
      ['reasons', 'Reasons'],
      ['activeTime', 'Active time'],
      ['tuxTaps', 'Tux taps']
    ];
    var statValues = {};
    for (var s = 0; s < statDefs.length; s++) {
      var statCell = makeEl('div', 'rewards-stat');
      statCell.appendChild(makeEl('dt', 'rewards-stat-label', statDefs[s][1]));
      var dd = makeEl('dd', 'rewards-stat-value', '0');
      statCell.appendChild(dd);
      statsList.appendChild(statCell);
      statValues[statDefs[s][0]] = dd;
    }
    root.appendChild(statsList);

    var achSection = makeEl('div', 'rewards-achievements-section');
    achSection.setAttribute('aria-labelledby', achievementsHeadingId);
    var achHeading = makeEl('h3', 'rewards-section-heading', 'ACHIEVEMENTS');
    achHeading.id = achievementsHeadingId;
    achSection.appendChild(achHeading);

    var grid = makeEl('ul', 'rewards-grid');
    var cards = Object.create(null);
    for (var a = 0; a < ACHIEVEMENT_DEFS.length; a++) {
      var def = ACHIEVEMENT_DEFS[a];
      var li = makeEl('li', 'rewards-card');
      li.setAttribute('data-achievement-id', def.id);
      li.setAttribute('data-unlocked', 'false');

      var cardTop = makeEl('div', 'rewards-card-top');
      var cardTitle = makeEl('h4', 'rewards-card-title', def.title);
      var statusPill = makeEl('span', 'rewards-card-status', 'LOCKED');
      cardTop.appendChild(cardTitle);
      cardTop.appendChild(statusPill);

      var reqText = makeEl('p', 'rewards-card-req', def.requirement);
      var flavorText = makeEl('p', 'rewards-card-flavor', def.flavor);

      var cardFoot = makeEl('div', 'rewards-card-foot');
      var progressText = makeEl('span', 'rewards-card-progress', '');
      var progressBar = makeEl('progress', 'rewards-card-meter');
      progressBar.max = def.target;
      progressBar.value = 0;
      cardFoot.appendChild(progressText);
      cardFoot.appendChild(progressBar);

      li.appendChild(cardTop);
      li.appendChild(reqText);
      li.appendChild(flavorText);
      li.appendChild(cardFoot);
      grid.appendChild(li);

      cards[def.id] = {
        item: li,
        status: statusPill,
        progressText: progressText,
        progressBar: progressBar
      };
    }
    achSection.appendChild(grid);
    root.appendChild(achSection);

    var privacyBox = makeEl('div', 'rewards-privacy');
    privacyBox.setAttribute('aria-labelledby', privacyHeadingId);

    var privacyTop = makeEl('div', 'rewards-privacy-top');
    var privacyHeading = makeEl('h3', 'rewards-section-heading', 'LOCAL STORAGE & PRIVACY');
    privacyHeading.id = privacyHeadingId;
    var storageBadge = makeEl('span', 'rewards-storage-badge', '');
    privacyTop.appendChild(privacyHeading);
    privacyTop.appendChild(storageBadge);
    privacyBox.appendChild(privacyTop);

    var disclosureText = makeEl('p', 'rewards-disclosure', '');
    privacyBox.appendChild(disclosureText);

    var actionsRow = makeEl('div', 'rewards-actions');
    var resetBtn = makeEl('button', 'rewards-reset-btn', 'Reset local rewards data');
    resetBtn.type = 'button';
    resetBtn.addEventListener('click', function () {
      reset();
    });
    actionsRow.appendChild(resetBtn);

    var liveRegion = makeEl('p', 'rewards-live', '');
    liveRegion.setAttribute('role', 'status');
    liveRegion.setAttribute('aria-live', 'polite');
    liveRegion.setAttribute('aria-atomic', 'true');
    actionsRow.appendChild(liveRegion);

    privacyBox.appendChild(actionsRow);
    root.appendChild(privacyBox);

    containerEl.replaceChildren(root);

    var view = {
      container: containerEl,
      root: root,
      tierName: tierName,
      tierTagline: tierTagline,
      tierBadge: tierBadge,
      summaryCount: summaryCount,
      overallProgress: overallProgress,
      nextTierText: nextTierText,
      benefitsList: benefitsList,
      statValues: statValues,
      cards: cards,
      storageBadge: storageBadge,
      disclosureText: disclosureText,
      liveRegion: liveRegion,
      resetBtn: resetBtn
    };

    mountedViews.push(view);
    renderMountedView(view, '');

    return Object.freeze({
      refresh: function () {
        renderMountedView(view, '');
      },
      unmount: function () {
        unmountContainer(containerEl);
      }
    });
  }

  // Boot sequence: load sanitized local state, count this page session as 1 visit, start active timer.
  state = loadInitialState();
  lastPersistedActiveSeconds = state.counters.activeSeconds;
  state.counters.visits = sanitizeInt(state.counters.visits + 1, MAX_COUNTER);
  sessionVisitCounted = true;
  evaluateAchievements();
  persistState();
  initActiveTimeTracking();

  var api = Object.freeze({
    STORAGE_KEY: STORAGE_KEY,
    REASON_IDS: REASON_IDS,
    TIERS: TIERS,
    ACHIEVEMENT_COUNT: ACHIEVEMENT_DEFS.length,
    recordEvent: recordEvent,
    getState: getState,
    reset: reset,
    getAchievements: getAchievements,
    mount: mount
  });

  global.IDGAFRewards = api;
})(typeof window !== 'undefined' ? window : globalThis);
