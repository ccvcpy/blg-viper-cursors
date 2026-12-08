#!/usr/bin/env python3
"""
build_windows_installer.py — Config-Driven Standalone Windows GUI Installer + All-OS Release ZIP Packager

Packages ALL 3 sizes (48px Flagship Recommended / 64px Fine HD / 32px Classic Mini) + live animated
preview into ONE zero-dependency native Windows GUI executable (`<Slug>_Setup.exe`) using built-in
.NET Framework `csc.exe`, AND builds the complete shareable All-OS Release ZIP!
(On macOS/Linux hosts without csc.exe, gracefully skips .exe compilation and still creates the Release ZIP.)

Usage:
  python scripts/build_windows_installer.py --config cursor_config.json
"""

import argparse
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
from PIL import Image

CSC_CANDIDATES = [
    Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"),
    Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"),
]

CSHARP_TEMPLATE = r'''
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

namespace PixelCursorSetup
{
    static class Win32
    {
        [DllImport("user32.dll", SetLastError = true)]
        public static extern bool SystemParametersInfoW(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni);

        public static bool ApplyCursorAndSize(int sizePx)
        {
            SystemParametersInfoW(0x2029, 0, new IntPtr(sizePx), 3);
            return SystemParametersInfoW(0x0057, 0, IntPtr.Zero, 2);
        }
    }

    public class MainForm : Form
    {
        private readonly string _appRoot;
        private readonly string _backupFile;
        private PictureBox _previewBox;
        private Image[] _previewFrames;
        private int _frameIdx = 0;
        private Timer _animTimer;
        private Label _statusLabel;

        private static readonly string[][] CursorMap = new string[][] {
            new[] { "Arrow",       "01_normal.ani" },
            new[] { "Help",        "05_help.ani" },
            new[] { "AppStarting", "04_working.ani" },
            new[] { "Wait",        "03_busy.ani" },
            new[] { "Crosshair",   "08_precision.ani" },
            new[] { "IBeam",       "07_text.ani" },
            new[] { "NWPen",       "09_handwriting.ani" },
            new[] { "No",          "06_unavailable.ani" },
            new[] { "SizeNS",      "11_resize_ns.ani" },
            new[] { "SizeWE",      "12_resize_ew.ani" },
            new[] { "SizeNWSE",    "13_resize_nwse.ani" },
            new[] { "SizeNESW",    "14_resize_nesw.ani" },
            new[] { "SizeAll",     "10_move.ani" },
            new[] { "UpArrow",     "15_alternate.ani" },
            new[] { "Hand",        "02_link.ani" },
            new[] { "Pin",         "16_location.ani" },
            new[] { "Person",      "17_person.ani" },
        };

        public MainForm()
        {
            _appRoot = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "__INSTALL_FOLDER__"
            );
            _backupFile = Path.Combine(_appRoot, "previous_cursors_backup.txt");

            Text = "__TITLE_CN__ — 一键安装器";
            ClientSize = new Size(480, 510);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(18, 18, 24);
            ForeColor = Color.FromArgb(244, 242, 246);
            Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Regular);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }

            LoadPreviewFrames();
            BuildUI();
            FormClosed += (s, e) => {
                if (_animTimer != null) _animTimer.Dispose();
                if (_previewFrames != null) foreach (var frame in _previewFrames) frame.Dispose();
            };
        }

        private void LoadPreviewFrames()
        {
            var list = new List<Image>();
            var asm = Assembly.GetExecutingAssembly();
            for (int i = 1; i <= 4; i++)
            {
                using (var s = asm.GetManifestResourceStream("preview_" + i + ".png")) {
                    if (s != null) {
                        using (var image = Image.FromStream(s)) list.Add(new Bitmap(image));
                    }
                }
            }
            _previewFrames = list.ToArray();
        }

        private void BuildUI()
        {
            var header = new Panel { Dock = DockStyle.Top, Height = 148, BackColor = Color.FromArgb(28, 24, 34) };
            Controls.Add(header);

            _previewBox = new PictureBox { Location = new Point(26, 16), Size = new Size(116, 116), BackColor = Color.FromArgb(38, 34, 48) };
            _previewBox.Paint += (s, e) => {
                e.Graphics.InterpolationMode = InterpolationMode.NearestNeighbor;
                e.Graphics.PixelOffsetMode = PixelOffsetMode.Half;
                if (_previewFrames != null && _previewFrames.Length > 0)
                    e.Graphics.DrawImage(_previewFrames[_frameIdx % _previewFrames.Length], new Rectangle(10, 10, 96, 96));
            };
            header.Controls.Add(_previewBox);

            header.Controls.Add(new Label {
                Text = "__TITLE_CN__",
                Location = new Point(158, 18), Size = new Size(304, 44),
                Font = new Font("Microsoft YaHei UI", 11.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(__SECOND_RGB__),
            });
            header.Controls.Add(new Label {
                Text = "全套 17 枚原生动态 .ani · 清晰锐利不模糊\r\n点击下方按钮立即生效，无需重启或管理员权限\r\n首次安装自动备份旧指针，随时可一键还原",
                Location = new Point(160, 68), Size = new Size(302, 68),
                ForeColor = Color.FromArgb(216, 212, 224), Font = new Font("Microsoft YaHei UI", 9f),
            });

            int y = 168;
            AddActionButton("安装 48×48 · 推荐", y, Color.FromArgb(__ACCENT_RGB__), Color.White, () => InstallSize(48));
            y += 58;
            AddActionButton("安装 64×64 · 大号", y, Color.FromArgb(__SECOND_RGB__), Color.FromArgb(20, 18, 24), () => InstallSize(64));
            y += 58;
            AddActionButton("安装 32×32 · 迷你", y, Color.FromArgb(62, 58, 76), Color.FromArgb(242, 240, 248), () => InstallSize(32));
            y += 66;

            var btnPrev = new Button {
                Text = "还原安装前的旧指针", Location = new Point(26, y), Size = new Size(209, 42),
                FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(40, 38, 52), ForeColor = Color.FromArgb(234, 232, 244),
                Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold), Cursor = Cursors.Hand,
            };
            btnPrev.FlatAppearance.BorderColor = Color.FromArgb(120, 114, 142);
            btnPrev.Click += (s, e) => RestorePrevious();
            Controls.Add(btnPrev);

            var btnDef = new Button {
                Text = "恢复 Windows 默认", Location = new Point(245, y), Size = new Size(209, 42),
                FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(58, 28, 36), ForeColor = Color.FromArgb(255, 198, 206),
                Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold), Cursor = Cursors.Hand,
            };
            btnDef.FlatAppearance.BorderColor = Color.FromArgb(208, 58, 78);
            btnDef.Click += (s, e) => RestoreWindowsDefault();
            Controls.Add(btnDef);

            _statusLabel = new Label {
                Text = "点击上方尺寸按钮安装。\r\n首次安装会自动保存当前指针，方便还原。",
                Location = new Point(26, y + 58), Size = new Size(428, 56),
                ForeColor = Color.FromArgb(__SECOND_RGB__), BackColor = Color.FromArgb(28, 26, 36),
                TextAlign = ContentAlignment.MiddleCenter, BorderStyle = BorderStyle.FixedSingle,
            };
            Controls.Add(_statusLabel);

            _animTimer = new Timer { Interval = 165 };
            _animTimer.Tick += (s, e) => { _frameIdx = (_frameIdx + 1) % Math.Max(1, _previewFrames.Length); _previewBox.Invalidate(); };
            _animTimer.Start();
        }

        private void AddActionButton(string text, int y, Color bg, Color fg, Action onClick)
        {
            var btn = new Button {
                Text = text, Location = new Point(26, y), Size = new Size(428, 48),
                FlatStyle = FlatStyle.Flat, BackColor = bg, ForeColor = fg,
                Font = new Font("Microsoft YaHei UI", 10.0f, FontStyle.Bold), Cursor = Cursors.Hand,
            };
            btn.FlatAppearance.BorderSize = 0;
            btn.Click += (s, e) => onClick();
            Controls.Add(btn);
        }

        private void BackupIfNeeded()
        {
            Directory.CreateDirectory(_appRoot);
            if (File.Exists(_backupFile)) return;
            try {
                var lines = new List<string>();
                using (var key = Registry.CurrentUser.OpenSubKey(@"Control Panel\Cursors", false)) {
                    if (key != null) {
                        var curArrow = key.GetValue("Arrow") as string ?? "";
                        if (curArrow.IndexOf("__INSTALL_FOLDER__", StringComparison.OrdinalIgnoreCase) >= 0)
                            throw new Exception("当前已是本套指针，但未找到初次安装备份。请先恢复 Windows 默认后再安装。");
                        lines.Add("META|DefaultScheme|" + (key.GetValue("") as string ?? ""));
                        lines.Add("META|SchemeSource|" + Convert.ToString(key.GetValue("Scheme Source", 0)));
                        foreach (var pair in CursorMap)
                            lines.Add("CUR|" + pair[0] + "|" + (key.GetValue(pair[0]) as string ?? ""));
                        var bs = key.GetValue("CursorBaseSize");
                        if (bs != null) lines.Add("BASE|" + bs.ToString());
                    }
                }
                using (var acc = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Accessibility", false)) {
                    if (acc != null) {
                        var cs = acc.GetValue("CursorSize");
                        if (cs != null) lines.Add("ACC|" + cs.ToString());
                    }
                }
                if (lines.Count == 0) throw new Exception("无法读取当前指针，已停止安装以保留原设置。");
                File.WriteAllLines(_backupFile, lines.ToArray(), Encoding.UTF8);
            } catch (Exception ex) { throw new Exception("保存旧指针失败：" + ex.Message); }
        }

        private void ExtractSize(int sizePx, string destDir)
        {
            Directory.CreateDirectory(destDir);
            var asm = Assembly.GetExecutingAssembly();
            string prefix = sizePx + "px/";
            using (var stream = asm.GetManifestResourceStream("cursors_payload.zip")) {
                if (stream == null) throw new Exception("Embedded cursor payload missing!");
                using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) {
                    foreach (var entry in zip.Entries) {
                        if (entry.FullName.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) && entry.Name.EndsWith(".ani", StringComparison.OrdinalIgnoreCase)) {
                            using (var src = entry.Open())
                            using (var dst = File.Create(Path.Combine(destDir, entry.Name)))
                                src.CopyTo(dst);
                        }
                    }
                }
            }
        }

        private void InstallSize(int sizePx)
        {
            try {
                BackupIfNeeded();
                string destDir = Path.Combine(_appRoot, sizePx + "px");
                ExtractSize(sizePx, destDir);
                string schemeName = string.Format("__SCHEME_PREFIX__ ({0}px)", sizePx);
                int accSize = (sizePx <= 32) ? 1 : (sizePx <= 48 ? 2 : 3);

                using (var key = Registry.CurrentUser.CreateSubKey(@"Control Panel\Cursors")) {
                    foreach (var pair in CursorMap)
                        key.SetValue(pair[0], Path.Combine(destDir, pair[1]), RegistryValueKind.ExpandString);
                    key.SetValue("", schemeName, RegistryValueKind.String);
                    key.SetValue("Scheme Source", 1, RegistryValueKind.DWord);
                    key.SetValue("CursorBaseSize", sizePx, RegistryValueKind.DWord);
                }
                using (var acc = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Accessibility"))
                    acc.SetValue("CursorSize", accSize, RegistryValueKind.DWord);
                using (var schemes = Registry.CurrentUser.CreateSubKey(@"Control Panel\Cursors\Schemes")) {
                    var paths = new List<string>();
                    foreach (var pair in CursorMap) paths.Add(Path.Combine(destDir, pair[1]));
                    schemes.SetValue(schemeName, string.Join(",", paths.ToArray()), RegistryValueKind.ExpandString);
                }
                bool ok = Win32.ApplyCursorAndSize(sizePx);
                _statusLabel.ForeColor = Color.FromArgb(130, 255, 190);
                _statusLabel.Text = ok
                    ? string.Format("✅ 已成功切换为 {0}×{0}px 动态像素指针！\r\n晃动鼠标即可看到效果，关闭窗口后永久保留。", sizePx)
                    : string.Format("✅ 已写入 {0}×{0}px 方案（如未立即刷新请注销重登）。", sizePx);
            } catch (Exception ex) {
                _statusLabel.ForeColor = Color.FromArgb(255, 130, 150);
                _statusLabel.Text = "❌ 安装出错：" + ex.Message;
            }
        }

        private void RestorePrevious()
        {
            if (!File.Exists(_backupFile)) {
                _statusLabel.ForeColor = Color.FromArgb(255, 210, 130);
                _statusLabel.Text = "未检测到安装前的旧指针备份，可直接点右侧恢复 Windows 默认。";
                return;
            }
            try {
                int baseSize = 32, accSize = 1;
                using (var key = Registry.CurrentUser.CreateSubKey(@"Control Panel\Cursors")) {
                    foreach (var line in File.ReadAllLines(_backupFile, Encoding.UTF8)) {
                        var parts = line.Split(new[] { '|' }, 3);
                        if (parts.Length == 3 && parts[0] == "CUR") key.SetValue(parts[1], parts[2], RegistryValueKind.ExpandString);
                        else if (parts.Length == 3 && parts[0] == "META" && parts[1] == "DefaultScheme") key.SetValue("", parts[2], RegistryValueKind.String);
                        else if (parts.Length == 3 && parts[0] == "META" && parts[1] == "SchemeSource") key.SetValue("Scheme Source", int.Parse(parts[2]), RegistryValueKind.DWord);
                        else if (parts.Length >= 2 && parts[0] == "BASE") int.TryParse(parts[1], out baseSize);
                        else if (parts.Length >= 2 && parts[0] == "ACC") int.TryParse(parts[1], out accSize);
                    }
                    key.SetValue("CursorBaseSize", baseSize, RegistryValueKind.DWord);
                }
                using (var acc = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Accessibility"))
                    acc.SetValue("CursorSize", accSize, RegistryValueKind.DWord);
                Win32.ApplyCursorAndSize(baseSize);
                _statusLabel.ForeColor = Color.FromArgb(__SECOND_RGB__);
                _statusLabel.Text = "⏪ 已一键还原为你安装前的旧鼠标指针！";
            } catch (Exception ex) {
                _statusLabel.ForeColor = Color.FromArgb(255, 130, 150);
                _statusLabel.Text = "❌ 还原出错：" + ex.Message;
            }
        }

        private void RestoreWindowsDefault()
        {
            try {
                using (var key = Registry.CurrentUser.CreateSubKey(@"Control Panel\Cursors")) {
                    foreach (var pair in CursorMap) key.SetValue(pair[0], "", RegistryValueKind.String);
                    key.SetValue("", "", RegistryValueKind.String);
                    key.SetValue("Scheme Source", 0, RegistryValueKind.DWord);
                    key.SetValue("CursorBaseSize", 32, RegistryValueKind.DWord);
                }
                using (var acc = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Accessibility"))
                    acc.SetValue("CursorSize", 1, RegistryValueKind.DWord);
                Win32.ApplyCursorAndSize(32);
                _statusLabel.ForeColor = Color.FromArgb(__SECOND_RGB__);
                _statusLabel.Text = "↩️ 已恢复为 Windows 系统默认鼠标指针！";
            } catch (Exception ex) {
                _statusLabel.ForeColor = Color.FromArgb(255, 130, 150);
                _statusLabel.Text = "❌ 恢复出错：" + ex.Message;
            }
        }

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
        }
    }
}
'''


