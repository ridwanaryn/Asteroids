from array import array
from collections.abc import Callable, Sequence
import math
import random

import pygame

SAMPLE_RATE = 22050
_MAX_AMP = 32767
_CHANNELS = 1
_SAMPLE_SIZE = -16
_BUFFER_SIZE = 512

SOUND_NAMES: tuple[str, ...] = (
    "laser",
    "laser_spread",
    "explosion_small",
    "explosion_medium",
    "explosion_large",
    "player_hit",
    "shield_break",
    "powerup",
    "wave_clear",
    "extra_life",
    "ui_blip",
)


def _clamp_sample(value: float) -> int:
    """Convert a normalized float sample in [-1.0, 1.0] to signed 16-bit PCM."""
    scaled = int(value * _MAX_AMP)
    if scaled > _MAX_AMP:
        return _MAX_AMP
    if scaled < -_MAX_AMP:
        return -_MAX_AMP
    return scaled


def _render_pcm(
    duration: float,
    sample_fn: Callable[[float, float, float], float],
) -> array:
    """Render a mono 16-bit PCM buffer over `duration` seconds.

    `sample_fn(t, progress, dt)` receives elapsed time `t` in seconds,
    normalized progress in `[0.0, 1.0]`, and sample period `dt`.
    """
    n_samples = max(1, int(SAMPLE_RATE * duration))
    dt = 1.0 / SAMPLE_RATE
    denom = max(1, n_samples - 1)
    buf = array("h")
    for i in range(n_samples):
        t = i * dt
        progress = i / denom
        buf.append(_clamp_sample(sample_fn(t, progress, dt)))
    return buf


def _square(phase: float) -> float:
    return 1.0 if (phase % 1.0) < 0.5 else -1.0


def _saw(phase: float) -> float:
    return 2.0 * (phase % 1.0) - 1.0


def _triangle(phase: float) -> float:
    p = phase % 1.0
    return 4.0 * p - 1.0 if p < 0.5 else 3.0 - 4.0 * p


def _sine(phase: float) -> float:
    return math.sin(2.0 * math.pi * phase)


def _sweep_pcm(
    duration: float,
    start_freq: float,
    end_freq: float,
    volume: float,
    decay: float,
    wave_fn: Callable[[float], float],
) -> array:
    """Synthesize a pitch-swept waveform with exponential decay."""
    phase = 0.0

    def sample(_t: float, progress: float, dt: float) -> float:
        nonlocal phase
        freq = start_freq + (end_freq - start_freq) * progress
        phase += freq * dt
        env = math.exp(-decay * progress)
        if progress > 0.85:
            env *= (1.0 - progress) / 0.15
        return wave_fn(phase) * env * volume

    return _render_pcm(duration, sample)


def _explosion_pcm(
    duration: float,
    start_freq: float,
    end_freq: float,
    cutoff: float,
    volume: float,
    seed: int,
) -> array:
    """Synthesize a retro explosion using low-passed noise and sub-bass rumble."""
    rng = random.Random(seed)
    lp = 0.0
    phase = 0.0

    def sample(_t: float, progress: float, dt: float) -> float:
        nonlocal lp, phase
        white = rng.uniform(-1.0, 1.0)
        lp += cutoff * (white - lp)
        freq = start_freq + (end_freq - start_freq) * progress
        phase += freq * dt
        rumble = _triangle(phase) * 0.45
        env = math.exp(-4.2 * progress)
        if progress < 0.03:
            env *= progress / 0.03
        if progress > 0.88:
            env *= (1.0 - progress) / 0.12
        return (lp * 0.8 + rumble) * env * volume

    return _render_pcm(duration, sample)


def _arpeggio_pcm(
    notes: Sequence[tuple[float, float]],
    volume: float,
    wave_fn: Callable[[float], float] = _square,
) -> array:
    """Synthesize a sequence of `(frequency_hz, duration_s)` notes."""
    buf = array("h")
    dt = 1.0 / SAMPLE_RATE
    for freq, note_dur in notes:
        n_samples = max(1, int(SAMPLE_RATE * note_dur))
        denom = max(1, n_samples - 1)
        phase = 0.0
        for i in range(n_samples):
            progress = i / denom
            phase += freq * dt
            env = math.exp(-2.5 * progress)
            if progress < 0.06:
                env *= progress / 0.06
            if progress > 0.85:
                env *= (1.0 - progress) / 0.15
            buf.append(_clamp_sample(wave_fn(phase) * env * volume))
    return buf


def _build_player_hit_pcm() -> array:
    rng = random.Random(101)
    phase = 0.0
    lfo_phase = 0.0

    def sample(_t: float, progress: float, dt: float) -> float:
        nonlocal phase, lfo_phase
        lfo_phase += 28.0 * dt
        wobble = 1.0 + 0.12 * _sine(lfo_phase)
        freq = (420.0 - 350.0 * progress) * wobble
        phase += freq * dt
        noise = rng.uniform(-1.0, 1.0) * 0.35 * math.exp(-5.0 * progress)
        tone = (_saw(phase) * 0.6 + _square(phase * 0.5) * 0.4) * 0.7
        env = math.exp(-3.2 * progress)
        if progress > 0.88:
            env *= (1.0 - progress) / 0.12
        return (tone + noise) * env * 0.42

    return _render_pcm(0.42, sample)


