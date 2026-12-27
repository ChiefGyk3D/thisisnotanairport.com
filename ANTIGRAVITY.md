# This Is Not an Airport

## Start here

Continue the working static site in public/. Keep the old mechanical split-flap board, ChiefGyk3D’s amber (#FBB03B), charcoal, black, and white palette, the original raised-flipper Renegade Tux, and the blunt language. The joke should land immediately when someone opens a reply to their unfollow announcement.

Track remaining work in GitHub Issues. Cloudflare setup is pending. The intended hostname is thisisnotanairport.com. Confirm ownership before connecting it. No credentials or environment variables are needed for the site.

## Run it

From the extracted project root run `python3 -m http.server 8080 --directory public` and open http://localhost:8080. For Pages header behavior run `npx wrangler pages dev public`. Edit the source in public/.

## First pass

1. Confirm the final link-in-bio URL with ChiefGyk3D. EXIT_URL in public/flights.js currently points to his GitHub profile. The primary button issues a printable pass for the third flight on the visible page. Only Exit terminal navigates away.
2. Test print preview and sound on physical iOS and Android devices. Check that the pass fits on one sheet, the board pauses behind it, and sound only starts after a tap.
3. If requested, add selection of a specific departure for the pass with an accessible keyboard control. Preserve the one-click default. A shareable boarding pass URL could use a static flight ID from the schedule. Avoid accepting arbitrary user text.
4. The code is Apache-2.0. See README.md for artwork and font terms. Tux and the emblem are brand assets. Barlow Condensed Bold ships with its OFL.txt.

## Editing

- public/flights.js holds eight sets of six flights. Add complete sets of six. Use uppercase ASCII where possible. The four field limits are 8, 15, 3, and 12 characters for flight, destination, gate, and status. Adjust SECONDS to change the 14-second interval.
- public/board.js generates fictional local times at five-minute intervals from page load. It builds 258 cells, animates changed halves via Web Animations, synthesizes short noise clicks with Web Audio, and pauses on hidden tabs. Reduced motion starts paused and changes pages instantly.
- public/style.css hides time and gate below 761px. Screen reader row descriptions retain both. The clock is the visitor’s local time. public/sky.svg contains the original terminal, jet, and sunset illustration.
- public/_headers restricts assets to this origin. No trackers, cookies, remote fonts, functions, database, or build pipeline.

## Verify

For the optional smoke test install Python Playwright in a virtual environment, run `python -m playwright install chromium`, then `python test.py`. The test checks width limits, horizontal overflow at 320/390/768/1280, navigation, modal destinations, reduced motion, and timed rotation. It writes temporary screenshots outside public/. Inspect the first and last pages after edits.

## Cloudflare Pages

For Git integration select the static project, no framework, build command `exit 0`, output directory `public`. For manual upload, zip the contents of public with index.html at the archive root. Choose the workflow before creating a project. Keep the source ZIP and this handoff outside the web root.

After approval, verify the pages.dev preview, then attach the intended domain in Pages and verify HTTPS and headers. No live deployment was tested.

- https://developers.cloudflare.com/pages/framework-guides/deploy-anything/
- https://developers.cloudflare.com/pages/get-started/direct-upload/
- https://developers.cloudflare.com/pages/configuration/custom-domains/
