"""性能测试：关掉窗口，连续跑若干帧，看单帧耗时。

用法（在项目根目录）：
    python tools/bench.py
"""

import os
import sys
import time
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pixelfighter.app import GameApp


def main():
    root = tk.Tk()
    root.withdraw()
    game = GameApp(root)
    game.start_match("ai")

    for _ in range(120):            # 预热 + 跳过 ROUND 1
        game.update()
        game.render()

    frames = 600
    started = time.perf_counter()
    for _ in range(frames):
        game.update()
        game.render()
    elapsed = time.perf_counter() - started

    per_frame = elapsed / frames * 1000
    print("跑了 %d 帧，用时 %.3f 秒" % (frames, elapsed))
    print("单帧耗时 %.2f ms  →  理论上限 %.0f FPS" % (per_frame, 1000 / per_frame))
    print("（游戏按 60 FPS 跑，单帧预算 16.7 ms，留出足够余量即可）")
    root.destroy()


if __name__ == "__main__":
    main()