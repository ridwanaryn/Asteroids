import math
import random
from typing import Sequence

import pygame

import constants
from circleshape import CircleShape

POWERUP_KINDS: tuple[str, ...] = ("shield", "rapid", "spread")
POWERUP_RADIUS: float = 16.0
POWERUP_BLINK_WINDOW: float = 2.5

POWERUP_COLORS: dict[str, tuple[int, int, int]] = {
    "shield": (80, 220, 255),
    "rapid": (255, 195, 45),
    "spread": (240, 80, 255),
}

_FRAME_SIDES: dict[str, int] = {
    "shield": 6,
    "rapid": 4,
    "spread": 8,
}

_BASE_FILL_COLOR: tuple[int, int, int] = (12, 18, 34)


def _scale_color(color: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    """Scale an RGB color tuple safely within [0, 255]."""
    return (
        max(0, min(255, int(round(color[0] * factor)))),
        max(0, min(255, int(round(color[1] * factor)))),
        max(0, min(255, int(round(color[2] * factor)))),
    )


def _blend_toward_white(
    color: tuple[int, int, int], amount: float, intensity: float
) -> tuple[int, int, int]:
    """Blend an RGB color toward white for crisp vector highlights."""
    r = int(round((color[0] + (255 - color[0]) * amount) * intensity))
    g = int(round((color[1] + (255 - color[1]) * amount) * intensity))
    b = int(round((color[2] + (255 - color[2]) * amount) * intensity))
    return (
        max(0, min(255, r)),
        max(0, min(255, g)),
        max(0, min(255, b)),
    )


def _regular_polygon_points(
    center: pygame.Vector2,
    radius: float,
    sides: int,
    angle_deg: float = 0.0,
) -> list[tuple[float, float]]:
    """Return vertices for a regular polygon centered at `center`."""
    points: list[tuple[float, float]] = []
    step = 360.0 / sides
    for i in range(sides):
        theta = math.radians(angle_deg + i * step)
        points.append(
            (
                center.x + math.cos(theta) * radius,
                center.y + math.sin(theta) * radius,
            )
        )
    return points


def _draw_shield_emblem(
    screen: pygame.Surface,
    center: pygame.Vector2,
    radius: float,
    accent: tuple[int, int, int],
) -> None:
    """Draw a Neon Arcade Vector shield crest inside the pickup frame."""
    r = radius * 0.56
    crest = [
        (center.x, center.y - r * 0.92),
        (center.x + r * 0.85, center.y - r * 0.45),
        (center.x + r * 0.68, center.y + r * 0.36),
        (center.x, center.y + r * 0.98),
        (center.x - r * 0.68, center.y + r * 0.36),
        (center.x - r * 0.85, center.y - r * 0.45),
    ]
    pygame.draw.polygon(screen, accent, crest, 2)
    pygame.draw.line(
        screen,
        accent,
        (center.x, center.y - r * 0.52),
        (center.x, center.y + r * 0.52),
        1,
    )


def _draw_rapid_emblem(
    screen: pygame.Surface,
    center: pygame.Vector2,
    radius: float,
    accent: tuple[int, int, int],
) -> None:
    """Draw stacked double chevrons representing rapid fire."""
    w = radius * 0.44
    h = radius * 0.28
    for y_offset in (-radius * 0.14, radius * 0.24):
        pts = [
            (center.x - w, center.y + y_offset + h * 0.55),
            (center.x, center.y + y_offset - h * 0.65),
            (center.x + w, center.y + y_offset + h * 0.55),
        ]
        pygame.draw.lines(screen, accent, False, pts, 2)


def _draw_spread_emblem(
    screen: pygame.Surface,
    center: pygame.Vector2,
    radius: float,
    accent: tuple[int, int, int],
) -> None:
    """Draw 3-way diverging fan rays from a central emitter node."""
    origin = (center.x, center.y + radius * 0.38)
    ray_len = radius * 0.82
    for angle_deg in (-120.0, -90.0, -60.0):
        rad = math.radians(angle_deg)
        tip = (
            origin[0] + math.cos(rad) * ray_len,
            origin[1] + math.sin(rad) * ray_len,
        )
        pygame.draw.line(screen, accent, origin, tip, 2)
        pygame.draw.circle(screen, accent, (int(round(tip[0])), int(round(tip[1]))), 2)
    pygame.draw.circle(
        screen, accent, (int(round(origin[0])), int(round(origin[1]))), 2
    )


_EMBLEM_DRAWERS = {
    "shield": _draw_shield_emblem,
    "rapid": _draw_rapid_emblem,
    "spread": _draw_spread_emblem,
}


class PowerUp(CircleShape):
    """Collectible Neon Arcade Vector power-up pickup."""

    def __init__(
        self,
        x: float,
        y: float,
        kind: str | None = None,
        lifetime: float = 10.0,
    ) -> None:
        selected_kind = random.choice(POWERUP_KINDS) if kind is None else kind
        if selected_kind not in POWERUP_KINDS:
            raise ValueError(
                f"Unknown power-up kind {selected_kind!r}; expected one of {POWERUP_KINDS}"
            )

        super().__init__(x, y, POWERUP_RADIUS)
        self.kind: str = selected_kind
        self.lifetime: float = float(lifetime)
        self.pulse_timer: float = 0.0
        self.rotation: float = 0.0
        self._spin_speed: float = 28.0

        # Gentle initial drift so pickups float across the arena.
        drift_angle = random.uniform(0.0, 360.0)
        drift_speed = random.uniform(24.0, 42.0)
        self.velocity = pygame.Vector2(drift_speed, 0.0).rotate(drift_angle)

    @property
    def color(self) -> tuple[int, int, int]:
        """Return the primary neon RGB color for this power-up kind."""
        return POWERUP_COLORS[self.kind]

    def _blink_intensity(self) -> float:
        """Compute smooth brightness factor, blinking during the final 2.5s."""
        if self.lifetime <= POWERUP_BLINK_WINDOW:
            elapsed_blink = POWERUP_BLINK_WINDOW - max(0.0, self.lifetime)
            wave = 0.5 + 0.5 * math.sin(elapsed_blink * 14.0)
            return 0.15 + 0.85 * wave
        return 0.88 + 0.12 * math.sin(self.pulse_timer * 4.5)

    def _wrap_offsets_safe(self) -> Sequence[tuple[float, float]]:
        """Use CircleShape.wrap_offsets() when present, else draw once at origin."""
        wrap_offsets = getattr(self, "wrap_offsets", None)
        if callable(wrap_offsets):
            offsets = wrap_offsets()
            if offsets:
                return offsets
        return [(0.0, 0.0)]

    def update(self, dt: float) -> None:
        """Drift, wrap toroidally, advance animation timers, and expire lifetime."""
        self.position += self.velocity * dt

        wrap_pos = getattr(self, "wrap_position", None)
        if callable(wrap_pos):
            wrap_pos()
        else:
            screen_width = getattr(constants, "SCREEN_WIDTH", 1280)
            screen_height = getattr(constants, "SCREEN_HEIGHT", 720)
            self.position.x %= screen_width
            self.position.y %= screen_height

        self.pulse_timer += dt
        self.rotation = (self.rotation + self._spin_speed * dt) % 360.0

        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.kill()

    def draw(self, screen: pygame.Surface) -> None:
        """Render the Neon Arcade Vector frame and emblem across wrap offsets."""
        intensity = self._blink_intensity()
        pulse_scale = 1.0 + 0.08 * math.sin(self.pulse_timer * 5.0)
        draw_radius = self.radius * pulse_scale

        primary = _scale_color(self.color, intensity)
        glow = _scale_color(self.color, intensity * 0.42)
        accent = _blend_toward_white(self.color, 0.45, intensity)
        fill = _scale_color(_BASE_FILL_COLOR, max(0.35, intensity))

        sides = _FRAME_SIDES[self.kind]
        # Diamond stays axis-aligned (-90 deg tip at top); hex/oct rotate gently.
        frame_angle = -90.0 if self.kind == "rapid" else self.rotation
        emblem_drawer = _EMBLEM_DRAWERS[self.kind]

        for ox, oy in self._wrap_offsets_safe():
            center = pygame.Vector2(self.position.x + ox, self.position.y + oy)
            outer_pts = _regular_polygon_points(
                center, draw_radius, sides, frame_angle
            )
            glow_pts = _regular_polygon_points(
                center, draw_radius + 2.5, sides, frame_angle
            )

            pygame.draw.polygon(screen, fill, outer_pts)
            pygame.draw.polygon(screen, glow, glow_pts, 4)
            pygame.draw.polygon(screen, primary, outer_pts, 2)
            emblem_drawer(screen, center, draw_radius, accent)
