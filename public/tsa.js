(function (global) {
  'use strict';

  var SECONDARY_BANNER = 'EXCESSIVE AUDACITY DETECTED.';
  var CLEAR_BANNER = 'CLEARED FOR DEPARTURE';
  var SKIPPED_BANNER = 'SCREENING SKIPPED';
  var SCAN_DURATION_MS = 720;
  var SVG_NS = 'http://www.w3.org/2000/svg';

  var RAW_CONTRABAND_ITEMS = [
    {
      id: 'unverified-claims',
      label: 'Unverified claims',
      code: 'TSA-401',
      density: 'Opaque hot air',
      tsaFlag: 'NO SOURCE DETECTED',
      note: 'Passenger cited "trust me" as a primary reference.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'context-free-screenshots',
      label: 'Context-free screenshots',
      code: 'TSA-402',
      density: 'Aggressively cropped pixels',
      tsaFlag: 'MISSING TIMESTAMPS',
      note: 'Top and bottom of the original thread were surgically removed before arrival.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'unread-ai-arguments',
      label: 'Unread AI arguments',
      code: 'TSA-403',
      density: 'Dense synthetic boilerplate',
      tsaFlag: 'ZERO HUMAN REVIEW',
      note: 'Seven confident bullet points the passenger clearly did not read before pasting.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'podcast-links',
      label: 'Podcast links',
      code: 'TSA-404',
      density: '3-hour audio slab',
      tsaFlag: 'UNSOLICITED EPISODE DROP',
      note: 'Carries an unprompted "just listen around minute 118" verbal warning.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'opinions-as-facts',
      label: 'Opinions as facts',
      code: 'TSA-405',
      density: 'Solidified personal bias',
      tsaFlag: 'UNLABELED HOT TAKE',
      note: 'Packed loose in carry-on without citations, data, or basic hesitation.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'unsolicited-security-advice',
      label: 'Unsolicited security advice',
      code: 'TSA-406',
      density: 'Unpatched ego',
      tsaFlag: 'ARMCHAIR CISO ALERT',
      note: 'Contains outdated password-rotation dogma and zero threat model.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'well-actually',
      label: '"Well, actually,"',
      code: 'TSA-407',
      density: 'Sharp concealed pedantry',
      tsaFlag: 'SEMANTIC CONTRABAND',
      note: 'Hidden inside an otherwise harmless reply to derail the entire terminal.',
      prohibited: true,
      category: 'contraband',
    },
    {
      id: 'concentrated-bullshit',
      label: 'Over 100 mL of concentrated bullshit',
      code: 'TSA-311',
      density: 'Prohibited liquid (340 mL)',
      tsaFlag: '3-1-1 LIQUID VIOLATION',
      note: 'Exceeds the 100 mL carry-on liquid limit by 240 mL. Must be surrendered at lane 404.',
      prohibited: true,
      category: 'contraband',
    },
  ];

  var RAW_COMPLIANT_ITEMS = [
    {
      id: 'verified-source',
      label: 'Verified primary source',
      code: 'CLR-101',
      density: 'Transparent citation',
      tsaFlag: 'COMPLIANT',
      note: 'Includes publication date, direct link, and intact surrounding context.',
      prohibited: false,
      category: 'compliant',
    },
    {
      id: 'travel-humility',
      label: 'Travel-size humility (50 mL)',
      code: 'CLR-102',
      density: 'Approved carry-on liquid',
      tsaFlag: 'WITHIN 3-1-1 LIMIT',
      note: 'Fits comfortably inside one quart-sized resealable bag.',
      prohibited: false,
      category: 'compliant',
    },
    {
      id: 'quiet-departure',
      label: 'Quiet departure (0 words)',
      code: 'CLR-103',
      density: 'Clean empty space',
      tsaFlag: 'MODEL PASSENGER',
      note: 'Left the room silently without drafting an eight-paragraph farewell.',
      prohibited: false,
      category: 'compliant',
    },
  ];

  var DEFAULT_PRESELECTED_IDS = Object.freeze([
    'unverified-claims',
    'well-actually',
    'concentrated-bullshit',
  ]);

  function freezeItem(item) {
    return Object.freeze({
      id: item.id,
      label: item.label,
      code: item.code,
      density: item.density,
      tsaFlag: item.tsaFlag,
      note: item.note,
      prohibited: Boolean(item.prohibited),
      category: item.category,
      weightKg: typeof item.weightKg === 'number' ? item.weightKg : null,
      source: item.source || 'default',
    });
  }

  var CONTRABAND_ITEMS = Object.freeze(RAW_CONTRABAND_ITEMS.map(freezeItem));
  var COMPLIANT_ITEMS = Object.freeze(RAW_COMPLIANT_ITEMS.map(freezeItem));
  var DEFAULT_PROPS = Object.freeze(CONTRABAND_ITEMS.concat(COMPLIANT_ITEMS));

  var instanceCounter = 0;
  var activeInstances = new WeakMap();

  function createEl(tag, className, text) {
    var el = document.createElement(tag);
    if (className) {
      el.className = className;
    }
    if (text !== undefined) {
      el.textContent = text;
    }
    return el;
  }

  function createSvgEl(tag, attrs) {
    var el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      var keys = Object.keys(attrs);
      for (var i = 0; i < keys.length; i += 1) {
        el.setAttribute(keys[i], String(attrs[keys[i]]));
      }
    }
    return el;
  }

  function clampText(value, maxLen) {
    var text = typeof value === 'string' ? value.trim() : '';
    if (!text) {
      return '';
    }
    if (text.length > maxLen) {
      return text.slice(0, maxLen - 3).trimEnd() + '...';
    }
    return text;
  }

  function slugify(value, fallbackIndex) {
    var cleaned = String(value || '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '');
    return cleaned || 'baggage-item-' + String(fallbackIndex + 1);
  }

  function extractRawBaggageArray(input) {
    if (Array.isArray(input)) {
      return input;
    }
    if (input && typeof input === 'object') {
      if (Array.isArray(input.selectedItems)) {
        return input.selectedItems;
      }
      if (
        input.tsaSummary &&
        typeof input.tsaSummary === 'object' &&
        Array.isArray(input.tsaSummary.flaggedItems)
      ) {
        return input.tsaSummary.flaggedItems;
      }
      if (Array.isArray(input.flaggedItems)) {
        return input.flaggedItems;
      }
    }
    return null;
  }

  function normalizeBaggageItems(baggageItems) {
    var rawList = extractRawBaggageArray(baggageItems);
    if (!rawList) {
      return [];
    }

    var seen = new Set();
    var normalized = [];

    for (var i = 0; i < rawList.length; i += 1) {
      var entry = rawList[i];
      var id = '';
      var label = '';
      var tsaFlag = '';
      var density = '';
      var note = '';
      var code = '';
      var weightKg = null;
      var prohibited = true;

      if (typeof entry === 'string') {
        label = clampText(entry, 96);
        id = 'bag-' + slugify(label, i);
        tsaFlag = 'DECLARED CHECK-IN ITEM';
        density = 'Carry-on baggage silhouette';
        note = 'Transferred from emotional baggage check-in for secondary verification.';
      } else if (entry && typeof entry === 'object') {
        label = clampText(entry.label || entry.name || entry.title, 96);
        var rawId = clampText(entry.id, 64);
        id = rawId || 'bag-' + slugify(label, i);
        tsaFlag = clampText(entry.tsaFlag || entry.flag, 64) || 'DECLARED CHECK-IN ITEM';
        density = clampText(entry.density, 64);
        note = clampText(entry.note || entry.reason, 180);
        code = clampText(entry.code, 24);

        if (typeof entry.weightKg === 'number' && Number.isFinite(entry.weightKg) && entry.weightKg >= 0) {
          weightKg = Math.round(entry.weightKg * 100) / 100;
        }

        if (entry.prohibited === false || entry.contraband === false || entry.cleared === true) {
          prohibited = false;
        } else {
          prohibited = true;
        }

        if (!density) {
          density = weightKg !== null
            ? 'Declared mass (' + String(weightKg) + ' kg)'
            : prohibited
              ? 'High-density emotional cargo'
              : 'Approved carry-on prop';
        }
        if (!note) {
          note = prohibited
            ? 'Transferred from emotional baggage check-in. Officer recommends immediate secondary review.'
            : 'Transferred from check-in and verified compliant with Lane 404 guidelines.';
        }
      } else {
        continue;
      }

      if (!label) {
        continue;
      }
      if (seen.has(id)) {
        id = id + '-' + String(i + 1);
      }
      seen.add(id);

      normalized.push(
        freezeItem({
          id: id,
          label: label,
          code: code || (prohibited ? 'BAG-' + String(201 + normalized.length) : 'CLR-' + String(201 + normalized.length)),
          density: density,
          tsaFlag: prohibited ? tsaFlag : clampText(entry && entry.tsaFlag, 64) || 'COMPLIANT',
          note: note,
          prohibited: prohibited,
          category: 'baggage',
          weightKg: weightKg,
          source: 'baggage',
        })
      );
    }

    return normalized;
  }

  function getAudacityRating(flaggedCount) {
    if (flaggedCount <= 0) {
      return {
        level: 0,
        code: 'AUD-0',
        label: 'LEVEL 0: REMARKABLY NORMAL',
      };
    }
    if (flaggedCount === 1) {
      return {
        level: 1,
        code: 'AUD-1',
        label: 'LEVEL 1: MILD MAIN CHARACTER',
      };
    }
    if (flaggedCount <= 3) {
      return {
        level: 2,
        code: 'AUD-2',
        label: 'LEVEL 2: THREAD HIJACKER',
      };
    }
    return {
      level: 3,
      code: 'AUD-3',
      label: 'LEVEL 3: THERMONUCLEAR REPLY GUY',
    };
  }

  function evaluateTray(items) {
    var list = Array.isArray(items) ? items : [];
    var flaggedItems = [];
    var compliantItems = [];

    for (var i = 0; i < list.length; i += 1) {
      var item = list[i];
      if (!item || typeof item !== 'object') {
        continue;
      }
      if (item.prohibited) {
        flaggedItems.push(item);
      } else {
        compliantItems.push(item);
      }
    }

    var totalCount = flaggedItems.length + compliantItems.length;
    var flaggedCount = flaggedItems.length;
    var secondaryRequired = flaggedCount > 0;
    var outcome = secondaryRequired ? 'secondary' : 'clear';
    var audacity = getAudacityRating(flaggedCount);

    var headline = secondaryRequired ? SECONDARY_BANNER : CLEAR_BANNER;
    var summary = '';
    if (secondaryRequired) {
      summary =
        String(flaggedCount) +
        ' prohibited item' +
        (flaggedCount === 1 ? '' : 's') +
        ' detected in tray (' +
        audacity.label +
        '). Passenger routed to Secondary Inspection Booth B.';
    } else if (totalCount === 0) {
      summary =
        'Empty tray scanned cleanly. Minimalist departure appreciated. Proceed directly to Gate 404 without announcing it.';
    } else {
      summary =
        String(totalCount) +
        ' compliant prop' +
        (totalCount === 1 ? '' : 's') +
        ' verified. Zero shitposting contraband detected. Proceed to Gate 404.';
    }

    var reportLines = [
      'TRANSPORTATION SHITPOSTING ADMINISTRATION - LANE 404 REPORT',
      'OUTCOME: ' + (secondaryRequired ? 'SECONDARY INSPECTION REQUIRED' : 'CLEARED FOR DEPARTURE'),
      'VERDICT: ' + headline,
      'AUDACITY RATING: ' + audacity.label,
      'ITEMS SCANNED: ' + String(totalCount) + ' (' + String(flaggedCount) + ' flagged, ' + String(compliantItems.length) + ' compliant)',
    ];

    if (flaggedItems.length > 0) {
      reportLines.push('FLAGGED CONTRABAND:');
      for (var f = 0; f < flaggedItems.length; f += 1) {
        var flagged = flaggedItems[f];
        reportLines.push(
          '- [' + flagged.code + '] ' + flagged.label + ' (' + flagged.tsaFlag + '): ' + flagged.note
        );
      }
    }

    if (compliantItems.length > 0) {
      reportLines.push('COMPLIANT PROPS:');
      for (var c = 0; c < compliantItems.length; c += 1) {
        var clean = compliantItems[c];
        reportLines.push(
          '- [' + clean.code + '] ' + clean.label + ' (' + clean.tsaFlag + '): ' + clean.note
        );
      }
    }

    if (totalCount === 0) {
      reportLines.push('TRAY CONTENTS: None declared.');
    }

    return {
      outcome: outcome,
      skipped: false,
      cleared: !secondaryRequired,
      secondaryRequired: secondaryRequired,
      headline: headline,
      summary: summary,
      audacityLevel: audacity.level,
      audacityCode: audacity.code,
      audacityLabel: audacity.label,
      totalCount: totalCount,
      flaggedCount: flaggedCount,
      compliantCount: compliantItems.length,
      flaggedItems: flaggedItems.map(function (item) {
        return {
          id: item.id,
          label: item.label,
          code: item.code,
          density: item.density,
          tsaFlag: item.tsaFlag,
          note: item.note,
          prohibited: true,
          weightKg: item.weightKg,
        };
      }),
      compliantItems: compliantItems.map(function (item) {
        return {
          id: item.id,
          label: item.label,
          code: item.code,
          density: item.density,
          tsaFlag: item.tsaFlag,
          note: item.note,
          prohibited: false,
          weightKg: item.weightKg,
        };
      }),
      reportText: reportLines.join('\n'),
    };
  }

  function buildSkippedResult(selectedItems) {
    var count = Array.isArray(selectedItems) ? selectedItems.length : 0;
    var reportText = [
      'TRANSPORTATION SHITPOSTING ADMINISTRATION - LANE 404 REPORT',
      'OUTCOME: SCREENING SKIPPED',
      'VERDICT: ' + SKIPPED_BANNER,
      'ITEMS IN TRAY AT BYPASS: ' + String(count),
      'AGENT NOTE: Checkpoint screening is optional. Passenger walked calmly past the velvet rope toward Gate 404.',
    ].join('\n');

    return {
      outcome: 'skipped',
      skipped: true,
      cleared: true,
      secondaryRequired: false,
      headline: SKIPPED_BANNER,
      summary:
        'Screening bypassed by passenger request. TSA PreCheck was not applied; you simply stepped around the stanchion and headed for Gate 404.',
      audacityLevel: 0,
      audacityCode: 'BYPASS',
      audacityLabel: 'CHECKPOINT BYPASSED',
      totalCount: count,
      flaggedCount: 0,
      compliantCount: 0,
      flaggedItems: [],
      compliantItems: [],
      reportText: reportText,
    };
  }

  function prefersReducedMotion() {
    if (typeof global.matchMedia !== 'function') {
      return true;
    }
    return global.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function buildScannerIcon() {
    var svg = createSvgEl('svg', {
      viewBox: '0 0 40 28',
      class: 'tsa-scanner-svg',
      'aria-hidden': 'true',
      focusable: 'false',
    });
    svg.append(
      createSvgEl('rect', {
        x: '2',
        y: '4',
        width: '36',
        height: '18',
        rx: '3',
        fill: 'none',
        stroke: 'currentColor',
        'stroke-width': '2',
      }),
      createSvgEl('path', {
        d: 'M8 13H32M14 9V17M26 9V17M5 24H35',
        fill: 'none',
        stroke: 'currentColor',
        'stroke-width': '2',
        'stroke-linecap': 'round',
      })
    );
    return svg;
  }

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFTSA.mount requires a valid DOM element.');
    }

    var existing = activeInstances.get(containerEl);
    if (existing) {
      existing.destroy();
    }

    var opts = options && typeof options === 'object' ? options : {};
    var onComplete = typeof opts.onComplete === 'function' ? opts.onComplete : null;
    var onSkip = typeof opts.onSkip === 'function' ? opts.onSkip : null;
    var onReset = typeof opts.onReset === 'function' ? opts.onReset : null;

    var hasExplicitBaggage = Object.prototype.hasOwnProperty.call(opts, 'baggageItems') && opts.baggageItems !== undefined && opts.baggageItems !== null;
    var customBaggage = hasExplicitBaggage ? normalizeBaggageItems(opts.baggageItems) : [];

    var catalogById = new Map();
    var baggageGroupItems = [];
    var contrabandGroupItems = [];
    var compliantGroupItems = [];

    for (var b = 0; b < customBaggage.length; b += 1) {
      catalogById.set(customBaggage[b].id, customBaggage[b]);
      baggageGroupItems.push(customBaggage[b]);
    }
    for (var k = 0; k < CONTRABAND_ITEMS.length; k += 1) {
      if (!catalogById.has(CONTRABAND_ITEMS[k].id)) {
        catalogById.set(CONTRABAND_ITEMS[k].id, CONTRABAND_ITEMS[k]);
        contrabandGroupItems.push(CONTRABAND_ITEMS[k]);
      }
    }
    for (var m = 0; m < COMPLIANT_ITEMS.length; m += 1) {
      if (!catalogById.has(COMPLIANT_ITEMS[m].id)) {
        catalogById.set(COMPLIANT_ITEMS[m].id, COMPLIANT_ITEMS[m]);
        compliantGroupItems.push(COMPLIANT_ITEMS[m]);
      }
    }

    function getInitialSelectedIds() {
      if (hasExplicitBaggage) {
        return baggageGroupItems.map(function (item) {
          return item.id;
        });
      }
      return DEFAULT_PRESELECTED_IDS.slice();
    }

    instanceCounter += 1;
    var prefix = 'tsa-checkpoint-' + String(instanceCounter);
    var headingId = prefix + '-heading';
    var trayHeadingId = prefix + '-tray-heading';
    var resultsHeadingId = prefix + '-results-heading';

    var selectedIds = new Set(getInitialSelectedIds());
    var phase = 'standby';
    var lastResult = null;
    var scanCount = 0;
    var scanTimer = null;
    var destroyed = false;

    var listeners = [];
    var checkboxesById = new Map();
    var cardById = new Map();

    function listen(target, type, handler, capture) {
      target.addEventListener(type, handler, Boolean(capture));
      listeners.push({
        target: target,
        type: type,
        handler: handler,
        capture: Boolean(capture),
      });
    }

    function clearScanTimer() {
      if (scanTimer !== null) {
        global.clearTimeout(scanTimer);
        scanTimer = null;
      }
    }

    function getSelectedItemsList() {
      var list = [];
      catalogById.forEach(function (item, id) {
        if (selectedIds.has(id)) {
          list.push(item);
        }
      });
      return list;
    }

    var root = createEl('div', 'tsa-root');
    root.setAttribute('data-tsa-phase', 'standby');

    var panel = createEl('div', 'tsa-panel');
    panel.setAttribute('role', 'region');
    panel.setAttribute('aria-labelledby', headingId);

    var header = createEl('div', 'tsa-header');
    var headerMeta = createEl('div', 'tsa-header-meta');
    var eyebrow = createEl('p', 'tsa-eyebrow');
    var slash = createEl('span', 'tsa-slash', '///');
    slash.setAttribute('aria-hidden', 'true');
    eyebrow.append(
      slash,
      document.createTextNode('CHIEFGYK3D INTERNATIONAL / SECURITY CHECKPOINT')
    );

    var heading = createEl('h2', 'tsa-heading', 'Transportation Shitposting Administration');
    heading.id = headingId;

    var subtitle = createEl(
      'p',
      'tsa-subtitle',
      'Optional X-ray screening for carry-on takes. Shoes stay on. Self-awareness stays in the gray bin.'
    );
    headerMeta.append(eyebrow, heading, subtitle);

    var laneBadge = createEl('div', 'tsa-lane-badge');
    laneBadge.append(buildScannerIcon());
    var laneText = createEl('span', 'tsa-lane-text', 'LANE 404 / X-RAY');
    laneBadge.append(laneText);

    header.append(headerMeta, laneBadge);

    var privacyBar = createEl('p', 'tsa-privacy');
    var privacyBadge = createEl('span', 'tsa-privacy-badge', 'FICTIONAL PROPS ONLY:');
    privacyBar.append(
      privacyBadge,
      document.createTextNode(
        ' Simulated local screening. Never asks for files, camera, microphone, or personal information.'
      )
    );

    var layout = createEl('div', 'tsa-layout');

    var trayColumn = createEl('div', 'tsa-tray-column');
    var trayHeader = createEl('div', 'tsa-section-header');
    var trayTitle = createEl('h3', 'tsa-section-title', 'Carry-On Bin Props');
    trayTitle.id = trayHeadingId;
    var trayCountBadge = createEl('span', 'tsa-tray-count');
    trayHeader.append(trayTitle, trayCountBadge);

    var presetRow = createEl('div', 'tsa-preset-row');
    presetRow.setAttribute('role', 'group');
    presetRow.setAttribute('aria-label', 'Quick tray presets');

    var presetCompliantBtn = createEl('button', 'tsa-btn tsa-btn-subtle', 'Load compliant tray');
    presetCompliantBtn.type = 'button';
    presetCompliantBtn.setAttribute('data-tsa-action', 'preset-compliant');

    var presetContrabandBtn = createEl('button', 'tsa-btn tsa-btn-subtle', 'Load all contraband');
    presetContrabandBtn.type = 'button';
    presetContrabandBtn.setAttribute('data-tsa-action', 'preset-contraband');

    var presetEmptyBtn = createEl('button', 'tsa-btn tsa-btn-subtle', 'Empty bin');
    presetEmptyBtn.type = 'button';
    presetEmptyBtn.setAttribute('data-tsa-action', 'preset-empty');

    presetRow.append(presetCompliantBtn, presetContrabandBtn, presetEmptyBtn);

    var propGroupsContainer = createEl('div', 'tsa-prop-groups');

    function buildPropGroup(groupTitleText, groupItems, groupKind) {
      if (!groupItems.length) {
        return null;
      }
      var fieldset = createEl('fieldset', 'tsa-fieldset tsa-fieldset-' + groupKind);
      var legend = createEl('legend', 'tsa-legend', groupTitleText);
      fieldset.append(legend);

      var list = createEl('div', 'tsa-prop-list');
      for (var i = 0; i < groupItems.length; i += 1) {
        var item = groupItems[i];
        var checkboxId = prefix + '-item-' + item.id;

        var labelEl = createEl('label', 'tsa-prop-card');
        labelEl.setAttribute('for', checkboxId);
        labelEl.setAttribute('data-prop-id', item.id);
        labelEl.setAttribute('data-prohibited', item.prohibited ? 'true' : 'false');

        var checkbox = createEl('input', 'tsa-prop-checkbox');
        checkbox.type = 'checkbox';
        checkbox.id = checkboxId;
        checkbox.name = prefix + '-tray';
        checkbox.value = item.id;

        var body = createEl('span', 'tsa-prop-body');
        var topLine = createEl('span', 'tsa-prop-top');
        var nameEl = createEl('span', 'tsa-prop-name', item.label);
        var codeEl = createEl(
          'span',
          item.prohibited ? 'tsa-prop-tag tsa-prop-tag-flag' : 'tsa-prop-tag tsa-prop-tag-clear',
          item.weightKg !== null ? item.code + ' / ' + String(item.weightKg) + ' kg' : item.code
        );
        topLine.append(nameEl, codeEl);

        var metaLine = createEl(
          'span',
          'tsa-prop-meta',
          item.tsaFlag + ' - ' + item.density
        );

        body.append(topLine, metaLine);
        labelEl.append(checkbox, body);
        list.append(labelEl);

        checkboxesById.set(item.id, checkbox);
        cardById.set(item.id, labelEl);

        (function (itemId, inputEl) {
          listen(inputEl, 'change', function () {
            if (destroyed || phase === 'scanning') {
              inputEl.checked = selectedIds.has(itemId);
              return;
            }
            if (inputEl.checked) {
              selectedIds.add(itemId);
            } else {
              selectedIds.delete(itemId);
            }
            if (phase === 'complete') {
              phase = 'standby';
            }
            render();
          });
        })(item.id, checkbox);
      }

      fieldset.append(list);
      return fieldset;
    }

    var baggageGroupEl = buildPropGroup(
      'Declared Baggage From Check-In',
      baggageGroupItems,
      'baggage'
    );
    var contrabandGroupEl = buildPropGroup(
      'Prohibited Shitposting Contraband',
      contrabandGroupItems,
      'contraband'
    );
    var compliantGroupEl = buildPropGroup(
      'Compliant Carry-On Props',
      compliantGroupItems,
      'compliant'
    );

    if (baggageGroupEl) {
      propGroupsContainer.append(baggageGroupEl);
    }
    if (contrabandGroupEl) {
      propGroupsContainer.append(contrabandGroupEl);
    }
    if (compliantGroupEl) {
      propGroupsContainer.append(compliantGroupEl);
    }

    trayColumn.append(trayHeader, presetRow, propGroupsContainer);

    var scannerColumn = createEl('div', 'tsa-scanner-column');

    var monitor = createEl('div', 'tsa-monitor');
    monitor.setAttribute('data-tsa-monitor-state', 'standby');

    var monitorBar = createEl('div', 'tsa-monitor-bar');
    var monitorLabel = createEl('span', 'tsa-monitor-label', 'X-RAY BELT // FALSE-COLOR DENSITY');
    var monitorStatus = createEl('span', 'tsa-monitor-status', 'STANDBY');
    monitorBar.append(monitorLabel, monitorStatus);

    var viewport = createEl('div', 'tsa-viewport');
    var gridOverlay = createEl('div', 'tsa-grid-overlay');
    gridOverlay.setAttribute('aria-hidden', 'true');
    var scanBeam = createEl('div', 'tsa-scan-beam');
    scanBeam.setAttribute('aria-hidden', 'true');
    var beltTray = createEl('div', 'tsa-belt-tray');
    beltTray.setAttribute('aria-label', 'Simulated X-ray tray preview');
    viewport.append(gridOverlay, scanBeam, beltTray);

    var actionBar = createEl('div', 'tsa-actions');

    var scanBtn = createEl('button', 'tsa-btn tsa-btn-primary', 'Run X-Ray Scan');
    scanBtn.type = 'button';
    scanBtn.setAttribute('data-tsa-action', 'scan');

    var replayBtn = createEl('button', 'tsa-btn tsa-btn-secondary', 'Replay scan');
    replayBtn.type = 'button';
    replayBtn.setAttribute('data-tsa-action', 'replay');
    replayBtn.hidden = true;

    var skipBtn = createEl('button', 'tsa-btn tsa-btn-secondary', 'Skip screening');
    skipBtn.type = 'button';
    skipBtn.setAttribute('data-tsa-action', 'skip');

    var resetBtn = createEl('button', 'tsa-btn tsa-btn-ghost', 'Reset checkpoint');
    resetBtn.type = 'button';
    resetBtn.setAttribute('data-tsa-action', 'reset');

    actionBar.append(scanBtn, replayBtn, skipBtn, resetBtn);

    var liveStatus = createEl('div', 'tsa-live-status');
    liveStatus.setAttribute('role', 'status');
    liveStatus.setAttribute('aria-live', 'polite');

    var secondaryBox = createEl('div', 'tsa-secondary-box');
    secondaryBox.setAttribute('role', 'alert');
    secondaryBox.hidden = true;

    var secondaryStamp = createEl('p', 'tsa-secondary-stamp', SECONDARY_BANNER);
    var secondaryAudacity = createEl('p', 'tsa-secondary-audacity');
    var secondaryCopy = createEl(
      'p',
      'tsa-secondary-copy',
      'Step aside for Secondary Inspection Booth B. Surrender prohibited carry-on takes to re-screen cleanly, or continue with your official citation.'
    );
    var secondaryActions = createEl('div', 'tsa-secondary-actions');
    var surrenderBtn = createEl(
      'button',
      'tsa-btn tsa-btn-warning',
      'Surrender contraband and re-screen'
    );
    surrenderBtn.type = 'button';
    surrenderBtn.setAttribute('data-tsa-action', 'surrender');
    secondaryActions.append(surrenderBtn);
    secondaryBox.append(secondaryStamp, secondaryAudacity, secondaryCopy, secondaryActions);

    var resultsBox = createEl('div', 'tsa-results');
    resultsBox.setAttribute('role', 'region');
    resultsBox.setAttribute('aria-labelledby', resultsHeadingId);
    resultsBox.hidden = true;

    var resultsHeader = createEl('div', 'tsa-results-header');
    var resultsHeading = createEl('h3', 'tsa-results-heading', 'Text Screening Results');
    resultsHeading.id = resultsHeadingId;
    var resultsVerdict = createEl('span', 'tsa-verdict-badge');
    resultsHeader.append(resultsHeading, resultsVerdict);

    var resultsSummary = createEl('p', 'tsa-results-summary');
    var resultsMeta = createEl('dl', 'tsa-results-meta');
    var resultsList = createEl('ul', 'tsa-results-list');
    var reportPre = createEl('pre', 'tsa-report-text');

    resultsBox.append(resultsHeader, resultsSummary, resultsMeta, resultsList, reportPre);

    monitor.append(monitorBar, viewport);
    scannerColumn.append(monitor, actionBar, liveStatus, secondaryBox, resultsBox);

    layout.append(trayColumn, scannerColumn);
    panel.append(header, privacyBar, layout);
    root.append(panel);

    containerEl.replaceChildren(root);

    function appendMetaPair(dl, termText, descText) {
      var wrapper = createEl('div', 'tsa-meta-item');
      wrapper.append(
        createEl('dt', 'tsa-meta-term', termText),
        createEl('dd', 'tsa-meta-value', descText)
      );
      dl.append(wrapper);
    }

    function renderBeltTray(items) {
      beltTray.replaceChildren();
      if (!items.length) {
        beltTray.append(
          createEl(
            'p',
            'tsa-belt-empty',
            'Empty gray bin on conveyor. Ready for minimalist scan.'
          )
        );
        return;
      }

      var strip = createEl('div', 'tsa-belt-items');
      for (var i = 0; i < items.length; i += 1) {
        var item = items[i];
        var chip = createEl(
          'div',
          item.prohibited ? 'tsa-xray-chip tsa-xray-chip-flag' : 'tsa-xray-chip tsa-xray-chip-clear'
        );
        chip.setAttribute('data-xray-item', item.id);
        var chipCode = createEl('span', 'tsa-xray-code', item.code);
        var chipLabel = createEl('span', 'tsa-xray-label', item.label);
        chip.append(chipCode, chipLabel);
        strip.append(chip);
      }
      beltTray.append(strip);
    }

    function renderResults(result) {
      if (!result) {
        resultsBox.hidden = true;
        secondaryBox.hidden = true;
        return;
      }

      resultsBox.hidden = false;
      resultsBox.setAttribute('data-tsa-outcome', result.outcome);
      resultsVerdict.textContent = result.headline;
      resultsVerdict.className =
        'tsa-verdict-badge tsa-verdict-' + result.outcome;
      resultsSummary.textContent = result.summary;

      resultsMeta.replaceChildren();
      appendMetaPair(resultsMeta, 'Outcome', result.outcome.toUpperCase());
      appendMetaPair(resultsMeta, 'Audacity rating', result.audacityLabel);
      appendMetaPair(resultsMeta, 'Items scanned', String(result.totalCount));
      appendMetaPair(resultsMeta, 'Scans completed', String(scanCount));

      resultsList.replaceChildren();
      if (result.outcome === 'skipped') {
        var skippedLi = createEl('li', 'tsa-finding tsa-finding-skipped');
        skippedLi.append(
          createEl('strong', 'tsa-finding-title', 'CHECKPOINT BYPASSED'),
          createEl(
            'span',
            'tsa-finding-detail',
            'No contraband confiscated. You may run the scan later or reset this checkpoint.'
          )
        );
        resultsList.append(skippedLi);
      } else if (result.totalCount === 0) {
        var emptyLi = createEl('li', 'tsa-finding tsa-finding-clear');
        emptyLi.append(
          createEl('strong', 'tsa-finding-title', 'EMPTY TRAY'),
          createEl(
            'span',
            'tsa-finding-detail',
            'Zero carry-on props placed on belt. Cleared for quiet departure.'
          )
        );
        resultsList.append(emptyLi);
      } else {
        for (var f = 0; f < result.flaggedItems.length; f += 1) {
          var flagged = result.flaggedItems[f];
          var flagLi = createEl('li', 'tsa-finding tsa-finding-flag');
          flagLi.append(
            createEl(
              'strong',
              'tsa-finding-title',
              '[' + flagged.code + '] ' + flagged.label + ' (' + flagged.tsaFlag + ')'
            ),
            createEl('span', 'tsa-finding-detail', flagged.note)
          );
          resultsList.append(flagLi);
        }
        for (var c = 0; c < result.compliantItems.length; c += 1) {
          var clean = result.compliantItems[c];
          var cleanLi = createEl('li', 'tsa-finding tsa-finding-clear');
          cleanLi.append(
            createEl(
              'strong',
              'tsa-finding-title',
              '[' + clean.code + '] ' + clean.label + ' (' + clean.tsaFlag + ')'
            ),
            createEl('span', 'tsa-finding-detail', clean.note)
          );
          resultsList.append(cleanLi);
        }
      }

      reportPre.textContent = result.reportText;

      if (result.secondaryRequired) {
        secondaryBox.hidden = false;
        secondaryAudacity.textContent =
          result.audacityLabel + ' (' + String(result.flaggedCount) + ' item' + (result.flaggedCount === 1 ? '' : 's') + ' flagged)';
      } else {
        secondaryBox.hidden = true;
      }
    }

    function render() {
      if (destroyed) {
        return;
      }

      var items = getSelectedItemsList();
      var isScanning = phase === 'scanning';
      var monitorState = phase === 'complete' && lastResult ? lastResult.outcome : phase;

      root.setAttribute('data-tsa-phase', phase);
      monitor.setAttribute('data-tsa-monitor-state', monitorState);

      trayCountBadge.textContent =
        String(items.length) + ' item' + (items.length === 1 ? '' : 's') + ' in bin';

      checkboxesById.forEach(function (inputEl, id) {
        var checked = selectedIds.has(id);
        inputEl.checked = checked;
        inputEl.disabled = isScanning;
        var card = cardById.get(id);
        if (card) {
          card.setAttribute('data-selected', checked ? 'true' : 'false');
        }
      });

      presetCompliantBtn.disabled = isScanning;
      presetContrabandBtn.disabled = isScanning;
      presetEmptyBtn.disabled = isScanning;
      scanBtn.disabled = isScanning;
      replayBtn.disabled = isScanning;
      replayBtn.hidden = scanCount === 0 && !lastResult;

      if (isScanning) {
        monitorStatus.textContent = 'SCANNING TRAY...';
        scanBtn.textContent = 'Scanning...';
      } else if (phase === 'complete' && lastResult) {
        monitorStatus.textContent = lastResult.headline;
        scanBtn.textContent = 'Run X-Ray Scan';
      } else {
        monitorStatus.textContent = 'STANDBY';
        scanBtn.textContent = 'Run X-Ray Scan';
      }

      renderBeltTray(items);
      renderResults(phase === 'complete' ? lastResult : null);
    }

    function finishScan(itemsSnapshot) {
      if (destroyed) {
        return;
      }
      scanTimer = null;
      scanCount += 1;
      lastResult = evaluateTray(itemsSnapshot);
      phase = 'complete';
      liveStatus.textContent = lastResult.headline + ' ' + lastResult.summary;
      render();
      if (onComplete) {
        onComplete(getResultClone(lastResult));
      }
    }

    function getResultClone(result) {
      if (!result) {
        return null;
      }
      return {
        outcome: result.outcome,
        skipped: result.skipped,
        cleared: result.cleared,
        secondaryRequired: result.secondaryRequired,
        headline: result.headline,
        summary: result.summary,
        audacityLevel: result.audacityLevel,
        audacityCode: result.audacityCode,
        audacityLabel: result.audacityLabel,
        totalCount: result.totalCount,
        flaggedCount: result.flaggedCount,
        compliantCount: result.compliantCount,
        flaggedItems: result.flaggedItems.map(function (item) {
          return Object.assign({}, item);
        }),
        compliantItems: result.compliantItems.map(function (item) {
          return Object.assign({}, item);
        }),
        reportText: result.reportText,
        scanCount: scanCount,
      };
    }

    function runScan() {
      if (destroyed || phase === 'scanning') {
        return getState();
      }
      clearScanTimer();
      var itemsSnapshot = getSelectedItemsList();
      if (prefersReducedMotion()) {
        finishScan(itemsSnapshot);
        return getState();
      }
      phase = 'scanning';
      liveStatus.textContent = 'Scanning carry-on tray in Lane 404...';
      render();
      scanTimer = global.setTimeout(function () {
        finishScan(itemsSnapshot);
      }, SCAN_DURATION_MS);
      return getState();
    }

    function skipScreening() {
      if (destroyed) {
        return getState();
      }
      clearScanTimer();
      var itemsSnapshot = getSelectedItemsList();
      lastResult = buildSkippedResult(itemsSnapshot);
      phase = 'complete';
      liveStatus.textContent = lastResult.headline + '. ' + lastResult.summary;
      render();
      var payload = getResultClone(lastResult);
      if (onSkip) {
        onSkip(payload);
      }
      if (onComplete) {
        onComplete(payload);
      }
      return getState();
    }

    function surrenderContraband() {
      if (destroyed || phase === 'scanning') {
        return getState();
      }
      var remaining = new Set();
      selectedIds.forEach(function (id) {
        var item = catalogById.get(id);
        if (item && !item.prohibited) {
          remaining.add(id);
        }
      });
      selectedIds = remaining;
      return runScan();
    }

    function selectItems(ids) {
      if (destroyed || phase === 'scanning') {
        return getState();
      }
      var next = new Set();
      if (Array.isArray(ids)) {
        for (var i = 0; i < ids.length; i += 1) {
          if (typeof ids[i] === 'string' && catalogById.has(ids[i])) {
            next.add(ids[i]);
          }
        }
      }
      selectedIds = next;
      if (phase === 'complete') {
        phase = 'standby';
      }
      render();
      return getState();
    }

    function resetCheckpoint() {
      if (destroyed) {
        return getState();
      }
      clearScanTimer();
      selectedIds = new Set(getInitialSelectedIds());
      phase = 'standby';
      lastResult = null;
      scanCount = 0;
      liveStatus.textContent = 'Checkpoint reset. Tray ready for screening.';
      render();
      if (onReset) {
        onReset(getState());
      }
      return getState();
    }

    function getState() {
      var items = getSelectedItemsList();
      return {
        phase: phase,
        outcome: lastResult ? lastResult.outcome : null,
        selectedIds: items.map(function (item) {
          return item.id;
        }),
        selectedItems: items.map(function (item) {
          return Object.assign({}, item);
        }),
        lastResult: getResultClone(lastResult),
        scanCount: scanCount,
        reducedMotion: prefersReducedMotion(),
      };
    }

    function blockAccidentalSubmit(event) {
      event.preventDefault();
      event.stopPropagation();
    }

    listen(scanBtn, 'click', function () {
      runScan();
    });

    listen(replayBtn, 'click', function () {
      runScan();
    });

    listen(skipBtn, 'click', function () {
      skipScreening();
    });

    listen(resetBtn, 'click', function () {
      resetCheckpoint();
    });

    listen(surrenderBtn, 'click', function () {
      surrenderContraband();
    });

    listen(presetCompliantBtn, 'click', function () {
      selectItems(
        compliantGroupItems.map(function (item) {
          return item.id;
        })
      );
      liveStatus.textContent = 'Compliant carry-on props loaded into bin.';
    });

    listen(presetContrabandBtn, 'click', function () {
      var allFlagged = [];
      catalogById.forEach(function (item, id) {
        if (item.prohibited) {
          allFlagged.push(id);
        }
      });
      selectItems(allFlagged);
      liveStatus.textContent = 'All prohibited shitposting contraband loaded into bin.';
    });

    listen(presetEmptyBtn, 'click', function () {
      selectItems([]);
      liveStatus.textContent = 'Carry-on bin emptied.';
    });

    var ancestorForm =
      typeof containerEl.closest === 'function' ? containerEl.closest('form') : null;
    listen(root, 'submit', blockAccidentalSubmit, true);
    if (ancestorForm) {
      listen(ancestorForm, 'submit', blockAccidentalSubmit, true);
    }

    function destroy() {
      if (destroyed) {
        return;
      }
      destroyed = true;
      clearScanTimer();
      for (var i = 0; i < listeners.length; i += 1) {
        var entry = listeners[i];
        entry.target.removeEventListener(entry.type, entry.handler, entry.capture);
      }
      listeners.length = 0;
      checkboxesById.clear();
      cardById.clear();
      selectedIds.clear();
      lastResult = null;
      containerEl.replaceChildren();
      activeInstances.delete(containerEl);
    }

    render();

    if (opts.autoFocus) {
      scanBtn.focus();
    }

    var controller = Object.freeze({
      getState: getState,
      selectItems: selectItems,
      scan: runScan,
      replay: runScan,
      skip: skipScreening,
      surrenderContraband: surrenderContraband,
      reset: resetCheckpoint,
      destroy: destroy,
    });

    activeInstances.set(containerEl, controller);
    return controller;
  }

  var api = Object.freeze({
    SECONDARY_BANNER: SECONDARY_BANNER,
    CLEAR_BANNER: CLEAR_BANNER,
    SKIPPED_BANNER: SKIPPED_BANNER,
    CONTRABAND_ITEMS: CONTRABAND_ITEMS,
    COMPLIANT_ITEMS: COMPLIANT_ITEMS,
    DEFAULT_PROPS: DEFAULT_PROPS,
    normalizeBaggageItems: normalizeBaggageItems,
    evaluateTray: evaluateTray,
    mount: mount,
  });

  if (global) {
    global.IDGAFTSA = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
