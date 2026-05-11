import logging

import psutil
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume


class AudioMuteController:
    def __init__(self):
        self.mute_states_to_restore = {}
        self.target_process_name = ""
        self.target_pids = set()

    def set_processes_mute_by_name(self, process_name, mute, enabled=True):
        if not enabled:
            if not mute:
                self.clear_tracking()
            return

        target_exe = str(process_name or "").strip().lower()
        if not target_exe:
            if not mute:
                self.clear_tracking()
            return

        current_pids = {
            process.info["pid"]
            for process in psutil.process_iter(["pid", "name"])
            if process.info["name"] and process.info["name"].lower() == target_exe
        }

        if mute:
            if not current_pids:
                return
            self.target_process_name = target_exe
            self.target_pids |= set(current_pids)
            self.capture_and_mute_sessions(current_pids)
            return

        self.target_process_name = target_exe or self.target_process_name
        tracked_pids = set(self.target_pids) | set(current_pids)
        self.restore_sessions(tracked_pids)

    def clear_tracking(self):
        self.mute_states_to_restore = {}
        self.target_process_name = ""
        self.target_pids = set()

    def capture_and_mute_sessions(self, pids_to_mute, session_provider=None):
        try:
            sessions = session_provider() if session_provider else AudioUtilities.GetAllSessions()
            for session in sessions:
                if not session.Process or session.Process.pid not in pids_to_mute:
                    continue
                try:
                    volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                    pid = session.Process.pid
                    if pid not in self.mute_states_to_restore:
                        original_mute = volume.GetMute()
                        self.mute_states_to_restore[pid] = original_mute
                        logging.info(f"静音进程 PID={pid}，原始静音状态: {original_mute}")
                    volume.SetMute(1, None)
                except Exception as exc:
                    logging.error(f"静音单个会话时出错: {exc}")
        except Exception as exc:
            logging.error(f"设置静音时出错: {exc}")

    def restore_sessions(self, tracked_pids, session_provider=None):
        if not tracked_pids and not self.target_process_name:
            self.clear_tracking()
            return

        try:
            sessions = session_provider() if session_provider else AudioUtilities.GetAllSessions()
            restored_any = False
            logging.info(f"尝试恢复 {len(tracked_pids)} 个 PID 的音频静音状态...")
            for session in sessions:
                if not session.Process:
                    continue
                pid = session.Process.pid
                try:
                    process_name = (session.Process.name() or "").lower()
                except Exception:
                    process_name = ""
                if pid not in tracked_pids and process_name != self.target_process_name:
                    continue

                original_mute = self.mute_states_to_restore.get(pid, 0)
                try:
                    volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                    logging.info(f"恢复进程 PID={pid} 的静音状态为: {original_mute}")
                    volume.SetMute(original_mute, None)
                    restored_any = True
                except Exception as exc:
                    logging.error(f"恢复单个会话音量时出错: {exc}")

            if restored_any or not tracked_pids:
                self.clear_tracking()
        except Exception as exc:
            logging.error(f"恢复静音时出错: {exc}")
            self.clear_tracking()
