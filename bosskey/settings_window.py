import copy
import os
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
import tkinter.font as tkfont

from .constants import DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS, IMAGE_FILE_TYPES, PRIVATE_FONT_FILES
from .utils import import_ad_image, import_ad_images, get_selected_window_summary, normalize_hex_color, normalize_url, parse_color_list, safe_int
from .window_selector import WindowSelectorDialog


class SettingsWindow(tk.Toplevel):
    LAYOUT_LABEL_TO_VALUE = {
        "纯文字广告": "text_only",
        "背景广告图": "background",
        "图文并排卡片": "card",
    }
    LAYOUT_VALUE_TO_LABEL = {value: label for label, value in LAYOUT_LABEL_TO_VALUE.items()}

    COLORS = {
        "app_bg": "#F3F4F6",
        "sidebar": "#0D1117",
        "sidebar_alt": "#111827",
        "sidebar_text": "#9CA3AF",
        "sidebar_active": "#FFFFFF",
        "sidebar_active_bg": "#1F2937",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "border": "#E5E7EB",
        "border_strong": "#CBD5E1",
        "text": "#111827",
        "muted": "#667085",
        "input_bg": "#F8FAFC",
        "primary": "#2563EB",
        "primary_hover": "#1D4ED8",
        "primary_soft": "#DBEAFE",
        "success": "#059669",
        "danger": "#DC2626",
        "warning": "#D97706",
    }

    PAGE_META = {
        "target": ("目标窗口", "选择要隐藏或伪装的应用窗口，并保留可手动微调的匹配条件。"),
        "text": ("广告内容", "配置伪装广告的文字、动效、链接、字体与颜色。"),
        "images": ("广告图片", "管理背景图和图文卡片素材，多张图片会按顺序轮换。"),
        "hotkeys": ("快捷键", "设置全局热键和隐藏时静音行为，热键修改后需要重启生效。"),
    }

    NAV_ITEMS = [
        ("target", "目标窗口", "Window target"),
        ("text", "广告内容", "Ad copy"),
        ("images", "广告图片", "Creative assets"),
        ("hotkeys", "快捷键", "Hotkeys"),
    ]

    def __init__(self, master, app_config, app_instance):
        super().__init__(master)
        self.app_config = copy.deepcopy(app_config)
        self.app = app_instance
        self.title("设置")
        self.geometry("1040x720")
        self.minsize(940, 640)
        self.wm_attributes("-topmost", 1)
        self.configure(bg=self.COLORS["app_bg"])

        self.pages = {}
        self.nav_buttons = {}
        self.active_page = None
        self.layout_segment_buttons = {}
        self.preview_canvas = None
        self.preview_status_var = tk.StringVar()
        self.page_title_var = tk.StringVar()
        self.page_caption_var = tk.StringVar()
        self.target_process_summary_var = tk.StringVar()
        self.target_title_summary_var = tk.StringVar()
        self.target_class_summary_var = tk.StringVar()

        self.init_variables()
        self.configure_style()
        self.build_shell()
        self.bind_live_preview()
        self.show_page("target")
        self.update_target_summary()
        self.update_preview()
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def init_variables(self):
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

    def configure_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Modern.TFrame", background=self.COLORS["app_bg"])
        style.configure("Surface.TFrame", background=self.COLORS["surface"])
        style.configure("Muted.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["muted"], font=("Microsoft YaHei UI", 9))
        style.configure("Title.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 13, "bold"))
        style.configure("Section.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Modern.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 9))
        style.configure(
            "Modern.TEntry",
            fieldbackground=self.COLORS["input_bg"],
            bordercolor=self.COLORS["border_strong"],
            lightcolor=self.COLORS["border"],
            darkcolor=self.COLORS["border"],
            padding=7,
        )
        style.configure(
            "Modern.TCombobox",
            fieldbackground=self.COLORS["input_bg"],
            bordercolor=self.COLORS["border_strong"],
            lightcolor=self.COLORS["border"],
            darkcolor=self.COLORS["border"],
            padding=6,
        )
        style.configure(
            "Modern.TSpinbox",
            fieldbackground=self.COLORS["input_bg"],
            bordercolor=self.COLORS["border_strong"],
            lightcolor=self.COLORS["border"],
            darkcolor=self.COLORS["border"],
            padding=6,
        )
        style.configure("Modern.TCheckbutton", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 9))
        style.configure("Modern.TButton", padding=(13, 8), background="#EEF2F7", foreground=self.COLORS["text"], borderwidth=0, focusthickness=0)
        style.map("Modern.TButton", background=[("active", "#E4EAF2"), ("pressed", "#DDE5EF")])
        style.configure("Primary.TButton", padding=(15, 8), background=self.COLORS["primary"], foreground="#FFFFFF", borderwidth=0, focusthickness=0)
        style.map("Primary.TButton", background=[("active", self.COLORS["primary_hover"])])

    def build_shell(self):
        self.sidebar = tk.Frame(self, bg=self.COLORS["sidebar"], width=218)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        brand.pack(fill="x", padx=18, pady=(22, 20))
        mark = tk.Frame(brand, bg=self.COLORS["primary"], width=30, height=30)
        mark.pack(side="left")
        mark.pack_propagate(False)
        tk.Label(mark, text="BK", bg=self.COLORS["primary"], fg="#FFFFFF", font=("Segoe UI", 9, "bold")).pack(expand=True)
        brand_text = tk.Frame(brand, bg=self.COLORS["sidebar"])
        brand_text.pack(side="left", fill="x", expand=True, padx=(10, 0))
        tk.Label(brand_text, text="摸鱼神器", bg=self.COLORS["sidebar"], fg="#FFFFFF", font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        tk.Label(brand_text, text="Settings", bg=self.COLORS["sidebar"], fg=self.COLORS["sidebar_text"], font=("Segoe UI", 9)).pack(anchor="w", pady=(1, 0))

        nav = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        nav.pack(fill="x", padx=10)
        for key, label, caption in self.NAV_ITEMS:
            item = tk.Frame(nav, bg=self.COLORS["sidebar"], cursor="hand2")
            item.pack(fill="x", pady=3)
            indicator = tk.Frame(item, bg=self.COLORS["sidebar"], width=3, height=42)
            indicator.pack(side="left", fill="y")
            text_area = tk.Frame(item, bg=self.COLORS["sidebar"])
            text_area.pack(side="left", fill="both", expand=True, padx=(12, 8), pady=8)
            title = tk.Label(text_area, text=label, bg=self.COLORS["sidebar"], fg=self.COLORS["sidebar_text"], anchor="w", font=("Microsoft YaHei UI", 10, "bold"))
            title.pack(anchor="w", fill="x")
            subtitle = tk.Label(text_area, text=caption, bg=self.COLORS["sidebar"], fg="#6B7280", anchor="w", font=("Segoe UI", 8))
            subtitle.pack(anchor="w", fill="x", pady=(1, 0))
            widgets = (item, indicator, text_area, title, subtitle)
            for widget in widgets:
                widget.bind("<Button-1>", lambda event, page_key=key: self.show_page(page_key))
            self.nav_buttons[key] = {
                "frame": item,
                "indicator": indicator,
                "text_area": text_area,
                "title": title,
                "subtitle": subtitle,
                "children": widgets,
            }

        footer_note = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        footer_note.pack(side="bottom", fill="x", padx=18, pady=20)
        tk.Label(
            footer_note,
            text="热键、窗口嵌入、音频恢复",
            bg=self.COLORS["sidebar"],
            fg="#6B7280",
            font=("Microsoft YaHei UI", 8),
            wraplength=170,
            justify="left",
        ).pack(anchor="w")

        self.main = tk.Frame(self, bg=self.COLORS["app_bg"])
        self.main.pack(side="left", fill="both", expand=True)

        header = tk.Frame(self.main, bg=self.COLORS["app_bg"])
        header.pack(fill="x", padx=28, pady=(24, 14))
        header_text = tk.Frame(header, bg=self.COLORS["app_bg"])
        header_text.pack(side="left", fill="x", expand=True)
        tk.Label(header_text, textvariable=self.page_title_var, bg=self.COLORS["app_bg"], fg=self.COLORS["text"], font=("Microsoft YaHei UI", 22, "bold")).pack(anchor="w")
        tk.Label(header_text, textvariable=self.page_caption_var, bg=self.COLORS["app_bg"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 10)).pack(anchor="w", pady=(3, 0))

        status = tk.Frame(header, bg=self.COLORS["surface"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        status.pack(side="right", padx=(16, 0), ipady=8, ipadx=12)
        tk.Label(status, text="当前目标", bg=self.COLORS["surface"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 8)).pack(anchor="e")
        tk.Label(status, textvariable=self.target_summary_var, bg=self.COLORS["surface"], fg=self.COLORS["text"], font=("Microsoft YaHei UI", 9, "bold"), wraplength=260, justify="right").pack(anchor="e")

        self.content_host = tk.Frame(self.main, bg=self.COLORS["app_bg"])
        self.content_host.pack(fill="both", expand=True, padx=28, pady=(0, 12))

        self.pages["target"] = self.build_target_page()
        self.pages["text"] = self.build_text_page()
        self.pages["images"] = self.build_image_page()
        self.pages["hotkeys"] = self.build_hotkey_page()

        footer = tk.Frame(self.main, bg=self.COLORS["app_bg"])
        footer.pack(fill="x", padx=28, pady=(0, 20))
        ttk.Button(footer, text="取消", style="Modern.TButton", command=self.destroy).pack(side="right")
        ttk.Button(footer, text="保存配置", style="Modern.TButton", command=self.save_settings).pack(side="right", padx=(0, 10))
        ttk.Button(footer, text="保存并重启", style="Primary.TButton", command=self.save_and_restart).pack(side="right", padx=(0, 10))

    def make_page(self):
        page = tk.Frame(self.content_host, bg=self.COLORS["app_bg"])
        page.grid_columnconfigure(0, weight=1)
        return page

    def make_scroll_page(self):
        page = self.make_page()
        canvas = tk.Canvas(page, bg=self.COLORS["app_bg"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=self.COLORS["app_bg"])
        frame_id = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        scroll_frame.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(frame_id, width=event.width))
        canvas.bind("<MouseWheel>", lambda event: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))
        return page, scroll_frame

    def make_card(self, parent, title, subtitle=""):
        card = tk.Frame(parent, bg=self.COLORS["surface"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=self.COLORS["surface"])
        inner.pack(fill="both", expand=True, padx=20, pady=18)
        ttk.Label(inner, text=title, style="Title.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        if subtitle:
            ttk.Label(inner, text=subtitle, style="Muted.TLabel", wraplength=700).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 14))
            start_row = 2
        else:
            start_row = 1
        inner.grid_columnconfigure(1, weight=1)
        return inner, start_row

    def make_inline_panel(self, parent, row, column, title, value_var, tone="default"):
        colors = {
            "default": ("#F8FAFC", self.COLORS["text"]),
            "blue": ("#EFF6FF", "#1D4ED8"),
            "green": ("#ECFDF5", "#047857"),
            "amber": ("#FFFBEB", "#B45309"),
        }
        bg, fg = colors.get(tone, colors["default"])
        panel = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=self.COLORS["border"])
        panel.grid(row=row, column=column, sticky="ew", padx=(0 if column == 0 else 10, 0), pady=(0, 10), ipadx=12, ipady=10)
        tk.Label(panel, text=title, bg=bg, fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 8)).pack(anchor="w")
        tk.Label(panel, textvariable=value_var, bg=bg, fg=fg, font=("Microsoft YaHei UI", 12, "bold"), wraplength=190, justify="left").pack(anchor="w", pady=(4, 0))
        parent.grid_columnconfigure(column, weight=1)
        return panel

    def build_target_page(self):
        page = self.make_page()
        overview, row = self.make_card(page, "目标概览", "优先使用“选择窗口”获取准确进程、标题、类名和 PID。")
        self.make_inline_panel(overview, row, 0, "进程", self.target_process_summary_var, "blue")
        self.make_inline_panel(overview, row, 1, "窗口标题", self.target_title_summary_var, "default")
        self.make_inline_panel(overview, row, 2, "类名", self.target_class_summary_var, "green")
        row += 1
        ttk.Button(overview, text="选择当前窗口", style="Primary.TButton", command=self.choose_target_window).grid(row=row, column=0, sticky="w", pady=(4, 0))
        ttk.Label(overview, text="选择后仍可手动改下面的匹配条件。", style="Muted.TLabel").grid(row=row, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(4, 0))

        form, row = self.make_card(page, "匹配条件")
        row = self.add_labeled_entry(form, row, "进程名", self.target_var)
        row = self.add_labeled_entry(form, row, "窗口标题", self.target_title_var)
        row = self.add_labeled_entry(form, row, "窗口类名", self.target_class_var)
        self.add_labeled_entry(form, row, "上次选择 PID", self.target_pid_var)
        return page

    def build_text_page(self):
        page, scroll_frame = self.make_scroll_page()
        preview, row = self.make_card(scroll_frame, "广告预览", "这里只显示排版和颜色大致效果，真实伪装窗口仍以运行时窗口尺寸为准。")
        self.preview_canvas = tk.Canvas(preview, height=180, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        self.preview_canvas.grid(row=row, column=0, columnspan=3, sticky="ew")
        self.preview_canvas.bind("<Configure>", lambda event: self.update_preview())
        row += 1
        ttk.Label(preview, textvariable=self.preview_status_var, style="Muted.TLabel").grid(row=row, column=0, columnspan=3, sticky="w", pady=(8, 0))

        content, row = self.make_card(scroll_frame, "广告文案", "标题、跑马灯和礼包文字都可以附带链接。")
        row = self.add_labeled_entry(content, row, "广告标题", self.ad_title_var)
        row = self.add_labeled_entry(content, row, "跑马灯文字", self.ad_text_var)
        row = self.add_labeled_entry(content, row, "礼包文字", self.anim_text_var)
        row = self.add_labeled_entry(content, row, "标题链接", self.title_link_var)
        row = self.add_labeled_entry(content, row, "跑马灯链接", self.marquee_link_var)
        self.add_labeled_entry(content, row, "礼包链接", self.animation_link_var)

        effects, row = self.make_card(scroll_frame, "广告效果", "选择布局并控制跑马灯、彩虹、跳动和角标等广告感元素。")
        ttk.Label(effects, text="广告样式", style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        layout_holder = tk.Frame(effects, bg=self.COLORS["surface"])
        layout_holder.grid(row=row, column=1, columnspan=2, sticky="ew", pady=7)
        self.add_layout_segments(layout_holder)
        row += 1
        row = self.add_check_row(effects, row, "启用跑马灯", self.marquee_enabled_var)
        row = self.add_check_row(effects, row, "显示礼包文字", self.animation_enabled_var)
        row = self.add_check_row(effects, row, "启用彩虹变色", self.rainbow_enabled_var)
        row = self.add_check_row(effects, row, "礼包文字跳动", self.pulse_enabled_var)
        row = self.add_check_row(effects, row, "显示限时角标", self.badge_enabled_var)
        row = self.add_check_row(effects, row, "背景图内显示标题", self.background_title_enabled_var)
        row = self.add_labeled_entry(effects, row, "角标文字", self.badge_text_var)
        row = self.add_labeled_spinbox(effects, row, "跑马灯速度", self.marquee_speed_var, 1, 20)
        row = self.add_labeled_spinbox(effects, row, "背景图高度", self.background_height_var, 80, 260)
        self.add_labeled_spinbox(effects, row, "图片轮换秒数", self.image_rotation_var, 1, 3600)

        typography, row = self.make_card(scroll_frame, "字体与颜色", "每段文字可以独立设置字体、字号和颜色。")
        families = sorted(set([*PRIVATE_FONT_FILES.keys(), *tkfont.families()]))
        row = self.add_labeled_combo(typography, row, "标题字体", self.title_font_family_var, families)
        row = self.add_labeled_combo(typography, row, "跑马灯字体", self.marquee_font_family_var, families)
        row = self.add_labeled_combo(typography, row, "礼包字体", self.animation_font_family_var, families)
        row = self.add_size_row(typography, row)
        row = self.add_color_row(typography, row, "标题栏文字色", self.title_color_var)
        row = self.add_color_row(typography, row, "跑马灯文字色", self.marquee_color_var)
        row = self.add_color_row(typography, row, "礼包默认色", self.animation_color_var)
        row = self.add_color_row(typography, row, "广告背景色", self.ad_background_var)
        row = self.add_color_row(typography, row, "背景图标题色", self.background_title_color_var)
        row = self.add_color_row(typography, row, "卡片标题色", self.card_title_color_var)
        row = self.add_color_row(typography, row, "背景文字描边色", self.text_shadow_color_var)
        self.add_labeled_entry(typography, row, "彩虹颜色列表", self.rainbow_colors_var)
        return page

    def build_image_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "广告图片", "多张图片会按顺序轮换；添加图片后会自动切换到背景广告图模式。")
        card.grid_rowconfigure(row, weight=1)

        list_shell = tk.Frame(card, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        list_shell.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(4, 10))
        list_shell.grid_columnconfigure(0, weight=1)
        list_shell.grid_rowconfigure(0, weight=1)
        self.image_listbox = tk.Listbox(
            list_shell,
            height=15,
            bd=0,
            highlightthickness=0,
            bg=self.COLORS["surface_alt"],
            fg=self.COLORS["text"],
            selectbackground=self.COLORS["primary"],
            selectforeground="#FFFFFF",
            activestyle="none",
            font=("Microsoft YaHei UI", 9),
        )
        self.image_listbox.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        scrollbar = ttk.Scrollbar(list_shell, orient="vertical", command=self.image_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.image_listbox.configure(yscrollcommand=scrollbar.set)
        row += 1

        ttk.Button(card, text="添加图片", style="Primary.TButton", command=self.add_images).grid(row=row, column=0, sticky="w")
        ttk.Button(card, text="删除", style="Modern.TButton", command=self.remove_selected_image).grid(row=row, column=1, sticky="w", padx=(10, 0))
        move_frame = tk.Frame(card, bg=self.COLORS["surface"])
        move_frame.grid(row=row, column=2, sticky="e")
        ttk.Button(move_frame, text="上移", style="Modern.TButton", command=lambda: self.move_selected_image(-1)).pack(side="left")
        ttk.Button(move_frame, text="下移", style="Modern.TButton", command=lambda: self.move_selected_image(1)).pack(side="left", padx=(8, 0))
        self.refresh_image_list()
        return page

    def build_hotkey_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "快捷键", "支持 F1-F24 或单个字母；修改后需要重启程序才能重新注册全局热键。")
        row = self.add_hotkey_row(card, row, "伪装/恢复键", self.d_ctrl, self.d_alt, self.d_shift, self.d_char)
        row = self.add_hotkey_row(card, row, "老板键", self.b_ctrl, self.b_alt, self.b_shift, self.b_char)
        self.add_check_row(card, row, "老板键隐藏时自动静音", self.auto_mute_var)
        return page

    def show_page(self, page_key):
        if self.active_page:
            self.pages[self.active_page].pack_forget()
        self.active_page = page_key
        title, caption = self.PAGE_META[page_key]
        self.page_title_var.set(title)
        self.page_caption_var.set(caption)
        self.pages[page_key].pack(fill="both", expand=True)
        self.update_nav_state(page_key)

    def update_nav_state(self, active_key):
        for key, widgets in self.nav_buttons.items():
            active = key == active_key
            bg = self.COLORS["sidebar_active_bg"] if active else self.COLORS["sidebar"]
            indicator_bg = self.COLORS["primary"] if active else self.COLORS["sidebar"]
            title_fg = self.COLORS["sidebar_active"] if active else self.COLORS["sidebar_text"]
            subtitle_fg = "#A7B0C0" if active else "#6B7280"
            widgets["frame"].configure(bg=bg)
            widgets["indicator"].configure(bg=indicator_bg)
            widgets["text_area"].configure(bg=bg)
            widgets["title"].configure(bg=bg, fg=title_fg)
            widgets["subtitle"].configure(bg=bg, fg=subtitle_fg)

    def add_labeled_entry(self, parent, row, label, variable):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        ttk.Entry(parent, textvariable=variable, style="Modern.TEntry").grid(row=row, column=1, columnspan=2, sticky="ew", pady=7)
        return row + 1

    def add_labeled_combo(self, parent, row, label, variable, values):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", style="Modern.TCombobox").grid(row=row, column=1, columnspan=2, sticky="ew", pady=7)
        return row + 1

    def add_labeled_spinbox(self, parent, row, label, variable, minimum, maximum):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        ttk.Spinbox(parent, from_=minimum, to=maximum, width=10, textvariable=variable, style="Modern.TSpinbox").grid(row=row, column=1, sticky="w", pady=7)
        return row + 1

    def add_check_row(self, parent, row, label, variable):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        check_frame = tk.Frame(parent, bg=self.COLORS["surface"])
        check_frame.grid(row=row, column=1, sticky="w", pady=7)
        ttk.Checkbutton(check_frame, variable=variable, style="Modern.TCheckbutton").pack(side="left")
        state_text = tk.Label(check_frame, text="", bg=self.COLORS["surface"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 8))
        state_text.pack(side="left", padx=(6, 0))

        def refresh_state(*_):
            state_text.configure(text="开启" if variable.get() else "关闭", fg=self.COLORS["success"] if variable.get() else self.COLORS["muted"])

        variable.trace_add("write", refresh_state)
        refresh_state()
        return row + 1

    def add_size_row(self, parent, row):
        ttk.Label(parent, text="字号", style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, sticky="w", pady=7)
        for label, variable in [("标题", self.title_size_var), ("跑马灯", self.marquee_size_var), ("礼包", self.animation_size_var)]:
            ttk.Label(holder, text=label, style="Modern.TLabel").pack(side="left", padx=(0, 5))
            ttk.Spinbox(holder, from_=8, to=72, width=6, textvariable=variable, style="Modern.TSpinbox").pack(side="left", padx=(0, 14))
        return row + 1

    def add_color_row(self, parent, row, label, variable):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, columnspan=2, sticky="w", pady=7)
        swatch = tk.Label(holder, width=3, bg=normalize_hex_color(variable.get(), "#FFFFFF"), relief="solid", bd=1)
        swatch.pack(side="left", padx=(0, 8), ipady=7)
        ttk.Entry(holder, textvariable=variable, width=14, style="Modern.TEntry").pack(side="left")
        ttk.Button(holder, text="选择", style="Modern.TButton", command=lambda: self.choose_color(variable, swatch)).pack(side="left", padx=(8, 0))

        def refresh_swatch(*_):
            swatch.configure(bg=normalize_hex_color(variable.get(), "#FFFFFF"))

        variable.trace_add("write", refresh_swatch)
        return row + 1

    def add_hotkey_row(self, parent, row, label, ctrl_var, alt_var, shift_var, char_var):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=10)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, sticky="w", pady=10)
        for text, var in [("Ctrl", ctrl_var), ("Alt", alt_var), ("Shift", shift_var)]:
            ttk.Checkbutton(holder, text=text, variable=var, style="Modern.TCheckbutton").pack(side="left", padx=(0, 12))
        ttk.Entry(holder, textvariable=char_var, width=10, style="Modern.TEntry").pack(side="left")
        return row + 1

    def add_layout_segments(self, parent):
        for label in self.LAYOUT_LABEL_TO_VALUE:
            button = tk.Button(
                parent,
                text=label,
                relief="flat",
                bd=0,
                padx=14,
                pady=8,
                cursor="hand2",
                font=("Microsoft YaHei UI", 9, "bold"),
                command=lambda value=label: self.set_layout_mode(value),
            )
            button.pack(side="left", padx=(0, 8))
            self.layout_segment_buttons[label] = button
        self.update_layout_segments()

    def set_layout_mode(self, label):
        self.layout_var.set(label)
        self.update_layout_segments()
        self.update_preview()

    def update_layout_segments(self, *_):
        current = self.layout_var.get()
        for label, button in self.layout_segment_buttons.items():
            active = label == current
            button.configure(
                bg=self.COLORS["primary"] if active else self.COLORS["surface_alt"],
                fg="#FFFFFF" if active else self.COLORS["text"],
                activebackground=self.COLORS["primary_hover"] if active else "#EEF2F7",
                activeforeground="#FFFFFF" if active else self.COLORS["text"],
            )

    def choose_color(self, variable, swatch=None):
        color = colorchooser.askcolor(color=variable.get(), parent=self)[1]
        if color:
            variable.set(color.upper())
            if swatch:
                swatch.configure(bg=color.upper())
            self.update_preview()

    def bind_live_preview(self):
        variables = [
            self.ad_title_var,
            self.ad_text_var,
            self.anim_text_var,
            self.layout_var,
            self.marquee_enabled_var,
            self.animation_enabled_var,
            self.rainbow_enabled_var,
            self.pulse_enabled_var,
            self.badge_enabled_var,
            self.background_title_enabled_var,
            self.badge_text_var,
            self.title_color_var,
            self.marquee_color_var,
            self.animation_color_var,
            self.ad_background_var,
            self.background_title_color_var,
            self.card_title_color_var,
            self.text_shadow_color_var,
            self.rainbow_colors_var,
        ]
        for variable in variables:
            variable.trace_add("write", lambda *_: self.after_idle(self.update_preview))
        self.layout_var.trace_add("write", self.update_layout_segments)

    def update_preview(self):
        if not self.preview_canvas:
            return
        canvas = self.preview_canvas
        width = max(canvas.winfo_width(), 620)
        height = max(canvas.winfo_height(), 170)
        canvas.delete("all")
        bg = normalize_hex_color(self.ad_background_var.get(), "#FFFFFF")
        title_color = normalize_hex_color(self.title_color_var.get(), "#FFFFFF")
        marquee_color = normalize_hex_color(self.marquee_color_var.get(), "#FFEB3B")
        animation_color = normalize_hex_color(self.animation_color_var.get(), "#FF2A2A")
        background_title_color = normalize_hex_color(self.background_title_color_var.get(), "#FFFFFF")
        card_title_color = normalize_hex_color(self.card_title_color_var.get(), "#1F2937")
        title = self.ad_title_var.get() or "游戏广告"
        marquee = self.ad_text_var.get() or "开局一条鲲，升级全靠吞！"
        animation = self.anim_text_var.get() or "点击领取新手大礼包"
        layout_value = self.LAYOUT_LABEL_TO_VALUE.get(self.layout_var.get(), "text_only")

        canvas.create_rectangle(0, 0, width, height, fill=self.COLORS["surface_alt"], outline="")
        x1, y1, x2, y2 = 18, 18, width - 18, height - 18

        if layout_value == "background":
            canvas.create_rectangle(x1, y1, x2, y2, fill="#111827", outline=self.COLORS["border"])
            canvas.create_rectangle(x1, y1, x2, y2, fill="#1F2937", stipple="gray25", outline="")
            canvas.create_text(x1 + 18, y1 + 26, text=title, fill=background_title_color, anchor="w", font=("Microsoft YaHei UI", 15, "bold"))
            if self.marquee_enabled_var.get():
                canvas.create_text(x1 + 18, y1 + 72, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 17, "bold"))
            if self.animation_enabled_var.get():
                color = parse_color_list(self.rainbow_colors_var.get(), DEFAULT_RAINBOW_COLORS)[0] if self.rainbow_enabled_var.get() else animation_color
                canvas.create_text((x1 + x2) // 2, y2 - 34, text=animation, fill=color, anchor="center", font=("Microsoft YaHei UI", 16, "bold"))
        elif layout_value == "card":
            canvas.create_rectangle(x1, y1, x2, y2, fill="#FFFFFF", outline=self.COLORS["border"])
            image_left = x2 - 210
            canvas.create_rectangle(image_left, y1 + 12, x2 - 12, y2 - 12, fill="#E5E7EB", outline="")
            canvas.create_text((image_left + x2 - 12) // 2, (y1 + y2) // 2, text=f"{len(self.image_paths)} 张图片", fill=self.COLORS["muted"], font=("Microsoft YaHei UI", 11, "bold"))
            canvas.create_text(x1 + 18, y1 + 32, text=title, fill=card_title_color, anchor="w", font=("Microsoft YaHei UI", 15, "bold"))
            if self.marquee_enabled_var.get():
                canvas.create_text(x1 + 18, y1 + 76, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 14, "bold"))
            if self.animation_enabled_var.get():
                canvas.create_text(x1 + 18, y2 - 32, text=animation, fill=animation_color, anchor="w", font=("Microsoft YaHei UI", 13, "bold"))
        else:
            canvas.create_rectangle(x1, y1, x2, y2, fill=bg, outline=self.COLORS["border"])
            canvas.create_rectangle(x1, y1, x2, y1 + 36, fill=self.COLORS["primary"], outline="")
            canvas.create_text(x1 + 16, y1 + 18, text=title, fill=title_color, anchor="w", font=("Microsoft YaHei UI", 12, "bold"))
            if self.marquee_enabled_var.get():
                canvas.create_text(x1 + 18, y1 + 76, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 16, "bold"))
            if self.animation_enabled_var.get():
                canvas.create_text((x1 + x2) // 2, y2 - 38, text=animation, fill=animation_color, anchor="center", font=("Microsoft YaHei UI", 15, "bold"))

        if self.badge_enabled_var.get():
            badge = self.badge_text_var.get().strip() or "限时福利"
            canvas.create_rectangle(x2 - 104, y1 + 14, x2 - 18, y1 + 42, fill=self.COLORS["danger"], outline="")
            canvas.create_text(x2 - 61, y1 + 28, text=badge[:8], fill="#FFFFFF", font=("Microsoft YaHei UI", 9, "bold"))

        self.preview_status_var.set(
            f"布局: {self.layout_var.get()} · 图片: {len(self.image_paths)} 张 · 跑马灯: {'开启' if self.marquee_enabled_var.get() else '关闭'}"
        )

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
        process = self.target_var.get().strip()
        title = self.target_title_var.get().strip()
        class_name = self.target_class_var.get().strip()
        self.target_summary_var.set(get_selected_window_summary(process, title, class_name))
        self.target_process_summary_var.set(process or "未选择")
        self.target_title_summary_var.set(title or "不限标题")
        self.target_class_summary_var.set(class_name or "不限类名")

    def refresh_image_list(self):
        self.image_listbox.delete(0, tk.END)
        for index, path in enumerate(self.image_paths, start=1):
            self.image_listbox.insert(tk.END, f"{index:02d}. {path}")
        self.update_preview()

    def add_images(self):
        selected_paths = filedialog.askopenfilenames(parent=self, title="选择广告图片", filetypes=IMAGE_FILE_TYPES)
        for path in selected_paths:
            imported_path = import_ad_image(path)
            if imported_path and imported_path not in self.image_paths:
                self.image_paths.append(imported_path)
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
        self.image_paths = import_ad_images(self.image_paths)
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
        messagebox.showinfo("成功", "设置已保存，程序将重启以应用新设置。", parent=self)
        self.app.restart_app()
