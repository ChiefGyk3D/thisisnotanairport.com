(function (root) {
  'use strict';

  var ALLOWANCE_KG = 23;
  var OVERLOAD_QUOTE =
    'Unfortunately, your emotional baggage exceeds the structural limitations of the aircraft.';

  var RAW_ITEMS = [
    {
      id: 'fragile-ego',
      label: 'Fragile ego',
      weightKg: 45,
      tsaFlag: 'HANDLE WITH CARE',
      category: 'personal',
    },
    {
      id: 'unsolicited-opinions',
      label: 'Unsolicited opinions',
      weightKg: 28,
      tsaFlag: 'UNREQUESTED CARRY-ON',
      category: 'commentary',
    },
    {
      id: 'main-character-syndrome',
      label: 'Main character syndrome',
      weightKg: 72,
      tsaFlag: 'OVERSIZED PROTAGONIST',
      category: 'identity',
    },
    {
      id: 'unresolved-childhood-issues',
      label: 'Unresolved childhood issues',
      weightKg: 36,
      tsaFlag: 'LONG-TERM STORAGE',
      category: 'personal',
    },
    {
      id: 'distro-superiority',
      label: 'Distro superiority',
      weightKg: 64,
      tsaFlag: 'UNSOLICITED KERNEL LECTURE',
      category: 'tech',
    },
    {
      id: 'linkedin-thought-leadership',
      label: 'LinkedIn thought leadership',
      weightKg: 120,
      tsaFlag: 'HAZARDOUS SYNERGY',
      category: 'corporate',
    },
    {
      id: 'podcast-mic',
      label: 'Podcast mic',
      weightKg: 2,
      tsaFlag: 'AUDIO CONTRABAND',
      category: 'equipment',
    },
    {
      id: 'political-identity',
      label: 'Political identity',
      weightKg: 180,
      tsaFlag: 'HIGH-VOLATILITY CARGO',
      category: 'identity',
    },
  ];

  var ITEMS = Object.freeze(
    RAW_ITEMS.map(function (item) {
      return Object.freeze({
        id: item.id,
        label: item.label,
        weightKg: item.weightKg,
        tsaFlag: item.tsaFlag,
        category: item.category,
      });
    })
  );

  var instanceCounter = 0;

  function normalizeWeight(value) {
    var num = Number(value);
    if (!Number.isFinite(num) || num < 0) {
      return 0;
    }
    return Math.round(num * 100) / 100;
  }

  function normalizeAllowance(value) {
    var num = Number(value);
    if (!Number.isFinite(num) || num <= 0) {
      return ALLOWANCE_KG;
    }
    return Math.round(num * 100) / 100;
  }

  function formatKg(value) {
    var num = normalizeWeight(value);
    return String(num) + ' kg';
  }

  function getItems(customItems) {
    var source = Array.isArray(customItems) ? customItems : ITEMS;
    var seen = new Set();
    var normalized = [];

    for (var i = 0; i < source.length; i += 1) {
      var raw = source[i];
      if (!raw || typeof raw !== 'object') {
        continue;
      }
      var id = typeof raw.id === 'string' ? raw.id.trim() : '';
      var label = typeof raw.label === 'string' ? raw.label.trim() : '';
      if (!id || !label || seen.has(id)) {
        continue;
      }
      seen.add(id);
      normalized.push({
        id: id,
        label: label,
        weightKg: normalizeWeight(raw.weightKg),
        tsaFlag:
          typeof raw.tsaFlag === 'string' && raw.tsaFlag.trim()
            ? raw.tsaFlag.trim()
            : 'DECLARED EMOTIONAL CARGO',
        category:
          typeof raw.category === 'string' && raw.category.trim()
            ? raw.category.trim()
            : 'general',
      });
    }

    return normalized;
  }

  function assessWeight(rawTotalKg, rawAllowanceKg) {
    var totalKg = normalizeWeight(rawTotalKg);
    var allowanceKg = normalizeAllowance(rawAllowanceKg);
    var remainingKg = Math.max(0, Math.round((allowanceKg - totalKg) * 100) / 100);
    var overweightKg = Math.max(0, Math.round((totalKg - allowanceKg) * 100) / 100);
    var percentOfAllowance = Math.round((totalKg / allowanceKg) * 100);
    var meterPercent = Math.min(100, percentOfAllowance);
    var isOverweight = totalKg > allowanceKg;
    var isExactAllowance = totalKg === allowanceKg;
    var isAbsurdOverweight = totalKg > 500;

    var tier;
    var statusLabel;
    var badgeText;
    var message;
    var feeText;

    if (totalKg === 0) {
      tier = 'empty';
      statusLabel = 'CARRY-ON CLEAR';
      badgeText = 'WITHIN ALLOWANCE';
      message =
        '0 kg declared. Traveling light, or deeply in denial. Proceed to check-in.';
      feeText = 'Overweight fee: $0.00 (Suspiciously well-adjusted).';
    } else if (!isOverweight) {
      tier = 'within';
      statusLabel = isExactAllowance ? 'LIMIT REACHED' : 'WITHIN ALLOWANCE';
      badgeText = isExactAllowance ? 'EXACT ALLOWANCE' : 'WITHIN ALLOWANCE';
      message = isExactAllowance
        ? formatKg(allowanceKg) +
          ' on the dot. Fits in the overhead bin with zero emotional margin. Proceed to check-in.'
        : formatKg(totalKg) +
          ' declared. Within the ' +
          formatKg(allowanceKg) +
          ' allowance. Fits neatly under the seat in front of you.';
      feeText = 'Overweight fee: $0.00 (Included with Economy Minus).';
    } else if (isAbsurdOverweight) {
      tier = 'absurd';
      statusLabel = 'STRUCTURAL HAZARD';
      badgeText = 'CRITICAL OVERLOAD';
      message =
        OVERLOAD_QUOTE +
        ' Weight and balance has given up, but you are still cleared for check-in.';
      feeText =
        'Overweight fee: $0.00 (No payment collected; requires two cargo holds and a licensed therapist).';
    } else if (totalKg > 100) {
      tier = 'heavy';
      statusLabel = 'HEAVY LOAD';
      badgeText = 'CARGO HOLD REQUIRED';
      message =
        OVERLOAD_QUOTE +
        ' Ground crew has requested a forklift, and check-in remains open.';
      feeText =
        'Overweight fee: $0.00 (No payment collected; heavy tag applied automatically).';
    } else {
      tier = 'overweight';
      statusLabel = 'OVERWEIGHT';
      badgeText = 'OVER LIMIT';
      message = OVERLOAD_QUOTE;
      feeText =
        'Overweight fee: $0.00 (No payment collected; we only invoice your dignity).';
    }

    return {
      totalKg: totalKg,
      allowanceKg: allowanceKg,
      remainingKg: remainingKg,
      overweightKg: overweightKg,
      percentOfAllowance: percentOfAllowance,
      meterPercent: meterPercent,
      isOverweight: isOverweight,
      isExactAllowance: isExactAllowance,
      isAbsurdOverweight: isAbsurdOverweight,
      canCheckIn: true,
      blocksCheckIn: false,
      tier: tier,
      statusLabel: statusLabel,
      badgeText: badgeText,
      message: message,
      feeText: feeText,
    };
  }

  function formatPassSummary(snapshot) {
    var totalKg = normalizeWeight(snapshot.totalKg);
    var allowanceKg = normalizeAllowance(snapshot.allowanceKg);
    var overweightKg = Math.max(0, Math.round((totalKg - allowanceKg) * 100) / 100);
    var isOverweight = totalKg > allowanceKg;
    var selectedItems = Array.isArray(snapshot.selectedItems)
      ? snapshot.selectedItems
      : [];

    return {
      totalKg: totalKg,
      allowanceKg: allowanceKg,
      overweightKg: overweightKg,
      isOverweight: isOverweight,
      canCheckIn: true,
      itemCount: selectedItems.length,
      weightText: formatKg(totalKg) + ' / ' + formatKg(allowanceKg),
      statusText: isOverweight
        ? 'OVERWEIGHT (+' + formatKg(overweightKg) + ')'
        : totalKg === 0
          ? '0 kg DECLARED'
          : 'WITHIN ALLOWANCE',
      line: isOverweight
        ? 'BAGGAGE: ' +
          totalKg +
          ' KG (+' +
          overweightKg +
          ' KG OVER ' +
          allowanceKg +
          ' KG LIMIT)'
        : 'BAGGAGE: ' + totalKg + ' KG / ' + allowanceKg + ' KG ALLOWANCE',
      note: snapshot.message || '',
      labels: selectedItems.map(function (item) {
        return item.label;
      }),
    };
  }

  function formatTsaSummary(snapshot) {
    var totalKg = normalizeWeight(snapshot.totalKg);
    var selectedItems = Array.isArray(snapshot.selectedItems)
      ? snapshot.selectedItems
      : [];
    var count = selectedItems.length;

    return {
      totalKg: totalKg,
      itemCount: count,
      isOverweight: Boolean(snapshot.isOverweight),
      flaggedItems: selectedItems.map(function (item) {
        return {
          id: item.id,
          label: item.label,
          weightKg: item.weightKg,
          tsaFlag: item.tsaFlag,
        };
      }),
      inspectionRequired: count > 0,
      screeningNote:
        count === 0
          ? 'Nothing declared. TSA remains mildly suspicious.'
          : count +
            ' emotional item' +
            (count === 1 ? '' : 's') +
            ' (' +
            formatKg(totalKg) +
            ') flagged for secondary eye-rolling.',
    };
  }

  function calculate(selectedIds, options) {
    var opts = options && typeof options === 'object' ? options : {};
    var catalog = getItems(opts.items);
    var allowanceKg = normalizeAllowance(opts.allowanceKg);

    var idSet = new Set();
    if (selectedIds && typeof selectedIds[Symbol.iterator] === 'function') {
      var iterator = selectedIds[Symbol.iterator]();
      var step = iterator.next();
      while (!step.done) {
        if (typeof step.value === 'string') {
          idSet.add(step.value);
        }
        step = iterator.next();
      }
    }

    var selectedItems = [];
    var totalKg = 0;

    for (var i = 0; i < catalog.length; i += 1) {
      var item = catalog[i];
      if (idSet.has(item.id)) {
        selectedItems.push({
          id: item.id,
          label: item.label,
          weightKg: item.weightKg,
          tsaFlag: item.tsaFlag,
          category: item.category,
        });
        totalKg += item.weightKg;
      }
    }

    totalKg = normalizeWeight(totalKg);
    var assessment = assessWeight(totalKg, allowanceKg);

    var snapshot = {
      selectedIds: selectedItems.map(function (item) {
        return item.id;
      }),
      selectedItems: selectedItems,
      itemCount: selectedItems.length,
      totalKg: assessment.totalKg,
      allowanceKg: assessment.allowanceKg,
      remainingKg: assessment.remainingKg,
      overweightKg: assessment.overweightKg,
      percentOfAllowance: assessment.percentOfAllowance,
      meterPercent: assessment.meterPercent,
      isOverweight: assessment.isOverweight,
      isExactAllowance: assessment.isExactAllowance,
      isAbsurdOverweight: assessment.isAbsurdOverweight,
      canCheckIn: true,
      blocksCheckIn: false,
      tier: assessment.tier,
      statusLabel: assessment.statusLabel,
      badgeText: assessment.badgeText,
      message: assessment.message,
      feeText: assessment.feeText,
    };

    snapshot.passSummary = formatPassSummary(snapshot);
    snapshot.tsaSummary = formatTsaSummary(snapshot);
    return snapshot;
  }

  function createState(options) {
    var opts = options && typeof options === 'object' ? options : {};
    var catalog = getItems(opts.items);
    var allowanceKg = normalizeAllowance(opts.allowanceKg);
    var validIds = new Set(
      catalog.map(function (item) {
        return item.id;
      })
    );
    var selected = new Set();

    function applyInitial(ids) {
      selected.clear();
      if (ids && typeof ids[Symbol.iterator] === 'function') {
        var iter = ids[Symbol.iterator]();
        var next = iter.next();
        while (!next.done) {
          if (typeof next.value === 'string' && validIds.has(next.value)) {
            selected.add(next.value);
          }
          next = iter.next();
        }
      }
    }

    applyInitial(opts.initialSelected);

    function getSnapshot() {
      return calculate(selected, { items: catalog, allowanceKg: allowanceKg });
    }

    return {
      getItems: function () {
        return getItems(catalog);
      },
      getSnapshot: getSnapshot,
      toggle: function (id) {
        if (validIds.has(id)) {
          if (selected.has(id)) {
            selected.delete(id);
          } else {
            selected.add(id);
          }
        }
        return getSnapshot();
      },
      select: function (id) {
        if (validIds.has(id)) {
          selected.add(id);
        }
        return getSnapshot();
      },
      deselect: function (id) {
        selected.delete(id);
        return getSnapshot();
      },
      setSelected: function (ids) {
        applyInitial(ids);
        return getSnapshot();
      },
      reset: function () {
        selected.clear();
        return getSnapshot();
      },
    };
  }

  function clearElement(el) {
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function mount(containerEl, options) {
    if (!containerEl || containerEl.nodeType !== 1) {
      throw new TypeError('IDGAFBaggage.mount requires a valid DOM Element.');
    }

    var opts = options && typeof options === 'object' ? options : {};
    var onChange = typeof opts.onChange === 'function' ? opts.onChange : null;
    var onReset = typeof opts.onReset === 'function' ? opts.onReset : null;
    var headingText =
      typeof opts.heading === 'string' && opts.heading.trim()
        ? opts.heading.trim()
        : 'EMOTIONAL BAGGAGE SCALE';

    var state = createState({
      items: opts.items,
      allowanceKg: opts.allowanceKg,
      initialSelected: opts.initialSelected,
    });
    var catalog = state.getItems();
    var allowanceKg = normalizeAllowance(opts.allowanceKg);

    instanceCounter += 1;
    var uid = 'baggage-' + instanceCounter;
    var headingId = uid + '-heading';
    var meterLabelId = uid + '-meter-label';
    var doc = containerEl.ownerDocument || document;

    clearElement(containerEl);

    var widget = doc.createElement('section');
    widget.className = 'baggage-widget';
    widget.setAttribute('data-baggage-widget', '');
    widget.setAttribute('aria-labelledby', headingId);

    // Header
    var header = doc.createElement('div');
    header.className = 'baggage-header';

    var titleGroup = doc.createElement('div');
    titleGroup.className = 'baggage-title-group';

    var kicker = doc.createElement('div');
    kicker.className = 'baggage-kicker';
    kicker.textContent = 'CHECK-IN SCALE / ' + allowanceKg + ' KG ALLOWANCE';

    var heading = doc.createElement('h2');
    heading.className = 'baggage-heading';
    heading.id = headingId;
    heading.textContent = headingText;

    titleGroup.appendChild(kicker);
    titleGroup.appendChild(heading);

    var statusBadge = doc.createElement('span');
    statusBadge.className = 'baggage-status-badge';
    statusBadge.setAttribute('data-baggage-status', '');

    header.appendChild(titleGroup);
    header.appendChild(statusBadge);
    widget.appendChild(header);

    // Readout panel
    var scalePanel = doc.createElement('div');
    scalePanel.className = 'baggage-scale-panel';

    var readoutRow = doc.createElement('div');
    readoutRow.className = 'baggage-readout-row';

    var weightGroup = doc.createElement('div');
    weightGroup.className = 'baggage-weight-group';

    var totalValue = doc.createElement('span');
    totalValue.className = 'baggage-total-value';
    totalValue.setAttribute('data-baggage-total', '');

    var allowanceLabel = doc.createElement('span');
    allowanceLabel.className = 'baggage-allowance-label';
    allowanceLabel.textContent = '/ ' + formatKg(allowanceKg) + ' allowance';

    weightGroup.appendChild(totalValue);
    weightGroup.appendChild(allowanceLabel);

    var deltaText = doc.createElement('span');
    deltaText.className = 'baggage-delta';
    deltaText.setAttribute('data-baggage-delta', '');

    readoutRow.appendChild(weightGroup);
    readoutRow.appendChild(deltaText);

    var meterLabel = doc.createElement('div');
    meterLabel.className = 'baggage-meter-label';
    meterLabel.id = meterLabelId;
    meterLabel.textContent = 'Scale load against ' + formatKg(allowanceKg) + ' carry-on limit';

    var meterTrack = doc.createElement('div');
    meterTrack.className = 'baggage-meter-track';
    meterTrack.setAttribute('role', 'meter');
    meterTrack.setAttribute('aria-labelledby', meterLabelId);
    meterTrack.setAttribute('aria-valuemin', '0');
    meterTrack.setAttribute('aria-valuemax', String(allowanceKg));
    meterTrack.setAttribute('data-baggage-meter', '');

    var meterFill = doc.createElement('div');
    meterFill.className = 'baggage-meter-fill';
    meterTrack.appendChild(meterFill);

    var feedbackBox = doc.createElement('div');
    feedbackBox.className = 'baggage-feedback';
    feedbackBox.setAttribute('role', 'status');
    feedbackBox.setAttribute('aria-live', 'polite');
    feedbackBox.setAttribute('aria-atomic', 'true');

    var messageEl = doc.createElement('p');
    messageEl.className = 'baggage-message';
    messageEl.setAttribute('data-baggage-message', '');

    var feeEl = doc.createElement('p');
    feeEl.className = 'baggage-fee';
    feeEl.setAttribute('data-baggage-fee', '');

    var clearanceEl = doc.createElement('p');
    clearanceEl.className = 'baggage-clearance';
    clearanceEl.setAttribute('data-baggage-clearance', '');
    clearanceEl.textContent =
      'Check-in clearance: Approved (overweight baggage never blocks check-in).';

    feedbackBox.appendChild(messageEl);
    feedbackBox.appendChild(feeEl);
    feedbackBox.appendChild(clearanceEl);

    scalePanel.appendChild(readoutRow);
    scalePanel.appendChild(meterLabel);
    scalePanel.appendChild(meterTrack);
    scalePanel.appendChild(feedbackBox);
    widget.appendChild(scalePanel);

    // Item checklist
    var fieldset = doc.createElement('fieldset');
    fieldset.className = 'baggage-fieldset';

    var legend = doc.createElement('legend');
    legend.className = 'baggage-legend';
    legend.textContent = 'Select emotional baggage to declare';
    fieldset.appendChild(legend);

    var grid = doc.createElement('div');
    grid.className = 'baggage-grid';

    var checkboxesById = new Map();
    var labelsById = new Map();
    var listeners = [];

    for (var i = 0; i < catalog.length; i += 1) {
      var item = catalog[i];
      var inputId = uid + '-item-' + i;

      var card = doc.createElement('label');
      card.className = 'baggage-item';
      card.setAttribute('for', inputId);
      card.setAttribute('data-baggage-card', item.id);

      var checkbox = doc.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.className = 'baggage-checkbox';
      checkbox.id = inputId;
      checkbox.value = item.id;
      checkbox.setAttribute('data-baggage-item', item.id);

      var itemBody = doc.createElement('span');
      itemBody.className = 'baggage-item-label';
      itemBody.textContent = item.label;

      var itemWeight = doc.createElement('span');
      itemWeight.className = 'baggage-item-weight';
      itemWeight.textContent = formatKg(item.weightKg);

      card.appendChild(checkbox);
      card.appendChild(itemBody);
      card.appendChild(itemWeight);
      grid.appendChild(card);

      checkboxesById.set(item.id, checkbox);
      labelsById.set(item.id, card);

      (function (itemId, inputEl) {
        var handler = function () {
          var snapshot = inputEl.checked
            ? state.select(itemId)
            : state.deselect(itemId);
          render(snapshot, false);
          if (onChange) {
            onChange(snapshot);
          }
        };
        inputEl.addEventListener('change', handler);
        listeners.push({ target: inputEl, type: 'change', handler: handler });
      })(item.id, checkbox);
    }

    fieldset.appendChild(grid);
    widget.appendChild(fieldset);

    // Footer with pass preview + reset button
    var footer = doc.createElement('div');
    footer.className = 'baggage-footer';

    var summaryWrap = doc.createElement('div');
    summaryWrap.className = 'baggage-summary';

    var countEl = doc.createElement('div');
    countEl.className = 'baggage-count';
    countEl.setAttribute('data-baggage-count', '');

    var passLineEl = doc.createElement('div');
    passLineEl.className = 'baggage-pass-line';
    passLineEl.setAttribute('data-baggage-pass-line', '');

    summaryWrap.appendChild(countEl);
    summaryWrap.appendChild(passLineEl);

    var resetBtn = doc.createElement('button');
    resetBtn.type = 'button';
    resetBtn.className = 'baggage-reset';
    resetBtn.setAttribute('data-baggage-reset', '');
    resetBtn.textContent = 'Reset scale';

    var resetHandler = function () {
      var snapshot = state.reset();
      render(snapshot, true);
      if (onReset) {
        onReset(snapshot);
      }
      if (onChange) {
        onChange(snapshot);
      }
    };
    resetBtn.addEventListener('click', resetHandler);
    listeners.push({ target: resetBtn, type: 'click', handler: resetHandler });

    footer.appendChild(summaryWrap);
    footer.appendChild(resetBtn);
    widget.appendChild(footer);

    containerEl.appendChild(widget);

    function render(snapshot, wasReset) {
      var selectedLookup = new Set(snapshot.selectedIds);

      widget.setAttribute('data-tier', snapshot.tier);
      widget.setAttribute('data-overweight', snapshot.isOverweight ? 'true' : 'false');
      widget.setAttribute('data-can-check-in', 'true');

      statusBadge.textContent = snapshot.statusLabel;
      totalValue.textContent = formatKg(snapshot.totalKg);

      if (snapshot.isOverweight) {
        deltaText.textContent = '+' + formatKg(snapshot.overweightKg) + ' over limit';
      } else if (snapshot.isExactAllowance) {
        deltaText.textContent = '0 kg remaining (exact limit)';
      } else {
        deltaText.textContent = formatKg(snapshot.remainingKg) + ' remaining';
      }

      var clampedNow = Math.min(snapshot.totalKg, snapshot.allowanceKg);
      meterTrack.setAttribute('aria-valuenow', String(clampedNow));
      meterTrack.setAttribute(
        'aria-valuetext',
        formatKg(snapshot.totalKg) +
          ' of ' +
          formatKg(snapshot.allowanceKg) +
          ' allowance, ' +
          snapshot.statusLabel
      );
      meterFill.style.width = snapshot.meterPercent + '%';

      messageEl.textContent = wasReset
        ? 'Scale reset. ' + snapshot.message
        : snapshot.message;
      feeEl.textContent = snapshot.feeText;

      countEl.textContent =
        snapshot.itemCount === 0
          ? 'No baggage selected'
          : snapshot.itemCount +
            ' item' +
            (snapshot.itemCount === 1 ? '' : 's') +
            ' selected (' +
            formatKg(snapshot.totalKg) +
            ')';
      passLineEl.textContent = snapshot.passSummary.line;

      checkboxesById.forEach(function (inputEl, id) {
        var checked = selectedLookup.has(id);
        inputEl.checked = checked;
        var cardEl = labelsById.get(id);
        if (cardEl) {
          cardEl.setAttribute('data-selected', checked ? 'true' : 'false');
        }
      });
    }

    var initialSnapshot = state.getSnapshot();
    render(initialSnapshot, false);
    if (opts.emitInitial && onChange) {
      onChange(initialSnapshot);
    }

    return {
      getState: function () {
        return state.getSnapshot();
      },
      toggle: function (id) {
        var snapshot = state.toggle(id);
        render(snapshot, false);
        if (onChange) {
          onChange(snapshot);
        }
        return snapshot;
      },
      select: function (id) {
        var snapshot = state.select(id);
        render(snapshot, false);
        if (onChange) {
          onChange(snapshot);
        }
        return snapshot;
      },
      deselect: function (id) {
        var snapshot = state.deselect(id);
        render(snapshot, false);
        if (onChange) {
          onChange(snapshot);
        }
        return snapshot;
      },
      setSelected: function (ids) {
        var snapshot = state.setSelected(ids);
        render(snapshot, false);
        if (onChange) {
          onChange(snapshot);
        }
        return snapshot;
      },
      reset: function () {
        var snapshot = state.reset();
        render(snapshot, true);
        if (onReset) {
          onReset(snapshot);
        }
        if (onChange) {
          onChange(snapshot);
        }
        return snapshot;
      },
      destroy: function () {
        for (var j = 0; j < listeners.length; j += 1) {
          var entry = listeners[j];
          entry.target.removeEventListener(entry.type, entry.handler);
        }
        listeners.length = 0;
        checkboxesById.clear();
        labelsById.clear();
        state.reset();
        clearElement(containerEl);
      },
    };
  }

  var api = Object.freeze({
    ALLOWANCE_KG: ALLOWANCE_KG,
    OVERLOAD_QUOTE: OVERLOAD_QUOTE,
    ITEMS: ITEMS,
    getItems: getItems,
    assessWeight: assessWeight,
    calculate: calculate,
    formatPassSummary: formatPassSummary,
    formatTsaSummary: formatTsaSummary,
    createState: createState,
    mount: mount,
  });

  if (root) {
    root.IDGAFBaggage = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== 'undefined' ? globalThis : window);
