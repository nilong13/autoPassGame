import logging

logger = logging.getLogger(__name__)


class ClickPosition:
    name = "click_position"

    def execute(self, context, params):
        x = params.get("x")
        y = params.get("y")
        if x is None or y is None:
            logger.error("click_position 缺少 x 或 y 参数")
            return False

        game_window = context.get("game_window")
        if game_window and game_window.hwnd:
            sx, sy = game_window.window_to_screen(x, y)
        else:
            sx, sy = x, y

        from src.core import input_sim
        input_sim.click(sx, sy)
        logger.info(f"点击坐标 ({sx}, {sy})")
        return True
