"""Contact sheets of every window in a built skin, drawn by the offline compositor: python3 scripts/gallery.py dist/custom OUT_DIR"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import preview                                      # noqa: E402
from funkui import images                           # noqa: E402

SHEET_W, SHEET_H, GAP = 2400, 1500, 24
GROUND = (86, 92, 80, 255)


def main():
    dist, out = os.path.abspath(sys.argv[1]), sys.argv[2]
    only = sys.argv[3:]
    os.makedirs(out, exist_ok=True)
    skin = preview.Skin(dist, os.path.expanduser('~/Games/Blackthorn'))
    sized = []
    for name, win in skin.windows.items():
        if only and not any(o in name for o in only):
            continue
        w, h = preview.num(win, 'Width'), preview.num(win, 'Height')
        if w > 0 and h > 0:
            sized.append((h, w, name))
    sized.sort()
    sheets, canvas, x, y, row_h, index = 0, None, GAP, GAP, 0, []

    def flush():
        nonlocal sheets, canvas
        if canvas is not None:
            images.write_png(os.path.join(out, f'sheet{sheets:02d}.png'), canvas)
            sheets += 1
        canvas = images.Image(SHEET_W, SHEET_H, bytearray(bytes(GROUND) * (SHEET_W * SHEET_H)))

    flush()
    for h, w, name in sized:
        w2, h2 = min(w, SHEET_W - 2 * GAP), min(h, SHEET_H - 2 * GAP)
        if x + w2 + GAP > SHEET_W:
            x, y, row_h = GAP, y + row_h + GAP, 0
        if y + h2 + GAP > SHEET_H:
            flush()
            x, y, row_h = GAP, GAP, 0
        try:
            preview.draw(skin, canvas, name, x, y)
        except Exception as e:                      # a control the compositor does not know: note it and go on
            index.append(f'{name}: draw failed: {e!r}')
        index.append(f'sheet{sheets:02d} {x:4d},{y:4d} {w}x{h} {name}')
        x, row_h = x + w2 + GAP, max(row_h, h2)
    flush()
    open(os.path.join(out, 'index.txt'), 'w').write('\n'.join(index) + '\n')
    print('windows:', len(sized), 'sheets:', sheets)


if __name__ == '__main__':
    main()
