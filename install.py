#!/usr/bin/env python3
"""Install the built Funk UI as the client's custom skin, or put the previous one back.

    python3 install.py              # install dist/custom
    python3 install.py --restore    # undo: bring back the folder that was replaced
    python3 install.py --dry-run    # say what would happen
    python3 install.py --share-layout [--from NAME]   # only: every character takes one character's window layout
    python3 install.py --bars 3     # only: show that many action bars (1-3) and close the cluster up around them
    python3 install.py --local      # install into the local test copy (~/Games/Blackthorn-Local, tools/local-server)
    python3 install.py --game-dir DIR [--prefix WINEPREFIX]   # any other copy of the game

The existing ui/custom is renamed, never deleted. Maps and the icon sheets that
were in it are copied across so the map window and icons stay exactly as they
were. Refuses to run while the game is open: the client reads these files as it
goes and writes its own layout file at logout.
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_SHEET = re.compile(r'^((cbt|itm|skl|spl|wpn|wglg|wgsm)_\d+|brdr_0)\.bmp$', re.I)
LIVE_GAME = os.path.expanduser('~/Games/Blackthorn')
LIVE_PREFIX = os.path.expanduser('~/Library/Application Support/Blackthorn/macos-runtime/prefix')
LOCAL_GAME = os.path.expanduser('~/Games/Blackthorn-Local')   # tools/local-server/play-local.sh
SETTINGS_SUBDIR = 'drive_c/users/*/AppData/Roaming/Electronic Arts/Dark Age of Camelot/*'


def wine_prefix(game, given):
    """The Wine prefix whose character settings belong to this game folder.

    The live folder uses the launcher's prefix. Any other copy uses its own
    `<folder>-wine` prefix (as play-local.sh sets up), never the launcher's, so
    installing into a test copy cannot touch the live characters' layouts."""
    if given:
        return os.path.abspath(os.path.expanduser(given))
    if os.path.realpath(game) == os.path.realpath(LIVE_GAME):
        return LIVE_PREFIX
    own = game.rstrip('/') + '-wine'
    if os.path.isdir(own):
        return own
    sys.exit(f'No Wine prefix found for {game} (looked for {own}). Pass --prefix, --settings or --no-layout; nothing was changed.')
MARK = '.funk-ui'


def game_running(game):
    out = subprocess.run(['ps', '-axo', 'command'], capture_output=True, text=True).stdout
    needles = (os.path.join(game, 'game1127'), os.path.join(game, 'game1127').replace('/', '\\'))
    return any('game1127' in line and any(n.lower() in line.lower() for n in needles) for line in out.splitlines())


def say(dry, *a):
    print('would:' if dry else 'done: ', *a)


def set_panel(lines, key, x, y):
    """Move a window and mark it open, keeping every other field of its [Panels] line."""
    in_panels = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            f = s.split('=', 1)[1].split(',')
            if len(f) >= 3:
                f[0], f[1], f[2] = str(x), str(y), '1'
                lines[i] = f'{key}={",".join(f)}'
                return True
    return False


def panel(lines, key):
    in_panels = False
    for line in lines:
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            return s.split('=', 1)[1].split(',')
    return None


LAYOUT = 19                         # bump when window sizes change enough that saved positions no longer fit
COLUMN, PANE, GAP = 375, 600, 2     # the centre column (as wide as the client's quickbar), a side pane, the space between
BAR_W = COLUMN - 8
VITALS, VITALS_BAR_X = (BAR_W + 24, 82), 12          # its plate starts 8px in and 12px down, and is 70px tall
PING = (52, 24)
PET = (COLUMN, 80)                  # the pet bar stands on top of the column; its top 20px only hold its effects
TARGET, MENU, FLOAT, COMPASS = (COLUMN, 46), (292, 200), (COLUMN - PING[0], 24), (560, 64)
GROUP = (3 + 2 * 302, 3 + 4 * 44)        # two across, four down, as wide as a side pane; its bars start 3px in
MAP = (270, 270)                    # the map window: the map alone, as tall as the block
INVENTORY = (192, 448)              # the client's own character window (paperdoll and bag, saved as Stats): fixed size
STATS = (COLUMN, 80)                # the mini stats block (the client's Custom3 slot) is a piece of the centre column; Custom4 is its foot
DEATHS = ('dbs', 'deaths', 'rvr')   # a chat window of one of these names is the RvR deaths feed: its own window under Combat
CHAT_KEYS = ('ChatColors', 'SystemMessages', 'ChatChannels', 'IgnoreChatScrolling')   # [Chat]: one line of each per chat window
MIN_PANE = 312                      # the client's narrowest chat window: a side pane shrinks to fit a smaller screen, never below this
DEATHS_SHARE = 0.4                  # of the right-hand pane, the deaths feed's part
QUICKBAR_W, QUICK_PITCH = 375, 42   # the quickbar picture; bars stack flush
CHAT_FONT = (13, 15)                # chat text: the client's default size, and the size the cluster's windows are given instead
FOOT = 8                            # a quickbar's window is 50 tall and the client keeps all of it on screen: its picture ends this far up
# The chat tabs every character gets, besides Main, in the pane they belong to; a window by any of the other names
# counts as the tab and keeps its own settings.  New ones listen to these channels (indices into ChatChannelsN:
# the client's chat types) and system messages, and the last value says whether they ignore scrolling back.
TABS = (('DMs', ('dms', 'dm', 'tells'), 'chat', (0, 2, 15), (), 0),
        ('Guild', ('guild',), 'chat', (0, 4, 15), (), 1),
        ('Alliance', ('alliance',), 'chat', (0, 11, 15), (), 1),
        ('Combat', ('combat',), 'combat', (0, 15, 17, 18, 19, 21, 24, 28, 30, 31), (1, 2, 3, 5, 8, 12, 14, 15), 1),
        ('Loot', ('loot',), 'combat', (0, 15, 26), (10,), 1),
        ('XP/RP', ('xp/rp', 'rps', 'xp', 'rp'), 'combat', (0, 8, 15, 28), (12,), 1),
        ('Deaths', DEATHS, 'deaths', (0, 15, 21, 22, 32, 33, 34), (5, 6), 0))
