import os
import time
import logging
import cv2
import numpy as np
import pyautogui
import win32api
import yaml

logger = logging.getLogger(__name__)

_active_chain = None
_chain_done = set()
_CHAIN_TIMEOUT = 5


def _load_templates_map(path="config/templates.yaml"):
    try:
        with open(path, "r") as f:
            data = yaml.safe_load(f)
            if isinstance(data, dict):
                return data
    except Exception as e:
        logger.debug(f"无法加载 {path}: {e}")
    return {}


def _resolve_template_paths(templates_dir, template_name, templates_map):
    name = template_name.rsplit(".", 1)[0] if "." in template_name else template_name
    if name in templates_map:
        entry = templates_map[name]
        tmpl_region = entry.get("region")
        files = entry.get("files")
        if files:
            return [os.path.join(templates_dir, f) for f in files], tmpl_region
        path = entry.get("path")
        if path:
            return [os.path.join(templates_dir, path)], tmpl_region
    return [os.path.join(templates_dir, f"{name}.png")], None


def _match_handler(screen_bgr, template_paths, region, confidence):
    for tpath in template_paths:
        template = cv2.imread(tpath, cv2.IMREAD_COLOR)
        if template is None:
            continue

        if region:
            x, y, w, h = region
            if y + h > screen_bgr.shape[0] or x + w > screen_bgr.shape[1]:
                continue
            search_img = screen_bgr[y:y+h, x:x+w]
            ox, oy = x, y
        else:
            search_img = screen_bgr
            ox, oy = 0, 0

        if search_img.shape[0] < template.shape[0] or search_img.shape[1] < template.shape[1]:
            continue

        result = cv2.matchTemplate(search_img, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        if max_val >= confidence:
            h, w = template.shape[:2]
            cx = max_loc[0] + w // 2 + ox
            cy = max_loc[1] + h // 2 + oy
            return True, cx, cy, float(max_val), os.path.basename(tpath)

    return False, 0, 0, 0, None


def check_auto_handlers(context):
    global _active_chain, _chain_done

    config = context.get("config", {})
    handlers = config.get("auto_handlers", [])
    if not handlers:
        return None

    matcher = context.get("matcher")
    templates_dir = context.get("templates_dir", "templates")
    templates_map = context.get("templates_map", {})
    content_offset = context.get("content_offset", (0, 0))
    content_rect = context.get("content_rect")

    if content_rect:
        screenshot = pyautogui.screenshot(region=content_rect)
    else:
        screenshot = pyautogui.screenshot()
    screen_bgr = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2BGR)

    from src.core import input_sim

    # --- Chain active: handle current chain step ---
    if _active_chain is not None:
        # 超时检测
        timeout = _CHAIN_TIMEOUT
        if timeout > 0 and time.time() - _active_chain["start_time"] > timeout:
            logger.warning(f"[链] 超时 ({timeout}s)，取消链，恢复常驻检测")
            _active_chain = None
            # fall through to normal handler matching

    if _active_chain is not None:
        step = _active_chain["steps"][_active_chain["index"]]
        tname = step.get("template")
        if not tname:
            return None
        tpaths, tmpl_region = _resolve_template_paths(templates_dir, tname, templates_map)
        h_reg = step.get("region") or tmpl_region
        h_conf = step.get("confidence", matcher.default_confidence)

        ok, cx, cy, mv, fname = _match_handler(screen_bgr, tpaths, h_reg, h_conf)
        if ok:
            screen_cx = cx + content_offset[0]
            screen_cy = cy + content_offset[1]
            cp = step.get("click_point")
            if cp and len(cp) >= 2:
                screen_cx = cp[0] + content_offset[0]
                screen_cy = cp[1] + content_offset[1]
            desc = step.get("description", tname)
            logger.info(f"[链] 检测到 '{desc}' ({fname}) 置信度={mv:.3f}")
            input_sim.click_raw(screen_cx, screen_cy)
            logger.info(f"[链] 点击 ({screen_cx}, {screen_cy})")
            _active_chain["index"] += 1
            _active_chain["start_time"] = time.time()

            if _active_chain["index"] >= len(_active_chain["steps"]):
                pt = _active_chain["parent_template"]
                if _active_chain.get("chain_once"):
                    _chain_done.add(pt)
                    logger.info(f"[链] '{pt}' chain_once 完成，后续不再执行链")
                _active_chain = None
                logger.info("[链] 全部完成，恢复常驻检测")
        return None

    # --- No chain: normal handler matching ---
    for handler in handlers:
        template_name = handler.get("template")
        if not template_name:
            continue

        tpaths, tmpl_region = _resolve_template_paths(templates_dir, template_name, templates_map)

        h_region = handler.get("region") or tmpl_region
        h_confidence = handler.get("confidence")
        conf = h_confidence if h_confidence is not None else matcher.default_confidence

        ok, cx, cy, mv, fname = _match_handler(screen_bgr, tpaths, h_region, conf)
        if not ok:
            continue

        screen_cx = cx + content_offset[0]
        screen_cy = cy + content_offset[1]
        cp = handler.get("click_point")
        if cp and len(cp) >= 2:
            screen_cx = cp[0] + content_offset[0]
            screen_cy = cp[1] + content_offset[1]
        desc = handler.get("description", template_name)
        handle_type = handler.get("action", "click")
        logger.info(f"[自动] 检测到 '{desc}' ({fname}) 置信度={mv:.3f}")

        if handle_type == "break":
            logger.info(f"[自动] '{desc}' 触发 break")
            return "break"

        if handle_type == "click":
            chain = handler.get("chain")

            if chain and handler.get("chain_once") and template_name in _chain_done:
                input_sim.click_raw(screen_cx, screen_cy)
                logger.info(f"[自动] 点击 ({screen_cx}, {screen_cy}) (chain_once 跳过)")
                return None

            if chain:
                input_sim.click_raw(screen_cx, screen_cy)
                logger.info(f"[自动] 点击 ({screen_cx}, {screen_cy})")
                _active_chain = {
                    "steps": chain,
                    "index": 0,
                    "parent_template": template_name,
                    "chain_once": handler.get("chain_once", False),
                    "start_time": time.time(),
                }
                logger.info(f"[链] 激活，共 {len(chain)} 步")
                return None

            input_sim.click_raw(screen_cx, screen_cy)
            logger.info(f"[自动] 点击 ({screen_cx}, {screen_cy})")

        elif handle_type == "click_and_break":
            input_sim.click_raw(screen_cx, screen_cy)
            logger.info(f"[自动] 点击 ({screen_cx}, {screen_cy}) 后触发 break")
            return "break"

    return None


