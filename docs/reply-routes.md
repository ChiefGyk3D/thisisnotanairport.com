# Scripted Reply Routes

Issue: `ChiefGyk3D/thisisnotanairport.com#18` (aligned with `#9` permanent schedule IDs, `#11`/`#12` opt-in PA announcements, and `#19` static Open Graph preview cards).

## Overview

Each flavor of dramatic unfollow gets its own static clean-URL gate page generated deterministically from `data/reply-routes.json` via `scripts/build_reply_routes.py`.

Privacy, security, and static-hosting invariants:

- **Static clean-URL pages:** Every route ships as `public/<slug>/index.html`, surviving direct navigation and browser refresh on Cloudflare Pages (`/unfollow` or `/unfollow/`), standard static HTTP servers, and direct `file://` opens.
- **Deliberate `/404` vs. real 404:** `public/404/index.html` serves the intentional `/404` Gate Not Found joke page, while unrelated nonexistent URLs continue to fall through to root `public/404.html` with HTTP 404.
- **Zero visitor data:** Pages are 100% static scripted experiences. Query parameters, handles, nicknames, complaints, and hash fragments are never read into page copy or metadata.
- **Strict CSP (`default-src 'self'`):** Zero inline `<script>`, zero inline `<style>`, zero `style=` attributes, zero external runtime requests.
- **Immediate boarding pass, opt-in audio only:** The split-flap gate row, Economy Minus boarding pass, and full PA announcement transcript are visible immediately with zero audio fetches on load. Opt-in audio plays only after an explicit button click and degrades cleanly to the visible transcript when voice clips are absent.

## Reproducible Generation and Drift Check

```sh
# Regenerate all 10 static reply route pages under public/<slug>/index.html
python3 scripts/build_reply_routes.py --write

# Verify zero drift between data/reply-routes.json and all 10 generated HTML files
python3 scripts/build_reply_routes.py --check
```

## All Ten Reply Routes

| Route | Schedule ID | Board Fallback ID (`#9`) | Flight | Destination (Full) | Gate | Status | Punchline | Gate PA Announcement |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/unfollow` | `unf-001-your-big-exit` | `unf-001-your-big-exit` | `UNF 001` | Your Big Exit | `BYE` | `NO APPLAUSE` | This is still not an airport, yet you filed a flight plan anyway. | Attention passengers announcing their unfollow at Gate BYE: Flight UNF 001 to Your Big Exit is ready for immediate departure. Priority boarding is now open for anyone who believes following an account for years constitutes a binding shareholder agreement. |
| `/fuckoff` | `stfu-69-fuck-off` | `stfu-69-fuck-off` | `STFU 69` | Fuck Off | `F69` | `FINAL CALL` | Your boarding pass has been issued before you could start paragraph nine. | This is the final boarding call for Flight STFU 69 with nonstop service to Fuck Off from Gate F69. Passengers are reminded that boarding began approximately seventeen paragraphs ago and the jet bridge is closing. |
| `/nobodyasked` | `bye-420-nobody-asked` | `bye-420-nobody-asked` | `BYE 420` | Nobody Asked | `B12` | `BOARDING` | Operations searched the entire terminal for someone who asked. Zero matches found. | Would the passenger who left an unsolicited opinion at Gate B12 please board Flight BYE 420 to Nobody Asked? Our staff attempted to locate someone who cares, and the search has been suspended. |
| `/cope` | `cope-001-acceptance` | `cry-247-therapy` | `COPE 001` | Acceptance | `D08` | `SEETHING` | Departure held for excess emotional baggage exceeding the takeoff weight of a widebody jet. | Passengers holding tickets for Flight COPE 001 to Acceptance at Gate D08 are reminded that emotional baggage is strictly capped at 23 kilograms. Please stow your grievance overhead or check it before boarding. |
| `/skillissue` | `git-600-read-the-docs` | `fafo-666-find-out` | `GIT 600` | Read The Docs | `M01` | `SKILL ISSUE` | The answer was on line four of the README the entire time. | Now boarding Flight GIT 600 to Read The Docs at Gate M01. Cabin crew advises that the troubleshooting steps were clearly printed in the documentation prior to departure. |
| `/touchgrass` | `gras-101-outside` | `gras-101-outside` | `GRAS 101` | Outside | `G01` | `TOUCH GRASS` | Current weather outside the terminal: sunny, mild, and completely free of comment threads. | Flight GRAS 101 with nonstop service to Outside is now boarding at Gate G01. Passengers are encouraged to step away from the replies and enjoy direct contact with sunlight and lawn. |
| `/actually` | `ack-400-the-replies` | `lmao-007-the-comments` | `ACK 400` | The Replies | `U01` | `PEDANTIC` | Thank you for correcting a joke with a three-paragraph footnote nobody requested. | Attention passengers boarding Flight ACK 400 to The Replies at Gate U01: we have noted your semantic objection. Our pedantry desk has an estimated wait time of 847 years. |
| `/archbtw` | `btw-001-the-arch-wiki` | `dns-053-localhost` | `BTW 001` | The Arch Wiki | `A77` | `PACMAN -SYU` | Confirmed: check-in staff, security, cabin crew, and the food court all know which distro you run. | Attention passengers traveling aboard Arch Linux Airways Flight BTW 001 to The Arch Wiki at Gate A77. We are aware that you use Arch, by the way. You have informed our gate agents, security staff, and several unrelated families in the food court. |
| `/ai` | `ai-999-artificial-incompetence` | `ai-999-my-sources` | `AI  999` | Artificial Incompetence International | `GPU` | `HALLUCINATED` | Now departing for Artificial Incompetence International with 100% confidence and zero verified citations. | Now boarding Flight AI 999 at Gate GPU with nonstop service to Artificial Incompetence International. Please note that the aircraft, crew, and safety briefing were generated with complete confidence and zero factual basis. |
| `/404` | `idgaf-404-gate-not-found` | `idgaf-404-somewhere-else` | `IDGAF404` | Gate Not Found | `404` | `NOT FOUND` | This is the official deliberate /404 gate. Your relevance departed before you arrived. | Attention passengers at deliberate Gate 404: Flight IDGAF404 to Gate Not Found has already departed. We regret to inform you that neither your relevance nor anyone who cared could be located on this concourse. |

## Alignment Notes

- All 10 routes match `data/og-cards.json` (`#19`) 1:1 on `slug`, `path`, `canonicalUrl`, `title`, `description`, `og:image` (`https://thisisnotanairport.com/og/<slug>.png`), `og:image:alt`, `flight`, `destination`, `fullDestination`, `gate`, `status`, and `scheduleId`.
- Four routes (`unfollow`, `fuckoff`, `nobodyasked`, `touchgrass`) map directly to permanent schedule IDs in `#9`'s base 48 departures; the remaining six routes carry dedicated scripted flight IDs matching `#19` (plus documented `#9` companion IDs in `boardFallbackId`).
- Each page links directly to `../index.html#<scheduleId>` and `../index.html`, working identically over Cloudflare Pages clean URLs (`/slug`), trailing-slash HTTP URLs (`/slug/`), and direct `file://` opens.
