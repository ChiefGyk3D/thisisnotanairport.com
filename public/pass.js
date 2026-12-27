/*
 * Apache-2.0 License
 * Standalone personalized boarding pass module (issue #16).
 * Privacy invariant: QR code and share URL encode ONLY the canonical flight link,
 * never passenger nickname, reason, baggage weight, or any personal answers.
 */
(function (root) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var CANONICAL_ORIGIN = 'https://thisisnotanairport.com';
  var DEFAULT_FLIGHT_ID = 'stfu-69-fuck-off';
  var DEFAULT_TUX_SRC = 'tux.png';
  var DEFAULT_ALLOWANCE_KG = 23;
  var MAX_PASSENGER_LEN = 64;
  var MAX_REASON_LEN = 140;
  var MAX_FIELD_LEN = 48;
  var MAX_FLIGHT_ID_LEN = 64;

  var DEFAULT_PASS = Object.freeze({
    flightId: DEFAULT_FLIGHT_ID,
    airline: 'IDGAF AIRLINES',
    flight: 'STFU 69',
    destination: 'FUCK OFF',
    gate: 'F69',
    time: 'NOW',
    status: 'FINAL CALL',
    cabinClass: 'ECONOMY MINUS',
    tripType: 'ONE WAY',
    passengerName: 'ANONYMOUS PASSENGER',
    reason: 'Unsolicited departure announcement',
    seatCode: '69B',
    seatNote: 'Middle (Aft Lavatory)',
    baggageText: 'EXCEEDS 23 KG ALLOWANCE',
    boardingGroup: 'GROUP 99',
    notice:
      'Emotional baggage exceeds the carry-on limit. Please check your ego at the gate.',
    tuxSrc: DEFAULT_TUX_SRC,
  });

  var instanceCounter = 0;

  // Strip ASCII controls and Unicode bidi override chars, collapse whitespace, bound by code points.
  function cleanText(value, maxLen, fallback) {
    if (typeof value === 'number' && Number.isFinite(value)) {
      value = String(value);
    }
    if (typeof value !== 'string') {
      return fallback;
    }
    var cleaned = value
      .replace(/[\u0000-\u001f\u007f-\u009f\u202a-\u202e\u2066-\u2069]/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    if (!cleaned) {
      return fallback;
    }
    var chars = Array.from(cleaned);
    if (chars.length > maxLen) {
      return chars.slice(0, maxLen).join('').trim() || fallback;
    }
    return cleaned;
  }

  function sanitizeFlightId(flightId, fallbackFlight, fallbackDest) {
    var raw = typeof flightId === 'string' ? flightId : '';
    if (!raw && (fallbackFlight || fallbackDest)) {
      raw = String(fallbackFlight || '') + '-' + String(fallbackDest || '');
    }
    var slug = raw
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, MAX_FLIGHT_ID_LEN)
      .replace(/-+$/g, '');
    return slug || DEFAULT_FLIGHT_ID;
  }

  function sanitizeBaseOrigin(baseUrl) {
    if (typeof baseUrl !== 'string' || !baseUrl.trim()) {
      return CANONICAL_ORIGIN;
    }
    try {
      var parsed = new URL(baseUrl.trim());
      if (
        (parsed.protocol === 'https:' || parsed.protocol === 'http:') &&
        parsed.origin &&
        parsed.origin !== 'null'
      ) {
        return parsed.origin;
      }
    } catch (_err) {
      return CANONICAL_ORIGIN;
    }
    return CANONICAL_ORIGIN;
  }

  function buildShareUrl(baseUrl, flightId) {
    var origin = sanitizeBaseOrigin(baseUrl);
    var cleanId = sanitizeFlightId(flightId);
    return origin + '/#' + cleanId;
  }

  function sanitizeLocalAssetPath(value) {
    if (typeof value !== 'string' || !value.trim()) {
      return DEFAULT_TUX_SRC;
    }
    var candidate = value.trim();
    if (
      /^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(candidate) ||
      candidate.indexOf('//') === 0 ||
      candidate.indexOf('..') !== -1 ||
      candidate.indexOf('\\') !== -1
    ) {
      return DEFAULT_TUX_SRC;
    }
    if (!/^\.?\/?[a-zA-Z0-9/_-]+\.(png|svg|webp|jpg|jpeg)$/i.test(candidate)) {
      return DEFAULT_TUX_SRC;
    }
    return candidate;
  }

  function formatDisplayUrl(shareUrl) {
    return shareUrl.replace(/^https?:\/\//i, '');
  }

  function parseSeatInput(input) {
    var seatObj =
      input && typeof input.seat === 'object' && input.seat !== null
        ? input.seat
        : null;
    var rawCode = seatObj
      ? seatObj.seat
      : typeof input.seat === 'string'
        ? input.seat
        : input.seatCode;
    var seatCode = cleanText(rawCode, 12, DEFAULT_PASS.seatCode).toUpperCase();
    var hasCustomSeat = Boolean(
      (seatObj && seatObj.assigned && seatObj.seat) ||
        (typeof input.seat === 'string' && input.seat.trim()) ||
        (typeof input.seatCode === 'string' && input.seatCode.trim())
    );

    var seatNote = DEFAULT_PASS.seatNote;
    if (typeof input.seatNote === 'string' && input.seatNote.trim()) {
      seatNote = cleanText(input.seatNote, MAX_FIELD_LEN, DEFAULT_PASS.seatNote);
    } else if (seatObj) {
      var pos = cleanText(seatObj.position, 24, '');
      var lbl = cleanText(seatObj.label, 32, '');
      if (pos && lbl) {
        seatNote = pos.charAt(0).toUpperCase() + pos.slice(1) + ' (' + lbl + ')';
      } else if (lbl) {
        seatNote = lbl;
      } else if (pos) {
        seatNote = pos.charAt(0).toUpperCase() + pos.slice(1);
      }
    }

    var seatCabin =
      seatObj && typeof seatObj.cabin === 'string' ? seatObj.cabin : null;

    return {
      seatCode: seatCode,
      seatNote: seatNote,
      seatCabin: seatCabin,
      hasCustomSeat: hasCustomSeat,
    };
  }

  function formatKgNumber(num) {
    var rounded = Math.round(num * 10) / 10;
    return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1);
  }

  function parseBaggageInput(input) {
    var bagObj =
      input && typeof input.baggage === 'object' && input.baggage !== null
        ? input.baggage
        : null;
    var allowance = DEFAULT_ALLOWANCE_KG;
    if (
      bagObj &&
      typeof bagObj.allowanceKg === 'number' &&
      Number.isFinite(bagObj.allowanceKg) &&
      bagObj.allowanceKg > 0
    ) {
      allowance = Math.min(bagObj.allowanceKg, 999);
    } else if (
      typeof input.baggageAllowanceKg === 'number' &&
      Number.isFinite(input.baggageAllowanceKg) &&
      input.baggageAllowanceKg > 0
    ) {
      allowance = Math.min(input.baggageAllowanceKg, 999);
    }

    var rawKg = null;
    if (
      bagObj &&
      typeof bagObj.totalKg === 'number' &&
      Number.isFinite(bagObj.totalKg) &&
      bagObj.totalKg >= 0
    ) {
      rawKg = Math.min(bagObj.totalKg, 99999);
    } else if (
      typeof input.baggageKg === 'number' &&
      Number.isFinite(input.baggageKg) &&
      input.baggageKg >= 0
    ) {
      rawKg = Math.min(input.baggageKg, 99999);
    }

    if (rawKg !== null) {
      var overKg = Math.max(0, Math.round((rawKg - allowance) * 10) / 10);
      var isOver = rawKg > allowance;
      var text = isOver
        ? formatKgNumber(rawKg) +
          ' KG (+' +
          formatKgNumber(overKg) +
          ' KG OVER ' +
          formatKgNumber(allowance) +
          ' KG LIMIT)'
        : formatKgNumber(rawKg) +
          ' KG / ' +
          formatKgNumber(allowance) +
          ' KG ALLOWANCE';
      return {
        baggageKg: rawKg,
        baggageAllowanceKg: allowance,
        baggageOverweight: isOver,
        baggageText: text,
        hasCustomBaggage: true,
      };
    }

    if (typeof input.baggage === 'string' && input.baggage.trim()) {
      return {
        baggageKg: null,
        baggageAllowanceKg: allowance,
        baggageOverweight: true,
        baggageText: cleanText(input.baggage, MAX_FIELD_LEN, DEFAULT_PASS.baggageText),
        hasCustomBaggage: true,
      };
    }

    return {
      baggageKg: null,
      baggageAllowanceKg: allowance,
      baggageOverweight: true,
      baggageText: DEFAULT_PASS.baggageText,
      hasCustomBaggage: false,
    };
  }

  function sanitizePassData(input) {
    var src = input && typeof input === 'object' ? input : {};
    var flight = cleanText(src.flight, 16, DEFAULT_PASS.flight).toUpperCase();
    var destination = cleanText(
      src.destination || src.fullDest || src.dest,
      36,
      DEFAULT_PASS.destination
    ).toUpperCase();
    var flightId = sanitizeFlightId(
      src.flightId || src.id,
      src.flight ? flight : '',
      src.destination || src.fullDest || src.dest ? destination : ''
    );
    var airline = cleanText(src.airline, 32, DEFAULT_PASS.airline).toUpperCase();
    var gate = cleanText(src.gate, 10, DEFAULT_PASS.gate).toUpperCase();
    var time = cleanText(
      src.time || src.departureTime,
      16,
      DEFAULT_PASS.time
    ).toUpperCase();
    var status = cleanText(
      src.status || src.fullStatus,
      24,
      DEFAULT_PASS.status
    ).toUpperCase();

    var seatInfo = parseSeatInput(src);
    var baggageInfo = parseBaggageInput(src);

    var cabinClass = cleanText(
      src.cabinClass || src.cabin || src.class || seatInfo.seatCabin,
      24,
      DEFAULT_PASS.cabinClass
    ).toUpperCase();
    var boardingGroup = cleanText(
      src.boardingGroup || src.group,
      20,
      DEFAULT_PASS.boardingGroup
    ).toUpperCase();

    var rawPassenger = src.passengerName || src.nickname || src.passenger;
    var cleanedPassenger = cleanText(rawPassenger, MAX_PASSENGER_LEN, '');
    var isAnonymous = !cleanedPassenger;
    var passengerName = isAnonymous
      ? DEFAULT_PASS.passengerName
      : cleanedPassenger;

    var rawReason = src.reason || src.departureReason;
    var cleanedReason = cleanText(rawReason, MAX_REASON_LEN, '');
    var hasCustomReason = Boolean(cleanedReason);
    var reason = hasCustomReason ? cleanedReason : DEFAULT_PASS.reason;

    var notice = cleanText(src.note || src.notice, MAX_REASON_LEN, DEFAULT_PASS.notice);
    var tuxSrc = sanitizeLocalAssetPath(src.tuxSrc);
    var shareUrl = buildShareUrl(src.baseUrl, flightId);
    var mode =
      !isAnonymous ||
      hasCustomReason ||
      baggageInfo.hasCustomBaggage ||
      seatInfo.hasCustomSeat
        ? 'full'
        : 'quick';

    return Object.freeze({
      flightId: flightId,
      airline: airline,
      flight: flight,
      destination: destination,
      gate: gate,
      time: time,
      status: status,
      cabinClass: cabinClass,
      tripType: DEFAULT_PASS.tripType,
      passengerName: passengerName,
      isAnonymous: isAnonymous,
      reason: reason,
      hasCustomReason: hasCustomReason,
      seatCode: seatInfo.seatCode,
      seatNote: seatInfo.seatNote,
      baggageKg: baggageInfo.baggageKg,
      baggageAllowanceKg: baggageInfo.baggageAllowanceKg,
      baggageOverweight: baggageInfo.baggageOverweight,
      baggageText: baggageInfo.baggageText,
      boardingGroup: boardingGroup,
      notice: notice,
      tuxSrc: tuxSrc,
      shareUrl: shareUrl,
      displayUrl: formatDisplayUrl(shareUrl),
      mode: mode,
    });
  }

  function getQrApi() {
    if (root && root.IDGAFQR) {
      return root.IDGAFQR;
    }
    if (typeof require === 'function') {
      try {
        return require('./qr.js');
      } catch (_err) {
        return null;
      }
    }
    return null;
  }

  function el(doc, tag, className, text) {
    var node = doc.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (typeof text === 'string') {
      node.textContent = text;
    }
    return node;
  }

  function buildPlaneIcon(doc) {
    var svg = doc.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 36 36');
    svg.setAttribute('class', 'pass-plane-icon');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');

    var path = doc.createElementNS(SVG_NS, 'path');
    path.setAttribute(
      'd',
      'M4 27H32V30H4ZM4 15L7 14L12 17L17 15L10 7L14 6L24 12L30 10Q35 10 31 14L10 23Z'
    );
    path.setAttribute('fill', 'currentColor');
    svg.appendChild(path);
    return svg;
  }

  function appendMetaItem(doc, dl, label, value, extraClass, subValue) {
    var item = el(doc, 'div', 'pass-field' + (extraClass ? ' ' + extraClass : ''));
    var dt = el(doc, 'dt', 'pass-label', label);
    var dd = el(doc, 'dd', 'pass-value', value);
    item.appendChild(dt);
    item.appendChild(dd);
    if (subValue) {
      var sub = el(doc, 'dd', 'pass-subvalue', subValue);
      item.appendChild(sub);
    }
    dl.appendChild(item);
    return item;
  }

  function buildPassDom(doc, data, qrApi) {
    instanceCounter += 1;
    var titleId = 'pass-heading-' + instanceCounter;

    var article = el(doc, 'article', 'pass-card');
    article.setAttribute('aria-labelledby', titleId);
    article.setAttribute('data-pass-mode', data.mode);
    article.setAttribute('data-flight-id', data.flightId);

    // Main boarding pass body
    var main = el(doc, 'div', 'pass-main');

    // Top amber banner
    var banner = el(doc, 'div', 'pass-banner');
    var brandWrap = el(doc, 'div', 'pass-brand');
    var eyebrow = el(doc, 'div', 'pass-eyebrow');
    var slash = el(doc, 'span', 'pass-slashes', '///');
    slash.setAttribute('aria-hidden', 'true');
    eyebrow.appendChild(slash);
    eyebrow.appendChild(doc.createTextNode(' CHIEFGYK3D INTERNATIONAL'));
    var heading = el(doc, 'h2', 'pass-title', 'BOARDING PASS');
    heading.id = titleId;
    brandWrap.appendChild(eyebrow);
    brandWrap.appendChild(heading);

    var bannerRight = el(doc, 'div', 'pass-banner-right');
    var carrierMeta = el(doc, 'div', 'pass-carrier-meta');
    carrierMeta.appendChild(el(doc, 'span', 'pass-airline', data.airline));
    carrierMeta.appendChild(
      el(doc, 'span', 'pass-trip', data.tripType + ' / ' + data.cabinClass)
    );
    var emblemWrap = el(doc, 'div', 'pass-emblem');
    var emblemImg = doc.createElement('img');
    emblemImg.className = 'pass-tux';
    emblemImg.src = data.tuxSrc;
    emblemImg.alt = 'Renegade Tux giving you the finger';
    emblemImg.decoding = 'async';
    emblemWrap.appendChild(emblemImg);

    bannerRight.appendChild(carrierMeta);
    bannerRight.appendChild(emblemWrap);
    banner.appendChild(brandWrap);
    banner.appendChild(bannerRight);
    main.appendChild(banner);

    // Route strip
    var route = el(doc, 'div', 'pass-route');
    var originBlock = el(doc, 'div', 'pass-endpoint pass-origin');
    originBlock.appendChild(el(doc, 'span', 'pass-endpoint-kicker', 'FROM'));
    originBlock.appendChild(el(doc, 'span', 'pass-origin-code', 'HERE'));
    originBlock.appendChild(el(doc, 'span', 'pass-endpoint-sub', 'COMMENTS SECTION'));

    var arrowBlock = el(doc, 'div', 'pass-route-arrow');
    arrowBlock.setAttribute('aria-hidden', 'true');
    arrowBlock.appendChild(buildPlaneIcon(doc));

    var destBlock = el(doc, 'div', 'pass-endpoint pass-dest-block');
    destBlock.appendChild(el(doc, 'span', 'pass-endpoint-kicker', 'DESTINATION'));
    destBlock.appendChild(el(doc, 'span', 'pass-dest', data.destination));
    var statusPill = el(doc, 'span', 'pass-status', data.status);
    destBlock.appendChild(statusPill);

    route.appendChild(originBlock);
    route.appendChild(arrowBlock);
    route.appendChild(destBlock);
    main.appendChild(route);

    // Primary flight details grid
    var flightGrid = el(doc, 'dl', 'pass-grid');
    appendMetaItem(doc, flightGrid, 'FLIGHT', data.flight, 'pass-field-flight');
    appendMetaItem(doc, flightGrid, 'GATE', data.gate, 'pass-field-gate');
    appendMetaItem(doc, flightGrid, 'DEPARTS', data.time, 'pass-field-time');
    appendMetaItem(
      doc,
      flightGrid,
      'SEAT',
      data.seatCode,
      'pass-field-seat',
      data.seatNote
    );
    appendMetaItem(doc, flightGrid, 'BOARDING', data.boardingGroup, 'pass-field-group');
    appendMetaItem(doc, flightGrid, 'CLASS', data.cabinClass, 'pass-field-class');
    main.appendChild(flightGrid);

    // Passenger local-only details
    var passengerGrid = el(doc, 'dl', 'pass-passenger-grid');
    appendMetaItem(
      doc,
      passengerGrid,
      'PASSENGER',
      data.passengerName,
      'pass-field-passenger'
    );
    appendMetaItem(
      doc,
      passengerGrid,
      'EMOTIONAL BAGGAGE',
      data.baggageText,
      data.baggageOverweight
        ? 'pass-field-baggage pass-baggage-overweight'
        : 'pass-field-baggage'
    );
    appendMetaItem(
      doc,
      passengerGrid,
      'DEPARTURE REASON',
      data.reason,
      'pass-field-reason'
    );
    main.appendChild(passengerGrid);

    // Footer notice and privacy statement
    var footer = el(doc, 'div', 'pass-footer');
    footer.appendChild(el(doc, 'p', 'pass-notice', data.notice));
    footer.appendChild(
      el(
        doc,
        'p',
        'pass-privacy',
        'LOCAL ONLY: Personal details stay on your device. QR encodes only this flight link.'
      )
    );
    main.appendChild(footer);

    // Tear-off stub with canonical-only QR code
    var stub = el(doc, 'aside', 'pass-stub');
    stub.setAttribute('aria-label', 'Gate tear-off stub and flight QR code');

    var stubHead = el(doc, 'div', 'pass-stub-head');
    stubHead.appendChild(el(doc, 'span', 'pass-stub-title', 'GATE STUB'));
    stubHead.appendChild(el(doc, 'span', 'pass-stub-badge', data.tripType));
    stub.appendChild(stubHead);

    var stubMeta = el(doc, 'dl', 'pass-stub-grid');
    appendMetaItem(doc, stubMeta, 'FLIGHT', data.flight, 'pass-stub-item');
    appendMetaItem(doc, stubMeta, 'GATE', data.gate, 'pass-stub-item');
    appendMetaItem(doc, stubMeta, 'SEAT', data.seatCode, 'pass-stub-item');
    appendMetaItem(doc, stubMeta, 'GROUP', data.boardingGroup, 'pass-stub-item');
    stub.appendChild(stubMeta);

    var qrWrap = el(doc, 'div', 'pass-qr-wrap');
    qrWrap.setAttribute('data-qr-url', data.shareUrl);
    if (!qrApi || typeof qrApi.renderSvg !== 'function') {
      throw new Error('IDGAFQR encoder (public/qr.js) must be loaded before pass.js');
    }
    var qrSvg = qrApi.renderSvg(data.shareUrl, {
      document: doc,
      quietZone: 4,
      className: 'pass-qr-svg',
      label: 'Scannable QR code for flight ' + data.flight + ' at ' + data.shareUrl,
    });
    qrWrap.appendChild(qrSvg);
    stub.appendChild(qrWrap);

    stub.appendChild(el(doc, 'div', 'pass-qr-caption', 'SCAN FOR THIS FLIGHT'));
    stub.appendChild(el(doc, 'div', 'pass-qr-url', data.displayUrl));
    stub.appendChild(el(doc, 'div', 'pass-stub-foot', 'NO REFUNDS / NO APPLAUSE'));

    article.appendChild(main);
    article.appendChild(stub);
    return article;
  }

  function render(containerEl, passData) {
    if (!containerEl || typeof containerEl.replaceChildren !== 'function') {
      throw new TypeError('IDGAFPass.render requires a valid DOM container element');
    }
    var doc = containerEl.ownerDocument || (typeof document !== 'undefined' ? document : null);
    if (!doc) {
      throw new Error('IDGAFPass.render requires a DOM document');
    }
    var qrApi = getQrApi();
    var currentData = sanitizePassData(passData);
    var card = buildPassDom(doc, currentData, qrApi);
    containerEl.replaceChildren(card);

    return Object.freeze({
      getPassData: function () {
        return currentData;
      },
      getShareUrl: function () {
        return currentData.shareUrl;
      },
      update: function (nextData) {
        currentData = sanitizePassData(nextData);
        card = buildPassDom(doc, currentData, qrApi);
        containerEl.replaceChildren(card);
        return currentData;
      },
      reset: function (baseFlight) {
        var base = baseFlight && typeof baseFlight === 'object' ? baseFlight : {};
        currentData = sanitizePassData({
          flightId: base.flightId || base.id || currentData.flightId,
          airline: base.airline || currentData.airline,
          flight: base.flight || currentData.flight,
          destination:
            base.destination || base.fullDest || base.dest || currentData.destination,
          gate: base.gate || currentData.gate,
          time: base.time || base.departureTime || currentData.time,
          status: base.status || base.fullStatus || currentData.status,
          baseUrl: base.baseUrl,
          tuxSrc: base.tuxSrc || currentData.tuxSrc,
        });
        card = buildPassDom(doc, currentData, qrApi);
        containerEl.replaceChildren(card);
        return currentData;
      },
      destroy: function () {
        containerEl.replaceChildren();
      },
    });
  }

  var api = Object.freeze({
    CANONICAL_ORIGIN: CANONICAL_ORIGIN,
    DEFAULT_FLIGHT_ID: DEFAULT_FLIGHT_ID,
    DEFAULT_PASS: DEFAULT_PASS,
    buildShareUrl: buildShareUrl,
    sanitizePassData: sanitizePassData,
    render: render,
  });

  if (root) {
    root.IDGAFPass = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
