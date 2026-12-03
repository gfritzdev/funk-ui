#!/usr/bin/env python3
"""Collect every texture rectangle that a set of DAoC UI XML files references.

Usage: atlas_rects.py XML_DIR [--json OUT]
Prints one line per template; with --json writes the full rect list.
"""
import glob, json, os, re, sys
import xml.etree.ElementTree as ET


def load(path):
    raw = open(path, 'rb').read().decode('latin-1')
    raw = re.sub(r'<\?xml[^>]*\?>', '', raw)
    return ET.fromstring(raw)


def ci(node, tag):
    for c in node:
        if c.tag.lower() == tag.lower():
            return c
    return None


def num(node, tag, default=0):
    c = ci(node, tag) if node is not None else None
    try:
        return int(float((c.text or '').strip()))
    except Exception:
        return default


def xy(node):
    return num(node, 'X'), num(node, 'Y')


def collect(xml_dir):
    out = []
    for path in sorted(glob.glob(os.path.join(xml_dir, '*.xml'))):
        try:
            root = load(path)
        except Exception as e:
            print('PARSE ERROR', path, e, file=sys.stderr)
            continue
        f = os.path.basename(path)
        for t in root:
            name = (t.findtext('Name') or '').strip()
            tex = ci(t, 'Texture')
            kind = t.tag.replace('Template', '')
            rects = []
            page = None
            if t.tag in ('ButtonTemplate', 'CheckBoxTemplate') and tex is not None:
                page = (tex.findtext('TextureName') or '').strip()
                w, h = xy(ci(t, 'Size'))
                for st in tex:
                    if st.tag != 'TextureName':
                        x, y = xy(st)
                        rects.append((st.tag, x, y, w, h))
            elif t.tag == 'HorizontalResizeImageTemplate' and tex is not None:
                page = (tex.findtext('TextureName') or '').strip()
                h = num(t, 'Height')
                for piece, wk in (('Left', 'LeftWidth'), ('Repeat', 'RepeatWidth'), ('Right', 'RightWidth')):
                    x, y = xy(ci(tex, piece))
                    rects.append((piece, x, y, num(t, wk), h))
            elif t.tag == 'VerticalResizeImageTemplate' and tex is not None:
                page = (tex.findtext('TextureName') or '').strip()
                w = num(t, 'Width')
                for piece, hk in (('Top', 'TopHeight'), ('Repeat', 'RepeatHeight'), ('Bottom', 'BottomHeight')):
                    x, y = xy(ci(tex, piece))
                    rects.append((piece, x, y, w, num(t, hk)))
            elif t.tag == 'FullResizeImageTemplate' and tex is not None:
                page = (tex.findtext('TextureName') or '').strip()
                hs = {'Top': num(t, 'TopHeight'), 'Middle': num(t, 'MiddleHeight'), 'Bottom': num(t, 'BottomHeight')}
                ws = {'Left': num(t, 'LeftWidth'), 'Middle': num(t, 'MiddleWidth'), 'Right': num(t, 'RightWidth')}
                for r in ('Top', 'Middle', 'Bottom'):
                    for c in ('Left', 'Middle', 'Right'):
                        x, y = xy(ci(tex, r + c))
                        rects.append((r + c, x, y, ws[c], hs[r]))
            elif t.tag == 'ImageAreaTemplate':
                page = (t.findtext('TextureName') or '').strip()
                w, h = xy(ci(t, 'Size'))
                x, y = xy(ci(t, 'TopLeft'))
                rects.append(('Image', x, y, w, h))
            elif t.tag == 'StatusIconTemplate':
                page = (t.findtext('TextureName') or '').strip()
                x, y = xy(ci(t, 'TextureStart'))
                w, h, n = num(t, 'Width'), num(t, 'Height'), num(t, 'MaxLevels')
                horiz = (t.findtext('Horizontal') or '').strip().lower() == 'true'
                for i in range(n):
                    rects.append((f'Level{i}', x + (w * i if horiz else 0), y + (0 if horiz else h * i), w, h))
            elif t.tag == 'MenuTemplate' and tex is not None:
                page = (tex.findtext('TextureName') or '').strip()
                w, h = num(t, 'Width'), num(t, 'Height')
                for st in tex:
                    if st.tag != 'TextureName':
                        x, y = xy(st)
                        rects.append((st.tag, x, y, w, h))
            if page is not None:
                out.append({'file': f, 'kind': kind, 'name': name, 'page': page.lower(),
                            'rects': [{'piece': p, 'x': x, 'y': y, 'w': w, 'h': h} for p, x, y, w, h in rects]})
    return out


if __name__ == '__main__':
    data = collect(sys.argv[1])
    if '--json' in sys.argv:
        json.dump(data, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
    for d in sorted(data, key=lambda d: (d['page'], d['kind'], d['name'])):
        rs = d['rects']
        if len({(r['w'], r['h']) for r in rs}) == 1:
            s = f"{rs[0]['w']}x{rs[0]['h']} " + ' '.join(f"{r['piece'][:2]}@{r['x']},{r['y']}" for r in rs)
        else:
            s = ' '.join(f"{r['piece'][:5]}@{r['x']},{r['y']}:{r['w']}x{r['h']}" for r in rs)
        print(f"{d['page']:9s} {d['kind']:17s} {d['name']:32s} {s}  [{d['file'][:14]}]")
