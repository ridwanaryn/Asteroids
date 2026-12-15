import os
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from sound import SAMPLE_RATE, SOUND_NAMES, SoundManager, _synthesize_all_buffers

EXPECTED_SOUND_KEYS = {
    "laser",
    "laser_spread",
    "explosion_small",
    "explosion_medium",
    "explosion_large",
    "player_hit",
    "shield_break",
    "powerup",
    "wave_clear",
    "extra_life",
    "ui_blip",
}


class TestSoundSynthesis(unittest.TestCase):
    def test_buffers_cover_all_expected_keys_with_valid_pcm(self) -> None:
        buffers = _synthesize_all_buffers()
        self.assertEqual(set(buffers.keys()), EXPECTED_SOUND_KEYS)
        self.assertEqual(set(SOUND_NAMES), EXPECTED_SOUND_KEYS)

        for name, buf in buffers.items():
            self.assertEqual(buf.typecode, "h", f"{name} must be 16-bit signed PCM")
            self.assertGreater(len(buf), 0, f"{name} buffer must be non-empty")
            self.assertTrue(
                any(sample != 0 for sample in buf),
                f"{name} buffer must not be silent",
            )


class TestSoundManager(unittest.TestCase):
    def tearDown(self) -> None:
        if pygame.mixer.get_init() is not None:
            pygame.mixer.quit()

    def test_init_succeeds_under_dummy_audio_and_loads_all_11_sounds(self) -> None:
        manager = SoundManager()

        self.assertTrue(manager.enabled)
        self.assertFalse(manager.muted)
        self.assertEqual(pygame.mixer.get_init(), (SAMPLE_RATE, -16, 1))
        self.assertEqual(set(manager.sounds.keys()), EXPECTED_SOUND_KEYS)

        for key in EXPECTED_SOUND_KEYS:
            snd = manager.sounds[key]
            self.assertIsInstance(snd, pygame.mixer.Sound)
            self.assertGreater(snd.get_length(), 0.0)

    def test_init_reconfigures_non_matching_existing_mixer(self) -> None:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        self.assertNotEqual(pygame.mixer.get_init(), (SAMPLE_RATE, -16, 1))

        manager = SoundManager()
        self.assertTrue(manager.enabled)
        self.assertEqual(pygame.mixer.get_init(), (SAMPLE_RATE, -16, 1))
        self.assertEqual(set(manager.sounds.keys()), EXPECTED_SOUND_KEYS)

    def test_disabled_init_skips_mixer_and_play_is_noop(self) -> None:
        with patch("pygame.mixer.init") as mock_init:
            manager = SoundManager(enabled=False)

        mock_init.assert_not_called()
        self.assertFalse(manager.enabled)
        self.assertFalse(manager.muted)
        self.assertEqual(manager.sounds, {})

        manager.play("laser")
        manager.play("does_not_exist")

    def test_mixer_init_error_falls_back_gracefully(self) -> None:
        with patch("pygame.mixer.init", side_effect=pygame.error("no audio device")):
            manager = SoundManager(enabled=True)

        self.assertFalse(manager.enabled)
        self.assertEqual(manager.sounds, {})
        manager.play("laser")

    def test_sound_creation_error_falls_back_gracefully(self) -> None:
        with patch("pygame.mixer.Sound", side_effect=pygame.error("buffer error")):
            manager = SoundManager(enabled=True)

        self.assertFalse(manager.enabled)
        self.assertEqual(manager.sounds, {})

    def test_play_all_valid_and_unknown_names(self) -> None:
        manager = SoundManager()
        for key in EXPECTED_SOUND_KEYS:
            manager.play(key)
        manager.play("unknown_sound")
        manager.play("")

    def test_play_respects_muted_and_enabled_flags(self) -> None:
        manager = SoundManager()
        mock_sound = MagicMock(spec=pygame.mixer.Sound)
        manager.sounds["laser"] = mock_sound

        manager.play("laser")
        mock_sound.play.assert_called_once()

        mock_sound.play.reset_mock()
        manager.set_muted(True)
        manager.play("laser")
        mock_sound.play.assert_not_called()

        manager.set_muted(False)
        manager.play("laser")
        mock_sound.play.assert_called_once()

        mock_sound.play.reset_mock()
        manager.enabled = False
        manager.play("laser")
        mock_sound.play.assert_not_called()

    def test_toggle_mute_and_set_muted(self) -> None:
        manager = SoundManager(enabled=False)
        self.assertFalse(manager.muted)

        self.assertTrue(manager.toggle_mute())
        self.assertTrue(manager.muted)

        self.assertFalse(manager.toggle_mute())
        self.assertFalse(manager.muted)

        manager.set_muted(True)
        self.assertTrue(manager.muted)
        manager.set_muted(True)
        self.assertTrue(manager.muted)

        manager.set_muted(False)
        self.assertFalse(manager.muted)


if __name__ == "__main__":
    unittest.main()
