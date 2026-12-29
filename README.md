<img align="right" width="132" src="public/tux.png" alt="Renegade Tux directing traffic with one finger">

# This Is Not an Airport

> “I’ve been following you for years, but after that last post, I’m unfollowing.”

This project began because somebody announced they were unfollowing me.

I could have ignored them.

Instead, I built an entire international airport, established an airline, implemented a baggage handling system, developed a frequent flyer program, and created a transportation security administration.

I think we can all agree I handled this maturely.

Now you’ve got a gate, a departure time, and a printable boarding pass to Fuck Off. Please arrive two hours early so you have time to tell everybody in line why you’re leaving.

**[Live terminal](https://thisisnotanairport.com) · [IDGAF Airlines Wiki](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki)** · [docs/wiki/Home.md](docs/wiki/Home.md)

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

The split-flap board cycles through 48 regular departures, six at a time. Pause it, pick a flight, and hit **Proceed to Fuck Off** for a printable one-way ticket in Economy Minus. Reduced motion starts the board paused.

I retired the mechanical clatter. The speaker toggles **Gate PA announcements** now. I made 50 offline clips and a four-note chime because apparently the problem with announcing your departure was that the people at the other end of the airport couldn’t hear you.

**Privacy policy for the site code**  
I didn’t care enough to ask why you were leaving. What makes you think I’m going to track where you went? No analytics, cookies, accounts, or third-party requests on page load.

## All 5 terminal phases are open

1. **Terminal** · I added [Arrivals](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Flight-Manifest-and-Reply-Routes) for the people who swore they were never coming back. There are 12 of those.
2. **Check-in** · [Explain yourself, weigh your emotional baggage, and lose the window seat.](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Gate-PA-and-Check-In) You can skip the whole thing. You’re still leaving.
3. **Viral sharing** · Print your pass, save it as a PNG, or send somebody [the link to their gate](https://thisisnotanairport.com/fuckoff). I made ten of these so you don’t have to type out a reply.
4. **Airport experience** · Clear the [Transportation Shitposting Administration](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Attractions-and-Sponsors), browse the sponsor posters, and submit your complaint directly to the shredder.
5. **Absolute bullshit** · [Frequent Fucker Rewards](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Rewards) has five tiers and zero actual benefits. For seasonal diversions and the stuff I hid in the terminal, see the [Classified Maintenance Manual](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Classified-Maintenance-Manual) (spoilers).

## Open your own terminal

The other kind of terminal.

```sh
git clone https://github.com/ChiefGyk3D/thisisnotanairport.com.git
cd thisisnotanairport.com
python3 -m http.server 8080 --directory public
```

Open [localhost:8080](http://localhost:8080). You can also open `public/index.html` directly. Everything ships in `public/`, including the font, the penguin, and the audacity.

For Cloudflare Pages, use no framework, build command `exit 0`, and output directory `public`. The **Exit terminal** link defaults to my GitHub profile (`https://github.com/ChiefGyk3D`) via `EXIT_URL` in [public/flights.js](public/flights.js). Change `exitUrl` in [data/schedule.json](data/schedule.json) and regenerate it for your fork.

## Add a flight

Edit [data/schedule.json](data/schedule.json), the source for base departures. Add six rows per page, each with a permanent lowercase slug `id`, an `airline`, uppercase ASCII board fields within the physical column limits, and optional `fullDest`, `fullStatus`, or `note` copy. The board has physical limits, which is more than I can say for the guy on paragraph eight of his goodbye.

| Flight | Destination | Gate | Status |
| --- | --- | --- | --- |
| 8 characters | 15 characters | 3 characters | 12 characters |

Here’s the third row on the opening board.

```json
{
  "id": "stfu-69-fuck-off",
  "airline": "IDGAF Airlines",
  "flight": "STFU 69",
  "dest": "FUCK OFF",
  "gate": "F69",
  "status": "FINAL CALL",
  "fullDest": "Fuck Off",
  "fullStatus": "Final Call",
  "note": "Final boarding call before paragraph nine begins."
}
```

Then regenerate and verify [public/flights.js](public/flights.js) locally so opening `public/index.html` offline still works with zero fetch calls:

```sh
python3 scripts/build_schedule.py
python3 scripts/build_schedule.py --check
```

Arrivals, seasonal packs, reply routes, Open Graph cards, and PA announcements each have their own JSON file in [data/](data/). [Self-Hosting and Contributing](https://github.com/ChiefGyk3D/thisisnotanairport.com/wiki/Self-Hosting-and-Contributing) lists the generators and checks for each one.

Keep the joke about the situation. Leave actual usernames out of it. Send a pull request with a screenshot if you change the board.

## Preflight

Run from the repo root in a Python virtual environment.

```sh
python -m pip install -r .github/requirements/test.txt
python -m pip install --require-hashes --no-deps -r .github/requirements/smoke.txt
python -m playwright install chromium
python test.py
pytest -q
```

See the [Antigravity handoff](ANTIGRAVITY.md) and [open issues](https://github.com/ChiefGyk3D/thisisnotanairport.com/issues) for the remaining work.

## License

Project code and the synthesized chime are licensed under [Apache 2.0](LICENSE). Barlow Condensed is distributed under the [SIL Open Font License](public/OFL.txt). Renegade Tux and the ChiefGyk3D emblem are separate brand artwork, excluded from the code license. Bring your own mascot for a rebrand.

If you’re unhappy with these terms and intend to leave the project, we have a website for that.
