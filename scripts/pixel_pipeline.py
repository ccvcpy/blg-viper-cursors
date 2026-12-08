"""
pixel_pipeline.py — Pixel-Perfect Animated Cursor Extraction & Cross-Platform Binary Writers

Supports:
  - Surgical chroma-key background removal (BOTH #00FF00 green AND #FF00FF magenta for green characters!)
    with exterior flood-fill, interior enclosed hole cleanup, and 2-pass edge despill
  - Connected-component smart cell slicing (never clips tall ahoges, horns, or floating sparkles)
  - Outline- & eye-catchlight-preserving crisp pixel downsampling (64x64, 48x48, 32x32, 96x96)
  - Windows .cur (32-bit uncompressed BGRA DIB + 1-bit AND mask) & .ani (RIFF ACON)
  - Linux Xcursor binary (multi-DPI 32/48/64/96 + animated frames)
  - macOS Mousecape .cape (HiDPI 1x + @2x Retina animated vertical strips)
  - Animated nearest-neighbor GIF preview helper
"""

import io
import plistlib
import struct
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image


def remove_chroma_background(
    img: Image.Image,
    key: str = "green",
    key_thresh: float = 52.0,
    spill_thresh: float = 22.0,
) -> Image.Image:
    """
    Surgical chroma-key removal using border flood-fill + interior hole cleanup + 2-pass despill.
    key='green'   for #00FF00 (protects cyan/blue/lavender/white/red/yellow)
    key='magenta' for #FF00FF (use when the character itself has bright green hair/clothes/scales!)
    """
    rgba = np.array(img.convert("RGBA"), dtype=np.int16)
    h, w, _ = rgba.shape

    corners = np.concatenate([
        rgba[0:10, 0:10, :3].reshape(-1, 3),
        rgba[0:10, -10:, :3].reshape(-1, 3),
        rgba[-10:, 0:10, :3].reshape(-1, 3),
        rgba[-10:, -10:, :3].reshape(-1, 3),
    ], axis=0)
    bg_rgb = np.median(corners, axis=0)

    r, g, b = rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2]
    dist_bg = np.sqrt((r - bg_rgb[0]) ** 2 + (g - bg_rgb[1]) ** 2 + (b - bg_rgb[2]) ** 2)

    if key.lower() == "magenta":
        min_rb = np.minimum(r, b)
        excess = min_rb - g
        is_key = (excess > 30) & ((dist_bg < key_thresh * 2.2) | (excess > 65))
        is_soft = (excess > spill_thresh) & (min_rb > 110) & (g < 170)
        interior_key = (excess > 45) & (min_rb > 120) & (g < 155)
        halo_cond = (excess > 16) & (min_rb > 95)
    else:
        max_rb = np.maximum(r, b)
        excess = g - max_rb
        is_key = (excess > 30) & ((dist_bg < key_thresh * 2.2) | (excess > 65))
        is_soft = (excess > spill_thresh) & (g > 110) & (r < 170) & (b < 170)
        interior_key = (excess > 45) & (g > 120) & (r < 155) & (b < 155)
        halo_cond = (excess > 16) & (g > 95)

    bg_mask = np.zeros((h, w), dtype=bool)
    visited = np.zeros((h, w), dtype=bool)
    q = deque()

    for x in range(w):
        if is_key[0, x] or is_soft[0, x]:
            bg_mask[0, x] = visited[0, x] = True
            q.append((0, x))
        if is_key[h - 1, x] or is_soft[h - 1, x]:
            bg_mask[h - 1, x] = visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_key[y, 0] or is_soft[y, 0]:
            bg_mask[y, 0] = visited[y, 0] = True
            q.append((y, 0))
        if is_key[y, w - 1] or is_soft[y, w - 1]:
            bg_mask[y, w - 1] = visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx]:
                if is_key[ny, nx] or is_soft[ny, nx]:
                    visited[ny, nx] = True
                    bg_mask[ny, nx] = True
                    q.append((ny, nx))

    bg_mask |= interior_key

    # Pass 1: trim 1px chroma halo adjacent to transparent background
    padded = np.pad(bg_mask, 1, mode="constant", constant_values=True)
    adj_bg = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    bg_mask |= (~bg_mask) & adj_bg & halo_cond

    # Pass 2: despill remaining edge tint while preserving dark outlines
    padded2 = np.pad(bg_mask, 1, mode="constant", constant_values=True)
    adj_bg2 = padded2[:-2, 1:-1] | padded2[2:, 1:-1] | padded2[1:-1, :-2] | padded2[1:-1, 2:]
    edge_spill = (~bg_mask) & adj_bg2 & (excess > 8)
    out = rgba.astype(np.uint8)
    if key.lower() == "magenta":
        out[edge_spill, 0] = np.minimum(out[edge_spill, 0], out[edge_spill, 1])
        out[edge_spill, 2] = np.minimum(out[edge_spill, 2], out[edge_spill, 1])
    else:
        out[edge_spill, 1] = np.minimum(out[edge_spill, 1], np.maximum(out[edge_spill, 0], out[edge_spill, 2]))
    out[bg_mask, 3] = 0
    out[bg_mask, :3] = 0
    return Image.fromarray(out, "RGBA")


