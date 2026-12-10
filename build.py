#!/usr/bin/env python3
"""Build Funk UI into dist/custom, ready to be installed as the client's custom skin.

    python3 build.py [--game ~/Games/Blackthorn] [--out dist]

Reads the client's stock Atlantis UI as the base, redraws its artwork flat,
replaces its fonts, overlays the hand-written HUD windows in src/, and writes
the legacy window bitmaps. Nothing outside --out is modified.
"""
import argparse
import glob
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from funkui import atlas, fonts, hud, images, legacy  # noqa: E402


def load_xml(path):
    raw = open(path, 'rb').read().decode('latin-1')
    raw = re.sub(r'<\?xml[^>]*\?>', '', raw)
    return ET.fromstring(raw)


def save_xml(path, root):
    ET.indent(root, space='  ')
    body = ET.tostring(root, encoding='unicode', short_empty_elements=False)  # the stock files never self-close
    open(path, 'wb').write(('<?xml version="1.0" encoding="ISO-8859-1"?>\n' + body + '\n').encode('latin-1', 'xmlcharrefreplace'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', default=os.path.expanduser('~/Games/Blackthorn'))
    ap.add_argument('--out', default=os.path.join(HERE, 'dist'))
    ap.add_argument('--only', default='', help='comma list of stages: atlas,fonts,xml,legacy')
    args = ap.parse_args()
    stock = os.path.join(args.game, 'ui', 'atlantis')
    out = os.path.join(args.out, 'custom')
    work = os.path.join(args.out, 'work')
    for d in (out, work, os.path.join(out, 'funk'), os.path.join(out, 'funk', 'fonts'), os.path.join(out, 'oldstyle')):
        os.makedirs(d, exist_ok=True)
    # 1. stock documents
    docs = {}
    for path in sorted(glob.glob(os.path.join(stock, '*.xml'))):
        name = os.path.basename(path)
        if name.lower() == 'uimain.xml':
            continue
        docs[name] = load_xml(path)

    if hud.restyle_chat_styles(docs['styles.xml']) != 3:      # before the atlas: it changes the tab art's height
        raise SystemExit('styles: expected the chat tab button and its two images')

    # 2. flat atlas: every stock template gets its own block
    blocks = []
    for name, root in docs.items():
        blocks += atlas.collect(root)
    funk_hud = hud.Hud(os.path.join(out, 'funk', 'fonts'))
    for t in list(funk_hud.templates):
        docs['styles.xml'].append(t)
    for tex_name, tex_file in funk_hud.build_pages(os.path.join(out, 'funk'), work, images.write_tga, images.write_png):
        t = ET.SubElement(docs['assets.xml'], 'Texture')
        ET.SubElement(t, 'Name').text = tex_name
        ET.SubElement(t, 'File').text = tex_file
    atlas.pack(blocks)
    atlas.retarget(blocks)
    img = atlas.render(blocks, work)
    images.write_tga(os.path.join(out, 'funk', 'atlas.tga'), img)
    images.write_png(os.path.join(work, 'atlas.png'), img)
    print(f'atlas: {len(blocks)} templates')

    # 3. fonts: the stock names keep their cell height and baseline, so labels sit where they did.  Every one is cut
    # from Inter (SIL Open Font License) in one of four sizes: 12 small print, 13 body, 15 headings, 16 titles; 500
    # weight for running text and 600 for labels, so they stay crisp at 3440x1440
    small = {'size': 256, 'weight': '500', 'track': -0.2}
    font_specs = [
        ({'name': 'arial9', 'px': 12, 'cell_h': 12, 'baseline': 9, **small}, atlas.INTER),
        ({'name': 'arial11', 'px': 13, 'cell_h': 14, 'baseline': 10, 'size': 256, 'weight': '600', 'track': -0.2}, atlas.INTER),
        ({'name': 'arial14', 'px': 15, 'cell_h': 16, 'baseline': 12, 'size': 512, 'weight': '600'}, atlas.INTER),
        ({'name': 'brit9', 'px': 12, 'cell_h': 14, 'baseline': 11, **small}, atlas.INTER),
        ({'name': 'brit9s', 'px': 12, 'cell_h': 12, 'baseline': 8, **small}, atlas.INTER),
        ({'name': 'button_small', 'px': 12, 'cell_h': 17, 'baseline': 12, 'size': 256, 'weight': '600', 'track': 0.2}, atlas.INTER),
        ({'name': 'button_large', 'px': 13, 'cell_h': 17, 'baseline': 12, 'size': 256, 'weight': '600', 'track': 0.2}, atlas.INTER),
        ({'name': 'title', 'px': 16, 'cell_h': 24, 'baseline': 16, 'size': 512, 'weight': '600', 'track': 0.3}, atlas.INTER),
        ({'name': 'barb10', 'px': 12, 'cell_h': 13, 'baseline': 9, **small}, atlas.INTER),
    ]
    # HUD fonts: outlined, drawn straight over the world
    font_specs += [(spec, atlas.HEAD if face == 'din' else atlas.INTER) for spec, face in hud.font_specs()]
    stages = set(filter(None, args.only.split(',')))
    for spec, face in font_specs:
        dest = os.path.join(out, 'funk', 'fonts', spec['name'] + '.tga')
        if stages and 'fonts' not in stages and os.path.exists(dest):
            continue
        fonts.build(spec, face, dest, work, images.write_tga)
    print(f'fonts: {len(font_specs)}')

    # 4. assets.xml: point the stock font names at the new atlases and register ours
    assets = docs['assets.xml']
    ours = {spec['name'] for spec, _ in font_specs}
    seen = set()
    for node in assets:
        nm = (node.findtext('Name') or '').strip()
        if node.tag == 'Font' and nm in ours:
            node.find('File').text = f'custom/funk/fonts/{nm}.tga'
            seen.add(nm)
    for nm in sorted(ours - seen):
        f = ET.SubElement(assets, 'Font')
        ET.SubElement(f, 'Name').text = nm
        ET.SubElement(f, 'File').text = f'custom/funk/fonts/{nm}.tga'
    # the chat text itself: the client draws it from a TrueType file at the size picked in game, so it stays
    # resizable.  Inter (SIL Open Font License, from Google Fonts) replaces Myriad; its licence travels with it.
    chat_font = os.path.join(HERE, 'fonts', 'inter', 'Inter-Variable.ttf')
    shutil.copy2(chat_font, os.path.join(out, 'funk', 'fonts', 'chat.ttf'))
    shutil.copy2(os.path.join(HERE, 'fonts', 'inter', 'OFL.txt'), os.path.join(out, 'funk', 'fonts', 'chat-font-licence.txt'))
    repointed = 0
    for node in assets:
        if node.tag == 'TTFFont' and (node.findtext('Name') or '').strip() in ('chat_small', 'chat_large'):
            node.find('File').text = 'custom/funk/fonts/chat.ttf'
            repointed += 1
    if repointed != 2:
        raise SystemExit('assets: expected the two chat TrueType fonts')
    t = ET.SubElement(assets, 'Texture')
    ET.SubElement(t, 'Name').text = atlas.ATLAS_NAME
    ET.SubElement(t, 'File').text = 'custom/funk/atlas.tga'

    # 4b. the Funk HUD windows replace their stock counterparts
    docs.update(funk_hud.documents())
    if hud.restyle_performance(docs['performance_window.xml']) != 6:
        raise SystemExit('performance window: expected a large and a small set of three status icons')
    if hud.restyle_chat_window(docs['chat_window.xml']) != 2:
        raise SystemExit('chat window: expected a background and a chat control')
    for doc, fn, want in (('concentration_window.xml', hud.restyle_concentration, 5), ('group_buffs.xml', hud.restyle_group_buffs, 26),
                          ('mount_window.xml', hud.restyle_mount, 3)):
        got = fn(docs[doc])
        if got != want:
            raise SystemExit(f'{doc}: expected to restyle {want} controls, found {got}')
    got = hud.restyle_map(docs['map_window.xml'])
    if got != 21:
        raise SystemExit(f'map window: expected to change 21 controls, found {got}')
    for name in funk_hud.INCLUDED:                 # the client's custom window slots load through an include
        ET.SubElement(docs['assets.xml'], 'Include').text = name

    # 5. legacy fixed-layout window pictures
    if not stages or 'legacy' in stages:
        made = legacy.build(os.path.join(out, 'oldstyle'), work, images.write_bmp, images.write_bmp24, images.write_png)
        print(f'legacy: {len(made)} bitmaps')

    for name, root in docs.items():
        save_xml(os.path.join(out, name), root)
    print(f'xml: {len(docs)} files')

    # 7. what ships as it is: the classic icon sheets and the map pack
    static = os.path.join(HERE, 'static')
    if os.path.isdir(static):
        shutil.copytree(static, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.DS_Store'))
        print(f'static: {sum(len(f) for _, _, f in os.walk(static))} files')


if __name__ == '__main__':
    main()
