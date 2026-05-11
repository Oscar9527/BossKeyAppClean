import copy
import filecmp
import os
import shutil

from .constants import AD_ASSET_DIR, APP_DIR, ASSET_DIR, DEFAULT_AD_FONT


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


def safe_float(value, fallback, minimum=None, maximum=None):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = fallback
    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def compute_fit_size(container_width, container_height, ratio_width, ratio_height):
    container_width = max(int(container_width or 0), 1)
    container_height = max(int(container_height or 0), 1)
    ratio_width = max(int(ratio_width or 1), 1)
    ratio_height = max(int(ratio_height or 1), 1)

    scale = min(container_width / ratio_width, container_height / ratio_height)
    fit_width = max(1, int(round(ratio_width * scale)))
    fit_height = max(1, int(round(ratio_height * scale)))
    return fit_width, fit_height


def compute_cover_size(container_width, container_height, ratio_width, ratio_height):
    container_width = max(int(container_width or 0), 1)
    container_height = max(int(container_height or 0), 1)
    ratio_width = max(int(ratio_width or 1), 1)
    ratio_height = max(int(ratio_height or 1), 1)

    scale = max(container_width / ratio_width, container_height / ratio_height)
    cover_width = max(1, int(round(ratio_width * scale)))
    cover_height = max(1, int(round(ratio_height * scale)))
    return cover_width, cover_height


def compute_focused_crop_box(source_size, target_size, focus_x=0.5, focus_y=0.5, zoom=1.0):
    source_width = max(int(source_size[0] or 0), 1)
    source_height = max(int(source_size[1] or 0), 1)
    target_width = max(int(target_size[0] or 0), 1)
    target_height = max(int(target_size[1] or 0), 1)
    focus_x = safe_float(focus_x, 0.5, 0.0, 1.0)
    focus_y = safe_float(focus_y, 0.5, 0.0, 1.0)
    zoom = safe_float(zoom, 1.0, 1.0, 6.0)

    aspect_ratio = target_width / max(target_height, 1)
    if source_width / max(source_height, 1) > aspect_ratio:
        base_height = source_height
        base_width = source_height * aspect_ratio
    else:
        base_width = source_width
        base_height = source_width / aspect_ratio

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
    return left, top, right, bottom


def compute_cover_viewport_box(container_size, cover_size, focus_x=0.5, focus_y=0.5):
    container_width = max(int(container_size[0] or 0), 1)
    container_height = max(int(container_size[1] or 0), 1)
    cover_width = max(int(cover_size[0] or 0), 1)
    cover_height = max(int(cover_size[1] or 0), 1)
    focus_x = safe_float(focus_x, 0.5, 0.0, 1.0)
    focus_y = safe_float(focus_y, 0.5, 0.0, 1.0)

    overflow_x = max(cover_width - container_width, 0)
    overflow_y = max(cover_height - container_height, 0)
    left = int(round(overflow_x * focus_x))
    top = int(round(overflow_y * focus_y))
    right = min(left + container_width, cover_width)
    bottom = min(top + container_height, cover_height)
    left = max(right - container_width, 0)
    top = max(bottom - container_height, 0)
    return left, top, right, bottom


def compute_visible_cover_crop_box(source_size, container_size, ratio_size, focus_x=0.5, focus_y=0.5, zoom=1.0):
    source_width = max(int(source_size[0] or 0), 1)
    source_height = max(int(source_size[1] or 0), 1)
    container_width = max(int(container_size[0] or 0), 1)
    container_height = max(int(container_size[1] or 0), 1)
    ratio_width = max(int(ratio_size[0] or 1), 1)
    ratio_height = max(int(ratio_size[1] or 1), 1)
    focus_x = safe_float(focus_x, 0.5, 0.0, 1.0)
    focus_y = safe_float(focus_y, 0.5, 0.0, 1.0)
    zoom = safe_float(zoom, 1.0, 1.0, 6.0)

    cover_size = compute_cover_size(container_width, container_height, ratio_width, ratio_height)
    crop_left, crop_top, crop_right, crop_bottom = compute_focused_crop_box(
        (source_width, source_height),
        cover_size,
        focus_x=focus_x,
        focus_y=focus_y,
        zoom=zoom,
    )
    crop_width = max(crop_right - crop_left, 1)
    crop_height = max(crop_bottom - crop_top, 1)
    scale_x = cover_size[0] / crop_width
    scale_y = cover_size[1] / crop_height
    viewport_left, viewport_top, _, _ = compute_cover_viewport_box(
        (container_width, container_height),
        cover_size,
        focus_x=focus_x,
        focus_y=focus_y,
    )

    visible_left = crop_left + (viewport_left / max(scale_x, 1e-9))
    visible_top = crop_top + (viewport_top / max(scale_y, 1e-9))
    visible_width = container_width / max(scale_x, 1e-9)
    visible_height = container_height / max(scale_y, 1e-9)
    visible_right = visible_left + visible_width
    visible_bottom = visible_top + visible_height

    left = int(round(visible_left))
    top = int(round(visible_top))
    right = int(round(visible_right))
    bottom = int(round(visible_bottom))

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
    return left, top, right, bottom


def ratio_to_text(ratio_width, ratio_height):
    return f"{max(int(ratio_width or 1), 1)}:{max(int(ratio_height or 1), 1)}"


def normalize_asset_key(path):
    raw = str(path or "").strip()
    if not raw:
        return ""
    return os.path.normpath(raw).strip()


def read_config_value(config, key, fallback=None):
    if isinstance(config, dict):
        return config.get(key, fallback)
    return getattr(config, key, fallback)


def get_font_tuple(style_config, font_key, size_key, default_size, bold=False):
    family = read_config_value(style_config, font_key) or read_config_value(style_config, "font_family") or DEFAULT_AD_FONT
    size = safe_int(read_config_value(style_config, size_key), default_size, 8, 72)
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
        os.path.join(APP_DIR, normalized),
        os.path.join(os.getcwd(), normalized),
        os.path.join(ASSET_DIR, normalized),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[0]


def unique_path(path):
    base, ext = os.path.splitext(path)
    candidate = path
    counter = 1
    while os.path.exists(candidate):
        candidate = f"{base}-{counter}{ext}"
        counter += 1
    return candidate


def import_ad_image(path):
    if not path:
        return ""
    source = os.path.normpath(str(path))
    resolved_source = resolve_asset_path(source)
    if not os.path.exists(resolved_source):
        return source

    ad_dir = os.path.join(APP_DIR, AD_ASSET_DIR)
    os.makedirs(ad_dir, exist_ok=True)
    filename = os.path.basename(resolved_source)
    destination = os.path.join(ad_dir, filename)

    if os.path.abspath(resolved_source) != os.path.abspath(destination):
        if os.path.exists(destination) and filecmp.cmp(resolved_source, destination, shallow=False):
            return os.path.relpath(destination, APP_DIR)
        destination = unique_path(destination)
        shutil.copy2(resolved_source, destination)

    return os.path.relpath(destination, APP_DIR)


def import_ad_images(paths):
    imported_paths = []
    for path in paths:
        imported = import_ad_image(path)
        if imported and imported not in imported_paths:
            imported_paths.append(imported)
    return imported_paths


def get_selected_window_summary(target_process_name, target_title, target_class):
    parts = [target_process_name or "未选择"]
    if target_title:
        parts.append(target_title)
    if target_class:
        parts.append(target_class)
    return " | ".join(parts)
