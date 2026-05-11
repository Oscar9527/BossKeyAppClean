import copy
from dataclasses import dataclass, field

from .constants import CONFIG_VERSION, DEFAULT_AD_FONT, DEFAULT_AD_IMAGES, DEFAULT_RAINBOW_COLORS


@dataclass
class AspectRatioConfig:
    width: int = 24
    height: int = 5


@dataclass
class ElementPositionConfig:
    x: float = 0.0
    y: float = 0.0


@dataclass
class BackgroundElementPositionsConfig:
    title: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.03, y=0.24))
    marquee: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.03, y=0.58))
    animation: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.50, y=0.78))
    badge: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.88, y=0.34))
    ad_tag: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.02, y=0.10))
    countdown: ElementPositionConfig = field(default_factory=lambda: ElementPositionConfig(x=0.82, y=0.10))


@dataclass
class TargetWindowConfig:
    process_name: str = "chrome.exe"
    window_title: str = ""
    window_class: str = ""
    pid: int | None = None

    def has_criteria(self) -> bool:
        return bool(self.process_name or self.window_title or self.window_class or self.pid)


@dataclass
class AdLinksConfig:
    title: str = ""
    marquee: str = ""
    animation: str = ""
    cta: str = ""


@dataclass
class OverlayImageConfig:
    enabled: bool = False
    image_path: str = ""
    fit_mode: str = "cover"


@dataclass
class AdDisplayConfig:
    layout_mode: str = "background"
    marquee_enabled: bool = True
    animation_enabled: bool = True
    rainbow_enabled: bool = True
    pulse_enabled: bool = True
    badge_enabled: bool = True
    background_title_enabled: bool = False
    badge_text: str = "限时福利"
    marquee_speed: int = 2
    background_height: int = 120
    image_rotation_seconds: int = 5
    background_image_ratio: AspectRatioConfig = field(default_factory=AspectRatioConfig)
    card_image_ratio: AspectRatioConfig = field(default_factory=lambda: AspectRatioConfig(width=12, height=7))
    border_flash_enabled: bool = True
    border_flash_width: int = 3
    border_flash_interval_ms: int = 180
    border_flash_colors: list[str] = field(default_factory=lambda: list(DEFAULT_RAINBOW_COLORS))
    background_element_positions: BackgroundElementPositionsConfig = field(default_factory=BackgroundElementPositionsConfig)


@dataclass
class AdEnhancementConfig:
    enabled: bool = False
    ad_tag_enabled: bool = True
    ad_tag_text: str = "广告"
    countdown_enabled: bool = True
    countdown_prefix: str = "倒计时"
    countdown_minutes: int = 15
    progress_enabled: bool = True
    progress_text: str = "领取进度"
    progress_value: int = 72
    cta_enabled: bool = True
    cta_text: str = "立即领取"
    disclaimer_enabled: bool = True
    disclaimer_text: str = "* 预览内容仅供展示"


@dataclass
class EnhancementBlockStyleConfig:
    font_size: int
    block_height: int


@dataclass
class EnhancementStyleConfig:
    ad_tag: EnhancementBlockStyleConfig = field(default_factory=lambda: EnhancementBlockStyleConfig(font_size=10, block_height=24))
    countdown: EnhancementBlockStyleConfig = field(default_factory=lambda: EnhancementBlockStyleConfig(font_size=10, block_height=24))
    progress: EnhancementBlockStyleConfig = field(default_factory=lambda: EnhancementBlockStyleConfig(font_size=10, block_height=36))
    disclaimer: EnhancementBlockStyleConfig = field(default_factory=lambda: EnhancementBlockStyleConfig(font_size=8, block_height=22))
    cta: EnhancementBlockStyleConfig = field(default_factory=lambda: EnhancementBlockStyleConfig(font_size=11, block_height=34))


@dataclass
class TextStyleConfig:
    font_family: str = DEFAULT_AD_FONT
    title_font_family: str = DEFAULT_AD_FONT
    marquee_font_family: str = DEFAULT_AD_FONT
    animation_font_family: str = DEFAULT_AD_FONT
    title_size: int = 18
    marquee_size: int = 22
    animation_size: int = 18
    title_color: str = "#FFFFFF"
    marquee_color: str = "#FFEB3B"
    animation_color: str = "#FF2A2A"
    ad_background: str = "#FFFFFF"
    background_title_color: str = "#FFD54F"
    card_title_color: str = "#1F2937"
    text_shadow_color: str = "#101010"
    rainbow_colors: list[str] = field(default_factory=lambda: list(DEFAULT_RAINBOW_COLORS))


@dataclass
class HotkeyConfig:
    ctrl: bool = False
    alt: bool = True
    shift: bool = False
    char: str = "Q"


@dataclass
class ImageCropPresetConfig:
    focus_x: float = 0.5
    focus_y: float = 0.5
    zoom: float = 1.0
    ratio_width: int | None = None
    ratio_height: int | None = None


