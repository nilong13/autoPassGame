import os
import yaml
import logging

logger = logging.getLogger(__name__)


def load_config(config_path="config/config.yaml"):
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    _validate(config)
    _resolve_workflow(config)

    logger.info(f"配置加载完成，工作流: {config.get('workflow', 'default')}")
    return config


def _validate(config):
    if "game" not in config:
        raise ValueError("配置缺少 'game' 字段")
    if "window_title" not in config["game"]:
        raise ValueError("配置 game 缺少 'window_title'")
    if "workflows" not in config or not config["workflows"]:
        raise ValueError("配置缺少 'workflows' 定义")


def _resolve_workflow(config):
    if "workflow" not in config or not config["workflow"]:
        if config["workflows"]:
            config["workflow"] = list(config["workflows"].keys())[0]
            logger.info(f"未指定工作流，默认使用第一个: {config['workflow']}")
    elif config["workflow"] not in config["workflows"]:
        raise ValueError(f"指定的工作流 '{config['workflow']}' 未在 workflows 中定义")


def load_templates(templates_path="config/templates.yaml"):
    if not os.path.exists(templates_path):
        return {}
    with open(templates_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
