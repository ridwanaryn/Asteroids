from __future__ import annotations

from dataclasses import dataclass
import math
import random

import pygame

import constants

SCREEN_WIDTH = getattr(constants, "SCREEN_WIDTH", 1280)
SCREEN_HEIGHT = getattr(constants, "SCREEN_HEIGHT", 720)


def _clamp_byte(value: float) -> int:
    return max(0, min(255, int(round(value))))


def _clamp_color(color: tuple[int, int, int] | list[int]) -> tuple[int, int, int]:
    return (_clamp_byte(color[0]), _clamp_byte(color[1]), _clamp_byte(color[2]))


def _scale_color(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        _clamp_byte(color[0] * factor),
        _clamp_byte(color[1] * factor),
        _clamp_byte(color[2] * factor),
    )


def _brighten(color: tuple[int, int, int], amount: float = 0.5) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, amount))
    return (
        _clamp_byte(color[0] + (255 - color[0]) * t),
        _clamp_byte(color[1] + (255 - color[1]) * t),
        _clamp_byte(color[2] + (255 - color[2]) * t),
    )


def _to_vec2(pos: pygame.Vector2 | tuple[float, float] | list[float]) -> pygame.Vector2:
    return pygame.Vector2(pos[0], pos[1]) if not isinstance(pos, pygame.Vector2) else pos.copy()


def _safe_direction(
    direction: pygame.Vector2 | tuple[float, float] | list[float],
    fallback: tuple[float, float] = (1.0, 0.0),
) -> pygame.Vector2:
    vec = _to_vec2(direction)
    if vec.length_squared() <= 1e-8:
        return pygame.Vector2(fallback)
    return vec.normalize()


def _make_shard_polygon(vertices: int = 4) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    for i in range(vertices):
        base_angle = (2.0 * math.pi * i) / vertices
        jitter_angle = base_angle + random.uniform(-0.32, 0.32)
        radius = random.uniform(0.55, 1.1)
        points.append((math.cos(jitter_angle) * radius, math.sin(jitter_angle) * radius))
    return points


@dataclass
class Star:
    """Single background star belonging to a parallax depth layer."""

    x: float
    y: float
    layer: int
    size: int
    color: tuple[int, int, int]
    twinkle_phase: float
    twinkle_speed: float


class Starfield:
    """Three-layer parallax neon starfield with ambient drift and camera reaction."""

    _LAYER_PARALLAX = (0.03, 0.07, 0.14)
    _LAYER_DRIFT = (
        pygame.Vector2(-8.0, 2.5),
        pygame.Vector2(-16.0, 5.0),
        pygame.Vector2(-28.0, 8.5),
    )
    _LAYER_COLORS = (
        ((105, 125, 165), (125, 145, 185), (90, 115, 155)),
        ((155, 185, 225), (130, 200, 235), (185, 205, 235)),
        ((220, 240, 255), (170, 240, 255), (240, 248, 255)),
    )

    def __init__(self, width: int = SCREEN_WIDTH, height: int = SCREEN_HEIGHT, count: int = 110) -> None:
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self.count = max(0, int(count))
        self.stars: list[Star] = []
        self._populate()

    def _populate(self) -> None:
        for i in range(self.count):
            if i < 3:
                layer = i
            else:
                roll = random.random()
                if roll < 0.52:
                    layer = 0
                elif roll < 0.84:
                    layer = 1
                else:
                    layer = 2
            size = 1 if layer == 0 else (random.choice((1, 2)) if layer == 1 else random.choice((2, 2, 3)))
            color = random.choice(self._LAYER_COLORS[layer])
            self.stars.append(
                Star(
                    x=random.uniform(0.0, self.width),
                    y=random.uniform(0.0, self.height),
                    layer=layer,
                    size=size,
                    color=color,
                    twinkle_phase=random.uniform(0.0, math.tau),
                    twinkle_speed=random.uniform(1.4, 3.8),
                )
            )

    def update(self, dt: float, camera_vel: pygame.Vector2 | None = None) -> None:
        """Advance ambient drift, parallax motion, twinkle, and wrap stars toroidally."""
        if dt <= 0.0:
            return
        cam = _to_vec2(camera_vel) if camera_vel is not None else pygame.Vector2(0.0, 0.0)
        for star in self.stars:
            drift = self._LAYER_DRIFT[star.layer]
            parallax = self._LAYER_PARALLAX[star.layer]
            star.x = (star.x + (drift.x - cam.x * parallax) * dt) % self.width
            star.y = (star.y + (drift.y - cam.y * parallax) * dt) % self.height
            star.twinkle_phase = (star.twinkle_phase + star.twinkle_speed * dt) % math.tau

    def draw(self, screen: pygame.Surface) -> None:
        """Render all parallax star layers onto the target surface."""
        for star in self.stars:
            twinkle = 0.76 + 0.24 * math.sin(star.twinkle_phase)
            color = _scale_color(star.color, twinkle)
            ix = int(star.x) % self.width
            iy = int(star.y) % self.height
            if star.size <= 1:
                screen.fill(color, (ix, iy, 1, 1))
            else:
                pygame.draw.circle(screen, color, (ix, iy), star.size - 0.5)
                if star.layer == 2 and star.size >= 3:
                    glint = _scale_color(color, 0.55)
                    pygame.draw.line(screen, glint, (ix - 3, iy), (ix + 3, iy), 1)
                    pygame.draw.line(screen, glint, (ix, iy - 3), (ix, iy + 3), 1)


