# Funk UI

A clean, modern interface skin for the **Blackthorn** client (Dark Age of Camelot 1.127).
Flat glass panels, big readable numbers, one compact block under your character, and no options to fiddle with.

![The centre cluster: chat, pet, target, vitals, action bar, combat log, stats and group](docs/preview.png)

*Drawn from the real skin files over a game screenshot. The names are made up.*

- Chat, target, vitals, action bar, combat log, stats and resists form one solid block
- Health red, endurance green, power yellow; the target bar takes the con colour
- Group as a 2 x 4 block, a wide compass tape, a three-dot ping meter
- A small **FUNK UI** menu that only switches windows on and off
- Pet bar, quiver, cast timer, concentration and group buffs in the same style
- Classic icons and a map pack included

## How it works

Setting it up is the same three steps on every system:

1. **Install**: put the skin in the game's `ui` folder as a folder called `custom`.
2. **Place the windows**: run the layout tool once. A skin changes how windows look, not where they are,
   so the tool stands the whole block under your character for your resolution and your number of action bars.
3. **Update**: one double-click or one command whenever there is a new version.

Jump to your system: [Windows](#windows) · [Linux](#linux) · [macOS](#macos)

Two things to know first:

- **The game folder** is the one that contains `ui/atlantis`. The skin goes next to that, in `ui/custom`.
- **Close the game** before you place the windows or update. The game writes its own window positions when you
  log out, which would undo the layout; both tools check and stop if it is still running.

---

## Windows

### 1. Install

1. Download [funk-ui release.zip](https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip).
2. Right-click the zip and choose **Extract All**. You get a folder called `funk-ui-release`.
3. Open your game folder, then its `ui` folder. If there is already a folder called `custom` in it, rename that
   one to `custom-old` so you can go back.
4. Rename `funk-ui-release` to `custom` and move it into `ui`.
   Check: `ui\custom\assets.xml` exists (not `ui\custom\funk-ui-release\assets.xml`).
5. Start the game. The new look is there as soon as you log in.

If you use git, this replaces steps 1, 2 and 4 (run it in the game's `ui` folder):

```
git clone -b release --depth 1 https://github.com/gfritzdev/funk-ui custom
```

### 2. Place the windows

1. Log in with each character at least once, then **close the game**.
2. Open `ui\custom` and double-click **`Funk UI Layout.bat`**. If Windows asks whether to run it, choose Run.
3. Type how many action bars you use (`1`, `2` or `3`) and press Enter, then `y` and Enter to confirm.
4. Start the game.

Run it again whenever you change the number of action bars; the centre column is cut to fit them.
It finds your character files in `%APPDATA%\Electronic Arts\Dark Age of Camelot\Blackthorn` and keeps a copy of
each one next to it (`.before-funk-layout-...`) before it changes anything.

### 3. Update

Close the game and double-click **`Update Funk UI.bat`** in `ui\custom`. It fetches the newest version and
replaces the skin's files. If you installed with git, `git pull` in `ui\custom` does the same.

The Windows tools are new. If one fails, please open an issue with what it printed.

---

## Linux

The launcher runs natively and the game runs under Wine, so there are two folders involved: the **game folder**
(the game path set in the launcher) for the skin, and your **Wine prefix** for the character files the layout
tool edits. You need `git` and `python3`; nearly every distribution has both.

### 1. Install

```bash
cd "/path/to/your/game/folder/ui"        # the folder that contains atlantis
[ -d custom ] && mv custom custom-old      # keep what was there
git clone -b release --depth 1 https://github.com/gfritzdev/funk-ui custom
```

Without git:

```bash
cd "/path/to/your/game/folder/ui"
[ -d custom ] && mv custom custom-old
curl -L -o funk-ui.zip https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip
unzip -q funk-ui.zip && mv funk-ui-release custom && rm funk-ui.zip
```

Start the game; the new look is there as soon as you log in.

### 2. Place the windows

Log in with each character at least once, **close the game**, then:

```bash
python3 custom/layout.py
```

It asks how many action bars you use (1, 2 or 3), shows which characters it found, and asks before it writes.
It keeps a copy of each character file next to it (`.before-funk-layout-...`). Run it again whenever you change
the number of action bars.

The tool looks for your character files in `$WINEPREFIX`, `~/.wine`, and the usual Lutris, Bottles and Steam
prefixes. If your prefix is somewhere else, point it at the folder that holds your `<Name>-<number>.ini` files:

```bash
python3 custom/layout.py --settings "/path/to/prefix/drive_c/users/$USER/AppData/Roaming/Electronic Arts/Dark Age of Camelot/Blackthorn"
```

Everything can be given up front, for example `python3 custom/layout.py --bars 2 --yes`.
If the game's resolution is not in its settings file yet, the tool asks for it, or takes `--width 2560 --height 1440`.

### 3. Update

Close the game, then:

```bash
git -C "/path/to/your/game/folder/ui/custom" pull
```

If you installed without git, delete `ui/custom` and install again; your window positions are not in that
folder and are kept.

---

## macOS

With the Blackthorn launcher for Mac. You need `git` and `python3`; both come with Apple's command line tools
(the first time you run either, macOS offers to install them).

### 1. Install

In Terminal, with the game folder you chose in the launcher:

```bash
cd ~/Games/Blackthorn/ui                   # your game folder, then ui
[ -d custom ] && mv custom custom-old      # keep what was there
git clone -b release --depth 1 https://github.com/gfritzdev/funk-ui custom
```

Start the game from the launcher; the new look is there as soon as you log in.

### 2. Place the windows

Log in with each character at least once, **quit the game**, then:

```bash
python3 custom/layout.py
```

It finds the launcher's own Wine prefix (`~/Library/Application Support/Blackthorn/macos-runtime/prefix`) by
itself, asks how many action bars you use, and keeps a copy of each character file before it changes it.
The options are the same as on Linux: `--bars 2 --yes`, `--settings DIR`, `--width`, `--height`.

### 3. Update

Quit the game, then:

```bash
git -C ~/Games/Blackthorn/ui/custom pull
```

---

## After the first start

- **Nothing changed?** Check that `ui/custom/assets.xml` exists (the skin must not be one folder too deep), and
  that the game's interface options are set to the custom skin.
- **Windows are in odd places.** That is what step 2 is for: until you run the layout tool, every window stays
  where your old interface had it.
- **The layout tool needs a game resolution at least 1419 pixels wide.** The skin works at any resolution; on a
  narrower one, drag the windows where you want them.
- **Combat log.** The pane over the stats is for a chat window named `Combat`. If you have none, make one in
  game, log out, and run the layout tool again; it is put in its place.
- **Chat text size** is the client's own setting: right-click a chat window and pick a font size. The layout
  tool sets 15 where the size is still the default.
- **More or fewer action bars.** Show or hide them in game (`/quickbar 2 1` shows the second, `/quickbar 2 0`
  hides it), log out, and run the layout tool again with the new number.
- **XP and realm point bars** share one spot. Switch between them in the **FUNK UI** menu.

## Classic icons and maps

The skin ships the classic icon sheets and a map pack, so a fresh install has both, and updates keep them
current with everything else. If you swap in your own icon sheets or maps under the same file names, the next
update puts the shipped ones back.

## Go back

Delete or rename `ui/custom`; the game returns to its standard look. If you kept your old folder, rename
`custom-old` back to `custom`. To put your windows back where they were, copy a `.before-funk-layout-...` file
over the `.ini` it was made from.

## How this repository is organised

| Branch | What it is |
| --- | --- |
| `release` | The finished skin, exactly as it sits in `ui/custom`. This is what you clone or download. |
| `main` | The generator: Python that draws every texture and bitmap font and writes every window file. |

Nothing in the skin is edited by hand. Every commit on `release` is built from a commit on `main` and names it.

## Build it yourself (macOS)

Needs Python 3, Google Chrome (it renders the artwork headlessly) and an installed Blackthorn client, whose
standard interface files are the starting point.

```
python3 build.py                              # writes dist/custom
python3 scripts/validate.py dist/custom       # checks every reference against the client's own files
python3 install.py                            # installs into ~/Games/Blackthorn/ui/custom and places the windows
python3 install.py --restore                  # puts back what was there before
python3 publish.py --push                     # builds and commits the skin to the release branch
python3 scripts/layout_parity.py DIR          # the layout tools players get, against install.py, on copies of DIR
```

`install.py` refuses to run while the game is open and never deletes the folder it replaces.
The window placement lives once, in `install.py`: `layout.py` for Linux and macOS is cut from it by
`scripts/make_layout.py` at release time, and `release/layout.ps1` is the same placement written for PowerShell.

## Licence

The generator and the artwork it draws are under the [MIT licence](LICENSE). That does not cover the fonts (SIL Open Font
License, texts in `fonts/`), the icon sheets and maps in `static/`, or the client's own interface files the windows start from.

## Credits

- Fonts: [Inter](https://github.com/rsms/inter) and [Barlow Condensed](https://github.com/jpt/barlow), both under the SIL Open Font License (texts in `fonts/`).
- The window files start from the client's standard Atlantis interface.
- The classic icon sheets and maps in `static/` are community assets, shipped unchanged; they were not made for this project.
- Not affiliated with or endorsed by Electronic Arts or Broadsword.
