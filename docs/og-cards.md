# Open Graph Social Preview Cards

Issue: `ChiefGyk3D/thisisnotanairport.com#19` (paired with reply routes in `#18`).

## Overview

Every route on `thisisnotanairport.com` ships a static `1200x630` PNG Open Graph social preview card under `public/og/<slug>.png` backed by a single canonical data file at `data/og-cards.json`.

Design and privacy invariants:

- **Static, zero-JS metadata:** Social crawlers receive distinct title, description, canonical URL, absolute `1200x630` PNG URL, and accessible alt text directly in the initial HTML.
- **No personal data:** Cards and metadata never include visitor names, handles, complaints, query parameters, or fragment state.
- **Offline deterministic generation:** `scripts/generate_og_cards.py` renders all 11 cards locally via Playwright Chromium with all HTTP/HTTPS requests aborted, embedding only repository assets (`public/tux.png`, `public/BarlowCondensed_700Bold.ttf`, `public/sky.svg`).
- **Clean PNG output:** All ancillary chunks (`eXIf`, `tEXt`, `zTXt`, `iTXt`, `tIME`, `pHYs`, `JUMD`, and color-profile bloat) are stripped, leaving only critical PNG chunks (`IHDR`, `IDAT`, `IEND`) compressed below 120 KiB per card.

## Reproducible Regeneration

From the repository root, using a Python environment with `playwright` and Chromium installed:

```sh
# Regenerate all 11 static 1200x630 PNG cards into public/og/
python3 scripts/generate_og_cards.py

# Regenerate a single card into a custom directory
python3 scripts/generate_og_cards.py --only default --output-dir /tmp/og-preview

# Verify manifest schema, dimensions, compact size, non-blank pixels, and stripped metadata
python3 scripts/generate_og_cards.py --check

# Also re-render into a temp directory and assert byte-for-byte determinism
python3 scripts/generate_og_cards.py --check --verify-render
```

## Canonical Routes and Card Specs

Target dimensions: `1200 x 630` px (`image/png`, 8-bit RGB, `< 120 KiB` per file).

| Slug | Path | Flight | Destination (Board / Full) | Gate | Status | OG Image |
| --- | --- | --- | --- | --- | --- | --- |
| `default` | `/` | `STFU 69` | `FUCK OFF` / Fuck Off | `F69` | `FINAL CALL` | `https://thisisnotanairport.com/og/default.png` |
| `unfollow` | `/unfollow` | `UNF 001` | `YOUR BIG EXIT` / Your Big Exit | `BYE` | `NO APPLAUSE` | `https://thisisnotanairport.com/og/unfollow.png` |
| `fuckoff` | `/fuckoff` | `STFU 69` | `FUCK OFF` / Fuck Off | `F69` | `FINAL CALL` | `https://thisisnotanairport.com/og/fuckoff.png` |
| `nobodyasked` | `/nobodyasked` | `BYE 420` | `NOBODY ASKED` / Nobody Asked | `B12` | `BOARDING` | `https://thisisnotanairport.com/og/nobodyasked.png` |
| `cope` | `/cope` | `COPE 001` | `ACCEPTANCE` / Acceptance | `D08` | `SEETHING` | `https://thisisnotanairport.com/og/cope.png` |
| `skillissue` | `/skillissue` | `GIT 600` | `READ THE DOCS` / Read The Docs | `M01` | `SKILL ISSUE` | `https://thisisnotanairport.com/og/skillissue.png` |
| `touchgrass` | `/touchgrass` | `GRAS 101` | `OUTSIDE` / Outside | `G01` | `TOUCH GRASS` | `https://thisisnotanairport.com/og/touchgrass.png` |
| `actually` | `/actually` | `ACK 400` | `THE REPLIES` / The Replies | `U01` | `PEDANTIC` | `https://thisisnotanairport.com/og/actually.png` |
| `archbtw` | `/archbtw` | `BTW 001` | `THE ARCH WIKI` / The Arch Wiki | `A77` | `PACMAN -SYU` | `https://thisisnotanairport.com/og/archbtw.png` |
| `ai` | `/ai` | `AI  999` | `AI INCOMPETENCE` / Artificial Incompetence International | `GPU` | `HALLUCINATED` | `https://thisisnotanairport.com/og/ai.png` |
| `404` | `/404` | `IDGAF404` | `GATE NOT FOUND` / Gate Not Found | `404` | `NOT FOUND` | `https://thisisnotanairport.com/og/404.png` |

## Meta Tag Wiring for Homepage and `#18` Reply Routes

Each static entry page (homepage `public/index.html` for `default`, and static route pages for `/unfollow`, `/fuckoff`, `/nobodyasked`, `/cope`, `/skillissue`, `/touchgrass`, `/actually`, `/archbtw`, `/ai`, and `/404`) should emit the following `<head>` tags directly from the matching entry in `data/og-cards.json` without requiring JavaScript:

```html
<title>{{title}}</title>
<meta name="description" content="{{description}}">
<link rel="canonical" href="{{canonicalUrl}}">

<meta property="og:type" content="website">
<meta property="og:site_name" content="ChiefGyk3D International">
<meta property="og:title" content="{{title}}">
<meta property="og:description" content="{{description}}">
<meta property="og:url" content="{{canonicalUrl}}">
<meta property="og:image" content="{{ogImage}}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{{alt}}">

<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{{title}}">
<meta name="twitter:description" content="{{description}}">
<meta name="twitter:image" content="{{ogImage}}">
<meta name="twitter:image:alt" content="{{alt}}">
```

Notes for `#18` integration:

- Keep `og:image` and `twitter:image` as absolute HTTPS URLs (`https://thisisnotanairport.com/og/<slug>.png`) so crawlers on Bluesky, Discord, Mastodon, Slack, X, and iMessage fetch the card reliably.
- Keep `/404` as a deliberate scripted reply route while letting unrelated unknown paths return an HTTP 404.
- Do not populate OG metadata from URL query parameters or hash fragments.

## Asset Provenance

| Asset | Source | License | Author | Modification |
| --- | --- | --- | --- | --- |
| `public/og/*.png` (11 files) | Generated offline from `data/og-cards.json` via `scripts/generate_og_cards.py` | Code: Apache 2.0; Renegade Tux artwork excluded per `README.md`; Barlow Condensed under SIL OFL 1.1 | ChiefGyk3D | Deterministic 1200x630 PNG render; all EXIF/GPS/ancillary chunks stripped |
| `public/tux.png` | Approved repo mascot artwork | Separate ChiefGyk3D brand artwork (see `README.md`) | ChiefGyk3D | Referenced read-only during render |
| `public/BarlowCondensed_700Bold.ttf` | Repo font asset | SIL Open Font License 1.1 (`public/OFL.txt`) | Jeremy Tribby (Barlow) | Referenced read-only during render |
| `public/sky.svg` | Repo original terminal silhouette SVG | Apache 2.0 (`LICENSE`) | ChiefGyk3D | Referenced read-only during render |
