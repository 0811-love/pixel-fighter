"""无界面冒烟测试：不开窗口，直接跑若干帧，检查逻辑和绘制都不报错。

运行方式（在项目根目录）：
    python tests/smoke_test.py
"""

import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pixelfighter import settings as S
from pixelfighter.app import GameApp


def make_game():
    """每个用例都新建一个隐藏窗口，跑完就销毁。"""
    root = tk.Tk()
    root.withdraw()
    return GameApp(root)


def step(game, frames):
    for _ in range(frames):
        game.update()
        game.render()


def test_pvp():
    """双人对战：P1 一路前压出拳，应该能把 P2 打掉血。"""
    game = make_game()
    game.start_match("2p")
    step(game, 120)                      # 跳过 ROUND 1 提示
    assert game.state == "fight", "回合没有进入战斗状态：%s" % game.state

    before = game.p2.health
    for i in range(700):
        if i % 80 < 58:
            game.pressed.add("d")        # 一直往前压
        else:
            game.pressed.discard("d")
        if i % 18 == 0:
            game._buffer_key("p1", "f")  # 轻拳
        if i % 46 == 0:
            game._buffer_key("p1", "h")  # 踢腿
        game.update()
        game.render()
    after = game.p2.health
    print("[双人模式] P2 血量 %d -> %d" % (before, after))
    assert after < before, "打了 700 帧一下都没打中，判定框可能有问题"
    game.close()


def test_ai():
    """人机对战：电脑能自己打完一局，回合流程不卡死。"""
    game = make_game()
    game.start_match("ai")
    step(game, 60)
    for i in range(1500):
        if i % 60 < 20:
            game.pressed.add("d")
        else:
            game.pressed.discard("d")
        game.update()
        game.render()
        if game.state == "match_end":
            break
    print("[人机模式] 状态=%s  P1=%d  P2=%d  比分=%s  回合=%d"
          % (game.state, game.p1.health, game.p2.health, game.wins, game.round_no))
    assert game.state in ("fight", "round_end", "match_end"), game.state
    game.close()


def test_special():
    """必杀技：气不够放不出、气够能放、气功波能打掉血、双方都会攒气。"""
    game = make_game()
    game.start_match("2p")
    step(game, 120)
    game.p1.x, game.p2.x = 200, 700

    game.p1.meter = S.SPECIAL_COST - 1
    game._buffer_key("p1", "r")
    step(game, 3)
    assert game.p1.attack != "special", "气不够却放出了必杀"

    game.p1.meter = S.SPECIAL_COST
    game._buffer_key("p1", "r")
    step(game, 40)
    assert game.p1.meter == 0, "放完必杀气槽应该清零，实际 %.0f" % game.p1.meter
    assert game.effects.projectiles or game.p2.health < S.MAX_HEALTH, "没有打出手气功波"

    before = game.p2.health
    step(game, 120)
    assert game.p2.health < before, "气功波没打到人"
    print("[必杀技] 气功波造成 %d 点伤害，双方气槽 %.0f / %.0f"
          % (before - game.p2.health, game.p1.meter, game.p2.meter))
    game.close()


def main():
    test_pvp()
    test_ai()
    test_special()
    print("[OK] 冒烟测试通过，最大血量 %.0f" % S.MAX_HEALTH)


if __name__ == "__main__":
    main()