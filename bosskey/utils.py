import copy
import os

from .constants import APP_DIR, ASSET_DIR, DEFAULT_AD_FONT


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
    if not all(character in "0123456789ABCDEFabcdef" for character in color[1:]):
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
    candidates = [
        os.path.join(ASSET_DIR, normalized),
        os.path.join(APP_DIR, normalized),
        os.path.join(os.getcwd(), normalized),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[0]


def get_selected_window_summary(target_process_name, target_title, target_class):
    parts = [target_process_name or "未选择"]
    if target_title:
        parts.append(target_title)
    if target_class:
        parts.append(target_class)
    return " | ".join(parts)
