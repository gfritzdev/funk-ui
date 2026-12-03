#!/usr/bin/env python3
"""Funk UI layout, for Linux and macOS (Windows: use layout.bat instead).

    python3 layout.py                      # asks how many action bars, finds your character files
    python3 layout.py --bars 2             # 1, 2 or 3
    python3 layout.py --settings DIR       # the folder with your character .ini files, if it is not found

Run it with the game closed.  It stands the windows of the centre cluster in their places for 1, 2 or 3 action
bars: chat on the left, the column (pet, target, vitals, realm bar, action bars) in the middle, combat log over
the stats on the right, the group beside it.  It changes window positions in your character files and nothing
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
LAYOUT = 16                         # bump when window sizes change enough that saved positions no longer fit
COLUMN, PANE, GAP = 375, 520, 2     # the centre column (as wide as the client's quickbar), a side pane, the space between
BAR_W = COLUMN - 8
VITALS, VITALS_BAR_X = (BAR_W + 24, 82), 12          # its plate starts 8px in and 12px down, and is 70px tall
PING = (52, 24)
PET = (COLUMN, 80)                  # the pet bar stands on top of the column; its top 20px only hold its effects
TARGET, MENU, FLOAT, COMPASS = (COLUMN, 46), (292, 200), (COLUMN - PING[0], 24), (560, 64)
GROUP = (3 + 2 * 217, 3 + 4 * 46)        # two across, four down; its bars start 3px in
STATS = (PANE, 100)                 # the mini stats block lives in the client's Custom3 slot; Custom4 is no longer used
QUICKBAR_W, QUICK_PITCH = 375, 42   # the quickbar picture; bars stack flush
CHAT_FONT = (13, 15)                # chat text: the client's default size, and the size the cluster's windows are given instead
FOOT = 8                            # a quickbar's window is 50 tall and the client keeps all of it on screen: its picture ends this far up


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
    endurance and power, realm bar and connection lights, then the bars and a thin foot under
    them; each piece carries the same plate and they tile with nothing between them.  A pane exactly as tall as the column stands either side of it: chat
    on the left, combat over the mini stats on the right.  The group block stands to the right of the cluster,
    level with its top.  A closed bar waits flush on top of the column: opened in game, it stacks there without
    anything else having to move.  Returns {name: (x, y) or (x, y, w, h)}."""
    bars = max(1, min(3, bars))
    cx = (sw - COLUMN) // 2
    left, right = cx - GAP - PANE, cx + COLUMN + GAP + (sw - COLUMN) % 2      # the odd pixel goes in the right-hand gap: equal margins
    q1 = sh - FOOT - QUICK_PITCH * bars
    fy = q1 - FLOAT[1]
    top = fy - 70 - TARGET[1]
    spots = {f'Quickbar{"" if k == 0 else k + 1}': (cx, q1 + QUICK_PITCH * k if k < bars else top - QUICK_PITCH * (k - bars + 1))
             for k in range(3)}
    gx, gy = right + PANE + GAP - 3, min(top - 3, sh - GROUP[1])
    if gx + GROUP[0] > sw:                       # no room beside the cluster: the group stands on the combat pane, flush with its right edge
        gx, gy = right + PANE - GROUP[0], max(0, top - GAP - GROUP[1])
    spots.update({'NewSummary': (cx - 8, fy - VITALS[1]), 'FloatTarget': (cx, top), 'FloatRealmXP': (cx, fy),
                  'LagMeter': (cx + COLUMN - PING[0], fy), 'Custom3': (right, sh - STATS[1]),
                  'MiniGroup': (gx, gy), 'Custom4': (cx, sh - FOOT),
                  'MiniPet': (cx, top - PET[1]),
                  'chat': (left, top, PANE, sh - top), 'combat': (right, top, PANE, sh - top - STATS[1] - GAP)})
    return spots

def place_chat(lines, spots):
    """Main and its tabs take the chat pane; Combat and whatever is tabbed in with it take the pane over the stats.
    A window the player keeps somewhere else is left alone.  Text still at the client's default size grows."""
    rows, changed = {}, False
    for i, line in enumerate(lines):
        m = re.match(r'\s*ChatWindow(\d+)=(.*)$', line)
        if m:
            f = m.group(2).split(',')
            if len(f) >= 5 and all(v.lstrip('-').isdigit() for v in f[1:5]):
                rows[int(m.group(1))] = (i, f)
    if 0 in rows:
        # tabs of one window share its corner: Main's tabs, and whatever is tabbed in with Combat
        main = list(rows[0][1][1:3])
        combat = next((list(f[1:3]) for _, (_, f) in sorted(rows.items()) if f[0].strip().lower() == 'combat' and f[1:3] != main), None)
        for n, (i, f) in sorted(rows.items()):
            if f[1:3] == main:
                rect = spots['chat']
            elif combat and f[1:3] == combat:
                rect = spots['combat']
            else:
                continue
            new = f[:1] + [str(v) for v in rect] + f[5:]
            if len(new) >= 8 and new[7] == str(CHAT_FONT[0]):
                new[7] = str(CHAT_FONT[1])
            if new != f:
                lines[i] = f'ChatWindow{n}=' + ','.join(new)
                changed = True
    return changed

def place_cluster(lines, sw, sh, bars=None):
    """Stand every window of the cluster in its place.  `bars` also opens that many action bars and closes the
    rest; without it the bars that are open now decide.  Bars are counted from the first: one open bar is bar 1."""
    if bars is None:
        bars = max(1, open_bars(lines))
    spots = cluster(sw, sh, bars)
    changed = []
    for k, key in enumerate(('Quickbar', 'Quickbar2', 'Quickbar3')):
        changed += [move_panel(lines, key, *spots[key]), set_field(lines, key, 2, 1 if k < bars else 0)]
    for key in ('NewSummary', 'FloatTarget', 'FloatRealmXP', 'LagMeter', 'MiniGroup'):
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
NEED_W = 2 * PANE + 2 * GAP + COLUMN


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