def _build_shield_break_pcm() -> array:
    rng = random.Random(202)
    phase = 0.0
    mod_phase = 0.0

    def sample(_t: float, progress: float, dt: float) -> float:
        nonlocal phase, mod_phase
        mod_phase += 42.0 * dt
        freq = (1350.0 - 1080.0 * (progress ** 0.7)) + 160.0 * _square(mod_phase)
        phase += max(80.0, freq) * dt
        shimmer = _square(phase) * 0.55 + _sine(phase * 1.5) * 0.35
        crackle = rng.uniform(-1.0, 1.0) * 0.25 * math.exp(-6.0 * progress)
        env = math.exp(-3.8 * progress)
        if progress > 0.88:
            env *= (1.0 - progress) / 0.12
        return (shimmer + crackle) * env * 0.38

    return _render_pcm(0.30, sample)


def _synthesize_all_buffers() -> dict[str, array]:
    """Build raw 16-bit mono PCM buffers for all 11 retro sound effects."""
    return {
        "laser": _sweep_pcm(
            duration=0.11,
            start_freq=920.0,
            end_freq=210.0,
            volume=0.34,
            decay=4.8,
            wave_fn=lambda p: _square(p) * 0.65 + _saw(p) * 0.35,
        ),
        "laser_spread": _sweep_pcm(
            duration=0.14,
            start_freq=1160.0,
            end_freq=260.0,
            volume=0.36,
            decay=4.2,
            wave_fn=lambda p: _square(p) * 0.55 + _triangle(p * 1.5) * 0.45,
        ),
        "explosion_small": _explosion_pcm(
            duration=0.18,
            start_freq=140.0,
            end_freq=45.0,
            cutoff=0.28,
            volume=0.45,
            seed=11,
        ),
        "explosion_medium": _explosion_pcm(
            duration=0.32,
            start_freq=110.0,
            end_freq=35.0,
            cutoff=0.20,
            volume=0.52,
            seed=22,
        ),
        "explosion_large": _explosion_pcm(
            duration=0.52,
            start_freq=90.0,
            end_freq=24.0,
            cutoff=0.14,
            volume=0.60,
            seed=33,
        ),
        "player_hit": _build_player_hit_pcm(),
        "shield_break": _build_shield_break_pcm(),
        "powerup": _arpeggio_pcm(
            notes=[
                (523.25, 0.06),
                (659.25, 0.06),
                (783.99, 0.06),
                (1046.50, 0.10),
            ],
            volume=0.35,
            wave_fn=lambda p: _square(p) * 0.6 + _triangle(p) * 0.4,
        ),
        "wave_clear": _arpeggio_pcm(
            notes=[
                (392.00, 0.09),
                (493.88, 0.09),
                (587.33, 0.09),
                (783.99, 0.21),
            ],
            volume=0.38,
            wave_fn=lambda p: _square(p) * 0.55 + _triangle(p) * 0.45,
        ),
        "extra_life": _arpeggio_pcm(
            notes=[
                (659.25, 0.075),
                (783.99, 0.075),
                (1318.51, 0.075),
                (1046.50, 0.075),
                (1174.66, 0.075),
                (1567.98, 0.13),
            ],
            volume=0.36,
            wave_fn=lambda p: _square(p) * 0.65 + _sine(p) * 0.35,
        ),
        "ui_blip": _sweep_pcm(
            duration=0.055,
            start_freq=880.0,
            end_freq=1120.0,
            volume=0.28,
            decay=5.0,
            wave_fn=lambda p: _square(p) * 0.5 + _sine(p) * 0.5,
        ),
    }


class SoundManager:
    """Synthesizes and plays retro arcade PCM sound effects via pygame.mixer."""

    def __init__(self, enabled: bool = True) -> None:
        self.enabled: bool = bool(enabled)
        self.muted: bool = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}

        if not self.enabled:
            return

        try:
            current_init = pygame.mixer.get_init()
            expected = (SAMPLE_RATE, _SAMPLE_SIZE, _CHANNELS)
            if current_init is not None and current_init != expected:
                pygame.mixer.quit()
            pygame.mixer.init(
                frequency=SAMPLE_RATE,
                size=_SAMPLE_SIZE,
                channels=_CHANNELS,
                buffer=_BUFFER_SIZE,
            )
            for name, buf in _synthesize_all_buffers().items():
                self.sounds[name] = pygame.mixer.Sound(buffer=buf)
        except pygame.error:
            self.enabled = False
            self.sounds.clear()

    def play(self, name: str) -> None:
        """Play a named sound effect if enabled, unmuted, and registered."""
        if not self.enabled or self.muted:
            return
        sound = self.sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except pygame.error:
                pass

    def toggle_mute(self) -> bool:
        """Toggle mute state and return the new `muted` boolean."""
        self.muted = not self.muted
        return self.muted

    def set_muted(self, muted: bool) -> None:
        """Explicitly set the mute state."""
        self.muted = bool(muted)
