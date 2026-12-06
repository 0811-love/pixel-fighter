"""游戏主体：窗口、主循环、回合流程。

运行入口见项目根目录的 main.py。
"""

import sys
import time
import tkinter as tk

from . import settings as S
from . import ui
from .ai import AIController
from .effects import Effects
from .fighter import ATTACKS, Fighter, rects_overlap
from .sprites import FighterSprite

# 键位：用 tkinter 的 keysym（小写）
P1_KEYS = {
    "left": "a", "right": "d", "jump": "w", "crouch": "s",
    "light": "f", "heavy": "g", "kick": "h", "special": "r",
}
P2_KEYS = {
    "left": "left", "right": "right", "jump": "up", "crouch": "down",
    "light": "j", "heavy": "k", "kick": "l", "special": "o",
}

ATTACK_KEYS = ("light", "heavy", "kick", "special")


class InputBuffer:
    """输入缓冲：在硬直结束前几帧按下的键也会被记住并生效。"""

    TTL = 6

    def __init__(self):
        self.attack = None
        self.attack_ttl = 0
        self.jump_ttl = 0

    def press_attack(self, name):
        self.attack = name
        self.attack_ttl = self.TTL

    def press_jump(self):
        self.jump_ttl = self.TTL

    def take(self):
        attack = self.attack if self.attack_ttl > 0 else None
        jump = self.jump_ttl > 0
        if attack:
            self.attack = None
            self.attack_ttl = 0
        if jump:
            self.jump_ttl = 0
        return attack, jump

    def tick(self):
        if self.attack_ttl > 0:
            self.attack_ttl -= 1
        if self.jump_ttl > 0:
            self.jump_ttl -= 1


