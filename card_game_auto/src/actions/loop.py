import os
import logging

logger = logging.getLogger(__name__)


def _resolve_paths(templates_dir, template_name, templates_map):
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


class Loop:
    name = "loop"

    def execute(self, context, params):
        from src.workflow.engine import run_steps
        from src.core import input_sim

        steps = params.get("steps", [])
        max_loops = params.get("max_loops", 100)
        description = params.get("description", "循环")
        break_when = params.get("break_when")
        interval = params.get("interval", 0)

        for i in range(max_loops):
            logger.info(f"{description} - 第 {i+1}/{max_loops} 轮")
            result = run_steps(context, steps)
            if result.get("break"):
                logger.info(f"{description} - 触发 break 条件，跳出循环")
                break

            if break_when:
                bw_result = self._check_break_when(context, break_when)
                if bw_result:
                    return bw_result

            if interval > 0:
                input_sim.wait(interval)

        logger.info(f"{description} - 完成")
        return True

    def _check_break_when(self, context, bw):
        matcher = context.get("matcher")
        if not matcher:
            return None

        templates_dir = context.get("templates_dir", "templates")
        templates_map = context.get("templates_map", {})

        template_name = bw.get("template")
        if not template_name:
            return None

        paths, tmpl_region = _resolve_paths(templates_dir, template_name, templates_map)
        region = bw.get("region") or tmpl_region or context.get("content_rect")
        confidence = bw.get("confidence")

        for tpath in paths:
            result = matcher.find_template(tpath, region=region, confidence=confidence)
            if result:
                action = bw.get("action", "break")
                desc = bw.get("description", os.path.splitext(os.path.basename(tpath))[0])
                logger.info(f"[break_when] 检测到 '{desc}' 置信度={result['confidence']:.3f}")

                from src.core import input_sim
                if action == "click":
                    x, y = result["position"]
                    input_sim.click_raw(x, y)
                    logger.info(f"[break_when] 点击 ({x}, {y})")
                    return {"break": True}
                elif action == "click_and_break":
                    x, y = result["position"]
                    input_sim.click_raw(x, y)
                    logger.info(f"[break_when] 点击 ({x}, {y}) 后 break")
                    return {"break": True}
                else:
                    return {"break": True}

        return None
