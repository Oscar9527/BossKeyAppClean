$ErrorActionPreference = "Stop"

py -3 -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "摸鱼神器" `
    --icon "assets\icons\bosskey.ico" `
    --add-data "assets;assets" `
    --hidden-import "PIL._imagingtk" `
    --hidden-import "comtypes.stream" `
    --hidden-import "comtypes.gen" `
    --hidden-import "pycaw.pycaw" `
    boss_key_app.py