class GameApp:
    def __init__(self, root):
        self.root = root
        self.canvas = tk.Canvas(root, width=S.WINDOW_WIDTH, height=S.WINDOW_HEIGHT,
                                bg="#0b0812", highlightthickness=0)
        self.canvas.pack()

        # 两名角色
        self.p1 = Fighter("PLAYER 1", S.WINDOW_WIDTH * 0.36, 1, S.P1_ACCENT)
        self.p2 = Fighter("PLAYER 2", S.WINDOW_WIDTH * 0.64, -1, S.P2_ACCENT)

        # 画面元素（顺序决定叠放层级：背景 → 角色 → 特效 → HUD → 菜单）
        ui.build_background(self.canvas)
        self.sprites = (
            FighterSprite(self.canvas, self.p1, S.P1_MAIN, S.P1_DARK,
                          S.P1_ACCENT, S.P1_SKIN, S.P1_HAIR),
            FighterSprite(self.canvas, self.p2, S.P2_MAIN, S.P2_DARK,
                          S.P2_ACCENT, S.P2_SKIN, S.P2_HAIR),
        )
        self.effects = Effects(self.canvas)
        self.hud = ui.Hud(self.canvas)
        ui.build_menu(self.canvas)

        # 运行状态
        self.ai = AIController("normal")
        self.buffers = (InputBuffer(), InputBuffer())
        self.pressed = set()
        self.mode = "ai"
        self.state = "menu"
        self.wins = [0, 0]
        self.round_no = 1
        self.timer = float(S.ROUND_TIME)
        self.state_timer = 0
        self.hitstop = 0
        self.banner_text = ""
        self.banner_timer = 0
        self.hint = ""
        self.running = True
        self.acc = 0.0
        self.last_time = time.perf_counter()

        root.bind("<KeyPress>", self.on_key_press)
        root.bind("<KeyRelease>", self.on_key_release)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self.show_menu()

    # ------------------------------------------------------------------ 界面切换
    def show_menu(self):
        self.state = "menu"
        self.banner_text = ""
        self.banner_timer = 0
        self.hint = ""
        self.effects.clear()
        self.canvas.itemconfigure("world", state="hidden")
        self.canvas.itemconfigure("hud", state="hidden")
        self.canvas.itemconfigure("menu", state="normal")

    def start_match(self, mode):
        """mode: "2p" 双人 / "ai" 人机普通 / "ai_hard" 人机困难"""
        self.mode = "2p" if mode == "2p" else "ai"
        self.ai.level = "hard" if mode == "ai_hard" else "normal"
        self.wins = [0, 0]
        self.round_no = 1
        self.begin_round()

    def begin_round(self):
        self.p1.reset()
        self.p2.reset()
        self.buffers = (InputBuffer(), InputBuffer())
        self.pressed.clear()
        self.effects.clear()
        self.timer = float(S.ROUND_TIME)
        self.hitstop = 0
        self.state = "intro"
        self.state_timer = 90
        self.hint = ""
        self.set_banner("ROUND %d" % self.round_no, 90)
        self.canvas.itemconfigure("menu", state="hidden")
        self.canvas.itemconfigure("world", state="normal")
        self.canvas.itemconfigure("hud", state="normal")

    def set_banner(self, text, frames=60):
        self.banner_text = text
        self.banner_timer = frames

    # ------------------------------------------------------------------ 输入
    def on_key_press(self, event):
        key = event.keysym.lower()
        if key in self.pressed:
            return          # 长按产生的重复事件，忽略
        self.pressed.add(key)

        if key == "escape":
            self.close()
            return

        if self.state == "menu":
            if key in ("1", "kp_1"):
                self.start_match("2p")
            elif key in ("2", "kp_2"):
                self.start_match("ai")
            elif key in ("3", "kp_3"):
                self.start_match("ai_hard")
        elif self.state == "match_end":
            if key == "r":
                self.show_menu()
            elif key in ("1", "kp_1"):
                self.start_match("2p")
            elif key in ("2", "kp_2"):
                self.start_match("ai")
        elif self.state == "fight":
            self._buffer_key("p1", key)
            if self.mode == "2p":
                self._buffer_key("p2", key)

    def on_key_release(self, event):
        self.pressed.discard(event.keysym.lower())

    def _buffer_key(self, who, key):
        mapping = P1_KEYS if who == "p1" else P2_KEYS
        buf = self.buffers[0] if who == "p1" else self.buffers[1]
        if key == mapping["jump"]:
            buf.press_jump()
            return
        for name in ATTACK_KEYS:
            if key == mapping[name]:
                buf.press_attack(name)
                return

    @staticmethod
    def _empty_intent():
        return {"move": 0, "crouch": False, "jump": False, "attack": None}

    def _intent_from_keys(self, mapping, buf):
        buf.tick()
        move = 0
        if mapping["left"] in self.pressed:
            move -= 1
        if mapping["right"] in self.pressed:
            move += 1
        attack, jump = buf.take()
        return {
            "move": move,
            "crouch": mapping["crouch"] in self.pressed,
            "jump": jump,
            "attack": attack,
        }

    def read_intents(self):
        if self.state != "fight":
            return self._empty_intent(), self._empty_intent()
        p1_intent = self._intent_from_keys(P1_KEYS, self.buffers[0])
        if self.mode == "2p":
            p2_intent = self._intent_from_keys(P2_KEYS, self.buffers[1])
        else:
            p2_intent = self.ai.decide(self.p2, self.p1)
        return p1_intent, p2_intent

    # ------------------------------------------------------------------ 战斗结算
    def separate(self):
        """两个人不要叠在一起（都在空中时允许交叉跳跃）。"""
        a, b = self.p1, self.p2
        if not (a.on_ground and b.on_ground):
            return
        gap = abs(a.x - b.x)
        min_gap = S.FIGHTER_HALF_WIDTH * 2
        if gap >= min_gap:
            return
        push = (min_gap - gap) / 2.0
        if a.x <= b.x:
            a.x -= push
            b.x += push
        else:
            a.x += push
            b.x -= push
        lo = S.STAGE_LEFT + S.FIGHTER_HALF_WIDTH
        hi = S.STAGE_RIGHT - S.FIGHTER_HALF_WIDTH
        a.x = max(lo, min(hi, a.x))
        b.x = max(lo, min(hi, b.x))

    def resolve_hits(self):
        for attacker, defender in ((self.p1, self.p2), (self.p2, self.p1)):
            if not attacker.is_attacking or attacker.has_hit:
                continue
            box = attacker.attack_rect()
            if box is None:
                continue
            if not rects_overlap(box, defender.hurt_rect()):
                continue

            attacker.has_hit = True
            data = ATTACKS[attacker.attack]
            blocked = defender.is_blocking and not defender.is_ko
            push = 1.0 if attacker.facing > 0 else -1.0
            damage = defender.take_hit(data, blocked, push)

            # 气槽：打中的一方攒一点，挨打的一方也攒（拳皇就是这样反打的）
            attacker.add_meter(S.METER_GAIN_HIT * 0.5 if blocked else S.METER_GAIN_HIT)
            defender.add_meter(S.METER_GAIN_BLOCK if blocked else S.METER_GAIN_TAKE)

            cx = (box[0] + box[2]) / 2.0
            cy = (box[1] + box[3]) / 2.0
            if blocked:
                self.effects.block_spark(cx, cy, push)
                self.hitstop = max(self.hitstop, 3)
            else:
                attacker.combo += 1
                power = min(1.6, 0.6 + data["damage"] / 12.0)
                self.effects.hit_spark(cx, cy, push, attacker.accent, power)
                self.effects.damage_text(cx, cy - 24, damage, attacker.accent)
                self.hitstop = max(self.hitstop, data["hitstop"])

    def update_combo(self):
        for attacker, defender in ((self.p1, self.p2), (self.p2, self.p1)):
            if attacker.combo > 0 and defender.hitstun <= 0:
                attacker.combo = 0

    # ------------------------------------------------------------------ 必杀：气功波
    def spawn_projectiles(self):
        """谁的气功波前摇走完了，就在他手前方生成一颗。"""
        data = ATTACKS["special"]
        for fighter in (self.p1, self.p2):
            if not fighter.pending_projectile:
                continue
            fighter.pending_projectile = False
            color = S.P1_ACCENT if fighter is self.p1 else S.P2_ACCENT
            x = fighter.x + fighter.facing * 48
            y = fighter.y - 78
            self.effects.spawn_projectile(x, y, fighter.facing, color,
                                          data["damage"], fighter)
            self.effects.super_burst(x, y, color)

    def resolve_projectiles(self):
        """飞行道具打人：碰到谁就算谁挨打。"""
        data = ATTACKS["special"]
        for proj in list(self.effects.projectiles):
            if proj["dead"]:
                continue
            target = self.p2 if proj["owner"] is self.p1 else self.p1
            if target.is_ko:
                continue
            box = self.effects.projectile_rect(proj)
            if not rects_overlap(box, target.hurt_rect()):
                continue

            blocked = target.is_blocking
            push = 1.0 if proj["vx"] > 0 else -1.0
            damage = target.take_hit(data, blocked, push)
            proj["owner"].add_meter(S.METER_GAIN_HIT)
            target.add_meter(S.METER_GAIN_BLOCK if blocked else S.METER_GAIN_TAKE)
            cx, cy = proj["x"], proj["y"]
            if blocked:
                self.effects.block_spark(cx, cy, push)
                self.hitstop = max(self.hitstop, 4)
            else:
                self.effects.hit_spark(cx, cy, push, proj["owner"].accent, 1.5)
                self.effects.damage_text(cx, cy - 26, damage, proj["owner"].accent)
                self.hitstop = max(self.hitstop, data["hitstop"])
            self.effects.kill_projectile(proj)

    # ------------------------------------------------------------------ 回合流程
    def end_round(self):
        self.state = "round_end"
        self.state_timer = 130
        p1_down = self.p1.is_ko
        p2_down = self.p2.is_ko

        if p1_down and p2_down:
            result = "draw"
        elif p2_down:
            result = "p1"
        elif p1_down:
            result = "p2"
        elif self.p1.health > self.p2.health:
            result = "p1"
        elif self.p2.health > self.p1.health:
            result = "p2"
        else:
            result = "draw"

        if result == "p1":
            self.wins[0] += 1
        elif result == "p2":
            self.wins[1] += 1

        self.set_banner("K.O." if (p1_down or p2_down) else "TIME UP", 130)

    def next_round(self):
        finished = (self.wins[0] >= S.ROUNDS_TO_WIN
                    or self.wins[1] >= S.ROUNDS_TO_WIN
                    or self.round_no >= S.ROUNDS_TO_WIN * 2 - 1)
        if finished:
            self.end_match()
        else:
            self.round_no += 1
            self.begin_round()

    def end_match(self):
        self.state = "match_end"
        if self.wins[0] > self.wins[1]:
            text = "PLAYER 1 WINS!"
        elif self.wins[1] > self.wins[0]:
            text = "PLAYER 2 WINS!"
        else:
            text = "DRAW GAME"
        self.hint = "按 R 返回菜单　·　按 1 / 2 再来一局"
        self.set_banner(text, -1)      # -1 表示一直显示

    # ------------------------------------------------------------------ 主循环
    def update(self):
        if self.state == "menu":
            return

        if self.banner_timer > 0:
            self.banner_timer -= 1

        # 命中定格：双方都停住几帧，打击感更强
        if self.hitstop > 0:
            self.hitstop -= 1
            self.effects.update()
            return

        if self.state in ("intro", "fight", "round_end"):
            intent1, intent2 = self.read_intents()
            self.p1.update(intent1, self.p2)
            self.p2.update(intent2, self.p1)
            self.separate()
            self.resolve_hits()
            self.spawn_projectiles()
            self.resolve_projectiles()
            self.update_combo()
        elif self.state == "match_end":
            self.p1.update(self._empty_intent(), self.p2)
            self.p2.update(self._empty_intent(), self.p1)

        self.effects.update()

        if self.state == "intro":
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.state = "fight"
                self.set_banner("FIGHT!", 45)
        elif self.state == "fight":
            self.timer = max(0.0, self.timer - S.FRAME_TIME)
            if self.p1.is_ko or self.p2.is_ko or self.timer <= 0.0:
                self.end_round()
        elif self.state == "round_end":
            self.state_timer -= 1
            if self.state_timer <= 0:
                self.next_round()

    def render(self):
        for sprite in self.sprites:
            sprite.sync()
        self.hud.sync(self)
        self.canvas.tag_raise("hud")
        if self.state == "menu":
            self.canvas.tag_raise("menu")

    def loop(self):
        if not self.running:
            return
        try:
            now = time.perf_counter()
            elapsed = min(0.25, now - self.last_time)
            self.last_time = now
            self.acc += elapsed
            steps = 0
            # 固定步长，保证物理稳定；掉帧时最多补 4 步，避免卡顿雪崩
            while self.acc >= S.FRAME_TIME and steps < 4:
                self.update()
                self.acc -= S.FRAME_TIME
                steps += 1
            self.render()
            work = time.perf_counter() - now
        except tk.TclError:
            return
        # 按「这一帧还剩多少时间」安排下一帧，尽量贴住 60 FPS
        delay = int(round((S.FRAME_TIME - work) * 1000))
        self.root.after(max(1, min(delay, 16)), self.loop)

    def close(self):
        self.running = False
        release_timer_resolution()
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def disable_ime(root):
    """关掉窗口的中文输入法。

    不关的话，玩游戏按方向键 / 字母时会弹出候选框，直接盖在画面上。
    （只对 Windows 有效，其他系统什么也不做。）
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes
        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.imm32.ImmAssociateContext(hwnd, 0)
    except Exception:
        pass


def boost_timer_resolution():
    """把系统定时器精度提到 1ms。

    Windows 默认的定时器精度是 15.6ms，tkinter 的 after() 也就按这个粒度排队，
    帧率会被压在 50 出头。提高精度后 after(1) 才真的接近 1ms，游戏才能稳 60 帧。
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)
        return True
    except Exception:
        return False


def release_timer_resolution():
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.winmm.timeEndPeriod(1)
    except Exception:
        pass


def main():
    boost_timer_resolution()
    root = tk.Tk()
    root.title(S.WINDOW_TITLE)
    root.resizable(False, False)
    root.configure(bg="#0b0812")

    game = GameApp(root)
    disable_ime(root)

    width, height = S.WINDOW_WIDTH, S.WINDOW_HEIGHT
    screen_w, screen_h = root.winfo_screenwidth(), root.winfo_screenheight()
    left = max(0, (screen_w - width) // 2)
    top = max(0, (screen_h - height) // 3)
    root.geometry("%dx%d+%d+%d" % (width, height, left, top))

    game.last_time = time.perf_counter()
    root.after(0, game.loop)
    root.mainloop()