import copy
import json
import os

from .constants import CONFIG_FILE, CONFIG_VERSION, DEFAULT_RAINBOW_COLORS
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
    OverlayImageConfig,
    ProfileEntry,
    ProfilesConfig,
    TargetWindowConfig,
    TemplateLibraryConfig,
    TextStyleConfig,
)
from .templates import TEMPLATE_PRESET_BY_ID, get_template_patch
from .utils import (
    deep_merge_dict,
    normalize_asset_key,
    normalize_hex_color,
    normalize_url,
    parse_color_list,
    resolve_asset_path,
    safe_float,
    safe_int,
)


VALID_LAYOUT_MODES = {"text_only", "background", "card"}
VALID_TEMPLATE_IDS = set(TEMPLATE_PRESET_BY_ID)
VALID_OVERLAY_FIT_MODES = {"cover", "contain", "stretch"}


def get_default_config() -> AppConfig:
    return AppConfig()


def _coerce_hotkey_config(value, fallback: HotkeyConfig) -> HotkeyConfig:
    value = value or {}
    return HotkeyConfig(
        ctrl=bool(value.get("ctrl", fallback.ctrl)),
        alt=bool(value.get("alt", fallback.alt)),
        shift=bool(value.get("shift", fallback.shift)),
        char=str(value.get("char", fallback.char)).strip().upper() or fallback.char,
    )


def _coerce_aspect_ratio_config(value, fallback: AspectRatioConfig) -> AspectRatioConfig:
    value = value or {}
    return AspectRatioConfig(
        width=safe_int(value.get("width"), fallback.width, 1, 100),
        height=safe_int(value.get("height"), fallback.height, 1, 100),
    )


def _coerce_element_position(value, fallback: ElementPositionConfig) -> ElementPositionConfig:
    value = value or {}
    return ElementPositionConfig(
        x=safe_float(value.get("x"), fallback.x, 0.0, 1.0),
        y=safe_float(value.get("y"), fallback.y, 0.0, 1.0),
    )


def _coerce_background_element_positions(value, fallback: BackgroundElementPositionsConfig) -> BackgroundElementPositionsConfig:
    value = value or {}
    return BackgroundElementPositionsConfig(
        title=_coerce_element_position(value.get("title"), fallback.title),
        marquee=_coerce_element_position(value.get("marquee"), fallback.marquee),
        animation=_coerce_element_position(value.get("animation"), fallback.animation),
        badge=_coerce_element_position(value.get("badge"), fallback.badge),
        ad_tag=_coerce_element_position(value.get("ad_tag"), fallback.ad_tag),
        countdown=_coerce_element_position(value.get("countdown"), fallback.countdown),
    )


def _coerce_crop_preset(value, fallback: ImageCropPresetConfig) -> ImageCropPresetConfig:
    value = value or {}
    ratio_width = value.get("ratio_width")
    ratio_height = value.get("ratio_height")
    if ratio_width is None or ratio_height is None:
        ratio_width = fallback.ratio_width
        ratio_height = fallback.ratio_height
    else:
        ratio_width = safe_int(ratio_width, fallback.ratio_width or 1, 1, 100)
        ratio_height = safe_int(ratio_height, fallback.ratio_height or 1, 1, 100)
    return ImageCropPresetConfig(
        focus_x=safe_float(value.get("focus_x"), fallback.focus_x, 0.0, 1.0),
        focus_y=safe_float(value.get("focus_y"), fallback.focus_y, 0.0, 1.0),
        zoom=safe_float(value.get("zoom"), fallback.zoom, 1.0, 6.0),
        ratio_width=ratio_width,
        ratio_height=ratio_height,
    )


def _coerce_image_crop_config(value) -> ImageCropConfig:
    defaults = ImageCropConfig()
    value = value or {}
    return ImageCropConfig(
        background=_coerce_crop_preset(value.get("background"), defaults.background),
        card=_coerce_crop_preset(value.get("card"), defaults.card),
    )


