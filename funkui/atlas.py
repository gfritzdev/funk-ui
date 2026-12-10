"""Flat replacement art for every texture region the stock UI templates use.

Each template that draws from the stock pages gets its own block in one new
atlas, drawn in the Funk UI style, and its texture coordinates are rewritten to
point there. Piece sizes are never changed, so window layouts stay as shipped.
"""
import os
import re

from . import chrome

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the skin's two faces, both under the SIL Open Font License: Inter for running text, Barlow Condensed for numbers,
# captions and button labels (the vitals' face)
INTER = os.path.join(ROOT, 'fonts', 'inter', 'Inter-Variable.ttf')
HEAD = os.path.join(ROOT, 'fonts', 'barlow-condensed', 'BarlowCondensed-SemiBold.ttf')


def faces():
    """CSS that gives a page F (Inter, any weight from its variable axis) and D (Barlow Condensed)."""
    return (f'@font-face{{font-family:F;src:url("file://{INTER}");font-weight:100 900}}'
            f'@font-face{{font-family:D;src:url("file://{HEAD}")}}')


PAGES = {'page1', 'page2', 'page3', 'page4', 'page4b', 'frames_win', 'navigation'}
ATLAS_NAME = 'funk'
ATLAS_SIZE = 1024
PAD = 3

# palette
PANEL = 'rgba(11,10,17,.94)'                 # the chat panes' glass, a little denser so text over the world stays readable
PANEL_EDGE = 'rgba(255,255,255,.07)'
TIP = 'rgba(9,8,14,.98)'
INSET = 'rgba(255,255,255,.035)'
INSET_EDGE = 'rgba(255,255,255,.09)'
ACCENT = '#2fd6b5'                                  # the one accent: teal, as on the map's group badges
ACCENT_SOFT = 'rgba(47,214,181,.26)'
TEXT = '#e8eaee'
MUTED = 'rgba(255,255,255,.55)'
FAINT = 'rgba(255,255,255,.2)'
TRACK = 'rgba(0,0,0,.6)'
BAR = {'red': '#e3342f', 'green': '#33bd5c', 'yellow': '#f2c21a', 'blue': '#3d8bff'}
BTN = {  # fill, edge, glyph colour: the same flat pad as the Funk menu's buttons
    'Normal': ('#221e2f', 'rgba(255,255,255,.13)', MUTED),
    'NormalHighlit': ('#332e47', 'rgba(255,255,255,.34)', '#fff'),
    'Pressed': ('#173f39', 'rgba(47,214,181,.85)', ACCENT),
    'PressedHighlit': ('#1d5149', ACCENT, ACCENT),
    'Disabled': ('rgba(255,255,255,.03)', 'rgba(255,255,255,.07)', 'rgba(255,255,255,.22)'),
}
ROUND = 'border-radius:3px;'
SPECTRUM = ('#ffc83d', '#ff5d5d', '#ff4fd8', '#b07cff', '#3fc8ff', '#2fd6b5')


def iris(x, y, w, h, r=0, alpha=.6, t=1, start=215):
    """The Funk edge round a box: one flat violet hairline.  (It used to run through the whole spectrum; every colour
    in the skin is flat now.)"""
    return (f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:{r}px;'
            f'box-shadow:inset 0 0 0 {t}px rgba(176,124,255,{alpha * .8:.2f})"></div>')


def _ci(node, tag):
    for c in node:
        if c.tag.lower() == tag.lower():
            return c
    return None


def _num(node, tag):
    c = _ci(node, tag) if node is not None else None
    try:
        return int(float((c.text or '').strip()))
    except Exception:
        return 0


def _set_xy(node, x, y):
    _ci(node, 'X').text = str(x)
    _ci(node, 'Y').text = str(y)


