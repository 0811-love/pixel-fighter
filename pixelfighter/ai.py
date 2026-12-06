"""简易电脑对手。

思路：每过一小段时间（mode_timer）重新"拿个主意"，
然后连续若干帧执行同一个主意，这样动作看起来不像抽风。
"""

import random

from . import settings as S


class AIController:
    def __init__(self, level="normal"):
        self.level = level
        self.mode = "approach"
        self.mode_timer = 0
        self.jumped = False

    # ------------------------------------------------------------------ 对外接口
    def decide(self, me, opponent):
        intent = {"move": 0, "crouch": False, "jump": False, "attack": None}
        if me.is_ko or opponent.is_ko:
            return intent

        dist = abs(opponent.x - me.x)
        toward = 1 if opponent.x > me.x else -1

        self.mode_timer -= 1
        if self.mode_timer <= 0:
            self._pick(me, opponent, dist, toward)

        if self.mode == "approach":
            intent["move"] = toward
        elif self.mode == "retreat":
            intent["move"] = -toward
        elif self.mode in ("block", "crouch"):
            intent["crouch"] = True
        elif self.mode == "attack":
            if dist <= 108:
                intent["attack"] = self._attack_choice(dist)
                if dist > 86:
                    intent["move"] = toward
            else:
                intent["move"] = toward
        elif self.mode == "special":
            # 气够了就隔空放必杀；太近反而容易被抓，所以贴脸时改成拳脚
            if dist < 110:
                intent["attack"] = "heavy"
            elif me.can_act():
                intent["attack"] = "special"
        elif self.mode == "jump":
            if me.on_ground and not self.jumped:
                intent["jump"] = True
                self.jumped = True
            if not me.on_ground:
                intent["move"] = toward
                # 快落地时补一脚
                if dist < 140 and me.vy > -4:
                    intent["attack"] = "kick"

        return intent

    # ------------------------------------------------------------------ 决策
    def _pick(self, me, opponent, dist, toward):
        r = random.random()
        hard = self.level == "hard"

        # 对手正在出招 → 有概率格挡
        if opponent.is_attacking and dist < 140:
            if r < (0.42 if hard else 0.26):
                self.mode = "block"
                self.mode_timer = random.randint(14, 28)
                return

        # 气槽满了 → 中远距离有概率直接放必杀
        if me.meter >= S.SPECIAL_COST and 110 < dist < 460:
            if r < (0.5 if hard else 0.3):
                self.mode = "special"
                self.mode_timer = random.randint(16, 26)
                return

        if dist < 100:
            if r < (0.42 if hard else 0.32):
                self.mode = "attack"
                self.mode_timer = random.randint(10, 20)
            elif r < 0.56:
                self.mode = "retreat"
                self.mode_timer = random.randint(10, 22)
            elif r < 0.68:
                self.mode = "block"
                self.mode_timer = random.randint(8, 18)
            else:
                self.mode = "attack"
                self.mode_timer = random.randint(8, 14)
        elif dist < 280:
            if r < 0.58:
                self.mode = "approach"
                self.mode_timer = random.randint(10, 22)
            elif r < 0.74:
                self.mode = "jump"
                self.mode_timer = random.randint(22, 32)
                self.jumped = False
            elif r < 0.88:
                self.mode = "retreat"
                self.mode_timer = random.randint(10, 20)
            else:
                self.mode = "crouch"
                self.mode_timer = random.randint(12, 22)
        else:
            if r < 0.82:
                self.mode = "approach"
                self.mode_timer = random.randint(14, 26)
            else:
                self.mode = "jump"
                self.mode_timer = random.randint(22, 32)
                self.jumped = False

    @staticmethod
    def _attack_choice(dist):
        if dist > 96:
            return "kick"          # 距离稍远就用腿，攻击范围长
        r = random.random()
        if r < 0.48:
            return "light"         # 轻拳快，适合压制
        if r < 0.78:
            return "heavy"
        return "kick"