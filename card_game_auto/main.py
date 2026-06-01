import sys
import os
import logging

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("main")


def check_admin():
    try:
        import ctypes
        if not ctypes.windll.shell32.IsUserAnAdmin():
            logger.warning("建议以管理员身份运行（点击可能无效），推荐双击 run.bat")
    except Exception:
        pass


def register_actions():
    from src.actions.registry import register
    from src.actions.focus_window import FocusWindow
    from src.actions.find_and_click import FindAndClick
    from src.actions.click_position import ClickPosition
    from src.actions.drag_card import DragCard
    from src.actions.wait import Wait
    from src.actions.loop import Loop
    from src.actions.break_when_found import BreakWhenFound

    register("focus_window", FocusWindow)
    register("find_and_click", FindAndClick)
    register("click_position", ClickPosition)
    register("drag_card", DragCard)
    register("wait", Wait)
    register("loop", Loop)
    register("break_when_found", BreakWhenFound)


def main():
    check_admin()
    register_actions()

    from src.config.loader import load_config
    from src.workflow.engine import run_workflow

    config_path = "config/config.yaml"
    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    config = load_config(config_path)
    run_workflow(config)


if __name__ == "__main__":
    main()
