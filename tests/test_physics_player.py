from collections import defaultdict
import math
import unittest
from unittest.mock import patch

import pygame

import constants
from circleshape import CircleShape
from player import (
    DEFAULT_SHOT_COLOR,
    RAPID_SHOT_COLOR,
    SPREAD_SHOT_COLOR,
    Player,
)
from shot import Shot


class FakeKeys(defaultdict):
    def __init__(self, *pressed_keys: int) -> None:
        super().__init__(bool)
        for key in pressed_keys:
            self[key] = True


class TestCircleShapePhysics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_hitbox_radius_default_and_override(self) -> None:
        default_shape = CircleShape(100, 100, 20)
        self.assertEqual(default_shape.hitbox_radius, 20)

        shrunk_shape = CircleShape(100, 100, 20, hitbox_radius=12)
        self.assertEqual(shrunk_shape.hitbox_radius, 12)

    def test_fair_hitbox_collision_and_fallback(self) -> None:
        player = Player(100, 100)
        expected_hitbox = getattr(constants, "PLAYER_RADIUS", 20) * 0.78
        self.assertAlmostEqual(player.hitbox_radius, expected_hitbox)

        # Visual radii (20 + 20 = 40) overlap at distance 38,
        # but hitboxes (15.6 + 20 = 35.6) do not.
        asteroid = CircleShape(138, 100, 20)
        self.assertFalse(player.collides_with(asteroid))

        # Within hitbox sum (35.0 <= 35.6)
        asteroid.position.x = 135
        self.assertTrue(player.collides_with(asteroid))

        # Fallback when other lacks hitbox_radius attribute
        class LegacyBody:
            def __init__(self, x: float, y: float, radius: float) -> None:
                self.position = pygame.Vector2(x, y)
                self.radius = radius

        legacy_far = LegacyBody(138, 100, 20)
        legacy_near = LegacyBody(135, 100, 20)
        self.assertFalse(player.collides_with(legacy_far))  # type: ignore[arg-type]
        self.assertTrue(player.collides_with(legacy_near))  # type: ignore[arg-type]

    def test_wrap_position(self) -> None:
        w = getattr(constants, "SCREEN_WIDTH", 1280)
        h = getattr(constants, "SCREEN_HEIGHT", 720)
        shape = CircleShape(w + 15, -10, 10)
        shape.wrap_position()
        self.assertAlmostEqual(shape.position.x, 15.0)
        self.assertAlmostEqual(shape.position.y, h - 10.0)

    def test_wrap_offsets_center_edge_and_corner(self) -> None:
        w = float(getattr(constants, "SCREEN_WIDTH", 1280))
        h = float(getattr(constants, "SCREEN_HEIGHT", 720))

        center = CircleShape(w / 2, h / 2, 20)
        self.assertEqual(center.wrap_offsets(), [(0.0, 0.0)])

        left_edge = CircleShape(5, h / 2, 20)
        self.assertEqual(
            set(left_edge.wrap_offsets()),
            {(0.0, 0.0), (w, 0.0)},
        )

        bottom_right_corner = CircleShape(w - 5, h - 5, 20)
        self.assertEqual(
            set(bottom_right_corner.wrap_offsets()),
            {(0.0, 0.0), (-w, 0.0), (0.0, -h), (-w, -h)},
        )


