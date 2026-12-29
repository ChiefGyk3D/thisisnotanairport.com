# Flight Manifest and Reply Routes

Passengers making a brief statement before leaving should use a **named reply route** below. Passengers still typing may consult the entire timetable. We have allowed for this.

## Split-flap board operations

The [live terminal](https://thisisnotanairport.com/) rotates through 48 base departures on eight pages of six rows each. Each row has 43 spaces for Time, Flight, Destination, Gate and Status (`widths = [5, 8, 15, 3, 12]`). That gives [the board](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/board.js) 258 split-flap cells and zero room for your side of the story.

The live 24-hour clock keeps local time. Departures are fictional. On load, we round up to the next five-minute mark, subtract 15 minutes for the first flight and add five minutes per row. At 10:02, the first flight leaves at 09:50. Thank you for arriving early.

- Pages advance every 14 seconds (`SECONDS = 14`). Rotation pauses while the tab is hidden or the boarding pass dialog is open. With `prefers-reduced-motion` enabled, the board starts paused and tiles settle instantly.
- At 760 px wide or less, Time and Gate disappear visually. Each row retains its full `aria-label`.
- Mechanical clatter retired in [#35](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/35). The speaker (`#sound`) controls [Gate PA announcements](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Gate-PA-and-Check-In).

| Focus | Keys | Result |
| --- | --- | --- |
| Departures or Arrivals tab | `ArrowLeft`, `ArrowRight`, `ArrowUp`, `ArrowDown` | Switch boards. |
| Board tabs | `Home` / `End` | Go to Departures / Arrivals. |
| Departure row | `ArrowUp` / `ArrowDown` | Move focus, wrapping at the ends. |
| Departure row | `Home` / `End` | Focus the first / last visible row. |
| Departure row | `Space` / `Enter` | Select the flight. Press `Enter` on an explicitly selected row to open its pass. |
| Previous flights, Pause or Next flights button | `Tab` to the control, then `Space` or `Enter` | Page manually or pause and resume rotation. |
| Pass dialog or Arrivals notice | `Escape` | Dismiss it. |

## Base departures manifest

Without an explicit selection, **Proceed to Fuck Off** issues a pass for the third visible row. On Page 1 that is `STFU 69`. The following entries preserve the board abbreviations and permanent IDs in [the schedule](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/schedule.json).

### Page 1 · Opening / Unfollow

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `IDGAF404` | `SOMEWHERE ELSE` | `A01` | `DEPARTED` | IDGAF Airlines | `idgaf-404-somewhere-else` |
| `BYE 420` | `NOBODY ASKED` | `B12` | `BOARDING` | IDGAF Airlines | `bye-420-nobody-asked` |
| `STFU 69` | `FUCK OFF` | `F69` | `FINAL CALL` | IDGAF Airlines | `stfu-69-fuck-off` |
| `FAFO 666` | `FIND OUT` | `C04` | `DELAYED` | IDGAF Airlines | `fafo-666-find-out` |
| `CRY 247` | `THERAPY` | `D08` | `CANCELLED` | IDGAF Airlines | `cry-247-therapy` |
| `GRAS 101` | `OUTSIDE` | `G01` | `TOUCH GRASS` | IDGAF Airlines | `gras-101-outside` |

### Page 2 · Corporate / Office

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `HR  911` | `MY OFFICE` | `HR1` | `BRING ID` | IDGAF Airlines | `hr-911-my-office` |
| `CC  800` | `ALL EMPLOYEES` | `B02` | `REPLY ALL` | IDGAF Airlines | `cc-800-all-employees` |
| `PTO 000` | `VACATION` | `C30` | `DENIED` | IDGAF Airlines | `pto-000-vacation` |
| `CEO 001` | `RECORD PROFITS` | `A01` | `ON TIME` | IDGAF Airlines | `ceo-001-record-profits` |
| `PAY 002` | `YOUR RAISE` | `A02` | `DIVERTED` | IDGAF Airlines | `pay-002-your-raise` |
| `RTO 005` | `ZOOM AT WORK` | `E09` | `MANDATORY` | IDGAF Airlines | `rto-005-zoom-at-work` |

### Page 3 · Personal Drama / Relationships

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `DAD 001` | `THE MILK AISLE` | `M01` | `STILL GONE` | IDGAF Airlines | `dad-001-the-milk-aisle` |
| `EX  013` | `CLOSURE` | `U02` | `BLOCKED` | IDGAF Airlines | `ex-013-closure` |
| `ILY 143` | `YOUR MOMS HOUSE` | `B69` | `FULL` | IDGAF Airlines | `ily-143-your-moms-house` |
| `DM  003` | `HER INBOX` | `D03` | `SEEN` | IDGAF Airlines | `dm-003-her-inbox` |
| `STD 069` | `THE CLINIC` | `P01` | `POSITIVE` | IDGAF Airlines | `std-069-the-clinic` |
| `DNA 050` | `MAURY STUDIOS` | `TV1` | `NOT THE DAD` | IDGAF Airlines | `dna-050-maury-studios` |

### Page 4 · Tech / IT / Ops

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `DNS 053` | `LOCALHOST` | `127` | `UNRESOLVED` | IDGAF Airlines | `dns-053-localhost` |
| `AI  999` | `MY SOURCES` | `GPU` | `MADE UP` | IDGAF Airlines | `ai-999-my-sources` |
| `RAM 064` | `CHROME TAB TWO` | `B64` | `OUT OF RAM` | IDGAF Airlines | `ram-064-chrome-tab-two` |
| `PR  042` | `PRODUCTION` | `F01` | `ON A FRIDAY` | IDGAF Airlines | `pr-042-production` |
| `IT  404` | `THE TICKET` | `404` | `NOT FOUND` | IDGAF Airlines | `it-404-the-ticket` |
| `CAB 500` | `ROLLBACK` | `B01` | `APPROVED` | IDGAF Airlines | `cab-500-rollback` |

### Page 5 · Oy Vey Airways

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `OY  018` | `PROMISED LAN` | `613` | `SHALOM` | Oy Vey Airways | `oy-018-promised-lan` |
| `SEA 040` | `THE RED SEA` | `R01` | `PARTING` | Oy Vey Airways | `sea-040-the-red-sea` |
| `ARK 002` | `MOUNT ARARAT` | `A02` | `TWO BY TWO` | Oy Vey Airways | `ark-002-mount-ararat` |
| `MOHL 008` | `JUST THE TIP` | `C08` | `CUT SHORT` | Oy Vey Airways | `mohl-008-just-the-tip` |
| `HAM 001` | `THE DELI` | `N01` | `NOT KOSHER` | Oy Vey Airways | `ham-001-the-deli` |
| `BUSH 003` | `MOUNT SINAI` | `H01` | `ON FIRE` | Oy Vey Airways | `bush-003-mount-sinai` |

### Page 6 · ADHD / Daily Life

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `ADHD 001` | `THE KITCHEN` | `K01` | `WHY AM I` | IDGAF Airlines | `adhd-001-the-kitchen` |
| `ADHD 002` | `BACK UPSTAIRS` | `K02` | `OH RIGHT` | IDGAF Airlines | `adhd-002-back-upstairs` |
| `ADHD 003` | `THE KITCHEN` | `K01` | `FORGOT AGAIN` | IDGAF Airlines | `adhd-003-the-kitchen` |
| `FOC 025` | `ONE QUICK TASK` | `T01` | `SIDE QUEST` | IDGAF Airlines | `foc-025-one-quick-task` |
| `DIY 500` | `HARDWARE STORE` | `H02` | `THIRD TRIP` | IDGAF Airlines | `diy-500-hardware-store` |
| `BED 030` | `JUST ONE VIDEO` | `B03` | `SUNRISE` | IDGAF Airlines | `bed-030-just-one-video` |

### Page 7 · Social Media / Replies

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `LMAO 007` | `THE COMMENTS` | `C01` | `RATIOED` | IDGAF Airlines | `lmao-007-the-comments` |
| `SRC 001` | `TRUST ME BRO` | `B01` | `UNVERIFIED` | IDGAF Airlines | `src-001-trust-me-bro` |
| `BOT 008` | `YOUR FOLLOWERS` | `F02` | `PURCHASED` | IDGAF Airlines | `bot-008-your-followers` |
| `CAPS 100` | `A CALM DEBATE` | `A11` | `YELLING` | IDGAF Airlines | `caps-100-a-calm-debate` |
| `FAN 001` | `MY BLOCK LIST` | `VIP` | `UPGRADED` | IDGAF Airlines | `fan-001-my-block-list` |
| `UNF 001` | `YOUR BIG EXIT` | `BYE` | `NO APPLAUSE` | IDGAF Airlines | `unf-001-your-big-exit` |

### Page 8 · Gas Station Taco Saga

| Flight | Board dest | Gate | Status | Airline | Schedule `id` |
| --- | --- | --- | --- | --- | --- |
| `TACO 005` | `GAS STATION` | `T05` | `RISKY` | IDGAF Airlines | `taco-005-gas-station` |
| `GUT 911` | `NEAREST TOILET` | `WC1` | `RUN` | IDGAF Airlines | `gut-911-nearest-toilet` |
| `TP  000` | `LAST STALL` | `WC2` | `NO PAPER` | IDGAF Airlines | `tp-000-last-stall` |
| `SHT 002` | `CLEAN PANTS` | `S02` | `TOO LATE` | IDGAF Airlines | `sht-002-clean-pants` |
| `RIP 001` | `MY DIGNITY` | `R01` | `LOST` | IDGAF Airlines | `rip-001-my-dignity` |
| `UBER 050` | `HOME` | `CAR` | `WALK INSTEAD` | IDGAF Airlines | `uber-050-home` |

## Arrivals manifest

> Welcome back. We knew you couldn't stay away.

Choose **Arrivals** for the two-page [inbound schedule](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/arrivals.json). The badge changes to **INBOUND ONLY**, Destination becomes Origin and row selection is disabled. **Arrivals Desk Info** opens the **Arrivals Desk: No Departure Pass Issued** notice in the board itself. Choose **Stay on Arrivals** or **Switch to Departures** to begin leaving again.

### Arrivals page 1

| Flight | Origin | Gate | Status | Airline | Arrival `id` |
| --- | --- | --- | --- | --- | --- |
| `ALT 002` | `BURNER ACCOUNT` | `B02` | `LANDED` | IDGAF Airlines | `alt-002-burner-account` |
| `LURK 001` | `YOUR BLOCK LIST` | `L01` | `INCOGNITO` | IDGAF Airlines | `lurk-001-your-block-list` |
| `VPN 443` | `DEF NOT ME` | `443` | `REROUTED` | IDGAF Airlines | `vpn-443-definitely-not-me` |
| `BYE 420` | `LAST GOODBYE` | `B12` | `BACK AGAIN` | IDGAF Airlines | `bye-420-last-goodbye` |
| `EX 007` | `THREE WEEKS AGO` | `X07` | `JUST CHECKIN` | IDGAF Airlines | `ex-007-three-weeks-ago` |
| `COPE 404` | `PURE COPIUM` | `C09` | `STILL MAD` | IDGAF Airlines | `cope-404-pure-copium` |

### Arrivals page 2

| Flight | Origin | Gate | Status | Airline | Arrival `id` |
| --- | --- | --- | --- | --- | --- |
| `DEL 410` | `DELETED REPLY` | `D10` | `REPOSTED` | IDGAF Airlines | `del-410-deleted-reply` |
| `HATE 001` | `HATE FOLLOW` | `H01` | `NOTIFS ON` | IDGAF Airlines | `hate-001-hate-follow` |
| `QUIT 002` | `FINAL POST V2` | `Q02` | `UNRETIRED` | IDGAF Airlines | `quit-002-final-post-v2` |
| `SOCK 099` | `TOTALLY NEW` | `S99` | `SAME TYPOS` | IDGAF Airlines | `sock-099-totally-new` |
| `DONE 000` | `DELETING APP` | `M00` | `REINSTALLED` | IDGAF Airlines | `done-000-deleting-app` |
| `EDIT 003` | `ONE LAST THING` | `E03` | `STILL TYPING` | IDGAF Airlines | `edit-003-one-last-thing` |

## Named reply routes

Send the clean URL for an immediate scripted gate, boarding pass and transcript. The last column links to the terminal catalog clip assigned by [the route manifest](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/reply-routes.json). On the gate page itself, **Play Gate PA Chime** sounds the synthesized four-note chime only (`data-audio-ready="false"`). The route-specific announcement stays in print.

| Route | Flight | Destination | Gate | Status | Seat | PA clip |
| --- | --- | --- | --- | --- | --- | --- |
| [/unfollow](https://thisisnotanairport.com/unfollow) | `UNF 001` | Your Big Exit | `BYE` | `NO APPLAUSE` | 37B (MIDDLE, BY LAVATORY) | [pa-17-priority-boarding](https://thisisnotanairport.com/audio/pa-17-priority-boarding.m4a) |
| [/fuckoff](https://thisisnotanairport.com/fuckoff) | `STFU 69` | Fuck Off | `F69` | `FINAL CALL` | 69B (NO RECLINE) | [pa-02-final-boarding](https://thisisnotanairport.com/audio/pa-02-final-boarding.m4a) |
| [/nobodyasked](https://thisisnotanairport.com/nobodyasked) | `BYE 420` | Nobody Asked | `B12` | `BOARDING` | 42B (NO WINDOW) | [pa-04-lost-and-found](https://thisisnotanairport.com/audio/pa-04-lost-and-found.m4a) |
| [/cope](https://thisisnotanairport.com/cope) | `COPE 001` | Acceptance | `D08` | `SEETHING` | 23B (OVERWEIGHT BAG FEE) | [pa-03-emotional-baggage](https://thisisnotanairport.com/audio/pa-03-emotional-baggage.m4a) |
| [/skillissue](https://thisisnotanairport.com/skillissue) | `GIT 600` | Read The Docs | `M01` | `SKILL ISSUE` | 04B (MANUAL UNREAD) | [pa-12-airport-security](https://thisisnotanairport.com/audio/pa-12-airport-security.m4a) |
| [/touchgrass](https://thisisnotanairport.com/touchgrass) | `GRAS 101` | Outside | `G01` | `TOUCH GRASS` | 01A (FRESH AIR EXIT) | [pa-18-weather-advisory](https://thisisnotanairport.com/audio/pa-18-weather-advisory.m4a) |
| [/actually](https://thisisnotanairport.com/actually) | `ACK 400` | The Replies | `U01` | `PEDANTIC` | 40B (FOOTNOTE ROW) | [pa-13-customer-service](https://thisisnotanairport.com/audio/pa-13-customer-service.m4a) |
| [/archbtw](https://thisisnotanairport.com/archbtw) | `BTW 001` | The Arch Wiki | `A77` | `PACMAN -SYU` | 77B (COMPILED FROM SOURCE) | [pa-07-linux-passengers](https://thisisnotanairport.com/audio/pa-07-linux-passengers.m4a) |
| [/ai](https://thisisnotanairport.com/ai) | `AI  999` | Artificial Incompetence International | `GPU` | `HALLUCINATED` | 99B (HALLUCINATED ROW) | [pa-08-artificial-intelligence](https://thisisnotanairport.com/audio/pa-08-artificial-intelligence.m4a) |
| [/404](https://thisisnotanairport.com/404) | `IDGAF404` | Gate Not Found | `404` | `NOT FOUND` | 404 (ROW MISSING) | [pa-06-unexpected-delays](https://thisisnotanairport.com/audio/pa-06-unexpected-delays.m4a) |

Gate [404](https://thisisnotanairport.com/404) is a scheduled stop served by [public/404/index.html](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/404/index.html). A genuinely missing URL gets [public/404.html](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/404.html) and HTTP 404.

## Fragment sharing and Open Graph cards

Use **Copy flight link** for a flight on the main board, for example [STFU 69](https://thisisnotanairport.com/#stfu-69-fuck-off). The canonical format is `/#<flightId>`. [The parser](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/share.js) accepts `#<slug>` or `#flight=<slug>` with up to 64 lowercase ASCII letters and digits grouped by single hyphens. It rejects prototype pollution keys such as `constructor` and `prototype`.

The lookup covers 48 base flights, all 36 seasonal flights year-round and six companion flights for scripted gates. Four gates already use base IDs. The fragment stays in the browser. No passenger data travels in the URL. Your emotional baggage must make its own arrangements.

For a distinct social preview, share a named route. [The card manifest](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/og-cards.json) covers 11 static, metadata-stripped 1200x630 PNGs, each under 120 KiB. The terminal uses [public/og/default.png](https://thisisnotanairport.com/og/default.png) and each of the ten gates has its own card.

## Seasonal diversions and special packs

[Each pack](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/data/seasonal.json) adds six flights after the base schedule ends at index 47. All eight regular pages stay intact, including the six year-round Oy Vey Airways flights on Page 5. The December charter is additional service. Dates use the passenger's local calendar and include both endpoints.

| Pack | Activation | Local window | Carriers |
| --- | --- | --- | --- |
| `oy-vey-promised-lan` | `date` | Dec 24 to 26 | Oy Vey Airways |
| `festivus-spiritually-bankrupt` | `date` | Dec 22 to 24 | Spiritually Bankrupt Airlines |
| `new-year-dev-null` | `date` | Dec 29 to Jan 3 | IDGAF Airlines, Spiritually Bankrupt Airlines |
| `leap-day-limbo` | `date` | Feb 29, leap years only | IDGAF Airlines, Oy Vey Airways, Spiritually Bankrupt Airlines |
| `april-fools-diversions` | `date` | Apr 1 | IDGAF Airlines, Spiritually Bankrupt Airlines |
| `dev-null-overflow` | `opt-in` | Manual only | IDGAF Airlines, Oy Vey Airways, Spiritually Bankrupt Airlines |

On December 24, two charters operate simultaneously. Passengers wishing to reschedule a holiday for testing purposes may consult the [Classified Maintenance Manual (spoilers)](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Classified-Maintenance-Manual) for URL preview overrides.
