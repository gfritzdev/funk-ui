#!/usr/bin/env bash
# Funk UI installer for Linux and macOS.
#
#   bash funk-ui-install.sh [GAME_FOLDER] [--bars N] [--settings DIR] [--no-layout]
#
# Downloads the skin, finds your game folder (or lets you select it), puts the skin in <game>/ui/custom and
# places the windows.  Run it again any time to update.  A custom folder that is not Funk UI is renamed,
# never deleted.  Needs python3 and curl or wget.
#
#   GAME_FOLDER     the folder the game is installed in (the one that contains ui/atlantis)
#   --bars N        1, 2 or 3 action bars, instead of being asked
#   --settings DIR  the folder with your character .ini files, if the layout tool cannot find it
#   --no-layout     install or update only; leave the windows where they are
set -u
ZIP_URL=${FUNK_UI_ZIP:-https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip}

say() { printf '%s\n' "$*"; }
stop() { say "$*"; exit 1; }

have_tty() { (exec </dev/tty) 2>/dev/null; }       # is there a terminal to ask on, besides stdin

ask() {                 # ask PROMPT: the answer lands in REPLY, also when this script itself came through a pipe
    REPLY=
    if [ -t 0 ]; then
        read -r -p "$1" REPLY || REPLY=
    elif have_tty; then
        read -r -p "$1" REPLY </dev/tty || REPLY=
    fi
}

child() {               # child DIR NAME: the folder in DIR called NAME, in whatever letter case it is spelled
    local d
    for d in "$1"/* "$1"/.[!.]*; do
        [ -d "$d" ] || continue
        if [ "$(printf '%s' "${d##*/}" | tr '[:upper:]' '[:lower:]')" = "$2" ]; then
            printf '%s' "$d"
            return 0
        fi
    done
    return 1
}

is_game() {             # the game folder is the one that has ui/atlantis in it
    local ui
    [ -n "$1" ] && [ -d "$1" ] && ui=$(child "$1" ui) && child "$ui" atlantis >/dev/null
}

above() {               # the folder and the two above it, so that naming ui or ui/custom works as well
    local d=$1 i
    for i in 1 2 3; do
        [ -n "$d" ] || break
        printf '%s\n' "$d"
        [ "$d" = / ] && break
        d=$(dirname "$d")
    done
}

first_game() {          # the first game folder among the lines on stdin
    local line
    while IFS= read -r line; do
        if is_game "$line"; then
            printf '%s' "$line"
            return 0
        fi
    done
    return 1
}

launcher_game() {       # the Blackthorn launcher remembers the game folder
    python3 - <<'PY'
import json, os
home = os.path.expanduser('~')
xdg = os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config')
for p in (os.path.join(home, 'Library', 'Application Support', 'bt-launcher', 'config.json'),
          os.path.join(xdg, 'bt-launcher', 'config.json'), os.path.join(xdg, 'com.blackthorn', 'config.json')):
    try:
        g = json.load(open(p, encoding='utf-8')).get('gamePath')
    except (OSError, ValueError, AttributeError):
        continue
    if isinstance(g, str) and g.strip():
        print(g.strip())
PY
}

pick() {                # a folder window where there is one, otherwise a typed path
    local title='Select your Blackthorn game folder (the one that contains the ui folder)' got=
    if [ "$(uname)" = Darwin ] && command -v osascript >/dev/null 2>&1; then
        got=$(osascript -e "POSIX path of (choose folder with prompt \"$title\")" 2>/dev/null)
    elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v zenity >/dev/null 2>&1; then
        got=$(zenity --file-selection --directory --title="$title" 2>/dev/null)
    elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v kdialog >/dev/null 2>&1; then
        got=$(kdialog --title "$title" --getexistingdirectory "$HOME" 2>/dev/null)
    fi
    if [ -z "$got" ]; then
        ask 'Path of your game folder (Enter to cancel): '
        got=$REPLY
    fi
    got=${got%\"}; got=${got#\"}; got=${got%\'}; got=${got#\'}          # a path dragged into the terminal comes quoted
    case $got in '~'*) got=$HOME${got#\~} ;; esac
    [ "$got" != / ] && got=${got%/}
    printf '%s' "$got"
}

GAME= BARS= SETTINGS= LAYOUT=1
while [ $# -gt 0 ]; do
    case $1 in
        --bars) [ $# -ge 2 ] || stop '--bars needs a number: 1, 2 or 3'; BARS=$2; shift ;;
        --bars=*) BARS=${1#*=} ;;
        --settings) [ $# -ge 2 ] || stop '--settings needs a folder'; SETTINGS=$2; shift ;;
        --settings=*) SETTINGS=${1#*=} ;;
        --no-layout) LAYOUT=0 ;;
        -h|--help) sed -n '2,14p' "${BASH_SOURCE[0]}" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) stop "Unknown option: $1" ;;
        *) [ -z "$GAME" ] || stop 'Name one game folder only.'; GAME=$1 ;;
    esac
    shift
done
case $BARS in ''|1|2|3) ;; *) stop '--bars must be 1, 2 or 3' ;; esac

say 'Funk UI installer'
say
command -v python3 >/dev/null 2>&1 || stop 'python3 was not found. Install it (it comes with nearly every system), then run this again.'
if ps -eo args 2>/dev/null | grep -q '[g]ame1127'; then
    stop 'The game is running. Close it, then run this again. Nothing was changed.'
fi

# ---- the game folder
if [ -n "$GAME" ]; then
    GAME=${GAME%/}
    FOUND=$(above "$GAME" | first_game) || stop "That is not the game folder (there is no ui/atlantis in it): $GAME
