#!/usr/bin/env python3
"""
Visual host for snake.bf — runs Brainfuck and renders the tape.

Memory map (configure WIDTH/HEIGHT in this file):
  0  status     1 = playing, 0 = game over
  1  direction  0 = none, 1 = up, 2 = right, 3 = down, 4 = left
  2  score
  3  food_x
  4  food_y
  5  width      (host initializes)
  6  height     (host initializes)
  7  snake_len
  8+ snake body as (x, y) pairs, head first — up to MAX_SNAKE cells

  BOARD_ORIGIN ..  board[W*y + x]: 0 empty, 255 snake, 2 food, 3 wall

Input: each ',' reads one byte from the host (last arrow key, or 0).
Output: each '.' is printed to the debug console (optional).

The interpreter runs until it needs input (','). Python renders, then
feeds the next key and continues.
"""

from __future__ import annotations

import glob
import re
import sys
from pathlib import Path

import pygame
from pygame._freetype import Font as FTFont
from pygame._freetype import init as ft_init

# --- layout constants (your BF program should read cells 5 and 6) ---
WIDTH = 16
HEIGHT = 16
BOARD_ORIGIN = 100
MAX_SNAKE = 64  # max segments stored at cells 8..8+2*MAX_SNAKE-1

BF_PATH = Path(__file__).resolve().parent / "snake.bf"
TAPE_SIZE = 30_000
CELL_PX = 24
HUD_W = 280
GRID_MARGIN = 24
FPS = 12

# colours
BG = (18, 18, 24)
GRID = (32, 32, 42)
EMPTY = (24, 24, 32)
SNAKE = (72, 199, 116)
FOOD = (235, 87, 87)
WALL = (90, 90, 110)
TEXT = (220, 220, 230)
MUTED = (130, 130, 150)
ACCENT = (100, 160, 255)
HEAD_RING = (255, 200, 80)

_FONT_CANDIDATES = (
    "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/ubuntu/UbuntuMono-R.ttf",
)

def find_mono_font() -> str | None:
    for path in _FONT_CANDIDATES:
        if Path(path).is_file():
            return path
    for path in sorted(glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)):
        name = path.lower()
        if "mono" in name or "monospace" in name:
            return path
    return None


class TextFont:
    """Text renderer bypassing pygame.font (broken on Python 3.14)."""

    def __init__(self, size: int):
        ft_init()
        font_path = find_mono_font()
        if font_path is None:
            raise RuntimeError(
                "No monospace .ttf found under /usr/share/fonts. "
                "Install noto-fonts or dejavu-fonts."
            )
        self._font = FTFont(font_path, size)

    def render(
        self, text: str, antialias: bool, color: tuple[int, int, int]
    ) -> pygame.Surface:
        del antialias  # freetype always antialiased
        surf, _ = self._font.render(text, color)
        return surf


def load_bf(path: Path) -> str:
    raw = path.read_text(encoding="utf-8")
    return "".join(c for c in raw if c in "><+-.,[]")


def init_tape() -> list[int]:
    tape = [0] * TAPE_SIZE
    tape[5] = WIDTH
    tape[6] = HEIGHT
    return tape


def board_index(x: int, y: int) -> int:
    return BOARD_ORIGIN + y * WIDTH + x