# Backwards-compatible alias
def remove_chroma_green(img: Image.Image, key_thresh: float = 52.0, spill_thresh: float = 22.0) -> Image.Image:
    return remove_chroma_background(img, key="green", key_thresh=key_thresh, spill_thresh=spill_thresh)


def slice_sheet_smart(rgba_img: Image.Image, rows: int = 3, cols: int = 4) -> list[list[Image.Image]]:
    """
    Slice a rows x cols sprite sheet via connected-component clustering around grid centers
    so slightly off-center sprites, tall ahoges, or floating sparkles are never clipped.
    """
    arr = np.array(rgba_img)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3] > 128

    ds = 4
    sh, sw = h // ds, w // ds
    small = alpha[: sh * ds, : sw * ds].reshape(sh, ds, sw, ds).any(axis=(1, 3))

    labels = np.zeros((sh, sw), dtype=np.int32)
    comp_id = 0
    comp_stats = {}

    for y in range(sh):
        for x in range(sw):
            if small[y, x] and labels[y, x] == 0:
                comp_id += 1
                q = deque([(y, x)])
                labels[y, x] = comp_id
                cnt = sy = sx = 0
                miny = maxy = y
                minx = maxx = x
                while q:
                    cy, cx = q.popleft()
                    cnt += 1
                    sy += cy
                    sx += cx
                    if cy < miny: miny = cy
                    if cy > maxy: maxy = cy
                    if cx < minx: minx = cx
                    if cx > maxx: maxx = cx
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dy == 0 and dx == 0:
                                continue
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and labels[ny, nx] == 0:
                                labels[ny, nx] = comp_id
                                q.append((ny, nx))
                comp_stats[comp_id] = (cnt, sy / cnt, sx / cnt, miny, maxy, minx, maxx)

    cell_h = sh / rows
    cell_w = sw / cols
    cell_centers = [[((r + 0.5) * cell_h, (c + 0.5) * cell_w) for c in range(cols)] for r in range(rows)]

    grid_masks = [[np.zeros((sh, sw), dtype=bool) for _ in range(cols)] for _ in range(rows)]
    for cid, (cnt, cy, cx, miny, maxy, minx, maxx) in comp_stats.items():
        if cnt < 3:
            continue
        comp_mask = labels == cid
        if (maxx - minx + 1) > cell_w * 1.25 or (maxy - miny + 1) > cell_h * 1.25:
            for r in range(rows):
                ry0, ry1 = int(round(r * cell_h)), int(round((r + 1) * cell_h))
                for c in range(cols):
                    cx0, cx1 = int(round(c * cell_w)), int(round((c + 1) * cell_w))
                    grid_masks[r][c][ry0:ry1, cx0:cx1] |= comp_mask[ry0:ry1, cx0:cx1]
            continue
        best_r, best_c, best_d = 0, 0, 1e18
        for r in range(rows):
            for c in range(cols):
                gy, gx = cell_centers[r][c]
                d = (cy - gy) ** 2 + (cx - gx) ** 2
                if d < best_d:
                    best_d = d
                    best_r, best_c = r, c
        grid_masks[best_r][best_c] |= comp_mask

    results = []
    for r in range(rows):
        row_imgs = []
        for c in range(cols):
            m_small = grid_masks[r][c]
            ys, xs = np.where(m_small)
            if len(ys) == 0:
                y0, y1 = int(r * h / rows), int((r + 1) * h / rows)
                x0, x1 = int(c * w / cols), int((c + 1) * w / cols)
                row_imgs.append(rgba_img.crop((x0, y0, x1, y1)))
                continue
            y0 = max(0, (int(ys.min()) - 1) * ds)
            y1 = min(h, (int(ys.max()) + 2) * ds)
            x0 = max(0, (int(xs.min()) - 1) * ds)
            x1 = min(w, (int(xs.max()) + 2) * ds)

            crop = arr[y0:y1, x0:x1].copy()
            sub_small = m_small[y0 // ds : (y1 + ds - 1) // ds, x0 // ds : (x1 + ds - 1) // ds]
            sub_full = np.repeat(np.repeat(sub_small, ds, axis=0), ds, axis=1)
            sub_full = sub_full[: crop.shape[0], : crop.shape[1]]
            crop[~sub_full, 3] = 0
            crop[~sub_full, :3] = 0

            nz_y, nz_x = np.where(crop[:, :, 3] > 0)
            if len(nz_y) > 0:
                crop = crop[nz_y.min() : nz_y.max() + 1, nz_x.min() : nz_x.max() + 1]
            row_imgs.append(Image.fromarray(crop, "RGBA"))
        results.append(row_imgs)
    return results


def crisp_downsample_sprite(
    sprite: Image.Image,
    target_w: int,
    target_h: int,
    preserve_outline: bool = True,
) -> Image.Image:
    """
    Downsample a high-res AI pixel sprite into exact target_w x target_h pixel grid
    with razor-sharp hard alpha, outline & 1px eye-catchlight preservation, and zero muddy blur.
    """
    arr = np.array(sprite.convert("RGBA"), dtype=np.float32)
    sh, sw, _ = arr.shape
    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)

    y_edges = np.linspace(0, sh, target_h + 1)
    x_edges = np.linspace(0, sw, target_w + 1)

    for ty in range(target_h):
        y0 = int(np.floor(y_edges[ty]))
        y1 = max(y0 + 1, int(np.ceil(y_edges[ty + 1])))
        for tx in range(target_w):
            x0 = int(np.floor(x_edges[tx]))
            x1 = max(x0 + 1, int(np.ceil(x_edges[tx + 1])))
            cell = arr[y0:y1, x0:x1]
            opaque = cell[:, :, 3] > 128
            cov = opaque.mean()
            if cov < 0.35:
                continue
            pts = cell[opaque][:, :3]
            luma = 0.299 * pts[:, 0] + 0.587 * pts[:, 1] + 0.114 * pts[:, 2]
            dark_mask = luma < 74
            bright_mask = luma > 236
            if preserve_outline and cov < 0.88 and dark_mask.mean() >= 0.18:
                rgb = np.median(pts[dark_mask], axis=0)
            elif pts.shape[0] >= 4 and bright_mask.mean() >= 0.30 and np.std(luma) > 52:
                rgb = np.median(pts[bright_mask], axis=0)
            elif preserve_outline and pts.shape[0] >= 4 and dark_mask.mean() >= 0.42 and np.std(luma) > 48:
                rgb = np.median(pts[dark_mask], axis=0)
            else:
                if pts.shape[0] >= 4 and np.std(luma) > 32:
                    med_l = np.median(luma)
                    hi = pts[luma >= med_l]
                    lo = pts[luma < med_l]
                    chosen = hi if len(hi) >= len(lo) else lo
                    rgb = np.median(chosen, axis=0)
                else:
                    rgb = np.median(pts, axis=0)
            # Subtle +7% vibrancy polish for ultra-crisp 48px/64px clarity
            lum_v = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            rgb = lum_v + (rgb - lum_v) * 1.07
            out[ty, tx, :3] = np.clip(np.round(rgb), 0, 255).astype(np.uint8)
            out[ty, tx, 3] = 255

    # Strip isolated single-pixel orphan dust
    a = out[:, :, 3] > 0
    pad = np.pad(a, 1, mode="constant", constant_values=False)
    neighbors = (
        pad[:-2, 1:-1].astype(int) + pad[2:, 1:-1].astype(int)
        + pad[1:-1, :-2].astype(int) + pad[1:-1, 2:].astype(int)
    )
    out[a & (neighbors == 0)] = 0
    return Image.fromarray(out, "RGBA")