class TestPlayerPhysicsAndWeapons(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def setUp(self) -> None:
        self.shots_group = pygame.sprite.Group()
        Shot.containers = (self.shots_group,)

    def tearDown(self) -> None:
        if hasattr(Shot, "containers"):
            del Shot.containers

    def test_thrust_and_reverse_wasd_and_arrows(self) -> None:
        dt = 0.1
        player_w = Player(640, 360)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_w)):
            player_w.update(dt)
        self.assertTrue(player_w.thrusting)
        self.assertFalse(player_w.reversing)
        expected_v = 520.0 * dt * math.exp(-1.35 * dt)
        self.assertAlmostEqual(player_w.velocity.y, expected_v, places=4)

        player_up = Player(640, 360)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_UP)):
            player_up.update(dt)
        self.assertTrue(player_up.thrusting)
        self.assertAlmostEqual(player_up.velocity.y, expected_v, places=4)

        player_down = Player(640, 360)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_DOWN)):
            player_down.update(dt)
        self.assertTrue(player_down.reversing)
        expected_rev = -260.0 * dt * math.exp(-1.35 * dt)
        self.assertAlmostEqual(player_down.velocity.y, expected_rev, places=4)

        player_rot = Player(640, 360)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_LEFT)):
            player_rot.update(dt)
        self.assertLess(player_rot.rotation, 0.0)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_RIGHT)):
            player_rot.update(dt * 2)
        self.assertGreater(player_rot.rotation, 0.0)

    def test_exponential_drag_deceleration(self) -> None:
        player = Player(640, 360)
        player.velocity = pygame.Vector2(300.0, 0.0)
        dt = 0.25
        with patch("pygame.key.get_pressed", return_value=FakeKeys()):
            player.update(dt)
        self.assertFalse(player.thrusting)
        self.assertAlmostEqual(
            player.velocity.x, 300.0 * math.exp(-1.35 * dt), places=4
        )

    def test_max_speed_cap(self) -> None:
        player = Player(640, 360)
        player.velocity = pygame.Vector2(0.0, 600.0)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_w)):
            player.update(0.1)
        self.assertLessEqual(player.velocity.length(), 420.0 + 1e-6)
        self.assertAlmostEqual(player.velocity.length(), 420.0, places=4)

    def test_player_toroidal_wrap(self) -> None:
        w = getattr(constants, "SCREEN_WIDTH", 1280)
        player = Player(w - 2, 360)
        player.velocity = pygame.Vector2(200.0, 0.0)
        with patch("pygame.key.get_pressed", return_value=FakeKeys()):
            player.update(0.1)
        self.assertGreaterEqual(player.position.x, 0.0)
        self.assertLess(player.position.x, w)

    def test_nose_tip_spawn_and_forward_velocity_inheritance(self) -> None:
        player = Player(500, 400)
        player.rotation = 45.0
        forward = pygame.Vector2(0, 1).rotate(player.rotation)
        player.velocity = forward * 200.0

        nose = player.triangle()[0]
        shots = player.shoot()
        self.assertEqual(len(shots), 1)
        shot = shots[0]
        self.assertAlmostEqual(shot.position.x, nose.x, places=5)
        self.assertAlmostEqual(shot.position.y, nose.y, places=5)
        self.assertEqual(shot.color, DEFAULT_SHOT_COLOR)
        expected_speed = 680.0 + 200.0 * 0.35
        self.assertAlmostEqual(shot.velocity.length(), expected_speed, places=4)
        self.assertAlmostEqual(shot.velocity.x, forward.x * expected_speed, places=4)
        self.assertAlmostEqual(shot.velocity.y, forward.y * expected_speed, places=4)

        # Moving backward should not slow down the projectile below 680
        player2 = Player(500, 400)
        player2.velocity = -forward * 200.0
        player2.rotation = 45.0
        shots2 = player2.shoot()
        self.assertAlmostEqual(shots2[0].velocity.length(), 680.0, places=4)

    def test_rapid_fire_cooldown_and_normal_cooldown(self) -> None:
        player = Player(500, 400)
        first = player.shoot()
        self.assertEqual(len(first), 1)
        self.assertAlmostEqual(player.shoot_timer, 0.26, places=5)
        self.assertEqual(player.shoot(), [])

        with patch("pygame.key.get_pressed", return_value=FakeKeys()):
            player.update(0.27)
        self.assertEqual(player.shoot_timer, 0.0)

        player.apply_powerup("rapid")
        self.assertAlmostEqual(player.rapid_fire_timer, 8.0, places=5)
        rapid_shots = player.shoot()
        self.assertEqual(len(rapid_shots), 1)
        self.assertEqual(rapid_shots[0].color, RAPID_SHOT_COLOR)
        self.assertAlmostEqual(player.shoot_timer, 0.12, places=5)

    def test_triple_spread_shot(self) -> None:
        player = Player(500, 400)
        player.rotation = 30.0
        player.apply_powerup("spread")
        self.assertAlmostEqual(player.spread_shot_timer, 8.0, places=5)

        shots = player.shoot()
        self.assertEqual(len(shots), 3)
        forward = pygame.Vector2(0, 1).rotate(30.0)
        angles = [forward.angle_to(s.velocity) for s in shots]
        for expected_angle, actual_angle in zip((-14.0, 0.0, 14.0), angles):
            self.assertAlmostEqual(actual_angle, expected_angle, places=3)
        for s in shots:
            self.assertEqual(s.color, SPREAD_SHOT_COLOR)

    def test_consume_fired_shots_from_update(self) -> None:
        player = Player(500, 400)
        with patch("pygame.key.get_pressed", return_value=FakeKeys(pygame.K_SPACE)):
            player.update(0.016)
        fired = player.consume_fired_shots()
        self.assertEqual(len(fired), 1)
        self.assertEqual(player.consume_fired_shots(), [])

    def test_shield_and_reset_for_respawn(self) -> None:
        player = Player(500, 400)
        player.apply_powerup("shield")
        player.apply_powerup("rapid")
        player.apply_powerup("spread")
        player.velocity = pygame.Vector2(150, -80)
        player.rotation = 90.0
        self.assertTrue(player.has_shield)

        player.reset_for_respawn(640, 360, invuln_seconds=2.5)
        self.assertEqual(player.position, pygame.Vector2(640, 360))
        self.assertEqual(player.velocity, pygame.Vector2(0, 0))
        self.assertEqual(player.rotation, 0.0)
        self.assertAlmostEqual(player.invuln_timer, 2.5)
        self.assertFalse(player.has_shield)
        self.assertEqual(player.rapid_fire_timer, 0.0)
        self.assertEqual(player.spread_shot_timer, 0.0)
        self.assertEqual(player.shoot_timer, 0.0)

    def test_shot_update_wrap_and_lifetime_expiration(self) -> None:
        w = getattr(constants, "SCREEN_WIDTH", 1280)
        shot = Shot(w - 5, 100, lifetime=0.5)
        shot.velocity = pygame.Vector2(200, 0)
        self.assertTrue(shot.alive())

        shot.update(0.1)
        self.assertTrue(shot.alive())
        self.assertGreaterEqual(shot.position.x, 0.0)
        self.assertLess(shot.position.x, w)
        self.assertAlmostEqual(shot.lifetime, 0.4, places=5)

        shot.update(0.4)
        self.assertFalse(shot.alive())

    def test_draw_smoke_rendering(self) -> None:
        screen = pygame.Surface((1280, 720))

        player = Player(5, 5)
        player.thrusting = True
        player.has_shield = True
        player.draw(screen)

        # Also test visible and blinked-off invulnerability states
        player.invuln_timer = 2.5
        player.draw(screen)
        player.invuln_timer = 2.45
        player.draw(screen)

        shot = Shot(1278, 718)
        shot.velocity = pygame.Vector2(680, 0)
        shot.draw(screen)

        stationary_shot = Shot(640, 360)
        stationary_shot.draw(screen)


if __name__ == "__main__":
    unittest.main()
