#!/usr/bin/env python3
"""Check that release/layout.ps1 (the Windows layout tool) and install.place_all (its reference here) put every
window in the same place.  Needs PowerShell (`pwsh`) and a folder of character .ini files to copy from.

    layout_parity.py SETTINGS_DIR [--pwsh PATH]

Runs both on fresh copies for 1, 2 and 3 action bars at several resolutions, including one where the group has
to stand on the combat pane, and on a copy stripped of its Combat window and CustomN lines.  Prints one line per
case and exits non-zero on any difference.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import install  # noqa: E402

SIZES = [(3440, 1440), (2560, 1440), (1920, 1080), (1600, 900)]


def strip(raw):
    """A character who never opened the custom windows and has no Combat chat window."""
    raw = re.sub(r'(?m)^Custom[34]=.*\r?\n', '', raw)
    return re.sub(r'(?m)^(ChatWindow\d+=)Combat,', r'\1Fights,', raw)


def main():
    src = sys.argv[1]
    pwsh = sys.argv[sys.argv.index('--pwsh') + 1] if '--pwsh' in sys.argv else 'pwsh'
    inis = sorted(glob.glob(os.path.join(src, '*.ini')))
    if not inis:
        sys.exit(f'no .ini files in {src}')
    bad = 0
    for variant in ('as saved', 'stripped'):
        for sw, sh in SIZES:
            for bars in (1, 2, 3):
                with tempfile.TemporaryDirectory() as tmp:
                    want = {}
                    for ini in inis:
                        raw = open(ini, 'rb').read().decode('latin-1')
                        if variant == 'stripped':
                            raw = strip(raw)
                        open(os.path.join(tmp, os.path.basename(ini)), 'wb').write(raw.encode('latin-1'))
                        nl = '\r\n' if '\r\n' in raw else '\n'
                        lines = raw.split(nl)
                        if install.panel(lines, 'Quickbar'):
                            install.place_all(lines, sw, sh, bars)
                        want[os.path.basename(ini)] = nl.join(lines)
                    r = subprocess.run([pwsh, '-NoProfile', '-File', os.path.join(HERE, 'release', 'layout.ps1'), '-SettingsDir', tmp,
                                        '-Bars', str(bars), '-Width', str(sw), '-Height', str(sh), '-Yes'], capture_output=True, text=True)
                    diffs = []
                    for name, text in want.items():
                        got = open(os.path.join(tmp, name), 'rb').read().decode('latin-1')
                        if got != text:
                            a, b = text.splitlines(), got.splitlines()
                            first = next((f'{x!r} != {y!r}' for x, y in zip(a, b) if x != y), f'{len(a)} lines != {len(b)} lines')
                            diffs.append(f'{name}: {first[:150]}')
                    ok = r.returncode == 0 and not diffs
                    bad += 0 if ok else 1
                    print(f"{'ok  ' if ok else 'FAIL'} {variant:9} {sw}x{sh} bars={bars}" + ('' if ok else f'  exit {r.returncode}  ' + '; '.join(diffs[:2]) + ' ' + r.stderr.strip()[-200:]))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
