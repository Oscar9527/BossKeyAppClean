# Changelog

本文档同时提供中文和英文版本更新说明。

## v0.6.0 - 2026-05-12

### 中文

- 重构设置页预览逻辑，拆分为独立预览模块，并加入调度合并、拖拽节流和签名比对，减少频繁全量重绘。
- 优化伪装窗口广告图渲染，增加原图缓存和渲染缓存，避免重复解码、裁剪和缩放。
- 优化嵌入窗口几何同步，加入稳定态降频与变化后升频机制，降低稳态 CPU 开销。
- 新增覆盖图片功能，支持通过热键直接覆盖目标窗口内容。
- 统一覆盖图片与广告图片的选择逻辑和界面交互。
- 修复裁剪预览与实际渲染不一致的问题。
- 修复隐藏或覆盖较长时间后恢复时仍保持静音的问题。
- 调整默认热键为 `Alt + Q`、`Alt + W`、`Alt + E`。
- 补充针对预览逻辑、渲染缓存、音频恢复和嵌入同步策略的测试。

### English

- Refactored the settings preview into a dedicated module with scheduled refresh merging, drag throttling, and signature-based redraw skipping.
- Optimized disguise image rendering with source-image caching and rendered-image caching to avoid repeated decode, crop, and resize work.
- Improved embedded-window geometry syncing with adaptive polling backoff to reduce steady-state CPU usage.
- Added a dedicated overlay-image feature with hotkey control for covering the target window content.
- Unified the overlay-image picker flow and UI behavior with the ad-image selection experience.
- Fixed crop preview mismatch between the editor and runtime rendering.
- Fixed audio remaining muted after long hide or overlay sessions when the target window was restored.
- Changed the default hotkeys to `Alt + Q`, `Alt + W`, and `Alt + E`.
- Added tests for preview logic, render cache behavior, audio recovery, and embed sync strategy.
