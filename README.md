# BLG Viper · 蓝蛇伙伴像素动态鼠标指针

**语言 / Languages：中文 · [English](docs/README.en.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md)**

以 Viper 的 Q 版造型和浅蓝小蝰蛇为主题，搭配蓝粉 BLG 队服的一套动态鼠标指针。共 **18 种状态 × 4 帧动画**，提供 **48×48 / 64×64 / 32×32** 三种尺寸。

非官方粉丝作品。概念图和动画素材使用 AI 辅助制作，并进行了切图、点击热点校准与文件检查。

![全套动态预览](docs/preview.gif)

## 下载 / Download

**[下载 v1.0 全平台安装包 ZIP](https://github.com/ccvcpy/blg-viper-cursors/releases/download/v1.0/blg_viper_blue_snake_PixelCursors_AllOS_Release.zip)**

[查看 Release 页面](https://github.com/ccvcpy/blg-viper-cursors/releases/tag/v1.0)

请下载 Release 附件中的安装包。GitHub 自动生成的 `Source code` 包用于查看和重新构建项目。

## Windows 10 / 11

1. 解压全平台安装包，双击 `Windows_一键图形安装器_blg_viper_blue_snake_Setup.exe`。
2. 点击 **安装 48×48 · 推荐**。也可选 64×64 大号、32×32 迷你。
3. 首次安装会备份当前指针。以后重新打开安装器，可点 **还原安装前的旧指针** 或 **恢复 Windows 默认**。

备用安装方式：进入 `Windows_绿包备用/win_48px/`，双击 `Install_48px.bat`。

Windows 安装包含 17 种系统指针。第 18 种抓手拖拽用于试用页及 macOS/Linux，Windows 没有对应的全局系统指针槽位。

![Windows 图形安装器](docs/installer.png)

## macOS

1. 安装 [Mousecape](https://github.com/alexzielenski/Mousecape/releases)。
2. 通过 `File → Import Cape…` 导入 `macOS_Mousecape/` 中的 `.cape` 文件。
3. 右键所导入的主题，选择 **Apply**。

包含 1× / 2× Retina 图片资源。macOS 安装包已完成文件格式检查，尚未在真实 Mac 上验证。

## Linux

进入解压后的全平台安装包，运行：

```bash
bash Linux_Xcursor/install.sh
```

随后在桌面设置中选择 **BLG-Viper-Blue-Snake**。主题含 32 / 48 / 64 / 96 多分辨率 Xcursor 资源；具体应用支持取决于所使用的桌面环境。Linux 包已完成文件格式检查，尚未在真实 Linux 桌面上验证。

## 全部状态

常规选择、链接选择、繁忙等待、后台运行、帮助选择、不可用、文本选择、精确定位、手写输入、移动、上下缩放、左右缩放、两种对角线缩放、候选选择、位置选择、人员选择、抓手拖拽。

[点击位置检查图](docs/hotspots.png)中的青色圆圈表示实际点击点。

本地试用：下载源码后，用浏览器打开 `docs/playground.html`，可切换尺寸与明暗背景。

## 从源码构建

需要 Python 3.10+、Pillow 和 NumPy；Windows 图形安装器使用系统自带的 .NET Framework C# 编译器。

```bash
python -m pip install pillow numpy
python scripts/build_cursor_pack.py --config cursor_config.json
python scripts/calibrate_cursor_pack.py
python scripts/export_showcase_gif.py --config cursor_config.json
python scripts/build_windows_installer.py --config cursor_config.json
```

生成文件位于 `dist/`，检查图和试用页位于 `preview/`。项目包含已完成的 6 张原始动作表，无需重新生图即可构建。

## 致谢与素材说明

本项目对动画对齐、热点校准、安装器预览和发布打包进行了调整。

Viper 的姓名与形象、BLG 标识及参考设计涉及的权利归各自权利人所有。本仓库未另外声明整套美术素材的开放授权。

---

Installation guides: [English](docs/README.en.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md).
