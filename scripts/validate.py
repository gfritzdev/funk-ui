#!/usr/bin/env python3
"""Check a built skin: every XML parses, and every template, font and texture a
control names resolves the way the client resolves it (skin folder first, then
ui/atlantis). Prints only problems the stock UI does not already have.

    validate.py DIST_CUSTOM [--game ~/Games/Blackthorn]
"""
import glob
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from funkui import fonts  # noqa: E402

TEMPLATE_REFS = ('TemplateName', 'ForegroundHResizeTemplate', 'BackgroundHResizeTemplate', 'ForegroundImage', 'BackgroundImage',
                 'BackgroundTemplate', 'ContextTemplateName', 'ScrollBarTemplate', 'VerticalScrollBarTemplate')


def load(path):
    raw = open(path, 'rb').read().decode('latin-1')
    return ET.fromstring(re.sub(r'<\?xml[^>]*\?>', '', raw))


def survey(folder, fallback=None):
    files = {}
    for d in filter(None, (fallback, folder)):
        for p in glob.glob(os.path.join(d, '*.xml')):
            files[os.path.basename(p).lower()] = p
    templates, fnt, tex, refs, errors = set(), {}, {}, [], []
    for name, p in sorted(files.items()):
        if name == 'uimain.xml':
            continue
        try:
            root = load(p)
        except ET.ParseError as e:
            errors.append(f'{name}: XML does not parse: {e}')
            continue
        for node in root:
            nm = (node.findtext('Name') or '').strip()
            if node.tag == 'Font':
                fnt[nm.lower()] = (node.findtext('File') or '').strip()
            elif node.tag == 'TTFFont':
                fnt[nm.lower()] = None
            elif node.tag == 'Texture':
                tex[nm.lower()] = (node.findtext('File') or '').strip()
            elif node.tag.endswith('Template') and node.tag != 'WindowTemplate':
                templates.add(nm.lower())
        for e in root.iter():
            t = (e.text or '').strip()
            if not t or t.lower() == 'none':
                continue
            if e.tag in TEMPLATE_REFS:
                refs.append(('template', t.lower(), name))
            elif e.tag == 'FontName':
                refs.append(('font', t.lower(), name))
            elif e.tag == 'TextureName':
                refs.append(('texture', t.lower(), name))
    return templates, fnt, tex, refs, errors


def problems(folder, ui_root, fallback=None):
    templates, fnt, tex, refs, out = survey(folder, fallback)
    for kind, name, where in refs:
        pool = {'template': templates, 'font': fnt, 'texture': tex}[kind]
        if name not in pool:
            out.append(f'{where}: unknown {kind} "{name}"')
    for kind, table in (('font', fnt), ('texture', tex)):
        for name, f in table.items():
            if f and not os.path.exists(os.path.join(ui_root, f.replace('\\', '/'))) and not os.path.exists(os.path.join(os.path.dirname(folder), f.replace('\\', '/'))):
                out.append(f'{kind} "{name}": file {f} is missing')
    return set(out), fnt, tex


def main():
    dist = os.path.abspath(sys.argv[1])
    game = os.path.expanduser(sys.argv[sys.argv.index('--game') + 1] if '--game' in sys.argv else '~/Games/Blackthorn')
    ui = os.path.join(game, 'ui')
    stock, _, _ = problems(os.path.join(ui, 'atlantis'), ui)
    ours, fnt, tex = problems(dist, ui, os.path.join(ui, 'atlantis'))
    new = sorted(ours - stock)
    print(f'reference problems: {len(ours)} (stock already has {len(stock)}), new: {len(new)}')
    for line in new[:40]:
        print('  NEW', line)
    bad = 0
    # our files: formats the client's loaders expect
    for f in sorted(glob.glob(os.path.join(dist, 'funk', 'fonts', '*.tga'))):
        hdr = open(f, 'rb').read(18)
        _, cells = fonts.read_layout(f)
        if hdr[2] != 2 or hdr[16] != 32 or len(cells) != 223:
            bad += 1
            print('  BAD font', os.path.basename(f), hdr[2], hdr[16], len(cells))
    for f in sorted(glob.glob(os.path.join(dist, 'oldstyle', '*.bmp')) + glob.glob(os.path.join(dist, 'funk', '*.bmp'))):
        d = open(f, 'rb').read(54)
        off, = struct.unpack('<I', d[10:14])
        w, h, planes, bpp, comp = struct.unpack('<iiHHI', d[18:34])
        size = os.path.getsize(f)
        if d[:2] != b'BM' or off != 54 or comp != 0 or bpp not in (24, 32) or size != 54 + ((w * bpp // 8 + 3) // 4 * 4) * h:
            bad += 1
            print('  BAD bmp', os.path.basename(f), w, h, bpp, comp, size)
    # atlas rectangles stay inside the atlas
    hdr = open(os.path.join(dist, 'funk', 'atlas.tga'), 'rb').read(18)
    aw, ah = struct.unpack('<HH', hdr[12:16])
    for p in glob.glob(os.path.join(dist, '*.xml')):
        for node in load(p):
            for tn in node.iter('TextureName'):
                if (tn.text or '').strip() == 'funk':
                    for e in node.iter():
                        x, y = e.find('X'), e.find('Y')
                        if x is not None and y is not None and e.tag not in ('Size', 'Position') and not e.tag.endswith('Offset') and \
                                (int(x.text) < 0 or int(y.text) < 0 or int(x.text) >= aw or int(y.text) >= ah):
                            bad += 1
                            print('  BAD rect', os.path.basename(p), node.findtext('Name'), e.tag, x.text, y.text)
                    break
    stock_names = {os.path.basename(p).lower() for p in glob.glob(os.path.join(ui, 'atlantis', '*.xml'))}
    extra = sorted({os.path.basename(p).lower() for p in glob.glob(os.path.join(dist, '*.xml'))} - stock_names)
    print(f'format problems: {bad}; fonts {len(fnt)}, textures {len(tex)}, atlas {aw}x{ah}; xml not in stock: {extra}')
    return 1 if new or bad else 0


if __name__ == '__main__':
    sys.exit(main())