def normalize_animation_frames(
    raw_frames: list[Image.Image],
    canvas_size: int = 64,
    align: str = "top-left",
    margin: int = 1,
) -> list[Image.Image]:
    """Normalize animation frames onto uniform canvas_size with locked unified scale."""
    max_dim = max(max(im.width, im.height) for im in raw_frames)
    usable = canvas_size - margin * 2
    scale = usable / max(1, max_dim)

    out_frames = []
    for im in raw_frames:
        tw = min(usable, max(1, int(round(im.width * scale))))
        th = min(usable, max(1, int(round(im.height * scale))))
        crisp = crisp_downsample_sprite(im, tw, th)
        canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        if align == "top-left":
            ox, oy = margin, margin
        elif align == "top-right":
            ox, oy = canvas_size - margin - tw, margin
        elif align == "bottom-left":
            ox, oy = margin, canvas_size - margin - th
        elif align == "bottom-center":
            ox, oy = (canvas_size - tw) // 2, canvas_size - margin - th
        else:
            ox, oy = (canvas_size - tw) // 2, (canvas_size - th) // 2
        canvas.paste(crisp, (ox, oy), crisp)
        out_frames.append(canvas)
    return out_frames


# ============================================================
# WINDOWS .CUR & .ANI WRITERS (32-bit BGRA DIB + 1-bit AND mask)
# ============================================================

