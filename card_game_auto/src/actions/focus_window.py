import logging

logger = logging.getLogger(__name__)


class FocusWindow:
    name = "focus_window"

    def execute(self, context, params):
        game_window = context.get("game_window")
        if not game_window:
            logger.error("context 中没有 game_window 对象")
            return False
        ok = game_window.focus()
        if ok:
            logger.info("窗口已置前")
        else:
            logger.warning("窗口置前失败")
        return ok
