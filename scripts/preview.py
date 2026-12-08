#!/usr/bin/env python3
"""Draw built windows offline, the way the client composes them: template
rectangles out of the atlas, glyph cells out of the font atlases, tinted by the
label colour. A layout check, not a pixel-exact emulation.

    preview.py DIST_CUSTOM OUT.png [--backdrop shot.png]
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from funkui import fonts, images  # noqa: E402

SAMPLE = {  # adapter -> value
    'summary_player_hits': 92, 'summary_player_end': 74, 'summary_player_power': 100, 'summary_target_hits': 64,
    'summary_target': 'snow vendo', 'summary_exp_coarse': 71, 'realm_exp_coarse': 36, 'summary_champ_exp_coarse': 12,
    'combat_mode': 1, 'stats_strength': 203, 'stats_constitution': 160, 'stats_dexterity': 126, 'stats_quickness': 120,
    'stats_intelligence': 60, 'stats_piety': 60, 'stats_empathy': 60, 'stats_charisma': 60, 'stats_armor_factor': 589,
    'stats_hitpoints': 1547, 'stats_crush': '+26%', 'stats_slash': '+29%', 'stats_thrust': '+28%', 'stats_body': '+21%',
    'stats_spirit': '+26%', 'stats_heat': '+26%', 'stats_cold': '+26%', 'stats_matter': '+31%', 'stats_energy': '+23%',
    'stats_level': 50, 'realm_rank': 2, 'realm_level': 7,
}
GROUP = [('Funk', 'Warrior', 100, 0, 74, 0), ('Mirelle', 'Spiritmaster', 86, 81, 100, 0), ('Thornwick', 'Shadowblade', 62, 0, 40, 3), ('Asgrim', 'Shaman', 41, 63, 90, 0),
         ('Ylva', 'Shaman', 18, 22, 100, 2), ('Brokk', 'Hunter', 0, 55, 0, 0)]
for i, (n, c, hp, pw, en, st) in enumerate(GROUP):
    SAMPLE.update({f'group_name{i}': n, f'group_class{i}': c, f'group_health{i}': hp, f'group_power{i}': pw, f'group_endurance{i}': en, f'group_status{i}': st})
SAMPLE.update({'performance_meter': 100, 'lag_meter': 100, 'framerate_meter': 60, 'compass_heading': 9, 'time_of_day': 'Dec 3 8:01:48 AM'})    # the heading arrives as 0-100 of a full turn
SAMPLE.update({'summary_exp_total': 713})
FULL = {'summary_exp_total': 1000}                  # what a full bar is, where the client does not count to 100
SAMPLE.update({'master_rank': 4, 'realm_rank': 5, 'realm_level': 3, 'summary_champ_level': 7, 'summary_exp_fine': 40, 'realm_exp_fine': 65, 'summary_champ_exp_fine': 20})
SAMPLE.update({'mini_pet_title': 'Spirit Warrior', 'mini_pet_life': 76, 'mini_pet_combat1': 1, 'mini_pet_movement0': 1, 'mini_pet_effect0': 1,
               'mini_pet_effect1': 1, 'quiver_icon0': 1, 'quiver_icon1': 1, 'quiver_icon3': 1, 'quiver_count_string0': '87',
               'quiver_count_string1': '40', 'quiver_count_string3': '12'})
SAMPLE.update({'timer_text': 'Crafting: fine alloy broadsword', 'timer_time': 58, '': 58, 'concentration': 64, 'mount_name': 'Silver'})   # '' = a bar the client drives by id
COLOURS = {'summary_target_color': (241, 210, 74, 255)}
STATE = {'funk_pad_1_2': 'NormalHighlit', 'funk_pad_2_0': 'Pressed'}   # show one hovered and one pressed pad


def load(path):
    raw = open(path, 'rb').read().decode('latin-1')
    return ET.fromstring(re.sub(r'<\?xml[^>]*\?>', '', raw))


def num(node, path, default=0):
    try:
        return int(float(node.findtext(path).strip()))
    except Exception:
        return default


class Skin:
    def __init__(self, dist, game):
        self.dist, self.ui = dist, os.path.join(game, 'ui')
        self.templates, self.windows, self.font_files, self.tex_files = {}, {}, {}, {}
        self._tex, self._font = {}, {}
        files = {}
        for d in (os.path.join(self.ui, 'atlantis'), dist):
            for p in glob.glob(os.path.join(d, '*.xml')):
                files[os.path.basename(p).lower()] = p
        for name, p in files.items():
            if name == 'uimain.xml':
                continue
            for node in load(p):
                nm = (node.findtext('Name') or '').strip()
                if node.tag == 'WindowTemplate':
                    self.windows[nm] = node
                elif node.tag == 'Font':
                    self.font_files[nm] = node.findtext('File').strip()
                elif node.tag == 'Texture':
                    self.tex_files[nm.lower()] = node.findtext('File').strip()
                elif node.tag.endswith('Template'):
                    self.templates[nm.lower()] = node

    def _path(self, rel):
        rel = rel.replace('\\', '/')
        own = os.path.join(os.path.dirname(self.dist), rel)
        return own if os.path.exists(own) else os.path.join(self.ui, rel)

    def texture(self, name):
        name = name.lower()
        if name not in self._tex:
            p = self._path(self.tex_files[name])
            self._tex[name] = images.read_tga(p) if p.lower().endswith('.tga') else images.read_bmp(p)
        return self._tex[name]

    def font(self, name):
        if name not in self._font:
            self._font[name] = fonts.read_layout(self._path(self.font_files[name]))
        return self._font[name]


def blit(dst, src, sx, sy, w, h, dx, dy, tint=(255, 255, 255, 255)):
    for y in range(h):
        ty, yy = dy + y, sy + y
        if not (0 <= ty < dst.h and 0 <= yy < src.h):
            continue
        for x in range(w):
            tx, xx = dx + x, sx + x
            if not (0 <= tx < dst.w and 0 <= xx < src.w):
                continue
            r, g, b, a = src.px[(yy * src.w + xx) * 4:(yy * src.w + xx) * 4 + 4]
            a = a * tint[3] // 255
            if not a:
                continue
            o = (ty * dst.w + tx) * 4
            for k, v in enumerate((r * tint[0] // 255, g * tint[1] // 255, b * tint[2] // 255)):
                dst.px[o + k] = (v * a + dst.px[o + k] * (255 - a)) // 255
            dst.px[o + 3] = 255


def hstrip(skin, dst, tpl, x, y, w):
    t = skin.templates[tpl.lower()]
    tex = skin.texture(t.findtext('Texture/TextureName').strip())
    h, lw, rw, rep = num(t, 'Height'), num(t, 'LeftWidth'), num(t, 'RightWidth'), num(t, 'RepeatWidth')
    blit(dst, tex, num(t, 'Texture/Left/X'), num(t, 'Texture/Left/Y'), min(lw, w), h, x, y)
    cx, end = x + lw, x + w - rw
    while cx < end:
        n = min(rep, end - cx)
        blit(dst, tex, num(t, 'Texture/Repeat/X'), num(t, 'Texture/Repeat/Y'), n, h, cx, y)
        cx += n
    blit(dst, tex, num(t, 'Texture/Right/X'), num(t, 'Texture/Right/Y'), rw, h, x + w - rw, y)


def nine(skin, dst, tpl, x, y, w, h):
    t = skin.templates[tpl.lower()]
    tex = skin.texture(t.findtext('Texture/TextureName').strip())
    hs = [num(t, 'TopHeight'), num(t, 'MiddleHeight'), num(t, 'BottomHeight')]
    ws = [num(t, 'LeftWidth'), num(t, 'MiddleWidth'), num(t, 'RightWidth')]
    ys = [(y, hs[0]), (y + hs[0], h - hs[0] - hs[2]), (y + h - hs[2], hs[2])]
    xs = [(x, ws[0]), (x + ws[0], w - ws[0] - ws[2]), (x + w - ws[2], ws[2])]
    for ri, r in enumerate(('Top', 'Middle', 'Bottom')):
        for ci, c in enumerate(('Left', 'Middle', 'Right')):
            sx, sy = num(t, f'Texture/{r}{c}/X'), num(t, f'Texture/{r}{c}/Y')
            (dx, dw), (dy, dh) = xs[ci], ys[ri]
            yy = 0
            while yy < dh and hs[ri]:
                xx = 0
                while xx < dw and ws[ci]:
                    blit(dst, tex, sx, sy, min(ws[ci], dw - xx), min(hs[ri], dh - yy), dx + xx, dy + yy)
                    xx += ws[ci]
                yy += hs[ri]


def text(skin, dst, font, s, x, y, w, rgba, centred, end=False):
    img, cells = skin.font(font)
    s = str(s)
    total = sum(cells[ord(c) - 33][2] if 33 <= ord(c) <= 255 else 4 for c in s)
    if end:
        x += w - total
    elif centred:
        x += (w - total) // 2
    for c in s:
        if 33 <= ord(c) <= 255:
            cx, cy, cw, ch = cells[ord(c) - 33]
            blit(dst, img, cx, cy, cw, ch, x, y, rgba)
            x += cw
        else:
            x += 4


def colour(node, default=(255, 255, 255, 255)):
    c = node.find('Color')
    return tuple(num(c, k, 255) for k in 'RGBA') if c is not None else default


def draw(skin, dst, name, ox, oy):
    win = skin.windows[name]
    for d in win:
        x, y = ox + num(d, 'Position/X'), oy + num(d, 'Position/Y')
        tpl = (d.findtext('TemplateName') or '').strip()
        adapter = (d.findtext('AdapterName') or d.findtext('Adaptername') or d.findtext('Adapter') or '').strip()
        if d.tag == 'FullResizeImageDef' and tpl.lower() in skin.templates:
            nine(skin, dst, tpl, x, y, num(d, 'Width'), num(d, 'Height'))
        elif d.tag == 'StatusBarDef':
            t = skin.templates[tpl.lower()]
            w = num(d, 'Width')
            fg, bg = t.findtext('ForegroundHResizeTemplate').strip(), t.findtext('BackgroundHResizeTemplate').strip()
            if bg.lower() in skin.templates:
                hstrip(skin, dst, bg, x, y, w)
            v = SAMPLE.get(adapter, 0)
            if v and fg.lower() in skin.templates:
                hstrip(skin, dst, fg, x + num(t, 'ForegroundOffset/X'), y + num(t, 'ForegroundOffset/Y'), w * v // FULL.get(adapter, 100))
        elif d.tag == 'StatusIconDef' and tpl.lower() in skin.templates:
            t = skin.templates[tpl.lower()]
            levels = num(t, 'MaxLevels', 1)
            lvl = min(levels - 1, int(SAMPLE.get(adapter, 0) / 100.0 * levels + 1e-6))   # the client scales 0-100 across the frames
            w, h = num(t, 'Width'), num(t, 'Height')
            horiz = (t.findtext('Horizontal') or '').strip().lower() == 'true'
            blit(dst, skin.texture(t.findtext('TextureName').strip()), num(t, 'TextureStart/X') + (w * lvl if horiz else 0),
                 num(t, 'TextureStart/Y') + (0 if horiz else h * lvl), w, h, x, y)
        elif d.tag in ('LabelDef', 'ScalarLabelDef'):
            s = SAMPLE.get(adapter, d.findtext('Data') or '') if adapter else (d.findtext('Data') or '')
            if adapter and adapter not in SAMPLE and d.tag == 'ScalarLabelDef':
                s = 0
            if d.tag == 'ScalarLabelDef' and (d.findtext('DontDrawWhenZero') or '').strip() == 'true' and s == 0:
                s = ''
            if d.tag == 'LabelDef':
                s = str(s)[:num(d, 'MaxCharacters', 99)]
            rgba = COLOURS.get((d.findtext('ColorAdapter') or '').strip(), colour(d))
            font = (d.findtext('FontName') or '').strip()
            if s != '' and font in skin.font_files:
                text(skin, dst, font, s, x, y, num(d, 'Width'), rgba, (d.findtext('TextCentered') or '').strip().lower() == 'true',
                     (d.findtext('EndAligned') or '').strip().lower() == 'true')
        elif d.tag == 'HorizontalResizeButtonDef' and tpl.lower() in skin.templates:
            t = skin.templates[tpl.lower()]
            w = num(d, 'Width')
            normal = (t.findtext('Normal') or '').strip()
            if normal.lower() in skin.templates:
                hstrip(skin, dst, normal, x, y, w)
            f = (t.findtext('Font/Name') or '').strip()
            if f in skin.font_files:
                _, cells = skin.font(f)
                c = t.find('Font/ColorNormal')
                rgba = tuple(num(c, k, 255) for k in 'RGBA') if c is not None else (255, 255, 255, 255)
                text(skin, dst, f, d.findtext('Label') or '', x, y + (num(t, 'Height') - cells[0][3]) // 2, w, rgba, True)
        elif d.tag == 'ImageAreaDef' and tpl.lower() in skin.templates:
            t = skin.templates[tpl.lower()]
            blit(dst, skin.texture(t.findtext('TextureName').strip()), num(t, 'TopLeft/X'), num(t, 'TopLeft/Y'), num(t, 'Size/X'), num(t, 'Size/Y'), x, y)
        elif d.tag == 'HorizontalResizeImageDef' and tpl.lower() in skin.templates:
            hstrip(skin, dst, tpl, x, y, num(d, 'Width'))
        elif d.tag == 'ButtonDef' and tpl.lower() in skin.templates:
            t = skin.templates[tpl.lower()]
            state = STATE.get(tpl, 'Normal')
            if t.find('Texture/' + state) is not None:
                blit(dst, skin.texture(t.findtext('Texture/TextureName').strip()), num(t, f'Texture/{state}/X'), num(t, f'Texture/{state}/Y'),
                     num(t, 'Size/X'), num(t, 'Size/Y'), x, y)
        elif d.tag == 'CompassControlDef' and tpl.lower() in skin.templates:
            tex = skin.texture(skin.templates[tpl.lower()].findtext('Texture').strip())
            w, h = num(d, 'Width'), num(d, 'Height')
            if tex.w == 4 * w and tex.h == h:        # a quarter of the strip, centred on the sample heading
                start = int(tex.w * SAMPLE.get('compass_heading', 20) / 360.0 + tex.w / 16.0 - w / 2.0) % tex.w
                first = min(w, tex.w - start)
                blit(dst, tex, start, 0, first, h, x, y)
                if first < w:
                    blit(dst, tex, 0, 0, w - first, h, x + first, y)
        elif d.tag == 'CheckBoxDef' and tpl.lower() in skin.templates:
            t = skin.templates[tpl.lower()]
            state = 'Pressed' if SAMPLE.get(adapter) else 'Normal'      # the client's "pressed" is a ticked box
            blit(dst, skin.texture(t.findtext('Texture/TextureName').strip()), num(t, f'Texture/{state}/X'), num(t, f'Texture/{state}/Y'),
                 num(t, 'Size/X'), num(t, 'Size/Y'), x, y)
        elif d.tag == 'IconDef':
            side = num(skin.templates[tpl.lower()], 'Size/X', 16) if tpl.lower() in skin.templates else 16
            for yy in range(side):
                for xx in range(side):
                    if 0 <= x + xx < dst.w and 0 <= y + yy < dst.h and SAMPLE.get(adapter):
                        o = ((y + yy) * dst.w + x + xx) * 4
                        dst.px[o:o + 4] = bytes((90, 120, 170, 255) if (xx in (0, side - 1) or yy in (0, side - 1)) else (40, 60, 95, 255))


def main():
    dist, out = os.path.abspath(sys.argv[1]), sys.argv[2]
    game = os.path.expanduser('~/Games/Blackthorn')
    skin = Skin(dist, game)
    W, H = 1500, 900
    if '--backdrop' in sys.argv:
        src = images.read_png(sys.argv[sys.argv.index('--backdrop') + 1])
        canvas = images.Image(W, H, bytearray(W * H * 4))
        top, span = 60, min(src.h - 60, 540)     # world rows only: the screenshot's own interface sits below them
        for y in range(H):                       # tile the backdrop, mirrored so the seam does not show
            for x in range(0, W, src.w):
                n = min(src.w, W - x)
                k = y % (2 * span)
                row = (top + (k if k < span else 2 * span - 1 - k)) * src.w * 4
                canvas.px[(y * W + x) * 4:(y * W + x + n) * 4] = src.px[row:row + n * 4]
    else:
        canvas = images.Image(W, H, bytearray(bytes((70, 80, 70, 255)) * (W * H)))
    # the cockpit as install.py lays it out: vitals centred over the quickbar, target stacked on top, group beside
    cx, qy = 560, H - 60
    bar = images.read_bmp(os.path.join(dist, 'oldstyle', 'hbar_horz.bmp'))
    blit(canvas, bar, 0, 0, bar.w, bar.h, cx - 187, qy)
    vx, vy = cx - 220 - 19, qy - 76 - 2
    draw(skin, canvas, 'new_summary_window', vx, vy)
    draw(skin, canvas, 'float_target_window', vx + 12, vy - 28)
    draw(skin, canvas, 'mini_group', cx + 300, qy - 150)
    draw(skin, canvas, 'compass', cx - 280, 426)
    draw(skin, canvas, 'float_realm_exp_window', cx - 120, qy + 46)
    draw(skin, canvas, 'custom3_window', 20, vy - 190)
    draw(skin, canvas, 'interface_elements_window', 330, 40)
    for i, n in enumerate(('float_level_exp_window', 'float_champ_exp_window')):
        draw(skin, canvas, n, 20 + 260 * i, 440)
    for n, (x, y) in (('performance', (1340, 440)), ('clock', (1340, 520)), ('command', (1340, 30))):
        if n in skin.windows:
            draw(skin, canvas, n, x, y)
    images.write_png(out, canvas)
    print('windows in skin:', len(skin.windows), 'templates:', len(skin.templates))


if __name__ == '__main__':
    main()