def encode_cur_bytes(img: Image.Image, hot_x: int, hot_y: int) -> bytes:
    im = img.convert("RGBA")
    w, h = im.size
    arr = np.array(im, dtype=np.uint8)
    flipped = arr[::-1, :, :]
    bgra = np.empty_like(flipped)
    bgra[:, :, 0] = flipped[:, :, 2]
    bgra[:, :, 1] = flipped[:, :, 1]
    bgra[:, :, 2] = flipped[:, :, 0]
    bgra[:, :, 3] = flipped[:, :, 3]
    xor_bytes = bgra.tobytes()

    row_bytes = ((w + 31) // 32) * 4
    and_buf = bytearray(row_bytes * h)
    alpha_flip = flipped[:, :, 3]
    for y in range(h):
        for x in range(w):
            if alpha_flip[y, x] < 128:
                and_buf[y * row_bytes + (x >> 3)] |= (0x80 >> (x & 7))
    and_bytes = bytes(and_buf)

    bih = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor_bytes) + len(and_bytes), 0, 0, 0, 0)
    dib_data = bih + xor_bytes + and_bytes
    header = struct.pack("<HHH", 0, 2, 1)
    bw = 0 if w >= 256 else w
    bh = 0 if h >= 256 else h
    entry = struct.pack("<BBBBHHII", bw, bh, 0, 0, hot_x, hot_y, len(dib_data), 22)
    return header + entry + dib_data


def write_ani_file(
    frames: list[Image.Image],
    hot_x: int,
    hot_y: int,
    out_path: Path,
    frame_ms: int = 150,
    title: str = "Pixel Cursor",
    author: str = "Pixel Cursor Studio",
):
    n = len(frames)
    w, h = frames[0].size
    jiffies = max(1, int(round(frame_ms * 60.0 / 1000.0)))

    def chunk(tag: bytes, data: bytes) -> bytes:
        pad = b"\x00" if len(data) % 2 == 1 else b""
        return tag + struct.pack("<I", len(data)) + data + pad

    inam = chunk(b"INAM", title.encode("ascii", "ignore") + b"\x00")
    iart = chunk(b"IART", author.encode("ascii", "ignore") + b"\x00")
    info_list = chunk(b"LIST", b"INFO" + inam + iart)
    anih = chunk(b"anih", struct.pack("<9I", 36, n, n, w, h, 32, 1, jiffies, 1))
    rate = chunk(b"rate", struct.pack(f"<{n}I", *([jiffies] * n)))
    icon_chunks = b"".join(chunk(b"icon", encode_cur_bytes(f, hot_x, hot_y)) for f in frames)
    fram_list = chunk(b"LIST", b"fram" + icon_chunks)
    body = b"ACON" + info_list + anih + rate + fram_list
    riff = b"RIFF" + struct.pack("<I", len(body)) + body
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(riff)


