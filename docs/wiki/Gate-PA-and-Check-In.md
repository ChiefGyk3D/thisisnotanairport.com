# Gate PA and Check-In

Passengers who have already announced their own departure may proceed directly to [Departures](https://thisisnotanairport.com/#departures) and select **Proceed to Fuck Off**. The airline will handle all subsequent announcements.

## Gate PA and Gate Entry

The terminal tries to play `pa-01-welcome` on arrival. If your browser blocks autoplay, the Gate Entry overlay reads **TERMINAL PA READY**. Choose **Enter Terminal (Sound On)** to unlock playback or **Enter Silently (Mute PA)** to spare the rest of the office. On Safari, the gesture unlocks a shared `Audio` element that plays both chime and speech.

The header speaker (`#sound`) and **PA: On** / **PA: Off** control the same Gate PA. Mechanical split-flap clatter retired in #35. The transcript bar uses `aria-live="polite"`, the only enforceable courtesy policy in the building.

| Control | Action |
| --- | --- |
| Play Next | Request the next announcement now. |
| Flight Call | Request a call for the selected flight. General announcements cover flights without a recording. |
| Stop | Cut the current announcement and turn off scheduled playback. |

While enabled, the PA waits a random **45 to 90 seconds** between calls. Hiding the tab cuts any current call and pauses service. Scheduling resumes when you return. Each scheduler draw has a **5%** chance of using the rare pool. The other draws work through a shuffled deck of 44 standard calls without repeats until the deck runs out. The forced welcome and direct flight matches bypass the draw. The six rare and ultra-rare calls are in the [Classified Maintenance Manual (spoilers)](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Classified-Maintenance-Manual).

[Audio production](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/docs/pa-audio.md) generated all 50 voice clips offline with Kokoro-82M, voice `af_heart` at 0.94x, a PA bandpass and room effect, and EBU R128 loudness normalization. The player loads `.m4a` first with `.mp3` fallback. The four-note chime (`G4-B4-D5-G5`) runs 1180 ms including the pause before speech and ships in `.wav`, `.mp3` and `.m4a`.

## Standard PA announcement directory

### Gate operations

| Call | Announcement |
| --- | --- |
| `pa-01-welcome` | Welcome Announcement |
| `pa-02-final-boarding` | Final Boarding Call |
| `pa-06-unexpected-delays` | Unexpected Delays |
| `pa-10-connecting-flights` | Connecting Flights |
| `pa-14-flight-cancellation` | Flight Cancellation |
| `pa-17-priority-boarding` | Priority Boarding |
| `pa-18-weather-advisory` | Weather Advisory |
| `pa-20-final-announcement` | The Final Announcement |
| `pa-36-emergency-exits` | Emergency Exits |
| `pa-38-boarding-group-karen` | Boarding Group Karen |

### Terminal services

| Call | Announcement |
| --- | --- |
| `pa-03-emotional-baggage` | Emotional Baggage |
| `pa-04-lost-and-found` | Lost and Found |
| `pa-05-security-screening` | Security Screening |
| `pa-09-frequent-fucker-rewards` | Frequent Fucker Rewards |
| `pa-11-medical-assistance` | Medical Assistance |
| `pa-12-airport-security` | Airport Security |
| `pa-13-customer-service` | Customer Service |
| `pa-29-complimentary-beverages` | Complimentary Beverages |
| `pa-34-unattended-children` | Unattended Children |
| `pa-41-emotional-support-animals` | Emotional Support Animals |

### Connecting carriers

| Call | Announcement |
| --- | --- |
| `pa-15-adhd-airlines` | ADHD Airlines |
| `pa-16-oy-vey-airways` | Oy Vey Airways |
| `pa-30-flat-earth-airways` | Flat Earth Airways |
| `pa-33-spiritually-bankrupt-airlines` | Spiritually Bankrupt Airlines |

### IT and security

| Call | Announcement |
| --- | --- |
| `pa-07-linux-passengers` | Linux Passengers |
| `pa-08-artificial-intelligence` | Artificial Intelligence |
| `pa-19-cybersecurity-advisory` | Cybersecurity Advisory |
| `pa-31-password-reset` | Password Reset |
| `pa-35-technical-difficulties` | Technical Difficulties |
| `pa-37-cybersecurity-bootcamp` | The Cybersecurity Bootcamp |
| `pa-40-cloud-migration` | Cloud Migration |
| `pa-44-open-source` | Open Source |
| `pa-45-wifi-password` | The Wi-Fi Password |
| `pa-49-yubikey` | The YubiKey |

### Passenger relations

| Call | Announcement |
| --- | --- |
| `pa-26-linkedin-premium` | LinkedIn Premium |
| `pa-27-main-character-syndrome` | Main Character Syndrome |
| `pa-28-the-algorithm` | The Algorithm |
| `pa-32-the-influencer` | The Influencer |
| `pa-39-the-podcast` | The Podcast |
| `pa-42-meaning-of-life` | The Meaning of Life |
| `pa-43-comment-section-expert` | The Comment Section Expert |
| `pa-46-gym-bro` | The Gym Bro |
| `pa-47-cryptocurrency-exchange` | The Cryptocurrency Exchange |
| `pa-48-corporate-restructuring` | The Corporate Restructuring |

### Approved wording for difficult conversations

**pa-01-welcome**

> Welcome to Chief Geeked International Airport, home of I Don't Give A Fuck Airlines. We understand that you have a choice when it comes to announcing your departure, and we sincerely wish you had exercised that choice elsewhere.

**pa-29-complimentary-beverages**

> Our cabin crew will shortly begin serving complimentary beverages. Today's selections include coffee, tea, water, and a refreshing twenty-ounce bottle of shut the fuck up.

**pa-35-technical-difficulties**

> We are currently experiencing technical difficulties with our departure board. Our engineering team has confirmed that the problem is, in fact, DNS. It is always fucking DNS.

## Flight selection and optional check-in

Click a departure row, or move with the up and down arrows and select with **Space**. **Enter** selects a focused row. Press it again on that selected row to open the pass. Without a selection, [select.js](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/select.js) uses the third visible row, **STFU 69** on page 1.

For the full paperwork experience, choose **Customize Check-in**, follow the **CHK** sign or open [#checkin](https://thisisnotanairport.com/#checkin).

1. **Reason & Cabin**. Pick a grievance and a fare. An optional local alias can run to 48 characters in check-in. The pass itself accepts up to 64 and defaults to `ANONYMOUS PASSENGER`.
2. **Baggage**. Declare everything you brought into the replies.
3. **Seat**. Indicate where you would have preferred to sit.
4. **Boarding Pass**. Review the assignment and issue your pass.

Skip any of the first three steps individually, or choose **Skip Check-in: Quick Anonymous Pass** to bypass the entire procedure. Check-in details stay in memory. **Reset** (or **Start Over / Reset** on step 4, and **Reset Check-in** in Pass Studio) clears them.

### Departure reasons

| Reason | Passenger statement |
| --- | --- |
| Disagreement | Someone disagreed with me in public and I require an exit ramp. |
| Mistaking disagreement for oppression | Being told no in a comment thread constitutes historical persecution. |
| Years of loyalty | After years of free content, I expected a formal apology and a plaque. |
| AI use or nonuse | Too much AI, not enough AI, or the wrong opinion about AI. |
| Linux distro choices | Your operating system choice has personally invalidated my afternoon. |
| Too much or too little politics | Your feed does not match my exact ideological thermostat. |
| Free support | You declined to provide unlimited free tech support in the replies. |
| Six seconds watched | I watched six seconds and still drafted a nine-paragraph farewell. |
| Customer service | Unacceptable customer service for an unpaid post on the internet. |
| Other (we still don't care) | A bespoke grievance not listed above. We still do not care. |

### Cabin classes

| Cabin | Posted fare | Terms |
| --- | --- | --- |
| Economy Minus | $0.00 | No legroom, no applause, no refunds. Guaranteed departure for $0.00. |
| Economy | $0.00 | Identical middle seat with slightly politer boarding copy. Still $0.00. |
| Business | Unavailable | Cabin permanently closed. Nobody here is doing business with your goodbye post. |
| First Class | Sold out | Someone gives a fuck (sold out indefinitely). |
| Influencer | Exposure | Payable strictly in exposure (cash value $0.00). No billing collected. |
| Reddit Platinum | 10,000 karma | 10,000 imaginary internet points ($0.00 cash value). No card or account required. |

**Total real charge is $0.00.** There is no payment form. Spiritually Bankrupt's pay-per-breath oxygen appears in [sponsor material](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Attractions-and-Sponsors), PA copy and seasonal service. Breathing requires no action at check-in.

## Emotional Baggage Scale

The allowance is **23 kg**. A 2 kg podcast mic fits. The unsolicited opinions alone put you 5 kg over.

| Item | Weight | Handling flag |
| --- | --- | --- |
| Fragile ego | 45 kg | HANDLE WITH CARE |
| Unsolicited opinions | 28 kg | UNREQUESTED CARRY-ON |
| Main character syndrome | 72 kg | OVERSIZED PROTAGONIST |
| Unresolved childhood issues | 36 kg | LONG-TERM STORAGE |
| Distro superiority | 64 kg | UNSOLICITED KERNEL LECTURE |
| LinkedIn thought leadership | 120 kg | HAZARDOUS SYNERGY |
| Podcast mic | 2 kg | AUDIO CONTRABAND |
| Political identity | 180 kg | HIGH-VOLATILITY CARGO |

The scale reports `empty` at 0 kg, `within` above 0 through 23 kg, `overweight` above 23 through 100 kg, `heavy` above 100 through 500 kg, and `absurd` above 500 kg. Checking all eight items brings the total to **547 kg** and prompts the following advisory.

> Unfortunately, your emotional baggage exceeds the structural limitations of the aircraft.

Overweight baggage never blocks check-in. The aircraft has been advised.

## Economy Minus seat map

Switch between **Cabin map** and **Seat list** for the same nine choices. The desk caps ordinary rejection notices at one. Every choice, including skipping the map, guarantees **42E**, the *Last Middle Seat Beside Lavatory*.

| Seat | Position | Cabin feature |
| --- | --- | --- |
| 1A | Window | Early Followers |
| 6B | Middle | Between Crypto Evangelists |
| 13C | Aisle | Beside Arch Guy |
| 22A | Window | Without a Window |
| 33E | Middle | Between LinkedIn Influencers |
| 42E | Middle | Last Middle Seat Beside Lavatory |
| 42F | Window | Beside the Toilet |
| 69B | Middle | Subject to cabin professionalism review |
| 404 | Unmapped | Outside the aircraft manifest |

For exceptions to standard seating procedure, see the [Classified Maintenance Manual (spoilers)](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Classified-Maintenance-Manual).

## Boarding pass, QR code and Pass Studio

**Proceed to Fuck Off** opens the quick pass in a native `<dialog>`. Use **Print pass** immediately or open **QR Pass & PNG Export** for Pass Studio. The [personalized pass](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/pass.js) includes a tear-off gate stub for **GROUP 99**.

The zero-dependency [local SVG encoder](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/qr.js) puts only `https://thisisnotanairport.com/#<flightId>` in the QR code. It uses ISO/IEC 18004 Byte mode, versions 1 through 6, with error correction level M. **Copy flight link** shares the flight alone. Check your alias before sharing the actual image. People can read.

| Local Canvas2D export | PNG dimensions in pixels |
| --- | --- |
| Story | 1080x1920 |
| Feed | 1080x1350 |
| Landscape | 1600x900 |

Download the PNG in your selected format or choose **Print / Save PDF**. Native Web Share can include the PNG on supported devices and falls back to the flight link when file sharing is unavailable. Without Web Share, download the image or copy the link.

**Exit terminal** follows `EXIT_URL` to [ChiefGyk3D on GitHub](https://github.com/ChiefGyk3D). No further announcement is required.
