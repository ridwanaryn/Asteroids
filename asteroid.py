import math
import random

import pygame

import constants
from circleshape import CircleShape

SCREEN_WIDTH = getattr(constants, "SCREEN_WIDTH", 1280)
SCREEN_HEIGHT = getattr(constants, "SCREEN_HEIGHT", 720)
LINE_WIDTH = getattr(constants, "LINE_WIDTH", 2)
ASTEROID_MIN_RADIUS = getattr(constants, "ASTEROID_MIN_RADIUS", 20)

INTERIOR_COLOR = (15, 22, 40)
RIM_COLORS = {
    1: (90, 235, 255),
    2: (140, 190, 255),
    3: (155, 165, 255),
}
SCORE_BY_KIND = {
    1: 200,
    2: 100,
    3: 50,
}


class Asteroid(CircleShape):
    """Jagged rotating asteroid with size-based scoring and splitting."""

    def __init__(self, x: float, y: float, radius: float) -> None:
        super().__init__(x, y, radius)
        self.angle: float = random.uniform(0.0, 360.0)
        self.spin_speed: float = random.uniform(-65.0, 65.0)
        self.local_offsets: list[pygame.Vector2] = self._generate_polygon_offsets()

    def _generate_polygon_offsets(self) -> list[pygame.Vector2]:
        vertex_count = random.randint(10, 13)
        offsets: list[pygame.Vector2] = []
        for index in range(vertex_count):
            theta = (2.0 * math.pi * index) / vertex_count
            jitter = random.uniform(0.76, 1.14)
            radial = self.radius * jitter
            offsets.append(
                pygame.Vector2(math.cos(theta) * radial, math.sin(theta) * radial)
            )
        return offsets

    @property
    def kind(self) -> int:
        return max(1, round(self.radius / ASTEROID_MIN_RADIUS))

    def score_value(self) -> int:
        return SCORE_BY_KIND.get(self.kind, 50)

    def _transformed_points(
        self, offset: tuple[float, float] = (0.0, 0.0)
    ) -> list[tuple[float, float]]:
        ox, oy = offset
        cx = self.position.x + ox
        cy = self.position.y + oy
        points: list[tuple[float, float]] = []
        for local_point in self.local_offsets:
            rotated = local_point.rotate(self.angle)
            points.append((cx + rotated.x, cy + rotated.y))
        return points

    def draw(self, screen: pygame.Surface) -> None:
        offsets = self.wrap_offsets() if hasattr(self, "wrap_offsets") else [(0, 0)]
        rim_color = RIM_COLORS.get(self.kind, RIM_COLORS[3])
        for offset in offsets:
            points = self._transformed_points(offset)
            pygame.draw.polygon(screen, INTERIOR_COLOR, points)
            pygame.draw.polygon(screen, rim_color, points, LINE_WIDTH)

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.angle += self.spin_speed * dt
        if hasattr(self, "wrap_position"):
            self.wrap_position()
        else:
            self.position.x %= SCREEN_WIDTH
            self.position.y %= SCREEN_HEIGHT

    def split(self) -> list["Asteroid"]:
        self.kill()

        if self.radius <= ASTEROID_MIN_RADIUS:
            return []

        split_angle = random.uniform(20.0, 50.0)
        new_radius = self.radius - ASTEROID_MIN_RADIUS
        first_asteroid = Asteroid(self.position.x, self.position.y, new_radius)
        second_asteroid = Asteroid(self.position.x, self.position.y, new_radius)
        first_asteroid.velocity = self.velocity.rotate(split_angle) * 1.2
        second_asteroid.velocity = self.velocity.rotate(-split_angle) * 1.2
        return [first_asteroid, second_asteroid]
