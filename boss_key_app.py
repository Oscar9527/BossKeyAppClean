import sys
import ctypes
import copy
from ctypes import wintypes
import win32con
import win32gui
import win32api
import win32process
import win32event 
import tkinter as tk
from tkinter import messagebox, ttk, filedialog, colorchooser
import tkinter.font as tkfont
import threading
import json
import psutil
import logging
import os
import webbrowser
from PIL import Image, ImageDraw, ImageOps, ImageTk
from pystray import Icon as pystray_icon, Menu as pystray_menu, MenuItem as pystray_menu_item
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume

# --- 日志设置 ---
logging.basicConfig(filename='boss_key_app.log', level=logging.INFO, format='%(asctime)s - %(message)s', encoding='utf-8')

CONFIG_FILE = "config.json"
DISGUISE_HOTKEY_ID = 1
BOSS_KEY_HOTKEY_ID = 2
ERROR_ALREADY_EXISTS = 183
APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DEFAULT_RAINBOW_COLORS = ["#FF0000", "#FF7F00", "#FFFF00", "#00C853", "#2979FF", "#7B1FA2", "#D500F9"]
DEFAULT_AD_FONT = "Microsoft YaHei UI"
PRIVATE_FONT_FILES = {
    "ZCOOL KuaiLe": os.path.join("assets", "fonts", "ZCOOLKuaiLe-Regular.ttf"),
    "Ma Shan Zheng": os.path.join("assets", "fonts", "MaShanZheng-Regular.ttf"),
    "ZCOOL QingKe HuangYou": os.path.join("assets", "fonts", "ZCOOLQingKeHuangYou-Regular.ttf"),
}
TEXT_OUTLINE_OFFSETS = [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)]
IMAGE_FILE_TYPES = [
    ("图片文件", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"),
    ("所有文件", "*.*"),
]


def deep_merge_dict(base, override):
    result = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(result.get(key), dict) and isinstance(value, dict):
            result[key] = deep_merge_dict(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def normalize_hex_color(value, fallback):
    if not value:
        return fallback
    color = str(value).strip()
    if not color.startswith("#"):
        color = f"#{color}"
    if len(color) not in (4, 7):
        return fallback
    return color.upper()


def parse_color_list(value, fallback):
    if isinstance(value, list):
        colors = [normalize_hex_color(item, "") for item in value]
    else:
        colors = [normalize_hex_color(item.strip(), "") for item in str(value).split(",")]
    colors = [color for color in colors if color]
    return colors or fallback


def safe_int(value, fallback, minimum=None, maximum=None):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = fallback
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def get_font_tuple(style_config, font_key, size_key, default_size, bold=False):
    family = style_config.get(font_key) or style_config.get("font_family") or DEFAULT_AD_FONT
    size = safe_int(style_config.get(size_key), default_size, 8, 72)
    if bold:
        return (family, size, "bold")
    return (family, size)


def load_private_fonts():
    if os.name != "nt":
        return []
    loaded_fonts = []
    font_flag_private = 0x10
    for font_name, relative_path in PRIVATE_FONT_FILES.items():
        font_path = resolve_asset_path(relative_path)
        if not os.path.exists(font_path):
            continue
        try:
            if ctypes.windll.gdi32.AddFontResourceExW(font_path, font_flag_private, 0):
                loaded_fonts.append(font_name)
        except Exception as e:
            logging.error(f"加载私有字体失败: {font_path}, {e}")
    return loaded_fonts


def normalize_url(value):
    url = str(value or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = f"https://{url}"
    return url


def resolve_asset_path(path):
    if not path:
        return ""
    normalized = os.path.normpath(str(path))
    if os.path.isabs(normalized):
        return normalized
    return os.path.join(APP_DIR, normalized)


def get_selected_window_summary(target_process_name, target_title, target_class):
    parts = [target_process_name or "未选择"]
    if target_title:
        parts.append(target_title)
    if target_class:
        parts.append(target_class)
    return " | ".join(parts)


class WindowSelectorDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("选择窗口/进程")
        self.geometry("860x520")
        self.minsize(760, 460)
        self.transient(master)
        self.grab_set()
        self.result = None
        self.windows = []

        self.search_var = tk.StringVar()
        search_frame = ttk.Frame(self, padding=8)
        search_frame.pack(fill="x")
        ttk.Label(search_frame, text="搜索").pack(side="left")
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 8))
        ttk.Button(search_frame, text="刷新", command=self.refresh_windows).pack(side="left")

        columns = ("title", "process", "pid", "class_name")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("title", text="窗口标题")
        self.tree.heading("process", text="进程名")
        self.tree.heading("pid", text="PID")
        self.tree.heading("class_name", text="类名")
        self.tree.column("title", width=340, anchor="w")
        self.tree.column("process", width=170, anchor="w")
        self.tree.column("pid", width=80, anchor="center")
        self.tree.column("class_name", width=180, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        button_frame = ttk.Frame(self, padding=(8, 0, 8, 8))
        button_frame.pack(fill="x")
        ttk.Button(button_frame, text="选择", command=self.confirm_selection).pack(side="right")
        ttk.Button(button_frame, text="取消", command=self.cancel).pack(side="right", padx=(0, 8))

        self.search_var.trace_add("write", lambda *_: self.populate_tree())
        self.tree.bind("<Double-1>", lambda event: self.confirm_selection())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self.refresh_windows()
        search_entry.focus_set()

    def refresh_windows(self):
        windows = []

        def collect(hwnd, data):
            if not win32gui.IsWindowVisible(hwnd):
                return
            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                return
            try:
                class_name = win32gui.GetClassName(hwnd)
            except Exception:
                class_name = ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = ""
            try:
                process_name = psutil.Process(pid).name()
            except Exception:
                pass
            data.append({
                "hwnd": hwnd,
                "title": title,
                "process_name": process_name,
                "pid": pid,
                "class_name": class_name,
            })

        win32gui.EnumWindows(collect, windows)
        windows.sort(key=lambda item: (item["process_name"].lower(), item["title"].lower()))
        self.windows = windows
        self.populate_tree()

    def populate_tree(self):
        search_term = self.search_var.get().strip().lower()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for window in self.windows:
            haystack = " ".join([
                window["title"],
                window["process_name"],
                window["class_name"],
                str(window["pid"]),
            ]).lower()
            if search_term and search_term not in haystack:
                continue
            self.tree.insert(
                "",
                "end",
                values=(
                    window["title"],
                    window["process_name"],
                    window["pid"],
                    window["class_name"],
                ),
            )

    def confirm_selection(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择一个窗口。", parent=self)
            return
        values = self.tree.item(selected[0], "values")
        self.result = {
            "target_process_name": values[1],
            "target_window_title": values[0],
            "target_window_class": values[3],
            "target_pid": int(values[2]),
        }
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()

# --- 伪装广告父窗口 ---
class DisguiseFrame(tk.Toplevel):
    def __init__(self, master, app_instance):
        super().__init__(master)
        self.app = app_instance
        self.overrideredirect(True)
        self.wm_attributes("-topmost", 1)
        self.config(bg="white", relief="solid", borderwidth=1)

        self.after_ids = {}
        self.current_ad_index = 0
        self.ad_image_paths = []
        self.bg_photo = None
        self.card_photo = None
        self.active_marquee_canvas = None
        self.active_marquee_text_id = None
        self.rainbow_index = 0
        self.layout_mode = "text_only"
        self.marquee_enabled = True
        self.animation_enabled = True
        self.rainbow_enabled = True
        self.pulse_enabled = True
        self.badge_enabled = True
        self.background_title_enabled = False
        self.badge_text = "限时福利"
        self.marquee_speed = 2
        self.background_height = 120
        self.image_rotation_ms = 5000
        self.rainbow_colors = DEFAULT_RAINBOW_COLORS
        self.animation_font_base = (DEFAULT_AD_FONT, 18, "bold")
        self.animation_font_pulse = (DEFAULT_AD_FONT, 20, "bold")
        self.animation_pulse_state = False
        self.bg_text_initialized = False
        self.ad_links = {"title": "", "marquee": "", "animation": ""}
        self.drag_started = False
        self.drag_root_x = 0
        self.drag_root_y = 0
        self.x = 0
        self.y = 0

        self.title_bar = tk.Frame(self, bg="#0078D7", height=25)
        self.title_bar.pack(side="top", fill="x")
        self.title_label = tk.Label(self.title_bar, bg="#0078D7", fg="white", font=("Microsoft YaHei UI", 10))
        self.title_label.pack(side="left", padx=10)

        close_button = tk.Button(
            self.title_bar,
            text="X",
            command=self.app.close_disguised_process,
            bg="#E81123",
            activebackground="#F1707A",
            fg="white",
            activeforeground="white",
            relief="flat",
            font=("Arial", 10, "bold"),
            width=4,
            height=1,
            borderwidth=0,
        )
        close_button.pack(side="right")

        self.ad_frame = tk.Frame(self, bg="white", borderwidth=0, highlightthickness=0)
        self.ad_frame.pack(side="top", fill="x", pady=0, padx=0)

        self.bg_canvas = tk.Canvas(self.ad_frame, bg="white", height=120, borderwidth=0, highlightthickness=0)
        self.bg_image_id = None
        self.bg_title_id = self.bg_canvas.create_text(16, 26, anchor="w")
        self.bg_title_shadow_ids = [
            self.bg_canvas.create_text(16, 26, anchor="w")
            for _ in TEXT_OUTLINE_OFFSETS
        ]
        self.bg_marquee_id = self.bg_canvas.create_text(16, 62, anchor="w")
        self.bg_marquee_shadow_ids = [
            self.bg_canvas.create_text(16, 62, anchor="w")
            for _ in TEXT_OUTLINE_OFFSETS
        ]
        self.bg_animation_shadow_ids = [
            self.bg_canvas.create_text(16, 98, anchor="center")
            for _ in TEXT_OUTLINE_OFFSETS
        ]
        self.bg_animation_id = self.bg_canvas.create_text(16, 98, anchor="center")
        self.bg_badge_shape_id = self.bg_canvas.create_polygon(0, 0, 0, 0, 0, 0, fill="#E53935", outline="")
        self.bg_badge_text_id = self.bg_canvas.create_text(0, 0, anchor="center")
        self.bg_canvas.bind("<Configure>", self.handle_bg_canvas_configure)

        self.card_frame = tk.Frame(self.ad_frame, bg="white", relief="solid", borderwidth=1)
        self.card_text_frame = tk.Frame(self.card_frame, bg="white")
        self.card_text_frame.pack(side="left", fill="both", expand=True, padx=(12, 8), pady=10)
        self.card_title_label = tk.Label(self.card_text_frame, text="", bg="white", anchor="w", justify="left")
        self.card_title_label.pack(fill="x")
        self.card_marquee_canvas = tk.Canvas(self.card_text_frame, bg="white", height=24, highlightthickness=0)
        self.card_marquee_text_id = self.card_marquee_canvas.create_text(0, 12, anchor="w")
        self.card_animation_label = tk.Label(self.card_text_frame, text="", bg="white", anchor="w", justify="left")
        self.card_animation_label.pack(fill="x", pady=(4, 0))
        self.card_image_label = tk.Label(self.card_frame, bg="white", width=180)
        self.card_image_label.pack(side="right", padx=(0, 10), pady=10)
        self.card_frame.bind("<Configure>", lambda event: self.render_current_ad_image())

        self.marquee_canvas = tk.Canvas(self.ad_frame, bg="white", height=24, highlightthickness=0)
        self.marquee_text_id = self.marquee_canvas.create_text(0, 12, anchor="w")
        self.animation_label = tk.Label(self.ad_frame, text="", bg="white", font=("Arial", 11, "bold"))

        self.content_area = tk.Frame(self, bg="black")
        self.content_area.pack(side="top", fill="both", expand=True, padx=10, pady=(0, 10))

        self.update_content()
        self.bind_drag_sources()

    def bind_drag_sources(self):
        for widget in [
            self.title_bar,
            self.title_label,
            self.ad_frame,
            self.bg_canvas,
            self.card_frame,
            self.card_text_frame,
            self.card_title_label,
            self.card_marquee_canvas,
            self.card_animation_label,
            self.card_image_label,
            self.marquee_canvas,
            self.animation_label,
        ]:
            widget.bind("<B1-Motion>", self.move_window)
            widget.bind("<ButtonPress-1>", self.get_pos)
        self.title_label.bind("<ButtonRelease-1>", lambda event: self.open_link("title"))
        self.card_title_label.bind("<ButtonRelease-1>", lambda event: self.open_link("title"))
        self.animation_label.bind("<ButtonRelease-1>", lambda event: self.open_link("animation"))
        self.card_animation_label.bind("<ButtonRelease-1>", lambda event: self.open_link("animation"))
        self.marquee_canvas.bind("<ButtonRelease-1>", lambda event: self.open_link("marquee"))
        self.card_marquee_canvas.bind("<ButtonRelease-1>", lambda event: self.open_link("marquee"))
        self.bg_canvas.tag_bind("title_link", "<ButtonRelease-1>", lambda event: self.open_link("title"))
        self.bg_canvas.tag_bind("marquee_link", "<ButtonRelease-1>", lambda event: self.open_link("marquee"))
        self.bg_canvas.tag_bind("animation_link", "<ButtonRelease-1>", lambda event: self.open_link("animation"))

    def canvas_text_group(self, text_id):
        if text_id == self.bg_title_id:
            return [*self.bg_title_shadow_ids, self.bg_title_id]
        if text_id == self.bg_marquee_id:
            return [*self.bg_marquee_shadow_ids, self.bg_marquee_id]
        if text_id == self.bg_animation_id:
            return [*self.bg_animation_shadow_ids, self.bg_animation_id]
        return [text_id]

    def canvas_group_bbox(self, canvas, text_id):
        boxes = []
        for item_id in self.canvas_text_group(text_id):
            try:
                box = canvas.bbox(item_id)
            except tk.TclError:
                box = None
            if box:
                boxes.append(box)
        if not boxes:
            return None
        return (
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        )

    def move_canvas_text_group(self, canvas, text_id, dx, dy):
        for item_id in self.canvas_text_group(text_id):
            canvas.move(item_id, dx, dy)

    def set_canvas_text_group_x(self, canvas, text_id, x):
        box = self.canvas_group_bbox(canvas, text_id)
        if not box:
            return
        self.move_canvas_text_group(canvas, text_id, x - box[0], 0)

    def handle_bg_canvas_configure(self, event=None):
        self.update_background_text_positions(reset_marquee=not self.bg_text_initialized)
        self.bg_text_initialized = True
        self.render_current_ad_image()

    def open_link(self, link_key):
        if self.drag_started:
            return
        url = normalize_url(self.ad_links.get(link_key, ""))
        if not url:
            return
        try:
            webbrowser.open(url)
        except Exception as e:
            logging.error(f"打开广告链接失败: {url}, {e}")

    def update_content(self):
        app_config = self.app.app_config
        style_config = app_config.get("text_style", {})
        display_config = app_config.get("ad_display", {})

        self.layout_mode = display_config.get("layout_mode", "text_only")
        self.marquee_enabled = bool(display_config.get("marquee_enabled", True))
        self.animation_enabled = bool(display_config.get("animation_enabled", True))
        self.rainbow_enabled = bool(display_config.get("rainbow_enabled", True))
        self.pulse_enabled = bool(display_config.get("pulse_enabled", True))
        self.badge_enabled = bool(display_config.get("badge_enabled", True))
        self.background_title_enabled = bool(display_config.get("background_title_enabled", False))
        self.badge_text = display_config.get("badge_text", "限时福利")
        self.marquee_speed = safe_int(display_config.get("marquee_speed"), 2, 1, 20)
        self.background_height = safe_int(display_config.get("background_height"), 120, 80, 260)
        self.image_rotation_ms = safe_int(display_config.get("image_rotation_seconds"), 5, 1, 3600) * 1000
        self.rainbow_colors = parse_color_list(style_config.get("rainbow_colors"), DEFAULT_RAINBOW_COLORS)
        self.rainbow_index = 0

        self.ad_title = app_config.get("ad_title", "")
        self.ad_text = app_config.get("ad_text", "")
        self.animation_text = app_config.get("animation_text", "")
        self.ad_links = app_config.get("ad_links", {}) or {}
        self.title_color = normalize_hex_color(style_config.get("title_color"), "#FFFFFF")
        self.marquee_color = normalize_hex_color(style_config.get("marquee_color"), "#D32F2F")
        self.animation_color = normalize_hex_color(style_config.get("animation_color"), self.rainbow_colors[0])
        self.ad_background = normalize_hex_color(style_config.get("ad_background"), "#FFFFFF")

        self.ad_image_paths = [path for path in app_config.get("ad_images", []) if path]
        if self.current_ad_index >= len(self.ad_image_paths):
            self.current_ad_index = 0
        if self.layout_mode == "text_only" and self.ad_image_paths:
            self.layout_mode = "background"

        self._select_layout()
        self.bg_text_initialized = False
        self._apply_text_styles(style_config)
        self.render_current_ad_image()
        self.after(20, self.reset_marquee)

    def _select_layout(self):
        for widget in [self.bg_canvas, self.card_frame, self.marquee_canvas, self.animation_label]:
            widget.pack_forget()

        self.ad_frame.config(bg=self.ad_background)
        self.bg_canvas.config(bg=self.ad_background, height=self.background_height)
        self.card_frame.config(bg=self.ad_background)
        self.card_text_frame.config(bg=self.ad_background)
        self.card_title_label.config(bg=self.ad_background)
        self.card_marquee_canvas.config(bg=self.ad_background)
        self.card_animation_label.config(bg=self.ad_background)
        self.card_image_label.config(bg=self.ad_background)
        self.marquee_canvas.config(bg=self.ad_background)
        self.animation_label.config(bg=self.ad_background)

        if self.layout_mode == "background":
            self.bg_canvas.pack(fill="x")
            self.active_marquee_canvas = self.bg_canvas
            self.active_marquee_text_id = self.bg_marquee_id
        elif self.layout_mode == "card":
            self.card_frame.pack(fill="x")
            if self.marquee_enabled:
                self.card_marquee_canvas.pack(fill="x", pady=(4, 0))
            else:
                self.card_marquee_canvas.pack_forget()
            if self.animation_enabled:
                self.card_animation_label.pack(fill="x", pady=(4, 0))
            else:
                self.card_animation_label.pack_forget()
            self.active_marquee_canvas = self.card_marquee_canvas
            self.active_marquee_text_id = self.card_marquee_text_id
        else:
            if self.marquee_enabled:
                self.marquee_canvas.pack(fill="x")
            if self.animation_enabled:
                self.animation_label.pack(fill="x")
            self.active_marquee_canvas = self.marquee_canvas
            self.active_marquee_text_id = self.marquee_text_id

    def _apply_text_styles(self, style_config):
        title_font = get_font_tuple(style_config, "title_font_family", "title_size", 18, bold=True)
        marquee_font = get_font_tuple(style_config, "marquee_font_family", "marquee_size", 22, bold=True)
        animation_font = get_font_tuple(style_config, "animation_font_family", "animation_size", 18, bold=True)
        animation_family = style_config.get("animation_font_family") or style_config.get("font_family") or DEFAULT_AD_FONT
        animation_size = safe_int(style_config.get("animation_size"), 18, 8, 72)
        self.animation_font_base = (animation_family, animation_size, "bold")
        self.animation_font_pulse = (animation_family, min(animation_size + 2, 72), "bold")

        self.title_label.config(text=self.ad_title, fg=self.title_color, font=title_font, cursor=self.link_cursor("title"))

        marquee_text = self.ad_text if self.marquee_enabled else ""
        self.marquee_canvas.itemconfig(self.marquee_text_id, text=marquee_text, fill=self.marquee_color, font=marquee_font)
        self.card_marquee_canvas.itemconfig(self.card_marquee_text_id, text=marquee_text, fill=self.marquee_color, font=marquee_font)
        self.marquee_canvas.config(cursor=self.link_cursor("marquee") if marquee_text else "")
        self.card_marquee_canvas.config(cursor=self.link_cursor("marquee") if marquee_text else "")

        animation_text = self.animation_text if self.animation_enabled else ""
        self.animation_label.config(text=animation_text, fg=self.animation_color, font=animation_font, cursor=self.link_cursor("animation") if animation_text else "")
        self.card_title_label.config(text=self.ad_title, fg=normalize_hex_color(style_config.get("card_title_color"), "#1F2937"), font=title_font, cursor=self.link_cursor("title"))
        self.card_animation_label.config(text=animation_text, fg=self.animation_color, font=animation_font, cursor=self.link_cursor("animation") if animation_text else "")

        self.update_background_text_positions(reset_marquee=True)
        self.bg_text_initialized = True
        shadow_color = normalize_hex_color(style_config.get("text_shadow_color"), "#101010")
        self.apply_outlined_canvas_text(
            self.bg_title_id,
            self.bg_title_shadow_ids,
            self.ad_title if self.background_title_enabled else "",
            normalize_hex_color(style_config.get("background_title_color"), "#FFD54F"),
            shadow_color,
            title_font,
            ("title_link",),
        )
        self.apply_outlined_canvas_text(
            self.bg_marquee_id,
            self.bg_marquee_shadow_ids,
            marquee_text,
            self.marquee_color,
            shadow_color,
            marquee_font,
            ("marquee_link",),
        )
        self.bg_canvas.itemconfig(self.bg_animation_id, text=animation_text, fill=self.animation_color, font=animation_font)
        for shadow_id in self.bg_animation_shadow_ids:
            self.bg_canvas.itemconfig(shadow_id, text=animation_text, fill=shadow_color, font=animation_font, tags=("animation_link",))
        self.bg_canvas.itemconfig(self.bg_title_id, tags=("title_link",))
        self.bg_canvas.itemconfig(self.bg_marquee_id, tags=("marquee_link",))
        self.bg_canvas.itemconfig(self.bg_animation_id, tags=("animation_link",))
        self.bg_canvas.itemconfig(
            self.bg_badge_text_id,
            text=self.badge_text if self.badge_enabled else "",
            fill="#FFFFFF",
            font=(style_config.get("title_font_family") or style_config.get("font_family") or DEFAULT_AD_FONT, 12, "bold"),
        )
        self.bg_canvas.itemconfig(self.bg_badge_shape_id, state="normal" if self.badge_enabled else "hidden")
        self.bg_canvas.itemconfig(self.bg_badge_text_id, state="normal" if self.badge_enabled else "hidden")

    def link_cursor(self, link_key):
        return "hand2" if normalize_url(self.ad_links.get(link_key, "")) else ""

    def update_background_text_positions(self, reset_marquee=False):
        width = max(self.bg_canvas.winfo_width(), 1)
        title_y = max(22, int(self.background_height * 0.22))
        marquee_y = max(title_y + 26, int(self.background_height * 0.52))
        animation_y = min(self.background_height - 20, int(self.background_height * 0.80))
        animation_x = max(20, width // 2)
        self.bg_canvas.coords(self.bg_title_id, 16, title_y)
        for shadow_id, (offset_x, offset_y) in zip(self.bg_title_shadow_ids, TEXT_OUTLINE_OFFSETS):
            self.bg_canvas.coords(shadow_id, 16 + offset_x, title_y + offset_y)
        if reset_marquee:
            self.bg_canvas.coords(self.bg_marquee_id, width, marquee_y)
            for shadow_id, (offset_x, offset_y) in zip(self.bg_marquee_shadow_ids, TEXT_OUTLINE_OFFSETS):
                self.bg_canvas.coords(shadow_id, width + offset_x, marquee_y + offset_y)
        else:
            current_y = self.bg_canvas.coords(self.bg_marquee_id)
            if current_y:
                delta_y = marquee_y - current_y[1]
                self.move_canvas_text_group(self.bg_canvas, self.bg_marquee_id, 0, delta_y)
        for shadow_id, (offset_x, offset_y) in zip(self.bg_animation_shadow_ids, TEXT_OUTLINE_OFFSETS):
            self.bg_canvas.coords(shadow_id, animation_x + offset_x, animation_y + offset_y)
        self.bg_canvas.coords(self.bg_animation_id, animation_x, animation_y)
        self.bg_canvas.coords(self.bg_badge_shape_id, width - 96, 0, width, 0, width, 34, width - 130, 34)
        self.bg_canvas.coords(self.bg_badge_text_id, width - 54, 17)

    def apply_outlined_canvas_text(self, text_id, shadow_ids, text, fill, outline, font, tags):
        for shadow_id in shadow_ids:
            self.bg_canvas.itemconfig(shadow_id, text=text, fill=outline, font=font, tags=tags)
        self.bg_canvas.itemconfig(text_id, text=text, fill=fill, font=font, tags=tags)

    def current_image_path(self):
        if not self.ad_image_paths:
            return None
        return resolve_asset_path(self.ad_image_paths[self.current_ad_index % len(self.ad_image_paths)])

    def render_current_ad_image(self):
        image_path = self.current_image_path()
        if self.bg_image_id:
            self.bg_canvas.delete(self.bg_image_id)
            self.bg_image_id = None
        self.card_image_label.config(image="", text="")
        self.bg_photo = None
        self.card_photo = None

        if not image_path or not os.path.exists(image_path):
            return

        try:
            with Image.open(image_path) as image:
                image = image.convert("RGB")
                if self.layout_mode == "background":
                    width = max(self.bg_canvas.winfo_width(), 300)
                    height = max(self.background_height, 80)
                    fitted = ImageOps.fit(image, (width, height), method=Image.LANCZOS)
                    self.bg_photo = ImageTk.PhotoImage(fitted)
                    self.bg_image_id = self.bg_canvas.create_image(0, 0, anchor="nw", image=self.bg_photo)
                    self.bg_canvas.tag_lower(self.bg_image_id)
                    for text_id in [
                        *self.bg_title_shadow_ids,
                        self.bg_title_id,
                        *self.bg_marquee_shadow_ids,
                        self.bg_marquee_id,
                        *self.bg_animation_shadow_ids,
                        self.bg_animation_id,
                        self.bg_badge_shape_id,
                        self.bg_badge_text_id,
                    ]:
                        self.bg_canvas.tag_raise(text_id)
                elif self.layout_mode == "card":
                    thumb = ImageOps.contain(image, (180, 105), method=Image.LANCZOS)
                    self.card_photo = ImageTk.PhotoImage(thumb)
                    self.card_image_label.config(image=self.card_photo)
        except Exception as e:
            logging.error(f"加载广告图片失败: {image_path}, {e}")

    def get_embed_offsets(self):
        self.update_idletasks()
        x = self.content_area.winfo_x() or 10
        y = self.content_area.winfo_y() or 85
        return x, y

    def get_frame_size_for_target(self, child_width, child_height):
        x, y = self.get_embed_offsets()
        right_margin = x
        bottom_margin = 10
        return child_width + x + right_margin, child_height + y + bottom_margin

    def start_animations(self):
        self.stop_animations()
        if self.marquee_enabled:
            self.animate_marquee()
        if self.animation_enabled and self.rainbow_enabled:
            self.animate_rainbow()
        if self.animation_enabled and self.pulse_enabled:
            self.animate_pulse()
        self.animate_border()
        self.schedule_image_rotation()

    def stop_animations(self):
        for after_id in self.after_ids.values():
            if after_id:
                try:
                    self.after_cancel(after_id)
                except tk.TclError:
                    pass
        self.after_ids = {}

    def reset_marquee(self):
        if not self.marquee_enabled or not self.active_marquee_canvas or not self.active_marquee_text_id:
            return
        try:
            canvas = self.active_marquee_canvas
            if canvas == self.bg_canvas:
                self.set_canvas_text_group_x(canvas, self.active_marquee_text_id, canvas.winfo_width())
            else:
                coords = canvas.coords(self.active_marquee_text_id)
                y = coords[1] if len(coords) > 1 else 12
                canvas.coords(self.active_marquee_text_id, canvas.winfo_width(), y)
        except tk.TclError:
            pass

    def animate_marquee(self):
        if not self.marquee_enabled or not self.active_marquee_canvas or not self.active_marquee_text_id:
            return
        canvas = self.active_marquee_canvas
        text_id = self.active_marquee_text_id
        try:
            if canvas == self.bg_canvas:
                bbox = self.canvas_group_bbox(canvas, text_id)
            else:
                bbox = canvas.bbox(text_id)
            if not bbox:
                self.after_ids["marquee"] = self.after(50, self.animate_marquee)
                return
            x1, y1, x2, y2 = bbox
            if x2 < 0:
                if canvas == self.bg_canvas:
                    self.set_canvas_text_group_x(canvas, text_id, canvas.winfo_width())
                else:
                    coords = canvas.coords(text_id)
                    y = coords[1] if len(coords) > 1 else 12
                    canvas.coords(text_id, canvas.winfo_width(), y)
            else:
                if canvas == self.bg_canvas:
                    self.move_canvas_text_group(canvas, text_id, -self.marquee_speed, 0)
                else:
                    canvas.move(text_id, -self.marquee_speed, 0)
        except (tk.TclError, TypeError):
            pass
        self.after_ids["marquee"] = self.after(50, self.animate_marquee)

    def set_animation_color(self, color):
        if self.layout_mode == "background":
            self.bg_canvas.itemconfig(self.bg_animation_id, fill=color)
        elif self.layout_mode == "card":
            self.card_animation_label.config(fg=color)
        else:
            self.animation_label.config(fg=color)

    def set_animation_font(self, font):
        if self.layout_mode == "background":
            self.bg_canvas.itemconfig(self.bg_animation_id, font=font)
            for shadow_id in self.bg_animation_shadow_ids:
                self.bg_canvas.itemconfig(shadow_id, font=font)
            self.update_background_text_positions(reset_marquee=False)
        elif self.layout_mode == "card":
            self.card_animation_label.config(font=font)
        else:
            self.animation_label.config(font=font)

    def animate_pulse(self):
        self.animation_pulse_state = not self.animation_pulse_state
        self.set_animation_font(self.animation_font_pulse if self.animation_pulse_state else self.animation_font_base)
        self.after_ids["pulse"] = self.after(520, self.animate_pulse)

    def animate_rainbow(self):
        if not self.rainbow_enabled:
            return
        colors = self.rainbow_colors or DEFAULT_RAINBOW_COLORS
        self.rainbow_index = (self.rainbow_index + 1) % len(colors)
        self.set_animation_color(colors[self.rainbow_index])
        self.after_ids["rainbow"] = self.after(300, self.animate_rainbow)

    def schedule_image_rotation(self):
        if self.layout_mode not in ("background", "card") or len(self.ad_image_paths) <= 1:
            return
        self.after_ids["image"] = self.after(self.image_rotation_ms, self.rotate_ad_image)

    def rotate_ad_image(self):
        if len(self.ad_image_paths) <= 1:
            return
        self.current_ad_index = (self.current_ad_index + 1) % len(self.ad_image_paths)
        self.render_current_ad_image()
        self.schedule_image_rotation()

    def animate_border(self):
        current_relief = self.cget("relief")
        next_relief = "sunken" if current_relief == "solid" else "solid"
        self.config(relief=next_relief, borderwidth=1 if next_relief == "solid" else 2)
        self.after_ids["border"] = self.after(200, self.animate_border)

    def get_pos(self, event):
        self.x, self.y = event.x, event.y
        self.drag_root_x, self.drag_root_y = event.x_root, event.y_root
        self.drag_started = False

    def move_window(self, event):
        if abs(event.x_root - self.drag_root_x) > 4 or abs(event.y_root - self.drag_root_y) > 4:
            self.drag_started = True
        self.geometry(f"+{event.x_root - self.x}+{event.y_root - self.y}")

# --- 设置窗口 ---
class SettingsWindow(tk.Toplevel):
    LAYOUT_LABEL_TO_VALUE = {
        "纯文字广告": "text_only",
        "背景广告图": "background",
        "图文并排卡片": "card",
    }
    LAYOUT_VALUE_TO_LABEL = {value: label for label, value in LAYOUT_LABEL_TO_VALUE.items()}

    def __init__(self, master, app_config, app_instance):
        super().__init__(master)
        self.app_config = copy.deepcopy(app_config)
        self.app = app_instance
        self.title("设置")
        self.geometry("780x640")
        self.minsize(720, 560)
        self.wm_attributes("-topmost", 1)

        self.target_var = tk.StringVar(value=self.app_config.get("target_process_name", ""))
        self.target_title_var = tk.StringVar(value=self.app_config.get("target_window_title", ""))
        self.target_class_var = tk.StringVar(value=self.app_config.get("target_window_class", ""))
        self.target_pid_var = tk.StringVar(value=str(self.app_config.get("target_pid") or ""))
        self.target_summary_var = tk.StringVar()

        self.ad_title_var = tk.StringVar(value=self.app_config.get("ad_title", ""))
        self.ad_text_var = tk.StringVar(value=self.app_config.get("ad_text", ""))
        self.anim_text_var = tk.StringVar(value=self.app_config.get("animation_text", ""))
        ad_links = self.app_config.get("ad_links", {}) or {}
        self.title_link_var = tk.StringVar(value=ad_links.get("title", ""))
        self.marquee_link_var = tk.StringVar(value=ad_links.get("marquee", ""))
        self.animation_link_var = tk.StringVar(value=ad_links.get("animation", ""))

        text_style = self.app_config.get("text_style", {})
        display_config = self.app_config.get("ad_display", {})
        layout_value = display_config.get("layout_mode", "text_only")
        self.layout_var = tk.StringVar(value=self.LAYOUT_VALUE_TO_LABEL.get(layout_value, "纯文字广告"))
        self.marquee_enabled_var = tk.BooleanVar(value=display_config.get("marquee_enabled", True))
        self.animation_enabled_var = tk.BooleanVar(value=display_config.get("animation_enabled", True))
        self.rainbow_enabled_var = tk.BooleanVar(value=display_config.get("rainbow_enabled", True))
        self.pulse_enabled_var = tk.BooleanVar(value=display_config.get("pulse_enabled", True))
        self.badge_enabled_var = tk.BooleanVar(value=display_config.get("badge_enabled", True))
        self.background_title_enabled_var = tk.BooleanVar(value=display_config.get("background_title_enabled", False))
        self.badge_text_var = tk.StringVar(value=display_config.get("badge_text", "限时福利"))
        self.marquee_speed_var = tk.StringVar(value=str(display_config.get("marquee_speed", 2)))
        self.background_height_var = tk.StringVar(value=str(display_config.get("background_height", 120)))
        self.image_rotation_var = tk.StringVar(value=str(display_config.get("image_rotation_seconds", 5)))

        base_font_family = text_style.get("font_family", DEFAULT_AD_FONT)
        self.title_font_family_var = tk.StringVar(value=text_style.get("title_font_family", base_font_family))
        self.marquee_font_family_var = tk.StringVar(value=text_style.get("marquee_font_family", base_font_family))
        self.animation_font_family_var = tk.StringVar(value=text_style.get("animation_font_family", base_font_family))
        self.title_size_var = tk.StringVar(value=str(text_style.get("title_size", 18)))
        self.marquee_size_var = tk.StringVar(value=str(text_style.get("marquee_size", 22)))
        self.animation_size_var = tk.StringVar(value=str(text_style.get("animation_size", 18)))
        self.title_color_var = tk.StringVar(value=text_style.get("title_color", "#FFFFFF"))
        self.marquee_color_var = tk.StringVar(value=text_style.get("marquee_color", "#FFEB3B"))
        self.animation_color_var = tk.StringVar(value=text_style.get("animation_color", "#FF2A2A"))
        self.ad_background_var = tk.StringVar(value=text_style.get("ad_background", "#FFFFFF"))
        self.background_title_color_var = tk.StringVar(value=text_style.get("background_title_color", "#FFFFFF"))
        self.card_title_color_var = tk.StringVar(value=text_style.get("card_title_color", "#1F2937"))
        self.text_shadow_color_var = tk.StringVar(value=text_style.get("text_shadow_color", "#101010"))
        self.rainbow_colors_var = tk.StringVar(value=", ".join(parse_color_list(text_style.get("rainbow_colors"), DEFAULT_RAINBOW_COLORS)))
        self.image_paths = list(self.app_config.get("ad_images", []))

        self.d_ctrl = tk.BooleanVar(value=self.app_config["disguise_hotkey"]["ctrl"])
        self.d_alt = tk.BooleanVar(value=self.app_config["disguise_hotkey"]["alt"])
        self.d_shift = tk.BooleanVar(value=self.app_config["disguise_hotkey"]["shift"])
        self.d_char = tk.StringVar(value=self.app_config["disguise_hotkey"]["char"])
        self.b_ctrl = tk.BooleanVar(value=self.app_config["boss_key"]["ctrl"])
        self.b_alt = tk.BooleanVar(value=self.app_config["boss_key"]["alt"])
        self.b_shift = tk.BooleanVar(value=self.app_config["boss_key"]["shift"])
        self.b_char = tk.StringVar(value=self.app_config["boss_key"]["char"])
        self.auto_mute_var = tk.BooleanVar(value=self.app_config["auto_mute_on_hide"])

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self.create_target_tab(notebook)
        self.create_text_tab(notebook)
        self.create_image_tab(notebook)
        self.create_hotkey_tab(notebook)

        button_frame = ttk.Frame(self, padding=(10, 0, 10, 10))
        button_frame.pack(fill="x")
        ttk.Button(button_frame, text="保存并重启以应用", command=self.save_and_restart).pack(side="right")
        ttk.Button(button_frame, text="保存配置", command=self.save_settings).pack(side="right", padx=(0, 8))
        ttk.Button(button_frame, text="取消", command=self.destroy).pack(side="right", padx=(0, 8))

        self.update_target_summary()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def create_target_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=14)
        notebook.add(frame, text="目标窗口")
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="当前目标").grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Label(frame, textvariable=self.target_summary_var, wraplength=560).grid(row=0, column=1, sticky="ew", pady=(0, 8))
        ttk.Button(frame, text="从当前窗口选择...", command=self.choose_target_window).grid(row=0, column=2, sticky="e", padx=(8, 0), pady=(0, 8))

        self.add_labeled_entry(frame, 1, "进程名", self.target_var)
        self.add_labeled_entry(frame, 2, "窗口标题", self.target_title_var)
        self.add_labeled_entry(frame, 3, "窗口类名", self.target_class_var)
        self.add_labeled_entry(frame, 4, "上次选择 PID", self.target_pid_var)

        ttk.Label(
            frame,
            text="进程名用于最终匹配；窗口标题和类名用于在同一进程有多个窗口时优先命中。标题变化时仍会回退到同进程窗口。",
            foreground="#555555",
            wraplength=680,
        ).grid(row=5, column=0, columnspan=3, sticky="ew", pady=(14, 0))

    def create_scrollable_tab(self, notebook, title):
        outer = ttk.Frame(notebook)
        notebook.add(outer, text=title)
        canvas = tk.Canvas(outer, highlightthickness=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        frame = ttk.Frame(canvas, padding=14)
        frame_id = canvas.create_window((0, 0), window=frame, anchor="nw")
        frame.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(frame_id, width=event.width))
        return frame

    def create_text_tab(self, notebook):
        frame = self.create_scrollable_tab(notebook, "广告文字")
        frame.columnconfigure(1, weight=1)

        row = 0
        self.add_labeled_entry(frame, row, "广告标题", self.ad_title_var)
        row += 1
        self.add_labeled_entry(frame, row, "跑马灯文字", self.ad_text_var)
        row += 1
        self.add_labeled_entry(frame, row, "彩虹闪烁文字", self.anim_text_var)
        row += 1

        self.add_labeled_entry(frame, row, "标题链接", self.title_link_var)
        row += 1
        self.add_labeled_entry(frame, row, "跑马灯链接", self.marquee_link_var)
        row += 1
        self.add_labeled_entry(frame, row, "闪烁文字链接", self.animation_link_var)
        row += 1

        ttk.Label(frame, text="广告样式").grid(row=row, column=0, sticky="w", pady=6)
        layout_combo = ttk.Combobox(frame, textvariable=self.layout_var, values=list(self.LAYOUT_LABEL_TO_VALUE.keys()), state="readonly")
        layout_combo.grid(row=row, column=1, sticky="ew", pady=6)
        row += 1

        ttk.Checkbutton(frame, text="启用跑马灯", variable=self.marquee_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(frame, text="显示闪烁文字", variable=self.animation_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(frame, text="启用彩虹变色", variable=self.rainbow_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(frame, text="礼包文字跳动", variable=self.pulse_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(frame, text="显示限时角标", variable=self.badge_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        ttk.Checkbutton(frame, text="背景图内显示标题", variable=self.background_title_enabled_var).grid(row=row, column=1, sticky="w", pady=4)
        row += 1
        self.add_labeled_entry(frame, row, "角标文字", self.badge_text_var)
        row += 1

        self.add_labeled_spinbox(frame, row, "跑马灯速度", self.marquee_speed_var, 1, 20)
        row += 1
        self.add_labeled_spinbox(frame, row, "背景图高度", self.background_height_var, 80, 260)
        row += 1
        self.add_labeled_spinbox(frame, row, "图片轮换秒数", self.image_rotation_var, 1, 3600)
        row += 1

        families = sorted(set([*PRIVATE_FONT_FILES.keys(), *tkfont.families()]))
        ttk.Label(frame, text="标题字体").grid(row=row, column=0, sticky="w", pady=6)
        ttk.Combobox(frame, textvariable=self.title_font_family_var, values=families, state="readonly").grid(row=row, column=1, sticky="ew", pady=6)
        row += 1
        ttk.Label(frame, text="跑马灯字体").grid(row=row, column=0, sticky="w", pady=6)
        ttk.Combobox(frame, textvariable=self.marquee_font_family_var, values=families, state="readonly").grid(row=row, column=1, sticky="ew", pady=6)
        row += 1
        ttk.Label(frame, text="礼包字体").grid(row=row, column=0, sticky="w", pady=6)
        ttk.Combobox(frame, textvariable=self.animation_font_family_var, values=families, state="readonly").grid(row=row, column=1, sticky="ew", pady=6)
        row += 1

        sizes = ttk.Frame(frame)
        sizes.grid(row=row, column=1, sticky="w", pady=6)
        ttk.Label(frame, text="字号").grid(row=row, column=0, sticky="w", pady=6)
        ttk.Label(sizes, text="标题").pack(side="left")
        ttk.Spinbox(sizes, from_=8, to=72, width=6, textvariable=self.title_size_var).pack(side="left", padx=(4, 12))
        ttk.Label(sizes, text="跑马灯").pack(side="left")
        ttk.Spinbox(sizes, from_=8, to=72, width=6, textvariable=self.marquee_size_var).pack(side="left", padx=(4, 12))
        ttk.Label(sizes, text="闪烁").pack(side="left")
        ttk.Spinbox(sizes, from_=8, to=72, width=6, textvariable=self.animation_size_var).pack(side="left", padx=(4, 0))
        row += 1

        row = self.add_color_row(frame, row, "标题栏文字色", self.title_color_var)
        row = self.add_color_row(frame, row, "跑马灯文字色", self.marquee_color_var)
        row = self.add_color_row(frame, row, "闪烁默认色", self.animation_color_var)
        row = self.add_color_row(frame, row, "广告背景色", self.ad_background_var)
        row = self.add_color_row(frame, row, "背景图标题色", self.background_title_color_var)
        row = self.add_color_row(frame, row, "卡片标题色", self.card_title_color_var)
        row = self.add_color_row(frame, row, "背景文字描边色", self.text_shadow_color_var)
        self.add_labeled_entry(frame, row, "彩虹颜色列表", self.rainbow_colors_var)

    def create_image_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=14)
        notebook.add(frame, text="广告图片")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        self.image_listbox = tk.Listbox(frame, height=12)
        self.image_listbox.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.image_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.image_listbox.config(yscrollcommand=scrollbar.set)

        buttons = ttk.Frame(frame)
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Button(buttons, text="添加图片", command=self.add_images).pack(side="left")
        ttk.Button(buttons, text="删除", command=self.remove_selected_image).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="上移", command=lambda: self.move_selected_image(-1)).pack(side="left", padx=(8, 0))
        ttk.Button(buttons, text="下移", command=lambda: self.move_selected_image(1)).pack(side="left", padx=(8, 0))

        self.refresh_image_list()

    def create_hotkey_tab(self, notebook):
        frame = ttk.Frame(notebook, padding=14)
        notebook.add(frame, text="热键")

        ttk.Label(frame, text="伪装/恢复键 (F1-F24 或字母)").pack(anchor="w")
        self.create_hotkey_row(frame, self.d_ctrl, self.d_alt, self.d_shift, self.d_char)

        ttk.Label(frame, text="老板键 (F1-F24 或字母)").pack(anchor="w", pady=(18, 0))
        self.create_hotkey_row(frame, self.b_ctrl, self.b_alt, self.b_shift, self.b_char)

        ttk.Checkbutton(frame, text="老板键隐藏时自动静音", variable=self.auto_mute_var).pack(anchor="w", pady=(18, 0))

    def create_hotkey_row(self, parent, ctrl_var, alt_var, shift_var, char_var):
        row = ttk.Frame(parent)
        row.pack(anchor="w", pady=6)
        ttk.Checkbutton(row, text="Ctrl", variable=ctrl_var).pack(side="left")
        ttk.Checkbutton(row, text="Alt", variable=alt_var).pack(side="left", padx=(8, 0))
        ttk.Checkbutton(row, text="Shift", variable=shift_var).pack(side="left", padx=(8, 0))
        ttk.Entry(row, textvariable=char_var, width=10).pack(side="left", padx=(10, 0))

    def add_labeled_entry(self, parent, row, label, variable):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=6)
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, columnspan=2, sticky="ew", pady=6)

    def add_labeled_spinbox(self, parent, row, label, variable, minimum, maximum):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=6)
        ttk.Spinbox(parent, from_=minimum, to=maximum, width=10, textvariable=variable).grid(row=row, column=1, sticky="w", pady=6)

    def add_color_row(self, parent, row, label, variable):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=6)
        color_frame = ttk.Frame(parent)
        color_frame.grid(row=row, column=1, sticky="w", pady=6)
        ttk.Entry(color_frame, textvariable=variable, width=14).pack(side="left")
        ttk.Button(color_frame, text="选择颜色", command=lambda: self.choose_color(variable)).pack(side="left", padx=(8, 0))
        return row + 1

    def choose_color(self, variable):
        color = colorchooser.askcolor(color=variable.get(), parent=self)[1]
        if color:
            variable.set(color.upper())

    def choose_target_window(self):
        dialog = WindowSelectorDialog(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        self.target_var.set(dialog.result["target_process_name"])
        self.target_title_var.set(dialog.result["target_window_title"])
        self.target_class_var.set(dialog.result["target_window_class"])
        self.target_pid_var.set(str(dialog.result["target_pid"]))
        self.update_target_summary()

    def update_target_summary(self):
        self.target_summary_var.set(
            get_selected_window_summary(
                self.target_var.get().strip(),
                self.target_title_var.get().strip(),
                self.target_class_var.get().strip(),
            )
        )

    def refresh_image_list(self):
        self.image_listbox.delete(0, tk.END)
        for path in self.image_paths:
            self.image_listbox.insert(tk.END, path)

    def add_images(self):
        selected_paths = filedialog.askopenfilenames(parent=self, title="选择广告图片", filetypes=IMAGE_FILE_TYPES)
        for path in selected_paths:
            normalized = os.path.normpath(path)
            if normalized not in self.image_paths:
                self.image_paths.append(normalized)
        if selected_paths and self.layout_var.get() == self.LAYOUT_VALUE_TO_LABEL.get("text_only"):
            self.layout_var.set(self.LAYOUT_VALUE_TO_LABEL.get("background", "背景广告图"))
        self.refresh_image_list()

    def remove_selected_image(self):
        selected = list(self.image_listbox.curselection())
        for index in reversed(selected):
            del self.image_paths[index]
        self.refresh_image_list()

    def move_selected_image(self, direction):
        selected = self.image_listbox.curselection()
        if not selected:
            return
        index = selected[0]
        new_index = index + direction
        if new_index < 0 or new_index >= len(self.image_paths):
            return
        self.image_paths[index], self.image_paths[new_index] = self.image_paths[new_index], self.image_paths[index]
        self.refresh_image_list()
        self.image_listbox.selection_set(new_index)

    def build_config_from_form(self):
        self.update_target_summary()
        new_config = copy.deepcopy(self.app_config)
        new_config["target_process_name"] = self.target_var.get().strip()
        new_config["target_window_title"] = self.target_title_var.get().strip()
        new_config["target_window_class"] = self.target_class_var.get().strip()
        new_config["target_pid"] = safe_int(self.target_pid_var.get(), 0, 0) or None
        new_config["ad_title"] = self.ad_title_var.get()
        new_config["ad_text"] = self.ad_text_var.get()
        new_config["animation_text"] = self.anim_text_var.get()
        new_config["ad_links"] = {
            "title": normalize_url(self.title_link_var.get()),
            "marquee": normalize_url(self.marquee_link_var.get()),
            "animation": normalize_url(self.animation_link_var.get()),
        }
        new_config["ad_display"] = {
            "layout_mode": self.LAYOUT_LABEL_TO_VALUE.get(self.layout_var.get(), "text_only"),
            "marquee_enabled": self.marquee_enabled_var.get(),
            "animation_enabled": self.animation_enabled_var.get(),
            "rainbow_enabled": self.rainbow_enabled_var.get(),
            "pulse_enabled": self.pulse_enabled_var.get(),
            "badge_enabled": self.badge_enabled_var.get(),
            "background_title_enabled": self.background_title_enabled_var.get(),
            "badge_text": self.badge_text_var.get().strip(),
            "marquee_speed": safe_int(self.marquee_speed_var.get(), 2, 1, 20),
            "background_height": safe_int(self.background_height_var.get(), 120, 80, 260),
            "image_rotation_seconds": safe_int(self.image_rotation_var.get(), 5, 1, 3600),
        }
        new_config["text_style"] = {
            "font_family": DEFAULT_AD_FONT,
            "title_font_family": self.title_font_family_var.get(),
            "marquee_font_family": self.marquee_font_family_var.get(),
            "animation_font_family": self.animation_font_family_var.get(),
            "title_size": safe_int(self.title_size_var.get(), 18, 8, 72),
            "marquee_size": safe_int(self.marquee_size_var.get(), 22, 8, 72),
            "animation_size": safe_int(self.animation_size_var.get(), 18, 8, 72),
            "title_color": normalize_hex_color(self.title_color_var.get(), "#FFFFFF"),
            "marquee_color": normalize_hex_color(self.marquee_color_var.get(), "#D32F2F"),
            "animation_color": normalize_hex_color(self.animation_color_var.get(), "#FF0000"),
            "ad_background": normalize_hex_color(self.ad_background_var.get(), "#FFFFFF"),
            "background_title_color": normalize_hex_color(self.background_title_color_var.get(), "#FFFFFF"),
            "card_title_color": normalize_hex_color(self.card_title_color_var.get(), "#1F2937"),
            "text_shadow_color": normalize_hex_color(self.text_shadow_color_var.get(), "#101010"),
            "rainbow_colors": parse_color_list(self.rainbow_colors_var.get(), DEFAULT_RAINBOW_COLORS),
        }
        new_config["ad_images"] = list(self.image_paths)
        new_config["disguise_hotkey"] = {
            "ctrl": self.d_ctrl.get(),
            "alt": self.d_alt.get(),
            "shift": self.d_shift.get(),
            "char": self.d_char.get().strip().upper(),
        }
        new_config["boss_key"] = {
            "ctrl": self.b_ctrl.get(),
            "alt": self.b_alt.get(),
            "shift": self.b_shift.get(),
            "char": self.b_char.get().strip().upper(),
        }
        new_config["auto_mute_on_hide"] = self.auto_mute_var.get()
        try:
            self.app.get_hotkey_parts(new_config["disguise_hotkey"])
            self.app.get_hotkey_parts(new_config["boss_key"])
        except Exception as e:
            messagebox.showerror("热键错误", str(e), parent=self)
            return None
        return new_config

    def save_settings(self):
        new_config = self.build_config_from_form()
        if not new_config:
            return
        self.app.apply_settings(new_config)
        self.app_config = copy.deepcopy(self.app.app_config)
        messagebox.showinfo("成功", "配置已保存。热键变更需要重启程序后生效。", parent=self)

    def save_and_restart(self):
        new_config = self.build_config_from_form()
        if not new_config:
            return
        self.app.apply_settings(new_config)
        messagebox.showinfo("成功", "设置已保存！程序将重启以应用新设置。", parent=self)
        self.app.restart_app()

# --- 主应用程序 ---
class BossKeyApp:
    def __init__(self):
        logging.info("--- 应用程序启动 ---")
        self.root = tk.Tk()
        self.loaded_private_fonts = load_private_fonts()
        self.root.withdraw() 
        self.load_config()
        
        self.disguise_frame = DisguiseFrame(self.root, self)
        self.disguise_frame.withdraw()

        self.target_hwnd = None
        self.original_parent = None
        self.original_style = None
        self.original_rect = None
        self.is_disguised = False
        self.is_hidden_by_bosskey = False
        self.tracking_after_id = None
        
        self.hotkey_thread_id = None
        self.tray_icon = None
        self.settings_window = None
        self.mutex = None
        self.audio_mute_states_to_restore = {}

    def get_default_config(self):
        return {
            "target_process_name": "chrome.exe",
            "target_window_title": "",
            "target_window_class": "",
            "target_pid": None,
            "ad_title": "游戏广告",
            "ad_text": "开局一条鲲，升级全靠吞！",
            "animation_text": ">> 点击领取新手大礼包 <<",
            "ad_links": {
                "title": "",
                "marquee": "",
                "animation": "",
            },
            "ad_display": {
                "layout_mode": "text_only",
                "marquee_enabled": True,
                "animation_enabled": True,
                "rainbow_enabled": True,
                "pulse_enabled": True,
                "badge_enabled": True,
                "background_title_enabled": False,
                "badge_text": "限时福利",
                "marquee_speed": 2,
                "background_height": 120,
                "image_rotation_seconds": 5,
            },
            "text_style": {
                "font_family": DEFAULT_AD_FONT,
                "title_font_family": DEFAULT_AD_FONT,
                "marquee_font_family": DEFAULT_AD_FONT,
                "animation_font_family": DEFAULT_AD_FONT,
                "title_size": 18,
                "marquee_size": 22,
                "animation_size": 18,
                "title_color": "#FFFFFF",
                "marquee_color": "#FFEB3B",
                "animation_color": "#FF2A2A",
                "ad_background": "#FFFFFF",
                "background_title_color": "#FFD54F",
                "card_title_color": "#1F2937",
                "text_shadow_color": "#101010",
                "rainbow_colors": DEFAULT_RAINBOW_COLORS,
            },
            "ad_images": [],
            "disguise_hotkey": {"ctrl": True, "alt": False, "shift": True, "char": "F11"},
            "boss_key": {"ctrl": True, "alt": False, "shift": True, "char": "F12"},
            "auto_mute_on_hide": True,
        }

    def load_config(self):
        logging.info("加载配置文件...")
        default_config = self.get_default_config()
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
            self.app_config = deep_merge_dict(default_config, user_config)
        except Exception:
            self.app_config = default_config
        self.app_config["text_style"]["rainbow_colors"] = parse_color_list(
            self.app_config["text_style"].get("rainbow_colors"),
            DEFAULT_RAINBOW_COLORS,
        )
        self.save_config()

    def save_config(self):
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.app_config, f, indent=4, ensure_ascii=False)

    def apply_settings(self, new_config):
        self.app_config = deep_merge_dict(self.get_default_config(), new_config)
        self.app_config["text_style"]["rainbow_colors"] = parse_color_list(
            self.app_config["text_style"].get("rainbow_colors"),
            DEFAULT_RAINBOW_COLORS,
        )
        self.save_config()
        self.disguise_frame.update_content()

    def find_target_window_by_process(self):
        target_exe = self.app_config.get("target_process_name", "").strip().lower()
        target_title = self.app_config.get("target_window_title", "").strip().lower()
        target_class = self.app_config.get("target_window_class", "").strip().lower()
        if not target_exe and not target_title and not target_class:
            return None

        process_names_by_pid = {}
        for process in psutil.process_iter(["pid", "name"]):
            name = process.info.get("name") or ""
            process_names_by_pid[process.info["pid"]] = name

        candidates = []
        top_windows = []
        win32gui.EnumWindows(lambda hwnd, param: param.append(hwnd), top_windows)
        for hwnd in top_windows:
            if not win32gui.IsWindowVisible(hwnd):
                continue
            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                continue
            class_name = win32gui.GetClassName(hwnd).strip()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = process_names_by_pid.get(pid, "")

            if target_exe and process_name.lower() != target_exe:
                continue
            if not target_exe and target_class and class_name.lower() != target_class:
                continue
            if not target_exe and target_title and target_title not in title.lower():
                continue

            score = 0
            if target_exe:
                score += 10
            if target_class and class_name.lower() == target_class:
                score += 5
            if target_title:
                title_lower = title.lower()
                if title_lower == target_title:
                    score += 8
                elif target_title in title_lower or title_lower in target_title:
                    score += 4
            candidates.append((score, hwnd))

        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0], reverse=True)
        return candidates[0][1]

    def set_processes_mute_by_name(self, process_name, mute):
        if not self.app_config["auto_mute_on_hide"]:
            if not mute:
                self.audio_mute_states_to_restore = {}
            return

        if not process_name:
            if not mute:
                self.audio_mute_states_to_restore = {}
            return

        target_exe = process_name.lower()
        pids_to_mute = {
            p.info['pid']
            for p in psutil.process_iter(['pid', 'name'])
            if p.info['name'] and p.info['name'].lower() == target_exe
        }
        if not pids_to_mute:
            if not mute:
                self.audio_mute_states_to_restore = {}
            return

        try:
            sessions = AudioUtilities.GetAllSessions()
            if mute:
                self.audio_mute_states_to_restore = {}
                for session in sessions:
                    if session.Process and session.Process.pid in pids_to_mute:
                        try:
                            volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                            pid = session.Process.pid
                            original_mute = volume.GetMute()
                            self.audio_mute_states_to_restore[pid] = original_mute
                            logging.info(f"静音进程 PID={pid}，原始静音状态: {original_mute}")
                            volume.SetMute(1, None)
                        except Exception as e:
                            logging.error(f"静音单个会话时出错: {e}")
            else:
                restore_states = self.audio_mute_states_to_restore
                logging.info(f"尝试恢复 {len(restore_states)} 个 PID 的音频静音状态...")
                for session in sessions:
                    if not session.Process or session.Process.pid not in pids_to_mute:
                        continue

                    pid = session.Process.pid
                    original_mute = restore_states.get(pid, 0)
                    try:
                        volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                        logging.info(f"恢复进程 PID={pid} 的静音状态为: {original_mute}")
                        volume.SetMute(original_mute, None)
                    except Exception as e:
                        logging.error(f"恢复单个会话音量时出错: {e}")
                self.audio_mute_states_to_restore = {}
        except Exception as e:
            logging.error(f"设置静音时出错: {e}")
            if not mute:
                self.audio_mute_states_to_restore = {}

    def track_and_sync_windows(self):
        if not self.is_disguised or not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            if self.tracking_after_id: self.root.after_cancel(self.tracking_after_id)
            self.tracking_after_id = None
            return

        child_rect = win32gui.GetWindowRect(self.target_hwnd)
        parent_x, parent_y = self.disguise_frame.winfo_x(), self.disguise_frame.winfo_y()
        offset_x, offset_y = self.disguise_frame.get_embed_offsets()

        expected_parent_x = child_rect[0] - offset_x
        expected_parent_y = child_rect[1] - offset_y

        if abs(parent_x - expected_parent_x) > 1 or abs(parent_y - expected_parent_y) > 1:
            self.disguise_frame.geometry(f"+{expected_parent_x}+{expected_parent_y}")

        w, h = child_rect[2] - child_rect[0], child_rect[3] - child_rect[1]
        frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(w, h)
        
        if self.disguise_frame.winfo_width() != frame_w or self.disguise_frame.winfo_height() != frame_h:
            self.disguise_frame.geometry(f"{frame_w}x{frame_h}")
            win32gui.MoveWindow(self.target_hwnd, offset_x, offset_y, w, h, True)

        self.tracking_after_id = self.root.after(50, self.track_and_sync_windows)

    def restore_target_window(self):
        if self.tracking_after_id:
            self.root.after_cancel(self.tracking_after_id)
            self.tracking_after_id = None

        hwnd = self.target_hwnd
        if hwnd and win32gui.IsWindow(hwnd):
            if self.is_disguised:
                win32gui.SetParent(hwnd, self.original_parent)
                if self.original_style is not None:
                    win32api.SetWindowLong(hwnd, win32con.GWL_STYLE, self.original_style)
                if self.original_rect:
                    x1, y1, x2, y2 = self.original_rect
                    win32gui.SetWindowPos(
                        hwnd,
                        None,
                        x1,
                        y1,
                        x2 - x1,
                        y2 - y1,
                        win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED
                    )
                else:
                    win32gui.SetWindowPos(
                        hwnd,
                        None,
                        0,
                        0,
                        0,
                        0,
                        win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED
                    )
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

        self.disguise_frame.stop_animations()
        self.disguise_frame.withdraw()
        self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
        self.is_disguised = False
        self.is_hidden_by_bosskey = False
        self.target_hwnd = None
        self.original_parent = None
        self.original_style = None
        self.original_rect = None

    def toggle_disguise(self):
        logging.info(f"触发伪装/恢复，当前伪装状态: {self.is_disguised}")
        if self.is_disguised:
            self.restore_target_window()
        else:
            found_hwnd = self.find_target_window_by_process()
            if found_hwnd:
                self.target_hwnd = found_hwnd
                self.original_parent = win32gui.GetParent(self.target_hwnd)
                self.original_style = win32api.GetWindowLong(self.target_hwnd, win32con.GWL_STYLE)
                self.original_rect = win32gui.GetWindowRect(self.target_hwnd)
                
                rect = self.original_rect
                w, h = rect[2] - rect[0], rect[3] - rect[1]

                self.disguise_frame.update_content()
                self.disguise_frame.update_idletasks()
                offset_x, offset_y = self.disguise_frame.get_embed_offsets()
                frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(w, h)
                self.disguise_frame.geometry(f"{frame_w}x{frame_h}+{rect[0]-offset_x}+{rect[1]-offset_y}")
                self.disguise_frame.update_idletasks()
                offset_x, offset_y = self.disguise_frame.get_embed_offsets()
                
                win32gui.SetParent(self.target_hwnd, self.disguise_frame.winfo_id())
                
                style = self.original_style & ~win32con.WS_CAPTION & ~win32con.WS_THICKFRAME
                win32api.SetWindowLong(self.target_hwnd, win32con.GWL_STYLE, style)
                
                win32gui.MoveWindow(self.target_hwnd, offset_x, offset_y, w, h, True)
                
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_HIDE)
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_SHOW)
                win32gui.SetForegroundWindow(self.disguise_frame.winfo_id())

                self.disguise_frame.deiconify()
                self.disguise_frame.start_animations()
                self.track_and_sync_windows()
                self.is_disguised = True
            else:
                messagebox.showwarning("提示", f"未找到名为 '{self.app_config['target_process_name']}' 的进程的主窗口。")

    def toggle_boss_key(self):
        logging.info(f"触发老板键，当前隐藏状态: {self.is_hidden_by_bosskey}")
        if self.is_hidden_by_bosskey:
            if self.is_disguised:
                self.disguise_frame.deiconify()
            elif self.target_hwnd and win32gui.IsWindow(self.target_hwnd):
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_SHOW)
            self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
            self.is_hidden_by_bosskey = False
        else:
            if self.is_disguised and self.target_hwnd:
                self.set_processes_mute_by_name(self.app_config["target_process_name"], True)
                self.disguise_frame.withdraw()
                self.is_hidden_by_bosskey = True
            else:
                found_hwnd = self.find_target_window_by_process()
                if found_hwnd:
                    self.target_hwnd = found_hwnd
                    self.set_processes_mute_by_name(self.app_config["target_process_name"], True)
                    win32gui.ShowWindow(self.target_hwnd, win32con.SW_HIDE)
                    self.is_hidden_by_bosskey = True
                else:
                    messagebox.showwarning("提示", f"未找到名为 '{self.app_config['target_process_name']}' 的进程的主窗口。")

    def close_disguised_process(self):
        if self.is_disguised and self.target_hwnd:
            try:
                _, pid = win32process.GetWindowThreadProcessId(self.target_hwnd)
                p = psutil.Process(pid)
                p.terminate()
                logging.info(f"用户通过伪装窗口关闭了进程 PID={pid}")
                self.disguise_frame.stop_animations()
                if self.tracking_after_id: self.root.after_cancel(self.tracking_after_id)
                self.disguise_frame.withdraw()
                self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
                self.is_disguised = False
                self.is_hidden_by_bosskey = False
                self.target_hwnd = None
                self.original_parent = None
                self.original_style = None
                self.original_rect = None
            except Exception as e:
                logging.error(f"关闭进程时出错: {e}")
                messagebox.showerror("错误", f"关闭进程失败: {e}")

    def open_settings(self):
        if self.settings_window is None or not self.settings_window.winfo_exists():
            self.settings_window = SettingsWindow(self.root, self.app_config, self)
        self.settings_window.focus_set()

    def parse_hotkey_vk_code(self, key_text):
        key = str(key_text).strip().upper()
        if not key:
            raise ValueError("热键不能为空")
        if len(key) == 1:
            return ord(key)
        if key.startswith("F") and key[1:].isdigit():
            key_number = int(key[1:])
            if 1 <= key_number <= 24:
                return getattr(win32con, f"VK_F{key_number}")

        vk_name = f"VK_{key}"
        if hasattr(win32con, vk_name):
            return getattr(win32con, vk_name)
        raise ValueError(f"不支持的热键: {key_text}")

    def get_hotkey_parts(self, hotkey_config):
        modifiers = (win32con.MOD_CONTROL if hotkey_config["ctrl"] else 0) | \
                    (win32con.MOD_ALT if hotkey_config["alt"] else 0) | \
                    (win32con.MOD_SHIFT if hotkey_config["shift"] else 0)
        return modifiers, self.parse_hotkey_vk_code(hotkey_config["char"])

    def register_hotkey_or_raise(self, user32, hotkey_id, modifiers, vk_code, hotkey_name):
        if not user32.RegisterHotKey(None, hotkey_id, modifiers, vk_code):
            error_code = ctypes.get_last_error()
            raise OSError(error_code, f"{hotkey_name}注册失败，可能已被其他程序占用")

    def hotkey_listener(self):
        self.hotkey_thread_id = win32api.GetCurrentThreadId()
        user32 = None
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            
            # 注册伪装键
            d_hotkey = self.app_config["disguise_hotkey"]
            d_modifiers, d_vk_code = self.get_hotkey_parts(d_hotkey)
            self.register_hotkey_or_raise(user32, DISGUISE_HOTKEY_ID, d_modifiers, d_vk_code, "伪装/恢复键")
            
            # 注册老板键
            b_hotkey = self.app_config["boss_key"]
            b_modifiers, b_vk_code = self.get_hotkey_parts(b_hotkey)
            self.register_hotkey_or_raise(user32, BOSS_KEY_HOTKEY_ID, b_modifiers, b_vk_code, "老板键")
            
            logging.info("热键注册成功。")
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == win32con.WM_HOTKEY:
                    if msg.wParam == DISGUISE_HOTKEY_ID:
                        self.root.after(0, self.toggle_disguise)
                    elif msg.wParam == BOSS_KEY_HOTKEY_ID:
                        self.root.after(0, self.toggle_boss_key)
        except Exception as e:
            logging.error(f"热键线程出错: {e}")
        finally:
            if user32:
                user32.UnregisterHotKey(None, DISGUISE_HOTKEY_ID)
                user32.UnregisterHotKey(None, BOSS_KEY_HOTKEY_ID)

    def setup_tray_icon(self):
        image = Image.new('RGB', (64, 64), 'black')
        menu = pystray_menu(
            pystray_menu_item('伪装/恢复', lambda: self.root.after(0, self.toggle_disguise)),
            pystray_menu_item('老板键', lambda: self.root.after(0, self.toggle_boss_key)),
            pystray_menu_item('设置', lambda: self.root.after(0, self.open_settings)),
            pystray_menu_item('退出', lambda: self.root.after(0, self.cleanup_and_exit))
        )
        self.tray_icon = pystray_icon("boss_key_app", image, "摸鱼神器", menu)
        self.tray_icon.run()

    def run(self):
        self.mutex = win32event.CreateMutex(None, 1, "BossKeyAppMutex")
        if win32api.GetLastError() == ERROR_ALREADY_EXISTS:
            messagebox.showerror("错误", "程序已经在运行了！")
            self.cleanup_and_exit(is_startup=True)
            return

        hotkey_thread = threading.Thread(target=self.hotkey_listener, daemon=True)
        hotkey_thread.start()
        tray_thread = threading.Thread(target=self.setup_tray_icon, daemon=True)
        tray_thread.start()
        self.root.mainloop()

    def cleanup_and_exit(self, is_startup=False):
        logging.info("--- 应用程序正在退出 ---")
        if not is_startup and (self.is_disguised or self.is_hidden_by_bosskey):
            self.restore_target_window()
        if self.tray_icon: self.tray_icon.stop()
        if self.hotkey_thread_id:
            win32api.PostThreadMessage(self.hotkey_thread_id, win32con.WM_QUIT, 0, 0)
        
        if self.mutex:
            win32api.CloseHandle(self.mutex)
            self.mutex = None
            
        if not is_startup:
            self.root.after(50, self.root.destroy)
        else:
            sys.exit(0)
    
    def restart_app(self):
        self.cleanup_and_exit()
        python = sys.executable
        os.execl(python, python, *sys.argv)

# --- 主程序入口 ---
if __name__ == '__main__':
    try:
        app_instance = BossKeyApp()
        app_instance.run()
    except Exception as e:
        logging.critical(f"发生未处理的严重错误: {e}", exc_info=True)
        messagebox.showerror("程序崩溃", f"发生了一个未处理的严重错误:\n{e}")
