import ctypes
import logging
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

import win32api
import win32con
import win32event
import win32gui

from bosskey.ad_renderer import DisguiseFrame
from bosskey.audio import AudioMuteController
from bosskey.config import apply_profile_snapshot, build_runtime_config, load_config, normalize_config, save_config
from bosskey.constants import APP_ICON_ICO, ERROR_ALREADY_EXISTS, LOG_FILE
from bosskey.diagnostics import DiagnosticService
from bosskey.fonts import load_private_fonts
from bosskey.hotkeys import HotkeyService
from bosskey.settings_window import SettingsWindow
from bosskey.tray import TrayService
from bosskey.utils import get_selected_window_summary, resolve_asset_path
from bosskey.window_control import find_target_window
from bosskey.window_embed import WindowEmbedService

logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format="%(asctime)s - %(message)s", encoding="utf-8")


class BossKeyApp:
    def __init__(self):
        logging.info("--- 程序启动 ---")
        self.set_windows_app_id()
        self.root = tk.Tk()
        self.apply_window_icon(self.root)
        self.loaded_private_fonts = load_private_fonts()
        self.root.withdraw()
        self.load_config()

        self.disguise_frame = DisguiseFrame(self.root, self)
        self.disguise_frame.withdraw()

        self.settings_window = None
        self.mutex = None
        self.hidden_window_match = None
        self.is_hidden_by_bosskey = False
        self.pending_audio_restore_after_ids = []
        self.audio_controller = AudioMuteController()
        self.window_embed_service = WindowEmbedService(self.root, self.disguise_frame)
        self.hotkey_service = HotkeyService(self.root, self.toggle_disguise, self.toggle_boss_key, self.toggle_overlay_image)
        self.tray_service = TrayService(
            self.root,
            self.toggle_disguise,
            self.toggle_boss_key,
            self.open_settings,
            self.cleanup_and_exit,
            on_switch_profile=self.switch_profile,
        )
        self.diagnostic_service = DiagnosticService(
            self.hotkey_service,
            loaded_private_fonts=self.loaded_private_fonts,
            font_provider=lambda: set(tkfont.families(self.root)),
        )
        self.refresh_tray_profiles()

    @property
    def is_disguised(self):
        return self.window_embed_service.is_disguised

    def set_windows_app_id(self):
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BossKeyApp.Moyu.Settings")
        except Exception as exc:
            logging.warning(f"设置 AppUserModelID 失败: {exc}")

    def apply_window_icon(self, window):
        icon_path = resolve_asset_path(APP_ICON_ICO)
        if not os.path.exists(icon_path):
            logging.warning(f"窗口图标不存在: {icon_path}")
            return
        try:
            window.iconbitmap(icon_path)
        except Exception as exc:
            logging.warning(f"设置窗口图标失败: {exc}")

    def load_config(self):
        logging.info("加载配置文件...")
        self.app_config = load_config()
        if self.app_config.profiles.enabled and self.app_config.profiles.active_profile:
            self.app_config = apply_profile_snapshot(self.app_config, self.app_config.profiles.active_profile)
        self.save_config()

    def save_config(self):
        save_config(self.app_config)

    def get_runtime_config(self):
        return build_runtime_config(self.app_config)

    def refresh_tray_profiles(self):
        profiles = self.app_config.profiles
        self.tray_service.set_profile_state(
            enabled=profiles.enabled,
            active_profile=profiles.active_profile,
            profile_names=sorted(profiles.items),
        )

    def apply_settings(self, new_config):
        self.app_config = normalize_config(new_config)
        self.save_config()
        self.disguise_frame.update_content()
        self.refresh_tray_profiles()

    def switch_profile(self, profile_name):
        if profile_name not in self.app_config.profiles.items:
            return
        self.app_config = apply_profile_snapshot(self.app_config, profile_name)
        self.save_config()
        self.disguise_frame.update_content()
        self.refresh_tray_profiles()
        if self.settings_window is not None and self.settings_window.winfo_exists():
            try:
                self.settings_window.load_external_config(self.app_config)
            except Exception as exc:
                logging.warning(f"切换档案后刷新设置窗口失败: {exc}")

    def find_target_window_match(self):
        return find_target_window(self.app_config)

    def set_processes_mute_by_name(self, process_name, mute):
        self.audio_controller.set_processes_mute_by_name(
            process_name,
            mute,
            enabled=self.app_config.auto_mute_on_hide,
        )

    def should_target_be_muted(self):
        return bool(
            self.is_hidden_by_bosskey
            or getattr(self.disguise_frame, "overlay_visible", False)
        )

    def sync_target_audio_state(self):
        self.set_processes_mute_by_name(
            self.app_config.target.process_name,
            self.should_target_be_muted(),
        )
        if self.should_target_be_muted():
            self.cancel_pending_audio_restores()
        else:
            self.schedule_delayed_audio_restores()

    def cancel_pending_audio_restores(self):
        for after_id in self.pending_audio_restore_after_ids:
            try:
                self.root.after_cancel(after_id)
            except Exception:
                pass
        self.pending_audio_restore_after_ids = []

    def schedule_delayed_audio_restores(self):
        self.cancel_pending_audio_restores()
        for delay_ms in (250, 800, 1800):
            callback_ref = {"after_id": None}

            def delayed_restore(ref=callback_ref):
                self.run_delayed_audio_restore(ref["after_id"])

            after_id = self.root.after(delay_ms, delayed_restore)
            callback_ref["after_id"] = after_id
            self.pending_audio_restore_after_ids.append(after_id)

    def run_delayed_audio_restore(self, callback_id=None):
        if callback_id in self.pending_audio_restore_after_ids:
            self.pending_audio_restore_after_ids = [
                after_id for after_id in self.pending_audio_restore_after_ids if after_id != callback_id
            ]
        if self.should_target_be_muted():
            self.cancel_pending_audio_restores()
            return
        self.set_processes_mute_by_name(self.app_config.target.process_name, False)

    def show_target_not_found_warning(self):
        target = self.app_config.target
        summary = get_selected_window_summary(target.process_name, target.window_title, target.window_class)
        messagebox.showwarning("未找到目标窗口", f"没有找到匹配的窗口：{summary}")

    def restore_target_window(self):
        if self.is_disguised:
            self.window_embed_service.restore()
        elif self.hidden_window_match and win32gui.IsWindow(self.hidden_window_match.hwnd):
            win32gui.ShowWindow(self.hidden_window_match.hwnd, win32con.SW_SHOW)

        self.is_hidden_by_bosskey = False
        self.hidden_window_match = None
        self.sync_target_audio_state()

    def toggle_disguise(self):
        logging.info(f"切换伪装状态，当前是否伪装: {self.is_disguised}")
        if self.is_disguised:
            self.restore_target_window()
            return

        match = self.find_target_window_match()
        if not match:
            self.show_target_not_found_warning()
            return

        self.window_embed_service.start_disguise(match)
        self.hidden_window_match = None
        self.is_hidden_by_bosskey = False
        self.sync_target_audio_state()

    def toggle_boss_key(self):
        logging.info(f"触发老板键，当前是否隐藏: {self.is_hidden_by_bosskey}")
        process_name = self.app_config.target.process_name

        if self.is_hidden_by_bosskey:
            if self.is_disguised:
                self.window_embed_service.show_disguise_frame()
            elif self.hidden_window_match and win32gui.IsWindow(self.hidden_window_match.hwnd):
                win32gui.ShowWindow(self.hidden_window_match.hwnd, win32con.SW_SHOW)
            self.is_hidden_by_bosskey = False
            if not self.is_disguised:
                self.hidden_window_match = None
            self.sync_target_audio_state()
            return

        if self.is_disguised:
            self.window_embed_service.hide_disguise_frame()
            self.is_hidden_by_bosskey = True
            self.sync_target_audio_state()
            return

        match = self.find_target_window_match()
        if not match:
            self.show_target_not_found_warning()
            return

        self.hidden_window_match = match
        win32gui.ShowWindow(match.hwnd, win32con.SW_HIDE)
        self.is_hidden_by_bosskey = True
        self.sync_target_audio_state()

    def toggle_overlay_image(self):
        if not self.is_disguised:
            return
        self.disguise_frame.toggle_overlay_image()
        self.sync_target_audio_state()

    def close_disguised_process(self):
        if not self.is_disguised:
            return
        try:
            self.window_embed_service.terminate_embedded_process()
            self.is_hidden_by_bosskey = False
            self.hidden_window_match = None
            self.sync_target_audio_state()
        except Exception as exc:
            logging.error(f"关闭嵌入进程失败: {exc}")
            messagebox.showerror("操作失败", f"关闭嵌入进程失败：{exc}")

    def open_settings(self):
        if self.settings_window is None or not self.settings_window.winfo_exists():
            self.settings_window = SettingsWindow(self.root, self.app_config, self)
            self.apply_window_icon(self.settings_window)
        self.settings_window.focus_set()

    def run(self):
        self.mutex = win32event.CreateMutex(None, 1, "BossKeyAppMutex")
        if win32api.GetLastError() == ERROR_ALREADY_EXISTS:
            messagebox.showerror("启动失败", "程序已经在运行。")
            self.cleanup_and_exit(is_startup=True)
            return

        self.hotkey_service.start(self.app_config)
        self.tray_service.start()
        self.refresh_tray_profiles()
        self.root.mainloop()

    def cleanup_and_exit(self, is_startup=False):
        logging.info("--- 程序退出 ---")
        self.cancel_pending_audio_restores()
        if not is_startup and (self.is_disguised or self.is_hidden_by_bosskey):
            self.restore_target_window()
        self.tray_service.stop()
        self.hotkey_service.stop()

        if self.mutex:
            win32api.CloseHandle(self.mutex)
            self.mutex = None

        if not is_startup:
            self.root.after(50, self.root.destroy)
        else:
            sys.exit(0)

    def restart_app(self):
        self.cleanup_and_exit()
        python = sys.executable
        os.execl(python, python, *sys.argv)


if __name__ == "__main__":
    try:
        app_instance = BossKeyApp()
        app_instance.run()
    except Exception as exc:
        logging.critical(f"未处理的严重错误: {exc}", exc_info=True)
        messagebox.showerror("程序错误", f"程序发生未处理的严重错误：\n{exc}")
