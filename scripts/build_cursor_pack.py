#!/usr/bin/env python3
"""
build_cursor_pack.py — Config-Driven Cross-Platform Animated Pixel Cursor Builder

Reads `<project_dir>/cursor_config.json` and builds:
  - Crisp pixel-locked 48x48 (Compact Recommended), 64x64 (Fine HD), 32x32 (Classic Mini)
  - Windows 10/11 packages (.ani + Install.inf + 1-click PowerShell/BAT installer & uninstaller)
  - macOS Mousecape .cape HiDPI Retina (1x + @2x) animated packs + README_macOS.md
  - Linux X11/Wayland multi-DPI (32/48/64/96) Xcursor theme + symlinks + install.sh
  - Animated per-cursor GIFs, 6x3 half-white/half-dark hotspot QA sheet, and interactive HTML 1:1 testbed

Usage:
  python scripts/build_cursor_pack.py --config cursor_config.json
"""

import argparse
import base64
import io
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import pixel_pipeline as pp

DEFAULT_CURSOR_DEFS = [
    dict(id="01_normal",      sheet="sheet1.png", row=0, cn="常规选择",    en="Normal Select",         desc="", align="top-left",    hot_mode="top-left",  frame_ms=170, win_reg="Arrow",       win_inf="pointer"),
    dict(id="02_link",        sheet="sheet1.png", row=1, cn="链接选择",    en="Link Select",           desc="", align="top-left",    hot_mode="finger-tl", frame_ms=145, win_reg="Hand",        win_inf="link"),
    dict(id="03_busy",        sheet="sheet1.png", row=2, cn="繁忙等待",    en="Busy",                  desc="", align="center",      hot_mode="center",    frame_ms=130, win_reg="Wait",        win_inf="busy"),
    dict(id="04_working",     sheet="sheet2.png", row=0, cn="后台运行",    en="Working in Background", desc="", align="top-left",    hot_mode="top-left",  frame_ms=145, win_reg="AppStarting", win_inf="work"),
    dict(id="05_help",        sheet="sheet2.png", row=1, cn="帮助选择",    en="Help Select",           desc="", align="top-left",    hot_mode="top-left",  frame_ms=165, win_reg="Help",        win_inf="help"),
    dict(id="06_unavailable", sheet="sheet2.png", row=2, cn="不可用",      en="Unavailable",           desc="", align="top-left",    hot_mode="top-left",  frame_ms=140, win_reg="No",          win_inf="unavailiable"),
    dict(id="07_text",        sheet="sheet3.png", row=0, cn="文本选择",    en="Text Select",           desc="", align="center",      hot_mode="ibeam",     frame_ms=180, win_reg="IBeam",       win_inf="text"),
    dict(id="08_precision",   sheet="sheet3.png", row=1, cn="精确定位",    en="Precision Select",      desc="", align="center",      hot_mode="crosshair", frame_ms=155, win_reg="Crosshair",   win_inf="cross"),
    dict(id="09_handwriting", sheet="sheet3.png", row=2, cn="手写笔",      en="Handwriting",           desc="", align="bottom-left", hot_mode="pen-bl",    frame_ms=160, win_reg="NWPen",       win_inf="hand"),
    dict(id="10_move",        sheet="sheet4.png", row=0, cn="移动",        en="Move",                  desc="", align="center",      hot_mode="center",    frame_ms=140, win_reg="SizeAll",     win_inf="move"),
    dict(id="11_resize_ns",   sheet="sheet4.png", row=1, cn="垂直调整",    en="Vertical Resize",       desc="", align="center",      hot_mode="v-arrow",   frame_ms=150, win_reg="SizeNS",      win_inf="vert"),
    dict(id="12_resize_ew",   sheet="sheet4.png", row=2, cn="水平调整",    en="Horizontal Resize",     desc="", align="center",      hot_mode="h-arrow",   frame_ms=150, win_reg="SizeWE",      win_inf="horz"),
    dict(id="13_resize_nwse", sheet="sheet5.png", row=0, cn="对角线调整1", en="Diagonal Resize 1",     desc="", align="center",      hot_mode="center",    frame_ms=155, win_reg="SizeNWSE",    win_inf="dgn1"),
    dict(id="14_resize_nesw", sheet="sheet5.png", row=1, cn="对角线调整2", en="Diagonal Resize 2",     desc="", align="center",      hot_mode="center",    frame_ms=155, win_reg="SizeNESW",    win_inf="dgn2"),
    dict(id="15_alternate",   sheet="sheet5.png", row=2, cn="候选选择",    en="Alternate Select",      desc="", align="top-right",   hot_mode="top-right", frame_ms=155, win_reg="UpArrow",     win_inf="alternate"),
    dict(id="16_location",    sheet="sheet6.png", row=0, cn="位置选择",    en="Location Select",       desc="", align="top-left",    hot_mode="top-left",  frame_ms=155, win_reg="Pin",         win_inf="pin"),
    dict(id="17_person",      sheet="sheet6.png", row=1, cn="人员选择",    en="Person Select",         desc="", align="top-left",    hot_mode="top-left",  frame_ms=155, win_reg="Person",      win_inf="person"),
    dict(id="18_grab",        sheet="sheet6.png", row=2, cn="抓手拖拽",    en="Grab / Drag",           desc="", align="top-left",    hot_mode="top-left",  frame_ms=140, win_reg=None,          win_inf=None),
]