class Block:
    """One template's art: pieces placed relative to the block origin."""

    def __init__(self, name, kind, layout, pieces, tex_nodes):
        self.name, self.kind, self.layout = name, kind, layout
        self.pieces = pieces          # [(piece name, dx, dy, w, h, xy node)]
        self.tex_nodes = tex_nodes    # TextureName elements to retarget
        self.w = max((p[1] + p[3] for p in pieces), default=0)
        self.h = max((p[2] + p[4] for p in pieces), default=0)
        self.x = self.y = 0

    def piece(self, name):
        for p in self.pieces:
            if p[0] == name:
                return p
        return None


def collect(root):
    """Blocks for every template in this document that draws from a stock page."""
    blocks = []
    for t in root:
        tex = _ci(t, 'Texture')
        name = (t.findtext('Name') or '').strip()
        kind = t.tag.replace('Template', '')
        pieces, nodes, layout = [], [], None
        tn = tex.find('TextureName') if tex is not None else t.find('TextureName')
        page = (tn.text or '').strip().lower() if tn is not None else None
        if page not in PAGES:
            continue
        if t.tag in ('ButtonTemplate', 'CheckBoxTemplate', 'MenuTemplate') and tex is not None:
            if t.tag == 'MenuTemplate':
                w, h = _num(t, 'Width'), _num(t, 'Height')
            else:
                size = _ci(t, 'Size')
                w, h = _num(size, 'X'), _num(size, 'Y')
            dx = 0
            for st in tex:
                if st.tag == 'TextureName':
                    continue
                pieces.append((st.tag, dx, 0, w, h, st))
                dx += w + PAD
            layout = 'states'
        elif t.tag == 'HorizontalResizeImageTemplate' and tex is not None:
            h = _num(t, 'Height')
            dx = 0
            for piece, wk in (('Left', 'LeftWidth'), ('Repeat', 'RepeatWidth'), ('Right', 'RightWidth')):
                w = _num(t, wk)
                pieces.append((piece, dx, 0, w, h, _ci(tex, piece)))
                dx += w
            layout = 'h3'
        elif t.tag == 'VerticalResizeImageTemplate' and tex is not None:
            w = _num(t, 'Width')
            dy = 0
            for piece, hk in (('Top', 'TopHeight'), ('Repeat', 'RepeatHeight'), ('Bottom', 'BottomHeight')):
                h = _num(t, hk)
                pieces.append((piece, 0, dy, w, h, _ci(tex, piece)))
                dy += h
            layout = 'v3'
        elif t.tag == 'FullResizeImageTemplate' and tex is not None:
            hs = [_num(t, 'TopHeight'), _num(t, 'MiddleHeight'), _num(t, 'BottomHeight')]
            ws = [_num(t, 'LeftWidth'), _num(t, 'MiddleWidth'), _num(t, 'RightWidth')]
            dy = 0
            for ri, r in enumerate(('Top', 'Middle', 'Bottom')):
                dx = 0
                for ci_, c in enumerate(('Left', 'Middle', 'Right')):
                    pieces.append((r + c, dx, dy, ws[ci_], hs[ri], _ci(tex, r + c)))
                    dx += ws[ci_]
                dy += hs[ri]
            layout = 'nine'
        elif t.tag == 'ImageAreaTemplate':
            size = _ci(t, 'Size')
            pieces.append(('Image', 0, 0, _num(size, 'X'), _num(size, 'Y'), _ci(t, 'TopLeft')))
            layout = 'image'
        elif t.tag == 'StatusIconTemplate':
            w, h, n = _num(t, 'Width'), _num(t, 'Height'), _num(t, 'MaxLevels')
            horiz = (t.findtext('Horizontal') or '').strip().lower() == 'true'
            for i in range(n):
                pieces.append((f'Level{i}', w * i if horiz else 0, 0 if horiz else h * i, w, h,
                               _ci(t, 'TextureStart') if i == 0 else None))
            layout = 'levels'
        else:
            continue
        if any(p[5] is None for p in pieces if not p[0].startswith('Level')):
            continue
        nodes.append(tn)
        blocks.append(Block(name, kind, layout, pieces, nodes))
    return blocks


