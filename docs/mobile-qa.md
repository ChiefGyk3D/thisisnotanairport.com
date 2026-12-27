# Mobile and Print QA Runbook (Issue #2)

Verification runbook and results log for [ChiefGyk3D/thisisnotanairport.com#2](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues/2) (Phase 1: Terminal).

## Automated Coverage vs. Physical Device Sign-Off

The automated Playwright suite in [tests/test_mobile_print.py](../tests/test_mobile_print.py) verifies mobile portrait (`390x844`) and landscape (`844x390`) layout, dialog open/close, board rotation pause, focus return, muted-by-default Web Audio behavior, `@media print` CSS isolation, and 1-page Letter/A4 PDF output in headless Chromium.

**Important:** Automated Playwright Chromium checks do **not** replace physical iOS Safari and Android Chrome verification. Real mobile browsers differ in WebKit/Blink print spoolers, AirPrint and Android print preview margins, touch focus return on `<dialog>`, safe-area chrome, and hardware audio unlock rules. Physical-device sign-off remains **PENDING owner hardware check** until both Pass 1 and Pass 2 rows are recorded below.

## Recording Hygiene Rules

- Record only device marketing model, OS version, and browser version (for example: `iPhone 15`, `iOS 18.x`, `Safari 18.x`).
- Never record hostnames, device serial numbers, IMEIs, asset tags, or personal identifiers.
- Explicitly record every untested device or browser in the [Untested Devices](#untested-devices) section rather than leaving rows blank.

## Prerequisites and Test Setup

1. Serve `public/` over HTTP or HTTPS so print sheets, fonts, and Web Audio behave identically to production (do not test via `file://` on phones):
   - Local network preview from repo root:
     ```sh
     python3 -m http.server 8080 --directory public
     ```
     Open `http://<local-lan-ip>:8080` from the phone on the same network.
   - Or open the staged Cloudflare Pages preview URL once issue `#5` is live.
2. Before running the sound checks:
   - Confirm device media volume is audible.
   - On iPhone, confirm the physical silent/ring switch or Action Button mute state is OFF (Web Audio on iOS Safari respects the hardware mute switch).
3. Ensure OS "Reduce Motion" is OFF for the primary checks (note reduced-motion behavior separately if tested).

## Physical-Device QA Checklist

Run every section on both **physical iOS Safari** and **physical Android Chrome**.

### 1. Boarding Pass Dialog, Rotation Pause, and Focus Return

Run in **portrait** first, then rotate the phone to **landscape** and repeat.

- [ ] **Initial board load**: Zero horizontal page overflow. Confirm the departures board is legible and advances pages automatically after ~14 seconds.
- [ ] **Open pass (page 1)**: Tap **Proceed to Fuck Off** (`#leave`). Confirm the modal boarding pass opens displaying the 3rd visible flight (`STFU 69` / `FUCK OFF` on `PAGE 01 / 08`).
- [ ] **Max-length fields spot-check**: Close the pass, tap `>` (`#next`) twice to reach `PAGE 03 / 08`, and open the pass for `ILY 143` / `YOUR MOMS HOUSE` (15-character destination). Confirm no text clips or overflows horizontally.
- [ ] **Rotation pauses while open**: Leave the boarding pass dialog open for at least 16 seconds. Confirm the board page number (`PAGE XX / 08`) does not advance while the dialog is open.
- [ ] **Landscape usability**: In landscape orientation, confirm no horizontal page overflow. Because short phone landscape viewports (~390px tall) are shorter than the full dialog (~406px content height), verify the dialog scrolls smoothly vertically so `×` (`#close`), **Print pass** (`#print`), and **Exit terminal** (`#exit`) are all reachable.
- [ ] **Close and focus return**: Tap `×` (`#close`) to dismiss the dialog. Confirm:
  - Focus returns cleanly to **Proceed to Fuck Off** (`#leave`) (verify with VoiceOver/TalkBack or an external keyboard if connected; note iOS Safari native tap-focus behavior if it differs).
  - Board rotation resumes automatically after ~14 seconds.
- [ ] **Keyboard / Back dismiss (if available)**: Open the pass again and dismiss via `Escape` (hardware keyboard) or Android system Back gesture. Confirm the dialog closes cleanly and rotation resumes.

### 2. Print Preview (US Letter and ISO A4)

Test both **US Letter (8.5 x 11 in)** and **ISO A4 (210 x 297 mm)** paper sizes on both devices.

- **iOS Safari**: With the boarding pass open, tap **Print pass** (`#print`) to open the iOS Print Options preview sheet. Check paper size options (Letter and A4 via AirPrint printer or PDF preview).
- **Android Chrome**: With the boarding pass open, tap **Print pass** (`#print`), select **Save as PDF**, and toggle **Paper size** between **Letter** and **ISO A4**.

Verify for **both** Letter and A4 (test on `PAGE 01 / 08` and max-length `PAGE 03 / 08` `YOUR MOMS HOUSE`):

- [ ] **Single page**: Print preview shows exactly 1 page (no trailing blank page).
- [ ] **Legible boarding pass**: High-contrast black text on white background showing:
  - `CHIEFGYK3D INTERNATIONAL`
  - `BOARDING PASS`
  - `ONE WAY / ECONOMY MINUS`
  - Destination heading (`#dest`)
  - Flight / Gate / Time details (`#details`)
  - Emotional baggage footer line
- [ ] **Board hidden**: No header, Tux illustration, departures board, clock, pagination dots, or footer appear in the preview.
- [ ] **Controls hidden**: Dialog `×` close button, **Print pass** button, and **Exit terminal** link do not appear in the preview.
- [ ] **No clipped fields**: No text is cut off at borders or page margins, and no horizontal wrapping breaks legibility.

### 3. Sound Behavior (Muted Default, Tap-to-Play, Mute Persistence)

- [ ] **Starts muted**: Load a fresh tab. Confirm the speaker button (`#sound`) shows the muted X icon (`aria-pressed="false"`) and produces zero sound on initial load or automatic rotation.
- [ ] **Plays after a tap**: Tap `#sound` once. Confirm the icon switches to active sound waves (`aria-pressed="true"`) and mechanical split-flap clatter plays immediately. Tap `>` (`#next`) and confirm clatter plays on the page transition.
- [ ] **Stays silent when muted**: Tap `#sound` a second time. Confirm the icon returns to the muted X icon (`aria-pressed="false"`), active clatter stops immediately, and tapping `>` (`#next`) or `<` (`#prev`) produces zero audio.
- [ ] **Background tab / screen lock**: With sound unmuted, background the browser tab or lock the phone; confirm audio stops cleanly and does not leak while hidden.

## Two-Pass Verification Schedule

Per `ANTIGRAVITY.md` (Phase 1: Terminal), physical-device checks run twice:

1. **Pass 1 (Initial Phase 1 baseline)**: Verify `public/style.css` print rules, `public/index.html` dialog, and mechanical flap clatter audio before Phase 1 release.
2. **Pass 2 (Post-`#12` PA playback re-test)**: Re-run the full checklist after issue `#12` (PA microphone and off switch) merges. In Pass 2, additionally verify:
   - PA speech and mechanical clatter have separate controls and both start muted.
   - Tapping to enable PA playback works reliably on iOS Safari and Android Chrome audio unlock policies.
   - Muting PA or clatter keeps that channel silent across subsequent page changes and boarding pass opens.

## Results Log

### Pass 1: Initial Phase 1 Baseline

| Date | Device Model (no serials) | OS Version | Browser & Version | Portrait/Landscape Dialog, Pause & Focus | Letter Print | A4 Print | Sound (Default / Tap / Mute) | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TBD | iPhone (model TBD) | iOS TBD | Safari TBD | PENDING | PENDING | PENDING | PENDING | PENDING | Owner physical-device verification required |
| TBD | Android phone (model TBD) | Android TBD | Chrome TBD | PENDING | PENDING | PENDING | PENDING | PENDING | Owner physical-device verification required |

### Pass 2: Post-`#12` PA Playback Re-Test

| Date | Device Model (no serials) | OS Version | Browser & Version | Portrait/Landscape Dialog, Pause & Focus | Letter Print | A4 Print | Sound & PA (Default / Tap / Mute) | Status | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TBD | iPhone (model TBD) | iOS TBD | Safari TBD | PENDING | PENDING | PENDING | PENDING | PENDING | Blocked on `#12` merge + owner hardware check |
| TBD | Android phone (model TBD) | Android TBD | Chrome TBD | PENDING | PENDING | PENDING | PENDING | PENDING | Blocked on `#12` merge + owner hardware check |

## Untested Devices

Record any device or browser not covered during sign-off so gaps stay explicit:

- **iOS Safari (physical iPhone)**: PENDING (not yet run on physical hardware; Playwright Chromium does not cover WebKit iOS print/audio behavior).
- **Android Chrome (physical Android phone)**: PENDING (not yet run on physical hardware; Playwright desktop Chromium does not cover Android Chrome print spooler or touch focus).
- **Optional secondary targets (not required by `#2`, untested unless logged above)**: iPadOS Safari, Android Firefox, iOS Chrome (WKWebView).

## Running Automated Mobile and Print Checks

Run the Playwright regression suite from the repository root:

```sh
pytest -v tests/test_mobile_print.py
```

These tests guard viewport overflow, dialog rotation pause, focus return, muted-by-default audio state, print CSS element hiding, Letter/A4 field containment, and single-page PDF output in CI and local development.
