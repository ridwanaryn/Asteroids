import os
import unittest
from unittest.mock import MagicMock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from circleshape import CircleShape
from constants import SCREEN_HEIGHT, SCREEN_WIDTH
from powerup import POWERUP_KINDS, PowerUp


class TestPowerUp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def test_kinds_and_defaults(self) -> None:
        self.assertEqual(POWERUP_KINDS, ("shield", "rapid", "spread"))
        pickup = PowerUp(100.0, 200.0)
        self.assertIsInstance(pickup, CircleShape)
        self.assertEqual(pickup.radius, 16)
        self.assertIn(pickup.kind, POWERUP_KINDS)
        self.assertEqual(pickup.lifetime, 10.0)
        self.assertGreater(pickup.velocity.length(), 0.0)

    def test_explicit_kinds_and_colors(self) -> None:
        expected = {
            "shield": (80, 220, 255),
            "rapid": (255, 195, 45),
            "spread": (240, 80, 255),
        }
        for kind, expected_color in expected.items():
            with self.subTest(kind=kind):
                pickup = PowerUp(300, 400, kind=kind, lifetime=6.5)
                self.assertEqual(pickup.kind, kind)
                self.assertEqual(pickup.color, expected_color)
                self.assertEqual(pickup.lifetime, 6.5)

    def test_invalid_kind_raises_value_error(self) -> None:
        for bad_kind in ("laser", "invincible", ""):
            with self.subTest(kind=bad_kind):
                with self.assertRaises(ValueError):
                    PowerUp(100, 100, kind=bad_kind)

    def test_toroidal_wrap_fallback(self) -> None:
        pickup = PowerUp(SCREEN_WIDTH - 2, SCREEN_HEIGHT - 3, kind="shield")
        pickup.velocity = pygame.Vector2(20, 30)
        pickup.update(0.5)
        self.assertAlmostEqual(pickup.position.x, 8.0, places=4)
        self.assertAlmostEqual(pickup.position.y, 12.0, places=4)

        pickup.position = pygame.Vector2(2, 3)
        pickup.velocity = pygame.Vector2(-20, -30)
        pickup.update(0.5)
        self.assertAlmostEqual(pickup.position.x, SCREEN_WIDTH - 8.0, places=4)
        self.assertAlmostEqual(pickup.position.y, SCREEN_HEIGHT - 12.0, places=4)

    def test_uses_wrap_position_when_present(self) -> None:
        pickup = PowerUp(50, 50, kind="rapid")
        pickup.wrap_position = MagicMock()
        pickup.update(0.1)
        pickup.wrap_position.assert_called_once_with()

    def test_lifetime_expiration_calls_kill(self) -> None:
        group = pygame.sprite.Group()
        pickup = PowerUp(200, 200, kind="spread", lifetime=1.0)
        group.add(pickup)
        self.assertIn(pickup, group)

        pickup.update(0.6)
        self.assertAlmostEqual(pickup.lifetime, 0.4, places=5)
        self.assertIn(pickup, group)

        pickup.update(0.4)
        self.assertLessEqual(pickup.lifetime, 0.0)
        self.assertNotIn(pickup, group)

    def test_draw_smoke_normal_and_blinking(self) -> None:
        for kind in POWERUP_KINDS:
            for lifetime in (8.0, 2.4, 1.2, 0.25):
                with self.subTest(kind=kind, lifetime=lifetime):
                    self.surface.fill((0, 0, 0))
                    pickup = PowerUp(
                        SCREEN_WIDTH / 2,
                        SCREEN_HEIGHT / 2,
                        kind=kind,
                        lifetime=lifetime,
                    )
                    pickup.update(0.05)
                    pickup.draw(self.surface)
                    # Verify non-empty vector geometry was rendered around center.
                    center_px = self.surface.get_at(
                        (int(SCREEN_WIDTH / 2), int(SCREEN_HEIGHT / 2))
                    )
                    rim_has_color = any(
                        self.surface.get_at(
                            (int(SCREEN_WIDTH / 2) + dx, int(SCREEN_HEIGHT / 2) + dy)
                        )[:3]
                        != (0, 0, 0)
                        for dx in range(-20, 21, 2)
                        for dy in range(-20, 21, 2)
                    )
                    self.assertTrue(rim_has_color or center_px[:3] != (0, 0, 0))

    def test_blink_intensity_varies_smoothly_in_final_window(self) -> None:
        pickup = PowerUp(100, 100, kind="shield", lifetime=2.5)
        samples = []
        for t in (2.5, 2.35, 2.2, 1.8, 1.2, 0.5, 0.1):
            pickup.lifetime = t
            samples.append(pickup._blink_intensity())
        self.assertGreater(max(samples) - min(samples), 0.3)
        for val in samples:
            self.assertGreaterEqual(val, 0.1)
            self.assertLessEqual(val, 1.0)

    def test_draw_uses_wrap_offsets_when_present(self) -> None:
        self.surface.fill((0, 0, 0))
        pickup = PowerUp(10, 10, kind="spread", lifetime=5.0)
        pickup.wrap_offsets = MagicMock(
            return_value=[(0.0, 0.0), (100.0, 100.0)]
        )
        pickup.draw(self.surface)
        pickup.wrap_offsets.assert_called_once_with()
        mirrored_has_color = any(
            self.surface.get_at((110 + dx, 110 + dy))[:3] != (0, 0, 0)
            for dx in range(-18, 19, 3)
            for dy in range(-18, 19, 3)
        )
        self.assertTrue(mirrored_has_color)


if __name__ == "__main__":
    unittest.main()
