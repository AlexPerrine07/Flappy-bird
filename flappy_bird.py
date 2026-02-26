import json
import math
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

# ------------ Config ------------
WIDTH, HEIGHT = 420, 680
FPS = 60
GROUND_H = 90
PIPE_W = 70
PIPE_GAP = 155       # base gap at 680px height (scales with window)
PIPE_SPAWN_SEC = 1.15
PIPE_SPEED = 3.4
GRAVITY = 0.35
FLAP_VEL = -7.2
BIRD_X_FRAC = 0.28   # x-position as fraction of width

SAVE_FILE = Path(__file__).with_name("flappy_save.json")

# ------------ Helpers ------------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def circle_rect_collision(cx, cy, r, rect: pygame.Rect) -> bool:
    closest_x = clamp(cx, rect.left, rect.right)
    closest_y = clamp(cy, rect.top, rect.bottom)
    dx = cx - closest_x
    dy = cy - closest_y
    return (dx * dx + dy * dy) <= r * r

def load_high_score() -> int:
    try:
        if SAVE_FILE.exists():
            return int(json.loads(SAVE_FILE.read_text()).get("high_score", 0))
    except Exception:
        pass
    return 0

def save_high_score(score: int):
    try:
        SAVE_FILE.write_text(json.dumps({"high_score": int(score)}))
    except Exception:
        pass

# ------------ Game objects ------------
@dataclass
class Pipe:
    x: float
    top_h: int
    gap: int
    passed: bool = False

    def rects(self, surf_h: int, ground_h: int) -> tuple[pygame.Rect, pygame.Rect]:
        top_rect = pygame.Rect(int(self.x), 0, PIPE_W, self.top_h)
        bottom_rect = pygame.Rect(
            int(self.x),
            self.top_h + self.gap,
            PIPE_W,
            surf_h - ground_h - (self.top_h + self.gap),
        )
        return top_rect, bottom_rect

# ------------ Drawing ------------
def draw_bg(screen: pygame.Surface):
    w, h = screen.get_size()
    # vertical gradient sky
    sky_top = (105, 190, 255)
    sky_bot = (180, 230, 255)
    for y in range(h):
        t = y / max(1, h)
        c = (
            int(sky_top[0] * (1 - t) + sky_bot[0] * t),
            int(sky_top[1] * (1 - t) + sky_bot[1] * t),
            int(sky_top[2] * (1 - t) + sky_bot[2] * t),
        )
        pygame.draw.line(screen, c, (0, y), (w, y))

