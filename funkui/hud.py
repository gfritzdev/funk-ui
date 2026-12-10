"""The Funk HUD: vitals, target, healer group grid, progress segments and the Funk menu.

These windows are authored here instead of being reskinned stock windows. They
use only control types, tags and data adapters that existing interface files
already exercise in this client. Their art lives on separate texture pages.

Value-driven art uses "status icons": an image with N stacked frames, where the
client shows frame floor(value / 100 * N) (capped at N - 1). A 0-100 health
value therefore picks one of N pre-drawn frames, which is how bars change
colour here; small enumerations (attack mode, group status) use 106 frames so
that the frame index equals the value.
"""
import os
import xml.etree.ElementTree as ET

from . import chrome, fonts
from .atlas import HEAD, INTER, SPECTRUM, Block, box, faces, iris, retarget

# ---- palette ----
INK = '#0d0b14'
TEXT = (244, 241, 234, 255)
MUTED = (244, 241, 234, 168)
GOLD, CORAL, GREEN, VIOLET, CYAN, TEAL = '#ffc83d', '#ff5d5d', '#3ddc84', '#b07cff', '#3fc8ff', '#2fd6b5'
# resources keep the game's own colours: health red, endurance green, power yellow.  Every fill is one flat colour:
# the middle of each triple (the outer two are a lighter and a darker step, kept for accents)
HP, END, POW = ('#ff7566', '#ee3a34', '#a51d24'), ('#7be895', '#2fc85c', '#1c8440'), ('#ffe680', '#f8c81c', '#bd8c00')
THP = ('#e0575c', '#b3272c', '#7d1519')                      # the target's health: a deeper red, so a name in any con colour reads on it
RP, XP, CL = ('#ffb970', '#ff8a1f', '#c25f00'), ('#cfa8ff', '#a45cff', '#6e33c9'), ('#7ff0d6', '#2fd6b5', '#17907a')   # realm orange, experience purple
TRACK = 'rgba(9,9,14,.66)'
PLATE = 'rgba(11,10,17,.74)'                                 # the one glass every panel of the cluster is cut from: they tile into one block
OUTLINE = 'rgba(0,0,0,.82)'
T_RP = (217, 194, 255, 255)
LEAN = 0                                                     # bars are plain rectangles (a value such as 1/3 leans every bar right)
ROUND = 2                                                    # corner radius of an upright bar
INSET = 2 if LEAN else 1                                     # gap between a bar's outline and its fill

# ---- fonts: name -> face, px, cell height, baseline row, tracking, upper-case-only ----
RING = ([[dx, dy, 'rgba(0,0,0,.85)'] for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))]
        + [[dx, dy, 'rgba(0,0,0,.45)'] for dx in (-1, 1) for dy in (-1, 1)] + [[0, 2, 'rgba(0,0,0,.6)']])
FONTS = {   # tracking is net of the 2px every cell gains for the outline
    'funk_d15': ('din', 15, 21, 14, -1.2, False),
    'funk_d15u': ('din', 15, 21, 14, -1.1, True),
    'funk_d15t': ('din', 15, 21, 14, -1.2, False),
    'funk_d19': ('din', 19, 26, 18, -2.0, False),
    'funk_d19u': ('din', 19, 26, 18, -1.2, True),
    'funk_d26': ('din', 26, 34, 25, -2.0, False),
    'funk_m16': ('inter', 16, 24, 16, -1.5, False),
    'funk_m20': ('inter', 20, 29, 20, -1.5, False),
}
# figures in fixed cells with air before each: a number set flush right then has room, in a known place, for a
# decimal point the client cannot write itself (see Hud.exp)
DIGIT_W, DIGIT_LEAD = 7, 3                 # the widest figures (0 and 4) are 8 and take one pixel of the air
DIGITS = {'funk_d15t': {'w': DIGIT_W, 'lead': DIGIT_LEAD}}
CON_W, CON_H = (16 if LEAN else 6), (26 if LEAN else 36)                                        # the con-colour slab at the head of the target bar


def font_specs():
    specs = [({'name': n, 'px': px, 'cell_h': ch, 'baseline': bl, 'size': 512, 'track': tr, 'pad': 2, 'ox': 1, 'gap': 3,
               'shadow': RING, 'upper': up, 'weight': '600' if face == 'inter' else 'normal', 'digits': DIGITS.get(n)}, face)
             for n, (face, px, ch, bl, tr, up) in FONTS.items()]
    # a "font" whose every glyph is a leaning slab: a label drawn with it takes the label's colour adapter, so the
    # client's own con colour (grey to purple) can tint a piece of art
    specs.append(({'name': 'funk_con', 'px': 12, 'cell_h': CON_H, 'baseline': CON_H - 1, 'size': 512, 'gap': 3,
                   'slab': {'w': CON_W, 'h': CON_H, 'lean': round(CON_H * LEAN)}}, 'din'))
    # chat tabs: the client makes a tab about 7.7px wide per letter of its name whatever the font, and centres the
    # label in it, so the lettering has to be small and flat (no outline) to leave air between tabs
    specs.append(({'name': 'funk_tab', 'px': 14, 'cell_h': 18, 'baseline': 13, 'size': 256, 'track': -0.4, 'upper': True}, 'din'))
    return specs


PAD = 3


class Page:
    def __init__(self, name, file, w, h):
        self.name, self.file, self.w, self.h = name, file, w, h
        self.blocks = []
        self.fixed = False

    def pack(self):
        if self.fixed:
            return
        x = y = PAD
        shelf = 0
        for b in sorted(self.blocks, key=lambda b: (-b.h, -b.w, b.name)):
            if x + b.w + PAD > self.w:
                x, y, shelf = PAD, y + shelf + PAD, 0
            if y + b.h + PAD > self.h:
                raise RuntimeError(f'page {self.name} is full')
            b.x, b.y = x, y
            x += b.w + PAD
            shelf = max(shelf, b.h)

    def render(self, work_dir):
        body = ''.join(b.painter(b) for b in self.blocks)
        html = ('<!doctype html><html><head><meta charset="utf-8"><style>'
                f'{faces()}'
                'html,body{margin:0;background:transparent}div,svg{position:absolute;box-sizing:border-box}'
                f'</style></head><body style="width:{self.w}px;height:{self.h}px;position:relative;overflow:hidden">{body}</body></html>')
        path = os.path.join(work_dir, f'page_{self.name}.html')
        open(path, 'w').write(html)
        return chrome.render(path, self.w, self.h)


def el(parent, tag, text=None):
    e = ET.SubElement(parent, tag)
    if text is not None:
        e.text = str(text)
    return e


def xy(parent, tag, x, y):
    e = el(parent, tag)
    el(e, 'X', x)
    el(e, 'Y', y)
    return e


def colour(parent, rgba, tag='Color'):
    c = el(parent, tag)
    for k, v in zip('RGBA', rgba):
        el(c, k, v)


def div(x, y, w, h, style):
    return f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}"></div>'


def lean(h):
    return round(h * LEAN)


def poly(x, y, w, h, style, s=None, r=ROUND):
    """The bar shape: a rounded rectangle, or a parallelogram leaning right when LEAN is set (w is the bounding width)."""
    s = max(0, lean(h) if s is None else s) if LEAN else 0
    shape = f'clip-path:polygon({s}px 0,100% 0,calc(100% - {s}px) 100%,0 100%)' if s else f'border-radius:{r}px'
    return f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{shape};{style}"></div>'


def bands(cols):
    """Flat colours side by side, hard-edged, as a CSS background (the Funk stripe)."""
    n = len(cols)
    return 'linear-gradient(to right,' + ','.join(f'{c} {100 * i / n:.2f}% {100 * (i + 1) / n:.2f}%' for i, c in enumerate(cols)) + ')'


def grad(col):
    hi, body, shade = col
    return f'background:{body}'


def fill_art(x, y, w, h, col, square=False):
    """A bar fill, inset so the track's outline stays visible around it.  `square` for a fill the client tiles."""
    if LEAN:
        return poly(x + 3, y + 2, w - 6, h - 4, grad(col), lean(h) - 1)
    return poly(x + 1, y + 1, w - 2, h - 2, grad(col), r=0 if square else max(0, ROUND - 1))


def ring(x, y, w, h, col=None, s=None):
    """A 1px outline of the bar shape: dark unless a colour is given."""
    s = max(0, lean(h) if s is None else s) if LEAN else 0
    col = col or OUTLINE
    if s:
        shape = f'<polygon points="{s + .5},.5 {w - .5},.5 {w - s - .5},{h - .5} .5,{h - .5}" fill="none" stroke="{col}" stroke-width="1"/>'
    else:
        shape = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{ROUND}" fill="none" stroke="{col}" stroke-width="1"/>'
    return f'<svg style="left:{x}px;top:{y}px" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{shape}</svg>'


def track_art(x, y, w, h, track=TRACK):
    return poly(x, y, w, h, f'background:{track}') + ring(x, y, w, h)


def label_art(x, y, w, h, s, size, col, extra=''):
    return (f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;display:flex;align-items:center;justify-content:center;'
            f'font:{size}px D;letter-spacing:.03em;color:{col};white-space:nowrap;{extra}">{s}</div>')


# health colour bands for the group grid: (upper bound of health %, fill)
BANDS = [(30, '#f23a30'), (50, '#f47a2e'), (70, '#f2b227'), (90, '#a9cc3a'), (97, '#3fc468'), (101, '#2a9654')]
COLUMN = 375                                                 # the client's own quickbar picture (oldstyle/hbar_horz.bmp): the centre column is cut to it
PAD = 4                                                      # a bar stands this far inside the column's plate
ROW_H = 24                                                   # the row under endurance and power: realm bar and connection lights
FOOT = 8                                                     # the client keeps 8px under a quickbar's picture on screen: the column's foot fills it
CHAT_TAB_H = 18                                              # chat tabs, and the header strip they sit on: the stock height, the only part of a tab the client takes clicks on
ROW_Y = 3                                                    # where the bar and the lights sit in that row
GAP = 2                                                      # between the column and a pane
BAR_W, HP_H, SUB_H, FLOAT_H = COLUMN - 2 * PAD, 38, 24, 16
REP = 24                                                     # the tiled middle of a capped bar


def tone(hexcol):
    """(highlight, body, shade) for a flat colour."""
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    mix = lambda t, k: '#%02x%02x%02x' % tuple(round(c + (t - c) * k) for c in (r, g, b))
    return mix(255, .34), hexcol, mix(0, .30)


