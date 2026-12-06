"""游戏入口。

在 PyCharm 里右键这个文件 → Run 'main'，就可以开始玩了。
"""

import ctypes
import os
import sys

# 保证从任何工作目录启动都能找到 pixelfighter 包
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def enable_dpi_awareness():
    """让窗口按真实像素渲染。

    Windows 默认会把不声明 DPI 感知的程序整体放大（比如 125% 缩放下画面发糊）。
    这里告诉系统"我自己处理缩放"，画面就是清晰的 1:1 像素。
    """
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # 系统级 DPI 感知
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()    # 老系统的退路
        except Exception:
            pass


if __name__ == "__main__":
    enable_dpi_awareness()
    from pixelfighter.app import main
    main()