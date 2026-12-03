#!/usr/bin/env python3
"""Build the skin from this source and commit it to the `release` branch: the branch players clone as their
ui/custom folder (or get as a zip through update.bat).

    python3 publish.py                  # build, check, commit to the local release branch
    python3 publish.py --push           # ... and push main and release to GitHub
    python3 publish.py --tag v0.2.0     # ... and name this version
    python3 publish.py --no-build       # use dist/custom as it stands

The release branch never shares history with main: every commit on it is one finished skin, and its message
names the source commit that built it.  Nothing in the working folder changes; the commit is made from a copy.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'scripts'))
import make_layout  # noqa: E402

EXTRAS = os.path.join(HERE, 'release')          # shipped with the skin as they are; these two get their dot back
RENAME = {'gitignore': '.gitignore', 'gitattributes': '.gitattributes'}
CRLF = ('.bat', '.ps1', '.txt')                 # files a Windows user opens or runs
LIST = 'funk-files.txt'                         # every file of the skin; the updater replaces exactly these


def git(*args, env=None, check=True):
    r = subprocess.run(['git', '-C', HERE, *args], capture_output=True, text=True, env=env)
    if check and r.returncode:
        sys.exit(f'git {" ".join(args[:2])} failed:\n{r.stderr.strip()[:600]}')
    return r.stdout.strip()


def run(label, *cmd):
    log = os.path.join(HERE, 'dist', f'{label}.log')
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w') as f:
        code = subprocess.run([sys.executable, *cmd], cwd=HERE, stdout=f, stderr=subprocess.STDOUT).returncode
    tail = open(log).read().strip().splitlines()[-3:]
    if code:
        sys.exit(f'{label} failed (exit {code}); see {log}\n' + '\n'.join(tail))
    return tail


def stage(skin, dest):
    """A copy of the skin with the release extras and the file list; returns the list's version."""
    shutil.copytree(skin, dest)
    for name in sorted(os.listdir(EXTRAS)):
        data = open(os.path.join(EXTRAS, name), 'rb').read()
        if name.lower().endswith(CRLF):
            data = data.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        open(os.path.join(dest, RENAME.get(name, name)), 'wb').write(data)
        if name.endswith('.sh'):
            os.chmod(os.path.join(dest, name), 0o755)
    shutil.copy2(os.path.join(HERE, 'LICENSE'), os.path.join(dest, 'LICENSE.txt'))
    layout = os.path.join(dest, 'layout.py')            # the layout tool for Linux and macOS, cut from install.py
    open(layout, 'w', newline='\n').write(make_layout.text())
    os.chmod(layout, 0o755)
    files = []
    for root, dirs, names in os.walk(dest):
        dirs.sort()
        for n in sorted(names):
            rel = os.path.relpath(os.path.join(root, n), dest).replace(os.sep, '/')
            if n != '.DS_Store' and rel not in ('.gitignore', '.gitattributes'):
                files.append(rel)
            elif n == '.DS_Store':
                os.remove(os.path.join(root, n))
    digest = hashlib.sha256()
    for rel in files:
        digest.update(rel.encode() + b'\0' + open(os.path.join(dest, rel), 'rb').read())
    version = digest.hexdigest()[:12]
    files.append(LIST)
    open(os.path.join(dest, LIST), 'wb').write((f'# Funk UI {version}\r\n' + ''.join(f + '\r\n' for f in files)).encode())
    return version, len(files)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--push', action='store_true')
    ap.add_argument('--tag')
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--message', help='what changed, for the release commit')
    args = ap.parse_args()

    if git('status', '--porcelain'):
        sys.exit('Commit the source first: the release commit names the source commit that built it.')
    source = git('rev-parse', '--short', 'HEAD')
    skin = os.path.join(HERE, 'dist', 'custom')
    if not args.no_build:
        print('build:   ', run('build', 'build.py')[-1])
        print('validate:', run('validate', os.path.join('scripts', 'validate.py'), skin)[-1][:110])
    if not os.path.isfile(os.path.join(skin, 'assets.xml')):
        sys.exit(f'no built skin at {skin}')

    with tempfile.TemporaryDirectory() as tmp:
        tree_dir = os.path.join(tmp, 'custom')
        version, count = stage(skin, tree_dir)
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, 'index'), GIT_WORK_TREE=tree_dir)
        git('add', '-A', '.', env=env)
        tree = git('write-tree', env=env)
        parent = git('rev-parse', '-q', '--verify', 'refs/heads/release', check=False)
        if parent and git('rev-parse', parent + '^{tree}') == tree:
            print(f'release: nothing changed (version {version}, {count} files)')
            commit = parent
        else:
            subject = args.message or git('log', '-1', '--format=%s')
            message = f'{subject}\n\nFunk UI {version}, {count} files, built from source {source}.'
            commit = git('commit-tree', tree, *(['-p', parent] if parent else []), '-m', message)
            git('update-ref', 'refs/heads/release', commit)
            print(f'release: {commit[:10]}  version {version}, {count} files, from source {source}')
    if args.tag:
        git('tag', '-a', args.tag, commit, '-m', f'Funk UI {args.tag}')
        print(f'tag:     {args.tag}')
    if args.push:
        git('push', 'origin', 'main', 'release', *([args.tag] if args.tag else []))
        print('pushed main and release' + (f' and {args.tag}' if args.tag else ''))


if __name__ == '__main__':
    main()