TAB_PAD = '  '                      # around every name but Main (which must stay exactly that): wider tabs, easier to hit
SHARED = ('panels', 'chat')         # the sections of a character file that make up the layout
SOURCE_NOTE = 'funk-layout-source.txt'   # in the settings folder: the character whose layout the others take


def screen(d):
    w, h = 3440, 1440
    try:
        for line in open(os.path.join(d, 'user.dat'), encoding='latin-1'):
            k, _, v = line.strip().partition('=')
            if k == 'screen_width' and v.isdigit():
                w = int(v)
            elif k == 'screen_height' and v.isdigit():
                h = int(v)
    except OSError:
        pass
    return w, h


def move_panel(lines, key, x, y):
    """Move a window, keeping its open/closed state and every other field."""
    in_panels = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            f = s.split('=', 1)[1].split(',')
            if len(f) >= 2 and (f[0], f[1]) != (str(x), str(y)):
                f[0], f[1] = str(x), str(y)
                lines[i] = f'{key}={",".join(f)}'
                return True
    return False


def solid(lines, key):
    """Draw a window at full strength: the art already carries its own transparency."""
    in_panels = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            f = s.split('=', 1)[1].split(',')
            if len(f) == 5 and f[3].isdigit() and int(f[3]) < 100:
                f[3] = '100'
                lines[i] = f'{key}={",".join(f)}'
                return True
    return False


def place_blocks(lines, sw, sh, fallback):
    """Open the mini stats where its slot was last left (or at `fallback`) and close the slot the resists used to
    have: they are one block now (CustomN=x,y,alpha,scale,open)."""
    f = panel(lines, 'Custom3')
    g = panel(lines, 'Custom4')
    if not f or not g or len(f) != 5 or len(g) != 5:
        return False
    spot = lambda v: (int(v[0]), int(v[1])) if v[4] == '1' and v[0].lstrip('-').isdigit() and v[1].lstrip('-').isdigit() else None
    x, y = spot(f) or spot(g) or fallback       # where the stats were; else where the resists were, if only they were open
    x = max(0, min(x, sw - STATS[0] - 4))
    y = max(0, min(y, sh - STATS[1] - 4))
    new = {'Custom3': [str(x), str(y), '100', f[3], '1'], 'Custom4': g[:4] + ['0']}
    changed, in_panels = False, False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels:
            for key, fields in new.items():
                if s.lower().startswith(key.lower() + '=') and s != f'{key}={",".join(fields)}':
                    lines[i] = f'{key}={",".join(fields)}'
                    changed = True
    return changed


def close_panel(lines, key):
    """Close a window whose third field is its open flag (the stand-alone clock: the time is on the compass now)."""
    in_panels = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            f = s.split('=', 1)[1].split(',')
            if len(f) >= 3 and f[2] == '1':
                f[2] = '0'
                lines[i] = f'{key}={",".join(f)}'
                return True
    return False