def slice_validated_sheet_locked(sheet: Image.Image) -> list[list[Image.Image]]:
    """Keep the shared cell coordinate system of the validated 4x3 sheets.

    Cropping each animation frame to its own silhouette moves a fixed function
    symbol when the character tilts or rises. A union crop per row preserves
    intentional character motion while keeping arrow tips and shafts still.
    """
    width, height = sheet.size
    rows = []
    for row in range(3):
        cells = [sheet.crop((round(col * width / 4), round(row * height / 3),
                             round((col + 1) * width / 4), round((row + 1) * height / 3)))
                 for col in range(4)]
        boxes = [cell.getbbox() for cell in cells]
        if any(box is None for box in boxes):
            raise ValueError(f'Empty frame in sprite-sheet row {row}')
        union = (min(box[0] for box in boxes), min(box[1] for box in boxes),
                 max(box[2] for box in boxes), max(box[3] for box in boxes))
        rows.append([cell.crop(union) for cell in cells])
    return rows


def register_frames_to_first(frames: list[Image.Image], max_shift: int = 3) -> list[Image.Image]:
    """Align frames 2..N against frame 1 via silhouette overlap maximization to eliminate jitter."""
    ref = (np.array(frames[0])[:, :, 3] > 128).astype(np.float32)
    h, w = ref.shape
    aligned = [frames[0]]
    for fr in frames[1:]:
        mask = (np.array(fr)[:, :, 3] > 128).astype(np.float32)
        best_score = -1.0
        best_dy = best_dx = 0
        for dy in range(-max_shift, max_shift + 1):
            for dx in range(-max_shift, max_shift + 1):
                y0_r, y1_r = max(0, dy), min(h, h + dy)
                x0_r, x1_r = max(0, dx), min(w, w + dx)
                y0_m, y1_m = max(0, -dy), min(h, h - dy)
                x0_m, x1_m = max(0, -dx), min(w, w - dx)
                ov = float((ref[y0_r:y1_r, x0_r:x1_r] * mask[y0_m:y1_m, x0_m:x1_m]).sum())
                score = ov - 0.15 * (abs(dx) + abs(dy))
                if score > best_score:
                    best_score, best_dy, best_dx = score, dy, dx
        if best_dy == 0 and best_dx == 0:
            aligned.append(fr)
        else:
            out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            out.paste(fr, (best_dx, best_dy), fr)
            aligned.append(out)
    return aligned


