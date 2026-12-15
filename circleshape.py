import pygame

import constants


# Base class for game objects
class CircleShape(pygame.sprite.Sprite):
    containers: tuple[pygame.sprite.Group, ...]

    def __init__(
        self,
        x: float,
        y: float,
        radius: float,
        hitbox_radius: float | None = None,
    ) -> None:
        if hasattr(self, "containers"):
            super().__init__(*self.containers)
        else:
            super().__init__()

        self.position: pygame.Vector2 = pygame.Vector2(x, y)
        self.velocity: pygame.Vector2 = pygame.Vector2(0, 0)
        self.radius: float = radius
        self.hitbox_radius: float = (
            hitbox_radius if hitbox_radius is not None else radius
        )

    def draw(self, screen: pygame.Surface) -> None:
        # must override
        pass

    def update(self, dt: float) -> None:
        # must override
        pass

    def collides_with(self, other: "CircleShape") -> bool:
        distance = self.position.distance_to(other.position)
        other_hitbox = getattr(other, "hitbox_radius", None)
        if other_hitbox is None:
            other_hitbox = other.radius
        return distance <= self.hitbox_radius + other_hitbox

    def wrap_position(self) -> None:
        screen_width = getattr(constants, "SCREEN_WIDTH", 1280)
        screen_height = getattr(constants, "SCREEN_HEIGHT", 720)
        self.position.x %= screen_width
        self.position.y %= screen_height

    def wrap_offsets(self, margin: float | None = None) -> list[tuple[float, float]]:
        if margin is None:
            margin = self.radius + 8

        screen_width = float(getattr(constants, "SCREEN_WIDTH", 1280))
        screen_height = float(getattr(constants, "SCREEN_HEIGHT", 720))

        x = self.position.x
        y = self.position.y

        x_offsets: list[float] = []
        if x < margin:
            x_offsets.append(screen_width)
        if x > screen_width - margin:
            x_offsets.append(-screen_width)

        y_offsets: list[float] = []
        if y < margin:
            y_offsets.append(screen_height)
        if y > screen_height - margin:
            y_offsets.append(-screen_height)

        offsets: list[tuple[float, float]] = [(0.0, 0.0)]
        for dx in x_offsets:
            offsets.append((dx, 0.0))
        for dy in y_offsets:
            offsets.append((0.0, dy))
        for dx in x_offsets:
            for dy in y_offsets:
                offsets.append((dx, dy))

        return offsets
