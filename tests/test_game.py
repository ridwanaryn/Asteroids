import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from asteroid import Asteroid
from constants import (
    COMBO_MAX_MULTIPLIER,
    COMBO_WINDOW_SECONDS,
    EXTRA_LIFE_SCORE,
    PLAYER_INVULN_SECONDS,
    PLAYER_MAX_LIVES,
    PLAYER_START_LIVES,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    WAVE_CLEAR_BONUS_BASE,
)
from game import Game
import logger
from powerup import PowerUp
from shot import Shot


class TestGameIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        cls.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.highscore_path = Path(self.temp_dir.name) / "highscores.json"
        self.game = Game(
            self.screen,
            enable_logging=False,
            highscore_path=self.highscore_path,
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _post_key(self, key: int) -> None:
        self.game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))

    def test_state_transitions_and_rendering_smoke(self) -> None:
        self.assertEqual(self.game.state, "TITLE")
        self.assertGreater(len(self.game.asteroids), 0)
        self.game.update(0.016)
        self.game.draw()

        # TITLE -> PLAYING
        self._post_key(pygame.K_RETURN)
        self.assertEqual(self.game.state, "PLAYING")
        self.assertIsNotNone(self.game.player)
        self.assertEqual(self.game.lives, PLAYER_START_LIVES)
        self.assertEqual(self.game.wave, 1)
        self.game.update(0.016)
        self.game.draw()

        # PLAYING -> PAUSED -> PLAYING
        self._post_key(pygame.K_p)
        self.assertEqual(self.game.state, "PAUSED")
        pulse_before_pause = self.game.pulse_time
        self.game.update(0.5)
        self.assertEqual(self.game.pulse_time, pulse_before_pause)
        self.game.draw()

        self._post_key(pygame.K_ESCAPE)
        self.assertEqual(self.game.state, "PLAYING")

        # Mute toggle anywhere
        self.assertFalse(self.game.sound.muted)
        self._post_key(pygame.K_m)
        self.assertTrue(self.game.sound.muted)
        self._post_key(pygame.K_m)
        self.assertFalse(self.game.sound.muted)

        # Force GAME_OVER via lethal hits
        assert self.game.player is not None
        for expected_lives in range(PLAYER_START_LIVES - 1, -1, -1):
            self.game.player.invuln_timer = 0.0
            Asteroid(self.game.player.position.x, self.game.player.position.y, 40)
            self.game.update(0.0)
            self.assertEqual(self.game.lives, expected_lives)

        self.assertEqual(self.game.state, "GAME_OVER")
        self.assertIsNone(self.game.player)
        self.assertIsNotNone(self.game.last_run_stats)
        self.game.update(0.016)
        self.game.draw()

        # GAME_OVER -> PLAYING via Space
        self._post_key(pygame.K_SPACE)
        self.assertEqual(self.game.state, "PLAYING")
        self.assertEqual(self.game.lives, PLAYER_START_LIVES)

        # PAUSED -> TITLE via T
        self._post_key(pygame.K_p)
        self._post_key(pygame.K_t)
        self.assertEqual(self.game.state, "TITLE")

    def test_shield_absorption_preserves_life(self) -> None:
        self.game.start_new_run()
        assert self.game.player is not None

        pu = PowerUp(
            self.game.player.position.x,
            self.game.player.position.y,
            kind="shield",
        )
        self.game.update(0.0)
        self.assertFalse(pu.alive())
        self.assertTrue(self.game.player.has_shield)

        Asteroid(self.game.player.position.x, self.game.player.position.y, 40)
        self.game.update(0.0)

        self.assertEqual(self.game.lives, PLAYER_START_LIVES)
        self.assertFalse(self.game.player.has_shield)
        self.assertGreater(self.game.player.invuln_timer, 0.0)
        self.assertEqual(self.game.state, "PLAYING")

    def test_unshielded_hit_decrements_life_grants_invuln_and_game_over(self) -> None:
        self.game.start_new_run()
        assert self.game.player is not None
        self.game.score = 1250
        self.game.shots_fired = 10
        self.game.shots_hit = 5
        self.game.combo_multiplier = 3
        self.game.combo_timer = 1.5

        # First hit: loses 1 life, resets combo, grants invulnerability
        Asteroid(self.game.player.position.x, self.game.player.position.y, 40)
        self.game.update(0.0)
        self.assertEqual(self.game.lives, PLAYER_START_LIVES - 1)
        self.assertAlmostEqual(
            self.game.player.invuln_timer, PLAYER_INVULN_SECONDS, places=2
        )
        self.assertEqual(self.game.combo_multiplier, 1)
        self.assertEqual(self.game.combo_timer, 0.0)

        # Invulnerability blocks immediate second hit
        self.game.update(0.0)
        self.assertEqual(self.game.lives, PLAYER_START_LIVES - 1)

        # Drain remaining lives
        while self.game.lives > 0:
            assert self.game.player is not None
            self.game.player.invuln_timer = 0.0
            self.game.update(0.0)

        self.assertEqual(self.game.state, "GAME_OVER")
        self.assertEqual(self.game.highscores.best_score(), 1250)
        self.assertEqual(self.game.highlight_rank, 0)

    def test_extra_life_at_10000_points_and_cap(self) -> None:
        self.game.start_new_run()
        self.assertEqual(self.game.lives, PLAYER_START_LIVES)

        self.game._award_score(EXTRA_LIFE_SCORE - 100)
        self.assertEqual(self.game.lives, PLAYER_START_LIVES)

        self.game._award_score(100)
        self.assertEqual(self.game.lives, PLAYER_START_LIVES + 1)

        # Award enough for many milestones; lives must cap at PLAYER_MAX_LIVES
        self.game._award_score(EXTRA_LIFE_SCORE * 5)
        self.assertEqual(self.game.lives, PLAYER_MAX_LIVES)

    def test_combo_escalation_and_timeout(self) -> None:
        self.game.start_new_run()
        self.game.asteroids.empty()
        # Keep a distant asteroid alive so wave clear bonus does not trigger mid-test
        keeper = Asteroid(100.0, 100.0, 60.0)
        keeper.velocity = pygame.Vector2(0, 0)

        # Hit 6 small asteroids in quick succession -> combo scales 1..5 and caps at 5
        expected_multipliers = (1, 2, 3, 4, 5, COMBO_MAX_MULTIPLIER)
        expected_total = 0
        for mult in expected_multipliers:
            asteroid = Asteroid(300.0, 300.0, 20.0)
            shot = Shot(300.0, 300.0)
            shot.velocity = pygame.Vector2(0, 0)
            with patch("game.random.random", return_value=0.99):
                self.game.update(0.01)
            self.assertFalse(asteroid.alive())
            self.assertEqual(self.game.combo_multiplier, mult)
            expected_total += 200 * mult
            self.assertEqual(self.game.score, expected_total)

        self.assertEqual(self.game.best_combo, COMBO_MAX_MULTIPLIER)

        # Let combo timer expire
        self.game.update(COMBO_WINDOW_SECONDS + 0.1)
        self.assertEqual(self.game.combo_multiplier, 1)
        self.assertEqual(self.game.combo_timer, 0.0)

    def test_wave_clear_progression_and_bonus(self) -> None:
        self.game.start_new_run()
        self.assertEqual(self.game.wave, 1)

        # Destroy all wave 1 asteroids
        for asteroid in list(self.game.asteroids):
            asteroid.kill()

        self.game.update(0.016)
        self.assertEqual(self.game.wave, 2)
        self.assertEqual(self.game.score, WAVE_CLEAR_BONUS_BASE)
        self.assertEqual(self.game.wave_banner_text, "WAVE 2")
        self.assertEqual(len(self.game.asteroids), 5)

    def test_opt_in_logging_behavior(self) -> None:
        orig_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as log_dir:
            os.chdir(log_dir)
            try:
                # Reset logger module globals cleanly for isolated test
                logger._frame_count = 0
                logger._state_log_initialized = False
                logger._event_log_initialized = False

                # Logging disabled: produces no JSONL files
                quiet_game = Game(
                    self.screen,
                    enable_logging=False,
                    highscore_path=Path(log_dir) / "hs1.json",
                )
                quiet_game.start_new_run()
                assert quiet_game.player is not None
                Asteroid(quiet_game.player.position.x, quiet_game.player.position.y, 40)
                for _ in range(60):
                    quiet_game.update(0.016)
                self.assertFalse(Path("game_state.jsonl").exists())
                self.assertFalse(Path("game_events.jsonl").exists())

                # Logging enabled: produces both state and event JSONL files
                logged_game = Game(
                    self.screen,
                    enable_logging=True,
                    highscore_path=Path(log_dir) / "hs2.json",
                )
                logged_game.start_new_run()
                assert logged_game.player is not None
                Asteroid(
                    logged_game.player.position.x,
                    logged_game.player.position.y,
                    40,
                )
                for _ in range(60):
                    logged_game.update(0.016)

                self.assertTrue(Path("game_state.jsonl").exists())
                self.assertTrue(Path("game_events.jsonl").exists())

                state_lines = Path("game_state.jsonl").read_text().strip().splitlines()
                event_lines = Path("game_events.jsonl").read_text().strip().splitlines()
                self.assertGreaterEqual(len(state_lines), 1)
                self.assertGreaterEqual(len(event_lines), 1)

                state_entry = json.loads(state_lines[0])
                self.assertEqual(state_entry["screen_size"], [SCREEN_WIDTH, SCREEN_HEIGHT])
                self.assertIn("asteroids", state_entry)

                event_entry = json.loads(event_lines[0])
                self.assertEqual(event_entry["type"], "player_hit")
            finally:
                os.chdir(orig_cwd)


if __name__ == "__main__":
    unittest.main()
