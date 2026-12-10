# Funk UI

A clean, modern interface skin for the **Blackthorn** client (Dark Age of Camelot 1.127).
Flat glass panels, big readable numbers, one compact block under your character, and no options to fiddle with.

![The centre cluster: chat, pet, target, vitals, action bar, combat log, stats and group](docs/preview.png)

*Drawn from the real skin files over a game screenshot. The names are made up.*

- One block along the bottom edge: chat, the map, target, vitals, stats and resists, action bar, your character
  window (for putting poisons on by hand), the combat log and an RvR deaths feed
- Health red, endurance green, power yellow; the target bar takes the con colour
- Group as a 2 x 4 block on top of the combat log, a wide compass tape, a three-dot ping meter
- Group members on the map as numbered badges, in the group window's order
- A small **FUNK UI** menu that only switches windows on and off
- Pet bar, quiver, cast timer, concentration and group buffs in the same style
- Classic icons and a map pack included

## Install

One small file does everything: it downloads the skin, finds your game folder (or lets you select it), puts the
skin in `ui/custom`, and places the windows for your resolution and your number of action bars.

**Close the game first.** The game writes its own window positions when you log out, which would undo the layout;
the installer checks and stops if the game is still running.

Jump to your system: [Windows](#windows) · [Linux](#linux) · [macOS](#macos) · [By hand](#install-by-hand)

### Windows

1. Download **[funk-ui-install.bat](https://github.com/gfritzdev/funk-ui/releases/latest/download/funk-ui-install.bat)**.
2. Close the game and double-click the file. If Windows asks whether to run it, allow it
   (on the blue "Windows protected your PC" screen: **More info**, then **Run anyway**).
3. If it cannot find the game by itself, a window opens: select your game folder (the one that contains `ui`).
4. Type how many action bars you use (`1`, `2` or `3`) and press Enter, then `y` and Enter.
5. Start the game.

- **Update:** run `funk-ui-install.bat` again, or double-click `update.bat` in `ui\custom`.
- **Changed the number of action bars?** Close the game and double-click `layout.bat` in `ui\custom`.
- If your game is under `Program Files`, right-click the file and choose **Run as administrator**.

The Windows tools are new. If one fails, please open an issue with what it printed.

### Linux

Needs `python3` and `curl`; nearly every distribution has both. Close the game, then in a terminal:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/gfritzdev/funk-ui/release/funk-ui-install.sh)
```

It takes the game folder from the Blackthorn launcher's settings, or asks you to select it. Then it asks how many
action bars you use and shows which characters it found before it writes anything.

You can name everything up front. The game folder comes first:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/gfritzdev/funk-ui/release/funk-ui-install.sh) "/path/to/game" --bars 2
```

The window layout edits your character files, which are inside your Wine prefix. They are looked for in
`$WINEPREFIX`, the prefix set in the launcher, `~/.wine`, and the usual Lutris, Bottles and Steam prefixes.
If yours is somewhere else, add `--settings "/path/to/prefix/drive_c/users/$USER/AppData/Roaming/Electronic Arts/Dark Age of Camelot/Blackthorn"`.

- **Update:** run the same command again. Add `--no-layout` to leave your windows where they are.
- **Changed the number of action bars?** Close the game and run `python3 layout.py` in `ui/custom`.

### macOS

With the Blackthorn launcher for Mac. Quit the game, open Terminal and paste:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/gfritzdev/funk-ui/release/funk-ui-install.sh)
```

It takes the game folder from the launcher's settings (or opens a window to select it), finds the launcher's own
Wine prefix, and asks how many action bars you use. The first time, macOS may offer to install Apple's command
line tools for `python3`; accept and run the command again.

- **Update:** run the same command again. Add `--no-layout` to leave your windows where they are.
- **Changed the number of action bars?** Quit the game and run `python3 layout.py` in `ui/custom`.

### What the installer does and does not do

- An interface folder that is already in `ui/custom` and is not Funk UI is **renamed** to `custom-old`, never deleted.
- It replaces exactly the files the skin ships (listed in `funk-files.txt`); anything else in the folder stays.
- The layout changes window positions in your character files and nothing else, and keeps a copy of each file
  next to it (`.before-funk-layout-...`) before it changes it.

### Install by hand

The skin is a plain folder. Put it in the game's `ui` folder under the name `custom`:

- **Zip:** download [release.zip](https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip), unzip it,
  rename `funk-ui-release` to `custom`, and move it into `ui` (rename an existing `custom` first).
  Check that `ui/custom/assets.xml` exists.
- **git:** in the game's `ui` folder, `git clone -b release --depth 1 https://github.com/gfritzdev/funk-ui custom`.
  Update with `git pull`.

Then place the windows, with the game closed: `layout.bat` on Windows, `python3 layout.py` on Linux and macOS.
Both ask for the number of action bars. On Linux and macOS, `python3 layout.py --help` lists the options
(`--bars`, `--settings`, `--width`, `--height`, `--yes`).

## After the first start

- **Nothing changed?** Check that `ui/custom/assets.xml` exists (the skin must not be one folder too deep), and
  that the game's interface options are set to the custom skin.
- **Windows are in odd places.** The layout did not run (the installer says why). Until it has, every window
  stays where your old interface had it.
- **The layout tool needs a game resolution at least 1547 pixels wide.** The skin works at any resolution; on a
  narrower one, drag the windows where you want them.
- **Chat tabs.** The layout tool sets up Main with `DMs`, `Guild` and `Alliance` tabs; `Combat` with `Loot` and
  `XP/RP` tabs on the right; and a `Deaths` window under it for RvR deaths (`/killspam pvp` or `/killspam zone`
  sets how many it shows). Any of these you already have keeps its channels and just moves to its place (`DBs`
  or `RvR` count as the deaths window, `RPs` as XP/RP); missing ones are made. Tabs of your own stay where they
  are. Delete one in game and the next layout run brings it back.
- **Chat text size** is the client's own setting: right-click a chat window and pick a font size. The layout
  tool raises anything smaller than 15 to 15.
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
