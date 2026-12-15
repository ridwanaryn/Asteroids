import argparse

import pygame

from constants import FPS, SCREEN_HEIGHT, SCREEN_WIDTH, WINDOW_TITLE
from game import Game


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Asteroids - Neon Arcade Vector Edition"
    )
    parser.add_argument(
        "--log",
        action="store_true",
        help="Enable JSONL state and event logging (game_state.jsonl, game_events.jsonl)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    pygame.init()
    pygame.display.set_caption(WINDOW_TITLE)
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))

    game = Game(screen, enable_logging=args.log)
    clock = pygame.time.Clock()
    dt = 0.0

    try:
        while game.running:
            for event in pygame.event.get():
                game.handle_event(event)

            game.update(dt)
            game.draw()
            pygame.display.flip()
            dt = min(clock.tick(FPS) / 1000.0, 0.05)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
