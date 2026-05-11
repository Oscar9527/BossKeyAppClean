import copy
import os
import tkinter as tk
from tkinter import messagebox
from ctypes import windll, wintypes, byref

from PIL import Image, ImageTk

from .utils import clamp, compute_cover_size, compute_fit_size, compute_focused_crop_box, compute_visible_cover_crop_box, normalize_asset_key, ratio_to_text, resolve_asset_path, safe_float, safe_int


class ImageCropDialog(tk.Toplevel):
    DEFAULT_WIDTH = 1040
    DEFAULT_HEIGHT = 820
    DEFAULT_MIN_WIDTH = 940
    DEFAULT_MIN_HEIGHT = 720
    ABSOLUTE_MIN_WIDTH = 760
    ABSOLUTE_MIN_HEIGHT = 560
    WINDOW_MARGIN_X = 80
    WINDOW_MARGIN_Y = 120

    RATIO_PRESETS = (
        ("24:5", 24, 5),
        ("21:9", 21, 9),
        ("16:9", 16, 9),
        ("4:3", 4, 3),
        ("1:1", 1, 1),
    )
    PRESET_META = {
        "background": {"label": "背景横幅", "preview_box": (720, 240)},
        "card": {"label": "卡片图片", "preview_box": (360, 240)},
    }

    def __init__(self, master, image_path, crop_settings=None, initial_preset="background", global_ratios=None):
        super().__init__(master)
        self.title("图片裁剪")
        self.apply_initial_geometry()
        self.transient(master)
        self.grab_set()
        self.configure(bg="#0F172A")
        self.result = None
        self.image_path = normalize_asset_key(image_path)
        self.resolved_path = resolve_asset_path(self.image_path)
        self.active_preset = initial_preset if initial_preset in self.PRESET_META else "background"
        self.global_ratios = self.normalize_global_ratios(global_ratios or {})
        self.crop_settings = self.normalize_crop_settings(copy.deepcopy(crop_settings or {}))
        self.editor_photo = None
        self.preview_photo = None
        self.display_scale = 1.0
        self.display_origin_x = 0
        self.display_origin_y = 0
        self.display_width = 1
        self.display_height = 1
        self.last_drag_x = None
        self.last_drag_y = None
        self.syncing_ratio_ui = False

        if not os.path.exists(self.resolved_path):
            messagebox.showerror("图片缺失", f"未找到图片文件：{self.resolved_path}", parent=self)
            self.destroy()
            return

        with Image.open(self.resolved_path) as image:
            self.original_image = image.convert("RGB")

        self.zoom_var = tk.DoubleVar(value=1.0)
        self.override_ratio_var = tk.BooleanVar(value=False)
        self.ratio_width_var = tk.StringVar(value="24")
        self.ratio_height_var = tk.StringVar(value="5")
        self.status_var = tk.StringVar()
        self.preset_buttons = {}

        self.build_ui()
        self.override_ratio_var.trace_add("write", lambda *_: self.on_ratio_mode_changed())
        self.ratio_width_var.trace_add("write", lambda *_: self.on_ratio_value_changed())
        self.ratio_height_var.trace_add("write", lambda *_: self.on_ratio_value_changed())
        self.refresh_active_controls()
        self.render()
        self.protocol("WM_DELETE_WINDOW", self.cancel)

    @classmethod
    def compute_dialog_geometry(cls, screen_width, screen_height):
        screen_width = max(int(screen_width or 0), 1)
        screen_height = max(int(screen_height or 0), 1)

        max_width = max(screen_width - 24, 1)
        max_height = max(screen_height - 24, 1)
        target_width = min(
            cls.DEFAULT_WIDTH,
            max_width,
            max(cls.ABSOLUTE_MIN_WIDTH, screen_width - cls.WINDOW_MARGIN_X),
        )
        target_height = min(
            cls.DEFAULT_HEIGHT,
            max_height,
            max(cls.ABSOLUTE_MIN_HEIGHT, screen_height - cls.WINDOW_MARGIN_Y),
        )
        min_width = min(cls.DEFAULT_MIN_WIDTH, target_width)
        min_height = min(cls.DEFAULT_MIN_HEIGHT, target_height)
        offset_x = max((screen_width - target_width) // 2, 0)
        offset_y = max((screen_height - target_height) // 2, 0)
        return {
            "width": int(target_width),
            "height": int(target_height),
            "min_width": int(min_width),
            "min_height": int(min_height),
            "x": int(offset_x),
            "y": int(offset_y),
        }

    def apply_initial_geometry(self):
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        try:
            work_area = wintypes.RECT()
            if windll.user32.SystemParametersInfoW(0x0030, 0, byref(work_area), 0):
                screen_width = max(work_area.right - work_area.left, 1)
                screen_height = max(work_area.bottom - work_area.top, 1)
        except Exception:
            pass
        geometry = self.compute_dialog_geometry(screen_width, screen_height)
        self.geometry(f"{geometry['width']}x{geometry['height']}+{geometry['x']}+{geometry['y']}")
        self.minsize(geometry["min_width"], geometry["min_height"])

    def normalize_global_ratios(self, global_ratios):
        normalized = {}
        for preset_name in self.PRESET_META:
            ratio = global_ratios.get(preset_name)
            width = safe_int(getattr(ratio, "width", None) if ratio else None, 24 if preset_name == "background" else 12, 1, 100)
            height = safe_int(getattr(ratio, "height", None) if ratio else None, 5 if preset_name == "background" else 7, 1, 100)
            normalized[preset_name] = {"width": width, "height": height}
        return normalized

    def normalize_crop_settings(self, crop_settings):
        normalized = {}
        for preset_name in self.PRESET_META:
            preset_value = crop_settings.get(preset_name, {}) if isinstance(crop_settings, dict) else {}
            ratio_width = preset_value.get("ratio_width")
            ratio_height = preset_value.get("ratio_height")
            if ratio_width is None or ratio_height is None:
                ratio_width = None
                ratio_height = None
            else:
                ratio_width = safe_int(ratio_width, 1, 1, 100)
                ratio_height = safe_int(ratio_height, 1, 1, 100)
            normalized[preset_name] = {
                "focus_x": safe_float(preset_value.get("focus_x"), 0.5, 0.0, 1.0),
                "focus_y": safe_float(preset_value.get("focus_y"), 0.5, 0.0, 1.0),
                "zoom": safe_float(preset_value.get("zoom"), 1.0, 1.0, 6.0),
                "ratio_width": ratio_width,
                "ratio_height": ratio_height,
            }
        return normalized

    def build_ui(self):
        header = tk.Frame(self, bg="#0F172A")
        header.pack(fill="x", padx=20, pady=(18, 12))
        tk.Label(header, text="自由裁剪图片", bg="#0F172A", fg="#F8FAFC", font=("Microsoft YaHei UI", 18, "bold")).pack(anchor="w")
        tk.Label(
            header,
            text="拖动画面选择重点区域，缩放可以进一步放大裁剪范围。每个模式都可以跟随全局比例，或为当前图片单独覆盖比例。",
            bg="#0F172A",
            fg="#94A3B8",
            font=("Microsoft YaHei UI", 10),
        ).pack(anchor="w", pady=(4, 0))

        preset_row = tk.Frame(self, bg="#0F172A")
        preset_row.pack(fill="x", padx=20, pady=(0, 10))
        for preset_name, meta in self.PRESET_META.items():
            button = tk.Button(
                preset_row,
                text=meta["label"],
                relief="flat",
                bd=0,
                padx=16,
                pady=8,
                cursor="hand2",
                font=("Microsoft YaHei UI", 10, "bold"),
                command=lambda value=preset_name: self.set_active_preset(value),
            )
            button.pack(side="left", padx=(0, 10))
            self.preset_buttons[preset_name] = button

        ratio_shell = tk.Frame(self, bg="#0F172A")
        ratio_shell.pack(fill="x", padx=20, pady=(0, 12))
        tk.Checkbutton(
            ratio_shell,
            text="单图覆盖比例",
            variable=self.override_ratio_var,
            bg="#0F172A",
            fg="#E2E8F0",
            activebackground="#0F172A",
            activeforeground="#E2E8F0",
            selectcolor="#0F172A",
            font=("Microsoft YaHei UI", 10, "bold"),
        ).pack(anchor="w")

        self.global_ratio_hint = tk.Label(ratio_shell, text="", bg="#0F172A", fg="#94A3B8", font=("Microsoft YaHei UI", 9))
        self.global_ratio_hint.pack(anchor="w", pady=(4, 8))

        self.ratio_override_holder = tk.Frame(ratio_shell, bg="#0F172A")
        self.ratio_override_holder.pack(fill="x")
        preset_holder = tk.Frame(self.ratio_override_holder, bg="#0F172A")
        preset_holder.pack(anchor="w")
        for preset_label, ratio_width, ratio_height in self.RATIO_PRESETS:
            tk.Button(
                preset_holder,
                text=preset_label,
                relief="flat",
                bd=0,
                padx=10,
                pady=5,
                cursor="hand2",
                bg="#1E293B",
                fg="#F8FAFC",
                activebackground="#334155",
                activeforeground="#F8FAFC",
                font=("Microsoft YaHei UI", 8, "bold"),
                command=lambda rw=ratio_width, rh=ratio_height: self.set_override_ratio(rw, rh),
            ).pack(side="left", padx=(0, 6))

        ratio_inputs = tk.Frame(self.ratio_override_holder, bg="#0F172A")
        ratio_inputs.pack(anchor="w", pady=(8, 0))
        tk.Label(ratio_inputs, text="宽", bg="#0F172A", fg="#E2E8F0", font=("Microsoft YaHei UI", 9, "bold")).pack(side="left", padx=(0, 4))
        tk.Spinbox(ratio_inputs, from_=1, to=100, width=6, textvariable=self.ratio_width_var).pack(side="left")
        tk.Label(ratio_inputs, text=":", bg="#0F172A", fg="#E2E8F0", font=("Microsoft YaHei UI", 9, "bold")).pack(side="left", padx=6)
        tk.Label(ratio_inputs, text="高", bg="#0F172A", fg="#E2E8F0", font=("Microsoft YaHei UI", 9, "bold")).pack(side="left", padx=(0, 4))
        tk.Spinbox(ratio_inputs, from_=1, to=100, width=6, textvariable=self.ratio_height_var).pack(side="left")

        zoom_row = tk.Frame(self, bg="#0F172A")
        zoom_row.pack(fill="x", padx=20, pady=(0, 12))
        tk.Label(zoom_row, text="缩放", bg="#0F172A", fg="#E2E8F0", font=("Microsoft YaHei UI", 10, "bold")).pack(side="left")
        tk.Scale(
            zoom_row,
            from_=1.0,
            to=6.0,
            resolution=0.05,
            orient="horizontal",
            variable=self.zoom_var,
            command=self.on_zoom_changed,
            length=280,
            bg="#0F172A",
            fg="#E2E8F0",
            troughcolor="#1E293B",
            highlightthickness=0,
            activebackground="#2563EB",
        ).pack(side="left", padx=(10, 12))
        tk.Button(
            zoom_row,
            text="重置当前裁剪",
            command=self.reset_active_preset,
            relief="flat",
            bd=0,
            padx=12,
            pady=7,
            bg="#1E293B",
            fg="#F8FAFC",
            activebackground="#334155",
            activeforeground="#F8FAFC",
            cursor="hand2",
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(side="left")
        tk.Button(
            zoom_row,
            text="保存裁剪",
            command=self.save,
            relief="flat",
            bd=0,
            padx=14,
            pady=7,
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            cursor="hand2",
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(side="right")
        tk.Button(
            zoom_row,
            text="取消",
            command=self.cancel,
            relief="flat",
            bd=0,
            padx=12,
            pady=7,
            bg="#1E293B",
            fg="#F8FAFC",
            activebackground="#334155",
            activeforeground="#F8FAFC",
            cursor="hand2",
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(side="right", padx=(0, 10))

        body = tk.Frame(self, bg="#0F172A")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 14))
        body.grid_columnconfigure(0, weight=4)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        editor_shell = tk.Frame(body, bg="#111827", highlightthickness=1, highlightbackground="#334155")
        editor_shell.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        editor_shell.grid_rowconfigure(1, weight=1)
        editor_shell.grid_columnconfigure(0, weight=1)
        tk.Label(editor_shell, text="拖动裁剪区域", bg="#111827", fg="#E5E7EB", font=("Microsoft YaHei UI", 10, "bold")).grid(row=0, column=0, sticky="w", padx=14, pady=(12, 8))
        self.editor_canvas = tk.Canvas(editor_shell, bg="#0B1220", highlightthickness=0)
        self.editor_canvas.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.editor_canvas.bind("<Configure>", lambda event: self.render())
        self.editor_canvas.bind("<ButtonPress-1>", self.start_drag)
        self.editor_canvas.bind("<B1-Motion>", self.drag_crop)
        self.editor_canvas.bind("<MouseWheel>", self.handle_mouse_wheel)

        side = tk.Frame(body, bg="#0F172A")
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_rowconfigure(1, weight=1)

        preview_shell = tk.Frame(side, bg="#111827", highlightthickness=1, highlightbackground="#334155")
        preview_shell.pack(fill="x")
        tk.Label(preview_shell, text="最终显示预览", bg="#111827", fg="#E5E7EB", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 8))
        self.preview_canvas = tk.Canvas(preview_shell, width=360, height=240, bg="#020617", highlightthickness=0)
        self.preview_canvas.pack(fill="x", padx=12, pady=(0, 12))

        status_shell = tk.Frame(side, bg="#111827", highlightthickness=1, highlightbackground="#334155")
        status_shell.pack(fill="both", expand=True, pady=(16, 0))
        tk.Label(status_shell, text="当前状态", bg="#111827", fg="#E5E7EB", font=("Microsoft YaHei UI", 10, "bold")).pack(anchor="w", padx=14, pady=(12, 8))
        tk.Label(
            status_shell,
            textvariable=self.status_var,
            bg="#111827",
            fg="#94A3B8",
            justify="left",
            wraplength=300,
            font=("Consolas", 10),
        ).pack(anchor="w", padx=14, pady=(0, 14))

        footer = tk.Frame(self, bg="#0F172A")
        footer.pack(side="bottom", fill="x", padx=20, pady=(0, 18))
        tk.Button(
            footer,
            text="取消",
            command=self.cancel,
            relief="flat",
            bd=0,
            padx=16,
            pady=9,
            bg="#1E293B",
            fg="#F8FAFC",
            activebackground="#334155",
            activeforeground="#F8FAFC",
            cursor="hand2",
            font=("Microsoft YaHei UI", 10, "bold"),
        ).pack(side="right")
        tk.Button(
            footer,
            text="保存裁剪",
            command=self.save,
            relief="flat",
            bd=0,
            padx=18,
            pady=9,
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            cursor="hand2",
            font=("Microsoft YaHei UI", 10, "bold"),
        ).pack(side="right", padx=(0, 10))

    def active_crop(self):
        return self.crop_settings[self.active_preset]

    def active_ratio(self, preset_name=None):
        preset_name = preset_name or self.active_preset
        crop = self.crop_settings[preset_name]
        if crop.get("ratio_width") and crop.get("ratio_height"):
            return crop["ratio_width"], crop["ratio_height"]
        ratio = self.global_ratios[preset_name]
        return ratio["width"], ratio["height"]

    def set_active_preset(self, preset_name):
        if preset_name not in self.PRESET_META:
            return
        self.active_preset = preset_name
        self.refresh_active_controls()
        self.render()

    def refresh_active_controls(self):
        for preset_name, button in self.preset_buttons.items():
            active = preset_name == self.active_preset
            button.configure(
                bg="#2563EB" if active else "#1E293B",
                fg="#FFFFFF" if active else "#E2E8F0",
                activebackground="#1D4ED8" if active else "#334155",
                activeforeground="#FFFFFF",
            )
        crop = self.active_crop()
        self.syncing_ratio_ui = True
        self.zoom_var.set(crop["zoom"])
        has_override = bool(crop.get("ratio_width") and crop.get("ratio_height"))
        self.override_ratio_var.set(has_override)
        ratio_width, ratio_height = self.active_ratio()
        self.ratio_width_var.set(str(ratio_width))
        self.ratio_height_var.set(str(ratio_height))
        self.global_ratio_hint.config(
            text=f"当前全局比例：{ratio_to_text(self.global_ratios[self.active_preset]['width'], self.global_ratios[self.active_preset]['height'])}"
        )
        self.syncing_ratio_ui = False
        self.update_ratio_editor_state()

    def update_ratio_editor_state(self):
        state = "normal" if self.override_ratio_var.get() else "disabled"
        for child in self.ratio_override_holder.winfo_children():
            for widget in child.winfo_children():
                try:
                    widget.configure(state=state)
                except tk.TclError:
                    pass

    def on_ratio_mode_changed(self):
        if self.syncing_ratio_ui:
            return
        crop = self.active_crop()
        if self.override_ratio_var.get():
            crop["ratio_width"] = safe_int(self.ratio_width_var.get(), self.global_ratios[self.active_preset]["width"], 1, 100)
            crop["ratio_height"] = safe_int(self.ratio_height_var.get(), self.global_ratios[self.active_preset]["height"], 1, 100)
            self.ratio_width_var.set(str(crop["ratio_width"]))
            self.ratio_height_var.set(str(crop["ratio_height"]))
        else:
            crop["ratio_width"] = None
            crop["ratio_height"] = None
            ratio_width, ratio_height = self.active_ratio()
            self.syncing_ratio_ui = True
            self.ratio_width_var.set(str(ratio_width))
            self.ratio_height_var.set(str(ratio_height))
            self.syncing_ratio_ui = False
        self.update_ratio_editor_state()
        self.render()

    def on_ratio_value_changed(self):
        if self.syncing_ratio_ui or not self.override_ratio_var.get():
            return
        crop = self.active_crop()
        crop["ratio_width"] = safe_int(self.ratio_width_var.get(), self.global_ratios[self.active_preset]["width"], 1, 100)
        crop["ratio_height"] = safe_int(self.ratio_height_var.get(), self.global_ratios[self.active_preset]["height"], 1, 100)
        self.render()

    def set_override_ratio(self, ratio_width, ratio_height):
        self.override_ratio_var.set(True)
        self.ratio_width_var.set(str(ratio_width))
        self.ratio_height_var.set(str(ratio_height))
        crop = self.active_crop()
        crop["ratio_width"] = ratio_width
        crop["ratio_height"] = ratio_height
        self.render()

    def on_zoom_changed(self, _value=None):
        self.active_crop()["zoom"] = safe_float(self.zoom_var.get(), 1.0, 1.0, 6.0)
        self.render()

    def reset_active_preset(self):
        crop = self.active_crop()
        crop["focus_x"] = 0.5
        crop["focus_y"] = 0.5
        crop["zoom"] = 1.0
        if self.override_ratio_var.get():
            crop["ratio_width"] = self.global_ratios[self.active_preset]["width"]
            crop["ratio_height"] = self.global_ratios[self.active_preset]["height"]
        self.refresh_active_controls()
        self.render()

    def start_drag(self, event):
        self.last_drag_x = event.x
        self.last_drag_y = event.y

    def drag_crop(self, event):
        if self.last_drag_x is None or self.last_drag_y is None or self.display_scale <= 0:
            return
        delta_x = (event.x - self.last_drag_x) / self.display_scale
        delta_y = (event.y - self.last_drag_y) / self.display_scale
        self.last_drag_x = event.x
        self.last_drag_y = event.y

        crop = self.active_crop()
        crop["focus_x"] = clamp(crop["focus_x"] + (delta_x / max(self.original_image.width, 1)), 0.0, 1.0)
        crop["focus_y"] = clamp(crop["focus_y"] + (delta_y / max(self.original_image.height, 1)), 0.0, 1.0)
        self.render()

    def handle_mouse_wheel(self, event):
        delta = 0.15 if event.delta > 0 else -0.15
        self.zoom_var.set(safe_float(self.zoom_var.get() + delta, 1.0, 1.0, 6.0))
        self.on_zoom_changed()

    def preview_size(self, preset_name=None):
        preset_name = preset_name or self.active_preset
        box_width, box_height = self.PRESET_META[preset_name]["preview_box"]
        ratio_width, ratio_height = self.active_ratio(preset_name)
        return compute_fit_size(box_width, box_height, ratio_width, ratio_height)

    def compute_crop_box(self, preset_name, target_size):
        crop = self.crop_settings[preset_name]
        source_width, source_height = self.original_image.size
        return compute_focused_crop_box(
            (source_width, source_height),
            target_size,
            focus_x=crop["focus_x"],
            focus_y=crop["focus_y"],
            zoom=crop["zoom"],
        )

    def get_cropped_image(self, preset_name, target_size):
        crop_box = self.compute_crop_box(preset_name, target_size)
        cropped = self.original_image.crop(crop_box)
        return cropped.resize(target_size, Image.LANCZOS)

    def visible_crop_box(self, preset_name):
        crop = self.crop_settings[preset_name]
        preview_box_width, preview_box_height = self.PRESET_META[preset_name]["preview_box"]
        ratio_width, ratio_height = self.active_ratio(preset_name)
        source_width, source_height = self.original_image.size
        return compute_visible_cover_crop_box(
            (source_width, source_height),
            (preview_box_width, preview_box_height),
            (ratio_width, ratio_height),
            focus_x=crop["focus_x"],
            focus_y=crop["focus_y"],
            zoom=crop["zoom"],
        )

    def render(self):
        self.render_editor()
        self.render_preview()
        self.update_status()

    def render_editor(self):
        canvas = self.editor_canvas
        canvas_width = max(canvas.winfo_width(), 100)
        canvas_height = max(canvas.winfo_height(), 100)
        source_width, source_height = self.original_image.size
        scale = min((canvas_width - 24) / source_width, (canvas_height - 24) / source_height)
        scale = max(scale, 0.05)
        display_width = max(1, int(round(source_width * scale)))
        display_height = max(1, int(round(source_height * scale)))
        origin_x = (canvas_width - display_width) // 2
        origin_y = (canvas_height - display_height) // 2

        resized = self.original_image.resize((display_width, display_height), Image.LANCZOS)
        self.editor_photo = ImageTk.PhotoImage(resized)
        self.display_scale = scale
        self.display_origin_x = origin_x
        self.display_origin_y = origin_y
        self.display_width = display_width
        self.display_height = display_height

        canvas.delete("all")
        canvas.create_image(origin_x, origin_y, anchor="nw", image=self.editor_photo)

        left, top, right, bottom = self.visible_crop_box(self.active_preset)
        rect_left = origin_x + left * scale
        rect_top = origin_y + top * scale
        rect_right = origin_x + right * scale
        rect_bottom = origin_y + bottom * scale

        canvas.create_rectangle(origin_x, origin_y, origin_x + display_width, rect_top, fill="#000000", stipple="gray50", outline="")
        canvas.create_rectangle(origin_x, rect_bottom, origin_x + display_width, origin_y + display_height, fill="#000000", stipple="gray50", outline="")
        canvas.create_rectangle(origin_x, rect_top, rect_left, rect_bottom, fill="#000000", stipple="gray50", outline="")
        canvas.create_rectangle(rect_right, rect_top, origin_x + display_width, rect_bottom, fill="#000000", stipple="gray50", outline="")
        canvas.create_rectangle(rect_left, rect_top, rect_right, rect_bottom, outline="#38BDF8", width=2)
        canvas.create_line((rect_left + rect_right) / 2, rect_top, (rect_left + rect_right) / 2, rect_bottom, fill="#38BDF8", dash=(4, 4))
        canvas.create_line(rect_left, (rect_top + rect_bottom) / 2, rect_right, (rect_top + rect_bottom) / 2, fill="#38BDF8", dash=(4, 4))

    def render_preview(self):
        preview_canvas = self.preview_canvas
        preview_box_width, preview_box_height = self.PRESET_META[self.active_preset]["preview_box"]
        ratio_width, ratio_height = self.active_ratio(self.active_preset)
        cover_width, cover_height = compute_cover_size(preview_box_width, preview_box_height, ratio_width, ratio_height)
        preview_image = self.get_cropped_image(self.active_preset, (cover_width, cover_height))
        self.preview_photo = ImageTk.PhotoImage(preview_image)
        preview_canvas.configure(width=preview_box_width, height=preview_box_height)
        preview_canvas.delete("all")
        preview_canvas.create_rectangle(0, 0, preview_box_width, preview_box_height, fill="#020617", outline="")
        crop = self.active_crop()
        focus_x = safe_float(crop["focus_x"], 0.5, 0.0, 1.0)
        focus_y = safe_float(crop["focus_y"], 0.5, 0.0, 1.0)
        overflow_x = max(cover_width - preview_box_width, 0)
        overflow_y = max(cover_height - preview_box_height, 0)
        image_x = -int(round(overflow_x * focus_x))
        image_y = -int(round(overflow_y * focus_y))
        preview_canvas.create_image(image_x, image_y, anchor="nw", image=self.preview_photo)

    def update_status(self):
        crop = self.active_crop()
        left, top, right, bottom = self.visible_crop_box(self.active_preset)
        ratio_width, ratio_height = self.active_ratio()
        ratio_source = "单图覆盖" if self.override_ratio_var.get() else "跟随全局"
        self.status_var.set(
            "\n".join(
                [
                    f"文件: {self.image_path}",
                    f"模式: {self.PRESET_META[self.active_preset]['label']}",
                    f"比例: {ratio_to_text(ratio_width, ratio_height)} ({ratio_source})",
                    f"焦点 X: {crop['focus_x']:.3f}",
                    f"焦点 Y: {crop['focus_y']:.3f}",
                    f"缩放: {crop['zoom']:.2f}x",
                    f"可见区域: left={left}, top={top}, right={right}, bottom={bottom}",
                ]
            )
        )

    def save(self):
        self.result = copy.deepcopy(self.crop_settings)
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()
