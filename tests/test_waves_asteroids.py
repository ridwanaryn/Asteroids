import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import constants
from asteroid import Asteroid, INTERIOR_COLOR
from asteroidfield import AsteroidField, BASE_WAVE_MAX_SPEED, BASE_WAVE_MIN_SPEED

SCREEN_WIDTH = getattr(constants, "SCREEN_WIDTH", 1280)
SCREEN_HEIGHT = getattr(constants, "SCREEN_HEIGHT", 720)
ASTEROID_MIN_RADIUS = getattr(constants, "ASTEROID_MIN_RADIUS", 20)


class TestAsteroid(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    def setUp(self) -> None:
        if hasattr(Asteroid, "containers"):
            delattr(Asteroid, "containers")
        if hasattr(AsteroidField, "containers"):
            delattr(AsteroidField, "containers")

    def test_procedural_polygon_vertices_and_jitter(self) -> None:
        for radius in (20, 40, 60):
            asteroid = Asteroid(300, 200, radius)
            self.assertGreaterEqual(len(asteroid.local_offsets), 10)
            self.assertLessEqual(len(asteroid.local_offsets), 13)
            for offset in asteroid.local_offsets:
                ratio = offset.length() / radius
                self.assertGreaterEqual(ratio, 0.76 - 1e-6)
                self.assertLessEqual(ratio, 1.14 + 1e-6)

            # Local offsets remain deterministic across updates and draws
            snapshot = [v.copy() for v in asteroid.local_offsets]
            asteroid.velocity = pygame.Vector2(30, -20)
            asteroid.update(0.25)
            surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            asteroid.draw(surface)
            self.assertEqual(asteroid.local_offsets, snapshot)

    def test_spin_speed_and_rotation_update(self) -> None:
        asteroid = Asteroid(100, 100, 40)
        self.assertGreaterEqual(asteroid.spin_speed, -65.0)
        self.assertLessEqual(asteroid.spin_speed, 65.0)

        asteroid.spin_speed = 45.0
        initial_angle = asteroid.angle
        asteroid.update(0.5)
        self.assertAlmostEqual(asteroid.angle, initial_angle + 22.5)

    def test_kind_and_score_value(self) -> None:
        small = Asteroid(0, 0, ASTEROID_MIN_RADIUS)
        medium = Asteroid(0, 0, ASTEROID_MIN_RADIUS * 2)
        large = Asteroid(0, 0, ASTEROID_MIN_RADIUS * 3)

        self.assertEqual(small.kind, 1)
        self.assertEqual(medium.kind, 2)
        self.assertEqual(large.kind, 3)

        self.assertEqual(small.score_value(), 200)
        self.assertEqual(medium.score_value(), 100)
        self.assertEqual(large.score_value(), 50)

    def test_toroidal_wrap_fallback_and_delegation(self) -> None:
        asteroid = Asteroid(SCREEN_WIDTH - 5, SCREEN_HEIGHT - 5, 20)
        asteroid.velocity = pygame.Vector2(20, 20)
        asteroid.update(1.0)
        self.assertAlmostEqual(asteroid.position.x, 15.0)
        self.assertAlmostEqual(asteroid.position.y, 15.0)

        # Negative wrap
        asteroid.position = pygame.Vector2(5, 5)
        asteroid.velocity = pygame.Vector2(-20, -20)
        asteroid.update(1.0)
        self.assertAlmostEqual(asteroid.position.x, SCREEN_WIDTH - 15.0)
        self.assertAlmostEqual(asteroid.position.y, SCREEN_HEIGHT - 15.0)

        # Delegates to wrap_position if available on instance/subclass
        wrapped = Asteroid(10, 10, 20)
        wrapped.wrap_position = MagicMock()
        wrapped.update(0.1)
        wrapped.wrap_position.assert_called_once()

    def test_split_behavior_and_velocity_scaling(self) -> None:
        group = pygame.sprite.Group()
        Asteroid.containers = (group,)

        large = Asteroid(400, 300, ASTEROID_MIN_RADIUS * 3)
        large.velocity = pygame.Vector2(100, 0)

        children = large.split()
        self.assertFalse(large.alive())
        self.assertEqual(len(children), 2)
        for child in children:
            self.assertIsInstance(child, Asteroid)
            self.assertTrue(child.alive())
            self.assertEqual(child.radius, ASTEROID_MIN_RADIUS * 2)
            self.assertAlmostEqual(child.velocity.length(), 100.0 * 1.2, places=4)

        # Children should diverge in direction
        angle_between = children[0].velocity.angle_to(children[1].velocity)
        self.assertGreater(abs(angle_between), 39.0)

        # Smallest asteroid returns [] and does not spawn children
        small = Asteroid(200, 200, ASTEROID_MIN_RADIUS)
        small.velocity = pygame.Vector2(50, 50)
        small_children = small.split()
        self.assertFalse(small.alive())
        self.assertEqual(small_children, [])

    def test_draw_smoke_and_wrap_offsets(self) -> None:
        surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        surface.fill((0, 0, 0))

        asteroid = Asteroid(640, 360, 60)
        asteroid.draw(surface)
        center_color = surface.get_at((640, 360))[:3]
        self.assertEqual(center_color, INTERIOR_COLOR)

        # Verify wrap_offsets() is respected when present
        edge_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        edge_surface.fill((0, 0, 0))
        edge_asteroid = Asteroid(5, 360, 40)
        edge_asteroid.wrap_offsets = MagicMock(
            return_value=[(0.0, 0.0), (float(SCREEN_WIDTH), 0.0)]
        )
        edge_asteroid.draw(edge_surface)
        edge_asteroid.wrap_offsets.assert_called_once()
        # Mirrored center at (5 + SCREEN_WIDTH, 360) would be offscreen; check near right edge
        self.assertEqual(edge_surface.get_at((SCREEN_WIDTH - 5, 360))[:3], INTERIOR_COLOR)


class TestAsteroidField(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    def setUp(self) -> None:
        if hasattr(Asteroid, "containers"):
            delattr(Asteroid, "containers")
        if hasattr(AsteroidField, "containers"):
            delattr(AsteroidField, "containers")

    def test_update_is_harmless(self) -> None:
        group = pygame.sprite.Group()
        Asteroid.containers = (group,)
        field = AsteroidField()
        for _ in range(10):
            field.update(1.0)
        self.assertEqual(len(group), 0)

    def test_spawn_wave_count_and_speed_scaling(self) -> None:
        field = AsteroidField()
        player_pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)

        for wave, expected_count in ((1, 4), (2, 5), (9, 12), (12, 12)):
            asteroids = field.spawn_wave(wave, player_pos)
            self.assertEqual(len(asteroids), expected_count)
            expected_scale = min(1.0 + 0.08 * (wave - 1), 2.1)
            for asteroid in asteroids:
                speed = asteroid.velocity.length()
                self.assertGreaterEqual(
                    speed, BASE_WAVE_MIN_SPEED * expected_scale - 1e-5
                )
                self.assertLessEqual(
                    speed, BASE_WAVE_MAX_SPEED * expected_scale + 1e-5
                )

        # Wave 20 caps speed scale at 2.1
        capped = field.spawn_wave(20, player_pos)
        self.assertEqual(len(capped), 12)
        for asteroid in capped:
            speed = asteroid.velocity.length()
            self.assertGreaterEqual(speed, BASE_WAVE_MIN_SPEED * 2.1 - 1e-5)
            self.assertLessEqual(speed, BASE_WAVE_MAX_SPEED * 2.1 + 1e-5)

    def test_spawn_wave_safe_distance_and_fallback(self) -> None:
        field = AsteroidField()
        positions = [
            pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2),
            pygame.Vector2(40, 40),
            pygame.Vector2(SCREEN_WIDTH - 40, SCREEN_HEIGHT - 40),
        ]
        for pos in positions:
            asteroids = field.spawn_wave(5, pos)
            for asteroid in asteroids:
                self.assertGreaterEqual(asteroid.position.distance_to(pos), 190.0)

        # Force all random position attempts to collide with player_pos -> corner fallback
        player_pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        real_uniform = __import__("random").uniform

        def rigged_uniform(a: float, b: float) -> float:
            # First two calls per asteroid attempt pick x, y near player_pos
            if abs(a - 60.0) < 1e-6 and abs(b - (SCREEN_WIDTH - 60.0)) < 1e-6:
                return player_pos.x
            if abs(a - 60.0) < 1e-6 and abs(b - (SCREEN_HEIGHT - 60.0)) < 1e-6:
                return player_pos.y
            return real_uniform(a, b)

        with patch("asteroidfield.random.uniform", side_effect=rigged_uniform):
            fallback_asteroids = field.spawn_wave(1, player_pos)
            self.assertEqual(len(fallback_asteroids), 4)
            positions_set = {(a.position.x, a.position.y) for a in fallback_asteroids}
            self.assertEqual(len(positions_set), 1)
            for asteroid in fallback_asteroids:
                self.assertGreaterEqual(asteroid.position.distance_to(player_pos), 190.0)

    def test_spawn_background_field(self) -> None:
        field = AsteroidField()
        default_bg = field.spawn_background_field()
        self.assertEqual(len(default_bg), 8)
        for asteroid in default_bg:
            self.assertIsInstance(asteroid, Asteroid)
            self.assertGreater(asteroid.velocity.length(), 0.0)

        custom_bg = field.spawn_background_field(count=5)
        self.assertEqual(len(custom_bg), 5)


if __name__ == "__main__":
    unittest.main()
