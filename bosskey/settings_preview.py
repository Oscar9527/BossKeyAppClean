from dataclasses import dataclass, field

from .constants import DEFAULT_AD_FONT, DEFAULT_RAINBOW_COLORS
from .utils import clamp, compute_cover_size, normalize_hex_color, parse_color_list, ratio_to_text, safe_int


@dataclass
class PreviewRenderState:
    background_bounds: tuple[int, int, int, int] | None = None
    element_refs: dict[str, tuple[float, float]] = field(default_factory=dict)
    element_boxes: dict[str, tuple[int, int, int, int] | None] = field(default_factory=dict)
    signature: tuple | None = None


def build_preview_signature(config, background_positions, canvas_size, image_count, profile_count):
    display = config.ad_display
    style = config.text_style
    enhancements = config.ad_enhancements
    enhancement_style = config.enhancement_style
    return (
        canvas_size,
        config.ad_title,
        config.ad_text,
        config.animation_text,
        display.layout_mode,
        display.marquee_enabled,
        display.animation_enabled,
        display.badge_enabled,
        display.badge_text,
        display.background_height,
        display.border_flash_enabled,
        display.border_flash_width,
        tuple(parse_color_list(display.border_flash_colors, DEFAULT_RAINBOW_COLORS)),
        display.background_image_ratio.width,
        display.background_image_ratio.height,
        display.card_image_ratio.width,
        display.card_image_ratio.height,
        enhancements.enabled,
        enhancements.ad_tag_enabled,
        enhancements.ad_tag_text,
        enhancements.countdown_enabled,
        enhancements.countdown_prefix,
        enhancements.countdown_minutes,
        enhancements.progress_enabled,
        enhancements.progress_text,
        enhancements.progress_value,
        enhancements.cta_enabled,
        enhancements.cta_text,
        enhancements.disclaimer_enabled,
        enhancements.disclaimer_text,
        enhancement_style.ad_tag.font_size,
        enhancement_style.ad_tag.block_height,
        enhancement_style.countdown.font_size,
        enhancement_style.countdown.block_height,
        enhancement_style.progress.font_size,
        enhancement_style.progress.block_height,
        enhancement_style.disclaimer.font_size,
        enhancement_style.disclaimer.block_height,
        enhancement_style.cta.font_size,
        enhancement_style.cta.block_height,
        style.title_font_family,
        style.marquee_font_family,
        style.animation_font_family,
        style.title_size,
        style.marquee_size,
        style.animation_size,
        normalize_hex_color(style.title_color, "#FFFFFF"),
        normalize_hex_color(style.marquee_color, "#FFEB3B"),
        normalize_hex_color(style.animation_color, "#FF2A2A"),
        normalize_hex_color(style.ad_background, "#FFFFFF"),
        normalize_hex_color(style.background_title_color, "#FFFFFF"),
        normalize_hex_color(style.card_title_color, "#1F2937"),
        tuple(
            (
                key,
                round(position.get("x", 0.5), 4),
                round(position.get("y", 0.5), 4),
            )
            for key, position in sorted(background_positions.items())
        ),
        image_count,
        profile_count,
        config.template_library.enabled,
        config.template_library.template_id,
    )


def compute_dragged_background_position(element_key, event_x, event_y, drag_origin, background_bounds, bbox, current_position):
    left, top, right, bottom = background_bounds
    width = max(right - left, 1)
    height = max(bottom - top, 1)
    offset_x, offset_y = drag_origin or (0, 0)
    ref_x = event_x - offset_x
    ref_y = event_y - offset_y
    if bbox:
        box_width = max(bbox[2] - bbox[0], 1)
        box_height = max(bbox[3] - bbox[1], 1)
        if element_key == "animation":
            ref_x = clamp(ref_x, left + box_width / 2, right - box_width / 2)
            ref_y = clamp(ref_y, top + box_height / 2, bottom - box_height / 2)
        else:
            ref_x = clamp(ref_x, left, right - box_width)
            ref_y = clamp(ref_y, top, bottom - box_height)
    else:
        ref_x = clamp(ref_x, left, right)
        ref_y = clamp(ref_y, top, bottom)
    updated_position = dict(current_position)
    if element_key != "marquee":
        updated_position["x"] = round((ref_x - left) / width, 4)
    updated_position["y"] = round((ref_y - top) / height, 4)
    return updated_position