def draw_ground(screen: pygame.Surface, offset: float):
    w, h = screen.get_size()
    y = h - GROUND_H
    ground_color = (222, 216, 149)
    grass_color = (120, 200, 120)
    pygame.draw.rect(screen, grass_color, (0, y - 8, w, 10))
    pygame.draw.rect(screen, ground_color, (0, y, w, GROUND_H))

    # a simple repeating pattern
    tile_w = 40
    start = -int(offset) % tile_w - tile_w
    for x in range(start, w + tile_w, tile_w):
        pygame.draw.rect(screen, (203, 196, 130), (x, y + 18, tile_w // 2, 14), border_radius=4)
        pygame.draw.rect(screen, (193, 186, 120), (x + tile_w // 2, y + 34, tile_w // 2, 10), border_radius=4)

def draw_pipe(screen: pygame.Surface, pipe: Pipe):
    w, h = screen.get_size()
    top_rect, bot_rect = pipe.rects(h, GROUND_H)

    body = (100, 200, 90)
    dark = (70, 140, 60)
    lip_h = 20

    # top
    pygame.draw.rect(screen, body, top_rect)
    pygame.draw.rect(screen, dark, (top_rect.x - 5, top_rect.bottom - lip_h, PIPE_W + 10, lip_h))
    # bottom
    pygame.draw.rect(screen, body, bot_rect)
    pygame.draw.rect(screen, dark, (bot_rect.x - 5, bot_rect.y, PIPE_W + 10, lip_h))

def draw_bird(screen: pygame.Surface, x: float, y: float, r: float, vel_y: float):
    # tilt based on vertical velocity
    angle = clamp(-30 + (-vel_y * 3.5), -30, 60)  # degrees
    surf = pygame.Surface((int(r * 4), int(r * 4)), pygame.SRCALPHA)
    center = (surf.get_width() // 2, surf.get_height() // 2)

    # body
    pygame.draw.circle(surf, (255, 220, 80), center, int(r))
    pygame.draw.circle(surf, (255, 200, 60), (center[0] - int(r * 0.25), center[1] - int(r * 0.2)), int(r * 0.65))
    # eye
    pygame.draw.circle(surf, (255, 255, 255), (center[0] + int(r * 0.25), center[1] - int(r * 0.2)), int(r * 0.35))
    pygame.draw.circle(surf, (20, 20, 20), (center[0] + int(r * 0.35), center[1] - int(r * 0.22)), int(r * 0.12))
    # beak
    pygame.draw.polygon(
        surf,
        (255, 150, 50),
        [
            (center[0] + int(r * 0.2), center[1]),
            (center[0] + int(r * 1.2), center[1] + int(r * 0.12)),
            (center[0] + int(r * 0.2), center[1] + int(r * 0.35)),
        ],
    )
    # wing (simple flap effect)
    wing_y = center[1] + int(math.sin(pygame.time.get_ticks() * 0.02) * r * 0.25)
    pygame.draw.ellipse(surf, (240, 200, 70), (center[0] - int(r * 0.8), wing_y - int(r * 0.35), int(r * 1.1), int(r * 0.7)))

    rot = pygame.transform.rotate(surf, angle)
    rect = rot.get_rect(center=(int(x), int(y)))
    screen.blit(rot, rect)

def draw_text(screen, txt, size, y, color=(30, 30, 30), shadow=True):
    font = pygame.font.SysFont("consolas", size, bold=True)
    surf = font.render(txt, True, color)
    if shadow:
        shadow_surf = font.render(txt, True, (255, 255, 255))
        screen.blit(shadow_surf, (screen.get_width() // 2 - surf.get_width() // 2 + 2, y + 2))
    screen.blit(surf, (screen.get_width() // 2 - surf.get_width() // 2, y))

# ------------ Game logic ------------
def main():
    pygame.init()
    pygame.display.set_caption("Flappy Bird")
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
    clock = pygame.time.Clock()

    high_score = load_high_score()

    state = "READY"  # READY -> PLAY -> GAMEOVER
    score = 0
    pipes: list[Pipe] = []
    spawn_timer = 0.0
    ground_offset = 0.0

    # Bird state
    bx = WIDTH * BIRD_X_FRAC
    by = HEIGHT * 0.45
    vy = 0.0

    # floating idle anim
    idle_t = 0.0

    def reset():
        nonlocal state, score, pipes, spawn_timer, ground_offset, bx, by, vy, idle_t
        state = "READY"
        score = 0
        pipes.clear()
        spawn_timer = 0.0
        ground_offset = 0.0
        w, h = screen.get_size()
        bx = w * BIRD_X_FRAC
        by = h * 0.45
        vy = 0.0
        idle_t = 0.0

    def do_flap():
        nonlocal vy, state
        vy = FLAP_VEL * scale_y
        if state == "READY":
            state = "PLAY"

    # dynamic scaling with window height to keep gameplay feel
    def recompute_scale():
        w, h = screen.get_size()
        sy = h / HEIGHT
        return sy

    scale_y = recompute_scale()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE,):
                    running = False
                elif event.key in (pygame.K_SPACE, pygame.K_UP):
                    if state == "GAMEOVER":
                        reset()
                    else:
                        do_flap()
                elif event.key == pygame.K_r and state == "GAMEOVER":
                    reset()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                do_flap()
            elif event.type == pygame.VIDEORESIZE:
                scale_y = recompute_scale()

        # update
        screen_w, screen_h = screen.get_size()
        scale_y = screen_h / HEIGHT

        base_gap = PIPE_GAP * scale_y
        base_speed = PIPE_SPEED * scale_y
        base_grav = GRAVITY * scale_y

        if state == "READY":
            idle_t += dt
            by = screen_h * 0.45 + math.sin(idle_t * 2.2) * 12 * scale_y
            ground_offset += base_speed
        elif state == "PLAY":
            spawn_timer += dt
            if spawn_timer >= PIPE_SPAWN_SEC:
                spawn_timer = 0.0
                # random top height with margins
                min_top = int(40 * scale_y)
                max_top = int(screen_h - GROUND_H - base_gap - 40 * scale_y)
                top_h = random.randint(min_top, max_top)
                pipes.append(Pipe(x=screen_w + 10, top_h=top_h, gap=int(base_gap)))

            # physics
            vy += base_grav
            vy = clamp(vy, -999, 10 * scale_y)
            by += vy

            # move pipes
            for p in pipes:
                p.x -= base_speed

            # remove off-screen pipes
            while pipes and pipes[0].x + PIPE_W < 0:
                pipes.pop(0)

            # score update
            for p in pipes:
                if not p.passed and (p.x + PIPE_W) < (screen_w * BIRD_X_FRAC):
                    p.passed = True
                    score += 1

            ground_offset += base_speed

            # collisions
            r = 16 * scale_y
            # ceiling / ground
            if by - r <= 0 or by + r >= screen_h - GROUND_H:
                state = "GAMEOVER"
                high_score = max(high_score, score)
                save_high_score(high_score)

            # pipes
            for p in pipes:
                top_rect, bot_rect = p.rects(screen_h, GROUND_H)
                if circle_rect_collision(screen_w * BIRD_X_FRAC, by, r, top_rect) or circle_rect_collision(screen_w * BIRD_X_FRAC, by, r, bot_rect):
                    state = "GAMEOVER"
                    high_score = max(high_score, score)
                    save_high_score(high_score)
                    break

        # draw
        draw_bg(screen)

        # pipes
        for p in pipes:
            draw_pipe(screen, p)

        # bird
        bird_r = 16 * scale_y
        draw_bird(screen, screen_w * BIRD_X_FRAC, by, bird_r, vy)

        # ground
        draw_ground(screen, ground_offset)

        # UI
        if state == "READY":
            draw_text(screen, "FLAPPY BIRD", 42, int(screen_h * 0.18))
            draw_text(screen, "Press SPACE to flap", 26, int(screen_h * 0.28))
        elif state == "PLAY":
            draw_text(screen, f"{score}", 44, 20, color=(50, 50, 50), shadow=False)
        else:  # GAMEOVER
            draw_text(screen, "GAME OVER", 44, int(screen_h * 0.18))
            draw_text(screen, f"Score: {score}   Best: {high_score}", 28, int(screen_h * 0.28))
            draw_text(screen, "Press SPACE to play again", 24, int(screen_h * 0.38))

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # Fail-safe message if something unexpected occurs
        print("An error occurred:", e)
