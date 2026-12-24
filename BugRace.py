# Written by Mohammad Hossein Yaghubi
# Email: m.h.yaghubi.info@gmail.com
# --------------------------------------
# Github: https://github.com/MohammadHosseinYaghubi/BugRace
# --------------------------------------
# NEON DRIFT EDITION — pseudo-3D behind-the-car racer (OutRun / Need-for-Speed vibe)

import json
import math
import os
import random
import sys
import pygame

# ----------------------------------------------------------------------------
# Initialization
# ----------------------------------------------------------------------------
pygame.init()
try:
    pygame.mixer.init()
    AUDIO_AVAILABLE = True
except pygame.error:
    AUDIO_AVAILABLE = False

# ----------------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------------
WIDTH = 960
HEIGHT = 600
FPS = 60
HORIZON = HEIGHT // 2

SEGMENT_LENGTH = 200
RUMBLE_LENGTH = 3
ROAD_WIDTH = 2000          # half-width of the road in world units
CAMERA_HEIGHT = 1000
FOV = 100
CAMERA_DEPTH = 1.0 / math.tan(math.radians(FOV / 2))
DRAW_DISTANCE = 130        # segments rendered ahead
LANES = 3

HIGHSCORE_FILE = "highscore.json"

CAR_HALF = 0.13            # player half-width in road fraction (slightly forgiving)
MAX_OFFSET = 0.82          # how far the player can steer
LANE_XS = (-2.0 / 3.0, 0.0, 2.0 / 3.0)   # centre of the 3 lanes (road fraction)
FIRST_OBSTACLE_Z = 18000   # warm-up distance before the first obstacle

# ----------------------------------------------------------------------------
# Palette (synthwave / neon)
# ----------------------------------------------------------------------------
SKY_TOP = (18, 8, 42)
SKY_MID = (60, 18, 92)
SKY_HORIZON = (255, 92, 150)
SUN_TOP = (255, 214, 96)
SUN_BOT = (255, 70, 132)
MOUNTAIN = (26, 12, 52)

ROAD_L = (46, 46, 70)
ROAD_D = (38, 38, 58)
RUMBLE_L = (0, 240, 255)
RUMBLE_D = (255, 45, 170)
LANE_COL = (210, 210, 255)

NEON_CYAN = (34, 211, 238)
NEON_GREEN = (16, 230, 140)
NEON_RED = (255, 70, 96)
NEON_PURPLE = (170, 90, 255)
NEON_PINK = (255, 90, 170)
WHITE = (240, 245, 255)
TEXT_SEC = (150, 162, 196)

# Hazards crash the car; the nitro pickup refills the boost bar when driven over.
ITEM_KINDS = {
    "cone":    {"w": 520,  "h": 760,  "half": 0.10, "pickup": False},
    "barrier": {"w": 1150, "h": 620,  "half": 0.19, "pickup": False},
    "spikes":  {"w": 700,  "h": 380,  "half": 0.14, "pickup": False},
    "nitro":   {"w": 560,  "h": 820,  "half": 0.17, "pickup": True},
}

# ----------------------------------------------------------------------------
# Display
# ----------------------------------------------------------------------------
gameDisplay = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Bug Race — Neon Drift")
clock = pygame.time.Clock()

# ----------------------------------------------------------------------------
# Assets
# ----------------------------------------------------------------------------
bug_img = None
try:
    bug_img = pygame.image.load("Bug.png").convert_alpha()
except pygame.error:
    bug_img = None

crash_sound = None
if AUDIO_AVAILABLE:
    try:
        crash_sound = pygame.mixer.Sound("lose-m.wav")
        pygame.mixer.music.load("world-m.ogg")
    except pygame.error:
        AUDIO_AVAILABLE = False

# ----------------------------------------------------------------------------
# Fonts
# ----------------------------------------------------------------------------
def get_font(size, bold=False):
    return pygame.font.SysFont("segoeui,arial,freesansbold", size, bold=bold)

# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def lerp(a, b, t):
    return a + (b - a) * t

def lerp3(c1, c2, t):
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
    )

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def load_highscore():
    if os.path.exists(HIGHSCORE_FILE):
        try:
            with open(HIGHSCORE_FILE, "r", encoding="utf-8") as f:
                return int(json.load(f).get("highscore", 0))
        except (OSError, ValueError, TypeError):
            return 0
    return 0

def save_highscore(score):
    try:
        with open(HIGHSCORE_FILE, "w", encoding="utf-8") as f:
            json.dump({"highscore": score}, f)
    except OSError:
        pass

# ----------------------------------------------------------------------------
# Pre-rendered surfaces
# ----------------------------------------------------------------------------
def make_background():
    surf = pygame.Surface((WIDTH, HEIGHT))
    # Sky gradient
    for y in range(HORIZON):
        t = y / HORIZON
        if t < 0.6:
            col = lerp3(SKY_TOP, SKY_MID, t / 0.6)
        else:
            col = lerp3(SKY_MID, SKY_HORIZON, (t - 0.6) / 0.4)
        pygame.draw.line(surf, col, (0, y), (WIDTH, y))
    # Ground base
    pygame.draw.rect(surf, (10, 6, 24), (0, HORIZON, WIDTH, HEIGHT - HORIZON))
    # Stars
    rng = random.Random(7)
    for _ in range(140):
        sx = rng.randint(0, WIDTH)
        sy = rng.randint(0, HORIZON - 30)
        r = rng.choice([1, 1, 1, 2])
        pygame.draw.circle(surf, (255, 255, 255), (sx, sy), r)
    # Sun
    sun_r = 120
    cx = WIDTH // 2
    cy = HORIZON - 6
    for yy in range(-sun_r, sun_r):
        if cy + yy < 0:
            continue
        rr = math.sqrt(max(0, sun_r * sun_r - yy * yy))
        t = (yy + sun_r) / (2 * sun_r)
        col = lerp3(SUN_TOP, SUN_BOT, t)
        pygame.draw.line(surf, col, (cx - rr, cy + yy), (cx + rr, cy + yy))
    # Sun stripes (lower half)
    for k in range(7):
        yy = cy + int(sun_r * 0.12) + k * int(sun_r * 0.13)
        h = int(sun_r * 0.05) + k
        pygame.draw.rect(surf, (10, 6, 24), (cx - sun_r, yy, sun_r * 2, h))
    # Mountains
    pts = [(0, HORIZON)]
    mx = 0
    while mx < WIDTH:
        pts.append((mx, HORIZON - rng.randint(20, 70)))
        mx += rng.randint(60, 130)
    pts.append((WIDTH, HORIZON))
    pygame.draw.polygon(surf, MOUNTAIN, pts)
    # Distant glow line on horizon
    pygame.draw.line(surf, (255, 120, 170), (0, HORIZON), (WIDTH, HORIZON), 2)
    return surf.convert()

