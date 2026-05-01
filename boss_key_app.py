import ctypes
import logging
import os
import sys
import threading
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox

import psutil
import win32api
import win32con
import win32event
import win32gui
import win32process
from PIL import Image
from pystray import Icon as pystray_icon, Menu as pystray_menu, MenuItem as pystray_menu_item

from bosskey.audio import AudioMuteController
from bosskey.config import load_config, normalize_config, save_config
from bosskey.constants import APP_ICON_ICO, BOSS_KEY_HOTKEY_ID, DISGUISE_HOTKEY_ID, ERROR_ALREADY_EXISTS, TRAY_ICON_PNG
from bosskey.ad_renderer import DisguiseFrame
from bosskey.fonts import load_private_fonts
from bosskey.settings_window import SettingsWindow
from bosskey.utils import resolve_asset_path
from bosskey.window_control import find_target_window

logging.basicConfig(filename='boss_key_app.log', level=logging.INFO, format='%(asctime)s - %(message)s', encoding='utf-8')

class BossKeyApp:
    def __init__(self):
        logging.info("--- 应用程序启动 ---")
        self.set_windows_app_id()
        self.root = tk.Tk()
        self.apply_window_icon(self.root)
        self.loaded_private_fonts = load_private_fonts()
        self.root.withdraw() 
        self.load_config()
        
        self.disguise_frame = DisguiseFrame(self.root, self)
        self.disguise_frame.withdraw()

        self.target_hwnd = None
        self.original_parent = None
        self.original_style = None
        self.original_ex_style = None
        self.original_rect = None
        self.is_disguised = False
        self.is_hidden_by_bosskey = False
        self.tracking_after_id = None
        
        self.hotkey_thread_id = None
        self.tray_icon = None
        self.settings_window = None
        self.mutex = None
        self.audio_controller = AudioMuteController()

    def set_windows_app_id(self):
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BossKeyApp.Moyu.Settings")
        except Exception as e:
            logging.warning(f"设置 Windows AppUserModelID 失败: {e}")

    def apply_window_icon(self, window):
        icon_path = resolve_asset_path(APP_ICON_ICO)
        if not os.path.exists(icon_path):
            logging.warning(f"窗口图标不存在: {icon_path}")
            return
        try:
            window.iconbitmap(icon_path)
        except Exception as e:
            logging.warning(f"设置窗口图标失败: {e}")

    def load_config(self):
        logging.info("加载配置文件...")
        self.app_config = load_config()
        self.save_config()

    def save_config(self):
        save_config(self.app_config)

    def apply_settings(self, new_config):
        self.app_config = normalize_config(new_config)
        self.save_config()
        self.disguise_frame.update_content()

    def find_target_window_by_process(self):
        return find_target_window(self.app_config)

    def set_processes_mute_by_name(self, process_name, mute):
        self.audio_controller.set_processes_mute_by_name(
            process_name,
            mute,
            enabled=self.app_config.get("auto_mute_on_hide", True),
        )

    def track_and_sync_windows(self):
        if not self.is_disguised or not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            if self.tracking_after_id: self.root.after_cancel(self.tracking_after_id)
            self.tracking_after_id = None
            return

        child_rect = win32gui.GetWindowRect(self.target_hwnd)
        parent_x, parent_y = self.disguise_frame.winfo_x(), self.disguise_frame.winfo_y()
        offset_x, offset_y = self.disguise_frame.get_embed_offsets()

        expected_parent_x = child_rect[0] - offset_x
        expected_parent_y = child_rect[1] - offset_y

        if abs(parent_x - expected_parent_x) > 1 or abs(parent_y - expected_parent_y) > 1:
            self.disguise_frame.geometry(f"+{expected_parent_x}+{expected_parent_y}")

        w, h = child_rect[2] - child_rect[0], child_rect[3] - child_rect[1]
        frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(w, h)
        
        if self.disguise_frame.winfo_width() != frame_w or self.disguise_frame.winfo_height() != frame_h:
            self.disguise_frame.geometry(f"{frame_w}x{frame_h}")
            win32gui.MoveWindow(self.target_hwnd, offset_x, offset_y, w, h, True)

        self.tracking_after_id = self.root.after(50, self.track_and_sync_windows)

    def restore_target_window(self):
        if self.tracking_after_id:
            self.root.after_cancel(self.tracking_after_id)
            self.tracking_after_id = None

        hwnd = self.target_hwnd
        if hwnd and win32gui.IsWindow(hwnd):
            if self.is_disguised:
                win32gui.SetParent(hwnd, self.original_parent)
                if self.original_style is not None:
                    win32api.SetWindowLong(hwnd, win32con.GWL_STYLE, self.original_style)
                if self.original_ex_style is not None:
                    win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, self.original_ex_style)
                if self.original_rect:
                    x1, y1, x2, y2 = self.original_rect
                    win32gui.SetWindowPos(
                        hwnd,
                        None,
                        x1,
                        y1,
                        x2 - x1,
                        y2 - y1,
                        win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED
                    )
                else:
                    win32gui.SetWindowPos(
                        hwnd,
                        None,
                        0,
                        0,
                        0,
                        0,
                        win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED
                    )
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

        self.disguise_frame.stop_animations()
        self.disguise_frame.withdraw()
        self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
        self.is_disguised = False
        self.is_hidden_by_bosskey = False
        self.target_hwnd = None
        self.original_parent = None
        self.original_style = None
        self.original_ex_style = None
        self.original_rect = None

    def toggle_disguise(self):
        logging.info(f"触发伪装/恢复，当前伪装状态: {self.is_disguised}")
        if self.is_disguised:
            self.restore_target_window()
        else:
            found_hwnd = self.find_target_window_by_process()
            if found_hwnd:
                self.target_hwnd = found_hwnd
                self.original_parent = win32gui.GetParent(self.target_hwnd)
                self.original_style = win32api.GetWindowLong(self.target_hwnd, win32con.GWL_STYLE)
                self.original_ex_style = win32api.GetWindowLong(self.target_hwnd, win32con.GWL_EXSTYLE)
                self.original_rect = win32gui.GetWindowRect(self.target_hwnd)
                
                rect = self.original_rect
                w, h = rect[2] - rect[0], rect[3] - rect[1]

                self.disguise_frame.update_content()
                self.disguise_frame.update_idletasks()
                offset_x, offset_y = self.disguise_frame.get_embed_offsets()
                frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(w, h)
                self.disguise_frame.geometry(f"{frame_w}x{frame_h}+{rect[0]-offset_x}+{rect[1]-offset_y}")
                self.disguise_frame.update_idletasks()
                offset_x, offset_y = self.disguise_frame.get_embed_offsets()
                
                win32gui.SetParent(self.target_hwnd, self.disguise_frame.winfo_id())
                
                style = (
                    self.original_style
                    & ~win32con.WS_CAPTION
                    & ~win32con.WS_THICKFRAME
                    & ~win32con.WS_BORDER
                    & ~win32con.WS_DLGFRAME
                )
                ex_style = (
                    self.original_ex_style
                    & ~win32con.WS_EX_CLIENTEDGE
                    & ~win32con.WS_EX_STATICEDGE
                    & ~win32con.WS_EX_WINDOWEDGE
                    & ~win32con.WS_EX_DLGMODALFRAME
                )
                win32api.SetWindowLong(self.target_hwnd, win32con.GWL_STYLE, style)
                win32api.SetWindowLong(self.target_hwnd, win32con.GWL_EXSTYLE, ex_style)
                win32gui.SetWindowPos(
                    self.target_hwnd,
                    None,
                    0,
                    0,
                    0,
                    0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED
                )
                
                win32gui.MoveWindow(self.target_hwnd, offset_x, offset_y, w, h, True)
                
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_HIDE)
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_SHOW)
                win32gui.SetForegroundWindow(self.disguise_frame.winfo_id())

                self.disguise_frame.deiconify()
                self.disguise_frame.start_animations()
                self.track_and_sync_windows()
                self.is_disguised = True
            else:
                messagebox.showwarning("提示", f"未找到名为 '{self.app_config['target_process_name']}' 的进程的主窗口。")

    def toggle_boss_key(self):
        logging.info(f"触发老板键，当前隐藏状态: {self.is_hidden_by_bosskey}")
        if self.is_hidden_by_bosskey:
            if self.is_disguised:
                self.disguise_frame.deiconify()
            elif self.target_hwnd and win32gui.IsWindow(self.target_hwnd):
                win32gui.ShowWindow(self.target_hwnd, win32con.SW_SHOW)
            self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
            self.is_hidden_by_bosskey = False
        else:
            if self.is_disguised and self.target_hwnd:
                self.set_processes_mute_by_name(self.app_config["target_process_name"], True)
                self.disguise_frame.withdraw()
                self.is_hidden_by_bosskey = True
            else:
                found_hwnd = self.find_target_window_by_process()
                if found_hwnd:
                    self.target_hwnd = found_hwnd
                    self.set_processes_mute_by_name(self.app_config["target_process_name"], True)
                    win32gui.ShowWindow(self.target_hwnd, win32con.SW_HIDE)
                    self.is_hidden_by_bosskey = True
                else:
                    messagebox.showwarning("提示", f"未找到名为 '{self.app_config['target_process_name']}' 的进程的主窗口。")

    def close_disguised_process(self):
        if self.is_disguised and self.target_hwnd:
            try:
                _, pid = win32process.GetWindowThreadProcessId(self.target_hwnd)
                p = psutil.Process(pid)
                p.terminate()
                logging.info(f"用户通过伪装窗口关闭了进程 PID={pid}")
                self.disguise_frame.stop_animations()
                if self.tracking_after_id: self.root.after_cancel(self.tracking_after_id)
                self.disguise_frame.withdraw()
                self.set_processes_mute_by_name(self.app_config["target_process_name"], False)
                self.is_disguised = False
                self.is_hidden_by_bosskey = False
                self.target_hwnd = None
                self.original_parent = None
                self.original_style = None
                self.original_ex_style = None
                self.original_rect = None
            except Exception as e:
                logging.error(f"关闭进程时出错: {e}")
                messagebox.showerror("错误", f"关闭进程失败: {e}")

    def open_settings(self):
        if self.settings_window is None or not self.settings_window.winfo_exists():
            self.settings_window = SettingsWindow(self.root, self.app_config, self)
            self.apply_window_icon(self.settings_window)
        self.settings_window.focus_set()

    def parse_hotkey_vk_code(self, key_text):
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

    def get_hotkey_parts(self, hotkey_config):
        modifiers = (win32con.MOD_CONTROL if hotkey_config["ctrl"] else 0) | \
                    (win32con.MOD_ALT if hotkey_config["alt"] else 0) | \
                    (win32con.MOD_SHIFT if hotkey_config["shift"] else 0)
        return modifiers, self.parse_hotkey_vk_code(hotkey_config["char"])

    def register_hotkey_or_raise(self, user32, hotkey_id, modifiers, vk_code, hotkey_name):
        if not user32.RegisterHotKey(None, hotkey_id, modifiers, vk_code):
            error_code = ctypes.get_last_error()
            raise OSError(error_code, f"{hotkey_name}注册失败，可能已被其他程序占用")

    def hotkey_listener(self):
        self.hotkey_thread_id = win32api.GetCurrentThreadId()
        user32 = None
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            
            # 注册伪装键
            d_hotkey = self.app_config["disguise_hotkey"]
            d_modifiers, d_vk_code = self.get_hotkey_parts(d_hotkey)
            self.register_hotkey_or_raise(user32, DISGUISE_HOTKEY_ID, d_modifiers, d_vk_code, "伪装/恢复键")
            
            # 注册老板键
            b_hotkey = self.app_config["boss_key"]
            b_modifiers, b_vk_code = self.get_hotkey_parts(b_hotkey)
            self.register_hotkey_or_raise(user32, BOSS_KEY_HOTKEY_ID, b_modifiers, b_vk_code, "老板键")
            
            logging.info("热键注册成功。")
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == win32con.WM_HOTKEY:
                    if msg.wParam == DISGUISE_HOTKEY_ID:
                        self.root.after(0, self.toggle_disguise)
                    elif msg.wParam == BOSS_KEY_HOTKEY_ID:
                        self.root.after(0, self.toggle_boss_key)
        except Exception as e:
            logging.error(f"热键线程出错: {e}")
        finally:
            if user32:
                user32.UnregisterHotKey(None, DISGUISE_HOTKEY_ID)
                user32.UnregisterHotKey(None, BOSS_KEY_HOTKEY_ID)

    def setup_tray_icon(self):
        tray_icon_path = resolve_asset_path(TRAY_ICON_PNG)
        try:
            image = Image.open(tray_icon_path).convert("RGBA")
        except Exception as e:
            logging.warning(f"加载托盘图标失败，使用默认图标: {e}")
            image = Image.new('RGB', (64, 64), 'black')
        menu = pystray_menu(
            pystray_menu_item('伪装/恢复', lambda: self.root.after(0, self.toggle_disguise)),
            pystray_menu_item('老板键', lambda: self.root.after(0, self.toggle_boss_key)),
            pystray_menu_item('设置', lambda: self.root.after(0, self.open_settings)),
            pystray_menu_item('退出', lambda: self.root.after(0, self.cleanup_and_exit))
        )
        self.tray_icon = pystray_icon("boss_key_app", image, "摸鱼神器", menu)
        self.tray_icon.run()

    def run(self):
        self.mutex = win32event.CreateMutex(None, 1, "BossKeyAppMutex")
        if win32api.GetLastError() == ERROR_ALREADY_EXISTS:
            messagebox.showerror("错误", "程序已经在运行了！")
            self.cleanup_and_exit(is_startup=True)
            return

        hotkey_thread = threading.Thread(target=self.hotkey_listener, daemon=True)
        hotkey_thread.start()
        tray_thread = threading.Thread(target=self.setup_tray_icon, daemon=True)
        tray_thread.start()
        self.root.mainloop()

    def cleanup_and_exit(self, is_startup=False):
        logging.info("--- 应用程序正在退出 ---")
        if not is_startup and (self.is_disguised or self.is_hidden_by_bosskey):
            self.restore_target_window()
        if self.tray_icon: self.tray_icon.stop()
        if self.hotkey_thread_id:
            win32api.PostThreadMessage(self.hotkey_thread_id, win32con.WM_QUIT, 0, 0)
        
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

# --- 主程序入口 ---
if __name__ == '__main__':
    try:
        app_instance = BossKeyApp()
        app_instance.run()
    except Exception as e:
        logging.critical(f"发生未处理的严重错误: {e}", exc_info=True)
        messagebox.showerror("程序崩溃", f"发生了一个未处理的严重错误:\n{e}")
