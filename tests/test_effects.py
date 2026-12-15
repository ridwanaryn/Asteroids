import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from effects import FloatingTextManager, ParticleSystem, ScreenShake, Starfield


def _has_non_black_pixel(surface: pygame.Surface) -> bool:
    surface.lock()
    try:
        w, h = surface.get_size()
        for x in range(0, w, 4):
            for y in range(0, h, 4):
                r, g, b, *_ = surface.get_at((x, y))
                if r or g or b:
                    return True
        return False
    finally:
        surface.unlock()


class TestStarfield(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    def test_populates_three_layers_with_exact_count(self) -> None:
        sf = Starfield(width=800, height=600, count=90)
        self.assertEqual(len(sf.stars), 90)
        layers = {star.layer for star in sf.stars}
        self.assertEqual(layers, {0, 1, 2})

    def test_update_wraps_toroidally_and_applies_camera_parallax(self) -> None:
        sf = Starfield(width=200, height=150, count=12)
        sf.stars[0].x = 1.0
        sf.stars[0].y = 149.0
        sf.stars[0].layer = 2

        sf.update(0.5, camera_vel=pygame.Vector2(500.0, -500.0))
        for star in sf.stars:
            self.assertGreaterEqual(star.x, 0.0)
            self.assertLess(star.x, 200.0)
            self.assertGreaterEqual(star.y, 0.0)
            self.assertLess(star.y, 150.0)

        # Near layer reacts stronger to camera velocity than far layer.
        far = Starfield(width=1000, height=1000, count=3)
        for idx, star in enumerate(far.stars):
            star.layer = idx
            star.x = 500.0
            star.y = 500.0
        far.update(1.0, camera_vel=pygame.Vector2(1000.0, 0.0))
        self.assertLess(far.stars[2].x, far.stars[0].x)

    def test_draw_renders_stars_onto_surface(self) -> None:
        sf = Starfield(width=160, height=120, count=60)
        surface = pygame.Surface((160, 120))
        surface.fill((0, 0, 0))
        sf.draw(surface)
        # Check pixel-by-pixel because 1px stars may sit between stride steps.
        found = False
        for star in sf.stars:
            ix = int(star.x) % 160
            iy = int(star.y) % 120
            if surface.get_at((ix, iy))[:3] != (0, 0, 0):
                found = True
                break
        self.assertTrue(found)


class TestParticleSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    def test_all_emitters_populate_and_handle_zero_direction(self) -> None:
        ps = ParticleSystem()
        ps.emit_asteroid_explosion(pygame.Vector2(200, 200), radius=40)
        self.assertGreater(len(ps.particles), 0)
        self.assertGreater(len(ps.shockwaves), 0)
        self.assertTrue(any(p.kind == "shard" for p in ps.particles))
        self.assertTrue(any(p.kind == "spark" for p in ps.particles))

        ps.clear()
        ps.emit_ship_explosion((300, 300))
        self.assertGreater(len(ps.particles), 20)
        self.assertEqual(len(ps.shockwaves), 2)

        ps.clear()
        ps.emit_muzzle_flash((100, 100), pygame.Vector2(0, 0))
        self.assertGreater(len(ps.particles), 0)

        ps.clear()
        ps.emit_thruster((100, 100), (0, 0))
        self.assertGreater(len(ps.particles), 0)

        ps.clear()
        ps.emit_powerup_pickup((120, 120), (80, 255, 160))
        self.assertGreater(len(ps.particles), 0)
        self.assertEqual(len(ps.shockwaves), 1)

        ps.clear()
        ps.emit_shield_break((150, 150))
        self.assertGreater(len(ps.particles), 0)
        self.assertEqual(len(ps.shockwaves), 1)

        ps.clear()
        ps.emit_shockwave((180, 180), max_radius=90.0, color=(0, 240, 255), duration=0.5)
        self.assertEqual(len(ps.shockwaves), 1)

    def test_update_applies_drag_expansion_and_cleanup(self) -> None:
        ps = ParticleSystem()
        ps.emit_asteroid_explosion((200, 200), radius=30)
        initial_speeds = [p.vel.length() for p in ps.particles]
        initial_radius = ps.shockwaves[0].current_radius

        ps.update(0.05)
        self.assertGreater(ps.shockwaves[0].current_radius, initial_radius)
        for p, v0 in zip(ps.particles, initial_speeds):
            if v0 > 0:
                self.assertLess(p.vel.length(), v0)

        # Advance well past all lifetimes so everything cleans up.
        for _ in range(30):
            ps.update(0.1)
        self.assertEqual(len(ps.particles), 0)
        self.assertEqual(len(ps.shockwaves), 0)

    def test_draw_and_clear(self) -> None:
        ps = ParticleSystem()
        ps.emit_ship_explosion((120, 120))
        ps.update(0.05)

        surface = pygame.Surface((240, 240))
        surface.fill((0, 0, 0))
        ps.draw(surface)
        self.assertTrue(_has_non_black_pixel(surface))

        ps.clear()
        self.assertEqual(len(ps.particles), 0)
        self.assertEqual(len(ps.shockwaves), 0)


class TestFloatingTextManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    def test_spawn_rise_decay_and_clear(self) -> None:
        ft = FloatingTextManager()
        ft.spawn("+200", (120, 120), color=(0, 240, 255), size=24, duration=0.5)
        self.assertEqual(len(ft.items), 1)
        start_y = ft.items[0].pos.y

        ft.update(0.1)
        self.assertEqual(len(ft.items), 1)
        self.assertLess(ft.items[0].pos.y, start_y)

        surface = pygame.Surface((240, 240))
        surface.fill((0, 0, 0))
        ft.draw(surface)
        self.assertTrue(_has_non_black_pixel(surface))

        # Expire after remaining duration
        for _ in range(10):
            ft.update(0.1)
        self.assertEqual(len(ft.items), 0)

        ft.spawn("SHIELD!", (120, 120))
        self.assertEqual(len(ft.items), 1)
        ft.clear()
        self.assertEqual(len(ft.items), 0)


class TestScreenShake(unittest.TestCase):
    def test_add_decay_and_reset(self) -> None:
        shake = ScreenShake()
        self.assertEqual(shake.offset(), (0, 0))

        shake.add(0.0)
        shake.add(-5.0)
        self.assertEqual(shake.offset(), (0, 0))

        shake.add(12.0)
        self.assertNotEqual(shake.offset(), (0, 0))

        initial_mag = abs(shake.offset()[0]) + abs(shake.offset()[1])
        self.assertGreater(initial_mag, 0)

        for _ in range(40):
            shake.update(0.05)
        self.assertEqual(shake.offset(), (0, 0))

        shake.add(15.0)
        self.assertNotEqual(shake.offset(), (0, 0))
        shake.reset()
        self.assertEqual(shake.offset(), (0, 0))


if __name__ == "__main__":
    unittest.main()