@dataclass
class ImageCropConfig:
    background: ImageCropPresetConfig = field(default_factory=ImageCropPresetConfig)
    card: ImageCropPresetConfig = field(default_factory=ImageCropPresetConfig)


@dataclass
class TemplateLibraryConfig:
    enabled: bool = False
    template_id: str = "custom"
    apply_text: bool = True
    apply_style: bool = True
    apply_layout: bool = True
    apply_images: bool = False
    apply_enhancements: bool = True


@dataclass
class ProfileEntry:
    name: str
    payload: dict = field(default_factory=dict)


@dataclass
class ProfilesConfig:
    enabled: bool = False
    active_profile: str = ""
    items: dict[str, ProfileEntry] = field(default_factory=dict)


@dataclass
class AppConfig:
    config_version: int = CONFIG_VERSION
    target: TargetWindowConfig = field(default_factory=TargetWindowConfig)
    ad_title: str = "游戏广告"
    ad_text: str = "开局一条鲲，升级全靠吞"
    animation_text: str = ">> 点击领取新手大礼包 <<"
    ad_links: AdLinksConfig = field(default_factory=AdLinksConfig)
    overlay_image: OverlayImageConfig = field(default_factory=OverlayImageConfig)
    ad_display: AdDisplayConfig = field(default_factory=AdDisplayConfig)
    ad_enhancements: AdEnhancementConfig = field(default_factory=AdEnhancementConfig)
    enhancement_style: EnhancementStyleConfig = field(default_factory=EnhancementStyleConfig)
    text_style: TextStyleConfig = field(default_factory=TextStyleConfig)
    ad_images: list[str] = field(default_factory=lambda: list(DEFAULT_AD_IMAGES))
    ad_image_crops: dict[str, ImageCropConfig] = field(default_factory=dict)
    template_library: TemplateLibraryConfig = field(default_factory=TemplateLibraryConfig)
    profiles: ProfilesConfig = field(default_factory=ProfilesConfig)
    disguise_hotkey: HotkeyConfig = field(default_factory=HotkeyConfig)
    boss_key: HotkeyConfig = field(default_factory=lambda: HotkeyConfig(char="W"))
    overlay_hotkey: HotkeyConfig = field(default_factory=lambda: HotkeyConfig(char="E"))
    auto_mute_on_hide: bool = True

    def to_profile_payload(self) -> dict:
        payload = self.to_dict()
        payload.pop("profiles", None)
        return payload

    def to_dict(self) -> dict:
        return {
            "config_version": self.config_version,
            "target_process_name": self.target.process_name,
            "target_window_title": self.target.window_title,
            "target_window_class": self.target.window_class,
            "target_pid": self.target.pid,
            "ad_title": self.ad_title,
            "ad_text": self.ad_text,
            "animation_text": self.animation_text,
            "ad_links": {
                "title": self.ad_links.title,
                "marquee": self.ad_links.marquee,
                "animation": self.ad_links.animation,
                "cta": self.ad_links.cta,
            },
            "overlay_image": {
                "enabled": self.overlay_image.enabled,
                "image_path": self.overlay_image.image_path,
                "fit_mode": self.overlay_image.fit_mode,
            },
            "ad_display": {
                "layout_mode": self.ad_display.layout_mode,
                "marquee_enabled": self.ad_display.marquee_enabled,
                "animation_enabled": self.ad_display.animation_enabled,
                "rainbow_enabled": self.ad_display.rainbow_enabled,
                "pulse_enabled": self.ad_display.pulse_enabled,
                "badge_enabled": self.ad_display.badge_enabled,
                "background_title_enabled": self.ad_display.background_title_enabled,
                "badge_text": self.ad_display.badge_text,
                "marquee_speed": self.ad_display.marquee_speed,
                "background_height": self.ad_display.background_height,
                "image_rotation_seconds": self.ad_display.image_rotation_seconds,
                "background_image_ratio": {
                    "width": self.ad_display.background_image_ratio.width,
                    "height": self.ad_display.background_image_ratio.height,
                },
                "card_image_ratio": {
                    "width": self.ad_display.card_image_ratio.width,
                    "height": self.ad_display.card_image_ratio.height,
                },
                "border_flash_enabled": self.ad_display.border_flash_enabled,
                "border_flash_width": self.ad_display.border_flash_width,
                "border_flash_interval_ms": self.ad_display.border_flash_interval_ms,
                "border_flash_colors": list(self.ad_display.border_flash_colors),
                "background_element_positions": {
                    "title": {
                        "x": self.ad_display.background_element_positions.title.x,
                        "y": self.ad_display.background_element_positions.title.y,
                    },
                    "marquee": {
                        "x": self.ad_display.background_element_positions.marquee.x,
                        "y": self.ad_display.background_element_positions.marquee.y,
                    },
                    "animation": {
                        "x": self.ad_display.background_element_positions.animation.x,
                        "y": self.ad_display.background_element_positions.animation.y,
                    },
                    "badge": {
                        "x": self.ad_display.background_element_positions.badge.x,
                        "y": self.ad_display.background_element_positions.badge.y,
                    },
                    "ad_tag": {
                        "x": self.ad_display.background_element_positions.ad_tag.x,
                        "y": self.ad_display.background_element_positions.ad_tag.y,
                    },
                    "countdown": {
                        "x": self.ad_display.background_element_positions.countdown.x,
                        "y": self.ad_display.background_element_positions.countdown.y,
                    },
                },
            },
            "ad_enhancements": {
                "enabled": self.ad_enhancements.enabled,
                "ad_tag_enabled": self.ad_enhancements.ad_tag_enabled,
                "ad_tag_text": self.ad_enhancements.ad_tag_text,
                "countdown_enabled": self.ad_enhancements.countdown_enabled,
                "countdown_prefix": self.ad_enhancements.countdown_prefix,
                "countdown_minutes": self.ad_enhancements.countdown_minutes,
                "progress_enabled": self.ad_enhancements.progress_enabled,
                "progress_text": self.ad_enhancements.progress_text,
                "progress_value": self.ad_enhancements.progress_value,
                "cta_enabled": self.ad_enhancements.cta_enabled,
                "cta_text": self.ad_enhancements.cta_text,
                "disclaimer_enabled": self.ad_enhancements.disclaimer_enabled,
                "disclaimer_text": self.ad_enhancements.disclaimer_text,
            },
            "enhancement_style": {
                "ad_tag": {
                    "font_size": self.enhancement_style.ad_tag.font_size,
                    "block_height": self.enhancement_style.ad_tag.block_height,
                },
                "countdown": {
                    "font_size": self.enhancement_style.countdown.font_size,
                    "block_height": self.enhancement_style.countdown.block_height,
                },
                "progress": {
                    "font_size": self.enhancement_style.progress.font_size,
                    "block_height": self.enhancement_style.progress.block_height,
                },
                "disclaimer": {
                    "font_size": self.enhancement_style.disclaimer.font_size,
                    "block_height": self.enhancement_style.disclaimer.block_height,
                },
                "cta": {
                    "font_size": self.enhancement_style.cta.font_size,
                    "block_height": self.enhancement_style.cta.block_height,
                },
            },
            "text_style": {
                "font_family": self.text_style.font_family,
                "title_font_family": self.text_style.title_font_family,
                "marquee_font_family": self.text_style.marquee_font_family,
                "animation_font_family": self.text_style.animation_font_family,
                "title_size": self.text_style.title_size,
                "marquee_size": self.text_style.marquee_size,
                "animation_size": self.text_style.animation_size,
                "title_color": self.text_style.title_color,
                "marquee_color": self.text_style.marquee_color,
                "animation_color": self.text_style.animation_color,
                "ad_background": self.text_style.ad_background,
                "background_title_color": self.text_style.background_title_color,
                "card_title_color": self.text_style.card_title_color,
                "text_shadow_color": self.text_style.text_shadow_color,
                "rainbow_colors": list(self.text_style.rainbow_colors),
            },
            "ad_images": list(self.ad_images),
            "ad_image_crops": {
                path: {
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
                for path, crop in self.ad_image_crops.items()
            },
            "template_library": {
                "enabled": self.template_library.enabled,
                "template_id": self.template_library.template_id,
                "apply_text": self.template_library.apply_text,
                "apply_style": self.template_library.apply_style,
                "apply_layout": self.template_library.apply_layout,
                "apply_images": self.template_library.apply_images,
                "apply_enhancements": self.template_library.apply_enhancements,
            },
            "profiles": {
                "enabled": self.profiles.enabled,
                "active_profile": self.profiles.active_profile,
                "items": {
                    name: {
                        "name": entry.name,
                        "payload": copy.deepcopy(entry.payload),
                    }
                    for name, entry in self.profiles.items.items()
                },
            },
            "disguise_hotkey": {
                "ctrl": self.disguise_hotkey.ctrl,
                "alt": self.disguise_hotkey.alt,
                "shift": self.disguise_hotkey.shift,
                "char": self.disguise_hotkey.char,
            },
            "boss_key": {
                "ctrl": self.boss_key.ctrl,
                "alt": self.boss_key.alt,
                "shift": self.boss_key.shift,
                "char": self.boss_key.char,
            },
            "overlay_hotkey": {
                "ctrl": self.overlay_hotkey.ctrl,
                "alt": self.overlay_hotkey.alt,
                "shift": self.overlay_hotkey.shift,
                "char": self.overlay_hotkey.char,
            },
            "auto_mute_on_hide": self.auto_mute_on_hide,
        }


@dataclass
class WindowMatch:
    hwnd: int
    pid: int
    process_name: str
    title: str
    class_name: str
    score: int = 0


@dataclass
class WindowSession:
    match: WindowMatch
    original_parent: int | None
    original_style: int | None
    original_ex_style: int | None
    original_rect: tuple[int, int, int, int] | None


@dataclass
class DiagnosticResult:
    key: str
    label: str
    status: str
    summary: str
    details: str
