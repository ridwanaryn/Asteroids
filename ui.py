from __future__ import annotations

from dataclasses import dataclass
import math
import pygame

from highscores import HighScoreEntry

_CYAN = (0, 240, 255)
_SHIELD_CYAN = (80, 220, 255)
_AMBER = (255, 195, 45)
_MAGENTA = (240, 80, 255)
_CORAL = (255, 85, 110)
_MINT = (80, 255, 170)
_ICE_WHITE = (232, 244, 255)
_MUTED_BLUE = (135, 160, 195)
_PANEL_BG = (10, 16, 34, 215)
_MODAL_BG = (10, 16, 36, 235)
_SCRIM_BG = (4, 8, 18, 180)
_BAR_BG = (18, 28, 54, 220)


@dataclass
class HudState:
    score: int
    high_score: int
    lives: int
    wave: int
    combo_multiplier: int
    combo_ratio: float
    has_shield: bool
    rapid_ratio: float
    spread_ratio: float
    muted: bool
    wave_banner_text: str = ""
    wave_banner_alpha: float = 0.0


@dataclass
class RunStats:
    score: int
    wave: int
    asteroids_destroyed: int
    shots_fired: int
    shots_hit: int
    accuracy: float
    best_combo: int
    is_new_high_score: bool


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _normalize_alpha(alpha: float) -> int:
    if alpha <= 0.0:
        return 0
    if alpha <= 1.0:
        return int(round(alpha * 255))
    return min(255, int(round(alpha)))


def _make_font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        return pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", size, bold=bold)
    except pygame.error:
        return pygame.font.Font(None, size)