GRP_FRAMES, GRP_W, GRP_H, GRP_M = 28, 298, 33, 3             # frames, bar size, glow margin: two cells across are as wide as a side pane (600)
GRP_PITCH, GRP_ROW = GRP_W + 4, GRP_H + 11                   # one member's cell: bar, power and endurance strips, no gap under them                           # one member's cell
GRP_STRIP = GRP_W - round(GRP_H * LEAN)                                              # the slab's bottom edge: power and endurance strips sit under it
STAT_ROW = 18
STATS_SIZE = (COLUMN, 4 * STAT_ROW + 8)                      # the mini stats block: five columns of four, a piece of the centre column under the vitals
STATUS = {1: ('MEZ', VIOLET), 2: ('DIS', '#c9a15a'), 3: ('PSN', '#5fd35f'), 4: ('NS', '#8fb4d9')}   # frame = group_status value
MAP_SIZE, MAP_ARROW, MAP_BADGE, MAP_STRIP = 270, 26, 22, 24   # the map window (a square), your arrow, a member's badge, the strip on top
MAP_ZONE = (168, 20)                                         # the zone picker's label on that strip
ENUM_FRAMES = 106                                            # frame index == value for small integers

MENU = [  # one row of pads each: colour, [(label, event)].  Only switches for things that sit on the screen.
    (GOLD, [('SUMMARY', 'ToggleNewSummary'), ('TARGET', 'ToggleFloatTarget'), ('GROUP', 'ToggleMiniGroup'), ('STATS', 'ToggleCustom3')]),
    (VIOLET, [('XP', 'ToggleFloatLevelXP'), ('RP', 'ToggleFloatRealmXP'), ('QUESTS', 'ToggleJournal'), ('PING', 'TogglePerformanceMeter')]),
    (CYAN, [('COMPASS', 'ToggleCompass'), ('MAP', 'ToggleMap'), ('BUFFS', 'ToggleGroupBuffs'), ('CONC', 'ToggleConcentration')]),
    (GREEN, [('PET', 'ToggleMiniPet'), ('QUIVER', 'ToggleQuiver'), ('BUDDIES', 'ToggleMiniFriends'), ('BAR', 'ToggleMenuBar')]),
]
PAD_W, PAD_H, PAD_PITCH, PAD_ROW = 62, 26, 66, 30
TILE_HEAD = 10                                               # the hairline and breathing room above the pads
TILE_W, TILE_H = 4 * PAD_PITCH - (PAD_PITCH - PAD_W), TILE_HEAD + len(MENU) * PAD_ROW - (PAD_ROW - PAD_H)
MENU_MX, MENU_TOP, MENU_HEAD, CLOSE = 16, 12, 48, 24        # side margin, top margin, the wordmark's strip, the close button
MENU_W, MENU_H = 2 * MENU_MX + TILE_W, MENU_TOP + MENU_HEAD + TILE_H + 14        # one card: wordmark and close on top, the switches under them
PET_H, PET_HANG, PET_ROW = 80, 20, 24                        # the pet bar: its window, the strip its effects hang in, one row
PET_CELL, PET_PITCH = 50, 51                                 # every control on it is one cell of the same grid
PET_STANCE = [('funk_pet_aggro', 'AGGRO', CORAL), ('funk_pet_defend', 'DEFEND', GOLD), ('funk_pet_passive', 'PASSIVE', CYAN)]
PET_MOVE = [('funk_pet_follow', 'FOLLOW', VIOLET), ('funk_pet_stay', 'STAY', VIOLET), ('funk_pet_goto', 'GO TO', VIOLET),
            ('funk_pet_here', 'HERE', VIOLET)]
PET_ORDERS = [('funk_pet_attack', 'ATTACK', CORAL, '#ff8f8f'), ('funk_pet_release', 'RELEASE', '#e9e5dc', None)]
TIMER = (COLUMN, 24)                                         # the countdown: a row of the centre column, the realm row's size
QUIVER_SLOT = (40, 54)                                        # a 32px arrow icon with its count under it
LED = 8                                                      # the connection / frame-rate lights
LED_W = 3 * (LED + 6) + 6                                     # the pill that holds the three lights
FLOAT_W = COLUMN - LED_W - 2 * PAD - 2                                # a floating bar and the lights share one row of the column


def cell_art(state, x, y, w, h, label, col, ends=(False, False), ink=None):
    """One cell of a joined strip: flat, square where it meets a neighbour, round at the strip's ends.  Lit, it is
    simply filled with its colour."""
    fill, text, edge = 'rgba(255,255,255,.065)', ink or 'rgba(233,229,220,.7)', ''
    if state == 'NormalHighlit':
        fill, text = 'rgba(255,255,255,.15)', '#ffffff'
    elif state in ('On', 'Pressed'):
        fill, text = col, INK
    elif state == 'OnHighlit':
        fill, text, edge = col, INK, 'box-shadow:inset 0 0 0 1px rgba(255,255,255,.75);'
    l, r = (5 if ends[0] else 0), (5 if ends[1] else 0)
    return (div(x, y, w, h, f'background:{fill};border-radius:{l}px {r}px {r}px {l}px;{edge}')
            + label_art(x, y, w, h, label, 12, text, 'letter-spacing:.02em;'))


