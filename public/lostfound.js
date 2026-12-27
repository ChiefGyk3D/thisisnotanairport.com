(function (global) {
  'use strict';

  var CATEGORIES = Object.freeze([
    Object.freeze({ id: 'all', label: 'All items' }),
    Object.freeze({ id: 'cognition', label: 'Cognition' }),
    Object.freeze({ id: 'perspective', label: 'Perspective' }),
    Object.freeze({ id: 'composure', label: 'Composure' }),
    Object.freeze({ id: 'documentation', label: 'Documentation' }),
  ]);

  var CATEGORY_LABELS = Object.freeze({
    all: 'All items',
    cognition: 'Cognition',
    perspective: 'Perspective',
    composure: 'Composure',
    documentation: 'Documentation',
  });

  var RAW_ITEMS = [
    {
      id: 'common-sense',
      bin: 'LF-01',
      name: 'Common sense',
      category: 'cognition',
      status: 'UNCLAIMED SINCE 2016',
      lastSeen: 'Comments section, Gate 404',
      description:
        'Compact, practical, and rarely carried through security. Left behind near an eight-paragraph departure post.',
      claimResponse:
        'Claim LF-01 logged. Item remains in holding pending a basic situational awareness check. No contact information requested or stored.',
      keywords: ['logic', 'judgment', 'basics', 'sanity'],
    },
    {
      id: 'reading-comprehension',
      bin: 'LF-02',
      name: 'Reading comprehension',
      category: 'cognition',
      status: 'HEAVILY SKIMMED',
      lastSeen: 'Headline-only express lane',
      description:
        'Found unopened beneath a 900-word reply to a post the passenger clearly did not finish reading.',
      claimResponse:
        'Claim LF-02 logged. Release requires reading at least two complete sentences before replying. Local claim slip issued.',
      keywords: ['reading', 'skim', 'headline', 'literacy'],
    },
    {
      id: 'the-last-brain-cell',
      bin: 'LF-03',
      name: 'The last brain cell',
      category: 'cognition',
      status: 'HANDLE WITH CARE',
      lastSeen: 'Baggage Carousel 04',
      description:
        'Single unit, mildly overheated, still trying its best. Turned in after a passenger tried to argue with a screenshot.',
      claimResponse:
        'Claim LF-03 logged. Please keep this item in your personal possession for the remainder of the flight. Replacements are out of stock.',
      keywords: ['brain', 'cell', 'thought', 'overheated'],
    },
    {
      id: 'the-point-of-the-video',
      bin: 'LF-04',
      name: 'The point of the video',
      category: 'perspective',
      status: 'MISSED AT 0:04',
      lastSeen: 'Comment reply thread, Concourse B',
      description:
        'Stated plainly in the first fifteen seconds, repeated on screen, and still dropped at the curb.',
      claimResponse:
        'Claim LF-04 logged. Item was located directly inside the video itself. Watching past the opening five seconds is advised.',
      keywords: ['point', 'video', 'clip', 'missed'],
    },
    {
      id: 'dignity',
      bin: 'LF-05',
      name: 'Dignity',
      category: 'composure',
      status: 'ABANDONED AT GATE',
      lastSeen: 'Public unfollow announcement desk',
      description:
        'Surrendered voluntarily while announcing a permanent exit for the fourth time this quarter.',
      claimResponse:
        'Claim LF-05 logged. Salvageable if you close the tab quietly right now. No callback number needed.',
      keywords: ['pride', 'composure', 'exit', 'unfollow'],
    },
    {
      id: 'media-literacy',
      bin: 'LF-06',
      name: 'Media literacy',
      category: 'perspective',
      status: 'EXPIRED PASS',
      lastSeen: 'Satire checkpoint',
      description:
        'Misplaced while treating an obvious joke website as an official aviation authority.',
      claimResponse:
        'Claim LF-06 logged. Please inspect the source, the tone, and the cartoon penguin before escalating to management.',
      keywords: ['media', 'satire', 'source', 'joke'],
    },
    {
      id: 'context',
      bin: 'LF-07',
      name: 'Context',
      category: 'perspective',
      status: 'CROPPED OUT',
      lastSeen: 'Quote-post transfer bus',
      description:
        'Separated from a three-second clip during transit. Original thread left intact at the departure gate.',
      claimResponse:
        'Claim LF-07 logged. Full surrounding details have been reattached locally. Please avoid cropping them off again.',
      keywords: ['thread', 'cropped', 'clip', 'nuance'],
    },
    {
      id: 'the-fucking-manual',
      bin: 'LF-08',
      name: 'The fucking manual',
      category: 'documentation',
      status: 'MINT / UNOPENED',
      lastSeen: 'README kiosk, Terminal 1',
      description:
        'Factory sealed, zero creases, answers the exact question asked in all caps ten minutes ago.',
      claimResponse:
        'Claim LF-08 logged. RTFM release form stamped and filed in local memory. Counter staff recommends starting at section one.',
      keywords: ['rtfm', 'manual', 'docs', 'readme', 'documentation'],
    },
  ];

  var ITEMS = Object.freeze(
    RAW_ITEMS.map(function (item) {
      return Object.freeze({
        id: item.id,
        bin: item.bin,
        name: item.name,
        category: item.category,
        categoryLabel: CATEGORY_LABELS[item.category] || item.category,
        status: item.status,
        lastSeen: item.lastSeen,
        description: item.description,
        claimResponse: item.claimResponse,
        keywords: Object.freeze(item.keywords.slice()),
      });
    })
  );

  var ITEMS_BY_ID = Object.create(null);
  for (var itemIdx = 0; itemIdx < ITEMS.length; itemIdx += 1) {
    ITEMS_BY_ID[ITEMS[itemIdx].id] = ITEMS[itemIdx];
  }

  var EMPTY_BAGGAGE_MESSAGE =
    'No checked emotional baggage on file. Either you skipped check-in, traveled strictly with audacity, or abandoned your luggage at Gate 404. Carousel 04 will continue turning anyway.';

  var NO_MATCH_MESSAGE =
    'No matching items found in Lost & Found. Either you never packed it in the first place, or Security already confiscated it at the gate.';

  var STANDBY_SLIP_MESSAGE =
    'Counter standby: select any item below to log a local claim slip. No name, email, phone number, or address is ever requested.';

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

  function normalizeCategory(category) {
    if (typeof category !== 'string') {
      return 'all';
    }
    var clean = category.trim().toLowerCase();
    return Object.prototype.hasOwnProperty.call(CATEGORY_LABELS, clean)
      ? clean
      : 'all';
  }

  function normalizeBaggageItems(rawItems) {
    if (!Array.isArray(rawItems)) {
      return Object.freeze([]);
    }
    var result = [];
    for (var i = 0; i < rawItems.length; i += 1) {
      var entry = rawItems[i];
      if (typeof entry === 'string') {
        var textLabel = entry.trim();
        if (textLabel) {
          result.push(
            Object.freeze({
              id: 'bag-' + (result.length + 1),
              label: textLabel,
              weightKg: null,
              tsaFlag: null,
              category: null,
            })
          );
        }
      } else if (entry && typeof entry === 'object') {
        var rawLabel =
          entry.label !== undefined
            ? entry.label
            : entry.name !== undefined
              ? entry.name
              : entry.title !== undefined
                ? entry.title
                : entry.id;
        var label = rawLabel !== undefined && rawLabel !== null ? String(rawLabel).trim() : '';
        if (!label) {
          continue;
        }
        var rawId =
          entry.id !== undefined && entry.id !== null && String(entry.id).trim()
            ? String(entry.id).trim()
            : 'bag-' + (result.length + 1);
        var weight = null;
        if (entry.weightKg !== undefined && entry.weightKg !== null) {
          var numericWeight = Number(entry.weightKg);
          if (Number.isFinite(numericWeight) && numericWeight >= 0) {
            weight = Math.round(numericWeight * 100) / 100;
          }
        }
        var tsaFlag =
          typeof entry.tsaFlag === 'string' && entry.tsaFlag.trim()
            ? entry.tsaFlag.trim()
            : null;
        var category =
          typeof entry.category === 'string' && entry.category.trim()
            ? entry.category.trim()
            : null;
        result.push(
          Object.freeze({
            id: rawId,
            label: label,
            weightKg: weight,
            tsaFlag: tsaFlag,
            category: category,
          })
        );
      }
    }
    return Object.freeze(result);
  }

  function searchItems(query, category) {
    var cleanCategory = normalizeCategory(category);
    var cleanQuery = typeof query === 'string' ? query.trim().toLowerCase() : '';
    var tokens = cleanQuery ? cleanQuery.split(/\s+/).filter(Boolean) : [];

    var matches = ITEMS.filter(function (item) {
      if (cleanCategory !== 'all' && item.category !== cleanCategory) {
        return false;
      }
      if (!tokens.length) {
        return true;
      }
      var haystack = [
        item.name,
        item.bin,
        item.categoryLabel,
        item.status,
        item.lastSeen,
        item.description,
        item.keywords.join(' '),
      ]
        .join(' ')
        .toLowerCase();
      for (var t = 0; t < tokens.length; t += 1) {
        if (haystack.indexOf(tokens[t]) === -1) {
          return false;
        }
      }
      return true;
    });

    return Object.freeze(matches);
  }

  function getItems() {
    return ITEMS;
  }

  function formatBaggageTextLine(bag, index) {
    var parts = ['Tag ' + String(index + 1).padStart(2, '0') + ': ' + bag.label];
    if (bag.weightKg !== null) {
      parts.push(bag.weightKg + ' kg');
    }
    if (bag.tsaFlag) {
      parts.push('[' + bag.tsaFlag + ']');
    }
    return parts.join(' - ');
  }

  function computeTotalWeight(baggageItems) {
    var total = 0;
    var hasWeight = false;
    for (var i = 0; i < baggageItems.length; i += 1) {
      if (baggageItems[i].weightKg !== null) {
        total += baggageItems[i].weightKg;
        hasWeight = true;
      }
    }
    if (!hasWeight) {
      return null;
    }
    return Math.round(total * 100) / 100;
  }

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFLostFound.mount requires a valid DOM element.');
    }

    var existing = activeInstances.get(containerEl);
    if (existing) {
      existing.destroy();
    }

    var opts = options && typeof options === 'object' ? options : {};
    var onClaim = typeof opts.onClaim === 'function' ? opts.onClaim : null;
    var onReset = typeof opts.onReset === 'function' ? opts.onReset : null;

    instanceCounter += 1;
    var prefix = 'lostfound-' + instanceCounter;
    var headingId = prefix + '-heading';
    var baggageHeadingId = prefix + '-baggage-heading';
    var inventoryHeadingId = prefix + '-inventory-heading';
    var searchId = prefix + '-search';
    var countId = prefix + '-count';

    var motionQuery =
      typeof global.matchMedia === 'function'
        ? global.matchMedia('(prefers-reduced-motion: reduce)')
        : null;

    var state = {
      baggageItems: normalizeBaggageItems(opts.baggageItems),
      query: '',
      category: 'all',
      claimedIds: [],
      lastClaim: null,
      statusMessage: STANDBY_SLIP_MESSAGE,
      reducedMotion: motionQuery ? Boolean(motionQuery.matches) : false,
      carouselPaused: false,
      destroyed: false,
    };

    var listeners = [];
    function listen(target, type, handler) {
      target.addEventListener(type, handler);
      listeners.push({ target: target, type: type, handler: handler });
    }

    // Root panel structure
    var root = createEl('div', 'lostfound-root');
    var panel = createEl('div', 'lostfound-panel');
    panel.setAttribute('role', 'region');
    panel.setAttribute('aria-labelledby', headingId);

    var header = createEl('div', 'lostfound-header');
    var eyebrow = createEl('p', 'lostfound-eyebrow');
    var slash = createEl('span', 'lostfound-slash', '///');
    slash.setAttribute('aria-hidden', 'true');
    eyebrow.append(
      slash,
      document.createTextNode('CHIEFGYK3D INTERNATIONAL / BAGGAGE & LOST PROPERTY')
    );

    var heading = createEl('h2', 'lostfound-heading', 'Baggage Claim & Lost & Found');
    heading.id = headingId;

    var subtitle = createEl(
      'p',
      'lostfound-subtitle',
      'Track checked emotional luggage on Carousel 04 or browse unclaimed cognitive essentials at the counter.'
    );
    header.append(eyebrow, heading, subtitle);

    var privacyBanner = createEl('p', 'lostfound-privacy');
    var privacyBadge = createEl('span', 'lostfound-privacy-badge', 'NO CONTACT INFO:');
    privacyBanner.append(
      privacyBadge,
      document.createTextNode(
        ' Lost & Found never asks for your name, email, phone number, or address. All claims stay in browser memory and clear on reset.'
      )
    );

    // Baggage Claim section
    var baggageBlock = createEl('div', 'lostfound-block lostfound-baggage-block');
    baggageBlock.setAttribute('role', 'region');
    baggageBlock.setAttribute('aria-labelledby', baggageHeadingId);

    var baggageHeader = createEl('div', 'lostfound-block-header');
    var baggageTitleGroup = createEl('div', 'lostfound-block-title-group');
    var baggageHeading = createEl('h3', 'lostfound-block-heading', 'Baggage Claim / Carousel 04');
    baggageHeading.id = baggageHeadingId;
    var baggageMeta = createEl('p', 'lostfound-block-meta');
    baggageTitleGroup.append(baggageHeading, baggageMeta);

    var pauseBeltBtn = createEl('button', 'lostfound-btn lostfound-btn-secondary lostfound-belt-toggle', 'Pause belt');
    pauseBeltBtn.type = 'button';
    pauseBeltBtn.setAttribute('aria-pressed', 'false');

    baggageHeader.append(baggageTitleGroup, pauseBeltBtn);

    var baggageStage = createEl('div', 'lostfound-baggage-stage');
    baggageBlock.append(baggageHeader, baggageStage);

    // Lost & Found inventory section
    var inventoryBlock = createEl('div', 'lostfound-block lostfound-inventory-block');
    inventoryBlock.setAttribute('role', 'region');
    inventoryBlock.setAttribute('aria-labelledby', inventoryHeadingId);

    var inventoryHeader = createEl('div', 'lostfound-block-header');
    var inventoryHeading = createEl('h3', 'lostfound-block-heading', 'Lost & Found Inventory');
    inventoryHeading.id = inventoryHeadingId;

    var resetBtn = createEl('button', 'lostfound-btn lostfound-btn-secondary lostfound-reset-btn', 'Reset counter');
    resetBtn.type = 'button';
    inventoryHeader.append(inventoryHeading, resetBtn);

    // Controls: search + category filters
    var controls = createEl('div', 'lostfound-controls');

    var searchRow = createEl('div', 'lostfound-search-row');
    var searchLabel = createEl('label', 'lostfound-search-label', 'Search Lost & Found inventory');
    searchLabel.setAttribute('for', searchId);

    var searchInputWrap = createEl('div', 'lostfound-search-input-wrap');
    var searchInput = createEl('input', 'lostfound-search-input');
    searchInput.id = searchId;
    searchInput.type = 'search';
    searchInput.name = 'lostfound-query';
    searchInput.autocomplete = 'off';
    searchInput.spellcheck = false;
    searchInput.placeholder = 'Search items (e.g., common sense, dignity, manual)...';
    searchInput.setAttribute('aria-describedby', countId);

    var clearSearchBtn = createEl('button', 'lostfound-btn lostfound-btn-secondary lostfound-clear-btn', 'Clear');
    clearSearchBtn.type = 'button';
    clearSearchBtn.setAttribute('aria-label', 'Clear search query');
    clearSearchBtn.hidden = true;

    searchInputWrap.append(searchInput, clearSearchBtn);
    searchRow.append(searchLabel, searchInputWrap);

    var filterBar = createEl('div', 'lostfound-filters');
    filterBar.setAttribute('role', 'group');
    filterBar.setAttribute('aria-label', 'Filter Lost & Found by category');

    var filterButtons = Object.create(null);
    for (var cIdx = 0; cIdx < CATEGORIES.length; cIdx += 1) {
      (function (cat) {
        var chip = createEl('button', 'lostfound-chip', cat.label);
        chip.type = 'button';
        chip.setAttribute('data-category', cat.id);
        chip.setAttribute('aria-pressed', cat.id === 'all' ? 'true' : 'false');
        listen(chip, 'click', function () {
          setCategory(cat.id);
        });
        filterButtons[cat.id] = chip;
        filterBar.append(chip);
      })(CATEGORIES[cIdx]);
    }

    var countLine = createEl('p', 'lostfound-count');
    countLine.id = countId;

    controls.append(searchRow, filterBar, countLine);

    // Local claim slip live region
    var slipRegion = createEl('div', 'lostfound-slip');
    slipRegion.setAttribute('role', 'status');
    slipRegion.setAttribute('aria-live', 'polite');
    slipRegion.setAttribute('aria-atomic', 'true');

    // Catalog grid & no-match region
    var catalogContainer = createEl('div', 'lostfound-catalog-wrap');

    inventoryBlock.append(inventoryHeader, controls, slipRegion, catalogContainer);

    panel.append(header, privacyBanner, baggageBlock, inventoryBlock);
    root.append(panel);

    function createBaggageTagItem(bag, index) {
      var li = createEl('li', 'lostfound-bag-tag');
      li.setAttribute('data-bag-id', bag.id);

      var top = createEl('div', 'lostfound-bag-tag-top');
      var code = createEl(
        'span',
        'lostfound-bag-code',
        'BAG ' + String(index + 1).padStart(2, '0')
      );
      top.append(code);
      if (bag.weightKg !== null) {
        top.append(createEl('span', 'lostfound-bag-weight', bag.weightKg + ' kg'));
      }

      var title = createEl('span', 'lostfound-bag-label', bag.label);
      li.append(top, title);

      if (bag.tsaFlag) {
        li.append(createEl('span', 'lostfound-bag-flag', bag.tsaFlag));
      }

      return li;
    }

    function renderBaggage() {
      if (motionQuery) {
        state.reducedMotion = Boolean(motionQuery.matches);
      }
      baggageStage.replaceChildren();
      var items = state.baggageItems;
      var totalWeight = computeTotalWeight(items);

      if (!items.length) {
        baggageStage.setAttribute('data-baggage-state', 'empty');
        baggageStage.setAttribute('data-view-mode', 'empty');
        baggageMeta.textContent = '0 emotional bags checked';
        pauseBeltBtn.hidden = true;

        var emptyBox = createEl('div', 'lostfound-baggage-empty');
        var emptyBadge = createEl('p', 'lostfound-empty-badge', 'CAROUSEL 04 / EMPTY');
        var emptyText = createEl('p', 'lostfound-empty-text', EMPTY_BAGGAGE_MESSAGE);
        var emptyHint = createEl(
          'p',
          'lostfound-empty-hint',
          'Check-in is optional. Proceed directly to Lost & Found below to file a local claim.'
        );
        emptyBox.append(emptyBadge, emptyText, emptyHint);
        baggageStage.append(emptyBox);
        return;
      }

      var countLabel = items.length + (items.length === 1 ? ' bag' : ' bags') + ' on file';
      if (totalWeight !== null) {
        countLabel += ' / ' + totalWeight + ' kg declared';
      }
      baggageStage.setAttribute('data-baggage-state', 'populated');

      if (state.reducedMotion) {
        baggageStage.setAttribute('data-view-mode', 'text-list');
        baggageMeta.textContent = countLabel + ' (text list mode for reduced motion)';
        pauseBeltBtn.hidden = true;

        var rmBadge = createEl('p', 'lostfound-rm-badge', 'REDUCED MOTION / TEXT LIST');
        var textList = createEl('ul', 'lostfound-baggage-textlist');
        textList.setAttribute('aria-label', 'Selected emotional baggage');

        for (var r = 0; r < items.length; r += 1) {
          var textItem = createEl(
            'li',
            'lostfound-baggage-textitem',
            formatBaggageTextLine(items[r], r)
          );
          textItem.setAttribute('data-bag-id', items[r].id);
          textList.append(textItem);
        }

        baggageStage.append(rmBadge, textList);
        return;
      }

      baggageStage.setAttribute('data-view-mode', 'carousel');
      baggageMeta.textContent = countLabel + (state.carouselPaused ? ' (belt paused)' : ' (belt active)');
      pauseBeltBtn.hidden = false;
      pauseBeltBtn.textContent = state.carouselPaused ? 'Resume belt' : 'Pause belt';
      pauseBeltBtn.setAttribute('aria-pressed', state.carouselPaused ? 'true' : 'false');

      var viewport = createEl('div', 'lostfound-carousel-viewport');
      viewport.setAttribute('data-paused', state.carouselPaused ? 'true' : 'false');

      var track = createEl('div', 'lostfound-carousel-track');
      var primaryList = createEl('ul', 'lostfound-carousel-list');
      primaryList.setAttribute('aria-label', 'Selected emotional baggage on Carousel 04');

      var cloneList = createEl('ul', 'lostfound-carousel-list lostfound-carousel-clone');
      cloneList.setAttribute('aria-hidden', 'true');

      for (var b = 0; b < items.length; b += 1) {
        primaryList.append(createBaggageTagItem(items[b], b));
        cloneList.append(createBaggageTagItem(items[b], b));
      }

      track.append(primaryList, cloneList);
      viewport.append(track);
      baggageStage.append(viewport);
    }

    function renderSlip() {
      slipRegion.replaceChildren();
      if (!state.lastClaim) {
        slipRegion.setAttribute('data-slip-state', 'standby');
        var standbyText = createEl('p', 'lostfound-slip-standby', state.statusMessage);
        slipRegion.append(standbyText);
        return;
      }

      slipRegion.setAttribute('data-slip-state', 'claimed');
      var claim = state.lastClaim;

      var slipHead = createEl('div', 'lostfound-slip-head');
      var slipTag = createEl(
        'span',
        'lostfound-slip-tag',
        'LOCAL CLAIM RECEIPT / ' + claim.bin
      );
      var slipCount = createEl(
        'span',
        'lostfound-slip-count',
        state.claimedIds.length + ' of ' + ITEMS.length + ' claimed locally'
      );
      slipHead.append(slipTag, slipCount);

      var slipTitle = createEl(
        'p',
        'lostfound-slip-title',
        claim.item.name + ' (' + claim.item.status + ')'
      );
      var slipBody = createEl('p', 'lostfound-slip-body', claim.response);
      slipRegion.append(slipHead, slipTitle, slipBody);
    }

    function renderFilters() {
      for (var i = 0; i < CATEGORIES.length; i += 1) {
        var catId = CATEGORIES[i].id;
        var btn = filterButtons[catId];
        var active = state.category === catId;
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        btn.classList.toggle('lostfound-chip-active', active);
      }
      clearSearchBtn.hidden = !state.query;
    }

    function renderCatalog() {
      catalogContainer.replaceChildren();
      var matches = searchItems(state.query, state.category);
      var claimedCount = state.claimedIds.length;
      countLine.textContent =
        'Showing ' +
        matches.length +
        ' of ' +
        ITEMS.length +
        ' items' +
        (claimedCount ? ' (' + claimedCount + ' claimed locally)' : '');

      if (!matches.length) {
        var noMatch = createEl('div', 'lostfound-nomatch');
        noMatch.setAttribute('role', 'status');
        noMatch.setAttribute('data-empty-search', 'true');

        var nmBadge = createEl('p', 'lostfound-empty-badge', 'NO MATCHING ITEMS ON SHELF');
        var nmText = createEl('p', 'lostfound-empty-text', NO_MATCH_MESSAGE);
        var clearAllBtn = createEl(
          'button',
          'lostfound-btn lostfound-btn-primary lostfound-clear-all-btn',
          'Clear search and filters'
        );
        clearAllBtn.type = 'button';
        clearAllBtn.addEventListener('click', function () {
          state.query = '';
          state.category = 'all';
          searchInput.value = '';
          renderFilters();
          renderCatalog();
          searchInput.focus();
        });

        noMatch.append(nmBadge, nmText, clearAllBtn);
        catalogContainer.append(noMatch);
        return;
      }

      var grid = createEl('ul', 'lostfound-grid');
      grid.setAttribute('aria-label', 'Lost and Found inventory items');

      for (var i = 0; i < matches.length; i += 1) {
        (function (item) {
          var isClaimed = state.claimedIds.indexOf(item.id) !== -1;
          var card = createEl('li', 'lostfound-card');
          card.setAttribute('data-item-id', item.id);
          card.setAttribute('data-claimed', isClaimed ? 'true' : 'false');

          var cardTop = createEl('div', 'lostfound-card-top');
          cardTop.append(
            createEl('span', 'lostfound-bin', item.bin),
            createEl('span', 'lostfound-status-badge', item.status)
          );

          var itemTitle = createEl('h4', 'lostfound-item-title', item.name);
          var lastSeen = createEl('p', 'lostfound-meta', 'Last seen: ' + item.lastSeen);
          var desc = createEl('p', 'lostfound-desc', item.description);

          var cardFooter = createEl('div', 'lostfound-card-footer');
          var categoryPill = createEl('span', 'lostfound-category-pill', item.categoryLabel);
          var claimBtn = createEl(
            'button',
            isClaimed
              ? 'lostfound-btn lostfound-btn-claimed lostfound-claim-btn'
              : 'lostfound-btn lostfound-btn-primary lostfound-claim-btn',
            isClaimed ? 'Claimed locally' : 'Claim item'
          );
          claimBtn.type = 'button';
          claimBtn.setAttribute('data-claim-id', item.id);
          claimBtn.setAttribute('aria-pressed', isClaimed ? 'true' : 'false');
          claimBtn.setAttribute(
            'aria-label',
            isClaimed ? 'View local claim slip for ' + item.name : 'Claim ' + item.name
          );
          claimBtn.addEventListener('click', function () {
            claim(item.id);
          });

          cardFooter.append(categoryPill, claimBtn);
          card.append(cardTop, itemTitle, lastSeen, desc, cardFooter);
          grid.append(card);
        })(matches[i]);
      }

      catalogContainer.append(grid);
    }

    function getState() {
      var visible = searchItems(state.query, state.category).map(function (it) {
        return it.id;
      });
      return Object.freeze({
        query: state.query,
        category: state.category,
        claimedIds: Object.freeze(state.claimedIds.slice()),
        lastClaim: state.lastClaim,
        visibleItemIds: Object.freeze(visible),
        baggageItems: state.baggageItems,
        baggageCount: state.baggageItems.length,
        reducedMotion: state.reducedMotion,
        carouselPaused: state.carouselPaused,
      });
    }

    function search(nextQuery) {
      if (state.destroyed) {
        return getState();
      }
      state.query = typeof nextQuery === 'string' ? nextQuery : '';
      if (searchInput.value !== state.query) {
        searchInput.value = state.query;
      }
      renderFilters();
      renderCatalog();
      return getState();
    }

    function setCategory(nextCategory) {
      if (state.destroyed) {
        return getState();
      }
      state.category = normalizeCategory(nextCategory);
      renderFilters();
      renderCatalog();
      return getState();
    }

    function claim(itemId) {
      if (state.destroyed || typeof itemId !== 'string') {
        return null;
      }
      var item = ITEMS_BY_ID[itemId];
      if (!item) {
        return null;
      }
      var alreadyClaimed = state.claimedIds.indexOf(item.id) !== -1;
      if (!alreadyClaimed) {
        state.claimedIds.push(item.id);
      }

      var payload = Object.freeze({
        itemId: item.id,
        bin: item.bin,
        ticketId: item.bin,
        item: item,
        response: item.claimResponse,
        alreadyClaimed: alreadyClaimed,
        claimedCount: state.claimedIds.length,
        totalItems: ITEMS.length,
      });

      state.lastClaim = payload;
      state.statusMessage = item.claimResponse;
      var restoreFocus =
        document.activeElement &&
        catalogContainer.contains(document.activeElement);
      renderSlip();
      renderCatalog();
      if (restoreFocus) {
        var matchingBtn = catalogContainer.querySelector(
          'button[data-claim-id="' + item.id + '"]'
        );
        if (matchingBtn) {
          matchingBtn.focus();
        }
      }

      if (onClaim) {
        onClaim(payload);
      }
      return payload;
    }

    function setBaggageItems(nextItems) {
      if (state.destroyed) {
        return getState();
      }
      state.baggageItems = normalizeBaggageItems(nextItems);
      renderBaggage();
      return getState();
    }

    function reset(resetOptions) {
      if (state.destroyed) {
        return getState();
      }
      var ro = resetOptions && typeof resetOptions === 'object' ? resetOptions : {};
      state.query = '';
      state.category = 'all';
      state.claimedIds = [];
      state.lastClaim = null;
      state.carouselPaused = false;
      state.statusMessage = 'Counter reset. Search, filters, and local claim slips cleared.';
      if (ro.clearBaggage === true) {
        state.baggageItems = Object.freeze([]);
      }
      searchInput.value = '';
      renderBaggage();
      renderFilters();
      renderSlip();
      renderCatalog();

      var snapshot = getState();
      if (onReset) {
        onReset(snapshot);
      }
      return snapshot;
    }

    function destroy() {
      if (state.destroyed) {
        return;
      }
      state.destroyed = true;
      for (var i = 0; i < listeners.length; i += 1) {
        var entry = listeners[i];
        entry.target.removeEventListener(entry.type, entry.handler);
      }
      listeners.length = 0;
      if (motionQuery && onMotionChange) {
        if (typeof motionQuery.removeEventListener === 'function') {
          motionQuery.removeEventListener('change', onMotionChange);
        } else if (typeof motionQuery.removeListener === 'function') {
          motionQuery.removeListener(onMotionChange);
        }
      }
      activeInstances.delete(containerEl);
      containerEl.replaceChildren();
    }

    // Event wiring
    listen(searchInput, 'input', function () {
      state.query = searchInput.value;
      renderFilters();
      renderCatalog();
    });

    listen(searchInput, 'keydown', function (event) {
      if (event.key === 'Enter') {
        event.preventDefault();
      } else if (event.key === 'Escape' && state.query) {
        event.preventDefault();
        search('');
      }
    });

    listen(clearSearchBtn, 'click', function () {
      search('');
      searchInput.focus();
    });

    listen(pauseBeltBtn, 'click', function () {
      state.carouselPaused = !state.carouselPaused;
      renderBaggage();
      pauseBeltBtn.focus();
    });

    listen(resetBtn, 'click', function () {
      reset();
    });

    var onMotionChange = null;
    if (motionQuery) {
      onMotionChange = function (event) {
        state.reducedMotion = Boolean(event.matches);
        renderBaggage();
      };
      if (typeof motionQuery.addEventListener === 'function') {
        motionQuery.addEventListener('change', onMotionChange);
      } else if (typeof motionQuery.addListener === 'function') {
        motionQuery.addListener(onMotionChange);
      }
    }

    containerEl.replaceChildren(root);
    renderBaggage();
    renderFilters();
    renderSlip();
    renderCatalog();

    var controller = Object.freeze({
      getState: getState,
      search: search,
      setCategory: setCategory,
      claim: claim,
      setBaggageItems: setBaggageItems,
      reset: reset,
      destroy: destroy,
    });

    activeInstances.set(containerEl, controller);
    return controller;
  }

  var api = Object.freeze({
    CATEGORIES: CATEGORIES,
    ITEMS: ITEMS,
    EMPTY_BAGGAGE_MESSAGE: EMPTY_BAGGAGE_MESSAGE,
    NO_MATCH_MESSAGE: NO_MATCH_MESSAGE,
    getItems: getItems,
    searchItems: searchItems,
    normalizeBaggageItems: normalizeBaggageItems,
    mount: mount,
  });

  if (global) {
    global.IDGAFLostFound = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
