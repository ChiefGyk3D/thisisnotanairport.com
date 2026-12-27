// GENERATED FILE - DO NOT EDIT DIRECTLY.
// Source: data/seasonal.json
// Regenerate: python3 scripts/validate_seasonal.py --write
(function (root) {
  'use strict';

  const PAGE_SIZE = 6;
  const ISO_DATE_ONLY_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
  const RAW_DATA = {
    "version": 1,
    "packSize": 6,
    "timezonePolicy": "local",
    "packs": [
      {
        "id": "oy-vey-promised-lan",
        "name": "Oy Vey Airways: Promised LAN and Christmas Eve Special",
        "description": "Seasonal Oy Vey Airways charter featuring the Promised LAN and the Chinese-food Christmas Eve special.",
        "activation": "date",
        "window": {
          "startMonth": 12,
          "startDay": 24,
          "endMonth": 12,
          "endDay": 26
        },
        "flights": [
          {
            "id": "oy-613-promised-lan-express",
            "airline": "Oy Vey Airways",
            "flight": "OY  613",
            "dest": "PROMISED LAN",
            "gate": "LAN",
            "status": "DHCP LEASED",
            "fullDest": "The Promised LAN",
            "fullStatus": "DHCP Leased",
            "note": "Seasonal Oy Vey Airways trunk to the Promised LAN with zero packet guilt."
          },
          {
            "id": "oy-1224-chinese-takeout",
            "airline": "Oy Vey Airways",
            "flight": "OY 1224",
            "dest": "CHINESE TAKEOUT",
            "gate": "WOK",
            "status": "EXTRA SAUCE",
            "fullDest": "Chinese-Food Christmas Eve Special",
            "fullStatus": "Extra Sauce",
            "note": "Annual Christmas Eve dinner service to General Tso Terminal with hot mustard."
          },
          {
            "id": "oy-008-eight-crazy-hops",
            "airline": "Oy Vey Airways",
            "flight": "OY  008",
            "dest": "EIGHT MORE HOPS",
            "gate": "OIL",
            "status": "STILL LIT",
            "fullDest": "Eight More Network Hops",
            "fullStatus": "Still Lit",
            "note": "Fuel was only supposed to last one layover, yet the router stayed up eight nights."
          },
          {
            "id": "oy-025-movie-matinee",
            "airline": "Oy Vey Airways",
            "flight": "OY  025",
            "dest": "FIRST MATINEE",
            "gate": "MOV",
            "status": "NO SPOILERS",
            "fullDest": "First Christmas Day Matinee",
            "fullStatus": "No Spoilers",
            "note": "Direct connection from lo mein to a quiet theater with nobody reading comments aloud."
          },
          {
            "id": "oy-360-guilt-trip-nonstop",
            "airline": "Oy Vey Airways",
            "flight": "OY  360",
            "dest": "MOTHER CALLING",
            "gate": "MOM",
            "status": "NO PRESSURE",
            "fullDest": "You Never Call Anymore",
            "fullStatus": "No Pressure",
            "note": "You could have called before announcing your departure, but fine, sit in the dark."
          },
          {
            "id": "oy-770-kosher-vlan",
            "airline": "Oy Vey Airways",
            "flight": "OY  770",
            "dest": "KOSHER VLAN",
            "gate": "V18",
            "status": "SEPARATED",
            "fullDest": "Kosher VLAN Separation",
            "fullStatus": "Separated",
            "note": "Milk packets and meat packets remain strictly isolated on separate trunks."
          }
        ]
      },
      {
        "id": "festivus-spiritually-bankrupt",
        "name": "Festivus Grievances and Spiritually Bankrupt Airlines",
        "description": "Annual Festivus grievance departures operated by Spiritually Bankrupt Airlines.",
        "activation": "date",
        "window": {
          "startMonth": 12,
          "startDay": 22,
          "endMonth": 12,
          "endDay": 24
        },
        "flights": [
          {
            "id": "fst-1223-airing-grievances",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "FST  23",
            "dest": "FESTIVUS POLE",
            "gate": "AIR",
            "status": "GRIEVANCES",
            "fullDest": "Festivus Grievance Flight",
            "fullStatus": "Airing of Grievances",
            "note": "Passengers have a lot of problems with these people, and gate AIR is listening."
          },
          {
            "id": "sba-001-feats-of-strength",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 001",
            "dest": "THE LIVING ROOM",
            "gate": "PIN",
            "status": "WRESTLE DAD",
            "fullDest": "Feats of Strength Arena",
            "fullStatus": "Wrestle the Head of Household",
            "note": "Boarding does not conclude until someone pins the gate agent."
          },
          {
            "id": "sba-402-moral-overdraft",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 402",
            "dest": "MORAL OVERDRAFT",
            "gate": "FEE",
            "status": "PAY FOR AIR",
            "fullDest": "Spiritually Bankrupt Airlines Hub",
            "fullStatus": "Pay for Cabin Air",
            "note": "Spiritually Bankrupt Airlines charges extra for breathing, dignity, and carry-on remorse."
          },
          {
            "id": "sba-099-basic-regret",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 099",
            "dest": "MIDDLE SEAT 39B",
            "gate": "B99",
            "status": "NO RECLINE",
            "fullDest": "Basic Regret Class Seat 39B",
            "fullStatus": "No Recline",
            "note": "Window shade costs twelve dollars and still only opens halfway."
          },
          {
            "id": "sba-500-human-fund",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 500",
            "dest": "THE HUMAN FUND",
            "gate": "TAX",
            "status": "MONEY FOR U",
            "fullDest": "The Human Fund Donation Desk",
            "fullStatus": "Money for People",
            "note": "A donation has been made in your name to our luggage fee surcharge."
          },
          {
            "id": "sba-999-holiday-spirit",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 999",
            "dest": "HOLIDAY SPIRIT",
            "gate": "Z00",
            "status": "REPOSSESSED",
            "fullDest": "Holiday Spirit",
            "fullStatus": "Repossessed",
            "note": "Spiritually Bankrupt Airlines sold your goodwill to a third-party broker."
          }
        ]
      },
      {
        "id": "new-year-dev-null",
        "name": "New Year Diversions to /dev/null",
        "description": "Year-boundary diversion pack sending recycled resolutions and farewell essays straight to /dev/null.",
        "activation": "date",
        "window": {
          "startMonth": 12,
          "startDay": 29,
          "endMonth": 1,
          "endDay": 3
        },
        "flights": [
          {
            "id": "null-000-dev-null-express",
            "airline": "IDGAF Airlines",
            "flight": "NULL 000",
            "dest": "/DEV/NULL",
            "gate": "NUL",
            "status": "DIVERTED",
            "fullDest": "/dev/null",
            "fullStatus": "Diverted",
            "note": "All unsolicited year-end hot takes have been diverted directly to /dev/null."
          },
          {
            "id": "null-202-new-year-gym",
            "airline": "IDGAF Airlines",
            "flight": "RES 101",
            "dest": "NEW YEARS GYM",
            "gate": "JAN",
            "status": "QUIT JAN 12",
            "fullDest": "New Year Gym Membership",
            "fullStatus": "Abandoned by January 12",
            "note": "Auto-renews monthly even though you stopped boarding after week two."
          },
          {
            "id": "null-312-midnight-countdown",
            "airline": "IDGAF Airlines",
            "flight": "NYE 000",
            "dest": "NEW ME SAME BS",
            "gate": "000",
            "status": "DIVERTED",
            "fullDest": "New Year, Same Bullshit",
            "fullStatus": "Diverted to /dev/null",
            "note": "Same passenger, same eight-paragraph exit speech, new calendar year."
          },
          {
            "id": "null-410-last-years-drama",
            "airline": "IDGAF Airlines",
            "flight": "BYE 365",
            "dest": "/DEV/NULL BAY 2",
            "gate": "BIT",
            "status": "BIT BUCKET",
            "fullDest": "/dev/null Terminal Bay 2",
            "fullStatus": "Sent to Bit Bucket",
            "note": "Baggage claim permanently redirected to the kernel bit bucket."
          },
          {
            "id": "null-503-hangover-recovery",
            "airline": "IDGAF Airlines",
            "flight": "HNG 001",
            "dest": "ELECTROLYTES",
            "gate": "H2O",
            "status": "DELAYED",
            "fullDest": "Electrolytes and Quiet",
            "fullStatus": "Delayed",
            "note": "Cabin lights dimmed to zero percent by unanimous crew request."
          },
          {
            "id": "null-999-unsubscribe-all",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 365",
            "dest": "UNSUBSCRIBE ALL",
            "gate": "EOF",
            "status": "DISCARDED",
            "fullDest": "Mass Unsubscribe to /dev/null",
            "fullStatus": "Discarded",
            "note": "Year-end farewell threads are redirected to /dev/null with zero bounce receipt."
          }
        ]
      },
      {
        "id": "leap-day-limbo",
        "name": "Leap Day Limbo",
        "description": "February 29 special pack that only boards during leap years and disappears on March 1.",
        "activation": "date",
        "window": {
          "startMonth": 2,
          "startDay": 29,
          "endMonth": 2,
          "endDay": 29
        },
        "flights": [
          {
            "id": "leap-229-bonus-day-void",
            "airline": "IDGAF Airlines",
            "flight": "LEAP 229",
            "dest": "/DEV/NULL FEB29",
            "gate": "229",
            "status": "EVERY 4 YRS",
            "fullDest": "February 29 Void",
            "fullStatus": "Every Four Years",
            "note": "Only departs when the calendar admits it forgot six hours a year."
          },
          {
            "id": "leap-004-calendar-bug",
            "airline": "IDGAF Airlines",
            "flight": "BUG 229",
            "dest": "DATE PARSER",
            "gate": "UTC",
            "status": "CRASHED",
            "fullDest": "Legacy Date Parser",
            "fullStatus": "Crashed",
            "note": "Half of enterprise billing just threw an unhandled exception."
          },
          {
            "id": "leap-028-payroll-glitch",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "PAY 229",
            "dest": "FREE WORK DAY",
            "gate": "HR9",
            "status": "UNPAID",
            "fullDest": "Salaried Extra Work Day",
            "fullStatus": "Unpaid",
            "note": "Spiritually Bankrupt Airlines thanks salaried staff for donating February 29."
          },
          {
            "id": "leap-400-gregorian-patch",
            "airline": "Oy Vey Airways",
            "flight": "OY  229",
            "dest": "LEAP MONTH",
            "gate": "ADR",
            "status": "ADAR TWO",
            "fullDest": "Second Month of Adar",
            "fullStatus": "Adar II",
            "note": "Oy Vey Airways laughs in lunisolar calendars that add an entire bonus month."
          },
          {
            "id": "leap-500-cron-job-drift",
            "airline": "IDGAF Airlines",
            "flight": "CRN 229",
            "dest": "CRON DAEMON",
            "gate": "SYS",
            "status": "SKIPPED",
            "fullDest": "Monthly Cron Job",
            "fullStatus": "Skipped",
            "note": "Scheduled for the 29th of every month; please check back in four years."
          },
          {
            "id": "leap-999-march-one-return",
            "airline": "IDGAF Airlines",
            "flight": "TMP 229",
            "dest": "MARCH ONE",
            "gate": "T04",
            "status": "ON TIME",
            "fullDest": "March First",
            "fullStatus": "On Time",
            "note": "Normal departure schedule resumes automatically at local midnight."
          }
        ]
      },
      {
        "id": "april-fools-diversions",
        "name": "April Fools Reroute to /dev/null",
        "description": "Single-day April 1 diversion pack routing corporate pranks directly to /dev/null.",
        "activation": "date",
        "window": {
          "startMonth": 4,
          "startDay": 1,
          "endMonth": 4,
          "endDay": 1
        },
        "flights": [
          {
            "id": "fools-401-dev-null-direct",
            "airline": "IDGAF Airlines",
            "flight": "FOOL 401",
            "dest": "/DEV/NULL",
            "gate": "401",
            "status": "NOT A JOKE",
            "fullDest": "Direct Diversion to /dev/null",
            "fullStatus": "Not a Joke",
            "note": "Corporate brand prank accounts are boarded first and diverted straight to /dev/null."
          },
          {
            "id": "fools-418-teapot-express",
            "airline": "IDGAF Airlines",
            "flight": "HTTP 418",
            "dest": "I AM A TEAPOT",
            "gate": "TEA",
            "status": "STEEPING",
            "fullDest": "HTTP 418 Teapot Terminal",
            "fullStatus": "Steeping",
            "note": "Refuses to brew coffee or entertain sincere April Fools press releases."
          },
          {
            "id": "fools-001-brand-prank",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 401",
            "dest": "FAKE PRODUCT",
            "gate": "PR1",
            "status": "CRINGE",
            "fullDest": "Fake Product Launch",
            "fullStatus": "Cringe",
            "note": "Spiritually Bankrupt Airlines announces a joke seat fee that accidentally stays enabled."
          },
          {
            "id": "fools-002-rfc-carrier",
            "airline": "IDGAF Airlines",
            "flight": "RFC 1149",
            "dest": "PIGEON CARRIER",
            "gate": "AVN",
            "status": "HIGH LATENCY",
            "fullDest": "IP Over Avian Carriers",
            "fullStatus": "High Latency",
            "note": "Packet loss increases sharply near airport breadcrumbs."
          },
          {
            "id": "fools-003-sudo-rm-rf",
            "airline": "IDGAF Airlines",
            "flight": "RM   401",
            "dest": "ROOT FILESYSTEM",
            "gate": "SU0",
            "status": "NO PRESERVE",
            "fullDest": "Root Filesystem Reroute",
            "fullStatus": "Permission Denied",
            "note": "Flight canceled by safety interlock before takeoff."
          },
          {
            "id": "fools-004-sincere-post",
            "airline": "IDGAF Airlines",
            "flight": "REAL 401",
            "dest": "REAL NEWS DAY",
            "gate": "SUS",
            "status": "DOUBTFUL",
            "fullDest": "Actual Announcement on April 1",
            "fullStatus": "Doubtful",
            "note": "Nobody believed your actual exit announcement today either."
          }
        ]
      },
      {
        "id": "dev-null-overflow",
        "name": "/dev/null Overflow Charter (Opt-In)",
        "description": "Opt-in year-round diversion pack that only appears when manually previewed or selected.",
        "activation": "opt-in",
        "window": null,
        "flights": [
          {
            "id": "null-100-bit-bucket",
            "airline": "IDGAF Airlines",
            "flight": "DEV 000",
            "dest": "/DEV/NULL",
            "gate": "N00",
            "status": "DISCARDED",
            "fullDest": "/dev/null Bit Bucket",
            "fullStatus": "Discarded",
            "note": "Opt-in overflow diversion for comments longer than the post they replied to."
          },
          {
            "id": "null-101-stdout-void",
            "airline": "IDGAF Airlines",
            "flight": "DEV 001",
            "dest": "SILENT REDIRECT",
            "gate": "N01",
            "status": "MUTED",
            "fullDest": "Silent Stdout Redirect",
            "fullStatus": "Muted",
            "note": "Stdout and stderr merged cleanly into permanent silence."
          },
          {
            "id": "null-102-black-hole-bgp",
            "airline": "IDGAF Airlines",
            "flight": "BGP 666",
            "dest": "NULL ROUTE",
            "gate": "AS0",
            "status": "BLACKHOLED",
            "fullDest": "BGP Null Route",
            "fullStatus": "Blackholed",
            "note": "Announced to every peer on earth with zero return path."
          },
          {
            "id": "null-103-oy-vey-backup",
            "airline": "Oy Vey Airways",
            "flight": "OY  404",
            "dest": "PROMISED LAN DR",
            "gate": "613",
            "status": "FAILOVER",
            "fullDest": "Promised LAN Disaster Recovery",
            "fullStatus": "Failover",
            "note": "Secondary Oy Vey Airways route when the primary uplink gets dramatic."
          },
          {
            "id": "null-104-spiritually-empty",
            "airline": "Spiritually Bankrupt Airlines",
            "flight": "SBA 404",
            "dest": "ZERO REFUNDS",
            "gate": "FEE",
            "status": "FINAL SALE",
            "fullDest": "Spiritually Bankrupt Refund Desk",
            "fullStatus": "Final Sale",
            "note": "Your complaint voucher expired six minutes before it was issued."
          },
          {
            "id": "null-105-return-to-base",
            "airline": "IDGAF Airlines",
            "flight": "BASE 001",
            "dest": "BASE SCHEDULE",
            "gate": "A01",
            "status": "RESTORED",
            "fullDest": "Predictable Return to Base Schedule",
            "fullStatus": "Restored",
            "note": "Disable seasonal preview at any time to return immediately to the 48-flight base timetable."
          }
        ]
      }
    ]
  };

  function deepFreeze(value) {
    if (value === null || typeof value !== 'object') {
      return value;
    }
    if (Array.isArray(value)) {
      for (let i = 0; i < value.length; i += 1) {
        deepFreeze(value[i]);
      }
      return Object.freeze(value);
    }
    const keys = Object.keys(value);
    for (let i = 0; i < keys.length; i += 1) {
      deepFreeze(value[keys[i]]);
    }
    return Object.freeze(value);
  }

  const PACKS = deepFreeze(
    RAW_DATA.packs.map((pack) => ({
      id: pack.id,
      name: pack.name,
      description: pack.description,
      activation: pack.activation,
      window: pack.window ? { ...pack.window } : null,
      flights: pack.flights.map((flight) => ({
        ...flight,
        seasonalPackId: pack.id,
      })),
    }))
  );

  const PACKS_BY_ID = Object.freeze(
    Object.fromEntries(PACKS.map((pack) => [pack.id, pack]))
  );

  const ALL_FLIGHTS = Object.freeze(
    PACKS.reduce((acc, pack) => acc.concat(pack.flights), [])
  );

  const FLIGHTS_BY_ID = Object.freeze(
    Object.fromEntries(ALL_FLIGHTS.map((flight) => [flight.id, flight]))
  );

  function hasOwn(obj, key) {
    return Boolean(obj) && Object.prototype.hasOwnProperty.call(obj, key);
  }

  function isValidCalendarDate(year, month, day) {
    if (
      !Number.isInteger(year) ||
      !Number.isInteger(month) ||
      !Number.isInteger(day) ||
      month < 1 ||
      month > 12 ||
      day < 1 ||
      day > 31
    ) {
      return false;
    }
    const probe = new Date(year, month - 1, day, 12, 0, 0, 0);
    return (
      probe.getFullYear() === year &&
      probe.getMonth() === month - 1 &&
      probe.getDate() === day
    );
  }

  function parseLocalDate(input) {
    if (input === undefined || input === null) {
      const now = new Date();
      return Object.freeze({
        year: now.getFullYear(),
        month: now.getMonth() + 1,
        day: now.getDate(),
      });
    }
    if (input instanceof Date) {
      if (Number.isNaN(input.getTime())) {
        return null;
      }
      return Object.freeze({
        year: input.getFullYear(),
        month: input.getMonth() + 1,
        day: input.getDate(),
      });
    }
    if (typeof input === 'string') {
      const trimmed = input.trim();
      const match = ISO_DATE_ONLY_RE.exec(trimmed);
      if (match) {
        const year = Number(match[1]);
        const month = Number(match[2]);
        const day = Number(match[3]);
        if (!isValidCalendarDate(year, month, day)) {
          return null;
        }
        return Object.freeze({ year, month, day });
      }
      const parsed = new Date(trimmed);
      if (Number.isNaN(parsed.getTime())) {
        return null;
      }
      return Object.freeze({
        year: parsed.getFullYear(),
        month: parsed.getMonth() + 1,
        day: parsed.getDate(),
      });
    }
    if (typeof input === 'number' && Number.isFinite(input)) {
      const parsed = new Date(input);
      if (Number.isNaN(parsed.getTime())) {
        return null;
      }
      return Object.freeze({
        year: parsed.getFullYear(),
        month: parsed.getMonth() + 1,
        day: parsed.getDate(),
      });
    }
    if (
      typeof input === 'object' &&
      Number.isInteger(input.year) &&
      Number.isInteger(input.month) &&
      Number.isInteger(input.day)
    ) {
      if (!isValidCalendarDate(input.year, input.month, input.day)) {
        return null;
      }
      return Object.freeze({
        year: input.year,
        month: input.month,
        day: input.day,
      });
    }
    return null;
  }

  function isWindowActive(win, parts) {
    if (!win || !parts) {
      return false;
    }
    const currentMd = parts.month * 100 + parts.day;
    const startMd = win.startMonth * 100 + win.startDay;
    const endMd = win.endMonth * 100 + win.endDay;
    if (startMd <= endMd) {
      return currentMd >= startMd && currentMd <= endMd;
    }
    return currentMd >= startMd || currentMd <= endMd;
  }

  function normalizePackIdSet(ids) {
    const set = new Set();
    if (!Array.isArray(ids)) {
      return set;
    }
    for (let i = 0; i < ids.length; i += 1) {
      const candidate = ids[i];
      if (typeof candidate === 'string' && hasOwn(PACKS_BY_ID, candidate)) {
        set.add(candidate);
      }
    }
    return set;
  }

  function getActivePacks(date, options) {
    const opts = options && typeof options === 'object' ? options : {};
    if (Array.isArray(opts.onlyPackIds)) {
      const allowed = normalizePackIdSet(opts.onlyPackIds);
      return PACKS.filter((pack) => allowed.has(pack.id));
    }

    const includeSet = normalizePackIdSet(opts.includePackIds);
    const disableAuto = Boolean(opts.disableAuto);
    const effectiveDate = opts.previewDate !== undefined ? opts.previewDate : date;
    const parts = disableAuto ? null : parseLocalDate(effectiveDate);

    const active = [];
    for (let i = 0; i < PACKS.length; i += 1) {
      const pack = PACKS[i];
      const autoActive =
        !disableAuto &&
        pack.activation === 'date' &&
        isWindowActive(pack.window, parts);
      if (autoActive || includeSet.has(pack.id)) {
        active.push(pack);
      }
    }
    return active;
  }

  function toBoardRow(flight) {
    return [flight.flight, flight.dest, flight.gate, flight.status];
  }

  function mergeSchedule(baseDepartures, date, options) {
    const base = Array.isArray(baseDepartures) ? baseDepartures.slice() : [];
    const activePacks = getActivePacks(date, options);
    if (activePacks.length === 0) {
      return base;
    }

    const legacyTupleMode = base.length > 0 && Array.isArray(base[0]);
    const existingIds = new Set();
    if (!legacyTupleMode) {
      for (let i = 0; i < base.length; i += 1) {
        const item = base[i];
        if (item && typeof item === 'object' && typeof item.id === 'string') {
          existingIds.add(item.id);
        }
      }
    }

    // Keep the entire base schedule (including opening page indices 0-5)
    // intact and append complete 6-row seasonal packs after it.
    const merged = base.slice();
    for (let i = 0; i < activePacks.length; i += 1) {
      const pack = activePacks[i];
      if (!legacyTupleMode) {
        const collides = pack.flights.some((flight) => existingIds.has(flight.id));
        if (collides) {
          continue;
        }
      }
      for (let j = 0; j < pack.flights.length; j += 1) {
        const flight = pack.flights[j];
        if (legacyTupleMode) {
          merged.push(toBoardRow(flight));
        } else {
          merged.push(flight);
          existingIds.add(flight.id);
        }
      }
    }
    return merged;
  }

  function findFlightById(id, baseFlights) {
    if (typeof id !== 'string' || id.length === 0) {
      return null;
    }
    if (hasOwn(FLIGHTS_BY_ID, id)) {
      return FLIGHTS_BY_ID[id];
    }
    if (Array.isArray(baseFlights)) {
      for (let i = 0; i < baseFlights.length; i += 1) {
        const entry = baseFlights[i];
        if (entry && typeof entry === 'object' && entry.id === id) {
          return entry;
        }
      }
      return null;
    }
    if (baseFlights && typeof baseFlights === 'object' && hasOwn(baseFlights, id)) {
      return baseFlights[id];
    }
    return null;
  }

  function getPackById(packId) {
    if (typeof packId !== 'string' || !hasOwn(PACKS_BY_ID, packId)) {
      return null;
    }
    return PACKS_BY_ID[packId];
  }

  function getPackForFlightId(flightId) {
    const flight = findFlightById(flightId);
    if (!flight || !hasOwn(PACKS_BY_ID, flight.seasonalPackId)) {
      return null;
    }
    return PACKS_BY_ID[flight.seasonalPackId];
  }

  function splitPackParam(raw) {
    if (typeof raw !== 'string') {
      return [];
    }
    return raw
      .split(',')
      .map((item) => item.trim().toLowerCase())
      .filter((item) => item.length > 0 && hasOwn(PACKS_BY_ID, item));
  }

  function resolvePreviewOptions(searchString) {
    const raw =
      typeof searchString === 'string'
        ? searchString
        : root && root.location && typeof root.location.search === 'string'
          ? root.location.search
          : '';
    const params = new URLSearchParams(raw.startsWith('?') ? raw.slice(1) : raw);
    const result = {};

    const seasonalParam = params.get('seasonal');
    if (seasonalParam !== null) {
      const normalized = seasonalParam.trim().toLowerCase();
      if (normalized === 'off' || normalized === 'none') {
        result.disableAuto = true;
      } else {
        const onlyIds = splitPackParam(normalized);
        if (onlyIds.length > 0) {
          result.onlyPackIds = onlyIds;
        }
      }
    }

    const packParam = params.get('seasonalPack');
    if (packParam !== null && !result.disableAuto) {
      const onlyIds = splitPackParam(packParam);
      if (onlyIds.length > 0) {
        result.onlyPackIds = onlyIds;
      }
    }

    const optInParam = params.get('seasonalOptIn');
    if (optInParam !== null) {
      const includeIds = splitPackParam(optInParam);
      if (includeIds.length > 0) {
        result.includePackIds = includeIds;
      }
    }

    const dateParam = params.get('seasonalDate');
    if (dateParam !== null) {
      const trimmedDate = dateParam.trim();
      if (ISO_DATE_ONLY_RE.test(trimmedDate) && parseLocalDate(trimmedDate)) {
        result.previewDate = trimmedDate;
      }
    }

    return Object.freeze(result);
  }

  const IDGAFSeasonal = Object.freeze({
    VERSION: RAW_DATA.version,
    PAGE_SIZE,
    TIMEZONE_POLICY: RAW_DATA.timezonePolicy,
    PACKS,
    PACKS_BY_ID,
    ALL_FLIGHTS,
    FLIGHTS_BY_ID,
    parseLocalDate,
    getActivePacks,
    mergeSchedule,
    findFlightById,
    getPackById,
    getPackForFlightId,
    resolvePreviewOptions,
  });

  if (root && typeof root === 'object') {
    root.IDGAFSeasonal = IDGAFSeasonal;
  }
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = IDGAFSeasonal;
  }
})(typeof window !== 'undefined' ? window : globalThis);
