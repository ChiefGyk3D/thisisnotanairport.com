/*
 * Apache-2.0 License
 * Zero-dependency ISO/IEC 18004 QR Code encoder (Byte mode, Versions 1-6, EC Level M).
 * Built for This Is Not an Airport (ChiefGyk3D International).
 */
(function (root) {
  'use strict';

  var SVG_NS = 'http://www.w3.org/2000/svg';
  var EC_LEVEL = 'M';
  var EC_FORMAT_BITS = 0; // ISO/IEC 18004 Table 12: Level M = 00
  var MIN_QUIET_ZONE = 4;
  var MAX_VERSION = 6;
  var FORMAT_MASK = 0x5412;
  var FORMAT_POLY = 0x537;

  // ISO/IEC 18004 Table 7 & Table 9 (Error Correction Level M, Versions 1-6)
  var VERSION_SPECS = Object.freeze([
    null,
    Object.freeze({
      version: 1,
      size: 21,
      totalCodewords: 26,
      dataCodewords: 16,
      ecPerBlock: 10,
      blocks: 1,
      dataPerBlock: 16,
      remainderBits: 0,
      maxBytes: 14,
      alignments: Object.freeze([]),
    }),
    Object.freeze({
      version: 2,
      size: 25,
      totalCodewords: 44,
      dataCodewords: 28,
      ecPerBlock: 16,
      blocks: 1,
      dataPerBlock: 28,
      remainderBits: 7,
      maxBytes: 26,
      alignments: Object.freeze([6, 18]),
    }),
    Object.freeze({
      version: 3,
      size: 29,
      totalCodewords: 70,
      dataCodewords: 44,
      ecPerBlock: 26,
      blocks: 1,
      dataPerBlock: 44,
      remainderBits: 7,
      maxBytes: 42,
      alignments: Object.freeze([6, 22]),
    }),
    Object.freeze({
      version: 4,
      size: 33,
      totalCodewords: 100,
      dataCodewords: 64,
      ecPerBlock: 18,
      blocks: 2,
      dataPerBlock: 32,
      remainderBits: 7,
      maxBytes: 62,
      alignments: Object.freeze([6, 26]),
    }),
    Object.freeze({
      version: 5,
      size: 37,
      totalCodewords: 134,
      dataCodewords: 86,
      ecPerBlock: 24,
      blocks: 2,
      dataPerBlock: 43,
      remainderBits: 7,
      maxBytes: 84,
      alignments: Object.freeze([6, 30]),
    }),
    Object.freeze({
      version: 6,
      size: 41,
      totalCodewords: 172,
      dataCodewords: 108,
      ecPerBlock: 16,
      blocks: 4,
      dataPerBlock: 27,
      remainderBits: 7,
      maxBytes: 106,
      alignments: Object.freeze([6, 34]),
    }),
  ]);

  var MAX_BYTES = VERSION_SPECS[MAX_VERSION].maxBytes;

  // GF(2^8) tables for primitive polynomial x^8 + x^4 + x^3 + x^2 + 1 (0x11d)
  var GF_EXP = new Uint8Array(512);
  var GF_LOG = new Uint8Array(256);
  (function initGaloisTables() {
    var val = 1;
    for (var i = 0; i < 255; i += 1) {
      GF_EXP[i] = val;
      GF_LOG[val] = i;
      val <<= 1;
      if (val & 0x100) {
        val ^= 0x11d;
      }
    }
    for (var j = 255; j < 512; j += 1) {
      GF_EXP[j] = GF_EXP[j - 255];
    }
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) {
      return 0;
    }
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  var RS_GEN_CACHE = Object.create(null);

  function getRsGenerator(degree) {
    if (RS_GEN_CACHE[degree]) {
      return RS_GEN_CACHE[degree];
    }
    var poly = new Uint8Array([1]);
    for (var i = 0; i < degree; i += 1) {
      var next = new Uint8Array(poly.length + 1);
      var factor = GF_EXP[i];
      for (var j = 0; j < poly.length; j += 1) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], factor);
      }
      poly = next;
    }
    RS_GEN_CACHE[degree] = poly;
    return poly;
  }

  function computeRsRemainder(dataBytes, ecLen) {
    var gen = getRsGenerator(ecLen);
    var rem = new Uint8Array(ecLen);
    for (var i = 0; i < dataBytes.length; i += 1) {
      var factor = dataBytes[i] ^ rem[0];
      for (var k = 0; k < ecLen - 1; k += 1) {
        rem[k] = rem[k + 1];
      }
      rem[ecLen - 1] = 0;
      if (factor !== 0) {
        for (var j = 0; j < ecLen; j += 1) {
          rem[j] ^= gfMul(gen[j + 1], factor);
        }
      }
    }
    return rem;
  }

  function toUtf8Bytes(text) {
    if (typeof text !== 'string') {
      throw new TypeError('QR payload must be a string');
    }
    if (text.length === 0) {
      throw new RangeError('QR payload must not be empty');
    }
    if (typeof TextEncoder === 'function') {
      return new TextEncoder().encode(text);
    }
    var out = [];
    for (var i = 0; i < text.length; i += 1) {
      var code = text.charCodeAt(i);
      if (code >= 0xd800 && code <= 0xdbff && i + 1 < text.length) {
        var next = text.charCodeAt(i + 1);
        if (next >= 0xdc00 && next <= 0xdfff) {
          code = ((code - 0xd800) << 10) + (next - 0xdc00) + 0x10000;
          i += 1;
        }
      }
      if (code <= 0x7f) {
        out.push(code);
      } else if (code <= 0x7ff) {
        out.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
      } else if (code <= 0xffff) {
        out.push(
          0xe0 | (code >> 12),
          0x80 | ((code >> 6) & 0x3f),
          0x80 | (code & 0x3f)
        );
      } else {
        out.push(
          0xf0 | (code >> 18),
          0x80 | ((code >> 12) & 0x3f),
          0x80 | ((code >> 6) & 0x3f),
          0x80 | (code & 0x3f)
        );
      }
    }
    return new Uint8Array(out);
  }

  function selectVersionSpec(byteLength) {
    for (var v = 1; v <= MAX_VERSION; v += 1) {
      if (byteLength <= VERSION_SPECS[v].maxBytes) {
        return VERSION_SPECS[v];
      }
    }
    throw new RangeError(
      'QR payload exceeds Version ' +
        MAX_VERSION +
        ' Level M capacity (' +
        MAX_BYTES +
        ' bytes)'
    );
  }

  function buildDataCodewords(bytes, spec) {
    var bits = [];
    function pushBits(value, count) {
      for (var i = count - 1; i >= 0; i -= 1) {
        bits.push((value >> i) & 1);
      }
    }

    // Mode indicator: Byte mode = 0100 (4 bits)
    pushBits(0x4, 4);
    // Character count indicator: 8 bits for Versions 1-9 in Byte mode
    pushBits(bytes.length, 8);
    // Payload bytes
    for (var i = 0; i < bytes.length; i += 1) {
      pushBits(bytes[i], 8);
    }

    var capacityBits = spec.dataCodewords * 8;
    // Terminator (up to 4 zero bits)
    var termLen = Math.min(4, capacityBits - bits.length);
    for (var t = 0; t < termLen; t += 1) {
      bits.push(0);
    }
    // Pad to byte boundary
    while (bits.length % 8 !== 0) {
      bits.push(0);
    }

    var codewords = new Uint8Array(spec.dataCodewords);
    var byteIdx = 0;
    for (var b = 0; b < bits.length; b += 8) {
      var val = 0;
      for (var k = 0; k < 8; k += 1) {
        val = (val << 1) | bits[b + k];
      }
      codewords[byteIdx] = val;
      byteIdx += 1;
    }

    // Alternate pad codewords 0xEC and 0x11
    var padToggle = 0;
    while (byteIdx < spec.dataCodewords) {
      codewords[byteIdx] = padToggle === 0 ? 0xec : 0x11;
      padToggle ^= 1;
      byteIdx += 1;
    }
    return codewords;
  }

  function buildFinalBitStream(dataCodewords, spec) {
    var dataBlocks = [];
    var ecBlocks = [];
    for (var b = 0; b < spec.blocks; b += 1) {
      var start = b * spec.dataPerBlock;
      var blockData = dataCodewords.slice(start, start + spec.dataPerBlock);
      var blockEc = computeRsRemainder(blockData, spec.ecPerBlock);
      dataBlocks.push(blockData);
      ecBlocks.push(blockEc);
    }

    var interleaved = new Uint8Array(spec.totalCodewords);
    var outIdx = 0;
    for (var i = 0; i < spec.dataPerBlock; i += 1) {
      for (var db = 0; db < spec.blocks; db += 1) {
        interleaved[outIdx] = dataBlocks[db][i];
        outIdx += 1;
      }
    }
    for (var e = 0; e < spec.ecPerBlock; e += 1) {
      for (var eb = 0; eb < spec.blocks; eb += 1) {
        interleaved[outIdx] = ecBlocks[eb][e];
        outIdx += 1;
      }
    }

    var totalBits = spec.totalCodewords * 8 + spec.remainderBits;
    var stream = new Uint8Array(totalBits);
    var bitPos = 0;
    for (var c = 0; c < interleaved.length; c += 1) {
      var cw = interleaved[c];
      for (var bit = 7; bit >= 0; bit -= 1) {
        stream[bitPos] = (cw >> bit) & 1;
        bitPos += 1;
      }
    }
    return stream;
  }

  function computeFormatBits(maskPattern) {
    var data5 = ((EC_FORMAT_BITS & 0x3) << 3) | (maskPattern & 0x7);
    var rem = data5 << 10;
    for (var i = 14; i >= 10; i -= 1) {
      if ((rem >> i) & 1) {
        rem ^= FORMAT_POLY << (i - 10);
      }
    }
    return ((data5 << 10) | rem) ^ FORMAT_MASK;
  }

  function createBaseMatrix(spec) {
    var size = spec.size;
    var modules = new Uint8Array(size * size);
    var isFunction = new Uint8Array(size * size);

    function setFunc(row, col, dark) {
      var idx = row * size + col;
      modules[idx] = dark ? 1 : 0;
      isFunction[idx] = 1;
    }

    function placeFinder(topRow, leftCol) {
      for (var dr = -1; dr <= 7; dr += 1) {
        var r = topRow + dr;
        if (r < 0 || r >= size) {
          continue;
        }
        for (var dc = -1; dc <= 7; dc += 1) {
          var c = leftCol + dc;
          if (c < 0 || c >= size) {
            continue;
          }
          var inBox = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          var dist = Math.max(Math.abs(dr - 3), Math.abs(dc - 3));
          var dark = inBox && (dist === 3 || dist <= 1);
          setFunc(r, c, dark);
        }
      }
    }

    placeFinder(0, 0);
    placeFinder(0, size - 7);
    placeFinder(size - 7, 0);

    // Timing patterns
    for (var t = 8; t < size - 8; t += 1) {
      setFunc(6, t, t % 2 === 0);
      setFunc(t, 6, t % 2 === 0);
    }

    // Alignment patterns
    var centers = spec.alignments;
    for (var ai = 0; ai < centers.length; ai += 1) {
      for (var aj = 0; aj < centers.length; aj += 1) {
        var cr = centers[ai];
        var cc = centers[aj];
        if (
          (ai === 0 && aj === 0) ||
          (ai === 0 && aj === centers.length - 1) ||
          (ai === centers.length - 1 && aj === 0)
        ) {
          continue;
        }
        for (var dr = -2; dr <= 2; dr += 1) {
          for (var dc = -2; dc <= 2; dc += 1) {
            var dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
            setFunc(cr + dr, cc + dc, dark);
          }
        }
      }
    }

    // Reserve format information areas and set fixed dark module
    for (var f = 0; f <= 8; f += 1) {
      if (f !== 6) {
        setFunc(8, f, false);
        setFunc(f, 8, false);
      }
    }
    for (var f2 = 0; f2 < 8; f2 += 1) {
      setFunc(8, size - 1 - f2, false);
    }
    for (var f3 = 0; f3 < 7; f3 += 1) {
      setFunc(size - 1 - f3, 8, false);
    }
    // Dark module at (4 * version + 9, 8)
    setFunc(size - 8, 8, true);

    return { modules: modules, isFunction: isFunction };
  }

  function placeDataBits(modules, isFunction, size, bitStream) {
    var bitIdx = 0;
    var upward = true;
    for (var rightCol = size - 1; rightCol >= 1; rightCol -= 2) {
      if (rightCol === 6) {
        rightCol = 5;
      }
      for (var step = 0; step < size; step += 1) {
        var row = upward ? size - 1 - step : step;
        for (var offset = 0; offset < 2; offset += 1) {
          var col = rightCol - offset;
          var idx = row * size + col;
          if (!isFunction[idx]) {
            modules[idx] = bitIdx < bitStream.length ? bitStream[bitIdx] : 0;
            bitIdx += 1;
          }
        }
      }
      upward = !upward;
    }
  }

  function writeFormatBits(modules, size, formatBits) {
    function bitAt(pos) {
      return (formatBits >> pos) & 1;
    }

    // Copy 1: around top-left finder
    var tlCols = [0, 1, 2, 3, 4, 5, 7, 8];
    for (var i = 0; i < tlCols.length; i += 1) {
      modules[8 * size + tlCols[i]] = bitAt(14 - i);
    }
    var tlRows = [7, 5, 4, 3, 2, 1, 0];
    for (var j = 0; j < tlRows.length; j += 1) {
      modules[tlRows[j] * size + 8] = bitAt(6 - j);
    }

    // Copy 2: bottom-left vertical (bits 14..8) and top-right horizontal (bits 7..0)
    for (var k = 0; k < 7; k += 1) {
      modules[(size - 1 - k) * size + 8] = bitAt(14 - k);
    }
    for (var m = 0; m < 8; m += 1) {
      modules[8 * size + (size - 8 + m)] = bitAt(7 - m);
    }
  }

  function maskCondition(mask, row, col) {
    switch (mask) {
      case 0:
        return (row + col) % 2 === 0;
      case 1:
        return row % 2 === 0;
      case 2:
        return col % 3 === 0;
      case 3:
        return (row + col) % 3 === 0;
      case 4:
        return (Math.floor(row / 2) + Math.floor(col / 3)) % 2 === 0;
      case 5:
        return ((row * col) % 2) + ((row * col) % 3) === 0;
      case 6:
        return (((row * col) % 2) + ((row * col) % 3)) % 2 === 0;
      case 7:
        return (((row + col) % 2) + ((row * col) % 3)) % 2 === 0;
      default:
        return false;
    }
  }

  function applyMask(baseModules, isFunction, size, mask) {
    var out = new Uint8Array(baseModules);
    for (var r = 0; r < size; r += 1) {
      for (var c = 0; c < size; c += 1) {
        var idx = r * size + c;
        if (!isFunction[idx] && maskCondition(mask, r, c)) {
          out[idx] ^= 1;
        }
      }
    }
    writeFormatBits(out, size, computeFormatBits(mask));
    return out;
  }

  var FINDER_LIKE_A = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0];
  var FINDER_LIKE_B = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1];

  function matchesPattern(line, offset, pattern) {
    for (var i = 0; i < 11; i += 1) {
      if (line[offset + i] !== pattern[i]) {
        return false;
      }
    }
    return true;
  }

  function scorePenalty(modules, size) {
    var penalty = 0;
    var rowLine = new Uint8Array(size);
    var colLine = new Uint8Array(size);
    var darkCount = 0;

    // Rule 1 (runs >= 5) and Rule 3 (finder-like patterns) for rows and columns
    for (var i = 0; i < size; i += 1) {
      for (var j = 0; j < size; j += 1) {
        var rv = modules[i * size + j];
        rowLine[j] = rv;
        colLine[j] = modules[j * size + i];
        darkCount += rv;
      }

      var rRun = 1;
      var cRun = 1;
      for (var k = 1; k < size; k += 1) {
        if (rowLine[k] === rowLine[k - 1]) {
          rRun += 1;
        } else {
          if (rRun >= 5) {
            penalty += 3 + (rRun - 5);
          }
          rRun = 1;
        }
        if (colLine[k] === colLine[k - 1]) {
          cRun += 1;
        } else {
          if (cRun >= 5) {
            penalty += 3 + (cRun - 5);
          }
          cRun = 1;
        }
      }
      if (rRun >= 5) {
        penalty += 3 + (rRun - 5);
      }
      if (cRun >= 5) {
        penalty += 3 + (cRun - 5);
      }

      for (var p = 0; p <= size - 11; p += 1) {
        if (
          matchesPattern(rowLine, p, FINDER_LIKE_A) ||
          matchesPattern(rowLine, p, FINDER_LIKE_B)
        ) {
          penalty += 40;
        }
        if (
          matchesPattern(colLine, p, FINDER_LIKE_A) ||
          matchesPattern(colLine, p, FINDER_LIKE_B)
        ) {
          penalty += 40;
        }
      }
    }

    // Rule 2: 2x2 blocks of identical color
    for (var r = 0; r < size - 1; r += 1) {
      var rowOff = r * size;
      var nextOff = (r + 1) * size;
      for (var c = 0; c < size - 1; c += 1) {
        var v = modules[rowOff + c];
        if (
          v === modules[rowOff + c + 1] &&
          v === modules[nextOff + c] &&
          v === modules[nextOff + c + 1]
        ) {
          penalty += 3;
        }
      }
    }

    // Rule 4: dark module balance around 50%
    var total = size * size;
    var kBalance = Math.floor(Math.abs(darkCount * 20 - total * 10) / total);
    penalty += kBalance * 10;

    return penalty;
  }

  function encode(text) {
    var bytes = toUtf8Bytes(text);
    var spec = selectVersionSpec(bytes.length);
    var dataCodewords = buildDataCodewords(bytes, spec);
    var bitStream = buildFinalBitStream(dataCodewords, spec);
    var base = createBaseMatrix(spec);
    placeDataBits(base.modules, base.isFunction, spec.size, bitStream);

    var bestMask = 0;
    var bestScore = Infinity;
    var bestModules = null;

    for (var m = 0; m < 8; m += 1) {
      var candidate = applyMask(base.modules, base.isFunction, spec.size, m);
      var score = scorePenalty(candidate, spec.size);
      if (score < bestScore) {
        bestScore = score;
        bestMask = m;
        bestModules = candidate;
      }
    }

    var rows = [];
    for (var r = 0; r < spec.size; r += 1) {
      var row = [];
      for (var c = 0; c < spec.size; c += 1) {
        row.push(bestModules[r * spec.size + c] === 1);
      }
      rows.push(Object.freeze(row));
    }

    return Object.freeze({
      version: spec.version,
      size: spec.size,
      ecLevel: EC_LEVEL,
      mask: bestMask,
      quietZone: MIN_QUIET_ZONE,
      byteLength: bytes.length,
      modules: Object.freeze(rows),
    });
  }

  function buildPathData(qr, quietZone) {
    var parts = [];
    for (var r = 0; r < qr.size; r += 1) {
      var row = qr.modules[r];
      var c = 0;
      while (c < qr.size) {
        if (!row[c]) {
          c += 1;
          continue;
        }
        var start = c;
        while (c < qr.size && row[c]) {
          c += 1;
        }
        var span = c - start;
        parts.push(
          'M' +
            (start + quietZone) +
            ' ' +
            (r + quietZone) +
            'h' +
            span +
            'v1h-' +
            span +
            'z'
        );
      }
    }
    return parts.join('');
  }

  function sanitizeQuietZone(options) {
    if (
      options &&
      typeof options.quietZone === 'number' &&
      Number.isInteger(options.quietZone) &&
      options.quietZone >= MIN_QUIET_ZONE
    ) {
      return options.quietZone;
    }
    return MIN_QUIET_ZONE;
  }

  function renderSvg(text, options) {
    var opts = options || {};
    var doc = opts.document || (typeof document !== 'undefined' ? document : null);
    if (!doc || typeof doc.createElementNS !== 'function') {
      throw new Error('SVG rendering requires a DOM document');
    }
    var qr = encode(text);
    var quietZone = sanitizeQuietZone(opts);
    var total = qr.size + quietZone * 2;
    var darkColor = typeof opts.darkColor === 'string' && /^#[0-9a-fA-F]{3,6}$/.test(opts.darkColor)
      ? opts.darkColor
      : '#000000';
    var lightColor = typeof opts.lightColor === 'string' && /^#[0-9a-fA-F]{3,6}$/.test(opts.lightColor)
      ? opts.lightColor
      : '#ffffff';

    var svg = doc.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + total + ' ' + total);
    svg.setAttribute('shape-rendering', 'crispEdges');
    svg.setAttribute('role', 'img');
    svg.setAttribute('focusable', 'false');
    svg.setAttribute(
      'aria-label',
      typeof opts.label === 'string' && opts.label.trim()
        ? opts.label.trim()
        : 'QR code for ' + text
    );
    if (typeof opts.className === 'string' && opts.className.trim()) {
      svg.setAttribute('class', opts.className.trim());
    }
    svg.setAttribute('data-qr-version', String(qr.version));
    svg.setAttribute('data-qr-ec', qr.ecLevel);
    svg.setAttribute('data-qr-size', String(qr.size));
    svg.setAttribute('data-qr-mask', String(qr.mask));
    svg.setAttribute('data-qr-quiet-zone', String(quietZone));

    var bg = doc.createElementNS(SVG_NS, 'rect');
    bg.setAttribute('x', '0');
    bg.setAttribute('y', '0');
    bg.setAttribute('width', String(total));
    bg.setAttribute('height', String(total));
    bg.setAttribute('fill', lightColor);
    svg.appendChild(bg);

    var path = doc.createElementNS(SVG_NS, 'path');
    path.setAttribute('fill', darkColor);
    path.setAttribute('d', buildPathData(qr, quietZone));
    svg.appendChild(path);

    return svg;
  }

  function renderCanvas(canvasEl, text, options) {
    if (!canvasEl || typeof canvasEl.getContext !== 'function') {
      throw new TypeError('renderCanvas requires a canvas element');
    }
    var opts = options || {};
    var qr = encode(text);
    var quietZone = sanitizeQuietZone(opts);
    var scale =
      typeof opts.scale === 'number' && Number.isInteger(opts.scale) && opts.scale >= 1
        ? opts.scale
        : 6;
    var total = qr.size + quietZone * 2;
    canvasEl.width = total * scale;
    canvasEl.height = total * scale;

    var ctx = canvasEl.getContext('2d');
    if (!ctx) {
      throw new Error('Could not acquire 2D canvas context');
    }
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvasEl.width, canvasEl.height);
    ctx.fillStyle = '#000000';

    for (var r = 0; r < qr.size; r += 1) {
      var row = qr.modules[r];
      for (var c = 0; c < qr.size; c += 1) {
        if (row[c]) {
          ctx.fillRect(
            (c + quietZone) * scale,
            (r + quietZone) * scale,
            scale,
            scale
          );
        }
      }
    }
    return qr;
  }

  var api = Object.freeze({
    EC_LEVEL: EC_LEVEL,
    MIN_QUIET_ZONE: MIN_QUIET_ZONE,
    MAX_VERSION: MAX_VERSION,
    MAX_BYTES: MAX_BYTES,
    VERSION_SPECS: VERSION_SPECS,
    encode: encode,
    renderSvg: renderSvg,
    renderCanvas: renderCanvas,
  });

  if (root) {
    root.IDGAFQR = api;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