def run_steps(context, steps):
    for step in steps:
        action_name = step.get("action")
        if not action_name:
            continue

        from src.actions.registry import get_action
        try:
            action_cls = get_action(action_name)
        except ValueError as e:
            logger.error(str(e))
            return {"success": False, "error": str(e)}

        action = action_cls()
        params = {k: v for k, v in step.items() if k != "action"}
        interval = context.get("config", {}).get("global", {}).get("action_interval", 0.3)

        try:
            result = action.execute(context, params)
        except Exception as e:
            logger.error(f"Action '{action_name}' 执行异常: {e}")
            if not params.get("optional", False):
                return {"success": False, "error": str(e)}
            result = True

        if isinstance(result, dict) and result.get("break"):
            return {"break": True}

        if result is False:
            logger.warning(f"Action '{action_name}' 返回失败")
            if not params.get("optional", False):
                return {"success": False, "error": f"action {action_name} failed"}
            logger.debug("  (标记为 optional，继续)")

        auto_result = check_auto_handlers(context)
        if auto_result == "break":
            return {"break": True}

        from src.core import input_sim
        input_sim.wait(interval)

    return {"success": True}


def idle_monitor(context):
    from src.core import input_sim
    logger.info("=" * 50)
    logger.info("  空闲监测模式 — 自动处理常驻配置")
    logger.info("  按 Q 键退出")
    logger.info("=" * 50)

    q_was_down = False
    try:
        while True:
            q_down = win32api.GetAsyncKeyState(ord("Q")) & 0x8000
            if q_down and not q_was_down:
                logger.info("检测到 Q 键，退出监测")
                break
            q_was_down = q_down

            r = check_auto_handlers(context)
            if r == "break":
                logger.info("auto_handlers 触发 break，退出监测")
                break

            input_sim.wait(1.5)
    except KeyboardInterrupt:
        logger.info("Ctrl+C 退出监测")


def run_workflow(config):
    logger.info(f"开始执行工作流: {config.get('workflow', 'default')}")

    from src.core.game_window import GameWindow
    game_cfg = config.get("game", {})
    game_window = GameWindow(
        title=game_cfg.get("window_title", ""),
        process_name=game_cfg.get("process_name"),
    )
    game_window.find()

    from src.recognition.matcher import Matcher
    default_conf = config.get("global", {}).get("default_confidence", 0.8)
    matcher = Matcher(default_confidence=default_conf)

    content_rect = game_window.get_content_rect()
    content_offset = (content_rect[0], content_rect[1]) if content_rect else (0, 0)
    templates_map = _load_templates_map()

    context = {
        "game_window": game_window,
        "matcher": matcher,
        "config": config,
        "templates_dir": "templates",
        "window_offset": (game_window.left, game_window.top),
        "content_rect": content_rect,
        "content_offset": content_offset,
        "templates_map": templates_map,
    }

    workflow_name = config.get("workflow", "default")
    workflows = config.get("workflows", {})
    workflow_steps = workflows.get(workflow_name)
    if not workflow_steps:
        logger.error(f"未找到工作流定义: {workflow_name}")
        return

    result = run_steps(context, workflow_steps)
    if result.get("success") and config.get("auto_handlers"):
        idle_monitor(context)
    elif result.get("success"):
        logger.info("工作流执行完成")
    elif result.get("break"):
        logger.info("工作流因 break 退出")
    else:
        logger.error(f"工作流执行失败: {result.get('error')}")
