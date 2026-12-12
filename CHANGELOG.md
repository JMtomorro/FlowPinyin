# 版本记录 · Changelog

## v1.0.0 · 2026-12-12

首个公开版本面向 Ubuntu 24.04 LTS、GNOME、Wayland 和 Fcitx 5.1.7。

First release for Ubuntu 24.04 LTS, GNOME, Wayland and Fcitx 5.1.7.

- 轻按左 Shift 或 Ctrl + Space 切换，中文下输入英文后可按左 Shift 原样上屏。大写锁定下直接输入字母。
- 11 pt 浅色面板，横排七项。左右键逐词跨页，保留鼠标单击和滚轮翻页。X11/XWayland ClassicUI 下悬停不改变高亮。
- 保留本地学习，关闭云拼音、英文拼写插位和上屏后预测。安装包不包含个人词库。
- 单文件安装、依赖检查、按用户备份和恢复。支持安装前预览、文件差异检查和重复执行。
- 支持范围与实际验证步骤见[测试说明](CONTRIBUTING.md)。

Tap left Shift to switch modes or commit raw spelling. Navigate seven horizontal candidates across pages, click to select and scroll to change pages. Local learning stays enabled. The Python bundle builds two modules on the target machine and supports preview, backup and conflict-aware restore.
