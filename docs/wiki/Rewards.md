# Frequent Fucker Rewards

IDGAF Airlines would like to thank you for choosing to leave us again. Open [FFR on the terminal signs](https://thisisnotanairport.com/#rewards) to check your status before you go. We guarantee **zero actual benefits** at every tier (`actualBenefits: 0`).

## Loyalty tiers

We count unlocked achievements. You can reach Platinum with one outstanding item, a courtesy we do not extend to your luggage.

| Tier | Minimum achievements | Tagline | Included non-benefits |
| --- | ---: | --- | --- |
| Standby Nobody | 0 | Basic boarding privileges: none. | Priority access to the exit you already found. Zero miles earned per dramatic paragraph. |
| Bronze Bystander | 1 | You announced it once. Nobody clapped. | Complimentary permission to keep scrolling. Unupgraded middle seat eligibility beside the lavatory. |
| Silver Sigh | 3 | Recognized by gate staff as that person again. | Expedited routing directly to the complaint shredder. Same-day confirmation that nobody asked. |
| Gold Grievance | 6 | High-volume departure announcer. | Guaranteed boarding group 99 (last). Dedicated imaginary lounge with zero chairs. |
| Platinum Frequent Fucker | 10 | Top loyalty tier reached. Still zero actual benefits. | Lifetime status worth $0.00 in cash or sympathy. Permanent standby reserve on Flight STFU 69. |

## Achievement manifest

Open **FFR** early. The rewards desk starts counting visits and visible time when it loads. Opening a quick pass counts toward both passes and departures. Reopening the same quick pass on the same page uses the same action ID, so try a different flight or complete another [check-in](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Gate-PA-and-Check-In).

| Achievement | ID | Requirement | How to collect |
| --- | --- | --- | --- |
| First Class Asshole | `first_class_asshole` | Complete your first departure | Open your first departure pass. |
| Frequent Fucker | `frequent_fucker` | Complete 5 departures | Record five departures. The airline accepts repeat business. |
| Hotel California | `hotel_california` | Return after swearing you left | Load Rewards on a second page visit with your local record intact. |
| Main Character | `main_character` | Generate 10 boarding passes | Get ten passes issued. Printing is optional. |
| Baggage Handler | `baggage_handler` | Check over 500 kg of emotional baggage | Check at least 501 kg in one load. All eight items weigh 547 kg. |
| Mile High Club | `mile_high_club` | Select seat 69B | Request 69B and finish check-in. The attempt counts. |
| Arch Angel | `arch_angel` | Leave over Linux distro choices | Complete check-in with **Linux distro choices** as your reason. |
| Certified Professional | `certified_professional` | Use all 10 departure reasons | Check in with each distinct reason, including Other. |
| Terminally Online | `terminally_online` | Spend 30 active minutes in the terminal | Accumulate 1,800 visible seconds with Rewards loaded. |
| I Know The Owner | `i_know_the_owner` | Tap Renegade Tux 10 times | Tap the terminal mascot ten times. He has received your request. |
| Fiscal Irresponsibility | `fiscal_irresponsibility` | Sealed by management | See the dispatch below for the exact requirement. |

<details>
<summary>Fiscal Irresponsibility clearance (ultra-rare PA spoiler)</summary>

**Requirement** &nbsp; Heard the ultra-rare Formal Apology announcing Terminal 2.

Leave Gate PA on. Playback of `pa-50-formal-apology` triggers the achievement. Management has filed the transcript in the [Classified Maintenance Manual](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Classified-Maintenance-Manual).

</details>

## Privacy, persistence and reset

[Terminal operations](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/app.js) queues up to 64 events in memory while [Rewards](https://github.com/ChiefGyk3D/thisisnotanairport.com/blob/main/public/rewards.js) waits to load. Open **FFR** before leaving or reloading to flush the queue and see this visit's credit. Further events beyond the queue limit are dropped.

The desk keeps one localStorage record, `idgaf_rewards_v1`. Schema v1 contains a version marker (`v: 1`), numeric counters (`visits`, `departures`, `passes`, `tuxTaps`, `activeSeconds`, `maxBaggageKg`), allowlisted `reasonIds` and achievement booleans. No personal information, alias or free-form text goes in the record. A separate 1,000-entry ring buffer in memory filters duplicate actions by event type and action ID.

The timer checks the visible tab every second and credits at most five seconds per tick. It saves progress every 15 active seconds and flushes pending time when the tab hides (`visibilitychange`) or the page leaves (`pagehide`).

If the browser blocks localStorage, the desk operates in memory for this page only. Click **Reset local rewards data** once to clear your record. Please allow zero business days for the loss of all privileges.
