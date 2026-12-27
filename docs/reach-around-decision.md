# Decision Record: Keep `thisisnotanairport.com` Standalone (No Reach Around Integration)

- **Issue:** [ChiefGyk3D/thisisnotanairport.com#28](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/28)
- **Status:** Accepted (owner decision locked in on 2026-12-26)
- **Decision Owner:** ChiefGyk3D
- **Scope:** Phase 5 design decision only; zero code changes

## Decision

**Option A is selected:** Keep `thisisnotanairport.com` 100% standalone with **zero Reach Around tie-in** and **zero analytics or tracking by default**.

Specifically:

- Do not add any Reach Around link, widget, embed, script, or telemetry endpoint to `thisisnotanairport.com`.
- Keep the existing no-analytics, no-cookie, and no-third-party-request default intact.
- Because integration is rejected, do not open a follow-up implementation issue.

## Context

Phase 3 ([#18](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/18)) defines ten scripted static reply routes (`/unfollow`, `/fuckoff`, `/nobodyasked`, `/cope`, `/skillissue`, `/touchgrass`, `/actually`, `/archbtw`, `/ai`, and `/404`). Issue `#28` asked whether this site should stay completely unmeasured or add an explicitly opt-in Reach Around tie-in for aggregate static route counts.

The current site ships as pure static HTML, CSS, and vanilla JavaScript from `public/` (deployed to Cloudflare Pages with build command `exit 0` and usable by opening `public/index.html` directly). Its response headers in `public/_headers` enforce `Referrer-Policy: no-referrer` and `Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'`.

## Options Compared

| Dimension | Option A: No analytics / Standalone (Selected) | Option B: Opt-in aggregate counts for static route IDs (Rejected) |
| --- | --- | --- |
| **Value** | Preserves the pure comedy experience and keeps the privacy promise absolute ("No analytics, cookies, accounts, or third-party requests on page load"). | Would show rough relative popularity of the ten static routes from `#18`, biased toward visitors who choose to opt in. |
| **Consent UX** | None required. Zero banners, toggles, modals, or prompts before the board and **Proceed to Fuck Off**. | Requires an explicit opt-in control and privacy disclosure before any request fires, adding UI friction that competes with the opening punchline. |
| **Storage** | None. No database, KV namespace, logs, or external collector. | Requires a server-side aggregate store (such as a counter per static route ID and time bucket) plus an ingest endpoint. |
| **Retention** | None. Zero data collected means zero retention or deletion burden. | Requires a defined aggregate retention window, automated rollup or pruning, and verification that raw request metadata is discarded. |
| **Operating costs** | Zero incremental cost or maintenance beyond static Cloudflare Pages hosting. | Adds serverless/API hosting, abuse and bot rate-limiting, CSP maintenance, endpoint monitoring, and ongoing operational overhead. |
| **Privacy and security posture** | Strictly same-origin static boundary (`default-src 'self'`, `no-referrer`). Zero outbound calls and zero shared trust boundary with external services. | Introduces outbound network calls (requiring CSP relaxation or a same-origin proxy function), new abuse surface, and cross-project coupling. |

## Rationale

1. **Instant two-second punchline:** The core product rule in `ANTIGRAVITY.md` is that the first screen must land the joke within two seconds with no intro, signup, sound, or forced check-in. Consent prompts, promotional tie-ins, or cross-product chrome dilute the joke.
2. **Zero-analytics, no-tracker privacy posture:** `README.md` commits to zero analytics, cookies, accounts, or third-party requests on page load. Keeping the site strictly unmeasured guarantees that statement stays unconditionally true without fine print.
3. **Clean static Cloudflare Pages boundary:** Staying 100% static keeps deployment trivial (`exit 0` build, `public/` output), preserves offline direct-file usage (`public/index.html`), and keeps `public/_headers` locked to `default-src 'self'` with zero backend functions or databases.
4. **Zero coupling between projects:** Keeping `thisisnotanairport.com` independent from Reach Around avoids runtime dependencies, cross-origin trust changes, and maintenance coupling between a public comedy site and another product.

## Data Exclusions and No-Network Default

Whether the site stays standalone or this decision is ever reconsidered, the following boundaries are mandatory:

- **Excluded data:** Free text, nicknames, complaints, any identifier tied to a visitor (cookies, local tracking IDs, session IDs, fingerprints, IP hashes), and reward data must never be transmitted or collected.
- **No-network default for optional features:** Optional experiences stay strictly local and offline-capable by default. Audio assets load locally on demand, check-in state lives only in memory and resets on request, the complaint desk runs locally and discards submitted text, and Frequent Fucker rewards use local counters and flags only.

## Revisit Triggers

This decision stays closed unless all of the following conditions are met:

1. **Explicit owner decision:** The owner explicitly approves reopening this decision in a new decision record and opens a dedicated implementation issue.
2. **Opt-in static link only:** Any future Reach Around tie-in is limited to an explicit, user-initiated static link (or, if counts are ever reconsidered, strictly opt-in aggregate counts for static route IDs only). No default-on telemetry, widgets, embeds, or third-party scripts.
3. **Privacy review before implementation:** A completed privacy review documents the exact user-facing privacy copy, consent UX, enforcement of the data exclusions above, `public/_headers` CSP impact, storage/retention/cost limits, and end-to-end verification steps before any code ships.
