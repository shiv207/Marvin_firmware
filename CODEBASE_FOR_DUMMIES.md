# Sesame Robot — Codebase for Dummies 🤖

> Read this if you're new. No jargon. No fluff. Just what the code actually does.

---

## What is this robot?

A small 4-legged robot (quadruped) with:
- **8 servo motors** that move its legs
- **A tiny screen** on its face (OLED display)
- **WiFi** so you can control it from your phone or a Python script

The brain is an **ESP32** microcontroller — basically a tiny computer that runs all the code.

---

## The 5 Files You Need to Know

```
sesame-firmware-main.ino  ← THE BRAIN. Start here.
movement-sequences.h      ← All the moves (walk, wave, dance...)
face-bitmaps.h            ← All the face images
captive-portal.h          ← The web control page (HTML/CSS/JS)
README.md                 ← Setup and flashing instructions
```

---

## File 1 — `sesame-firmware-main.ino`

This is the main file. Everything starts and loops here.

### The two most important functions

**`setup()`** — runs once when the robot turns on:
```
1. Start serial port (for debugging via USB)
2. Start the OLED screen
3. Connect to WiFi (or create its own WiFi hotspot)
4. Start the web server
5. Attach all 8 servo motors
6. Show the "rest" face on screen
```

**`loop()`** — runs forever, over and over:
```
1. Check for new web requests (someone pressed a button)
2. Update the face animation
3. Handle random idle blinking
4. If there's a command → run the matching movement
5. Check if someone typed in the Serial monitor
```

Think of `loop()` like a security guard walking in circles checking things. It never stops.

---

### The global variables that matter

These are the "memory" of the robot. The most important ones:

| Variable | What it does |
|---|---|
| `currentCommand` | What the robot is doing right now (e.g. `"forward"`, `"wave"`, `""` = nothing) |
| `currentFaceName` | Which face is showing (e.g. `"happy"`, `"idle"`) |
| `servos[8]` | The 8 servo motor objects |
| `servoPins[8]` | Which ESP32 pin each motor is plugged into |
| `servoSubtrim[8]` | Calibration offsets — fixes wobbly motors |
| `frameDelay` | How long between each step when walking (milliseconds) |
| `motorCurrentDelay` | Tiny pause between each motor move (stops power brownouts) |

---

### The key helper functions

**`setServoAngle(motor, angle)`**
> Moves one motor to a specific angle (0–180°).
> Also adds the calibration offset and waits `motorCurrentDelay` ms so the power supply doesn't collapse.

```
setServoAngle(0, 90);   // Move motor 0 to 90 degrees (straight up)
setServoAngle(R1, 135); // Same thing but using a named motor (R1 = right front hip)
```

**`pressingCheck(command, ms)`**
> Waits for `ms` milliseconds BUT keeps checking if you're still pressing the button.
> If you release the button, the robot stops and stands up.
> This is why walking stops the moment you let go.

**`delayWithFace(ms)`**
> Waits `ms` milliseconds while keeping the face animated and web server alive.
> Used in poses (wave, dance etc.) where you want a fixed pause.

**`setFace("happy")`**
> Changes the face on the OLED screen.
> You can call this any time — even while the robot is moving.

---

### How commands work

When you press "Wave" on the web page, this happens:

```
Browser → sends GET /cmd?pose=wave
         ↓
handleCommandWeb() → sets currentCommand = "wave"
         ↓
loop() sees currentCommand == "wave" → calls runWavePose()
         ↓
runWavePose() moves the motors and shows the wave face
         ↓
When done → sets currentCommand = ""
```

That's the whole flow. The web handler just *sets a variable*. The loop *acts on it*.

---

## File 2 — `movement-sequences.h`

This file contains every single move the robot knows.

### Motor names

There are 8 motors. They have names so the code is readable:

