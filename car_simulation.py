"""
ROBO-FLEET COMMANDER
5-Car Independent Control Simulation with Formation Modes
Requires: pip install pygame
Run: python car_simulation.py
"""

import pygame
import math
import sys
import time

# ─── CONSTANTS ────────────────────────────────────────────────────────────────
WIDTH, HEIGHT = 1400, 820
PANEL_W = 280
ARENA_W = WIDTH - PANEL_W
FPS = 60

# Color Palette
C_BG        = (10, 12, 20)
C_ARENA_BG  = (14, 18, 30)
C_GRID      = (22, 28, 45)
C_PANEL     = (16, 20, 35)
C_PANEL_BD  = (35, 45, 75)
C_ACCENT    = (0, 230, 180)
C_ACCENT2   = (255, 210, 0)
C_TEXT      = (200, 215, 240)
C_SUBTEXT   = (100, 120, 160)
C_WHITE     = (255, 255, 255)
C_BTN_IDLE  = (25, 32, 55)
C_BTN_HOV   = (35, 48, 85)
C_BTN_ACT   = (0, 180, 140)
C_SHADOW    = (0, 0, 0, 100)

CAR_COLORS = [
    (0,  210, 255),   # Cyan
    (255, 80, 120),   # Rose
    (120, 255, 80),   # Lime
    (255, 180, 0),    # Amber
    (200, 100, 255),  # Violet
]

CAR_NAMES = ["ALPHA", "BETA", "GAMMA", "DELTA", "EPSILON"]

# ─── UTILITY ──────────────────────────────────────────────────────────────────
def lerp(a, b, t):
    return a + (b - a) * t

def lerp_angle(a, b, t):
    diff = (b - a + 360) % 360
    if diff > 180: diff -= 360
    return a + diff * t

def draw_rounded_rect(surf, color, rect, r=12, border=0, border_color=None):
    pygame.draw.rect(surf, color, rect, border_radius=r)
    if border and border_color:
        pygame.draw.rect(surf, border_color, rect, border, border_radius=r)

def draw_glow(surf, color, pos, radius, alpha=60):
    glow = pygame.Surface((radius*2, radius*2), pygame.SRCALPHA)
    for i in range(3):
        r = radius - i*8
        if r <= 0: continue
        a = alpha - i*15
        pygame.draw.circle(glow, (*color, max(0,a)), (radius, radius), r)
    surf.blit(glow, (pos[0]-radius, pos[1]-radius))

