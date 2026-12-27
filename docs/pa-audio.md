# Offline PA Announcements Audio Pipeline

IDGAF Airlines terminal announcements are generated completely offline and
shipped as small static audio files under `public/audio/`, paired with a static
JavaScript catalog at `public/announcements.js`.

No live text-to-speech server, model weights, or runtime inference are ever
deployed to Cloudflare Pages or loaded by visitors. All assets stay same-origin
(`Content-Security-Policy: default-src 'self'`) and work under both HTTP and
direct `file://` opens.

## Source of Truth and Deliverables

- `data/announcements.json`: Canonical 50 owner-authored scripts (44 standard +
  6 rare bonus), pronunciation-tuned TTS text, flight/schedule IDs, playback
  scheduler rules, PA speaker filter parameters, and output paths.
- `scripts/generate_pa_audio.py`: Deterministic offline generator for the
  original four-note airport chime, Kokoro TTS voice clips, subtle PA speaker
  bandpass + room EQ, ffmpeg EBU R128 loudness matching, MP3/M4A encoding, and
  `public/announcements.js` sync.
- `public/audio/chime.wav`, `public/audio/chime.mp3`, `public/audio/chime.m4a`:
  Original synthesized four-note airport PA chime committed to the repo so the
  PA player (#12) has verified static audio immediately.
- `public/announcements.js`: Static browser catalog exposing
  `window.IDGAFAnnouncements` (`playback`, `chime`, `items`, `byId`, `byPool`,
  `forFlight`, `allForFlight`, `listReady`, `createScheduler`). Each item
  carries an `audioReady` flag so `#12` falls back cleanly to the chime and
  visible transcript until voice clips are committed.

## Playback and Rare-Pool Rules (for `#12`)

Encoded identically in `data/announcements.json` and `public/announcements.js`:

- **Random interval**: `45` to `90` seconds between announcements once PA audio
  is enabled (`playback.intervalSeconds: { min: 45, max: 90 }`).
- **Standard pool (`pa-01` through `pa-20`, plus `pa-26` through `pa-49`, 44 total)**:
  Shuffled without repeats until all 44 standard announcements have played
  (`noRepeatUntilExhausted: true`).
- **Bonus rare pool (`pa-21` through `pa-25`, plus `pa-50`, 6 total)**: `5%`
  combined chance on each playback trigger (`rarePoolChance: 0.05`, total
  weight `18`):
  - `pa-21-missing-father`, `pa-22-def-con-special`, `pa-23-microsoft-advisory`,
    `pa-24-the-homelab`: `weight: 4` each (`4/18` of rare = `~1.11%` overall).
  - `pa-25-management`: `weight: 1` (`1/18` of rare = `~0.28%` overall,
    ultra-rare crown-jewel announcement).
  - `pa-50-formal-apology`: `weight: 1` (`1/18` of rare = `~0.28%` overall,
    ultra-rare; carries `achievementId: "fiscal_irresponsibility"` to unlock
    the "Fiscal Irresponsibility" achievement in `#12` / `#25`).
- **Chime lead-in**: Original four-note chime (`G4-B4-D5-G5`, `1180 ms` total
  including a `250 ms` pause before speech).

## Voice and Asset Permissions

- **Four-note PA chime (`chime.wav`, `chime.mp3`, `chime.m4a`)**: Synthesized
  from scratch in pure Python (`math` and `wave`) with no third-party audio
  samples. Licensed under the repository Apache 2.0 license.
- **Kokoro-82M voice clips**: Generated offline with Kokoro-82M (Apache 2.0
  model weights and voice packs) using default voice `af_heart` (calm American
  English) at speed `0.94`. Alternative calm voices such as `af_bella` or
  `am_michael` may be tested via `--voice`. Model weights remain strictly on
  the offline TTS workstation and are never committed to this repository.
- **Brand exclusions**: Renegade Tux artwork and ChiefGyk3D brand assets remain
  outside Apache 2.0 as documented in `README.md`.

## Audio Processing, Loudness Matching, and Size Budgets

- **Subtle PA speaker effect (`--pa-effect`, enabled by default for voice)**:
  `ffmpeg` filter chain `highpass=f=300,lowpass=f=3400,aecho=0.8:0.88:42|95:0.18|0.09`
  simulating a clean terminal PA speaker without hurting intelligibility. Pass
  `--no-pa-effect` to bypass.
- **Loudness matching (`--normalize`, enabled by default for voice)**:
  `ffmpeg` EBU R128 `loudnorm=I=-16.0:TP=-1.5:LRA=11.0`, mono `24000 Hz`,
  stripped metadata (`-map_metadata -1`).
- **Four-note chime**: Pure-Python harmonic bell (`392.0, 493.88, 587.33, 783.99 Hz`),
  `16000 Hz` 16-bit mono, `1180 ms` including `250 ms` trailing pause,
  peak-normalized to `-3.0 dBFS` with 6 ms cosine attack and 55 ms fade-out.
- **Target file sizes**:
  - Chime WAV (`public/audio/chime.wav`): `< 40 KB` (`37,804` bytes).
  - Chime compressed (`chime.mp3`, `chime.m4a`): `< 15 KB` each at 64 kbps mono.
  - Voice clips (8 to 30 s each, 64 kbps mono): `67 KB` to `250 KB` per format
    (first 25 clips total `~5.9 MB` across both `.mp3` and `.m4a`; full 50-clip
    set `~12 MB` total, loaded strictly on demand).

## Pronunciation Notes (50 Clips)

All 50 clips use deadpan, calm, ultra-professional airport PA delivery with
zero sarcasm. Key pronunciation cues encoded in `tts_text`:

- `pa-01-welcome`: `Chief Geeked International Airport` and `I Don't Give A Fuck Airlines` delivered warmly like a real hub greeting.
- `pa-02-final-boarding` (`STFU 69` / `stfu-69-fuck-off`): Crisp NATO phonetics `Sierra Tango Foxtrot Uniform sixty-nine`.
- `pa-04-lost-and-found` (`BYE 420` / `bye-420-nobody-asked`, Gate `B12`): Courtesy-desk phrasing on `Gate B twelve`.
- `pa-10-connecting-flights` (`FAFO 666` / `fafo-666-find-out`): Treat `Fuck Around` and `Find Out` as ordinary city names.
- `pa-15-adhd-airlines` (`ADHD 001` / `adhd-001-the-kitchen`): Spell `A. D. H. D.` as individual letters and read `one-oh-one` smoothly.
- `pa-16-oy-vey-airways` (`OY  018` / `oy-018-promised-lan`, Gate `613`): Pronounce `Promised LAN` as `Promised Lan` (word, not letters).
- `pa-19-cybersecurity-advisory`: Spell `U. S. B.` cleanly.
- `pa-22-def-con-special`: Pronounce `DEF CON` as `Def Con` (two words).
- `pa-25-management`: Crisp press-statement delivery (ultra-rare, ~0.28% overall).
- `pa-35-technical-difficulties` (`DNS 053` / `dns-053-localhost`): Spell `D. N. S.` cleanly both times.
- `pa-43-comment-section-expert`: Pronounce ASCII `resume` as `rez-oo-may` (noun) in `tts_text`.
- `pa-50-formal-apology`: Earnest executive-apology cadence (ultra-rare, ~0.28% overall; unlocks `fiscal_irresponsibility`).

## Safari and Chromium Format Strategy

Browsers select the first supported source from `item.sources`:

1. **`audio/mp4` (`.m4a`, AAC-LC with `-movflags +faststart`)**: Primary format
   for Safari on iOS/macOS and Chromium. `+faststart` places the `moov` atom at
   the front of the file for fast start over HTTP.
2. **`audio/mpeg` (`.mp3`, `libmp3lame` 64 kbps mono)**: Universal fallback
   across Safari, Chromium, Firefox, and direct `file://` opens.
3. **`audio/wav` (`chime.wav`)**: Uncompressed fallback for the short chime.

### Known Integration and Verification Gaps

- **Deploy artifact allowlist (`#5`)**: `scripts/check-site-artifact.sh`
  currently allowlists `mp3|ogg|wav`. Add `m4a` (`mp3|m4a|ogg|wav`) when
  integrating `#11` into the `#5` deploy check.
- **Voice clips generated offline**: `public/audio/chime.*` and all 50
  Kokoro-82M (`af_heart`, speed `0.94`, `--pa-effect`, `--normalize`) `.mp3`
  and `.m4a` clips (`pa-01` through `pa-50`) are committed under `public/audio/`
  with `audioReady: true` in `public/announcements.js`.
- **Physical device playback**: Real Safari on iOS and Chromium on Android
  audio playback verification is tracked with `#2` and `#12` once the PA player
  controls land.

## Regeneration Commands (Offline TTS Workstation)

Run from the repository root on the offline TTS machine. All commands are
bounded with `timeout -k 5`.

### 1. Dry-run validation (no files written)

```sh
timeout -k 5 30 python3 scripts/generate_pa_audio.py --dry-run
```

### 2. Regenerate only the original four-note chime and sync catalog

```sh
timeout -k 5 60 python3 scripts/generate_pa_audio.py --chime-only --sync-catalog
```

### 3. Generate all 50 voice clips via a local Kokoro OpenAI-compatible HTTP server

Optional authentication is read only from `KOKORO_API_KEY` in the environment
(never passed on the command line). Redirects are refused by default.

```sh
timeout -k 5 600 python3 scripts/generate_pa_audio.py \
  --kokoro-url http://127.0.0.1:8880/v1/audio/speech \
  --pa-effect \
  --normalize \
  --sync-catalog
```

### 4. Generate all 50 voice clips via a local Kokoro Python environment

```sh
timeout -k 5 600 python3 scripts/generate_pa_audio.py \
  --kokoro-python /path/to/kokoro-venv/bin/python \
  --pa-effect \
  --normalize \
  --sync-catalog
```

### 5. Regenerate a single clip after tweaking pronunciation

```sh
timeout -k 5 120 python3 scripts/generate_pa_audio.py \
  --kokoro-url http://127.0.0.1:8880/v1/audio/speech \
  --only pa-02-final-boarding \
  --pa-effect \
  --normalize \
  --sync-catalog
```
