from __future__ import annotations

from pathlib import Path
import random

import pygame

from asteroid import Asteroid, RIM_COLORS
from asteroidfield import AsteroidField
from constants import (
    BG_COLOR,
    COMBO_MAX_MULTIPLIER,
    COMBO_WINDOW_SECONDS,
    EXTRA_LIFE_SCORE,
    HIGHSCORES_FILE,
    MAX_HIGHSCORES,
    PLAYER_INVULN_SECONDS,
    PLAYER_MAX_LIVES,
    PLAYER_START_LIVES,
    POWERUP_DROP_CHANCE,
    POWERUP_LIFETIME_SECONDS,
    POWERUP_RAPID_DURATION,
    POWERUP_SPREAD_DURATION,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SHIELD_COLOR,
    SHIP_COLOR,
    WAVE_BANNER_SECONDS,
    WAVE_CLEAR_BONUS_BASE,
)
from effects import FloatingTextManager, ParticleSystem, ScreenShake, Starfield
from highscores import HighScoreManager
import logger
from player import Player
from powerup import PowerUp
from shot import Shot
from sound import SoundManager
from ui import HudState, RunStats, UIRenderer


class Game:
    """Top-level state machine, collision loop, effects, audio, and UI coordinator."""

    STATES = ("TITLE", "PLAYING", "PAUSED", "GAME_OVER")

    def __init__(
        self,
        screen: pygame.Surface,
        enable_logging: bool = False,
        highscore_path: str | Path = HIGHSCORES_FILE,
    ) -> None:
        self.screen: pygame.Surface = screen
        self.enable_logging: bool = bool(enable_logging)
        self.world_surface: pygame.Surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

        self.running: bool = True
        self._fullscreen: bool = False
        self.state: str = "TITLE"
        self.pulse_time: float = 0.0

        self.starfield: Starfield = Starfield(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.particles: ParticleSystem = ParticleSystem()
        self.floating_text: FloatingTextManager = FloatingTextManager()
        self.shake: ScreenShake = ScreenShake()
        self.sound: SoundManager = SoundManager()
        self.highscores: HighScoreManager = HighScoreManager(
            filepath=highscore_path,
            max_entries=MAX_HIGHSCORES,
        )
        self.ui: UIRenderer = UIRenderer(SCREEN_WIDTH, SCREEN_HEIGHT)

        self.updatable: pygame.sprite.Group = pygame.sprite.Group()
        self.drawable: pygame.sprite.Group = pygame.sprite.Group()
        self.asteroids: pygame.sprite.Group = pygame.sprite.Group()
        self.shots: pygame.sprite.Group = pygame.sprite.Group()
        self.powerups: pygame.sprite.Group = pygame.sprite.Group()

        self._bind_containers()
        self.asteroid_field: AsteroidField = AsteroidField()
        self.player: Player | None = None

        self.score: int = 0
        self.lives: int = PLAYER_START_LIVES
        self.wave: int = 1
        self.next_extra_life_score: int = EXTRA_LIFE_SCORE
        self.combo_multiplier: int = 1
        self.combo_timer: float = 0.0
        self.best_combo: int = 1
        self.asteroids_destroyed: int = 0
        self.shots_fired: int = 0
        self.shots_hit: int = 0
        self.wave_banner_text: str = ""
        self.wave_banner_timer: float = 0.0
        self.last_run_stats: RunStats | None = None
        self.highlight_rank: int | None = None

        self.enter_title()

    def _bind_containers(self) -> None:
        Player.containers = (self.updatable, self.drawable)
        Asteroid.containers = (self.asteroids, self.updatable, self.drawable)
        Shot.containers = (self.shots, self.updatable, self.drawable)
        PowerUp.containers = (self.powerups, self.updatable, self.drawable)
        AsteroidField.containers = (self.updatable,)

    def _clear_world(self) -> None:
        self.updatable.empty()
        self.drawable.empty()
        self.asteroids.empty()
        self.shots.empty()
        self.powerups.empty()
        self.particles.clear()
        self.floating_text.clear()
        self.shake.reset()
        self.player = None

    def enter_title(self) -> None:
        """Transition to the title screen with drifting background asteroids."""
        self._bind_containers()
        self._clear_world()
        self.asteroid_field = AsteroidField()
        self.asteroid_field.spawn_background_field()
        self.wave_banner_text = ""
        self.wave_banner_timer = 0.0
        self.state = "TITLE"

    def start_new_run(self) -> None:
        """Reset run state and start Wave 1."""
        self._bind_containers()
        self._clear_world()
        self.asteroid_field = AsteroidField()
        self.player = Player(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)

        self.score = 0
        self.lives = PLAYER_START_LIVES
        self.wave = 1
        self.next_extra_life_score = EXTRA_LIFE_SCORE
        self.combo_multiplier = 1
        self.combo_timer = 0.0
        self.best_combo = 1
        self.asteroids_destroyed = 0
        self.shots_fired = 0
        self.shots_hit = 0
        self.last_run_stats = None
        self.highlight_rank = None

        self.wave_banner_text = f"WAVE {self.wave}"
        self.wave_banner_timer = WAVE_BANNER_SECONDS
        self.asteroid_field.spawn_wave(self.wave, self.player.position)
        self.state = "PLAYING"
        self.sound.play("ui_blip")

    def toggle_fullscreen(self) -> None:
        """Toggle between windowed and scaled fullscreen display modes."""
        self._fullscreen = not self._fullscreen
        flags = (pygame.FULLSCREEN | pygame.SCALED) if self._fullscreen else 0
        try:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
        except pygame.error:
            pass

    def handle_event(self, event: pygame.event.Event) -> None:
        """Process a single Pygame event according to the current game state."""
        if event.type == pygame.QUIT:
            self.running = False
            return

        if event.type != pygame.KEYDOWN:
            return

        key = event.key
        if key == pygame.K_m:
            muted = self.sound.toggle_mute()
            if not muted:
                self.sound.play("ui_blip")
            return

        if key == pygame.K_F11:
            self.toggle_fullscreen()
            return

        if self.state == "TITLE":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.start_new_run()
            elif key in (pygame.K_ESCAPE, pygame.K_q):
                self.running = False
        elif self.state == "PLAYING":
            if key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PAUSED"
                self.sound.play("ui_blip")
        elif self.state == "PAUSED":
            if key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PLAYING"
                self.sound.play("ui_blip")
            elif key == pygame.K_r:
                self.start_new_run()
            elif key == pygame.K_t:
                self.sound.play("ui_blip")
                self.enter_title()
            elif key == pygame.K_q:
                self.running = False
        elif self.state == "GAME_OVER":
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_r):
                self.start_new_run()
            elif key in (pygame.K_ESCAPE, pygame.K_t):
                self.sound.play("ui_blip")
                self.enter_title()
            elif key == pygame.K_q:
                self.running = False

    def _log_current_state(self) -> None:
        screen = self.screen
        updatable = self.updatable
        drawable = self.drawable
        asteroids = self.asteroids
        shots = self.shots
        powerups = self.powerups
        player = self.player
        logger.log_state()

    def _award_score(self, points: int) -> None:
        if points <= 0:
            return
        self.score += points
        while self.score >= self.next_extra_life_score:
            self.next_extra_life_score += EXTRA_LIFE_SCORE
            if self.lives < PLAYER_MAX_LIVES:
                self.lives += 1
                popup_pos = (
                    self.player.position
                    if self.player is not None
                    else pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
                )
                self.floating_text.spawn(
                    "1-UP!",
                    popup_pos,
                    color=(80, 255, 170),
                    size=26,
                    duration=1.4,
                )
                self.sound.play("extra_life")

    def _handle_shot_asteroid_collisions(self) -> None:
        for asteroid in list(self.asteroids):
            if not asteroid.alive():
                continue
            for shot in list(self.shots):
                if not shot.alive():
                    continue
                if not asteroid.collides_with(shot):
                    continue

                shot.kill()
                self.shots_hit += 1
                self.asteroids_destroyed += 1

                if self.combo_timer > 0.0:
                    self.combo_multiplier = min(
                        COMBO_MAX_MULTIPLIER, self.combo_multiplier + 1
                    )
                else:
                    self.combo_multiplier = 1
                self.combo_timer = COMBO_WINDOW_SECONDS
                self.best_combo = max(self.best_combo, self.combo_multiplier)

                points = asteroid.score_value() * self.combo_multiplier
                self._award_score(points)

                kind = asteroid.kind
                pos = asteroid.position.copy()
                radius = asteroid.radius
                rim_color = RIM_COLORS.get(kind, (150, 210, 255))

                self.particles.emit_asteroid_explosion(pos, radius, color=rim_color)
                popup_text = (
                    f"+{points}"
                    if self.combo_multiplier == 1
                    else f"+{points} x{self.combo_multiplier}"
                )
                popup_color = (
                    (255, 195, 45) if self.combo_multiplier >= 3 else (232, 244, 255)
                )
                self.floating_text.spawn(
                    popup_text, pos, color=popup_color, size=20, duration=0.9
                )

                shake_amount = {1: 3.0, 2: 5.5, 3: 8.5}.get(kind, 5.0)
                self.shake.add(shake_amount)
                sfx_name = {
                    1: "explosion_small",
                    2: "explosion_medium",
                    3: "explosion_large",
                }.get(kind, "explosion_medium")
                self.sound.play(sfx_name)

                if self.enable_logging:
                    logger.log_event(
                        "asteroid_shot",
                        score=self.score,
                        combo=self.combo_multiplier,
                        kind=kind,
                    )

                children = asteroid.split()
                if children and self.enable_logging:
                    logger.log_event(
                        "asteroid_split",
                        parent_kind=kind,
                        children=len(children),
                    )

                if random.random() < POWERUP_DROP_CHANCE:
                    PowerUp(pos.x, pos.y, lifetime=POWERUP_LIFETIME_SECONDS)

                break

    def _handle_player_powerup_collisions(self) -> None:
        if self.player is None or not self.player.alive():
            return
        labels = {
            "shield": "SHIELD!",
            "rapid": "RAPID FIRE!",
            "spread": "SPREAD SHOT!",
        }
        for pu in list(self.powerups):
            if not pu.alive():
                continue
            if self.player.collides_with(pu):
                self.player.apply_powerup(pu.kind)
                self.particles.emit_powerup_pickup(pu.position, pu.color)
                self.floating_text.spawn(
                    labels.get(pu.kind, pu.kind.upper()),
                    pu.position,
                    color=pu.color,
                    size=24,
                    duration=1.1,
                )
                self.sound.play("powerup")
                pu.kill()

    def _handle_player_asteroid_collisions(self) -> None:
        if (
            self.player is None
            or not self.player.alive()
            or self.player.invuln_timer > 0.0
        ):
            return

        for asteroid in list(self.asteroids):
            if not asteroid.alive() or not asteroid.collides_with(self.player):
                continue

            if self.player.has_shield:
                self.player.has_shield = False
                self.player.invuln_timer = 1.0
                self.particles.emit_shield_break(self.player.position)
                self.floating_text.spawn(
                    "SHIELD BROKEN",
                    self.player.position,
                    color=SHIELD_COLOR,
                    size=20,
                    duration=0.9,
                )
                self.sound.play("shield_break")
                self.shake.add(6.0)
                return

            self.lives -= 1
            self.combo_multiplier = 1
            self.combo_timer = 0.0
            self.particles.emit_ship_explosion(self.player.position)
            self.shake.add(14.0)
            self.sound.play("player_hit")

            if self.enable_logging:
                logger.log_event(
                    "player_hit",
                    lives=self.lives,
                    score=self.score,
                    wave=self.wave,
                )

            if self.lives <= 0:
                accuracy = (
                    (self.shots_hit / self.shots_fired) * 100.0
                    if self.shots_fired > 0
                    else 0.0
                )
                is_new_best, rank_index = self.highscores.record(
                    self.score, self.wave, accuracy
                )
                self.highlight_rank = rank_index
                self.last_run_stats = RunStats(
                    score=self.score,
                    wave=self.wave,
                    asteroids_destroyed=self.asteroids_destroyed,
                    shots_fired=self.shots_fired,
                    shots_hit=self.shots_hit,
                    accuracy=accuracy,
                    best_combo=self.best_combo,
                    is_new_high_score=is_new_best,
                )
                self.player.kill()
                self.player = None
                self.state = "GAME_OVER"
                self.sound.play("ui_blip")
            else:
                self.player.reset_for_respawn(
                    SCREEN_WIDTH / 2,
                    SCREEN_HEIGHT / 2,
                    PLAYER_INVULN_SECONDS,
                )
            return

    def _check_wave_clear(self) -> None:
        if self.state != "PLAYING" or self.player is None:
            return
        if len(self.asteroids) > 0:
            return

        cleared_wave = self.wave
        self.wave += 1
        bonus = WAVE_CLEAR_BONUS_BASE * (self.wave - 1)
        self._award_score(bonus)
        self.wave_banner_text = f"WAVE {self.wave}"
        self.wave_banner_timer = WAVE_BANNER_SECONDS
        self.floating_text.spawn(
            f"WAVE {cleared_wave} CLEARED +{bonus}",
            (SCREEN_WIDTH / 2, SCREEN_HEIGHT * 0.34),
            color=SHIP_COLOR,
            size=26,
            duration=1.5,
        )
        self.sound.play("wave_clear")
        self.asteroid_field.spawn_wave(self.wave, self.player.position)

    def update(self, dt: float) -> None:
        """Advance simulation for the current game state by `dt` seconds."""
        if dt < 0.0:
            dt = 0.0

        if self.state == "PAUSED":
            return

        self.pulse_time += dt

        if self.state == "TITLE":
            self.starfield.update(dt)
            self.updatable.update(dt)
            self.particles.update(dt)
            self.floating_text.update(dt)
            self.shake.update(dt)
            return

        if self.state == "GAME_OVER":
            self.starfield.update(dt)
            self.updatable.update(dt)
            self.particles.update(dt)
            self.floating_text.update(dt)
            self.shake.update(dt)
            return

        # PLAYING
        if self.enable_logging:
            self._log_current_state()

        cam_vel = self.player.velocity if self.player is not None else None
        self.starfield.update(dt, cam_vel)
        self.updatable.update(dt)

        if self.player is not None and self.player.alive():
            if self.player.thrusting:
                backward = -self.player.forward_vector()
                rear = self.player.position + backward * (self.player.radius * 0.9)
                self.particles.emit_thruster(rear, backward)

            fired_shots = self.player.consume_fired_shots()
            if fired_shots:
                self.shots_fired += len(fired_shots)
                nose = self.player.triangle()[0]
                forward = self.player.forward_vector()
                self.particles.emit_muzzle_flash(
                    nose, forward, color=fired_shots[0].color
                )
                self.sound.play("laser_spread" if len(fired_shots) > 1 else "laser")

        if self.wave_banner_timer > 0.0:
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)

        if self.combo_timer > 0.0:
            self.combo_timer = max(0.0, self.combo_timer - dt)
            if self.combo_timer == 0.0:
                self.combo_multiplier = 1

        self._handle_shot_asteroid_collisions()
        self._handle_player_powerup_collisions()
        self._handle_player_asteroid_collisions()
        self._check_wave_clear()

        self.particles.update(dt)
        self.floating_text.update(dt)
        self.shake.update(dt)

    def _build_hud_state(self) -> HudState:
        combo_ratio = (
            self.combo_timer / COMBO_WINDOW_SECONDS
            if COMBO_WINDOW_SECONDS > 0.0
            else 0.0
        )
        has_shield = bool(self.player.has_shield) if self.player is not None else False
        rapid_ratio = (
            self.player.rapid_fire_timer / POWERUP_RAPID_DURATION
            if self.player is not None and POWERUP_RAPID_DURATION > 0.0
            else 0.0
        )
        spread_ratio = (
            self.player.spread_shot_timer / POWERUP_SPREAD_DURATION
            if self.player is not None and POWERUP_SPREAD_DURATION > 0.0
            else 0.0
        )
        banner_alpha = (
            min(1.0, self.wave_banner_timer / 0.6)
            if self.wave_banner_timer > 0.0
            else 0.0
        )
        return HudState(
            score=self.score,
            high_score=max(self.highscores.best_score(), self.score),
            lives=self.lives,
            wave=self.wave,
            combo_multiplier=self.combo_multiplier,
            combo_ratio=combo_ratio,
            has_shield=has_shield,
            rapid_ratio=rapid_ratio,
            spread_ratio=spread_ratio,
            muted=self.sound.muted,
            wave_banner_text=self.wave_banner_text,
            wave_banner_alpha=banner_alpha,
        )

    def draw(self) -> None:
        """Render the shaken world surface and sharp unshaken UI overlays."""
        self.world_surface.fill(BG_COLOR)
        self.starfield.draw(self.world_surface)

        for sprite in self.asteroids:
            sprite.draw(self.world_surface)
        for sprite in self.powerups:
            sprite.draw(self.world_surface)
        for sprite in self.shots:
            sprite.draw(self.world_surface)
        if self.player is not None and self.player.alive():
            self.player.draw(self.world_surface)

        self.particles.draw(self.world_surface)
        self.floating_text.draw(self.world_surface)

        self.screen.fill(BG_COLOR)
        shake_x, shake_y = self.shake.offset()
        self.screen.blit(self.world_surface, (shake_x, shake_y))

        if self.state == "TITLE":
            self.ui.draw_title_screen(
                self.screen, self.highscores.entries, self.pulse_time
            )
        elif self.state in ("PLAYING", "PAUSED"):
            self.ui.draw_hud(self.screen, self._build_hud_state())
            if self.state == "PAUSED":
                self.ui.draw_pause_overlay(self.screen, self.sound.muted)
        elif self.state == "GAME_OVER" and self.last_run_stats is not None:
            self.ui.draw_game_over_overlay(
                self.screen,
                self.last_run_stats,
                self.highscores.entries,
                self.highlight_rank,
                self.pulse_time,
            )
