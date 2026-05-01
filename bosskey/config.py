import json
import os

from .constants import CONFIG_FILE, DEFAULT_AD_FONT, DEFAULT_AD_IMAGES, DEFAULT_RAINBOW_COLORS
from .utils import deep_merge_dict, parse_color_list, resolve_asset_path


def get_default_config():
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
            "layout_mode": "background",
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
        "ad_images": list(DEFAULT_AD_IMAGES),
        "disguise_hotkey": {"ctrl": True, "alt": False, "shift": True, "char": "F11"},
        "boss_key": {"ctrl": True, "alt": False, "shift": True, "char": "F12"},
        "auto_mute_on_hide": True,
    }


def normalize_config(config):
    normalized = deep_merge_dict(get_default_config(), config)
    normalized["text_style"]["rainbow_colors"] = parse_color_list(
        normalized["text_style"].get("rainbow_colors"),
        DEFAULT_RAINBOW_COLORS,
    )
    ad_images = [
        path
        for path in normalized.get("ad_images", [])
        if path and os.path.exists(resolve_asset_path(path))
    ]
    layout_mode = normalized.get("ad_display", {}).get("layout_mode", "text_only")
    if not ad_images and layout_mode != "text_only":
        ad_images = list(DEFAULT_AD_IMAGES)
    normalized["ad_images"] = ad_images
    return normalized


def load_config(path=CONFIG_FILE):
    try:
        with open(path, "r", encoding="utf-8") as config_file:
            user_config = json.load(config_file)
        return normalize_config(user_config)
    except Exception:
        return get_default_config()


def save_config(config, path=CONFIG_FILE):
    with open(path, "w", encoding="utf-8") as config_file:
        json.dump(config, config_file, indent=4, ensure_ascii=False)
