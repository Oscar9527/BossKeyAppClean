import logging
import os
import time
import tkinter as tk
import webbrowser

from PIL import Image, ImageTk

from .constants import DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS, TEXT_OUTLINE_OFFSETS
from .utils import clamp, compute_cover_size, get_font_tuple, normalize_asset_key, normalize_hex_color, normalize_url, parse_color_list, resolve_asset_path, safe_float, safe_int


class DisguiseFrame(tk.Toplevel):
    def __init__(self, master, app_instance):
        super().__init__(master)
        self.app = app_instance
        self.window_border_width = 0
        self.content_padding_x = 0
        self.content_padding_bottom = 0
        self.title_bar_height = 20
        self.overrideredirect(True)
        self.wm_attributes("-topmost", 1)
        self.config(bg="black", relief="flat", borderwidth=self.window_border_width, highlightthickness=0)

        self.after_ids = {}
        self.current_ad_index = 0
        self.ad_image_paths = []
        self.ad_image_crops = {}
        self.bg_photo = None
        self.card_photo = None
        self.bg_image_bounds = (0, 0, 0, 0)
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
        self.background_ratio = (24, 5)
        self.card_ratio = (12, 7)
        self.image_rotation_ms = 5000
        self.rainbow_colors = DEFAULT_RAINBOW_COLORS
        self.border_flash_enabled = True
        self.window_border_width = 3
        self.border_flash_interval_ms = 180
        self.border_flash_colors = list(DEFAULT_RAINBOW_COLORS)
        self.border_flash_index = 0
        self.border_flash_pulse = False
        self.border_flash_phase = 0
        self.border_flash_offsets = {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)}
        self.animation_font_base = (DEFAULT_AD_FONT, 18, "bold")
        self.animation_font_pulse = (DEFAULT_AD_FONT, 20, "bold")
        self.animation_pulse_state = False
        self.bg_text_initialized = False
        self.ad_links = {"title": "", "marquee": "", "animation": "", "cta": ""}
        self.enhancements_enabled = False
        self.ad_tag_enabled = False
        self.ad_tag_text = "广告"
        self.countdown_enabled = False
        self.countdown_prefix = "倒计时"
        self.countdown_duration_seconds = 900
        self.countdown_started_at = time.monotonic()
        self.progress_enabled = False
        self.progress_text = "领取进度"
        self.progress_value = 72
        self.cta_enabled = False
        self.cta_text = "立即领取"
        self.disclaimer_enabled = False
        self.disclaimer_text = "* 预览内容仅供展示"
        self.enhancement_styles = {
            "ad_tag": {"font_size": 10, "block_height": 24},
            "countdown": {"font_size": 10, "block_height": 24},
            "progress": {"font_size": 10, "block_height": 36},
            "disclaimer": {"font_size": 8, "block_height": 22},
            "cta": {"font_size": 11, "block_height": 34},
        }
        self.background_element_positions = {
            "title": {"x": 0.03, "y": 0.24},
            "marquee": {"x": 0.03, "y": 0.58},
            "animation": {"x": 0.50, "y": 0.78},
            "badge": {"x": 0.88, "y": 0.34},
            "ad_tag": {"x": 0.02, "y": 0.10},
            "countdown": {"x": 0.82, "y": 0.10},
        }
        self.drag_started = False
        self.drag_root_x = 0
        self.drag_root_y = 0
        self.x = 0
        self.y = 0

        self.title_bar = tk.Frame(self, bg="#0078D7", height=self.title_bar_height, borderwidth=0, highlightthickness=0)
        self.title_bar.pack(side="top", fill="x")
        self.title_bar.pack_propagate(False)
        self.title_label = tk.Label(self.title_bar, bg="#0078D7", fg="white", font=("Microsoft YaHei UI", 9, "bold"), borderwidth=0, highlightthickness=0)
        self.title_label.pack(side="left", padx=8)

        close_button = tk.Button(
            self.title_bar,
            text="X",
            command=self.app.close_disguised_process,
            bg="#E81123",
            activebackground="#F1707A",
            fg="white",
            activeforeground="white",
            relief="flat",
            font=("Arial", 9, "bold"),
            width=3,
            height=1,
            borderwidth=0,
            highlightthickness=0,
            padx=0,
            pady=0,
        )
        close_button.pack(side="right", fill="y")

        self.meta_bar = tk.Frame(self, bg="white", borderwidth=0, highlightthickness=0)
        self.meta_left = tk.Frame(self.meta_bar, bg="white", borderwidth=0, highlightthickness=0)
        self.meta_left.pack(side="left", fill="x", expand=True, padx=(12, 8), pady=(8, 0))
        self.meta_right = tk.Frame(self.meta_bar, bg="white", borderwidth=0, highlightthickness=0)
        self.meta_right.pack(side="right", padx=(8, 12), pady=(8, 0))
        self.ad_tag_label = tk.Label(self.meta_left, text="", bg="white", fg="#FFFFFF", padx=8, pady=2)
        self.countdown_label = tk.Label(self.meta_right, text="", bg="white", fg="#111827", anchor="e")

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
        self.bg_ad_tag_shape_id = self.bg_canvas.create_rectangle(0, 0, 0, 0, fill="#2563EB", outline="")
        self.bg_ad_tag_text_id = self.bg_canvas.create_text(0, 0, anchor="w")
        self.bg_countdown_shape_id = self.bg_canvas.create_rectangle(0, 0, 0, 0, fill="#111827", outline="")
        self.bg_countdown_text_id = self.bg_canvas.create_text(0, 0, anchor="e")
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

        self.enhancement_frame = tk.Frame(self, bg="white", borderwidth=0, highlightthickness=0)
        self.progress_label = tk.Label(self.enhancement_frame, text="", bg="white", anchor="w", justify="left")
        self.progress_canvas = tk.Canvas(self.enhancement_frame, height=10, bg="white", highlightthickness=0, borderwidth=0)
        self.progress_canvas.bind("<Configure>", lambda event: self.render_progress_bar())
        self.action_row = tk.Frame(self.enhancement_frame, bg="white", borderwidth=0, highlightthickness=0)
        self.disclaimer_label = tk.Label(self.action_row, text="", bg="white", anchor="w", justify="left")
        self.cta_button = tk.Button(
            self.action_row,
            text="",
            relief="flat",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
            font=("Segoe UI", 10, "bold"),
            command=lambda: self.open_link("cta"),
        )

        self.content_area = tk.Frame(self, bg="black", borderwidth=0, highlightthickness=0)
        self.content_area.pack(
            side="top",
            fill="both",
            expand=True,
            padx=self.content_padding_x,
            pady=(0, self.content_padding_bottom),
        )
        self.border_frames = {
            "top": tk.Frame(self, bg="#2563EB", height=self.window_border_width, borderwidth=0, highlightthickness=0),
            "bottom": tk.Frame(self, bg="#2563EB", height=self.window_border_width, borderwidth=0, highlightthickness=0),
            "left": tk.Frame(self, bg="#2563EB", width=self.window_border_width, borderwidth=0, highlightthickness=0),
            "right": tk.Frame(self, bg="#2563EB", width=self.window_border_width, borderwidth=0, highlightthickness=0),
        }
        self.bind("<Configure>", lambda event: self.layout_border_frames())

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
            self.meta_bar,
            self.meta_left,
            self.meta_right,
            self.ad_tag_label,
            self.countdown_label,
            self.enhancement_frame,
            self.progress_label,
            self.progress_canvas,
            self.action_row,
            self.disclaimer_label,
            self.cta_button,
            *self.border_frames.values(),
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
        self.layout_border_frames()
        self.update_background_text_positions(reset_marquee=not self.bg_text_initialized)
        self.bg_text_initialized = True
        self.render_current_ad_image()

    def layout_border_frames(self):
        if not self.border_flash_enabled or self.window_border_width <= 0:
            self.border_flash_phase = 0
            self.border_flash_offsets = {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)}
            for frame in self.border_frames.values():
                frame.place_forget()
            return
        width = max(self.winfo_width(), 1)
        height = max(self.winfo_height(), 1)
        border_width = max(self.window_border_width + (1 if self.border_flash_pulse else 0), 1)
        top_offset_x, top_offset_y = self.border_flash_offsets["top"]
        bottom_offset_x, bottom_offset_y = self.border_flash_offsets["bottom"]
        left_offset_x, left_offset_y = self.border_flash_offsets["left"]
        right_offset_x, right_offset_y = self.border_flash_offsets["right"]
        jitter_padding = max(
            abs(top_offset_x),
            abs(top_offset_y),
            abs(bottom_offset_x),
            abs(bottom_offset_y),
            abs(left_offset_x),
            abs(left_offset_y),
            abs(right_offset_x),
            abs(right_offset_y),
            0,
        ) + 2
        overscan = border_width + jitter_padding
        self.border_frames["top"].place(
            x=-overscan + top_offset_x,
            y=top_offset_y,
            width=width + (overscan * 2),
            height=border_width,
        )
        self.border_frames["bottom"].place(
            x=-overscan + bottom_offset_x,
            y=height - border_width + bottom_offset_y,
            width=width + (overscan * 2),
            height=border_width,
        )
        self.border_frames["left"].place(
            x=left_offset_x,
            y=-overscan + left_offset_y,
            width=border_width,
            height=height + (overscan * 2),
        )
        self.border_frames["right"].place(
            x=width - border_width + right_offset_x,
            y=-overscan + right_offset_y,
            width=border_width,
            height=height + (overscan * 2),
        )
        for frame in self.border_frames.values():
            frame.lift()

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
        app_config = self.app.get_runtime_config() if hasattr(self.app, "get_runtime_config") else self.app.app_config
        style_config = app_config.text_style
        display_config = app_config.ad_display
        enhancement_config = getattr(app_config, "ad_enhancements", None)
        enhancement_style_config = getattr(app_config, "enhancement_style", None)

        self.layout_mode = display_config.layout_mode
        self.marquee_enabled = display_config.marquee_enabled
        self.animation_enabled = display_config.animation_enabled
        self.rainbow_enabled = display_config.rainbow_enabled
        self.pulse_enabled = display_config.pulse_enabled
        self.badge_enabled = display_config.badge_enabled
        self.background_title_enabled = display_config.background_title_enabled
        self.badge_text = display_config.badge_text
        self.marquee_speed = safe_int(display_config.marquee_speed, 2, 1, 20)
        self.background_height = safe_int(display_config.background_height, 120, 80, 260)
        self.background_ratio = (
            safe_int(getattr(display_config.background_image_ratio, "width", 24), 24, 1, 100),
            safe_int(getattr(display_config.background_image_ratio, "height", 5), 5, 1, 100),
        )
        self.card_ratio = (
            safe_int(getattr(display_config.card_image_ratio, "width", 12), 12, 1, 100),
            safe_int(getattr(display_config.card_image_ratio, "height", 7), 7, 1, 100),
        )
        self.image_rotation_ms = safe_int(display_config.image_rotation_seconds, 5, 1, 3600) * 1000
        self.rainbow_colors = parse_color_list(style_config.rainbow_colors, DEFAULT_RAINBOW_COLORS)
        self.border_flash_enabled = bool(getattr(display_config, "border_flash_enabled", True))
        self.window_border_width = safe_int(getattr(display_config, "border_flash_width", 3), 3, 1, 12)
        self.border_flash_interval_ms = safe_int(getattr(display_config, "border_flash_interval_ms", 180), 180, 60, 2000)
        self.border_flash_colors = parse_color_list(getattr(display_config, "border_flash_colors", DEFAULT_RAINBOW_COLORS), DEFAULT_RAINBOW_COLORS)
        positions_config = getattr(display_config, "background_element_positions", None)
        if positions_config:
            self.background_element_positions = {
                "title": {"x": safe_float(getattr(positions_config.title, "x", 0.03), 0.03, 0.0, 1.0), "y": safe_float(getattr(positions_config.title, "y", 0.24), 0.24, 0.0, 1.0)},
                "marquee": {"x": safe_float(getattr(positions_config.marquee, "x", 0.03), 0.03, 0.0, 1.0), "y": safe_float(getattr(positions_config.marquee, "y", 0.58), 0.58, 0.0, 1.0)},
                "animation": {"x": safe_float(getattr(positions_config.animation, "x", 0.50), 0.50, 0.0, 1.0), "y": safe_float(getattr(positions_config.animation, "y", 0.78), 0.78, 0.0, 1.0)},
                "badge": {"x": safe_float(getattr(positions_config.badge, "x", 0.88), 0.88, 0.0, 1.0), "y": safe_float(getattr(positions_config.badge, "y", 0.34), 0.34, 0.0, 1.0)},
                "ad_tag": {"x": safe_float(getattr(positions_config.ad_tag, "x", 0.02), 0.02, 0.0, 1.0), "y": safe_float(getattr(positions_config.ad_tag, "y", 0.10), 0.10, 0.0, 1.0)},
                "countdown": {"x": safe_float(getattr(positions_config.countdown, "x", 0.82), 0.82, 0.0, 1.0), "y": safe_float(getattr(positions_config.countdown, "y", 0.10), 0.10, 0.0, 1.0)},
            }
        self.rainbow_index = 0
        self.border_flash_index = 0
        self.border_flash_pulse = False
        self.enhancements_enabled = bool(getattr(enhancement_config, "enabled", False))
        self.ad_tag_enabled = self.enhancements_enabled and bool(getattr(enhancement_config, "ad_tag_enabled", False))
        self.ad_tag_text = getattr(enhancement_config, "ad_tag_text", "广告")
        self.countdown_enabled = self.enhancements_enabled and bool(getattr(enhancement_config, "countdown_enabled", False))
        self.countdown_prefix = getattr(enhancement_config, "countdown_prefix", "倒计时")
        self.countdown_duration_seconds = safe_int(getattr(enhancement_config, "countdown_minutes", 15), 15, 1, 240) * 60
        self.countdown_started_at = time.monotonic()
        self.progress_enabled = self.enhancements_enabled and bool(getattr(enhancement_config, "progress_enabled", False))
        self.progress_text = getattr(enhancement_config, "progress_text", "领取进度")
        self.progress_value = safe_int(getattr(enhancement_config, "progress_value", 72), 72, 0, 100)
        self.cta_enabled = self.enhancements_enabled and bool(getattr(enhancement_config, "cta_enabled", False))
        self.cta_text = getattr(enhancement_config, "cta_text", "立即领取")
        self.disclaimer_enabled = self.enhancements_enabled and bool(getattr(enhancement_config, "disclaimer_enabled", False))
        self.disclaimer_text = getattr(enhancement_config, "disclaimer_text", "* 预览内容仅供展示")
        if enhancement_style_config:
            self.enhancement_styles = {
                "ad_tag": {
                    "font_size": safe_int(getattr(enhancement_style_config.ad_tag, "font_size", 10), 10, 8, 48),
                    "block_height": safe_int(getattr(enhancement_style_config.ad_tag, "block_height", 24), 24, 18, 120),
                },
                "countdown": {
                    "font_size": safe_int(getattr(enhancement_style_config.countdown, "font_size", 10), 10, 8, 48),
                    "block_height": safe_int(getattr(enhancement_style_config.countdown, "block_height", 24), 24, 18, 120),
                },
                "progress": {
                    "font_size": safe_int(getattr(enhancement_style_config.progress, "font_size", 10), 10, 8, 48),
                    "block_height": safe_int(getattr(enhancement_style_config.progress, "block_height", 36), 36, 18, 120),
                },
                "disclaimer": {
                    "font_size": safe_int(getattr(enhancement_style_config.disclaimer, "font_size", 8), 8, 8, 48),
                    "block_height": safe_int(getattr(enhancement_style_config.disclaimer, "block_height", 22), 22, 18, 120),
                },
                "cta": {
                    "font_size": safe_int(getattr(enhancement_style_config.cta, "font_size", 11), 11, 8, 48),
                    "block_height": safe_int(getattr(enhancement_style_config.cta, "block_height", 34), 34, 18, 120),
                },
            }

        self.ad_title = app_config.ad_title
        self.ad_text = app_config.ad_text
        self.animation_text = app_config.animation_text
        self.ad_links = {
            "title": app_config.ad_links.title,
            "marquee": app_config.ad_links.marquee,
            "animation": app_config.ad_links.animation,
            "cta": getattr(app_config.ad_links, "cta", ""),
        }
        self.title_color = normalize_hex_color(style_config.title_color, "#FFFFFF")
        self.marquee_color = normalize_hex_color(style_config.marquee_color, "#D32F2F")
        self.animation_color = normalize_hex_color(style_config.animation_color, self.rainbow_colors[0])
        self.ad_background = normalize_hex_color(style_config.ad_background, "#FFFFFF")

        self.ad_image_paths = [path for path in app_config.ad_images if path]
        self.ad_image_crops = dict(app_config.ad_image_crops)
        if self.current_ad_index >= len(self.ad_image_paths):
            self.current_ad_index = 0
        if self.layout_mode == "text_only" and self.ad_image_paths:
            self.layout_mode = "background"

        self._select_layout()
        self.bg_text_initialized = False
        self._apply_text_styles(style_config)
        self.configure_enhancement_widgets(style_config)
        self.render_current_ad_image()
        self.layout_border_frames()
        self.after(20, self.reset_marquee)

    def _select_layout(self):
        for widget in [self.bg_canvas, self.card_frame, self.marquee_canvas, self.animation_label]:
            widget.pack_forget()

        self.meta_bar.config(bg=self.ad_background)
        self.meta_left.config(bg=self.ad_background)
        self.meta_right.config(bg=self.ad_background)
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
        self.enhancement_frame.config(bg=self.ad_background)
        self.progress_label.config(bg=self.ad_background)
        self.progress_canvas.config(bg=self.ad_background)
        self.action_row.config(bg=self.ad_background)
        self.disclaimer_label.config(bg=self.ad_background)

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
        animation_family = style_config.animation_font_family or style_config.font_family or DEFAULT_AD_FONT
        animation_size = safe_int(style_config.animation_size, 18, 8, 72)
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
        self.card_title_label.config(text=self.ad_title, fg=normalize_hex_color(style_config.card_title_color, "#1F2937"), font=title_font, cursor=self.link_cursor("title"))
        self.card_animation_label.config(text=animation_text, fg=self.animation_color, font=animation_font, cursor=self.link_cursor("animation") if animation_text else "")

        self.update_background_text_positions(reset_marquee=True)
        self.bg_text_initialized = True
        shadow_color = normalize_hex_color(style_config.text_shadow_color, "#101010")
        self.apply_outlined_canvas_text(
            self.bg_title_id,
            self.bg_title_shadow_ids,
            self.ad_title if self.background_title_enabled else "",
            normalize_hex_color(style_config.background_title_color, "#FFD54F"),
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
            font=(style_config.title_font_family or style_config.font_family or DEFAULT_AD_FONT, 12, "bold"),
        )
        self.bg_canvas.itemconfig(self.bg_badge_shape_id, state="normal" if self.badge_enabled else "hidden")
        self.bg_canvas.itemconfig(self.bg_badge_text_id, state="normal" if self.badge_enabled else "hidden")
        self.bg_canvas.itemconfig(
            self.bg_ad_tag_text_id,
            text=self.ad_tag_text if self.enhancements_enabled and self.ad_tag_enabled and self.layout_mode == "background" else "",
            fill="#FFFFFF",
            font=(style_config.title_font_family or style_config.font_family or DEFAULT_AD_FONT, self.enhancement_styles["ad_tag"]["font_size"], "bold"),
        )
        self.bg_canvas.itemconfig(
            self.bg_countdown_text_id,
            text=self.format_countdown_text() if self.enhancements_enabled and self.countdown_enabled and self.layout_mode == "background" else "",
            fill="#FFFFFF",
            font=(style_config.marquee_font_family or style_config.font_family or DEFAULT_AD_FONT, self.enhancement_styles["countdown"]["font_size"], "bold"),
        )
        self.bg_canvas.itemconfig(self.bg_ad_tag_shape_id, state="hidden")
        self.bg_canvas.itemconfig(self.bg_ad_tag_text_id, state="hidden")
        self.bg_canvas.itemconfig(self.bg_countdown_shape_id, state="hidden")
        self.bg_canvas.itemconfig(self.bg_countdown_text_id, state="hidden")

    def enhancement_block_style(self, key):
        return self.enhancement_styles.get(key, {"font_size": 10, "block_height": 24})

    def background_position(self, key):
        return self.background_element_positions.get(key, {"x": 0.5, "y": 0.5})

    def resolve_background_point(self, key, bounds):
        left, top, right, bottom = bounds
        width = max(right - left, 1)
        height = max(bottom - top, 1)
        position = self.background_position(key)
        return (
            left + position["x"] * width,
            top + position["y"] * height,
        )

    def effective_ratio(self, preset_name):
        preset = self.current_crop_preset(preset_name)
        ratio_width = safe_int(getattr(preset, "ratio_width", 0), 0, 0)
        ratio_height = safe_int(getattr(preset, "ratio_height", 0), 0, 0)
        if ratio_width > 0 and ratio_height > 0:
            return ratio_width, ratio_height
        return self.background_ratio if preset_name == "background" else self.card_ratio

    def configure_enhancement_widgets(self, style_config):
        text_color = normalize_hex_color(style_config.card_title_color, "#1F2937")
        accent_color = self.animation_color
        default_family = style_config.font_family or DEFAULT_AD_FONT

        ad_tag_style = self.enhancement_block_style("ad_tag")
        countdown_style = self.enhancement_block_style("countdown")
        progress_style = self.enhancement_block_style("progress")
        disclaimer_style = self.enhancement_block_style("disclaimer")
        cta_style = self.enhancement_block_style("cta")

        meta_visible = False
        self.ad_tag_label.pack_forget()
        self.countdown_label.pack_forget()
        if self.layout_mode == "background":
            self.meta_bar.pack_forget()
        else:
            if self.ad_tag_enabled:
                self.ad_tag_label.config(
                    text=self.ad_tag_text,
                    bg=accent_color,
                    fg="#FFFFFF",
                    font=(style_config.title_font_family or default_family, ad_tag_style["font_size"], "bold"),
                    pady=self.compute_vertical_padding(ad_tag_style["font_size"], ad_tag_style["block_height"]),
                )
                self.ad_tag_label.pack(side="left")
                meta_visible = True

            if self.countdown_enabled:
                self.countdown_label.config(
                    text=self.format_countdown_text(),
                    bg=self.ad_background,
                    fg=text_color,
                    font=(style_config.marquee_font_family or default_family, countdown_style["font_size"], "bold"),
                    pady=self.compute_vertical_padding(countdown_style["font_size"], countdown_style["block_height"]),
                )
                self.countdown_label.pack(side="right")
                meta_visible = True

            if meta_visible:
                self.meta_bar.pack(side="top", fill="x", before=self.ad_frame)
            else:
                self.meta_bar.pack_forget()

        frame_visible = False
        self.progress_canvas.configure(height=self.progress_bar_height())
        if self.progress_enabled:
            self.progress_label.config(
                text=f"{self.progress_text}: {self.progress_value}%",
                fg=text_color,
                font=(style_config.marquee_font_family or default_family, progress_style["font_size"], "bold"),
                pady=0,
            )
            progress_label_pad_y = max(2, (progress_style["block_height"] - self.progress_bar_height() - progress_style["font_size"]) // 3)
            self.progress_label.pack(fill="x", padx=12, pady=(progress_label_pad_y, 2))
            self.progress_canvas.pack(fill="x", padx=12, pady=(0, max(2, progress_label_pad_y)))
            self.render_progress_bar()
            frame_visible = True
        else:
            self.progress_label.pack_forget()
            self.progress_canvas.pack_forget()

        action_visible = False
        if self.disclaimer_enabled:
            self.disclaimer_label.config(
                text=self.disclaimer_text,
                fg=text_color,
                font=(style_config.animation_font_family or default_family, disclaimer_style["font_size"]),
                pady=self.compute_vertical_padding(disclaimer_style["font_size"], disclaimer_style["block_height"]),
            )
            self.disclaimer_label.pack(side="left", fill="x", expand=True)
            action_visible = True
        else:
            self.disclaimer_label.pack_forget()

        if self.cta_enabled:
            self.cta_button.config(
                text=self.cta_text,
                bg=accent_color,
                activebackground=accent_color,
                fg="#FFFFFF",
                activeforeground="#FFFFFF",
                cursor=self.link_cursor("cta"),
                font=(style_config.animation_font_family or default_family, cta_style["font_size"], "bold"),
                pady=self.compute_vertical_padding(cta_style["font_size"], cta_style["block_height"]),
            )
            self.cta_button.pack(side="right", padx=(10, 0))
            action_visible = True
        else:
            self.cta_button.pack_forget()

        if action_visible:
            self.action_row.pack(fill="x", padx=12, pady=(8, 10))
            frame_visible = True
        else:
            self.action_row.pack_forget()

        if frame_visible:
            self.enhancement_frame.pack(side="top", fill="x", before=self.content_area)
        else:
            self.enhancement_frame.pack_forget()

    def compute_vertical_padding(self, font_size, block_height):
        return max(1, int(max(block_height - font_size - 6, 0) / 2))

    def progress_bar_height(self):
        progress_height = self.enhancement_block_style("progress")["block_height"]
        return safe_int(round(progress_height * 0.35), 12, 8, 18)

    def link_cursor(self, link_key):
        return "hand2" if normalize_url(self.ad_links.get(link_key, "")) else ""

    def countdown_remaining_seconds(self):
        if self.countdown_duration_seconds <= 0:
            return 0
        elapsed = int(time.monotonic() - self.countdown_started_at)
        remaining = self.countdown_duration_seconds - elapsed
        if remaining <= 0:
            self.countdown_started_at = time.monotonic()
            remaining = self.countdown_duration_seconds
        return remaining

    def format_countdown_text(self):
        remaining = self.countdown_remaining_seconds()
        minutes, seconds = divmod(max(remaining, 0), 60)
        return f"{self.countdown_prefix}: {minutes:02d}:{seconds:02d}"

    def render_progress_bar(self):
        if not hasattr(self, "progress_canvas"):
            return
        width = max(self.progress_canvas.winfo_width(), 120)
        height = max(self.progress_canvas.winfo_height(), 10)
        fill_width = int(width * (self.progress_value / 100))
        self.progress_canvas.delete("all")
        self.progress_canvas.create_rectangle(0, 0, width, height, fill="#E5E7EB", outline="")
        self.progress_canvas.create_rectangle(0, 0, fill_width, height, fill=self.animation_color, outline="")

    def update_background_text_positions(self, reset_marquee=False):
        canvas_width = max(self.bg_canvas.winfo_width(), 1)
        canvas_height = max(self.background_height, 1)
        image_left, image_top, image_right, image_bottom = self.bg_image_bounds
        if image_right <= image_left or image_bottom <= image_top:
            image_left, image_top, image_right, image_bottom = 0, 0, canvas_width, canvas_height

        bounds = (image_left, image_top, image_right, image_bottom)
        title_x, title_y = self.resolve_background_point("title", bounds)
        _, marquee_y = self.resolve_background_point("marquee", bounds)
        animation_x, animation_y = self.resolve_background_point("animation", bounds)
        self.bg_canvas.coords(self.bg_title_id, title_x, title_y)
        for shadow_id, (offset_x, offset_y) in zip(self.bg_title_shadow_ids, TEXT_OUTLINE_OFFSETS):
            self.bg_canvas.coords(shadow_id, title_x + offset_x, title_y + offset_y)
        if reset_marquee:
            self.bg_canvas.coords(self.bg_marquee_id, image_right, marquee_y)
            for shadow_id, (offset_x, offset_y) in zip(self.bg_marquee_shadow_ids, TEXT_OUTLINE_OFFSETS):
                self.bg_canvas.coords(shadow_id, image_right + offset_x, marquee_y + offset_y)
        else:
            current_y = self.bg_canvas.coords(self.bg_marquee_id)
            if current_y:
                delta_y = marquee_y - current_y[1]
            self.move_canvas_text_group(self.bg_canvas, self.bg_marquee_id, 0, delta_y)
        for shadow_id, (offset_x, offset_y) in zip(self.bg_animation_shadow_ids, TEXT_OUTLINE_OFFSETS):
            self.bg_canvas.coords(shadow_id, animation_x + offset_x, animation_y + offset_y)
        self.bg_canvas.coords(self.bg_animation_id, animation_x, animation_y)
        badge_x, badge_y = self.resolve_background_point("badge", bounds)
        badge_x = clamp(badge_x, image_left, image_right - 78)
        badge_y = clamp(badge_y, image_top, image_bottom - 26)
        self.bg_canvas.coords(self.bg_badge_shape_id, badge_x, badge_y, badge_x + 78, badge_y, badge_x + 78, badge_y + 26, badge_x, badge_y + 26)
        self.bg_canvas.coords(self.bg_badge_text_id, badge_x + 39, badge_y + 13)

        if self.enhancements_enabled and self.ad_tag_enabled:
            ad_tag_padding_x = 10
            ad_tag_height = self.enhancement_block_style("ad_tag")["block_height"]
            ad_tag_left, ad_tag_top = self.resolve_background_point("ad_tag", bounds)
            ad_tag_bottom = ad_tag_top + ad_tag_height
            ad_tag_right = ad_tag_left + max(42, len(self.ad_tag_text) * (self.enhancement_block_style("ad_tag")["font_size"] + 2))
            ad_tag_left = clamp(ad_tag_left, image_left, image_right - (ad_tag_right - ad_tag_left))
            ad_tag_top = clamp(ad_tag_top, image_top, image_bottom - ad_tag_height)
            ad_tag_right = ad_tag_left + max(42, len(self.ad_tag_text) * (self.enhancement_block_style("ad_tag")["font_size"] + 2))
            ad_tag_bottom = ad_tag_top + ad_tag_height
            self.bg_canvas.coords(self.bg_ad_tag_shape_id, ad_tag_left, ad_tag_top, ad_tag_right, ad_tag_bottom)
            self.bg_canvas.coords(self.bg_ad_tag_text_id, ad_tag_left + ad_tag_padding_x, (ad_tag_top + ad_tag_bottom) // 2)
            self.bg_canvas.itemconfig(self.bg_ad_tag_shape_id, fill=self.animation_color, state="normal")
            self.bg_canvas.itemconfig(self.bg_ad_tag_text_id, anchor="w", state="normal")
        else:
            self.bg_canvas.itemconfig(self.bg_ad_tag_shape_id, state="hidden")
            self.bg_canvas.itemconfig(self.bg_ad_tag_text_id, state="hidden")

        if self.enhancements_enabled and self.countdown_enabled:
            countdown_height = self.enhancement_block_style("countdown")["block_height"]
            countdown_left, countdown_top = self.resolve_background_point("countdown", bounds)
            countdown_bottom = countdown_top + countdown_height
            countdown_width = max(120, len(self.format_countdown_text()) * (self.enhancement_block_style("countdown")["font_size"] + 2))
            countdown_left = clamp(countdown_left, image_left, image_right - countdown_width)
            countdown_top = clamp(countdown_top, image_top, image_bottom - countdown_height)
            countdown_right = countdown_left + countdown_width
            countdown_bottom = countdown_top + countdown_height
            self.bg_canvas.coords(self.bg_countdown_shape_id, countdown_left, countdown_top, countdown_right, countdown_bottom)
            self.bg_canvas.coords(self.bg_countdown_text_id, countdown_right - 10, (countdown_top + countdown_bottom) // 2)
            self.bg_canvas.itemconfig(self.bg_countdown_shape_id, fill="#111827", state="normal")
            self.bg_canvas.itemconfig(self.bg_countdown_text_id, anchor="e", state="normal")
        else:
            self.bg_canvas.itemconfig(self.bg_countdown_shape_id, state="hidden")
            self.bg_canvas.itemconfig(self.bg_countdown_text_id, state="hidden")

    def apply_outlined_canvas_text(self, text_id, shadow_ids, text, fill, outline, font, tags):
        for shadow_id in shadow_ids:
            self.bg_canvas.itemconfig(shadow_id, text=text, fill=outline, font=font, tags=tags)
        self.bg_canvas.itemconfig(text_id, text=text, fill=fill, font=font, tags=tags)

    def current_image_path(self):
        if not self.ad_image_paths:
            return None
        return resolve_asset_path(self.ad_image_paths[self.current_ad_index % len(self.ad_image_paths)])

    def current_image_key(self):
        if not self.ad_image_paths:
            return ""
        return normalize_asset_key(self.ad_image_paths[self.current_ad_index % len(self.ad_image_paths)])

    def current_crop_preset(self, preset_name):
        crop_config = self.ad_image_crops.get(self.current_image_key())
        if not crop_config:
            return None
        return getattr(crop_config, preset_name, None)

    def crop_image_to_target(self, image, target_size, preset_name):
        target_width, target_height = target_size
        source_width, source_height = image.size
        if target_width <= 0 or target_height <= 0 or source_width <= 0 or source_height <= 0:
            return image

        aspect_ratio = target_width / max(target_height, 1)
        if source_width / max(source_height, 1) > aspect_ratio:
            base_height = source_height
            base_width = source_height * aspect_ratio
        else:
            base_width = source_width
            base_height = source_width / aspect_ratio

        preset = self.current_crop_preset(preset_name)
        focus_x = safe_float(getattr(preset, "focus_x", 0.5), 0.5, 0.0, 1.0)
        focus_y = safe_float(getattr(preset, "focus_y", 0.5), 0.5, 0.0, 1.0)
        zoom = safe_float(getattr(preset, "zoom", 1.0), 1.0, 1.0, 6.0)

        crop_width = max(1, int(round(base_width / zoom)))
        crop_height = max(1, int(round(base_height / zoom)))

        center_x = focus_x * source_width
        center_y = focus_y * source_height
        half_width = crop_width / 2
        half_height = crop_height / 2
        center_x = clamp(center_x, half_width, source_width - half_width)
        center_y = clamp(center_y, half_height, source_height - half_height)

        left = int(round(center_x - half_width))
        top = int(round(center_y - half_height))
        right = left + crop_width
        bottom = top + crop_height

        if right > source_width:
            shift = right - source_width
            left -= shift
            right -= shift
        if bottom > source_height:
            shift = bottom - source_height
            top -= shift
            bottom -= shift
        if left < 0:
            right -= left
            left = 0
        if top < 0:
            bottom -= top
            top = 0

        cropped = image.crop((left, top, right, bottom))
        return cropped.resize((target_width, target_height), Image.LANCZOS)

    def render_current_ad_image(self):
        image_path = self.current_image_path()
        if self.bg_image_id:
            self.bg_canvas.delete(self.bg_image_id)
            self.bg_image_id = None
        self.card_image_label.config(image="", text="")
        self.bg_photo = None
        self.card_photo = None
        self.bg_image_bounds = (0, 0, max(self.bg_canvas.winfo_width(), 1), max(self.background_height, 1))

        if not image_path or not os.path.exists(image_path):
            self.update_background_text_positions(reset_marquee=False)
            return

        try:
            with Image.open(image_path) as image:
                image = image.convert("RGB")
                if self.layout_mode == "background":
                    width = max(self.bg_canvas.winfo_width(), 300)
                    height = max(self.background_height, 80)
                    ratio_width, ratio_height = self.effective_ratio("background")
                    preset = self.current_crop_preset("background")
                    focus_x = safe_float(getattr(preset, "focus_x", 0.5), 0.5, 0.0, 1.0)
                    focus_y = safe_float(getattr(preset, "focus_y", 0.5), 0.5, 0.0, 1.0)
                    cover_width, cover_height = compute_cover_size(width, height, ratio_width, ratio_height)
                    fitted = self.crop_image_to_target(image, (cover_width, cover_height), "background")
                    self.bg_photo = ImageTk.PhotoImage(fitted)
                    overflow_x = max(cover_width - width, 0)
                    overflow_y = max(cover_height - height, 0)
                    image_x = -int(round(overflow_x * focus_x))
                    image_y = -int(round(overflow_y * focus_y))
                    self.bg_image_bounds = (0, 0, width, height)
                    self.bg_image_id = self.bg_canvas.create_image(image_x, image_y, anchor="nw", image=self.bg_photo)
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
                        self.bg_ad_tag_shape_id,
                        self.bg_ad_tag_text_id,
                        self.bg_countdown_shape_id,
                        self.bg_countdown_text_id,
                    ]:
                        self.bg_canvas.tag_raise(text_id)
                    self.update_background_text_positions(reset_marquee=False)
                elif self.layout_mode == "card":
                    ratio_width, ratio_height = self.effective_ratio("card")
                    card_height = safe_int(round(180 * ratio_height / max(ratio_width, 1)), 105, 72, 180)
                    thumb = self.crop_image_to_target(image, (180, card_height), "card")
                    self.card_photo = ImageTk.PhotoImage(thumb)
                    self.card_image_label.config(image=self.card_photo)
        except Exception as e:
            logging.error(f"加载广告图片失败: {image_path}, {e}")

    def get_embed_offsets(self):
        self.update_idletasks()
        x = max(self.content_area.winfo_x(), 0)
        y = max(self.content_area.winfo_y(), 0)
        return x, y

    def get_frame_size_for_target(self, child_width, child_height):
        x, y = self.get_embed_offsets()
        right_margin = self.content_padding_x
        bottom_margin = self.content_padding_bottom
        return child_width + x + right_margin, child_height + y + bottom_margin

    def start_animations(self):
        self.stop_animations()
        if self.marquee_enabled:
            self.animate_marquee()
        if self.animation_enabled and self.rainbow_enabled:
            self.animate_rainbow()
        if self.animation_enabled and self.pulse_enabled:
            self.animate_pulse()
        if self.countdown_enabled:
            self.animate_countdown()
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
        self.border_flash_pulse = False
        self.border_flash_phase = 0
        self.border_flash_offsets = {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)}
        for frame in self.border_frames.values():
            frame.place_forget()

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
        if self.cta_enabled:
            self.cta_button.config(bg=colors[self.rainbow_index], activebackground=colors[self.rainbow_index])
        if self.ad_tag_enabled:
            self.ad_tag_label.config(bg=colors[self.rainbow_index])
            self.bg_canvas.itemconfig(self.bg_ad_tag_shape_id, fill=colors[self.rainbow_index])
        self.after_ids["rainbow"] = self.after(300, self.animate_rainbow)

    def animate_countdown(self):
        if not self.countdown_enabled:
            return
        try:
            countdown_text = self.format_countdown_text()
            self.countdown_label.config(text=countdown_text)
            self.bg_canvas.itemconfig(self.bg_countdown_text_id, text=countdown_text)
        except tk.TclError:
            return
        self.after_ids["countdown"] = self.after(1000, self.animate_countdown)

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
        if not self.border_flash_enabled or self.window_border_width <= 0:
            self.border_flash_pulse = False
            self.border_flash_phase = 0
            self.border_flash_offsets = {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)}
            for frame in self.border_frames.values():
                frame.place_forget()
            return
        colors = self.border_flash_colors or self.rainbow_colors or DEFAULT_RAINBOW_COLORS
        self.border_flash_index = (self.border_flash_index + 1) % len(colors)
        self.border_flash_pulse = not self.border_flash_pulse
        jitter_amplitude = min(4, max(2, self.window_border_width + 1))
        soft_amplitude = max(1, jitter_amplitude - 1)
        jitter_pattern = (
            {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)},
            {"top": (jitter_amplitude, 0), "bottom": (-jitter_amplitude, 0), "left": (0, -jitter_amplitude), "right": (0, jitter_amplitude)},
            {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)},
            {"top": (-jitter_amplitude, 0), "bottom": (jitter_amplitude, 0), "left": (0, jitter_amplitude), "right": (0, -jitter_amplitude)},
            {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)},
            {"top": (soft_amplitude, 0), "bottom": (-soft_amplitude, 0), "left": (0, -soft_amplitude), "right": (0, soft_amplitude)},
            {"top": (0, 0), "bottom": (0, 0), "left": (0, 0), "right": (0, 0)},
            {"top": (-soft_amplitude, 0), "bottom": (soft_amplitude, 0), "left": (0, soft_amplitude), "right": (0, -soft_amplitude)},
        )
        self.border_flash_offsets = jitter_pattern[self.border_flash_phase]
        self.border_flash_phase = (self.border_flash_phase + 1) % len(jitter_pattern)
        active_color = colors[self.border_flash_index]
        for frame in self.border_frames.values():
            frame.configure(bg=active_color)
            frame.lift()
        self.layout_border_frames()
        self.after_ids["border"] = self.after(self.border_flash_interval_ms, self.animate_border)

    def get_pos(self, event):
        self.x, self.y = event.x, event.y
        self.drag_root_x, self.drag_root_y = event.x_root, event.y_root
        self.drag_started = False

    def move_window(self, event):
        if abs(event.x_root - self.drag_root_x) > 4 or abs(event.y_root - self.drag_root_y) > 4:
            self.drag_started = True
        self.geometry(f"+{event.x_root - self.x}+{event.y_root - self.y}")

# --- 设置窗口 ---
