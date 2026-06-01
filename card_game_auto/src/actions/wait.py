import logging

logger = logging.getLogger(__name__)


class Wait:
    name = "wait"

    def execute(self, context, params):
        seconds = params.get("seconds", 1.0)
        from src.core import input_sim
        input_sim.wait(seconds)
        logger.debug(f"等待 {seconds}s")
        return True
