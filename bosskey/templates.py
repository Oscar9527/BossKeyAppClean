from dataclasses import dataclass


@dataclass(frozen=True)
class TemplatePreset:
    template_id: str
    name: str
    description: str
    patch: dict


TEMPLATE_PRESETS: tuple[TemplatePreset, ...] = (
    TemplatePreset(
        template_id="custom",
        name="自定义",
        description="不覆盖当前配置，完全使用你自己设置的布局、文案、字体和素材。",
        patch={},
    ),
    TemplatePreset(
        template_id="security_center",
        name="安全提醒",
        description="偏工具和安全软件的提醒弹窗风格，适合办公场景伪装。",
        patch={
            "ad_title": "系统安全扫描完成",
            "ad_text": "检测到推荐优化项，建议立即完成最后一步加固",
            "animation_text": ">> 点击完成推荐安全设置 <<",
            "ad_display": {
                "layout_mode": "card",
                "badge_enabled": True,
                "badge_text": "安全推荐",
                "background_title_enabled": False,
            },
            "ad_enhancements": {
                "enabled": True,
                "ad_tag_enabled": True,
                "ad_tag_text": "推荐",
                "countdown_enabled": True,
                "countdown_prefix": "资格保留",
                "countdown_minutes": 12,
                "progress_enabled": True,
                "progress_text": "安全配置完成度",
                "progress_value": 88,
                "cta_enabled": True,
                "cta_text": "立即加固",
                "disclaimer_enabled": True,
                "disclaimer_text": "* 预览内容仅供展示",
            },
            "text_style": {
                "title_font_family": "Microsoft YaHei UI",
                "marquee_font_family": "Microsoft YaHei UI",
                "animation_font_family": "Microsoft YaHei UI",
                "title_color": "#FFFFFF",
                "marquee_color": "#0F766E",
                "animation_color": "#2563EB",
                "ad_background": "#F8FAFC",
                "background_title_color": "#E2FBEA",
                "card_title_color": "#0F172A",
                "text_shadow_color": "#0B1B2B",
                "rainbow_colors": ["#2563EB", "#0EA5E9", "#22C55E"],
            },
        },
    ),
    TemplatePreset(
        template_id="flash_sale",
        name="限时秒杀",
        description="偏电商活动弹窗，强调倒计时、按钮和进度条。",
        patch={
            "ad_title": "今日秒杀资格已解锁",
            "ad_text": "下单立减，错过再等一天",
            "animation_text": ">> 立即领取新人专享折扣 <<",
            "ad_display": {
                "layout_mode": "background",
                "badge_enabled": True,
                "badge_text": "限时秒杀",
                "background_title_enabled": True,
                "background_height": 132,
            },
            "ad_enhancements": {
                "enabled": True,
                "ad_tag_enabled": True,
                "ad_tag_text": "优惠",
                "countdown_enabled": True,
                "countdown_prefix": "活动剩余",
                "countdown_minutes": 20,
                "progress_enabled": True,
                "progress_text": "今日抢购进度",
                "progress_value": 76,
                "cta_enabled": True,
                "cta_text": "马上领取",
                "disclaimer_enabled": True,
                "disclaimer_text": "* 优惠数量有限，请以页面结果为准",
            },
            "text_style": {
                "title_font_family": "ZCOOL QingKe HuangYou",
                "marquee_font_family": "Microsoft YaHei UI",
                "animation_font_family": "ZCOOL QingKe HuangYou",
                "title_color": "#FFFFFF",
                "marquee_color": "#FFE082",
                "animation_color": "#FFF176",
                "ad_background": "#FFF7ED",
                "background_title_color": "#FFFFFF",
                "card_title_color": "#7C2D12",
                "text_shadow_color": "#3F1D0F",
                "rainbow_colors": ["#F97316", "#FB7185", "#FACC15"],
            },
        },
    ),
    TemplatePreset(
        template_id="game_loot",
        name="游戏礼包",
        description="偏游戏开服礼包和冲榜广告的视觉风格，适合夸张文案。",
        patch={
            "ad_title": "开服神装限时放送",
            "ad_text": "登录即送稀有坐骑，冲榜奖励今晚截止",
            "animation_text": ">> 一键领取至尊新手礼包 <<",
            "ad_display": {
                "layout_mode": "background",
                "badge_enabled": True,
                "badge_text": "SSR必出",
                "background_title_enabled": True,
                "background_height": 140,
            },
            "ad_enhancements": {
                "enabled": True,
                "ad_tag_enabled": True,
                "ad_tag_text": "热推",
                "countdown_enabled": True,
                "countdown_prefix": "福利剩余",
                "countdown_minutes": 30,
                "progress_enabled": True,
                "progress_text": "全服领取进度",
                "progress_value": 93,
                "cta_enabled": True,
                "cta_text": "立即开冲",
                "disclaimer_enabled": True,
                "disclaimer_text": "* 奖励内容以活动展示为准",
            },
            "text_style": {
                "title_font_family": "ZCOOL KuaiLe",
                "marquee_font_family": "ZCOOL QingKe HuangYou",
                "animation_font_family": "Ma Shan Zheng",
                "title_color": "#FFF8E1",
                "marquee_color": "#FFE082",
                "animation_color": "#FFEE58",
                "ad_background": "#FFF8F1",
                "background_title_color": "#FFF8E1",
                "card_title_color": "#7F1D1D",
                "text_shadow_color": "#3A0D0D",
                "rainbow_colors": ["#EF4444", "#F59E0B", "#EAB308", "#22C55E"],
            },
        },
    ),
)


TEMPLATE_PRESET_BY_ID = {preset.template_id: preset for preset in TEMPLATE_PRESETS}


def list_template_presets() -> list[TemplatePreset]:
    return list(TEMPLATE_PRESETS)


def get_template_preset(template_id: str) -> TemplatePreset:
    return TEMPLATE_PRESET_BY_ID.get(template_id or "", TEMPLATE_PRESET_BY_ID["custom"])


def get_template_patch(template_id: str) -> dict:
    return dict(get_template_preset(template_id).patch)