def _coerce_template_library_config(value, fallback: TemplateLibraryConfig) -> TemplateLibraryConfig:
    value = value or {}
    template_id = str(value.get("template_id", fallback.template_id)).strip() or fallback.template_id
    if template_id not in VALID_TEMPLATE_IDS:
        template_id = fallback.template_id
    return TemplateLibraryConfig(
        enabled=bool(value.get("enabled", fallback.enabled)),
        template_id=template_id,
        apply_text=bool(value.get("apply_text", fallback.apply_text)),
        apply_style=bool(value.get("apply_style", fallback.apply_style)),
        apply_layout=bool(value.get("apply_layout", fallback.apply_layout)),
        apply_images=bool(value.get("apply_images", fallback.apply_images)),
        apply_enhancements=bool(value.get("apply_enhancements", fallback.apply_enhancements)),
    )


def _coerce_enhancement_block_style(value, fallback: EnhancementBlockStyleConfig) -> EnhancementBlockStyleConfig:
    value = value or {}
    return EnhancementBlockStyleConfig(
        font_size=safe_int(value.get("font_size"), fallback.font_size, 8, 48),
        block_height=safe_int(value.get("block_height"), fallback.block_height, 18, 120),
    )


def _coerce_enhancement_style_config(value, fallback: EnhancementStyleConfig) -> EnhancementStyleConfig:
    value = value or {}
    return EnhancementStyleConfig(
        ad_tag=_coerce_enhancement_block_style(value.get("ad_tag"), fallback.ad_tag),
        countdown=_coerce_enhancement_block_style(value.get("countdown"), fallback.countdown),
        progress=_coerce_enhancement_block_style(value.get("progress"), fallback.progress),
        disclaimer=_coerce_enhancement_block_style(value.get("disclaimer"), fallback.disclaimer),
        cta=_coerce_enhancement_block_style(value.get("cta"), fallback.cta),
    )


def _coerce_ad_enhancement_config(value, fallback: AdEnhancementConfig) -> AdEnhancementConfig:
    value = value or {}
    return AdEnhancementConfig(
        enabled=bool(value.get("enabled", fallback.enabled)),
        ad_tag_enabled=bool(value.get("ad_tag_enabled", fallback.ad_tag_enabled)),
        ad_tag_text=str(value.get("ad_tag_text", fallback.ad_tag_text)).strip() or fallback.ad_tag_text,
        countdown_enabled=bool(value.get("countdown_enabled", fallback.countdown_enabled)),
        countdown_prefix=str(value.get("countdown_prefix", fallback.countdown_prefix)).strip() or fallback.countdown_prefix,
        countdown_minutes=safe_int(value.get("countdown_minutes"), fallback.countdown_minutes, 1, 240),
        progress_enabled=bool(value.get("progress_enabled", fallback.progress_enabled)),
        progress_text=str(value.get("progress_text", fallback.progress_text)).strip() or fallback.progress_text,
        progress_value=safe_int(value.get("progress_value"), fallback.progress_value, 0, 100),
        cta_enabled=bool(value.get("cta_enabled", fallback.cta_enabled)),
        cta_text=str(value.get("cta_text", fallback.cta_text)).strip() or fallback.cta_text,
        disclaimer_enabled=bool(value.get("disclaimer_enabled", fallback.disclaimer_enabled)),
        disclaimer_text=str(value.get("disclaimer_text", fallback.disclaimer_text)).strip() or fallback.disclaimer_text,
    )


def _coerce_profile_items(raw_items) -> dict[str, ProfileEntry]:
    items = {}
    if not isinstance(raw_items, dict):
        return items

    for raw_name, raw_value in raw_items.items():
        profile_name = str(raw_name or "").strip()
        if not profile_name:
            continue

        payload = {}
        entry_name = profile_name
        if isinstance(raw_value, dict):
            entry_name = str(raw_value.get("name", profile_name)).strip() or profile_name
            if "payload" in raw_value and isinstance(raw_value.get("payload"), dict):
                payload = copy.deepcopy(raw_value.get("payload") or {})
            else:
                payload = copy.deepcopy(raw_value)
        items[entry_name] = ProfileEntry(name=entry_name, payload=payload)

    return items


