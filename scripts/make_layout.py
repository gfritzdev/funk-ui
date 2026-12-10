#!/usr/bin/env python3
"""Write layout.py, the stand-alone layout tool that ships in the skin's folder for Linux and macOS players.

    make_layout.py OUT_FILE

It is not written by hand: the window arithmetic is cut out of install.py (sizes, cluster, place_all and what they
call), so the script players run can never drift from the installer.  publish.py calls this for every release.
"""
import inspect
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import install  # noqa: E402

FUNCTIONS = ('panel', 'move_panel', 'solid', 'close_panel', 'set_field', 'open_bars', 'cluster', 'place_chat', 'place_cluster', 'place_all')

HEAD = '''#!/usr/bin/env python3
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

'''

MAIN = r'''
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
'''


def text():
    src = open(os.path.join(HERE, 'install.py')).read()
    consts = src[src.index('LAYOUT = '):src.index('SHARED = ')]
    body = '\n\n'.join(inspect.getsource(getattr(install, f)).rstrip() for f in FUNCTIONS)
    return HEAD + '# ---- sizes of the skin\'s windows, and where each one stands (from install.py)\n' + consts + '\n\n' + body + '\n\n' + MAIN


if __name__ == '__main__':
    open(sys.argv[1], 'w').write(text())
    print('wrote', sys.argv[1])
