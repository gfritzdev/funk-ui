"""The client's fixed-layout "oldstyle" bitmaps, redrawn flat.

These windows are pictures the client draws at hard-coded sizes with its own
icons and text on top, so every slot here sits exactly where the stock art has
it (positions measured from data/atlantis). Only the artwork changes.
"""
import os

from . import chrome
from .atlas import (ACCENT, ACCENT_SOFT, BTN, faces, INSET, INSET_EDGE, MUTED, PANEL, PANEL_EDGE, TEXT, box, chevron, iris, svg, text)

WELL = 'rgba(255,255,255,.045)'
WELL_EDGE = 'rgba(255,255,255,.17)'
HAIR = 'rgba(255,255,255,.08)'
# the HUD's outline (hud.RING): one dark pixel round every figure, so a key number stays sharp over any icon or world
RING = 'text-shadow:-1px 0 0 rgba(0,0,0,.9),1px 0 0 rgba(0,0,0,.9),0 -1px 0 rgba(0,0,0,.9),0 1px 0 rgba(0,0,0,.9),0 2px 0 rgba(0,0,0,.6);'


def key(x, y, w, h, s):
    """A quickbar key number: the vitals' face, white, outlined."""
    return text(x, y, w, h, s, 12, '#f4f1ea', 600, '0', face='D').replace('white-space', RING + 'white-space')


def well(x, y, s):
    return box(x, y, s, s, WELL, WELL_EDGE)


def panel(x, y, w, h):
    # the same panel as the nine-slice windows: the chat panes' glass and the violet hairline
    return box(x, y, w, h, PANEL, None, 'border-radius:2px;') + iris(x, y, w, h, 2, .62)


def title(x, y, s, w=120):
    return text(x, y, w, 12, s, 12, MUTED, 600, '.10em', 'flex-start', face='D')


def pperdoll():
    o = panel(0, 32, 192, 416)
    o += box(43, 54, 106, 172, 'rgba(0,0,0,.28)')
    for x, y in ((6, 36), (154, 36), (6, 75), (154, 75), (6, 195), (154, 195), (14, 235), (58, 235), (102, 235), (146, 235)):
        o += well(x, y, 32)
    for x, y in ((40, 36), (70, 36), (136, 36), (6, 116), (170, 116), (6, 143), (170, 143), (6, 169), (170, 169)):
        o += well(x, y, 16)
    o += box(0, 275, 192, 1, HAIR)
    for i in range(8):
        ry = round(277 + 17.25 * i)
        if i:
            o += box(4, ry, 163, 1, 'rgba(255,255,255,.05)')
        o += well(12, ry + 1, 16)
    o += box(168, 276, 1, 140, 'rgba(255,255,255,.06)')
    for i in range(5):
        o += sack(172, round(285 + 25.7 * i), i, False)
    o += box(0, 416, 192, 1, HAIR)
    return 192, 448, o


def sack(x, y, i, on):
    return (box(x + 1, y + 1, 13, 12, ACCENT if on else 'rgba(255,255,255,.05)', None if on else 'rgba(255,255,255,.22)')
            + text(x + 1, y + 1, 13, 12, str(i + 1), 11, '#15161a' if on else MUTED, 600, '0', face='D'))


def sacks():
    return 15, 70, ''.join(sack(0, 14 * i, i, True) for i in range(5))


def hldbrite():
    # four 40x38 pieces the client lays over the weapon slots at (10+44i, 231) for the active weapon
    return 160, 38, ''.join(box(40 * i + 4, 4, 32, 32, 'transparent', ACCENT) + box(40 * i + 3, 3, 34, 34, 'transparent', 'rgba(47,214,181,.35)')
                            for i in range(4))


def _bar_block():
    g = 'rgba(255,255,255,.75)'
    return (svg(2, 12, 12, 14, chevron(12, 14, 'left', 3.4), g, 1.5) + svg(18, 12, 12, 14, chevron(12, 14, 'right', 3.4), g, 1.5))


def hbar_horz():
    # 375x42 is a size the client is known to accept; icons sit at (31+34i, 10).  The whole
    # picture is one flat plate, the same glass as the HUD's centre column, so bars stacked 42px apart and the
    # vitals above them close up into a single panel; each slot is a well with its key number over it.
    o = box(0, 0, 375, 42, 'rgba(11,10,17,.74)') + _bar_block()
    for i in range(10):
        x = 31 + 34 * i
        o += box(x, 10, 32, 32, 'rgba(255,255,255,.05)', 'rgba(255,255,255,.11)')
        o += key(x, 0, 32, 10, str((i + 1) % 10))
    return 375, 42, o