def make_car():
    W, H = 180, 120
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    cx = W // 2
    # Underglow
    pygame.draw.ellipse(s, (34, 211, 238, 110), (cx - 60, H - 24, 120, 28))
    # Wheels
    pygame.draw.rect(s, (12, 12, 22), (cx - 78, H - 50, 28, 44), border_radius=6)
    pygame.draw.rect(s, (12, 12, 22), (cx + 50, H - 50, 28, 44), border_radius=6)
    # Body
    body = [(cx - 64, H - 32), (cx - 54, H - 76), (cx - 22, H - 100),
            (cx + 22, H - 100), (cx + 54, H - 76), (cx + 64, H - 32)]
    pygame.draw.polygon(s, (28, 38, 70), body)
    pygame.draw.polygon(s, (58, 78, 132),
                        [(cx - 54, H - 44), (cx - 44, H - 72), (cx - 12, H - 90), (cx - 12, H - 44)])
    # Cockpit
    pygame.draw.polygon(s, (8, 14, 30), [(cx - 24, H - 74), (cx - 12, H - 94), (cx + 12, H - 94), (cx + 24, H - 74)])
    pygame.draw.polygon(s, (120, 200, 255, 200), [(cx - 18, H - 76), (cx - 8, H - 90), (cx + 8, H - 90), (cx + 18, H - 76)])
    # Spoiler
    pygame.draw.rect(s, (18, 22, 42), (cx - 62, H - 80, 124, 9), border_radius=3)
    pygame.draw.rect(s, (18, 22, 42), (cx - 56, H - 94, 9, 18))
    pygame.draw.rect(s, (18, 22, 42), (cx + 47, H - 94, 9, 18))
    # Taillights
    pygame.draw.rect(s, NEON_RED, (cx - 50, H - 48, 32, 11), border_radius=4)
    pygame.draw.rect(s, NEON_RED, (cx + 18, H - 48, 32, 11), border_radius=4)
    pygame.draw.rect(s, (255, 190, 205), (cx - 47, H - 46, 26, 5), border_radius=2)
    # Tyre tread stripes
    for wx in (cx - 78, cx + 50):
        for k in range(3):
            pygame.draw.rect(s, (40, 44, 66), (wx + 3, H - 46 + k * 13, 22, 4))
    # Diffuser fins
    for k in range(-2, 3):
        pygame.draw.line(s, (16, 20, 36), (cx + k * 13, H - 30), (cx + k * 16, H - 12), 3)
    # Twin exhaust tips
    for ex in (cx - 48, cx + 28):
        pygame.draw.rect(s, (90, 98, 120), (ex, H - 38, 20, 11), border_radius=3)
        pygame.draw.ellipse(s, (10, 10, 18), (ex + 3, H - 35, 14, 6))
        pygame.draw.ellipse(s, (34, 211, 238), (ex + 7, H - 34, 6, 3))
    return s.convert_alpha()

def make_cone():
    s = pygame.Surface((70, 96), pygame.SRCALPHA)
    pygame.draw.polygon(s, (255, 140, 40, 90), [(35, 2), (66, 88), (4, 88)])
    pygame.draw.polygon(s, (255, 170, 60), [(35, 8), (60, 86), (10, 86)])
    pygame.draw.rect(s, (255, 255, 255), (24, 42, 22, 9))
    pygame.draw.rect(s, (255, 255, 255), (22, 62, 26, 9))
    return s.convert_alpha()

def make_barrier():
    s = pygame.Surface((130, 84), pygame.SRCALPHA)
    pygame.draw.rect(s, (190, 28, 48), (4, 4, 122, 76), border_radius=6)
    for i in range(4):
        pygame.draw.rect(s, (255, 255, 255), (9 + i * 30, 8, 15, 68))
    pygame.draw.rect(s, NEON_RED, (4, 4, 122, 76), width=3, border_radius=6)
    return s.convert_alpha()

def make_spikes():
    """Road spike strip — clearly a hazard."""
    s = pygame.Surface((120, 64), pygame.SRCALPHA)
    # Base plate
    pygame.draw.polygon(s, (28, 30, 44), [(6, 58), (18, 40), (102, 40), (114, 58)])
    pygame.draw.polygon(s, (52, 56, 78), [(18, 40), (102, 40), (114, 58), (6, 58)])
    # Hazard stripes on the front edge
    for i in range(6):
        x = 12 + i * 18
        pygame.draw.polygon(s, (245, 200, 40), [(x, 58), (x + 9, 58), (x + 13, 48), (x + 4, 48)])
    # Spikes with red tips
    for i in range(5):
        x = 18 + i * 20
        pygame.draw.polygon(s, (185, 195, 215), [(x, 42), (x + 10, 42), (x + 5, 8)])
        pygame.draw.polygon(s, NEON_RED, [(x + 2, 22), (x + 8, 22), (x + 5, 8)])
    return s.convert_alpha()

