import random
import time
import pyautogui
import logging

logger = logging.getLogger(__name__)

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.05


def random_offset(value, max_offset=3):
    return value + random.randint(-max_offset, max_offset)


def click(x, y, button="left", interval=0.3):
    pyautogui.click(random_offset(x), random_offset(y), button=button)
    pyautogui.sleep(interval)


def click_raw(x, y, button="left"):
    pyautogui.moveTo(random_offset(x), random_offset(y), duration=0.08)
    pyautogui.mouseDown(button=button)
    pyautogui.sleep(0.04)
    pyautogui.mouseUp(button=button)


def click_physically(x, y):
    import win32api, win32con, pyautogui
    sw, sh = pyautogui.size()
    ax = int(random_offset(x) * 65535 / sw)
    ay = int(random_offset(y) * 65535 / sh)
    flags = win32con.MOUSEEVENTF_ABSOLUTE
    win32api.mouse_event(flags | win32con.MOUSEEVENTF_MOVE, ax, ay, 0, 0)
    time.sleep(0.05)
    win32api.mouse_event(flags | win32con.MOUSEEVENTF_LEFTDOWN, ax, ay, 0, 0)
    time.sleep(0.04)
    win32api.mouse_event(flags | win32con.MOUSEEVENTF_LEFTUP, ax, ay, 0, 0)


def click_sendmessage(x, y, hwnd):
    import win32api, win32con, win32gui
    cx, cy = win32gui.ScreenToClient(hwnd, (x, y))
    lparam = win32api.MAKELONG(cx, cy)
    win32gui.SendMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lparam)
    win32gui.SendMessage(hwnd, win32con.WM_LBUTTONUP, 0, lparam)
    return True


def move(x, y, duration=0.2):
    pyautogui.moveTo(random_offset(x), random_offset(y), duration=duration)


def drag(from_x, from_y, to_x, to_y, duration=0.3, button="left"):
    pyautogui.moveTo(random_offset(from_x), random_offset(from_y), duration=duration * 0.3)
    pyautogui.drag(random_offset(to_x - from_x), random_offset(to_y - from_y),
                   duration=duration * 0.7, button=button)


def mouse_down(x=None, y=None, button="left"):
    if x is not None and y is not None:
        pyautogui.moveTo(random_offset(x), random_offset(y))
    pyautogui.mouseDown(button=button)


def mouse_up(button="left"):
    pyautogui.mouseUp(button=button)


def wait(seconds):
    pyautogui.sleep(seconds)


def screenshot(region=None):
    return pyautogui.screenshot(region=region)