def pack(blocks, size=ATLAS_SIZE):
    """Shelf-pack blocks; identical art is not shared, every template owns its block."""
    x = y = PAD
    shelf = 0
    for b in sorted(blocks, key=lambda b: (-b.h, -b.w, b.name)):
        if b.w == 0 or b.h == 0:
            b.x = b.y = PAD
            continue
        if x + b.w + PAD > size:
            x = PAD
            y += shelf + PAD
            shelf = 0
        if y + b.h + PAD > size:
            raise RuntimeError('atlas is full; raise ATLAS_SIZE')
        b.x, b.y = x, y
        x += b.w + PAD
        shelf = max(shelf, b.h)


def retarget(blocks, name=ATLAS_NAME):
    for b in blocks:
        for n in b.tex_nodes:
            n.text = name
        for piece, dx, dy, w, h, node in b.pieces:
            if node is not None:
                _set_xy(node, b.x + dx, b.y + dy)


# ---------------------------------------------------------------- painters --

def box(x, y, w, h, fill='transparent', edge=None, extra=''):
    if w <= 0 or h <= 0:
        return ''
    sh = f'box-shadow:inset 0 0 0 1px {edge};' if edge else ''
    return f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{fill};{sh}{extra}"></div>'


def svg(x, y, w, h, body, stroke, sw=1.4, fill='none'):
    return (f'<svg style="left:{x}px;top:{y}px" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')


def text(x, y, w, h, s, size, color=TEXT, weight=600, spacing='.06em', align='center', face='F'):
    if face == 'D':
        weight = 'normal'
    return (f'<div style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;display:flex;align-items:center;'
            f'justify-content:{align};font:{weight} {size}px {face};letter-spacing:{spacing};color:{color};'
            f'white-space:nowrap">{s}</div>')


def chevron(w, h, direction, m=None):
    cx, cy = w / 2, h / 2
    r = (m or min(w, h) * 0.22)
    pts = {'up': [(-r, r / 2), (0, -r / 2), (r, r / 2)], 'down': [(-r, -r / 2), (0, r / 2), (r, -r / 2)],
           'left': [(r / 2, -r), (-r / 2, 0), (r / 2, r)], 'right': [(-r / 2, -r), (r / 2, 0), (-r / 2, r)]}[direction]
    return '<polyline points="' + ' '.join(f'{cx + a:.1f},{cy + b:.1f}' for a, b in pts) + '"/>'


