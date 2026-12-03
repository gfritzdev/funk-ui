#!/usr/bin/env python3
"""Print a compact, one-line-per-control summary of DAoC UI XML files.

Usage: xmlsum.py FILE.xml [--templates] [--window NAME]
"""
import re, sys
import xml.etree.ElementTree as ET


def load(path):
    raw = open(path, 'rb').read().decode('latin-1')
    raw = re.sub(r'<\?xml[^>]*\?>', '', raw)
    return ET.fromstring(raw)


def txt(node, tag, default=''):
    for c in node.iter():
        if c.tag.lower() == tag.lower() and c is not node:
            return (c.text or '').strip()
    return default


def flat(node, skip=()):
    """Flatten a small subtree into k=v pairs."""
    out = []
    def walk(n, prefix):
        kids = list(n)
        if not kids:
            v = (n.text or '').strip()
            if v != '':
                out.append((prefix + n.tag, v))
            return
        for k in kids:
            walk(k, prefix + n.tag + '.')
    for k in node:
        if k.tag in skip:
            continue
        walk(k, '')
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    want_templates = '--templates' in sys.argv
    win = None
    if '--window' in sys.argv:
        win = sys.argv[sys.argv.index('--window') + 1]
        args = [a for a in args if a != win]
    for path in args:
        root = load(path)
        print('==', path)
        for top in root:
            if top.tag == 'Include':
                print('Include', (top.text or '').strip())
            elif top.tag == 'WindowTemplate':
                name = txt(top, 'Name')
                if win and name != win:
                    continue
                head = [(k, v) for k, v in flat(top) if '.' not in k]
                print('WINDOW', ' '.join(f'{k}={v}' for k, v in head))
                for d in top:
                    if list(d):
                        kv = flat(d)
                        s = ' '.join(f'{k}={v}' for k, v in kv)
                        s = s.replace('Position.X=', 'x=').replace('Position.Y=', 'y=')
                        print('  ', d.tag, s)
            elif want_templates or win is None and top.tag not in ('WindowTemplate',):
                if want_templates:
                    kv = flat(top)
                    print(top.tag, ' '.join(f'{k}={v}' for k, v in kv))


if __name__ == '__main__':
    main()
