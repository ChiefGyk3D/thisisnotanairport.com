# This Is Not an Airport

## Antigravity, start here

Someone wrote an eight-paragraph goodbye in the comments. Give them a boarding pass before they start paragraph nine.

Keep the first screen funny within two seconds. Show the punchline, split-flap board, and **Proceed to Fuck Off** without an intro, signup, sound, or forced check-in. The comedy comes from running a completely ridiculous airline with absolute professionalism. Keep the jokes about situations and leave real usernames out of them.

**Current build** includes 48 departures, a local clock, mechanical clatter, manual and timed paging, reduced motion, and a printable pass for the third visible flight. Exit terminal currently opens ChiefGyk3D’s GitHub profile. The issues below describe planned work. Check their live status before starting.

## Flight plan

Start with automated checks in #4 and board reliability in #3. Owner input on #1 and physical devices for #2 can proceed independently. Follow each ticket’s dependencies. Staging and DNS are separate release tasks. A production cutover never blocks local development of later phases.

### Phase 1 · Terminal

Keep the opening joke intact. Add stable IDs before scripting announcements and arrivals. Run the device checks again after PA playback changes.

- [#4 Automate preflight checks for flight submissions](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/4)
- [#3 Make sure the split-flap board survives impatient passengers](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/3)
- [#1 Confirm where Exit terminal should dump people](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/1)
- [#2 Test the boarding pass in Safari and Chrome on real phones](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/2)
- [#9 Give IDGAF Airlines a timetable that survives a reshuffle](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/9)
- [#10 Open Arrivals for people who were definitely never coming back](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/10)
- [#11 Record the calmest possible PA announcements for the worst passengers](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/11)
- [#12 Give the gate agent a microphone and an off switch](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/12)
- [#5 Stage the static site on Cloudflare Pages](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/5)
- [#6 Connect thisisnotanairport.com and verify production](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/6)

### Phase 2 · Check-in

Start with a selected flight. Once check-in works, baggage and seat assignment can progress independently.

- [#7 Let passengers choose their own ridiculous flight](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/7)
- [#13 Ask why they’re leaving and sell them Economy Minus](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/13)
- [#14 Weigh emotional baggage against a 23 kg allowance](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/14)
- [#15 Assign the last middle seat beside the lavatory](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/15)

### Phase 3 · Viral sharing

Use the schedule IDs from #9 for #8. Test a shared link in a fresh browser. Build named reply routes separately from personalized exports.

- [#8 Share a boarding pass without collecting passenger data](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/8)
- [#16 Print a personalized one-way ticket to Fuck Off](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/16)
- [#17 Export boarding passes fit for a public meltdown](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/17)
- [#18 Give every flavor of unfollow its own gate](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/18)
- [#19 Make the link preview land the joke before anyone clicks](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/19)

### Phase 4 · Airport experience

Ship navigation first. Connect the four attractions as they become ready.

- [#20 Put up airport signs before everyone gets lost](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/20)
- [#21 Open the Transportation Shitposting Administration](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/21)
- [#22 Send common sense to Lost & Found](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/22)
- [#23 Send every customer complaint directly to the shredder](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/23)
- [#24 Sell fake ad space to OnlyVLANs and NordVenting](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/24)

### Phase 5 · Absolute bullshit

Keep the Easter eggs optional. The Reach Around ticket is a decision only.

- [#25 Launch Frequent Fucker Rewards with zero actual benefits](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/25)
- [#26 Hide a penguin, a fake shell, and a maintenance department](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/26)
- [#27 Schedule Oy Vey Airways and seasonal diversions to /dev/null](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/27)
- [#28 Decide whether Reach Around even needs a seat on this flight](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/28)

## Implementation rules

- Keep the static HTML, CSS, and vanilla JS runtime. Preserve direct-file use for the core joke. Keep generated data, audio, artwork, and any QR dependency local. Document any offline generator and its output. Update Pages build settings if generation becomes necessary.
- Keep the original raised-flipper Tux, #FBB03B amber, charcoal, black, white, and condensed type. Use approved brand artwork. Apache 2.0 covers code. The README records separate brand and font terms.
- Treat the schedule ID as the durable key. Keep short board text separate from long pass copy. A flight fragment identifies one flight. A named reply path selects a scripted experience with static social metadata. Neither carries a nickname, complaint, or personal answers.
- Keep check-in state in memory and reset it on request. Restrict persistent rewards to local counters and flags. Keep the complaint desk entirely local and discard its text. No analytics by default.
- Load audio on demand. Give speech and clatter separate controls. Preserve transcripts, keyboard access, readable labels, focus return, and reduced motion. Full check-in must stay optional.
- For each PR, link the issue, describe tests and any missing coverage, and include desktop and mobile captures for visible changes. Update README claims when features ship. Keep hosting changes separate from feature PRs.

## Run it

From the extracted project root run `python3 -m http.server 8080 --directory public` and open http://localhost:8080. For Pages header behavior run `npx wrangler pages dev public`. Edit the source in public/.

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
