import logging

logger = logging.getLogger(__name__)

_registry = {}


def register(name, cls):
    _registry[name] = cls


def get_action(name):
    cls = _registry.get(name)
    if not cls:
        raise ValueError(f"未知 action 类型: {name}，已注册: {list(_registry.keys())}")
    return cls


def list_actions():
    return list(_registry.keys())