# ─── CAR CLASS ────────────────────────────────────────────────────────────────
class Car:
    BODY_W = 44
    BODY_H = 26
    WHEEL_W = 14
    WHEEL_H = 9
    WHEEL_R = 5   # wheel rim radius (drawn as circle)

    def __init__(self, cid, x, y, color):
        self.cid   = cid
        self.name  = CAR_NAMES[cid]
        self.color = color
        self.x     = float(x)
        self.y     = float(y)
        self.angle = 0.0       # degrees, 0 = right

        self.target_x = x
        self.target_y = y
        self.target_angle = 0.0

        self.speed  = 0.0
        self.max_speed = 4.5
        self.turn_speed = 3.5
        self.selected = False
        self.trail  = []
        self.trail_timer = 0

        # For formation modes
        self.formation_target = (x, y)
        self.formation_angle  = 0.0
        self.in_formation     = False

        # wheel spin
        self.wheel_spin = 0.0

        # hover glow pulse
        self.pulse = 0.0

    def draw(self, surf):
        # Trail
        if len(self.trail) > 1:
            for i in range(1, len(self.trail)):
                alpha = int(180 * (i / len(self.trail)))
                t_surf = pygame.Surface((4,4), pygame.SRCALPHA)
                pygame.draw.circle(t_surf, (*self.color, alpha), (2,2), 2)
                surf.blit(t_surf, (self.trail[i][0]-2, self.trail[i][1]-2))

        cx, cy = int(self.x), int(self.y)
        angle_rad = math.radians(self.angle)
        cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)

        def rotate(ox, oy):
            rx = ox*cos_a - oy*sin_a + cx
            ry = ox*sin_a + oy*cos_a + cy
            return (int(rx), int(ry))

        bw, bh = self.BODY_W, self.BODY_H

        # Selection glow
        if self.selected:
            self.pulse = (self.pulse + 0.05) % (2*math.pi)
            glow_r = int(38 + 6*math.sin(self.pulse))
            draw_glow(surf, self.color, (cx, cy), glow_r, 50)

        # ── Wheels (4 corners) ──
        wheel_positions = [
            (-bw//2 + 4,  -bh//2 - 3),
            ( bw//2 - 4,  -bh//2 - 3),
            (-bw//2 + 4,   bh//2 + 3),
            ( bw//2 - 4,   bh//2 + 3),
        ]
        ww, wh = self.WHEEL_W, self.WHEEL_H
        for (wx, wy) in wheel_positions:
            # Draw tire as rotated rect
            corners = [
                rotate(wx - ww//2, wy - wh//2),
                rotate(wx + ww//2, wy - wh//2),
                rotate(wx + ww//2, wy + wh//2),
                rotate(wx - ww//2, wy + wh//2),
            ]
            pygame.draw.polygon(surf, (20,20,20), corners)
            pygame.draw.polygon(surf, (50,50,50), corners, 1)
            # Yellow rim
            center_w = rotate(wx, wy)
            pygame.draw.circle(surf, C_ACCENT2, center_w, self.WHEEL_R)
            pygame.draw.circle(surf, (30,30,30), center_w, self.WHEEL_R, 2)
            # Spoke lines (spin)
            for sp in range(3):
                sa = math.radians(self.wheel_spin + sp*120)
                sx1 = center_w[0] + int((self.WHEEL_R-1)*math.cos(sa))
                sy1 = center_w[1] + int((self.WHEEL_R-1)*math.sin(sa))
                sx2 = center_w[0] - int((self.WHEEL_R-1)*math.cos(sa))
                sy2 = center_w[1] - int((self.WHEEL_R-1)*math.sin(sa))
                pygame.draw.line(surf, (10,10,10), (sx1,sy1), (sx2,sy2), 1)

        # ── Body ──
        body_corners = [
            rotate(-bw//2,      -bh//2),
            rotate( bw//2,      -bh//2),
            rotate( bw//2,       bh//2),
            rotate(-bw//2,       bh//2),
        ]
        # Shadow
        shadow_corners = [(p[0]+3, p[1]+4) for p in body_corners]
        shadow_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.polygon(shadow_surf, (0,0,0,60), shadow_corners)
        surf.blit(shadow_surf, (0,0))

        # Main body
        pygame.draw.polygon(surf, self.color, body_corners)

        # Body highlight (lighter top strip)
        hi_color = tuple(min(255, c+60) for c in self.color)
        hi_corners = [
            rotate(-bw//2+3, -bh//2+2),
            rotate( bw//2-3, -bh//2+2),
            rotate( bw//2-3, -2),
            rotate(-bw//2+3, -2),
        ]
        pygame.draw.polygon(surf, hi_color, hi_corners)

        # Body border
        pygame.draw.polygon(surf, C_WHITE, body_corners, 2)

        # ── Windshield (front) ──
        ws_corners = [
            rotate(bw//2 - 12, -bh//2+3),
            rotate(bw//2 - 3,  -bh//2+3),
            rotate(bw//2 - 3,   bh//2-3),
            rotate(bw//2 - 12,  bh//2-3),
        ]
        pygame.draw.polygon(surf, (150,220,255,180), ws_corners)
        pygame.draw.polygon(surf, (200,240,255), ws_corners, 1)

        # ── Headlights ──
        for hy in [-bh//2+4, bh//2-4]:
            hl = rotate(bw//2 - 1, hy)
            pygame.draw.circle(surf, C_ACCENT2, hl, 3)

        # ── ID badge ──
        font_sm = pygame.font.SysFont("monospace", 9, bold=True)
        badge = font_sm.render(str(self.cid+1), True, (10,10,10))
        badge_r = badge.get_rect(center=(cx, cy))
        surf.blit(badge, badge_r)

    def update_trail(self):
        self.trail_timer += 1
        if self.trail_timer >= 3:
            self.trail_timer = 0
            self.trail.append((int(self.x), int(self.y)))
            if len(self.trail) > 30:
                self.trail.pop(0)

    def move_toward(self, tx, ty, ta, speed_mult=1.0):
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)

        if dist > 2:
            desired = math.degrees(math.atan2(dy, dx))
            self.angle = lerp_angle(self.angle, desired, 0.12)
            step = min(self.max_speed * speed_mult, dist)
            self.x += math.cos(math.radians(self.angle)) * step
            self.y += math.sin(math.radians(self.angle)) * step
            self.wheel_spin += step * 8
            self.update_trail()
        else:
            self.angle = lerp_angle(self.angle, ta, 0.1)

    def contains_point(self, px, py):
        dx = px - self.x
        dy = py - self.y
        return math.hypot(dx, dy) < 28


# ─── BUTTON CLASS ─────────────────────────────────────────────────────────────
class Button:
    def __init__(self, rect, label, sublabel="", icon="", color=C_ACCENT):
        self.rect     = pygame.Rect(rect)
        self.label    = label
        self.sublabel = sublabel
        self.icon     = icon
        self.color    = color
        self.hovered  = False
        self.active   = False
        self._pulse   = 0.0

    def draw(self, surf, fonts):
        self._pulse = (self._pulse + 0.04) % (2*math.pi)
        
        if self.active:
            glow_a = int(40 + 20*math.sin(self._pulse))
            draw_glow(surf, self.color, self.rect.center, 50, glow_a)
            bg = tuple(int(c*0.45) for c in self.color)
            bd = self.color
        elif self.hovered:
            bg = C_BTN_HOV
            bd = tuple(int(c*0.8) for c in self.color)
        else:
            bg = C_BTN_IDLE
            bd = C_PANEL_BD

        draw_rounded_rect(surf, bg, self.rect, 10, 2, bd)

        # Active shimmer
        if self.active:
            shimmer = pygame.Surface((self.rect.w, self.rect.h), pygame.SRCALPHA)
            shimmer_a = int(25 + 15*math.sin(self._pulse))
            pygame.draw.rect(shimmer, (*self.color, shimmer_a), shimmer.get_rect(), border_radius=10)
            surf.blit(shimmer, self.rect.topleft)

        # Icon
        iy = self.rect.y + 14
        if self.icon:
            icon_surf = fonts['icon'].render(self.icon, True, self.color if not self.active else C_WHITE)
            surf.blit(icon_surf, (self.rect.x + 14, iy))
            tx = self.rect.x + 42
        else:
            tx = self.rect.x + 14

        # Label
        col = C_WHITE if self.active else (C_TEXT if self.hovered else C_TEXT)
        lbl = fonts['btn'].render(self.label, True, col)
        surf.blit(lbl, (tx, iy))

        if self.sublabel:
            sub = fonts['sub'].render(self.sublabel, True, C_SUBTEXT if not self.active else (*self.color[:3],))
            surf.blit(sub, (tx, iy + 18))

    def check_hover(self, mpos):
        self.hovered = self.rect.collidepoint(mpos)

    def check_click(self, mpos):
        return self.rect.collidepoint(mpos)


# ─── MAIN APP ─────────────────────────────────────────────────────────────────
class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("ROBO-FLEET COMMANDER")
        self.clock  = pygame.time.Clock()

        self.fonts = {
            'title':  pygame.font.SysFont("monospace", 22, bold=True),
            'big':    pygame.font.SysFont("monospace", 16, bold=True),
            'btn':    pygame.font.SysFont("monospace", 12, bold=True),
            'sub':    pygame.font.SysFont("monospace", 10),
            'icon':   pygame.font.SysFont("monospace", 14, bold=True),
            'small':  pygame.font.SysFont("monospace", 10),
            'stat':   pygame.font.SysFont("monospace", 11),
        }

        # Spawn cars in a V formation
        spawn = [
            (ARENA_W//2 - 120, HEIGHT//2 - 80),
            (ARENA_W//2 + 120, HEIGHT//2 - 80),
            (ARENA_W//2,       HEIGHT//2),
            (ARENA_W//2 - 120, HEIGHT//2 + 80),
            (ARENA_W//2 + 120, HEIGHT//2 + 80),
        ]
        self.cars = [Car(i, spawn[i][0], spawn[i][1], CAR_COLORS[i]) for i in range(5)]
        self.selected = None

        # Keys held
        self.keys_held = set()

        # Mode: None, 'star', 'circle', 'follow'
        self.mode = None
        self.mode_t = 0.0   # animation timer for formations

        # For circle mode
        self.circle_center = (ARENA_W//2, HEIGHT//2)
        self.circle_radius = 180
        self.circle_offset_angles = [i * 72.0 for i in range(5)]

        # For star mode
        self.star_center = (ARENA_W//2, HEIGHT//2)

        # For follow mode: track mouse drag of selected car
        self.dragging = False
        self.drag_offset = (0,0)

        # Buttons
        bx = ARENA_W + 20
        bw2 = PANEL_W - 40
        self.buttons = {
            'star':   Button((bx, 240, bw2, 54), "STAR BURST", "All cars → star shape", "★", (255,200,0)),
            'circle': Button((bx, 310, bw2, 54), "ORBIT MODE", "All cars circle orbit", "◎", (0,200,255)),
            'follow': Button((bx, 380, bw2, 54), "FOLLOW LEAD", "Others follow selected", "➤", (180,100,255)),
            'reset':  Button((bx, 460, bw2, 44), "RESET FLEET", "Return to formation", "↺", (100,160,255)),
            'scatter':Button((bx, 520, bw2, 44), "SCATTER",     "Random positions", "⊹", (255,120,80)),
        }

        # Background grid surface (pre-render)
        self.grid_surf = self._make_grid()

        # Status log
        self.log = ["Fleet online. Select a car.", "Click car to select.", "Use WASD or arrow keys."]

        # time
        self.t = 0

    def _make_grid(self):
        s = pygame.Surface((ARENA_W, HEIGHT))
        s.fill(C_ARENA_BG)
        step = 40
        for x in range(0, ARENA_W, step):
            pygame.draw.line(s, C_GRID, (x,0), (x,HEIGHT), 1)
        for y in range(0, HEIGHT, step):
            pygame.draw.line(s, C_GRID, (0,y), (ARENA_W,y), 1)
        # Center crosshair
        cx, cy = ARENA_W//2, HEIGHT//2
        pygame.draw.line(s, (30,40,65), (cx-60,cy), (cx+60,cy), 1)
        pygame.draw.line(s, (30,40,65), (cx,cy-60), (cx,cy+60), 1)
        pygame.draw.circle(s, (25,35,60), (cx,cy), 80, 1)
        pygame.draw.circle(s, (22,30,52), (cx,cy), 160, 1)
        return s

    def add_log(self, msg):
        self.log.append(msg)
        if len(self.log) > 6:
            self.log.pop(0)

    def handle_events(self):
        mpos = pygame.mouse.get_pos()
        for btn in self.buttons.values():
            btn.check_hover(mpos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if event.type == pygame.KEYDOWN:
                self.keys_held.add(event.key)
                if event.key == pygame.K_ESCAPE:
                    self.selected = None
                    for c in self.cars: c.selected = False

            if event.type == pygame.KEYUP:
                self.keys_held.discard(event.key)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos

                # Panel buttons
                for name, btn in self.buttons.items():
                    if btn.check_click((mx,my)):
                        self._handle_button(name)
                        break
                else:
                    # Arena click
                    if mx < ARENA_W:
                        clicked_car = None
                        for car in self.cars:
                            if car.contains_point(mx, my):
                                clicked_car = car
                                break
                        if clicked_car:
                            # Select this car
                            for c in self.cars: c.selected = False
                            clicked_car.selected = True
                            self.selected = clicked_car.cid
                            self.dragging = True
                            self.drag_offset = (clicked_car.x - mx, clicked_car.y - my)
                            self.add_log(f"Selected: {clicked_car.name}")
                        else:
                            # Deselect
                            if self.mode is None:
                                for c in self.cars: c.selected = False
                                self.selected = None

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.dragging = False

            if event.type == pygame.MOUSEMOTION:
                if self.dragging and self.selected is not None:
                    mx, my = event.pos
                    if mx < ARENA_W:
                        car = self.cars[self.selected]
                        nx = mx + self.drag_offset[0]
                        ny = my + self.drag_offset[1]
                        car.x = max(30, min(ARENA_W-30, nx))
                        car.y = max(30, min(HEIGHT-30, ny))
                        car.target_x = car.x
                        car.target_y = car.y
                        car.update_trail()

    def _handle_button(self, name):
        if name == 'star':
            self.mode = 'star'
            self.mode_t = 0.0
            self._set_star_targets()
            for b in self.buttons.values(): b.active = False
            self.buttons['star'].active = True
            self.add_log("Star burst formation activated!")

        elif name == 'circle':
            self.mode = 'circle'
            self.mode_t = 0.0
            for b in self.buttons.values(): b.active = False
            self.buttons['circle'].active = True
            self.add_log("Orbit mode activated!")

        elif name == 'follow':
            if self.selected is None:
                self.add_log("Select a leader car first!")
                return
            self.mode = 'follow'
            for b in self.buttons.values(): b.active = False
            self.buttons['follow'].active = True
            self.add_log(f"{self.cars[self.selected].name} is leading!")

        elif name == 'reset':
            self.mode = None
            for b in self.buttons.values(): b.active = False
            self._reset_formation()
            self.add_log("Fleet reset to V-formation.")

        elif name == 'scatter':
            self.mode = None
            for b in self.buttons.values(): b.active = False
            import random
            for car in self.cars:
                car.target_x = random.randint(60, ARENA_W-60)
                car.target_y = random.randint(60, HEIGHT-60)
                car.in_formation = False
            self.add_log("Fleet scattered!")

    def _set_star_targets(self):
        cx, cy = ARENA_W//2, HEIGHT//2
        R = 200
        # 5-pointed star tip angles
        for i, car in enumerate(self.cars):
            a = math.radians(-90 + i*72)
            car.target_x = cx + R*math.cos(a)
            car.target_y = cy + R*math.sin(a)
            car.formation_target = (car.target_x, car.target_y)
            car.formation_angle  = math.degrees(a) + 90

    def _reset_formation(self):
        positions = [
            (ARENA_W//2 - 120, HEIGHT//2 - 80),
            (ARENA_W//2 + 120, HEIGHT//2 - 80),
            (ARENA_W//2,       HEIGHT//2),
            (ARENA_W//2 - 120, HEIGHT//2 + 80),
            (ARENA_W//2 + 120, HEIGHT//2 + 80),
        ]
        for i, car in enumerate(self.cars):
            car.target_x, car.target_y = positions[i]
            car.formation_target = positions[i]

    def handle_keyboard(self):
        if self.selected is None: return
        if self.mode == 'follow': return   # manual control overrides follow
        car = self.cars[self.selected]
        spd = 3.5
        turn = 3.5

        moved = False
        if pygame.K_LEFT in self.keys_held or pygame.K_a in self.keys_held:
            car.angle -= turn
            moved = True
        if pygame.K_RIGHT in self.keys_held or pygame.K_d in self.keys_held:
            car.angle += turn
            moved = True
        if pygame.K_UP in self.keys_held or pygame.K_w in self.keys_held:
            car.x += math.cos(math.radians(car.angle)) * spd
            car.y += math.sin(math.radians(car.angle)) * spd
            car.x = max(30, min(ARENA_W-30, car.x))
            car.y = max(30, min(HEIGHT-30,  car.y))
            car.wheel_spin += spd*8
            moved = True
        if pygame.K_DOWN in self.keys_held or pygame.K_s in self.keys_held:
            car.x -= math.cos(math.radians(car.angle)) * spd * 0.6
            car.y -= math.sin(math.radians(car.angle)) * spd * 0.6
            car.x = max(30, min(ARENA_W-30, car.x))
            car.y = max(30, min(HEIGHT-30,  car.y))
            moved = True
        if moved:
            car.update_trail()

    def update(self):
        self.t += 1
        self.handle_keyboard()

        if self.mode == 'star':
            for car in self.cars:
                car.move_toward(car.formation_target[0], car.formation_target[1],
                                car.formation_angle, 1.0)

        elif self.mode == 'circle':
            cx, cy = ARENA_W//2, HEIGHT//2
            for i, car in enumerate(self.cars):
                self.circle_offset_angles[i] = (self.circle_offset_angles[i] + 0.6) % 360
                a = math.radians(self.circle_offset_angles[i])
                tx = cx + self.circle_radius * math.cos(a)
                ty = cy + self.circle_radius * math.sin(a)
                ta = math.degrees(a) + 90
                car.move_toward(tx, ty, ta, 1.0)

        elif self.mode == 'follow':
            if self.selected is not None:
                leader = self.cars[self.selected]
                for i, car in enumerate(self.cars):
                    if i == self.selected: continue
                    # Follow leader with spacing
                    angle_to_leader = math.atan2(
                        leader.y - car.y, leader.x - car.x)
                    dist = math.hypot(leader.x - car.x, leader.y - car.y)
                    offset = (i+1) * 55
                    tx = leader.x - math.cos(angle_to_leader) * offset
                    ty = leader.y - math.sin(angle_to_leader) * offset
                    car.move_toward(tx, ty, math.degrees(angle_to_leader), 0.8)
                # Allow keyboard for leader
                self.handle_keyboard()

    def draw_arena(self):
        self.screen.blit(self.grid_surf, (0,0))

        # Boundary glow
        pygame.draw.rect(self.screen, (30,45,80), (0,0,ARENA_W,HEIGHT), 2)

        # Draw cars (non-selected first)
        for car in self.cars:
            if not car.selected:
                car.draw(self.screen)
        for car in self.cars:
            if car.selected:
                car.draw(self.screen)

        # Mode overlay indicator
        if self.mode:
            mode_names = {'star':'★ STAR BURST', 'circle':'◎ ORBIT MODE', 'follow':'➤ FOLLOW LEAD'}
            m_surf = self.fonts['big'].render(mode_names.get(self.mode,''), True, C_ACCENT)
            mx = ARENA_W//2 - m_surf.get_width()//2
            # semi-transparent pill
            pill = pygame.Surface((m_surf.get_width()+28, 30), pygame.SRCALPHA)
            pygame.draw.rect(pill, (0,200,160,50), pill.get_rect(), border_radius=8)
            self.screen.blit(pill, (mx-14, 12))
            self.screen.blit(m_surf, (mx, 16))

    def draw_panel(self):
        px = ARENA_W
        panel_rect = pygame.Rect(px, 0, PANEL_W, HEIGHT)
        pygame.draw.rect(self.screen, C_PANEL, panel_rect)
        pygame.draw.line(self.screen, C_PANEL_BD, (px,0), (px,HEIGHT), 2)

        # ── Title ──
        title1 = self.fonts['title'].render("ROBO-FLEET", True, C_ACCENT)
        title2 = self.fonts['title'].render("COMMANDER", True, C_WHITE)
        self.screen.blit(title1, (px+18, 18))
        self.screen.blit(title2, (px+18, 42))

        # Separator
        pygame.draw.line(self.screen, C_PANEL_BD, (px+15, 74), (px+PANEL_W-15, 74), 1)

        # ── Car status ──
        sy = 85
        lbl = self.fonts['btn'].render("FLEET STATUS", True, C_SUBTEXT)
        self.screen.blit(lbl, (px+18, sy)); sy += 20

        for car in self.cars:
            is_sel = (self.selected == car.cid)
            rect = pygame.Rect(px+12, sy, PANEL_W-24, 22)
            bg = (30,42,72) if is_sel else (20,26,45)
            draw_rounded_rect(self.screen, bg, rect, 6)
            if is_sel:
                pygame.draw.rect(self.screen, car.color, (px+12, sy+4, 3, 14), border_radius=2)

            dot_r = pygame.Rect(px+20, sy+6, 10, 10)
            pygame.draw.ellipse(self.screen, car.color, dot_r)

            n = self.fonts['stat'].render(car.name, True, C_WHITE if is_sel else C_TEXT)
            self.screen.blit(n, (px+36, sy+5))

            pos_s = self.fonts['small'].render(f"{int(car.x)},{int(car.y)}", True, C_SUBTEXT)
            self.screen.blit(pos_s, (px+130, sy+6))

            sy += 26

        # Separator
        pygame.draw.line(self.screen, C_PANEL_BD, (px+15, sy+6), (px+PANEL_W-15, sy+6), 1)
        sy += 16

        # ── Mode label ──
        lbl2 = self.fonts['btn'].render("FORMATIONS", True, C_SUBTEXT)
        self.screen.blit(lbl2, (px+18, sy)); sy += 18

        # ── Buttons ──
        for btn in self.buttons.values():
            btn.draw(self.screen, self.fonts)

        # Separator
        pygame.draw.line(self.screen, C_PANEL_BD, (px+15, 580), (px+PANEL_W-15, 580), 1)

        # ── Controls help ──
        help_y = 590
        hdr = self.fonts['btn'].render("CONTROLS", True, C_SUBTEXT)
        self.screen.blit(hdr, (px+18, help_y)); help_y += 18
        helps = [
            ("Click Car", "Select"),
            ("WASD / ←↑↓→", "Drive selected"),
            ("Drag Car", "Reposition"),
            ("ESC", "Deselect"),
        ]
        for k, v in helps:
            k_s = self.fonts['small'].render(k, True, C_ACCENT)
            v_s = self.fonts['small'].render(v, True, C_TEXT)
            self.screen.blit(k_s, (px+18, help_y))
            self.screen.blit(v_s, (px+140, help_y))
            help_y += 15

        # ── Log ──
        pygame.draw.line(self.screen, C_PANEL_BD, (px+15, help_y+5), (px+PANEL_W-15, help_y+5), 1)
        help_y += 14
        log_lbl = self.fonts['btn'].render("SYSTEM LOG", True, C_SUBTEXT)
        self.screen.blit(log_lbl, (px+18, help_y)); help_y += 16
        for msg in self.log[-5:]:
            col = C_ACCENT if "activated" in msg or "online" in msg else C_TEXT
            words = msg
            if len(words) > 28: words = words[:25]+"..."
            m = self.fonts['small'].render(words, True, col)
            self.screen.blit(m, (px+18, help_y))
            help_y += 14

        # ── Selected car mini-panel ──
        if self.selected is not None:
            car = self.cars[self.selected]
            mini_y = HEIGHT - 90
            mini_rect = pygame.Rect(px+12, mini_y, PANEL_W-24, 78)
            draw_rounded_rect(self.screen, (20,28,50), mini_rect, 10, 2, car.color)
            sl = self.fonts['btn'].render("SELECTED", True, car.color)
            self.screen.blit(sl, (px+20, mini_y+8))
            sn = self.fonts['big'].render(car.name, True, C_WHITE)
            self.screen.blit(sn, (px+20, mini_y+24))
            pos_inf = self.fonts['stat'].render(f"X:{int(car.x)}  Y:{int(car.y)}  A:{int(car.angle)%360}°", True, C_SUBTEXT)
            self.screen.blit(pos_inf, (px+20, mini_y+46))
            # color swatch
            pygame.draw.rect(self.screen, car.color, (px+PANEL_W-36, mini_y+10, 20, 20), border_radius=4)

    def run(self):
        while True:
            self.handle_events()
            self.update()
            self.screen.fill(C_BG)
            self.draw_arena()
            self.draw_panel()
            pygame.display.flip()
            self.clock.tick(FPS)


if __name__ == "__main__":
    App().run()