def make_nitro():
    """Purple N2O canister pickup — drive over it to refill nitro (not a hazard!)."""
    s = pygame.Surface((92, 118), pygame.SRCALPHA)
    cx = 46
    # Ground glow ring
    pygame.draw.ellipse(s, (34, 211, 238, 90), (cx - 32, 100, 64, 16))
    # Canister body
    pygame.draw.rect(s, (168, 60, 235), (cx - 26, 30, 52, 76), border_radius=12)
    pygame.draw.rect(s, (205, 120, 255), (cx - 26, 30, 52, 30), border_radius=12)
    pygame.draw.rect(s, (120, 40, 190), (cx - 26, 84, 52, 22), border_radius=10)
    # Shine stripe
    pygame.draw.rect(s, (240, 220, 255), (cx - 18, 38, 9, 58), border_radius=4)
    # Cap and nozzle
    pygame.draw.rect(s, (200, 208, 225), (cx - 14, 16, 28, 16), border_radius=4)
    pygame.draw.rect(s, (140, 150, 175), (cx - 7, 4, 14, 14), border_radius=3)
    # Lightning bolt
    pygame.draw.polygon(s, (255, 214, 64),
                        [(cx + 8, 48), (cx - 6, 74), (cx + 2, 74),
                         (cx - 4, 96), (cx + 10, 70), (cx + 2, 70)])
    # Label
    lbl = pygame.font.SysFont("segoeui,arial,freesansbold", 13, bold=True).render(
        "N2O", True, WHITE)
    s.blit(lbl, lbl.get_rect(center=(cx - 11, 94)))
    return s.convert_alpha()

# ----------------------------------------------------------------------------
# Track
# ----------------------------------------------------------------------------
def ease_in_out(a, b, p):
    return a + (b - a) * (-math.cos(p * math.pi) / 2 + 0.5)

def build_track():
    segments = []

    def last_y():
        return segments[-1]["p2"]["y"] if segments else 0

    def add_segment(curve, y):
        n = len(segments)
        segments.append({
            "index": n,
            "curve": curve,
            "color": "light" if (n // RUMBLE_LENGTH) % 2 == 0 else "dark",
            "p1": {"y": last_y(), "z": n * SEGMENT_LENGTH},
            "p2": {"y": y, "z": (n + 1) * SEGMENT_LENGTH},
            "screen": {},
        })

    def add_road(enter, hold, leave, curve, y):
        sy = last_y()
        ey = sy + y * SEGMENT_LENGTH
        tot = enter + hold + leave
        for i in range(tot):
            p = i / tot
            c = curve * (1 - abs(2 * p - 1))
            yy = ease_in_out(sy, ey, p)
            add_segment(c, yy)

    # A varied, looping circuit
    add_road(40, 40, 40, 0, 0)
    add_road(45, 45, 45, 2, 0)
    add_road(40, 40, 40, 0, 28)
    add_road(45, 45, 45, -2, -28)
    add_road(40, 40, 40, 0, 0)
    add_road(50, 50, 50, 4, 0)
    add_road(45, 45, 45, -4, 0)
    add_road(40, 40, 40, 0, -34)
    add_road(40, 40, 40, 0, 34)
    add_road(45, 45, 45, 3, 0)
    add_road(45, 45, 45, -3, 0)
    add_road(40, 40, 40, 0, 0)
    return segments

TRACK = build_track()
TRACK_LENGTH = len(TRACK) * SEGMENT_LENGTH

# ----------------------------------------------------------------------------
# Projection
# ----------------------------------------------------------------------------
def project(world_x, world_y, world_z, camera_x, camera_y, camera_z, cam_depth):
    camz = world_z - camera_z
    if camz <= 0:
        camz = 0.0001
    scale = cam_depth / camz
    sx = WIDTH / 2 + scale * (world_x - camera_x) * WIDTH / 2
    sy = HORIZON - scale * (world_y - camera_y) * HEIGHT / 2
    sw = scale * ROAD_WIDTH * WIDTH / 2
    return sx, sy, scale, sw

# ----------------------------------------------------------------------------
# Particle / FX classes
# ----------------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, vx, vy, color, size, life):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.color = color
        self.size = size
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.3
        self.life -= dt * 60

    def draw(self, surface):
        if self.life <= 0:
            return
        a = int(255 * (self.life / self.max_life))
        r = max(1, int(self.size * (self.life / self.max_life)))
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color[:3], a), (r, r), r)
        surface.blit(s, (int(self.x - r), int(self.y - r)))

class FloatingText:
    def __init__(self, x, y, text, color=NEON_CYAN):
        self.x, self.y = x, y
        self.text = text
        self.color = color
        self.life = 50
        self.max_life = 50

    def update(self, dt):
        self.y -= 1.4
        self.life -= dt * 60

    def draw(self, surface):
        if self.life <= 0:
            return
        a = int(255 * (self.life / self.max_life))
        txt = get_font(22, bold=True).render(self.text, True, self.color)
        txt.set_alpha(a)
        surface.blit(txt, txt.get_rect(center=(int(self.x), int(self.y))))