def paint(b):
    """HTML for one block, positioned at its packed origin."""
    if getattr(b, 'painter', None):
        return b.painter(b)
    n = b.name.lower()
    X, Y, W, H = b.x, b.y, b.w, b.h
    out = []

    def each_state(fn):
        for piece, dx, dy, w, h, _ in b.pieces:
            out.append(fn(piece, X + dx, Y + dy, w, h))

    # ---- nine-slice frames
    if b.layout == 'nine':
        if n in ('dlg_interior_large', 'dlg_interior_small', 'listbox_header_background', 'inner_frame'):
            return box(X, Y, W, H, INSET, INSET_EDGE)
        if n == 'chat_entry':                                                     # a rounded field at the foot of the chat panel
            return box(X, Y, W, H, 'rgba(255,255,255,.05)', 'rgba(255,255,255,.09)', 'border-radius:4px;')
        if n == 'chat_int':                                                       # the chat panel itself is funk_chat_bg, behind the whole window
            return box(X, Y, W, H, 'rgba(0,0,0,0)')
        if n == 'selection_box':
            return box(X, Y, W, H, 'rgba(47,214,181,.10)', 'rgba(47,214,181,.9)')
        if n in ('tool_tip_background', 'menu_background_noresize'):          # tooltips and pop-up menus: solid glass, the violet hairline
            return box(X, Y, W, H, TIP, None, 'border-radius:2px;') + iris(X, Y, W, H, 2, .62)
        # every window is cut from the bottom block's glass: the chat panes' plate, a dark header strip with a hairline
        # under it where the title sits, the violet hairline round the edge, nearly square corners
        top = b.piece('TopMiddle')
        th = top[4] if top else 0
        inner = ''
        if th >= 18 and 'notitle' not in n and n != 'normal_bg':
            band = min(24, th - 2)
            inner += box(0, 0, W, band, 'rgba(6,5,10,.62)') + box(0, band, W, 1, 'rgba(255,255,255,.10)')
        return (f'<div style="left:{X}px;top:{Y}px;width:{W}px;height:{H}px;background:{PANEL};border-radius:2px;overflow:hidden">{inner}</div>'
                + iris(X, Y, W, H, 2, .62))

    # ---- bars
    m = re.match(r'(red|green|yellow|blue)(\d?)_(full|back)', n)
    if m and b.layout in ('h3', 'v3', 'image'):
        col = BAR[m.group(1)] if m.group(3) == 'full' else TRACK
        return box(X - 1, Y - 1, W + 2, H + 2, col)
    if n in ('exp_high', 'exp_low'):
        return box(X, Y, W - 1, H, ACCENT if n == 'exp_high' else TRACK)

    # ---- three-piece horizontals
    if b.layout == 'h3':
        if n.startswith('generic_hr_image_') or n in ('hr_image_normal', 'hr_image_highlit', 'hr_image_pressed', 'simple_hr_image_highlit'):
            st = ('Disabled' if 'disabled' in n else 'NormalHighlit' if 'highl' in n else 'Pressed' if 'pressed' in n else 'Normal')
            f, e, _ = BTN[st]
            return box(X, Y, W, H, f, e, ROUND)
        if n == 'listbox_header':
            return box(X, Y, W, H, 'rgba(255,255,255,.06)') + box(X, Y + H - 1, W, 1, 'rgba(255,255,255,.12)')
        if n == 'tab_button_normal':                                              # chat tabs: plain lettering on the header strip...
            return box(X, Y, W, H, 'transparent')
        if n == 'tab_button_highlit':                                             # ...and the one in front (or under the pointer) a solid gold block
            return box(X, Y + 2, W, H - 2, ACCENT, None, 'border-radius:3px 3px 0 0;')
        if n == 'context_hr_image_highlit':
            return box(X - 1, Y, W + 2, H, 'rgba(47,214,181,.22)')
        if n == 'context_hr_image_divider':
            return box(X - 1, Y, W + 2, H, 'rgba(255,255,255,.10)')
        if n == 'dialog_inset':
            return box(X, Y, W, H, INSET, INSET_EDGE)
        if n == 'hslider':
            return box(X, Y + H // 2 - 1, W, 2, 'rgba(255,255,255,.18)')
        if n == 'listbox_row_bg':
            return box(X - 1, Y, W + 2, H, 'rgba(255,255,255,.025)')
        if n == 'listbox_selected_bg':
            return box(X - 1, Y, W + 2, H, 'rgba(47,214,181,.20)')
        if n == 'paperdoll_back':
            return box(X, Y, W, H, INSET, INSET_EDGE)
        if n == 'red_back_thick':
            return box(X, Y, W, H, TRACK)
        if n == 'red_full_thick':
            return box(X, Y, W, H, BAR['red'])
        return box(X, Y, W, H, INSET, INSET_EDGE)

    # ---- three-piece verticals
    if b.layout == 'v3':
        if n == 'chat_vscroll_thumb':
            return box(X + (W - 4) // 2, Y, 4, H, 'rgba(176,124,255,.62)', None, 'border-radius:2px;')
        if n == 'chat_vscroll_gutter':
            return box(X + W // 2 - 2, Y, 4, H, 'rgba(255,255,255,.05)', None, 'border-radius:2px;')
        if 'thumb' in n:
            bw = 5 if W >= 9 else 3
            return box(X + (W - bw) // 2, Y, bw, H, 'rgba(255,255,255,.32)')
        if 'gutter' in n or n == 'vslider':
            return box(X + W // 2, Y, 1, H, 'rgba(255,255,255,.09)')
        if n == 'bag_bg':
            return box(X, Y, W, H, INSET)
        if n == 'vault_blank':
            return box(X, Y, W, H, 'rgba(255,255,255,.045)', 'rgba(255,255,255,.14)')
        return box(X, Y, W, H, INSET)

    # ---- buttons, check boxes, menus
    if b.layout == 'states':
        if b.kind == 'Menu' or n == 'combo_label':
            each_state(lambda p, x, y, w, h: box(x, y, w, h, 'rgba(47,214,181,.20)' if p in ('Highlit', 'Pressed', 'PressedHighlit') else INSET,
                                                 INSET_EDGE if n == 'combo_label' else None))
            return ''.join(out)
        if n in ('window_close', 'window_move', 'window_minimize') or n.startswith('resize_'):
            def frame_btn(p, x, y, w, h):
                col = {'Normal': 'rgba(255,255,255,.34)', 'NormalHighlit': '#fff', 'Pressed': ACCENT,
                       'PressedHighlit': ACCENT, 'Disabled': 'rgba(255,255,255,.34)'}[p]
                if n == 'window_close':
                    return svg(x, y, w, h, '<path d="M2.5 2.5l6 6M8.5 2.5l-6 6"/>', col, 1.3)
                if n == 'window_minimize':
                    return svg(x, y, w, h, '<path d="M2.5 8h6"/>', col, 1.3)
                if n == 'window_move':
                    dots = ''.join(f'<rect x="{dx}" y="{dy}" width="1.6" height="1.6"/>' for dx in (2, 5, 8) for dy in (2, 5, 8) if dx + dy <= 10)
                    faint = 'rgba(255,255,255,.22)' if p in ('Normal', 'Disabled') else col
                    return svg(x, y, w, h, dots, 'none', 0, faint)
                d = {'resize_bottom_right': 'M9 3v6h-6', 'resize_bottom_left': 'M2 3v6h6', 'resize_top_right': 'M3 2h6v6'}[n]
                return svg(x, y, w, h, f'<path d="{d}"/>', col, 1.3)
            each_state(frame_btn)
            return ''.join(out)
        m = re.match(r'(?:chat_v)?scroll_(up|down)|button_(up|down|left|right)', n)
        if m:
            d = m.group(1) or m.group(2)
            bare = 'scroll' in n
            def arrow_btn(p, x, y, w, h):
                f, e, g = BTN.get(p, BTN['Normal'])
                if n.startswith('chat_v') and p in ('Normal', 'Disabled'):          # the chat's arrows stay out of the way until pointed at
                    g = 'rgba(255,255,255,.2)'
                return (('' if bare else box(x, y, w, h, f, e, ROUND)) + svg(x, y, w, h, chevron(w, h, d, 3 if bare else None), g, 1.4))
            each_state(arrow_btn)
            return ''.join(out)
        if b.kind == 'CheckBox' and n.endswith('_tab') and b.pieces[0][3] == 28:
            # the character window's six pages: one small line drawing each, on a 16px grid
            icons = {
                'stats_tab': '<path d="M3.5 13V8.5M8 13V3M12.5 13V6"/>',                                                       # bars
                'inventory_tab': '<path d="M3 6.5h10v6.5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1zM5.8 6.5V5a2.2 2.2 0 0 1 4.4 0v1.5"/>',   # bag
                'abilities_tab': '<path d="M8 2l1.8 4 4.2.4-3.2 2.8 1 4.2L8 11.2 4.2 13.4l1-4.2L2 6.4l4.2-.4z"/>',             # star
                'styles_tab': '<path d="M13.6 2.4L6.3 8.3l1.4 1.4zM4.3 8.2l3.5 3.5M5.6 10.4l-3 3"/>',                             # sword
                'spells_tab': '<path d="M8 1.8c.4 3.4 1.6 4.6 5 5-3.4.4-4.6 1.6-5 5-.4-3.4-1.6-4.6-5-5 3.4-.4 4.6-1.6 5-5zM12.5 11.5v3M11 13h3"/>',   # spark
                'group_tab': '<circle cx="5.6" cy="5.4" r="2.1"/><circle cx="11" cy="6.2" r="1.7"/><path d="M1.8 13.2c.3-2.4 1.8-3.6 3.8-3.6s3.5 1.2 3.8 3.6M10.4 9.9c2 0 3.4 1 3.8 3.3"/>',
            }
            def tab(p, x, y, w, h):
                on, hot = p.startswith('Pressed'), 'Highlit' in p
                o = box(x, y, w, h, ACCENT if on else ('rgba(255,255,255,.12)' if hot else 'rgba(255,255,255,.05)'), None, ROUND)
                body = icons.get(n)
                if not body:
                    return o + text(x, y, w, h, n[:4].upper(), 11, '#14101e' if on else TEXT, 600, '.04em', face='D')
                ink = '#14101e' if on else ('#ffffff' if hot else 'rgba(232,234,238,.78)')
                return o + (f'<svg style="left:{x + (w - 16) // 2}px;top:{y + (h - 16) // 2}px" width="16" height="16" viewBox="0 0 16 16" fill="none" '
                            f'stroke="{ink}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
            each_state(tab)
            return ''.join(out)
        if b.kind == 'CheckBox' or n == 'button_checkbox':
            def check(p, x, y, w, h):
                s = 12
                bx, by = x + (w - s) // 2 if w < 16 else x, y + (h - s) // 2
                on = p.startswith('Pressed')
                hi = 'Highlit' in p
                o = box(bx, by, s, s, ACCENT_SOFT if on else 'rgba(255,255,255,.05)',
                        'rgba(47,214,181,.9)' if on else ('rgba(255,255,255,.45)' if hi else 'rgba(255,255,255,.24)'))
                if on:
                    o += svg(bx, by, s, s, '<path d="M3 6.2l2.2 2.2L9 3.8"/>', ACCENT, 1.5)
                return o
            each_state(check)
            return ''.join(out)
        if n == 'chat_scale':
            each_state(lambda p, x, y, w, h: svg(x, y, w, h, '<path d="M4 10l6-6M6.5 4H10v3.5"/>', BTN.get(p, BTN['Normal'])[2], 1.3))
            return ''.join(out)
        if n == 'button_bag':
            def bag(p, x, y, w, h):
                on = p.startswith('Pressed')
                return box(x + 1, y + 1, w - 2, h - 2, ACCENT_SOFT if on else 'rgba(255,255,255,.06)', 'rgba(47,214,181,.9)' if on else 'rgba(255,255,255,.2)')
            each_state(bag)
            return ''.join(out)
        if n == 'color_button':
            each_state(lambda p, x, y, w, h: box(x, y, w, h, '#fff'))
            return ''.join(out)
        if n == 'color_highlight_button':
            each_state(lambda p, x, y, w, h: box(x, y, w, h, 'transparent', '#fff' if 'Highlit' in p else ACCENT) if p != 'Disabled' else '')
            return ''.join(out)
        if n == 'button_tab' or n == 'button_large_tab':
            def tabbtn(p, x, y, w, h):
                on = p in ('Pressed', 'PressedHighlit')
                hi = p == 'NormalHighlit'
                return (box(x, y, w, h, 'rgba(255,255,255,.11)' if on else ('rgba(255,255,255,.08)' if hi else 'rgba(255,255,255,.03)'))
                        + box(x, y + h - (2 if on else 1), w, 2 if on else 1, ACCENT if on else 'rgba(255,255,255,.10)'))
            each_state(tabbtn)
            return ''.join(out)
        each_state(lambda p, x, y, w, h: box(x, y, w, h, BTN.get(p, BTN['Normal'])[0], BTN.get(p, BTN['Normal'])[1], ROUND))
        return ''.join(out)

    # ---- level icons
    if b.layout == 'levels':
        cols = ['#e2574c', '#e3b24a', '#5fbf6a']
        for i, (piece, dx, dy, w, h, _) in enumerate(b.pieces):
            x, y = X + dx, Y + dy
            if n.startswith('mini_group_'):
                col = BAR['yellow'] if 'endurance' in n else BAR['blue']
                lv = len(b.pieces) - 1 - i
                fill_h = round((h - 2) * lv / max(1, len(b.pieces) - 1))
                out.append(box(x + 2, y + 1, w - 4, h - 2, TRACK) + box(x + 2, y + h - 1 - fill_h, w - 4, fill_h, col))
            else:
                col = cols[min(i, 2)] if len(b.pieces) == 3 else MUTED
                col = [cols[2], cols[1], cols[0]][min(i, 2)]
                bars = 3 - i
                bw = max(2, w // 8)
                gap = max(1, w // 16)
                tw = 3 * bw + 2 * gap
                x0 = x + (w - tw) // 2
                base = y + h - max(2, h // 4)
                for k in range(3):
                    bh = round((h * 0.5) * (k + 1) / 3)
                    out.append(box(x0 + k * (bw + gap), base - bh, bw, bh, col if k < bars else 'rgba(255,255,255,.16)'))
        return ''.join(out)

    # ---- single images
    if n.endswith('endcap_left') or n.endswith('endcap_right') or 'endcap' in n:
        return ''
    if n.endswith('_decal'):
        col = {'copper': '#c98a5a', 'silver': '#c9ced6', 'gold': '#e7c36a', 'platinum': '#9fd6e8', 'mithril': '#b9a4f0'}[n.split('_')[0]]
        d = min(W, H) - 2
        return f'<div style="left:{X + (W - d) // 2}px;top:{Y + (H - d) // 2}px;width:{d}px;height:{d}px;border-radius:50%;background:{col}"></div>'
    if n.startswith('icon_socket') or n == 'reward_frame_template':
        on = 'active' in n
        return box(X, Y, W, H, 'rgba(255,255,255,.045)', 'rgba(47,214,181,.9)' if on else 'rgba(255,255,255,.17)')
    if n == 'stats_index_background':
        return box(X, Y, W, H, PANEL, PANEL_EDGE)
    if n == 'quest_title':
        return text(X, Y, W, H, 'QUEST JOURNAL', 14, TEXT, 600, '.10em', face='D')
    if n == 'master_title':
        return text(X, Y, W, H, 'MASTER', 14, TEXT, 600, '.10em', face='D')
    if n in ('quest_title_left', 'quest_title_right'):
        return ''
    if n == 'hslider_indicator' or n == 'vslider_indicator':
        return box(X + (W - 5) // 2 if W > H else X + 1, Y + 1 if W > H else Y + (H - 5) // 2, 5 if W > H else W - 2, H - 2 if W > H else 5, ACCENT)
    if n == 'check_mark':
        return svg(X, Y, W, H, '<path d="M2 7.5l2.4 2.4L8 4.6"/>', ACCENT, 1.5)
    if n == 'arrow':
        return svg(X, Y, W, H, chevron(W, H, 'right', 3), MUTED, 1.3)
    if 'bubble' in n or n.endswith('_stat') or n.startswith('red_back') or n.startswith('green'):
        return box(X - 1, Y - 1, W + 2, H + 2, TRACK)
    return box(X, Y, W, H, INSET, INSET_EDGE)


def render(blocks, work_dir, size=ATLAS_SIZE, tag='atlas'):
    body = ''.join(paint(b) for b in blocks if b.w and b.h)
    html = (f'<!doctype html><html><head><meta charset="utf-8"><style>{faces()}'
            'html,body{margin:0;background:transparent}div,svg{position:absolute;box-sizing:border-box}'
            f'</style></head><body style="width:{size}px;height:{size}px;position:relative;overflow:hidden">{body}</body></html>')
    path = os.path.join(work_dir, tag + '.html')
    open(path, 'w').write(html)
    return chrome.render(path, size, size)
