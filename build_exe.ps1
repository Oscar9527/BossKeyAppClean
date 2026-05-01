$ErrorActionPreference = "Stop"

$AppName = -join ([char[]](0x6478, 0x9c7c, 0x795e, 0x5668))

py -3 -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name $AppName `
    --icon "assets\icons\bosskey.ico" `
    --add-data "assets;assets" `
    --hidden-import "PIL._imagingtk" `
    --hidden-import "comtypes.stream" `
    --hidden-import "comtypes.gen" `
    --hidden-import "pycaw.pycaw" `
    boss_key_app.py
