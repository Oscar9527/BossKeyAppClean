import logging
import threading

from PIL import Image
from pystray import Icon as pystray_icon, Menu as pystray_menu, MenuItem as pystray_menu_item

from .constants import TRAY_ICON_PNG
from .utils import resolve_asset_path


class TrayService:
    def __init__(self, root, on_toggle_disguise, on_toggle_boss_key, on_open_settings, on_exit, on_switch_profile=None):
        self.root = root
        self.on_toggle_disguise = on_toggle_disguise
        self.on_toggle_boss_key = on_toggle_boss_key
        self.on_open_settings = on_open_settings
        self.on_exit = on_exit
        self.on_switch_profile = on_switch_profile
        self.thread = None
        self.icon = None
        self.profile_enabled = False
        self.active_profile = ""
        self.profile_names = []

    def start(self):
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        if self.icon:
            try:
                self.icon.stop()
            except Exception as exc:
                logging.warning(f"停止托盘图标失败: {exc}")

    def set_profile_state(self, enabled=False, active_profile="", profile_names=None):
        self.profile_enabled = bool(enabled)
        self.active_profile = active_profile or ""
        self.profile_names = [name for name in (profile_names or []) if name]
        self.refresh_menu()

    def build_profile_menu(self):
        if not self.profile_enabled or not self.profile_names or not self.on_switch_profile:
            return None

        submenu_items = []
        for profile_name in self.profile_names:
            submenu_items.append(
                pystray_menu_item(
                    profile_name,
                    lambda icon=None, item=None, name=profile_name: self.root.after(0, lambda: self.on_switch_profile(name)),
                    checked=lambda item, name=profile_name: self.active_profile == name,
                    radio=True,
                )
            )
        return pystray_menu_item("配置档案", pystray_menu(*submenu_items))

    def build_menu(self):
        menu_items = [
            pystray_menu_item("伪装/恢复", lambda: self.root.after(0, self.on_toggle_disguise)),
            pystray_menu_item("老板键", lambda: self.root.after(0, self.on_toggle_boss_key)),
        ]
        profile_menu = self.build_profile_menu()
        if profile_menu:
            menu_items.append(profile_menu)
        menu_items.extend(
            [
                pystray_menu_item("设置", lambda: self.root.after(0, self.on_open_settings)),
                pystray_menu_item("退出", lambda: self.root.after(0, self.on_exit)),
            ]
        )
        return pystray_menu(*menu_items)

    def refresh_menu(self):
        if not self.icon:
            return
        try:
            self.icon.menu = self.build_menu()
            self.icon.update_menu()
        except Exception as exc:
            logging.warning(f"刷新托盘菜单失败: {exc}")

    def _run(self):
        tray_icon_path = resolve_asset_path(TRAY_ICON_PNG)
        try:
            image = Image.open(tray_icon_path).convert("RGBA")
        except Exception as exc:
            logging.warning(f"加载托盘图标失败，使用兜底图标: {exc}")
            image = Image.new("RGB", (64, 64), "black")

        self.icon = pystray_icon("boss_key_app", image, "摸鱼神器", self.build_menu())
        self.icon.run()