class UIRenderer:
    """Renders Neon Arcade Vector HUD, Title, Pause, and Game Over overlays."""

    def __init__(self, width: int = 1280, height: int = 720) -> None:
        self.width = int(width)
        self.height = int(height)
        if not pygame.font.get_init():
            pygame.font.init()

        self.font_title = _make_font(64, bold=True)
        self.font_heading = _make_font(42, bold=True)
        self.font_large = _make_font(28, bold=True)
        self.font_medium = _make_font(20, bold=True)
        self.font_body = _make_font(17, bold=False)
        self.font_small = _make_font(14, bold=True)
        self.font_micro = _make_font(12, bold=True)

    @staticmethod
    def _blit_text(
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        pos: tuple[int, int],
        *,
        anchor: str = "topleft",
        alpha: int = 255,
    ) -> pygame.Rect:
        rendered = font.render(text, True, color)
        if alpha < 255:
            rendered = rendered.copy()
            rendered.set_alpha(max(0, min(255, alpha)))
        rect = rendered.get_rect(**{anchor: pos})
        surface.blit(rendered, rect)
        return rect

    def _draw_glow_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        color: tuple[int, int, int],
        pos: tuple[int, int],
        *,
        anchor: str = "center",
        core_color: tuple[int, int, int] = _ICE_WHITE,
        alpha: int = 255,
        glow_radius: int = 2,
    ) -> pygame.Rect:
        if alpha <= 0:
            return pygame.Rect(pos[0], pos[1], 0, 0)

        glow_surf = font.render(text, True, color)
        glow_alpha = max(0, min(255, int(alpha * 0.28)))
        glow_surf.set_alpha(glow_alpha)
        base_rect = glow_surf.get_rect(**{anchor: pos})

        for dx, dy in (
            (-glow_radius, 0),
            (glow_radius, 0),
            (0, -glow_radius),
            (0, glow_radius),
            (-glow_radius, -glow_radius),
            (glow_radius, glow_radius),
        ):
            surface.blit(glow_surf, (base_rect.x + dx, base_rect.y + dy))

        return self._blit_text(
            surface,
            text,
            font,
            core_color,
            pos,
            anchor=anchor,
            alpha=alpha,
        )

    @staticmethod
    def _draw_panel(
        surface: pygame.Surface,
        rect: pygame.Rect,
        border_color: tuple[int, int, int],
        fill_color: tuple[int, int, int, int] = _PANEL_BG,
        radius: int = 10,
        border_width: int = 2,
    ) -> None:
        if rect.width <= 0 or rect.height <= 0:
            return
        pad = 4
        panel = pygame.Surface((rect.width + pad * 2, rect.height + pad * 2), pygame.SRCALPHA)
        inner = pygame.Rect(pad, pad, rect.width, rect.height)
        pygame.draw.rect(panel, (*border_color, 55), inner.inflate(4, 4), width=2, border_radius=radius + 2)
        pygame.draw.rect(panel, fill_color, inner, border_radius=radius)
        pygame.draw.rect(panel, (*border_color, 225), inner, width=border_width, border_radius=radius)
        surface.blit(panel, (rect.x - pad, rect.y - pad))

    @staticmethod
    def _draw_progress_bar(
        surface: pygame.Surface,
        rect: pygame.Rect,
        ratio: float,
        color: tuple[int, int, int],
    ) -> None:
        clamped = _clamp01(ratio)
        bar = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        pygame.draw.rect(bar, _BAR_BG, bar.get_rect(), border_radius=4)
        fill_w = int(round((rect.width - 2) * clamped))
        if fill_w > 0:
            fill_rect = pygame.Rect(1, 1, fill_w, max(1, rect.height - 2))
            pygame.draw.rect(bar, (*color, 220), fill_rect, border_radius=3)
        pygame.draw.rect(bar, (*color, 180), bar.get_rect(), width=1, border_radius=4)
        surface.blit(bar, rect.topleft)

    def _draw_pill(
        self,
        surface: pygame.Surface,
        center: tuple[int, int],
        text: str,
        accent: tuple[int, int, int],
        *,
        font: pygame.font.Font | None = None,
        pad_x: int = 12,
        pad_y: int = 5,
    ) -> pygame.Rect:
        used_font = font or self.font_small
        text_surf = used_font.render(text, True, _ICE_WHITE)
        rect = pygame.Rect(0, 0, text_surf.get_width() + pad_x * 2, text_surf.get_height() + pad_y * 2)
        rect.center = center
        self._draw_panel(surface, rect, accent, fill_color=(12, 20, 42, 210), radius=rect.height // 2, border_width=1)
        surface.blit(text_surf, text_surf.get_rect(center=rect.center))
        return rect

    @staticmethod
    def _draw_ship_icon(
        surface: pygame.Surface,
        cx: int,
        cy: int,
        size: float = 11.0,
        color: tuple[int, int, int] = _CYAN,
    ) -> None:
        points = [
            (cx, cy - size),
            (cx + size * 0.78, cy + size * 0.82),
            (cx, cy + size * 0.42),
            (cx - size * 0.78, cy + size * 0.82),
        ]
        pygame.draw.polygon(surface, (12, 26, 46), points)
        pygame.draw.polygon(surface, color, points, width=2)

    def _draw_highscores_table(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        highscores: list[HighScoreEntry],
        *,
        highlight_rank: int | None = None,
        title: str = "TOP 5 HIGH SCORES",
    ) -> None:
        self._draw_panel(surface, rect, _CYAN, fill_color=_PANEL_BG, radius=12)

        header_y = rect.y + 18
        self._draw_glow_text(
            surface,
            title,
            self.font_medium,
            _CYAN,
            (rect.centerx, header_y),
            core_color=_ICE_WHITE,
        )

        col_x = (
            rect.x + 28,
            rect.x + 84,
            rect.x + int(rect.width * 0.46),
            rect.x + int(rect.width * 0.65),
            rect.right - 28,
        )
        cols_y = header_y + 26
        self._blit_text(surface, "#", self.font_micro, _MUTED_BLUE, (col_x[0], cols_y), anchor="midleft")
        self._blit_text(surface, "SCORE", self.font_micro, _MUTED_BLUE, (col_x[1], cols_y), anchor="midleft")
        self._blit_text(surface, "WAVE", self.font_micro, _MUTED_BLUE, (col_x[2], cols_y), anchor="center")
        self._blit_text(surface, "ACC", self.font_micro, _MUTED_BLUE, (col_x[3], cols_y), anchor="center")
        self._blit_text(surface, "DATE", self.font_micro, _MUTED_BLUE, (col_x[4], cols_y), anchor="midright")

        divider_y = cols_y + 13
        pygame.draw.line(
            surface,
            (40, 85, 130),
            (rect.x + 20, divider_y),
            (rect.right - 20, divider_y),
            1,
        )

        rows = highscores[:5]
        if not rows:
            self._blit_text(
                surface,
                "NO SCORES RECORDED YET",
                self.font_body,
                _MUTED_BLUE,
                (rect.centerx, divider_y + (rect.bottom - divider_y) // 2),
                anchor="center",
            )
            return

        available_h = max(60, rect.bottom - divider_y - 14)
        row_step = min(34, max(24, available_h // max(1, len(rows))))
        start_y = divider_y + row_step // 2 + 6

        for idx, entry in enumerate(rows):
            ry = start_y + idx * row_step
            is_highlighted = highlight_rank is not None and idx == highlight_rank
            if is_highlighted:
                row_rect = pygame.Rect(rect.x + 14, ry - row_step // 2 + 2, rect.width - 28, row_step - 4)
                row_bg = pygame.Surface(row_rect.size, pygame.SRCALPHA)
                pygame.draw.rect(row_bg, (255, 195, 45, 42), row_bg.get_rect(), border_radius=6)
                pygame.draw.rect(row_bg, (*_AMBER, 210), row_bg.get_rect(), width=1, border_radius=6)
                surface.blit(row_bg, row_rect.topleft)

            row_color = _AMBER if is_highlighted or idx == 0 else _ICE_WHITE
            rank_label = f"{idx + 1}" if not is_highlighted else f">{idx + 1}"
            self._blit_text(surface, rank_label, self.font_small, row_color, (col_x[0], ry), anchor="midleft")
            self._blit_text(surface, f"{entry.score:,}", self.font_small, row_color, (col_x[1], ry), anchor="midleft")
            self._blit_text(surface, f"{entry.wave}", self.font_small, _CYAN, (col_x[2], ry), anchor="center")
            self._blit_text(surface, f"{entry.accuracy:.1f}%", self.font_small, _MINT, (col_x[3], ry), anchor="center")
            self._blit_text(surface, entry.date, self.font_small, _MUTED_BLUE, (col_x[4], ry), anchor="midright")

    def draw_hud(self, screen: pygame.Surface, hud: HudState) -> None:
        """Draw active gameplay HUD: score, wave, lives, mute indicator, and power-ups."""
        # Top-left: score, best, combo badge + bar
        self._blit_text(screen, "SCORE", self.font_micro, _MUTED_BLUE, (24, 16))
        self._draw_glow_text(
            screen,
            f"{hud.score:,}",
            self.font_large,
            _CYAN,
            (24, 30),
            anchor="topleft",
            core_color=_ICE_WHITE,
        )
        best_color = _AMBER if hud.score > 0 and hud.score >= hud.high_score else _MUTED_BLUE
        self._blit_text(screen, f"BEST {hud.high_score:,}", self.font_small, best_color, (24, 64))

        if hud.combo_multiplier > 1 or hud.combo_ratio > 0.0:
            combo_color = _MAGENTA if hud.combo_multiplier >= 4 else _AMBER
            pill = self._draw_pill(
                screen,
                (76, 100),
                f"x{max(1, hud.combo_multiplier)} COMBO",
                combo_color,
                font=self.font_small,
                pad_x=10,
                pad_y=3,
            )
            bar_rect = pygame.Rect(24, pill.bottom + 5, 128, 7)
            self._draw_progress_bar(screen, bar_rect, hud.combo_ratio, combo_color)

        # Top-center: WAVE N + animated wave banner
        self._draw_pill(
            screen,
            (self.width // 2, 30),
            f"WAVE {hud.wave}",
            _CYAN,
            font=self.font_medium,
            pad_x=18,
            pad_y=5,
        )
        banner_alpha = _normalize_alpha(hud.wave_banner_alpha)
        if hud.wave_banner_text and banner_alpha > 0:
            banner_y = int(self.height * 0.21)
            line_half = min(190, self.width // 5)
            line_surf = pygame.Surface((line_half * 2 + 80, 4), pygame.SRCALPHA)
            pygame.draw.line(
                line_surf,
                (*_CYAN, min(200, banner_alpha)),
                (0, 2),
                (line_surf.get_width(), 2),
                2,
            )
            screen.blit(line_surf, (self.width // 2 - line_surf.get_width() // 2, banner_y + 24))
            self._draw_glow_text(
                screen,
                hud.wave_banner_text,
                self.font_heading,
                _CYAN,
                (self.width // 2, banner_y),
                anchor="center",
                core_color=_ICE_WHITE,
                alpha=banner_alpha,
            )

        # Top-right: mini vector ship life icons + SOUND OFF pill
        lives = max(0, hud.lives)
        right_edge = self.width - 24
        if lives <= 6:
            for idx in range(lives):
                cx = right_edge - 14 - idx * 28
                self._draw_ship_icon(screen, cx, 30, size=11.0, color=_CYAN)
        else:
            self._draw_ship_icon(screen, right_edge - 56, 30, size=11.0, color=_CYAN)
            self._blit_text(
                screen,
                f"x{lives}",
                self.font_medium,
                _CYAN,
                (right_edge, 30),
                anchor="midright",
            )

        if hud.muted:
            self._draw_pill(
                screen,
                (right_edge - 50, 62),
                "SOUND OFF",
                _CORAL,
                font=self.font_micro,
                pad_x=10,
                pad_y=4,
            )

        # Bottom-center: active power-up bars & SHIELD badge
        active_items: list[tuple[str, tuple[int, int, int], float | None]] = []
        if hud.has_shield:
            active_items.append(("SHIELD", _SHIELD_CYAN, None))
        if hud.rapid_ratio > 0.0:
            active_items.append(("RAPID", _AMBER, hud.rapid_ratio))
        if hud.spread_ratio > 0.0:
            active_items.append(("SPREAD", _MAGENTA, hud.spread_ratio))

        if active_items:
            item_w = 138
            gap = 16
            total_w = len(active_items) * item_w + (len(active_items) - 1) * gap
            start_x = self.width // 2 - total_w // 2
            base_y = self.height - 54

            for idx, (label, color, ratio) in enumerate(active_items):
                box = pygame.Rect(start_x + idx * (item_w + gap), base_y, item_w, 36)
                self._draw_panel(screen, box, color, fill_color=(10, 18, 38, 210), radius=8, border_width=1)
                if ratio is None:
                    self._blit_text(screen, f"{label} ACTIVE", self.font_micro, color, box.center, anchor="center")
                else:
                    self._blit_text(screen, label, self.font_micro, color, (box.x + 10, box.y + 5))
                    self._blit_text(
                        screen,
                        f"{int(round(_clamp01(ratio) * 100))}%",
                        self.font_micro,
                        _ICE_WHITE,
                        (box.right - 10, box.y + 5),
                        anchor="topright",
                    )
                    bar_rect = pygame.Rect(box.x + 10, box.y + 22, box.width - 20, 7)
                    self._draw_progress_bar(screen, bar_rect, ratio, color)

    def draw_title_screen(
        self,
        screen: pygame.Surface,
        highscores: list[HighScoreEntry],
        pulse_time: float,
    ) -> None:
        """Draw the Neon Arcade Vector title screen with optional Top-5 table."""
        title_y = int(self.height * 0.14)
        self._draw_glow_text(
            screen,
            "ASTEROIDS",
            self.font_title,
            _CYAN,
            (self.width // 2, title_y),
            core_color=_ICE_WHITE,
            glow_radius=3,
        )
        self._blit_text(
            screen,
            "NEON ARCADE VECTOR EDITION",
            self.font_small,
            _MAGENTA,
            (self.width // 2, title_y + 48),
            anchor="center",
        )

        pulse = 0.55 + 0.45 * math.sin(pulse_time * 3.6)
        prompt_alpha = int(round(pulse * 255))
        prompt_y = int(self.height * 0.30) if highscores else int(self.height * 0.48)
        self._draw_glow_text(
            screen,
            "PRESS ENTER OR SPACE TO START",
            self.font_large,
            _AMBER,
            (self.width // 2, prompt_y),
            core_color=_ICE_WHITE,
            alpha=prompt_alpha,
        )

        if highscores:
            table_w = min(640, self.width - 80)
            table_h = min(260, max(170, int(self.height * 0.38)))
            table_rect = pygame.Rect(
                self.width // 2 - table_w // 2,
                int(self.height * 0.38),
                table_w,
                table_h,
            )
            self._draw_highscores_table(screen, table_rect, highscores, title="HIGH SCORES")

        legend_w = min(840, self.width - 60)
        legend_rect = pygame.Rect(self.width // 2 - legend_w // 2, self.height - 60, legend_w, 38)
        self._draw_panel(screen, legend_rect, _MUTED_BLUE, fill_color=(8, 14, 28, 200), radius=8, border_width=1)
        self._blit_text(
            screen,
            "WASD / ARROWS: MOVE   |   SPACE: FIRE   |   P / ESC: PAUSE   |   M: MUTE",
            self.font_small,
            _ICE_WHITE,
            legend_rect.center,
            anchor="center",
        )

    def draw_pause_overlay(self, screen: pygame.Surface, muted: bool) -> None:
        """Draw translucent pause modal with gameplay action hints."""
        scrim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        scrim.fill(_SCRIM_BG)
        screen.blit(scrim, (0, 0))

        modal_w = min(480, self.width - 60)
        modal_h = min(350, self.height - 60)
        modal_rect = pygame.Rect(
            self.width // 2 - modal_w // 2,
            self.height // 2 - modal_h // 2,
            modal_w,
            modal_h,
        )
        self._draw_panel(screen, modal_rect, _CYAN, fill_color=_MODAL_BG, radius=14)

        self._draw_glow_text(
            screen,
            "PAUSED",
            self.font_heading,
            _CYAN,
            (modal_rect.centerx, modal_rect.y + 44),
            core_color=_ICE_WHITE,
        )
        pygame.draw.line(
            screen,
            (40, 85, 130),
            (modal_rect.x + 32, modal_rect.y + 78),
            (modal_rect.right - 32, modal_rect.y + 78),
            1,
        )

        mute_label = "AUDIO: MUTED (PRESS TO UNMUTE)" if muted else "AUDIO: ON (PRESS TO MUTE)"
        mute_color = _CORAL if muted else _MINT
        options = [
            ("P / ESC", "RESUME GAME", _CYAN),
            ("R", "RESTART RUN", _AMBER),
            ("M", mute_label, mute_color),
            ("T", "TITLE SCREEN", _MAGENTA),
            ("Q", "QUIT GAME", _CORAL),
        ]

        row_start = modal_rect.y + 108
        row_gap = 44
        for idx, (key_text, desc_text, accent) in enumerate(options):
            ry = row_start + idx * row_gap
            key_rect = pygame.Rect(modal_rect.x + 36, ry - 14, 96, 28)
            self._draw_panel(screen, key_rect, accent, fill_color=(14, 24, 48, 220), radius=6, border_width=1)
            self._blit_text(screen, key_text, self.font_small, accent, key_rect.center, anchor="center")
            self._blit_text(
                screen,
                desc_text,
                self.font_body,
                _ICE_WHITE,
                (key_rect.right + 18, ry),
                anchor="midleft",
            )

    def draw_game_over_overlay(
        self,
        screen: pygame.Surface,
        stats: RunStats,
        highscores: list[HighScoreEntry],
        highlight_rank: int | None,
        pulse_time: float,
    ) -> None:
        """Draw translucent Game Over modal with stats cards and highlighted Top-5 table."""
        scrim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        scrim.fill(_SCRIM_BG)
        screen.blit(scrim, (0, 0))

        self._draw_glow_text(
            screen,
            "GAME OVER",
            self.font_title,
            _CORAL,
            (self.width // 2, int(self.height * 0.10)),
            core_color=_ICE_WHITE,
            glow_radius=3,
        )

        pulse = 0.65 + 0.35 * math.sin(pulse_time * 4.5)
        if stats.is_new_high_score:
            badge_y = int(self.height * 0.18)
            badge_rect = self._draw_pill(
                screen,
                (self.width // 2, badge_y),
                "NEW HIGH SCORE!",
                _AMBER,
                font=self.font_medium,
                pad_x=18,
                pad_y=5,
            )
            if pulse > 0.8:
                pygame.draw.rect(screen, _ICE_WHITE, badge_rect.inflate(4, 4), width=1, border_radius=badge_rect.height // 2)

        # Run stats cards
        cards = [
            ("SCORE", f"{stats.score:,}", _CYAN),
            ("WAVE", f"{stats.wave}", _SHIELD_CYAN),
            ("DESTROYED", f"{stats.asteroids_destroyed}", _MAGENTA),
            ("ACCURACY", f"{stats.accuracy:.1f}%", _MINT),
            ("BEST COMBO", f"x{stats.best_combo}", _AMBER),
        ]
        area_w = min(860, self.width - 64)
        gap = 12
        card_w = (area_w - gap * (len(cards) - 1)) // len(cards)
        card_h = 72
        start_x = self.width // 2 - area_w // 2
        card_y = int(self.height * 0.24)

        for idx, (label, value, color) in enumerate(cards):
            rect = pygame.Rect(start_x + idx * (card_w + gap), card_y, card_w, card_h)
            self._draw_panel(screen, rect, color, fill_color=_PANEL_BG, radius=10, border_width=1)
            self._blit_text(screen, label, self.font_micro, _MUTED_BLUE, (rect.centerx, rect.y + 18), anchor="center")
            self._blit_text(screen, value, self.font_medium, color, (rect.centerx, rect.y + 46), anchor="center")

        # Highlighted Top-5 table
        table_w = min(680, self.width - 64)
        table_top = card_y + card_h + 18
        table_h = max(170, min(250, self.height - table_top - 86))
        table_rect = pygame.Rect(self.width // 2 - table_w // 2, table_top, table_w, table_h)
        self._draw_highscores_table(
            screen,
            table_rect,
            highscores,
            highlight_rank=highlight_rank,
            title="LEADERBOARD",
        )

        # Instant retry & title prompts
        prompt_alpha = int(round((0.6 + 0.4 * math.sin(pulse_time * 3.5)) * 255))
        self._draw_glow_text(
            screen,
            "ENTER / R: PLAY AGAIN   |   SPACE / T: TITLE SCREEN   |   Q / ESC: QUIT",
            self.font_medium,
            _CYAN,
            (self.width // 2, self.height - 44),
            core_color=_ICE_WHITE,
            alpha=prompt_alpha,
        )
