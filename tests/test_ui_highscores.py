from __future__ import annotations

from datetime import date
import json
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from highscores import HighScoreEntry, HighScoreManager
from ui import HudState, RunStats, UIRenderer


class TestHighScoreManager(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.filepath = Path(self.tmpdir.name) / "highscores.json"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_missing_file_returns_empty(self) -> None:
        manager = HighScoreManager(self.filepath)
        self.assertEqual(manager.entries, [])
        self.assertEqual(manager.best_score(), 0)
        self.assertEqual(manager.load(), [])

    def test_corrupted_and_invalid_json_recover_safely(self) -> None:
        self.filepath.write_text("{corrupt json!!!", encoding="utf-8")
        manager = HighScoreManager(self.filepath)
        self.assertEqual(manager.entries, [])
        self.assertEqual(manager.best_score(), 0)

        self.filepath.write_text('{"not": "a list"}', encoding="utf-8")
        self.assertEqual(manager.load(), [])

        self.filepath.write_text(
            json.dumps([
                {"score": "bad", "wave": 1, "accuracy": 50.0, "date": "2026-01-01"},
                {"score": 0, "wave": 1, "accuracy": 50.0, "date": "2026-01-01"},
                "not_a_dict",
            ]),
            encoding="utf-8",
        )
        self.assertEqual(manager.load(), [])

    def test_ignores_non_positive_scores(self) -> None:
        manager = HighScoreManager(self.filepath)
        self.assertEqual(manager.record(0, 1, 50.0), (False, None))
        self.assertEqual(manager.record(-100, 2, 75.0), (False, None))
        self.assertEqual(manager.entries, [])
        self.assertFalse(self.filepath.exists())

    def test_record_persists_and_reloads(self) -> None:
        manager = HighScoreManager(self.filepath)
        is_best, rank = manager.record(1250, 4, 62.5)
        self.assertTrue(is_best)
        self.assertEqual(rank, 0)
        self.assertEqual(manager.best_score(), 1250)
        self.assertTrue(self.filepath.exists())

        reloaded = HighScoreManager(self.filepath)
        self.assertEqual(len(reloaded.entries), 1)
        entry = reloaded.entries[0]
        self.assertEqual(entry.score, 1250)
        self.assertEqual(entry.wave, 4)
        self.assertAlmostEqual(entry.accuracy, 62.5)
        self.assertEqual(entry.date, date.today().isoformat())

    def test_sorting_tiebreakers_and_trim_to_max_entries(self) -> None:
        manager = HighScoreManager(self.filepath, max_entries=5)
        self.assertEqual(manager.record(300, 2, 40.0), (True, 0))
        self.assertEqual(manager.record(500, 2, 40.0), (True, 0))
        # Tie on score -> higher wave wins
        self.assertEqual(manager.record(500, 3, 20.0), (True, 0))
        # Tie on score and wave -> higher accuracy wins
        self.assertEqual(manager.record(500, 3, 55.0), (True, 0))
        self.assertEqual(manager.record(400, 4, 80.0), (False, 3))

        self.assertEqual(len(manager.entries), 5)
        self.assertEqual(
            [(e.score, e.wave, e.accuracy) for e in manager.entries],
            [
                (500, 3, 55.0),
                (500, 3, 20.0),
                (500, 2, 40.0),
                (400, 4, 80.0),
                (300, 2, 40.0),
            ],
        )

        # Score falling outside top 5 returns (False, None)
        self.assertEqual(manager.record(150, 1, 90.0), (False, None))
        self.assertEqual(len(manager.entries), 5)
        self.assertEqual(manager.entries[-1].score, 300)

        # Score beating the 5th entry enters at rank 4
        self.assertEqual(manager.record(350, 2, 50.0), (False, 4))
        self.assertEqual(manager.entries[-1].score, 350)


class TestUIRenderer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()

    @classmethod
    def tearDownClass(cls) -> None:
        pygame.quit()

    def setUp(self) -> None:
        self.renderer = UIRenderer(1280, 720)
        self.screen = pygame.Surface((1280, 720))
        self.sample_scores = [
            HighScoreEntry(score=4200, wave=7, accuracy=71.5, date="2026-12-15"),
            HighScoreEntry(score=3100, wave=5, accuracy=64.0, date="2026-12-14"),
            HighScoreEntry(score=1800, wave=3, accuracy=52.3, date="2026-12-13"),
        ]

    @staticmethod
    def _has_non_black_pixels(surface: pygame.Surface) -> bool:
        bbox = surface.get_bounding_rect()
        return bbox.width > 0 and bbox.height > 0

    def test_draw_hud_variants(self) -> None:
        self.screen.fill((0, 0, 0))
        hud_active = HudState(
            score=2450,
            high_score=4200,
            lives=3,
            wave=4,
            combo_multiplier=4,
            combo_ratio=0.75,
            has_shield=True,
            rapid_ratio=0.6,
            spread_ratio=0.35,
            muted=True,
            wave_banner_text="WAVE 4",
            wave_banner_alpha=0.85,
        )
        self.renderer.draw_hud(self.screen, hud_active)
        self.assertTrue(self._has_non_black_pixels(self.screen))

        # Edge cases: 0 lives, many lives, no active powerups/combo
        self.screen.fill((0, 0, 0))
        hud_minimal = HudState(
            score=0,
            high_score=0,
            lives=9,
            wave=1,
            combo_multiplier=1,
            combo_ratio=0.0,
            has_shield=False,
            rapid_ratio=0.0,
            spread_ratio=0.0,
            muted=False,
            wave_banner_text="",
            wave_banner_alpha=0.0,
        )
        self.renderer.draw_hud(self.screen, hud_minimal)
        self.assertTrue(self._has_non_black_pixels(self.screen))

    def test_draw_title_screen(self) -> None:
        self.screen.fill((0, 0, 0))
        self.renderer.draw_title_screen(self.screen, [], pulse_time=0.0)
        self.assertTrue(self._has_non_black_pixels(self.screen))

        self.screen.fill((0, 0, 0))
        self.renderer.draw_title_screen(self.screen, self.sample_scores, pulse_time=1.25)
        self.assertTrue(self._has_non_black_pixels(self.screen))

    def test_draw_pause_overlay(self) -> None:
        for muted in (False, True):
            self.screen.fill((0, 0, 0))
            self.renderer.draw_pause_overlay(self.screen, muted=muted)
            self.assertTrue(self._has_non_black_pixels(self.screen))

    def test_draw_game_over_overlay(self) -> None:
        stats_best = RunStats(
            score=5000,
            wave=8,
            asteroids_destroyed=64,
            shots_fired=120,
            shots_hit=90,
            accuracy=75.0,
            best_combo=6,
            is_new_high_score=True,
        )
        self.screen.fill((0, 0, 0))
        self.renderer.draw_game_over_overlay(
            self.screen,
            stats_best,
            self.sample_scores,
            highlight_rank=0,
            pulse_time=0.75,
        )
        self.assertTrue(self._has_non_black_pixels(self.screen))

        stats_regular = RunStats(
            score=400,
            wave=2,
            asteroids_destroyed=5,
            shots_fired=20,
            shots_hit=6,
            accuracy=30.0,
            best_combo=2,
            is_new_high_score=False,
        )
        self.screen.fill((0, 0, 0))
        self.renderer.draw_game_over_overlay(
            self.screen,
            stats_regular,
            [],
            highlight_rank=None,
            pulse_time=2.1,
        )
        self.assertTrue(self._has_non_black_pixels(self.screen))


if __name__ == "__main__":
    unittest.main()
