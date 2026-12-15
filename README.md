# Asteroids

> A Neon Arcade Vector edition of the classic arcade shooter, built with Python and Pygame.

Pilot a glowing cyan vector starfighter through escalating waves of jagged rotating
asteroids. Chain rapid kills for combo multipliers, collect tactical power-ups,
synthesized retro sound effects, and climb the persistent Top-5 high score leaderboard.

## Features

- **Neon Arcade Vector visuals:** 3-layer parallax starfield, glowing vector ship with
  flickering dual-layer thruster flame, jagged rotating asteroids, particle sparks,
  shard debris, expanding shockwaves, rising score popups, and camera screen shake.
- **Smooth arcade physics & weapons:** velocity-based thrust/reverse with
  frame-rate-independent exponential drag, toroidal screen wrapping with seamless
  edge-mirror rendering, fair shrunk player hitbox (`0.78x`), and nose-tip lasers
  with forward velocity inheritance.
- **Power-ups:**
  - **Shield** — absorbs a single asteroid hit with a shatter burst and grace invulnerability.
  - **Rapid Fire** — halves firing cooldown for 8 seconds.
  - **Spread Shot** — fires a 3-way laser fan (`-14°`, `0°`, `+14°`) for 8 seconds.
- **Wave progression & combo scoring:** clearing waves awards escalating bonuses and
  spawns faster, larger waves safely away from the player; rapid hits build up to a
  `x5` score multiplier, with an extra life (`1-UP`) every `10,000` points (up to `5` lives).
- **Synthesized retro SFX:** pure-Python 16-bit mono PCM arcade audio (`sound.py`) with
  zero external asset dependencies and instant mute toggling (`M`).
- **Full game flow & persistent leaderboard:** live Title Screen, Pause Menu, Game Over
  stats & highlighted Top-5 leaderboard persisted to `highscores.json`.
- **Opt-in JSONL telemetry:** pass `--log` to record `game_state.jsonl` and
  `game_events.jsonl`.

## Tech stack

| Technology | Purpose |
| --- | --- |
| Python 3.13+ | Application language |
| [Pygame](https://www.pygame.org/) 2.6.1 | Window management, input, timing, drawing, sprites, and PCM audio |
| `pygame.sprite.Group` | Update and collision group management |
| `pygame.Vector2` | Position, velocity, rotation, and collision math |
| `uv` or `pip` | Dependency and virtual-environment management |

## Controls

| Key | Action |
| --- | --- |
| `W` / `Up` | Forward thrust |
| `S` / `Down` | Reverse thrust |
| `A` / `Left` | Rotate left |
| `D` / `Right` | Rotate right |
| `Space` | Fire / Start run (on Title or Game Over) |
| `Enter` | Start / Restart run (on Title or Game Over) |
| `P` / `Esc` | Pause / Resume (or return to Title on Game Over) |
| `R` | Restart run (when Paused or on Game Over) |
| `T` | Return to Title Screen (when Paused or on Game Over) |
| `M` | Toggle audio mute (any state) |
| `F11` | Toggle fullscreen |
| `Q` / Close window | Quit |

## Requirements

- Python **3.13 or newer**
- A desktop environment capable of opening a Pygame window
- Internet access the first time dependencies are installed

## Run the game

### Option A: Using `uv` (recommended)

```bash
git clone https://github.com/ridwanaryn/Asteroids.git
cd Asteroids
uv sync
uv run python main.py
```

Pass `--log` to enable JSONL state and event logging:

```bash
uv run python main.py --log
```

### Option B: Using Python and `pip`

```bash
git clone https://github.com/ridwanaryn/Asteroids.git
cd Asteroids

python3 -m venv .venv
source .venv/bin/activate       # macOS/Linux
# .venv\Scripts\activate        # Windows PowerShell

python -m pip install --upgrade pip
python -m pip install pygame==2.6.1
python main.py
```

## Running tests

Run the full headless `unittest` suite:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run python -m unittest discover -s tests -v
```

## Project structure

```text
.
├── main.py          # CLI argument parsing (--log), Pygame setup, and main loop
├── game.py          # Game state machine, collisions, scoring, waves, and rendering
├── constants.py     # Consolidated Neon Arcade Vector palette and gameplay constants
├── circleshape.py   # Shared sprite base class, fair hitboxes, and toroidal wrapping
├── player.py        # Player physics, weapons, power-up timers, and vector rendering
├── shot.py          # Glowing laser bolt projectiles with lifetime expiration
├── asteroid.py      # Jagged rotating asteroids, scoring, and splitting
├── asteroidfield.py # Wave spawner with safe player distance and background fields
├── powerup.py       # Collectible Shield, Rapid Fire, and Spread Shot pickups
├── effects.py       # Parallax Starfield, ParticleSystem, FloatingTextManager, ScreenShake
├── sound.py         # Pure-Python 16-bit PCM retro arcade sound synthesizer
├── ui.py            # Neon HUD, Title Screen, Pause Modal, and Game Over Leaderboard UI
├── highscores.py    # Persistent Top-5 JSON high score manager
├── logger.py        # Opt-in JSONL state and event logging
└── tests/           # Headless unit and integration tests across all 7 modules
```

## Runtime files

- `highscores.json` — persistent Top-5 high scores (ignored by Git)
- `game_state.jsonl` — periodic snapshots when `--log` is enabled (ignored by Git)
- `game_events.jsonl` — gameplay events when `--log` is enabled (ignored by Git)

## License

This project is a learning-oriented game prototype. Add a license file before
redistributing it if you intend to publish or reuse the code.
