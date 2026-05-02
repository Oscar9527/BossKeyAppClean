import logging

import psutil
import win32api
import win32con
import win32gui
import win32process

from .models import WindowMatch, WindowSession


class WindowEmbedService:
    def __init__(self, root, disguise_frame):
        self.root = root
        self.disguise_frame = disguise_frame
        self.current_session = None
        self.tracking_after_id = None

    @property
    def is_disguised(self) -> bool:
        return self.current_session is not None

    @property
    def current_match(self) -> WindowMatch | None:
        if not self.current_session:
            return None
        return self.current_session.match

    def start_disguise(self, match: WindowMatch) -> WindowSession:
        hwnd = match.hwnd
        original_parent = win32gui.GetParent(hwnd)
        original_style = win32api.GetWindowLong(hwnd, win32con.GWL_STYLE)
        original_ex_style = win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        original_rect = win32gui.GetWindowRect(hwnd)

        rect = original_rect
        width = rect[2] - rect[0]
        height = rect[3] - rect[1]

        self.disguise_frame.update_content()
        self.disguise_frame.update_idletasks()
        offset_x, offset_y = self.disguise_frame.get_embed_offsets()
        frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(width, height)
        self.disguise_frame.geometry(f"{frame_w}x{frame_h}+{rect[0] - offset_x}+{rect[1] - offset_y}")
        self.disguise_frame.update_idletasks()
        offset_x, offset_y = self.disguise_frame.get_embed_offsets()

        win32gui.SetParent(hwnd, self.disguise_frame.winfo_id())

        style = original_style & ~win32con.WS_CAPTION & ~win32con.WS_THICKFRAME & ~win32con.WS_BORDER & ~win32con.WS_DLGFRAME
        ex_style = original_ex_style & ~win32con.WS_EX_CLIENTEDGE & ~win32con.WS_EX_STATICEDGE & ~win32con.WS_EX_WINDOWEDGE & ~win32con.WS_EX_DLGMODALFRAME
        win32api.SetWindowLong(hwnd, win32con.GWL_STYLE, style)
        win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex_style)
        win32gui.SetWindowPos(
            hwnd,
            None,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED,
        )
        win32gui.MoveWindow(hwnd, offset_x, offset_y, width, height, True)
        win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
        win32gui.ShowWindow(hwnd, win32con.SW_SHOW)

        self.disguise_frame.deiconify()
        win32gui.SetForegroundWindow(self.disguise_frame.winfo_id())
        self.disguise_frame.start_animations()

        self.current_session = WindowSession(
            match=match,
            original_parent=original_parent,
            original_style=original_style,
            original_ex_style=original_ex_style,
            original_rect=original_rect,
        )
        self.schedule_sync()
        return self.current_session

    def schedule_sync(self):
        if self.tracking_after_id:
            self.root.after_cancel(self.tracking_after_id)
        self.tracking_after_id = self.root.after(50, self.sync_geometry)

    def sync_geometry(self):
        session = self.current_session
        if not session or not win32gui.IsWindow(session.match.hwnd):
            self.stop_tracking()
            self.disguise_frame.stop_animations()
            self.disguise_frame.withdraw()
            self.current_session = None
            return

        child_rect = win32gui.GetWindowRect(session.match.hwnd)
        parent_x = self.disguise_frame.winfo_x()
        parent_y = self.disguise_frame.winfo_y()
        offset_x, offset_y = self.disguise_frame.get_embed_offsets()

        expected_parent_x = child_rect[0] - offset_x
        expected_parent_y = child_rect[1] - offset_y
        if abs(parent_x - expected_parent_x) > 1 or abs(parent_y - expected_parent_y) > 1:
            self.disguise_frame.geometry(f"+{expected_parent_x}+{expected_parent_y}")

        width = child_rect[2] - child_rect[0]
        height = child_rect[3] - child_rect[1]
        frame_w, frame_h = self.disguise_frame.get_frame_size_for_target(width, height)
        if self.disguise_frame.winfo_width() != frame_w or self.disguise_frame.winfo_height() != frame_h:
            self.disguise_frame.geometry(f"{frame_w}x{frame_h}")
            win32gui.MoveWindow(session.match.hwnd, offset_x, offset_y, width, height, True)

        self.schedule_sync()

    def hide_disguise_frame(self):
        self.disguise_frame.stop_animations()
        self.disguise_frame.withdraw()

    def show_disguise_frame(self):
        self.disguise_frame.deiconify()
        if self.current_session:
            self.disguise_frame.start_animations()
            try:
                win32gui.SetForegroundWindow(self.disguise_frame.winfo_id())
            except Exception as exc:
                logging.debug(f"恢复伪装窗口前台失败: {exc}")

    def restore(self, show_window=True):
        session = self.current_session
        self.stop_tracking()

        if session and win32gui.IsWindow(session.match.hwnd):
            win32gui.SetParent(session.match.hwnd, session.original_parent)
            if session.original_style is not None:
                win32api.SetWindowLong(session.match.hwnd, win32con.GWL_STYLE, session.original_style)
            if session.original_ex_style is not None:
                win32api.SetWindowLong(session.match.hwnd, win32con.GWL_EXSTYLE, session.original_ex_style)
            if session.original_rect:
                x1, y1, x2, y2 = session.original_rect
                win32gui.SetWindowPos(
                    session.match.hwnd,
                    None,
                    x1,
                    y1,
                    x2 - x1,
                    y2 - y1,
                    win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED,
                )
            else:
                win32gui.SetWindowPos(
                    session.match.hwnd,
                    None,
                    0,
                    0,
                    0,
                    0,
                    win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE | win32con.SWP_FRAMECHANGED,
                )
            if show_window:
                win32gui.ShowWindow(session.match.hwnd, win32con.SW_SHOW)

        self.disguise_frame.stop_animations()
        self.disguise_frame.withdraw()
        self.current_session = None

    def terminate_embedded_process(self):
        session = self.current_session
        if not session or not win32gui.IsWindow(session.match.hwnd):
            return None

        _, pid = win32process.GetWindowThreadProcessId(session.match.hwnd)
        psutil.Process(pid).terminate()
        logging.info(f"用户通过伪装窗口关闭了进程 PID={pid}")
        self.stop_tracking()
        self.disguise_frame.stop_animations()
        self.disguise_frame.withdraw()
        self.current_session = None
        return pid

    def stop_tracking(self):
        if self.tracking_after_id:
            self.root.after_cancel(self.tracking_after_id)
            self.tracking_after_id = None
