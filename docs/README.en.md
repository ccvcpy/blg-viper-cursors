# BLG Viper — Blue Snake Animated Pixel Cursors

[中文](../README.md) · **English** · [日本語](README.ja.md) · [한국어](README.ko.md)

An unofficial fan-made cursor pack featuring chibi Viper in a blue-and-pink BLG jersey, accompanied by a little blue snake. **18 states, 4 animation frames per state, and 32×32 / 48×48 / 64×64 sizes.** Artwork was created with AI assistance; the sprites and click hotspots were processed and checked.

![Animated preview](preview.gif)

## Download

**[Download the v1.0 all-platform ZIP](https://github.com/ccvcpy/blg-viper-cursors/releases/download/v1.0/blg_viper_blue_snake_PixelCursors_AllOS_Release.zip)** · [Release page](https://github.com/ccvcpy/blg-viper-cursors/releases/tag/v1.0)

Download the named release asset above. GitHub's automatically generated “Source code” archives contain the project sources, rather than the ready-to-install package.

## Windows 10 / 11

1. Extract the ZIP and open `Windows_一键图形安装器_blg_viper_blue_snake_Setup.exe`.
2. Click **安装 48×48 · 推荐** (Install 48×48 — recommended). The other options are **安装 64×64 · 大号** (large) and **安装 32×32 · 迷你** (mini).
3. The first installation backs up your current cursors. Reopen the installer and click **还原安装前的旧指针** to restore them, or **恢复 Windows 默认** to restore Windows defaults.

Alternative: open `Windows_绿包备用/win_48px/` and run `Install_48px.bat`.

The installer interface is currently in Chinese. Windows uses 17 system cursor roles; the extra grab/drag state is available in the preview and macOS/Linux packages, since Windows has no corresponding global cursor slot.

## macOS

1. Install [Mousecape](https://github.com/alexzielenski/Mousecape/releases).
2. Select `File → Import Cape…` and import a `.cape` from `macOS_Mousecape/`.
3. Right-click the imported theme and select **Apply**.

Includes 1× and 2× Retina resources. The files were format-checked but have not been tested on a Mac.

## Linux

From the extracted package, run:

```bash
bash Linux_Xcursor/install.sh
```

Select **BLG-Viper-Blue-Snake** in your desktop's cursor settings. Includes 32/48/64/96 Xcursor sizes; support varies by desktop environment. The files were format-checked but have not been tested on a Linux desktop.

## Preview and source

The ZIP includes an offline browser playground, a 1080p GIF and a hotspot inspection image. In a source checkout, open `docs/playground.html` in a browser. Cyan circles in [the inspection image](hotspots.png) mark click hotspots.

To rebuild, install Python 3.10+, Pillow and NumPy, then run these commands from the repository root:

```bash
python -m pip install -r requirements.txt
python scripts/build_cursor_pack.py --config cursor_config.json
python scripts/calibrate_cursor_pack.py
python scripts/export_showcase_gif.py --config cursor_config.json
python scripts/build_windows_installer.py --config cursor_config.json
```

Windows executable compilation requires the Windows .NET Framework C# compiler. Build outputs go to `dist/` and previews to `preview/`. All six source sprite sheets are included.

## Credits

Character likenesses, BLG branding and reference artwork belong to their respective rights holders. No separate open license is declared for the complete artwork collection.
