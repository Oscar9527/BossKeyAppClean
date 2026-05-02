import os
import sys

import psutil
from pycaw.pycaw import AudioUtilities

from .constants import APP_DIR, APP_ICON_ICO, ASSET_DIR, CONFIG_FILE, DEFAULT_AD_IMAGES, LOG_FILE, PRIVATE_FONT_FILES, TRAY_ICON_PNG
from .models import AppConfig, DiagnosticResult
from .utils import resolve_asset_path
from .window_control import enumerate_visible_windows, find_target_window


class DiagnosticService:
    def __init__(
        self,
        hotkey_service,
        loaded_private_fonts=None,
        font_provider=None,
        session_provider=None,
        window_enumerator=None,
        window_matcher=None,
        path_exists=None,
    ):
        self.hotkey_service = hotkey_service
        self.loaded_private_fonts = set(loaded_private_fonts or [])
        self.font_provider = font_provider or (lambda: set())
        self.session_provider = session_provider or AudioUtilities.GetAllSessions
        self.window_enumerator = window_enumerator or enumerate_visible_windows
        self.window_matcher = window_matcher or find_target_window
        self.path_exists = path_exists or os.path.exists

    def run_checks(self, app_config: AppConfig) -> list[DiagnosticResult]:
        return [
            self._check_target_window(app_config),
            self._check_hotkeys(app_config),
            self._check_assets(app_config),
            self._check_fonts(app_config),
            self._check_audio(app_config),
            self._check_environment(),
        ]

    def _check_target_window(self, app_config: AppConfig) -> DiagnosticResult:
        target = app_config.target
        if not target.has_criteria():
            return DiagnosticResult("target", "目标窗口", "warn", "尚未配置目标窗口条件", "请先选择窗口，或手动填写进程名、标题、类名等匹配条件。")

        windows = self.window_enumerator()
        match = self.window_matcher(app_config)
        stale_pid = bool(target.pid and not any(window.pid == target.pid for window in windows))
        criteria_text = f"进程={target.process_name or '-'} | 标题={target.window_title or '-'} | 类名={target.window_class or '-'} | PID={target.pid or '-'}"

        if not match:
            status = "error"
            summary = "未找到匹配窗口"
            details = criteria_text
            if stale_pid:
                details += "\n保存的 PID 已失效，而且其他匹配条件也没有命中当前可见窗口。"
            return DiagnosticResult("target", "目标窗口", status, summary, details)

        summary = f"已命中 {match.process_name or '未知进程'} (PID {match.pid})"
        details = f"{criteria_text}\n窗口标题: {match.title}\n类名: {match.class_name}\n句柄: {match.hwnd}\n评分: {match.score}"
        if stale_pid and match.pid != target.pid:
            return DiagnosticResult("target", "目标窗口", "warn", f"{summary}，已从过期 PID 回退", details)
        return DiagnosticResult("target", "目标窗口", "ok", summary, details)

    def _check_hotkeys(self, app_config: AppConfig) -> DiagnosticResult:
        details = []
        status = "ok"
        for label, hotkey in [("伪装/恢复键", app_config.disguise_hotkey), ("老板键", app_config.boss_key)]:
            try:
                modifiers, vk_code = self.hotkey_service.validate_spec(hotkey)
                details.append(f"{label}: 解析成功 (modifiers={modifiers}, vk={vk_code})")
            except Exception as exc:
                status = "error"
                details.append(f"{label}: {exc}")
        if self.hotkey_service.last_error:
            if status != "error":
                status = "warn"
            details.append(f"运行时注册错误: {self.hotkey_service.last_error}")
        summary = "热键配置正常" if status == "ok" else "热键存在配置或注册问题"
        return DiagnosticResult("hotkeys", "热键", status, summary, "\n".join(details))

    def _check_assets(self, app_config: AppConfig) -> DiagnosticResult:
        asset_items = [
            ("窗口图标", APP_ICON_ICO),
            ("托盘图标", TRAY_ICON_PNG),
            ("默认广告图", DEFAULT_AD_IMAGES[0]),
        ]
        asset_items.extend((f"广告图 {index + 1}", path) for index, path in enumerate(app_config.ad_images))

        missing = []
        details = []
        for label, path in asset_items:
            resolved = resolve_asset_path(path)
            exists = self.path_exists(resolved)
            details.append(f"{label}: {'正常' if exists else '缺失'} -> {resolved}")
            if not exists:
                missing.append(label)

        status = "ok" if not missing else "error"
        summary = f"{len(asset_items) - len(missing)}/{len(asset_items)} 项资源可用"
        if missing:
            summary += f"；缺失: {', '.join(missing)}"
        return DiagnosticResult("assets", "图片与资源", status, summary, "\n".join(details))

    def _check_fonts(self, app_config: AppConfig) -> DiagnosticResult:
        selected_fonts = [
            ("标题字体", app_config.text_style.title_font_family),
            ("跑马灯字体", app_config.text_style.marquee_font_family),
            ("礼包字体", app_config.text_style.animation_font_family),
        ]
        available_fonts = {font for font in self.font_provider() if font}
        available_fonts.update(self.loaded_private_fonts)

        missing = []
        details = []
        for label, font_name in selected_fonts:
            font_name = font_name.strip()
            private_font_path = resolve_asset_path(PRIVATE_FONT_FILES[font_name]) if font_name in PRIVATE_FONT_FILES else ""
            is_available = font_name in available_fonts or (private_font_path and self.path_exists(private_font_path))
            details.append(f"{label}: {'正常' if is_available else '缺失'} -> {font_name}")
            if private_font_path:
                details.append(f"  私有字体文件: {private_font_path}")
            if not is_available:
                missing.append(font_name)

        if missing:
            return DiagnosticResult("fonts", "字体", "warn", f"{len(missing)} 个字体不可用", "\n".join(details))
        return DiagnosticResult("fonts", "字体", "ok", "当前字体均可用", "\n".join(details))

    def _check_audio(self, app_config: AppConfig) -> DiagnosticResult:
        process_name = app_config.target.process_name.strip().lower()
        if not process_name:
            return DiagnosticResult("audio", "音频", "info", "尚未配置目标进程名", "音频检查依赖目标进程名。")

        pids = {
            process.info["pid"]
            for process in psutil.process_iter(["pid", "name"])
            if process.info["name"] and process.info["name"].lower() == process_name
        }
        if not pids:
            return DiagnosticResult("audio", "音频", "info", "目标进程未运行", f"未发现进程名为 {process_name} 的运行中进程。")

        try:
            sessions = [
                session
                for session in self.session_provider()
                if session.Process and session.Process.pid in pids
            ]
        except Exception as exc:
            return DiagnosticResult("audio", "音频", "error", "枚举音频会话失败", str(exc))

        if not sessions:
            return DiagnosticResult("audio", "音频", "warn", "目标进程存在，但没有音频会话", f"进程 PID: {', '.join(str(pid) for pid in sorted(pids))}")
        return DiagnosticResult("audio", "音频", "ok", f"检测到 {len(sessions)} 个音频会话", f"进程 PID: {', '.join(str(pid) for pid in sorted(pids))}")

    def _check_environment(self) -> DiagnosticResult:
        default_ad_path = resolve_asset_path(DEFAULT_AD_IMAGES[0])
        details = "\n".join(
            [
                f"frozen: {getattr(sys, 'frozen', False)}",
                f"APP_DIR: {APP_DIR}",
                f"ASSET_DIR: {ASSET_DIR}",
                f"config: {os.path.abspath(CONFIG_FILE)}",
                f"log: {os.path.abspath(LOG_FILE)}",
                f"default_ad_image: {default_ad_path}",
            ]
        )
        return DiagnosticResult("environment", "打包环境", "info", "输出运行目录与资源解析结果", details)
