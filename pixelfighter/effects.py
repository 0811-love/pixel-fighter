"""打击特效：火花、格挡星光、伤害数字、气功波、全屏闪白。

性能上的关键点：火花 / 光环 / 伤害数字**不是**每次命中都新建元素，
而是在启动时预先建好一小堆（对象池），用完就隐藏起来等下次复用。
否则每打一拳都要让 Tk 重建几十个画布元素，帧率会明显掉下来。
"""

import math
import random

from . import settings as S

SPARK_COLORS = ("#fff6c8", "#ffd166", "#ff9a4a", "#ffffff")
BLOCK_COLOR = "#9fd8ff"

SPARK_POOL = 64          # 最多同时存在多少颗火花
RING_POOL = 12           # 最多同时存在多少个冲击环
TEXT_POOL = 8            # 最多同时弹出多少个伤害数字


class Effects:
    def __init__(self, canvas):
        self.c = canvas
        self.sparks = []
        self.rings = []
        self.texts = []
        self.projectiles = []

        # ---- 对象池 ----
        self._spark_free = []
        for _ in range(SPARK_POOL):
            item = canvas.create_oval(0, 0, 1, 1, fill="#ffffff", outline="",
                                      state="hidden", tags=("world",))
            self._spark_free.append({"item": item, "vx": 0.0, "vy": 0.0, "life": 0})

        self._ring_free = []
        for _ in range(RING_POOL):
            item = canvas.create_oval(0, 0, 1, 1, outline="#ffffff", width=3,
                                      state="hidden", tags=("world",))
            self._ring_free.append({"item": item, "x": 0.0, "y": 0.0,
                                    "r": 0.0, "growth": 0.0, "life": 0})

        self._text_free = []
        for _ in range(TEXT_POOL):
            item = canvas.create_text(0, 0, text="", fill="#ffffff",
                                      font=("Microsoft YaHei", 20, "bold"),
                                      state="hidden", tags=("world",))
            self._text_free.append({"item": item, "x": 0.0, "y": 0.0,
                                    "vy": 0.0, "life": 0})

        # 全屏闪白：默认隐藏，放必杀或 KO 时闪一下。
        # 注意：不要打 "world" 标签——切场景时会把整组世界元素设成 normal，闪白就会常亮。
        self.flash_item = canvas.create_rectangle(
            0, 0, S.WINDOW_WIDTH, S.WINDOW_HEIGHT, fill="#ffffff",
            outline="", stipple="gray25", state="hidden", tags=("fxflash",))
        self.flash_ttl = 0

    # ------------------------------------------------------------------ 池的取还
    def _take_spark(self, x, y, vx, vy, life, size, color):
        if not self._spark_free:
            return None
        part = self._spark_free.pop()
        c = self.c
        c.coords(part["item"], x - size, y - size, x + size, y + size)
        c.itemconfigure(part["item"], fill=color, state="normal")
        part["vx"], part["vy"], part["life"] = vx, vy, life
        self.sparks.append(part)
        return part

    def _take_ring(self, x, y, color, radius, growth, life):
        if self._ring_free:
            ring = self._ring_free.pop()
        else:
            ring = self.rings.pop(0)          # 池空了就把最老的回收
        c = self.c
        c.coords(ring["item"], x - radius, y - radius, x + radius, y + radius)
        c.itemconfigure(ring["item"], outline=color, state="normal")
        ring["x"], ring["y"], ring["r"] = x, y, radius
        ring["growth"], ring["life"] = growth, life
        self.rings.append(ring)
        return ring

    def _take_text(self, x, y, text, color):
        if not self._text_free:
            return None
        item = self._text_free.pop()
        c = self.c
        c.coords(item["item"], x, y)
        c.itemconfigure(item["item"], text=str(text), fill=color, state="normal")
        item["x"], item["y"], item["vy"], item["life"] = x, y, -1.8, 32
        self.texts.append(item)
        return item

    def _give_back(self, part, group, free):
        self.c.itemconfigure(part["item"], state="hidden")
        group.remove(part)
        free.append(part)

    # ------------------------------------------------------------------ 对外特效
    def clear(self):
        for part in list(self.sparks):
            self._give_back(part, self.sparks, self._spark_free)
        for ring in list(self.rings):
            self._give_back(ring, self.rings, self._ring_free)
        for text in list(self.texts):
            self._give_back(text, self.texts, self._text_free)
        for proj in self.projectiles:
            for item in proj["items"]:
                self.c.delete(item)
        self.projectiles.clear()
        self.flash_ttl = 0
        self.c.itemconfigure(self.flash_item, state="hidden")

    def flash(self, frames=6):
        self.flash_ttl = frames
        self.c.itemconfigure(self.flash_item, state="normal")

    def hit_spark(self, x, y, direction, color="#ffd166", power=1.0):
        """普通命中：一堆向前的火花 + 一个扩散的冲击环。"""
        count = int(5 + 5 * power)
        for _ in range(count):
            angle = random.uniform(-0.8, 0.8)
            if direction < 0:
                angle = math.pi - angle
            speed = random.uniform(3.0, 9.0) * (0.6 + power * 0.45)
            self._take_spark(x, y, math.cos(angle) * speed,
                             math.sin(angle) * speed - 1.2,
                             random.randint(10, 20),
                             random.uniform(2.0, 5.0),
                             random.choice(SPARK_COLORS))
        self._take_ring(x, y, color, radius=10.0, growth=3.6, life=9)

    def block_spark(self, x, y, direction, color=BLOCK_COLOR):
        """格挡：少量蓝色火花 + 一道蓝色弧环。"""
        for _ in range(5):
            angle = random.uniform(-0.6, 0.6)
            if direction < 0:
                angle = math.pi - angle
            speed = random.uniform(2.0, 5.0)
            self._take_spark(x, y, math.cos(angle) * speed,
                             math.sin(angle) * speed - 0.8,
                             random.randint(8, 15),
                             random.uniform(2.0, 3.6), BLOCK_COLOR)
        self._take_ring(x, y, BLOCK_COLOR, radius=8.0, growth=3.0, life=8)

    def super_burst(self, x, y, color):
        """必杀起手的爆气：两圈很快扩大的光环 + 白闪。"""
        self._take_ring(x, y, color, radius=6.0, growth=9.0, life=10)
        self._take_ring(x, y, "#ffffff", radius=2.0, growth=6.0, life=7)
        self.flash(5)

    def damage_text(self, x, y, amount, color):
        self._take_text(x, y, amount, color)

    def spawn_projectile(self, x, y, direction, color, damage, owner):
        """发射一颗气功波。owner 用来判断打谁。"""
        glow = self.c.create_oval(0, 0, 1, 1, fill=color, outline="",
                                  stipple="gray50", tags=("world",))
        core = self.c.create_oval(0, 0, 1, 1, fill="#ffffff", outline=color,
                                  width=3, tags=("world",))
        proj = {
            "items": (glow, core),
            "x": float(x), "y": float(y),
            "vx": direction * 11.0,
            "r": 17.0,
            "damage": damage,
            "owner": owner,
            "life": 90,
            "age": 0,
            "dead": False,
        }
        self.projectiles.append(proj)
        self._place(proj)
        return proj

    def _place(self, proj):
        glow, core = proj["items"]
        r = proj["r"]
        self.c.coords(glow, proj["x"] - r * 1.5, proj["y"] - r * 1.5,
                      proj["x"] + r * 1.5, proj["y"] + r * 1.5)
        self.c.coords(core, proj["x"] - r * 0.6, proj["y"] - r * 0.6,
                      proj["x"] + r * 0.6, proj["y"] + r * 0.6)

    def projectile_rect(self, proj):
        r = proj["r"] * 0.8
        return (proj["x"] - r, proj["y"] - r, proj["x"] + r, proj["y"] + r)

    def kill_projectile(self, proj):
        if proj["dead"]:
            return
        proj["dead"] = True
        for item in proj["items"]:
            self.c.delete(item)

    # ------------------------------------------------------------------ 每帧更新
    def update(self):
        c = self.c

        for part in list(self.sparks):
            part["vy"] += 0.45
            c.move(part["item"], part["vx"], part["vy"])
            part["vx"] *= 0.96
            part["life"] -= 1
            if part["life"] <= 0:
                self._give_back(part, self.sparks, self._spark_free)

        for ring in list(self.rings):
            ring["r"] += ring["growth"]
            ring["life"] -= 1
            c.coords(ring["item"], ring["x"] - ring["r"], ring["y"] - ring["r"],
                     ring["x"] + ring["r"], ring["y"] + ring["r"])
            if ring["life"] <= 0:
                self._give_back(ring, self.rings, self._ring_free)

        for text in list(self.texts):
            text["y"] += text["vy"]
            text["vy"] *= 0.94
            text["life"] -= 1
            c.coords(text["item"], text["x"], text["y"])
            if text["life"] <= 0:
                self._give_back(text, self.texts, self._text_free)

        # 气功波：往前飞，边飞边冒粒子
        for proj in list(self.projectiles):
            if proj["dead"]:
                self.projectiles.remove(proj)
                continue
            proj["x"] += proj["vx"]
            proj["age"] += 1
            proj["life"] -= 1
            proj["r"] = 17.0 + math.sin(proj["age"] * 0.4) * 2.0
            self._place(proj)
            if proj["age"] % 2 == 0:
                self._take_spark(proj["x"], proj["y"],
                                 -proj["vx"] * 0.12 + random.uniform(-1.2, 1.2),
                                 random.uniform(-1.4, 1.4),
                                 random.randint(6, 12),
                                 random.uniform(3.0, 6.0), "#ffffff")
            if proj["life"] <= 0 or not (0 <= proj["x"] <= S.WINDOW_WIDTH):
                self.kill_projectile(proj)

        if self.flash_ttl > 0:
            self.flash_ttl -= 1
            if self.flash_ttl <= 0:
                c.itemconfigure(self.flash_item, state="hidden")