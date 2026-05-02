import psutil
import win32gui
import win32process

from .models import AppConfig, TargetWindowConfig, WindowMatch


def enumerate_visible_windows() -> list[WindowMatch]:
    process_names_by_pid = {}
    for process in psutil.process_iter(["pid", "name"]):
        name = process.info.get("name") or ""
        process_names_by_pid[process.info["pid"]] = name

    windows = []
    top_windows = []
    win32gui.EnumWindows(lambda hwnd, param: param.append(hwnd), top_windows)
    for hwnd in top_windows:
        if not win32gui.IsWindowVisible(hwnd):
            continue
        title = win32gui.GetWindowText(hwnd).strip()
        if not title:
            continue
        try:
            class_name = win32gui.GetClassName(hwnd).strip()
        except Exception:
            class_name = ""
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        windows.append(
            WindowMatch(
                hwnd=hwnd,
                pid=pid,
                process_name=process_names_by_pid.get(pid, ""),
                title=title,
                class_name=class_name,
                score=0,
            )
        )
    return windows


def get_target_window_config(config_or_target) -> TargetWindowConfig:
    if isinstance(config_or_target, AppConfig):
        return config_or_target.target
    return config_or_target


def score_window_match(window: WindowMatch, target: TargetWindowConfig) -> int | None:
    if not target.has_criteria():
        return None

    score = 0

    has_non_pid_criteria = bool(target.process_name or target.window_class or target.window_title)

    if target.pid:
        if window.pid == target.pid:
            score += 100
        elif not has_non_pid_criteria:
            return None

    if target.process_name:
        if window.process_name.lower() != target.process_name.lower():
            return None
        score += 40

    if target.window_class:
        if window.class_name.lower() != target.window_class.lower():
            return None
        score += 20

    if target.window_title:
        title_lower = window.title.lower()
        target_title = target.window_title.lower()
        if title_lower == target_title:
            score += 12
        elif target_title in title_lower or title_lower in target_title:
            score += 6
        else:
            return None

    return score


def find_best_window_match(windows: list[WindowMatch], target: TargetWindowConfig) -> WindowMatch | None:
    candidates = []
    for window in windows:
        score = score_window_match(window, target)
        if score is None:
            continue
        candidates.append(
            WindowMatch(
                hwnd=window.hwnd,
                pid=window.pid,
                process_name=window.process_name,
                title=window.title,
                class_name=window.class_name,
                score=score,
            )
        )
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item.score, item.pid), reverse=True)
    return candidates[0]


def find_target_window(config_or_target) -> WindowMatch | None:
    target = get_target_window_config(config_or_target)
    return find_best_window_match(enumerate_visible_windows(), target)
