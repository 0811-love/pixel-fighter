"""角色（Fighter）：状态机 + 物理 + 判定框 + 骨骼姿态。

这个模块是纯 Python 逻辑，不引用任何绘图库，方便单独测试和阅读。
画面上长什么样，由 sprites.py 决定。
"""

import math

from . import settings as S


# 三种招式：帧数按 60FPS 计算
#   startup  出招前摇（还没判定）
#   active   判定生效帧（只有这几帧能打到人）
#   recovery 收招后摇（不能操作）
ATTACKS = {
    "light": {
        "label": "轻拳",
        "startup": 3,
        "active": 4,
        "recovery": 8,
        "damage": 6,
        "reach": 68,
        "box_top": -104,      # 判定框相对脚底的高度（负数是往上）
        "box_height": 32,     # -104 ~ -72，打不到蹲下的人
        "hitstun": 13,
        "blockstun": 8,
        "knockback": 4.2,
        "hitstop": 4,
    },
    "heavy": {
        "label": "重拳",
        "startup": 8,
        "active": 5,
        "recovery": 17,
        "damage": 13,
        "reach": 82,
        "box_top": -108,      # -108 ~ -64，同样打不到蹲下的人
        "box_height": 44,
        "hitstun": 22,
        "blockstun": 12,
        "knockback": 7.5,
        "hitstop": 8,
    },
    "kick": {
        "label": "踢腿",
        "startup": 7,
        "active": 6,
        "recovery": 16,
        "damage": 10,
        "reach": 96,
        "box_top": -78,       # -78 ~ -20，能踢到蹲下的人
        "box_height": 58,
        "hitstun": 18,
        "blockstun": 11,
        "knockback": 6.0,
        "hitstop": 6,
    },
    # 必杀技：不靠拳脚，而是打出一颗气功波（飞行道具）
    "special": {
        "label": "必杀·气功波",
        "startup": 14,        # 前摇较长，硬拼会吃亏
        "active": 1,
        "recovery": 24,
        "damage": 22,
        "reach": 0,           # 本体没有近身判定，伤害靠飞行道具
        "box_top": -100,
        "box_height": 40,
        "hitstun": 26,
        "blockstun": 14,
        "knockback": 8.5,
        "hitstop": 10,
        "cost": S.SPECIAL_COST,
        "projectile": True,   # 标记：这一招会发射飞行道具
    },
}


