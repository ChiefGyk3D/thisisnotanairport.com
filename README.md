<img align="right" width="132" src="public/tux.png" alt="Renegade Tux directing traffic with one finger">

# This Is Not an Airport

> “I’ve been following you for years, but after that last post, I’m unfollowing.”

This project began because somebody announced they were unfollowing me.

I could have ignored them.

Instead, I built an entire international airport, established an airline, implemented a baggage handling system, developed a frequent flyer program, and created a transportation security administration.

I think we can all agree I handled this maturely.

Now you’ve got a gate, a departure time, and a printable boarding pass to Fuck Off. Please arrive two hours early so you have time to tell everybody in line why you’re leaving.

## Welcome to ChiefGyk3D International

*IDGAF Airlines. Proudly serving destinations nobody asked about since 2026.*

| Flight | Destination | Gate | Status |
| --- | --- | --- | --- |
| STFU 69 | Fuck Off | F69 | Final call |
| RTO 005 | Zoom at Work | E09 | Mandatory |
| ADHD 001 | The Kitchen | K01 | Why am I |
| ADHD 002 | Back Upstairs | K02 | Oh right |
| ADHD 003 | The Kitchen | K01 | Forgot again |

If you’re connecting through The Kitchen, could you grab my fucking coffee? I’ve been down there three times.

The split-flap board cycles through 48 flights, six at a time. Turn on the speaker for mechanical clatter, pause the board to read it, or hit **Proceed to Fuck Off** to print a one-way ticket in Economy Minus. Reduced motion starts the board paused.

**Privacy policy for the site code**  
I didn’t care enough to ask why you were leaving. What makes you think I’m going to track where you went? No analytics, cookies, accounts, or third-party requests on page load.

## Terminal construction delays

The departures board and printable passes work today. The rest of the airport is still under construction. Management would like to apologize for announcing the entire project before it was finished. Apparently we have a problem with unnecessary announcements too.

1. **Terminal** · Arrivals for people who swore they were leaving, plus a painfully polite PA system.
2. **Check-in** · Explain yourself, weigh your emotional baggage, and lose the window seat.
3. **Viral sharing** · Take your personalized boarding pass to the very platform you just left.
4. **Airport experience** · Clear the Transportation Shitposting Administration and submit a complaint directly to the shredder.
5. **Absolute bullshit** · Earn Frequent Fucker status. We knew you’d be back.

[Browse the phased flight plan](ANTIGRAVITY.md#flight-plan) or [pick an issue](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues).

## Open your own terminal

The other kind of terminal.

```sh
git clone https://github.com/ChiefGyk3D/thisisnotanairport.com.git
cd thisisnotanairport.com
python3 -m http.server 8080 --directory public
```

Open [localhost:8080](http://localhost:8080). You can also open `public/index.html` directly. Everything ships in `public/`, including the font, the penguin, and the audacity.

For Cloudflare Pages, use no framework, build command `exit 0`, and output directory `public`. The **Exit terminal** link defaults to my GitHub profile (`https://github.com/ChiefGyk3D`) via `EXIT_URL` in [public/flights.js](public/flights.js), and remains configurable for forks and rebrands.

## Add a flight

Edit [data/schedule.json](data/schedule.json), the single source for departures, arrivals, announcements, and passes. Add six rows per page, each with a permanent lowercase slug `id`, an `airline`, uppercase ASCII board fields within the physical column limits, and optional `fullDest`, `fullStatus`, or `note` copy. The board has physical limits, which is more than I can say for the guy on paragraph eight of his goodbye.

| Flight | Destination | Gate | Status |
| --- | --- | --- | --- |
| 8 characters | 15 characters | 3 characters | 12 characters |

```json
{
  "id": "vpn-403-the-office",
  "airline": "IDGAF Airlines",
  "flight": "VPN  403",
  "dest": "THE OFFICE",
  "gate": "IT1",
  "status": "DENIED",
  "fullDest": "The Office",
  "fullStatus": "Access Denied"
}
```

Then regenerate and verify [public/flights.js](public/flights.js) locally so opening `public/index.html` offline still works with zero fetch calls:

```sh
python3 scripts/build_schedule.py
python3 scripts/build_schedule.py --check
```

Keep the joke about the situation. Leave actual usernames out of it. Send a pull request with a screenshot if you change the board.

## Preflight

Run from the repo root in a Python virtual environment.

```sh
python -m pip install playwright
python -m playwright install chromium
python test.py
```

See the [Antigravity handoff](ANTIGRAVITY.md) and [open issues](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues) for the remaining work.

## License

Project code is licensed under [Apache 2.0](LICENSE). Barlow Condensed is distributed under the [SIL Open Font License](public/OFL.txt). Renegade Tux and the ChiefGyk3D emblem are separate brand artwork, excluded from the code license. Bring your own mascot for a rebrand.

If you’re unhappy with these terms and intend to leave the project, we have a website for that.
