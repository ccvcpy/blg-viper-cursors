"""Extract the first approved-style sheet for visual review, without building installers."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import pixel_pipeline as pp


def main():
    root = Path(__file__).resolve().parent.parent
    cfg = json.loads((root / 'cursor_config.json').read_text(encoding='utf-8'))
    defs = cfg['cursors'][:3]
    target = root / 'preview' / 'sheet1'
    target.mkdir(parents=True, exist_ok=True)
    clean = pp.remove_chroma_background(Image.open(root / 'raw_sheets' / 'sheet1.png'), key='green')
    cells = pp.slice_sheet_smart(clean, rows=3, cols=4)
    font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
    small_font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 13)
    data = {}
    report = []
    for c in defs:
        row = cells[c['row']]
        if any(frame.getbbox() is None for frame in row):
            raise ValueError(f"Empty animation frame: {c['id']}")
        data[c['id']] = {}
        for size in (64, 48, 32):
            frames = pp.normalize_animation_frames(row, canvas_size=size, align=c['align'], margin=1)
            folder = target / c['id'] / str(size)
            folder.mkdir(parents=True, exist_ok=True)
            for i, frame in enumerate(frames, 1):
                frame.save(folder / f'frame_{i}.png')
            data[c['id']][size] = frames
            pp.save_animated_gif(frames, target / f"{c['id']}_{size}px.gif", frame_ms=c['frame_ms'], scale=1)
        report.append({'id': c['id'], 'frames': 4, 'frame_ms': c['frame_ms'], 'sizes': [32, 48, 64]})
    cards = []
    for i in range(4):
        canvas = Image.new('RGB', (864, 370), '#edf2f6')
        draw = ImageDraw.Draw(canvas)
        for j, c in enumerate(defs):
            x = 12 + j * 284
            draw.rounded_rectangle((x, 10, x + 272, 358), radius=12, fill='#ffffff', outline='#b5dce8', width=2)
            draw.text((x + 16, 22), c['cn'], font=font, fill='#182c42')
            draw.rectangle((x + 40, 64, x + 135, 255), fill='#f1f4f7')
            draw.rectangle((x + 136, 64, x + 231, 255), fill='#202632')
            frame64 = data[c['id']][64][i].resize((192, 192), Image.Resampling.NEAREST)
            canvas.paste(frame64, (x + 40, 64), frame64)
            draw.text((x + 16, 270), '64px · 3倍放大', font=small_font, fill='#40566a')
            frame48 = data[c['id']][48][i]
            canvas.paste(frame48, (x + 112, 300), frame48)
            draw.text((x + 16, 315), '48px 原尺寸', font=small_font, fill='#40566a')
        cards.append(canvas)
    cards[0].save(target / 'sheet1-review.png')
    cards[0].save(target / 'sheet1-review.gif', save_all=True, append_images=cards[1:], duration=155, loop=0, disposal=2)
    (target / 'preview-manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Extracted 3 states x 4 frames at 32/48/64px; visual review saved.')
    print(target / 'sheet1-review.gif')


if __name__ == '__main__':
    main()