class BrainfuckRunner:
    def __init__(self, code: str, tape: list[int]):
        self.code = code
        self.tape = tape
        self.ptr = 0
        self.ip = 0
        self.stack: list[int] = []
        self.output: list[str] = []
        self.steps = 0
        self.halted = False

    def reset(self, code: str | None = None, tape: list[int] | None = None) -> None:
        if code is not None:
            self.code = code
        if tape is not None:
            self.tape = tape
        self.ptr = 0
        self.ip = 0
        self.stack.clear()
        self.output.clear()
        self.steps = 0
        self.halted = False

    def run_until_input(self, max_steps: int = 5_000_000) -> bool:
        """Run until ',' or end of program. Returns True if waiting for input."""
        limit = self.steps + max_steps
        while self.ip < len(self.code) and self.steps < limit:
            op = self.code[self.ip]
            if op == ">":
                self.ptr += 1
            elif op == "<":
                self.ptr -= 1
            elif op == "+":
                self.tape[self.ptr] = (self.tape[self.ptr] + 1) & 0xFF
            elif op == "-":
                self.tape[self.ptr] = (self.tape[self.ptr] - 1) & 0xFF
            elif op == ".":
                self.output.append(chr(self.tape[self.ptr] & 0xFF))
            elif op == ",":
                return True
            elif op == "[":
                if self.tape[self.ptr] == 0:
                    depth = 1
                    while depth:
                        self.ip += 1
                        if self.code[self.ip] == "[":
                            depth += 1
                        elif self.code[self.ip] == "]":
                            depth -= 1
                else:
                    self.stack.append(self.ip)
            elif op == "]":
                if self.tape[self.ptr] != 0:
                    self.ip = self.stack[-1]
                else:
                    self.stack.pop()
            self.ip += 1
            self.steps += 1
            if self.ptr < 0 or self.ptr >= len(self.tape):
                raise RuntimeError(f"tape pointer out of range: {self.ptr}")
        self.halted = self.ip >= len(self.code)
        return False

    def provide_input(self, value: int) -> None:
        if self.ip >= len(self.code) or self.code[self.ip] != ",":
            return
        self.tape[self.ptr] = value & 0xFF
        self.ip += 1
        self.steps += 1


def key_to_direction(key: int) -> int:
    if key in (pygame.K_UP, pygame.K_w):
        return 1
    if key in (pygame.K_RIGHT, pygame.K_d):
        return 2
    if key in (pygame.K_DOWN, pygame.K_s):
        return 3
    if key in (pygame.K_LEFT, pygame.K_a):
        return 4
    return 0


def read_board(tape: list[int]) -> list[list[int]]:
    grid = [[0] * WIDTH for _ in range(HEIGHT)]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            grid[y][x] = tape[board_index(x, y)] & 0xFF
    return grid


def cell_color(v: int) -> tuple[int, int, int]:
    if v == 255:
        return SNAKE
    if v == 2:
        return FOOD
    if v == 3:
        return WALL
    return EMPTY


def draw_grid(screen: pygame.Surface, tape: list[int], ox: int, oy: int) -> None:
    grid = read_board(tape)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            rect = pygame.Rect(ox + x * CELL_PX, oy + y * CELL_PX, CELL_PX - 1, CELL_PX - 1)
            pygame.draw.rect(screen, cell_color(grid[y][x]), rect)


def draw_head_highlight(
    screen: pygame.Surface, tape: list[int], ox: int, oy: int
) -> None:
    """Outline where the head should be (tape cells 8 = x, 9 = y)."""
    x, y = tape[8] & 0xFF, tape[9] & 0xFF
    if x >= WIDTH or y >= HEIGHT:
        return
    rect = pygame.Rect(ox + x * CELL_PX, oy + y * CELL_PX, CELL_PX - 1, CELL_PX - 1)
    pygame.draw.rect(screen, HEAD_RING, rect, 2)