def rects_overlap(a, b):
    """两个矩形 (left, top, right, bottom) 是否相交。"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _rotate(point, ox, oy, angle):
    """把 point 绕 (ox, oy) 旋转 angle 弧度。"""
    ca, sa = math.cos(angle), math.sin(angle)
    dx, dy = point[0] - ox, point[1] - oy
    return [ox + dx * ca - dy * sa, oy + dx * sa + dy * ca]


class Fighter:
    """一名角色。

    state 取值：
        idle      站立
        walk      向前走
        back      后退（同时也是格挡姿势）
        jump      空中
        crouch    蹲下
        attack    出招中
        hurt      受击硬直
        blockstun 格挡硬直
        ko        倒地
    """

    def __init__(self, name, start_x, facing=1, accent="#ffd166"):
        self.name = name
        self.start_x = float(start_x)
        self.start_facing = facing
        self.accent = accent
        self.reset()

    # ------------------------------------------------------------------ 生命周期
    def reset(self):
        self.x = self.start_x
        self.y = float(S.FLOOR_Y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = self.start_facing
        self.on_ground = True

        self.max_health = S.MAX_HEALTH
        self.health = self.max_health
        self.trail_health = float(self.max_health)   # 血条上缓慢回落的“残影”

        self.state = "idle"
        self.attack = None
        self.attack_frame = 0
        self.has_hit = False
        self.hitstun = 0
        self.blockstun = 0
        self.anim = 0.0        # 动画计时器（用于呼吸、走路摆动）
        self.combo = 0         # 当前连击数
        self.flash = 0         # 受击闪白剩余帧

        self.meter = 0.0       # 气槽，攒够 SPECIAL_COST 才能放必杀
        self.pending_projectile = False   # 本帧要发射一颗气功波（由 app 处理）

    # ------------------------------------------------------------------ 状态查询
    @property
    def is_ko(self):
        return self.health <= 0

    @property
    def is_attacking(self):
        return self.attack is not None

    @property
    def is_blocking(self):
        return self.state in ("back", "blockstun")

    def can_act(self):
        return (not self.is_ko) and self.hitstun <= 0 and self.blockstun <= 0 and self.attack is None

    # ------------------------------------------------------------------ 判定框
    def hurt_rect(self):
        """受击框：站立时很高，蹲下时只有 70 高（正好躲开拳头）。"""
        height = 70 if self.state == "crouch" else 112
        return (self.x - S.FIGHTER_HALF_WIDTH, self.y - height,
                self.x + S.FIGHTER_HALF_WIDTH, self.y)

    def attack_rect(self):
        """攻击框；只有判定生效的那几帧才返回，其余时候返回 None。"""
        if self.attack is None:
            return None
        data = ATTACKS[self.attack]
        if data.get("projectile"):
            return None       # 必杀靠飞行道具打人，本体没有近身判定
        if not (data["startup"] <= self.attack_frame < data["startup"] + data["active"]):
            return None
        reach = data["reach"]
        if self.facing > 0:
            left = self.x + 14
            right = left + reach
        else:
            right = self.x - 14
            left = right - reach
        top = self.y + data["box_top"]
        return (left, top, right, top + data["box_height"])

    # ------------------------------------------------------------------ 行为
    def start_attack(self, name):
        if name not in ATTACKS or not self.can_act():
            return False
        data = ATTACKS[name]
        cost = data.get("cost", 0)
        if cost and self.meter < cost:
            return False           # 气不够，放不出来
        if cost:
            self.meter -= cost
        self.attack = name
        self.attack_frame = 0
        self.has_hit = False
        self.state = "attack"
        return True

    def add_meter(self, amount):
        """攒气，满了就是 METER_MAX。"""
        self.meter = min(float(S.METER_MAX), self.meter + amount)

    def spend_all_meter(self):
        self.meter = 0.0

    def take_hit(self, data, blocked, push_dir):
        """受击结算，返回实际掉血量。"""
        if blocked:
            damage = max(1, int(round(data["damage"] * 0.18)))
            self.health = max(0, self.health - damage)
            self.blockstun = data["blockstun"]
            self.state = "blockstun"
            self.vx = push_dir * data["knockback"] * 0.5
            return damage

        damage = data["damage"]
        self.health = max(0, self.health - damage)
        self.hitstun = data["hitstun"]
        self.state = "hurt"
        self.vx = push_dir * data["knockback"]
        # 挨打会打断自己正在出的招
        self.attack = None
        self.attack_frame = 0
        self.has_hit = False
        self.flash = 5
        return damage

    # ------------------------------------------------------------------ 每帧更新
    def update(self, intent, opponent):
        self.anim += 1.0
        if self.flash > 0:
            self.flash -= 1
        if self.trail_health > self.health:
            self.trail_health = max(self.health, self.trail_health - 0.55)
        else:
            self.trail_health = float(self.health)

        # 倒地：只做下落和滑行
        if self.is_ko:
            self.state = "ko"
            self.attack = None
            self.vx *= 0.86
            self._physics()
            return

        # 受击硬直：完全不能操作
        if self.hitstun > 0:
            self.hitstun -= 1
            self.state = "hurt"
            self.vx *= 0.90
            self._physics()
            return

        # 格挡硬直
        if self.blockstun > 0:
            self.blockstun -= 1
            self.state = "blockstun"
            self.vx *= 0.82
            self._physics()
            return

        # 出招中：推进招式帧
        if self.attack is not None:
            data = ATTACKS[self.attack]
            total = data["startup"] + data["active"] + data["recovery"]
            self.attack_frame += 1
            # 必杀技：前摇结束的那一帧把气功波打出去
            if data.get("projectile") and self.attack_frame == data["startup"]:
                self.pending_projectile = True
            if self.attack_frame >= total:
                self.attack = None
                self.attack_frame = 0
                self.state = "idle"
            else:
                self.state = "attack"
            if self.on_ground:
                self.vx *= 0.72
            self._physics()
            return

        # 面向对手（只有站在地上才能转身）
        if self.on_ground:
            self.facing = 1 if opponent.x >= self.x else -1

        # 起跳
        if intent["jump"] and self.on_ground:
            self.vy = S.JUMP_VELOCITY
            self.on_ground = False

        # 出招：一旦成功开始，这一帧就只推进招式
        if intent["attack"] and self.start_attack(intent["attack"]):
            self._physics()
            return

        # 移动与姿态
        move = intent["move"]
        if move:
            if not self.on_ground:
                speed = S.AIR_SPEED
            elif move == self.facing:
                speed = S.WALK_SPEED
            else:
                speed = S.BACK_SPEED
            self.vx = move * speed
            if not self.on_ground:
                self.state = "jump"
            else:
                self.state = "walk" if move == self.facing else "back"
        else:
            self.vx = 0.0
            if not self.on_ground:
                self.state = "jump"
            elif intent["crouch"]:
                self.state = "crouch"
            else:
                self.state = "idle"

        self._physics()

    def _physics(self):
        # 垂直
        if self.on_ground:
            self.y = float(S.FLOOR_Y)
        else:
            self.vy += S.GRAVITY
            self.y += self.vy
            if self.y >= S.FLOOR_Y:
                self.y = float(S.FLOOR_Y)
                self.vy = 0.0
                self.on_ground = True
                if self.attack is None and self.hitstun <= 0 and self.blockstun <= 0 and not self.is_ko:
                    self.state = "idle"

        # 水平
        self.x += self.vx
        lo = S.STAGE_LEFT + S.FIGHTER_HALF_WIDTH
        hi = S.STAGE_RIGHT - S.FIGHTER_HALF_WIDTH
        if self.x < lo:
            self.x = lo
        elif self.x > hi:
            self.x = hi

    # ------------------------------------------------------------------ 姿态
    def _extend(self, data):
        """招式伸展程度：0 收招、1 完全打出。用来驱动动画。"""
        frame = self.attack_frame
        if frame < data["startup"]:
            return (frame + 1) / float(data["startup"])
        if frame < data["startup"] + data["active"]:
            return 1.0
        rest = frame - data["startup"] - data["active"]
        return max(0.0, 1.0 - (rest + 1) / float(data["recovery"]))

    def pose(self):
        """算出这一帧的关节点，返回 dict。纯几何计算。"""
        f = self.facing
        x, y = self.x, self.y
        breathe = math.sin(self.anim * 0.09) * 1.6
        swing = math.sin(self.anim * 0.20)

        hip = [x, y - 52 + breathe * 0.3]
        neck = [x, y - 96 + breathe]
        head = [x + f * 3, y - 114 + breathe]
        front_hand = [x + f * 20, y - 84 + breathe]
        back_hand = [x + f * 8, y - 92 + breathe]
        front_foot = [x + f * 22, y]
        back_foot = [x - f * 26, y]

        state = self.state
        if state == "crouch":
            # 蹲下：整个人压下去，头低到拳头够不着
            hip[1] += 28
            neck[1] += 36
            head[1] += 42
            front_hand[1] += 16
            back_hand[1] += 16
            front_foot = [x + f * 26, y]
            back_foot = [x - f * 20, y]
        elif state == "walk":
            front_foot = [x + f * 22 + swing * 13 * f, y - max(0.0, swing) * 7]
            back_foot = [x - f * 26 - swing * 13 * f, y - max(0.0, -swing) * 7]
            hip[1] -= abs(swing) * 2.5
            back_hand = [x - f * 2, y - 92 + breathe]
        elif state == "back":
            front_foot = [x + f * 20 - swing * 6, y]
            back_foot = [x - f * 32 + swing * 6, y]
            front_hand = [x + f * 22, y - 90 + breathe]
            back_hand = [x + f * 16, y - 84 + breathe]
            hip[1] += 2
        elif state == "jump":
            front_foot = [x + f * 28, y - 20]
            back_foot = [x - f * 12, y - 38]
            front_hand = [x + f * 28, y - 90]
            back_hand = [x + f * 2, y - 104]
        elif state == "hurt":
            head[0] -= f * 16
            neck[0] -= f * 10
            hip[0] -= f * 3
            front_hand = [x - f * 12, y - 104]
            back_hand = [x - f * 24, y - 84]
            front_foot = [x + f * 12, y]
            back_foot = [x - f * 32, y]
        elif state == "blockstun":
            front_hand = [x + f * 24, y - 100]
            back_hand = [x + f * 18, y - 92]
            hip[1] += 3
        elif state == "attack" and self.attack:
            data = ATTACKS[self.attack]
            e = self._extend(data)
            if self.attack == "special":
                # 气功波：蓄力时后仰，推出时双手前伸、身体前压
                reach = 20 + 46 * e
                front_hand = [x + f * reach, y - 82]
                back_hand = [x + f * (reach - 12), y - 90]
                neck[0] -= f * 5 * (1 - e)
                head[0] -= f * 7 * (1 - e)
                hip[1] -= 3 * e
                front_foot = [x + f * 30, y]
                back_foot = [x - f * 32, y]
            elif self.attack == "kick":
                reach = data["reach"] * 0.92
                front_foot = [x + f * (20 + reach * e), y - 54 * e]
                back_foot = [x - f * 16, y]
                hip[1] -= 5 * e
                neck[0] -= f * 7 * e
                head[0] -= f * 7 * e
                front_hand = [x - f * 4, y - 100]
                back_hand = [x - f * 18, y - 86]
            else:
                reach = data["reach"] * 0.90
                lift = 8 if self.attack == "heavy" else 0
                front_hand = [x + f * (22 + reach * e), y - 84 + breathe - lift * e]
                back_hand = [x + f * 2, y - 92 + breathe]
                neck[0] += f * 7 * e
                head[0] += f * 9 * e
                hip[0] += f * 3 * e
                front_foot = [x + f * 24, y]
                back_foot = [x - f * 28, y]

        joints = {
            "hip": hip,
            "neck": neck,
            "head": head,
            "front_hand": front_hand,
            "back_hand": back_hand,
            "front_foot": front_foot,
            "back_foot": back_foot,
        }

        # 倒地：把整个人绕脚跟附近旋转，躺到地上
        if state == "ko":
            angle = math.radians(-80 * f)
            ox, oy = x, y - 10
            for key in joints:
                joints[key] = _rotate(joints[key], ox, oy, angle)
        return joints