def cluster(sw, sh, bars):
    """Where everything stands for `bars` open action bars (1-3): one solid block on the bottom edge, centred.
    The centre column is exactly as wide as the client's quickbar and reads, top to bottom: target, health,
    endurance and power, stats and resists, realm bar and connection lights, then the bars and a thin foot under
    them; each piece carries the same plate and they tile with nothing between them.  A pane exactly as tall as the column stands either side of it: chat
    on the left with the map between it and the column, the character window then combat over the RvR deaths feed on
    the right.  The character window is taller than the block; the group stands on the combat pane, level with its top.  A closed bar waits flush on top of the column: opened in game, it stacks there without
    anything else having to move.  Returns {name: (x, y) or (x, y, w, h)}."""
    bars = max(1, min(3, bars))
    cx = (sw - COLUMN) // 2
    inv = cx + COLUMN + GAP + (sw - COLUMN) % 2                 # the odd pixel goes in the right-hand gap
    pane = max(MIN_PANE, min(PANE, cx - 2 * GAP - MAP[0], sw - inv - INVENTORY[0] - GAP))   # narrower on a smaller screen
    left, right = cx - GAP - MAP[0] - GAP - pane, inv + INVENTORY[0] + GAP   # the map stands left of the column, the character window right of it
    q1 = sh - FOOT - QUICK_PITCH * bars
    fy = q1 - FLOAT[1]
    sy = fy - STATS[1]
    top = sy - 70 - TARGET[1]
    spots = {f'Quickbar{"" if k == 0 else k + 1}': (cx, q1 + QUICK_PITCH * k if k < bars else top - QUICK_PITCH * (k - bars + 1))
             for k in range(3)}
    gx, gy = min(right - 3, sw - GROUP[0]), min(sh - INVENTORY[1], top - GAP - (GROUP[1] - 3)) - 3   # on the combat pane, its top level with the character window's
    ch = (sh - top - GAP) * (10 - round(DEATHS_SHARE * 10)) // 10     # whole numbers: the same in every layout tool
    spots.update({'NewSummary': (cx - 8, sy - VITALS[1]), 'FloatTarget': (cx, top), 'FloatRealmXP': (cx, fy),
                  'LagMeter': (cx + COLUMN - PING[0], fy), 'Custom3': (cx, sy),
                  'MiniGroup': (gx, gy), 'Custom4': (cx, sh - FOOT), 'Stats': (inv, sh - INVENTORY[1]), 'MapWindow': (cx - GAP - MAP[0], sh - MAP[1]),
                  'MiniPet': (cx, top - PET[1]), 'TradeTimer': (cx, fy),
                  'chat': (left, top, pane, sh - top), 'combat': (right, top, pane, ch),
                  'deaths': (right, top + ch + GAP, pane, sh - top - ch - GAP)})
    return spots


def open_bars(lines):
    n = 0
    for key in ('Quickbar', 'Quickbar2', 'Quickbar3'):
        f = panel(lines, key)
        n += 1 if f and len(f) >= 3 and f[2] == '1' else 0
    return n


def set_field(lines, key, index, value):
    in_panels = False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            f = s.split('=', 1)[1].split(',')
            if len(f) > index and f[index] != str(value):
                f[index] = str(value)
                lines[i] = f'{key}={",".join(f)}'
                return True
    return False