def hbar_vert():
    # stock width: the icon column lies outside this picture, so only the numbers are drawn
    o = _bar_block()
    for i in range(10):
        o += key(0, 31 + 34 * i, 10, 32, str((i + 1) % 10))
    return 32, 372, o


def hbar_min():
    return 32, 32, _bar_block()


def sheet(titles, insets):
    def make():
        o = panel(0, 33, 192, 415)
        for s, x, y in titles:
            o += title(x, y, s)
        for x, y, w, h in insets:
            o += box(x, y, w, h, INSET, INSET_EDGE)
        return 192, 448, o
    return make


def corners(w):
    """Stock windows keep a drag handle top-left and a close button top-right, ~9px square in the corner."""
    x = w - 10
    return (svg(x, 1, 9, 9, '<path d="M2 2 L7 7 M7 2 L2 7"/>', 'rgba(255,255,255,.8)', 1.3)
            + ''.join(box(2 + 3 * i, 4, 2, 2, 'rgba(255,255,255,.35)') for i in range(3)))


def rows(x, y, w, n, pitch=18, wells=True):
    o = ''
    for i in range(n):
        if i % 2 == 0:
            o += box(x, y + pitch * i, w, pitch, 'rgba(255,255,255,.028)')
        if wells:
            o += well(x + 3, y + 1 + pitch * i, 16)
    return o


def window(w, h, insets=(), ph=None, extra='', handles=True):
    def make():
        o = panel(0, 0, w, ph or h)
        for x, y, iw, ih in insets:
            o += box(x, y, iw, ih, INSET, INSET_EDGE)
        return w, h, o + extra + (corners(w) if handles else '')
    return make


COIN_COLOURS = ('#b9a4f0', '#9fd6e8', '#e7c36a', '#c9ced6', '#c98a5a')


def dot(cx, cy, c):
    return f'<div style="left:{cx - 3}px;top:{cy - 3}px;width:6px;height:6px;border-radius:50%;background:{c}"></div>'


def consignment():
    o = panel(0, 0, 350, 448) + box(4, 20, 342, 365, INSET, INSET_EDGE) + rows(5, 23, 340, 20)
    for cx, c in zip((82, 125, 167, 214, 259), COIN_COLOURS):
        o += dot(cx, 414, c)
    return 350, 448, o + corners(350)


def garden():
    o = panel(0, 0, 375, 417) + box(6, 23, 362, 362, INSET, INSET_EDGE)
    for i in range(1, 18):
        o += box(7 + 20 * i, 24, 1, 360, 'rgba(255,255,255,.05)') + box(7, 24 + 20 * i, 360, 1, 'rgba(255,255,255,.05)')
    return 375, 417, o + corners(375)


def edit_box():
    return 161, 18, box(0, 0, 161, 18, '#0a0b0d', '#30333a')


def trade():
    o = panel(0, 0, 384, 256)
    for x in (9, 206):
        o += box(x, 22, 169, 183, INSET, INSET_EDGE)
    for base in (3, 222):
        for i, c in enumerate(COIN_COLOURS):
            x = base + 32 * i
            o += box(x, 224, 28, 13, INSET, INSET_EDGE) + dot(x + 14, 244, c)
    return 384, 256, o + corners(384)


def coins():
    cs = ('#9fd6e8', '#c9ced6', '#e7c36a', '#c9ced6', '#c98a5a')
    return 50, 10, ''.join(f'<div style="left:{10 * i + 2}px;top:2px;width:6px;height:6px;border-radius:50%;background:{c}"></div>' for i, c in enumerate(cs))


def scrlbtns():
    o = ''
    for i, (d, col) in enumerate((('up', '#fff'), ('up', MUTED), ('down', '#fff'), ('down', MUTED))):
        o += svg(0, 10 * i, 16, 10, chevron(16, 10, d, 3), col, 1.4)
    return 16, 40, o


def listicon1():
    return 10, 20, (box(2, 2, 6, 6, ACCENT) + box(2, 12, 6, 6, 'rgba(255,255,255,.25)'))


