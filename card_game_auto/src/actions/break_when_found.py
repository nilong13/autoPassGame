import os
import logging

logger = logging.getLogger(__name__)


class BreakWhenFound:
    name = "break_when_found"

    def execute(self, context, params):
        templates_dir = context.get("templates_dir", "templates")
        matcher = context.get("matcher")
        if not matcher:
            logger.error("context 中没有 matcher 对象")
            return False

        template_name = params.get("template")
        if not template_name:
            logger.error("break_when_found 缺少 template 参数")
            return False

        template_path = os.path.join(templates_dir, template_name)
        if not template_path.lower().endswith((".png", ".jpg", ".jpeg")):
            template_path += ".png"

        region = params.get("region")
        confidence = params.get("confidence")

        result = matcher.find_template(template_path, region=region, confidence=confidence)
        if result:
            logger.info(f"检测到 '{template_name}'，发起 break 信号")
            return {"break": True}

        logger.debug(f"未检测到 '{template_name}'，继续循环")
        return True