@dataclass
class Particle:
    """Velocity-driven spark or rotating polygon shard with drag and lifetime decay."""

    pos: pygame.Vector2
    vel: pygame.Vector2
    color: tuple[int, int, int]
    size: float
    lifetime: float
    age: float = 0.0
    drag: float = 2.5
    kind: str = "spark"
    angle: float = 0.0
    spin: float = 0.0
    shape: list[tuple[float, float]] | None = None

    @property
    def is_alive(self) -> bool:
        return self.age < self.lifetime

    @property
    def life_ratio(self) -> float:
        if self.lifetime <= 0.0:
            return 0.0
        return max(0.0, 1.0 - (self.age / self.lifetime))


@dataclass
class Shockwave:
    """Expanding neon ring effect with smooth ease-out radius and alpha fade."""

    pos: pygame.Vector2
    max_radius: float
    color: tuple[int, int, int]
    duration: float = 0.4
    age: float = 0.0
    start_radius: float = 4.0
    width: int = 2

    @property
    def is_alive(self) -> bool:
        return self.age < self.duration

    @property
    def progress(self) -> float:
        if self.duration <= 0.0:
            return 1.0
        return max(0.0, min(1.0, self.age / self.duration))

    @property
    def current_radius(self) -> float:
        eased = 1.0 - (1.0 - self.progress) ** 2
        return self.start_radius + (self.max_radius - self.start_radius) * eased

    @property
    def alpha(self) -> int:
        return _clamp_byte(235 * (1.0 - self.progress) ** 1.3)


