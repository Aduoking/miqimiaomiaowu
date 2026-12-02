"""Pygame 渲染 — 侧视图 (X前后/Y高度) + 右侧状态面板"""
import json
import math
import os
from collections import deque

import pygame

import config as cfg
import zones
from kinematics import forward_kinematics, theta_deg

FONT_NAME = "microsoftyahei"

_GEO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arm_geometry.json")


def _load_geo():
    """F2654 图纸提取的三段臂+底座轮廓 (每段近端关节局部系, +X 指向远端)"""
    try:
        with open(_GEO_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _font(size, bold=False):
    """直接加载微软雅黑 ttc — 本机 SysFont 会因注册表异常字体项崩溃"""
    path = "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"
    try:
        return pygame.font.Font(path, size)
    except Exception:
        return pygame.font.SysFont(FONT_NAME, size, bold=bold)


class Renderer:
    def __init__(self, app, autoshot=0):
        self.app = app
        self.autoshot = autoshot
        pygame.init()
        pygame.display.set_caption("雷赛机械手 PLC 实时监控 2D")
        self.screen = pygame.display.set_mode((cfg.WINDOW_WIDTH, cfg.WINDOW_HEIGHT))
        self.clock = pygame.time.Clock()
        self.f_title = _font(15, bold=True)
        self.f_body = _font(13)
        self.f_small = _font(12)
        self.f_big = _font(20, bold=True)
        self.trail = deque(maxlen=2000)
        self.show_trail = True
        self.frame = 0
        self._last_toggle = 0.0
        self.canvas = pygame.Rect(0, 0, cfg.WINDOW_WIDTH - cfg.PANEL_WIDTH,
                                  cfg.WINDOW_HEIGHT - cfg.BOTTOM_BAR)
        self.geo = _load_geo()
        self._fit_view()
        pygame.key.stop_text_input()   # 防中文输入法吞按键
        self._make_buttons()
        self.show_zone = cfg.ZONE_SHOW_DEFAULT
        self.zone_surf = None
        self._zone_sig = None
        # 末端速度 (mm/s) 历史, 判断运动是否抖动
        self.vx_hist = deque(maxlen=240)
        self.vz_hist = deque(maxlen=240)
        self.vel_hist = deque(maxlen=240)
        self.show_speed = True
        self.zone_pose_mode = 'all'    # 'all'=全姿态遍历 / 'single'=特定姿态
        self.zone_phi_deg = 0.0
        self._drag = False
        self._drag_last = (0, 0)
        self._zone_scaled = None
        self._zone_scaled_size = None
        self._last_end = None
        self._last_t = None
        self._vel_peak = 50.0

    # ── 世界坐标 → 屏幕 ──
    def _fit_view(self):
        # 等比缩放整幅世界到窗口 (一屏看全, 不拉伸)
        mx, my = 30, 30
        self.scale = min(
            (self.canvas.w - 2 * mx) / (cfg.WORLD_X1 - cfg.WORLD_X0),
            (self.canvas.h - 2 * my) / (cfg.WORLD_Y1 - cfg.WORLD_Y0))
        self.ox = self.canvas.x + (self.canvas.w - (cfg.WORLD_X1 - cfg.WORLD_X0) * self.scale) / 2
        self.oy = self.canvas.y + self.canvas.h - (self.canvas.h - (cfg.WORLD_Y1 - cfg.WORLD_Y0) * self.scale) / 2
        self._base_scale = self.scale

    def w2s(self, x, y):
        return (self.ox + (x - cfg.WORLD_X0) * self.scale,
                self.oy - (y - cfg.WORLD_Y0) * self.scale)

    def _zoom(self, delta):
        mx, my = pygame.mouse.get_pos()
        if not self.canvas.collidepoint(mx, my):
            mx, my = self.canvas.centerx, self.canvas.centery
        wx = (mx - self.ox) / self.scale + cfg.WORLD_X0
        wy = (self.oy - my) / self.scale + cfg.WORLD_Y0
        factor = 1.12 if delta > 0 else (1.0 / 1.12)
        ns = self.scale * factor
        lo = self._base_scale * 0.15
        hi = self._base_scale * 8.0
        if ns < lo:
            ns = lo
        if ns > hi:
            ns = hi
        self.scale = ns
        self.ox = mx - (wx - cfg.WORLD_X0) * self.scale
        self.oy = my + (wy - cfg.WORLD_Y0) * self.scale

    def _reset_view(self):
        self._fit_view()
        self.zone_surf = None

    def _ensure_zone_surface(self, st):
        """限位/碰撞参数变化时重建禁区图层"""
        sig = (tuple(st.soft_limits), tuple(st.collision_params), tuple(st.home_ofs), self.zone_pose_mode, round(self.zone_phi_deg,1))
        if self.zone_surf is None or sig != self._zone_sig:
            self.zone_surf = self._build_zone_surface(st)
            self._zone_sig = sig
            self._zone_scaled = None

    def _build_zone_surface(self, st):
        """禁区层按世界坐标固定比例预渲染 (与视口无关, 仅参数变时重算)"""
        B = cfg.ZONE_BASE_SCALE
        W = int((cfg.WORLD_X1 - cfg.WORLD_X0) * B)
        H = int((cfg.WORLD_Y1 - cfg.WORLD_Y0) * B)
        if self.zone_pose_mode == "single":
            _phis = [math.radians(self.zone_phi_deg)]
        else:
            _phis = [math.radians(v) for v in range(int(cfg.ZONE_PHI_MIN), int(cfg.ZONE_PHI_MAX)+1, max(1,int(cfg.ZONE_PHI_STEP)))]
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        xs, ys, code = zones.compute(
            cfg.WORLD_X0, cfg.WORLD_X1, cfg.WORLD_Y0, cfg.WORLD_Y1, max(80,int(W//2)), max(80,int(H//2)),
            limits=st.soft_limits, col=st.collision_params, ofs=st.home_ofs, phis=_phis)
        def lx(x): return (x - cfg.WORLD_X0) * B
        def ly(y): return (cfg.WORLD_Y1 - y) * B
        for j in range(len(ys) - 1):
            y0, y1 = ly(ys[j]), ly(ys[j+1]); py = int(min(y0, y1)); ph = max(1, int(abs(y1 - y0)) + 1)
            for i in range(len(xs) - 1):
                c = code[j][i]
                if c == zones.CODE_LIMIT: color = cfg.ZONE_COLOR_LIMIT
                elif c == zones.CODE_COLLISION: color = cfg.ZONE_COLOR_COLLISION
                else: continue
                x0, x1 = lx(xs[i]), lx(xs[i+1])
                surf.fill(color, (int(min(x0, x1)), py, max(1, int(abs(x1 - x0)) + 1), ph))
        return surf

    # ── 主循环 ──
    def run(self):
        running = True
        while running:
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.KEYDOWN:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif ev.key == pygame.K_d:
                        self._toggle_source()
                    elif ev.key == pygame.K_t:
                        self.show_trail = not self.show_trail
                    elif ev.key == pygame.K_r:
                        self.app.reconnect()
                    elif ev.key == pygame.K_F12:
                        self._save_shot("shot")
                    elif ev.key == pygame.K_HOME:
                        self._reset_view()
                    elif ev.key == pygame.K_UP and self.zone_pose_mode == "single":
                        self.zone_phi_deg = min(180.0, self.zone_phi_deg + 15.0); self.zone_surf = None
                    elif ev.key == pygame.K_DOWN and self.zone_pose_mode == "single":
                        self.zone_phi_deg = max(-180.0, self.zone_phi_deg - 15.0); self.zone_surf = None
                elif ev.type == pygame.MOUSEWHEEL:
                    self._zoom(ev.y)
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self._click_buttons(ev.pos)
            st = self.app.get_state()
            self._draw(st)
            pygame.display.flip()
            self.clock.tick(cfg.FPS)
            self.frame += 1
            if self.autoshot and self.frame >= self.autoshot:
                self._save_shot("auto")
                running = False
        pygame.quit()

    def _toggle_source(self):
        # 防抖: 一次物理按键可能派发多个 KEYDOWN, 模式连翻两次看起来像"没反应"
        import time as _t
        now = _t.perf_counter()
        if now - self._last_toggle < 0.3:
            return
        self._last_toggle = now
        self.app.toggle_demo()
        self.trail.clear()

    def _make_buttons(self):
        self._buttons = []
        y = cfg.WINDOW_HEIGHT - cfg.BOTTOM_BAR + 6
        for label, act in (("演示", "demo"), ("PLC", "plc"),
                           ("轨迹", "trail"), ("清轨迹", "clrtrail"), ("禁区", "zone"),
                           ("姿态", "posemode"), ("重连", "reconnect"), ("截图", "shot")):
            w = 20 + self.f_small.size(label)[0] + 16
            x = 10 + sum(b[0].w for b in self._buttons) + 10 * len(self._buttons)
            self._buttons.append((pygame.Rect(x, y, w, 22), label, act))

    def _click_buttons(self, pos):
        for rect, label, act in self._buttons:
            if rect.collidepoint(pos):
                if act in ("demo", "plc"):
                    want = act
                    if want != self.app.mode:
                        self._toggle_source()
                elif act == "trail":
                    self.show_trail = not self.show_trail
                elif act == "zone":
                    self.show_zone = not self.show_zone
                elif act == "reconnect":
                    self.app.reconnect()
                elif act == "shot":
                    self._save_shot("shot")
                elif act == "clrtrail":
                    self.trail.clear()
                elif act == "posemode":
                    self.zone_pose_mode = "single" if self.zone_pose_mode == "all" else "all"
                    self.zone_surf = None
                return

    def _save_shot(self, tag):
        os.makedirs("shots", exist_ok=True)
        import time as _t
        path = os.path.join("shots", f"{tag}_{_t.strftime('%H%M%S')}.png")
        pygame.image.save(self.screen, path)
        print(f"截图: {os.path.abspath(path)}")

    # ══════════ 画布 ══════════
    def _draw(self, st):
        self.screen.fill(cfg.BG_COLOR)
        self._update_speed(st)
        pts, phi = forward_kinematics(st.act, st.home_ofs)
        self._add_trail(st, pts[3])
        self._draw_grid()
        self._draw_z_corridor(st)
        if self.show_zone:
            self._ensure_zone_surface(st)
            if self.zone_surf:
                dw = max(1, int((cfg.WORLD_X1 - cfg.WORLD_X0) * self.scale))
                dh = max(1, int((cfg.WORLD_Y1 - cfg.WORLD_Y0) * self.scale))
                if self._zone_scaled is None or self._zone_scaled_size != (dw, dh):
                    self._zone_scaled = pygame.transform.smoothscale(self.zone_surf, (dw, dh))
                    self._zone_scaled_size = (dw, dh)
                sx, sy = self.w2s(cfg.WORLD_X0, cfg.WORLD_Y1)
                self.screen.blit(self._zone_scaled, (sx, sy))
            self._draw_zone_legend()
        self._draw_base()
        self._draw_reach_circle()
        self._draw_targets(st)
        if self.show_trail:
            self._draw_trail()
        self._draw_arm(pts, phi, st)
        if self.show_speed:
            self._draw_speed()
        self._draw_panel(st, pts)
        self._draw_bottom(st)

    def _draw_z_corridor(self, st):
        """工作空间边界: Z 高度上下限 + X 深度范围 (HMI 参数)
        参数无效 (HMI 未设置, 全 0) 时在画布左上角给出明确提示,
        避免操作者以为边界线缺失是程序故障 — 20261117"""
        cor = (210, 150, 60)
        dim = (120, 90, 45)
        z_ok = st.z_max > st.z_min
        x_ok = st.x_max > st.x_min
        if z_ok:
            for z, label in ((st.z_min, "Zmin"), (st.z_max, "Zmax")):
                p0 = self.w2s(cfg.WORLD_X0, z)
                p1 = self.w2s(cfg.WORLD_X1, z)
                pygame.draw.line(self.screen, cor, p0, p1, 1)
                t = self.f_small.render("%s %.0f" % (label, z), True, cor)
                self.screen.blit(t, (p0[0] + 6, p0[1] - 14))
            if st.z_margin > 0:
                for z in (st.z_min + st.z_margin, st.z_max - st.z_margin):
                    p0 = self.w2s(cfg.WORLD_X0, z)
                    p1 = self.w2s(cfg.WORLD_X1, z)
                    pygame.draw.line(self.screen, dim, p0, p1, 1)
        if x_ok:
            for x, label in ((st.x_min, "Xmin"), (st.x_max, "Xmax")):
                p0 = self.w2s(x, cfg.WORLD_Y0)
                p1 = self.w2s(x, cfg.WORLD_Y1)
                pygame.draw.line(self.screen, cor, p0, p1, 1)
                t = self.f_small.render("%s %.0f" % (label, x), True, cor)
                self.screen.blit(t, (p0[0] + 4, p1[1] + 6))
            if st.z_margin > 0:
                for x in (st.x_min + st.z_margin, st.x_max - st.z_margin):
                    p0 = self.w2s(x, cfg.WORLD_Y0)
                    p1 = self.w2s(x, cfg.WORLD_Y1)
                    pygame.draw.line(self.screen, dim, p0, p1, 1)
        if not z_ok or not x_ok:
            miss = []
            if not z_ok:
                miss.append("Zmin/Zmax")
            if not x_ok:
                miss.append("Xmin/Xmax")
            hint = "工作空间限位未设置 (HMI: " + " / ".join(miss) + ") — 不显示边界线"
            self.screen.blit(self.f_small.render(hint, True, dim),
                             (self.canvas.x + 10, self.canvas.y + 8))

    def _draw_zone_legend(self):
        x = self.canvas.x + self.canvas.w - 96
        y = self.canvas.y + 14
        pygame.draw.rect(self.screen, cfg.ZONE_COLOR_LIMIT[:3], (x, y, 11, 11))
        self.screen.blit(self.f_small.render("限位禁区", True, cfg.TEXT_SECONDARY), (x + 15, y - 2))
        pygame.draw.rect(self.screen, cfg.ZONE_COLOR_COLLISION[:3], (x, y + 17, 11, 11))
        self.screen.blit(self.f_small.render("碰撞禁区", True, cfg.TEXT_SECONDARY), (x + 15, y + 15))

    # ── 末端速度 + 曲线 (判断运动抖动) ──
    def _update_speed(self, st):
        now = pygame.time.get_ticks() / 1000.0
        dt = 0.05 if self._last_t is None else (now - self._last_t)
        self._last_t = now
        if dt <= 0.0 or dt > 0.5:
            dt = 0.05
        if st.connected and st.data_age() < 0.5 and self._last_end is not None:
            vx = (st.end[0] - self._last_end[0]) / dt
            vz = (st.end[1] - self._last_end[1]) / dt
        else:
            vx = 0.0
            vz = 0.0
        self._last_end = (st.end[0], st.end[1])
        v = math.hypot(vx, vz)
        self.vx_hist.append(vx)
        self.vz_hist.append(vz)
        self.vel_hist.append(v)
        if v > self._vel_peak:
            self._vel_peak = v
        else:
            self._vel_peak = max(30.0, self._vel_peak * 0.998)

    def _draw_speed(self):
        w, h = 236, 100
        x0 = self.canvas.x + self.canvas.w - w - 8
        y0 = self.canvas.y + 8
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        surf.fill((10, 14, 23, 215))
        pygame.draw.rect(surf, (60, 70, 90), (0, 0, w, h), 1)
        n = len(self.vel_hist)
        if n >= 2:
            peak = max(1.0, self._vel_peak)
            pts = []
            for i in range(n):
                px = 4 + int(i / float(n - 1) * (w - 8))
                py = int(h - 16 - min(1.0, self.vel_hist[i] / peak) * (h - 26))
                pts.append((px, py))
            pygame.draw.lines(surf, (80, 200, 120), False, pts, 2)
        cur = self.vel_hist[-1] if self.vel_hist else 0.0
        t = self.f_small.render("末端速度 %.0f mm/s" % cur, True, (220, 225, 235))
        surf.blit(t, (6, 2))
        pk = self.f_small.render("峰 %.0f" % self._vel_peak, True, (150, 160, 180))
        surf.blit(pk, (w - pk.get_width() - 6, 2))
        self.screen.blit(surf, (x0, y0))

    def _draw_grid(self):
        x = math.ceil(cfg.WORLD_X0 / cfg.GRID_MM) * cfg.GRID_MM
        while x <= cfg.WORLD_X1:
            p0, p1 = self.w2s(x, cfg.WORLD_Y0), self.w2s(x, cfg.WORLD_Y1)
            pygame.draw.line(self.screen, cfg.GRID_COLOR, p0, p1, 1)
            if abs(x) >= 0.1:
                t = self.f_small.render(f"{x:.0f}", True, cfg.TEXT_SECONDARY)
                self.screen.blit(t, (p0[0] - t.get_width() // 2, self.w2s(0, 0)[1] + 4))
            x += cfg.GRID_MM
        y = math.ceil(cfg.WORLD_Y0 / cfg.GRID_MM) * cfg.GRID_MM
        while y <= cfg.WORLD_Y1:
            p0, p1 = self.w2s(cfg.WORLD_X0, y), self.w2s(cfg.WORLD_X1, y)
            pygame.draw.line(self.screen, cfg.GRID_COLOR, p0, p1, 1)
            if abs(y) >= 0.1:
                t = self.f_small.render(f"{y:.0f}", True, cfg.TEXT_SECONDARY)
                self.screen.blit(t, (self.w2s(0, 0)[0] + 4, p0[1] - 14))
            y += cfg.GRID_MM
        # 地面
        g0, g1 = self.w2s(cfg.WORLD_X0, 0), self.w2s(cfg.WORLD_X1, 0)
        pygame.draw.line(self.screen, cfg.PANEL_BORDER, g0, g1, 3)
        pygame.draw.rect(self.screen, cfg.GROUND_COLOR,
                         (self.canvas.x, g0[1], self.canvas.w, self.canvas.h - g0[1] + self.canvas.y))

    def _draw_geo_seg(self, geo, origin, ang, color, lw=2):
        """画一段图纸提取的轮廓 (局部系 → 旋转平移到世界)"""
        c, s = math.cos(ang), math.sin(ang)
        jx, jy = origin
        scr = lambda x, y: self.w2s(jx + x * c - y * s, jy + x * s + y * c)
        for pl in geo["lines"]:
            pts = [scr(x, y) for x, y in pl]
            if len(pts) >= 2:
                pygame.draw.lines(self.screen, color, False, pts, lw)
        for (cx, cy), r in geo["circles"]:
            px, py = scr(cx, cy)
            pygame.draw.circle(self.screen, color, (int(px), int(py)),
                               max(2, int(r * self.scale)), 1)

    def _draw_base(self):
        # 图纸提取的机架/底座 (原点=FK 世界原点, 肩正下方)
        if self.geo:
            self._draw_geo_seg(self.geo["base_geo"], (0.0, 0.0), 0.0,
                               cfg.COLOR_BASE, 2)
        else:
            p_bl, p_tr = self.w2s(-260, 0), self.w2s(260, cfg.H_BASE)
            rect = pygame.Rect(p_bl[0], p_tr[1], p_tr[0] - p_bl[0], p_bl[1] - p_tr[1])
            pygame.draw.rect(self.screen, cfg.COLOR_BASE, rect, 2)
        t = self.f_small.render(f"肩 (0, {cfg.H_BASE:.0f})", True, cfg.TEXT_SECONDARY)
        self.screen.blit(t, (self.w2s(0, cfg.H_BASE)[0] + 12,
                             self.w2s(0, cfg.H_BASE)[1] - 30))

    def _draw_reach_circle(self):
        r = (cfg.L1 + cfg.L2 + cfg.L3) * self.scale
        c = self.w2s(0, cfg.H_BASE)
        step = math.radians(4)
        n = int(2 * math.pi / step)
        for i in range(n):
            a0, a1 = i * step, (i + 1) * step
            if i % 2:
                continue
            pygame.draw.line(self.screen, (45, 52, 70),
                             (c[0] + r * math.cos(a0), c[1] - r * math.sin(a0)),
                             (c[0] + r * math.cos(a1), c[1] - r * math.sin(a1)), 1)

    def _draw_targets(self, st):
        # 设定目标 (HMI 参数区)
        x, z = self.w2s(st.tgt_cart[0], st.tgt_cart[1])
        pygame.draw.line(self.screen, cfg.COLOR_TGT, (x - 9, z), (x + 9, z), 2)
        pygame.draw.line(self.screen, cfg.COLOR_TGT, (x, z - 9), (x, z + 9), 2)
        t = self.f_small.render("目标", True, cfg.COLOR_TGT)
        self.screen.blit(t, (x + 8, z - 24))
        # AUTO 目标回显
        x, z = self.w2s(st.tgt_echo[0], st.tgt_echo[1])
        pygame.draw.circle(self.screen, cfg.COLOR_TGT_ECHO, (int(x), int(z)), 5, 2)
        t = self.f_small.render("AUTO", True, cfg.COLOR_TGT_ECHO)
        self.screen.blit(t, (x + 8, z + 4))
        # 放料点
        x, z = self.w2s(st.place[0], st.place[1])
        pygame.draw.rect(self.screen, cfg.COLOR_PLACE, (x - 5, z - 5, 10, 10), 2)
        t = self.f_small.render("放料", True, cfg.COLOR_PLACE)
        self.screen.blit(t, (x + 8, z - 22))

    def _add_trail(self, st, end):
        if not st.connected or st.data_age() > 0.5:
            return
        if not self.trail or math.hypot(end[0] - self.trail[-1][0], end[1] - self.trail[-1][1]) > 0.8:
            self.trail.append(end)

    def _draw_trail(self):
        if len(self.trail) < 2:
            return
        pts = [self.w2s(p[0], p[1]) for p in self.trail]
        pygame.draw.lines(self.screen, cfg.COLOR_TRAIL, False, pts, 2)

    def _draw_arm(self, pts, phi, st):
        colors = (cfg.COLOR_L1, cfg.COLOR_L2, cfg.COLOR_L3)
        scr = [self.w2s(p[0], p[1]) for p in pts]
        th = theta_deg(st.act, st.home_ofs)
        cum = [math.radians(th[0]),
               math.radians(th[0] + th[1]),
               math.radians(th[0] + th[1] + th[2])]
        if self.geo:
            geos = (self.geo["L1_geo"], self.geo["L2_geo"], self.geo["L3_geo"])
            for i in range(3):
                self._draw_geo_seg(geos[i], pts[i], cum[i], colors[i], 2)
        else:
            widths = (10, 8, 6)
            for i in range(3):
                pygame.draw.line(self.screen, colors[i], scr[i], scr[i + 1], widths[i])
        # 关节法兰圆 (图纸原版: J1/J2 r90+r80, J3 r75+r65)
        flanges = ((colors[0], (90, 80)), (colors[1], (90, 80)), (colors[2], (75, 65)))
        for i in range(3):
            for r in flanges[i][1]:
                pygame.draw.circle(self.screen, flanges[i][0],
                                   (int(scr[i][0]), int(scr[i][1])),
                                   max(3, int(r * self.scale)), 2)
        # 关节点 + 角度标签
        labels = (f"J1 {st.act[0]:.1f}°", f"J2 {st.act[1]:.1f}°", f"J3 {st.act[2]:.1f}°")
        for i in range(1, 4):
            pygame.draw.circle(self.screen, cfg.PANEL_BG, (int(scr[i][0]), int(scr[i][1])), 7)
            pygame.draw.circle(self.screen, colors[i - 1], (int(scr[i][0]), int(scr[i][1])), 7, 2)
        for i, lab in enumerate(labels):
            self.screen.blit(self.f_small.render(lab, True, colors[i]),
                             (scr[i + 1][0] + 10, scr[i + 1][1] + 6))
        # 末端 TCP (PLC 定义, J3+L3)
        pygame.draw.lines(self.screen, cfg.TEXT_HIGHLIGHT, False,
                          [(scr[3][0] - 8, scr[3][1]), (scr[3][0] + 8, scr[3][1])], 2)
        pygame.draw.lines(self.screen, cfg.TEXT_HIGHLIGHT, False,
                          [(scr[3][0], scr[3][1] - 8), (scr[3][0], scr[3][1] + 8)], 2)
        lab = f"末端 ({st.end[0]:.0f}, {st.end[1]:.0f})  φ{st.end[2]:.1f}°"
        self.screen.blit(self.f_body.render(lab, True, cfg.TEXT_HIGHLIGHT),
                         (scr[3][0] + 10, scr[3][1] - 22))

    # ══════════ 右侧面板 ══════════
    def _draw_panel(self, st, pts):
        px = cfg.WINDOW_WIDTH - cfg.PANEL_WIDTH
        pygame.draw.rect(self.screen, cfg.PANEL_BG,
                         (px, 0, cfg.PANEL_WIDTH, cfg.WINDOW_HEIGHT - cfg.BOTTOM_BAR))
        pygame.draw.line(self.screen, cfg.PANEL_BORDER, (px, 0),
                         (px, cfg.WINDOW_HEIGHT - cfg.BOTTOM_BAR), 1)
        self._px = px + 12
        self._py = 10
        self._pmax = cfg.WINDOW_WIDTH - 12

        self._section("连接")
        src_name, src_desc = self.app.source_desc()
        age = st.data_age()
        if not st.connected:
            conn_txt, conn_col = "离线", cfg.TEXT_DANGER
        elif age > 1.0:
            conn_txt, conn_col = f"数据超时 {age:.1f}s", cfg.TEXT_WARNING
        else:
            conn_txt, conn_col = "在线", cfg.LED_ON
        self._kv("来源", f"{src_name} {src_desc}")
        self._kv("状态", conn_txt, conn_col)
        self._kv("轮询", f"{st.poll_ms:.0f} ms   成功 {st.ok_count}  失败 {st.err_count}")

        self._section("模式 / 工艺")
        mode = cfg.OP_MODES.get(st.op_mode, f"?{st.op_mode}")
        step = cfg.AUTO_STEPS[st.auto_step] if 0 <= st.auto_step < len(cfg.AUTO_STEPS) else f"?{st.auto_step}"
        self._kv("模式", mode, cfg.TEXT_HIGHLIGHT)
        self._kv("AUTO 步序", f"{st.auto_step} {step}")
        self._kv("扫描点", f"{st.scan_idx} / 8    传感器计数 {st.sens_cnt}")

        self._section("状态")
        leds = [
            ("使能L", "enabledL", cfg.LED_ON), ("使能R", "enabledR", cfg.LED_ON),
            ("运动", "moving", cfg.LED_ON), ("到位", "inPos", cfg.LED_ON),
            ("JOG", "jogging", cfg.LED_ON), ("已标定", "homed", cfg.LED_ON),
            ("已耦合", "coupled", cfg.LED_ON), ("故障", "error", cfg.LED_RED),
            ("目标不可达", "cartErr", cfg.LED_RED), ("真空", "vacOn", cfg.LED_YELLOW),
            ("AUTO中", "autoBusy", cfg.LED_ON), ("完成", "autoDone", cfg.LED_ON),
            ("相机有效", "camReady", cfg.LED_ON), ("相机有货", "camHasObj", cfg.LED_YELLOW),
            ("视觉在线", "visAlive", cfg.LED_ON), ("AGV前进", "agvFwd", cfg.LED_ON),
            ("AGV急停", "agvEstop", cfg.LED_RED), ("AGV报错", "agvErr", cfg.LED_RED),
            ("AGV静止", "agvStill", cfg.LED_ON), ("切自动被拒", "modeRej", cfg.LED_RED),
        ]
        self._led_grid(leds, st, cols=4)

        self._section("关节 J1/J2/J3  (deg)")
        th = theta_deg(st.act, st.home_ofs)
        sl = st.soft_limits
        headers = ("", "实际", "零偏", "算法", "目标", "软限位")
        xs = [self._px, self._px + 30, self._px + 92, self._px + 156, self._px + 218, self._px + 280]
        for j, h in enumerate(headers):
            self._text(h, xs[j], self._py, cfg.TEXT_SECONDARY, font=self.f_small)
        self._py += 18
        for i, name in enumerate(("J1(A)", "J2(B)", "J3(C)")):
            self._text(name, xs[0], self._py, cfg.TEXT_HIGHLIGHT, font=self.f_small)
            self._text(f"{st.act[i]:7.1f}", xs[1], self._py, font=self.f_small)
            self._text(f"{st.home_ofs[i]:7.1f}", xs[2], self._py, font=self.f_small)
            self._text(f"{th[i]:7.1f}", xs[3], self._py, font=self.f_small)
            self._text(f"{st.tgt_pos[i]:7.1f}", xs[4], self._py, font=self.f_small)
            self._text(f"{sl[2*i]:.0f}~{sl[2*i+1]:.0f}", xs[5], self._py, cfg.TEXT_SECONDARY, font=self.f_small)
            self._py += 17

        self._section("六轴  (deg)")
        hd = ("轴", "位置", "使 运 标 错", "错误码")
        xs2 = [self._px, self._px + 46, self._px + 128, self._px + 218]
        for j, h in enumerate(hd):
            self._text(h, xs2[j], self._py, cfg.TEXT_SECONDARY)
        self._py += 18
        for i, name in enumerate(cfg.AXIS_NAMES):
            err = st.ax_err[i]
            col = cfg.TEXT_DANGER if (st.bits.get(f"axErr{i}") or err) else cfg.TEXT_PRIMARY
            self._text(name, xs2[0], self._py, col)
            self._text(f"{st.ax_pos[i]:8.1f}", xs2[1], self._py)
            for k, bit in enumerate(("axEn", "axMov", "axHom", "axErr")):
                cx = xs2[2] + 8 + k * 22
                on = st.bits.get(f"{bit}{i}", False)
                c = cfg.LED_RED if bit == "axErr" and on else (
                    cfg.LED_ON if on else cfg.LED_OFF)
                pygame.draw.circle(self.screen, c, (cx, self._py + 7), 5)
            self._text(str(err) if err else "-", xs2[3], self._py,
                       cfg.TEXT_DANGER if err else cfg.TEXT_SECONDARY)
            self._py += 17

        self._section("末端 / FK 对照")
        self._kv("PLC 末端", f"X {st.end[0]:8.1f}  Z {st.end[1]:8.1f}  φ {st.end[2]:6.1f}°")
        _v = self.vel_hist[-1] if self.vel_hist else 0.0
        _vx = self.vx_hist[-1] if self.vx_hist else 0.0
        _vz = self.vz_hist[-1] if self.vz_hist else 0.0
        self._kv("末端速度", "%.0f mm/s  Vx=%.0f Vz=%.0f" % (_v, _vx, _vz))
        dx = pts[3][0] - st.end[0]
        dz = pts[3][1] - st.end[1]
        ok = abs(dx) < 2.0 and abs(dz) < 2.0
        self._kv("本机 FK 差", f"ΔX {dx:6.1f}  ΔZ {dz:6.1f}",
                 cfg.LED_ON if ok else cfg.TEXT_WARNING)
        self._kv("设定目标", f"X {st.tgt_cart[0]:8.1f}  Z {st.tgt_cart[1]:8.1f}  φ {st.tgt_cart[2]:6.1f}°")
        self._kv("放料点", f"X {st.place[0]:8.1f}  Z {st.place[1]:8.1f}")

        zc = zones.classify_angles(th[0], th[1], th[2], st.soft_limits, st.collision_params)
        if zc == zones.CODE_LIMIT:
            ztxt, zcol = "限位禁区", cfg.TEXT_WARNING
        elif zc == zones.CODE_COLLISION:
            ztxt, zcol = "碰撞禁区", cfg.TEXT_DANGER
        else:
            ztxt, zcol = "正常", cfg.LED_ON
        self._kv("禁区判定", ztxt, zcol)
        psrc = "PLC" if st.zone_params_from_plc else "默认"
        self._kv("禁区参数", psrc, cfg.LED_ON if st.zone_params_from_plc else cfg.TEXT_SECONDARY)
        if self.zone_pose_mode == "single":
            self._kv("禁区姿态", "特定 φ=%.0f°  (↑↓调)" % self.zone_phi_deg, cfg.TEXT_HIGHLIGHT)
        else:
            self._kv("禁区姿态", "全姿态 %d~%d" % (cfg.ZONE_PHI_MIN, cfg.ZONE_PHI_MAX), cfg.TEXT_SECONDARY)

        if (st.z_max > st.z_min) or (st.x_max > st.x_min):
            x = st.end[0]
            z = st.end[1]
            zt, zc = "正常", cfg.LED_ON
            if st.z_max > st.z_min:
                if (z > st.z_max) or (z < st.z_min):
                    zt, zc = "越界", cfg.TEXT_DANGER
                elif (z > st.z_max - st.z_margin) or (z < st.z_min + st.z_margin):
                    zt, zc = "预警", cfg.TEXT_WARNING
            if st.x_max > st.x_min:
                if (x > st.x_max) or (x < st.x_min):
                    zt, zc = "越界", cfg.TEXT_DANGER
                elif ((x > st.x_max - st.z_margin) or (x < st.x_min + st.z_margin)) and zt != "越界":
                    zt, zc = "预警", cfg.TEXT_WARNING
            zsrc = "PLC" if st.z_params_from_plc else "默认"
            self._kv("工作区", "%s X=%.0f Z=%.0f [%s]" % (zt, x, z, zsrc), zc)
        else:
            self._kv("工作区", "未配置", cfg.TEXT_SECONDARY)

        self._section("AGV")
        self._kv("速度 / 里程", f"{st.agv_vx:.2f} m/s   {st.agv_odo:.1f} m")
        self._kv("电量 / 错误", f"{st.agv_batt}%   {st.agv_err}")

        if not st.connected:
            self._py += 16
            self._text("未连接 — 显示的是最近一次/默认姿态", self._px, self._py, cfg.TEXT_WARNING)

    def _section(self, title):
        pygame.draw.line(self.screen, cfg.PANEL_BORDER,
                         (self._px - 6, self._py + 4), (self._pmax, self._py + 4))
        self._text(title, self._px, self._py + 8, cfg.TEXT_HIGHLIGHT, bold=True)
        self._py += 28

    def _text(self, s, x, y, color=cfg.TEXT_PRIMARY, bold=False, font=None):
        f = font or (self.f_title if bold else self.f_body)
        self.screen.blit(f.render(s, True, color), (x, y))

    def _kv(self, k, v, vcolor=None):
        self._text(k, self._px, self._py, cfg.TEXT_SECONDARY)
        t = (self.f_body).render(v, True, vcolor or cfg.TEXT_PRIMARY)
        self.screen.blit(t, (self._pmax - t.get_width(), self._py))
        self._py += 18

    def _led_grid(self, leds, st, cols=4):
        x0, y0 = self._px, self._py
        cw, ch = (cfg.PANEL_WIDTH - 24) // cols, 21
        for i, (label, bit, color) in enumerate(leds):
            cx = x0 + (i % cols) * cw
            cy = y0 + (i // cols) * ch
            on = st.bits.get(bit, False)
            pygame.draw.circle(self.screen, color if on else cfg.LED_OFF, (cx + 6, cy + 8), 5)
            self._text(label, cx + 16, cy, cfg.TEXT_PRIMARY if on else cfg.TEXT_SECONDARY, font=self.f_small)
        self._py = y0 + ((len(leds) + cols - 1) // cols) * ch + 6

    # ══════════ 底栏 ══════════
    def _draw_bottom(self, st):
        y = cfg.WINDOW_HEIGHT - cfg.BOTTOM_BAR
        pygame.draw.rect(self.screen, cfg.PANEL_BG, (0, y, cfg.WINDOW_WIDTH, cfg.BOTTOM_BAR))
        pygame.draw.line(self.screen, cfg.PANEL_BORDER, (0, y), (cfg.WINDOW_WIDTH, y))
        mouse = pygame.mouse.get_pos()
        for rect, label, act in self._buttons:
            active = ((act == "demo" and self.app.mode == "demo")
                      or (act == "plc" and self.app.mode == "plc")
                      or (act == "trail" and self.show_trail)
                      or (act == "zone" and self.show_zone))
            hover = rect.collidepoint(mouse)
            bg = (60, 90, 130) if active else ((52, 58, 76) if not hover else (44, 50, 68))
            pygame.draw.rect(self.screen, bg, rect, border_radius=4)
            pygame.draw.rect(self.screen, cfg.PANEL_BORDER, rect, 1, border_radius=4)
            color = cfg.TEXT_HIGHLIGHT if active else cfg.TEXT_PRIMARY
            t = self.f_small.render(label, True, color)
            self.screen.blit(t, (rect.x + (rect.w - t.get_width()) // 2, rect.y + 4))
        x0 = self._buttons[-1][0].right + 14
        self._text("[D]切换 [T]轨迹 [R]重连 [F12]截图 [ESC]退出", x0, y + 9,
                   cfg.TEXT_SECONDARY, font=self.f_small)
        src_name, src_desc = self.app.source_desc()
        fps = self.clock.get_fps()
        right = f"{src_name}: {src_desc}   {fps:.0f} fps"
        t = self.f_small.render(right, True, cfg.LED_ON if st.connected else cfg.TEXT_DANGER)
        self.screen.blit(t, (cfg.WINDOW_WIDTH - t.get_width() - 10, y + 9))
