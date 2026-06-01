import os
import logging

logger = logging.getLogger(__name__)


class DragCard:
    name = "drag_card"

    def execute(self, context, params):
        matcher = context.get("matcher")
        templates_dir = context.get("templates_dir", "templates")
        game_window = context.get("game_window")
        card_slots = context.get("config", {}).get("card_slots", {})

        slot_index = params.get("slot_index")
        if slot_index is not None:
            slot_key = str(slot_index)
            slot_pos = card_slots.get(slot_key)
            if not slot_pos:
                logger.error(f"配置中未定义 card_slots.{slot_key}")
                return False
            from_x, from_y = slot_pos
        else:
            from_x = params.get("from_x")
            from_y = params.get("from_y")
            if from_x is None or from_y is None:
                logger.error("drag_card 需要 slot_index 或 from_x/from_y")
                return False

        target_template = params.get("target_template")
        target_position = params.get("target_position")
        target_region_param = params.get("target_region")

        from src.core import input_sim

        if game_window and game_window.hwnd:
            from_x, from_y = game_window.window_to_screen(from_x, from_y)

        to_x, to_y = None, None

        if target_template:
            template_path = os.path.join(templates_dir, target_template)
            if not template_path.lower().endswith((".png", ".jpg", ".jpeg")):
                template_path += ".png"
            screen_target_region = target_region_param
            if screen_target_region and game_window and game_window.hwnd:
                screen_target_region = game_window.offset_rect(screen_target_region)
            confidence = params.get("confidence")
            result = matcher.find_template(template_path, region=screen_target_region, confidence=confidence)
            if not result:
                logger.warning(f"未找到目标模板 '{target_template}'，使用 target_region 中心")
                if target_region_param:
                    to_x = target_region_param[0] + target_region_param[2] // 2
                    to_y = target_region_param[1] + target_region_param[3] // 2
                    if game_window and game_window.hwnd:
                        to_x, to_y = game_window.window_to_screen(to_x, to_y)
                else:
                    logger.error("没有 target_region 作为回退")
                    return False
            else:
                to_x, to_y = result["position"]
        elif target_position:
            to_x, to_y = target_position
            if game_window and game_window.hwnd:
                to_x, to_y = game_window.window_to_screen(to_x, to_y)
        else:
            if target_region_param:
                to_x = target_region_param[0] + target_region_param[2] // 2
                to_y = target_region_param[1] + target_region_param[3] // 2
                if game_window and game_window.hwnd:
                    to_x, to_y = game_window.window_to_screen(to_x, to_y)
            else:
                logger.error("drag_card 需要 target_template、target_position 或 target_region")
                return False

        input_sim.drag(from_x, from_y, to_x, to_y)
        logger.info(f"拖拽卡牌 从 ({from_x}, {from_y}) 到 ({to_x}, {to_y})")
        return True
