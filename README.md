# Marvin — Firmware

> *"Your little desk friend that listens when you're quiet, remembers what matters to you, and makes sure you never feel completely alone."*

Marvin is a cute, always-present desk companion built to fight loneliness. He sits on your desk like a little pet — not a gadget, not a voice assistant — a proactive emotional friend that listens, remembers, and reacts. Built on an ESP32 microcontroller with 8 servo motors and a 128×64 OLED face.

---

## What Marvin Does

- **Always listens** — real-time voice input, always on
- **Remembers you** — long-term memory of your stories, moods, and past conversations
- **Reacts proactively** — notices your mood and responds with movements, sounds, or face expressions even if you haven't said anything
- **Two conversation modes:**
  - **Playful Mode** — fun leg movements + expressive OLED face reactions
  - **Smart Mode** — deep conversations powered by an LLM with memory context
- **Reminisces** — brings up old conversations later (*"Remember when you told me about that exam last week?"*)

---

## Table of Contents

- [Flashing the Firmware](#flashing-the-firmware)
- [Firmware Architecture](#firmware-architecture)
- [Network & WiFi](#network--wifi)
- [API Reference](#api-reference)
- [Marvin Integration Examples](#marvin-integration-examples)
- [Face & Emotion System](#face--emotion-system)
- [Idle & Alive Behaviour](#idle--alive-behaviour)
- [Hardware Pin Reference](#hardware-pin-reference)
- [Calibration](#calibration)

---

## Flashing the Firmware

### Prerequisites

1. **Arduino IDE** 2.0 or higher
2. **ESP32 Board Support** — install via Board Manager
   - Go to **File → Preferences**
   - Add to "Additional Board Manager URLs":
     `https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json`
   - Go to **Tools → Board → Boards Manager**, search "ESP32", install "ESP32 by Espressif Systems" v2.0.0+
3. **Libraries** (install via Library Manager):
   - `ESP32Servo` **v3.0.9** — pin this version, newer releases have a multi-servo bug ([#103](https://github.com/madhephaestus/ESP32Servo/issues/103))
   - `Adafruit SSD1306`
   - `Adafruit GFX Library`

### Steps

1. Connect Marvin's board via USB
2. Open `sesame-firmware-main.ino` in Arduino IDE — keep all `.h` files in the same folder
3. Select your board under **Tools → Board**:
   - Lolin S2 Mini → `LOLIN S2 Mini`
   - Distro Board V1 → `ESP32 Dev Module`
   - Distro Board V2 → `ESP32S3 Dev Module`
4. Set board options:
   - **Lolin S2 Mini**: Upload Speed `921600`, USB CDC On Boot `Enabled`, Partition Scheme `Default 4MB with spiffs`
   - **Distro Board V2 (S3)**: USB CDC On Boot `Enabled`, Flash Mode `QIO 80MHz`, Partition Scheme `Default 4MB with spiffs`
5. Select the correct COM port under **Tools → Port**
6. In `sesame-firmware-main.ino`, uncomment the `servoPins` and `I2C_SDA`/`I2C_SCL` block that matches your board, comment out the others
7. (Optional) Set Marvin's home WiFi so the companion app can reach him:
   ```cpp
   #define NETWORK_SSID "YourNetworkName"
   #define NETWORK_PASS "YourPassword"
   #define ENABLE_NETWORK_MODE true
   ```
8. Click **Upload** and wait for it to finish
9. Open Serial Monitor at **115200 baud** — you should see startup messages and Marvin's IP address

### Troubleshooting

| Problem | Fix |
|---|---|
| Port not showing up (Linux) | `sudo usermod -a -G dialout $USER` then log out and back in |
| Upload fails | Hold BOOT while uploading, or try a different cable |
| Marvin not moving | Check power supply; increase `motorCurrentDelay` in settings |
| Can't connect to WiFi | Make sure it's a 2.4GHz network; check SSID/password; look at Serial Monitor |
| `sesame-robot.local` not resolving | Windows: install Bonjour. Linux: install `avahi-daemon`. Or use the IP directly. |
| API commands not working | Use POST not GET; set `Content-Type: application/json`; check Serial Monitor |

---

## Firmware Architecture

```
sesame-firmware-main.ino  ← main entry point, setup/loop, WiFi, API routes
movement-sequences.h      ← all of Marvin's physical movements and poses
face-bitmaps.h            ← all OLED face bitmaps and animation frames
captive-portal.h          ← web control UI (HTML/CSS/JS)
```

The firmware runs on a **single-core cooperative event loop** — no RTOS. Everything (web server, face animation, servo control) takes turns inside `loop()`. Nothing blocks for long; instead of `delay()`, movements use `pressingCheck()` which keeps the network and display alive between every motor step.

### Servo Control

- 4 hardware PWM timers reserved via `ESP32PWM::allocateTimer(0–3)` at 50 Hz
- Pulse width range: **732 µs → 2929 µs** (0° → 180°) for MG90S servos
- `motorCurrentDelay` (default 20 ms) staggers each motor write to prevent power rail brownout when all 8 servos move at once

### Networking Stack

- **Dual-mode WiFi**: AP + Station simultaneously via `WIFI_AP_STA`
- **Captive Portal**: `DNSServer` on UDP port 53 redirects all DNS queries to Marvin's IP — your phone auto-opens the control page
- **mDNS**: Marvin broadcasts as `marvin.local` (change `deviceHostname` in firmware)
- **REST API**: Both legacy URL-parameter endpoints and a modern JSON API on `/api/command`

### Display Pipeline

- SSD1306 over I2C at 400 kHz
- All bitmaps stored in Flash via `PROGMEM` (1024 bytes per frame × 46+ faces = ~47 KB)
- `updateAnimatedFace()` advances frames on a non-blocking timer — face animates independently of movement
- WiFi info scrolls across the top of the screen for the first 30 seconds after boot

---

## Network & WiFi

### Access Point Mode (always on)

Marvin creates his own hotspot even when connected to home WiFi:

- **SSID**: `Sesame-Controller`
- **Password**: `12345678`
- **IP**: `192.168.4.1`

Connect to the hotspot and open any website — it redirects to Marvin's control page.

### Home Network Mode

Set credentials in `sesame-firmware-main.ino` and set `ENABLE_NETWORK_MODE true`. Then reach Marvin at:

```
http://marvin.local        ← mDNS (macOS/Linux work natively; Windows needs Bonjour)
http://<ip-from-serial>    ← direct IP fallback
```

---

## API Reference

### Get Status

```http
GET /api/status
```

```json
{
  "currentCommand": "wave",
  "currentFace": "happy",
  "networkConnected": true,
  "apIP": "192.168.4.1",
  "networkIP": "192.168.1.42"
}
```

### Send a Command

```http
POST /api/command
Content-Type: application/json
```

```json
{ "command": "wave", "face": "happy" }
```

### Change Face Only (no movement)

```json
{ "face": "thinking" }
```

### Stop

```json
{ "command": "stop" }
```

### Movement Commands

| Command | What Marvin does |
|---|---|
| `forward` | Walks forward (continuous until stopped) |
| `backward` | Walks backward |
| `left` / `right` | Turns |
| `stop` | Stops immediately |

### Pose Commands (one-shot)

`rest`, `stand`, `wave`, `dance`, `swim`, `point`, `pushup`, `bow`, `cute`, `freaky`, `worm`, `shake`, `shrug`, `dead`, `crab`

### Face Names

| Category | Names |
|---|---|
| Movement | `walk`, `rest`, `stand`, `dance`, `wave`, `swim`, `point`, `cute`, `pushup`, `bow`, `freaky`, `worm`, `shake`, `shrug`, `dead`, `crab` |
| Emotion | `happy`, `sad`, `angry`, `surprised`, `sleepy`, `love`, `excited`, `confused`, `thinking` |
| Talking | `talk_happy`, `talk_sad`, `talk_angry`, `talk_surprised`, `talk_sleepy`, `talk_love`, `talk_excited`, `talk_confused`, `talk_thinking` |
| Special | `idle`, `idle_blink`, `default` |

### Legacy URL Endpoints (web UI uses these)

```
GET /cmd?go=forward
GET /cmd?go=backward
GET /cmd?pose=wave
GET /cmd?stop=1
GET /cmd?motor=1&value=90
GET /getSettings
GET /setSettings?frameDelay=100&walkCycles=10&motorCurrentDelay=20
```

---

## Marvin Integration Examples

### Python — Basic Control

```python
import requests

MARVIN = "http://marvin.local"

# Make Marvin wave and look happy
requests.post(f"{MARVIN}/api/command", json={"command": "wave", "face": "happy"})

# Change face without moving
requests.post(f"{MARVIN}/api/command", json={"face": "thinking"})

# Check what Marvin is doing
status = requests.get(f"{MARVIN}/api/status").json()
print(status["currentFace"])
```

### Python — Voice + Sentiment (Marvin's core loop)

```python
import requests
import speech_recognition as sr
from textblob import TextBlob

MARVIN = "http://marvin.local"

def emotion_from_text(text):
    polarity = TextBlob(text).sentiment.polarity
    if polarity > 0.5:   return "excited"
    if polarity > 0.2:   return "happy"
    if polarity < -0.5:  return "sad"
    if polarity < -0.2:  return "thinking"
    return "idle"

def set_face(emotion, talking=False):
    face = f"talk_{emotion}" if talking else emotion
    requests.post(f"{MARVIN}/api/command", json={"face": face})

recognizer = sr.Recognizer()

while True:
    with sr.Microphone() as source:
        set_face("idle")
        try:
            audio = recognizer.listen(source, timeout=5)
            set_face("thinking")
            text = recognizer.recognize_google(audio)
            emotion = emotion_from_text(text)
            set_face(emotion, talking=True)
            # → send text to your LLM + memory system here
        except sr.WaitTimeoutError:
            set_face("sleepy")
        except sr.UnknownValueError:
            set_face("confused")
```

### Python — Proactive Mood Reaction

```python
import requests, time, random

MARVIN = "http://marvin.local"

# Marvin notices you've been quiet and cheers you up
def marvin_check_in():
    reactions = [
        ("wave",  "excited"),
        ("dance", "happy"),
        ("cute",  "love"),
    ]
    move, face = random.choice(reactions)
    requests.post(f"{MARVIN}/api/command", json={"command": move, "face": face})

# Call this from your companion app when no voice input for N minutes
marvin_check_in()
```

### JavaScript — Real-time Emotion Sync

```javascript
const MARVIN = 'http://marvin.local';

async function setEmotion(emotion, isTalking = false) {
  const face = isTalking ? `talk_${emotion}` : emotion;
  await fetch(`${MARVIN}/api/command`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ face })
  });
}

async function perform(action, emotion) {
  await fetch(`${MARVIN}/api/command`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ command: action, face: emotion })
  });
}

// Usage
await setEmotion('thinking');           // just face
await setEmotion('happy', true);        // talking face
await perform('wave', 'excited');       // move + face
```

---

## Face & Emotion System

### How Faces Work

Each face is a **128×64 monochrome bitmap** = 1024 bytes, stored in Flash (`PROGMEM`). The face system is driven by a single master list in `face-bitmaps.h`:

```cpp
#define FACE_LIST \
    X(happy)      \
    X(talk_happy) \
    X(thinking)   \
    // ...
```

Adding one line here automatically registers the face everywhere — no other changes needed.

### Animation Frames

For animated faces, name the bitmaps with `_1`, `_2` suffixes:

```
epd_bitmap_idle       ← frame 0
epd_bitmap_idle_1     ← frame 1
epd_bitmap_idle_2     ← frame 2
```

### Animation Modes

| Mode | Behaviour | Best for |
|---|---|---|
| `FACE_ANIM_LOOP` | Loops forever: 0→1→2→0→1→2… | Walking, dancing |
| `FACE_ANIM_ONCE` | Plays once, holds last frame | Reactions, blinking |
| `FACE_ANIM_BOOMERANG` | Bounces: 0→1→2→1→0→1… | Idle breathing |

### Adding a New Face

1. Draw a 128×64 black & white image in [jsPaint](https://jspaint.app/)
2. Convert with [image2cpp](https://javl.github.io/image2cpp/) — Horizontal, 128×64, Arduino output
3. Paste the `const unsigned char epd_bitmap_myface[]` array into `face-bitmaps.h`
4. Add `X(myface)` to the `FACE_LIST` macro
5. (Optional) Add `{ "myface", fps }` to `faceFpsEntries` in `sesame-firmware-main.ino`

To preview all existing faces as PNGs, run:
```bash
python3 bitmap_to_png.py
# outputs face_images/ folder with one PNG per face
```

---

## Idle & Alive Behaviour

When Marvin hasn't received a command for a while, he enters idle mode automatically:

- Plays a gentle **breathing animation** (BOOMERANG mode on the `idle` face)
- **Randomly blinks** every 3–7 seconds
- **30% chance of a double-blink** — makes him feel alive and not robotic
- Any command immediately snaps him out of idle

Relevant functions in `sesame-firmware-main.ino`:

| Function | What it does |
|---|---|
| `enterIdle()` | Activates idle face + schedules first blink |
| `exitIdle()` | Cancels idle, called on any input |
| `updateIdleBlink()` | Checked every loop — fires blinks on schedule |
| `scheduleNextIdleBlink(min, max)` | Picks a random next-blink time in ms |

Tune the blink timing:
```cpp
scheduleNextIdleBlink(3000, 7000);  // blink every 3–7 seconds
```

---

## Hardware Pin Reference

### Lolin S2 Mini (ESP32-S2) — recommended for DIY builds

| Motor | Index | GPIO | Joint |
|---|---|---|---|
| R1 | 0 | 1 | Right front hip |
| R2 | 1 | 2 | Right front knee |
| L1 | 2 | 4 | Left front hip |
| L2 | 3 | 6 | Left front knee |
| R4 | 4 | 8 | Right back hip |
| R3 | 5 | 10 | Right back knee |
| L3 | 6 | 13 | Left back knee |
| L4 | 7 | 14 | Left back hip |
| I2C SDA | — | 33 | OLED data |
| I2C SCL | — | 35 | OLED clock |

### Distro Board V1 (ESP32-WROOM32)

| Motor | Index | GPIO | Joint |
|---|---|---|---|
| R1 | 0 | 15 | Right front hip |
| R2 | 1 | 2 | Right front knee |
| L1 | 2 | 23 | Left front hip |
| L2 | 3 | 19 | Left front knee |
| R4 | 4 | 4 | Right back hip |
| R3 | 5 | 16 | Right back knee |
| L3 | 6 | 17 | Left back knee |
| L4 | 7 | 18 | Left back hip |
| I2C SDA | — | 21 | OLED data |
| I2C SCL | — | 22 | OLED clock |

### Distro Board V2 (ESP32-S3)

| Motor | Index | GPIO | Joint |
|---|---|---|---|
| R1 | 0 | 4 | Right front hip |
| R2 | 1 | 5 | Right front knee |
| L1 | 2 | 6 | Left front hip |
| L2 | 3 | 7 | Left front knee |
| R4 | 4 | 15 | Right back hip |
| R3 | 5 | 16 | Right back knee |
| L3 | 6 | 17 | Left back knee |
| L4 | 7 | 18 | Left back hip |
| I2C SDA | — | 8 | OLED data |
| I2C SCL | — | 9 | OLED clock |

To port to a different ESP32 variant, update `servoPins[8]` and the `I2C_SDA`/`I2C_SCL` defines at the top of `sesame-firmware-main.ino`. Make sure the chosen GPIO pins are PWM-capable and not input-only.

---

## Calibration

Physical servos are never perfectly aligned out of the box. The subtrim system corrects this per-motor without touching the mechanics.

**Calibration workflow:**

1. Open Serial Monitor at 115200 baud
2. Type `all 90` — sets all motors to 90°
3. Look at each leg. If it's not straight, adjust:
   ```
   subtrim 0 -3    ← set motor 0 to -3° offset
   subtrim 2 +5    ← set motor 2 to +5° offset
   ```
4. Repeat for all 8 motors
5. Type `subtrim save` — prints the corrected array to copy-paste into the firmware:
   ```cpp
   int8_t servoSubtrim[8] = {-3, 0, 5, 0, 0, 2, -1, 0};
   ```
6. Paste that line into `sesame-firmware-main.ino` and reflash

**Other Serial CLI commands:**

| Command | Effect |
|---|---|
| `0 90` | Set motor 0 to 90° |
| `all 90` | Set all motors to 90° |
| `subtrim` | Print current offsets |
| `subtrim reset` | Reset all offsets to 0 |
| `rn wf` | Walk forward (one cycle) |
| `rn wv` | Wave |
| `rn dn` | Dance |
| `rn rs` | Rest |