Nothing was changed."
else
    SELF=
    case ${BASH_SOURCE[0]:-} in /dev/*|'') ;; *) [ -f "${BASH_SOURCE[0]}" ] && SELF=$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd) ;; esac
    FOUND=$({ above "$PWD"; [ -n "$SELF" ] && above "$SELF"; launcher_game; printf '%s\n' "$HOME/Games/Blackthorn"; } | first_game) || FOUND=
    tries=0
    while [ -z "$FOUND" ]; do
        [ $tries -eq 0 ] && say 'Select your game folder: the one that contains the "ui" folder.'
        PICKED=$(pick)
        [ -n "$PICKED" ] || stop 'Cancelled. Nothing was changed.'
        FOUND=$(above "$PICKED" | first_game) || FOUND=
        tries=$((tries + 1))
        if [ -z "$FOUND" ]; then
            say "That folder has no ui/atlantis in it: $PICKED"
            [ $tries -ge 3 ] && stop 'Nothing was changed.'
            say 'Try again: it is the folder the game is installed in.'
        fi
    done
fi
GAME=$FOUND
say "Game folder: $GAME"

# ---- ui/custom: ours is updated, anybody else's is kept under another name
UI=$(child "$GAME" ui)
TARGET=$(child "$UI" custom) || TARGET=$UI/custom
if [ -d "$TARGET" ] && [ ! -d "$TARGET/funk" ] && [ -n "$(ls -A "$TARGET" 2>/dev/null)" ]; then
    keep=custom-old
    k=1
    while [ -e "$UI/$keep" ]; do
        k=$((k + 1))
        keep=custom-old-$k
    done
    mv "$TARGET" "$UI/$keep" || stop "Could not rename $TARGET. Nothing was changed."
    say "Your current interface folder was kept as ui/$keep."
    TARGET=$UI/custom
fi
mkdir -p "$TARGET" || stop "Could not create $TARGET. Nothing was changed."

if [ -e "$TARGET/.git" ]; then
    command -v git >/dev/null 2>&1 || stop 'This folder was installed with git, but git was not found. Nothing was changed.'
    say 'Installed with git: running "git pull".'
    git -C "$TARGET" pull --ff-only || stop 'git pull did not finish (see the message above). Nothing else was changed.'
else
    WORK=$(mktemp -d "${TMPDIR:-/tmp}/funk-ui.XXXXXX") || stop 'Could not make a temporary folder. Nothing was changed.'
    trap 'rm -rf "$WORK"' EXIT
    say 'Downloading Funk UI...'
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "$WORK/funk.zip" "$ZIP_URL" || stop 'The download failed. Nothing was changed.'
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$WORK/funk.zip" "$ZIP_URL" || stop 'The download failed. Nothing was changed.'
    else
        stop 'Neither curl nor wget was found. Install one of them, then run this again.'
    fi
    # Replace exactly the files the skin ships (funk-files.txt) and remove the ones it no longer does; any
    # other file in the folder stays.  The list is copied last, so a run that was cut short starts over.
    python3 - "$WORK/funk.zip" "$WORK/new" "$TARGET" <<'PY' || stop 'The install did not finish (see above). Run it again to complete it.'
import os, shutil, sys, zipfile
zip_path, unpack, target = sys.argv[1:4]
LIST = 'funk-files.txt'


def read_list(path):
    out = []
    for line in open(path, encoding='utf-8', errors='replace'):
        t = line.strip()
        if not t or t.startswith('#') or '..' in t or ':' in t or t.startswith(('/', '\\')):
            continue
        out.append(t)
    return out


def version(path):
    try:
        return open(path, encoding='utf-8', errors='replace').readline().strip()
    except OSError:
        return ''


try:
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(unpack)
except (OSError, zipfile.BadZipFile) as e:
    sys.exit(f'The download could not be unpacked: {e}')
tops = [d for d in sorted(os.listdir(unpack)) if os.path.isdir(os.path.join(unpack, d))]
new = os.path.join(unpack, tops[0]) if tops else unpack
if not os.path.isfile(os.path.join(new, LIST)):
    sys.exit('The download is not a copy of Funk UI.')
files = read_list(os.path.join(new, LIST))
if len(files) < 10:
    sys.exit('The file list in the download is too short to be right.')
for f in files:
    if not os.path.isfile(os.path.join(new, f)):
        sys.exit(f'The download is incomplete: {f} is missing.')
old_list = os.path.join(target, LIST)
if version(os.path.join(new, LIST)) and version(os.path.join(new, LIST)) == version(old_list):
    print('You already have the newest version.')
    sys.exit(0)
removed = 0
if os.path.isfile(old_list):
    keep = {f.lower() for f in files}
    for f in read_list(old_list):
        p = os.path.join(target, f)
        if f.lower() not in keep and os.path.isfile(p):
            os.remove(p)
            removed += 1
for f in [f for f in files if f != LIST] + [LIST]:
    dst = os.path.join(target, f)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(os.path.join(new, f), dst)
    if f.endswith(('.py', '.sh')):
        os.chmod(dst, 0o755)
print(f'Copied {len(files)} files; removed {removed} that the skin no longer uses.')
PY
fi
say 'The skin is installed. The new look shows the next time you start the game.'

# ---- the windows
if [ "$LAYOUT" = 1 ]; then
    say
    set -- "$TARGET/layout.py"
    [ -n "$BARS" ] && set -- "$@" --bars "$BARS"
    [ -n "$SETTINGS" ] && set -- "$@" --settings "$SETTINGS"
    if [ -t 0 ] || ! have_tty; then
        python3 "$@"
    else
        python3 "$@" </dev/tty
    fi
    if [ $? -ne 0 ]; then
        say
        say 'The skin is installed, but the windows were not placed (see above).'
        say "When you are ready, close the game and run:  python3 \"$TARGET/layout.py\""
    fi
fi
exit 0
