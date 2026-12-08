#!/usr/bin/env python3
"""
export_showcase_gif.py — Clean Ultra-Sharp 1080p Animated Showcase GIF Exporter

- Clean 6x3 all-18 cards on 1920x1080 (exact 3x nearest-neighbor of 64x64 = 192x192 per card!)
- Optional top-right creator watermark (OFF by default unless `"watermark"` is set in cursor_config.json!)
- Uses FFmpeg 2-pass `palettegen` + `paletteuse=dither=none` when available (with automatic Pillow fallback)

Usage:
  python scripts/export_showcase_gif.py --config cursor_config.json [--ffmpeg /path/to/ffmpeg]
"""

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def load_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_base_canvas(cfg: dict, manifest: list[dict]) -> tuple[Image.Image, list[tuple[int, int]]]:
    W, H = 1920, 1080
    ar, ag, ab = cfg.get("accent_rgb", [232, 46, 66])
    sr, sg, sb = cfg.get("accent_secondary_rgb", [255, 224, 72])
    watermark = (cfg.get("watermark") or "").strip()

    img = Image.new("RGBA", (W, H), (16, 16, 20, 255))
    draw = ImageDraw.Draw(img)

    f_header = load_font(30, bold=True)
    f_badge = load_font(15, bold=True)
    f_wm = load_font(24, bold=True)
    f_title = load_font(22, bold=True)
    f_sub = load_font(15, bold=False)

    draw.rectangle([0, 0, W, 74], fill=(24, 22, 28, 255))
    draw.line([0, 74, W, 74], fill=(ar, ag, ab, 185), width=2)

    draw.rounded_rectangle([32, 24, 58, 50], radius=6, fill=(ar, ag, ab, 255))
    draw.rounded_rectangle([38, 30, 52, 44], radius=3, fill=(sr, sg, sb, 255))

    style_tag = cfg.get("style_tag", "像素")
    title_main = f"全套 18 枚{style_tag}动态鼠标指针"
    draw.text((70, 18), title_main, font=f_header, fill=(246, 244, 248, 255))

    spec_text = "48 / 64 / 32px Crisp Pixel · Win / macOS / Linux"
    tw_main = int(draw.textlength(title_main, font=f_header))
    sx0 = 70 + tw_main + 22
    sw = int(draw.textlength(spec_text, font=f_badge)) + 26
    draw.rounded_rectangle([sx0, 22, sx0 + sw, 52], radius=15, fill=(38, 24, 32, 255), outline=(ar, ag, ab, 220), width=1)
    draw.text((sx0 + 13, 27), spec_text, font=f_badge, fill=(sr, sg, sb, 255))

    if watermark:
        tw_wm = int(draw.textlength(watermark, font=f_wm))
        wm_w = tw_wm + 36
        wm_x1 = W - 30
        wm_x0 = wm_x1 - wm_w
        draw.rounded_rectangle([wm_x0, 16, wm_x1, 58], radius=21, fill=(44, 22, 30, 255), outline=(ar, ag, ab, 255), width=2)
        draw.text((wm_x0 + 18, 21), watermark, font=f_wm, fill=(252, 244, 244, 255))

    cols, rows = 6, 3
    margin_x, margin_top, gap_x, gap_y = 30, 96, 18, 18
    card_w = (W - margin_x * 2 - gap_x * (cols - 1)) // cols
    card_h = (H - margin_top - 26 - gap_y * (rows - 1)) // rows
    stage_sz = 192  # Exact 3x nearest-neighbor of 64x64

    stage_positions = []
    for idx, item in enumerate(manifest):
        r, c = divmod(idx, cols)
        x0 = margin_x + c * (card_w + gap_x)
        y0 = margin_top + r * (card_h + gap_y)
        x1, y1 = x0 + card_w, y0 + card_h

        draw.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=(28, 26, 34, 255), outline=(ar, ag, ab, 145), width=2)
        sx, sy = x0 + (card_w - stage_sz) // 2, y0 + 22
        stage_mask = Image.new("L", (stage_sz, stage_sz), 0)
        ImageDraw.Draw(stage_mask).rounded_rectangle([0, 0, stage_sz - 1, stage_sz - 1], radius=12, fill=255)
        stage_bg = Image.new("RGBA", (stage_sz, stage_sz), (246, 246, 248, 255))
        ImageDraw.Draw(stage_bg).rectangle([stage_sz // 2, 0, stage_sz, stage_sz], fill=(20, 20, 26, 255))
        img.paste(stage_bg, (sx, sy), stage_mask)
        draw.rounded_rectangle([sx, sy, sx + stage_sz - 1, sy + stage_sz - 1], radius=12, outline=(ar, ag, ab, 165), width=1)
        stage_positions.append((sx, sy))

        cx = x0 + card_w // 2
        title_str = f"{item['id'][:2]} · {item['cn']}"
        draw.text((cx - draw.textlength(title_str, font=f_title) / 2, sy + stage_sz + 18), title_str, font=f_title, fill=(246, 244, 248, 255))
        sub_str = f"{item['en']} · {item['frame_ms']}ms"
        draw.text((cx - draw.textlength(sub_str, font=f_sub) / 2, sy + stage_sz + 52), sub_str, font=f_sub, fill=(182, 178, 192, 255))

    return img, stage_positions


def main():
    p = argparse.ArgumentParser(description="Export clean 1080p sharp animated showcase GIF")
    p.add_argument("--config", default="cursor_config.json", help="Path to cursor_config.json")
    p.add_argument("--ffmpeg", default=None, help="Optional explicit path to ffmpeg executable")
    args = p.parse_args()

    cfg_path = Path(args.config).resolve()
    proj_dir = cfg_path.parent
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    manifest = json.loads((proj_dir / "manifest.json").read_text(encoding="utf-8"))

    sprites_dir = proj_dir / "sprites"
    out_dir = proj_dir / "preview"
    tmp_dir = proj_dir / "scripts" / "_tw_tmp"
    out_dir.mkdir(parents=True, exist_ok=True)
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    sprites_3x = []
    for item in manifest:
        cid = item["id"]
        frames = [Image.open(sprites_dir / cid / f"frame_{fi}.png").convert("RGBA").resize((192, 192), Image.Resampling.NEAREST) for fi in range(1, 5)]
        sprites_3x.append(frames)

    base_img, positions = build_base_canvas(cfg, manifest)
    rendered_frames = []
    for fi in range(4):
        fr = base_img.copy()
        for idx, (sx, sy) in enumerate(positions):
            fr.alpha_composite(sprites_3x[idx][(fi + (idx % 2)) % 4], (sx, sy))
        rgb_fr = fr.convert("RGB")
        rgb_fr.save(tmp_dir / f"gif_{fi:02d}.png")
        rendered_frames.append(rgb_fr)

    gif_path = out_dir / f"{cfg['slug']}_18cursors_1080p_sharp.gif"
    ffmpeg_bin = args.ffmpeg or shutil.which("ffmpeg")
    if ffmpeg_bin:
        palette_path = tmp_dir / "palette.png"
        subprocess.run([ffmpeg_bin, "-y", "-framerate", "6.5", "-i", str(tmp_dir / "gif_%02d.png"),
                        "-vf", "palettegen=max_colors=256:stats_mode=diff", str(palette_path)], check=True, capture_output=True)
        subprocess.run([ffmpeg_bin, "-y", "-framerate", "6.5", "-i", str(tmp_dir / "gif_%02d.png"), "-i", str(palette_path),
                        "-lavfi", "paletteuse=dither=none:diff_mode=rectangle", str(gif_path)], check=True, capture_output=True)
    else:
        p_frames = [im.convert("P", palette=Image.Palette.ADAPTIVE, colors=255) for im in rendered_frames]
        p_frames[0].save(gif_path, save_all=True, append_images=p_frames[1:], duration=155, loop=0, optimize=False)

    shutil.rmtree(tmp_dir, ignore_errors=True)
    print(f"[OK] Saved Clean FULL-1080P Sharp GIF -> {gif_path} ({gif_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
