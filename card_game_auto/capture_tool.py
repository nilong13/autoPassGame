import os
import sys
import time
import tkinter as tk
from tkinter import ttk, messagebox
import win32gui
import win32api

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.core.game_window import GameWindow

try:
    from PIL import Image, ImageTk, ImageDraw
except ImportError:
    Image = ImageTk = ImageDraw = None

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
ZOOM_STEPS = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]
KEY_F2 = 0x71


class CaptureGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("截图辅助工具 - 卡厄思梦境")
        self.root.geometry("1100x780")
        self.root.minsize(800, 600)

        self.original_image = None
        self.display_photo = None
        self.thumb_refs = []
        self.selection_start = None
        self.selection_end = None
        self.selection_rect = None
        self.temp_lines = []
        self.zoom_index = 3
        self.f2_was_down = False
        self.auto_timer_id = None

        self._build_top_bar()
        self._build_canvas()
        self._build_info_bar()
        self._build_thumb_bar()
        self._refresh_thumbnails()
        self._poll_f2()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    # ── UI 构建 ──────────────────────────────────────────

    def _build_top_bar(self):
        frame = ttk.Frame(self.root, padding="6")
        frame.pack(fill=tk.X)

        ttk.Label(frame, text="目标窗口:").pack(side=tk.LEFT)
        self.window_var = tk.StringVar()
        self.window_combo = ttk.Combobox(frame, textvariable=self.window_var, width=30)
        self.window_combo.pack(side=tk.LEFT, padx=(4, 10))
        self._refresh_window_list()
        ttk.Button(frame, text="刷新列表", command=self._refresh_window_list).pack(side=tk.LEFT)

        ttk.Separator(frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        ttk.Button(frame, text="截图", command=self.do_screenshot).pack(side=tk.LEFT)

        self.auto_var = tk.BooleanVar()
        ttk.Checkbutton(frame, text="自动", variable=self.auto_var, command=self._toggle_auto).pack(side=tk.LEFT, padx=(10, 2))

        ttk.Label(frame, text="间隔(s):").pack(side=tk.LEFT)
        self.interval_var = tk.StringVar(value="3")
        ttk.Spinbox(frame, from_=1, to=60, textvariable=self.interval_var, width=5).pack(side=tk.LEFT)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(frame, textvariable=self.status_var, foreground="gray").pack(side=tk.RIGHT, padx=10)

    def _build_canvas(self):
        container = ttk.Frame(self.root)
        container.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        h_scroll = ttk.Scrollbar(container, orient=tk.HORIZONTAL)
        v_scroll = ttk.Scrollbar(container, orient=tk.VERTICAL)

        self.canvas = tk.Canvas(container, bg="#2a2a2a", cursor="cross",
                                xscrollcommand=h_scroll.set, yscrollcommand=v_scroll.set)
        h_scroll.config(command=self.canvas.xview)
        v_scroll.config(command=self.canvas.yview)

        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        h_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_mouse_down)
        self.canvas.bind("<B1-Motion>", self._on_mouse_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_mouse_up)
        self.canvas.bind("<Motion>", self._on_hover)
        self.canvas.bind("<MouseWheel>", self._on_scroll)

    def _build_info_bar(self):
        frame = ttk.Frame(self.root, padding="4")
        frame.pack(fill=tk.X)

        self.coord_var = tk.StringVar(value="选区: 无")
        ttk.Label(frame, textvariable=self.coord_var, width=35).pack(side=tk.LEFT)
        ttk.Button(frame, text="复制区域", command=self.copy_region).pack(side=tk.LEFT, padx=2)

        ttk.Button(frame, text="放大", command=lambda: self._zoom(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(frame, text="缩小", command=lambda: self._zoom(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(frame, text="适应", command=self._zoom_fit).pack(side=tk.LEFT, padx=2)

        self.zoom_var = tk.StringVar(value="100%")
        ttk.Label(frame, textvariable=self.zoom_var, width=8).pack(side=tk.LEFT, padx=4)

        ttk.Separator(frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        ttk.Label(frame, text="名称:").pack(side=tk.LEFT)
        self.name_var = tk.StringVar()
        ttk.Entry(frame, textvariable=self.name_var, width=20).pack(side=tk.LEFT, padx=4)
        ttk.Button(frame, text="保存", command=self.save_template).pack(side=tk.LEFT, padx=2)
        ttk.Button(frame, text="复制YAML", command=self.copy_yaml).pack(side=tk.LEFT, padx=2)

        ttk.Button(frame, text="清除选区", command=self._clear_selection).pack(side=tk.RIGHT, padx=4)

    def _build_thumb_bar(self):
        container = ttk.LabelFrame(self.root, text="已保存模板", padding="4")
        container.pack(fill=tk.X, padx=6, pady=(0, 6))

        self.thumb_canvas = tk.Canvas(container, height=100, highlightthickness=0)
        self.thumb_frame = ttk.Frame(self.thumb_canvas)
        self.thumb_scroll = ttk.Scrollbar(container, orient=tk.HORIZONTAL, command=self.thumb_canvas.xview)
        self.thumb_canvas.config(xscrollcommand=self.thumb_scroll.set)

        self.thumb_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.thumb_canvas.pack(side=tk.TOP, fill=tk.X, expand=True)
        self.thumb_window = self.thumb_canvas.create_window((0, 0), window=self.thumb_frame, anchor=tk.NW)
        self.thumb_frame.bind("<Configure>", lambda e: self.thumb_canvas.config(scrollregion=self.thumb_canvas.bbox("all")))

    # ── 窗口列表 ──────────────────────────────────────────

    def _refresh_window_list(self):
        titles = set()

        def enum_cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
                titles.add(win32gui.GetWindowText(hwnd))
        win32gui.EnumWindows(enum_cb, None)

        sorted_titles = sorted(titles, key=lambda t: (t != "卡厄思梦境", t), reverse=True)
        self.window_combo["values"] = sorted_titles
        current = self.window_var.get()
        if not current or current not in sorted_titles:
            self.window_var.set("卡厄思梦境" if "卡厄思梦境" in sorted_titles else (sorted_titles[0] if sorted_titles else ""))

    # ── 截图 ──────────────────────────────────────────────

    def do_screenshot(self):
        title = self.window_var.get()
        if not title:
            messagebox.showwarning("提示", "请先选择目标窗口")
            return

        gw = GameWindow(title)
        if not gw.find():
            messagebox.showerror("错误", f"未找到窗口: {title}")
            return

        self.status_var.set("正在激活窗口...")
        self.root.withdraw()
        self.root.update()
        gw.focus()
        self.root.after(1000, lambda: self._do_capture(gw))

    def _do_capture(self, gw):
        self.status_var.set("正在截图...")
        self.root.update()
        pil = gw.capture_content()
        self.root.deiconify()
        if pil is None:
            messagebox.showerror("错误", "截图失败")
            self.status_var.set("截图失败")
            return
        self.original_image = pil
        self._clear_selection()
        self._zoom_fit()
        self.status_var.set(f"截图完成: {pil.width}x{pil.height}")

    def _auto_cycle(self):
        if not self.auto_var.get():
            self.auto_timer_id = None
            return
        self.do_screenshot()
        interval = max(1, int(self.interval_var.get() or 3))
        self.auto_timer_id = self.root.after(interval * 1000, self._auto_cycle)

    def _toggle_auto(self):
        if self.auto_var.get():
            self._auto_cycle()
        elif self.auto_timer_id:
            self.root.after_cancel(self.auto_timer_id)
            self.auto_timer_id = None

    # ── 图片显示 ──────────────────────────────────────────

    def display_image(self):
        if self.original_image is None:
            return
        scale = ZOOM_STEPS[self.zoom_index]
        cw = max(100, self.canvas.winfo_width())
        ch = max(100, self.canvas.winfo_height())

        fit = min(cw / self.original_image.width, ch / self.original_image.height)
        self.display_scale = fit * scale

        dw = int(self.original_image.width * self.display_scale)
        dh = int(self.original_image.height * self.display_scale)

        resized = self.original_image.resize((dw, dh), Image.LANCZOS)
        self.display_photo = ImageTk.PhotoImage(resized)

        self.canvas.delete("all")
        self.canvas.config(scrollregion=(0, 0, dw, dh))
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.display_photo)
        self.selection_rect = None
        self._draw_selection_overlay()
        self.zoom_var.set(f"{int(scale * 100)}%")

    def _draw_selection_overlay(self):
        self.canvas.delete("sel")
        if self.selection_start and self.selection_end:
            sx, sy = self._img_to_canvas(*self.selection_start)
            ex, ey = self._img_to_canvas(*self.selection_end)
            x1, y1 = min(sx, ex), min(sy, ey)
            x2, y2 = max(sx, ex), max(sy, ey)
            self.canvas.create_rectangle(
                x1, y1, x2, y2, outline="#00ff00", width=2, tags="sel")
            self.canvas.create_text(
                (x1 + x2) // 2, y1 - 12, text=f"({x1},{y1}) {x2-x1}x{y2-y1}",
                fill="#00ff00", font=("Consolas", 10), tags="sel")

    def _update_sel_rect(self):
        self.canvas.delete("sel")
        if not self.selection_start or not self.selection_end:
            return
        sx, sy = self._img_to_canvas(*self.selection_start)
        ex, ey = self._img_to_canvas(*self.selection_end)
        x1, y1 = min(sx, ex), min(sy, ey)
        x2, y2 = max(sx, ex), max(sy, ey)
        self.canvas.create_rectangle(
            x1, y1, x2, y2, outline="#00ff00", width=2, tags="sel")
        self.canvas.create_text(
            (x1 + x2) // 2, y1 - 12, text=f"({x1},{y1}) {x2-x1}x{y2-y1}",
            fill="#00ff00", font=("Consolas", 10), tags="sel")

    # ── 坐标转换 ──────────────────────────────────────────

    def _img_to_canvas(self, ix, iy):
        return (int(ix * self.display_scale), int(iy * self.display_scale))

    def _canvas_to_img(self, cx, cy):
        scroll_x = self.canvas.canvasx(0)
        scroll_y = self.canvas.canvasy(0)
        img_x = (cx + scroll_x) / self.display_scale
        img_y = (cy + scroll_y) / self.display_scale
        return (int(img_x), int(img_y))

    def _get_selection_rect(self):
        if not self.selection_start or not self.selection_end:
            return None
        x1, y1 = self.selection_start
        x2, y2 = self.selection_end
        return (min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))

    # ── 鼠标事件 ──────────────────────────────────────────

    def _on_mouse_down(self, event):
        if self.original_image is None:
            return
        self._clear_selection()
        self.selection_start = self._canvas_to_img(event.x, event.y)
        self.selection_end = None

    def _on_mouse_move(self, event):
        if self.original_image is None or self.selection_start is None:
            return
        self.selection_end = self._canvas_to_img(event.x, event.y)
        rect = self._get_selection_rect()
        if rect:
            self.coord_var.set(f"选区: ({rect[0]}, {rect[1]}, {rect[2]}, {rect[3]})")
        self._update_sel_rect()

    def _on_mouse_up(self, event):
        if self.selection_start and self.selection_end:
            rect = self._get_selection_rect()
            if rect and rect[2] > 5 and rect[3] > 5:
                self.coord_var.set(f"选区: ({rect[0]}, {rect[1]}, {rect[2]}, {rect[3]})")
            else:
                self._clear_selection()

    def _on_hover(self, event):
        if self.original_image is None:
            return
        self.canvas.delete("hover")
        cx, cy = self._canvas_to_img(event.x, event.y)
        if 0 <= cx < self.original_image.width and 0 <= cy < self.original_image.height:
            rgb = self.original_image.getpixel((cx, cy))
            color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}" if len(rgb) >= 3 else "#000"
            sx, sy = self._img_to_canvas(cx, cy)
            self.canvas.create_line(sx - 20, sy, sx + 20, sy, fill="#ff4444", width=1, tags="hover")
            self.canvas.create_line(sx, sy - 20, sx, sy + 20, fill="#ff4444", width=1, tags="hover")
            self.canvas.create_text(sx + 15, sy - 15, anchor=tk.W,
                                    text=f"({cx},{cy}) {color}", fill="#ffffff",
                                    font=("Consolas", 9), tags="hover")

    def _on_scroll(self, event):
        delta = 1 if event.delta > 0 else -1
        self._zoom(delta)

    # ── 缩放 ──────────────────────────────────────────────

    def _zoom(self, direction):
        idx = self.zoom_index + direction
        if 0 <= idx < len(ZOOM_STEPS):
            self.zoom_index = idx
            self.display_image()

    def _zoom_fit(self):
        if self.original_image is None:
            return
        self.zoom_index = 3
        self.display_image()

    # ── 选区操作 ──────────────────────────────────────────

    def _clear_selection(self):
        self.selection_start = None
        self.selection_end = None
        self.selection_rect = None
        self.coord_var.set("选区: 无")
        if self.original_image:
            self.display_image()

    def save_template(self):
        rect = self._get_selection_rect()
        if not rect:
            messagebox.showwarning("提示", "请先在图片上拖拽选择区域")
            return
        if rect[2] < 5 or rect[3] < 5:
            messagebox.showwarning("提示", "选区太小，请选择更大区域")
            return

        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请输入模板名称")
            return

        cropped = self.original_image.crop((rect[0], rect[1], rect[0] + rect[2], rect[1] + rect[3]))
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        subdir = os.path.dirname(name)
        if subdir:
            os.makedirs(os.path.join(OUTPUT_DIR, subdir), exist_ok=True)

        path = os.path.join(OUTPUT_DIR, name + ".png")
        cropped.save(path)
        self.status_var.set(f"已保存: {name}.png")
        self._refresh_thumbnails()
        messagebox.showinfo("保存成功", self._yaml_text(name, rect))

    def copy_region(self):
        rect = self._get_selection_rect()
        if not rect:
            messagebox.showwarning("提示", "请先选择区域")
            return
        text = f"region: [{rect[0]}, {rect[1]}, {rect[2]}, {rect[3]}]"
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_var.set("region 已复制到剪贴板")

    def copy_yaml(self):
        rect = self._get_selection_rect()
        name = self.name_var.get().strip()
        if not rect or not name:
            messagebox.showwarning("提示", "请先选择区域并输入名称")
            return
        text = self._yaml_text(name, rect)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_var.set("YAML 已复制到剪贴板")

    def _yaml_text(self, name, rect):
        return (f'  - action: find_and_click\n'
                f'      template: "{name}.png"\n'
                f'      region: [{rect[0]}, {rect[1]}, {rect[2]}, {rect[3]}]\n'
                f'      optional: true')

    # ── 模板缩略图 ────────────────────────────────────────

    def _refresh_thumbnails(self):
        for w in self.thumb_frame.winfo_children():
            w.destroy()
        self.thumb_refs = []

        if not os.path.isdir(OUTPUT_DIR):
            return

        files = sorted(f for f in os.listdir(OUTPUT_DIR) if f.lower().endswith((".png", ".jpg", ".jpeg")))
        for fname in files:
            frame = ttk.Frame(self.thumb_frame)
            frame.pack(side=tk.LEFT, padx=3)

            try:
                img = Image.open(os.path.join(OUTPUT_DIR, fname))
                img.thumbnail((80, 80))
                photo = ImageTk.PhotoImage(img)
                self.thumb_refs.append(photo)

                lbl = tk.Label(frame, image=photo, relief=tk.RIDGE, borderwidth=1)
                lbl.pack()
                lbl.bind("<Double-Button-1>", lambda e, n=fname: self._preview_template(n))

                ttk.Label(frame, text=fname[:12], font=("Consolas", 7)).pack()
                ttk.Label(frame, text=f"{img.width}x{img.height}", font=("Consolas", 7), foreground="gray").pack()
            except Exception:
                pass

    def _preview_template(self, fname):
        path = os.path.join(OUTPUT_DIR, fname)
        if not os.path.exists(path):
            return

        top = tk.Toplevel(self.root)
        top.title(f"预览 - {fname}")
        img = Image.open(path)
        max_w, max_h = 600, 500
        img.thumbnail((max_w, max_h))
        photo = ImageTk.PhotoImage(img)
        tk.Label(top, image=photo).pack(padx=10, pady=10)
        top.photo = photo

        info = ttk.Frame(top)
        info.pack(pady=(0, 10))
        ttk.Label(info, text=f"尺寸: {img.width}x{img.height}").pack(side=tk.LEFT, padx=10)

        def do_delete():
            if messagebox.askyesno("确认", f"删除 '{fname}'?"):
                os.remove(path)
                top.destroy()
                self._refresh_thumbnails()
                self.status_var.set(f"已删除: {fname}")

        ttk.Button(info, text="删除", command=do_delete).pack(side=tk.RIGHT, padx=10)

    # ── F2 热键轮询 ──────────────────────────────────────

    def _poll_f2(self):
        try:
            down = win32api.GetAsyncKeyState(KEY_F2) & 0x8000
            if down and not self.f2_was_down:
                self.f2_was_down = True
                self.do_screenshot()
            elif not down:
                self.f2_was_down = False
        except Exception:
            pass
        self.root.after(100, self._poll_f2)

    # ── 关闭 ──────────────────────────────────────────────

    def _on_close(self):
        if self.auto_timer_id:
            self.root.after_cancel(self.auto_timer_id)
        self.root.destroy()


if __name__ == "__main__":
    if Image is None:
        print("错误: 需要安装 Pillow: pip install Pillow")
        sys.exit(1)
    CaptureGUI()