class ParticleSystem:
    """Manages sparks, rotating shard debris, and expanding neon shockwave rings."""

    def __init__(self) -> None:
        self.particles: list[Particle] = []
        self.shockwaves: list[Shockwave] = []
        self._fx_surface: pygame.Surface | None = None

    def clear(self) -> None:
        """Remove all active particles and shockwaves."""
        self.particles.clear()
        self.shockwaves.clear()

    def _emit_radial_sparks(
        self,
        pos: pygame.Vector2,
        count: int,
        speed_range: tuple[float, float],
        size_range: tuple[float, float],
        life_range: tuple[float, float],
        colors: tuple[tuple[int, int, int], ...],
        drag: float = 2.6,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(*speed_range)
            vel = pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed)
            self.particles.append(
                Particle(
                    pos=pos.copy(),
                    vel=vel,
                    color=_clamp_color(random.choice(colors)),
                    size=random.uniform(*size_range),
                    lifetime=random.uniform(*life_range),
                    drag=drag,
                    kind="spark",
                )
            )

    def _emit_cone_sparks(
        self,
        pos: pygame.Vector2,
        direction: pygame.Vector2,
        spread_deg: float,
        count: int,
        speed_range: tuple[float, float],
        size_range: tuple[float, float],
        life_range: tuple[float, float],
        colors: tuple[tuple[int, int, int], ...],
        drag: float = 3.2,
    ) -> None:
        base_dir = _safe_direction(direction)
        for _ in range(count):
            offset_deg = random.uniform(-spread_deg, spread_deg)
            vel = base_dir.rotate(offset_deg) * random.uniform(*speed_range)
            self.particles.append(
                Particle(
                    pos=pos.copy(),
                    vel=vel,
                    color=_clamp_color(random.choice(colors)),
                    size=random.uniform(*size_range),
                    lifetime=random.uniform(*life_range),
                    drag=drag,
                    kind="spark",
                )
            )

    def _emit_shards(
        self,
        pos: pygame.Vector2,
        count: int,
        speed_range: tuple[float, float],
        size_range: tuple[float, float],
        life_range: tuple[float, float],
        color: tuple[int, int, int],
        drag: float = 1.6,
    ) -> None:
        base_color = _clamp_color(color)
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(*speed_range)
            vel = pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed)
            self.particles.append(
                Particle(
                    pos=pos.copy(),
                    vel=vel,
                    color=base_color,
                    size=random.uniform(*size_range),
                    lifetime=random.uniform(*life_range),
                    drag=drag,
                    kind="shard",
                    angle=random.uniform(0.0, 360.0),
                    spin=random.uniform(-340.0, 340.0),
                    shape=_make_shard_polygon(random.choice((3, 4))),
                )
            )

    def emit_asteroid_explosion(
        self,
        pos: pygame.Vector2 | tuple[float, float],
        radius: float,
        color: tuple[int, int, int] = (150, 210, 255),
    ) -> None:
        """Spawn sparks, rotating debris shards, and a shockwave for an asteroid break."""
        origin = _to_vec2(pos)
        base_color = _clamp_color(color)
        r = max(12.0, float(radius))
        spark_count = max(12, min(42, int(r * 0.65)))
        shard_count = max(4, min(14, int(r * 0.22)))
        palette = (base_color, _brighten(base_color, 0.5), (255, 255, 255))

        self._emit_radial_sparks(
            origin,
            count=spark_count,
            speed_range=(70.0, 180.0 + r * 2.5),
            size_range=(1.8, 3.8),
            life_range=(0.28, 0.65),
            colors=palette,
            drag=2.4,
        )
        self._emit_shards(
            origin,
            count=shard_count,
            speed_range=(45.0, 130.0 + r * 1.4),
            size_range=(max(3.5, r * 0.14), max(6.0, r * 0.26)),
            life_range=(0.45, 0.85),
            color=base_color,
            drag=1.5,
        )
        self.emit_shockwave(origin, max_radius=r * 2.1, color=base_color, duration=0.35)

    def emit_ship_explosion(self, pos: pygame.Vector2 | tuple[float, float]) -> None:
        """Spawn a dramatic multi-layered neon explosion for player ship destruction."""
        origin = _to_vec2(pos)
        palette = ((0, 240, 255), (255, 190, 75), (255, 110, 80), (255, 255, 255))
        self._emit_radial_sparks(
            origin,
            count=42,
            speed_range=(80.0, 340.0),
            size_range=(2.2, 4.8),
            life_range=(0.35, 0.95),
            colors=palette,
            drag=2.0,
        )
        self._emit_shards(
            origin,
            count=12,
            speed_range=(55.0, 210.0),
            size_range=(5.0, 11.0),
            life_range=(0.55, 1.05),
            color=(0, 240, 255),
            drag=1.3,
        )
        self.emit_shockwave(origin, max_radius=110.0, color=(0, 240, 255), duration=0.45)
        self.emit_shockwave(origin, max_radius=72.0, color=(255, 165, 65), duration=0.32)

    def emit_muzzle_flash(
        self,
        pos: pygame.Vector2 | tuple[float, float],
        direction: pygame.Vector2 | tuple[float, float],
        color: tuple[int, int, int] = (0, 240, 255),
    ) -> None:
        """Spawn directional muzzle flash sparks from a weapon barrel."""
        origin = _to_vec2(pos)
        base_color = _clamp_color(color)
        palette = (base_color, _brighten(base_color, 0.65), (255, 255, 255))
        self._emit_cone_sparks(
            origin,
            direction=_to_vec2(direction),
            spread_deg=32.0,
            count=7,
            speed_range=(110.0, 260.0),
            size_range=(1.6, 3.2),
            life_range=(0.08, 0.18),
            colors=palette,
            drag=6.5,
        )

    def emit_thruster(
        self,
        pos: pygame.Vector2 | tuple[float, float],
        backward_dir: pygame.Vector2 | tuple[float, float],
    ) -> None:
        """Spawn hot orange/gold exhaust sparks opposite the ship heading."""
        origin = _to_vec2(pos)
        palette = ((255, 145, 45), (255, 210, 75), (255, 95, 45))
        self._emit_cone_sparks(
            origin,
            direction=_to_vec2(backward_dir),
            spread_deg=22.0,
            count=3,
            speed_range=(90.0, 195.0),
            size_range=(1.6, 3.0),
            life_range=(0.14, 0.28),
            colors=palette,
            drag=4.0,
        )

    def emit_powerup_pickup(
        self,
        pos: pygame.Vector2 | tuple[float, float],
        color: tuple[int, int, int],
    ) -> None:
        """Spawn celebratory burst and ring when collecting a power-up."""
        origin = _to_vec2(pos)
        base_color = _clamp_color(color)
        palette = (base_color, _brighten(base_color, 0.6), (255, 255, 255))
        self._emit_radial_sparks(
            origin,
            count=22,
            speed_range=(70.0, 210.0),
            size_range=(2.0, 3.8),
            life_range=(0.25, 0.55),
            colors=palette,
            drag=3.0,
        )
        self.emit_shockwave(origin, max_radius=68.0, color=base_color, duration=0.35)

    def emit_shield_break(self, pos: pygame.Vector2 | tuple[float, float]) -> None:
        """Spawn electric cyan shards and shockwave when a ship shield absorbs a hit."""
        origin = _to_vec2(pos)
        shield_color = (60, 235, 255)
        palette = (shield_color, (165, 245, 255), (255, 255, 255))
        self._emit_radial_sparks(
            origin,
            count=26,
            speed_range=(90.0, 250.0),
            size_range=(2.0, 4.0),
            life_range=(0.25, 0.55),
            colors=palette,
            drag=2.8,
        )
        self._emit_shards(
            origin,
            count=8,
            speed_range=(70.0, 175.0),
            size_range=(4.0, 8.0),
            life_range=(0.3, 0.6),
            color=shield_color,
            drag=2.2,
        )
        self.emit_shockwave(origin, max_radius=86.0, color=shield_color, duration=0.38)

    def emit_shockwave(
        self,
        pos: pygame.Vector2 | tuple[float, float],
        max_radius: float,
        color: tuple[int, int, int],
        duration: float = 0.4,
    ) -> None:
        """Add an expanding neon shockwave ring."""
        origin = _to_vec2(pos)
        safe_max = max(6.0, float(max_radius))
        safe_duration = max(0.05, float(duration))
        self.shockwaves.append(
            Shockwave(
                pos=origin,
                max_radius=safe_max,
                color=_clamp_color(color),
                duration=safe_duration,
                start_radius=max(3.0, safe_max * 0.1),
            )
        )

    def update(self, dt: float) -> None:
        """Advance physics, exponential drag, rotation, and remove expired effects."""
        if dt <= 0.0:
            return

        alive_particles: list[Particle] = []
        for particle in self.particles:
            particle.age += dt
            if not particle.is_alive:
                continue
            particle.pos += particle.vel * dt
            particle.vel *= math.exp(-particle.drag * dt)
            if particle.kind == "shard":
                particle.angle = (particle.angle + particle.spin * dt) % 360.0
            alive_particles.append(particle)
        self.particles = alive_particles

        alive_shockwaves: list[Shockwave] = []
        for wave in self.shockwaves:
            wave.age += dt
            if wave.is_alive:
                alive_shockwaves.append(wave)
        self.shockwaves = alive_shockwaves

    def _get_fx_surface(self, size: tuple[int, int]) -> pygame.Surface:
        if self._fx_surface is None or self._fx_surface.get_size() != size:
            self._fx_surface = pygame.Surface(size, pygame.SRCALPHA)
        self._fx_surface.fill((0, 0, 0, 0))
        return self._fx_surface

    def draw(self, screen: pygame.Surface) -> None:
        """Render all active shockwaves, shards, and glowing sparks."""
        if not self.particles and not self.shockwaves:
            return

        fx = self._get_fx_surface(screen.get_size())

        for wave in self.shockwaves:
            alpha = wave.alpha
            if alpha <= 0:
                continue
            radius = max(1, int(round(wave.current_radius)))
            center = (int(round(wave.pos.x)), int(round(wave.pos.y)))
            pygame.draw.circle(fx, (*wave.color, alpha), center, radius, wave.width)
            if radius > 4 and alpha > 30:
                inner_alpha = alpha // 2
                pygame.draw.circle(
                    fx,
                    (*_brighten(wave.color, 0.55), inner_alpha),
                    center,
                    max(1, radius - 2),
                    1,
                )

        for particle in self.particles:
            ratio = particle.life_ratio
            if ratio <= 0.0:
                continue
            alpha = _clamp_byte(255 * ratio)
            if particle.kind == "shard" and particle.shape:
                scale = particle.size * (0.45 + 0.55 * ratio)
                rad = math.radians(particle.angle)
                cos_a = math.cos(rad)
                sin_a = math.sin(rad)
                pts = [
                    (
                        particle.pos.x + (vx * cos_a - vy * sin_a) * scale,
                        particle.pos.y + (vx * sin_a + vy * cos_a) * scale,
                    )
                    for vx, vy in particle.shape
                ]
                fill_color = (*_scale_color(particle.color, 0.35), alpha // 2)
                rim_color = (*particle.color, alpha)
                pygame.draw.polygon(fx, fill_color, pts)
                pygame.draw.polygon(fx, rim_color, pts, 1)
            else:
                radius = max(1, int(round(particle.size * (0.35 + 0.65 * ratio))))
                center = (int(round(particle.pos.x)), int(round(particle.pos.y)))
                speed_sq = particle.vel.length_squared()
                if speed_sq > 2500.0:
                    tail = particle.pos - particle.vel * 0.022
                    pygame.draw.line(
                        fx,
                        (*particle.color, alpha),
                        center,
                        (int(round(tail.x)), int(round(tail.y))),
                        max(1, radius),
                    )
                pygame.draw.circle(fx, (*particle.color, alpha), center, radius)
                if radius >= 2:
                    core = (*_brighten(particle.color, 0.7), alpha)
                    pygame.draw.circle(fx, core, center, max(1, radius // 2))

        screen.blit(fx, (0, 0))


@dataclass
class FloatingText:
    """Single rising and fading neon score or event popup."""

    text: str
    pos: pygame.Vector2
    vel: pygame.Vector2
    color: tuple[int, int, int]
    size: int
    duration: float
    age: float = 0.0

    @property
    def is_alive(self) -> bool:
        return self.age < self.duration

    @property
    def alpha(self) -> int:
        if self.duration <= 0.0:
            return 0
        progress = max(0.0, min(1.0, self.age / self.duration))
        # Stay legible briefly before smoothly fading out.
        if progress < 0.25:
            return 255
        fade = (progress - 0.25) / 0.75
        return _clamp_byte(255 * (1.0 - fade))


class FloatingTextManager:
    """Manages rising, fading neon score and event popups."""

    def __init__(self) -> None:
        if not pygame.font.get_init():
            pygame.font.init()
        self.items: list[FloatingText] = []
        self._fonts: dict[int, pygame.font.Font] = {}

    def _get_font(self, size: int) -> pygame.font.Font:
        key = max(8, int(size))
        font = self._fonts.get(key)
        if font is None:
            font = pygame.font.Font(None, key)
            self._fonts[key] = font
        return font

    def spawn(
        self,
        text: str,
        pos: pygame.Vector2 | tuple[float, float],
        color: tuple[int, int, int] = (232, 244, 255),
        size: int = 20,
        duration: float = 1.0,
    ) -> None:
        """Spawn a new rising floating text popup."""
        self.items.append(
            FloatingText(
                text=str(text),
                pos=_to_vec2(pos),
                vel=pygame.Vector2(0.0, -46.0),
                color=_clamp_color(color),
                size=max(8, int(size)),
                duration=max(0.05, float(duration)),
            )
        )

    def clear(self) -> None:
        """Remove all active floating text popups."""
        self.items.clear()

    def update(self, dt: float) -> None:
        """Rise active popups upward and remove expired entries."""
        if dt <= 0.0:
            return
        alive: list[FloatingText] = []
        for item in self.items:
            item.age += dt
            if not item.is_alive:
                continue
            item.pos += item.vel * dt
            item.vel *= math.exp(-1.4 * dt)
            alive.append(item)
        self.items = alive

    def draw(self, screen: pygame.Surface) -> None:
        """Render all active floating popups with shadow and alpha fade."""
        for item in self.items:
            alpha = item.alpha
            if alpha <= 0:
                continue
            font = self._get_font(item.size)
            center = (int(round(item.pos.x)), int(round(item.pos.y)))

            shadow_surf = font.render(item.text, True, (8, 12, 24))
            shadow_surf.set_alpha(alpha // 2)
            shadow_rect = shadow_surf.get_rect(center=(center[0] + 1, center[1] + 2))
            screen.blit(shadow_surf, shadow_rect)

            text_surf = font.render(item.text, True, item.color)
            text_surf.set_alpha(alpha)
            text_rect = text_surf.get_rect(center=center)
            screen.blit(text_surf, text_rect)


class ScreenShake:
    """Smooth decaying camera shake offset generator."""

    def __init__(self, decay_rate: float = 7.5, max_intensity: float = 40.0) -> None:
        self.decay_rate = max(0.1, float(decay_rate))
        self.max_intensity = max(1.0, float(max_intensity))
        self.intensity: float = 0.0
        self._phase: float = 0.7
        self._offset: tuple[int, int] = (0, 0)

    def add(self, amount: float) -> None:
        """Add shake intensity and immediately update the current offset."""
        if amount <= 0.0:
            return
        self.intensity = min(self.max_intensity, self.intensity + float(amount))
        self._recompute_offset()

    def update(self, dt: float) -> None:
        """Decay shake intensity smoothly over dt seconds."""
        if dt <= 0.0 or self.intensity <= 0.0:
            return
        self._phase += dt
        self.intensity *= math.exp(-self.decay_rate * dt)
        if self.intensity < 0.15:
            self.intensity = 0.0
            self._offset = (0, 0)
            return
        self._recompute_offset()

    def _recompute_offset(self) -> None:
        if self.intensity <= 0.0:
            self._offset = (0, 0)
            return
        ox = (
            math.cos(self._phase * 43.0) * 0.65
            + math.sin(self._phase * 71.0 + 0.9) * 0.35
        ) * self.intensity
        oy = (
            math.sin(self._phase * 39.0 + 0.4) * 0.65
            + math.cos(self._phase * 67.0) * 0.35
        ) * self.intensity
        ix = int(round(ox))
        iy = int(round(oy))
        if ix == 0 and iy == 0 and self.intensity >= 0.5:
            ix = 1 if ox >= 0 else -1
        self._offset = (ix, iy)

    def offset(self) -> tuple[int, int]:
        """Return the current integer camera shake offset (dx, dy)."""
        return self._offset

    def reset(self) -> None:
        """Immediately clear all shake intensity and reset offset to (0, 0)."""
        self.intensity = 0.0
        self._offset = (0, 0)
