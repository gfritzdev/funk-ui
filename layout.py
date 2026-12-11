#!/usr/bin/env python3
"""Funk UI layout, for Linux and macOS (Windows: use layout.bat instead).

    python3 layout.py                      # asks how many action bars, finds your character files
    python3 layout.py --bars 2             # 1, 2 or 3
    python3 layout.py --settings DIR       # the folder with your character .ini files, if it is not found

Run it with the game closed.  It stands the windows of the centre cluster in their places for 1, 2 or 3 action
bars: chat and the map on the left, the column (pet, target, vitals, stats, realm bar, action bars) in the middle,
the character window, then combat over the RvR deaths feed with the group on top of it, on the right.  It changes window positions in your character files and nothing
else, and copies every file before it touches it.

The character files live inside the Wine prefix the game runs in:
    <prefix>/drive_c/users/<you>/AppData/Roaming/Electronic Arts/Dark Age of Camelot/Blackthorn

This file is generated from the installer in https://github.com/gfritzdev/funk-ui (scripts/make_layout.py).
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

# ---- sizes of the skin's windows, and where each one stands (from install.py)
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


def panel(lines, key):
    in_panels = False
    for line in lines:
        s = line.strip()
        if s.startswith('['):
            in_panels = s.lower() == '[panels]'
        elif in_panels and s.lower().startswith(key.lower() + '='):
            return s.split('=', 1)[1].split(',')
    return None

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

def open_bars(lines):
    n = 0
    for key in ('Quickbar', 'Quickbar2', 'Quickbar3'):
        f = panel(lines, key)
        n += 1 if f and len(f) >= 3 and f[2] == '1' else 0
    return n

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


TAIL = ('drive_c', 'users', '*', 'AppData', 'Roaming', 'Electronic Arts', 'Dark Age of Camelot', 'Blackthorn')
PREFIXES = (                      # where a Wine prefix usually is; $WINEPREFIX is looked at first
    '~/.wine',
    '~/Library/Application Support/Blackthorn/macos-runtime/prefix',      # the Blackthorn launcher on macOS
    '~/Games/*', '~/Games/*/prefix',                                      # Lutris
    '~/.local/share/bottles/bottles/*', '~/.var/app/com.usebottles.bottles/data/bottles/bottles/*',
    '~/.steam/steam/steamapps/compatdata/*/pfx', '~/.local/share/Steam/steamapps/compatdata/*/pfx',
)
NEED_W = 2 * (MIN_PANE + 2 * GAP + MAP[0]) + COLUMN     # the side with the map is the wider one


def launcher_prefixes():
    """The Wine prefix set in the Blackthorn launcher on Linux, if there is one."""
    out = []
    xdg = os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config')
    for name in ('bt-launcher', 'com.blackthorn'):
        try:
            p = (json.load(open(os.path.join(xdg, name, 'config.json'), encoding='utf-8')).get('uiOptions') or {}).get('linuxWinePrefix')
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(p, str) and p.strip():
            out.append(p.strip())
    return out


def find_settings():
    found, seen = [], set()
    prefixes = ([os.environ['WINEPREFIX']] if os.environ.get('WINEPREFIX') else []) + launcher_prefixes() + list(PREFIXES)
    patterns = [os.path.join(os.path.expanduser(p), *TAIL) for p in prefixes]
    if os.environ.get('APPDATA'):
        patterns.append(os.path.join(os.environ['APPDATA'], 'Electronic Arts', 'Dark Age of Camelot', 'Blackthorn'))
    for pattern in patterns:
        for d in sorted(glob.glob(pattern)):
            real = os.path.realpath(d)
            if real not in seen and os.path.isdir(d) and glob.glob(os.path.join(d, '*.ini')):
                seen.add(real)
                found.append(d)
    return found


def game_running():
    try:
        cmd = ['tasklist'] if os.name == 'nt' else ['ps', '-eo', 'args']
        out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True).stdout
    except OSError:
        return False
    return any('game1127' in line.lower() and 'layout.py' not in line for line in out.splitlines())


def resolution(d):
    w = h = 0
    try:
        for line in open(os.path.join(d, 'user.dat'), encoding='latin-1'):
            k, _, v = line.strip().partition('=')
            if k.strip() == 'screen_width' and v.strip().isdigit():
                w = int(v)
            elif k.strip() == 'screen_height' and v.strip().isdigit():
                h = int(v)
    except OSError:
        pass
    return w, h


def ask(question):
    try:
        return input(question).strip()
    except EOFError:
        print()
        stop('No answer (not run from a terminal?). Nothing was changed.')


def stop(message):
    print(message)
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description='Place the Funk UI windows for 1, 2 or 3 action bars.')
    ap.add_argument('--bars', type=int, choices=(1, 2, 3))
    ap.add_argument('--settings', help='the folder with your character .ini files')
    ap.add_argument('--width', type=int, default=0, help='game resolution, if user.dat does not have it')
    ap.add_argument('--height', type=int, default=0)
    ap.add_argument('--yes', action='store_true', help='do not ask before writing')
    args = ap.parse_args()
    print('Funk UI layout\n')
    if game_running():
        stop('The game is running. Close it first: it saves its own window positions when you log out,\n'
             'which would undo this. Nothing was changed.')

    d = args.settings and os.path.expanduser(args.settings)
    if not d:
        found = find_settings()
        if not found:
            stop('No Blackthorn character files were found in the usual Wine prefixes.\n'
                 'Find the folder that holds your <Name>-<number>.ini files:\n'
                 '  <prefix>/drive_c/users/<you>/AppData/Roaming/Electronic Arts/Dark Age of Camelot/Blackthorn\n'
                 'and run:  python3 layout.py --settings "<that folder>"\n'
                 '(Log in with a character once first if you never have.)  Nothing was changed.')
        d = found[0]
        if len(found) > 1:
            print('Folders with character files:')
            for i, f in enumerate(found, 1):
                print(f'  {i}. {f}')
            pick = ask('Number of the folder to use (Enter to cancel): ')
            if not pick.isdigit() or not 1 <= int(pick) <= len(found):
                stop('Cancelled. Nothing was changed.')
            d = found[int(pick) - 1]
    if not os.path.isdir(d):
        stop(f'Folder not found: {d}')
    print(f'Character files: {d}')
    files = []
    for ini in sorted(glob.glob(os.path.join(d, '*.ini'))):
        raw = open(ini, 'rb').read().decode('latin-1')
        nl = '\r\n' if '\r\n' in raw else '\n'
        lines = raw.split(nl)
        if panel(lines, 'Quickbar'):
            files.append((ini, raw, nl, lines))
    if not files:
        stop('No character files with saved windows were found. Log in with a character once, log out, and run this again.')

    sw, sh = args.width, args.height
    if sw <= 0 or sh <= 0:
        sw, sh = resolution(d)
    if sw <= 0 or sh <= 0:
        m = re.match(r'(\d+)\s*[xX]\s*(\d+)$', ask('Game resolution, for example 2560x1440: '))
        if not m:
            stop('That is not a resolution. Nothing was changed.')
        sw, sh = int(m.group(1)), int(m.group(2))
    print(f'Game resolution: {sw} x {sh}')
    if sw < NEED_W or sh < 600:
        stop(f'The block is {NEED_W} pixels wide and does not fit this resolution. Nothing was changed;\nplace the windows by hand.')

    bars = args.bars
    if not bars:
        typed = ask('How many action bars do you use (1, 2 or 3)? ')
        if typed not in ('1', '2', '3'):
            stop('Cancelled. Nothing was changed.')
        bars = int(typed)

    print('\nCharacters: ' + ', '.join(os.path.basename(f[0])[:-4] for f in files))
    print(f'The cluster will be placed for {bars} action bar(s). A copy of each file is kept next to it.')
    if not args.yes and not ask('Go ahead? (y/n) ').lower().startswith('y'):
        stop('Cancelled. Nothing was changed.')

    stamp = time.strftime('%Y%m%d-%H%M%S')
    no_combat, wrote = [], 0
    for ini, raw, nl, lines in files:
        name = os.path.basename(ini)
        if not place_all(lines, sw, sh, bars):
            no_combat.append(name[:-4])
        text = nl.join(lines)
        if text == raw:
            print(f'  {name}: already in place')
            continue
        shutil.copy2(ini, f'{ini}.before-funk-layout-{stamp}')
        open(ini, 'wb').write(text.encode('latin-1'))
        wrote += 1
        print(f'  {name}: placed')
    print('\nDone. Start the game.' if wrote else '\nEverything was already in place.')
    if no_combat:
        print('\nNo chat window named Combat for: ' + ', '.join(no_combat) + '.\n'
              'The space above the stats is meant for it: make a chat window called Combat in game, log out,\n'
              'and run this again.')
    if wrote:
        print(f'To undo: copy a .before-funk-layout-{stamp} file back over the .ini it was made from.')


if __name__ == '__main__':
    main()
