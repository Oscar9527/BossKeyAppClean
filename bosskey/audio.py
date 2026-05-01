import logging

import psutil
from pycaw.pycaw import AudioUtilities, ISimpleAudioVolume


class AudioMuteController:
    def __init__(self):
        self.mute_states_to_restore = {}

    def set_processes_mute_by_name(self, process_name, mute, enabled=True):
        if not enabled:
            if not mute:
                self.mute_states_to_restore = {}
            return

        if not process_name:
            if not mute:
                self.mute_states_to_restore = {}
            return

        target_exe = process_name.lower()
        pids_to_mute = {
            p.info["pid"]
            for p in psutil.process_iter(["pid", "name"])
            if p.info["name"] and p.info["name"].lower() == target_exe
        }
        if not pids_to_mute:
            if not mute:
                self.mute_states_to_restore = {}
            return

        try:
            sessions = AudioUtilities.GetAllSessions()
            if mute:
                self.mute_states_to_restore = {}
                for session in sessions:
                    if session.Process and session.Process.pid in pids_to_mute:
                        try:
                            volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                            pid = session.Process.pid
                            original_mute = volume.GetMute()
                            self.mute_states_to_restore[pid] = original_mute
                            logging.info(f"静音进程 PID={pid}，原始静音状态: {original_mute}")
                            volume.SetMute(1, None)
                        except Exception as e:
                            logging.error(f"静音单个会话时出错: {e}")
            else:
                restore_states = self.mute_states_to_restore
                logging.info(f"尝试恢复 {len(restore_states)} 个 PID 的音频静音状态...")
                for session in sessions:
                    if not session.Process or session.Process.pid not in pids_to_mute:
                        continue

                    pid = session.Process.pid
                    original_mute = restore_states.get(pid, 0)
                    try:
                        volume = session._ctl.QueryInterface(ISimpleAudioVolume)
                        logging.info(f"恢复进程 PID={pid} 的静音状态为: {original_mute}")
                        volume.SetMute(original_mute, None)
                    except Exception as e:
                        logging.error(f"恢复单个会话音量时出错: {e}")
                self.mute_states_to_restore = {}
        except Exception as e:
            logging.error(f"设置静音时出错: {e}")
            if not mute:
                self.mute_states_to_restore = {}
