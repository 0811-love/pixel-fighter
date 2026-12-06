"""把 Fighter 的关节点画成有体积的格斗角色。

和上一个版本的"火柴人"最大的区别：每个部件都是一个多边形
（躯干 / 大腿 / 小腿 / 上臂 / 前臂 / 拳套 / 靴子 / 头发 / 头带），
填充颜色 + 深色粗描边，看起来像街机里的小人。

每帧只更新坐标、不新建元素，所以 60 帧毫无压力。
"""

import math

from . import settings as S

OUTLINE = "#120b1c"


# ---------------------------------------------------------------------- 几何工具
def _flat(points):
    """[(x, y), ...] -> [x, y, x, y, ...]，tkinter 要的是平铺坐标。"""
    out = []
    for x, y in points:
        out.append(x)
        out.append(y)
    return out


def _tube(points, widths):
    """沿折线生成"有粗细的管子"轮廓，用来当胳膊和腿。

    做法：在折线每个拐点处算出法线方向，向两侧各推半个宽度，
    得到左侧一条边、右侧一条边，拼成一个封闭多边形。
    """
    normals = []
    last = len(points) - 1
    for i, p in enumerate(points):
        if i == 0:
            dx, dy = points[1][0] - p[0], points[1][1] - p[1]
        elif i == last:
            dx, dy = p[0] - points[i - 1][0], p[1] - points[i - 1][1]
        else:
            # 拐点：把前后两段的方向单位化后相加，得到"角平分线"方向
            ax, ay = p[0] - points[i - 1][0], p[1] - points[i - 1][1]
            bx, by = points[i + 1][0] - p[0], points[i + 1][1] - p[1]
            la = math.hypot(ax, ay) or 1.0
            lb = math.hypot(bx, by) or 1.0
            dx, dy = ax / la + bx / lb, ay / la + by / lb
        ln = math.hypot(dx, dy) or 1.0
        normals.append((-dy / ln, dx / ln))       # 法线 = 方向旋转 90 度

    left = [(p[0] + n[0] * w * 0.5, p[1] + n[1] * w * 0.5)
            for p, n, w in zip(points, normals, widths)]
    right = [(p[0] - n[0] * w * 0.5, p[1] - n[1] * w * 0.5)
             for p, n, w in zip(points, normals, widths)]
    return left + right[::-1]


def _mid(a, b, dx=0.0, dy=0.0):
    return ((a[0] + b[0]) * 0.5 + dx, (a[1] + b[1]) * 0.5 + dy)


def _boot(foot, facing):
    """靴子：脚踝到脚尖的一个小方块，朝面向的方向多伸出一点。"""
    fx, fy = foot
    toe = facing * 8
    return [(fx - 10, fy - 16), (fx + 9, fy - 17),
            (fx + 12 + toe, fy - 1), (fx - 11 + toe * 0.4, fy - 1)]


