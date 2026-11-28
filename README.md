# noscrolling

Stop being a fat chud loser and do something with your free time.

noscrolling watches your webcam and notices when you've been looking down at your phone for too long. Then it roasts you.

## Install

You need Python 3.11+ and a webcam.

```bash
uv tool install noscrolling   # or: pipx install noscrolling / pip install noscrolling
```

## Use

```bash
noscrolling --preview   # first run: see what it sees
noscrolling             # after that, just leave it running
```

For the first couple of seconds, look at your screen like you normally do: noscrolling learns your normal pose. Then look down at your phone for 10 seconds and you'll get roasted. Keep scrolling and it roasts you again every 30 seconds.

| Option | What it does |
|---|---|
| `--preview` | Show the camera with live debug info. Keys: `q` quits, `c` recalibrates |
| `--camera N` | Use another webcam (default: 0) |
| `--trigger SECONDS` | How long you can look down before a roast (default: 10) |
| `--cooldown SECONDS` | Minimum time between roasts (default: 30) |
| `-v` | Log the detection values every second |

Quit with Ctrl+C, or `q` in the preview window.

## How it works

1. [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) finds your face, 10 times per second.
2. It gives two signals: how far your head tilts down, and where your eyes look.
3. Both are compared to your calibrated "looking at the screen" pose and added into a score. A score of 1.0 or more means you're looking down.
4. Short glances don't count. A roast needs a continuous stretch of looking down, with your face in view. Walking away never triggers one.
5. The calibration slowly follows your posture, so slouching over a long session doesn't cause false alarms.

## Tips

- It works best with the camera in front of you at about screen height. A laptop webcam is fine.
- If the preview says `NO FACE` while you look at your phone, the camera can't see your face at that angle. Lower the camera or tilt it down a bit.
- Roasted by mistake? Click "I wasn't on my phone" in the popup (or press `c` in the preview) to recalibrate, or raise `--trigger`.

## Privacy

Everything runs on your computer. No frames are saved, uploaded or sent anywhere.

## Platforms

- Windows, macOS (Apple Silicon) and Linux (x86_64, ARM64): wherever MediaPipe has wheels.
- Linux with the system Python: install Tk first (`sudo apt install python3-tk`). Minimal installs (servers, containers) also need `libgl1 libegl1 libgles2`.
- macOS: allow camera access for your terminal when asked.

## Development

```bash
uv sync
uv run pytest
uv run ruff check
uv run ruff format --check
uv run noscrolling --preview
```

To release, bump the version (`uv version --bump patch`), commit, then tag and push (`git tag v0.1.1 && git push --tags`). GitHub Actions builds the package and publishes it to PyPI.

## Credits and license

- Face tracking uses Google's [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) model. It is bundled under the Apache License 2.0 ([models/LICENSE](https://github.com/Thomay/noscroll/blob/main/src/noscrolling/models/LICENSE)).
- noscrolling itself is MIT licensed ([LICENSE](https://github.com/Thomay/noscroll/blob/main/LICENSE)).