BUTTONS = {
    'buttons': [('BUY', 'SELL'), ('TRAIN', 'APPRAISE'), ('JOIN', 'INVITE'), ('DISBAND', '^up'), ('^down', 'MINI'), ('^left', '^right'),
                ('ACCEPT', 'CANCEL'), ('CONC.', 'PET'), ('ATTACK', 'RELEASE'), ('DECLINE', 'OK'), ('LOOKING', 'JOURNAL'),
                ('BONUSES', 'CONTACT'), ('FIND', 'ARM'), ('LOAD', 'AIM'), ('FIRE', 'TRADE'), ('FRIENDS', 'HELP')],
    'buttons2': [('IMBUE', 'KEEPS'), ('TRANSMUTE', 'RELICS'), ('REPAIR', 'TASK'), ('SPELLCRAFT', 'AFK'), ('ALCHEMY', 'ANON.'),
                 ('MESSAGES', 'QUIT'), ('CRAFT', 'KEYBOARD'), ('SALVAGE', 'COMMAND'), ('REPAIR', 'OPTIONS'), ('SPRINT', 'BIND'),
                 ('SIT', 'COMPASS'), ('FOLLOW', 'INFO'), ('STICK', 'GARDEN'), ('FACE', 'STORE'), ('PRAY', 'HOOKPNTS'), ('RELEASE', 'LOCK')],
    'buttons3': [('HOOKPNTS', ''), ('REMOVE', ''), ('ACCESS', ''), ('WITHDRAW', ''), ('DEPOSIT', ''), ('VIEW', ''), ('SET PRICE', ''),
                 ('NEXT', ''), ('PREVIOUS', '')] + [('', '')] * 7,
}


def buttons(name):
    def make():
        o = ''
        for r, pair in enumerate(BUTTONS[name]):
            for c, label in enumerate(pair):
                for hi in (0, 1):
                    x, y = (c * 2 + hi) * 58, r * 16
                    fill, edge, col = BTN['NormalHighlit' if hi else 'Normal']      # the one button of the skin
                    col = '#fff' if hi else 'rgba(255,255,255,.82)'
                    o += box(x + 1, y + 1, 56, 14, fill, edge, 'border-radius:3px;')
                    if label.startswith('^'):
                        o += svg(x, y, 58, 16, chevron(58, 16, label[1:], 3.2), col, 1.5)
                    elif label:
                        o += text(x, y + 1, 58, 15, label, 12, col, 600, '.04em', face='D')
        return 256, 256, o
    return make


FILES = {
    'pperdoll': (pperdoll, 32), 'sacks': (sacks, 24), 'hldbrite': (hldbrite, 32),
    'hbar_horz': (hbar_horz, 32), 'hbar_vert': (hbar_vert, 32), 'hbar_min': (hbar_min, 32),
    'magicsheet': (sheet([('MAGIC', 11, 39)], [(11, 56, 168, 368)]), 32),
    'combatstylesheet': (sheet([('COMBAT', 11, 39)], [(11, 56, 168, 368)]), 32),
    'combstylesheet': (sheet([('COMBAT', 11, 39)], [(11, 56, 168, 368)]), 32),
    'skillsheet': (sheet([('SPECIALIZATIONS', 11, 39), ('PTS', 140, 39), ('ABILITIES', 11, 179)], [(11, 56, 168, 108), (11, 196, 168, 228)]), 32),
    'interact': (window(350, 448, [(10, 21, 325, 394)], 446), 32),
    'npctalk': (window(384, 320, [(10, 22, 357, 265)]), 32),
    'options': (window(384, 420, [(9, 24, 360, 364)]), 32),
    'vault': (window(224, 400, [(6, 21, 211, 365)], extra=rows(7, 23, 209, 20, wells=False)), 32),
    'dialog_sm': (window(256, 96), 32), 'emblempick': (window(219, 288), 32), 'leftbot': (window(128, 96), 32),
    'minipet': (window(128, 128), 32), 'rename': (window(256, 96, handles=False), 32),
    'consignment': (consignment, 32), 'garden': (garden, 32), 'edit_box': (edit_box, 24),
    'trade': (trade, 32), 'coins': (coins, 24), 'scrlbtns': (scrlbtns, 24), 'listicon1': (listicon1, 32),
    'buttons': (buttons('buttons'), 32), 'buttons2': (buttons('buttons2'), 32), 'buttons3': (buttons('buttons3'), 32),
}


def build(out_dir, work_dir, write_bmp, write_bmp24, write_png=None, only=None):
    made = []
    for name, (fn, depth) in FILES.items():
        if only and name not in only:
            continue
        w, h, body = fn()
        html = (f'<!doctype html><html><head><meta charset="utf-8"><style>{faces()}'
                'html,body{margin:0;background:transparent}div,svg{position:absolute;box-sizing:border-box}'
                f'</style></head><body style="width:{w}px;height:{h}px;position:relative;overflow:hidden">{body}</body></html>')
        path = os.path.join(work_dir, f'legacy_{name}.html')
        open(path, 'w').write(html)
        img = chrome.render(path, max(w, 100), max(h, 100)).crop(0, 0, w, h)
        (write_bmp if depth == 32 else write_bmp24)(os.path.join(out_dir, name + '.bmp'), img)
        if write_png:
            write_png(os.path.join(work_dir, f'legacy_{name}.png'), img)
        made.append(name)
    return made