```
R = Right side    L = Left side
1/2 = Hip joint   3/4 = Knee joint

         FRONT
    [ R1 ]      [ L1 ]   ← front hips
    [ R2 ]      [ L2 ]   ← front knees
    [ R3 ]      [ L3 ]   ← back knees
    [ R4 ]      [ L4 ]   ← back hips
         BACK
```

In code: `R1=0, R2=1, L1=2, L2=3, R4=4, R3=5, L3=6, L4=7`

### Example — the wave pose

```cpp
// Simplified version of runWavePose()
runStandPose(0);          // Stand up first
setServoAngle(L3, 180);  // Raise one leg
delayWithFace(300);       // Hold for 300ms
setServoAngle(L3, 100);  // Lower slightly
delayWithFace(300);       // Hold
// ...repeat a few times
runStandPose(1);          // Return to stand
```

Every pose is just: move these motors → wait → move these motors → wait → done.

### Example — walking

Walking uses `pressingCheck()` instead of `delayWithFace()`:

```cpp
for (int i = 0; i < walkCycles; i++) {
    setServoAngle(R3, 135);  // Lift right-back knee
    setServoAngle(L3, 0);    // Lift left-back knee
    
    if (!pressingCheck("forward", frameDelay)) return;  // Stop if button released!
    
    setServoAngle(R1, 180);  // Swing right-front hip
    // ...
}
```

The `if (!pressingCheck(...)) return;` line after every step is what makes walking **immediately stop** when you release the button.

### Animation modes (3 types)

| Mode | What it does | Used for |
|---|---|---|
| `FACE_ANIM_LOOP` | Repeats forever: 1→2→3→1→2→3... | Walking, dancing |
| `FACE_ANIM_ONCE` | Plays once and stops on last frame | Waving, blinking |
| `FACE_ANIM_BOOMERANG` | Bounces: 1→2→3→2→1→2→3... | Idle breathing |

---

## File 3 — `face-bitmaps.h`

This file stores all the face images as raw pixel data.

### What a face looks like in code

Each face is a 128×64 grid of black or white pixels — 1024 bytes total.

```cpp
// "happy" face — just the first few bytes shown
const unsigned char epd_bitmap_happy [] PROGMEM = {
    0x00, 0x00, ...   // mostly black rows at the top
    0x07, 0x80, ...   // eyes start to appear here
    // ... 1024 bytes total
};
```

`PROGMEM` means "store this in Flash memory, not RAM." This matters because 37 faces × 1024 bytes = ~37KB. Flash has 4MB. RAM only has ~320KB. Without `PROGMEM`, the robot would run out of memory.

### The face list — the clever part

Instead of registering each face manually in 4 different places, there's one master list:

```cpp
#define FACE_LIST \
    X(walk)       \
    X(rest)       \
    X(happy)      \
    X(talk_happy) \
    // ... 37 faces total
```

The code uses this list to automatically create:
- The bitmap arrays
- The lookup table
- The frame pointer arrays

**To add a new face:** just add `X(my_face)` to this list + paste the bitmap data. That's it.

### Animated faces

Some faces have multiple frames (for animations). They're named with `_1`, `_2`, etc.:

```
epd_bitmap_idle      ← frame 0 (base frame)
epd_bitmap_idle_1    ← frame 1
epd_bitmap_idle_2    ← frame 2
```

The code automatically detects how many frames exist and animates them.

---

## File 4 — `captive-portal.h`

This is the entire web control interface — stored as one giant HTML string inside the firmware.

### What's inside

- A **D-pad** (up/down/left/right) for movement
- Buttons for all 15 poses (Wave, Dance, Bow, etc.)
- A **settings panel** (frame delay, walk speed, motor delay)
- **Manual motor sliders** — drag to move each motor individually
- **Gamepad support** — plug in a USB gamepad and control the robot with it

### How the web UI talks to the robot

Every button press sends a simple HTTP request:

```
Press "Wave"     → GET /cmd?pose=wave
Press forward    → GET /cmd?go=forward
Release forward  → GET /cmd?stop=1
Drag motor 1     → GET /cmd?motor=1&value=90
```