class PreviewCanvasController:
    def __init__(self, colors, layout_label_to_value, template_id_to_display):
        self.colors = colors
        self.layout_label_to_value = layout_label_to_value
        self.template_id_to_display = template_id_to_display
        self.state = PreviewRenderState()
        self.drag_element = None
        self.drag_origin = None

    def background_point(self, key, bounds, background_positions):
        left, top, right, bottom = bounds
        width = max(right - left, 1)
        height = max(bottom - top, 1)
        position = background_positions.get(key, {"x": 0.5, "y": 0.5})
        return (
            left + position["x"] * width,
            top + position["y"] * height,
        )

    def register_element(self, key, ref_point, bbox):
        self.state.element_refs[key] = ref_point
        self.state.element_boxes[key] = bbox

    def begin_drag(self, layout_label, event_x, event_y):
        if self.layout_label_to_value.get(layout_label, "background") != "background":
            return False
        if not self.state.background_bounds:
            return False
        for key, bbox in reversed(list(self.state.element_boxes.items())):
            if not bbox:
                continue
            x1, y1, x2, y2 = bbox
            if x1 <= event_x <= x2 and y1 <= event_y <= y2:
                ref_x, ref_y = self.state.element_refs.get(key, (event_x, event_y))
                self.drag_element = key
                self.drag_origin = (event_x - ref_x, event_y - ref_y)
                return True
        return False

    def update_drag(self, event_x, event_y, background_positions):
        if not self.drag_element or not self.state.background_bounds:
            return False
        key = self.drag_element
        updated_position = compute_dragged_background_position(
            key,
            event_x,
            event_y,
            self.drag_origin,
            self.state.background_bounds,
            self.state.element_boxes.get(key),
            background_positions.get(key, {"x": 0.5, "y": 0.5}),
        )
        if updated_position == background_positions.get(key):
            return False
        background_positions[key] = updated_position
        return True

    def end_drag(self):
        self.drag_element = None
        self.drag_origin = None

    def render(self, canvas, config, background_positions, image_count, profile_count, layout_label):
        width = max(canvas.winfo_width(), 680)
        height = max(canvas.winfo_height(), 200)
        signature = build_preview_signature(
            config,
            background_positions,
            (width, height),
            image_count,
            profile_count,
        )
        if signature == self.state.signature:
            return False

        canvas.delete("all")
        self.state = PreviewRenderState(signature=signature)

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
        preview_border_color = border_colors[0] if border_colors else self.colors["primary"]
        title_font = (style.title_font_family or DEFAULT_AD_FONT, safe_int(style.title_size, 15, 8, 72), "bold")
        marquee_font = (style.marquee_font_family or DEFAULT_AD_FONT, safe_int(style.marquee_size, 16, 8, 72), "bold")
        animation_font = (style.animation_font_family or DEFAULT_AD_FONT, safe_int(style.animation_size, 15, 8, 72), "bold")

        canvas.create_rectangle(0, 0, width, height, fill=self.colors["surface_alt"], outline="")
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
            canvas.create_rectangle(x1, current_y, x2, current_y + meta_height, fill=bg, outline=self.colors["border"])
            if enhancements.ad_tag_enabled:
                ad_tag_height = safe_int(enhancement_style.ad_tag.block_height, 24, 18, 120)
                ad_tag_font = safe_int(enhancement_style.ad_tag.font_size, 10, 8, 48)
                ad_tag_top = current_y + max(2, (meta_height - ad_tag_height) // 2)
                canvas.create_rectangle(x1 + 12, ad_tag_top, x1 + 12 + 54, ad_tag_top + ad_tag_height, fill=animation_color, outline="")
                canvas.create_text(x1 + 20, ad_tag_top + ad_tag_height // 2, text=enhancements.ad_tag_text[:6], fill="#FFFFFF", anchor="w", font=(style.title_font_family or DEFAULT_AD_FONT, ad_tag_font, "bold"))
            if enhancements.countdown_enabled:
                countdown_font = safe_int(enhancement_style.countdown.font_size, 10, 8, 48)
                canvas.create_text(x2 - 12, current_y + meta_height // 2, text=f"{enhancements.countdown_prefix}: {enhancements.countdown_minutes:02d}:00", fill=card_title_color, anchor="e", font=(style.title_font_family or DEFAULT_AD_FONT, countdown_font, "bold"))
            current_y += meta_height + 4

        if layout_mode == "background":
            container_height = display.background_height
            canvas.create_rectangle(x1, current_y, x2, current_y + container_height, fill=bg, outline=self.colors["border"])
            image_width, image_height = compute_cover_size(x2 - x1, container_height, display.background_image_ratio.width, display.background_image_ratio.height)
            image_left = x1 + ((x2 - x1) - image_width) // 2
            image_top = current_y + (container_height - image_height) // 2
            image_right = image_left + image_width
            image_bottom = image_top + image_height
            canvas.create_rectangle(image_left, image_top, image_right, image_bottom, fill="#1F2937", stipple="gray25", outline="")
            visible_bounds = (x1, current_y, x2, current_y + container_height)
            self.state.background_bounds = visible_bounds

            if enhancements.enabled and (enhancements.ad_tag_enabled or enhancements.countdown_enabled):
                if enhancements.ad_tag_enabled:
                    ad_tag_height = enhancement_style.ad_tag.block_height
                    ad_tag_width = max(42, len(enhancements.ad_tag_text[:6]) * (enhancement_style.ad_tag.font_size + 2))
                    ad_tag_x, ad_tag_y = self.background_point("ad_tag", visible_bounds, background_positions)
                    ad_tag_x = clamp(ad_tag_x, x1, x2 - ad_tag_width)
                    ad_tag_y = clamp(ad_tag_y, current_y, current_y + container_height - ad_tag_height)
                    tag_rect = canvas.create_rectangle(ad_tag_x, ad_tag_y, ad_tag_x + ad_tag_width, ad_tag_y + ad_tag_height, fill=animation_color, outline="")
                    canvas.create_text(ad_tag_x + 8, ad_tag_y + ad_tag_height // 2, text=enhancements.ad_tag_text[:6], fill="#FFFFFF", anchor="w", font=(style.title_font_family or DEFAULT_AD_FONT, enhancement_style.ad_tag.font_size, "bold"))
                    self.register_element("ad_tag", (ad_tag_x, ad_tag_y), canvas.bbox(tag_rect))
                if enhancements.countdown_enabled:
                    countdown_height = enhancement_style.countdown.block_height
                    countdown_label = f"{enhancements.countdown_prefix}: {enhancements.countdown_minutes:02d}:00"
                    countdown_width = max(120, len(countdown_label) * (enhancement_style.countdown.font_size + 2))
                    countdown_x, countdown_y = self.background_point("countdown", visible_bounds, background_positions)
                    countdown_x = clamp(countdown_x, x1, x2 - countdown_width)
                    countdown_y = clamp(countdown_y, current_y, current_y + container_height - countdown_height)
                    countdown_rect = canvas.create_rectangle(countdown_x, countdown_y, countdown_x + countdown_width, countdown_y + countdown_height, fill="#111827", outline="")
                    canvas.create_text(countdown_x + countdown_width - 10, countdown_y + countdown_height // 2, text=countdown_label, fill="#FFFFFF", anchor="e", font=(style.title_font_family or DEFAULT_AD_FONT, enhancement_style.countdown.font_size, "bold"))
                    self.register_element("countdown", (countdown_x, countdown_y), canvas.bbox(countdown_rect))
            if display.marquee_enabled:
                marquee_x, marquee_y = self.background_point("marquee", visible_bounds, background_positions)
                marquee_item = canvas.create_text(marquee_x, marquee_y, text=marquee, fill=marquee_color, anchor="w", font=marquee_font)
                self.register_element("marquee", (marquee_x, marquee_y), canvas.bbox(marquee_item))
            if display.animation_enabled:
                animation_x, animation_y = self.background_point("animation", visible_bounds, background_positions)
                animation_item = canvas.create_text(animation_x, animation_y, text=animation, fill=animation_color, anchor="center", font=animation_font)
                self.register_element("animation", (animation_x, animation_y), canvas.bbox(animation_item))
            if display.badge_enabled:
                badge_x, badge_y = self.background_point("badge", visible_bounds, background_positions)
                badge_x = clamp(badge_x, x1, x2 - 78)
                badge_y = clamp(badge_y, current_y, current_y + container_height - 26)
                badge_rect = canvas.create_rectangle(badge_x, badge_y, badge_x + 78, badge_y + 26, fill=self.colors["danger"], outline="")
                canvas.create_text(badge_x + 39, badge_y + 13, text=(display.badge_text or "福利")[:8], fill="#FFFFFF", font=(style.title_font_family or DEFAULT_AD_FONT, 9, "bold"))
                self.register_element("badge", (badge_x, badge_y), canvas.bbox(badge_rect))
            current_y += container_height + 10
        elif layout_mode == "card":
            card_image_height = safe_int(round(180 * display.card_image_ratio.height / max(display.card_image_ratio.width, 1)), 105, 72, 180)
            card_height = max(118, card_image_height + 24)
            canvas.create_rectangle(x1, current_y, x2, current_y + card_height, fill="#FFFFFF", outline=self.colors["border"])
            canvas.create_rectangle(x2 - 196, current_y + 12, x2 - 12, current_y + 12 + card_image_height, fill="#E5E7EB", outline="")
            canvas.create_text(x1 + 18, current_y + 28, text=title, fill=card_title_color, anchor="w", font=title_font)
            if display.marquee_enabled:
                canvas.create_text(x1 + 18, current_y + 60, text=marquee, fill=marquee_color, anchor="w", font=marquee_font)
            if display.animation_enabled:
                canvas.create_text(x1 + 18, current_y + min(card_height - 24, 92), text=animation, fill=animation_color, anchor="w", font=animation_font)
            current_y += card_height + 10
        else:
            canvas.create_rectangle(x1, current_y, x2, current_y + 110, fill=bg, outline=self.colors["border"])
            canvas.create_rectangle(x1, current_y, x2, current_y + 34, fill=self.colors["primary"], outline="")
            canvas.create_text(x1 + 16, current_y + 17, text=title, fill=title_color, anchor="w", font=title_font)
            if display.marquee_enabled:
                canvas.create_text(x1 + 18, current_y + 62, text=marquee, fill=marquee_color, anchor="w", font=marquee_font)
            if display.animation_enabled:
                canvas.create_text((x1 + x2) // 2, current_y + 92, text=animation, fill=animation_color, anchor="center", font=animation_font)
            current_y += 120

        if enhancements.enabled and enhancements.progress_enabled:
            progress_block_height = enhancement_style.progress.block_height
            progress_bar_height = safe_int(round(progress_block_height * 0.35), 12, 8, 18)
            canvas.create_text(x1 + 12, current_y + max(10, progress_block_height * 0.3), text=f"{enhancements.progress_text}: {enhancements.progress_value}%", fill=card_title_color, anchor="w", font=(style.title_font_family or DEFAULT_AD_FONT, enhancement_style.progress.font_size, "bold"))
            progress_top = current_y + progress_block_height - progress_bar_height - 8
            canvas.create_rectangle(x1 + 12, progress_top, x2 - 12, progress_top + progress_bar_height, fill="#E5E7EB", outline="")
            progress_width = int((x2 - x1 - 24) * (safe_int(enhancements.progress_value, 0, 0, 100) / 100))
            canvas.create_rectangle(x1 + 12, progress_top, x1 + 12 + progress_width, progress_top + progress_bar_height, fill=animation_color, outline="")
            current_y += progress_block_height + 8

        if enhancements.enabled and (enhancements.disclaimer_enabled or enhancements.cta_enabled):
            if enhancements.disclaimer_enabled:
                disclaimer_height = enhancement_style.disclaimer.block_height
                canvas.create_text(x1 + 12, current_y + disclaimer_height // 2, text=enhancements.disclaimer_text[:96], fill=self.colors["muted"], anchor="w", font=(style.title_font_family or DEFAULT_AD_FONT, enhancement_style.disclaimer.font_size))
            if enhancements.cta_enabled:
                cta_height = enhancement_style.cta.block_height
                canvas.create_rectangle(x2 - 146, current_y, x2 - 12, current_y + cta_height, fill=animation_color, outline="")
                canvas.create_text(x2 - 79, current_y + cta_height // 2, text=enhancements.cta_text[:18], fill="#FFFFFF", font=(style.title_font_family or DEFAULT_AD_FONT, enhancement_style.cta.font_size, "bold"))

        return True

    def build_status_text(self, config, image_count, profile_count, layout_label):
        display = config.ad_display
        template_name = self.template_id_to_display.get(config.template_library.template_id, config.template_library.template_id)
        if not config.template_library.enabled:
            template_name = "关闭"
        return (
            f"布局: {layout_label} | 图片: {image_count} | 背景比例: "
            f"{ratio_to_text(display.background_image_ratio.width, display.background_image_ratio.height)} | "
            f"卡片比例: {ratio_to_text(display.card_image_ratio.width, display.card_image_ratio.height)} | "
            f"模板: {template_name} | 档案: {profile_count} | 背景预览可直接拖动定位"
        )
