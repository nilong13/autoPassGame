import os
import cv2
import numpy as np
import pyautogui
import logging

logger = logging.getLogger(__name__)


class Matcher:
    def __init__(self, default_confidence=0.8):
        self.default_confidence = default_confidence

    def find_template(self, template_path, region=None, confidence=None):
        conf = confidence if confidence is not None else self.default_confidence

        template = cv2.imread(template_path, cv2.IMREAD_COLOR)
        if template is None:
            raise FileNotFoundError(f"模板图片不存在: {template_path}")

        screenshot = pyautogui.screenshot(region=region)
        screenshot_arr = np.array(screenshot)
        screenshot_bgr = cv2.cvtColor(screenshot_arr, cv2.COLOR_RGB2BGR)

        result = cv2.matchTemplate(screenshot_bgr, template, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)

        h, w = template.shape[:2]
        cx = max_loc[0] + w // 2
        cy = max_loc[1] + h // 2

        debug_dir = os.path.join(os.path.dirname(template_path), "..", "debug")
        os.makedirs(debug_dir, exist_ok=True)
        debug_name = f"debug_{os.path.basename(template_path)}"
        debug_path = os.path.join(debug_dir, debug_name)

        vis = screenshot_bgr.copy()
        cv2.rectangle(vis, max_loc, (max_loc[0] + w, max_loc[1] + h), (0, 255, 0), 2)
        cv2.putText(vis, f"{max_val:.3f}", (max_loc[0], max_loc[1] - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        cv2.putText(vis, f"region={region}", (8, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
        cv2.putText(vis, f"size={screenshot_bgr.shape[1]}x{screenshot_bgr.shape[0]}", (8, 48),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
        cv2.imwrite(debug_path, vis)

        if max_val >= conf:
            if region:
                cx += region[0]
                cy += region[1]

            return {
                "confidence": float(max_val),
                "position": (int(cx), int(cy)),
                "rect": (int(max_loc[0]), int(max_loc[1]), int(w), int(h)),
            }

        return None

    def find_all_templates(self, template_path, region=None, confidence=None):
        conf = confidence if confidence is not None else self.default_confidence

        template = cv2.imread(template_path, cv2.IMREAD_COLOR)
        if template is None:
            raise FileNotFoundError(f"模板图片不存在: {template_path}")

        screenshot = pyautogui.screenshot(region=region)
        screenshot = np.array(screenshot)
        screenshot = cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)

        result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
        h, w = template.shape[:2]

        locations = np.where(result >= conf)
        matches = []
        for pt in zip(*locations[::-1]):
            cx = pt[0] + w // 2
            cy = pt[1] + h // 2
            if region:
                cx += region[0]
                cy += region[1]
            matches.append({
                "confidence": float(result[pt[1], pt[0]]),
                "position": (int(cx), int(cy)),
                "rect": (int(pt[0]), int(pt[1]), int(w), int(h)),
            })

        return matches if matches else None
