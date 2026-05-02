import copy
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk

from .config import apply_profile_snapshot, build_runtime_config
from .constants import CONFIG_FILE, DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS, IMAGE_FILE_TYPES, LOG_FILE, PRIVATE_FONT_FILES
from .image_cropper import ImageCropDialog
from .models import (
    AdDisplayConfig,
    AdEnhancementConfig,
    AdLinksConfig,
    AspectRatioConfig,
    AppConfig,
    BackgroundElementPositionsConfig,
    ElementPositionConfig,
    EnhancementBlockStyleConfig,
    EnhancementStyleConfig,
    HotkeyConfig,
    ImageCropConfig,
    ImageCropPresetConfig,
    ProfileEntry,
    ProfilesConfig,
    TargetWindowConfig,
    TemplateLibraryConfig,
    TextStyleConfig,
)
from .templates import list_template_presets
from .utils import (
    clamp,
    compute_cover_size,
    compute_fit_size,
    get_selected_window_summary,
    import_ad_image,
    normalize_asset_key,
    normalize_hex_color,
    normalize_url,
    parse_color_list,
    ratio_to_text,
    resolve_asset_path,
    safe_float,
    safe_int,
)
from .window_selector import WindowSelectorDialog


class SettingsWindow(tk.Toplevel):
    RATIO_PRESETS = (
        ("24:5", 24, 5),
        ("21:9", 21, 9),
        ("16:9", 16, 9),
        ("4:3", 4, 3),
        ("1:1", 1, 1),
    )
    LAYOUT_LABEL_TO_VALUE = {
        "纯文字": "text_only",
        "背景广告图": "background",
        "图文卡片": "card",
    }
    LAYOUT_VALUE_TO_LABEL = {value: label for label, value in LAYOUT_LABEL_TO_VALUE.items()}
    STATUS_LABELS = {"ok": "正常", "warn": "警告", "error": "错误", "info": "信息"}

    COLORS = {
        "app_bg": "#F3F4F6",
        "sidebar": "#0D1117",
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
        "success": "#059669",
        "danger": "#DC2626",
        "warning": "#D97706",
    }

    PAGE_META = {
        "target": ("目标窗口", "选择要隐藏或嵌入的应用窗口，也可以继续微调匹配条件。"),
        "text": ("广告内容", "编辑文案、超链接、字体、颜色、布局效果和增强组件。"),
        "images": ("图片素材", "管理广告图片、显示顺序，以及不同布局下的裁剪重点。"),
        "templates": ("模板叠加", "套用内置广告风格，并分别控制哪些部分参与叠加。"),
        "profiles": ("配置档案", "保存完整配置快照，便于在不同场景间快速切换。"),
        "hotkeys": ("热键设置", "配置全局热键和音频行为。热键修改保存后仍需重启生效。"),
        "diagnostics": ("诊断", "检查窗口匹配、素材、字体、音频、热键和运行环境。"),
    }

    NAV_ITEMS = [
        ("target", "目标窗口", "窗口选择"),
        ("text", "广告内容", "文案与样式"),
        ("images", "图片素材", "广告图片"),
        ("templates", "模板叠加", "预设风格"),
        ("profiles", "配置档案", "配置快照"),
        ("hotkeys", "热键设置", "全局快捷键"),
        ("diagnostics", "诊断", "运行时检查"),
    ]

    def __init__(self, master, app_config, app_instance):
        super().__init__(master)
        self.app = app_instance
        self.app_config = copy.deepcopy(app_config)
        self.template_presets = list_template_presets()
        self.template_map = {preset.template_id: preset for preset in self.template_presets}
        self.template_display_to_id = {preset.name: preset.template_id for preset in self.template_presets}
        self.template_id_to_display = {preset.template_id: preset.name for preset in self.template_presets}

        self.pages = {}
        self.nav_buttons = {}
        self.layout_segment_buttons = {}
        self.active_page = None
        self.preview_canvas = None
        self.preview_status_var = tk.StringVar(value="预览待更新")
        self.page_title_var = tk.StringVar()
        self.page_caption_var = tk.StringVar()
        self.target_summary_var = tk.StringVar()
        self.target_process_summary_var = tk.StringVar()
        self.target_title_summary_var = tk.StringVar()
        self.target_class_summary_var = tk.StringVar()
        self.template_description_var = tk.StringVar()
        self.profile_status_var = tk.StringVar()
        self.diagnostic_summary_var = tk.StringVar(value="尚未运行")
        self.diagnostic_tree = None
        self.diagnostic_details = None
        self.diagnostic_items = {}
        self.diagnostic_results = []
        self.diagnostics_loaded = False
        self.image_listbox = None
        self.profile_listbox = None
        self.preview_background_bounds = None
        self.preview_drag_element = None
        self.preview_drag_origin = None
        self.preview_element_refs = {}
        self.preview_element_boxes = {}

        self.title("设置")
        self.geometry("1140x780")
        self.minsize(980, 680)
        self.wm_attributes("-topmost", 1)
        self.configure(bg=self.COLORS["app_bg"])

        self.init_variables()
        self.configure_style()
        self.build_shell()
        self.bind_live_preview()
        self.apply_config_to_form(self.app_config)
        self.show_page("target")
        self.protocol("WM_DELETE_WINDOW", self.destroy)

    def init_variables(self):
        target = self.app_config.target
        display = self.app_config.ad_display
        text_style = self.app_config.text_style
        enhancements = self.app_config.ad_enhancements
        enhancement_style = self.app_config.enhancement_style
        template_cfg = self.app_config.template_library
        profiles_cfg = self.app_config.profiles

        self.target_var = tk.StringVar(value=target.process_name)
        self.target_title_var = tk.StringVar(value=target.window_title)
        self.target_class_var = tk.StringVar(value=target.window_class)
        self.target_pid_var = tk.StringVar(value=str(target.pid or ""))

        self.ad_title_var = tk.StringVar(value=self.app_config.ad_title)
        self.ad_text_var = tk.StringVar(value=self.app_config.ad_text)
        self.anim_text_var = tk.StringVar(value=self.app_config.animation_text)
        self.title_link_var = tk.StringVar(value=self.app_config.ad_links.title)
        self.marquee_link_var = tk.StringVar(value=self.app_config.ad_links.marquee)
        self.animation_link_var = tk.StringVar(value=self.app_config.ad_links.animation)
        self.cta_link_var = tk.StringVar(value=getattr(self.app_config.ad_links, "cta", ""))

        self.layout_var = tk.StringVar(value=self.LAYOUT_VALUE_TO_LABEL.get(display.layout_mode, "背景广告图"))
        self.marquee_enabled_var = tk.BooleanVar(value=display.marquee_enabled)
        self.animation_enabled_var = tk.BooleanVar(value=display.animation_enabled)
        self.rainbow_enabled_var = tk.BooleanVar(value=display.rainbow_enabled)
        self.pulse_enabled_var = tk.BooleanVar(value=display.pulse_enabled)
        self.badge_enabled_var = tk.BooleanVar(value=display.badge_enabled)
        self.background_title_enabled_var = tk.BooleanVar(value=display.background_title_enabled)
        self.badge_text_var = tk.StringVar(value=display.badge_text)
        self.marquee_speed_var = tk.StringVar(value=str(display.marquee_speed))
        self.background_height_var = tk.StringVar(value=str(display.background_height))
        self.image_rotation_var = tk.StringVar(value=str(display.image_rotation_seconds))
        self.background_ratio_width_var = tk.StringVar(value=str(display.background_image_ratio.width))
        self.background_ratio_height_var = tk.StringVar(value=str(display.background_image_ratio.height))
        self.card_ratio_width_var = tk.StringVar(value=str(display.card_image_ratio.width))
        self.card_ratio_height_var = tk.StringVar(value=str(display.card_image_ratio.height))
        self.border_flash_enabled_var = tk.BooleanVar(value=display.border_flash_enabled)
        self.border_flash_width_var = tk.StringVar(value=str(display.border_flash_width))
        self.border_flash_interval_var = tk.StringVar(value=str(display.border_flash_interval_ms))
        self.border_flash_colors_var = tk.StringVar(value=", ".join(parse_color_list(display.border_flash_colors, DEFAULT_RAINBOW_COLORS)))

        self.enhancements_enabled_var = tk.BooleanVar(value=enhancements.enabled)
        self.ad_tag_enabled_var = tk.BooleanVar(value=enhancements.ad_tag_enabled)
        self.ad_tag_text_var = tk.StringVar(value=enhancements.ad_tag_text)
        self.countdown_enabled_var = tk.BooleanVar(value=enhancements.countdown_enabled)
        self.countdown_prefix_var = tk.StringVar(value=enhancements.countdown_prefix)
        self.countdown_minutes_var = tk.StringVar(value=str(enhancements.countdown_minutes))
        self.progress_enabled_var = tk.BooleanVar(value=enhancements.progress_enabled)
        self.progress_text_var = tk.StringVar(value=enhancements.progress_text)
        self.progress_value_var = tk.StringVar(value=str(enhancements.progress_value))
        self.cta_enabled_var = tk.BooleanVar(value=enhancements.cta_enabled)
        self.cta_text_var = tk.StringVar(value=enhancements.cta_text)
        self.disclaimer_enabled_var = tk.BooleanVar(value=enhancements.disclaimer_enabled)
        self.disclaimer_text_var = tk.StringVar(value=enhancements.disclaimer_text)
        self.ad_tag_font_size_var = tk.StringVar(value=str(enhancement_style.ad_tag.font_size))
        self.ad_tag_height_var = tk.StringVar(value=str(enhancement_style.ad_tag.block_height))
        self.countdown_font_size_var = tk.StringVar(value=str(enhancement_style.countdown.font_size))
        self.countdown_height_var = tk.StringVar(value=str(enhancement_style.countdown.block_height))
        self.progress_font_size_var = tk.StringVar(value=str(enhancement_style.progress.font_size))
        self.progress_height_var = tk.StringVar(value=str(enhancement_style.progress.block_height))
        self.disclaimer_font_size_var = tk.StringVar(value=str(enhancement_style.disclaimer.font_size))
        self.disclaimer_height_var = tk.StringVar(value=str(enhancement_style.disclaimer.block_height))
        self.cta_font_size_var = tk.StringVar(value=str(enhancement_style.cta.font_size))
        self.cta_height_var = tk.StringVar(value=str(enhancement_style.cta.block_height))

        base_font_family = text_style.font_family or DEFAULT_AD_FONT
        self.title_font_family_var = tk.StringVar(value=text_style.title_font_family or base_font_family)
        self.marquee_font_family_var = tk.StringVar(value=text_style.marquee_font_family or base_font_family)
        self.animation_font_family_var = tk.StringVar(value=text_style.animation_font_family or base_font_family)
        self.title_size_var = tk.StringVar(value=str(text_style.title_size))
        self.marquee_size_var = tk.StringVar(value=str(text_style.marquee_size))
        self.animation_size_var = tk.StringVar(value=str(text_style.animation_size))
        self.title_color_var = tk.StringVar(value=text_style.title_color)
        self.marquee_color_var = tk.StringVar(value=text_style.marquee_color)
        self.animation_color_var = tk.StringVar(value=text_style.animation_color)
        self.ad_background_var = tk.StringVar(value=text_style.ad_background)
        self.background_title_color_var = tk.StringVar(value=text_style.background_title_color)
        self.card_title_color_var = tk.StringVar(value=text_style.card_title_color)
        self.text_shadow_color_var = tk.StringVar(value=text_style.text_shadow_color)
        self.rainbow_colors_var = tk.StringVar(value=", ".join(parse_color_list(text_style.rainbow_colors, DEFAULT_RAINBOW_COLORS)))

        self.image_paths = list(self.app_config.ad_images)
        self.image_crop_settings = {
            normalize_asset_key(path): {
                "background": {
                    "focus_x": crop.background.focus_x,
                    "focus_y": crop.background.focus_y,
                    "zoom": crop.background.zoom,
                    "ratio_width": crop.background.ratio_width,
                    "ratio_height": crop.background.ratio_height,
                },
                "card": {
                    "focus_x": crop.card.focus_x,
                    "focus_y": crop.card.focus_y,
                    "zoom": crop.card.zoom,
                    "ratio_width": crop.card.ratio_width,
                    "ratio_height": crop.card.ratio_height,
                },
            }
            for path, crop in self.app_config.ad_image_crops.items()
        }

        self.template_enabled_var = tk.BooleanVar(value=template_cfg.enabled)
        self.template_id_var = tk.StringVar(
            value=self.template_id_to_display.get(template_cfg.template_id, self.template_presets[0].name)
        )
        self.template_apply_text_var = tk.BooleanVar(value=template_cfg.apply_text)
        self.template_apply_style_var = tk.BooleanVar(value=template_cfg.apply_style)
        self.template_apply_layout_var = tk.BooleanVar(value=template_cfg.apply_layout)
        self.template_apply_images_var = tk.BooleanVar(value=template_cfg.apply_images)
        self.template_apply_enhancements_var = tk.BooleanVar(value=template_cfg.apply_enhancements)

        self.profiles_enabled_var = tk.BooleanVar(value=profiles_cfg.enabled)
        self.active_profile_var = tk.StringVar(value=profiles_cfg.active_profile)
        self.profile_name_var = tk.StringVar(value=profiles_cfg.active_profile)
        self.profile_store = {
            name: ProfileEntry(name=entry.name, payload=copy.deepcopy(entry.payload))
            for name, entry in profiles_cfg.items.items()
        }
        self.background_element_positions = self.clone_background_positions(display.background_element_positions)

        self.d_ctrl = tk.BooleanVar(value=self.app_config.disguise_hotkey.ctrl)
        self.d_alt = tk.BooleanVar(value=self.app_config.disguise_hotkey.alt)
        self.d_shift = tk.BooleanVar(value=self.app_config.disguise_hotkey.shift)
        self.d_char = tk.StringVar(value=self.app_config.disguise_hotkey.char)
        self.b_ctrl = tk.BooleanVar(value=self.app_config.boss_key.ctrl)
        self.b_alt = tk.BooleanVar(value=self.app_config.boss_key.alt)
        self.b_shift = tk.BooleanVar(value=self.app_config.boss_key.shift)
        self.b_char = tk.StringVar(value=self.app_config.boss_key.char)
        self.auto_mute_var = tk.BooleanVar(value=self.app_config.auto_mute_on_hide)

    def configure_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Modern.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 9))
        style.configure("Muted.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["muted"], font=("Microsoft YaHei UI", 9))
        style.configure("Title.TLabel", background=self.COLORS["surface"], foreground=self.COLORS["text"], font=("Microsoft YaHei UI", 13, "bold"))
        style.configure("Modern.TEntry", fieldbackground=self.COLORS["input_bg"], padding=7)
        style.configure("Modern.TCombobox", fieldbackground=self.COLORS["input_bg"], padding=6)
        style.configure("Modern.TSpinbox", fieldbackground=self.COLORS["input_bg"], padding=6)
        style.configure("Modern.TCheckbutton", background=self.COLORS["surface"], foreground=self.COLORS["text"])
        style.configure("Modern.TButton", padding=(12, 8), background="#EEF2F7", foreground=self.COLORS["text"], borderwidth=0)
        style.map("Modern.TButton", background=[("active", "#E4EAF2")])
        style.configure("Primary.TButton", padding=(14, 8), background=self.COLORS["primary"], foreground="#FFFFFF", borderwidth=0)
        style.map("Primary.TButton", background=[("active", self.COLORS["primary_hover"])])

    def build_shell(self):
        self.sidebar = tk.Frame(self, bg=self.COLORS["sidebar"], width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        brand = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        brand.pack(fill="x", padx=18, pady=(22, 20))
        mark = tk.Frame(brand, bg=self.COLORS["primary"], width=30, height=30)
        mark.pack(side="left")
        mark.pack_propagate(False)
        tk.Label(mark, text="BK", bg=self.COLORS["primary"], fg="#FFFFFF", font=("Segoe UI", 9, "bold")).pack(expand=True)
        text_wrap = tk.Frame(brand, bg=self.COLORS["sidebar"])
        text_wrap.pack(side="left", fill="x", expand=True, padx=(10, 0))
        tk.Label(text_wrap, text="摸鱼神器", bg=self.COLORS["sidebar"], fg="#FFFFFF", font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        tk.Label(text_wrap, text="配置中心", bg=self.COLORS["sidebar"], fg=self.COLORS["sidebar_text"], font=("Segoe UI", 9)).pack(anchor="w")

        nav = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        nav.pack(fill="x", padx=10)
        for key, label, caption in self.NAV_ITEMS:
            item = tk.Frame(nav, bg=self.COLORS["sidebar"], cursor="hand2")
            item.pack(fill="x", pady=3)
            indicator = tk.Frame(item, bg=self.COLORS["sidebar"], width=3, height=42)
            indicator.pack(side="left", fill="y")
            body = tk.Frame(item, bg=self.COLORS["sidebar"])
            body.pack(side="left", fill="both", expand=True, padx=(12, 8), pady=8)
            title = tk.Label(body, text=label, bg=self.COLORS["sidebar"], fg=self.COLORS["sidebar_text"], anchor="w", font=("Microsoft YaHei UI", 10, "bold"))
            title.pack(anchor="w", fill="x")
            subtitle = tk.Label(body, text=caption, bg=self.COLORS["sidebar"], fg="#6B7280", anchor="w", font=("Segoe UI", 8))
            subtitle.pack(anchor="w", fill="x")
            for widget in (item, indicator, body, title, subtitle):
                widget.bind("<Button-1>", lambda event, page_key=key: self.show_page(page_key))
            self.nav_buttons[key] = {"frame": item, "indicator": indicator, "body": body, "title": title, "subtitle": subtitle}

        footer_note = tk.Frame(self.sidebar, bg=self.COLORS["sidebar"])
        footer_note.pack(side="bottom", fill="x", padx=18, pady=20)
        tk.Label(
            footer_note,
            text="配置档案、模板叠加、诊断检查、\n窗口伪装与广告预览。",
            bg=self.COLORS["sidebar"],
            fg="#6B7280",
            font=("Microsoft YaHei UI", 8),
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
        tk.Label(status, textvariable=self.target_summary_var, bg=self.COLORS["surface"], fg=self.COLORS["text"], font=("Microsoft YaHei UI", 9, "bold"), wraplength=280, justify="right").pack(anchor="e")

        self.content_host = tk.Frame(self.main, bg=self.COLORS["app_bg"])
        self.content_host.pack(fill="both", expand=True, padx=28, pady=(0, 12))

        self.pages["target"] = self.build_target_page()
        self.pages["text"] = self.build_text_page()
        self.pages["images"] = self.build_image_page()
        self.pages["templates"] = self.build_template_page()
        self.pages["profiles"] = self.build_profile_page()
        self.pages["hotkeys"] = self.build_hotkey_page()
        self.pages["diagnostics"] = self.build_diagnostics_page()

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
        inner = tk.Frame(canvas, bg=self.COLORS["app_bg"])
        frame_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        inner.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(frame_id, width=event.width))
        canvas.bind("<MouseWheel>", lambda event: canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))
        return page, inner

    def make_card(self, parent, title, subtitle=""):
        card = tk.Frame(parent, bg=self.COLORS["surface"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=self.COLORS["surface"])
        inner.pack(fill="both", expand=True, padx=20, pady=18)
        ttk.Label(inner, text=title, style="Title.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        if subtitle:
            ttk.Label(inner, text=subtitle, style="Muted.TLabel", wraplength=760).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 14))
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
        overview, row = self.make_card(page, "目标摘要", "优先使用窗口选择器采集可靠的进程名、类名、标题和 PID。")
        self.make_inline_panel(overview, row, 0, "进程", self.target_process_summary_var, "blue")
        self.make_inline_panel(overview, row, 1, "标题", self.target_title_summary_var, "default")
        self.make_inline_panel(overview, row, 2, "类名", self.target_class_summary_var, "green")
        row += 1
        ttk.Button(overview, text="选择当前窗口", style="Primary.TButton", command=self.choose_target_window).grid(row=row, column=0, sticky="w", pady=(4, 0))
        ttk.Label(overview, text="选择窗口后，下面的匹配字段仍可继续手动微调。", style="Muted.TLabel").grid(row=row, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(4, 0))

        form, row = self.make_card(page, "匹配条件")
        row = self.add_labeled_entry(form, row, "进程名", self.target_var)
        row = self.add_labeled_entry(form, row, "窗口标题", self.target_title_var)
        row = self.add_labeled_entry(form, row, "窗口类名", self.target_class_var)
        self.add_labeled_entry(form, row, "上次选中的 PID", self.target_pid_var)
        return page

    def build_text_page(self):
        page, inner = self.make_scroll_page()

        preview, row = self.make_card(inner, "广告预览", "这里展示当前生效配置的预览结果，包含模板叠加效果。")
        self.preview_canvas = tk.Canvas(preview, height=220, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        self.preview_canvas.grid(row=row, column=0, columnspan=3, sticky="ew")
        self.preview_canvas.bind("<Configure>", lambda event: self.update_preview())
        self.preview_canvas.bind("<ButtonPress-1>", self.on_preview_press)
        self.preview_canvas.bind("<B1-Motion>", self.on_preview_drag)
        self.preview_canvas.bind("<ButtonRelease-1>", self.on_preview_release)
        row += 1
        ttk.Label(preview, textvariable=self.preview_status_var, style="Muted.TLabel").grid(row=row, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(preview, text="重置背景元素位置", style="Modern.TButton", command=self.reset_background_element_positions).grid(row=row, column=2, sticky="e", pady=(8, 0))

        content, row = self.make_card(inner, "文案与链接", "标题、跑马灯、礼包文字和 CTA 按钮都可以分别绑定超链接。")
        row = self.add_labeled_entry(content, row, "标题", self.ad_title_var)
        row = self.add_labeled_entry(content, row, "跑马灯文字", self.ad_text_var)
        row = self.add_labeled_entry(content, row, "闪烁文字", self.anim_text_var)
        row = self.add_labeled_entry(content, row, "标题链接", self.title_link_var)
        row = self.add_labeled_entry(content, row, "跑马灯链接", self.marquee_link_var)
        row = self.add_labeled_entry(content, row, "闪烁文字链接", self.animation_link_var)
        self.add_labeled_entry(content, row, "按钮链接", self.cta_link_var)

        effects, row = self.make_card(inner, "布局与动效", "这些开关控制基础布局、跑马灯、彩虹闪烁、脉冲效果、边框闪烁和图片轮换。")
        ttk.Label(effects, text="布局模式", style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        layout_holder = tk.Frame(effects, bg=self.COLORS["surface"])
        layout_holder.grid(row=row, column=1, columnspan=2, sticky="ew", pady=7)
        self.add_layout_segments(layout_holder)
        row += 1
        row = self.add_check_row(effects, row, "启用跑马灯", self.marquee_enabled_var)
        row = self.add_check_row(effects, row, "显示闪烁文字", self.animation_enabled_var)
        row = self.add_check_row(effects, row, "启用彩虹变色", self.rainbow_enabled_var)
        row = self.add_check_row(effects, row, "闪烁文字脉冲", self.pulse_enabled_var)
        row = self.add_check_row(effects, row, "显示角标", self.badge_enabled_var)
        row = self.add_check_row(effects, row, "背景布局显示标题", self.background_title_enabled_var)
        row = self.add_labeled_entry(effects, row, "角标文字", self.badge_text_var)
        row = self.add_labeled_spinbox(effects, row, "跑马灯速度", self.marquee_speed_var, 1, 20)
        row = self.add_labeled_spinbox(effects, row, "广告图片区总高度", self.background_height_var, 80, 260)
        row = self.add_ratio_row(effects, row, "背景图片比例", self.background_ratio_width_var, self.background_ratio_height_var)
        row = self.add_ratio_row(effects, row, "卡片图片比例", self.card_ratio_width_var, self.card_ratio_height_var)
        row = self.add_labeled_spinbox(effects, row, "图片轮换秒数", self.image_rotation_var, 1, 3600)
        row = self.add_check_row(effects, row, "启用霓虹边框闪烁", self.border_flash_enabled_var)
        row = self.add_labeled_spinbox(effects, row, "边框宽度", self.border_flash_width_var, 1, 12)
        row = self.add_labeled_spinbox(effects, row, "边框闪烁间隔(ms)", self.border_flash_interval_var, 60, 2000)
        self.add_labeled_entry(effects, row, "边框闪烁颜色列表", self.border_flash_colors_var)

        enhancements, row = self.make_card(inner, "增强组件", "这些是可选的广告组件，每个组件都有独立开关和独立的字号/高度配置。")
        row = self.add_check_row(enhancements, row, "启用增强组件", self.enhancements_enabled_var)
        row = self.add_check_row(enhancements, row, "显示广告标识", self.ad_tag_enabled_var)
        row = self.add_labeled_entry(enhancements, row, "广告标识文字", self.ad_tag_text_var)
        row = self.add_check_row(enhancements, row, "显示倒计时", self.countdown_enabled_var)
        row = self.add_labeled_entry(enhancements, row, "倒计时前缀", self.countdown_prefix_var)
        row = self.add_labeled_spinbox(enhancements, row, "倒计时分钟数", self.countdown_minutes_var, 1, 240)
        row = self.add_check_row(enhancements, row, "显示进度条", self.progress_enabled_var)
        row = self.add_labeled_entry(enhancements, row, "进度文案", self.progress_text_var)
        row = self.add_labeled_spinbox(enhancements, row, "进度数值", self.progress_value_var, 0, 100)
        row = self.add_check_row(enhancements, row, "显示按钮", self.cta_enabled_var)
        row = self.add_labeled_entry(enhancements, row, "按钮文字", self.cta_text_var)
        row = self.add_check_row(enhancements, row, "显示免责声明", self.disclaimer_enabled_var)
        row = self.add_labeled_entry(enhancements, row, "免责声明", self.disclaimer_text_var)
        row = self.add_enhancement_style_row(enhancements, row, "AD 标识", self.ad_tag_font_size_var, self.ad_tag_height_var)
        row = self.add_enhancement_style_row(enhancements, row, "倒计时", self.countdown_font_size_var, self.countdown_height_var)
        row = self.add_enhancement_style_row(enhancements, row, "进度条", self.progress_font_size_var, self.progress_height_var)
        row = self.add_enhancement_style_row(enhancements, row, "免责声明", self.disclaimer_font_size_var, self.disclaimer_height_var)
        self.add_enhancement_style_row(enhancements, row, "CTA 按钮", self.cta_font_size_var, self.cta_height_var)

        typography, row = self.make_card(inner, "字体与颜色", "分别选择不同文字区域的字体，并自定义广告的关键颜色。")
        families = sorted(set([*PRIVATE_FONT_FILES.keys(), *tkfont.families()]))
        row = self.add_labeled_combo(typography, row, "标题字体", self.title_font_family_var, families)
        row = self.add_labeled_combo(typography, row, "跑马灯字体", self.marquee_font_family_var, families)
        row = self.add_labeled_combo(typography, row, "闪烁文字字体", self.animation_font_family_var, families)
        row = self.add_size_row(typography, row)
        row = self.add_color_row(typography, row, "标题颜色", self.title_color_var)
        row = self.add_color_row(typography, row, "跑马灯颜色", self.marquee_color_var)
        row = self.add_color_row(typography, row, "闪烁文字颜色", self.animation_color_var)
        row = self.add_color_row(typography, row, "背景颜色", self.ad_background_var)
        row = self.add_color_row(typography, row, "背景标题颜色", self.background_title_color_var)
        row = self.add_color_row(typography, row, "卡片标题颜色", self.card_title_color_var)
        row = self.add_color_row(typography, row, "描边阴影颜色", self.text_shadow_color_var)
        self.add_labeled_entry(typography, row, "彩虹颜色列表", self.rainbow_colors_var)
        return page

    def build_image_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "广告图片", "多张图片会按顺序轮换。双击或使用“裁剪”可以分别设置背景图和卡片图的重点区域，也可以为单张图覆盖全局比例。")
        card.grid_rowconfigure(row, weight=1)

        shell = tk.Frame(card, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        shell.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(4, 10))
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(0, weight=1)
        self.image_listbox = tk.Listbox(
            shell,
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
        self.image_listbox.bind("<Double-Button-1>", lambda event: self.edit_selected_image_crop())
        scrollbar = ttk.Scrollbar(shell, orient="vertical", command=self.image_listbox.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.image_listbox.configure(yscrollcommand=scrollbar.set)
        row += 1

        ttk.Button(card, text="添加图片", style="Primary.TButton", command=self.add_images).grid(row=row, column=0, sticky="w")
        actions = tk.Frame(card, bg=self.COLORS["surface"])
        actions.grid(row=row, column=1, sticky="w", padx=(10, 0))
        ttk.Button(actions, text="裁剪", style="Modern.TButton", command=self.edit_selected_image_crop).pack(side="left")
        ttk.Button(actions, text="移除", style="Modern.TButton", command=self.remove_selected_image).pack(side="left", padx=(8, 0))
        move = tk.Frame(card, bg=self.COLORS["surface"])
        move.grid(row=row, column=2, sticky="e")
        ttk.Button(move, text="上移", style="Modern.TButton", command=lambda: self.move_selected_image(-1)).pack(side="left")
        ttk.Button(move, text="下移", style="Modern.TButton", command=lambda: self.move_selected_image(1)).pack(side="left", padx=(8, 0))
        self.refresh_image_list()
        return page

    def build_template_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "模板叠加", "模板不会覆盖磁盘里的基础配置，只在运行时和预览中参与叠加。")
        row = self.add_check_row(card, row, "启用模板叠加", self.template_enabled_var)
        row = self.add_labeled_combo(card, row, "模板", self.template_id_var, [preset.name for preset in self.template_presets])
        ttk.Label(card, text="说明", style="Modern.TLabel").grid(row=row, column=0, sticky="nw", pady=7)
        tk.Label(card, textvariable=self.template_description_var, bg=self.COLORS["surface"], fg=self.COLORS["muted"], justify="left", wraplength=640).grid(row=row, column=1, columnspan=2, sticky="w", pady=7)
        row += 1
        row = self.add_check_row(card, row, "应用模板文案", self.template_apply_text_var)
        row = self.add_check_row(card, row, "应用模板样式", self.template_apply_style_var)
        row = self.add_check_row(card, row, "应用模板布局", self.template_apply_layout_var)
        row = self.add_check_row(card, row, "应用模板图片列表", self.template_apply_images_var)
        self.add_check_row(card, row, "应用模板增强组件", self.template_apply_enhancements_var)
        return page

    def build_profile_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "配置档案", "配置档案保存完整配置快照。启用后也可以从托盘切换。")
        row = self.add_check_row(card, row, "启用配置档案", self.profiles_enabled_var)
        row = self.add_labeled_entry(card, row, "档案名称", self.profile_name_var)
        ttk.Label(card, text="当前启用档案", style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        tk.Label(card, textvariable=self.active_profile_var, bg=self.COLORS["surface"], fg=self.COLORS["text"], font=("Microsoft YaHei UI", 9, "bold")).grid(row=row, column=1, sticky="w", pady=7)
        row += 1
        tk.Label(card, textvariable=self.profile_status_var, bg=self.COLORS["surface"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 9)).grid(row=row, column=0, columnspan=3, sticky="w", pady=(0, 10))
        row += 1

        shell = tk.Frame(card, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        shell.grid(row=row, column=0, columnspan=3, sticky="nsew")
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(0, weight=1)
        self.profile_listbox = tk.Listbox(
            shell,
            height=12,
            bd=0,
            highlightthickness=0,
            bg=self.COLORS["surface_alt"],
            fg=self.COLORS["text"],
            selectbackground=self.COLORS["primary"],
            selectforeground="#FFFFFF",
            activestyle="none",
            font=("Microsoft YaHei UI", 9),
        )
        self.profile_listbox.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        self.profile_listbox.bind("<<ListboxSelect>>", lambda event: self.on_profile_selected())
        profile_scroll = ttk.Scrollbar(shell, orient="vertical", command=self.profile_listbox.yview)
        profile_scroll.grid(row=0, column=1, sticky="ns")
        self.profile_listbox.configure(yscrollcommand=profile_scroll.set)
        row += 1

        actions = tk.Frame(card, bg=self.COLORS["surface"])
        actions.grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Button(actions, text="另存为新档案", style="Primary.TButton", command=self.save_current_as_profile).pack(side="left")
        ttk.Button(actions, text="覆盖所选", style="Modern.TButton", command=self.overwrite_selected_profile).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="载入所选", style="Modern.TButton", command=self.load_selected_profile).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="重命名所选", style="Modern.TButton", command=self.rename_selected_profile).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="删除所选", style="Modern.TButton", command=self.delete_selected_profile).pack(side="left", padx=(8, 0))
        ttk.Button(actions, text="设为当前", style="Modern.TButton", command=self.set_active_profile_from_selection).pack(side="left", padx=(8, 0))
        self.refresh_profile_list()
        return page

    def build_hotkey_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "热键设置", "支持 F1-F24 或单个字母。全局热键保存后仍需重启。")
        row = self.add_hotkey_row(card, row, "伪装/恢复", self.d_ctrl, self.d_alt, self.d_shift, self.d_char)
        row = self.add_hotkey_row(card, row, "老板键", self.b_ctrl, self.b_alt, self.b_shift, self.b_char)
        self.add_check_row(card, row, "隐藏时自动静音目标进程", self.auto_mute_var)
        return page

    def build_diagnostics_page(self):
        page = self.make_page()
        card, row = self.make_card(page, "诊断", "这里只读，只做检测，不会修改配置或自动修复。")

        buttons = tk.Frame(card, bg=self.COLORS["surface"])
        buttons.grid(row=row, column=0, columnspan=3, sticky="w")
        ttk.Button(buttons, text="刷新检测", style="Primary.TButton", command=self.refresh_diagnostics).pack(side="left")
        ttk.Button(buttons, text="打开配置", style="Modern.TButton", command=self.open_config_file).pack(side="left", padx=(10, 0))
        ttk.Button(buttons, text="打开日志", style="Modern.TButton", command=self.open_log_file).pack(side="left", padx=(10, 0))
        ttk.Button(buttons, text="打开资源目录", style="Modern.TButton", command=self.open_asset_directory).pack(side="left", padx=(10, 0))
        row += 1

        ttk.Label(card, textvariable=self.diagnostic_summary_var, style="Muted.TLabel").grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 10))
        row += 1

        self.diagnostic_tree = ttk.Treeview(card, columns=("status", "summary"), show="headings", height=8, selectmode="browse")
        self.diagnostic_tree.heading("status", text="状态")
        self.diagnostic_tree.heading("summary", text="摘要")
        self.diagnostic_tree.column("status", width=90, anchor="center")
        self.diagnostic_tree.column("summary", width=720, anchor="w")
        self.diagnostic_tree.grid(row=row, column=0, columnspan=3, sticky="nsew")
        self.diagnostic_tree.bind("<<TreeviewSelect>>", self.on_diagnostic_selected)
        row += 1

        details_shell = tk.Frame(card, bg=self.COLORS["surface_alt"], highlightthickness=1, highlightbackground=self.COLORS["border"])
        details_shell.grid(row=row, column=0, columnspan=3, sticky="nsew", pady=(10, 0))
        details_shell.grid_columnconfigure(0, weight=1)
        details_shell.grid_rowconfigure(1, weight=1)
        tk.Label(details_shell, text="详情", bg=self.COLORS["surface_alt"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 9, "bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(10, 6))
        self.diagnostic_details = tk.Text(details_shell, height=10, bd=0, highlightthickness=0, bg=self.COLORS["surface_alt"], fg=self.COLORS["text"], font=("Consolas", 10), wrap="word")
        self.diagnostic_details.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        self.diagnostic_details.configure(state="disabled")
        card.grid_rowconfigure(row, weight=1)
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
        if page_key == "diagnostics" and not self.diagnostics_loaded:
            self.after_idle(self.refresh_diagnostics)

    def update_nav_state(self, active_key):
        for key, widgets in self.nav_buttons.items():
            active = key == active_key
            bg = self.COLORS["sidebar_active_bg"] if active else self.COLORS["sidebar"]
            indicator_bg = self.COLORS["primary"] if active else self.COLORS["sidebar"]
            title_fg = self.COLORS["sidebar_active"] if active else self.COLORS["sidebar_text"]
            subtitle_fg = "#A7B0C0" if active else "#6B7280"
            widgets["frame"].configure(bg=bg)
            widgets["indicator"].configure(bg=indicator_bg)
            widgets["body"].configure(bg=bg)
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

    def add_ratio_row(self, parent, row, label, width_var, height_var):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="nw", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, columnspan=2, sticky="ew", pady=7)

        preset_holder = tk.Frame(holder, bg=self.COLORS["surface"])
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
                bg=self.COLORS["surface_alt"],
                fg=self.COLORS["text"],
                activebackground="#E4EAF2",
                activeforeground=self.COLORS["text"],
                font=("Microsoft YaHei UI", 8, "bold"),
                command=lambda rw=ratio_width, rh=ratio_height, wv=width_var, hv=height_var: self.set_ratio_vars(wv, hv, rw, rh),
            ).pack(side="left", padx=(0, 6))

        custom_holder = tk.Frame(holder, bg=self.COLORS["surface"])
        custom_holder.pack(anchor="w", pady=(8, 0))
        ttk.Label(custom_holder, text="宽", style="Modern.TLabel").pack(side="left", padx=(0, 4))
        ttk.Spinbox(custom_holder, from_=1, to=100, width=6, textvariable=width_var, style="Modern.TSpinbox").pack(side="left")
        ttk.Label(custom_holder, text=":", style="Modern.TLabel").pack(side="left", padx=6)
        ttk.Label(custom_holder, text="高", style="Modern.TLabel").pack(side="left", padx=(0, 4))
        ttk.Spinbox(custom_holder, from_=1, to=100, width=6, textvariable=height_var, style="Modern.TSpinbox").pack(side="left")
        return row + 1

    def add_check_row(self, parent, row, label, variable):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, sticky="w", pady=7)
        ttk.Checkbutton(holder, variable=variable, style="Modern.TCheckbutton").pack(side="left")
        state_text = tk.Label(holder, text="", bg=self.COLORS["surface"], fg=self.COLORS["muted"], font=("Microsoft YaHei UI", 8))
        state_text.pack(side="left", padx=(6, 0))

        def refresh_state(*_):
            state_text.configure(text="已启用" if variable.get() else "已关闭", fg=self.COLORS["success"] if variable.get() else self.COLORS["muted"])

        variable.trace_add("write", refresh_state)
        refresh_state()
        return row + 1

    def add_enhancement_style_row(self, parent, row, label, font_size_var, height_var):
        ttk.Label(parent, text=label, style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, columnspan=2, sticky="w", pady=7)
        ttk.Label(holder, text="字号", style="Modern.TLabel").pack(side="left", padx=(0, 4))
        ttk.Spinbox(holder, from_=8, to=48, width=6, textvariable=font_size_var, style="Modern.TSpinbox").pack(side="left")
        ttk.Label(holder, text="高度", style="Modern.TLabel").pack(side="left", padx=(12, 4))
        ttk.Spinbox(holder, from_=18, to=120, width=6, textvariable=height_var, style="Modern.TSpinbox").pack(side="left")
        return row + 1

    def add_size_row(self, parent, row):
        ttk.Label(parent, text="字号", style="Modern.TLabel").grid(row=row, column=0, sticky="w", pady=7)
        holder = tk.Frame(parent, bg=self.COLORS["surface"])
        holder.grid(row=row, column=1, sticky="w", pady=7)
        for label, variable in [("标题", self.title_size_var), ("跑马灯", self.marquee_size_var), ("闪烁", self.animation_size_var)]:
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

    def set_ratio_vars(self, width_var, height_var, ratio_width, ratio_height):
        width_var.set(str(ratio_width))
        height_var.set(str(ratio_height))
        self.update_preview()

    def build_ratio_config(self, width_var, height_var, fallback_width, fallback_height):
        return AspectRatioConfig(
            width=safe_int(width_var.get(), fallback_width, 1, 100),
            height=safe_int(height_var.get(), fallback_height, 1, 100),
        )

    def build_enhancement_style_config(self):
        return EnhancementStyleConfig(
            ad_tag=self.build_block_style(self.ad_tag_font_size_var, self.ad_tag_height_var, 10, 24),
            countdown=self.build_block_style(self.countdown_font_size_var, self.countdown_height_var, 10, 24),
            progress=self.build_block_style(self.progress_font_size_var, self.progress_height_var, 10, 36),
            disclaimer=self.build_block_style(self.disclaimer_font_size_var, self.disclaimer_height_var, 8, 22),
            cta=self.build_block_style(self.cta_font_size_var, self.cta_height_var, 11, 34),
        )

    def build_block_style(self, font_size_var, height_var, fallback_size, fallback_height):
        return EnhancementBlockStyleConfig(
            font_size=safe_int(font_size_var.get(), fallback_size, 8, 48),
            block_height=safe_int(height_var.get(), fallback_height, 18, 120),
        )

    def clone_background_positions(self, positions_config=None):
        base = positions_config or AppConfig().ad_display.background_element_positions
        return {
            "title": {"x": safe_float(base.title.x, 0.03, 0.0, 1.0), "y": safe_float(base.title.y, 0.24, 0.0, 1.0)},
            "marquee": {"x": safe_float(base.marquee.x, 0.03, 0.0, 1.0), "y": safe_float(base.marquee.y, 0.58, 0.0, 1.0)},
            "animation": {"x": safe_float(base.animation.x, 0.50, 0.0, 1.0), "y": safe_float(base.animation.y, 0.78, 0.0, 1.0)},
            "badge": {"x": safe_float(base.badge.x, 0.88, 0.0, 1.0), "y": safe_float(base.badge.y, 0.34, 0.0, 1.0)},
            "ad_tag": {"x": safe_float(base.ad_tag.x, 0.02, 0.0, 1.0), "y": safe_float(base.ad_tag.y, 0.10, 0.0, 1.0)},
            "countdown": {"x": safe_float(base.countdown.x, 0.82, 0.0, 1.0), "y": safe_float(base.countdown.y, 0.10, 0.0, 1.0)},
        }

    def reset_background_element_positions(self):
        self.background_element_positions = self.clone_background_positions()
        self.update_preview()

    def background_position(self, key):
        return self.background_element_positions.get(key, {"x": 0.5, "y": 0.5})

    def build_background_positions_config(self):
        return BackgroundElementPositionsConfig(
            title=ElementPositionConfig(**self.background_position("title")),
            marquee=ElementPositionConfig(**self.background_position("marquee")),
            animation=ElementPositionConfig(**self.background_position("animation")),
            badge=ElementPositionConfig(**self.background_position("badge")),
            ad_tag=ElementPositionConfig(**self.background_position("ad_tag")),
            countdown=ElementPositionConfig(**self.background_position("countdown")),
        )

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
            self.target_var,
            self.target_title_var,
            self.target_class_var,
            self.ad_title_var,
            self.ad_text_var,
            self.anim_text_var,
            self.title_link_var,
            self.marquee_link_var,
            self.animation_link_var,
            self.cta_link_var,
            self.layout_var,
            self.marquee_enabled_var,
            self.animation_enabled_var,
            self.rainbow_enabled_var,
            self.pulse_enabled_var,
            self.badge_enabled_var,
            self.background_title_enabled_var,
            self.badge_text_var,
            self.marquee_speed_var,
            self.background_height_var,
            self.image_rotation_var,
            self.background_ratio_width_var,
            self.background_ratio_height_var,
            self.card_ratio_width_var,
            self.card_ratio_height_var,
            self.border_flash_enabled_var,
            self.border_flash_width_var,
            self.border_flash_interval_var,
            self.border_flash_colors_var,
            self.enhancements_enabled_var,
            self.ad_tag_enabled_var,
            self.ad_tag_text_var,
            self.countdown_enabled_var,
            self.countdown_prefix_var,
            self.countdown_minutes_var,
            self.progress_enabled_var,
            self.progress_text_var,
            self.progress_value_var,
            self.cta_enabled_var,
            self.cta_text_var,
            self.disclaimer_enabled_var,
            self.disclaimer_text_var,
            self.ad_tag_font_size_var,
            self.ad_tag_height_var,
            self.countdown_font_size_var,
            self.countdown_height_var,
            self.progress_font_size_var,
            self.progress_height_var,
            self.disclaimer_font_size_var,
            self.disclaimer_height_var,
            self.cta_font_size_var,
            self.cta_height_var,
            self.title_font_family_var,
            self.marquee_font_family_var,
            self.animation_font_family_var,
            self.title_size_var,
            self.marquee_size_var,
            self.animation_size_var,
            self.title_color_var,
            self.marquee_color_var,
            self.animation_color_var,
            self.ad_background_var,
            self.background_title_color_var,
            self.card_title_color_var,
            self.text_shadow_color_var,
            self.rainbow_colors_var,
            self.template_enabled_var,
            self.template_id_var,
            self.template_apply_text_var,
            self.template_apply_style_var,
            self.template_apply_layout_var,
            self.template_apply_images_var,
            self.template_apply_enhancements_var,
        ]
        for variable in variables:
            variable.trace_add("write", lambda *_: self.after_idle(self.update_preview))
        self.layout_var.trace_add("write", self.update_layout_segments)
        self.template_id_var.trace_add("write", lambda *_: self.refresh_template_description())

    def preview_background_point(self, key, bounds):
        left, top, right, bottom = bounds
        width = max(right - left, 1)
        height = max(bottom - top, 1)
        position = self.background_position(key)
        return (
            left + position["x"] * width,
            top + position["y"] * height,
        )

    def register_preview_element(self, key, ref_point, bbox):
        self.preview_element_refs[key] = ref_point
        self.preview_element_boxes[key] = bbox

    def on_preview_press(self, event):
        if self.LAYOUT_LABEL_TO_VALUE.get(self.layout_var.get(), "background") != "background":
            return
        if not self.preview_background_bounds:
            return
        for key, bbox in reversed(list(self.preview_element_boxes.items())):
            if not bbox:
                continue
            x1, y1, x2, y2 = bbox
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                ref_x, ref_y = self.preview_element_refs.get(key, (event.x, event.y))
                self.preview_drag_element = key
                self.preview_drag_origin = (event.x - ref_x, event.y - ref_y)
                self.preview_canvas.configure(cursor="fleur")
                return

    def on_preview_drag(self, event):
        if not self.preview_drag_element or not self.preview_background_bounds:
            return
        left, top, right, bottom = self.preview_background_bounds
        width = max(right - left, 1)
        height = max(bottom - top, 1)
        offset_x, offset_y = self.preview_drag_origin or (0, 0)
        ref_x = event.x - offset_x
        ref_y = event.y - offset_y
        bbox = self.preview_element_boxes.get(self.preview_drag_element)
        if bbox:
            box_width = max(bbox[2] - bbox[0], 1)
            box_height = max(bbox[3] - bbox[1], 1)
            if self.preview_drag_element == "animation":
                ref_x = clamp(ref_x, left + box_width / 2, right - box_width / 2)
                ref_y = clamp(ref_y, top + box_height / 2, bottom - box_height / 2)
            else:
                ref_x = clamp(ref_x, left, right - box_width)
                ref_y = clamp(ref_y, top, bottom - box_height)
        else:
            ref_x = clamp(ref_x, left, right)
            ref_y = clamp(ref_y, top, bottom)
        position = dict(self.background_position(self.preview_drag_element))
        if self.preview_drag_element != "marquee":
            position["x"] = round((ref_x - left) / width, 4)
        position["y"] = round((ref_y - top) / height, 4)
        self.background_element_positions[self.preview_drag_element] = position
        self.update_preview()

    def on_preview_release(self, event=None):
        self.preview_drag_element = None
        self.preview_drag_origin = None
        if self.preview_canvas:
            self.preview_canvas.configure(cursor="")

    def get_preview_config(self):
        config = self.collect_form_config(import_images=False, validate_hotkeys=False)
        if not config:
            return None
        return build_runtime_config(config)

    def update_preview(self):
        self.update_target_summary()
        self.refresh_template_description()
        if not self.preview_canvas:
            return
        config = self.get_preview_config()
        if not config:
            return

        canvas = self.preview_canvas
        width = max(canvas.winfo_width(), 680)
        height = max(canvas.winfo_height(), 200)
        canvas.delete("all")
        self.preview_background_bounds = None
        self.preview_element_refs = {}
        self.preview_element_boxes = {}

        display = config.ad_display
        style = config.text_style
        enhancements = config.ad_enhancements
        enhancement_style = config.enhancement_style
        layout_mode = display.layout_mode
        title = config.ad_title or "游戏广告"
        marquee = config.ad_text or "预览跑马灯文字"
        animation = config.animation_text or "预览礼包文字"
        bg = normalize_hex_color(style.ad_background, "#FFFFFF")
        title_color = normalize_hex_color(style.title_color, "#FFFFFF")
        marquee_color = normalize_hex_color(style.marquee_color, "#FFEB3B")
        animation_color = normalize_hex_color(style.animation_color, "#FF2A2A")
        background_title_color = normalize_hex_color(style.background_title_color, "#FFFFFF")
        card_title_color = normalize_hex_color(style.card_title_color, "#1F2937")
        border_colors = parse_color_list(display.border_flash_colors, DEFAULT_RAINBOW_COLORS)
        preview_border_color = border_colors[0] if border_colors else self.COLORS["primary"]

        canvas.create_rectangle(0, 0, width, height, fill=self.COLORS["surface_alt"], outline="")
        if display.border_flash_enabled:
            border_width = safe_int(display.border_flash_width, 3, 1, 12)
            canvas.create_rectangle(border_width // 2, border_width // 2, width - border_width // 2, height - border_width // 2, outline=preview_border_color, width=border_width)
        x1, y1, x2, y2 = 18, 18, width - 18, height - 18
        current_y = y1

        if layout_mode != "background" and enhancements.enabled and (enhancements.ad_tag_enabled or enhancements.countdown_enabled):
            meta_height = max(
                24,
                enhancement_style.ad_tag.block_height if enhancements.ad_tag_enabled else 0,
                enhancement_style.countdown.block_height if enhancements.countdown_enabled else 0,
            )
            canvas.create_rectangle(x1, current_y, x2, current_y + meta_height, fill=bg, outline=self.COLORS["border"])
            if enhancements.ad_tag_enabled:
                ad_tag_height = safe_int(enhancement_style.ad_tag.block_height, 24, 18, 120)
                ad_tag_font = safe_int(enhancement_style.ad_tag.font_size, 10, 8, 48)
                ad_tag_top = current_y + max(2, (meta_height - ad_tag_height) // 2)
                canvas.create_rectangle(x1 + 12, ad_tag_top, x1 + 12 + 54, ad_tag_top + ad_tag_height, fill=animation_color, outline="")
                canvas.create_text(x1 + 20, ad_tag_top + ad_tag_height // 2, text=enhancements.ad_tag_text[:6], fill="#FFFFFF", anchor="w", font=("Microsoft YaHei UI", ad_tag_font, "bold"))
            if enhancements.countdown_enabled:
                countdown_font = safe_int(enhancement_style.countdown.font_size, 10, 8, 48)
                canvas.create_text(x2 - 12, current_y + meta_height // 2, text=f"{enhancements.countdown_prefix}: {enhancements.countdown_minutes:02d}:00", fill=card_title_color, anchor="e", font=("Microsoft YaHei UI", countdown_font, "bold"))
            current_y += meta_height + 4

        if layout_mode == "background":
            container_height = display.background_height
            canvas.create_rectangle(x1, current_y, x2, current_y + container_height, fill=bg, outline=self.COLORS["border"])
            image_width, image_height = compute_cover_size(x2 - x1, container_height, display.background_image_ratio.width, display.background_image_ratio.height)
            image_left = x1 + ((x2 - x1) - image_width) // 2
            image_top = current_y + (container_height - image_height) // 2
            image_right = image_left + image_width
            image_bottom = image_top + image_height
            canvas.create_rectangle(image_left, image_top, image_right, image_bottom, fill="#1F2937", stipple="gray25", outline="")
            visible_left, visible_top, visible_right, visible_bottom = x1, current_y, x2, current_y + container_height
            self.preview_background_bounds = (visible_left, visible_top, visible_right, visible_bottom)
            overlay_offset = 0
            if enhancements.enabled and (enhancements.ad_tag_enabled or enhancements.countdown_enabled):
                overlay_offset = max(
                    enhancement_style.ad_tag.block_height if enhancements.ad_tag_enabled else 0,
                    enhancement_style.countdown.block_height if enhancements.countdown_enabled else 0,
                ) + 8
                if enhancements.ad_tag_enabled:
                    ad_tag_height = enhancement_style.ad_tag.block_height
                    ad_tag_width = max(42, len(enhancements.ad_tag_text[:6]) * (enhancement_style.ad_tag.font_size + 2))
                    ad_tag_x, ad_tag_y = self.preview_background_point("ad_tag", self.preview_background_bounds)
                    ad_tag_x = clamp(ad_tag_x, visible_left, visible_right - ad_tag_width)
                    ad_tag_y = clamp(ad_tag_y, visible_top, visible_bottom - ad_tag_height)
                    tag_rect = canvas.create_rectangle(ad_tag_x, ad_tag_y, ad_tag_x + ad_tag_width, ad_tag_y + ad_tag_height, fill=animation_color, outline="")
                    tag_text = canvas.create_text(ad_tag_x + 8, ad_tag_y + ad_tag_height // 2, text=enhancements.ad_tag_text[:6], fill="#FFFFFF", anchor="w", font=("Microsoft YaHei UI", enhancement_style.ad_tag.font_size, "bold"))
                    self.register_preview_element("ad_tag", (ad_tag_x, ad_tag_y), canvas.bbox(tag_rect))
                if enhancements.countdown_enabled:
                    countdown_height = enhancement_style.countdown.block_height
                    countdown_label = f"{enhancements.countdown_prefix}: {enhancements.countdown_minutes:02d}:00"
                    countdown_width = max(120, len(countdown_label) * (enhancement_style.countdown.font_size + 2))
                    countdown_x, countdown_y = self.preview_background_point("countdown", self.preview_background_bounds)
                    countdown_x = clamp(countdown_x, visible_left, visible_right - countdown_width)
                    countdown_y = clamp(countdown_y, visible_top, visible_bottom - countdown_height)
                    countdown_rect = canvas.create_rectangle(countdown_x, countdown_y, countdown_x + countdown_width, countdown_y + countdown_height, fill="#111827", outline="")
                    countdown_text = canvas.create_text(countdown_x + countdown_width - 10, countdown_y + countdown_height // 2, text=countdown_label, fill="#FFFFFF", anchor="e", font=("Microsoft YaHei UI", enhancement_style.countdown.font_size, "bold"))
                    self.register_preview_element("countdown", (countdown_x, countdown_y), canvas.bbox(countdown_rect))
            if display.background_title_enabled:
                title_x, title_y = self.preview_background_point("title", self.preview_background_bounds)
                title_item = canvas.create_text(title_x, title_y, text=title, fill=background_title_color, anchor="w", font=("Microsoft YaHei UI", 15, "bold"))
                self.register_preview_element("title", (title_x, title_y), canvas.bbox(title_item))
            if display.marquee_enabled:
                marquee_x, marquee_y = self.preview_background_point("marquee", self.preview_background_bounds)
                marquee_item = canvas.create_text(marquee_x, marquee_y, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 16, "bold"))
                self.register_preview_element("marquee", (marquee_x, marquee_y), canvas.bbox(marquee_item))
            if display.animation_enabled:
                animation_x, animation_y = self.preview_background_point("animation", self.preview_background_bounds)
                animation_item = canvas.create_text(animation_x, animation_y, text=animation, fill=animation_color, anchor="center", font=("Microsoft YaHei UI", 15, "bold"))
                self.register_preview_element("animation", (animation_x, animation_y), canvas.bbox(animation_item))
            if display.badge_enabled:
                badge_x, badge_y = self.preview_background_point("badge", self.preview_background_bounds)
                badge_x = clamp(badge_x, visible_left, visible_right - 78)
                badge_y = clamp(badge_y, visible_top, visible_bottom - 26)
                badge_rect = canvas.create_rectangle(badge_x, badge_y, badge_x + 78, badge_y + 26, fill=self.COLORS["danger"], outline="")
                badge_text = canvas.create_text(badge_x + 39, badge_y + 13, text=(display.badge_text or "福利")[:8], fill="#FFFFFF", font=("Microsoft YaHei UI", 9, "bold"))
                self.register_preview_element("badge", (badge_x, badge_y), canvas.bbox(badge_rect))
            current_y += container_height + 10
        elif layout_mode == "card":
            card_image_height = safe_int(round(180 * display.card_image_ratio.height / max(display.card_image_ratio.width, 1)), 105, 72, 180)
            card_height = max(118, card_image_height + 24)
            canvas.create_rectangle(x1, current_y, x2, current_y + card_height, fill="#FFFFFF", outline=self.COLORS["border"])
            canvas.create_rectangle(x2 - 196, current_y + 12, x2 - 12, current_y + 12 + card_image_height, fill="#E5E7EB", outline="")
            canvas.create_text(x1 + 18, current_y + 28, text=title, fill=card_title_color, anchor="w", font=("Microsoft YaHei UI", 15, "bold"))
            if display.marquee_enabled:
                canvas.create_text(x1 + 18, current_y + 60, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 13, "bold"))
            if display.animation_enabled:
                canvas.create_text(x1 + 18, current_y + min(card_height - 24, 92), text=animation, fill=animation_color, anchor="w", font=("Microsoft YaHei UI", 12, "bold"))
            current_y += card_height + 10
        else:
            canvas.create_rectangle(x1, current_y, x2, current_y + 110, fill=bg, outline=self.COLORS["border"])
            canvas.create_rectangle(x1, current_y, x2, current_y + 34, fill=self.COLORS["primary"], outline="")
            canvas.create_text(x1 + 16, current_y + 17, text=title, fill=title_color, anchor="w", font=("Microsoft YaHei UI", 12, "bold"))
            if display.marquee_enabled:
                canvas.create_text(x1 + 18, current_y + 62, text=marquee, fill=marquee_color, anchor="w", font=("Microsoft YaHei UI", 15, "bold"))
            if display.animation_enabled:
                canvas.create_text((x1 + x2) // 2, current_y + 92, text=animation, fill=animation_color, anchor="center", font=("Microsoft YaHei UI", 14, "bold"))
            current_y += 120

        if enhancements.enabled and enhancements.progress_enabled:
            progress_block_height = enhancement_style.progress.block_height
            progress_bar_height = safe_int(round(progress_block_height * 0.35), 12, 8, 18)
            canvas.create_text(x1 + 12, current_y + max(10, progress_block_height * 0.3), text=f"{enhancements.progress_text}: {enhancements.progress_value}%", fill=card_title_color, anchor="w", font=("Microsoft YaHei UI", enhancement_style.progress.font_size, "bold"))
            progress_top = current_y + progress_block_height - progress_bar_height - 8
            canvas.create_rectangle(x1 + 12, progress_top, x2 - 12, progress_top + progress_bar_height, fill="#E5E7EB", outline="")
            progress_width = int((x2 - x1 - 24) * (safe_int(enhancements.progress_value, 0, 0, 100) / 100))
            canvas.create_rectangle(x1 + 12, progress_top, x1 + 12 + progress_width, progress_top + progress_bar_height, fill=animation_color, outline="")
            current_y += progress_block_height + 8

        if enhancements.enabled and (enhancements.disclaimer_enabled or enhancements.cta_enabled):
            if enhancements.disclaimer_enabled:
                disclaimer_height = enhancement_style.disclaimer.block_height
                canvas.create_text(x1 + 12, current_y + disclaimer_height // 2, text=enhancements.disclaimer_text[:96], fill=self.COLORS["muted"], anchor="w", font=("Microsoft YaHei UI", enhancement_style.disclaimer.font_size))
            if enhancements.cta_enabled:
                cta_height = enhancement_style.cta.block_height
                canvas.create_rectangle(x2 - 146, current_y, x2 - 12, current_y + cta_height, fill=animation_color, outline="")
                canvas.create_text(x2 - 79, current_y + cta_height // 2, text=enhancements.cta_text[:18], fill="#FFFFFF", font=("Microsoft YaHei UI", enhancement_style.cta.font_size, "bold"))

        image_count = len(self.image_paths)
        self.preview_status_var.set(
            f"布局: {self.layout_var.get()} | 图片: {image_count} | 背景比例: {ratio_to_text(display.background_image_ratio.width, display.background_image_ratio.height)} | 卡片比例: {ratio_to_text(display.card_image_ratio.width, display.card_image_ratio.height)} | 模板: {self.template_id_to_display.get(config.template_library.template_id, config.template_library.template_id) if config.template_library.enabled else '关闭'} | 档案: {len(self.profile_store)} | 背景预览可直接拖动定位"
        )

    def choose_target_window(self):
        dialog = WindowSelectorDialog(self)
        self.wait_window(dialog)
        if not dialog.result:
            return
        self.target_var.set(dialog.result.process_name)
        self.target_title_var.set(dialog.result.title)
        self.target_class_var.set(dialog.result.class_name)
        self.target_pid_var.set(str(dialog.result.pid))
        self.update_target_summary()

    def update_target_summary(self):
        process = self.target_var.get().strip()
        title = self.target_title_var.get().strip()
        class_name = self.target_class_var.get().strip()
        self.target_summary_var.set(get_selected_window_summary(process, title, class_name))
        self.target_process_summary_var.set(process or "未设置")
        self.target_title_summary_var.set(title or "未设置标题过滤")
        self.target_class_summary_var.set(class_name or "未设置类名过滤")

    def refresh_template_description(self):
        template_id = self.template_display_to_id.get(self.template_id_var.get(), "custom")
        preset = self.template_map.get(template_id) or self.template_presets[0]
        self.template_description_var.set(preset.description)

    def default_crop_settings(self):
        return {
            "background": {"focus_x": 0.5, "focus_y": 0.5, "zoom": 1.0, "ratio_width": None, "ratio_height": None},
            "card": {"focus_x": 0.5, "focus_y": 0.5, "zoom": 1.0, "ratio_width": None, "ratio_height": None},
        }

    def normalize_crop_settings_for_image(self, crop_settings=None):
        base = self.default_crop_settings()
        crop_settings = crop_settings or {}
        normalized = {}
        for preset_name, preset_defaults in base.items():
            preset_value = crop_settings.get(preset_name, {}) if isinstance(crop_settings, dict) else {}
            normalized[preset_name] = {
                "focus_x": safe_float(preset_value.get("focus_x"), preset_defaults["focus_x"], 0.0, 1.0),
                "focus_y": safe_float(preset_value.get("focus_y"), preset_defaults["focus_y"], 0.0, 1.0),
                "zoom": safe_float(preset_value.get("zoom"), preset_defaults["zoom"], 1.0, 6.0),
                "ratio_width": safe_int(preset_value.get("ratio_width"), preset_defaults["ratio_width"] or 0, 0, 100) or None,
                "ratio_height": safe_int(preset_value.get("ratio_height"), preset_defaults["ratio_height"] or 0, 0, 100) or None,
            }
        return normalized

    def has_custom_crop_settings(self, image_path):
        crop_settings = self.image_crop_settings.get(normalize_asset_key(image_path))
        if not crop_settings:
            return False
        defaults = self.default_crop_settings()
        for preset_name, preset_defaults in defaults.items():
            preset_value = crop_settings.get(preset_name, {})
            if abs(preset_value.get("focus_x", preset_defaults["focus_x"]) - preset_defaults["focus_x"]) > 0.0001:
                return True
            if abs(preset_value.get("focus_y", preset_defaults["focus_y"]) - preset_defaults["focus_y"]) > 0.0001:
                return True
            if abs(preset_value.get("zoom", preset_defaults["zoom"]) - preset_defaults["zoom"]) > 0.0001:
                return True
            if preset_value.get("ratio_width") or preset_value.get("ratio_height"):
                return True
        return False

    def has_custom_ratio_override(self, image_path):
        crop_settings = self.image_crop_settings.get(normalize_asset_key(image_path))
        if not crop_settings:
            return False
        for preset_name in ("background", "card"):
            preset_value = crop_settings.get(preset_name, {})
            if preset_value.get("ratio_width") and preset_value.get("ratio_height"):
                return True
        return False

    def current_crop_editor_preset(self):
        layout_value = self.LAYOUT_LABEL_TO_VALUE.get(self.layout_var.get(), "background")
        return "card" if layout_value == "card" else "background"

    def current_global_ratios(self):
        return {
            "background": self.build_ratio_config(self.background_ratio_width_var, self.background_ratio_height_var, 24, 5),
            "card": self.build_ratio_config(self.card_ratio_width_var, self.card_ratio_height_var, 12, 7),
        }

    def normalize_image_assets(self, import_images=False):
        normalized_paths = []
        normalized_crops = {}
        for original_path in self.image_paths:
            final_path = import_ad_image(original_path) if import_images else original_path
            final_path = normalize_asset_key(final_path)
            if not final_path or final_path in normalized_paths:
                continue
            normalized_paths.append(final_path)
            crop_settings = self.image_crop_settings.get(normalize_asset_key(original_path)) or self.image_crop_settings.get(final_path)
            if crop_settings:
                normalized_crops[final_path] = self.normalize_crop_settings_for_image(crop_settings)
        return normalized_paths, normalized_crops

    def refresh_image_list(self):
        if not self.image_listbox:
            return
        self.image_listbox.delete(0, tk.END)
        for index, path in enumerate(self.image_paths, start=1):
            suffix_parts = []
            if self.has_custom_crop_settings(path):
                suffix_parts.append("已裁剪")
            if self.has_custom_ratio_override(path):
                suffix_parts.append("已覆盖比例")
            suffix = f" [{' / '.join(suffix_parts)}]" if suffix_parts else ""
            self.image_listbox.insert(tk.END, f"{index:02d}. {path}{suffix}")
        self.update_preview()

    def add_images(self):
        selected_paths = filedialog.askopenfilenames(parent=self, title="选择广告图片", filetypes=IMAGE_FILE_TYPES)
        for path in selected_paths:
            imported_path = normalize_asset_key(import_ad_image(path))
            if imported_path and imported_path not in self.image_paths:
                self.image_paths.append(imported_path)
        if selected_paths and self.layout_var.get() == "纯文字":
            self.layout_var.set("背景广告图")
        self.refresh_image_list()

    def edit_selected_image_crop(self):
        selected = self.image_listbox.curselection() if self.image_listbox else ()
        if not selected:
            messagebox.showinfo("提示", "请先选择一张图片。", parent=self)
            return
        image_path = self.image_paths[selected[0]]
        crop_settings = self.normalize_crop_settings_for_image(self.image_crop_settings.get(normalize_asset_key(image_path)))
        dialog = ImageCropDialog(
            self,
            image_path,
            crop_settings,
            initial_preset=self.current_crop_editor_preset(),
            global_ratios=self.current_global_ratios(),
        )
        self.wait_window(dialog)
        if not dialog.result:
            return
        self.image_crop_settings[normalize_asset_key(image_path)] = self.normalize_crop_settings_for_image(dialog.result)
        self.refresh_image_list()

    def remove_selected_image(self):
        selected = list(self.image_listbox.curselection()) if self.image_listbox else []
        for index in reversed(selected):
            removed_path = normalize_asset_key(self.image_paths[index])
            del self.image_paths[index]
            self.image_crop_settings.pop(removed_path, None)
        self.refresh_image_list()

    def move_selected_image(self, direction):
        selected = self.image_listbox.curselection() if self.image_listbox else ()
        if not selected:
            return
        index = selected[0]
        new_index = index + direction
        if new_index < 0 or new_index >= len(self.image_paths):
            return
        self.image_paths[index], self.image_paths[new_index] = self.image_paths[new_index], self.image_paths[index]
        self.refresh_image_list()
        self.image_listbox.selection_set(new_index)

    def on_profile_selected(self):
        name = self.get_selected_profile_name()
        if not name:
            return
        self.profile_name_var.set(name)
        payload = self.profile_store.get(name)
        summary = f"已选择档案: {name}"
        if name == self.active_profile_var.get():
            summary += " | 当前启用"
        if payload and payload.payload:
            summary += f" | 顶层字段 {len(payload.payload)} 项"
        self.profile_status_var.set(summary)

    def refresh_profile_list(self, select_name=None):
        if not self.profile_listbox:
            return
        self.profile_listbox.delete(0, tk.END)
        for name in sorted(self.profile_store):
            suffix = "  [当前]" if name == self.active_profile_var.get() else ""
            self.profile_listbox.insert(tk.END, f"{name}{suffix}")
        if select_name and select_name in sorted(self.profile_store):
            index = sorted(self.profile_store).index(select_name)
            self.profile_listbox.selection_set(index)
        elif self.active_profile_var.get() in sorted(self.profile_store):
            index = sorted(self.profile_store).index(self.active_profile_var.get())
            self.profile_listbox.selection_set(index)
        self.on_profile_selected()

    def get_selected_profile_name(self):
        if not self.profile_listbox:
            return ""
        selected = self.profile_listbox.curselection()
        if not selected:
            return ""
        raw_value = self.profile_listbox.get(selected[0])
        return raw_value.split("  [", 1)[0].strip()

    def save_current_as_profile(self):
        profile_name = self.profile_name_var.get().strip()
        if not profile_name:
            messagebox.showerror("档案错误", "请先输入档案名称。", parent=self)
            return
        config = self.collect_form_config(import_images=False, validate_hotkeys=False)
        if not config:
            return
        self.profile_store[profile_name] = ProfileEntry(name=profile_name, payload=copy.deepcopy(config.to_profile_payload()))
        self.active_profile_var.set(profile_name)
        self.profile_status_var.set(f"已保存档案: {profile_name}")
        self.refresh_profile_list(select_name=profile_name)

    def overwrite_selected_profile(self):
        name = self.get_selected_profile_name() or self.profile_name_var.get().strip()
        if not name:
            messagebox.showerror("档案错误", "请选择一个要覆盖的档案。", parent=self)
            return
        self.profile_name_var.set(name)
        self.save_current_as_profile()

    def load_selected_profile(self):
        name = self.get_selected_profile_name()
        if not name:
            messagebox.showinfo("提示", "请先选择一个档案。", parent=self)
            return
        config = self.collect_form_config(import_images=False, validate_hotkeys=False)
        if not config:
            return
        config.profiles = ProfilesConfig(
            enabled=self.profiles_enabled_var.get(),
            active_profile=name,
            items={key: ProfileEntry(name=value.name, payload=copy.deepcopy(value.payload)) for key, value in self.profile_store.items()},
        )
        loaded = apply_profile_snapshot(config, name)
        self.apply_config_to_form(loaded)
        self.active_profile_var.set(name)
        self.profile_status_var.set(f"已将档案载入表单: {name}")
        self.refresh_profile_list(select_name=name)

    def rename_selected_profile(self):
        current_name = self.get_selected_profile_name()
        new_name = self.profile_name_var.get().strip()
        if not current_name or not new_name:
            messagebox.showerror("档案错误", "请选择档案并输入新的名称。", parent=self)
            return
        entry = self.profile_store.pop(current_name)
        entry.name = new_name
        self.profile_store[new_name] = entry
        if self.active_profile_var.get() == current_name:
            self.active_profile_var.set(new_name)
        self.profile_status_var.set(f"已重命名档案: {current_name} -> {new_name}")
        self.refresh_profile_list(select_name=new_name)

    def delete_selected_profile(self):
        name = self.get_selected_profile_name()
        if not name:
            messagebox.showinfo("提示", "请先选择一个档案。", parent=self)
            return
        self.profile_store.pop(name, None)
        if self.active_profile_var.get() == name:
            self.active_profile_var.set("")
        self.profile_status_var.set(f"已删除档案: {name}")
        self.refresh_profile_list()

    def set_active_profile_from_selection(self):
        name = self.get_selected_profile_name()
        if not name:
            messagebox.showinfo("提示", "请先选择一个档案。", parent=self)
            return
        self.active_profile_var.set(name)
        self.profile_name_var.set(name)
        self.profile_status_var.set(f"当前档案已切换为: {name}")
        self.refresh_profile_list(select_name=name)

    def build_profile_config(self):
        active_profile = self.active_profile_var.get().strip()
        if active_profile and active_profile not in self.profile_store:
            active_profile = ""
        return ProfilesConfig(
            enabled=self.profiles_enabled_var.get(),
            active_profile=active_profile,
            items={key: ProfileEntry(name=value.name, payload=copy.deepcopy(value.payload)) for key, value in self.profile_store.items()},
        )

    def collect_form_config(self, import_images=False, validate_hotkeys=False):
        image_paths, image_crop_settings = self.normalize_image_assets(import_images=import_images)
        target_config = TargetWindowConfig(
            process_name=self.target_var.get().strip(),
            window_title=self.target_title_var.get().strip(),
            window_class=self.target_class_var.get().strip(),
            pid=safe_int(self.target_pid_var.get(), 0, 0) or None,
        )
        ad_links = AdLinksConfig(
            title=normalize_url(self.title_link_var.get()),
            marquee=normalize_url(self.marquee_link_var.get()),
            animation=normalize_url(self.animation_link_var.get()),
            cta=normalize_url(self.cta_link_var.get()),
        )
        ad_display = AdDisplayConfig(
            layout_mode=self.LAYOUT_LABEL_TO_VALUE.get(self.layout_var.get(), "background"),
            marquee_enabled=self.marquee_enabled_var.get(),
            animation_enabled=self.animation_enabled_var.get(),
            rainbow_enabled=self.rainbow_enabled_var.get(),
            pulse_enabled=self.pulse_enabled_var.get(),
            badge_enabled=self.badge_enabled_var.get(),
            background_title_enabled=self.background_title_enabled_var.get(),
            badge_text=self.badge_text_var.get().strip(),
            marquee_speed=safe_int(self.marquee_speed_var.get(), 2, 1, 20),
            background_height=safe_int(self.background_height_var.get(), 120, 80, 260),
            image_rotation_seconds=safe_int(self.image_rotation_var.get(), 5, 1, 3600),
            background_image_ratio=self.build_ratio_config(self.background_ratio_width_var, self.background_ratio_height_var, 24, 5),
            card_image_ratio=self.build_ratio_config(self.card_ratio_width_var, self.card_ratio_height_var, 12, 7),
            border_flash_enabled=self.border_flash_enabled_var.get(),
            border_flash_width=safe_int(self.border_flash_width_var.get(), 3, 1, 12),
            border_flash_interval_ms=safe_int(self.border_flash_interval_var.get(), 180, 60, 2000),
            border_flash_colors=parse_color_list(self.border_flash_colors_var.get(), DEFAULT_RAINBOW_COLORS),
            background_element_positions=self.build_background_positions_config(),
        )
        enhancements = AdEnhancementConfig(
            enabled=self.enhancements_enabled_var.get(),
            ad_tag_enabled=self.ad_tag_enabled_var.get(),
            ad_tag_text=self.ad_tag_text_var.get().strip() or "广告",
            countdown_enabled=self.countdown_enabled_var.get(),
            countdown_prefix=self.countdown_prefix_var.get().strip() or "倒计时",
            countdown_minutes=safe_int(self.countdown_minutes_var.get(), 15, 1, 240),
            progress_enabled=self.progress_enabled_var.get(),
            progress_text=self.progress_text_var.get().strip() or "领取进度",
            progress_value=safe_int(self.progress_value_var.get(), 72, 0, 100),
            cta_enabled=self.cta_enabled_var.get(),
            cta_text=self.cta_text_var.get().strip() or "立即领取",
            disclaimer_enabled=self.disclaimer_enabled_var.get(),
            disclaimer_text=self.disclaimer_text_var.get().strip() or "* 预览内容仅供展示",
        )
        enhancement_style = self.build_enhancement_style_config()
        text_style = TextStyleConfig(
            font_family=DEFAULT_AD_FONT,
            title_font_family=self.title_font_family_var.get().strip() or DEFAULT_AD_FONT,
            marquee_font_family=self.marquee_font_family_var.get().strip() or DEFAULT_AD_FONT,
            animation_font_family=self.animation_font_family_var.get().strip() or DEFAULT_AD_FONT,
            title_size=safe_int(self.title_size_var.get(), 18, 8, 72),
            marquee_size=safe_int(self.marquee_size_var.get(), 22, 8, 72),
            animation_size=safe_int(self.animation_size_var.get(), 18, 8, 72),
            title_color=normalize_hex_color(self.title_color_var.get(), "#FFFFFF"),
            marquee_color=normalize_hex_color(self.marquee_color_var.get(), "#D32F2F"),
            animation_color=normalize_hex_color(self.animation_color_var.get(), "#FF0000"),
            ad_background=normalize_hex_color(self.ad_background_var.get(), "#FFFFFF"),
            background_title_color=normalize_hex_color(self.background_title_color_var.get(), "#FFFFFF"),
            card_title_color=normalize_hex_color(self.card_title_color_var.get(), "#1F2937"),
            text_shadow_color=normalize_hex_color(self.text_shadow_color_var.get(), "#101010"),
            rainbow_colors=parse_color_list(self.rainbow_colors_var.get(), DEFAULT_RAINBOW_COLORS),
        )
        template_library = TemplateLibraryConfig(
            enabled=self.template_enabled_var.get(),
            template_id=self.template_display_to_id.get(self.template_id_var.get().strip(), "custom"),
            apply_text=self.template_apply_text_var.get(),
            apply_style=self.template_apply_style_var.get(),
            apply_layout=self.template_apply_layout_var.get(),
            apply_images=self.template_apply_images_var.get(),
            apply_enhancements=self.template_apply_enhancements_var.get(),
        )
        profiles = self.build_profile_config()
        disguise_hotkey = HotkeyConfig(
            ctrl=self.d_ctrl.get(),
            alt=self.d_alt.get(),
            shift=self.d_shift.get(),
            char=self.d_char.get().strip().upper(),
        )
        boss_key = HotkeyConfig(
            ctrl=self.b_ctrl.get(),
            alt=self.b_alt.get(),
            shift=self.b_shift.get(),
            char=self.b_char.get().strip().upper(),
        )

        if validate_hotkeys:
            try:
                self.app.hotkey_service.validate_spec(disguise_hotkey)
                self.app.hotkey_service.validate_spec(boss_key)
            except Exception as exc:
                messagebox.showerror("热键错误", str(exc), parent=self)
                return None

        if import_images:
            self.image_paths = list(image_paths)
            self.image_crop_settings = copy.deepcopy(image_crop_settings)
            self.refresh_image_list()

        ad_image_crops = {
            path: ImageCropConfig(
                background=ImageCropPresetConfig(**crop_settings["background"]),
                card=ImageCropPresetConfig(**crop_settings["card"]),
            )
            for path, crop_settings in image_crop_settings.items()
        }

        return AppConfig(
            config_version=self.app_config.config_version,
            target=target_config,
            ad_title=self.ad_title_var.get(),
            ad_text=self.ad_text_var.get(),
            animation_text=self.anim_text_var.get(),
            ad_links=ad_links,
            ad_display=ad_display,
            ad_enhancements=enhancements,
            enhancement_style=enhancement_style,
            text_style=text_style,
            ad_images=list(image_paths),
            ad_image_crops=ad_image_crops,
            template_library=template_library,
            profiles=profiles,
            disguise_hotkey=disguise_hotkey,
            boss_key=boss_key,
            auto_mute_on_hide=self.auto_mute_var.get(),
        )

    def prepare_config_for_save(self, restart=False):
        config = self.collect_form_config(import_images=True, validate_hotkeys=True)
        if not config:
            return None
        if self.profiles_enabled_var.get():
            active_profile = config.profiles.active_profile
            if active_profile and active_profile in config.profiles.items:
                config.profiles.items[active_profile].payload = copy.deepcopy(config.to_profile_payload())
        return config

    def apply_config_to_form(self, config):
        self.app_config = copy.deepcopy(config)

        self.target_var.set(config.target.process_name)
        self.target_title_var.set(config.target.window_title)
        self.target_class_var.set(config.target.window_class)
        self.target_pid_var.set(str(config.target.pid or ""))

        self.ad_title_var.set(config.ad_title)
        self.ad_text_var.set(config.ad_text)
        self.anim_text_var.set(config.animation_text)
        self.title_link_var.set(config.ad_links.title)
        self.marquee_link_var.set(config.ad_links.marquee)
        self.animation_link_var.set(config.ad_links.animation)
        self.cta_link_var.set(getattr(config.ad_links, "cta", ""))

        self.layout_var.set(self.LAYOUT_VALUE_TO_LABEL.get(config.ad_display.layout_mode, "背景广告图"))
        self.marquee_enabled_var.set(config.ad_display.marquee_enabled)
        self.animation_enabled_var.set(config.ad_display.animation_enabled)
        self.rainbow_enabled_var.set(config.ad_display.rainbow_enabled)
        self.pulse_enabled_var.set(config.ad_display.pulse_enabled)
        self.badge_enabled_var.set(config.ad_display.badge_enabled)
        self.background_title_enabled_var.set(config.ad_display.background_title_enabled)
        self.badge_text_var.set(config.ad_display.badge_text)
        self.marquee_speed_var.set(str(config.ad_display.marquee_speed))
        self.background_height_var.set(str(config.ad_display.background_height))
        self.image_rotation_var.set(str(config.ad_display.image_rotation_seconds))
        self.background_ratio_width_var.set(str(config.ad_display.background_image_ratio.width))
        self.background_ratio_height_var.set(str(config.ad_display.background_image_ratio.height))
        self.card_ratio_width_var.set(str(config.ad_display.card_image_ratio.width))
        self.card_ratio_height_var.set(str(config.ad_display.card_image_ratio.height))
        self.border_flash_enabled_var.set(config.ad_display.border_flash_enabled)
        self.border_flash_width_var.set(str(config.ad_display.border_flash_width))
        self.border_flash_interval_var.set(str(config.ad_display.border_flash_interval_ms))
        self.border_flash_colors_var.set(", ".join(config.ad_display.border_flash_colors))
        self.background_element_positions = self.clone_background_positions(config.ad_display.background_element_positions)

        self.enhancements_enabled_var.set(config.ad_enhancements.enabled)
        self.ad_tag_enabled_var.set(config.ad_enhancements.ad_tag_enabled)
        self.ad_tag_text_var.set(config.ad_enhancements.ad_tag_text)
        self.countdown_enabled_var.set(config.ad_enhancements.countdown_enabled)
        self.countdown_prefix_var.set(config.ad_enhancements.countdown_prefix)
        self.countdown_minutes_var.set(str(config.ad_enhancements.countdown_minutes))
        self.progress_enabled_var.set(config.ad_enhancements.progress_enabled)
        self.progress_text_var.set(config.ad_enhancements.progress_text)
        self.progress_value_var.set(str(config.ad_enhancements.progress_value))
        self.cta_enabled_var.set(config.ad_enhancements.cta_enabled)
        self.cta_text_var.set(config.ad_enhancements.cta_text)
        self.disclaimer_enabled_var.set(config.ad_enhancements.disclaimer_enabled)
        self.disclaimer_text_var.set(config.ad_enhancements.disclaimer_text)
        self.ad_tag_font_size_var.set(str(config.enhancement_style.ad_tag.font_size))
        self.ad_tag_height_var.set(str(config.enhancement_style.ad_tag.block_height))
        self.countdown_font_size_var.set(str(config.enhancement_style.countdown.font_size))
        self.countdown_height_var.set(str(config.enhancement_style.countdown.block_height))
        self.progress_font_size_var.set(str(config.enhancement_style.progress.font_size))
        self.progress_height_var.set(str(config.enhancement_style.progress.block_height))
        self.disclaimer_font_size_var.set(str(config.enhancement_style.disclaimer.font_size))
        self.disclaimer_height_var.set(str(config.enhancement_style.disclaimer.block_height))
        self.cta_font_size_var.set(str(config.enhancement_style.cta.font_size))
        self.cta_height_var.set(str(config.enhancement_style.cta.block_height))

        self.title_font_family_var.set(config.text_style.title_font_family)
        self.marquee_font_family_var.set(config.text_style.marquee_font_family)
        self.animation_font_family_var.set(config.text_style.animation_font_family)
        self.title_size_var.set(str(config.text_style.title_size))
        self.marquee_size_var.set(str(config.text_style.marquee_size))
        self.animation_size_var.set(str(config.text_style.animation_size))
        self.title_color_var.set(config.text_style.title_color)
        self.marquee_color_var.set(config.text_style.marquee_color)
        self.animation_color_var.set(config.text_style.animation_color)
        self.ad_background_var.set(config.text_style.ad_background)
        self.background_title_color_var.set(config.text_style.background_title_color)
        self.card_title_color_var.set(config.text_style.card_title_color)
        self.text_shadow_color_var.set(config.text_style.text_shadow_color)
        self.rainbow_colors_var.set(", ".join(config.text_style.rainbow_colors))

        self.image_paths = list(config.ad_images)
        self.image_crop_settings = {
            normalize_asset_key(path): {
                "background": {
                    "focus_x": crop.background.focus_x,
                    "focus_y": crop.background.focus_y,
                    "zoom": crop.background.zoom,
                    "ratio_width": crop.background.ratio_width,
                    "ratio_height": crop.background.ratio_height,
                },
                "card": {
                    "focus_x": crop.card.focus_x,
                    "focus_y": crop.card.focus_y,
                    "zoom": crop.card.zoom,
                    "ratio_width": crop.card.ratio_width,
                    "ratio_height": crop.card.ratio_height,
                },
            }
            for path, crop in config.ad_image_crops.items()
        }
        self.refresh_image_list()

        self.template_enabled_var.set(config.template_library.enabled)
        self.template_id_var.set(self.template_id_to_display.get(config.template_library.template_id, self.template_presets[0].name))
        self.template_apply_text_var.set(config.template_library.apply_text)
        self.template_apply_style_var.set(config.template_library.apply_style)
        self.template_apply_layout_var.set(config.template_library.apply_layout)
        self.template_apply_images_var.set(config.template_library.apply_images)
        self.template_apply_enhancements_var.set(config.template_library.apply_enhancements)

        self.profiles_enabled_var.set(config.profiles.enabled)
        self.active_profile_var.set(config.profiles.active_profile)
        self.profile_name_var.set(config.profiles.active_profile)
        self.profile_store = {
            name: ProfileEntry(name=entry.name, payload=copy.deepcopy(entry.payload))
            for name, entry in config.profiles.items.items()
        }
        self.refresh_profile_list()

        self.d_ctrl.set(config.disguise_hotkey.ctrl)
        self.d_alt.set(config.disguise_hotkey.alt)
        self.d_shift.set(config.disguise_hotkey.shift)
        self.d_char.set(config.disguise_hotkey.char)
        self.b_ctrl.set(config.boss_key.ctrl)
        self.b_alt.set(config.boss_key.alt)
        self.b_shift.set(config.boss_key.shift)
        self.b_char.set(config.boss_key.char)
        self.auto_mute_var.set(config.auto_mute_on_hide)

        self.refresh_template_description()
        self.update_target_summary()
        self.update_layout_segments()
        self.update_preview()

    def load_external_config(self, config):
        self.apply_config_to_form(config)
        self.diagnostics_loaded = False

    def refresh_diagnostics(self):
        config = self.collect_form_config(import_images=False, validate_hotkeys=False)
        if not config:
            return
        self.diagnostic_results = self.app.diagnostic_service.run_checks(config)
        self.populate_diagnostic_results()
        self.diagnostics_loaded = True

    def populate_diagnostic_results(self):
        if not self.diagnostic_tree:
            return
        self.diagnostic_items = {}
        for item in self.diagnostic_tree.get_children():
            self.diagnostic_tree.delete(item)
        counts = {"ok": 0, "warn": 0, "error": 0, "info": 0}
        for result in self.diagnostic_results:
            counts[result.status] = counts.get(result.status, 0) + 1
            item_id = self.diagnostic_tree.insert("", "end", values=(self.STATUS_LABELS.get(result.status, result.status), f"{result.label}: {result.summary}"))
            self.diagnostic_items[item_id] = result
        self.diagnostic_summary_var.set(f"正常 {counts['ok']} | 警告 {counts['warn']} | 错误 {counts['error']} | 信息 {counts['info']}")
        if self.diagnostic_tree.get_children():
            first_item = self.diagnostic_tree.get_children()[0]
            self.diagnostic_tree.selection_set(first_item)
            self.on_diagnostic_selected()
        else:
            self.set_diagnostic_details("没有诊断结果。")

    def on_diagnostic_selected(self, event=None):
        if not self.diagnostic_tree:
            return
        selected = self.diagnostic_tree.selection()
        if not selected:
            self.set_diagnostic_details("请选择一条诊断结果。")
            return
        result = self.diagnostic_items.get(selected[0])
        if not result:
            self.set_diagnostic_details("未找到这条诊断结果的详情。")
            return
        details = f"[{self.STATUS_LABELS.get(result.status, result.status)}] {result.label}\n{result.summary}\n\n{result.details}"
        self.set_diagnostic_details(details)

    def set_diagnostic_details(self, text):
        if not self.diagnostic_details:
            return
        self.diagnostic_details.configure(state="normal")
        self.diagnostic_details.delete("1.0", tk.END)
        self.diagnostic_details.insert("1.0", text)
        self.diagnostic_details.configure(state="disabled")

    def open_path(self, path):
        try:
            os.startfile(path)
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc), parent=self)

    def open_config_file(self):
        self.open_path(os.path.abspath(CONFIG_FILE))

    def open_log_file(self):
        self.open_path(os.path.abspath(LOG_FILE))

    def open_asset_directory(self):
        asset_path = resolve_asset_path("assets")
        if not os.path.exists(asset_path):
            asset_path = os.path.dirname(asset_path)
        self.open_path(asset_path)

    def save_settings(self):
        config = self.prepare_config_for_save(restart=False)
        if not config:
            return
        self.app.apply_settings(config)
        self.apply_config_to_form(self.app.app_config)
        self.diagnostics_loaded = False
        messagebox.showinfo("已保存", "配置已保存。热键修改仍需重启后生效。", parent=self)

    def save_and_restart(self):
        config = self.prepare_config_for_save(restart=True)
        if not config:
            return
        self.app.apply_settings(config)
        messagebox.showinfo("已保存", "配置已保存，程序将立即重启。", parent=self)
        self.app.restart_app()