def pad_art(state, x, y, w, label, col):
    """A console pad with its label: resting, hovered, pressed; "On" and "OnHighlit" are a switch that is lit."""
    face = '#1d1a28'
    led_w, text, shift, glow = 24, '#e9e5dc', 0, ''
    if state == 'NormalHighlit':
        face = f'linear-gradient({col}47,{col}47),#1d1a28'      # one flat tint of the pad's colour over its face
        led_w, text, glow = w - 14, '#ffffff', f'box-shadow:0 0 0 1px {col};'
    elif state == 'Pressed':
        face, text, shift, led_w = col, '#0d0b14', 1, 0
    elif state in ('On', 'OnHighlit'):
        face, text, led_w = col, '#0d0b14', 0
        glow = 'box-shadow:0 0 0 1px #ffffff;' if state == 'OnHighlit' else ''
    o = div(x + 1, y + 1 + shift, w - 2, PAD_H - 2 - shift,
            f'background:{face};border-radius:6px;' + (glow or 'box-shadow:inset 0 0 0 1px rgba(255,255,255,.08);'))
    if led_w:
        o += div(x + (w - led_w) // 2, y + 1 + shift, led_w, 2, f'background:{col};border-radius:0 0 2px 2px')
    return o + label_art(x, y + shift + 1, w, PAD_H, label, 13, text, 'letter-spacing:.02em;')


class Hud:
    def __init__(self, font_dir):
        self.font_dir = font_dir
        self.templates = ET.Element('Root_Element', {'ID': 'DAOCUi'})
        self.pages = {
            'bars': Page('funk_hud', 'hud.tga', 1024, 1024),
            'hp': Page('funk_hp', 'hp.tga', 512, 2048),     # the group's health frames stack in one column
            'menu': Page('funk_menu', 'menu.tga', 1024, 1024),
            'nav': Page('funk_nav', 'nav.tga', 2048, 2048),
            'map': Page('funk_map', 'map.tga', 256, 64),        # map markers: your arrow and the group's numbered badges
        }
        self._m = {}
        self._art()
        self._map_art()

    # ------------------------------------------------------------ text metrics
    def metrics(self, font):
        if font not in self._m:
            img, cells = fonts.read_layout(f'{self.font_dir}/{font}.tga')
            m = fonts.metrics(f'{self.font_dir}/{font}.tga')
            self._m[font] = {'cells': cells, 'cap_top': m['cap_top'], 'baseline': m['baseline'], 'cell_h': FONTS[font][2]}
        return self._m[font]

    def width(self, font, s):
        cells = self.metrics(font)['cells']
        if FONTS[font][5]:
            s = s.upper()
        return sum(cells[ord(ch) - 33][2] if 33 <= ord(ch) <= 255 else 5 for ch in s)

    def top_for_box(self, font, y, h):
        """Label y that centres the font's capitals in a box."""
        m = self.metrics(font)
        cap_h = m['baseline'] - m['cap_top'] + 1
        return y + (h - cap_h) // 2 - m['cap_top']

    def top_for_baseline(self, font, base_y):
        return base_y - self.metrics(font)['baseline']

    # ------------------------------------------------------------ art templates
    def _block(self, page, b, painter):
        b.painter = painter
        self.pages[page].blocks.append(b)
        return b

    def strip(self, page, name, w, h, painter):
        """A bar image of exact width (drawn once, never tiled)."""
        t = el(self.templates, 'HorizontalResizeImageTemplate')
        el(t, 'Name', name)
        el(t, 'Height', h)
        el(t, 'LeftWidth', 0)
        el(t, 'RepeatWidth', w)
        el(t, 'RightWidth', 0)
        tex = el(t, 'Texture')
        tn = el(tex, 'TextureName', '')
        nodes = [xy(tex, p, 0, 0) for p in ('Left', 'Repeat', 'Right')]
        self._block(page, Block(name, 'HorizontalResizeImage', 'h3', [('Left', 0, 0, 0, h, nodes[0]), ('Repeat', 0, 0, w, h, nodes[1]),
                                                                      ('Right', 0, 0, 0, h, nodes[2])], [tn]), painter)

    def status_bar(self, name, w, h, fill, track, page='bars'):
        self.strip(page, name + '_full', w, h, fill)
        self.strip(page, name + '_back', w, h, track)
        t = el(self.templates, 'StatusBarTemplate')
        el(t, 'Name', name)
        el(t, 'ForegroundHResizeTemplate', name + '_full')
        el(t, 'BackgroundHResizeTemplate', name + '_back')
        el(t, 'Height', h)
        xy(t, 'ForegroundOffset', 0, 0)

    def capped(self, page, name, h, painter, cap=None):
        """A three-piece bar image: end caps and a tiled middle, so it can be drawn at any width."""
        cap = lean(h) + 4 if cap is None else cap
        t = el(self.templates, 'HorizontalResizeImageTemplate')
        el(t, 'Name', name)
        el(t, 'Height', h)
        el(t, 'LeftWidth', cap)
        el(t, 'RepeatWidth', REP)
        el(t, 'RightWidth', cap)
        tex = el(t, 'Texture')
        tn = el(tex, 'TextureName', '')
        nodes = [xy(tex, p, 0, 0) for p in ('Left', 'Repeat', 'Right')]
        self._block(page, Block(name, 'HorizontalResizeImage', 'h3', [('Left', 0, 0, cap, h, nodes[0]), ('Repeat', cap, 0, REP, h, nodes[1]),
                                                                      ('Right', cap + REP, 0, cap, h, nodes[2])], [tn]), painter)

    def lean_bar(self, name, h, col, track=TRACK):
        # The client draws a fill's end caps even at 0%, so anything coloured in them is a sliver of health on a
        # dead target.  An upright fill's caps are therefore only its 1px clear inset, and its colour all tiled middle.
        self.capped('bars', name + '_full', h, lambda b: fill_art(b.x, b.y, b.w, h, col, square=not LEAN), cap=None if LEAN else 1)
        self.capped('bars', name + '_back', h, lambda b: track_art(b.x, b.y, b.w, h, track))
        t = el(self.templates, 'StatusBarTemplate')
        el(t, 'Name', name)
        el(t, 'ForegroundHResizeTemplate', name + '_full')
        el(t, 'BackgroundHResizeTemplate', name + '_back')
        el(t, 'Height', h)
        xy(t, 'ForegroundOffset', 0, 0)

    def frames(self, page, name, w, h, levels, painter, drawn=None):
        """A status icon: `levels` frames stacked vertically; painter(k, x, y) draws frame k."""
        drawn = drawn or levels
        t = el(self.templates, 'StatusIconTemplate')
        el(t, 'Name', name)
        tn = el(t, 'TextureName', '')
        start = xy(t, 'TextureStart', 0, 0)
        el(t, 'Width', w)
        el(t, 'Height', h)
        el(t, 'MaxLevels', levels)
        el(t, 'Horizontal', 'false')
        pieces = [(f'Level{k}', 0, h * k, w, h, start if k == 0 else None) for k in range(drawn)]
        return self._block(page, Block(name, 'StatusIcon', 'levels', pieces, [tn]),
                           lambda b: ''.join(
                               f'<div style="left:{b.x}px;top:{b.y + h * k}px;width:{w}px;height:{h}px;overflow:hidden">'
                               f'{painter(k, 0, 0)}</div>' for k in range(drawn)))

    def image(self, page, name, w, h, painter):
        t = el(self.templates, 'ImageAreaTemplate')
        el(t, 'Name', name)
        tn = el(t, 'TextureName', '')
        xy(t, 'Size', w, h)
        tl = xy(t, 'TopLeft', 0, 0)
        self._block(page, Block(name, 'ImageArea', 'image', [('Image', 0, 0, w, h, tl)], [tn]), lambda b: painter(b.x, b.y))

    def button(self, page, name, w, h, painter):
        """An image button with its label baked in; painter(state, x, y)."""
        t = el(self.templates, 'ButtonTemplate')
        el(t, 'Name', name)
        xy(t, 'Size', w, h)
        f = el(t, 'Font')
        el(f, 'Name', 'none')
        for k in ('ColorNormal', 'ColorPressed', 'ColorHighlit', 'ColorDisabled'):
            colour(f, (255, 255, 255, 255), k)
        tex = el(t, 'Texture')
        tn = el(tex, 'TextureName', '')
        states = ('Normal', 'Pressed', 'NormalHighlit', 'PressedHighlit', 'Disabled')
        art = {'Normal': 0, 'NormalHighlit': 1, 'Pressed': 2, 'PressedHighlit': 2, 'Disabled': 0}
        pieces = [(s, (w + PAD) * art[s], 0, w, h, xy(tex, s, 0, 0)) for s in states]
        self._block(page, Block(name, 'Button', 'states', pieces, [tn]),
                    lambda b: ''.join(painter(s, b.x + (w + PAD) * i, b.y) for i, s in enumerate(('Normal', 'NormalHighlit', 'Pressed'))))

    def switch(self, page, name, w, h, painter):
        """A checkbox drawn as a pad: painter(state, x, y) for Normal, NormalHighlit, On, OnHighlit."""
        t = el(self.templates, 'CheckBoxTemplate')
        el(t, 'Name', name)
        xy(t, 'Size', w, h)
        f = el(t, 'Font')
        el(f, 'Name', 'none')
        for k in ('ColorNormal', 'ColorPressed', 'ColorHighlit', 'ColorDisabled'):
            colour(f, (255, 255, 255, 255), k)
        xy(f, 'TextOffset', 0, 0)
        el(el(f, 'TextAlignment'), 'TopLeft', 'true')
        el(f, 'ChangeFontColor', 'false')
        tex = el(t, 'Texture')
        tn = el(tex, 'TextureName', '')
        art = {'Normal': 0, 'Pressed': 2, 'NormalHighlit': 1, 'PressedHighlit': 3, 'Disabled': 0}      # "pressed" is the client's word for ticked
        pieces = [(k, (w + PAD) * art[k], 0, w, h, xy(tex, k, 0, 0)) for k in ('Normal', 'Pressed', 'NormalHighlit', 'PressedHighlit', 'Disabled')]
        self._block(page, Block(name, 'Button', 'states', pieces, [tn]),
                    lambda b: ''.join(painter(k, b.x + (w + PAD) * i, b.y) for i, k in enumerate(('Normal', 'NormalHighlit', 'On', 'OnHighlit'))))

    def nine(self, page, name, corner, mid, painter):
        t = el(self.templates, 'FullResizeImageTemplate')
        el(t, 'Name', name)
        for k, v in (('TopHeight', corner), ('MiddleHeight', mid), ('BottomHeight', corner), ('LeftWidth', corner), ('MiddleWidth', mid),
                     ('RightWidth', corner)):
            el(t, k, v)
        tex = el(t, 'Texture')
        tn = el(tex, 'TextureName', '')
        offs = (0, corner, corner + mid)
        sizes = (corner, mid, corner)
        pieces = []
        for ri, r in enumerate(('Top', 'Middle', 'Bottom')):
            for ci, c in enumerate(('Left', 'Middle', 'Right')):
                pieces.append((r + c, offs[ci], offs[ri], sizes[ci], sizes[ri], xy(tex, r + c, 0, 0)))
        self._block(page, Block(name, 'FullResizeImage', 'nine', pieces, [tn]), lambda b: painter(b.x, b.y, b.w, b.h))

    def _art(self):
        self.lean_bar('funk_hp', HP_H, HP)
        self.lean_bar('funk_thp', HP_H, THP)
        self.lean_bar('funk_end', SUB_H, END)
        self.lean_bar('funk_pow', SUB_H, POW)
        for name, col in (('funk_xp', XP), ('funk_rp', RP), ('funk_cl', CL)):
            self.lean_bar(name, FLOAT_H, col)
        clear = 'background:rgba(0,0,0,0)'      # no track: an empty slot must leave nothing behind
        self.status_bar('funk_grp_pow', GRP_STRIP, 5, lambda b: div(b.x, b.y, GRP_STRIP, 5, f'background:{POW[1]}'), lambda b: div(b.x, b.y, GRP_STRIP, 5, clear))
        self.status_bar('funk_grp_end', GRP_STRIP, 3, lambda b: div(b.x, b.y, GRP_STRIP, 3, f'background:{END[1]}'), lambda b: div(b.x, b.y, GRP_STRIP, 3, clear))

        # low-health warning behind the player's bar: 9 frames over 0-100, the first three red, the fourth amber
        hw, hh = BAR_W + 24, HP_H + 24

        def halo(k, x, y):
            if k > 3:
                return ''
            col = 'rgba(255,58,48,.95)' if k < 3 else 'rgba(245,165,36,.9)'
            return (poly(x + 9, y + 10, BAR_W + 6, HP_H + 4, f'background:{col}', lean(HP_H) + 1) if LEAN else
                    poly(x + 10, y + 10, BAR_W + 4, HP_H + 4, f'background:{col}', r=3))
        self.frames('bars', 'funk_halo', hw, hh, 9, halo)

        # attack marker: frame 0 empty, every other frame the gold line (value may arrive as 1 or as 100)
        self.frames('bars', 'funk_attack', BAR_W, 4, ENUM_FRAMES,
                    lambda k, x, y: poly(x, y, BAR_W - lean(HP_H) + (1 if LEAN else 0), 3, f'background:{GOLD}', 1, r=1) if k else '', drawn=ENUM_FRAMES + 1)

        # heading tape: one finished picture per 3.6 degrees, cut into 20px strips that sit side by side on their own page
        nav = self.pages['nav']
        nav.fixed = True
        for i in range(NAV_H // NAV_STRIP):
            b = self.frames('nav', f'funk_nav{i}', NAV_W, NAV_STRIP, NAV_STEPS,
                            lambda k, x, y, i=i: f'<div style="left:{x}px;top:{y - i * NAV_STRIP}px;width:{NAV_W}px;height:{NAV_H}px">{nav_frame(k)}</div>',
                            drawn=NAV_STEPS + 1)
            b.x, b.y = i * NAV_W, 0
        stripe = bands((GOLD, CORAL, VIOLET, CYAN))
        glass = 'background:rgba(13,11,20,.78)'
        # the clock pod that hangs under the tape, and the same pod standing alone
        self.image('menu', 'funk_nav_pod', POD_W, POD_H, lambda x, y: (
            div(x, y, POD_W, POD_H, f'border-radius:0 0 11px 11px;{glass}')
            + f'<div style="left:{x}px;top:{y}px;width:{POD_W}px;height:{POD_H}px;overflow:hidden">{iris(0, -12, POD_W, POD_H + 12, 11, .7)}</div>'
            + div(x + POD_W // 2 - 30, y + POD_H - 5, 60, 2, f'border-radius:1px;background:{stripe}')))
        self.image('menu', 'funk_clock_pod', POD_W, POD_H, lambda x, y: (
            div(x, y, POD_W, POD_H, f'border-radius:11px;{glass}') + iris(x, y, POD_W, POD_H, 11, .7)
            + div(x + POD_W // 2 - 30, y + POD_H - 5, 60, 2, f'border-radius:1px;background:{stripe}')))

        # group health frames
        fw, fh = GRP_W + 2 * GRP_M, GRP_H + 2 * GRP_M

        def health(k, x, y):
            bx, by = x + GRP_M, y + GRP_M
            if k == 0:
                # Dead.  Empty slots are hidden by the client, so frame 0 only ever shows a dead member.  The client
                # already reds the name ("=Name="); a solid dark slab with a red edge and DEAD where the health number
                # sits (the number is hidden at 0) makes it read at a glance instead of fading into the world.
                return (poly(bx, by, GRP_W, GRP_H, 'background:rgba(22,5,8,.92)') + ring(bx, by, GRP_W, GRP_H, '#e0453a')
                        + label_art(bx + GRP_W - 66, by, 60, GRP_H, 'DEAD', 22, '#ff5a4e', 'letter-spacing:.08em;'))
            mid = (k + 0.5) * 100.0 / GRP_FRAMES
            col = next(c for bound, c in BANDS if mid < bound) if k < GRP_FRAMES - 1 else BANDS[-1][1]
            frac = 1.0 if k == GRP_FRAMES - 1 else min(1.0, (k + 0.5) / GRP_FRAMES)
            w = max(lean(GRP_H) + 12, round(GRP_W * frac))
            critical = mid < 30
            o = ''
            if critical:
                o += (poly(bx - 3, by - 2, GRP_W + 6, GRP_H + 4, 'background:#ff7a6b', lean(GRP_H) + 1) if LEAN else
                      poly(bx - 2, by - 2, GRP_W + 4, GRP_H + 4, 'background:#ff7a6b', r=3))
            o += track_art(bx, by, GRP_W, GRP_H, track='rgba(104,12,14,.92)' if critical else 'rgba(9,9,14,.78)')
            return o + fill_art(bx, by, w, GRP_H, tone(col))
        hp = self.pages['hp']
        hp.fixed = True
        b = self.frames('hp', 'funk_grp_health', fw, fh, GRP_FRAMES, health)
        b.x, b.y = 1, 2

        def chip(k, x, y):
            if k not in STATUS:
                return ''
            s, col = STATUS[k]
            return (poly(x, y, 46, 22, 'background:rgba(0,0,0,.9)', 7, r=4) + poly(x + (2 if LEAN else 1), y + 1, 42 if LEAN else 44, 20, f'background:{col}', 6, r=3)
                    + label_art(x, y + 1, 46, 22, s, 17, '#0d0b14', 'letter-spacing:.05em;'))
        b = self.frames('bars', 'funk_grp_status', 46, 22, ENUM_FRAMES, chip, drawn=8)

        self._menu_art()

    def _map_art(self):
        """Map markers the map window's controls draw: you as a large arrow, and each group member as a badge with their slot number, 1 to 8 in the
        group grid's order (left to right, then down)."""
        a = MAP_ARROW
        # drawn pointing down: the client turns this marker half a turn past your heading (checked in game: running
        # north, an up arrow pointed south), so a down arrow ends up pointing where you face
        arrow = lambda col: f'background:{col};clip-path:polygon(50% 100%,100% 0,50% 28%,0 0)'
        self.image('map', 'funk_map_me', a, a, lambda x, y: div(x, y, a, a, arrow('#0d0b14')) + div(x + 3, y + 3, a - 6, a - 8, arrow('#ffe14d')))
        b = MAP_BADGE
        for i in range(8):
            self.image('map', f'funk_map_grp{i}', b, b, lambda x, y, i=i: (
                div(x, y, b, b, 'border-radius:50%;background:#0d0b14') + div(x + 2, y + 2, b - 4, b - 4, 'border-radius:50%;background:#2fd6b5')
                + label_art(x, y + 1, b, b, str(i + 1), 15, '#0d0b14', 'font-weight:700;')))

    def _menu_art(self):
        self.nine('bars', 'funk_menu_bg', 16, 16, lambda x, y, w, h: div(
            x, y, w, h, 'background:rgba(13,11,20,.95);border-radius:10px') + iris(x, y, w, h, 10, .75))
        # the plate behind the mini stats, and the hairline between attributes and resists
        self.nine('bars', 'funk_stat_bg', 8, 8, lambda x, y, w, h: div(
            x, y, w, h, f'background:{PLATE};border-radius:2px') + iris(x, y, w, h, 2, .62))
        self.image('bars', 'funk_stat_rule', 1, 66, lambda x, y: div(x, y, 1, 66, 'background:rgba(255,255,255,.13)'))
        # the chat windows' own glass: the tabs hang from its top edge, the entry field sits inside its foot.  Nearly
        # the centre column's plate: flat, no edge, so target, vitals and the client's quickbars tile into one panel
        self.nine('bars', 'funk_col_bg', 4, 8, lambda x, y, w, h: div(x, y, w, h, f'background:{PLATE}'))
        # the same glass made solid, for a piece that stands over another piece of the column (the countdown)
        self.nine('bars', 'funk_col_solid', 4, 8, lambda x, y, w, h: div(x, y, w, h, 'background:rgba(11,10,17,.97)'))
        self.nine('bars', 'funk_col_top', 4, 8, lambda x, y, w, h: div(x, y, w, h, f'background:{PLATE}')
                  + div(x, y, w, 1, 'background:rgba(176,124,255,.55)'))
        self.nine('bars', 'funk_col_foot', 3, 2, lambda x, y, w, h: div(x, y, w, h, f'background:{PLATE}')
                  + div(x, y + h - 1, w, 1, 'background:rgba(176,124,255,.55)'))
        # square corners: combat is stacked on chat with their edges shared, and the pair has to read as one window
        self.nine('bars', 'funk_chat_bg', 28, 16, lambda x, y, w, h: (
            f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{PLATE};border-radius:2px;overflow:hidden">'
            + div(0, 0, w, CHAT_TAB_H, 'background:rgba(6,5,10,.62)') + div(0, CHAT_TAB_H, w, 1, 'background:rgba(255,255,255,.10)') + '</div>'
            + iris(x, y, w, h, 2, .62)))
        # performance, connection and frame-rate lights: frame 0 poor, 1 fair, 2 good (the stock icons run red, amber, green)
        self.image('bars', 'funk_led_bg', LED_W, LED + 8, lambda x, y: div(
            x, y, LED_W, LED + 8, f'background:rgba(9,9,14,.62);border-radius:{(LED + 8) // 2}px') + iris(x, y, LED_W, LED + 8, (LED + 8) // 2, .6))
        self.frames('bars', 'funk_led', LED, LED, 3, lambda k, x, y: div(
            x, y, LED, LED, f'border-radius:50%;background:{("#f23a30", "#f2c21a", "#3fd16c")[k]};box-shadow:inset 0 0 0 1px rgba(0,0,0,.45)'))
        def wash(x, y):
            w = MENU_W - 2                              # no colour clouds any more: the card is flat, its top edge carries the six Funk colours
            return div(x + 11, y, w - 22, 3, f'border-radius:0 0 2px 2px;background:{bands(SPECTRUM)}')
        self.image('menu', 'funk_menu_wash', MENU_W - 2, MENU_H - 2, wash)
        self.image('bars', 'funk_menu_tile', TILE_W, TILE_H, lambda x, y: div(x, y + TILE_HEAD - 4, TILE_W, 1, 'background:rgba(255,255,255,.12)'))

        def wordmark(x, y):
            face = 'font:46px D;line-height:46px;white-space:nowrap;letter-spacing:-.02em;transform:skewX(-11deg);transform-origin:left bottom'
            trail = (SPECTRUM[2], SPECTRUM[4])                 # a short echo: one pink step, one cyan
            o = ''.join(f'<div style="left:{x + 6 + 2 * k}px;top:{y + 3 + k}px;{face};color:{c}">FUNK UI</div>'
                        for k, c in reversed(list(enumerate(trail, 1))))
            o += f'<div style="left:{x + 6}px;top:{y + 3}px;{face};color:#14101e;-webkit-text-stroke:2px #14101e">FUNK UI</div>'
            letters = ''.join(f'<span style="color:{c}">{ch}</span>' for ch, c in zip('FUNK UI', (GOLD, '#ff8a3d', CORAL, SPECTRUM[2], None, VIOLET, CYAN)))
            return o + f'<div style="left:{x + 6}px;top:{y + 3}px;{face}">{letters}</div>'    # one flat colour a letter
        self.image('bars', 'funk_menu_wordmark', 190, MENU_HEAD, wordmark)

        def cross(state, x, y):
            hot = state in ('NormalHighlit', 'Pressed')
            ink = '#0d0b14' if state == 'Pressed' else ('#ffffff' if hot else 'rgba(233,229,220,.78)')
            face = CORAL if state == 'Pressed' else (f'{CORAL}44' if hot else 'rgba(255,255,255,.06)')
            edge = f'box-shadow:inset 0 0 0 1px {CORAL};' if hot else 'box-shadow:inset 0 0 0 1px rgba(255,255,255,.10);'
            o = div(x + 1, y + 1, CLOSE - 2, CLOSE - 2, f'background:{face};border-radius:6px;{edge}')
            for turn in (45, -45):
                o += div(x + CLOSE // 2 - 7, y + CLOSE // 2 - 1, 14, 2, f'background:{ink};border-radius:1px;transform:rotate({turn}deg)')
            return o
        self.button('menu', 'funk_pad_close', CLOSE, CLOSE, cross)

        pad = pad_art

        self.lean_bar('funk_timer', TIMER[1] - 2 * ROW_Y, tone(TEAL))     # crafting, salvage, repair: any countdown the server opens
        self.lean_bar('funk_conc', 12, tone(VIOLET))
        # the map strip's zone picker: the zone's name as plain text on the strip, a teal underline when pointed at
        zw, zh = MAP_ZONE

        def zone_art(k, x, y):
            if k == 'Normal':
                return ''
            return div(x + 2, y + zh - 2, zw - 4, 1, f'background:{"rgba(47,214,181,.55)" if k == "NormalHighlit" else "#2fd6b5"}')
        self.button('menu', 'funk_map_zone', zw, zh, zone_art)
        zone = [t for t in self.templates if t.findtext('Name') == 'funk_map_zone'][0]
        f = zone.find('Font')
        f.find('Name').text = 'arial11'
        for key, rgba in (('ColorNormal', (244, 241, 234, 255)), ('ColorPressed', (47, 214, 181, 255)),
                          ('ColorHighlit', (255, 255, 255, 255)), ('ColorDisabled', (128, 128, 128, 255))):
            for ch, v in zip('RGBA', rgba):
                f.find(f'{key}/{ch}').text = str(v)
        combo = el(self.templates, 'ComboBoxTemplate')
        el(combo, 'Name', 'funk_map_combo')
        xy(combo, 'Menuoffset', 0, 0)
        el(combo, 'DownButtonTemplate', 'button_down')
        el(combo, 'LabelButtonTemplate', 'funk_map_zone')
        el(combo, 'MenuTemplate', 'generic_menu')
        # the pet widget: stance and movement switches, two commands
        self.lean_bar('funk_pet', PET_ROW, HP)
        for group in (PET_STANCE, PET_MOVE):
            for i, (name, label, col) in enumerate(group):
                ends = (i == 0, i == len(group) - 1)
                self.switch('menu', name, PET_CELL, PET_ROW,
                            lambda k, x, y, label=label, col=col, ends=ends: cell_art(k, x, y, PET_CELL, PET_ROW, label, col, ends))
        for i, (name, label, col, ink) in enumerate(PET_ORDERS):
            self.button('menu', name, PET_CELL, PET_ROW, lambda k, x, y, label=label, col=col, ink=ink, ends=(i == 0, i == 1): cell_art(
                k, x, y, PET_CELL, PET_ROW, label, col, ends, ink))
        # the quiver: a well per slot, and the frame the client moves onto the slot in use
        self.image('bars', 'funk_quiver_well', QUIVER_SLOT[0], QUIVER_SLOT[1], lambda x, y: div(
            x, y, QUIVER_SLOT[0], QUIVER_SLOT[1], 'background:rgba(255,255,255,.045);border-radius:4px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.09)'))
        self.nine('bars', 'funk_select', 6, 8, lambda x, y, w, h: div(
            x, y, w, h, f'background:{GOLD}26;border-radius:4px;box-shadow:inset 0 0 0 1px {GOLD}'))

        self.pads = []                      # (template, event, bank, index, width)
        for bi, (col, items) in enumerate(MENU):
            for ii, (label, event) in enumerate(items):
                name = f'funk_pad_{bi}_{ii}'
                self.button('menu', name, PAD_W, PAD_H, lambda s, x, y, label=label, c=col: pad(s, x, y, PAD_W, label, c))
                self.pads.append((name, event, bi, ii, PAD_W))

    # ------------------------------------------------------------ build pages
    def build_pages(self, out_dir, work_dir, write_tga, write_png):
        for p in self.pages.values():
            p.pack()
            retarget(p.blocks, p.name)
            img = p.render(work_dir)
            write_tga(os.path.join(out_dir, p.file), img)
            write_png(os.path.join(work_dir, f'page_{p.name}.png'), img)
        return [(p.name, f'custom/funk/{p.file}') for p in self.pages.values()]

    # ------------------------------------------------------------ controls
    def window(self, name, window_id, w, h, chrome_buttons=False):
        root = ET.Element('Root_Element', {'ID': 'DAOCUi'})
        win = el(root, 'WindowTemplate')
        el(win, 'Name', name)
        el(win, 'WindowId', window_id)
        el(win, 'CloseButton', 'true' if chrome_buttons else 'false')
        el(win, 'MoveButton', 'true' if chrome_buttons else 'false')
        for k in ('TopRightResizeButton', 'BottomRightResizeButton', 'BottomLeftResizeButton'):
            el(win, k, 'false')
        for k, v in (('ResizeButtonOffsetX', 0), ('ResizeButtonOffsetY', 0), ('TitleWidth', w if chrome_buttons else 0),
                     ('TitleHeight', 18 if chrome_buttons else 0), ('Width', w), ('Height', h), ('ResizeableWidth', 0),
                     ('ResizeableHeight', 0), ('ResizeableTwoWayWidth', 0), ('ResizeableTwoWayHeight', 0), ('MinWidth', 0), ('MinHeight', 0)):
            el(win, k, v)
        el(win, 'ContextTemplateName', '')
        return root, win

    def plate(self, win, x, y, w, h, template='funk_col_bg'):
        d = el(win, 'FullResizeImageDef')
        el(d, 'ControlId', '')
        xy(d, 'Position', x, y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'TemplateName', template)
        el(d, 'Width', w)
        el(d, 'Height', h)

    def bar(self, win, x, y, w, template, adapter):
        d = el(win, 'StatusBarDef')
        el(d, 'ControlId', '')
        xy(d, 'Position', x, y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'TemplateName', template)
        el(d, 'AdapterName', adapter)
        el(d, 'Width', w)

    def icon(self, win, x, y, template, adapter):
        d = el(win, 'StatusIconDef')
        el(d, 'ControlId', '')
        xy(d, 'Position', x, y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'TemplateName', template)
        el(d, 'AdapterName', adapter)

    def picture(self, win, x, y, template):
        d = el(win, 'ImageAreaDef')
        el(d, 'TemplateName', template)
        xy(d, 'Position', x, y)

    def label(self, win, x, y, w, font, rgba=TEXT, data='', adapter=None, colour_adapter=None, centred=False, control_id='', chars=32):
        d = el(win, 'LabelDef')
        el(d, 'ControlId', control_id)
        xy(d, 'Position', x, y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        colour(d, rgba)
        el(d, 'FontName', font)
        el(d, 'Width', w)
        el(d, 'Height', FONTS[font][2] if font in FONTS else CON_H)
        if colour_adapter:
            el(d, 'ColorAdapter', colour_adapter)
        el(d, 'MaxCharacters', chars)
        if adapter:
            el(d, 'Adapter', adapter)
        el(d, 'Data', data)
        el(d, 'EndAligned', 'false')
        el(d, 'TextCentered', 'true' if centred else 'false')

    def scalar(self, win, x, y, w, font, adapter, rgba=TEXT, centred=False, hide_zero=False, hide_neg=False, colour_adapter='', end=False):
        d = el(win, 'ScalarLabelDef')
        el(d, 'ControlId', '')
        xy(d, 'Position', x, y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'FontName', font)
        el(d, 'Adapter', adapter)
        el(d, 'ColorAdapter', colour_adapter)
        el(d, 'Width', w)
        el(d, 'Height', FONTS[font][2] if font in FONTS else CON_H)
        el(d, 'MaxCharacters', 999)
        colour(d, rgba)
        el(d, 'Data', '')
        el(d, 'EndAligned', 'true' if end else 'false')
        el(d, 'TextCentered', 'true' if centred else 'false')
        el(d, 'DontDrawWhenZero', 'true' if hide_zero else 'false')
        if hide_zero or hide_neg:
            el(d, 'DontDrawWhenNegOne', 'true')

    def static(self, win, x, base_y, font, s, rgba=MUTED):
        """A fixed caption sitting on a baseline; returns its width."""
        w = self.width(font, s) + 2
        self.label(win, x, self.top_for_baseline(font, base_y), w, font, rgba, s)
        return w

    # ------------------------------------------------------------ windows
    def vitals(self):
        """Health over endurance and power: one leaning stack, each row a little further left than the one above."""
        X0, hy, sy = 12, 12, 12 + HP_H + 4
        hx = X0 + round((sy + SUB_H - (hy + HP_H)) * LEAN)              # the health bar's foot sits on the same slope
        root, win = self.window('new_summary_window', 'new_summary', hx + BAR_W + 12, sy + SUB_H + PAD)
        d15, d19, d26 = 'funk_d15', 'funk_d19', 'funk_d26'
        self.plate(win, X0 - PAD, hy, COLUMN, sy + SUB_H + PAD - hy)       # from the target's plate above to the quickbar below
        self.icon(win, hx - 12, hy - 12, 'funk_halo', 'summary_player_hits')
        self.bar(win, hx, hy, BAR_W, 'funk_hp', 'summary_player_hits')
        self.scalar(win, hx + lean(HP_H) + 8, self.top_for_box(d26, hy, HP_H), 60, d26, 'summary_player_hits')
        self.scalar(win, hx + BAR_W - lean(HP_H) - 58, self.top_for_box(d19, hy, HP_H), 56, d19, 'stats_hitpoints', (255, 255, 255, 205))
        row = BAR_W - lean(HP_H) + lean(SUB_H)                          # both rows share one right-hand slope
        half = (row + lean(SUB_H) - 4) // 2
        for x, tpl, adapter in ((X0, 'funk_end', 'summary_player_end'), (X0 + row - half, 'funk_pow', 'summary_player_power')):
            self.bar(win, x, sy, half, tpl, adapter)
            self.scalar(win, x + lean(SUB_H) + 6, self.top_for_box(d15, sy, SUB_H), 36, d15, adapter, hide_zero=True)
        return root

    def stats(self):
        """Attributes and resists as one compact block, cut to the centre column and set under the vitals on the
        column's own plate: quiet captions, large values, attributes left of a faint rule and resists right of it."""
        d15, d19 = 'funk_d15', 'funk_d19'
        CAP, VAL = 28, 44                                   # caption cell, value cell: five pairs across the column
        x0 = [8, 80, 156, 228, 300]
        cols = [
            (x0[0], [('STR', 'stats_strength', 0), ('CON', 'stats_constitution', 0), ('DEX', 'stats_dexterity', 0), ('QUI', 'stats_quickness', 0)]),
            (x0[1], [('INT', 'stats_intelligence', 0), ('PIE', 'stats_piety', 0), ('EMP', 'stats_empathy', 0), ('CHA', 'stats_charisma', 0)]),
            (x0[2], [('CRU', 'stats_crush', 1), ('SLA', 'stats_slash', 1), ('THR', 'stats_thrust', 1), ('AF', 'stats_armor_factor', 2)]),
            (x0[3], [('HEA', 'stats_heat', 1), ('COL', 'stats_cold', 1), ('MAT', 'stats_matter', 1), ('HP', 'stats_hitpoints', 2)]),
            (x0[4], [('BOD', 'stats_body', 1), ('SPI', 'stats_spirit', 1), ('ENE', 'stats_energy', 1)]),
        ]
        W, H = STATS_SIZE
        root, win = self.window('custom3_window', 'custom3_window', W, H)
        self.plate(win, 0, 0, W, H)
        self.picture(win, 150, (H - 66) // 2, 'funk_stat_rule')
        for x, rows in cols:
            for r, (caption, adapter, kind) in enumerate(rows):
                base = 4 + STAT_ROW * r + 14
                self.label(win, x, self.top_for_baseline(d15, base), CAP, d15, (244, 241, 234, 150), caption)
                vy = self.top_for_baseline(d15, base)
                if kind == 1:
                    self.label(win, x + CAP, vy, VAL, d15, TEXT, '', adapter, adapter + '_color')
                else:
                    self.scalar(win, x + CAP, vy, VAL, d15, adapter, colour_adapter=adapter + '_color' if kind == 0 else '')
        return root

    def foot(self):
        """The strip under the last action bar.  The quickbar's window is 8px taller than its picture and the client
        will not let it leave the screen, so its picture always ends 8px above the bottom edge; this plate, in the
        custom slot the resists once had, closes the column down to the edge."""
        root, win = self.window('custom4_window', 'custom4_window', COLUMN, FOOT)
        self.plate(win, 0, 0, COLUMN, FOOT, 'funk_col_foot')
        return root

    def pet(self):
        """The pet as one flat bar the width of the centre column, made to stand on top of it.  Everything sits on one
        grid of equal cells: name and health (click to target the pet) with attack and release beside them, and under
        that the three stances and the four movement orders as two joined strips; the order in force is filled in.
        Its effects hang above the plate."""
        m16, d19 = 'funk_m16', 'funk_d19'
        y1 = PET_HANG + PAD
        y2 = y1 + PET_ROW + PAD
        right = PAD + BAR_W                                     # the grid's right edge
        orders_x = right - PET_CELL - PET_PITCH
        life_w = orders_x - PAD - PAD
        root, win = self.window('mini_pet', 'MiniPet', COLUMN, PET_H)
        self.plate(win, 0, PET_HANG, COLUMN, PET_H - PET_HANG, 'funk_col_top')
        self.bar(win, PAD, y1, life_w, 'funk_pet', 'mini_pet_life')
        self.label(win, PAD + 9, self.top_for_box(m16, y1, PET_ROW), life_w - 64, m16, TEXT, '', 'mini_pet_title', chars=24)
        self.scalar(win, PAD + life_w - 48, self.top_for_box(d19, y1, PET_ROW), 42, d19, 'mini_pet_life', centred=True, hide_neg=True)
        d = el(win, 'InvisibleButtonDef')
        el(d, 'Width', life_w)
        el(d, 'Height', PET_ROW)
        el(d, 'ControlId', 1009)
        xy(d, 'Position', PAD, y1)
        el(d, 'OnClickEvent', 'PetTarget')
        for i, (name, cid, event) in enumerate((('funk_pet_attack', 1007, 'PetAttack'), ('funk_pet_release', 1008, 'PetRelease'))):
            d = el(win, 'ButtonDef')
            el(d, 'TemplateName', name)
            el(d, 'ControlId', cid)
            el(d, 'OnClickEvent', event)
            el(d, 'Label', '')
            xy(d, 'Position', orders_x + PET_PITCH * i, y1)
        spots = [(PAD + PET_PITCH * i, 1000 + i, f'mini_pet_combat{i}', PET_STANCE[i][0]) for i in range(3)]
        spots += [(right - PET_CELL - PET_PITCH * (3 - i), 1003 + i, f'mini_pet_movement{i}', PET_MOVE[i][0]) for i in range(4)]
        for x, cid, adapter, name in spots:
            d = el(win, 'CheckBoxDef')
            xy(d, 'Position', x, y2)
            el(d, 'ControlId', cid)
            el(d, 'TemplateName', name)
            el(d, 'AdapterName', adapter)
            el(d, 'Data', '')
            el(d, 'LabelWidth', 0)
        for i in range(6):
            d = el(win, 'IconDef')
            xy(d, 'Position', PAD + 18 * i, 2)
            el(d, 'TemplateName', 'plain_icon_small')
            el(d, 'AdapterName', f'mini_pet_effect{i}')
        return root

    def timer(self):
        """The countdown the server opens for crafting, salvage, repair and timed quest steps (spell casts never use it):
        a row of the centre column, as wide as the column and as tall as the realm row it stands over, just above the
        quickbar, on solid glass so the realm bar under it does not show through; it covers that bar only while
        something is being done.  What is being done is written on the teal bar in the vitals' face.  The bar fills from
        the client's `timer_time`, as in the stock window.  There is no time left to print: `timer_value` (in the
        client, unused by stock files) gives nothing here, and `timer_time` as a number only counts 0, 1, ..."""
        W, H = TIMER
        d15 = 'funk_d15'
        bh = H - 2 * ROW_Y
        root, win = self.window('timer', 'Timer', W, H)
        self.plate(win, 0, 0, W, H, 'funk_col_solid')
        d = el(win, 'StatusBarDef')
        el(d, 'ControlId', 1000)
        xy(d, 'Position', PAD, ROW_Y)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'TemplateName', 'funk_timer')
        el(d, 'AdapterName', 'timer_time')
        el(d, 'Width', BAR_W)
        self.label(win, PAD + 8, self.top_for_box(d15, ROW_Y, bh), BAR_W - 16, d15, TEXT, '', 'timer_text', chars=64)
        return root

    def quiver(self):
        """Four slots side by side: the arrow's icon over its count.  Click the icon to draw from that slot, the
        count to refill it; the gold frame (the client moves it) marks the slot in use."""
        M, (sw, sh), d15 = 8, QUIVER_SLOT, 'funk_d15'
        W, H = 2 * M + 4 * sw + 3 * 4, 2 * M + sh
        root, win = self.window('quiver', 'WindowQuiver', W, H)
        self.plate(win, 0, 0, W, H, 'funk_stat_bg')
        xs = [M + (sw + 4) * i for i in range(4)]
        for x in xs:
            self.picture(win, x, M, 'funk_quiver_well')
        d = el(win, 'FullResizeImageDef')
        el(d, 'ControlId', 5000)
        el(d, 'Height', sh)
        el(d, 'Width', sw)
        xy(d, 'Position', xs[0], M)
        el(d, 'TemplateName', 'funk_select')
        for i, x in enumerate(xs):
            d = el(win, 'IconDef')
            el(d, 'ControlId', 1000 + i)
            xy(d, 'Position', x + (sw - 32) // 2, M + 4)
            el(d, 'TemplateName', 'plain_icon_large')
            el(d, 'AdapterName', f'quiver_icon{i}')
            self.label(win, x, self.top_for_box(d15, M + 38, sh - 38), sw, d15, TEXT, '', f'quiver_count_string{i}', centred=True, chars=6)
            for event, y, h in ((f'QuiverSelect{i}', M, 38), (f'QuiverAdd{i}', M + 38, sh - 38)):
                b = el(win, 'InvisibleButtonDef')
                el(b, 'OnClickEvent', event)
                el(b, 'Width', sw)
                el(b, 'Height', h)
                xy(b, 'Position', x, y)
        return root

    def spare(self, name):
        """An empty stand-in for a custom slot this skin no longer uses, so an old "open" flag shows nothing."""
        return self.window(name, name, 2, 2)[0]

    def target(self):
        """The target's health with its name on the bar: a con-colour slab, the name on a dark plate, the percentage."""
        root, win = self.window('float_target_window', 'float_target', COLUMN, HP_H + 8)
        m20, d26 = 'funk_m20', 'funk_d26'
        X, Y = PAD, 2                                # the column's top piece: its plate carries the top hairline
        self.plate(win, 0, 0, COLUMN, HP_H + 8, 'funk_col_top')
        self.bar(win, X, Y, BAR_W, 'funk_thp', 'summary_target_hits')
        self.label(win, X + (3 if LEAN else 1), Y + INSET, CON_W + 2, 'funk_con', (190, 190, 196, 255), 'A', colour_adapter='summary_target_color', chars=1)
        self.label(win, X + CON_W + 10, self.top_for_box(m20, Y, HP_H), BAR_W - CON_W - 10 - 62, m20, TEXT, '', 'summary_target', 'summary_target_color', chars=30)
        self.scalar(win, X + BAR_W - lean(HP_H) - 56, self.top_for_box(d26, Y, HP_H), 52, d26, 'summary_target_hits', centred=True, hide_neg=True)
        self.icon(win, X, Y + HP_H + 1, 'funk_attack', 'combat_mode')
        return root

    def group(self):
        """Eight members as one block, two across and four down, filled across then down: a pair sits side by side
        the rows touch.  As wide as a side pane, it stands on the combat pane, its top level with the character window's."""
        root, win = self.window('mini_group', 'MiniGroup', GRP_M + 2 * GRP_PITCH, GRP_M + 4 * GRP_ROW)
        m20, d15u, d26 = 'funk_m20', 'funk_d15u', 'funk_d26'
        cells = [(GRP_M + (i % 2) * GRP_PITCH, GRP_M + (i // 2) * GRP_ROW) for i in range(8)]
        for i, (x, y) in enumerate(cells):
            self.icon(win, x - GRP_M, y - GRP_M, 'funk_grp_health', f'group_health{i}')
            self.bar(win, x - lean(2), y + GRP_H + 2, GRP_STRIP, 'funk_grp_pow', f'group_power{i}')
            self.bar(win, x - lean(8), y + GRP_H + 8, GRP_STRIP, 'funk_grp_end', f'group_endurance{i}')
        for i, (x, y) in enumerate(cells):
            self.label(win, x + lean(GRP_H) + 8, self.top_for_box(m20, y, GRP_H), 170, m20, TEXT, '', f'group_name{i}', f'group_color{i}', control_id=1000 + i, chars=16)
            self.label(win, x + GRP_W - 100, self.top_for_box(d15u, y, GRP_H), 40, d15u, (244, 241, 234, 190), '', f'group_class{i}', chars=4)
            self.icon(win, x + GRP_W - 108, y + (GRP_H - 22) // 2, 'funk_grp_status', f'group_status{i}')   # drawn over the class tag while a status is up
            self.scalar(win, x + GRP_W - 56, self.top_for_box(d26, y, GRP_H), 50, d26, f'group_health{i}', centred=True, hide_zero=True)
        for i, (x, y) in enumerate(cells):
            d = el(win, 'InvisibleButtonDef')
            xy(d, 'Position', x - 2, y - 3)
            el(d, 'Label', f'grouptarget{i}')
            el(d, 'OnClickEvent', f'SelectGroupMember{i}')
            el(d, 'Width', GRP_PITCH)
            el(d, 'Height', GRP_ROW)
        return root

    def exp(self, name, window_id, kind):
        """A floating progress bar with its rank written on it and, at its right end, how far through the level.

        The client reports level progress three ways: `summary_exp_coarse` in whole bubbles (0-10), `..._fine`
        within the bubble (0-100) and `summary_exp_total` in thousandths of the level (0-1000).  The bar follows the
        total, so it moves with every kill and not once a bubble.  The total is also the percentage, but for a
        missing decimal point, and a label can only print the number as it is.  So it is set flush right in the
        figures-only font, where every figure brings DIGIT_LEAD of air before it, and a point is drawn in the air
        before the last one: 437 reads 43.7%.  The realm bar has no total; its coarse value runs 0-100."""
        root, win = self.window(name, window_id, COLUMN - LED_W - PAD, ROW_H)
        by = ROW_Y
        self.plate(win, 0, 0, COLUMN - LED_W - PAD, ROW_H)
        d15, d15t = 'funk_d15', 'funk_d15t'
        tpl, track, parts, share = {
            'xp': ('funk_xp', 'summary_exp_total', (('LV', 'stats_level'),), ('summary_exp_total', True)),
            'rp': ('funk_rp', 'realm_exp_coarse', (('RR', 'realm_rank'), ('L', 'realm_level')), ('realm_exp_coarse', False)),
            'cl': ('funk_cl', 'summary_champ_exp_coarse', (('CL', 'summary_champ_level'),), None),
        }[kind]
        self.bar(win, PAD, by, FLOAT_W, tpl, track)
        ty = self.top_for_box(d15, by, FLOAT_H)
        x = PAD + lean(FLOAT_H) + 6
        for caption, adapter in parts:
            w = self.width(d15, caption)
            self.label(win, x, ty, w + 2, d15, (255, 255, 255, 215), caption)
            self.scalar(win, x + w + 5, ty, 22, d15, adapter)
            x += w + 5 + 24
        if share:
            adapter, thousandths = share
            sign = self.width(d15, '%')
            right = PAD + FLOAT_W - lean(FLOAT_H) - 5 - sign        # where the figures end and the sign starts
            self.label(win, right, ty, sign + 2, d15, (255, 255, 255, 215), '%')
            if thousandths:
                cell = DIGIT_LEAD + DIGIT_W
                self.scalar(win, right - 4 * cell, ty, 4 * cell, d15t, adapter, end=True)
                point = self.width(d15, '.')
                self.label(win, right - cell - 1, ty, point, d15, TEXT, '.')      # its dot hugs the figure before it, as in print
            else:
                self.scalar(win, right - 40, ty, 40, d15, adapter, end=True)
        return root

    def compass(self):
        """A heading tape with the time under it.  The tape is a stack of status icons on the heading, the way
        tape compasses are built: the client picks the picture for the way the player faces."""
        root, win = self.window('compass', 'Compass', NAV_W, NAV_H + POD_H - NAV_HANG)
        for i in range(NAV_H // NAV_STRIP):
            self.icon(win, 0, i * NAV_STRIP, f'funk_nav{i}', 'compass_heading')
        px, py = (NAV_W - POD_W) // 2, NAV_H - NAV_HANG
        self.picture(win, px, py, 'funk_nav_pod')
        self._time(win, px, py)
        return root

    def clock(self):
        """The time on its own, for anyone who wants it away from the compass."""
        root, win = self.window('clock', 'Clock', POD_W, POD_H)
        self.picture(win, 0, 0, 'funk_clock_pod')
        self._time(win, 0, 0)
        return root

    def _time(self, win, x, y):
        f = 'funk_d19u'
        self.label(win, x + 6, self.top_for_box(f, y, POD_H - 5), POD_W - 12, f, TEXT, '', 'time_of_day', centred=True, chars=128)

    def menu(self):
        W, H = MENU_W, MENU_H
        root, win = self.window('interface_elements_window', 'interface_elements', W, H, chrome_buttons=True)
        d = el(win, 'FullResizeImageDef')
        el(d, 'ControlId', 'ImageBackground')
        xy(d, 'Position', 0, 0)
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        el(d, 'TemplateName', 'funk_menu_bg')
        el(d, 'Width', W)
        el(d, 'Height', H)
        self.picture(win, 1, 1, 'funk_menu_wash')
        win.find('CloseButton').text = 'false'          # the skin's own cross, top right, closes it
        win.find('TitleWidth').text = str(W - MENU_MX - CLOSE - 8)      # the drag strip stops short of the cross
        win.find('TitleHeight').text = str(MENU_TOP + MENU_HEAD)
        self.picture(win, MENU_MX, MENU_TOP, 'funk_menu_wordmark')
        self._pad(win, W - MENU_MX - CLOSE, MENU_TOP + 2, 'funk_pad_close', 'ToggleInterfaceElements')
        x, y = MENU_MX, MENU_TOP + MENU_HEAD
        self.picture(win, x, y, 'funk_menu_tile')
        for name, event, bi, ii, w in self.pads:
            self._pad(win, x + ii * PAD_PITCH, y + TILE_HEAD + bi * PAD_ROW, name, event)
        return root

    def _pad(self, win, x, y, template, event):
        d = el(win, 'ButtonDef')
        el(d, 'TemplateName', template)
        el(d, 'OnClickEvent', event)
        el(d, 'ControlId', '')
        el(d, 'Label', '')
        el(el(d, 'Alignment'), 'TopLeft', 'true')
        xy(d, 'Position', x, y)

    def documents(self):
        return {
            'new_summary_window.xml': self.vitals(),
            'float_target_window.xml': self.target(),
            'minigroup_window.xml': self.group(),
            'float_level_exp_window.xml': self.exp('float_level_exp_window', 'float_level_exp', 'xp'),
            'float_realm_exp_window.xml': self.exp('float_realm_exp_window', 'float_realm_exp', 'rp'),
            'float_champ_exp_window.xml': self.exp('float_champ_exp_window', 'float_champ_exp', 'cl'),
            'interface_elements_window.xml': self.menu(),
            'compass.xml': self.compass(),
            'clock_window.xml': self.clock(),
            'custom3_window.xml': self.stats(),
            'custom4_window.xml': self.foot(),
            'minipet_window.xml': self.pet(), 'quiver_window.xml': self.quiver(), 'timer_window.xml': self.timer(),
        }
    INCLUDED = ('custom3_window.xml', 'custom4_window.xml')    # not in uimain.xml: assets.xml has to include them


def restyle_chat_styles(styles):
    """Before the atlas is collected: the chat tabs grow to CHAT_TAB_H and take the HUD's condensed capitals (the art
    for them is painted in atlas.paint).  Returns how many templates were changed: three."""
    n = 0
    for t in styles:
        name = (t.findtext('Name') or '').strip()
        if t.tag == 'HorizontalResizeImageTemplate' and name in ('tab_button_normal', 'tab_button_highlit'):
            t.find('Height').text = str(CHAT_TAB_H)
            n += 1
        elif t.tag == 'HorizontalResizeButtonTemplate' and name == 'tab_button':
            t.find('Height').text = str(CHAT_TAB_H)
            f = t.find('Font')
            f.find('Name').text = 'funk_tab'
            for key, rgb in (('ColorNormal', (222, 218, 232)), ('ColorPressed', (20, 16, 30)), ('ColorHighlit', (20, 16, 30))):
                for ch, v in zip('RGB', rgb):
                    f.find(f'{key}/{ch}').text = str(v)
            n += 1
    return n


def restyle_chat_window(root):
    """Every chat window (they all share this template) gets the glass panel behind tabs, text and entry line,
    and its text starts below the taller tabs.  The client lays the tabs, entry line and buttons out itself, so
    their positions stay as they are.  Returns how many controls were changed: two."""
    for win in root.iter('WindowTemplate'):
        if (win.findtext('Name') or '').strip() != 'chat':
            continue
        done = 0
        if win.find('MinHeight') is not None:
            win.find('MinHeight').text = '60'            # the combat pane over the stats is a few lines tall
        for d in win:
            cid = (d.findtext('ControlId') or '').strip()
            if d.tag == 'FullResizeImageDef' and cid == 'Background' and d.find('TemplateName') is None:
                el(d, 'TemplateName', 'funk_chat_bg')
                done += 1
            elif d.tag == 'ChatControlDef':
                d.find('TextOffset/X').text, d.find('TextOffset/Y').text = '12', '17'
                done += 1
        return done
    return 0


def restyle_map(root):
    """The map window becomes the map alone: a square the height of the bottom block on the chat panes' glass,
    with one slim strip over the map's top edge holding the zone picker and the Follow checkbox.  The area picker,
    the zone description and its checkbox keep their controls (the client looks them up) but stand far off the
    window; the title and the other captions go.  The markers take the Funk art.  Returns how many controls were
    changed."""
    for win in root.iter('WindowTemplate'):
        if (win.findtext('Name') or '').strip() != 'map_window':
            continue
        done, pad = 0, (MAP_SIZE - 256) // 2
        _set(win, 'Width', MAP_SIZE)
        _set(win, 'Height', MAP_SIZE)
        # your own marker stays the client's: it turns that one itself, and a larger arrow of ours pointed the wrong way
        markers = {str(1100 + i): f'funk_map_grp{i}' for i in range(8)}
        late = []                                    # drawn over the map: they move to the end of the window
        for d in list(win):
            cid = (d.findtext('ControlId') or '').strip()
            data = (d.findtext('Data') or '').strip()
            if d.tag == 'FullResizeImageDef' and cid == 'Background':
                _set(d, 'TemplateName', 'funk_chat_bg')
                _set(d, 'Width', MAP_SIZE)
                _set(d, 'Height', MAP_SIZE)
                done += 1
            elif d.tag == 'DynamicImageDef' and cid == '1000':
                _set(d, 'Position/X', pad)
                _set(d, 'Position/Y', pad)
                strip = ET.Element('FullResizeImageDef')     # the strip, right over the map
                el(strip, 'ControlId', '')
                xy(strip, 'Position', pad, pad)
                el(el(strip, 'Alignment'), 'TopLeft', 'true')
                el(strip, 'TemplateName', 'funk_col_bg')
                el(strip, 'Width', 256)
                el(strip, 'Height', MAP_STRIP)
                win.insert(list(win).index(d) + 1, strip)
                done += 1
            elif d.tag == 'ImageAreaDef' and cid in markers:
                _set(d, 'TemplateName', markers[cid])
                done += 1
            elif cid == '1001':                                # the zone picker, at the strip's left: plain text on the strip
                _set(d, 'Templatename', 'funk_map_combo')
                _set(d, 'Position/X', pad + 3)
                _set(d, 'Position/Y', pad + 2)
                done += 1
            elif cid == '1006':                                # Follow, at its right
                _set(d, 'Position/X', pad + 256 - 64)
                _set(d, 'Position/Y', pad + 4)
                win.remove(d)
                late.append(d)
                done += 1
            elif d.tag == 'LabelDef' and data == 'Follow Location':
                _set(d, 'Data', 'Follow')
                _set(d, 'Position/X', pad + 256 - 46)
                _set(d, 'Position/Y', pad + 7)
                _set(d, 'Width', 44)
                win.remove(d)
                late.append(d)
                done += 1
            elif cid in ('1002', '1003', '1005', '1007', '1008'):
                _set(d, 'Position/X', -4000)
                done += 1
            elif d.tag == 'LabelDef' and not cid:
                win.remove(d)
                done += 1
        for d in late:
            win.append(d)
        return done
    return 0


def _set(node, path, value):
    node.find(path).text = str(value)


def _restyle_label(d, font, x=None, y=None, w=None, rgba=None, data=None, chars=None):
    _set(d, 'FontName', font)
    _set(d, 'Height', FONTS[font][2])
    if x is not None:
        _set(d, 'Position/X', x)
    if y is not None:
        _set(d, 'Position/Y', y)
    if w is not None:
        _set(d, 'Width', w)
    if data is not None:
        _set(d, 'Data', data)
    if chars is not None:
        _set(d, 'MaxCharacters', chars)
    if rgba is not None and d.find('Color') is not None:
        for k, v in zip('RGBA', rgba):
            _set(d, 'Color/' + k, v)


def restyle_concentration(root):
    """The concentration window as a glass panel: a small caption, a slim violet bar, the list under them.  It
    stays resizable; the stock controls keep their ids and alignment.  Returns the number of controls changed."""
    done = 0
    for win in root.iter('WindowTemplate'):
        for d in list(win):
            tpl = (d.findtext('TemplateName') or '').strip()
            if d.tag == 'FullResizeImageDef' and (d.findtext('ControlId') or '').strip() == 'Background':
                _set(d, 'TemplateName', 'funk_col_bg')           # the centre column's flat plate, so it reads as part of the block
                done += 1
            elif d.tag == 'LabelDef' and (d.findtext('Data') or '').strip() == 'Concentration':
                _restyle_label(d, 'funk_d15', 10, 1, 40, (244, 241, 234, 170), 'CONC')
                if d.find('Alignment') is not None:
                    d.remove(d.find('Alignment'))
                el(el(d, 'Alignment'), 'TopLeft', 'true')
                done += 1
            elif d.tag == 'StatusBarDef':
                _set(d, 'TemplateName', 'funk_conc')
                _set(d, 'Position/X', 48)
                _set(d, 'Position/Y', 5)
                _set(d, 'Width', int(win.findtext('Width')) - 48 - 24)
                done += 1
            elif d.tag == 'ImageAreaDef' and 'endcap' in tpl:
                win.remove(d)
                done += 1
    return done


def restyle_group_buffs(root):
    """Group buffs on glass: each member's name, class and level on one line in the HUD's own type, the icon grid
    under it where the client expects it.  Returns the number of controls changed."""
    done = 0
    for win in root.iter('WindowTemplate'):
        for d in win:
            adapter = (d.findtext('Adapter') or '').strip()
            if d.tag == 'FullResizeImageDef':
                _set(d, 'TemplateName', 'funk_stat_bg')
                done += 1
            elif d.tag == 'LabelDef' and (d.findtext('Data') or '').strip() == 'Group Enhancements':
                _restyle_label(d, 'funk_d15', 10, 1, 120, (244, 241, 234, 170), 'GROUP BUFFS')
                if d.find('Alignment') is not None:
                    d.remove(d.find('Alignment'))
                el(el(d, 'Alignment'), 'TopLeft', 'true')
                done += 1
            elif d.tag == 'LabelDef' and adapter.startswith('group_name'):
                _restyle_label(d, 'funk_m16', y=int(d.findtext('Position/Y')) - 4, w=84, data='', chars=11)
                done += 1
            elif d.tag == 'LabelDef' and adapter.startswith('group_class'):
                y = int(d.findtext('Position/Y')) - 14              # up onto the name's line
                _restyle_label(d, 'funk_d15u', int(d.findtext('Position/X')) + 84, y, 28, (244, 241, 234, 190), '', 3)
                done += 1
            elif d.tag == 'ScalarLabelDef' and adapter.startswith('group_level'):
                _set(d, 'FontName', 'funk_d15')
                _set(d, 'Height', FONTS['funk_d15'][2])
                _set(d, 'Position/Y', int(d.findtext('Position/Y')) - 14)
                _set(d, 'Width', 18)
                done += 1
    return done


def restyle_mount(root):
    """A light pass over the mount sheet (it is one of the big sheets, like the inventory): its slot captions in
    the HUD's small capitals.  Returns the number of labels changed."""
    done = 0
    for win in root.iter('WindowTemplate'):
        for d in win:
            if d.tag == 'LabelDef' and (d.findtext('Data') or '').strip() in ('Active', 'Armor', 'Barding'):
                _restyle_label(d, 'funk_d15u', y=int(d.findtext('Position/Y')) - 2, rgba=(244, 241, 234, 190))
                done += 1
    return done


def restyle_performance(root):
    """Turn the stock performance window (three signal-bar icons, in a large and a small set) into three small
    lights on one pill: client performance, server connection, frame rate, in the stock order.  The stock icon
    templates stay in the file: other windows use them."""
    for win in root.iter('WindowTemplate'):
        if (win.findtext('Name') or '').strip() != 'performance':
            continue
        icons = [d for d in win if d.tag == 'StatusIconDef']
        win.find('Width').text, win.find('Height').text = str(LED_W + PAD), str(ROW_H)
        py = ROW_Y
        at = list(win).index(icons[0])
        base = ET.Element('FullResizeImageDef')      # the end of the column's top row
        el(base, 'ControlId', '')
        xy(base, 'Position', 0, 0)
        el(el(base, 'Alignment'), 'TopLeft', 'true')
        el(base, 'TemplateName', 'funk_col_bg')
        el(base, 'Width', LED_W + PAD)
        el(base, 'Height', ROW_H)
        back = ET.Element('ImageAreaDef')
        el(back, 'TemplateName', 'funk_led_bg')
        xy(back, 'Position', 0, py)
        win.insert(at, back)
        win.insert(at, base)
        for i, d in enumerate(icons):               # the large and the small set land on the same three spots
            d.find('TemplateName').text = 'funk_led'
            d.find('Position/X').text, d.find('Position/Y').text = str(6 + (i % 3) * (LED + 6)), str(py + 4)
        return len(icons)
    return 0


NAV_W, NAV_H, NAV_STRIP, NAV_STEPS = 560, 40, 20, 100          # the heading tape: frame k is the view facing k * 3.6 degrees
NAV_TOP, NAV_BAND, NAV_HANG = 0, 34, 6                        # the glass band inside a frame; how far the clock pod tucks under it
POD_W, POD_H = 236, 30
CARDINAL = {'N': GOLD, 'E': CORAL, 'S': VIOLET, 'W': CYAN}


def nav_frame(k):
    """One view of the tape, drawn as if wrapped round a drum: 144 degrees across the band, squeezed and faded
    towards both ends, a pointer at the top edge."""
    import math
    deg = k * 360.0 / NAV_STEPS
    cx, R, span = NAV_W / 2.0, 266.0, 72.0
    top, bh = NAV_TOP, NAV_BAND
    fade = '-webkit-mask-image:linear-gradient(to right,transparent 0%,#000 21%,#000 79%,transparent 100%)'
    o = div(14, top, NAV_W - 28, bh, f'border-radius:7px;background:rgba(13,11,20,.78);{fade}')
    edge = '-webkit-mask-image:linear-gradient(to right,transparent 5%,#000 27%,#000 73%,transparent 95%)'
    o += div(14, top, NAV_W - 28, 2, f'background:{bands((GOLD, CORAL, VIOLET, CYAN))};{edge}')
    o += div(14, top + 2, NAV_W - 28, 1, f'background:rgba(255,255,255,.10);{edge}')
    o += div(14, top + bh - 1, NAV_W - 28, 1, f'background:rgba(0,0,0,.75);{edge}')
    rel = lambda t: (t - deg + 180.0) % 360.0 - 180.0
    for t in range(0, 360, 5):
        r = rel(t)
        if t % 45 == 0 or abs(r) > span:
            continue
        c = math.cos(math.radians(r))
        x = round(cx + R * math.sin(math.radians(r)))
        big = t % 15 == 0
        h = 9 if big else 5
        o += div(x - 1, top + bh - 4 - h, 2 if c > .55 else 1, h, f'background:rgba(255,255,255,{(.70 if big else .36) * c ** 1.5:.3f})')
    ring = 'text-shadow:-1px 0 0 rgba(0,0,0,.85),1px 0 0 rgba(0,0,0,.85),0 -1px 0 rgba(0,0,0,.85),0 1px 0 rgba(0,0,0,.85),0 2px 0 rgba(0,0,0,.6)'
    for i, d in enumerate(('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')):
        r = rel(45 * i)
        if abs(r) > span - 2:
            continue
        c = math.cos(math.radians(r))
        x = cx + R * math.sin(math.radians(r))
        size, col = (30, CARDINAL[d]) if len(d) == 1 else (18, 'rgba(244,241,234,.80)')
        o += (f'<div style="left:{x - 40:.1f}px;top:{top + 1}px;width:80px;height:{bh - 2}px;display:flex;align-items:center;justify-content:center;'
              f'font:{size}px D;letter-spacing:0;color:{col};opacity:{min(1.0, c ** 1.4 + .06):.3f};'
              f'transform:scaleX({max(.42, c):.3f});{ring}">{d}</div>')
    # no bearing number: the band is the top of the window, so the compass sits flush on the screen's top edge.
    # A small pointer hangs from that edge to mark the heading.
    o += f'<div style="left:{cx - 8}px;top:0;width:16px;height:9px;clip-path:polygon(0 0,100% 0,50% 100%);background:rgba(0,0,0,.9)"></div>'
    o += f'<div style="left:{cx - 6}px;top:0;width:12px;height:7px;clip-path:polygon(0 0,100% 0,50% 100%);background:{GOLD}"></div>'
    return o
