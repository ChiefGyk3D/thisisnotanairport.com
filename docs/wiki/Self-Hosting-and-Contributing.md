# Self-Hosting and Contributing

To open an international airport, serve the contents of `public/`. Please keep the repository root, deployment tooling and any unresolved personal issues outside the document root.

## Zero-build static architecture

The terminal ships with its own scripts, styles, font, posters, audio and penguin. It makes zero third-party requests on load. The JSON in `data/` stays on the contributor side of the counter. Generators turn the schedules and PA catalog into static JavaScript, the reply routes into HTML and the social cards into PNGs. No runtime JSON fetch is required, so even `file://` works.

Preserve [public/_headers](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/_headers) on Pages. If your host ignores that file, configure these response headers for all paths.

```text
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'
```

## Running locally

From the [repository](https://github.com/ChiefGyk3D/thisisnotanairport.com) root, pick a departure point.

- **Offline**. Open `public/index.html` directly.
- **HTTP**. Run `python3 -m http.server 8080 --directory public` and open `http://localhost:8080/`.
- **Pages headers**. With Wrangler available, run `npx wrangler pages dev public`. Inspect the response headers at the local URL it prints. The Python file server does not apply Pages header rules.

## Forking, rebranding and Cloudflare Pages

Change `exitUrl` in [data/schedule.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/schedule.json) to your HTTPS destination and regenerate the schedule below. This sets `EXIT_URL` in [public/flights.js](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/flights.js). Otherwise **Exit terminal** delivers your passengers to [ChiefGyk3D](https://github.com/ChiefGyk3D). We have no interline agreement for their return.

For a rebrand, replace the artwork and review the canonical URLs, share links and preview cards before publishing. For a Pages build configuration, choose no framework, build command `exit 0` and output directory `public`.

This repository uses **Direct Upload**. The [deploy workflow](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/.github/workflows/deploy.yml) packages the validated files as `site`. With `DEPLOY_ENABLED` set to `true` on the default branch, the gate waits for **CI green** on the same commit. The deploy job checks the artifact again, obtains Cloudflare credentials through the GYST Doppler OIDC action with zero GitHub repository secrets and uploads with [Wrangler 4.156.0](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/deploy/package.json).

After upload, [smoke-site.sh](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/scripts/smoke-site.sh) checks the live responses, headers and SHA-256 hashes against the artifact. See [docs/deploy.md](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/docs/deploy.md) for project variables, credentials and release checks.

## Adding flights and editing canonical data

Edit the source that owns the change and include the regenerated output in the same pull request.

| Source | Dispatch instructions | Output under `public/` |
| --- | --- | --- |
| [schedule.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/schedule.json) | Add base departures in complete pages. Preserve published IDs. | `flights.js` |
| [arrivals.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/arrivals.json) | Use `origin` for inbound rows and edit the welcome-back tagline here. | `arrivals.js` |
| [seasonal.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/seasonal.json) | Group six flights per date-driven or opt-in pack. Keep IDs unique year-round. | `seasonal.js` |
| [reply-routes.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/reply-routes.json) | Set the route slug, schedule and fallback IDs, pass, PA association and transcript. | `<slug>/index.html` |
| [og-cards.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/og-cards.json) | Match each route’s URL, flight and metadata. Include the default terminal preview. | `og/*.png` |
| [announcements.json](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/announcements.json) | Maintain transcripts, pronunciation, playback rules and clip paths. | `announcements.js` and separately rendered `audio/` files |

### Clearance for a new departure

1. Add a multiple of six rows to `departures`. Give each row an `airline` and a unique, permanent `id` of at most 64 characters. Use lowercase ASCII letters and digits separated into groups by single hyphens, as in `stfu-69-fuck-off`. Changing an ID strands old boarding pass links.
2. Use printable uppercase ASCII for the four board fields. Count internal spaces and omit leading and trailing spaces. The board allows **8** characters for `flight`, **15** for `dest`, **3** for `gate` and **12** for `status`.
3. Put longer copy in `fullDest`, `fullStatus` or `note`. Use American English and no em dashes. The gate agent has already abbreviated the destination. Please allow them to keep the vowels.

### Regenerate and check for drift

Run the relevant group from the repository root. Use the environment below for browser rendering.

```sh
# Base departures
python3 scripts/build_schedule.py
python3 scripts/build_schedule.py --check
python3 scripts/validate_flights.py

# Arrivals and seasonal packs
python3 scripts/validate_arrivals.py --write
python3 scripts/validate_arrivals.py --check
python3 scripts/validate_seasonal.py --write
python3 scripts/validate_seasonal.py --check

# Scripted gates
python3 scripts/build_reply_routes.py --write
python3 scripts/build_reply_routes.py --check

# Social previews
python3 scripts/generate_og_cards.py
python3 scripts/generate_og_cards.py --check
python3 scripts/generate_og_cards.py --check --verify-render

# PA planning and catalog sync
python3 scripts/generate_pa_audio.py --dry-run
python3 scripts/generate_pa_audio.py --sync-catalog
```

The optional [card render check](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/docs/og-cards.md) compares a fresh Chromium render byte for byte. The PA dry run validates the plan and the sync writes the JavaScript catalog only. If the script changed, follow the [offline PA procedure](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/docs/pa-audio.md) to record the new words. The existing recording cannot read your diff.

## Testing, linting and CI/CD

Use Python 3.12 or 3.13 on Linux to match CI. Have Ruff on your path separately. The [test requirements](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/.github/requirements/test.txt) supply pytest and the [smoke requirements](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/.github/requirements/smoke.txt) supply Playwright.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r .github/requirements/test.txt
python -m pip install --require-hashes --no-deps -r .github/requirements/smoke.txt
python -m playwright install chromium
python test.py
pytest -q
ruff check .
ruff format --check .
scripts/check-site-artifact.sh public public/_headers
```

[ci.yml](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/.github/workflows/ci.yml) calls the pinned git-your-ship-together (GYST) workflows `python-ci.yml` and `security.yml`. The **CI green** gate combines their results. Deployment runs separately.

## Contributor conduct and licensing

Keep the joke about the situation. Leave real usernames out of it. Link the issue in your pull request and attach a screenshot for board changes. [The flight manifest](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Flight-Manifest-and-Reply-Routes) is available for checking connections.

- [Apache 2.0](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/LICENSE) covers the project code and synthesized four-note chime.
- Barlow Condensed travels under the [SIL Open Font License 1.1](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/OFL.txt).
- [Renegade Tux](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/tux.png) and the ChiefGyk3D emblem are separate brand artwork excluded from the code license. Bring your own mascot for a rebrand.
