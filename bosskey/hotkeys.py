import ctypes
import logging
import threading
from ctypes import wintypes

import win32api
import win32con

from .constants import BOSS_KEY_HOTKEY_ID, DISGUISE_HOTKEY_ID, OVERLAY_HOTKEY_ID
from .models import AppConfig, HotkeyConfig


class HotkeyService:
    def __init__(self, root, on_toggle_disguise, on_toggle_boss_key, on_toggle_overlay):
        self.root = root
        self.on_toggle_disguise = on_toggle_disguise
        self.on_toggle_boss_key = on_toggle_boss_key
        self.on_toggle_overlay = on_toggle_overlay
        self.thread = None
        self.thread_id = None
        self.last_error = ""

    @staticmethod
    def parse_virtual_key(key_text):
        key = str(key_text).strip().upper()
        if not key:
            raise ValueError("热键不能为空")
        if len(key) == 1:
            return ord(key)
        if key.startswith("F") and key[1:].isdigit():
            key_number = int(key[1:])
            if 1 <= key_number <= 24:
                return getattr(win32con, f"VK_F{key_number}")
        vk_name = f"VK_{key}"
        if hasattr(win32con, vk_name):
            return getattr(win32con, vk_name)
        raise ValueError(f"不支持的热键: {key_text}")

    @classmethod
    def validate_spec(cls, hotkey_config: HotkeyConfig):
        modifiers = 0
        if hotkey_config.ctrl:
            modifiers |= win32con.MOD_CONTROL
        if hotkey_config.alt:
            modifiers |= win32con.MOD_ALT
        if hotkey_config.shift:
            modifiers |= win32con.MOD_SHIFT
        return modifiers, cls.parse_virtual_key(hotkey_config.char)

    def register_hotkey_or_raise(self, user32, hotkey_id, modifiers, vk_code, hotkey_name):
        if not user32.RegisterHotKey(None, hotkey_id, modifiers, vk_code):
            error_code = ctypes.get_last_error()
            raise OSError(error_code, f"{hotkey_name}注册失败，可能已被其他程序占用")

    def start(self, app_config: AppConfig):
        if self.thread and self.thread.is_alive():
            return
        self.last_error = ""
        self.thread = threading.Thread(target=self._listener, args=(app_config,), daemon=True)
        self.thread.start()

    def stop(self):
        if self.thread_id:
            try:
                win32api.PostThreadMessage(self.thread_id, win32con.WM_QUIT, 0, 0)
            except Exception as exc:
                logging.warning(f"停止热键线程失败: {exc}")

    def _listener(self, app_config: AppConfig):
        self.thread_id = win32api.GetCurrentThreadId()
        user32 = None
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            disguise_modifiers, disguise_vk = self.validate_spec(app_config.disguise_hotkey)
            boss_modifiers, boss_vk = self.validate_spec(app_config.boss_key)
            overlay_modifiers, overlay_vk = self.validate_spec(app_config.overlay_hotkey)
            self.register_hotkey_or_raise(user32, DISGUISE_HOTKEY_ID, disguise_modifiers, disguise_vk, "伪装/恢复键")
            self.register_hotkey_or_raise(user32, BOSS_KEY_HOTKEY_ID, boss_modifiers, boss_vk, "老板键")
            self.register_hotkey_or_raise(user32, OVERLAY_HOTKEY_ID, overlay_modifiers, overlay_vk, "覆盖图键")
            logging.info("热键注册成功")

            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message != win32con.WM_HOTKEY:
                    continue
                if msg.wParam == DISGUISE_HOTKEY_ID:
                    self.root.after(0, self.on_toggle_disguise)
                elif msg.wParam == BOSS_KEY_HOTKEY_ID:
                    self.root.after(0, self.on_toggle_boss_key)
                elif msg.wParam == OVERLAY_HOTKEY_ID:
                    self.root.after(0, self.on_toggle_overlay)
        except Exception as exc:
            self.last_error = str(exc)
            logging.error(f"热键线程出错: {exc}")
        finally:
            if user32:
                user32.UnregisterHotKey(None, DISGUISE_HOTKEY_ID)
                user32.UnregisterHotKey(None, BOSS_KEY_HOTKEY_ID)
                user32.UnregisterHotKey(None, OVERLAY_HOTKEY_ID)
            self.thread_id = None
