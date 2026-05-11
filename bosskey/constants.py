import os
import sys

CONFIG_FILENAME = "config.json"
LOG_FILENAME = "boss_key_app.log"
CONFIG_VERSION = 2
DISGUISE_HOTKEY_ID = 1
BOSS_KEY_HOTKEY_ID = 2
OVERLAY_HOTKEY_ID = 3
ERROR_ALREADY_EXISTS = 183

if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    ASSET_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(APP_DIR).lower() == "bosskey":
        APP_DIR = os.path.dirname(APP_DIR)
    ASSET_DIR = APP_DIR

CONFIG_FILE = os.path.join(APP_DIR, CONFIG_FILENAME)
LOG_FILE = os.path.join(APP_DIR, LOG_FILENAME)

APP_ICON_ICO = os.path.join("assets", "icons", "bosskey.ico")
APP_ICON_PNG = os.path.join("assets", "icons", "bosskey-icon.png")
TRAY_ICON_PNG = os.path.join("assets", "icons", "bosskey-tray.png")
AD_ASSET_DIR = os.path.join("assets", "ads")
DEFAULT_AD_IMAGES = [os.path.join(AD_ASSET_DIR, "images.jpg")]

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