def draw_hud(
    screen: pygame.Surface,
    font: TextFont,
    small: TextFont,
    tape: list[int],
    runner: BrainfuckRunner,
    pending_dir: int,
    paused: bool,
    x0: int,
) -> None:
    labels = [
        ("Status", ["game over", "playing"][min(tape[0], 1)]),
        ("Direction", str(tape[1])),
        ("Pending key", str(pending_dir)),
        ("Score", str(tape[2])),
        ("Food", f"({tape[3]}, {tape[4]})"),
        ("Snake len", str(tape[7])),
        ("BF steps", str(runner.steps)),
        ("Ptr", str(runner.ptr)),
        ("Head", f"({tape[8]}, {tape[9]})"),
        ("Paused" if paused else "Running", ""),
    ]
    y = 16
    for title, val in labels:
        line = f"{title}: {val}" if val else title
        surf = font.render(line, True, TEXT if val else MUTED)
        screen.blit(surf, (x0, y))
        y += 26

    y += 8
    screen.blit(small.render("Tape cells 0–15:", True, MUTED), (x0, y))
    y += 22
    x = x0
    for i in range(16):
        color = ACCENT if i == runner.ptr else TEXT
        surf = small.render(f"{tape[i]:3d}", True, color)
        screen.blit(surf, (x, y))
        x += surf.get_width() + 4

    y += 26
    screen.blit(small.render("Tape cells 96–99:", True, MUTED), (x0, y))
    y += 22
    x = x0
    for i in range(96, 100):
        color = ACCENT if i == runner.ptr else TEXT
        surf = small.render(f"{tape[i]:3d}", True, color)
        screen.blit(surf, (x, y))
        x += surf.get_width() + 4

    if runner.output:
        y += 28
        text = "".join(runner.output[-40:])
        text = re.sub(r"[\x00-\x08\x0b-\x1f]", ".", text)
        screen.blit(small.render("stdout:", True, MUTED), (x0, y))
        y += 20
        screen.blit(small.render(text[-38:], True, TEXT), (x0, y))

    y += 20
    hints = [
        "Arrows / WASD → input on ','",
        "P pause   R reset   F5 reload snake.bf",
        "Write board at cell 100+",
        "Yellow ring = head (cells 8, 9)",
    ]
    for hint in hints:
        screen.blit(small.render(hint, True, MUTED), (x0, y))
        y += 18


def main() -> None:
    pygame.init()
    grid_px = WIDTH * CELL_PX
    win_w = grid_px + HUD_W + 920
    win_h = grid_px + HUD_W + 64
    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption("snake.bf host")
    font = TextFont(16)
    small = TextFont(13)
    clock = pygame.time.Clock()

    code = load_bf(BF_PATH) if BF_PATH.exists() else ""
    tape = init_tape()
    runner = BrainfuckRunner(code, tape)
    pending_dir = 0
    paused = False
    error: str | None = None

    # prime first run (programs that read immediately get 0)
    try:
        waiting = runner.run_until_input()
    except RuntimeError as e:
        waiting = False
        error = str(e)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_p:
                    paused = not paused
                elif event.key == pygame.K_r:
                    tape = init_tape()
                    runner.reset(code, tape)
                    pending_dir = 0
                    error = None
                    try:
                        runner.run_until_input()
                    except RuntimeError as e:
                        error = str(e)
                elif event.key == pygame.K_F5:
                    code = load_bf(BF_PATH)
                    tape = init_tape()
                    runner.reset(code, tape)
                    pending_dir = 0
                    error = None
                    try:
                        runner.run_until_input()
                    except RuntimeError as e:
                        error = str(e)
                else:
                    d = key_to_direction(event.key)
                    if d:
                        pending_dir = d

        if not paused and not error:
            try:
                if waiting:
                    runner.provide_input(pending_dir)
                    tape[1] = pending_dir  # mirror for HUD / optional BF use
                    pending_dir = 0
                    waiting = runner.run_until_input()
                elif runner.halted:
                    pass
                else:
                    waiting = runner.run_until_input()
            except RuntimeError as e:
                error = str(e)

        screen.fill(BG)
        ox, oy = 16, 16
        frame = pygame.Rect(ox - 2, oy - 2, grid_px + 4, grid_px + 4)
        pygame.draw.rect(screen, GRID, frame, 1)
        draw_grid(screen, tape, ox, oy)
        draw_head_highlight(screen, tape, ox, oy)
        draw_hud(screen, font, small, tape, runner, pending_dir, paused, ox + grid_px + 24)

        if not code.strip("[]"):
            msg = font.render("snake.bf has no code yet — edit and F5", True, ACCENT)
            screen.blit(msg, (ox, oy + grid_px // 2 - 8))
        if error:
            msg = font.render(f"Error: {error}", True, FOOD)
            screen.blit(msg, (ox, oy + grid_px // 2 + 16))
        if runner.halted and not error:
            msg = small.render("Program ended (halted)", True, MUTED)
            screen.blit(msg, (ox, oy + grid_px + 4))

        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
