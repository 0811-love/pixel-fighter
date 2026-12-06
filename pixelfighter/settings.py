"""全局配置：窗口尺寸、物理参数、战斗数值、界面配色。

想改手感就改这里，不用动逻辑代码。
"""

# ---------- 窗口 ----------
WINDOW_TITLE = "像素拳皇 Pixel Fighter"
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 540
FPS = 60
FRAME_TIME = 1.0 / FPS

# ---------- 场地 ----------
FLOOR_Y = 452                 # 地面高度（角色脚底所在的 y）
STAGE_LEFT = 40               # 可活动区域的左边界
STAGE_RIGHT = WINDOW_WIDTH - 40
FIGHTER_HALF_WIDTH = 26       # 角色半宽，用于防止两个人重叠

# ---------- 物理 ----------
GRAVITY = 0.86                # 每帧重力加速度
JUMP_VELOCITY = -15.6         # 起跳初速度（负数表示向上）
WALK_SPEED = 3.7              # 向前走速度
BACK_SPEED = 3.0              # 后退速度（同时也是格挡速度）
AIR_SPEED = 3.2               # 空中横向速度

# ---------- 规则 ----------
MAX_HEALTH = 120              # 每条血的血量
ROUND_TIME = 60               # 单回合时间（秒）
ROUNDS_TO_WIN = 2             # 先赢几回合算赢得比赛（三局两胜）

# ---------- 气槽（拳皇里的 POWER 槽）----------
METER_MAX = 100               # 气槽上限
SPECIAL_COST = 50             # 放一次必杀要多少气
METER_GAIN_HIT = 7            # 打中对手加气
METER_GAIN_TAKE = 9           # 自己挨打也加气
METER_GAIN_BLOCK = 4          # 格挡成功加气

# ---------- 场景配色 ----------
SKY_TOP = "#141026"
SKY_MID = "#3b2450"
SKY_LOW = "#7a3a5c"
MOON = "#f2e6c2"
CITY_FAR = "#2a1e40"
CITY_NEAR = "#180f26"
WINDOW_LAMP = "#ffd479"
FLOOR_COLOR = "#2c2138"
FLOOR_EDGE = "#6a4f86"
FLOOR_LINE = "#382a47"

# ---------- 角色配色 ----------
P1_MAIN = "#e24854"
P1_DARK = "#7a1f2a"
P1_ACCENT = "#ffd166"

P2_MAIN = "#4a98ec"
P2_DARK = "#1e3c78"
P2_ACCENT = "#8ef0ff"

# 皮肤和头发（像素小人的脸）
P1_SKIN = "#e8b78e"
P2_SKIN = "#f2c9a2"
P1_HAIR = "#2b2333"
P2_HAIR = "#221c2b"

# ---------- 界面配色 ----------
TEXT = "#f5f0ff"
TEXT_DIM = "#a89ec0"
PANEL = "#1a1226"
PANEL_EDGE = "#5c4180"
HP_GREEN = "#4dd47a"
HP_YELLOW = "#f2c14e"
HP_RED = "#e24854"