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

## Install on Windows

You need the folder the game is installed in: the one that contains `ui\atlantis`.

**Without git**

1. Download the skin: [funk-ui release.zip](https://github.com/gfritzdev/funk-ui/archive/refs/heads/release.zip)
2. Unzip it. You get a folder called `funk-ui-release`.
3. If `ui\custom` already exists in your game folder, rename it (for example to `custom-old`) so you can go back.
4. Rename `funk-ui-release` to `custom` and move it into the game's `ui` folder, so you end up with `ui\custom\assets.xml`.
5. Start the game. If you have never used a custom interface, pick the Custom skin in the game's interface options.

**With git** (open a terminal in the game's `ui` folder)

```
git clone -b release --depth 1 https://github.com/gfritzdev/funk-ui custom
```

## Update

Close the game, then either

- double-click **`Update Funk UI.bat`** inside `ui\custom`, or
- run `git pull` in `ui\custom` if you installed with git.

The updater replaces exactly the files listed in `funk-files.txt` and leaves anything else in the folder alone.

## Classic icons and maps

The skin ships the classic icon sheets and a map pack, so a fresh install has both.
The updater and `git pull` keep them current along with everything else. If you swap in your own icon sheets or
maps under the same file names, the next update puts the shipped ones back.

## Window positions and action bars

A skin changes how windows look, not where they are, so the skin comes with a tool that places them:
close the game and double-click **`Funk UI Layout.bat`** inside `ui\custom`. It asks how many action bars you use
(1, 2 or 3), reads your resolution, and stands the whole block under your character: chat on the left, the centre
column exactly as wide as the action bar, combat log over the stats on the right, group beside it. Run it again
whenever you change the number of bars; the column is cut to fit them.

- It changes window positions in your character files and nothing else, and keeps a copy of each file next to it.
- It needs a game resolution at least 1419 pixels wide; on anything narrower, place the windows by hand.
- The pane over the stats is for a chat window named `Combat`. If you have none, make one in game and run the tool again.
- Chat text size is the client's own setting: right-click a chat window and pick a font size. The tool sets 15 where the size is still the default.

On a Mac with the Blackthorn launcher, `install.py` (see below) does the same: `python3 install.py --bars 2`.

## Go back

Delete or rename `ui\custom`. If you kept your old folder, rename it back to `custom`.

## How this repository is organised

| Branch | What it is |
| --- | --- |
| `release` | The finished skin, exactly as it sits in `ui\custom`. This is what you clone or download. |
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
python3 scripts/layout_parity.py DIR          # with PowerShell installed: the Windows layout tool against install.py
```

`install.py` refuses to run while the game is open and never deletes the folder it replaces.

## Licence

The generator and the artwork it draws are under the [MIT licence](LICENSE). That does not cover the fonts (SIL Open Font
License, texts in `fonts/`), the icon sheets and maps in `static/`, or the client's own interface files the windows start from.

## Credits

- Fonts: [Inter](https://github.com/rsms/inter) and [Barlow Condensed](https://github.com/jpt/barlow), both under the SIL Open Font License (texts in `fonts/`).
- The window files start from the client's standard Atlantis interface.
- The classic icon sheets and maps in `static/` are community assets, shipped unchanged; they were not made for this project.
- Not affiliated with or endorsed by Electronic Arts or Broadsword.