def main():
    p = argparse.ArgumentParser(description="Compile Windows GUI Setup.exe & package All-OS Release ZIP")
    p.add_argument("--config", default="cursor_config.json", help="Path to cursor_config.json")
    args = p.parse_args()

    cfg_path = Path(args.config).resolve()
    proj_dir = cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    slug = cfg["slug"]
    win_dir = proj_dir / "dist" / "windows"
    build_tmp = proj_dir / "scripts" / "_exe_build"
    build_tmp.mkdir(parents=True, exist_ok=True)

    ar, ag, ab = cfg.get("accent_rgb", [232, 46, 66])
    sr, sg, sb = cfg.get("accent_secondary_rgb", [255, 224, 72])

    csc_exe = next((c for c in CSC_CANDIDATES if c.exists()), None)
    out_exe = win_dir / f"{slug}_Setup.exe"

    if csc_exe:
        ico_path = build_tmp / "app_icon.ico"
        im = Image.open(proj_dir / "sprites" / "01_normal" / "frame_1.png").convert("RGBA")
        im.save(ico_path, format="ICO", sizes=[(64, 64), (48, 48), (32, 32), (16, 16)])

        payload_zip = build_tmp / "cursors_payload.zip"
        with zipfile.ZipFile(payload_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for sz in (48, 64, 32):
                for ani in sorted((win_dir / f"win_{sz}px").glob("*.ani")):
                    zf.write(ani, arcname=f"{sz}px/{ani.name}")

        res_args = [f"/resource:{payload_zip},cursors_payload.zip"]
        for i in range(1, 5):
            dst = build_tmp / f"preview_{i}.png"
            shutil.copyfile(proj_dir / "sprites" / "01_normal" / f"frame_{i}.png", dst)
            res_args.append(f"/resource:{dst},preview_{i}.png")

        cs_code = (
            CSHARP_TEMPLATE
            .replace("__INSTALL_FOLDER__", cfg["install_folder"])
            .replace("__TITLE_CN__", cfg["pack_name_cn"].replace('"', '\\"'))
            .replace("__SCHEME_PREFIX__", cfg["scheme_prefix"].replace('"', '\\"'))
            .replace("__ACCENT_RGB__", f"{ar}, {ag}, {ab}")
            .replace("__SECOND_RGB__", f"{sr}, {sg}, {sb}")
        )
        cs_path = build_tmp / f"{slug}_Setup.cs"
        cs_path.write_text(cs_code, encoding="utf-8-sig")

        cmd = [
            str(csc_exe), "/nologo", "/target:winexe", "/optimize+",
            f"/win32icon:{ico_path}", f"/out:{out_exe}",
            "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll",
            "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll",
            *res_args, str(cs_path),
        ]
        print(f"[EXE] Compiling standalone Windows GUI installer -> {out_exe.name} ...")
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            print("STDOUT:", res.stdout)
            print("STDERR:", res.stderr)
            raise RuntimeError("csc.exe compilation failed!")
        print(f"[OK] Built {out_exe} ({out_exe.stat().st_size // 1024} KB)")
    else:
        print("[Note] .NET csc.exe not found (non-Windows host) — skipping Setup.exe and packing BAT/INF + macOS + Linux!")

    # Auto-generate friendly README inside release ZIP if project has no README.md
    readme_path = proj_dir / "README.md"
    if not readme_path.exists():
        readme_path.write_text(
            f"# {cfg['pack_name_cn']} ({cfg['pack_name']})\n\n"
            "## Windows 10 / 11 安装\n"
            f"- 解压分享包后，双击 `Windows_一键图形安装器_{slug}_Setup.exe`，点击「安装 48×48 · 推荐」。\n"
            f"- 在制作项目中，安装器位于 `dist/windows/{slug}_Setup.exe`。\n"
            "- 可改选 64×64 大号或 32×32 迷你。首次安装自动备份当前指针，可在同一窗口点击「还原安装前的旧指针」或「恢复 Windows 默认」。\n"
            "- Windows 包含 17 种系统指针；第 18 种抓手拖拽用于浏览器预览及 macOS/Linux，Windows 没有对应的全局系统槽位。\n"
            "- 备用安装方式：进入 `Windows_绿包备用/win_48px/`，双击 `Install_48px.bat`。\n\n"
            "## macOS 安装（免关 SIP）\n"
            "- 安装开源免费软件 **Mousecape**，导入 `macOS_Mousecape/` 中的 `.cape` 文件并点击 Apply。\n\n"
            "## Linux 安装（X11 / Wayland）\n"
            "- 进入 `Linux_Xcursor/` 执行 `bash install.sh`。\n",
            encoding="utf-8",
        )

    release_zip = proj_dir / "dist" / f"{slug}_PixelCursors_AllOS_Release.zip"
    with zipfile.ZipFile(release_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        if out_exe.exists():
            zf.write(out_exe, arcname=f"Windows_一键图形安装器_{slug}_Setup.exe")
        zf.write(readme_path, arcname="使用说明_README.md")
        gif_1x = proj_dir / "preview" / "all_18_cursors_animated_1x.gif"
        if gif_1x.exists():
            zf.write(gif_1x, arcname="效果预览_18枚动态.gif")
        gif_hd = proj_dir / "preview" / f"{slug}_18cursors_1080p_sharp.gif"
        if gif_hd.exists():
            zf.write(gif_hd, arcname="效果预览_1080p.gif")
        qa_sheet = proj_dir / "preview" / "all_18_cursors_overview.png"
        if qa_sheet.exists():
            zf.write(qa_sheet, arcname="点击位置检查图.png")
        pg_html = proj_dir / "preview" / "live_cursor_playground.html"
        if pg_html.exists():
            zf.write(pg_html, arcname="浏览器实测台_live_cursor_playground.html")
        for sz in (48, 64, 32):
            for f in sorted((win_dir / f"win_{sz}px").iterdir()):
                if f.is_file():
                    zf.write(f, arcname=f"Windows_绿包备用/win_{sz}px/{f.name}")
        for f in sorted((proj_dir / "dist" / "macos").iterdir()):
            if f.is_file():
                zf.write(f, arcname=f"macOS_Mousecape/{f.name}")
        linux_dir = proj_dir / "dist" / "linux"
        for f in sorted(linux_dir.rglob("*")):
            if f.is_file():
                zf.write(f, arcname=f"Linux_Xcursor/{f.relative_to(linux_dir).as_posix()}")

    print(f"[OK] Built Shareable All-OS Release ZIP -> {release_zip} ({release_zip.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
