import copy
import os
import tkinter as tk
from tkinter import filedialog, colorchooser, messagebox, ttk
import tkinter.font as tkfont

from .constants import DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS, IMAGE_FILE_TYPES, PRIVATE_FONT_FILES
from .utils import get_selected_window_summary, normalize_hex_color, normalize_url, parse_color_list, safe_int
from .window_selector import WindowSelectorDialog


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
