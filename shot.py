import pygame

import constants
from circleshape import CircleShape


class Shot(CircleShape):
    def __init__(
        self,
        x: float,
        y: float,
        color: tuple[int, int, int] = (0, 240, 255),
        lifetime: float = 1.05,
    ) -> None:
        shot_radius = getattr(constants, "SHOT_RADIUS", 5)
        super().__init__(x, y, shot_radius)
        self.color: tuple[int, int, int] = color
        self.lifetime: float = lifetime

    def draw(self, screen: pygame.Surface) -> None:
        if self.velocity.length_squared() > 1e-6:
            direction = self.velocity.normalize()
        else:
            direction = pygame.Vector2(0, 1)

        bolt_length = max(14.0, self.radius * 3.2)
        half_bolt = direction * (bolt_length * 0.5)
        glow_color = (
            max(0, min(255, int(self.color[0] * 0.45))),
            max(0, min(255, int(self.color[1] * 0.45))),
            max(0, min(255, int(self.color[2] * 0.45))),
        )
        outer_width = max(7, int(self.radius * 1.4))
        mid_width = max(4, int(self.radius * 0.8))

        for dx, dy in self.wrap_offsets():
            center = self.position + pygame.Vector2(dx, dy)
            start = center - half_bolt
            end = center + half_bolt

            pygame.draw.line(screen, glow_color, start, end, outer_width)
            pygame.draw.line(screen, self.color, start, end, mid_width)
            pygame.draw.circle(screen, self.color, start, mid_width // 2)
            pygame.draw.circle(screen, self.color, end, mid_width // 2)
            pygame.draw.line(screen, (255, 255, 255), start, end, 2)

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.wrap_position()
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
