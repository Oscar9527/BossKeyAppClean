import tkinter as tk
from tkinter import messagebox, ttk

import psutil
import win32gui
import win32process


class WindowSelectorDialog(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)
        self.title("选择窗口/进程")
        self.geometry("860x520")
        self.minsize(760, 460)
        self.transient(master)
        self.grab_set()
        self.result = None
        self.windows = []

        self.search_var = tk.StringVar()
        search_frame = ttk.Frame(self, padding=8)
        search_frame.pack(fill="x")
        ttk.Label(search_frame, text="搜索").pack(side="left")
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        search_entry.pack(side="left", fill="x", expand=True, padx=(8, 8))
        ttk.Button(search_frame, text="刷新", command=self.refresh_windows).pack(side="left")

        columns = ("title", "process", "pid", "class_name")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("title", text="窗口标题")
        self.tree.heading("process", text="进程名")
        self.tree.heading("pid", text="PID")
        self.tree.heading("class_name", text="类名")
        self.tree.column("title", width=340, anchor="w")
        self.tree.column("process", width=170, anchor="w")
        self.tree.column("pid", width=80, anchor="center")
        self.tree.column("class_name", width=180, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        button_frame = ttk.Frame(self, padding=(8, 0, 8, 8))
        button_frame.pack(fill="x")
        ttk.Button(button_frame, text="选择", command=self.confirm_selection).pack(side="right")
        ttk.Button(button_frame, text="取消", command=self.cancel).pack(side="right", padx=(0, 8))

        self.search_var.trace_add("write", lambda *_: self.populate_tree())
        self.tree.bind("<Double-1>", lambda event: self.confirm_selection())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self.refresh_windows()
        search_entry.focus_set()

    def refresh_windows(self):
        windows = []

        def collect(hwnd, data):
            if not win32gui.IsWindowVisible(hwnd):
                return
            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                return
            try:
                class_name = win32gui.GetClassName(hwnd)
            except Exception:
                class_name = ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = ""
            try:
                process_name = psutil.Process(pid).name()
            except Exception:
                pass
            data.append({
                "hwnd": hwnd,
                "title": title,
                "process_name": process_name,
                "pid": pid,
                "class_name": class_name,
            })

        win32gui.EnumWindows(collect, windows)
        windows.sort(key=lambda item: (item["process_name"].lower(), item["title"].lower()))
        self.windows = windows
        self.populate_tree()

    def populate_tree(self):
        search_term = self.search_var.get().strip().lower()
        for item in self.tree.get_children():
            self.tree.delete(item)
        for window in self.windows:
            haystack = " ".join([
                window["title"],
                window["process_name"],
                window["class_name"],
                str(window["pid"]),
            ]).lower()
            if search_term and search_term not in haystack:
                continue
            self.tree.insert(
                "",
                "end",
                values=(
                    window["title"],
                    window["process_name"],
                    window["pid"],
                    window["class_name"],
                ),
            )

    def confirm_selection(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择一个窗口。", parent=self)
            return
        values = self.tree.item(selected[0], "values")
        self.result = {
            "target_process_name": values[1],
            "target_window_title": values[0],
            "target_window_class": values[3],
            "target_pid": int(values[2]),
        }
        self.destroy()

    def cancel(self):
        self.result = None
        self.destroy()

# --- 伪装广告父窗口 ---
