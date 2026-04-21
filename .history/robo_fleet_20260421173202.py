"""
ROBO-FLEET  –  3D 2-Wheel Cars  |  Star / Circle / Follow / Reset
Install : pip install pygame-ce   (or pygame>=2.0)
Run     : python robo_fleet.py
"""

import pygame, math, sys, random

# ══════════════════════════════════════════════════════════════════
#  WINDOW & LAYOUT
# ══════════════════════════════════════════════════════════════════
SW, SH   = 1280, 800
PANEL_W  = 220
ARENA_X  = PANEL_W          # arena starts after left panel
ARENA_W  = SW - PANEL_W
FPS      = 60

# ══════════════════════════════════════════════════════════════════
#  PALETTE
# ══════════════════════════════════════════════════════════════════
BG          = (8,  10, 18)
PANEL_BG    = (12, 15, 26)
PANEL_LINE  = (30, 38, 65)
GRID_COL    = (18, 23, 40)
ACCENT      = (0,  210, 170)
WHITE       = (255, 255, 255)
GREY        = (80,  95, 130)
TEXT_COL    = (190, 205, 235)
SUB_COL     = (80,  100, 145)

CAR_COLS = [
    (0,   200, 255),   # 0 cyan
    (255,  70, 110),   # 1 rose
    (100, 255,  80),   # 2 lime
    (255, 185,   0),   # 3 amber
    (200,  90, 255),   # 4 violet
]
CAR_NAMES = ["ALPHA","BETA","GAMMA","DELTA","EPSILON"]

# ══════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════
def lerp(a, b, t):   return a + (b - a) * t
def lerp_a(a, b, t):
    d = ((b - a) + 360) % 360
    if d > 180: d -= 360
    return a + d * t

def rot(ox, oy, cx, cy, ang):
    c, s = math.cos(ang), math.sin(ang)
    return cx + ox*c - oy*s,  cy + ox*s + oy*c

def rrect(surf, col, rect, r=10, bw=0, bc=None):
    pygame.draw.rect(surf, col, rect, border_radius=r)
    if bw and bc:
        pygame.draw.rect(surf, bc, rect, bw, border_radius=r)