def place_chat(lines, spots):
    """Main and its tabs take the chat pane; Combat and whatever is tabbed in with it take the top of the pane on the
    right, and the RvR deaths feed (a window called DBs, Deaths or RvR, tabbed anywhere) its own window under them.
    A window the player keeps somewhere else is left alone.  Text smaller than the client's large size grows to it.
    Any tab of TABS the character lacks is made, taking Main's colours, text size and strength; names but Main's
    are padded so their tabs are wider.

    The client hangs every tab on the nearest window listed before it, so the windows are put in that order:
    Main and its tabs, anything else, Combat and its tabs, the deaths feed last.  A window's settings in [Chat]
    are numbered with it and move along: the chat lines are written anew where the first of them stood."""
    rows = {}
    for i, line in enumerate(lines):
        m = re.match(r'\s*ChatWindow(\d+)=(.*)$', line)
        if m:
            f = m.group(2).split(',')
            if len(f) >= 11 and all(v.lstrip('-').isdigit() for v in f[1:5]):
                rows[int(m.group(1))] = (i, f)
    if 0 not in rows:
        return False
    settings, key_lines = {}, []
    for i, line in enumerate(lines):
        m = re.match(r'\s*(%s)(\d+)=(.*)$' % '|'.join(CHAT_KEYS), line)
        if m:
            key_lines.append(i)
            settings.setdefault(int(m.group(2)), {})[m.group(1)] = m.group(3)
    # A window is a head (its 11th field is 1) followed by its tabs.  Tabs keep stale corners in the file once the
    # window is dragged in game, so the grouping goes by order, never by position.
    groups = []
    for n, (i, f) in sorted(rows.items()):
        if not groups or f[10] == '1':
            groups.append([])
        groups[-1].append((f, settings.get(n, {})))
    name = lambda f: f[0].strip().lower()
    home = {a: pane for tab, aliases, pane, *_ in TABS for a in aliases}     # a standard tab goes to its pane, from anywhere
    first, rest, right, feed = [], [], [], []
    parts, seen = {'chat': first, 'combat': right, 'deaths': feed}, set()
    for k, members in enumerate(groups):
        head = name(members[0][0])
        group = first if k == 0 else right if head == 'combat' else feed if head in DEATHS else rest
        for j, (f, st) in enumerate(members):
            pane = home.get(name(f)) if (k, j) != (0, 0) else 'chat'
            tab = next((t[0] for t in TABS if name(f) in t[1]), name(f))
            if pane and tab not in seen:
                seen.add(tab)
                parts[pane].append([f, st, pane])
            else:
                pane = next((p for p, part in parts.items() if part is group), None)
                group.append([f, st, pane])
    have = {name(e[0]) for part in (first, rest, right, feed) for e in part}
    main_f, main_st = first[0][0], first[0][1]
    for tab, aliases, pane, channels, system, scroll in TABS:
        if any(a in have for a in aliases):
            continue
        f = [tab] + list(main_f[1:8]) + ['0', '0', '0'] + list(main_f[11:])
        st = {}
        if 'ChatColors' in main_st:
            st['ChatColors'] = main_st['ChatColors']
        for key, on, size in (('SystemMessages', system, 16), ('ChatChannels', channels, 65)):
            n = len(main_st[key].split(',')) if key in main_st else size
            st[key] = ','.join('1' if c in on else '0' for c in range(n))
        st['IgnoreChatScrolling'] = str(scroll)
        parts[pane].append([f, st, pane])
        have.add(tab.lower())
    right.sort(key=lambda e: name(e[0]) != 'combat')       # Combat heads its pane
    for part in (first, right, feed):                      # one head and one shown tab per window
        for j, e in enumerate(part):
            e[0] = list(e[0])
            e[0][10] = '1' if j == 0 else '0'
            if j and e[0][8] == '1' and any(x[0][8] == '1' for x in part[:j]):
                e[0][8] = '0'
        if part and not any(e[0][8] == '1' for e in part):
            part[0][0][8] = '1'
        if part:
            part[0][0][9] = '0'
    order = first + rest + right + feed
    rect = {'chat': spots['chat'], 'combat': spots['combat'], 'deaths': spots['deaths']}
    windows, chat = [], []
    for n, (f, st, pane) in enumerate(order):
        g = list(f)
        g[0] = 'Main' if name(g) == 'main' else TAB_PAD + g[0].strip() + TAB_PAD
        if pane:
            g[1:5] = [str(v) for v in rect[pane]]
            if g[7].isdigit() and int(g[7]) < CHAT_FONT[1]:
                g[7] = str(CHAT_FONT[1])
        windows.append(f'ChatWindow{n}=' + ','.join(g))
        chat += [f'{key}{n}={st[key]}' for key in CHAT_KEYS if key in st]
    old = list(lines)
    at_w, at_c = min(i for i, f in rows.values()), (key_lines[0] if key_lines else None)
    drop = {i for i, f in rows.values()} | set(key_lines)
    out = []
    for i, line in enumerate(old):
        if i == at_w:
            out += windows
        if i == at_c:
            out += chat
        if i not in drop:
            out.append(line)
            if at_c is None and line.strip().lower() == '[chat]':
                out += chat
                at_c = -1
    if at_c is None:
        out += ['[Chat]'] + chat
    lines[:] = out
    return lines != old


def place_cluster(lines, sw, sh, bars=None):
    """Stand every window of the cluster in its place.  `bars` also opens that many action bars and closes the
    rest; without it the bars that are open now decide.  Bars are counted from the first: one open bar is bar 1."""
    if bars is None:
        bars = max(1, open_bars(lines))
    spots = cluster(sw, sh, bars)
    changed = []
    for k, key in enumerate(('Quickbar', 'Quickbar2', 'Quickbar3')):
        changed += [move_panel(lines, key, *spots[key]), set_field(lines, key, 2, 1 if k < bars else 0)]
    for key in ('NewSummary', 'FloatTarget', 'FloatRealmXP', 'LagMeter', 'MiniGroup', 'TradeTimer'):   # the countdown stands over the realm row
        changed.append(move_panel(lines, key, *spots[key]))
    changed += [move_panel(lines, 'MiniPet', *spots['MiniPet']), solid(lines, 'MiniPet')]
    # the level bar stands exactly where the realm bar does: switch one off and the other on and nothing moves.
    # This server has no champion levels, so that bar is closed.
    changed += [move_panel(lines, 'FloatLevelXP', *spots['FloatRealmXP']), move_panel(lines, 'FloatChampXP', *spots['FloatRealmXP']),
                close_panel(lines, 'FloatChampXP')]
    st = panel(lines, 'Custom3')
    if st and len(st) == 5:
        changed += [move_panel(lines, 'Custom3', *spots['Custom3']), set_field(lines, 'Custom3', 4, 1)]
    ft = panel(lines, 'Custom4')
    if ft and len(ft) == 5:                        # CustomN=x,y,alpha,scale,open
        changed += [move_panel(lines, 'Custom4', *spots['Custom4']), set_field(lines, 'Custom4', 2, 100), set_field(lines, 'Custom4', 4, 1)]
    changed += [move_panel(lines, 'Stats', *spots['Stats']), set_field(lines, 'Stats', 2, 1)]
    changed.append(move_panel(lines, 'MapWindow', *spots['MapWindow']))       # flush with the chat, on the bottom edge
    changed.append(place_chat(lines, spots))
    return any(changed)


