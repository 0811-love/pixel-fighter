"""界面层：背景场景、开始菜单、顶部 HUD。"""

import math
import random

from . import settings as S

FONT = "Microsoft YaHei"


def font(size, bold=False):
    return (FONT, size, "bold" if bold else "normal")


def _rgb(color):
    color = color.lstrip("#")
    return [int(color[i:i + 2], 16) for i in (0, 2, 4)]


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(c1, c2, t):
    """两个颜色按比例混合，t=0 取 c1，t=1 取 c2。"""
    a, b = _rgb(c1), _rgb(c2)
    return _hex([a[i] + (b[i] - a[i]) * t for i in range(3)])


# ---------------------------------------------------------------------- 背景
def build_background(canvas):
    """画一个夜色都市擂台。全静态，只在启动时画一次。"""
    w, h = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
    floor_y = S.FLOOR_Y

    # 天空渐变：用 44 条横带拼出来
    bands = 44
    for i in range(bands):
        t = i / (bands - 1.0)
        if t < 0.5:
            color = mix(S.SKY_TOP, S.SKY_MID, t / 0.5)
        else:
            color = mix(S.SKY_MID, S.SKY_LOW, (t - 0.5) / 0.5)
        y0 = h * i / bands
        y1 = h * (i + 1) / bands + 1
        canvas.create_rectangle(0, y0, w, y1, fill=color, outline="")

    # 星星
    rnd = random.Random(11)
    for _ in range(46):
        x = rnd.uniform(0, w)
        y = rnd.uniform(10, floor_y - 250)
        r = rnd.uniform(0.8, 1.8)
        canvas.create_oval(x - r, y - r, x + r, y + r,
                           fill=mix("#ffffff", S.SKY_TOP, rnd.uniform(0.1, 0.55)), outline="")

    # 月亮（放低一点，避开顶部血条和名字）
    mx, my, mr = 838, 236, 44
    canvas.create_oval(mx - mr, my - mr, mx + mr, my + mr, fill=S.MOON, outline="")
    canvas.create_oval(mx - 18, my - 14, mx - 2, my + 2, fill=mix(S.MOON, S.SKY_MID, 0.18), outline="")
    canvas.create_oval(mx + 10, my + 12, mx + 24, my + 26, fill=mix(S.MOON, S.SKY_MID, 0.18), outline="")

    # 远景楼房
    x = -30
    while x < w + 30:
        bw = rnd.randint(46, 96)
        bh = rnd.randint(70, 170)
        top = floor_y - 30 - bh
        canvas.create_rectangle(x, top, x + bw, floor_y, fill=S.CITY_FAR, outline="")
        x += bw + rnd.randint(4, 18)

    # 近景楼房（更暗，带亮着的窗）
    x = -20
    while x < w + 20:
        bw = rnd.randint(64, 122)
        bh = rnd.randint(110, 235)
        top = floor_y + 6 - bh
        canvas.create_rectangle(x, top, x + bw, floor_y + 6, fill=S.CITY_NEAR, outline="")
        rows = int(bh // 34)
        cols = max(1, int(bw // 26))
        for r in range(rows):
            for c in range(cols):
                if rnd.random() < 0.28:
                    wx = x + 10 + c * 26
                    wy = top + 14 + r * 34
                    if wx + 8 < x + bw and wy + 10 < floor_y:
                        canvas.create_rectangle(wx, wy, wx + 8, wy + 10,
                                                fill=S.WINDOW_LAMP, outline="")
        x += bw + rnd.randint(10, 26)

    # 地面
    canvas.create_rectangle(0, floor_y, w, h, fill=S.FLOOR_COLOR, outline="")
    canvas.create_line(0, floor_y, w, floor_y, fill=S.FLOOR_EDGE, width=3)
    for i in range(1, 7):
        y = floor_y + i * i * 2.4
        if y < h:
            canvas.create_line(0, y, w, y, fill=S.FLOOR_LINE, width=1)


# ---------------------------------------------------------------------- 菜单
def build_menu(canvas):
    """开始菜单，所有元素打上 menu 标签，方便整体显示/隐藏。"""
    w, h = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
    tag = ("menu",)

    canvas.create_rectangle(0, 0, w, h, fill="#0f0a18", outline="", tags=tag)
    canvas.create_rectangle(0, 0, w, 5, fill=S.P1_MAIN, outline="", tags=tag)
    canvas.create_rectangle(0, h - 5, w, h, fill=S.P2_MAIN, outline="", tags=tag)

    canvas.create_text(w / 2, 94, text="像 素 拳 皇", fill="#ffe9a8",
                       font=font(50, True), tags=tag)
    canvas.create_text(w / 2, 164, text="P I X E L   F I G H T E R", fill=S.TEXT_DIM,
                       font=("Consolas", 14), tags=tag)
    canvas.create_line(w / 2 - 150, 190, w / 2 + 150, 190, fill="#4a3566", tags=tag)

    canvas.create_text(w / 2, 220, text="选 择 模 式", fill=S.TEXT, font=font(15), tags=tag)
    canvas.create_text(w / 2, 262, text="[ 1 ]   双 人 对 战", fill=S.P1_MAIN,
                       font=font(24, True), tags=tag)
    canvas.create_text(w / 2, 304, text="[ 2 ]   人 机 对 战 · 普 通", fill=S.P2_MAIN,
                       font=font(24, True), tags=tag)
    canvas.create_text(w / 2, 346, text="[ 3 ]   人 机 对 战 · 困 难", fill="#a98ad8",
                       font=font(24, True), tags=tag)

    canvas.create_rectangle(70, 380, w - 70, 498, outline=S.PANEL_EDGE, width=2, tags=tag)
    canvas.create_text(88, 406, anchor="w", fill=S.TEXT, font=font(13),
                       text="P1 ：A / D 移动　W 跳跃　S 蹲下　F 轻拳　G 重拳　H 踢腿　R 必杀", tags=tag)
    canvas.create_text(88, 436, anchor="w", fill=S.TEXT, font=font(13),
                       text="P2 ：← / → 移动　↑ 跳跃　↓ 蹲下　J 轻拳　K 重拳　L 踢腿　O 必杀", tags=tag)
    canvas.create_text(88, 466, anchor="w", fill=S.TEXT_DIM, font=font(12),
                       text="按住「后退方向」格挡　·　蹲下躲拳脚　·　打人或挨打都会攒气，气够了才能放必杀", tags=tag)


# ---------------------------------------------------------------------- HUD
class Hud:
    """顶部血条 / 计时器 / 回合灯 / 连击数 / 中央横幅。"""

    def __init__(self, canvas):
        self.c = canvas
        tag = ("hud",)
        c = canvas

        self.bar_y = 34
        self.bar_h = 20
        self.bar_w = 360
        self.p1_x = 40
        self.p2_x = S.WINDOW_WIDTH - 40
        self.bars = {}

        for key, anchor, direction in (("p1", self.p1_x, 1), ("p2", self.p2_x, -1)):
            accent = S.P1_ACCENT if key == "p1" else S.P2_ACCENT
            frame = c.create_rectangle(0, 0, 1, 1, outline=S.PANEL_EDGE, width=2, tags=tag)
            back = c.create_rectangle(0, 0, 1, 1, fill="#241a33", outline="", tags=tag)
            trail = c.create_rectangle(0, 0, 1, 1, fill="#efe6ff", outline="", tags=tag)
            fill = c.create_rectangle(0, 0, 1, 1, fill=S.HP_GREEN, outline="", tags=tag)
            pips = []
            for i in range(S.ROUNDS_TO_WIN):
                if direction > 0:
                    x0 = anchor + 2 + i * 22
                else:
                    x0 = anchor - 16 - i * 22
                pips.append(c.create_oval(x0, 88, x0 + 13, 101,
                                          fill="#2a2038", outline=S.PANEL_EDGE, tags=tag))
            self.bars[key] = {
                "frame": frame, "back": back, "trail": trail, "fill": fill,
                "pips": pips, "accent": accent, "anchor": anchor, "dir": direction,
            }

        self.name_p1 = c.create_text(42, 72, text="PLAYER 1", anchor="w",
                                     fill=S.TEXT, font=font(14, True), tags=tag)
        self.name_p2 = c.create_text(S.WINDOW_WIDTH - 42, 72, text="PLAYER 2", anchor="e",
                                     fill=S.TEXT, font=font(14, True), tags=tag)

        c.create_rectangle(444, 20, 516, 82, fill=S.PANEL, outline=S.PANEL_EDGE,
                           width=2, tags=tag)
        self.timer_text = c.create_text(480, 51, text="60", fill=S.TEXT,
                                        font=("Consolas", 30, "bold"), tags=tag)

        self.banner_shadow = c.create_text(482, 204, text="", fill="#0f0a18",
                                           font=font(52, True), tags=tag)
        self.banner_text = c.create_text(478, 200, text="", fill="#ffe9a8",
                                         font=font(52, True), tags=tag)
        self.hint_text = c.create_text(480, 246, text="", fill=S.TEXT_DIM,
                                       font=font(14), tags=tag)

        self.combo_p1 = c.create_text(56, 136, text="", anchor="w", fill=S.P1_ACCENT,
                                      font=font(24, True), tags=tag)
        self.combo_p2 = c.create_text(S.WINDOW_WIDTH - 56, 136, text="", anchor="e",
                                      fill=S.P2_ACCENT, font=font(24, True), tags=tag)

        # ---- 底部气槽（拳皇的 POWER 槽，攒满才能放必杀）----
        self.meter_y = S.WINDOW_HEIGHT - 44
        self.meter_w = 240
        self.meter_h = 12
        self.meters = {}
        for key, direction in (("p1", 1), ("p2", -1)):
            accent = S.P1_ACCENT if key == "p1" else S.P2_ACCENT
            anchor_x = 46 if direction > 0 else S.WINDOW_WIDTH - 46
            frame = c.create_rectangle(0, 0, 1, 1, outline=S.PANEL_EDGE, width=2, tags=tag)
            back = c.create_rectangle(0, 0, 1, 1, fill="#1b1329", outline="", tags=tag)
            fill = c.create_rectangle(0, 0, 1, 1, fill="#3a2f5c", outline="", tags=tag)
            label = c.create_text(anchor_x, self.meter_y - 12, text="气",
                                  anchor="w" if direction > 0 else "e",
                                  fill=S.TEXT_DIM, font=font(11, True), tags=tag)
            self.meters[key] = {
                "frame": frame, "back": back, "fill": fill, "label": label,
                "accent": accent, "anchor": anchor_x, "dir": direction,
            }

        c.create_text(S.WINDOW_WIDTH - 16, S.WINDOW_HEIGHT - 14, text="ESC 退出", anchor="e",
                      fill="#5c4a78", font=font(11), tags=tag)

        self._combo_ttl = {"p1": 0, "p2": 0}
        self._combo_show = {"p1": 0, "p2": 0}

    # ------------------------------------------------------------------
    def _sync_bar(self, bar, fighter, wins):
        c = self.c
        anchor = bar["anchor"]
        width = self.bar_w
        direction = bar["dir"]

        frame_x0 = anchor if direction > 0 else anchor - width
        c.coords(bar["frame"], frame_x0 - 4, self.bar_y - 4,
                 frame_x0 + width + 4, self.bar_y + self.bar_h + 4)
        c.coords(bar["back"], frame_x0, self.bar_y, frame_x0 + width, self.bar_y + self.bar_h)

        def span(ratio):
            if direction > 0:
                return anchor, anchor + width * ratio
            return anchor - width * ratio, anchor

        hp = max(0.0, fighter.health / float(fighter.max_health))
        trail = max(0.0, fighter.trail_health / float(fighter.max_health))
        x0, x1 = span(trail)
        c.coords(bar["trail"], x0, self.bar_y, x1, self.bar_y + self.bar_h)
        x0, x1 = span(hp)
        c.coords(bar["fill"], x0, self.bar_y, x1, self.bar_y + self.bar_h)
        if hp > 0.5:
            color = S.HP_GREEN
        elif hp > 0.25:
            color = S.HP_YELLOW
        else:
            color = S.HP_RED
        c.itemconfig(bar["fill"], fill=color)

        for i, pip in enumerate(bar["pips"]):
            c.itemconfig(pip, fill=bar["accent"] if i < wins else "#2a2038")

    def _sync_meter(self, meter, fighter):
        """底部气槽：攒到够放必杀就变成角色主色并亮起提示。"""
        c = self.c
        anchor, width, d = meter["anchor"], self.meter_w, meter["dir"]
        x0 = anchor if d > 0 else anchor - width
        c.coords(meter["frame"], x0 - 3, self.meter_y - 3,
                 x0 + width + 3, self.meter_y + self.meter_h + 3)
        c.coords(meter["back"], x0, self.meter_y, x0 + width, self.meter_y + self.meter_h)

        ratio = max(0.0, min(1.0, fighter.meter / float(S.METER_MAX)))
        if d > 0:
            fx0, fx1 = x0, x0 + width * ratio
        else:
            fx0, fx1 = x0 + width * (1 - ratio), x0 + width
        c.coords(meter["fill"], fx0, self.meter_y, fx1, self.meter_y + self.meter_h)

        ready = fighter.meter >= S.SPECIAL_COST
        c.itemconfig(meter["fill"], fill=meter["accent"] if ready else "#4b3d72")
        c.itemconfig(meter["label"], text="必 杀 就 绪" if ready else "气",
                     fill=meter["accent"] if ready else S.TEXT_DIM)

    def _sync_combo(self, key, fighter, item):
        if fighter.combo >= 2:
            self._combo_show[key] = fighter.combo
            self._combo_ttl[key] = 45
        elif self._combo_ttl[key] > 0:
            self._combo_ttl[key] -= 1
        if self._combo_ttl[key] > 0:
            self.c.itemconfig(item, text="%d 连击" % self._combo_show[key])
        else:
            self.c.itemconfig(item, text="")

    def sync(self, game):
        c = self.c
        self._sync_bar(self.bars["p1"], game.p1, game.wins[0])
        self._sync_bar(self.bars["p2"], game.p2, game.wins[1])
        self._sync_meter(self.meters["p1"], game.p1)
        self._sync_meter(self.meters["p2"], game.p2)

        seconds = max(0, int(math.ceil(game.timer)))
        c.itemconfig(self.timer_text, text="%02d" % seconds,
                     fill=S.HP_RED if seconds <= 10 else S.TEXT)

        self._sync_combo("p1", game.p1, self.combo_p1)
        self._sync_combo("p2", game.p2, self.combo_p2)

        show = bool(game.banner_text) and game.banner_timer != 0
        text = game.banner_text if show else ""
        c.itemconfig(self.banner_text, text=text)
        c.itemconfig(self.banner_shadow, text=text)
        c.itemconfig(self.hint_text, text=game.hint if show else "")