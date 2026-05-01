import os
import sys

CONFIG_FILE = "config.json"
DISGUISE_HOTKEY_ID = 1
BOSS_KEY_HOTKEY_ID = 2
ERROR_ALREADY_EXISTS = 183

APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
if os.path.basename(APP_DIR).lower() == "bosskey":
    APP_DIR = os.path.dirname(APP_DIR)

DEFAULT_RAINBOW_COLORS = ["#FF0000", "#FF7F00", "#FFFF00", "#00C853", "#2979FF", "#7B1FA2", "#D500F9"]
DEFAULT_AD_FONT = "Microsoft YaHei UI"
PRIVATE_FONT_FILES = {
    "ZCOOL KuaiLe": os.path.join("assets", "fonts", "ZCOOLKuaiLe-Regular.ttf"),
    "Ma Shan Zheng": os.path.join("assets", "fonts", "MaShanZheng-Regular.ttf"),
    "ZCOOL QingKe HuangYou": os.path.join("assets", "fonts", "ZCOOLQingKeHuangYou-Regular.ttf"),
}
TEXT_OUTLINE_OFFSETS = [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)]
IMAGE_FILE_TYPES = [
    ("图片文件", "*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.webp"),
    ("所有文件", "*.*"),
]