def place_all(lines, sw, sh, bars):
    """A whole layout from nothing, for `bars` action bars: what layout.bat does on Windows
    (release/layout.ps1).  This is its reference: scripts/layout_parity.py runs both and compares the files.
    Besides the cluster it shows the pieces the block is made of, draws them at full strength, centres the compass
    on the top edge, closes the stand-alone clock, and adds the two CustomN lines if the client never wrote them.
    Returns whether a chat window named Combat was found."""
    spots = cluster(sw, sh, bars)
    place_cluster(lines, sw, sh, bars)
    for key in ('NewSummary', 'FloatTarget', 'LagMeter'):
        set_field(lines, key, 2, 1)
    is_open = lambda key: (panel(lines, key) or ['', '', '0'])[2] == '1'
    if not is_open('FloatLevelXP') and not is_open('FloatRealmXP'):
        set_field(lines, 'FloatRealmXP', 2, 1)
    for key in ('NewSummary', 'FloatTarget', 'MiniGroup', 'MiniPet', 'FloatRealmXP', 'FloatLevelXP'):
        solid(lines, key)
    move_panel(lines, 'Compass', (sw - COMPASS[0]) // 2, 0)
    set_field(lines, 'TimeDisplay', 2, 0)
    for key in ('Custom3', 'Custom4'):
        f = panel(lines, key)
        if f and len(f) == 5:
            set_field(lines, key, 2, 100)
        elif not f:
            last, in_panels = -1, False
            for i, line in enumerate(lines):
                s = line.strip()
                if s.startswith('['):
                    in_panels = s.lower() == '[panels]'
                elif in_panels and s:
                    last = i
            if last >= 0:
                lines.insert(last + 1, f'{key}={spots[key][0]},{spots[key][1]},100,100,1')
    names = {m.group(1).strip().lower(): m.group(2).split(',')[:2] for m in (re.match(r'\s*ChatWindow\d+=([^,]*),(.*)$', l) for l in lines) if m}
    main = next((m.group(1).split(',')[:2] for m in (re.match(r'\s*ChatWindow0=[^,]*,(.*)$', l) for l in lines) if m), None)
    return 'combat' in names and names['combat'] != main


def characters(d):
    """Names in the client's own character list (char.bin holds, per character: name, code, zone, code, name)."""
    try:
        raw = open(os.path.join(d, 'char.bin'), 'rb').read()
    except OSError:
        return []
    s = [m.group().decode('latin-1') for m in re.finditer(rb'[\x20-\x7e]{3,}', raw)]
    names = []
    for i in range(len(s) - 4):
        if s[i] == s[i + 4] and s[i + 1] == s[i + 3] and re.fullmatch(r'[A-Za-z]{3,24}', s[i]) and s[i] not in names:
            names.append(s[i])
    return names


def section(lines, name):
    """(start, end) of [name] in lines, header included; None if it is not there."""
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith('['):
            if start is not None:
                return start, i
            if s.lower() == f'[{name}]':
                start = i
    return (start, len(lines)) if start is not None else None


def share_layout(settings_dirs, dry, stamp, source=None):
    """Every character gets the window layout and chat set-up of one source character, so a window only has to be
    arranged once.  The source is `source` if given, else the one remembered in SOURCE_NOTE, else the character
    the skin was first arranged on (the oldest .pre-funkui copy).  Never simply the last one played: a new
    character's default layout would then overwrite the arranged one.  Characters that have never logged in get a
    file holding just those sections; the client fills in the rest.  Quickbars, macros and key binds stay per
    character."""
    for d in settings_dirs:
        files = [f for f in glob.glob(os.path.join(d, '*.ini')) if re.fullmatch(r'.+-\d+\.ini', os.path.basename(f))]
        if not files:
            continue
        note = os.path.join(d, SOURCE_NOTE)
        want = source or (open(note).read().strip() if os.path.exists(note) else None)
        master = next((f for f in files if want and os.path.basename(f)[:-4].rsplit('-', 1)[0].lower() == want.lower()), None)
        if source and not master:
            print(f'no settings file for a character called {source} in {d}; nothing shared')
            continue
        if not master:
            firsts = [f for f in files if os.path.exists(f + '.pre-funkui')]
            master = min(firsts, key=lambda f: os.path.getmtime(f + '.pre-funkui')) if firsts else max(files, key=os.path.getmtime)
        older = os.path.getmtime(master) - 1                  # files written here must never look more recently played
        stem, suffix = re.fullmatch(r'(.+)(-\d+)\.ini', os.path.basename(master)).groups()
        raw = open(master, 'rb').read().decode('latin-1')
        nl = '\r\n' if '\r\n' in raw else '\n'
        src = raw.split(nl)
        blocks = {}
        for name in SHARED:
            span = section(src, name)
            if span:
                block = src[span[0]:span[1]]
                while block and not block[-1].strip():
                    block.pop()
                blocks[name] = block
        if not blocks:
            continue
        if not dry:
            open(note, 'w').write(stem + '\n')
        names = {os.path.basename(f)[:-4] for f in files} | {n + suffix for n in characters(d)}
        for target in sorted(names - {stem + suffix}):
            path = os.path.join(d, target + '.ini')
            if os.path.exists(path):
                traw = open(path, 'rb').read().decode('latin-1')
                tnl = '\r\n' if '\r\n' in traw else '\n'
                lines = traw.split(tnl)
                for name, block in blocks.items():
                    span = section(lines, name)
                    if span:
                        old = lines[span[0]:span[1]]
                        blank = 0
                        while blank < len(old) and not old[len(old) - 1 - blank].strip():
                            blank += 1
                        lines[span[0]:span[1]] = block + [''] * blank       # the gap after the section stays as it was
                    else:
                        lines = block + [''] + lines
                out = tnl.join(lines)
                if out == traw:
                    continue
                say(dry, f'give {target} the layout of {stem} (copy kept as {target}.ini.before-share-{stamp})')
                if not dry:
                    shutil.copy2(path, f'{path}.before-share-{stamp}')
                    open(path, 'wb').write(out.encode('latin-1'))
                    os.utime(path, (older, older))
            else:
                say(dry, f'start {target} with the layout of {stem}')
                if not dry:
                    open(path, 'wb').write((nl.join(sum((b + [''] for b in blocks.values()), [])).rstrip(nl) + nl).encode('latin-1'))
                    os.utime(path, (older, older))


def keep_on_screen(lines, key, size, sw, sh):
    f = panel(lines, key)
    if not f or len(f) < 2 or not (f[0].lstrip('-').isdigit() and f[1].lstrip('-').isdigit()):
        return False
    x = max(0, min(int(f[0]), sw - size[0] - 4))
    y = max(0, min(int(f[1]), sh - size[1] - 4))
    return move_panel(lines, key, x, y)


def shift_panel(lines, key, dx, dy, size, sw, sh):
    """Nudge a window from wherever the player left it, staying on screen."""
    f = panel(lines, key)
    if not f or len(f) < 2 or not (f[0].lstrip('-').isdigit() and f[1].lstrip('-').isdigit()):
        return False
    x = max(0, min(int(f[0]) + dx, sw - size[0] - 4))
    y = max(0, min(int(f[1]) + dy, sh - size[1] - 4))
    return move_panel(lines, key, x, y)


def layout(settings_dirs, dry, have=0, bars=None):
    """Place the windows whose size or content changed since layout version `have`; everything else stays where
    the player put it.  From nothing: vitals centred over the first quickbar, target stacked on top, compass top
    centre, mini stats and resists beside the vitals.  From layout 3: the target, compass and floating bars keep
    their bar where it was although their windows changed size."""
    for d in settings_dirs:
        sw, sh = screen(d)
        for ini in sorted(glob.glob(os.path.join(d, '*.ini'))):
            raw = open(ini, 'rb').read().decode('latin-1')
            nl = '\r\n' if '\r\n' in raw else '\n'
            lines = raw.split(nl)
            q = panel(lines, 'Quickbar')
            if not q or len(q) < 2 or not q[0].lstrip('-').isdigit():
                continue
            changed = []
            if have < 3:
                qx, qy = int(q[0]), int(q[1])
                bar_x = qx + QUICKBAR_W // 2 - BAR_W // 2
                vx = max(0, min(bar_x - VITALS_BAR_X, sw - VITALS[0]))
                vy = max(TARGET[1] + 8, qy - VITALS[1] + 7)
                changed += [set_panel(lines, 'NewSummary', vx, vy),
                            set_panel(lines, 'FloatTarget', vx + VITALS_BAR_X, vy + 12 - TARGET[1] - 2),
                            move_panel(lines, 'Compass', (sw - COMPASS[0]) // 2, 40),
                            keep_on_screen(lines, 'MiniGroup', GROUP, sw, sh),
                            keep_on_screen(lines, 'InterfaceElements', MENU, sw, sh)]
                changed += [keep_on_screen(lines, k, FLOAT, sw, sh) for k in ('FloatLevelXP', 'FloatRealmXP', 'FloatChampXP')]
                changed += [solid(lines, k) for k in ('NewSummary', 'FloatTarget', 'MiniGroup')]
                changed.append(place_blocks(lines, sw, sh, (vx + VITALS[0] + 16, vy - 15)))
                changed.append(close_panel(lines, 'TimeDisplay'))
            elif have < 4:
                changed.append(shift_panel(lines, 'FloatTarget', 0, 28, TARGET, sw, sh))      # its bar used to sit 28px down the window
                changed.append(shift_panel(lines, 'Compass', -(512 - 64) // 2, -24, COMPASS, sw, sh))
                changed += [shift_panel(lines, k, -49, 22, FLOAT, sw, sh) for k in ('FloatLevelXP', 'FloatRealmXP', 'FloatChampXP')]
            if 3 <= have < 5:                      # stats and resists merged into Custom3; the menu shrank
                changed.append(place_blocks(lines, sw, sh, (0, 0)))
                changed.append(keep_on_screen(lines, 'InterfaceElements', MENU, sw, sh))
            if 3 <= have < 6:                      # the compass became a wider tape with the time under it
                changed.append(shift_panel(lines, 'Compass', -(COMPASS[0] - 512) // 2, 0, COMPASS, sw, sh))
                changed.append(close_panel(lines, 'TimeDisplay'))
            if have < 17 or bars:                   # the block under the character, cut to the quickbar (17: stats moved into the column, deaths feed)
                changed.append(place_cluster(lines, sw, sh, bars))
            else:
                if have < 19:                      # the countdown became a row of the centre column, over the realm row
                    changed.append(move_panel(lines, 'TradeTimer', *cluster(sw, sh, max(1, open_bars(lines)))['TradeTimer']))
                if have < 18:                      # the chat tabs: any missing are made, names padded
                    changed.append(place_chat(lines, cluster(sw, sh, max(1, open_bars(lines)))))
                if have < 13:                      # the pet became a bar as wide as the column: it stands on top of it
                    spot = cluster(sw, sh, max(1, open_bars(lines)))['MiniPet']
                    changed += [move_panel(lines, 'MiniPet', *spot), solid(lines, 'MiniPet')]
                rp = panel(lines, 'FloatRealmXP')
                if have < 14 and rp and len(rp) >= 2:   # the level bar goes wherever the realm bar is now; no champion bar
                    changed += [move_panel(lines, 'FloatLevelXP', rp[0], rp[1]), move_panel(lines, 'FloatChampXP', rp[0], rp[1]),
                                close_panel(lines, 'FloatChampXP')]
                if have < 16:                      # wider side panes, larger chat text (15 missed tabs sharing the combat pane); a group block in the way steps aside
                    spots = cluster(sw, sh, max(1, open_bars(lines)))
                    changed.append(place_chat(lines, spots))
                    g = panel(lines, 'MiniGroup')
                    if g and len(g) >= 2 and g[0].lstrip('-').isdigit() and g[1].lstrip('-').isdigit():
                        gx, gy = int(g[0]), int(g[1])
                        if spots['combat'][0] <= gx < spots['MiniGroup'][0] and gy + GROUP[1] > spots['combat'][1]:
                            changed.append(move_panel(lines, 'MiniGroup', spots['MiniGroup'][0], gy))
            if have < 11:                          # the tape lost its bearing number: centred, flush on the top edge
                changed.append(move_panel(lines, 'Compass', (sw - COMPASS[0]) // 2, 0))
            if not any(changed):
                continue
            backup = ini + '.pre-funkui'
            say(dry, f'place windows in {os.path.basename(ini)} (first copy kept as {os.path.basename(backup)})')
            if not dry:
                if not os.path.exists(backup):
                    shutil.copy2(ini, backup)
                open(ini, 'wb').write(nl.join(lines).encode('latin-1'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', '--game-dir', dest='game', default=LIVE_GAME, help='game folder to install into (default: the live one)')
    ap.add_argument('--local', action='store_true', help=f'install into the local test copy, {LOCAL_GAME}')
    ap.add_argument('--prefix', help='Wine prefix holding that folder\'s character settings (default: the launcher\'s for the live folder, else <game folder>-wine)')
    ap.add_argument('--dist', default=os.path.join(HERE, 'dist', 'custom'))
    ap.add_argument('--settings', action='append', help='character settings folder (default: found in the launcher runtime)')
    ap.add_argument('--no-layout', action='store_true', help='leave saved window positions alone')
    ap.add_argument('--restore', action='store_true')
    ap.add_argument('--share-layout', action='store_true', help='only copy the source character\'s window layout to every other character')
    ap.add_argument('--from', dest='source', help='with --share-layout: the character to copy from (remembered for later runs)')
    ap.add_argument('--bars', type=int, choices=(1, 2, 3), help='only: show this many action bars and re-place the cluster around them')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    dry = args.dry_run
    game = os.path.abspath(os.path.expanduser(LOCAL_GAME if args.local else args.game))
    if not os.path.isdir(game):
        sys.exit(f'{game} does not exist; nothing was changed.')
    ui = os.path.join(game, 'ui')
    custom = os.path.join(ui, 'custom')
    if args.settings:
        settings = args.settings
    elif args.no_layout and not (args.share_layout or args.bars or args.restore):
        settings = []
    else:
        prefix = wine_prefix(game, args.prefix)
        settings = [d for d in glob.glob(os.path.join(glob.escape(prefix), SETTINGS_SUBDIR)) if os.path.isdir(d)]
    if game != os.path.realpath(LIVE_GAME):
        print(f'Game folder: {game}')
        print('Character settings: ' + (', '.join(settings) or 'none yet (no character has logged in there)'))
    if game_running(game):
        sys.exit('The game is running from this folder. Close it first; nothing was changed.')
    stamp = time.strftime('%Y%m%d-%H%M%S')

    if args.share_layout:
        share_layout(settings, dry, stamp, args.source)
        print('Dry run only; nothing was changed.' if dry else 'Layout shared.')
        return

    if args.bars:
        layout(settings, dry, LAYOUT, args.bars)
        share_layout(settings, dry, stamp)
        print('Dry run only; nothing was changed.' if dry else f'Cluster placed for {args.bars} action bar(s).')
        return

    if args.restore:
        backups = sorted(glob.glob(os.path.join(ui, 'custom.before-funk-*')))
        if not backups:
            sys.exit('No replaced folder found to restore.')
        say(dry, f'move {custom} aside as custom.funk-removed-{stamp}')
        say(dry, f'bring back {os.path.basename(backups[-1])} as custom')
        if not dry:
            if os.path.exists(custom):
                os.rename(custom, os.path.join(ui, f'custom.funk-removed-{stamp}'))
            os.rename(backups[-1], custom)
        for d in settings:
            for b in glob.glob(os.path.join(d, '*.ini.pre-funkui')):
                say(dry, f'restore {os.path.basename(b)[:-11]}')
                if not dry:
                    shutil.copy2(b, b[:-11])
                    os.remove(b)
        return

    if not os.path.exists(os.path.join(args.dist, 'funk', 'atlas.tga')):
        sys.exit(f'{args.dist} is not a built Funk UI; run build.py first.')
    check = subprocess.run([sys.executable, os.path.join(HERE, 'scripts', 'validate.py'), args.dist, '--game', game], capture_output=True, text=True)
    if check.returncode:
        sys.exit('The build does not validate; not installing.\n' + check.stdout[-1500:])

    source = None                       # where maps and icon sheets come from
    have = 0                            # layout version of the Funk UI being replaced: its window moves are kept
    if os.path.isdir(custom):
        try:
            m = re.search(r'^layout=(\d+)', open(os.path.join(custom, MARK)).read(), re.M)
            have = int(m.group(1)) if m else 0
        except OSError:
            pass
        kept = os.path.join(ui, f'custom.before-funk-{stamp}' if not os.path.exists(os.path.join(custom, MARK)) else f'custom.funk-previous-{stamp}')
        say(dry, f'rename ui/custom to {os.path.basename(kept)}')
        if not dry:
            os.rename(custom, kept)
        source = custom if dry else kept
    say(dry, f'copy {args.dist} to ui/custom')
    if not dry:
        shutil.copytree(args.dist, custom)
        open(os.path.join(custom, MARK), 'w').write(f'Funk UI, installed {stamp}\nlayout={LAYOUT}\n')
    if source:
        maps = next((os.path.join(source, n) for n in os.listdir(source) if n.lower() == 'maps' and os.path.isdir(os.path.join(source, n))), None)
        ships = {n.lower() for n in os.listdir(args.dist)}          # the skin brings its own maps and icons: those win
        if maps and 'maps' not in ships:
            say(dry, f'carry over {os.path.basename(maps)}/ ({len(os.listdir(maps))} files)')
            if not dry:
                shutil.copytree(maps, os.path.join(custom, os.path.basename(maps)))
        sheets = sorted(n for n in os.listdir(source) if ICON_SHEET.match(n) and n.lower() not in ships)
        if sheets:
            say(dry, f'carry over {len(sheets)} icon sheets')
        if not dry:
            for n in sheets:
                shutil.copy2(os.path.join(source, n), os.path.join(custom, n))
    if have >= LAYOUT:
        say(dry, 'window positions left as they are (already placed for this layout)')
    elif not args.no_layout:
        layout(settings, dry, have)
    if not args.no_layout:
        share_layout(settings, dry, stamp)
    if dry:
        print('Dry run only; nothing was changed.')
    elif os.path.realpath(game) == os.path.realpath(LOCAL_GAME):
        print('Installed. Start it with tools/local-server/play-local.sh (or log out to character select and back in).')
    else:
        print('Installed. Start the game from the launcher as usual.')


if __name__ == '__main__':
    main()
