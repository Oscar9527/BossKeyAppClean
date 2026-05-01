import ctypes
import logging
import os

from .constants import PRIVATE_FONT_FILES
from .utils import resolve_asset_path


def load_private_fonts():
    if os.name != "nt":
        return []
    loaded_fonts = []
    font_flag_private = 0x10
    for font_name, relative_path in PRIVATE_FONT_FILES.items():
        font_path = resolve_asset_path(relative_path)
        if not os.path.exists(font_path):
            continue
        try:
            if ctypes.windll.gdi32.AddFontResourceExW(font_path, font_flag_private, 0):
                loaded_fonts.append(font_name)
        except Exception as e:
            logging.error(f"加载私有字体失败: {font_path}, {e}")
    return loaded_fonts
