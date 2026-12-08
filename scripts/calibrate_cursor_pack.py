"""Apply reviewed function anchors to the extracted frames and rebuild previews."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

import build_cursor_pack as builder


def anchor(frame, cursor):
    arr = np.asarray(frame).astype(int)
    size = frame.width
    opaque = arr[:, :, 3] > 128
    ys, xs = np.where(opaque)
    cid, mode = cursor['id'], cursor['hot_mode']
    if mode == 'top-left':
        index = np.argmin(xs + ys)
        return int(xs[index]), int(ys[index])
    if mode == 'top-right':
        index = np.argmin(size - 1 - xs + ys)
        return int(xs[index]), int(ys[index])
    if mode == 'finger-tl':
        x = int(xs.min())
        return x, int(ys[xs == x].min())
    if mode == 'pen-bl':
        index = np.argmin(xs + size - 1 - ys)
        return int(xs[index]), int(ys[index])
    bright = opaque & (arr[:, :, :3].sum(axis=2) > 480)
    if mode in ('ibeam', 'v-arrow'):
        counts = bright[:, :int(size * .3)].sum(axis=0)
        columns = np.where(counts >= counts.max() * .9)[0]
        x = int(round(float(np.median(columns))))
        shaft_y = np.where(opaque[:, x])[0]
        return x, int(round(float((shaft_y.min() + shaft_y.max()) / 2)))
    if mode == 'h-arrow':
        start = int(size * .8)
        counts = bright[start:].sum(axis=1)
        rows = np.where(counts >= counts.max() * .95)[0] + start
        y = int(round(float(np.median(rows))))
        shaft_x = np.where(opaque[y])[0]
        return int(round(float((shaft_x.min() + shaft_x.max()) / 2))), y
    if mode == 'crosshair':
        # Reviewed central dot, rather than the builder's generic 20% guess.
        return int(round(size * 14 / 64)), int(round(size * 14 / 64))
    if cid == '13_resize_nwse':
        first = (xs < size * .3) & (ys > size * .15) & (ys < size * .5)
        second = (xs > size * .45) & (ys > size * .65)
        ax, ay = xs[first], ys[first]
        bx, by = xs[second], ys[second]
        a, b = np.argmin(ax + ay), np.argmax(bx + by)
        return int(round(float((ax[a] + bx[b]) / 2))), int(round(float((ay[a] + by[b]) / 2)))
    if cid == '14_resize_nesw':
        first = (xs > size * .6) & (ys < size * .5)
        second = (xs < size * .4) & (ys > size * .65)
        ax, ay = xs[first], ys[first]
        bx, by = xs[second], ys[second]
        a, b = np.argmax(ax - ay), np.argmin(bx - by)
        return int(round(float((ax[a] + bx[b]) / 2))), int(round(float((ay[a] + by[b]) / 2)))
    return size // 2, size // 2


def main():
    root = Path(__file__).resolve().parent.parent
    cfg_path = root / 'cursor_config.json'
    cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
    defs, all_data, manifest = cfg['cursors'], {}, []
    by_size, overrides = {}, {}
    motion = []
    for cursor in defs:
        cid = cursor['id']
        sized, by_size[cid] = {}, {}
        for size in (64, 48, 32):
            frames = [Image.open(root / 'sprites' / cid / str(size) / f'frame_{i}.png').convert('RGBA') for i in range(1, 5)]
            point = anchor(frames[0], cursor)
            assert all(0 <= value < size for value in point), (cid, size, point)
            by_size[cid][str(size)] = list(point)
            sized[size] = {'frames': frames, 'hotspot': point}
            frame_anchors = [anchor(frame, cursor) for frame in frames]
            drift = max(max(abs(p[0] - point[0]), abs(p[1] - point[1])) for p in frame_anchors)
            motion.append({'id': cid, 'size': size, 'anchors': frame_anchors, 'max_pixel_drift': drift})
        overrides[cid] = by_size[cid]['64']
        all_data[cid] = {'meta': cursor, 'sizes': sized}
        manifest.append({'id': cid, 'cn': cursor['cn'], 'en': cursor['en'],
                         'hotspot_64': by_size[cid]['64'], 'hotspot_48': by_size[cid]['48'],
                         'hotspot_32': by_size[cid]['32'], 'frame_ms': cursor['frame_ms']})
        print(cid, by_size[cid])
    cfg['hotspot_overrides_64'] = overrides
    cfg['hotspot_overrides_by_size'] = by_size
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for size in (48, 64, 32):
        builder.build_windows_pack(cfg, defs, all_data, size, root / 'dist' / 'windows' / f'win_{size}px')
    builder.build_macos_packs(cfg, all_data, root / 'dist' / 'macos')
    builder.build_linux_theme(cfg, all_data, root / 'dist' / 'linux')
    builder.build_showcase_and_playground(cfg, defs, all_data, root / 'preview')
    (root / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    (root / 'preview' / 'anchor-motion-report.json').write_text(json.dumps(motion, indent=2), encoding='utf-8')
    print('Largest detected function-anchor drift:', max(item['max_pixel_drift'] for item in motion))
    for item in motion:
        if item['max_pixel_drift'] > 1:
            print('REVIEW:', item)


if __name__ == '__main__':
    main()