The web page uses JavaScript `fetch()` to send these in the background, so the page never reloads.

---

## WiFi — Two modes

### Mode 1: Access Point (default)
The robot creates its own WiFi network.
- Connect your phone to **"Sesame-Controller"** (password: `12345678`)
- Open any website → it redirects to the robot's control page
- This trick (called a **captive portal**) is the same as hotel WiFi login screens

### Mode 2: Join your home WiFi (optional)
Set these in `sesame-firmware-main.ino`:
```cpp
#define NETWORK_SSID "YourWiFiName"
#define NETWORK_PASS "YourPassword"
#define ENABLE_NETWORK_MODE true
```
Then access the robot at `http://sesame-robot.local` from anywhere on your network.
This is needed for the Python companion app and voice control.

---

## The JSON API (for Python scripts)

Once on your home network, you can send commands from Python:

```python
import requests

# Make the robot wave with a happy face
requests.post("http://sesame-robot.local/api/command", json={
    "command": "wave",
    "face": "happy"
})

# Change face only (no movement)
requests.post("http://sesame-robot.local/api/command", json={
    "face": "excited"
})

# Check what the robot is doing
status = requests.get("http://sesame-robot.local/api/status").json()
print(status["currentFace"])  # → "excited"
```

---

## Calibration — Fixing Wobbly Motors

Physical motors are never perfectly accurate. The subtrim system fixes this.

**How to calibrate:**
1. Open Serial Monitor (115200 baud) in Arduino IDE
2. Type `0 90` → sets motor 0 to 90°. Look at the leg.
3. If it's not straight, type `subtrim 0 -3` (adjust by -3°)
4. Repeat for all 8 motors
5. Type `subtrim save` → it prints the corrected values
6. Copy those values into the firmware and reflash

---

## The Idle System

When the robot hasn't received a command for a while, it enters **idle mode**:

1. Shows a gentle breathing face animation (BOOMERANG mode)
2. Randomly blinks every 3–7 seconds
3. Sometimes does a **double-blink** (30% chance) — makes it feel alive
4. Any button press immediately exits idle

---

## Quick Reference — Serial CLI Commands

Connect USB, open Serial Monitor at 115200 baud:

| Command | What it does |
|---|---|
| `rn wf` | Walk forward |
| `rn wb` | Walk backward |
| `rn wv` | Wave |
| `rn dn` | Dance |
| `0 90` | Set motor 0 to 90° |
| `all 90` | Set ALL motors to 90° |
| `subtrim 2 -5` | Set motor 2 calibration to -5° |
| `subtrim save` | Print calibration code to copy |
| `subtrim reset` | Reset all calibration to 0 |

---

## How It All Connects — One Diagram

```
You press button on web page
        ↓
Browser sends HTTP request to robot
        ↓
handleCommandWeb() sets currentCommand = "wave"
        ↓
loop() runs continuously:
  ├─ server.handleClient()     → checks for new web requests
  ├─ updateAnimatedFace()      → advances face animation frames
  ├─ updateIdleBlink()         → handles random blinking
  └─ if currentCommand != ""   → runs the movement function
              ↓
        runWavePose()
              ↓
        setServoAngle(motor, angle)  × many times
              ↓
        Motor physically moves
              ↓
        setFace("wave") updates OLED screen
              ↓
        When done → currentCommand = ""
```

---

## 3 Things to Remember

1. **`loop()` never stops.** Everything runs through it. Web server, face animations, movement — all taking turns.

2. **`pressingCheck()` is what makes walking interruptible.** Without it, starting a walk would mean the robot finishes the whole cycle before stopping.

3. **`PROGMEM` saves RAM.** Face bitmaps live in Flash. If you add lots of new faces without `PROGMEM`, the robot will crash at startup.

---

*That's it. You now understand the whole codebase. 🎉*