# ---------------------------------------------------------------------- 精灵
class FighterSprite:
    """一个角色的全部画布元素。"""

    def __init__(self, canvas, fighter, main, dark, accent, skin, hair):
        self.c = canvas
        self.f = fighter
        self.main = main
        self.dark = dark
        self.accent = accent
        self.skin = skin
        self.hair = hair
        self._colors = None

        tag = ("world",)

        def poly(fill):
            return canvas.create_polygon(0, 0, 1, 0, 1, 1, fill=fill,
                                         outline=OUTLINE, width=3,
                                         joinstyle="round", tags=tag)

        def oval(fill, outline="", width=0, tags=tag):
            return canvas.create_oval(0, 0, 1, 1, fill=fill, outline=outline,
                                      width=width, tags=tag)

        # 叠放顺序 = 创建顺序（后画的压在上面）
        self.shadow = oval("#120c1e")
        self.b_leg = poly(dark)
        self.b_boot = poly("#241a2e")
        self.b_arm = poly(dark)
        self.b_glove = oval(dark, OUTLINE, 3)
        self.torso = poly(main)
        self.belt = poly(accent)
        self.f_leg = poly(dark)
        self.f_boot = poly("#241a2e")
        self.f_arm = poly(skin)
        self.sleeve = poly(main)
        self.f_glove = oval(accent, OUTLINE, 3)
        self.neck = poly(skin)
        self.hair = oval(hair, OUTLINE, 3)
        self.head = oval(skin, OUTLINE, 3)
        self.band = poly(accent)
        self.band_tail = poly(accent)
        self.eye = oval(OUTLINE)
        self.brow = canvas.create_line(0, 0, 1, 1, fill=OUTLINE, width=2, tags=tag)
        self.mouth = canvas.create_line(0, 0, 1, 1, fill=OUTLINE, width=2, tags=tag)

    # ------------------------------------------------------------------ 工具
    def _set(self, item, points):
        self.c.coords(item, *_flat(points))

    def _circle(self, item, center, r):
        x, y = center
        self.c.coords(item, x - r, y - r, x + r, y + r)

    # ------------------------------------------------------------------ 每帧刷新
    def sync(self):
        f = self.f
        j = f.pose()
        facing = f.facing

        # 受击瞬间整体闪白
        if f.flash > 0:
            main, dark, skin = "#ffffff", "#ffe9ec", "#ffffff"
        else:
            main, dark, skin = self.main, self.dark, self.skin
        if (main, dark, skin) != self._colors:
            self.c.itemconfig(self.torso, fill=main)
            self.c.itemconfig(self.sleeve, fill=main)
            self.c.itemconfig(self.b_leg, fill=dark)
            self.c.itemconfig(self.f_leg, fill=dark)
            self.c.itemconfig(self.b_arm, fill=dark)
            self.c.itemconfig(self.b_glove, fill=dark)
            self.c.itemconfig(self.f_arm, fill=skin)
            self.c.itemconfig(self.neck, fill=skin)
            self.c.itemconfig(self.head, fill=skin)
            self._colors = (main, dark, skin)

        hip, neck, head = j["hip"], j["neck"], j["head"]

        # --- 膝盖、手肘：取中点再加一点弯折，肢体才不僵硬 ---
        knee_f = _mid(hip, j["front_foot"], facing * 3, -1)
        knee_b = _mid(hip, j["back_foot"], -facing * 2, 1)
        elbow_f = _mid(neck, j["front_hand"], -facing * 2, 4)
        elbow_b = _mid(neck, j["back_hand"], -facing * 4, 6)

        # --- 后腿 / 前腿 ---
        self._set(self.b_leg, _tube([hip, knee_b, j["back_foot"]], [17, 13, 10]))
        self._set(self.f_leg, _tube([hip, knee_f, j["front_foot"]], [19, 15, 11]))
        self._set(self.b_boot, _boot(j["back_foot"], facing))
        self._set(self.f_boot, _boot(j["front_foot"], facing))

        # --- 后手臂 ---
        self._set(self.b_arm, _tube([neck, elbow_b, j["back_hand"]], [14, 12, 10]))
        self._circle(self.b_glove, j["back_hand"], 7)

        # --- 躯干：肩宽 > 腰宽，稍微前倾 ---
        lean = facing * 2
        torso_pts = [
            (hip[0] - 10, hip[1] + 3),
            (hip[0] + 11, hip[1] + 3),
            (neck[0] + 19 + lean, neck[1] + 7),
            (neck[0] - 19 + lean, neck[1] + 2),
        ]
        self._set(self.torso, torso_pts)
        self._set(self.belt, [
            (hip[0] - 10, hip[1] - 2),
            (hip[0] + 11, hip[1] - 2),
            (hip[0] + 11, hip[1] + 5),
            (hip[0] - 10, hip[1] + 5),
        ])

        # --- 前手臂 + 袖子 + 拳套 ---
        self._set(self.f_arm, _tube([neck, elbow_f, j["front_hand"]], [15, 12, 10]))
        sleeve_end = _mid(neck, elbow_f, 0, 0)
        self._set(self.sleeve, _tube([neck, sleeve_end],
                                     [23, 21]))
        self._circle(self.f_glove, j["front_hand"], 8 + (2 if f.is_attacking else 0))

        # --- 头 ---
        hx, hy = head
        # 脖子：把躯干和脑袋连起来，不然会看到一条缝
        self._set(self.neck, [
            (neck[0] - 7, neck[1] + 3),
            (neck[0] + 8, neck[1] + 3),
            (hx + 8, hy + 11),
            (hx - 8, hy + 11),
        ])
        self._circle(self.hair, (hx - facing * 5, hy - 4), 17)
        self._circle(self.head, (hx, hy), 15)

        # 头带：系在额头上的一条，加脑后飘起来的两根带子
        self._set(self.band, [
            (hx - 16, hy - 13), (hx + 14, hy - 15),
            (hx + 14, hy - 7), (hx - 16, hy - 5),
        ])
        flap = math.sin(f.anim * 0.25) * 5
        tx = hx - facing * 15
        self._set(self.band_tail, [
            (tx, hy - 12),
            (tx - facing * (16 + flap * 0.4), hy - 17 - flap),
            (tx - facing * (18 + flap * 0.4), hy - 9 - flap),
            (tx, hy - 7),
        ])

        # 五官
        self._circle(self.eye, (hx + facing * 7, hy + 2), 2.6)
        self.c.coords(self.brow, hx + facing * 2, hy - 5, hx + facing * 10, hy - 6)
        self.c.coords(self.mouth, hx + facing * 3, hy + 10, hx + facing * 9, hy + 9)

        # --- 地面阴影：跳得越高越小 ---
        height = S.FLOOR_Y - f.y
        width = max(26.0, 76.0 - height * 0.20)
        self.c.coords(self.shadow, f.x - width / 2, S.FLOOR_Y - 7,
                      f.x + width / 2, S.FLOOR_Y + 7)