# Written by Mohammad Hossein Yaghubi
# Email: m.h.yaghubi.info@gmail.com
# --------------------------------------
# Github: https://github.com/MohammadHosseinYaghubi/BugRace
# --------------------------------------
# Modernized UI/UX Edition

import json
import math
import os
import random
import sys
import pygame

# Initialize Pygame
pygame.init()
try:
    pygame.mixer.init()
    AUDIO_AVAILABLE = True
except pygame.error:
    AUDIO_AVAILABLE = False

# Game window dimensions
DISPLAY_WIDTH = 800
DISPLAY_HEIGHT = 600
FPS = 60

# Modern Cyber-Arcade Color Palette
BG_DARK = (15, 23, 42)          # Slate 900
ROAD_BG = (30, 41, 59)          # Slate 800
ROAD_BORDER = (56, 189, 248)    # Sky 400
LANE_LINE = (71, 85, 105)       # Slate 600
CARD_BG = (15, 23, 42, 220)     # Translucent Slate 900
CARD_BORDER = (51, 65, 85)      # Slate 700

TEXT_PRIMARY = (248, 250, 252)  # Slate 50
TEXT_SECONDARY = (148, 163, 184)# Slate 400
ACCENT_CYAN = (34, 211, 238)    # Cyan 400
ACCENT_GREEN = (16, 185, 129)   # Emerald 500
ACCENT_GREEN_HOVER = (52, 211, 153)
ACCENT_RED = (239, 68, 68)      # Red 500
ACCENT_RED_HOVER = (248, 113, 113)
ACCENT_AMBER = (245, 158, 11)   # Amber 500
ACCENT_PURPLE = (168, 85, 247)  # Purple 500

HIGHSCORE_FILE = "highscore.json"

# Set up the game display
gameDisplay = pygame.display.set_mode((DISPLAY_WIDTH, DISPLAY_HEIGHT))
pygame.display.set_caption("Bug Race")
clock = pygame.time.Clock()

# Load assets safely
bug_img_raw = pygame.image.load("Bug.png").convert_alpha()
BUG_WIDTH = bug_img_raw.get_width()
BUG_HEIGHT = bug_img_raw.get_height()

crash_sound = None
if AUDIO_AVAILABLE:
    try:
        crash_sound = pygame.mixer.Sound("lose-m.wav")
        pygame.mixer.music.load("world-m.ogg")
    except pygame.error:
        AUDIO_AVAILABLE = False

# Fonts
def get_font(size, bold=False):
    return pygame.font.SysFont("segoeui,arial,freesansbold", size, bold=bold)


def load_highscore():
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return int(data.get("highscore", 0))
        except (OSError, ValueError, TypeError):
            return 0
    return 0


def save_highscore(score):
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"highscore": score}, f)
    except OSError:
        pass


class Particle:
    def __init__(self, x, y, vx, vy, color, size, life):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.size = size
        self.life = life
        self.max_life = life

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.life -= 1

    def draw(self, surface):
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.max_life))
        radius = max(1, int(self.size * (self.life / self.max_life)))
        s = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color[:3], alpha), (radius, radius), radius)
        surface.blit(s, (int(self.x - radius), int(self.y - radius)))


class FloatingText:
    def __init__(self, x, y, text, color=ACCENT_CYAN):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.life = 45
        self.max_life = 45

    def update(self):
        self.y -= 1.2
        self.life -= 1

    def draw(self, surface):
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.max_life))
        font = get_font(20, bold=True)
        txt_surf = font.render(self.text, True, self.color)
        txt_surf.set_alpha(alpha)
        rect = txt_surf.get_rect(center=(int(self.x), int(self.y)))
        surface.blit(txt_surf, rect)