class SpeedLine:
    """Radial streak flying outward from the screen centre (speed tunnel)."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.angle = random.uniform(0, math.tau)
        self.radius = random.uniform(240, 420)
        self.spd = random.uniform(550, 1100)
        self.length = random.uniform(24, 70)
        self.alpha = random.randint(60, 170)

    def update(self, dt):
        self.radius += self.spd * dt * (self.radius / 300.0)
        if self.radius > 780:
            self.reset()

    def draw(self, surface):
        dx, dy = math.cos(self.angle), math.sin(self.angle)
        cx, cy = WIDTH // 2, HEIGHT // 2 + 40
        fade_in = clamp((self.radius - 220) / 260.0, 0.0, 1.0)
        fade_out = clamp((780 - self.radius) / 220.0, 0.0, 1.0)
        a = int(self.alpha * fade_in * fade_out)
        if a <= 0:
            return
        x1, y1 = cx + dx * self.radius, cy + dy * self.radius
        x2, y2 = cx + dx * (self.radius + self.length), cy + dy * (self.radius + self.length)
        pygame.draw.line(surface, (180, 230, 255, a), (x1, y1), (x2, y2), 2)

# ----------------------------------------------------------------------------
# Button (UI)
# ----------------------------------------------------------------------------
class Button:
    def __init__(self, text, x, y, w, h, color, hover_color, text_color=WHITE):
        self.text = text
        self.rect = pygame.Rect(x, y, w, h)
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color

    def draw(self, surface, mouse_pos):
        hovered = self.rect.collidepoint(mouse_pos)
        draw = self.rect.inflate(4, 4) if hovered else self.rect
        bg = self.hover_color if hovered else self.color
        pygame.draw.rect(surface, (0, 0, 0, 100), draw.move(0, 4), border_radius=12)
        pygame.draw.rect(surface, bg, draw, border_radius=12)
        if hovered:
            pygame.draw.rect(surface, WHITE, draw, width=2, border_radius=12)
        txt = get_font(22, bold=True).render(self.text, True, self.text_color)
        surface.blit(txt, txt.get_rect(center=draw.center))

    def is_clicked(self, event):
        return (event.type == pygame.MOUSEBUTTONUP and event.button == 1
                and self.rect.collidepoint(event.pos))

# ----------------------------------------------------------------------------
# Rendering: world
# ----------------------------------------------------------------------------
def draw_ground_grid(surface, traveled):
    # Horizontal scrolling lines (perspective)
    spacing = 900
    phase = traveled % spacing
    for m in range(1, 46):
        dz = m * spacing - phase
        if dz <= 1:
            continue
        scale = CAMERA_DEPTH / dz
        y = HORIZON + scale * CAMERA_HEIGHT * HEIGHT / 2
        if y > HEIGHT or y < HORIZON:
            continue
        a = int(150 * (1 - (y - HORIZON) / (HEIGHT - HORIZON)))
        pygame.draw.line(surface, (70, 30, 110), (0, int(y)), (WIDTH, int(y)), 1)
    # Vertical converging lines
    for v in [-6, -4, -2, 2, 4, 6]:
        xbot = WIDTH // 2 + v * 95
        pygame.draw.line(surface, (70, 30, 110), (xbot, HEIGHT), (WIDTH // 2, HORIZON), 1)

def draw_segment(surface, seg):
    s = seg["screen"]
    c = seg["color"]
    road = (ROAD_L if c == "light" else ROAD_D)
    rumble = (RUMBLE_L if c == "light" else RUMBLE_D)
    rw1, rw2 = s["w1"] * 1.28, s["w2"] * 1.28
    # Rumble (wider underlay)
    pygame.draw.polygon(surface, rumble, [
        (s["x1"] - rw1, s["y1"]), (s["x1"] + rw1, s["y1"]),
        (s["x2"] + rw2, s["y2"]), (s["x2"] - rw2, s["y2"]),
    ])
    # Road
    pygame.draw.polygon(surface, road, [
        (s["x1"] - s["w1"], s["y1"]), (s["x1"] + s["w1"], s["y1"]),
        (s["x2"] + s["w2"], s["y2"]), (s["x2"] - s["w2"], s["y2"]),
    ])
    # Lane lines (dashed on light segments) — at the thirds, making 3 lanes
    if c == "light":
        for off in (-1.0 / 3.0, 1.0 / 3.0):
            lx1 = s["x1"] + off * s["w1"]
            lx2 = s["x2"] + off * s["w2"]
            pygame.draw.line(surface, LANE_COL, (lx1, s["y1"]), (lx2, s["y2"]), 3)

def render_world(surface, fx, position, player_x, traveled, obstacles_by_seg,
                 cam_depth, icons):
    base_index = int(position // SEGMENT_LENGTH) % len(TRACK)
    base = TRACK[base_index]
    player_y = base["p1"]["y"]
    camera_y = CAMERA_HEIGHT + player_y
    x = 0.0
    dx = 0.0
    maxy = HEIGHT
    visible = []

    for n in range(DRAW_DISTANCE):
        seg = TRACK[(base_index + n) % len(TRACK)]
        looped = seg["index"] < base_index
        cam_z = position - (TRACK_LENGTH if looped else 0)
        sx1, sy1, sc1, sw1 = project(0, seg["p1"]["y"], seg["p1"]["z"],
                                     player_x * ROAD_WIDTH - x, camera_y, cam_z, cam_depth)
        sx2, sy2, sc2, sw2 = project(0, seg["p2"]["y"], seg["p2"]["z"],
                                     player_x * ROAD_WIDTH - x - dx, camera_y, cam_z, cam_depth)
        seg["screen"] = {"x1": sx1, "y1": sy1, "w1": sw1, "x2": sx2, "y2": sy2,
                         "w2": sw2, "scale": sc1}
        if sc1 <= 0 or sc2 <= 0 or sy2 >= sy1 or sy2 >= maxy:
            x += dx
            dx += seg["curve"]
            continue
        visible.append(seg)
        maxy = sy2
        x += dx
        dx += seg["curve"]

    for seg in reversed(visible):
        draw_segment(surface, seg)

    # Sprites (far to near)
    for seg in reversed(visible):
        idx = seg["index"]
        if idx in obstacles_by_seg:
            for obs in obstacles_by_seg[idx]:
                draw_sprite(surface, fx, seg["screen"], obs, icons)
    return visible

def draw_sprite(surface, fx, scr, obs, icons):
    if obs.get("gone"):
        return
    scale = scr["scale"]
    sx = scr["x1"] + obs["offset"] * scr["w1"]
    sy = scr["y1"]
    dest_w = scale * obs["w"] * WIDTH / 2
    dest_h = scale * obs["h"] * HEIGHT / 2
    if dest_w < 2 or dest_h < 2:
        return
    icon = icons[obs["kind"]]
    img = pygame.transform.smoothscale(icon, (max(2, int(dest_w)), max(2, int(dest_h))))
    rect = img.get_rect(midbottom=(int(sx), int(sy)))
    surface.blit(img, rect)
    # Glow shadow
    sh = pygame.Surface((rect.width, 14), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 90), (0, 0, rect.width, 14))
    surface.blit(sh, (rect.left, rect.bottom - 10))

# ----------------------------------------------------------------------------
# Rendering: player + HUD
# ----------------------------------------------------------------------------
def draw_player(surface, car_img, tilt, bounce, boost=0.0, brake=0.0, steer=0.0):
    # Lateral body shift follows the steering, so the car visibly leans into moves.
    base_x = WIDTH // 2 + steer * 14
    # Squat under boost, dive under braking. Raised so the whole car,
    # exhaust flames and underglow stay on screen.
    base_y = HEIGHT - 84 + bounce + boost * 3 + brake * 4

    # Pulsing underglow (cyan on nitro, red-hot under braking)
    glow_strength = max(boost, brake)
    if glow_strength > 0.05:
        col = (34, 211, 238) if boost >= brake else (255, 45, 70)
        glow = pygame.Surface((176, 32), pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (*col, int(28 + 42 * glow_strength)), (0, 0, 176, 32))
        pygame.draw.ellipse(glow, (*col, int(45 + 65 * glow_strength)), (22, 5, 132, 22))
        surface.blit(glow, (int(base_x - 88), int(base_y + 30)))

    # Twin exhaust flames while boosting
    if boost > 0.05:
        for ex_off in (-38, 38):
            flame_len = int((16 + 34 * boost) * random.uniform(0.7, 1.3))
            flame_w = int(18 + 10 * boost)
            fl = pygame.Surface((flame_w, flame_len), pygame.SRCALPHA)
            pygame.draw.polygon(fl, (255, 120, 30, 210),
                                [(0, 0), (flame_w, 0), (flame_w // 2, flame_len)])
            pygame.draw.polygon(fl, (255, 200, 70, 230),
                                [(flame_w * 0.25, 0), (flame_w * 0.75, 0),
                                 (flame_w // 2, flame_len * 0.75)])
            pygame.draw.polygon(fl, (140, 220, 255, 220),
                                [(flame_w * 0.4, 0), (flame_w * 0.6, 0),
                                 (flame_w // 2, flame_len * 0.4)])
            surface.blit(fl, (int(base_x + ex_off - flame_w // 2), int(base_y + 34)))

    # Yaw squash when steering + pitch squash under boost/brake, then roll.
    yaw = 1.0 - abs(steer) * 0.06
    pitch_h = 1.0 - boost * 0.05 - brake * 0.06
    new_w = max(10, int(car_img.get_width() * yaw))
    new_h = max(10, int(car_img.get_height() * pitch_h))
    scaled = pygame.transform.smoothscale(car_img, (new_w, new_h))
    rotated = pygame.transform.rotate(scaled, tilt)
    rect = rotated.get_rect(center=(int(base_x), int(base_y)))
    surface.blit(rotated, rect)

def draw_speedometer(surface, kmh, ratio):
    cx, cy, r = WIDTH - 92, HEIGHT - 92, 62
    pygame.draw.circle(surface, (12, 16, 30, 220), (cx, cy), r + 6)
    pygame.draw.circle(surface, (20, 26, 46), (cx, cy), r)
    # Arc
    start_a = 135
    end_a = 405
    pygame.draw.arc(surface, NEON_CYAN, (cx - r, cy - r, r * 2, r * 2),
                    math.radians(start_a), math.radians(start_a + (end_a - start_a) * ratio), 5)
    # Needle
    ang = math.radians(start_a + (end_a - start_a) * ratio)
    nx = cx + math.cos(ang) * (r - 10)
    ny = cy + math.sin(ang) * (r - 10)
    pygame.draw.line(surface, NEON_RED, (cx, cy), (nx, ny), 3)
    pygame.draw.circle(surface, WHITE, (cx, cy), 4)
    val = get_font(20, bold=True).render(str(kmh), True, WHITE)
    surface.blit(val, val.get_rect(center=(cx, cy + 22)))
    unit = get_font(11, bold=True).render("KM/H", True, TEXT_SEC)
    surface.blit(unit, unit.get_rect(center=(cx, cy + 40)))

def draw_boost(surface, amount):
    x, y, w, h = 24, HEIGHT - 40, 200, 14
    pygame.draw.rect(surface, (20, 26, 46), (x, y, w, h), border_radius=7)
    fill = int(w * amount)
    col = NEON_GREEN if amount > 0.3 else NEON_RED
    if fill > 0:
        pygame.draw.rect(surface, col, (x, y, fill, h), border_radius=7)
    label = get_font(12, bold=True).render("NITRO", True, TEXT_SEC)
    surface.blit(label, (x, y - 16))

def draw_hud(surface, score, highscore, kmh, ratio, boost, muted):
    bar = pygame.Surface((WIDTH, 50), pygame.SRCALPHA)
    bar.fill((12, 14, 28, 190))
    surface.blit(bar, (0, 0))
    pygame.draw.line(surface, (40, 50, 80), (0, 50), (WIDTH, 50), 1)

    lbl = get_font(14, bold=True)
    val = get_font(24, bold=True)
    s1 = lbl.render("SCORE", True, TEXT_SEC)
    s2 = val.render(str(score), True, NEON_CYAN)
    surface.blit(s1, (24, 6))
    surface.blit(s2, (24, 24))
    b1 = lbl.render("BEST", True, TEXT_SEC)
    b2 = val.render(str(highscore), True, (245, 200, 80))
    surface.blit(b1, (150, 6))
    surface.blit(b2, (150, 24))
    sp1 = lbl.render("SPEED", True, TEXT_SEC)
    sp2 = val.render(f"{kmh} km/h", True, NEON_GREEN)
    surface.blit(sp1, (285, 6))
    surface.blit(sp2, (285, 24))

    mute_text = "M: Unmute" if muted else "M: Mute"
    hint = lbl.render(f"P: Pause  SHIFT: Nitro  DOWN: Brake  {mute_text}", True, TEXT_SEC)
    surface.blit(hint, hint.get_rect(right=WIDTH - 24, centery=25))

    draw_speedometer(surface, kmh, ratio)
    draw_boost(surface, boost)

# ----------------------------------------------------------------------------
# Menus
# ----------------------------------------------------------------------------
def draw_center_card(surface, w, h):
    card = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(card, (12, 16, 32, 225), (0, 0, w, h), border_radius=22)
    pygame.draw.rect(card, (40, 52, 84), (0, 0, w, h), width=2, border_radius=22)
    surface.blit(card, card.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

def draw_intro(surface, highscore, mouse_pos, play_btn, quit_btn, t):
    # Animated title glow
    glow = 200 + int(40 * math.sin(t * 3))
    title = get_font(70, bold=True).render("BUG RACE", True, NEON_CYAN)
    shadow = get_font(70, bold=True).render("BUG RACE", True, (10, 40, 60))
    surface.blit(shadow, shadow.get_rect(center=(WIDTH // 2 + 3, 168 + 3)))
    title.set_alpha(glow)
    surface.blit(title, title.get_rect(center=(WIDTH // 2, 168)))
    sub = get_font(20).render("Neon Drift — survive the cyber highway", True, NEON_PINK)
    surface.blit(sub, sub.get_rect(center=(WIDTH // 2, 222)))
    hs = get_font(22, bold=True).render(f"HIGH SCORE: {highscore}", True, (245, 200, 80))
    surface.blit(hs, hs.get_rect(center=(WIDTH // 2, 268)))
    ctrl = get_font(15).render(
        "Arrows / A·D steer   •   SHIFT = Nitro   •   DOWN = Brake   •   SPACE to start",
        True, TEXT_SEC)
    surface.blit(ctrl, ctrl.get_rect(center=(WIDTH // 2, 312)))
    legend = get_font(15, bold=True).render(
        "Purple N2O canister = nitro refill   •   spikes / barriers / cones = danger",
        True, (205, 120, 255))
    surface.blit(legend, legend.get_rect(center=(WIDTH // 2, 342)))
    play_btn.draw(surface, mouse_pos)
    quit_btn.draw(surface, mouse_pos)

def draw_pause(surface, mouse_pos, resume_btn, restart_btn):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((8, 10, 24, 170))
    surface.blit(overlay, (0, 0))
    draw_center_card(surface, 460, 240)
    p = get_font(46, bold=True).render("PAUSED", True, WHITE)
    surface.blit(p, p.get_rect(center=(WIDTH // 2, 248)))
    resume_btn.draw(surface, mouse_pos)
    restart_btn.draw(surface, mouse_pos)

def draw_gameover(surface, score, highscore, new_record, mouse_pos, retry_btn, menu_btn):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((20, 6, 16, 175))
    surface.blit(overlay, (0, 0))
    draw_center_card(surface, 500, 330)
    go = get_font(50, bold=True).render("WRECKED!", True, NEON_RED)
    surface.blit(go, go.get_rect(center=(WIDTH // 2, 205)))
    sc = get_font(28, bold=True).render(f"Score: {score}", True, WHITE)
    surface.blit(sc, sc.get_rect(center=(WIDTH // 2, 268)))
    if new_record:
        rec = get_font(22, bold=True).render("NEW HIGH SCORE!", True, (245, 200, 80))
        surface.blit(rec, rec.get_rect(center=(WIDTH // 2, 312)))
    else:
        bs = get_font(18).render(f"Best: {highscore}", True, TEXT_SEC)
        surface.blit(bs, bs.get_rect(center=(WIDTH // 2, 312)))
    retry_btn.draw(surface, mouse_pos)
    menu_btn.draw(surface, mouse_pos)

# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    bg = make_background()
    car_img = make_car()
    icons = {"cone": make_cone(), "barrier": make_barrier(),
             "spikes": make_spikes(), "nitro": make_nitro()}

    highscore = load_highscore()
    muted = False
    state = "intro"  # intro, playing, paused, gameover

    # Buttons
    play_btn = Button("Play", WIDTH // 2 - 210, 380, 190, 54, NEON_GREEN, (52, 211, 153))
    quit_btn = Button("Quit", WIDTH // 2 + 20, 380, 190, 54, NEON_RED, (248, 113, 113))
    resume_btn = Button("Resume", WIDTH // 2 - 210, 350, 190, 54, NEON_GREEN, (52, 211, 153))
    restart_pause_btn = Button("Restart", WIDTH // 2 + 20, 350, 190, 54, (245, 158, 11), (251, 191, 36))
    retry_btn = Button("Try Again", WIDTH // 2 - 220, 400, 200, 54, NEON_GREEN, (52, 211, 153))
    menu_btn = Button("Main Menu", WIDTH // 2 + 20, 400, 200, 54, (40, 52, 84), (71, 85, 105))

    # Game vars
    player_x = 0.0
    tilt = 0.0
    bounce = 0.0
    position = 0.0
    traveled = 0.0
    speed = 0.0
    score = 0
    new_record = False
    countdown = 0.0
    boost_amount = 1.0
    shake_frames = 0
    obstacles = []                # list of dicts (absolute z)
    obstacles_by_seg = {}         # seg_index -> [obs]
    spawn_z = FIRST_OBSTACLE_Z
    last_free_lane = 1            # lane (0/1/2) kept free by the last group
    particles = []
    floating_texts = []
    speed_lines = [SpeedLine() for _ in range(26)]
    boost_factor = 0.0
    braking_factor = 0.0
    steer_smooth = 0.0

    normal_max = SEGMENT_LENGTH / (1.0 / FPS)      # 12000
    boost_max = normal_max * 1.5

    def start_new_game():
        nonlocal player_x, tilt, bounce, position, traveled, speed, score
        nonlocal new_record, countdown, boost_amount, shake_frames, state
        nonlocal obstacles, obstacles_by_seg, spawn_z, last_free_lane
        nonlocal boost_factor, braking_factor, steer_smooth
        player_x = 0.0
        tilt = 0.0
        bounce = 0.0
        position = 0.0
        traveled = 0.0
        speed = 0.0
        score = 0
        new_record = False
        countdown = 3.0
        boost_amount = 1.0
        boost_factor = 0.0
        braking_factor = 0.0
        steer_smooth = 0.0
        shake_frames = 0
        obstacles = []
        obstacles_by_seg = {}
        spawn_z = FIRST_OBSTACLE_Z
        last_free_lane = 1
        particles.clear()
        floating_texts.clear()
        state = "playing"
        if AUDIO_AVAILABLE and not muted:
            pygame.mixer.music.play(-1)

    def trigger_crash():
        nonlocal state, highscore, new_record, shake_frames
        state = "gameover"
        shake_frames = 22
        if AUDIO_AVAILABLE:
            pygame.mixer.music.stop()
            if not muted and crash_sound:
                crash_sound.play()
        if score > highscore:
            highscore = score
            new_record = True
            save_highscore(highscore)
        cx, cy = WIDTH // 2, HEIGHT - 60
        for _ in range(45):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(3, 11)
            particles.append(Particle(cx, cy, math.cos(ang) * spd, math.sin(ang) * spd,
                                      random.choice([NEON_RED, (245, 200, 80), WHITE]),
                                      random.randint(3, 8), random.randint(22, 46)))

    def toggle_mute():
        nonlocal muted
        muted = not muted
        if AUDIO_AVAILABLE:
            if muted:
                pygame.mixer.music.pause()
            elif state == "playing":
                pygame.mixer.music.unpause()

    def current_difficulty():
        """0 (gentle warm-up) -> 1 (full speed), from score and distance."""
        return clamp(max(score / 50.0, traveled / 260000.0), 0.0, 1.0)

    def spawn_item(z, lane, kind):
        info = ITEM_KINDS[kind]
        obs = {"z": z, "lane": lane, "offset": LANE_XS[lane], "kind": kind,
               "pickup": info["pickup"], "gone": False,
               "w": info["w"], "h": info["h"], "half": info["half"], "hit": False}
        obstacles.append(obs)
        seg_idx = int(z // SEGMENT_LENGTH) % len(TRACK)
        obstacles_by_seg.setdefault(seg_idx, []).append(obs)
        return obs

    def spawn_obstacle_group(z):
        """Block 1-2 of the 3 lanes, always leaving a reachable lane free.

        Sometimes also place a nitro canister: usually in the free lane
        (safe reward), sometimes in a neighbouring blocked lane a little
        before the group (riskier detour, visible well in advance).
        """
        nonlocal last_free_lane
        d = current_difficulty()
        # The guaranteed-free lane is at most one lane away from the previous
        # group's free lane, so the player can always steer into it in time.
        reachable = [l for l in range(LANES) if abs(l - last_free_lane) <= 1]
        free_lane = random.choice(reachable)
        blocked = [l for l in range(LANES) if l != free_lane]
        if d < 0.15:
            count = 1
        elif d < 0.4:
            count = 2 if random.random() < 0.45 else 1
        else:
            count = 2 if random.random() < 0.72 else 1
        for lane in random.sample(blocked, count):
            kind = random.choices(["cone", "barrier", "spikes"],
                                  weights=[45, 25, 30])[0]
            spawn_item(z, lane, kind)
        if random.random() < 0.45:
            if random.random() < 0.62:
                spawn_item(z, free_lane, "nitro")
            else:
                adjacent = [l for l in blocked if abs(l - free_lane) == 1]
                if adjacent:
                    spawn_item(z - 2800, random.choice(adjacent), "nitro")
        last_free_lane = free_lane

    def manage_obstacles():
        nonlocal spawn_z
        # Spawn groups ahead, spaced by *time* (not fixed distance) so the
        # player always gets a fair reaction window at any speed.
        while spawn_z < traveled + DRAW_DISTANCE * SEGMENT_LENGTH:
            spawn_obstacle_group(spawn_z)
            d = current_difficulty()
            expected_speed = lerp(normal_max * 0.58, normal_max, d)
            gap_seconds = lerp(1.55, 0.95, d) * random.uniform(0.92, 1.22)
            spawn_z += max(5200, expected_speed * gap_seconds)
        # Remove far behind
        for obs in obstacles[:]:
            if obs["z"] < traveled - 1200:
                obstacles.remove(obs)
                seg_idx = int(obs["z"] // SEGMENT_LENGTH) % len(TRACK)
                if seg_idx in obstacles_by_seg and obs in obstacles_by_seg[seg_idx]:
                    obstacles_by_seg[seg_idx].remove(obs)

    def check_collisions(prev_t):
        nonlocal score, boost_amount
        for obs in obstacles:
            if obs["hit"]:
                continue
            if prev_t < obs["z"] <= traveled:
                obs["hit"] = True
                gap = abs(player_x - obs["offset"])
                if obs["pickup"]:
                    # Nitro canister: collecting it can never crash the car.
                    if gap < (CAR_HALF + obs["half"]):
                        obs["gone"] = True
                        boost_amount = min(1.0, boost_amount + 0.35)
                        score += 5
                        floating_texts.append(FloatingText(WIDTH // 2, HEIGHT - 120,
                                                           "NITRO +5", NEON_CYAN))
                        cx, cy = WIDTH // 2, HEIGHT - 80
                        for _ in range(20):
                            ang = random.uniform(0, math.tau)
                            spd = random.uniform(2, 8)
                            particles.append(Particle(
                                cx, cy, math.cos(ang) * spd, math.sin(ang) * spd,
                                random.choice([NEON_CYAN, NEON_PURPLE, (255, 214, 64)]),
                                random.randint(3, 7), random.randint(18, 36)))
                    continue
                if gap < (CAR_HALF + obs["half"]):
                    trigger_crash()
                    return
                elif gap < (CAR_HALF + obs["half"] + 0.20):
                    # Close shave: bonus points + a squirt of nitro.
                    score += 3
                    boost_amount = min(1.0, boost_amount + 0.10)
                    floating_texts.append(FloatingText(WIDTH // 2, HEIGHT - 120,
                                                       "NEAR MISS +3", (245, 200, 80)))
                else:
                    score += 1
                    floating_texts.append(FloatingText(WIDTH // 2, HEIGHT - 120, "+1", NEON_GREEN))

    running = True
    t = 0.0
    while running:
        dt = min(0.05, clock.tick(FPS) / 1000)
        t += dt
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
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
                    pygame.quit()
                    sys.exit()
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

        # ----- Update -----
        if state == "playing":
            if countdown > 0:
                countdown -= dt
            else:
                keys = pygame.key.get_pressed()
                steer = 0
                if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                    steer -= 1
                if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                    steer += 1

                braking = keys[pygame.K_DOWN] or keys[pygame.K_s]
                boosting = ((keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
                            and boost_amount > 0.05 and not braking)
                if boosting:
                    boost_amount = max(0.0, boost_amount - dt * 0.5)
                elif braking:
                    boost_amount = min(1.0, boost_amount + dt * 0.28)
                else:
                    boost_amount = min(1.0, boost_amount + dt * 0.18)
                boost_factor += ((1.0 if boosting else 0.0) - boost_factor) * min(1, dt * 6)
                braking_factor += ((1.0 if braking else 0.0) - braking_factor) * min(1, dt * 8)

                # Cruise speed ramps up gently with difficulty instead of
                # jumping straight to full speed; brake to recover control.
                cruise = lerp(normal_max * 0.58, normal_max, current_difficulty())
                if braking:
                    target = normal_max * 0.38
                    rate = dt * 2.2
                elif boosting:
                    target = boost_max
                    rate = dt * 0.9
                else:
                    target = cruise
                    rate = dt * 0.75
                speed += (target - speed) * min(1, rate)

                prev_t = traveled
                position = (position + speed * dt) % TRACK_LENGTH
                traveled += speed * dt

                # Steering is smoothed so the car eases into lane changes
                # instead of snapping; it gets sharper at speed.
                steer_smooth += (steer - steer_smooth) * min(1, dt * 10)
                turn = 1.9 + (speed / normal_max) * 0.9
                player_x = clamp(player_x + steer_smooth * turn * dt, -MAX_OFFSET, MAX_OFFSET)
                speed_ratio = speed / normal_max
                # Negative: pygame rotates counter-clockwise for positive angles,
                # so steering right should roll the body clockwise (to the right).
                tilt_target = -steer_smooth * (12 + speed_ratio * 12)
                tilt += (tilt_target - tilt) * min(1, dt * 8)
                bounce = (math.sin(t * 13) * 0.7 + math.sin(t * 29 + 1.3) * 0.3) \
                    * (0.8 + speed_ratio * 1.6)

                # Tyre smoke from the loaded outer wheel in a hard turn,
                # both rear wheels under hard braking, exhaust sparks on nitro.
                if abs(steer_smooth) > 0.35 and speed_ratio > 0.5 and random.random() < 0.6:
                    wheel_x = WIDTH // 2 + (-62 if steer_smooth > 0 else 62)
                    particles.append(Particle(
                        wheel_x + random.uniform(-6, 6), HEIGHT - 26,
                        -steer_smooth * random.uniform(1, 3), random.uniform(-2.5, -0.5),
                        (185, 195, 215), random.randint(4, 8), random.randint(18, 30)))
                if braking_factor > 0.5 and speed_ratio > 0.4 and random.random() < 0.4:
                    for wheel_x in (WIDTH // 2 - 62, WIDTH // 2 + 62):
                        particles.append(Particle(
                            wheel_x + random.uniform(-6, 6), HEIGHT - 26,
                            random.uniform(-1, 1), random.uniform(-1.5, 0.5),
                            (150, 150, 165), random.randint(4, 7), random.randint(14, 24)))
                if boosting and random.random() < 0.35:
                    particles.append(Particle(
                        WIDTH // 2 + random.choice((-38, 38)), HEIGHT - 32,
                        random.uniform(-1, 1), random.uniform(2, 5),
                        random.choice([(255, 170, 60), (255, 214, 64)]),
                        random.randint(2, 4), random.randint(10, 20)))

                manage_obstacles()
                check_collisions(prev_t)

        for p in particles[:]:
            p.update(dt)
            if p.life <= 0:
                particles.remove(p)
        for ft in floating_texts[:]:
            ft.update(dt)
            if ft.life <= 0:
                floating_texts.remove(ft)
        for sl in speed_lines:
            sl.update(dt)

        # ----- Render -----
        surface = pygame.Surface((WIDTH, HEIGHT))
        fx = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)

        if state == "intro":
            surface.blit(bg, (0, 0))
            draw_ground_grid(surface, t * 600)
            draw_intro(surface, highscore, mouse_pos, play_btn, quit_btn, t)
        else:
            cam_depth = CAMERA_DEPTH * (1 + 0.12 * boost_factor)
            surface.blit(bg, (0, 0))
            draw_ground_grid(surface, traveled)
            render_world(surface, fx, position, player_x, traveled, obstacles_by_seg,
                         cam_depth, icons)

            for p in particles:
                p.draw(surface)
            for ft in floating_texts:
                ft.draw(surface)

            draw_player(surface, car_img, tilt, bounce,
                        boost=boost_factor, brake=braking_factor, steer=steer_smooth)

            # Speed lines (only when fast)
            speed_ratio = speed / normal_max
            if state == "playing" and (speed_ratio > 0.55 or boost_factor > 0.3):
                fx.fill((0, 0, 0, 0))
                for sl in speed_lines:
                    sl.draw(fx)
                surface.blit(fx, (0, 0))

            draw_hud(surface, score, highscore, int(speed / normal_max * 320),
                     clamp(speed / boost_max, 0, 1), boost_amount, muted)

            if state == "playing" and countdown > 0:
                num = math.ceil(countdown)
                txt = "GO!" if countdown <= 0.05 else str(num)
                big = get_font(120, bold=True).render(txt, True, NEON_CYAN if num > 0 else NEON_GREEN)
                surface.blit(big, big.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20)))
            elif state == "paused":
                draw_pause(surface, mouse_pos, resume_btn, restart_pause_btn)
            elif state == "gameover":
                draw_gameover(surface, score, highscore, new_record, mouse_pos, retry_btn, menu_btn)

        # Screen shake
        shake_x = shake_y = 0
        if shake_frames > 0:
            shake_x = random.randint(-7, 7)
            shake_y = random.randint(-7, 7)
            shake_frames -= 1

        gameDisplay.blit(surface, (shake_x, shake_y))
        pygame.display.update()

if __name__ == "__main__":
    main()
