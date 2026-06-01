import os
import logging

logger = logging.getLogger(__name__)


def _try_match(matcher, template_paths, screen_region, confidence):
    for tpath in template_paths:
        result = matcher.find_template(tpath, region=screen_region, confidence=confidence)
        if result:
            return result, os.path.basename(tpath)
    return None, None


class FindAndClick:
    name = "find_and_click"

    def execute(self, context, params):
        templates_dir = context.get("templates_dir", "templates")
        templates_map = context.get("templates_map", {})
        matcher = context.get("matcher")
        game_window = context.get("game_window")
        if not matcher:
            logger.error("context 中没有 matcher 对象")
            return False

        template_name = params.get("template")
        if not template_name:
            logger.error("缺少参数: template")
            return False

        name_no_ext = template_name.rsplit(".", 1)[0] if "." in template_name else template_name
        tmpl_region = None
        if name_no_ext in templates_map:
            entry = templates_map[name_no_ext]
            tmpl_region = entry.get("region")
            files = entry.get("files")
            if files:
                template_paths = [os.path.join(templates_dir, f) for f in files]
            else:
                p = entry.get("path")
                if p:
                    template_paths = [os.path.join(templates_dir, p)]
                else:
                    template_paths = []
        else:
            template_paths = []
        if not template_paths:
            template_paths = [os.path.join(templates_dir, f"{name_no_ext}.png")]

        region = params.get("region") or tmpl_region
        confidence = params.get("confidence")
        optional = params.get("optional", False)
        retry = params.get("retry", 1)
        retry_interval = params.get("interval", 1.0)
        description = params.get("description", template_name)

        from src.core import input_sim

        if game_window and game_window.hwnd:
            game_window.get_rect()
            content_rect = context.get("content_rect")
            cr_info = f", content_rect=({content_rect[0]},{content_rect[1]},{content_rect[2]}x{content_rect[3]})" if content_rect else ""
            logger.info(f"窗口位置: left={game_window.left}, top={game_window.top}, "
                        f"size={game_window.width}x{game_window.height}{cr_info}")

        content_rect = context.get("content_rect")
        if content_rect and game_window and game_window.hwnd:
            if region:
                screen_region = (region[0] + content_rect[0], region[1] + content_rect[1],
                                 region[2], region[3])
            else:
                screen_region = content_rect
        else:
            screen_region = region

        logger.info(f"开始搜索 '{description}' region={region} screen_region={screen_region}")

        for attempt in range(retry):
            result, fname = _try_match(matcher, template_paths, screen_region, confidence)
            if result:
                x, y = result["position"]
                cp = params.get("click_point")
                if cp and len(cp) >= 2 and content_rect:
                    x = cp[0] + content_rect[0]
                    y = cp[1] + content_rect[1]
                logger.info(f"匹配成功 '{description}' ({fname}) 屏幕坐标=({x},{y}) "
                            f"置信度={result['confidence']:.3f}")

                if game_window and game_window.hwnd and content_rect:
                    rel_x = x - content_rect[0]
                    rel_y = y - content_rect[1]
                    logger.info(f"内容区坐标=({rel_x},{rel_y})")

                try:
                    input_sim.click_physically(x, y)
                    logger.info("点击完成 (mouse_event)")
                except Exception as e:
                    logger.warning(f"mouse_event 失败 ({e})")
                    try:
                        input_sim.click_sendmessage(x, y, game_window.hwnd)
                        logger.info("点击完成 (SendMessage)")
                    except Exception as e2:
                        logger.warning(f"SendMessage 也失败 ({e2})，最后尝试 click_raw")
                        input_sim.click_raw(x, y)
                return True

            if attempt < retry - 1:
                logger.debug(f"未找到 '{description}' (第{attempt+1}/{retry}次), {retry_interval}s 后重试")
                input_sim.wait(retry_interval)

        if optional:
            logger.debug(f"[可选] 未找到 '{description}', 跳过")
            return True
        logger.warning(f"未找到 '{description}' (重试{retry}次)")
        return False
