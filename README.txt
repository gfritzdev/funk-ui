FUNK UI
A clean, modern interface skin for the Blackthorn client (Dark Age of Camelot 1.127).
https://github.com/gfritzdev/funk-ui

This folder is the skin.  It belongs at  <your game folder>\ui\custom
(the game folder is the one that contains ui\atlantis).

Full instructions for Windows, Linux and macOS are on that page.

PLACING THE WINDOWS  (once, and again when you change the number of bars)
  Close the game first.
  Windows:      double-click "Funk UI Layout.bat" in this folder.
  Linux, macOS: run  python3 layout.py  in this folder.
  It asks how many action bars you use (1, 2 or 3) and stands the whole
  block of windows under your character for your resolution.  It copies
  each character file before it changes it.  It needs a game resolution
  at least 1419 wide.

UPDATING
  Close the game first.
  Windows:      double-click "Update Funk UI.bat" in this folder.  It
                fetches the newest version and replaces the skin's files.
  Linux, macOS: run  git pull  in this folder (if you installed with git).

WHAT IS IN IT
  The skin, the classic icon sheets and a map pack.  The updater replaces
  exactly the files listed in funk-files.txt; anything else you keep in
  this folder is left alone.

REMOVING
  Delete or rename this folder; the game goes back to its standard look.

The skin's own artwork and code: MIT licence (LICENSE.txt).
Fonts: Inter and Barlow Condensed, both under the SIL Open Font License
(see funk\fonts).  Classic icon sheets and maps are community assets, shipped unchanged.
Not affiliated with Electronic Arts or Broadsword.