# ============================================================
# LINUX XCURSOR BINARY WRITER (Multi-DPI + Animated)
# ============================================================

def write_xcursor_file(
    sized_frames: dict[int, tuple[list[Image.Image], int, int]],
    out_path: Path,
    frame_ms: int = 150,
):
    XCURSOR_IMAGE_TYPE = 0xFFFD0002
    entries = []
    for nom_size in sorted(sized_frames.keys()):
        frames, hx, hy = sized_frames[nom_size]
        for f in frames:
            entries.append((nom_size, f.convert("RGBA"), hx, hy))

    ntoc = len(entries)
    header_size = 16
    offset = header_size + ntoc * 12
    toc_bytes = bytearray()
    chunk_bytes = bytearray()

    for nom_size, im, hx, hy in entries:
        w, h = im.size
        toc_bytes += struct.pack("<III", XCURSOR_IMAGE_TYPE, nom_size, offset)
        arr = np.array(im, dtype=np.uint32)
        a = arr[:, :, 3]
        r = (arr[:, :, 0] * a + 127) // 255
        g = (arr[:, :, 1] * a + 127) // 255
        b = (arr[:, :, 2] * a + 127) // 255
        argb = (a << 24) | (r << 16) | (g << 8) | b
        pix_bytes = argb.astype("<u4").tobytes()
        img_hdr = struct.pack("<9I", 36, XCURSOR_IMAGE_TYPE, nom_size, 1, w, h, hx, hy, frame_ms)
        chunk_bytes += img_hdr + pix_bytes
        offset += 36 + len(pix_bytes)

    file_hdr = b"Xcur" + struct.pack("<III", header_size, 0x00010000, ntoc)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(file_hdr + bytes(toc_bytes) + bytes(chunk_bytes))


# ============================================================
# MACOS MOUSECAPE .CAPE WRITER (HiDPI 1x + @2x Retina Animated)
# ============================================================

def write_mousecape_file(
    cursors_spec: dict[str, dict],
    out_path: Path,
    cape_name: str = "Pixel Cursors",
    identifier: str = "com.pixelcursor.theme",
    author: str = "Pixel Cursor Studio",
):
    def make_strip_png(frames: list[Image.Image]) -> bytes:
        w, h = frames[0].size
        strip = Image.new("RGBA", (w, h * len(frames)), (0, 0, 0, 0))
        for idx, f in enumerate(frames):
            strip.paste(f, (0, idx * h))
        buf = io.BytesIO()
        strip.save(buf, format="PNG")
        return buf.getvalue()

    cursors_dict = {}
    for key, spec in cursors_spec.items():
        f1 = spec["frames_1x"]
        f2 = spec["frames_2x"]
        w1, h1 = f1[0].size
        cursors_dict[key] = {
            "FrameCount": len(f1),
            "FrameDuration": round(spec["frame_ms"] / 1000.0, 4),
            "HotSpotX": float(spec["hot_x"]),
            "HotSpotY": float(spec["hot_y"]),
            "PointsHigh": float(h1),
            "PointsWide": float(w1),
            "Representations": [make_strip_png(f1), make_strip_png(f2)],
        }

    cape_obj = {
        "Author": author,
        "CapeName": cape_name,
        "CapeVersion": 1.0,
        "Cloud": False,
        "Cursors": cursors_dict,
        "HiDPI": True,
        "Identifier": identifier,
        "MinimumVersion": 2.0,
        "Version": 2.0,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as fp:
        plistlib.dump(cape_obj, fp, fmt=plistlib.FMT_XML)


def save_animated_gif(frames: list[Image.Image], out_path: Path, frame_ms: int = 150, scale: int = 1, bg=None):
    gif_frames = []
    for f in frames:
        im = f.resize((f.width * scale, f.height * scale), Image.Resampling.NEAREST) if scale > 1 else f
        if bg is not None:
            canvas = Image.new("RGBA", im.size, bg)
            canvas.alpha_composite(im)
            gif_frames.append(canvas.convert("P", palette=Image.Palette.ADAPTIVE, colors=255))
        else:
            gif_frames.append(im)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    gif_frames[0].save(
        out_path, save_all=True, append_images=gif_frames[1:],
        duration=frame_ms, loop=0, disposal=2, optimize=False,
    )
