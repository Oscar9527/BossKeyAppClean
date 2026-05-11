# BossKeyAppClean

中文 | [English](#english)

一个用于 Windows 的桌面工具，用来通过全局热键快速隐藏、伪装或覆盖指定软件窗口，适合需要临时切换显示内容的场景。

## 功能概览

- 全局热键控制目标窗口隐藏 / 恢复
- 将目标窗口嵌入到伪装界面中显示
- 支持自定义覆盖图片，一键遮盖原窗口内容
- 支持背景式、卡片式、纯文本等伪装布局
- 支持广告图裁剪、预览拖拽定位、模板与档案配置
- 支持自动静音、托盘控制、单文件打包

## 默认热键

- `Alt + Q`：伪装 / 恢复
- `Alt + W`：老板键隐藏 / 显示
- `Alt + E`：覆盖图片开关

## 项目结构

- `boss_key_app.py`：程序入口
- `bosskey/`：核心功能模块
- `assets/`：图标、字体、示例资源
- `tests/`：单元测试
- `build_exe.ps1`：Windows 单文件打包脚本
- `config.example.json`：示例配置

## 运行环境

- Windows 10 或更高版本
- 推荐 Python 3.14
- Python 安装需包含 `tkinter`

常用依赖包括：

- `pywin32`
- `psutil`
- `Pillow`
- `pystray`
- `pycaw`
- `comtypes`
- `PyInstaller`

## 从源码运行

```powershell
py -3 boss_key_app.py
```

程序运行时会在入口目录生成 `config.json` 和 `boss_key_app.log`。仓库中仅保留 `config.example.json`，避免提交个人配置。

## 打包单文件可执行程序

```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

## 测试

编译检查：

```powershell
py -3 -m compileall boss_key_app.py bosskey tests
```

运行单元测试：

```powershell
py -3 -m unittest discover -s tests -v
```

## 配置说明

- `target_process_name`：目标程序主匹配项
- `target_window_title` / `target_window_class` / `target_pid`：辅助缩小匹配范围
- `overlay_image`：自定义覆盖图片配置
- `ad_image_crops`：广告图裁剪与聚焦参数
- `profiles`：命名档案快照

建议从 `config.example.json` 复制生成本地配置。

## 最近更新

详细版本变更见 [CHANGELOG.md](./CHANGELOG.md)。

当前这一版主要包含：

- 设置页预览重构与节流，降低无意义重绘
- 广告图渲染缓存与裁剪显示一致性修复
- 覆盖图片功能补全，交互与广告图选择逻辑统一
- 嵌入窗口几何同步退避优化，降低稳态轮询开销
- 隐藏 / 覆盖后的静音恢复逻辑修复
- 默认热键改为 `Alt + Q / Alt + W / Alt + E`

## 仓库说明

这个仓库仅包含项目源码、资源、测试和打包脚本，不包含构建产物、临时文件或个人运行配置，适合直接公开到 GitHub。

---

## English

BossKeyAppClean is a Windows desktop utility for hiding, disguising, or overlaying a target application window with global hotkeys.

## Features

- Hide or restore a target window with global hotkeys
- Embed the target application inside a disguise frame
- Overlay the target content with a custom image
- Support background, card, and text-focused disguise layouts
- Provide per-image crop settings and draggable live preview placement
- Include profiles, template presets, tray control, and one-file packaging

## Default hotkeys

- `Alt + Q`: disguise / restore
- `Alt + W`: boss key hide / show
- `Alt + E`: overlay image toggle

## Project layout

- `boss_key_app.py`: application entry point
- `bosskey/`: core application modules
- `assets/`: icons, fonts, and sample assets
- `tests/`: unit tests
- `build_exe.ps1`: Windows one-file build script
- `config.example.json`: example configuration

## Requirements

- Windows 10 or later
- Python 3.14 recommended
- `tkinter` available in the Python installation

Main packages used by the app:

- `pywin32`
- `psutil`
- `Pillow`
- `pystray`
- `pycaw`
- `comtypes`
- `PyInstaller`

## Run from source

```powershell
py -3 boss_key_app.py
```

At runtime, the app writes `config.json` and `boss_key_app.log` beside the entrypoint. The repository intentionally keeps only `config.example.json`.

## Build a single-file executable

```powershell
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

## Tests

Compile check:

```powershell
py -3 -m compileall boss_key_app.py bosskey tests
```

Unit tests:

```powershell
py -3 -m unittest discover -s tests -v
```

## Configuration notes

- `target_process_name`: primary target matching field
- `target_window_title`, `target_window_class`, and `target_pid`: optional narrowing fields
- `overlay_image`: custom overlay image configuration
- `ad_image_crops`: crop, focus, and zoom metadata for ad images
- `profiles`: named configuration snapshots

Start from `config.example.json` when creating a local setup.

## Release notes

See [CHANGELOG.md](./CHANGELOG.md) for the full bilingual release history.

## Repository status

This repository is prepared for public GitHub hosting and includes only source code, assets, tests, and build scripts relevant to the application.