def compute_smart_hotspot(frame: Image.Image, hot_mode: str) -> tuple[int, int]:
    arr = np.array(frame)
    h, w, _ = arr.shape
    ys, xs = np.where(arr[:, :, 3] > 128)
    if len(ys) == 0:
        return (w // 2, h // 2)

    def solid_coords():
        a = arr[:, :, 3] > 128
        pad = np.pad(a.astype(int), 1, mode="constant")
        nb = (
            pad[:-2, :-2] + pad[:-2, 1:-1] + pad[:-2, 2:]
            + pad[1:-1, :-2] + pad[1:-1, 1:-1] + pad[1:-1, 2:]
            + pad[2:, :-2] + pad[2:, 1:-1] + pad[2:, 2:]
        )
        return np.where(a & (nb >= 5))

    if hot_mode == "top-left":
        idx = int(np.argmin(xs + ys))
        return (int(xs[idx]), int(ys[idx]))
    elif hot_mode == "finger-tl":
        sy, sx = solid_coords()
        if len(sy) > 0:
            idx = int(np.argmin(sx + sy))
            return (int(sx[idx]), int(sy[idx]))
        idx = int(np.argmin(xs + ys))
        return (int(xs[idx]), int(ys[idx]))
    elif hot_mode == "top-right":
        idx = int(np.argmin((w - 1 - xs) + ys))
        return (int(xs[idx]), int(ys[idx]))
    elif hot_mode == "pen-bl":
        sy, sx = solid_coords()
        if len(sy) > 0:
            idx = int(np.argmin(sx + (h - 1 - sy)))
            return (int(sx[idx]), int(sy[idx]))
        idx = int(np.argmin(xs + (h - 1 - ys)))
        return (int(xs[idx]), int(ys[idx]))
    elif hot_mode == "ibeam":
        a = arr[:, :, 3] > 128
        bright = a & (arr[:, :, 0].astype(int) + arr[:, :, 1].astype(int) + arr[:, :, 2].astype(int) > 480)
        col_counts = bright[:, : int(w * 0.45)].sum(axis=0)
        if col_counts.max() > h * 0.35:
            bx = int(np.argmax(col_counts))
            yc = np.where(bright[:, bx])[0]
            return (bx, int(round((yc.min() + yc.max()) / 2.0)))
        return (int(w * 0.20), h // 2)
    elif hot_mode == "crosshair":
        return (int(w * 0.20), int(h * 0.22))
    elif hot_mode == "v-arrow":
        a = arr[:, :, 3] > 128
        bright = a & (arr[:, :, 0].astype(int) + arr[:, :, 1].astype(int) + arr[:, :, 2].astype(int) > 480)
        col_counts = bright[:, : int(w * 0.48)].sum(axis=0)
        if col_counts.max() > h * 0.35:
            bx = int(np.argmax(col_counts))
            yc = np.where(bright[:, bx])[0]
            return (bx, int(round((yc.min() + yc.max()) / 2.0)))
        return (int(w * 0.16), h // 2)
    elif hot_mode == "h-arrow":
        a = arr[:, :, 3] > 128
        bright = a & (arr[:, :, 0].astype(int) + arr[:, :, 1].astype(int) + arr[:, :, 2].astype(int) > 480)
        row_counts = bright[int(h * 0.50):, :].sum(axis=1)
        if row_counts.max() > w * 0.35:
            by = int(h * 0.50) + int(np.argmax(row_counts))
            xr = np.where(bright[by, :])[0]
            return (int(round((xr.min() + xr.max()) / 2.0)), by)
        return (w // 2, int(h * 0.78))
    elif hot_mode == "bottom-left":
        idx = int(np.argmin(xs + (h - 1 - ys)))
        return (int(xs[idx]), int(ys[idx]))
    return (w // 2, h // 2)


def build_windows_pack(cfg: dict, cursor_defs: list[dict], all_data: dict, size: int, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    win_defs = [c for c in cursor_defs if c.get("win_reg")]
    pack_name = cfg["pack_name"]
    install_folder = cfg["install_folder"]
    author = cfg.get("author", "Pixel Cursor Studio")

    for c in win_defs:
        cid = c["id"]
        frames = all_data[cid]["sizes"][size]["frames"]
        hx, hy = all_data[cid]["sizes"][size]["hotspot"]
        pp.write_ani_file(
            frames, hx, hy, out_dir / f"{cid}.ani",
            frame_ms=c["frame_ms"],
            title=f"{pack_name} - {c['en']} ({size}px)",
            author=author,
        )

    scheme_name = f"{cfg['scheme_prefix']} ({size}px)"
    inf_dir = f"{install_folder}_{size}px"
    inf_lines = [
        "[Version]", 'signature="$CHICAGO$"', "",
        "[DefaultInstall]", "CopyFiles = Scheme.Cur", "AddReg    = Scheme.Reg", "",
        "[DestinationDirs]", 'Scheme.Cur = 10,"%CUR_DIR%"', "",
        "[Scheme.Reg]",
        'HKCU,"Control Panel\\Cursors\\Schemes","%SCHEME_NAME%",,"%10%\\%CUR_DIR%\\%pointer%,%10%\\%CUR_DIR%\\%help%,%10%\\%CUR_DIR%\\%work%,%10%\\%CUR_DIR%\\%busy%,%10%\\%CUR_DIR%\\%cross%,%10%\\%CUR_DIR%\\%text%,%10%\\%CUR_DIR%\\%hand%,%10%\\%CUR_DIR%\\%unavailiable%,%10%\\%CUR_DIR%\\%vert%,%10%\\%CUR_DIR%\\%horz%,%10%\\%CUR_DIR%\\%dgn1%,%10%\\%CUR_DIR%\\%dgn2%,%10%\\%CUR_DIR%\\%move%,%10%\\%CUR_DIR%\\%alternate%,%10%\\%CUR_DIR%\\%link%,%10%\\%CUR_DIR%\\%pin%,%10%\\%CUR_DIR%\\%person%"',
        "", "[Scheme.Cur]",
    ]
    for c in win_defs:
        inf_lines.append(f"{c['id']}.ani")
    inf_lines += ["", "[Strings]", f'CUR_DIR       = "Cursors\\{inf_dir}"', f'SCHEME_NAME   = "{scheme_name}"']
    for c in win_defs:
        inf_lines.append(f'{c["win_inf"]:14s}= "{c["id"]}.ani"')
    (out_dir / "Install.inf").write_text("\r\n".join(inf_lines) + "\r\n", encoding="utf-8")

    acc_cursor_size = {32: 1, 48: 2, 64: 3}.get(size, 2)
    reg_entries = "\n".join(f'    "{c["win_reg"]}" = (Join-Path $installDir "{c["id"]}.ani")' for c in win_defs)
    ps1_install = f'''# {scheme_name} - Instant Windows 10/11 Installer
$ErrorActionPreference = "Stop"
$srcDir = $PSScriptRoot
$installDir = Join-Path $env:LOCALAPPDATA "{install_folder}\\{size}px"
New-Item -ItemType Directory -Force -Path $installDir | Out-Null
Copy-Item (Join-Path $srcDir "*.ani") $installDir -Force

$regPath = "HKCU:\\Control Panel\\Cursors"
$map = @{{
{reg_entries}
}}
foreach ($k in $map.Keys) {{ Set-ItemProperty -Path $regPath -Name $k -Value $map[$k] }}
Set-ItemProperty -Path $regPath -Name "(Default)" -Value "{scheme_name}"
Set-ItemProperty -Path $regPath -Name "Scheme Source" -Value 1 -Type DWord
Set-ItemProperty -Path $regPath -Name "CursorBaseSize" -Value {size} -Type DWord

$accPath = "HKCU:\\Software\\Microsoft\\Accessibility"
if (-not (Test-Path $accPath)) {{ New-Item -Path $accPath -Force | Out-Null }}
Set-ItemProperty -Path $accPath -Name "CursorSize" -Value {acc_cursor_size} -Type DWord

$schemesPath = "HKCU:\\Control Panel\\Cursors\\Schemes"
if (-not (Test-Path $schemesPath)) {{ New-Item -Path $schemesPath -Force | Out-Null }}
$schemeVal = @(
    "01_normal.ani","05_help.ani","04_working.ani","03_busy.ani",
    "08_precision.ani","07_text.ani","09_handwriting.ani","06_unavailable.ani",
    "11_resize_ns.ani","12_resize_ew.ani","13_resize_nwse.ani","14_resize_nesw.ani",
    "10_move.ani","15_alternate.ani","02_link.ani","16_location.ani","17_person.ani"
) | ForEach-Object {{ Join-Path $installDir $_ }}
Set-ItemProperty -Path $schemesPath -Name "{scheme_name}" -Value ($schemeVal -join ",")

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class CursorRefreshWin11 {{
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfoW(uint uiAction, uint uiParam, uint pvParam, uint fWinIni);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfoW(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni);
}}
"@
$ok1 = [CursorRefreshWin11]::SystemParametersInfoW(0x2029, 0, [uint32]{size}, 3)
$ok2 = [CursorRefreshWin11]::SystemParametersInfoW(0x0057, 0, [IntPtr]::Zero, 2)
Write-Host "[OK] Installed & Activated: {scheme_name} (SizeOK=$ok1, CurOK=$ok2)" -ForegroundColor Green
'''
    (out_dir / "install_cursor.ps1").write_text(ps1_install, encoding="utf-8-sig")
    (out_dir / f"Install_{size}px.bat").write_text(
        '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_cursor.ps1"\r\npause\r\n',
        encoding="ascii",
    )

    ps1_restore = '''$regPath = "HKCU:\\Control Panel\\Cursors"
$keys = @("Arrow","Help","AppStarting","Wait","Crosshair","IBeam","NWPen","No","SizeNS","SizeWE","SizeNWSE","SizeNESW","SizeAll","UpArrow","Hand","Pin","Person")
foreach ($k in $keys) { Set-ItemProperty -Path $regPath -Name $k -Value "" }
Set-ItemProperty -Path $regPath -Name "(Default)" -Value ""
Set-ItemProperty -Path $regPath -Name "Scheme Source" -Value 0 -Type DWord
Set-ItemProperty -Path $regPath -Name "CursorBaseSize" -Value 32 -Type DWord
$accPath = "HKCU:\\Software\\Microsoft\\Accessibility"
if (Test-Path $accPath) { Set-ItemProperty -Path $accPath -Name "CursorSize" -Value 1 -Type DWord }
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class CursorRestoreWin11 {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfoW(uint uiAction, uint uiParam, uint pvParam, uint fWinIni);
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfoW(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni);
}
"@
[CursorRestoreWin11]::SystemParametersInfoW(0x2029, 0, [uint32]32, 3) | Out-Null
[CursorRestoreWin11]::SystemParametersInfoW(0x0057, 0, [IntPtr]::Zero, 2) | Out-Null
Write-Host "[OK] Restored Windows default cursors!" -ForegroundColor Green
'''
    (out_dir / "restore_default.ps1").write_text(ps1_restore, encoding="utf-8-sig")
    (out_dir / "Restore_Windows_Default.bat").write_text(
        '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0restore_default.ps1"\r\npause\r\n',
        encoding="ascii",
    )


def build_macos_packs(cfg: dict, all_data: dict, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    mac_map = {
        "com.apple.coregraphics.Arrow": "01_normal",
        "com.apple.cursor.13":          "02_link",
        "com.apple.coregraphics.Wait":  "03_busy",
        "com.apple.cursor.4":           "04_working",
        "com.apple.cursor.40":          "05_help",
        "com.apple.cursor.3":           "06_unavailable",
        "com.apple.coregraphics.IBeam": "07_text",
        "com.apple.cursor.26":          "07_text",
        "com.apple.cursor.7":           "08_precision",
        "com.apple.coregraphics.Move":  "10_move",
        "com.apple.cursor.28":          "11_resize_ns",
        "com.apple.cursor.23":          "11_resize_ns",
        "com.apple.cursor.29":          "12_resize_ew",
        "com.apple.cursor.19":          "12_resize_ew",
        "com.apple.cursor.30":          "13_resize_nwse",
        "com.apple.cursor.31":          "14_resize_nesw",
        "com.apple.coregraphics.Alias": "15_alternate",
        "com.apple.coregraphics.Copy":  "17_person",
        "com.apple.cursor.12":          "18_grab",
        "com.apple.cursor.11":          "18_grab",
        "com.apple.cursor.2":           "16_location",
    }
    slug = cfg["slug"]
    for base_size in (48, 64, 32):
        spec = {}
        for mac_key, cid in mac_map.items():
            f1 = all_data[cid]["sizes"][base_size]["frames"]
            hx, hy = all_data[cid]["sizes"][base_size]["hotspot"]
            f2 = [im.resize((base_size * 2, base_size * 2), Image.Resampling.NEAREST) for im in f1]
            spec[mac_key] = {
                "frames_1x": f1, "frames_2x": f2,
                "hot_x": hx, "hot_y": hy,
                "frame_ms": all_data[cid]["meta"]["frame_ms"],
            }
        pp.write_mousecape_file(
            spec,
            out_dir / f"{slug}_{base_size}px_Retina.cape",
            cape_name=f"{cfg['pack_name']} ({base_size}px)",
            identifier=f"{cfg['macos_identifier']}.{base_size}",
            author=cfg.get("author", "Pixel Cursor Studio"),
        )

    readme = (
        f"# macOS 安装指南（{cfg['pack_name_cn']} · Retina @2x 免关 SIP）\n\n"
        "1. 安装免费开源软件 **Mousecape**（GitHub 搜索 `alexzielenski/Mousecape` Releases）。\n"
        f"2. 打开 Mousecape，点击 `File -> Import Cape...`，选择任意尺寸文件：\n"
        f"   - `{slug}_48px_Retina.cape`（推荐：轻巧黄金尺寸）\n"
        f"   - `{slug}_64px_Retina.cape`（高清细腻大尺寸）\n"
        f"   - `{slug}_32px_Retina.cape`（经典迷你尺寸）\n"
        "3. 右键主题选择 **Apply** 即刻生效！（开启 Mousecape Helper 可重启自动保留）\n"
    )
    (out_dir / "README_macOS.md").write_text(readme, encoding="utf-8")


def build_linux_theme(cfg: dict, all_data: dict, out_dir: Path):
    theme_name = cfg["linux_theme_name"]
    theme_dir = out_dir / theme_name
    cur_dir = theme_dir / "cursors"
    if theme_dir.exists():
        shutil.rmtree(theme_dir)
    cur_dir.mkdir(parents=True, exist_ok=True)

    linux_map = {
        "default":      ("01_normal",      ["left_ptr", "arrow", "top_left_arrow"]),
        "pointer":      ("02_link",        ["hand", "hand1", "hand2", "pointing_hand", "openhand"]),
        "wait":         ("03_busy",        ["watch", "clock"]),
        "progress":     ("04_working",     ["left_ptr_watch", "half-busy"]),
        "help":         ("05_help",        ["question_arrow", "whats_this", "left_ptr_help"]),
        "not-allowed":  ("06_unavailable", ["crossed_circle", "no-drop", "forbidden", "circle"]),
        "text":         ("07_text",        ["xterm", "ibeam", "vertical-text"]),
        "crosshair":    ("08_precision",   ["cross", "tcross", "plus", "cell"]),
        "pencil":       ("09_handwriting", ["draft", "color-picker"]),
        "move":         ("10_move",        ["fleur", "all-scroll", "size_all", "dnd-move"]),
        "ns-resize":    ("11_resize_ns",   ["sb_v_double_arrow", "v_double_arrow", "size_ver", "n-resize", "s-resize", "row-resize", "split_v"]),
        "ew-resize":    ("12_resize_ew",   ["sb_h_double_arrow", "h_double_arrow", "size_hor", "e-resize", "w-resize", "col-resize", "split_h"]),
        "nwse-resize":  ("13_resize_nwse", ["size_fdiag", "nw-resize", "se-resize", "top_left_corner", "bottom_right_corner", "bd_double_arrow"]),
        "nesw-resize":  ("14_resize_nesw", ["size_bdiag", "ne-resize", "sw-resize", "top_right_corner", "bottom_left_corner", "fd_double_arrow"]),
        "up-arrow":     ("15_alternate",   ["right_ptr", "center_ptr", "draft_large"]),
        "context-menu": ("16_location",    ["alias", "link", "dnd-link"]),
        "copy":         ("17_person",      ["dnd-copy", "plus"]),
        "grab":         ("18_grab",        ["grabbing", "closedhand", "dnd-none"]),
    }

    for primary, (cid, _) in linux_map.items():
        sized = {}
        for sz in (32, 48, 64):
            sized[sz] = (all_data[cid]["sizes"][sz]["frames"], *all_data[cid]["sizes"][sz]["hotspot"])
        f48 = all_data[cid]["sizes"][48]["frames"]
        hx48, hy48 = all_data[cid]["sizes"][48]["hotspot"]
        sized[96] = ([im.resize((96, 96), Image.Resampling.NEAREST) for im in f48], hx48 * 2, hy48 * 2)
        pp.write_xcursor_file(sized, cur_dir / primary, frame_ms=all_data[cid]["meta"]["frame_ms"])

    (theme_dir / "index.theme").write_text(
        f"[Icon Theme]\nName={cfg['pack_name']}\n"
        f"Comment={cfg['pack_name']} animated pixel cursors (Multi-DPI 32/48/64/96)\nInherits=default\n",
        encoding="utf-8",
    )

    symlink_cmds = [f'ln -sf "{primary}" "$DEST/cursors/{al}"' for primary, (_, aliases) in linux_map.items() for al in aliases if al != primary]
    install_sh = (
        "#!/usr/bin/env bash\nset -euo pipefail\n"
        'SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"\n'
        f'DEST="$HOME/.local/share/icons/{theme_name}"\n'
        'mkdir -p "$DEST/cursors"\n'
        f'cp -rf "$SCRIPT_DIR/{theme_name}/"* "$DEST/"\n'
        + "\n".join(symlink_cmds)
        + f'\necho "[OK] Installed {theme_name} to $DEST"\n'
        f'echo "  GNOME:    gsettings set org.gnome.desktop.interface cursor-theme \'{theme_name}\' && gsettings set org.gnome.desktop.interface cursor-size 48"\n'
        f'echo "  KDE:      System Settings -> Cursors -> {cfg["pack_name"]} (Size: 48 or 64)"\n'
        f'echo "  Hyprland: hyprctl setcursor {theme_name} 48"\n'
    )
    (out_dir / "install.sh").write_text(install_sh, encoding="utf-8", newline="\n")


def build_showcase_and_playground(cfg: dict, cursor_defs: list[dict], all_data: dict, preview_dir: Path):
    preview_dir.mkdir(parents=True, exist_ok=True)
    gifs_dir = preview_dir / "gifs"
    gifs_dir.mkdir(exist_ok=True)

    ar, ag, ab = cfg.get("accent_rgb", [232, 46, 66])
    sr, sg, sb = cfg.get("accent_secondary_rgb", [255, 224, 72])
    accent_hex = f"#{ar:02x}{ag:02x}{ab:02x}"
    second_hex = f"#{sr:02x}{sg:02x}{sb:02x}"

    cols, rows = 6, 3
    card_w, card_h, pad = 228, 252, 16
    sheet_w = cols * card_w + (cols + 1) * pad
    sheet_h = rows * card_h + (rows + 1) * pad + 64
    overview = Image.new("RGBA", (sheet_w, sheet_h), (18, 18, 22, 255))
    draw = ImageDraw.Draw(overview)
    draw.rectangle([0, 0, sheet_w, 56], fill=(26, 24, 30, 255))
    draw.text((24, 18), f"{cfg['pack_name'].upper()}  |  18 ANIMATED CURSORS (48px / 64px / 32px)  |  WIN / MACOS / LINUX", fill=(246, 244, 248, 255))

    playground_items = []
    for idx, c in enumerate(cursor_defs):
        cid = c["id"]
        f64 = all_data[cid]["sizes"][64]["frames"]
        f48 = all_data[cid]["sizes"][48]["frames"]
        f32 = all_data[cid]["sizes"][32]["frames"]
        hx64, hy64 = all_data[cid]["sizes"][64]["hotspot"]
        hx48, hy48 = all_data[cid]["sizes"][48]["hotspot"]
        hx32, hy32 = all_data[cid]["sizes"][32]["hotspot"]

        pp.save_animated_gif(f64, gifs_dir / f"{cid}_64px.gif", frame_ms=c["frame_ms"], scale=2)

        r, col = divmod(idx, cols)
        x0 = pad + col * (card_w + pad)
        y0 = 56 + pad + r * (card_h + pad)
        draw.rounded_rectangle([x0, y0, x0 + card_w, y0 + card_h], radius=12, fill=(30, 28, 36, 255), outline=(ar, ag, ab, 210), width=2)

        ix, iy = x0 + 18, y0 + 12
        draw.rectangle([ix, iy, ix + 96, iy + 192], fill=(246, 246, 248, 255))
        draw.rectangle([ix + 96, iy, ix + 192, iy + 192], fill=(20, 20, 26, 255))
        overview.alpha_composite(f64[0].resize((192, 192), Image.Resampling.NEAREST), (ix, iy))

        # Bright cyan hotspot verification circle!
        hpx, hpy = ix + hx64 * 3 + 1, iy + hy64 * 3 + 1
        draw.ellipse([hpx - 5, hpy - 5, hpx + 5, hpy + 5], outline=(0, 238, 255, 255), width=2)

        draw.text((x0 + 14, y0 + 212), f"{cid[:2]} {c['en']}", fill=(sr, sg, sb, 255))
        draw.text((x0 + 14, y0 + 230), f"Hot64:({hx64},{hy64}) Hot48:({hx48},{hy48})", fill=(215, 210, 222, 255))

        def to_b64_list(frames):
            out = []
            for im in frames:
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                out.append("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"))
            return out

        playground_items.append({
            "id": cid, "cn": c["cn"], "en": c["en"], "desc": c.get("desc", ""),
            "frame_ms": c["frame_ms"],
            "frames": {"48": to_b64_list(f48), "64": to_b64_list(f64), "32": to_b64_list(f32)},
            "hotspots": {"48": [hx48, hy48], "64": [hx64, hy64], "32": [hx32, hy32]},
        })

    overview.save(preview_dir / "all_18_cursors_overview.png")

    anim_cards = []
    cw2, ch2 = 84, 84
    sw2, sh2 = cols * cw2 + 24, rows * ch2 + 24
    for fi in range(4):
        frame_img = Image.new("RGBA", (sw2, sh2), (20, 20, 26, 255))
        d2 = ImageDraw.Draw(frame_img)
        for idx, c in enumerate(cursor_defs):
            r, col = divmod(idx, cols)
            x0, y0 = 12 + col * cw2, 12 + r * ch2
            d2.rounded_rectangle([x0 + 4, y0 + 4, x0 + cw2 - 4, y0 + ch2 - 4], radius=8, fill=(34, 30, 40, 255))
            frame_img.alpha_composite(all_data[c["id"]]["sizes"][64]["frames"][fi], (x0 + 10, y0 + 10))
        anim_cards.append(frame_img)
    pp.save_animated_gif(anim_cards, preview_dir / "all_18_cursors_animated_1x.gif", frame_ms=155, scale=2)

    zones_html = "\n".join(
        f'    <div class="zone" data-cur="{c["id"]}">{c["id"][:2]} · {c["cn"]} ({c["en"]})'
        + (f'<br><small>{c["desc"]}</small>' if c.get("desc") else '') + '</div>'
        for c in cursor_defs
    )
    data_json = json.dumps(playground_items, ensure_ascii=False)
    default_sz = str(cfg.get("default_size", 48))
    html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8" />
<title>{cfg['pack_name_cn']} — 1:1 实测台</title>
<style>
  * {{ box-sizing: border-box; user-select: none; }}
  body {{ margin: 0; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; background: #121216; color: #f2f2f5; min-height: 100vh; }}
  body.theme-light {{ background: #f4f4f7; color: #1c1c22; }}
  body.hide-native, body.hide-native * {{ cursor: none !important; }}
  #live-cursor {{ position: fixed; left: 0; top: 0; pointer-events: none; z-index: 99999; image-rendering: pixelated; display: none; }}
  header {{ position: sticky; top: 0; z-index: 100; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
            padding: 14px 24px; background: rgba(22,20,26,0.94); border-bottom: 2px solid {accent_hex}; color: #f4f2f4; }}
  .title {{ font-size: 18px; font-weight: 700; display: flex; align-items: center; gap: 10px; }}
  .badge {{ font-size: 12px; padding: 3px 9px; border-radius: 999px; background: rgba(255,255,255,0.1); color: {second_hex}; border: 1px solid {second_hex}; }}
  button {{ border: 1px solid rgba(255,255,255,0.22); background: rgba(255,255,255,0.07); color: inherit; padding: 6px 12px; border-radius: 8px; font-size: 13px; font-weight: 600; }}
  button.active {{ background: {accent_hex}; color: #fff; border-color: {accent_hex}; }}
  .container {{ max-width: 1300px; margin: 22px auto; padding: 0 20px 60px; }}
  .sandbox {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 28px; padding: 16px; border-radius: 16px;
              background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.15); }}
  .zone {{ padding: 14px; border-radius: 12px; text-align: center; font-weight: 600; font-size: 13px; border: 1px dashed {second_hex}; background: rgba(255,255,255,0.03); }}
  .zone:hover {{ background: rgba(255,255,255,0.12); }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(195px, 1fr)); gap: 14px; }}
  .card {{ padding: 14px; border-radius: 14px; text-align: center; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.15); }}
  .card:hover {{ border-color: {second_hex}; }}
  .stage {{ width: 144px; height: 144px; margin: 0 auto 10px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
            background: linear-gradient(90deg, #f5f5f7 50%, #18181e 50%); }}
  .stage img {{ image-rendering: pixelated; }}
  #hud {{ position: fixed; right: 16px; bottom: 16px; padding: 8px 14px; border-radius: 10px; background: rgba(20,18,24,0.92); color: {second_hex}; font-size: 12px; border: 1px solid {accent_hex}; z-index: 200; }}
</style></head>
<body class="hide-native">
<img id="live-cursor" alt="cursor" />
<header>
  <div class="title"><span>{cfg['pack_name_cn']} — 1:1 实测台</span><span class="badge">18 枚动态像素 · Win/macOS/Linux</span></div>
  <div>
    <button id="sz48" onclick="setSize('48')">48px 推荐</button>
    <button id="sz64" onclick="setSize('64')">64px 高清</button>
    <button id="sz32" onclick="setSize('32')">32px 迷你</button>
    <button onclick="document.body.classList.toggle('theme-light')">明暗背景</button>
    <button onclick="document.body.classList.toggle('hide-native')">显隐系统指针</button>
  </div>
</header>
<div class="container">
  <h3>悬停测试区（1:1 实机手感体验）</h3>
  <div class="sandbox">{zones_html}</div>
  <h3>全套 18 枚动态指针一览</h3>
  <div class="grid" id="grid"></div>
</div>
<div id="hud"></div>
<script>
const CURSORS = {data_json};
const byId = Object.fromEntries(CURSORS.map(c => [c.id, c]));
let curSize = '{default_sz}', activeId = '01_normal', frameIdx = 0, lastTick = 0, mx = -200, my = -200;
const live = document.getElementById('live-cursor'), hud = document.getElementById('hud'), grid = document.getElementById('grid');
const cardImgs = [];
CURSORS.forEach(c => {{
  const card = document.createElement('div');
  card.className = 'card';
  card.innerHTML = `<div class="stage"><img width="128" height="128"/></div><div><b>${{c.id.slice(0,2)}} · ${{c.cn}}</b></div><div style="font-size:11px;opacity:.75">${{c.en}} · ${{c.frame_ms}}ms</div>`;
  card.addEventListener('mouseenter', () => setActive(c.id));
  card.addEventListener('mouseleave', () => setActive('01_normal'));
  grid.appendChild(card);
  cardImgs.push({{ el: card.querySelector('img'), c, idx: 0, last: 0 }});
}});
document.querySelectorAll('.zone').forEach(z => {{
  z.addEventListener('mouseenter', () => setActive(z.dataset.cur));
  z.addEventListener('mouseleave', () => setActive('01_normal'));
}});
function setActive(id) {{ if (!byId[id]) return; activeId = id; frameIdx = 0; updateCursor(); }}
function setSize(sz) {{ curSize = sz; ['48','64','32'].forEach(s => document.getElementById('sz'+s).classList.toggle('active', s === sz)); updateCursor(); }}
function updateCursor() {{
  const c = byId[activeId], sz = Number(curSize), [hx, hy] = c.hotspots[curSize];
  live.width = sz; live.height = sz; live.src = c.frames[curSize][frameIdx % 4];
  live.style.transform = `translate(${{mx - hx}}px, ${{my - hy}}px)`;
  hud.textContent = `当前指针：${{c.id.slice(0,2)}} ${{c.cn}} (${{c.en}}) | ${{sz}}x${{sz}}px | 热点 (${{hx}},${{hy}})`;
}}
window.addEventListener('mousemove', e => {{
  mx = e.clientX; my = e.clientY; live.style.display = 'block';
  const [hx, hy] = byId[activeId].hotspots[curSize];
  live.style.transform = `translate(${{mx - hx}}px, ${{my - hy}}px)`;
}});
function tick(ts) {{
  const c = byId[activeId];
  if (ts - lastTick >= c.frame_ms) {{ lastTick = ts; frameIdx = (frameIdx + 1) % 4; live.src = c.frames[curSize][frameIdx]; }}
  for (const it of cardImgs) {{ if (ts - it.last >= it.c.frame_ms) {{ it.last = ts; it.idx = (it.idx + 1) % 4; it.el.src = it.c.frames['64'][it.idx]; }} }}
  requestAnimationFrame(tick);
}}
setSize(curSize); requestAnimationFrame(tick);
</script></body></html>"""
    (preview_dir / "live_cursor_playground.html").write_text(html, encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description="Build complete cross-platform animated pixel cursor pack")
    p.add_argument("--config", default="cursor_config.json", help="Path to cursor_config.json")
    args = p.parse_args()

    cfg_path = Path(args.config).resolve()
    proj_dir = cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    chroma_key = cfg.get("chroma_key", "green")
    overrides_64 = {k: tuple(v) for k, v in (cfg.get("hotspot_overrides_64") or {}).items()}
    cursor_defs = cfg.get("cursors") or DEFAULT_CURSOR_DEFS

    raw_dir = proj_dir / "raw_sheets"
    sprites_dir = proj_dir / "sprites"
    sprites_dir.mkdir(parents=True, exist_ok=True)

    clean_sheets = {}
    for c in cursor_defs:
        sname = c["sheet"]
        if sname not in clean_sheets:
            spath = raw_dir / sname
            if not spath.exists():
                raise FileNotFoundError(f"Missing sprite sheet: {spath}")
            print(f"[Extract] Chroma-keying ({chroma_key}) {sname} ...")
            clean_sheets[sname] = pp.remove_chroma_background(Image.open(spath), key=chroma_key)

    sheet_cells = {sname: slice_validated_sheet_locked(clean) for sname, clean in clean_sheets.items()}

    all_data = {}
    summary = []
    for c in cursor_defs:
        cid = c["id"]
        raw_frames = sheet_cells[c["sheet"]][c["row"]]
        sizes_dict = {}
        hx64_master = hy64_master = 0
        for sz in (64, 48, 32):
            norm = pp.normalize_animation_frames(raw_frames, canvas_size=sz, align=c["align"], margin=1)
            sized_override = (cfg.get('hotspot_overrides_by_size', {}).get(cid, {}).get(str(sz)))
            if sized_override is not None:
                hx, hy = sized_override
                if sz == 64:
                    hx64_master, hy64_master = hx, hy
            elif sz == 64:
                hx, hy = overrides_64[cid] if cid in overrides_64 else compute_smart_hotspot(norm[0], c["hot_mode"])
                hx64_master, hy64_master = hx, hy
            elif cid in overrides_64 or c["hot_mode"] in ("pen-bl", "finger-tl", "crosshair", "ibeam", "v-arrow", "h-arrow", "top-left", "top-right"):
                hx = max(0, min(sz - 1, int(round(hx64_master * sz / 64.0))))
                hy = max(0, min(sz - 1, int(round(hy64_master * sz / 64.0))))
            else:
                hx, hy = compute_smart_hotspot(norm[0], c["hot_mode"])
            sizes_dict[sz] = {"frames": norm, "hotspot": (hx, hy)}
            if sz == 64:
                cdir = sprites_dir / cid
                cdir.mkdir(parents=True, exist_ok=True)
                for fi, fr in enumerate(norm):
                    fr.save(cdir / f"frame_{fi+1}.png")
            sized_dir = sprites_dir / cid / str(sz)
            sized_dir.mkdir(parents=True, exist_ok=True)
            for fi, fr in enumerate(norm):
                fr.save(sized_dir / f"frame_{fi+1}.png")
        all_data[cid] = {"meta": c, "sizes": sizes_dict}
        hx64, hy64 = sizes_dict[64]["hotspot"]
        hx48, hy48 = sizes_dict[48]["hotspot"]
        hx32, hy32 = sizes_dict[32]["hotspot"]
        print(f"  [OK] {cid:16s} ({c['cn']}) | hot64=({hx64},{hy64}) hot48=({hx48},{hy48}) hot32=({hx32},{hy32})")
        summary.append({
            "id": cid, "cn": c["cn"], "en": c["en"],
            "hotspot_64": [hx64, hy64], "hotspot_48": [hx48, hy48], "hotspot_32": [hx32, hy32],
            "frame_ms": c["frame_ms"],
        })

    print("\n[Build] Windows 10/11 .ani packages (48px / 64px / 32px)...")
    for sz in (48, 64, 32):
        build_windows_pack(cfg, cursor_defs, all_data, sz, proj_dir / "dist" / "windows" / f"win_{sz}px")

    print("[Build] macOS Mousecape .cape Retina packages (48px / 64px / 32px)...")
    build_macos_packs(cfg, all_data, proj_dir / "dist" / "macos")

    print("[Build] Linux X11/Wayland Multi-DPI Xcursor theme...")
    build_linux_theme(cfg, all_data, proj_dir / "dist" / "linux")

    print("[Build] Hotspot QA sheet, animated GIFs & Live HTML Playground...")
    build_showcase_and_playground(cfg, cursor_defs, all_data, proj_dir / "preview")

    (proj_dir / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== ALL DONE! {cfg['pack_name']} cross-platform pixel cursor pack built successfully! ===")


if __name__ == "__main__":
    main()
