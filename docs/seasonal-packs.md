# Seasonal Flight Packs (`IDGAFSeasonal`)

Standalone seasonal schedule packs for ChiefGyk3D International (issue `#27`).

## Source and Runtime

- Canonical data: `data/seasonal.json`
- Generated runtime module: `public/seasonal.js` (exposes frozen `window.IDGAFSeasonal`)
- Validator and generator: `scripts/validate_seasonal.py`

Run `python3 scripts/validate_seasonal.py --write` after editing `data/seasonal.json`, and verify with `python3 scripts/validate_seasonal.py --check`.

## Pack Catalog and Date Boundaries

All date-driven windows are **inclusive** on both start and end calendar dates (`startMonth/startDay` through `endMonth/endDay`).

| Pack ID | Theme | Activation | Local Date Window (Inclusive) | Flights |
| --- | --- | --- | --- | --- |
| `oy-vey-promised-lan` | Oy Vey Airways: Promised LAN and Chinese-food Christmas Eve special | `date` | Dec 24 - Dec 26 | 6 |
| `festivus-spiritually-bankrupt` | Festivus grievances and Spiritually Bankrupt Airlines | `date` | Dec 22 - Dec 24 | 6 |
| `new-year-dev-null` | New Year diversions to `/dev/null` (wraps across Dec 31 -> Jan 1) | `date` | Dec 29 - Jan 3 | 6 |
| `leap-day-limbo` | Leap Day Limbo (leap years only: 2024, 2028, ...) | `date` | Feb 29 - Feb 29 | 6 |
| `april-fools-diversions` | April Fools reroute to `/dev/null` | `date` | Apr 1 - Apr 1 | 6 |
| `dev-null-overflow` | `/dev/null` Overflow Charter | `opt-in` | Manual opt-in / preview only | 6 |

Notes on boundaries:
- On **Dec 24**, both `oy-vey-promised-lan` and `festivus-spiritually-bankrupt` are active and append cleanly as two complete 6-row pages.
- On **Dec 29 - Jan 3**, `new-year-dev-null` wraps cleanly across the year boundary from Dec 31 (`1231`) to Jan 1 (`101`) and returns to the base schedule on **Jan 4**.
- On **Feb 29**, `leap-day-limbo` activates only on real leap years (`2024-02-29`, `2028-02-29`). In non-leap years it never activates, and on **Mar 1** the board returns predictably to the base schedule.

## Local Time Policy

- All date windows evaluate against the visitor's **local calendar date** (`Date.prototype.getMonth() + 1` and `Date.prototype.getDate()`), matching the visitor's local clock on the split-flap board.
- ISO date-only strings (`YYYY-MM-DD`, such as `"2026-12-24"` or `"2024-02-29"`) are parsed as **local calendar dates** rather than UTC midnight so visitors west of UTC never experience an off-by-one day shift.
- Invalid calendar dates (such as `"2025-02-29"`) fail closed and return no active automatic packs, keeping the base 48-flight schedule running uninterrupted.

## Opening Page, Permanent IDs, and Predictable Return

- `mergeSchedule(baseDepartures, date, options)` **always preserves the original opening 6-row page intact at indices `0-5`** (along with the rest of `baseDepartures`), appending active 6-row seasonal packs after the base timetable.
- Outside every active date window (or when `disableAuto: true` / `?seasonal=off`), `mergeSchedule` returns a copy of `baseDepartures` with zero seasonal rows appended.
- Every seasonal flight keeps a permanent lowercase ASCII slug `id` that never collides with the 48 base flight IDs.
- `findFlightById(id, baseFlights)` resolves every seasonal flight **year-round**, even when its pack is out-of-season or opt-in, so shared boarding-pass links remain valid on any day of the year.

## Manual Preview and Opt-In Controls

Callers can preview or opt into packs programmatically or via URL query parameters parsed by `IDGAFSeasonal.resolvePreviewOptions(searchString)`:

- `?seasonal=off` (or `none`): disables automatic date-driven packs for an immediate return to the base schedule.
- `?seasonal=oy-vey-promised-lan` (comma-separated pack IDs): isolates only the named pack(s) for manual preview.
- `?seasonalPack=leap-day-limbo`: alias for isolated pack preview.
- `?seasonalOptIn=dev-null-overflow`: adds opt-in pack(s) alongside any date-active packs.
- `?seasonalDate=2024-02-29`: previews date-driven activation as of a specific local `YYYY-MM-DD` date.

Unknown pack IDs and invalid dates are safely ignored. Zero network requests, cookies, or analytics are used over HTTP or `file://`.
