# Attractions and Sponsors

Passengers arriving two hours early to explain why they are leaving may use the following facilities while the gate agent finishes reading paragraph one.

## Terminal wayfinding

| Sign | Concourse | Service |
| --- | --- | --- |
| DEP | [Departures](https://thisisnotanairport.com/#departures) | Pick a flight and issue a pass. |
| ARR | [Arrivals](https://thisisnotanairport.com/#arrivals) | Meet the people who left forever. |
| CHK | [Check-In](https://thisisnotanairport.com/#checkin) | Declare a reason, weigh your baggage and request a seat. |
| TSA | [TSA Security](https://thisisnotanairport.com/#tsa) | Present your carry-on for inspection. |
| BAG | [Lost & Found](https://thisisnotanairport.com/#lostfound) | Check Carousel 04 and claim missing items. |
| SHR | [Complaints](https://thisisnotanairport.com/#complaints) | Obtain written confirmation that nobody read it. |
| SPN | [Sponsors](https://thisisnotanairport.com/#sponsors) | Browse the illustrated poster wall. |
| FFR | [Rewards](https://thisisnotanairport.com/#rewards) | Check [Frequent Fucker status](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Rewards). |
| INF | [About](https://thisisnotanairport.com/about.html) | Review terminal policy and licensing. |

Tab to the overhead signs. **Right** or **Down** moves focus forward, **Left** or **Up** moves backward, and the arrows wrap at either end. **Home** and **End** jump to the first and last signs. Press **Enter** to follow the focused sign.

[nav.js](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/nav.js) accepts `#section=<id>` and `#<id>` for terminal sections. For example, [#section=tsa](https://thisisnotanairport.com/#section=tsa) and [#tsa](https://thisisnotanairport.com/#tsa) both lead to Lane 404. Optional modules load their scripts and styles on demand from the same origin. **INF** opens a separate page.

## Transportation Shitposting Administration

**Lane 404** supplies a tray containing **Unverified claims**, **"Well, actually,"** and **Over 100 mL of concentrated bullshit**. Adjust individual items or choose **Load compliant tray**, **Load all contraband** or **Empty bin**.

Choose **Run X-Ray Scan**. The local simulation takes 720 ms, or finishes immediately with reduced motion. It inspects only the props below. It never requests camera, file or microphone access.

### Prohibited contraband

| Code | Item | X-Ray density | Flag |
| --- | --- | --- | --- |
| TSA-401 | Unverified claims | Opaque hot air | NO SOURCE DETECTED |
| TSA-402 | Context-free screenshots | Aggressively cropped pixels | MISSING TIMESTAMPS |
| TSA-403 | Unread AI arguments | Dense synthetic boilerplate | ZERO HUMAN REVIEW |
| TSA-404 | Podcast links | 3-hour audio slab | UNSOLICITED EPISODE DROP |
| TSA-405 | Opinions as facts | Solidified personal bias | UNLABELED HOT TAKE |
| TSA-406 | Unsolicited security advice | Unpatched ego | ARMCHAIR CISO ALERT |
| TSA-407 | "Well, actually," | Sharp concealed pedantry | SEMANTIC CONTRABAND |
| TSA-311 | Over 100 mL of concentrated bullshit | Prohibited liquid (340 mL) | 3-1-1 LIQUID VIOLATION |

### Compliant carry-on

| Code | Item | X-Ray density | Flag |
| --- | --- | --- | --- |
| CLR-101 | Verified primary source | Transparent citation | COMPLIANT |
| CLR-102 | Travel-size humility (50 mL) | Approved carry-on liquid | WITHIN 3-1-1 LIMIT |
| CLR-103 | Quiet departure (0 words) | Clean empty space | MODEL PASSENGER |

### Screening results

One prohibited item triggers secondary inspection and the warning **EXCESSIVE AUDACITY DETECTED.** A tray with zero flagged items returns **CLEARED FOR DEPARTURE**. **Skip screening** issues **SCREENING SKIPPED**.

| Flagged items | Audacity rating |
| --- | --- |
| 0 | LEVEL 0: REMARKABLY NORMAL |
| 1 | LEVEL 1: MILD MAIN CHARACTER |
| 2 or 3 | LEVEL 2: THREAD HIJACKER |
| 4 to 8 | LEVEL 3: THERMONUCLEAR REPLY GUY |

Adding travel-size humility to the default tray leaves all three violations intact.

## Baggage Claim and Lost & Found

**CAROUSEL 04 / EMPTY** is the expected display when you follow the BAG sign or open [#lostfound](https://thisisnotanairport.com/#lostfound). [Terminal navigation](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/app.js) passes the current flight alone. Bags weighed during [Check-In](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Gate-PA-and-Check-In) do not automatically transfer to the belt.

When [Carousel 04](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/lostfound.js) receives baggage data, the conveyor animates. **Pause belt** and **Resume belt** control it. Reduced motion replaces the moving belt with a list.

The Lost & Found shelf operates independently. Search or filter by **All items**, **Cognition**, **Perspective**, **Composure** or **Documentation**. Select **Claim item** for a local claim slip. The **NO CONTACT INFO** banner means the desk never asks for your name, email, phone number or address. Claims stay in browser memory and clear on reset.

| Bin | Item | Category | Status | Last seen |
| --- | --- | --- | --- | --- |
| LF-01 | Common sense | Cognition | UNCLAIMED SINCE 2016 | Comments section, Gate 404 |
| LF-02 | Reading comprehension | Cognition | HEAVILY SKIMMED | Headline-only express lane |
| LF-03 | The last brain cell | Cognition | HANDLE WITH CARE | Baggage Carousel 04 |
| LF-04 | The point of the video | Perspective | MISSED AT 0:04 | Comment reply thread, Concourse B |
| LF-05 | Dignity | Composure | ABANDONED AT GATE | Public unfollow announcement desk |
| LF-06 | Media literacy | Perspective | EXPIRED PASS | Satire checkpoint |
| LF-07 | Context | Perspective | CROPPED OUT | Quote-post transfer bus |
| LF-08 | The fucking manual | Documentation | MINT / UNOPENED | README kiosk, Terminal 1 |

## Customer Complaint Shredder

Complete **IDGAF FORM 404** using one of five grievance categories.

1. Unannounced departure announcement
2. Middle seat next to the lavatory
3. Gate agent tone and professionalism
4. Emotional baggage weight allowance
5. General outrage (other)

The complaint field accepts up to 4000 characters with `autocomplete="off"`. Choose **Submit to Shredder** or press **Ctrl+Enter** or **Cmd+Enter**. The [SHRED-MASTER 404](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/complaints.js) discards the text locally and synchronously before the animation starts. Only a count of completed shreds stays in memory for the visit.

| Receipt field | Result |
| --- | --- |
| Ticket | IDGAF-404 |
| Response ETA | The heat death of the universe |
| Transmission status | 0 bytes sent (discarded locally) |

Please retain your receipt. It is the only surviving evidence of your position on the matter.

## Terminal sponsors

The [single billboard](https://thisisnotanairport.com/#sponsors) rotates every 10 seconds and starts paused under reduced motion. Choose **All 15 posters** for the illustrated gallery, then **Single billboard** to return. All sponsors are fictional. Spiritually Bankrupt advertises **OXYGEN PLUS™** at Row 0.

| Sponsor | Tagline | Placement |
| --- | --- | --- |
| OnlyVLANs | OnlyVLANs. Exclusive content. Strictly segmented. | Concourse B / Tag 404 |
| NordVenting | Route your eight-paragraph rant through 64 countries. | International Departures / Gate 64 |
| BetterHelpDesk | Have you tried turning your feelings off and on again? | Concourse A / Tier 1 Support |
| LinkedOut | Thrilled to announce I am leaving this thread forever. | Executive Lounge / Thought Leadership |
| CrowdStrife | One Friday update. Every departure board in the terminal. | Terminal Ops / Friday 4:59 PM |
| Dunning-Kruger University | Online PhD in whatever headline you just skimmed. | Concourse C / Higher Confidence |
| Emotional Support VPN | Pretend you are in a timezone where nobody tagged you. | Carry-On Compliance / Max 23 kg |
| Spiritually Bankrupt | Breathe in. Tap to pay. | Cabin Services / Row 0 |
| Gate Spring | Same water. Now past security. | Concourse H / H2O |
| Milk Run Airways | Dad left for milk? Earn miles. | Gate DAD / Departures only |
| GrassPass | Touch grass. Without going out. | Gate G01 / Indoor meadow |
| Bagabond | See the world. Separately. | Carousel 6 / Eventually |
| Rackonomics | Save $9 a month. Spend $8K. | Basement Level / Rack 42 |
| Oy Vey Airways | Nonstop. For forty years. | Gate 613 / Desert Terminal |
| Mic Check Rentals | Two mics. One shared brain cell. | Food Court / Podcast Row |

### Why the signs moved

EasyList caught the old `/ads` paths. In #38 the terminal moved the exhibit to [sponsors.js](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/sponsors.js), [sponsors.css](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/sponsors.css) and `posters/*.svg`, with the global `IDGAFSponsors` and `.poster-*` classes. The new stop is [#sponsors](https://thisisnotanairport.com/#sponsors). Old tickets marked [#ads](https://thisisnotanairport.com/#ads) are still honored.

## About this terminal

[About](https://thisisnotanairport.com/about.html) explains why the airport exists, its zero-tracking policy, keyboard and motion support, and the code, font and brand terms. The licensing section links to the [GitHub repository](https://github.com/ChiefGyk3D/thisisnotanairport.com) as of #44.

Management accepted **Option A** in the [Reach Around decision for #28](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/docs/reach-around-decision.md). The airport stays 100% standalone with zero Reach Around integration, telemetry or analytics. Nobody is counting how often the same passenger comes back to complain.