def _coerce_profiles_config(value, fallback: ProfilesConfig) -> ProfilesConfig:
    value = value or {}
    items = _coerce_profile_items(value.get("items", {}))
    active_profile = str(value.get("active_profile", fallback.active_profile)).strip()
    if active_profile not in items:
        active_profile = ""
    return ProfilesConfig(
        enabled=bool(value.get("enabled", fallback.enabled)),
        active_profile=active_profile,
        items=items,
    )


def normalize_config(config) -> AppConfig:
    if isinstance(config, AppConfig):
        raw_config = config.to_dict()
    else:
        raw_config = config or {}

    defaults = get_default_config()
    merged = deep_merge_dict(defaults.to_dict(), raw_config)

    target = TargetWindowConfig(
        process_name=str(merged.get("target_process_name", defaults.target.process_name)).strip(),
        window_title=str(merged.get("target_window_title", defaults.target.window_title)).strip(),
        window_class=str(merged.get("target_window_class", defaults.target.window_class)).strip(),
        pid=safe_int(merged.get("target_pid"), 0, 0) or None,
    )

    ad_links_value = merged.get("ad_links", {}) or {}
    ad_links = AdLinksConfig(
        title=normalize_url(ad_links_value.get("title", defaults.ad_links.title)),
        marquee=normalize_url(ad_links_value.get("marquee", defaults.ad_links.marquee)),
        animation=normalize_url(ad_links_value.get("animation", defaults.ad_links.animation)),
        cta=normalize_url(ad_links_value.get("cta", defaults.ad_links.cta)),
    )
    overlay_value = merged.get("overlay_image", {}) or {}
    overlay_path = normalize_asset_key(overlay_value.get("image_path", defaults.overlay_image.image_path))
    if overlay_path and not os.path.exists(resolve_asset_path(overlay_path)):
        overlay_path = ""
    overlay_fit_mode = str(overlay_value.get("fit_mode", defaults.overlay_image.fit_mode)).strip().lower()
    if overlay_fit_mode not in VALID_OVERLAY_FIT_MODES:
        overlay_fit_mode = defaults.overlay_image.fit_mode
    overlay_image = OverlayImageConfig(
        enabled=bool(overlay_value.get("enabled", defaults.overlay_image.enabled)) and bool(overlay_path),
        image_path=overlay_path,
        fit_mode=overlay_fit_mode,
    )

    display_value = merged.get("ad_display", {}) or {}
    layout_mode = str(display_value.get("layout_mode", defaults.ad_display.layout_mode)).strip().lower()
    if layout_mode not in VALID_LAYOUT_MODES:
        layout_mode = defaults.ad_display.layout_mode
    ad_display = AdDisplayConfig(
        layout_mode=layout_mode,
        marquee_enabled=bool(display_value.get("marquee_enabled", defaults.ad_display.marquee_enabled)),
        animation_enabled=bool(display_value.get("animation_enabled", defaults.ad_display.animation_enabled)),
        rainbow_enabled=bool(display_value.get("rainbow_enabled", defaults.ad_display.rainbow_enabled)),
        pulse_enabled=bool(display_value.get("pulse_enabled", defaults.ad_display.pulse_enabled)),
        badge_enabled=bool(display_value.get("badge_enabled", defaults.ad_display.badge_enabled)),
        background_title_enabled=bool(display_value.get("background_title_enabled", defaults.ad_display.background_title_enabled)),
        badge_text=str(display_value.get("badge_text", defaults.ad_display.badge_text)).strip() or defaults.ad_display.badge_text,
        marquee_speed=safe_int(display_value.get("marquee_speed"), defaults.ad_display.marquee_speed, 1, 20),
        background_height=safe_int(display_value.get("background_height"), defaults.ad_display.background_height, 80, 260),
        image_rotation_seconds=safe_int(display_value.get("image_rotation_seconds"), defaults.ad_display.image_rotation_seconds, 1, 3600),
        background_image_ratio=_coerce_aspect_ratio_config(display_value.get("background_image_ratio"), defaults.ad_display.background_image_ratio),
        card_image_ratio=_coerce_aspect_ratio_config(display_value.get("card_image_ratio"), defaults.ad_display.card_image_ratio),
        border_flash_enabled=bool(display_value.get("border_flash_enabled", defaults.ad_display.border_flash_enabled)),
        border_flash_width=safe_int(display_value.get("border_flash_width"), defaults.ad_display.border_flash_width, 1, 12),
        border_flash_interval_ms=safe_int(display_value.get("border_flash_interval_ms"), defaults.ad_display.border_flash_interval_ms, 60, 2000),
        border_flash_colors=parse_color_list(display_value.get("border_flash_colors"), defaults.ad_display.border_flash_colors),
        background_element_positions=_coerce_background_element_positions(
            display_value.get("background_element_positions"),
            defaults.ad_display.background_element_positions,
        ),
    )

    text_style_value = merged.get("text_style", {}) or {}
    rainbow_colors = parse_color_list(text_style_value.get("rainbow_colors"), DEFAULT_RAINBOW_COLORS)
    text_style = TextStyleConfig(
        font_family=str(text_style_value.get("font_family", defaults.text_style.font_family)).strip() or defaults.text_style.font_family,
        title_font_family=str(text_style_value.get("title_font_family", defaults.text_style.title_font_family)).strip() or defaults.text_style.title_font_family,
        marquee_font_family=str(text_style_value.get("marquee_font_family", defaults.text_style.marquee_font_family)).strip() or defaults.text_style.marquee_font_family,
        animation_font_family=str(text_style_value.get("animation_font_family", defaults.text_style.animation_font_family)).strip() or defaults.text_style.animation_font_family,
        title_size=safe_int(text_style_value.get("title_size"), defaults.text_style.title_size, 8, 72),
        marquee_size=safe_int(text_style_value.get("marquee_size"), defaults.text_style.marquee_size, 8, 72),
        animation_size=safe_int(text_style_value.get("animation_size"), defaults.text_style.animation_size, 8, 72),
        title_color=normalize_hex_color(text_style_value.get("title_color"), defaults.text_style.title_color),
        marquee_color=normalize_hex_color(text_style_value.get("marquee_color"), defaults.text_style.marquee_color),
        animation_color=normalize_hex_color(text_style_value.get("animation_color"), defaults.text_style.animation_color),
        ad_background=normalize_hex_color(text_style_value.get("ad_background"), defaults.text_style.ad_background),
        background_title_color=normalize_hex_color(text_style_value.get("background_title_color"), defaults.text_style.background_title_color),
        card_title_color=normalize_hex_color(text_style_value.get("card_title_color"), defaults.text_style.card_title_color),
        text_shadow_color=normalize_hex_color(text_style_value.get("text_shadow_color"), defaults.text_style.text_shadow_color),
        rainbow_colors=rainbow_colors,
    )

    ad_images = [
        normalize_asset_key(path)
        for path in merged.get("ad_images", [])
        if path and os.path.exists(resolve_asset_path(path))
    ]
    if not ad_images and ad_display.layout_mode != "text_only":
        ad_images = list(defaults.ad_images)

    raw_crop_map = merged.get("ad_image_crops", {}) or {}
    normalized_raw_crop_map = {
        normalize_asset_key(path): value
        for path, value in raw_crop_map.items()
    }
    ad_image_crops = {}
    for path in ad_images:
        normalized_key = normalize_asset_key(path)
        crop_value = normalized_raw_crop_map.get(normalized_key)
        if crop_value is None:
            continue
        ad_image_crops[normalized_key] = _coerce_image_crop_config(crop_value)

    ad_enhancements = _coerce_ad_enhancement_config(merged.get("ad_enhancements"), defaults.ad_enhancements)
    enhancement_style = _coerce_enhancement_style_config(merged.get("enhancement_style"), defaults.enhancement_style)
    template_library = _coerce_template_library_config(merged.get("template_library"), defaults.template_library)
    profiles = _coerce_profiles_config(merged.get("profiles"), defaults.profiles)

    return AppConfig(
        config_version=CONFIG_VERSION,
        target=target,
        ad_title=str(merged.get("ad_title", defaults.ad_title)),
        ad_text=str(merged.get("ad_text", defaults.ad_text)),
        animation_text=str(merged.get("animation_text", defaults.animation_text)),
        ad_links=ad_links,
        overlay_image=overlay_image,
        ad_display=ad_display,
        ad_enhancements=ad_enhancements,
        enhancement_style=enhancement_style,
        text_style=text_style,
        ad_images=ad_images,
        ad_image_crops=ad_image_crops,
        template_library=template_library,
        profiles=profiles,
        disguise_hotkey=_coerce_hotkey_config(merged.get("disguise_hotkey"), defaults.disguise_hotkey),
        boss_key=_coerce_hotkey_config(merged.get("boss_key"), defaults.boss_key),
        overlay_hotkey=_coerce_hotkey_config(merged.get("overlay_hotkey"), defaults.overlay_hotkey),
        auto_mute_on_hide=bool(merged.get("auto_mute_on_hide", defaults.auto_mute_on_hide)),
    )


