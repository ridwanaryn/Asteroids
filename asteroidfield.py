import random
from collections.abc import Callable

import pygame

import constants
from asteroid import Asteroid

SCREEN_WIDTH = getattr(constants, "SCREEN_WIDTH", 1280)
SCREEN_HEIGHT = getattr(constants, "SCREEN_HEIGHT", 720)
ASTEROID_MIN_RADIUS = getattr(constants, "ASTEROID_MIN_RADIUS", 20)
ASTEROID_KINDS = getattr(constants, "ASTEROID_KINDS", 3)
ASTEROID_MAX_RADIUS = getattr(
    constants, "ASTEROID_MAX_RADIUS", ASTEROID_MIN_RADIUS * ASTEROID_KINDS
)

SAFE_SPAWN_DISTANCE = 190.0
BASE_WAVE_MIN_SPEED = 50.0
BASE_WAVE_MAX_SPEED = 90.0
Edge = tuple[pygame.Vector2, Callable[[float], pygame.Vector2]]


class AsteroidField(pygame.sprite.Sprite):
    """Wave-based and decorative background asteroid spawner."""

    containers: pygame.sprite.Group | tuple[pygame.sprite.Group, ...]

    edges: list[Edge] = [
        (
            pygame.Vector2(1, 0),
            lambda y: pygame.Vector2(-ASTEROID_MAX_RADIUS, y * SCREEN_HEIGHT),
        ),
        (
            pygame.Vector2(-1, 0),
            lambda y: pygame.Vector2(
                SCREEN_WIDTH + ASTEROID_MAX_RADIUS, y * SCREEN_HEIGHT
            ),
        ),
        (
            pygame.Vector2(0, 1),
            lambda x: pygame.Vector2(x * SCREEN_WIDTH, -ASTEROID_MAX_RADIUS),
        ),
        (
            pygame.Vector2(0, -1),
            lambda x: pygame.Vector2(
                x * SCREEN_WIDTH, SCREEN_HEIGHT + ASTEROID_MAX_RADIUS
            ),
        ),
    ]

    def __init__(self) -> None:
        if hasattr(self, "containers"):
            containers = self.containers
            if isinstance(containers, pygame.sprite.Group):
                super().__init__(containers)
            else:
                super().__init__(*containers)
        else:
            super().__init__()
        self.spawn_timer = 0.0

    def spawn(
        self, radius: float, position: pygame.Vector2, velocity: pygame.Vector2
    ) -> Asteroid:
        asteroid = Asteroid(position.x, position.y, radius)
        asteroid.velocity = velocity
        return asteroid

    def update(self, dt: float) -> None:
        # Kept as a harmless no-op so existing sprite group updates remain valid
        # while waves are controlled explicitly via spawn_wave().
        self.spawn_timer += dt

    @staticmethod
    def wave_asteroid_count(wave: int) -> int:
        effective_wave = max(1, wave)
        return min(4 + (effective_wave - 1), 12)

    @staticmethod
    def wave_speed_scale(wave: int) -> float:
        effective_wave = max(1, wave)
        return min(1.0 + 0.08 * (effective_wave - 1), 2.1)

    def _safe_spawn_position(
        self, player_pos: pygame.Vector2, max_attempts: int = 32
    ) -> pygame.Vector2:
        player_vec = pygame.Vector2(player_pos)
        margin = float(min(ASTEROID_MAX_RADIUS, SCREEN_WIDTH / 4, SCREEN_HEIGHT / 4))
        for _ in range(max_attempts):
            candidate = pygame.Vector2(
                random.uniform(margin, SCREEN_WIDTH - margin),
                random.uniform(margin, SCREEN_HEIGHT - margin),
            )
            if candidate.distance_to(player_vec) >= SAFE_SPAWN_DISTANCE:
                return candidate

        inset_x = min(40.0, SCREEN_WIDTH * 0.1)
        inset_y = min(40.0, SCREEN_HEIGHT * 0.1)
        corners = [
            pygame.Vector2(inset_x, inset_y),
            pygame.Vector2(SCREEN_WIDTH - inset_x, inset_y),
            pygame.Vector2(inset_x, SCREEN_HEIGHT - inset_y),
            pygame.Vector2(SCREEN_WIDTH - inset_x, SCREEN_HEIGHT - inset_y),
        ]
        return max(corners, key=lambda corner: corner.distance_to(player_vec))

    def spawn_wave(self, wave: int, player_pos: pygame.Vector2) -> list[Asteroid]:
        count = self.wave_asteroid_count(wave)
        speed_scale = self.wave_speed_scale(wave)
        spawned: list[Asteroid] = []

        for _ in range(count):
            position = self._safe_spawn_position(player_pos)
            base_speed = random.uniform(BASE_WAVE_MIN_SPEED, BASE_WAVE_MAX_SPEED)
            direction = pygame.Vector2(1, 0).rotate(random.uniform(0.0, 360.0))
            velocity = direction * (base_speed * speed_scale)
            kind = ASTEROID_KINDS if wave <= 1 else random.choices([2, 3], weights=[0.35, 0.65])[0]
            radius = ASTEROID_MIN_RADIUS * kind
            spawned.append(self.spawn(radius, position, velocity))

        return spawned

    def spawn_background_field(self, count: int = 8) -> list[Asteroid]:
        spawned: list[Asteroid] = []
        for _ in range(max(0, count)):
            position = pygame.Vector2(
                random.uniform(0.0, SCREEN_WIDTH),
                random.uniform(0.0, SCREEN_HEIGHT),
            )
            speed = random.uniform(20.0, 55.0)
            velocity = pygame.Vector2(1, 0).rotate(random.uniform(0.0, 360.0)) * speed
            kind = random.randint(1, ASTEROID_KINDS)
            radius = ASTEROID_MIN_RADIUS * kind
            spawned.append(self.spawn(radius, position, velocity))
        return spawned
