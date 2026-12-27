/*
 * Apache-2.0 License
 * Standalone boarding pass export module (issue #17).
 * Renders 1080x1920 Story, 1080x1350 Feed, and 1600x900 Landscape PNGs locally
 * via Canvas2D, plus native share (when supported), local download, copy-link,
 * and one-page print/PDF trigger.
 *
 * Privacy and security invariants:
 * - Zero auto-uploads, zero external requests, zero third-party share SDKs.
 * - QR code and copied link encode ONLY the clean canonical flight URL,
 *   never passenger name, baggage, departure reason, or other personal data.
 * - Safe DOM APIs only (no HTML string injection, zero inline CSS, strict CSP ready).
 */
(function (root) {
  'use strict';

  var CANONICAL_ORIGIN = 'https://thisisnotanairport.com';
  var DEFAULT_FLIGHT_ID = 'stfu-69-fuck-off';
  var DEFAULT_TUX_SRC = 'tux.png';
  var DEFAULT_FORMAT = 'feed';
  var FONT_FAMILY_DISPLAY = 'Barlow, "Arial Narrow", Arial, sans-serif';
  var FONT_FAMILY_MONO = '"Courier New", Courier, monospace';
  var FONT_FAMILY_BODY = 'Arial, Helvetica, sans-serif';

  var COLORS = Object.freeze({
    outerBgTop: '#1c1712',
    outerBgBottom: '#0f0f0f',
    cardBg: '#181818',
    routeBgTop: '#212121',
    routeBgBottom: '#181818',
    passengerBg: '#141414',
    stubBg: '#121212',
    badgeBg: '#141414',
    gold: '#fbb03b',
    goldDark: '#2b2214',
    ink: '#101010',
    text: '#f8f6f1',
    muted: '#c8c4bc',
    warn: '#ffd166',
    border: '#4a4a4a',
    white: '#ffffff',
    black: '#000000',
  });

  var FORMATS = Object.freeze({
    story: Object.freeze({
      id: 'story',
      label: 'Story (1080x1920)',
      shortLabel: 'Story',
      dimensionsLabel: '1080x1920',
      aspect: '9:16',
      width: 1080,
      height: 1920,
      kind: 'png',
      filenameSuffix: 'story',
    }),
    feed: Object.freeze({
      id: 'feed',
      label: 'Feed (1080x1350)',
      shortLabel: 'Feed',
      dimensionsLabel: '1080x1350',
      aspect: '4:5',
      width: 1080,
      height: 1350,
      kind: 'png',
      filenameSuffix: 'feed',
    }),
    landscape: Object.freeze({
      id: 'landscape',
      label: 'Landscape (1600x900)',
      shortLabel: 'Landscape',
      dimensionsLabel: '1600x900',
      aspect: '16:9',
      width: 1600,
      height: 900,
      kind: 'png',
      filenameSuffix: 'landscape',
    }),
    print: Object.freeze({
      id: 'print',
      label: 'Print / Save PDF',
      shortLabel: 'Print / PDF',
      dimensionsLabel: '1-page PDF',
      aspect: 'print',
      width: 0,
      height: 0,
      kind: 'print',
      filenameSuffix: 'print',
    }),
  });

  var PNG_FORMAT_IDS = Object.freeze(['story', 'feed', 'landscape']);

  var DEFAULT_PASS_FALLBACK = Object.freeze({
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
    isAnonymous: true,
    reason: 'Unsolicited departure announcement',
    hasCustomReason: false,
    seatCode: '69B',
    seatNote: 'Middle (Aft Lavatory)',
    baggageKg: null,
    baggageAllowanceKg: 23,
    baggageOverweight: true,
    baggageText: 'EXCEEDS 23 KG ALLOWANCE',
    boardingGroup: 'GROUP 99',
    notice:
      'Emotional baggage exceeds the carry-on limit. Please check your ego at the gate.',
    tuxSrc: DEFAULT_TUX_SRC,
  });

  var instanceCounter = 0;

  function getWindow(options) {
    if (options && options.window) {
      return options.window;
    }
    return typeof window !== 'undefined' ? window : null;
  }

  function getDocument(options) {
    if (options && options.document) {
      return options.document;
    }
    var win = getWindow(options);
    if (win && win.document) {
      return win.document;
    }
    return typeof document !== 'undefined' ? document : null;
  }

  function getPassApi() {
    if (root && root.IDGAFPass) {
      return root.IDGAFPass;
    }
    if (typeof require === 'function') {
      try {
        return require('./pass.js');
      } catch (_err) {
        return null;
      }
    }
    return null;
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
      .slice(0, 64)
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

  function buildCanonicalShareUrl(baseUrl, flightId) {
    var passApi = getPassApi();
    if (passApi && typeof passApi.buildShareUrl === 'function') {
      return passApi.buildShareUrl(baseUrl, flightId);
    }
    return sanitizeBaseOrigin(baseUrl) + '/#' + sanitizeFlightId(flightId);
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

  function normalizePassData(passData, options) {
    var src = passData && typeof passData === 'object' ? passData : {};
    var opts = options && typeof options === 'object' ? options : {};
    var passApi = getPassApi();
    var normalized;

    if (passApi && typeof passApi.sanitizePassData === 'function') {
      var passInput = src;
      if (
        !src.baggage &&
        typeof src.baggageKg !== 'number' &&
        typeof src.baggageText === 'string' &&
        src.baggageText.trim()
      ) {
        passInput = Object.assign({}, src, { baggage: src.baggageText });
      }
      normalized = passApi.sanitizePassData(passInput);
    } else {
      var flight = cleanText(src.flight, 16, DEFAULT_PASS_FALLBACK.flight).toUpperCase();
      var destination = cleanText(
        src.destination || src.fullDest || src.dest,
        36,
        DEFAULT_PASS_FALLBACK.destination
      ).toUpperCase();
      var flightId = sanitizeFlightId(
        src.flightId || src.id,
        src.flight ? flight : '',
        src.destination || src.fullDest || src.dest ? destination : ''
      );
      var rawPassenger = src.passengerName || src.nickname || src.passenger;
      var cleanedPassenger = cleanText(rawPassenger, 64, '');
      var isAnonymous = !cleanedPassenger;
      var rawReason = src.reason || src.departureReason;
      var cleanedReason = cleanText(rawReason, 140, '');
      var shareUrlFallback = buildCanonicalShareUrl(src.baseUrl, flightId);

      normalized = {
        flightId: flightId,
        airline: cleanText(src.airline, 32, DEFAULT_PASS_FALLBACK.airline).toUpperCase(),
        flight: flight,
        destination: destination,
        gate: cleanText(src.gate, 10, DEFAULT_PASS_FALLBACK.gate).toUpperCase(),
        time: cleanText(
          src.time || src.departureTime,
          16,
          DEFAULT_PASS_FALLBACK.time
        ).toUpperCase(),
        status: cleanText(
          src.status || src.fullStatus,
          24,
          DEFAULT_PASS_FALLBACK.status
        ).toUpperCase(),
        cabinClass: cleanText(
          src.cabinClass || src.cabin || src.class,
          24,
          DEFAULT_PASS_FALLBACK.cabinClass
        ).toUpperCase(),
        tripType: DEFAULT_PASS_FALLBACK.tripType,
        passengerName: isAnonymous
          ? DEFAULT_PASS_FALLBACK.passengerName
          : cleanedPassenger,
        isAnonymous: isAnonymous,
        reason: cleanedReason || DEFAULT_PASS_FALLBACK.reason,
        hasCustomReason: Boolean(cleanedReason),
        seatCode: cleanText(
          typeof src.seat === 'object' && src.seat !== null
            ? src.seat.seat
            : src.seat || src.seatCode,
          12,
          DEFAULT_PASS_FALLBACK.seatCode
        ).toUpperCase(),
        seatNote: cleanText(src.seatNote, 48, DEFAULT_PASS_FALLBACK.seatNote),
        baggageKg:
          typeof src.baggageKg === 'number' && Number.isFinite(src.baggageKg)
            ? src.baggageKg
            : null,
        baggageAllowanceKg:
          typeof src.baggageAllowanceKg === 'number' &&
          Number.isFinite(src.baggageAllowanceKg)
            ? src.baggageAllowanceKg
            : DEFAULT_PASS_FALLBACK.baggageAllowanceKg,
        baggageOverweight:
          typeof src.baggageOverweight === 'boolean' ? src.baggageOverweight : true,
        baggageText: cleanText(
          src.baggageText || (typeof src.baggage === 'string' ? src.baggage : ''),
          48,
          DEFAULT_PASS_FALLBACK.baggageText
        ),
        boardingGroup: cleanText(
          src.boardingGroup || src.group,
          20,
          DEFAULT_PASS_FALLBACK.boardingGroup
        ).toUpperCase(),
        notice: cleanText(
          src.note || src.notice,
          140,
          DEFAULT_PASS_FALLBACK.notice
        ),
        tuxSrc: sanitizeLocalAssetPath(src.tuxSrc),
        shareUrl: shareUrlFallback,
        displayUrl: shareUrlFallback.replace(/^https?:\/\//i, ''),
      };
    }

    // Re-enforce canonical-only URL invariant (zero PII, zero query params).
    var baseUrl =
      typeof opts.baseUrl === 'string' && opts.baseUrl.trim()
        ? opts.baseUrl
        : src.baseUrl;
    var cleanShareUrl = buildCanonicalShareUrl(baseUrl, normalized.flightId);
    var cleanTuxSrc = sanitizeLocalAssetPath(
      typeof opts.tuxSrc === 'string' && opts.tuxSrc.trim()
        ? opts.tuxSrc
        : normalized.tuxSrc
    );

    return Object.freeze({
      flightId: normalized.flightId,
      airline: normalized.airline,
      flight: normalized.flight,
      destination: normalized.destination,
      gate: normalized.gate,
      time: normalized.time,
      status: normalized.status,
      cabinClass: normalized.cabinClass,
      tripType: normalized.tripType,
      passengerName: normalized.passengerName,
      isAnonymous: Boolean(normalized.isAnonymous),
      reason: normalized.reason,
      hasCustomReason: Boolean(normalized.hasCustomReason),
      seatCode: normalized.seatCode,
      seatNote: normalized.seatNote,
      baggageKg:
        typeof normalized.baggageKg === 'number' ? normalized.baggageKg : null,
      baggageAllowanceKg:
        typeof normalized.baggageAllowanceKg === 'number'
          ? normalized.baggageAllowanceKg
          : DEFAULT_PASS_FALLBACK.baggageAllowanceKg,
      baggageOverweight: Boolean(normalized.baggageOverweight),
      baggageText: normalized.baggageText,
      boardingGroup: normalized.boardingGroup,
      notice: normalized.notice,
      tuxSrc: cleanTuxSrc,
      shareUrl: cleanShareUrl,
      displayUrl: cleanShareUrl.replace(/^https?:\/\//i, ''),
    });
  }

  function getPngFormat(formatId) {
    if (
      typeof formatId !== 'string' ||
      !Object.prototype.hasOwnProperty.call(FORMATS, formatId) ||
      FORMATS[formatId].kind !== 'png'
    ) {
      throw new RangeError(
        'Unknown PNG export format "' +
          String(formatId) +
          '". Expected one of: ' +
          PNG_FORMAT_IDS.join(', ')
      );
    }
    return FORMATS[formatId];
  }

  function buildFilename(formatId, passData) {
    var fmt = getPngFormat(formatId);
    var data = normalizePassData(passData);
    return 'idgaf-pass-' + data.flightId + '-' + fmt.filenameSuffix + '.png';
  }

  function ensureLocalFonts(doc, timeoutMs) {
    if (!doc || !doc.fonts || typeof doc.fonts.load !== 'function') {
      return Promise.resolve(false);
    }
    var ms = typeof timeoutMs === 'number' && timeoutMs > 0 ? timeoutMs : 1500;
    var loadPromise = Promise.all([
      doc.fonts.load('700 48px Barlow').catch(function () {
        return [];
      }),
      doc.fonts.ready.catch(function () {
        return null;
      }),
    ]).then(function () {
      return true;
    });

    var timerPromise = new Promise(function (resolve) {
      setTimeout(function () {
        resolve(false);
      }, ms);
    });

    return Promise.race([loadPromise, timerPromise]);
  }

  function loadLocalImage(src, options) {
    var opts = options || {};
    if (opts.skipArtwork) {
      return Promise.resolve(null);
    }
    var win = getWindow(opts);
    var doc = getDocument(opts);
    if (!doc) {
      return Promise.resolve(null);
    }
    var safeSrc = sanitizeLocalAssetPath(src);
    var timeoutMs =
      typeof opts.imageTimeoutMs === 'number' && opts.imageTimeoutMs > 0
        ? opts.imageTimeoutMs
        : 2000;

    return new Promise(function (resolve) {
      var settled = false;
      var img =
        win && typeof win.Image === 'function'
          ? new win.Image()
          : doc.createElement('img');
      var timer = setTimeout(function () {
        if (!settled) {
          settled = true;
          resolve(null);
        }
      }, timeoutMs);

      function finish(result) {
        if (settled) {
          return;
        }
        settled = true;
        clearTimeout(timer);
        resolve(result);
      }

      img.onload = function () {
        if (img.naturalWidth > 0 && img.naturalHeight > 0) {
          finish(img);
        } else {
          finish(null);
        }
      };
      img.onerror = function () {
        finish(null);
      };
      img.decoding = 'async';
      img.src = safeSrc;
      if (img.complete && img.naturalWidth > 0) {
        finish(img);
      }
    });
  }

  function drawRoundedRectPath(ctx, x, y, w, h, r) {
    var radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.lineTo(x + w - radius, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + radius);
    ctx.lineTo(x + w, y + h - radius);
    ctx.quadraticCurveTo(x + w, y + h, x + w - radius, y + h);
    ctx.lineTo(x + radius, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - radius);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.closePath();
  }

  function fillRoundedRect(ctx, x, y, w, h, r, fillStyle) {
    drawRoundedRectPath(ctx, x, y, w, h, r);
    ctx.fillStyle = fillStyle;
    ctx.fill();
  }

  function strokeRoundedRect(ctx, x, y, w, h, r, strokeStyle, lineWidth) {
    drawRoundedRectPath(ctx, x, y, w, h, r);
    ctx.strokeStyle = strokeStyle;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }

  function drawPlaneIcon(ctx, x, y, size, color) {
    var s = size / 36;
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    ctx.fillStyle = color;
    // Runway bar
    ctx.fillRect(4, 27, 28, 3);
    // Takeoff aircraft silhouette matching public/index.html and public/pass.js
    ctx.beginPath();
    ctx.moveTo(4, 15);
    ctx.lineTo(7, 14);
    ctx.lineTo(12, 17);
    ctx.lineTo(17, 15);
    ctx.lineTo(10, 7);
    ctx.lineTo(14, 6);
    ctx.lineTo(24, 12);
    ctx.lineTo(30, 10);
    ctx.quadraticCurveTo(35, 10, 31, 14);
    ctx.lineTo(10, 23);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function drawTuxEmblem(ctx, img, x, y, boxSize) {
    fillRoundedRect(ctx, x, y, boxSize, boxSize, 14, COLORS.badgeBg);
    strokeRoundedRect(ctx, x, y, boxSize, boxSize, 14, COLORS.ink, 3);

    if (img && img.naturalWidth > 0 && img.naturalHeight > 0) {
      var pad = Math.round(boxSize * 0.08);
      var maxW = boxSize - pad * 2;
      var maxH = boxSize - pad * 2;
      var ratio = Math.min(maxW / img.naturalWidth, maxH / img.naturalHeight);
      var dw = Math.round(img.naturalWidth * ratio);
      var dh = Math.round(img.naturalHeight * ratio);
      var dx = x + Math.round((boxSize - dw) / 2);
      var dy = y + Math.round((boxSize - dh) / 2);
      ctx.save();
      drawRoundedRectPath(ctx, x + 2, y + 2, boxSize - 4, boxSize - 4, 12);
      ctx.clip();
      ctx.imageSmoothingEnabled = true;
      ctx.drawImage(img, dx, dy, dw, dh);
      ctx.restore();
      return true;
    }

    // Vector fallback emblem if artwork is unavailable or skipped on file:// taint
    var iconSize = Math.round(boxSize * 0.56);
    drawPlaneIcon(
      ctx,
      x + Math.round((boxSize - iconSize) / 2),
      y + Math.round(boxSize * 0.14),
      iconSize,
      COLORS.gold
    );
    ctx.save();
    ctx.fillStyle = COLORS.text;
    ctx.font = '700 ' + Math.round(boxSize * 0.16) + 'px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'bottom';
    ctx.fillText('IDGAF', x + boxSize / 2, y + boxSize - Math.round(boxSize * 0.1));
    ctx.restore();
    return false;
  }

  function fitFontSize(ctx, text, fontFamily, weight, maxSize, minSize, maxWidth) {
    var size = maxSize;
    while (size > minSize) {
      ctx.font = weight + ' ' + size + 'px ' + fontFamily;
      if (ctx.measureText(text).width <= maxWidth) {
        return size;
      }
      size -= 2;
    }
    return minSize;
  }

  function truncateLineToWidth(ctx, line, maxWidth) {
    if (ctx.measureText(line).width <= maxWidth) {
      return line;
    }
    var ellipsis = '...';
    var chars = Array.from(line);
    while (chars.length > 0) {
      chars.pop();
      var candidate = chars.join('').trim() + ellipsis;
      if (ctx.measureText(candidate).width <= maxWidth) {
        return candidate;
      }
    }
    return ellipsis;
  }

  function splitLongWord(ctx, word, maxWidth) {
    var chunks = [];
    var current = '';
    var chars = Array.from(word);
    for (var i = 0; i < chars.length; i += 1) {
      var next = current + chars[i];
      if (current && ctx.measureText(next).width > maxWidth) {
        chunks.push(current);
        current = chars[i];
      } else {
        current = next;
      }
    }
    if (current) {
      chunks.push(current);
    }
    return chunks;
  }

  function wrapLines(ctx, text, maxWidth, maxLines) {
    var words = String(text || '').split(/\s+/).filter(Boolean);
    if (words.length === 0) {
      return [''];
    }
    var tokens = [];
    for (var i = 0; i < words.length; i += 1) {
      if (ctx.measureText(words[i]).width > maxWidth) {
        var pieces = splitLongWord(ctx, words[i], maxWidth);
        for (var p = 0; p < pieces.length; p += 1) {
          tokens.push(pieces[p]);
        }
      } else {
        tokens.push(words[i]);
      }
    }

    var lines = [];
    var current = tokens[0];
    for (var t = 1; t < tokens.length; t += 1) {
      var test = current + ' ' + tokens[t];
      if (ctx.measureText(test).width <= maxWidth) {
        current = test;
      } else {
        lines.push(current);
        current = tokens[t];
      }
    }
    lines.push(current);

    if (maxLines && lines.length > maxLines) {
      var clipped = lines.slice(0, maxLines);
      clipped[maxLines - 1] = truncateLineToWidth(
        ctx,
        clipped[maxLines - 1] + ' ' + lines.slice(maxLines).join(' '),
        maxWidth
      );
      return clipped;
    }
    return lines;
  }

  function drawWrappedText(ctx, text, x, y, maxWidth, lineHeight, maxLines, color, font) {
    ctx.save();
    ctx.fillStyle = color;
    ctx.font = font;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    var lines = wrapLines(ctx, text, maxWidth, maxLines);
    for (var i = 0; i < lines.length; i += 1) {
      ctx.fillText(lines[i], x, y + i * lineHeight);
    }
    ctx.restore();
    return lines.length * lineHeight;
  }

  function drawLabelValue(ctx, opts) {
    ctx.save();
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 ' + opts.labelSize + 'px ' + FONT_FAMILY_MONO;
    ctx.fillText(opts.label, opts.x, opts.y);

    var valY = opts.y + opts.labelSize + 6;
    var valFontFamily = opts.valueFont || FONT_FAMILY_DISPLAY;
    var valWeight = opts.valueWeight || '700';
    var valSize = opts.valueSize;
    if (opts.autoFitMinSize) {
      valSize = fitFontSize(
        ctx,
        opts.value,
        valFontFamily,
        valWeight,
        opts.valueSize,
        opts.autoFitMinSize,
        opts.maxWidth
      );
    }
    ctx.fillStyle = opts.valueColor || COLORS.text;
    ctx.font = valWeight + ' ' + valSize + 'px ' + valFontFamily;

    var lines = wrapLines(ctx, opts.value, opts.maxWidth, opts.maxLines || 1);
    var lineStep = Math.round(valSize * (opts.lineHeightFactor || 1.12));
    for (var i = 0; i < lines.length; i += 1) {
      ctx.fillText(lines[i], opts.x, valY + i * lineStep);
    }

    if (opts.subValue) {
      var subY = valY + lines.length * lineStep + 4;
      ctx.fillStyle = COLORS.muted;
      ctx.font = '600 ' + (opts.subSize || 18) + 'px ' + FONT_FAMILY_BODY;
      var subLine = truncateLineToWidth(ctx, opts.subValue, opts.maxWidth);
      ctx.fillText(subLine, opts.x, subY);
    }
    ctx.restore();
  }

  function drawStatusPill(ctx, text, x, y, fontSize, alignRight) {
    ctx.save();
    ctx.font = '700 ' + fontSize + 'px ' + FONT_FAMILY_MONO;
    var padX = Math.round(fontSize * 0.7);
    var padY = Math.round(fontSize * 0.35);
    var textW = Math.ceil(ctx.measureText(text).width);
    var boxW = textW + padX * 2;
    var boxH = fontSize + padY * 2;
    var left = alignRight ? x - boxW : x;

    fillRoundedRect(ctx, left, y, boxW, boxH, 8, COLORS.goldDark);
    strokeRoundedRect(ctx, left, y, boxW, boxH, 8, COLORS.gold, 2);
    ctx.fillStyle = COLORS.gold;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, left + padX, y + boxH / 2 + 1);
    ctx.restore();
    return { x: left, y: y, width: boxW, height: boxH };
  }

  function drawQrBox(ctx, doc, shareUrl, boxX, boxY, boxSize) {
    var qrApi = getQrApi();
    if (
      !qrApi ||
      (typeof qrApi.renderCanvas !== 'function' &&
        typeof qrApi.renderToCanvas !== 'function' &&
        typeof qrApi.encode !== 'function')
    ) {
      throw new Error('IDGAFQR encoder (public/qr.js) must be loaded before export.js');
    }

    // Crisp pure-white QR container box
    fillRoundedRect(ctx, boxX, boxY, boxSize, boxSize, 14, COLORS.white);

    var qr = qrApi.encode(shareUrl);
    var quietZone = 4;
    var totalModules = qr.size + quietZone * 2;
    var outerPad = 12;
    var innerMax = boxSize - outerPad * 2;
    var scale = Math.max(1, Math.floor(innerMax / totalModules));
    var qrPixelSize = totalModules * scale;

    var offscreen = doc.createElement('canvas');
    if (typeof qrApi.renderCanvas === 'function') {
      qrApi.renderCanvas(offscreen, shareUrl, {
        quietZone: quietZone,
        scale: scale,
      });
    } else if (typeof qrApi.renderToCanvas === 'function') {
      qrApi.renderToCanvas(offscreen, shareUrl, {
        quietZone: quietZone,
        scale: scale,
      });
    } else {
      offscreen.width = qrPixelSize;
      offscreen.height = qrPixelSize;
      var octx = offscreen.getContext('2d');
      octx.fillStyle = COLORS.white;
      octx.fillRect(0, 0, qrPixelSize, qrPixelSize);
      octx.fillStyle = COLORS.black;
      for (var r = 0; r < qr.size; r += 1) {
        for (var c = 0; c < qr.size; c += 1) {
          if (qr.modules[r][c]) {
            octx.fillRect((c + quietZone) * scale, (r + quietZone) * scale, scale, scale);
          }
        }
      }
    }

    var drawX = Math.round(boxX + (boxSize - offscreen.width) / 2);
    var drawY = Math.round(boxY + (boxSize - offscreen.height) / 2);

    ctx.save();
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(offscreen, drawX, drawY);
    ctx.restore();

    return {
      boxX: boxX,
      boxY: boxY,
      boxSize: boxSize,
      qrX: drawX,
      qrY: drawY,
      qrSize: offscreen.width,
      scale: scale,
      modules: qr.size,
      quietZone: quietZone,
    };
  }

  function drawCanvasBackdrop(ctx, width, height) {
    var grad = ctx.createLinearGradient(0, 0, 0, height);
    grad.addColorStop(0, COLORS.outerBgTop);
    grad.addColorStop(0.45, COLORS.outerBgBottom);
    grad.addColorStop(1, COLORS.outerBgBottom);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, width, height);

    // Subtle diagonal aviation hangar sheen
    ctx.save();
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.025)';
    ctx.lineWidth = 2;
    for (var offset = -height; offset < width + height; offset += 48) {
      ctx.beginPath();
      ctx.moveTo(offset, 0);
      ctx.lineTo(offset + height * 0.5, height);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawPerforationHorizontal(ctx, cardX, y, cardW, notchRadius) {
    ctx.save();
    ctx.strokeStyle = COLORS.gold;
    ctx.lineWidth = 3;
    ctx.setLineDash([12, 10]);
    ctx.beginPath();
    ctx.moveTo(cardX + notchRadius + 10, y);
    ctx.lineTo(cardX + cardW - notchRadius - 10, y);
    ctx.stroke();
    ctx.setLineDash([]);

    // Ticket tear-off circular cutouts
    ctx.fillStyle = COLORS.outerBgBottom;
    ctx.beginPath();
    ctx.arc(cardX, y, notchRadius, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.arc(cardX + cardW, y, notchRadius, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = COLORS.gold;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(cardX, y, notchRadius, -Math.PI / 2, Math.PI / 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cardX + cardW, y, notchRadius, Math.PI / 2, (Math.PI * 3) / 2);
    ctx.stroke();
    ctx.restore();
  }

  function drawPerforationVertical(ctx, x, cardY, cardH, notchRadius) {
    ctx.save();
    ctx.strokeStyle = COLORS.gold;
    ctx.lineWidth = 3;
    ctx.setLineDash([12, 10]);
    ctx.beginPath();
    ctx.moveTo(x, cardY + notchRadius + 10);
    ctx.lineTo(x, cardY + cardH - notchRadius - 10);
    ctx.stroke();
    ctx.setLineDash([]);

    // Top and bottom tear-off circular notches
    ctx.fillStyle = COLORS.outerBgTop;
    ctx.beginPath();
    ctx.arc(x, cardY, notchRadius, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = COLORS.outerBgBottom;
    ctx.beginPath();
    ctx.arc(x, cardY + cardH, notchRadius, 0, Math.PI * 2);
    ctx.fill();

    ctx.strokeStyle = COLORS.gold;
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.arc(x, cardY, notchRadius, 0, Math.PI);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(x, cardY + cardH, notchRadius, Math.PI, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  function drawStoryLayout(ctx, doc, data, tuxImg) {
    var W = FORMATS.story.width;
    var H = FORMATS.story.height;
    drawCanvasBackdrop(ctx, W, H);

    var cardX = 64;
    var cardY = 110;
    var cardW = W - 128; // 952
    var cardH = H - 220; // 1700
    var padX = 44;

    // Outer card shell
    ctx.save();
    drawRoundedRectPath(ctx, cardX, cardY, cardW, cardH, 24);
    ctx.fillStyle = COLORS.cardBg;
    ctx.fill();
    ctx.clip();

    // 1. Top amber banner
    var bannerH = 216;
    ctx.fillStyle = COLORS.gold;
    ctx.fillRect(cardX, cardY, cardW, bannerH);

    var emblemSize = 148;
    var emblemX = cardX + cardW - padX - emblemSize;
    var emblemY = cardY + Math.round((bannerH - emblemSize) / 2);
    var artworkDrawn = drawTuxEmblem(ctx, tuxImg, emblemX, emblemY, emblemSize);

    ctx.fillStyle = COLORS.ink;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.font = '700 22px ' + FONT_FAMILY_MONO;
    ctx.fillText('/// CHIEFGYK3D INTERNATIONAL', cardX + padX, cardY + 26);

    ctx.font = '700 84px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('BOARDING PASS', cardX + padX, cardY + 56);

    ctx.font = '700 21px ' + FONT_FAMILY_MONO;
    var subBanner = data.airline + '  /  ' + data.tripType + '  /  ' + data.cabinClass;
    var subBannerFit = truncateLineToWidth(ctx, subBanner, emblemX - (cardX + padX) - 20);
    ctx.fillText(subBannerFit, cardX + padX, cardY + 158);

    ctx.fillStyle = COLORS.ink;
    ctx.fillRect(cardX, cardY + bannerH - 3, cardW, 3);

    // 2. Route section
    var routeY = cardY + bannerH;
    var routeH = 294;
    var routeGrad = ctx.createLinearGradient(0, routeY, 0, routeY + routeH);
    routeGrad.addColorStop(0, COLORS.routeBgTop);
    routeGrad.addColorStop(1, COLORS.routeBgBottom);
    ctx.fillStyle = routeGrad;
    ctx.fillRect(cardX, routeY, cardW, routeH);

    // Origin row + status pill
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 18px ' + FONT_FAMILY_MONO;
    ctx.fillText('FROM', cardX + padX, routeY + 26);

    ctx.fillStyle = COLORS.text;
    ctx.font = '700 44px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('HERE', cardX + padX, routeY + 50);

    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 16px ' + FONT_FAMILY_MONO;
    ctx.fillText('COMMENTS SECTION', cardX + padX + 104, routeY + 66);

    // Gold plane badge
    fillRoundedRect(ctx, cardX + padX + 340, routeY + 48, 52, 52, 10, COLORS.gold);
    drawPlaneIcon(ctx, cardX + padX + 348, routeY + 56, 36, COLORS.ink);

    // Status pill aligned right
    drawStatusPill(ctx, data.status, cardX + cardW - padX, routeY + 50, 20, true);

    // Destination hero
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 18px ' + FONT_FAMILY_MONO;
    ctx.fillText('DESTINATION', cardX + padX, routeY + 124);

    var destMaxW = cardW - padX * 2;
    var destSize = fitFontSize(
      ctx,
      data.destination,
      FONT_FAMILY_DISPLAY,
      '700',
      98,
      54,
      destMaxW
    );
    drawWrappedText(
      ctx,
      data.destination,
      cardX + padX,
      routeY + 150,
      destMaxW,
      Math.round(destSize * 0.96),
      2,
      COLORS.gold,
      '700 ' + destSize + 'px ' + FONT_FAMILY_DISPLAY
    );

    ctx.fillStyle = COLORS.border;
    ctx.fillRect(cardX, routeY + routeH - 2, cardW, 2);

    // 3. Flight metadata grid (3 columns x 2 rows)
    var gridY = routeY + routeH;
    var gridH = 266;
    var colW = Math.floor((cardW - padX * 2 - 48) / 3);
    var row1Y = gridY + 28;
    var row2Y = gridY + 138;

    drawLabelValue(ctx, {
      label: 'FLIGHT',
      value: data.flight,
      x: cardX + padX,
      y: row1Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 44,
      autoFitMinSize: 28,
    });
    drawLabelValue(ctx, {
      label: 'GATE',
      value: data.gate,
      x: cardX + padX + colW + 24,
      y: row1Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 44,
      autoFitMinSize: 28,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTS',
      value: data.time,
      x: cardX + padX + (colW + 24) * 2,
      y: row1Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 44,
      autoFitMinSize: 28,
    });

    drawLabelValue(ctx, {
      label: 'SEAT',
      value: data.seatCode,
      subValue: data.seatNote,
      x: cardX + padX,
      y: row2Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 44,
      autoFitMinSize: 28,
      subSize: 17,
    });
    drawLabelValue(ctx, {
      label: 'BOARDING',
      value: data.boardingGroup,
      x: cardX + padX + colW + 24,
      y: row2Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 40,
      autoFitMinSize: 26,
    });
    drawLabelValue(ctx, {
      label: 'CLASS',
      value: data.cabinClass,
      x: cardX + padX + (colW + 24) * 2,
      y: row2Y,
      maxWidth: colW,
      labelSize: 18,
      valueSize: 38,
      autoFitMinSize: 24,
    });

    // 4. Passenger local details block
    var passY = gridY + gridH;
    var passH = 342;
    ctx.fillStyle = COLORS.passengerBg;
    ctx.fillRect(cardX, passY, cardW, passH);

    ctx.strokeStyle = COLORS.border;
    ctx.lineWidth = 2;
    ctx.setLineDash([8, 8]);
    ctx.beginPath();
    ctx.moveTo(cardX + padX, passY);
    ctx.lineTo(cardX + cardW - padX, passY);
    ctx.stroke();
    ctx.setLineDash([]);

    var halfW = Math.floor((cardW - padX * 2 - 28) / 2);
    drawLabelValue(ctx, {
      label: 'PASSENGER',
      value: data.passengerName,
      x: cardX + padX,
      y: passY + 28,
      maxWidth: halfW,
      labelSize: 18,
      valueSize: 30,
      valueFont: FONT_FAMILY_BODY,
      maxLines: 2,
      lineHeightFactor: 1.2,
    });
    drawLabelValue(ctx, {
      label: 'EMOTIONAL BAGGAGE',
      value: data.baggageText,
      x: cardX + padX + halfW + 28,
      y: passY + 28,
      maxWidth: halfW,
      labelSize: 18,
      valueSize: 23,
      valueFont: FONT_FAMILY_MONO,
      valueColor: data.baggageOverweight ? COLORS.warn : COLORS.text,
      maxLines: 3,
      lineHeightFactor: 1.25,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTURE REASON',
      value: data.reason,
      x: cardX + padX,
      y: passY + 174,
      maxWidth: cardW - padX * 2,
      labelSize: 18,
      valueSize: 27,
      valueFont: FONT_FAMILY_BODY,
      valueWeight: '400',
      maxLines: 3,
      lineHeightFactor: 1.32,
    });

    // 5. Gate stub + QR section
    var stubY = passY + passH;
    var stubH = cardY + cardH - stubY;
    ctx.fillStyle = COLORS.stubBg;
    ctx.fillRect(cardX, stubY, cardW, stubH);

    // Stub header row
    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 36px ' + FONT_FAMILY_DISPLAY;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('GATE STUB', cardX + padX, stubY + 34);

    // ONE WAY gold tag
    fillRoundedRect(ctx, cardX + cardW - padX - 134, stubY + 36, 134, 38, 6, COLORS.gold);
    ctx.fillStyle = COLORS.ink;
    ctx.font = '700 19px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(data.tripType, cardX + cardW - padX - 67, stubY + 55);

    // QR box on the right, copy & URL on the left
    var qrBoxSize = 336;
    var qrBoxX = cardX + cardW - padX - qrBoxSize;
    var qrBoxY = stubY + 104;
    var qrInfo = drawQrBox(ctx, doc, data.shareUrl, qrBoxX, qrBoxY, qrBoxSize);

    var leftInfoX = cardX + padX;
    var leftInfoW = qrBoxX - leftInfoX - 32;

    drawWrappedText(
      ctx,
      data.notice,
      leftInfoX,
      stubY + 108,
      leftInfoW,
      32,
      4,
      COLORS.text,
      '600 23px ' + FONT_FAMILY_BODY
    );

    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 22px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('SCAN FOR THIS FLIGHT', leftInfoX, stubY + 266);

    drawWrappedText(
      ctx,
      data.displayUrl,
      leftInfoX,
      stubY + 302,
      leftInfoW,
      26,
      2,
      COLORS.muted,
      '700 19px ' + FONT_FAMILY_MONO
    );

    drawWrappedText(
      ctx,
      'LOCAL ONLY: Personal details stay on your device. QR encodes only this flight link.',
      leftInfoX,
      stubY + 368,
      leftInfoW,
      25,
      3,
      COLORS.muted,
      '600 17px ' + FONT_FAMILY_MONO
    );

    // Bottom divider & punchline
    ctx.fillStyle = COLORS.border;
    ctx.fillRect(cardX + padX, cardY + cardH - 68, cardW - padX * 2, 2);
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 20px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('NO REFUNDS  /  NO APPLAUSE  /  THISISNOTANAIRPORT.COM', cardX + cardW / 2, cardY + cardH - 34);

    ctx.restore();

    // Card outer border + perforation
    strokeRoundedRect(ctx, cardX, cardY, cardW, cardH, 24, COLORS.gold, 4);
    drawPerforationHorizontal(ctx, cardX, stubY, cardW, 20);

    // Subtle footer inside safe area
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 18px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('THIS IS NOT AN AIRPORT  /  CHIEFGYK3D INTERNATIONAL', W / 2, H - 56);

    return { qrInfo: qrInfo, artworkDrawn: artworkDrawn };
  }

  function drawFeedLayout(ctx, doc, data, tuxImg) {
    var W = FORMATS.feed.width;
    var H = FORMATS.feed.height;
    drawCanvasBackdrop(ctx, W, H);

    var cardX = 48;
    var cardY = 48;
    var cardW = W - 96; // 984
    var cardH = H - 96; // 1254
    var padX = 40;

    ctx.save();
    drawRoundedRectPath(ctx, cardX, cardY, cardW, cardH, 22);
    ctx.fillStyle = COLORS.cardBg;
    ctx.fill();
    ctx.clip();

    // 1. Top amber banner
    var bannerH = 172;
    ctx.fillStyle = COLORS.gold;
    ctx.fillRect(cardX, cardY, cardW, bannerH);

    var emblemSize = 124;
    var emblemX = cardX + cardW - padX - emblemSize;
    var emblemY = cardY + Math.round((bannerH - emblemSize) / 2);
    var artworkDrawn = drawTuxEmblem(ctx, tuxImg, emblemX, emblemY, emblemSize);

    ctx.fillStyle = COLORS.ink;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.font = '700 20px ' + FONT_FAMILY_MONO;
    ctx.fillText('/// CHIEFGYK3D INTERNATIONAL', cardX + padX, cardY + 20);

    ctx.font = '700 72px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('BOARDING PASS', cardX + padX, cardY + 46);

    ctx.font = '700 19px ' + FONT_FAMILY_MONO;
    var subBanner = data.airline + '  /  ' + data.tripType + '  /  ' + data.cabinClass;
    ctx.fillText(
      truncateLineToWidth(ctx, subBanner, emblemX - (cardX + padX) - 20),
      cardX + padX,
      cardY + 130
    );

    ctx.fillStyle = COLORS.ink;
    ctx.fillRect(cardX, cardY + bannerH - 3, cardW, 3);

    // 2. Route section
    var routeY = cardY + bannerH;
    var routeH = 216;
    var routeGrad = ctx.createLinearGradient(0, routeY, 0, routeY + routeH);
    routeGrad.addColorStop(0, COLORS.routeBgTop);
    routeGrad.addColorStop(1, COLORS.routeBgBottom);
    ctx.fillStyle = routeGrad;
    ctx.fillRect(cardX, routeY, cardW, routeH);

    // Left origin block
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 16px ' + FONT_FAMILY_MONO;
    ctx.fillText('FROM', cardX + padX, routeY + 26);

    ctx.fillStyle = COLORS.text;
    ctx.font = '700 58px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('HERE', cardX + padX, routeY + 50);

    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 15px ' + FONT_FAMILY_MONO;
    ctx.fillText('COMMENTS SECTION', cardX + padX, routeY + 122);

    // Plane badge
    var planeBoxX = cardX + padX + 202;
    fillRoundedRect(ctx, planeBoxX, routeY + 62, 54, 54, 10, COLORS.gold);
    drawPlaneIcon(ctx, planeBoxX + 9, routeY + 71, 36, COLORS.ink);

    // Destination block
    var destX = planeBoxX + 82;
    var destMaxW = cardX + cardW - padX - destX;
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 16px ' + FONT_FAMILY_MONO;
    ctx.fillText('DESTINATION', destX, routeY + 24);

    var destSize = fitFontSize(
      ctx,
      data.destination,
      FONT_FAMILY_DISPLAY,
      '700',
      78,
      44,
      destMaxW
    );
    var destDrawnH = drawWrappedText(
      ctx,
      data.destination,
      destX,
      routeY + 46,
      destMaxW,
      Math.round(destSize * 0.94),
      2,
      COLORS.gold,
      '700 ' + destSize + 'px ' + FONT_FAMILY_DISPLAY
    );

    drawStatusPill(
      ctx,
      data.status,
      destX,
      Math.min(routeY + 54 + destDrawnH, routeY + routeH - 48),
      17,
      false
    );

    ctx.fillStyle = COLORS.border;
    ctx.fillRect(cardX, routeY + routeH - 2, cardW, 2);

    // 3. Flight metadata grid (3 columns x 2 rows)
    var gridY = routeY + routeH;
    var gridH = 218;
    var colW = Math.floor((cardW - padX * 2 - 48) / 3);

    drawLabelValue(ctx, {
      label: 'FLIGHT',
      value: data.flight,
      x: cardX + padX,
      y: gridY + 22,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 40,
      autoFitMinSize: 26,
    });
    drawLabelValue(ctx, {
      label: 'GATE',
      value: data.gate,
      x: cardX + padX + colW + 24,
      y: gridY + 22,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 40,
      autoFitMinSize: 26,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTS',
      value: data.time,
      x: cardX + padX + (colW + 24) * 2,
      y: gridY + 22,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 40,
      autoFitMinSize: 26,
    });

    drawLabelValue(ctx, {
      label: 'SEAT',
      value: data.seatCode,
      subValue: data.seatNote,
      x: cardX + padX,
      y: gridY + 112,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 38,
      autoFitMinSize: 26,
      subSize: 16,
    });
    drawLabelValue(ctx, {
      label: 'BOARDING',
      value: data.boardingGroup,
      x: cardX + padX + colW + 24,
      y: gridY + 112,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 36,
      autoFitMinSize: 24,
    });
    drawLabelValue(ctx, {
      label: 'CLASS',
      value: data.cabinClass,
      x: cardX + padX + (colW + 24) * 2,
      y: gridY + 112,
      maxWidth: colW,
      labelSize: 16,
      valueSize: 34,
      autoFitMinSize: 22,
    });

    // 4. Passenger details panel
    var passY = gridY + gridH;
    var passH = 248;
    ctx.fillStyle = COLORS.passengerBg;
    ctx.fillRect(cardX, passY, cardW, passH);

    ctx.strokeStyle = COLORS.border;
    ctx.lineWidth = 2;
    ctx.setLineDash([8, 8]);
    ctx.beginPath();
    ctx.moveTo(cardX + padX, passY);
    ctx.lineTo(cardX + cardW - padX, passY);
    ctx.stroke();
    ctx.setLineDash([]);

    var halfW = Math.floor((cardW - padX * 2 - 28) / 2);
    drawLabelValue(ctx, {
      label: 'PASSENGER',
      value: data.passengerName,
      x: cardX + padX,
      y: passY + 22,
      maxWidth: halfW,
      labelSize: 16,
      valueSize: 26,
      valueFont: FONT_FAMILY_BODY,
      maxLines: 2,
      lineHeightFactor: 1.18,
    });
    drawLabelValue(ctx, {
      label: 'EMOTIONAL BAGGAGE',
      value: data.baggageText,
      x: cardX + padX + halfW + 28,
      y: passY + 22,
      maxWidth: halfW,
      labelSize: 16,
      valueSize: 20,
      valueFont: FONT_FAMILY_MONO,
      valueColor: data.baggageOverweight ? COLORS.warn : COLORS.text,
      maxLines: 2,
      lineHeightFactor: 1.24,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTURE REASON',
      value: data.reason,
      x: cardX + padX,
      y: passY + 124,
      maxWidth: cardW - padX * 2,
      labelSize: 16,
      valueSize: 23,
      valueFont: FONT_FAMILY_BODY,
      valueWeight: '400',
      maxLines: 3,
      lineHeightFactor: 1.28,
    });

    // 5. Bottom gate stub + QR
    var stubY = passY + passH;
    var stubH = cardY + cardH - stubY; // 400
    ctx.fillStyle = COLORS.stubBg;
    ctx.fillRect(cardX, stubY, cardW, stubH);

    var qrBoxSize = 296;
    var qrBoxX = cardX + cardW - padX - qrBoxSize;
    var qrBoxY = stubY + Math.round((stubH - qrBoxSize) / 2);
    var qrInfo = drawQrBox(ctx, doc, data.shareUrl, qrBoxX, qrBoxY, qrBoxSize);

    var leftX = cardX + padX;
    var leftW = qrBoxX - leftX - 32;

    // Gate stub title + badge
    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 34px ' + FONT_FAMILY_DISPLAY;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('GATE STUB', leftX, stubY + 34);

    fillRoundedRect(ctx, leftX + 148, stubY + 36, 118, 32, 6, COLORS.gold);
    ctx.fillStyle = COLORS.ink;
    ctx.font = '700 16px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(data.tripType, leftX + 207, stubY + 52);

    drawWrappedText(
      ctx,
      data.notice,
      leftX,
      stubY + 86,
      leftW,
      28,
      3,
      COLORS.text,
      '600 20px ' + FONT_FAMILY_BODY
    );

    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 19px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('SCAN FOR THIS FLIGHT', leftX, stubY + 190);

    drawWrappedText(
      ctx,
      data.displayUrl,
      leftX,
      stubY + 220,
      leftW,
      24,
      2,
      COLORS.muted,
      '700 17px ' + FONT_FAMILY_MONO
    );

    drawWrappedText(
      ctx,
      'LOCAL ONLY: Personal details stay on your device. QR encodes only this flight link.',
      leftX,
      stubY + 280,
      leftW,
      22,
      2,
      COLORS.muted,
      '600 15px ' + FONT_FAMILY_MONO
    );

    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 16px ' + FONT_FAMILY_MONO;
    ctx.fillText('NO REFUNDS  /  NO APPLAUSE', leftX, stubY + stubH - 42);

    ctx.restore();

    strokeRoundedRect(ctx, cardX, cardY, cardW, cardH, 22, COLORS.gold, 4);
    drawPerforationHorizontal(ctx, cardX, stubY, cardW, 18);

    return { qrInfo: qrInfo, artworkDrawn: artworkDrawn };
  }

  function drawLandscapeLayout(ctx, doc, data, tuxImg) {
    var W = FORMATS.landscape.width;
    var H = FORMATS.landscape.height;
    drawCanvasBackdrop(ctx, W, H);

    var cardX = 56;
    var cardY = 56;
    var cardW = W - 112; // 1488
    var cardH = H - 112; // 788
    var stubW = 420;
    var mainW = cardW - stubW; // 1068
    var stubX = cardX + mainW;
    var padX = 36;

    ctx.save();
    drawRoundedRectPath(ctx, cardX, cardY, cardW, cardH, 22);
    ctx.fillStyle = COLORS.cardBg;
    ctx.fill();
    ctx.clip();

    // Right stub background
    ctx.fillStyle = COLORS.stubBg;
    ctx.fillRect(stubX, cardY, stubW, cardH);

    // 1. Main banner (left column only)
    var bannerH = 148;
    ctx.fillStyle = COLORS.gold;
    ctx.fillRect(cardX, cardY, mainW, bannerH);

    var emblemSize = 108;
    var emblemX = cardX + mainW - padX - emblemSize;
    var emblemY = cardY + Math.round((bannerH - emblemSize) / 2);
    var artworkDrawn = drawTuxEmblem(ctx, tuxImg, emblemX, emblemY, emblemSize);

    ctx.fillStyle = COLORS.ink;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.font = '700 18px ' + FONT_FAMILY_MONO;
    ctx.fillText('/// CHIEFGYK3D INTERNATIONAL', cardX + padX, cardY + 18);

    ctx.font = '700 66px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('BOARDING PASS', cardX + padX, cardY + 42);

    ctx.font = '700 17px ' + FONT_FAMILY_MONO;
    var subBanner = data.airline + '  /  ' + data.tripType + '  /  ' + data.cabinClass;
    ctx.fillText(
      truncateLineToWidth(ctx, subBanner, emblemX - (cardX + padX) - 20),
      cardX + padX,
      cardY + 114
    );

    ctx.fillStyle = COLORS.ink;
    ctx.fillRect(cardX, cardY + bannerH - 3, mainW, 3);

    // 2. Route strip
    var routeY = cardY + bannerH;
    var routeH = 166;
    var routeGrad = ctx.createLinearGradient(0, routeY, 0, routeY + routeH);
    routeGrad.addColorStop(0, COLORS.routeBgTop);
    routeGrad.addColorStop(1, COLORS.routeBgBottom);
    ctx.fillStyle = routeGrad;
    ctx.fillRect(cardX, routeY, mainW, routeH);

    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 15px ' + FONT_FAMILY_MONO;
    ctx.fillText('FROM', cardX + padX, routeY + 20);

    ctx.fillStyle = COLORS.text;
    ctx.font = '700 54px ' + FONT_FAMILY_DISPLAY;
    ctx.fillText('HERE', cardX + padX, routeY + 42);

    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 14px ' + FONT_FAMILY_MONO;
    ctx.fillText('COMMENTS SECTION', cardX + padX, routeY + 108);

    var planeBoxX = cardX + padX + 196;
    fillRoundedRect(ctx, planeBoxX, routeY + 52, 50, 50, 10, COLORS.gold);
    drawPlaneIcon(ctx, planeBoxX + 8, routeY + 60, 34, COLORS.ink);

    var destX = planeBoxX + 74;
    var destMaxW = cardX + mainW - padX - destX;
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 15px ' + FONT_FAMILY_MONO;
    ctx.fillText('DESTINATION', destX, routeY + 18);

    var destSize = fitFontSize(
      ctx,
      data.destination,
      FONT_FAMILY_DISPLAY,
      '700',
      70,
      40,
      destMaxW
    );
    var destH = drawWrappedText(
      ctx,
      data.destination,
      destX,
      routeY + 38,
      destMaxW,
      Math.round(destSize * 0.94),
      2,
      COLORS.gold,
      '700 ' + destSize + 'px ' + FONT_FAMILY_DISPLAY
    );
    drawStatusPill(
      ctx,
      data.status,
      destX,
      Math.min(routeY + 44 + destH, routeY + routeH - 42),
      15,
      false
    );

    ctx.fillStyle = COLORS.border;
    ctx.fillRect(cardX, routeY + routeH - 2, mainW, 2);

    // 3. Flight metadata grid (3 columns x 2 rows)
    var gridY = routeY + routeH;
    var gridH = 186;
    var colW = Math.floor((mainW - padX * 2 - 44) / 3);

    drawLabelValue(ctx, {
      label: 'FLIGHT',
      value: data.flight,
      x: cardX + padX,
      y: gridY + 18,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 36,
      autoFitMinSize: 24,
    });
    drawLabelValue(ctx, {
      label: 'GATE',
      value: data.gate,
      x: cardX + padX + colW + 22,
      y: gridY + 18,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 36,
      autoFitMinSize: 24,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTS',
      value: data.time,
      x: cardX + padX + (colW + 22) * 2,
      y: gridY + 18,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 36,
      autoFitMinSize: 24,
    });

    drawLabelValue(ctx, {
      label: 'SEAT',
      value: data.seatCode,
      subValue: data.seatNote,
      x: cardX + padX,
      y: gridY + 96,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 34,
      autoFitMinSize: 24,
      subSize: 15,
    });
    drawLabelValue(ctx, {
      label: 'BOARDING',
      value: data.boardingGroup,
      x: cardX + padX + colW + 22,
      y: gridY + 96,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 32,
      autoFitMinSize: 22,
    });
    drawLabelValue(ctx, {
      label: 'CLASS',
      value: data.cabinClass,
      x: cardX + padX + (colW + 22) * 2,
      y: gridY + 96,
      maxWidth: colW,
      labelSize: 15,
      valueSize: 30,
      autoFitMinSize: 20,
    });

    // 4. Passenger local details panel
    var passY = gridY + gridH;
    var passH = 198;
    ctx.fillStyle = COLORS.passengerBg;
    ctx.fillRect(cardX, passY, mainW, passH);

    ctx.strokeStyle = COLORS.border;
    ctx.lineWidth = 2;
    ctx.setLineDash([8, 8]);
    ctx.beginPath();
    ctx.moveTo(cardX + padX, passY);
    ctx.lineTo(cardX + mainW - padX, passY);
    ctx.stroke();
    ctx.setLineDash([]);

    var halfW = Math.floor((mainW - padX * 2 - 28) / 2);
    drawLabelValue(ctx, {
      label: 'PASSENGER',
      value: data.passengerName,
      x: cardX + padX,
      y: passY + 18,
      maxWidth: halfW,
      labelSize: 15,
      valueSize: 24,
      valueFont: FONT_FAMILY_BODY,
      maxLines: 2,
      lineHeightFactor: 1.15,
    });
    drawLabelValue(ctx, {
      label: 'EMOTIONAL BAGGAGE',
      value: data.baggageText,
      x: cardX + padX + halfW + 28,
      y: passY + 18,
      maxWidth: halfW,
      labelSize: 15,
      valueSize: 18,
      valueFont: FONT_FAMILY_MONO,
      valueColor: data.baggageOverweight ? COLORS.warn : COLORS.text,
      maxLines: 2,
      lineHeightFactor: 1.22,
    });
    drawLabelValue(ctx, {
      label: 'DEPARTURE REASON',
      value: data.reason,
      x: cardX + padX,
      y: passY + 106,
      maxWidth: mainW - padX * 2,
      labelSize: 15,
      valueSize: 20,
      valueFont: FONT_FAMILY_BODY,
      valueWeight: '400',
      maxLines: 2,
      lineHeightFactor: 1.28,
    });

    // 5. Footer notice strip
    var footY = passY + passH;
    ctx.fillStyle = COLORS.border;
    ctx.fillRect(cardX, footY, mainW, 1);

    drawWrappedText(
      ctx,
      data.notice,
      cardX + padX,
      footY + 16,
      mainW - padX * 2,
      24,
      2,
      COLORS.text,
      '600 18px ' + FONT_FAMILY_BODY
    );
    ctx.fillStyle = COLORS.muted;
    ctx.font = '600 14px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText(
      'LOCAL ONLY: Personal details stay on your device. QR encodes only this flight link.',
      cardX + padX,
      cardY + cardH - 30
    );

    // 6. Right gate stub
    var stubPad = 30;
    var stubInnerW = stubW - stubPad * 2;

    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 32px ' + FONT_FAMILY_DISPLAY;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';
    ctx.fillText('GATE STUB', stubX + stubPad, cardY + 26);

    fillRoundedRect(ctx, stubX + stubW - stubPad - 110, cardY + 28, 110, 30, 6, COLORS.gold);
    ctx.fillStyle = COLORS.ink;
    ctx.font = '700 15px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(data.tripType, stubX + stubW - stubPad - 55, cardY + 43);

    ctx.fillStyle = COLORS.border;
    ctx.fillRect(stubX + stubPad, cardY + 72, stubInnerW, 1);

    var stubColW = Math.floor((stubInnerW - 16) / 2);
    drawLabelValue(ctx, {
      label: 'FLIGHT',
      value: data.flight,
      x: stubX + stubPad,
      y: cardY + 88,
      maxWidth: stubColW,
      labelSize: 14,
      valueSize: 28,
      autoFitMinSize: 20,
    });
    drawLabelValue(ctx, {
      label: 'GATE',
      value: data.gate,
      x: stubX + stubPad + stubColW + 16,
      y: cardY + 88,
      maxWidth: stubColW,
      labelSize: 14,
      valueSize: 28,
      autoFitMinSize: 20,
    });
    drawLabelValue(ctx, {
      label: 'SEAT',
      value: data.seatCode,
      x: stubX + stubPad,
      y: cardY + 158,
      maxWidth: stubColW,
      labelSize: 14,
      valueSize: 28,
      autoFitMinSize: 20,
    });
    drawLabelValue(ctx, {
      label: 'GROUP',
      value: data.boardingGroup,
      x: stubX + stubPad + stubColW + 16,
      y: cardY + 158,
      maxWidth: stubColW,
      labelSize: 14,
      valueSize: 24,
      autoFitMinSize: 18,
    });

    // Centered crisp QR box
    var qrBoxSize = 284;
    var qrBoxX = stubX + Math.round((stubW - qrBoxSize) / 2);
    var qrBoxY = cardY + 240;
    var qrInfo = drawQrBox(ctx, doc, data.shareUrl, qrBoxX, qrBoxY, qrBoxSize);

    ctx.fillStyle = COLORS.gold;
    ctx.font = '700 18px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'top';
    ctx.fillText('SCAN FOR THIS FLIGHT', stubX + stubW / 2, qrBoxY + qrBoxSize + 24);

    ctx.fillStyle = COLORS.muted;
    var urlSize = fitFontSize(
      ctx,
      data.displayUrl,
      FONT_FAMILY_MONO,
      '700',
      15,
      12,
      stubInnerW
    );
    ctx.font = '700 ' + urlSize + 'px ' + FONT_FAMILY_MONO;
    var urlLines = wrapLines(ctx, data.displayUrl, stubInnerW, 2);
    for (var u = 0; u < urlLines.length; u += 1) {
      ctx.fillText(urlLines[u], stubX + stubW / 2, qrBoxY + qrBoxSize + 56 + u * 20);
    }

    ctx.fillStyle = COLORS.border;
    ctx.fillRect(stubX + stubPad, cardY + cardH - 58, stubInnerW, 1);
    ctx.fillStyle = COLORS.muted;
    ctx.font = '700 15px ' + FONT_FAMILY_MONO;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('NO REFUNDS  /  NO APPLAUSE', stubX + stubW / 2, cardY + cardH - 29);

    ctx.restore();

    strokeRoundedRect(ctx, cardX, cardY, cardW, cardH, 22, COLORS.gold, 4);
    drawPerforationVertical(ctx, stubX, cardY, cardH, 18);

    return { qrInfo: qrInfo, artworkDrawn: artworkDrawn };
  }

  function renderToCanvas(formatId, passData, options) {
    var fmt = getPngFormat(formatId);
    var opts = options && typeof options === 'object' ? options : {};
    var doc = getDocument(opts);
    if (!doc || typeof doc.createElement !== 'function') {
      return Promise.reject(new Error('renderToCanvas requires a DOM document'));
    }

    var data = normalizePassData(passData, opts);
    var canvas = opts.canvas || doc.createElement('canvas');
    if (!canvas || typeof canvas.getContext !== 'function') {
      return Promise.reject(new TypeError('renderToCanvas requires a valid canvas element'));
    }

    return Promise.all([
      ensureLocalFonts(doc, opts.fontTimeoutMs),
      loadLocalImage(data.tuxSrc, opts),
    ]).then(function (loaded) {
      var tuxImg = loaded[1];
      canvas.width = fmt.width;
      canvas.height = fmt.height;

      var ctx = canvas.getContext('2d');
      if (!ctx) {
        throw new Error('Could not acquire 2D canvas context');
      }

      var result;
      if (fmt.id === 'story') {
        result = drawStoryLayout(ctx, doc, data, tuxImg);
      } else if (fmt.id === 'feed') {
        result = drawFeedLayout(ctx, doc, data, tuxImg);
      } else {
        result = drawLandscapeLayout(ctx, doc, data, tuxImg);
      }

      canvas.setAttribute('data-export-format', fmt.id);
      canvas.setAttribute('data-export-width', String(fmt.width));
      canvas.setAttribute('data-export-height', String(fmt.height));
      canvas.setAttribute('data-export-flight-id', data.flightId);
      canvas.setAttribute('data-export-qr-url', data.shareUrl);
      canvas.setAttribute('data-export-qr-x', String(result.qrInfo.qrX));
      canvas.setAttribute('data-export-qr-y', String(result.qrInfo.qrY));
      canvas.setAttribute('data-export-qr-size', String(result.qrInfo.qrSize));
      canvas.setAttribute('data-export-qr-scale', String(result.qrInfo.scale));
      canvas.setAttribute('data-export-qr-modules', String(result.qrInfo.modules));
      canvas.setAttribute('data-export-qr-quiet-zone', String(result.qrInfo.quietZone));
      canvas.setAttribute('data-export-artwork', result.artworkDrawn ? 'tux' : 'fallback');

      return canvas;
    });
  }

  function canvasToPngBlob(canvas) {
    return new Promise(function (resolve, reject) {
      try {
        if (typeof canvas.toBlob === 'function') {
          canvas.toBlob(function (blob) {
            if (blob && blob.size > 0) {
              resolve(blob);
            } else {
              reject(new Error('Canvas PNG export returned an empty blob'));
            }
          }, 'image/png');
          return;
        }
        var dataUrl = canvas.toDataURL('image/png');
        var base64 = dataUrl.split(',')[1] || '';
        var binary = atob(base64);
        var bytes = new Uint8Array(binary.length);
        for (var i = 0; i < binary.length; i += 1) {
          bytes[i] = binary.charCodeAt(i);
        }
        resolve(new Blob([bytes], { type: 'image/png' }));
      } catch (err) {
        reject(err);
      }
    });
  }

  function isCanvasTaintError(err) {
    if (!err) {
      return false;
    }
    var name = String(err.name || '');
    var msg = String(err.message || '');
    return (
      name === 'SecurityError' ||
      /taint|insecure|origin/i.test(msg)
    );
  }

  function exportPngBlob(formatId, passData, options) {
    var opts = options && typeof options === 'object' ? options : {};
    return renderToCanvas(formatId, passData, opts).then(function (canvas) {
      return canvasToPngBlob(canvas).catch(function (err) {
        if (!opts.skipArtwork && isCanvasTaintError(err)) {
          // Safe fallback when opened directly via file:// and local image taints Canvas2D.
          var fallbackOpts = Object.assign({}, opts, {
            canvas: undefined,
            skipArtwork: true,
          });
          return renderToCanvas(formatId, passData, fallbackOpts).then(
            function (untaintedCanvas) {
              return canvasToPngBlob(untaintedCanvas);
            }
          );
        }
        throw err;
      });
    });
  }

  function downloadPng(formatId, passData, options) {
    var fmt = getPngFormat(formatId);
    var opts = options && typeof options === 'object' ? options : {};
    var doc = getDocument(opts);
    var win = getWindow(opts);
    if (!doc || !doc.body) {
      return Promise.reject(new Error('downloadPng requires a DOM document with body'));
    }
    var urlApi = (win && win.URL) || (typeof URL !== 'undefined' ? URL : null);
    if (!urlApi || typeof urlApi.createObjectURL !== 'function') {
      return Promise.reject(new Error('Blob URL API is not available'));
    }

    var data = normalizePassData(passData, opts);
    var filename = buildFilename(fmt.id, data);
    var revokeDelay =
      typeof opts.revokeDelayMs === 'number' && opts.revokeDelayMs >= 0
        ? opts.revokeDelayMs
        : 1000;

    return exportPngBlob(fmt.id, data, opts).then(function (blob) {
      var objectUrl = urlApi.createObjectURL(blob);
      var link = doc.createElement('a');
      link.href = objectUrl;
      link.download = filename;
      link.className = 'export-hidden-link';
      link.rel = 'noopener';
      doc.body.appendChild(link);
      try {
        link.click();
      } finally {
        if (link.parentNode) {
          link.parentNode.removeChild(link);
        }
        setTimeout(function () {
          try {
            urlApi.revokeObjectURL(objectUrl);
          } catch (_err) {
            // Ignore cleanup errors on closed windows.
          }
        }, revokeDelay);
      }

      return Object.freeze({
        formatId: fmt.id,
        filename: filename,
        blob: blob,
        width: fmt.width,
        height: fmt.height,
        shareUrl: data.shareUrl,
        passData: data,
      });
    });
  }

  function copyShareLink(passData, options) {
    var opts = options && typeof options === 'object' ? options : {};
    var win = getWindow(opts);
    var doc = getDocument(opts);
    var data = normalizePassData(passData, opts);
    var url = data.shareUrl;

    if (
      win &&
      win.navigator &&
      win.navigator.clipboard &&
      typeof win.navigator.clipboard.writeText === 'function'
    ) {
      return win.navigator.clipboard
        .writeText(url)
        .then(function () {
          return Object.freeze({ copied: true, url: url, method: 'clipboard' });
        })
        .catch(function () {
          return fallbackCopyText(doc, url);
        });
    }
    return Promise.resolve(fallbackCopyText(doc, url));
  }

  function fallbackCopyText(doc, text) {
    if (!doc || !doc.body || typeof doc.execCommand !== 'function') {
      return Object.freeze({ copied: false, url: text, method: 'manual' });
    }
    var prevFocus = doc.activeElement;
    var area = doc.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', 'readonly');
    area.className = 'export-sr-copy';
    doc.body.appendChild(area);
    var copied = false;
    try {
      area.select();
      copied = Boolean(doc.execCommand('copy'));
    } catch (_err) {
      copied = false;
    } finally {
      if (area.parentNode) {
        area.parentNode.removeChild(area);
      }
      if (
        prevFocus &&
        prevFocus !== area &&
        prevFocus.isConnected &&
        typeof prevFocus.focus === 'function'
      ) {
        try {
          prevFocus.focus({ preventScroll: true });
        } catch (_focusErr) {
          try {
            prevFocus.focus();
          } catch (_ignoreErr) {
            // Ignore focus restoration errors.
          }
        }
      }
    }
    return Object.freeze({
      copied: copied,
      url: text,
      method: copied ? 'execCommand' : 'manual',
    });
  }

  function canNativeShare(options) {
    var win = getWindow(options);
    return Boolean(
      win && win.navigator && typeof win.navigator.share === 'function'
    );
  }

  function nativeShare(formatId, passData, options) {
    var fmt = getPngFormat(formatId);
    var opts = options && typeof options === 'object' ? options : {};
    var win = getWindow(opts);
    var data = normalizePassData(passData, opts);

    if (!canNativeShare(opts)) {
      return Promise.resolve(
        Object.freeze({
          shared: false,
          canceled: false,
          method: 'unsupported',
          shareUrl: data.shareUrl,
        })
      );
    }

    var filename = buildFilename(fmt.id, data);
    var shareTitle = 'Boarding Pass: ' + data.flight + ' to ' + data.destination;
    var shareText =
      'ChiefGyk3D International flight ' +
      data.flight +
      ' to ' +
      data.destination +
      '.';

    return exportPngBlob(fmt.id, data, opts).then(function (blob) {
      var nav = win.navigator;
      var sharePayload = {
        title: shareTitle,
        text: shareText,
        url: data.shareUrl,
      };
      var usedFiles = false;

      if (typeof win.File === 'function' && typeof nav.canShare === 'function') {
        try {
          var file = new win.File([blob], filename, { type: 'image/png' });
          if (nav.canShare({ files: [file] })) {
            sharePayload = {
              title: shareTitle,
              text: shareText,
              url: data.shareUrl,
              files: [file],
            };
            usedFiles = true;
          }
        } catch (_err) {
          usedFiles = false;
        }
      }

      return nav
        .share(sharePayload)
        .then(function () {
          return Object.freeze({
            shared: true,
            canceled: false,
            method: usedFiles ? 'native-file' : 'native-link',
            filename: filename,
            shareUrl: data.shareUrl,
          });
        })
        .catch(function (err) {
          if (err && err.name === 'AbortError') {
            return Object.freeze({
              shared: false,
              canceled: true,
              method: 'canceled',
              shareUrl: data.shareUrl,
            });
          }
          throw err;
        });
    });
  }

  function triggerPrint(options) {
    var win = getWindow(options);
    if (!win || typeof win.print !== 'function') {
      return false;
    }
    win.print();
    return true;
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

  function mount(containerEl, options) {
    if (!containerEl || typeof containerEl.replaceChildren !== 'function') {
      throw new TypeError('IDGAFExport.mount requires a valid DOM container element');
    }
    var opts = options && typeof options === 'object' ? options : {};
    var doc =
      opts.document ||
      containerEl.ownerDocument ||
      (typeof document !== 'undefined' ? document : null);
    var win =
      opts.window ||
      (doc && doc.defaultView) ||
      (typeof window !== 'undefined' ? window : null);
    if (!doc) {
      throw new Error('IDGAFExport.mount requires a DOM document');
    }

    var getPassDataFn =
      typeof opts.getPassData === 'function'
        ? opts.getPassData
        : function () {
            return {};
          };
    var onExportFn = typeof opts.onExport === 'function' ? opts.onExport : null;

    var activeFormat =
      typeof opts.defaultFormat === 'string' &&
      PNG_FORMAT_IDS.indexOf(opts.defaultFormat) !== -1
        ? opts.defaultFormat
        : DEFAULT_FORMAT;

    instanceCounter += 1;
    var headingId = 'export-heading-' + instanceCounter;
    var renderSeq = 0;

    var panel = el(doc, 'section', 'export-panel');
    panel.setAttribute('aria-labelledby', headingId);

    // Header
    var header = el(doc, 'div', 'export-header');
    var headerText = el(doc, 'div', 'export-header-text');
    var eyebrow = el(doc, 'div', 'export-eyebrow', '/// EXPORT & SHARE');
    var title = el(doc, 'h2', 'export-title', 'BOARDING PASS EXPORTS');
    title.id = headingId;
    var subtitle = el(
      doc,
      'p',
      'export-subtitle',
      'Review your pass details below, then save a local PNG, copy the clean flight link, or print a one-page PDF. Nothing uploads automatically.'
    );
    headerText.appendChild(eyebrow);
    headerText.appendChild(title);
    headerText.appendChild(subtitle);
    header.appendChild(headerText);
    panel.appendChild(header);

    // Format selector
    var formatBar = el(doc, 'div', 'export-format-bar');
    formatBar.setAttribute('role', 'group');
    formatBar.setAttribute('aria-label', 'PNG export format');

    var formatButtons = {};
    for (var i = 0; i < PNG_FORMAT_IDS.length; i += 1) {
      (function (fmtId) {
        var fmt = FORMATS[fmtId];
        var btn = el(doc, 'button', 'export-format-btn');
        btn.type = 'button';
        btn.setAttribute('data-export-format', fmt.id);
        btn.setAttribute('aria-pressed', fmt.id === activeFormat ? 'true' : 'false');

        var nameSpan = el(doc, 'span', 'export-format-name', fmt.shortLabel);
        var dimSpan = el(doc, 'span', 'export-format-dims', fmt.dimensionsLabel);
        btn.appendChild(nameSpan);
        btn.appendChild(dimSpan);

        btn.addEventListener('click', function () {
          setFormat(fmt.id);
        });
        formatButtons[fmt.id] = btn;
        formatBar.appendChild(btn);
      })(PNG_FORMAT_IDS[i]);
    }
    panel.appendChild(formatBar);

    // Workspace: live canvas preview + personal details review
    var workspace = el(doc, 'div', 'export-workspace');

    var previewWrap = el(doc, 'div', 'export-preview-stage');
    var previewBadge = el(
      doc,
      'div',
      'export-preview-badge',
      FORMATS[activeFormat].label
    );
    var previewCanvas = doc.createElement('canvas');
    previewCanvas.className = 'export-preview-canvas export-preview-' + activeFormat;
    previewCanvas.setAttribute('role', 'img');
    previewCanvas.setAttribute(
      'aria-label',
      'Live preview of exported ' + FORMATS[activeFormat].label + ' boarding pass'
    );
    previewWrap.appendChild(previewBadge);
    previewWrap.appendChild(previewCanvas);

    var reviewBox = el(doc, 'aside', 'export-review');
    reviewBox.setAttribute('aria-label', 'Preview personal details before sharing');
    reviewBox.appendChild(
      el(doc, 'h3', 'export-review-title', 'PREVIEW BEFORE SHARING')
    );
    reviewBox.appendChild(
      el(
        doc,
        'p',
        'export-review-note',
        'Check what appears on the saved image versus what goes into the QR code and link.'
      )
    );

    var reviewList = el(doc, 'dl', 'export-review-list');
    var reviewFields = {};
    var fieldSpecs = [
      ['passenger', 'ON IMAGE: PASSENGER'],
      ['route', 'ON IMAGE: FLIGHT & ROUTE'],
      ['seat', 'ON IMAGE: SEAT'],
      ['baggage', 'ON IMAGE: EMOTIONAL BAGGAGE'],
      ['reason', 'ON IMAGE: DEPARTURE REASON'],
      ['shareUrl', 'IN QR & COPIED LINK ONLY'],
    ];

    for (var f = 0; f < fieldSpecs.length; f += 1) {
      var item = el(
        doc,
        'div',
        'export-review-item export-review-' + fieldSpecs[f][0]
      );
      item.appendChild(el(doc, 'dt', 'export-review-label', fieldSpecs[f][1]));
      var dd = el(doc, 'dd', 'export-review-value', '');
      item.appendChild(dd);
      reviewFields[fieldSpecs[f][0]] = dd;
      reviewList.appendChild(item);
    }
    reviewBox.appendChild(reviewList);

    reviewBox.appendChild(
      el(
        doc,
        'p',
        'export-privacy-pill',
        'LOCAL ONLY: Zero auto-uploads. Personal fields never enter the QR code or URL.'
      )
    );

    workspace.appendChild(previewWrap);
    workspace.appendChild(reviewBox);
    panel.appendChild(workspace);

    // Actions toolbar
    var actions = el(doc, 'div', 'export-actions');

    var downloadBtn = el(
      doc,
      'button',
      'export-btn export-btn-primary',
      'Download ' + FORMATS[activeFormat].shortLabel + ' PNG'
    );
    downloadBtn.type = 'button';
    downloadBtn.setAttribute('data-export-action', 'download');

    var shareBtn = el(doc, 'button', 'export-btn export-btn-secondary', 'Share pass');
    shareBtn.type = 'button';
    shareBtn.setAttribute('data-export-action', 'share');
    if (!canNativeShare({ window: win })) {
      shareBtn.hidden = true;
    }

    var copyBtn = el(
      doc,
      'button',
      'export-btn export-btn-secondary',
      'Copy flight link'
    );
    copyBtn.type = 'button';
    copyBtn.setAttribute('data-export-action', 'copy-link');

    var printBtn = el(
      doc,
      'button',
      'export-btn export-btn-secondary',
      'Print / Save PDF'
    );
    printBtn.type = 'button';
    printBtn.setAttribute('data-export-action', 'print');

    actions.appendChild(downloadBtn);
    actions.appendChild(shareBtn);
    actions.appendChild(copyBtn);
    actions.appendChild(printBtn);
    panel.appendChild(actions);

    // Accessible status message
    var statusEl = el(doc, 'p', 'export-status', '');
    statusEl.setAttribute('role', 'status');
    statusEl.setAttribute('aria-live', 'polite');
    panel.appendChild(statusEl);

    function setStatus(message) {
      statusEl.textContent = message;
    }

    function readNormalizedData() {
      return normalizePassData(getPassDataFn(), {
        baseUrl: opts.baseUrl,
        tuxSrc: opts.tuxSrc,
      });
    }

    function updateReviewText(data) {
      reviewFields.passenger.textContent = data.passengerName;
      reviewFields.route.textContent =
        data.flight + ' to ' + data.destination + ' (Gate ' + data.gate + ')';
      reviewFields.seat.textContent = data.seatCode + ' / ' + data.seatNote;
      reviewFields.baggage.textContent = data.baggageText;
      reviewFields.reason.textContent = data.reason;
      reviewFields.shareUrl.textContent = data.shareUrl;
    }

    function updateFormatControls() {
      var fmt = FORMATS[activeFormat];
      for (var k = 0; k < PNG_FORMAT_IDS.length; k += 1) {
        var id = PNG_FORMAT_IDS[k];
        formatButtons[id].setAttribute(
          'aria-pressed',
          id === activeFormat ? 'true' : 'false'
        );
      }
      previewBadge.textContent = fmt.label;
      previewCanvas.className = 'export-preview-canvas export-preview-' + fmt.id;
      previewCanvas.setAttribute(
        'aria-label',
        'Live preview of exported ' + fmt.label + ' boarding pass'
      );
      downloadBtn.textContent =
        'Download ' + fmt.shortLabel + ' PNG (' + fmt.dimensionsLabel + ')';
    }

    var PREVIEW_DATA_ATTRS = [
      'data-export-format',
      'data-export-width',
      'data-export-height',
      'data-export-flight-id',
      'data-export-qr-url',
      'data-export-qr-x',
      'data-export-qr-y',
      'data-export-qr-size',
      'data-export-qr-scale',
      'data-export-qr-modules',
      'data-export-qr-quiet-zone',
      'data-export-artwork',
    ];

    function refresh() {
      renderSeq += 1;
      var currentSeq = renderSeq;
      var data = readNormalizedData();
      updateReviewText(data);
      updateFormatControls();
      return renderToCanvas(activeFormat, data, {
        document: doc,
        window: win,
        baseUrl: opts.baseUrl,
        tuxSrc: opts.tuxSrc,
      })
        .then(function (rendered) {
          if (currentSeq !== renderSeq) {
            return previewCanvas;
          }
          previewCanvas.width = rendered.width;
          previewCanvas.height = rendered.height;
          var pctx = previewCanvas.getContext('2d');
          if (pctx) {
            pctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
            pctx.drawImage(rendered, 0, 0);
          }
          for (var a = 0; a < PREVIEW_DATA_ATTRS.length; a += 1) {
            var attr = PREVIEW_DATA_ATTRS[a];
            var val = rendered.getAttribute(attr);
            if (val !== null) {
              previewCanvas.setAttribute(attr, val);
            }
          }
          return previewCanvas;
        })
        .catch(function () {
          if (currentSeq === renderSeq) {
            setStatus('Preview could not be rendered in this browser.');
          }
          return previewCanvas;
        });
    }

    function setFormat(formatId) {
      getPngFormat(formatId);
      activeFormat = formatId;
      setStatus('Selected ' + FORMATS[activeFormat].label + ' format.');
      return refresh();
    }

    function notifyExport(payload) {
      if (onExportFn) {
        try {
          onExportFn(payload);
        } catch (_err) {
          // Do not let consumer callback break UI controls.
        }
      }
    }

    function handleDownload() {
      var data = readNormalizedData();
      downloadBtn.disabled = true;
      setStatus('Preparing ' + FORMATS[activeFormat].label + ' PNG locally...');
      return downloadPng(activeFormat, data, {
        document: doc,
        window: win,
        baseUrl: opts.baseUrl,
        tuxSrc: opts.tuxSrc,
      })
        .then(function (result) {
          setStatus(
            'Saved ' +
              result.filename +
              ' (' +
              result.width +
              'x' +
              result.height +
              ') locally.'
          );
          notifyExport({
            action: 'download',
            formatId: result.formatId,
            filename: result.filename,
            width: result.width,
            height: result.height,
            shareUrl: result.shareUrl,
            passData: result.passData,
          });
          return result;
        })
        .catch(function () {
          setStatus('PNG download failed in this browser. Try Print / Save PDF.');
          return null;
        })
        .finally(function () {
          downloadBtn.disabled = false;
        });
    }

    function handleShare() {
      var data = readNormalizedData();
      shareBtn.disabled = true;
      setStatus('Opening system share sheet...');
      return nativeShare(activeFormat, data, {
        document: doc,
        window: win,
        baseUrl: opts.baseUrl,
        tuxSrc: opts.tuxSrc,
      })
        .then(function (result) {
          if (result.shared) {
            setStatus('Shared boarding pass via your device.');
            notifyExport({
              action: 'share',
              formatId: activeFormat,
              filename: result.filename,
              width: FORMATS[activeFormat].width,
              height: FORMATS[activeFormat].height,
              shareUrl: result.shareUrl,
              passData: data,
            });
          } else if (result.canceled) {
            setStatus('Share canceled. Nothing was sent.');
          } else {
            setStatus('Native sharing is unavailable. Use Download PNG or Copy flight link.');
          }
          return result;
        })
        .catch(function () {
          setStatus('Native sharing failed. Use Download PNG or Copy flight link.');
          return null;
        })
        .finally(function () {
          shareBtn.disabled = false;
        });
    }

    function handleCopyLink() {
      var data = readNormalizedData();
      return copyShareLink(data, {
        document: doc,
        window: win,
        baseUrl: opts.baseUrl,
      }).then(function (result) {
        if (result.copied) {
          setStatus('Copied clean flight link: ' + result.url);
        } else {
          setStatus('Copy link manually: ' + result.url);
        }
        notifyExport({
          action: 'copy-link',
          formatId: activeFormat,
          shareUrl: result.url,
          copied: result.copied,
          passData: data,
        });
        return result;
      });
    }

    function handlePrint() {
      var data = readNormalizedData();
      var ok = triggerPrint({ window: win });
      setStatus(
        ok
          ? 'Opened print dialog for a one-page boarding pass PDF.'
          : 'Print dialog is unavailable in this environment.'
      );
      notifyExport({
        action: 'print',
        formatId: 'print',
        shareUrl: data.shareUrl,
        passData: data,
      });
      return ok;
    }

    downloadBtn.addEventListener('click', handleDownload);
    shareBtn.addEventListener('click', handleShare);
    copyBtn.addEventListener('click', handleCopyLink);
    printBtn.addEventListener('click', handlePrint);

    containerEl.replaceChildren(panel);
    var initialRender = refresh();

    return Object.freeze({
      ready: initialRender,
      getFormat: function () {
        return activeFormat;
      },
      setFormat: setFormat,
      refresh: refresh,
      downloadCurrent: handleDownload,
      shareCurrent: handleShare,
      copyLink: handleCopyLink,
      printPass: handlePrint,
      destroy: function () {
        containerEl.replaceChildren();
      },
    });
  }

  var api = Object.freeze({
    FORMATS: FORMATS,
    PNG_FORMAT_IDS: PNG_FORMAT_IDS,
    DEFAULT_FORMAT: DEFAULT_FORMAT,
    normalizePassData: normalizePassData,
    buildFilename: buildFilename,
    renderToCanvas: renderToCanvas,
    exportPngBlob: exportPngBlob,
    downloadPng: downloadPng,
    copyShareLink: copyShareLink,
    canNativeShare: canNativeShare,
    nativeShare: nativeShare,
    triggerPrint: triggerPrint,
    mount: mount,
  });

  if (root) {
    root.IDGAFExport = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