class Button:
    def __init__(self, text, x, y, w, h, color, hover_color, text_color=TEXT_PRIMARY):
        self.text = text
        self.rect = pygame.Rect(x, y, w, h)
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.hovered = False

    def draw(self, surface, mouse_pos):
        self.hovered = self.rect.collidepoint(mouse_pos)
        draw_rect = self.rect.inflate(4, 4) if self.hovered else self.rect
        bg_color = self.hover_color if self.hovered else self.color

        # Subtle shadow
        shadow_rect = draw_rect.move(0, 4)
        pygame.draw.rect(surface, (0, 0, 0, 90), shadow_rect, border_radius=12)

        # Button body
        pygame.draw.rect(surface, bg_color, draw_rect, border_radius=12)

        # Highlight border on hover
        if self.hovered:
            pygame.draw.rect(surface, TEXT_PRIMARY, draw_rect, width=2, border_radius=12)

        font = get_font(22, bold=True)
        txt_surf = font.render(self.text, True, self.text_color)
        txt_rect = txt_surf.get_rect(center=draw_rect.center)
        surface.blit(txt_surf, txt_rect)

    def is_clicked(self, event):
        return (
            event.type == pygame.MOUSEBUTTONUP
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )


def draw_road(surface, road_offset, road_margin=90):
    surface.fill(BG_DARK)
    road_rect = pygame.Rect(road_margin, 0, DISPLAY_WIDTH - 2 * road_margin, DISPLAY_HEIGHT)
    pygame.draw.rect(surface, ROAD_BG, road_rect)

    # Neon side borders
    pygame.draw.line(surface, ROAD_BORDER, (road_margin, 0), (road_margin, DISPLAY_HEIGHT), 4)
    pygame.draw.line(
        surface,
        ROAD_BORDER,
        (DISPLAY_WIDTH - road_margin, 0),
        (DISPLAY_WIDTH - road_margin, DISPLAY_HEIGHT),
        4,
    )

    # Animated dashed lane lines
    lane_count = 3
    road_width = DISPLAY_WIDTH - 2 * road_margin
    lane_width = road_width / lane_count
    dash_height = 40
    dash_gap = 35
    period = dash_height + dash_gap

    for i in range(1, lane_count):
        lx = int(road_margin + i * lane_width)
        y = int(road_offset % period) - period
        while y < DISPLAY_HEIGHT:
            pygame.draw.rect(surface, LANE_LINE, (lx - 2, y, 4, dash_height), border_radius=2)
            y += period


def draw_obstacle(surface, x, y, w, h, color):
    rect = pygame.Rect(int(x), int(y), int(w), int(h))
    # Outer glow/shadow
    pygame.draw.rect(surface, (0, 0, 0, 100), rect.move(0, 4), border_radius=10)
    # Main body
    pygame.draw.rect(surface, color, rect, border_radius=10)
    # Inner accent stripe
    inner = rect.inflate(-12, -12)
    if inner.width > 4 and inner.height > 4:
        pygame.draw.rect(surface, (255, 255, 255), inner, width=2, border_radius=6)


def draw_hud(surface, score, highscore, speed, muted):
    hud_surf = pygame.Surface((DISPLAY_WIDTH, 54), pygame.SRCALPHA)
    hud_surf.fill((15, 23, 42, 200))
    surface.blit(hud_surf, (0, 0))
    pygame.draw.line(surface, CARD_BORDER, (0, 54), (DISPLAY_WIDTH, 54), 1)

    font_label = get_font(16, bold=True)
    font_val = get_font(22, bold=True)

    # Score
    s_lbl = font_label.render("SCORE", True, TEXT_SECONDARY)
    s_val = font_val.render(str(score), True, ACCENT_CYAN)
    surface.blit(s_lbl, (24, 6))
    surface.blit(s_val, (24, 24))

    # High Score
    hs_lbl = font_label.render("BEST", True, TEXT_SECONDARY)
    hs_val = font_val.render(str(highscore), True, ACCENT_AMBER)
    surface.blit(hs_lbl, (150, 6))
    surface.blit(hs_val, (150, 24))

    # Speed
    spd_lbl = font_label.render("SPEED", True, TEXT_SECONDARY)
    spd_val = font_val.render(f"{int(speed * 10)} km/h", True, ACCENT_GREEN)
    surface.blit(spd_lbl, (270, 6))
    surface.blit(spd_val, (270, 24))

    # Controls hint on right
    mute_text = "M: Unmute" if muted else "M: Mute"
    hint = font_label.render(f"P: Pause   |   {mute_text}", True, TEXT_SECONDARY)
    hint_rect = hint.get_rect(right=DISPLAY_WIDTH - 24, centery=27)
    surface.blit(hint, hint_rect)


