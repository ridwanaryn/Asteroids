import math
import random

import pygame

import constants
from circleshape import CircleShape
from shot import Shot


DEFAULT_SHOT_COLOR = (0, 240, 255)
RAPID_SHOT_COLOR = (255, 195, 45)
SPREAD_SHOT_COLOR = (240, 80, 255)


class Player(CircleShape):
    def __init__(self, x: float, y: float) -> None:
        player_radius = getattr(constants, "PLAYER_RADIUS", 20)
        super().__init__(x, y, player_radius, hitbox_radius=player_radius * 0.78)
        self.rotation: float = 0.0
        self.shoot_timer: float = 0.0
        self.invuln_timer: float = 0.0
        self.has_shield: bool = False
        self.rapid_fire_timer: float = 0.0
        self.spread_shot_timer: float = 0.0
        self.thrusting: bool = False
        self.reversing: bool = False
        self._fired_shots: list[Shot] = []
        self._anim_timer: float = 0.0

    def forward_vector(self) -> pygame.Vector2:
        return pygame.Vector2(0, 1).rotate(self.rotation)

    def rotate(self, dt: float) -> None:
        turn_speed = getattr(constants, "PLAYER_TURN_SPEED", 300)
        self.rotation += turn_speed * dt

    def apply_powerup(self, kind: str) -> None:
        if kind == "shield":
            self.has_shield = True
        elif kind == "rapid":
            self.rapid_fire_timer = 8.0
        elif kind == "spread":
            self.spread_shot_timer = 8.0

    def reset_for_respawn(
        self, x: float, y: float, invuln_seconds: float = 2.5
    ) -> None:
        self.position = pygame.Vector2(x, y)
        self.velocity = pygame.Vector2(0, 0)
        self.rotation = 0.0
        self.invuln_timer = max(0.0, float(invuln_seconds))
        self.has_shield = False
        self.rapid_fire_timer = 0.0
        self.spread_shot_timer = 0.0
        self.thrusting = False
        self.reversing = False
        self.shoot_timer = 0.0
        self._fired_shots.clear()

    def shoot(self) -> list[Shot]:
        if self.shoot_timer > 0.0:
            return []

        rapid_cooldown = getattr(constants, "PLAYER_RAPID_COOLDOWN", 0.12)
        normal_cooldown = getattr(constants, "PLAYER_NORMAL_COOLDOWN", 0.26)
        self.shoot_timer = (
            rapid_cooldown if self.rapid_fire_timer > 0.0 else normal_cooldown
        )

        forward = self.forward_vector()
        nose = self.triangle()[0]
        base_shot_speed = getattr(constants, "PLAYER_SHOT_BASE_SPEED", 680.0)
        inherited = max(0.0, self.velocity.dot(forward)) * 0.35
        shot_speed = base_shot_speed + inherited

        if self.spread_shot_timer > 0.0:
            angles = (-14.0, 0.0, 14.0)
            color = SPREAD_SHOT_COLOR
        elif self.rapid_fire_timer > 0.0:
            angles = (0.0,)
            color = RAPID_SHOT_COLOR
        else:
            angles = (0.0,)
            color = DEFAULT_SHOT_COLOR

        shots: list[Shot] = []
        for angle in angles:
            shot = Shot(nose.x, nose.y, color=color)
            shot.velocity = forward.rotate(angle) * shot_speed
            shots.append(shot)

        return shots

    def consume_fired_shots(self) -> list[Shot]:
        shots = list(self._fired_shots)
        self._fired_shots.clear()
        return shots

    def update(self, dt: float) -> None:
        self._anim_timer += dt
        self.shoot_timer = max(0.0, self.shoot_timer - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.rapid_fire_timer = max(0.0, self.rapid_fire_timer - dt)
        self.spread_shot_timer = max(0.0, self.spread_shot_timer - dt)

        keys = pygame.key.get_pressed()

        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.rotate(-dt)
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.rotate(dt)

        forward = self.forward_vector()
        thrust = getattr(constants, "PLAYER_THRUST", 520.0)
        reverse = getattr(constants, "PLAYER_REVERSE_THRUST", 260.0)
        drag_rate = getattr(constants, "PLAYER_DRAG", 1.35)
        max_speed = getattr(constants, "PLAYER_MAX_SPEED", 420.0)

        self.thrusting = False
        self.reversing = False

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self.velocity += forward * thrust * dt
            self.thrusting = True
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.velocity -= forward * reverse * dt
            self.reversing = True

        if dt > 0.0:
            self.velocity *= math.exp(-drag_rate * dt)

        if self.velocity.length() > max_speed:
            self.velocity.scale_to_length(max_speed)

        self.position += self.velocity * dt
        self.wrap_position()

        if keys[pygame.K_SPACE]:
            fired = self.shoot()
            if fired:
                self._fired_shots.extend(fired)

    def triangle(self) -> list[pygame.Vector2]:
        forward = self.forward_vector()
        right = pygame.Vector2(0, 1).rotate(self.rotation + 90) * self.radius / 1.5
        a = self.position + forward * self.radius
        b = self.position - forward * self.radius - right
        c = self.position - forward * self.radius + right
        return [a, b, c]

    def draw(self, screen: pygame.Surface) -> None:
        if self.invuln_timer > 0.0 and int(self.invuln_timer * 12) % 2 == 1:
            return

        line_width = getattr(constants, "LINE_WIDTH", 2)
        forward = self.forward_vector()
        right = pygame.Vector2(0, 1).rotate(self.rotation + 90)
        base_triangle = self.triangle()

        cockpit_local = [
            forward * (self.radius * 0.45),
            -forward * (self.radius * 0.08) - right * (self.radius * 0.22),
            -forward * (self.radius * 0.08) + right * (self.radius * 0.22),
        ]

        flicker = 0.85 + 0.15 * math.sin(self._anim_timer * 55.0)
        flame_jitter = random.uniform(0.9, 1.15)
        flame_len = self.radius * (0.85 * flicker * flame_jitter)

        for dx, dy in self.wrap_offsets():
            offset = pygame.Vector2(dx, dy)
            center = self.position + offset
            ship_pts = [pt + offset for pt in base_triangle]

            if self.thrusting:
                rear = center - forward * (self.radius * 0.88)
                outer_flame = [
                    rear - right * (self.radius * 0.34),
                    rear - forward * flame_len,
                    rear + right * (self.radius * 0.34),
                ]
                inner_flame = [
                    rear - right * (self.radius * 0.18),
                    rear - forward * (flame_len * 0.62),
                    rear + right * (self.radius * 0.18),
                ]
                pygame.draw.polygon(screen, (255, 115, 25), outer_flame)
                pygame.draw.polygon(screen, (255, 225, 95), inner_flame)

            pygame.draw.polygon(screen, (8, 18, 32), ship_pts)
            pygame.draw.polygon(
                screen, (0, 110, 160), ship_pts, max(5, line_width * 3)
            )
            pygame.draw.polygon(screen, (0, 240, 255), ship_pts, line_width)

            cockpit_pts = [center + pt for pt in cockpit_local]
            pygame.draw.polygon(screen, (185, 250, 255), cockpit_pts, 1)

            if self.has_shield:
                pulse = 0.5 + 0.5 * math.sin(self._anim_timer * 6.0)
                shield_radius = int(self.radius + 7 + pulse * 3)
                pygame.draw.circle(screen, (30, 130, 190), center, shield_radius, 4)
                pygame.draw.circle(screen, (90, 235, 255), center, shield_radius, 2)