def apply_profile_snapshot(config: AppConfig, profile_name: str) -> AppConfig:
    normalized = normalize_config(config)
    profile_entry = normalized.profiles.items.get(profile_name)
    if not profile_entry:
        return normalized

    restored = normalize_config(profile_entry.payload)
    restored.profiles = copy.deepcopy(normalized.profiles)
    restored.profiles.active_profile = profile_name
    restored.config_version = CONFIG_VERSION
    return restored


def build_runtime_config(config: AppConfig) -> AppConfig:
    normalized = normalize_config(config)
    template_cfg = normalized.template_library
    if not template_cfg.enabled or template_cfg.template_id == "custom":
        return normalized

    template_patch = get_template_patch(template_cfg.template_id)
    selected_patch = {}
    if template_cfg.apply_text:
        for key in ("ad_title", "ad_text", "animation_text"):
            if key in template_patch:
                selected_patch[key] = copy.deepcopy(template_patch[key])
    if template_cfg.apply_style and "text_style" in template_patch:
        selected_patch["text_style"] = copy.deepcopy(template_patch["text_style"])
    if template_cfg.apply_layout and "ad_display" in template_patch:
        selected_patch["ad_display"] = copy.deepcopy(template_patch["ad_display"])
    if template_cfg.apply_images and "ad_images" in template_patch:
        selected_patch["ad_images"] = copy.deepcopy(template_patch["ad_images"])
    if template_cfg.apply_enhancements and "ad_enhancements" in template_patch:
        selected_patch["ad_enhancements"] = copy.deepcopy(template_patch["ad_enhancements"])

    if not selected_patch:
        return normalized

    runtime_dict = deep_merge_dict(normalized.to_dict(), selected_patch)
    return normalize_config(runtime_dict)


def load_config(path=CONFIG_FILE) -> AppConfig:
    try:
        with open(path, "r", encoding="utf-8") as config_file:
            user_config = json.load(config_file)
        return normalize_config(user_config)
    except Exception:
        return get_default_config()


def save_config(config: AppConfig, path=CONFIG_FILE):
    normalized = normalize_config(config)
    with open(path, "w", encoding="utf-8") as config_file:
        json.dump(normalized.to_dict(), config_file, indent=4, ensure_ascii=False)
