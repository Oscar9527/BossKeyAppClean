import logging
import os
import tkinter as tk
import webbrowser

from PIL import Image, ImageOps, ImageTk

from .constants import DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS, TEXT_OUTLINE_OFFSETS
from .utils import get_font_tuple, normalize_hex_color, normalize_url, parse_color_list, resolve_asset_path, safe_int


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

        self.content_area = tk.Frame(self, bg="black", borderwidth=0, highlightthickness=0)
        self.content_area.pack(
            side="top",
            fill="both",
            expand=True,
            padx=self.content_padding_x,
            pady=(0, self.content_padding_bottom),
        )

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
        if self.window_border_width <= 0:
            return
        current_relief = self.cget("relief")
        next_relief = "sunken" if current_relief == "solid" else "solid"
        self.config(relief=next_relief, borderwidth=self.window_border_width if next_relief == "solid" else self.window_border_width + 1)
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
