import win32gui
import win32con
import ctypes
import logging

logger = logging.getLogger(__name__)


class GameWindow:
    def __init__(self, title, process_name=None):
        self.title = title
        self.process_name = process_name
        self.hwnd = None
        self.rect = None

    def find(self):
        self.hwnd = win32gui.FindWindow(None, self.title)
        if not self.hwnd and self.process_name:
            self.hwnd = self._find_by_process()
        if self.hwnd:
            self._update_rect()
            logger.info(f"找到窗口 '{self.title}', 句柄={self.hwnd}, 位置={self.rect}")
        else:
            logger.warning(f"未找到窗口 '{self.title}'")
        return self.hwnd is not None

    def _find_by_process(self):
        import psutil

        for proc in psutil.process_iter(["pid", "name"]):
            if proc.info["name"] and proc.info["name"].lower() == self.process_name.lower():
                hwnds = []
                def enum_callback(h, _):
                    _, pid = win32gui.GetWindowThreadProcessId(h)
                    if pid == proc.info["pid"] and win32gui.IsWindowVisible(h):
                        hwnds.append(h)
                win32gui.EnumWindows(enum_callback, None)
                if hwnds:
                    return hwnds[0]
        return None

    def focus(self):
        if not self.hwnd:
            if not self.find():
                return False
        try:
            if win32gui.IsIconic(self.hwnd):
                win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
            win32gui.ShowWindow(self.hwnd, win32con.SW_SHOW)
            ctypes.windll.user32.SwitchToThisWindow(self.hwnd, True)
            return True
        except Exception as e:
            logger.warning(f"置前窗口失败: {e}")
            return False

    def _update_rect(self):
        if self.hwnd:
            self.rect = win32gui.GetWindowRect(self.hwnd)

    def get_rect(self):
        self._update_rect()
        return self.rect

    @property
    def left(self):
        return self.rect[0] if self.rect else 0

    @property
    def top(self):
        return self.rect[1] if self.rect else 0

    @property
    def width(self):
        if self.rect:
            return self.rect[2] - self.rect[0]
        return 0

    @property
    def height(self):
        if self.rect:
            return self.rect[3] - self.rect[1]
        return 0

    def screen_to_window(self, x, y):
        return (x - self.left, y - self.top)

    def window_to_screen(self, x, y):
        return (x + self.left, y + self.top)

    def offset_rect(self, rect):
        if not rect or len(rect) < 4:
            return rect
        self._update_rect()
        return (rect[0] + self.left, rect[1] + self.top, rect[2], rect[3])

    def get_content_rect(self):
        if not self.hwnd:
            return None
        client = win32gui.GetClientRect(self.hwnd)
        tl = win32gui.ClientToScreen(self.hwnd, (0, 0))
        return (tl[0], tl[1], client[2], client[3])

    def capture_content(self):
        rect = self.get_content_rect()
        if not rect:
            return None
        import pyautogui
        return pyautogui.screenshot(region=rect)

    def capture(self):
        self._update_rect()
        if not self.rect:
            return None
        left, top, right, bottom = self.rect
        w = max(0, right - left)
        h = max(0, bottom - top)
        if w == 0 or h == 0:
            return None
        import pyautogui
        return pyautogui.screenshot(region=(left, top, w, h))