# ══════════════════════════════════════════════════════════════════
#  3-D CAR  (top-down isometric illusion, 2 wheels only)
# ══════════════════════════════════════════════════════════════════
class Car:
    BL, BH   = 52, 24     # body length, half-height  (full height = 2*BH)
    SHADOW_R = 32

    def __init__(self, cid, x, y, col):
        self.cid   = cid
        self.col   = col
        self.name  = CAR_NAMES[cid]
        self.x     = float(x)
        self.y     = float(y)
        self.ang   = 0.0          # radians
        self.tx    = float(x)
        self.ty    = float(y)
        self.tang  = 0.0
        self.sel   = False
        self.trail : list[tuple] = []
        self._t    = 0
        self.spin  = 0.0          # wheel rotation for animation
        self.pulse = 0.0

    # ── movement ──────────────────────────────────────────────────
    def move_to(self, tx, ty, ta, spd=3.8):
        dx, dy = tx - self.x,  ty - self.y
        dist   = math.hypot(dx, dy)
        if dist > 0.5:
            wanted = math.atan2(dy, dx)          # exact direction to target
            # move straight toward target (no turning delay on position)
            step = min(spd, dist)
            self.x += (dx / dist) * step
            self.y += (dy / dist) * step
            # visually rotate car toward movement direction (cosmetic lerp)
            self.ang = math.radians(lerp_a(math.degrees(self.ang),
                                           math.degrees(wanted), 0.18))
            self.spin += step * 10
            self._add_trail()
        else:
            self.ang = math.radians(lerp_a(math.degrees(self.ang),
                                           math.degrees(ta), 0.1))

    def drive(self, fwd, turn, spd=3.5):
        self.ang += math.radians(turn)
        if fwd:
            nx = self.x + math.cos(self.ang)*spd*fwd
            ny = self.y + math.sin(self.ang)*spd*fwd
            self.x = max(ARENA_X+30, min(SW-30, nx))
            self.y = max(30,         min(SH-30, ny))
            self.spin += abs(spd*fwd)*10
            self._add_trail()

    def _add_trail(self):
        self._t += 1
        if self._t >= 3:
            self._t = 0
            self.trail.append((int(self.x), int(self.y)))
            if len(self.trail) > 35: self.trail.pop(0)

    def hit(self, mx, my):
        return math.hypot(mx-self.x, my-self.y) < 30

    # ── draw ──────────────────────────────────────────────────────
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        a = self.ang

        # Trail
        for i,pt in enumerate(self.trail):
            al = int(160 * i / max(1,len(self.trail)))
            s = pygame.Surface((6,6), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.col, al), (3,3), 3)
            surf.blit(s, (pt[0]-3, pt[1]-3))

        # Selection glow
        if self.sel:
            self.pulse = (self.pulse+0.06) % (2*math.pi)
            gr = int(42+7*math.sin(self.pulse))
            gs = pygame.Surface((gr*2, gr*2), pygame.SRCALPHA)
            for ri in range(4):
                r2 = gr-ri*8
                if r2>0:
                    pygame.draw.circle(gs,(*self.col, max(0,55-ri*12)),(gr,gr),r2)
            surf.blit(gs, (cx-gr, cy-gr))

        # ── ground shadow (ellipse for 3D feel) ───────────────────
        sh = pygame.Surface((self.SHADOW_R*2+10, 18), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0,0,0,70), sh.get_rect())
        surf.blit(sh, (cx-self.SHADOW_R-5, cy+14))

        # ── isometric offset: draw body slightly UP, wheels at bottom ──
        ISO = 6   # vertical lift for 3D illusion

        BL, BH = self.BL, self.BH

        # ── body – two layers for 3D thickness ────────────────────
        # bottom face (darker, shifted down)
        THICK = 8
        def body_poly(offset_y):
            pts = [(-BL//2, -BH), (BL//2, -BH), (BL//2, BH), (-BL//2, BH)]
            return [rot(px, py-ISO+offset_y, cx, cy, a) for px,py in pts]

        bot_col = tuple(max(0, c-70) for c in self.col)
        pygame.draw.polygon(surf, bot_col, body_poly(THICK))

        # side face left
        top_l  = body_poly(0)
        bot_l  = body_poly(THICK)
        side_l = [top_l[3], top_l[2], bot_l[2], bot_l[3]]
        side_col = tuple(max(0, c-40) for c in self.col)
        pygame.draw.polygon(surf, side_col, side_l)

        # top face
        top_pts = body_poly(0)
        pygame.draw.polygon(surf, self.col, top_pts)

        # highlight stripe on top
        hi = tuple(min(255, c+60) for c in self.col)
        hi_pts = [rot(-BL//2+4, -BH+3-ISO,  cx,cy,a),
                  rot( BL//2-4, -BH+3-ISO,  cx,cy,a),
                  rot( BL//2-4, -2-ISO,      cx,cy,a),
                  rot(-BL//2+4, -2-ISO,      cx,cy,a)]
        pygame.draw.polygon(surf, hi, hi_pts)

        # windshield (front quarter)
        ws_col = (160, 230, 255)
        ws_pts = [rot(BL//2-14, -BH+3-ISO, cx,cy,a),
                  rot(BL//2-3,  -BH+3-ISO, cx,cy,a),
                  rot(BL//2-3,   BH-3-ISO, cx,cy,a),
                  rot(BL//2-14,  BH-3-ISO, cx,cy,a)]
        pygame.draw.polygon(surf, ws_col, ws_pts)

        # headlights
        for hy in [-BH+5, BH-5]:
            hl = rot(BL//2-1, hy-ISO, cx,cy,a)
            pygame.draw.circle(surf, (255,240,140), (int(hl[0]),int(hl[1])), 3)

        # body border
        pygame.draw.polygon(surf, WHITE, top_pts, 1)

        # ── 2 WHEELS only  (left & right, centered on body) ───────
        WW, WH = 16, 10     # wheel width, half-height
        WOFF_X = 0          # longitudinal offset
        WOFF_Y = BH + 4     # lateral distance from centre

        for side in [-1, 1]:
            wx = WOFF_X
            wy = side * WOFF_Y

            # tyre (3D box)
            def wpoly(ox, oy, dz):
                pts3 = [(wx+ox, wy+oy)]
                return rot(wx+ox, wy+oy - ISO, cx, cy, a)

            w_thick = 6
            # bottom tyre face
            def wtyre(dy):
                pts = [(-WW//2,-WH),(WW//2,-WH),(WW//2,WH),(-WW//2,WH)]
                return [rot(wx+px, wy+py-ISO+dy, cx,cy,a) for px,py in pts]

            tyre_dark = (15,15,15)
            tyre_mid  = (35,35,35)
            pygame.draw.polygon(surf, tyre_dark, wtyre(w_thick))
            # side face
            t0 = wtyre(0); t1 = wtyre(w_thick)
            pygame.draw.polygon(surf, tyre_mid, [t0[3],t0[2],t1[2],t1[3]])
            # top tyre face
            pygame.draw.polygon(surf, (25,25,25), wtyre(0))
            pygame.draw.polygon(surf, (55,55,55), wtyre(0), 1)

            # rim (yellow disc on top face)
            rim_c = rot(wx, wy-ISO, cx,cy,a)
            pygame.draw.circle(surf, (255,200,0), (int(rim_c[0]),int(rim_c[1])), 5)
            pygame.draw.circle(surf, (30,30,30),  (int(rim_c[0]),int(rim_c[1])), 5, 1)
            # spoke
            for sp in range(3):
                sa = math.radians(self.spin + sp*120)
                sx1 = rim_c[0]+int(4*math.cos(sa)); sy1 = rim_c[1]+int(4*math.sin(sa))
                sx2 = rim_c[0]-int(4*math.cos(sa)); sy2 = rim_c[1]-int(4*math.sin(sa))
                pygame.draw.line(surf,(10,10,10),(int(sx1),int(sy1)),(int(sx2),int(sy2)),1)

        # ID
        fnt = pygame.font.SysFont("monospace", 9, bold=True)
        badge = fnt.render(str(self.cid+1), True, (10,10,10))
        surf.blit(badge, badge.get_rect(center=(cx, int(cy-ISO))))


# ══════════════════════════════════════════════════════════════════
#  BUTTON
# ══════════════════════════════════════════════════════════════════
class Btn:
    def __init__(self, rect, label, icon, col=ACCENT):
        self.r    = pygame.Rect(rect)
        self.lbl  = label
        self.icon = icon
        self.col  = col
        self.hot  = False
        self.act  = False
        self._p   = 0.0

    def draw(self, surf, fnt, sub_fnt):
        self._p = (self._p+0.05)%(2*math.pi)
        if self.act:
            gc = pygame.Surface((self.r.w+20,self.r.h+20), pygame.SRCALPHA)
            ga = int(35+15*math.sin(self._p))
            pygame.draw.rect(gc,(*self.col,ga),gc.get_rect(),border_radius=12)
            surf.blit(gc,(self.r.x-10,self.r.y-10))
            bg  = tuple(int(c*0.35) for c in self.col)
            bdr = self.col
        elif self.hot:
            bg, bdr = (28,36,62), tuple(int(c*0.75) for c in self.col)
        else:
            bg, bdr = (18,24,44), PANEL_LINE

        rrect(surf, bg, self.r, 10, 2, bdr)

        # icon
        ic = sub_fnt.render(self.icon, True, self.col if not self.act else WHITE)
        surf.blit(ic, (self.r.x+14, self.r.y+self.r.h//2-ic.get_height()//2))
        # label
        tx = sub_fnt.render(self.lbl, True, WHITE if self.act else TEXT_COL)
        surf.blit(tx, (self.r.x+42, self.r.y+self.r.h//2-tx.get_height()//2))

    def hover(self, mp): self.hot = self.r.collidepoint(mp)
    def clicked(self, mp): return self.r.collidepoint(mp)


# ══════════════════════════════════════════════════════════════════
#  MAIN APP
# ══════════════════════════════════════════════════════════════════
class App:
    def __init__(self):
        pygame.init()
        self.scr   = pygame.display.set_mode((SW, SH))
        pygame.display.set_caption("ROBO-FLEET  •  3D Commander")
        self.clk   = pygame.time.Clock()
        self.fnt   = {
            'title': pygame.font.SysFont("monospace", 18, bold=True),
            'btn':   pygame.font.SysFont("monospace", 12, bold=True),
            'sub':   pygame.font.SysFont("monospace", 11),
            'tiny':  pygame.font.SysFont("monospace",  9),
        }

        # ── cars spawned in circle ─────────────────────────────────
        self.cars   = self._spawn_circle()
        self.sel    = None     # selected car index
        self.drag   = False
        self.drag_off = (0,0)

        # ── mode ──────────────────────────────────────────────────
        self.mode   = None     # None | 'star' | 'circle' | 'follow'
        self.circ_angles = [i*72.0 for i in range(5)]   # per-car orbit angle

        # ── formation targets (precomputed when mode starts) ──────
        self.targets = [(c.x,c.y,c.ang) for c in self.cars]

        # ── buttons (LEFT PANEL) ──────────────────────────────────
        bx, bw, bh = 14, PANEL_W-28, 52
        self.btns = {
            'star':   Btn((bx, 180, bw, bh), "STAR",    "★", (255,200,0)),
            'circle': Btn((bx, 244, bw, bh), "ORBIT",   "◎", (0,200,255)),
            'follow': Btn((bx, 308, bw, bh), "FOLLOW",  "➤", (180,100,255)),
            'reset':  Btn((bx, 390, bw, bh), "RESET",   "↺", (100,180,255)),
        }

        # ── pre-render grid ───────────────────────────────────────
        self.grid = self._make_grid()

        self.keys = set()

    # ── spawn / reset  in circle ──────────────────────────────────
    def _spawn_circle(self, existing=None):
        cx, cy, R = SW//2+PANEL_W//2, SH//2, 180
        cars = []
        for i in range(5):
            a = math.radians(-90 + i*72)
            x = cx + R*math.cos(a)
            y = cy + R*math.sin(a)
            if existing:
                existing[i].tx = x; existing[i].ty = y
                existing[i].tang = a
            else:
                cars.append(Car(i, x, y, CAR_COLS[i]))
        return cars if not existing else existing

    def _make_grid(self):
        s = pygame.Surface((ARENA_W, SH))
        s.fill((10,13,22))
        for x in range(0,ARENA_W,45):
            pygame.draw.line(s,GRID_COL,(x,0),(x,SH))
        for y in range(0,SH,45):
            pygame.draw.line(s,GRID_COL,(0,y),(ARENA_W,y))
        # subtle dot crossings
        for x in range(0,ARENA_W,45):
            for y in range(0,SH,45):
                pygame.draw.circle(s,(28,35,60),(x,y),1)
        return s

    # ── star targets  (PERFECT 5-point star tips) ─────────────────
    def _star_targets(self):
        cx = SW//2 + PANEL_W//2
        cy = SH//2
        R  = 220
        # outer tips of 5-point star, starting from top (-90°)
        targets = []
        for i in range(5):
            a = math.radians(-90 + i*72)
            targets.append((cx+R*math.cos(a), cy+R*math.sin(a), a))
        return targets

    # ── events ────────────────────────────────────────────────────
    def events(self):
        mp = pygame.mouse.get_pos()
        for b in self.btns.values(): b.hover(mp)

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()

            if ev.type == pygame.KEYDOWN:
                self.keys.add(ev.key)
                if ev.key == pygame.K_ESCAPE:
                    self.sel = None
                    for c in self.cars: c.sel=False

            if ev.type == pygame.KEYUP:
                self.keys.discard(ev.key)

            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button==1:
                mx,my = ev.pos
                # panel buttons
                hit_btn = False
                for name,b in self.btns.items():
                    if b.clicked((mx,my)):
                        self._activate(name); hit_btn=True; break
                if not hit_btn and mx > PANEL_W:
                    # car selection
                    clicked = None
                    for c in self.cars:
                        if c.hit(mx,my): clicked=c; break
                    if clicked:
                        for c in self.cars: c.sel=False
                        clicked.sel=True; self.sel=clicked.cid
                        self.drag=True
                        self.drag_off=(clicked.x-mx, clicked.y-my)
                    else:
                        for c in self.cars: c.sel=False
                        self.sel=None

            if ev.type == pygame.MOUSEBUTTONUP and ev.button==1:
                self.drag=False

            if ev.type == pygame.MOUSEMOTION and self.drag and self.sel is not None:
                mx,my=ev.pos
                if mx>PANEL_W:
                    c=self.cars[self.sel]
                    c.x=max(PANEL_W+30,min(SW-30,mx+self.drag_off[0]))
                    c.y=max(30,min(SH-30,my+self.drag_off[1]))
                    c._add_trail()

    def _activate(self, name):
        # always reset all buttons first, then re-activate — allows infinite re-clicks
        for b in self.btns.values(): b.act = False

        if name == 'star':
            self.btns['star'].act = True
            self.mode = None
            self.targets = self._star_targets()
            # force re-trigger: temporarily offset each car 5px from its tip
            for i, c in enumerate(self.cars):
                tx, ty, _ = self.targets[i]
                dx, dy = c.x - tx, c.y - ty
                dist = math.hypot(dx, dy)
                if dist < 5:
                    # push radially outward from center
                    cx0 = SW//2 + PANEL_W//2
                    cy0 = SH//2
                    ox, oy = tx - cx0, ty - cy0
                    n = math.hypot(ox, oy)
                    c.x = tx + (ox/n)*6
                    c.y = ty + (oy/n)*6
            self.mode = 'star'

        elif name == 'circle':
            self.btns['circle'].act = True
            self.circ_angles = [i * 72.0 for i in range(5)]   # restart orbit from clean positions
            self.mode = 'circle'

        elif name == 'follow':
            self.btns['follow'].act = True
            if self.sel is None:
                self.sel = 0
                self.cars[0].sel = True
            self.mode = 'follow'

        elif name == 'reset':
            self.mode = None
            self._spawn_circle(self.cars)   # set .tx/.ty/.tang on each car
            self.mode = 'reset_move'        # no button stays lit for reset

    # ── keyboard drive ────────────────────────────────────────────
    def _keyboard(self):
        if self.sel is None: return
        c = self.cars[self.sel]
        fwd = turn = 0
        if pygame.K_w in self.keys or pygame.K_UP    in self.keys: fwd  =  1
        if pygame.K_s in self.keys or pygame.K_DOWN  in self.keys: fwd  = -0.5
        if pygame.K_a in self.keys or pygame.K_LEFT  in self.keys: turn = -3.5
        if pygame.K_d in self.keys or pygame.K_RIGHT in self.keys: turn =  3.5
        c.drive(fwd, turn)

    # ── update ────────────────────────────────────────────────────
    def update(self):
        self._keyboard()

        if self.mode == 'star':
            for i,c in enumerate(self.cars):
                tx,ty,ta = self.targets[i]
                c.move_to(tx,ty,ta)

        elif self.mode == 'circle':
            cx = SW//2+PANEL_W//2; cy=SH//2; R=200
            for i,c in enumerate(self.cars):
                self.circ_angles[i]=(self.circ_angles[i]+0.55)%360
                a=math.radians(self.circ_angles[i])
                c.move_to(cx+R*math.cos(a), cy+R*math.sin(a), a)

        elif self.mode == 'follow':
            if self.sel is not None:
                self._keyboard()
                leader=self.cars[self.sel]
                for i,c in enumerate(self.cars):
                    if i==self.sel: continue
                    # each follower chases the one ahead
                    rank = (i - self.sel) % 5
                    chain_target = self.cars[(self.sel + rank - 1) % 5]
                    dx=chain_target.x-c.x; dy=chain_target.y-c.y
                    dist=math.hypot(dx,dy)
                    gap=58
                    if dist > gap:
                        ta=math.atan2(dy,dx)
                        tx=chain_target.x-math.cos(ta)*gap
                        ty=chain_target.y-math.sin(ta)*gap
                        c.move_to(tx,ty,ta, spd=3.0)

        elif self.mode == 'reset_move':
            done=True
            for c in self.cars:
                dx=c.tx-c.x; dy=c.ty-c.y
                if math.hypot(dx,dy)>3:
                    c.move_to(c.tx, c.ty, c.tang)
                    done=False
            if done: self.mode=None

    # ── draw ──────────────────────────────────────────────────────
    def draw(self):
        self.scr.fill(BG)

        # arena
        self.scr.blit(self.grid, (PANEL_W, 0))
        pygame.draw.line(self.scr, PANEL_LINE, (PANEL_W,0),(PANEL_W,SH),2)

        # mode label top of arena
        if self.mode and self.mode!='reset_move':
            labels={'star':'★  STAR BURST','circle':'◎  ORBIT MODE','follow':'➤  FOLLOW MODE'}
            lbl=self.fnt['btn'].render(labels.get(self.mode,''), True, ACCENT)
            self.scr.blit(lbl, (SW//2+PANEL_W//2-lbl.get_width()//2, 14))

        # cars (non-selected first)
        for c in self.cars:
            if not c.sel: c.draw(self.scr)
        for c in self.cars:
            if c.sel:     c.draw(self.scr)

        self._draw_panel()
        pygame.display.flip()

    def _draw_panel(self):
        s = self.scr
        # panel bg
        pygame.draw.rect(s, PANEL_BG, (0,0,PANEL_W,SH))
        pygame.draw.line(s, PANEL_LINE,(0,0),(PANEL_W,0),1)

        # logo
        t1=self.fnt['title'].render("ROBO",  True, ACCENT)
        t2=self.fnt['title'].render("FLEET", True, WHITE)
        s.blit(t1,(16,18)); s.blit(t2,(16,40))
        pygame.draw.line(s,PANEL_LINE,(14,70),(PANEL_W-14,70),1)

        # fleet dots
        dy=82
        lbl=self.fnt['tiny'].render("FLEET", True, SUB_COL)
        s.blit(lbl,(16,dy)); dy+=18
        for c in self.cars:
            is_s=(self.sel==c.cid)
            bg=(28,38,65) if is_s else (16,21,38)
            rrect(s,bg,(14,dy,PANEL_W-28,22),6)
            if is_s:
                pygame.draw.rect(s,c.col,(14,dy+5,3,12),border_radius=2)
            pygame.draw.circle(s,c.col,(28,dy+11),5)
            nm=self.fnt['tiny'].render(c.name, True, WHITE if is_s else TEXT_COL)
            s.blit(nm,(38,dy+6))
            dy+=26

        pygame.draw.line(s,PANEL_LINE,(14,dy+4),(PANEL_W-14,dy+4),1)

        # buttons
        for b in self.btns.values():
            b.draw(s,self.fnt['btn'],self.fnt['btn'])

        # controls hint
        pygame.draw.line(s,PANEL_LINE,(14,470),(PANEL_W-14,470),1)
        hy=478
        hints=[("WASD/↑↓←→","Drive"),("Click","Select"),("Drag","Move")]
        for k,v in hints:
            ks=self.fnt['tiny'].render(k,True,ACCENT)
            vs=self.fnt['tiny'].render(v,True,SUB_COL)
            s.blit(ks,(16,hy)); s.blit(vs,(130,hy)); hy+=16

        # selected car highlight at bottom of panel
        if self.sel is not None:
            c=self.cars[self.sel]
            rrect(s,(18,26,50),(14,SH-70,PANEL_W-28,56),10,2,c.col)
            nm=self.fnt['btn'].render(c.name, True, c.col)
            s.blit(nm,(22,SH-62))
            inf=self.fnt['tiny'].render("SELECTED  •  ACTIVE", True, SUB_COL)
            s.blit(inf,(22,SH-42))

    # ── run ───────────────────────────────────────────────────────
    def run(self):
        while True:
            self.events()
            self.update()
            self.draw()
            self.clk.tick(FPS)

if __name__=="__main__":
    App().run()