def draw_center_card(surface, width, height):
    card = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(card, CARD_BG, (0, 0, width, height), border_radius=20)
    pygame.draw.rect(card, CARD_BORDER, (0, 0, width, height), width=2, border_radius=20)
    rect = card.get_rect(center=(DISPLAY_WIDTH // 2, DISPLAY_HEIGHT // 2))
    surface.blit(card, rect)
    return rect


def quit_game():
    pygame.quit()
    sys.exit()


def main():
    highscore = load_highscore()
    muted = False
    state = "intro"  # intro, playing, paused, gameover

    road_margin = 90
    road_offset = 0.0

    # Intro / Menu buttons
    play_btn = Button("Play Game", 230, 380, 160, 52, ACCENT_GREEN, ACCENT_GREEN_HOVER)
    quit_btn = Button("Quit", 410, 380, 160, 52, ACCENT_RED, ACCENT_RED_HOVER)

    # Pause buttons
    resume_btn = Button("Resume", 230, 340, 160, 52, ACCENT_GREEN, ACCENT_GREEN_HOVER)
    restart_pause_btn = Button("Restart", 410, 340, 160, 52, ACCENT_AMBER, (251, 191, 36))

    # Game Over buttons
    retry_btn = Button("Try Again", 210, 390, 175, 52, ACCENT_GREEN, ACCENT_GREEN_HOVER)
    menu_btn = Button("Main Menu", 415, 390, 175, 52, CARD_BORDER, (71, 85, 105))

    # Game state variables
    bug_x = DISPLAY_WIDTH / 2 - BUG_WIDTH / 2
    bug_y = DISPLAY_HEIGHT * 0.8
    bug_vx = 0.0
    score = 0
    new_record = False
    obstacle_speed = 7.0
    obstacles = []
    particles = []
    floating_texts = []
    shake_frames = 0

    obstacle_colors = [ACCENT_RED, ACCENT_AMBER, ACCENT_PURPLE, (236, 72, 153)]

    def spawn_obstacle(y_offset=-120):
        w = random.randint(70, 130)
        h = random.randint(45, 75)
        min_x = road_margin + 10
        max_x = DISPLAY_WIDTH - road_margin - w - 10
        x = random.randint(min_x, max_x)
        color = random.choice(obstacle_colors)
        return {"x": float(x), "y": float(y_offset), "w": w, "h": h, "color": color}

    def start_new_game():
        nonlocal bug_x, bug_y, bug_vx, score, new_record, obstacle_speed
        nonlocal obstacles, particles, floating_texts, shake_frames, state
        bug_x = DISPLAY_WIDTH / 2 - BUG_WIDTH / 2
        bug_y = DISPLAY_HEIGHT * 0.8
        bug_vx = 0.0
        score = 0
        new_record = False
        obstacle_speed = 7.0
        obstacles = [spawn_obstacle(-180), spawn_obstacle(-500)]
        particles = []
        floating_texts = []
        shake_frames = 0
        state = "playing"
        if AUDIO_AVAILABLE and not muted:
            pygame.mixer.music.play(-1)

    def trigger_crash():
        nonlocal state, highscore, new_record, shake_frames
        state = "gameover"
        shake_frames = 18
        if AUDIO_AVAILABLE:
            pygame.mixer.music.stop()
            if not muted and crash_sound:
                crash_sound.play()
        if score > highscore:
            highscore = score
            new_record = True
            save_highscore(highscore)
        # Spawn explosion particles
        cx = bug_x + BUG_WIDTH / 2
        cy = bug_y + BUG_HEIGHT / 2
        for _ in range(35):
            angle = random.uniform(0, math.tau)
            spd = random.uniform(2, 8)
            particles.append(
                Particle(
                    cx,
                    cy,
                    math.cos(angle) * spd,
                    math.sin(angle) * spd,
                    random.choice([ACCENT_RED, ACCENT_AMBER, TEXT_PRIMARY]),
                    random.randint(3, 7),
                    random.randint(20, 40),
                )
            )

    def toggle_mute():
        nonlocal muted
        muted = not muted
        if AUDIO_AVAILABLE:
            if muted:
                pygame.mixer.music.pause()
            else:
                if state == "playing":
                    pygame.mixer.music.unpause()

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                quit_game()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    toggle_mute()

                if state == "intro":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        start_new_game()
                elif state == "playing":
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        state = "paused"
                        if AUDIO_AVAILABLE:
                            pygame.mixer.music.pause()
                elif state == "paused":
                    if event.key in (pygame.K_p, pygame.K_ESCAPE):
                        state = "playing"
                        if AUDIO_AVAILABLE and not muted:
                            pygame.mixer.music.unpause()
                elif state == "gameover":
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        start_new_game()

            if state == "intro":
                if play_btn.is_clicked(event):
                    start_new_game()
                elif quit_btn.is_clicked(event):
                    quit_game()
            elif state == "paused":
                if resume_btn.is_clicked(event):
                    state = "playing"
                    if AUDIO_AVAILABLE and not muted:
                        pygame.mixer.music.unpause()
                elif restart_pause_btn.is_clicked(event):
                    start_new_game()
            elif state == "gameover":
                if retry_btn.is_clicked(event):
                    start_new_game()
                elif menu_btn.is_clicked(event):
                    state = "intro"

        # Update logic
        if state == "intro":
            road_offset += 4.0
        elif state == "playing":
            road_offset += obstacle_speed

            # Smooth keyboard steering (Arrow keys or A/D)
            keys = pygame.key.get_pressed()
            target_vx = 0.0
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                target_vx = -7.5
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                target_vx = 7.5
            bug_vx += (target_vx - bug_vx) * 0.28
            bug_x += bug_vx

            # Engine trail particles
            if random.random() < 0.6:
                particles.append(
                    Particle(
                        bug_x + BUG_WIDTH / 2 + random.uniform(-6, 6),
                        bug_y + BUG_HEIGHT - 4,
                        random.uniform(-0.5, 0.5),
                        random.uniform(2, 4),
                        ACCENT_CYAN,
                        random.randint(2, 4),
                        16,
                    )
                )

            # Check road boundary collision
            if bug_x < road_margin or bug_x + BUG_WIDTH > DISPLAY_WIDTH - road_margin:
                trigger_crash()

            # Update obstacles
            bug_hitbox = pygame.Rect(
                int(bug_x + 6), int(bug_y + 6), BUG_WIDTH - 12, BUG_HEIGHT - 12
            )
            for obs in obstacles:
                obs["y"] += obstacle_speed
                obs_rect = pygame.Rect(int(obs["x"]), int(obs["y"]), obs["w"], obs["h"])
                if bug_hitbox.colliderect(obs_rect):
                    trigger_crash()
                    break

                if obs["y"] > DISPLAY_HEIGHT:
                    score += 1
                    obstacle_speed = min(18.0, obstacle_speed + 0.25)
                    new_obs = spawn_obstacle(random.randint(-180, -80))
                    obs.update(new_obs)
                    floating_texts.append(
                        FloatingText(bug_x + BUG_WIDTH / 2, bug_y - 10, "+1", ACCENT_GREEN)
                    )

        # Update particles & floating texts
        for p in particles[:]:
            p.update()
            if p.life <= 0:
                particles.remove(p)

        for ft in floating_texts[:]:
            ft.update()
            if ft.life <= 0:
                floating_texts.remove(ft)

        # Render
        render_surface = pygame.Surface((DISPLAY_WIDTH, DISPLAY_HEIGHT))
        draw_road(render_surface, road_offset, road_margin)

        for p in particles:
            p.draw(render_surface)

        if state in ("playing", "paused", "gameover"):
            for obs in obstacles:
                draw_obstacle(
                    render_surface, obs["x"], obs["y"], obs["w"], obs["h"], obs["color"]
                )

            # Tilt bug slightly based on horizontal velocity
            tilt_angle = -bug_vx * 2.2
            rotated_bug = pygame.transform.rotate(bug_img_raw, tilt_angle)
            bug_rect = rotated_bug.get_rect(
                center=(int(bug_x + BUG_WIDTH / 2), int(bug_y + BUG_HEIGHT / 2))
            )
            render_surface.blit(rotated_bug, bug_rect)

            for ft in floating_texts:
                ft.draw(render_surface)

            draw_hud(render_surface, score, highscore, obstacle_speed, muted)

        if state == "intro":
            draw_center_card(render_surface, 480, 320)
            title_font = get_font(54, bold=True)
            title_surf = title_font.render("BUG RACE", True, ACCENT_CYAN)
            title_rect = title_surf.get_rect(center=(DISPLAY_WIDTH // 2, 205))
            render_surface.blit(title_surf, title_rect)

            sub_font = get_font(18)
            sub_surf = sub_font.render(
                "Dodge obstacles & survive the cyber highway", True, TEXT_SECONDARY
            )
            sub_rect = sub_surf.get_rect(center=(DISPLAY_WIDTH // 2, 255))
            render_surface.blit(sub_surf, sub_rect)

            hs_font = get_font(20, bold=True)
            hs_surf = hs_font.render(f"HIGH SCORE: {highscore}", True, ACCENT_AMBER)
            hs_rect = hs_surf.get_rect(center=(DISPLAY_WIDTH // 2, 300))
            render_surface.blit(hs_surf, hs_rect)

            ctrl_font = get_font(15)
            ctrl_surf = ctrl_font.render(
                "Controls: Arrow Keys or A / D to Steer  •  SPACE to Start", True, TEXT_SECONDARY
            )
            ctrl_rect = ctrl_surf.get_rect(center=(DISPLAY_WIDTH // 2, 340))
            render_surface.blit(ctrl_surf, ctrl_rect)

            play_btn.draw(render_surface, mouse_pos)
            quit_btn.draw(render_surface, mouse_pos)

        elif state == "paused":
            overlay = pygame.Surface((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.SRCALPHA)
            overlay.fill((15, 23, 42, 160))
            render_surface.blit(overlay, (0, 0))
            draw_center_card(render_surface, 440, 240)

            p_font = get_font(44, bold=True)
            p_surf = p_font.render("PAUSED", True, TEXT_PRIMARY)
            p_rect = p_surf.get_rect(center=(DISPLAY_WIDTH // 2, 250))
            render_surface.blit(p_surf, p_rect)

            resume_btn.draw(render_surface, mouse_pos)
            restart_pause_btn.draw(render_surface, mouse_pos)

        elif state == "gameover":
            overlay = pygame.Surface((DISPLAY_WIDTH, DISPLAY_HEIGHT), pygame.SRCALPHA)
            overlay.fill((15, 23, 42, 170))
            render_surface.blit(overlay, (0, 0))
            draw_center_card(render_surface, 480, 320)

            go_font = get_font(46, bold=True)
            go_surf = go_font.render("YOU CRASHED!", True, ACCENT_RED)
            go_rect = go_surf.get_rect(center=(DISPLAY_WIDTH // 2, 200))
            render_surface.blit(go_surf, go_rect)

            sc_font = get_font(26, bold=True)
            sc_surf = sc_font.render(f"Score: {score}", True, TEXT_PRIMARY)
            sc_rect = sc_surf.get_rect(center=(DISPLAY_WIDTH // 2, 260))
            render_surface.blit(sc_surf, sc_rect)

            if new_record:
                rec_font = get_font(20, bold=True)
                rec_surf = rec_font.render("NEW HIGH SCORE!", True, ACCENT_AMBER)
                rec_rect = rec_surf.get_rect(center=(DISPLAY_WIDTH // 2, 305))
                render_surface.blit(rec_surf, rec_rect)
            else:
                hs_font = get_font(18)
                hs_surf = hs_font.render(f"Best: {highscore}", True, TEXT_SECONDARY)
                hs_rect = hs_surf.get_rect(center=(DISPLAY_WIDTH // 2, 305))
                render_surface.blit(hs_surf, hs_rect)

            retry_btn.draw(render_surface, mouse_pos)
            menu_btn.draw(render_surface, mouse_pos)

        # Apply screen shake if active
        shake_x, shake_y = 0, 0
        if shake_frames > 0:
            shake_x = random.randint(-6, 6)
            shake_y = random.randint(-6, 6)
            shake_frames -= 1

        gameDisplay.blit(render_surface, (shake_x, shake_y))
        pygame.display.update()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
