import psutil
import win32gui
import win32process


def find_target_window(app_config):
    target_exe = app_config.get("target_process_name", "").strip().lower()
    target_title = app_config.get("target_window_title", "").strip().lower()
    target_class = app_config.get("target_window_class", "").strip().lower()
    if not target_exe and not target_title and not target_class:
        return None

    process_names_by_pid = {}
    for process in psutil.process_iter(["pid", "name"]):
        name = process.info.get("name") or ""
        process_names_by_pid[process.info["pid"]] = name

    candidates = []
    top_windows = []
    win32gui.EnumWindows(lambda hwnd, param: param.append(hwnd), top_windows)
    for hwnd in top_windows:
        if not win32gui.IsWindowVisible(hwnd):
            continue
        title = win32gui.GetWindowText(hwnd).strip()
        if not title:
            continue
        class_name = win32gui.GetClassName(hwnd).strip()
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process_name = process_names_by_pid.get(pid, "")

        if target_exe and process_name.lower() != target_exe:
            continue
        if not target_exe and target_class and class_name.lower() != target_class:
            continue
        if not target_exe and target_title and target_title not in title.lower():
            continue

        score = 0
        if target_exe:
            score += 10
        if target_class and class_name.lower() == target_class:
            score += 5
        if target_title:
            title_lower = title.lower()
            if title_lower == target_title:
                score += 8
            elif target_title in title_lower or title_lower in target_title:
                score += 4
        candidates.append((score, hwnd))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]
