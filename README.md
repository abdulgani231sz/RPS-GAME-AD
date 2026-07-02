# Rock · Paper · Scissors — Advanced Edition

A webcam-based Rock-Paper-Scissors game: show your hand, MediaPipe reads your
gesture, and you play a best-of-N match against the computer.

## What's new vs. the original version

| Area | Before | Now |
|---|---|---|
| Structure | 4 loose scripts | `rps/` package: `config`, `game_logic`, `hand_detector`, `ui`, `sound`, `assets` |
| Gesture detection | single y-coordinate comparison | distance-ratio based, tilt-tolerant, plus a rolling **majority-vote smoother** over several frames |
| Game flow | ad-hoc frame counters | explicit state machine: `MENU → COUNTDOWN → CAPTURE → RESULT → MATCH_OVER` |
| Match rules | first single round only | **best-of-N** matches with win streak tracking, configurable via `--best-of` |
| Assets | flat color + text placeholders (needs OpenCV to generate) | nicer procedurally-drawn icons, **plus generated sound effects** (countdown beep, win/lose/tie, match-win fanfare, ambient loop) — zero external audio files needed |
| Audio | silent unless you supply `music/foo.wav` | `SoundBoard` wrapper that gracefully no-ops if pygame/audio hardware is unavailable |
| CLI | none | `--camera`, `--best-of`, `--no-music`, `--no-mirror`, `--wait` |
| Logic testing | game logic tangled into the camera loop | `game_logic.py` has zero OpenCV/pygame imports — trivially unit-testable |

## Setup

```bash
pip install -r requirements.txt
python main.py
```

Assets (images + sounds) are generated automatically on first run. To
regenerate them manually:

```bash
python -m rps.assets
```

## Troubleshooting (Windows)

**`ERROR: Failed to build 'pygame' ... ModuleNotFoundError: No module named 'setuptools._distutils.msvccompiler'`**
Plain `pygame` no longer ships prebuilt wheels for current Python versions on
Windows, so pip tries to compile it from source and fails. This project's
`requirements.txt` already points at **`pygame-ce`** instead (same `import
pygame` in code, but with working prebuilt wheels). If you still hit this,
run:
```bash
pip install pygame-ce
```

**`AttributeError: module 'mediapipe' has no attribute 'solutions'`**
Recent mediapipe releases dropped the legacy `mp.solutions` API. If you're on
a new Python (3.13/3.14), only these newer mediapipe releases are even
available for your platform, so pinning an old version isn't an option. This
project's `hand_detector.py` is written against mediapipe's current **Tasks
API** (`HandLandmarker` / `FaceDetector`) instead, which works on current
releases. Just make sure you're running the latest code from this package —
`pip install -r requirements.txt` pulls a plain `mediapipe>=0.10.30`, no pin
needed.

On first launch the app downloads two small model files (~10 MB total) into
`models/` — this needs an internet connection once; after that it's fully
offline.

## Controls

- `SPACE` — start a match / play again after match ends
- `R` — reset score and return to the menu
- `Q` — quit

## CLI options

```bash
python main.py --camera 1        # use a different webcam
python main.py --best-of 3       # shorter match (first to 2)
python main.py --no-music        # disable audio entirely
python main.py --no-mirror       # don't mirror the camera feed
```

## Project layout

```
rps_advanced/
├── main.py              # state machine + camera loop
├── requirements.txt
├── rps/
│   ├── config.py         # all tunable constants
│   ├── game_logic.py     # Gesture/Outcome/Match — pure logic, no I/O
│   ├── hand_detector.py  # MediaPipe wrapper + gesture smoothing
│   ├── ui.py              # all cv2 drawing (HUD, menu, overlays)
│   ├── sound.py           # fail-safe pygame audio wrapper
│   └── assets.py          # generates images/ and music/ procedurally
├── images/                # generated on first run
└── music/                 # generated on first run
```

## How gesture detection works

For each of the 4 non-thumb fingers, the tip's distance from the wrist is
compared against its own PIP joint's distance from the wrist — if the tip is
farther out, the finger is "up." This is more tolerant of a rotated or
tilted hand than a plain vertical (y-coordinate) comparison. The thumb uses
a similar distance check against the index MCP joint so it works for both
hands without needing separate left/right branches.

Because a single frame can misread a finger, `GestureSmoother` keeps a
rolling window of the last several readings and only "locks in" a gesture
once it has a clear majority — this is what happens during the `CAPTURE`
state right after the countdown hits zero.

## License

MIT — original concept and hand-tracking approach by tubakhxn (2025).
