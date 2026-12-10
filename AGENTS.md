# Funk UI: notes for agents

Funk UI is a generated skin for the DAoC 1.127 client (Blackthorn). Nothing in the
skin is edited by hand: Python draws every texture and bitmap font and writes every
window XML. Read this before changing anything. It records how the client's UI
actually behaves, facts that were measured in the running client, and the design
rules the owner has set. Add new verified facts here when you learn them.

## Layout of the repository

| Path | What it does |
| --- | --- |
| `build.py` | Entry point. Starts from the client's stock XML, writes the skin to `dist/custom`. |
| `funkui/hud.py` | The hand-authored HUD windows (vitals, target, group grid, stats, compass, menu, chat restyle) and all their artwork. Most changes land here. |
| `funkui/atlas.py` | Restyles stock windows onto one flat atlas; `SPECTRUM`, `iris`, `Block`. |
| `funkui/legacy.py` | Redraws the fixed legacy bitmaps in `oldstyle/*.bmp` (inventory 192x448, quickbar backdrop `hbar_horz.bmp` 375x42). Shapes and slot positions are fixed by the client; only the art may change. |
| `funkui/fonts.py`, `fonts/` | Bitmap fonts generated from OFL fonts (Barlow Condensed, Inter). |
| `install.py` | Installs `dist/custom` into a game folder and places windows in the character `.ini` files. Window placement lives here once (`cluster()`, `place_cluster()`). |
| `scripts/validate.py` | Checks every reference against the client's own files. Always run it. `install.py` runs it too and refuses a build that fails. |
| `scripts/preview.py`, `scripts/gallery.py` | Offline renders of the windows. Useful, but they are not the client: confirm in game. |
| `publish.py`, `release/` | Builds the `release` branch (the skin players clone) from a `main` commit. |

## How the client's UI works

- Windows are XML templates. Live data reaches controls through named **adapters**,
  for example `group_name0..7`, `group_health0..7`, `group_status0..7`,
  `group_color0..7` and `group_class0..7`. Use only control types, tags and adapters that
  stock XML already uses: the client ignores or breaks on anything else.
  The server project's `docs/research/client-ui-1127/assets.json` lists them, where available.
- **Value-driven art is a "status icon":** a picture with N stacked frames. The client
  shows frame `floor(value / 100 * N)`, capped at N - 1. Health 0-100 picks one of N
  pre-drawn frames, which is how bars change colour. Small enumerations use 106
  frames, so the frame index equals the value for values up to about 16.
  `Hud.frames(..., drawn=K)` draws only the first K frames.
- **Atlas pages are full.** Adding large art can fail with `page funk_hud is full`.
  Draw fewer frames, make the art smaller, or put it on another page.
- **Character `.ini` files hold window positions** (`<Name>-5.ini`, `[Panels]`,
  `[Chat]`). The client writes them when the character logs out, so never edit them while
  that character is in game. Changing XML dimensions does not move a window whose
  position is already saved.
- The client pushes any window that overhangs the screen back onto it. A quickbar's
  window is 50 px tall around its 42 px picture, so the picture can never reach the
  bottom edge.
- A chat tab is about 7.7 px wide per letter of its name, whatever the font, so tab
  labels must be small and flat. The Combat tab's filters cannot be preset in files:
  set them in game.
- **Chat windows in the character file** (`ChatWindowN=name,x,y,w,h,a,a,font,active,?,head`): a window is a row
  whose last field is 1, followed by its tabs; the client hangs each tab on the nearest head listed before it.
  When a window is dragged in game only its head row gets the new corner, so group tabs by order, never by
  position. Each window's `ChatColorsN`, `SystemMessagesN`, `ChatChannelsN` and `IgnoreChatScrollingN` lines in
  `[Chat]` are numbered with it and must be renumbered with it. One window must be named exactly `Main`, or
  the client makes a new one. Padding the other names with spaces makes their tabs wider and easier to hit.
  Chat text sizes above 15 work (17 tested). The layout tools make any missing tab of `TABS` (install.py) and
  move existing ones to their pane; `$home` is reserved in PowerShell, so don't name a variable that.
- **Chat tabs** take clicks on their stock 18 px height only (suspected: tabs drawn 24 tall missed clicks).
- **Map markers:** the client turns your own marker (control 1004) to your heading; a larger custom arrow
  came out pointing the wrong way, so it keeps the stock art. Group markers 1100-1107 each take their own
  template, which is how they show slot numbers. The character window (paperdoll and bag) is the legacy
  `Stats` panel, fixed at 192 x 448.
- **Item and spell tooltips are drawn by the client itself:** a see-through dark quad with text in the chat
  TrueType face (`chat_small`, which is Inter here). No template reaches them; `tool_tip_background` only dresses
  tooltip-style panels that windows draw from XML (channel picker, context menus).
- **Fonts:** every bitmap font is cut from the two open faces in `fonts/` (Inter for text, Barlow Condensed for
  numbers, captions and button labels). Never render from the client's own Myriad or Minion files: the repository
  is public and those are not openly licensed.
- **The countdown window** (`timer_window.xml`, WindowId `Timer`) is saved as `TradeTimer` in `[Panels]`. The
  server opens it only for crafting, salvage, repair and timed quest steps; spell casts never use it, and this client
  draws no cast bar of its own. `/salvage 1` (salvage bag 1) opens it for testing. `timer_text` is the action,
  `timer_time` fills the bar; `timer_value` (in the binary, unused by stock files) gives nothing, so there is no time
  left to print.
- **Target window adapters** are only `summary_target`, `summary_target_hits` and `summary_target_color`; the
  client binary has no adapter for the target's level or class.
- **Group range and zone:** the server's group update has no out-of-range state at all; "in another region" is a
  status bit (0x20) sent with health, power and endurance 0. It could not be observed with bots, which teleport to
  the leader on a region change (even after `/bot stay`), so its `group_status` value is unknown.
- **World clicks:** synthetic mouse clicks reach the client's windows but do not select NPCs or players in the 3D
  view, so windows that need an NPC (merchant, trainer, vault) cannot be opened by an agent. `F1`..`F8` target the
  group by key.
- The client never reloads the skin while you are in the world. Test a change by
  restarting the client (the loop below).

## Verified client facts (measured in game)

Group grid (`minigroup_window.xml`, `Hud.group`):
- **Empty slots are hidden** by the client. A smaller group just shows fewer cells.
- **Dead member:** `group_health` is 0, so health frame 0 shows. `group_status` is 0. The
  client itself turns the name red with equals signs around it (`=Name=`) through
  `group_color`/`group_name`. Because empty slots are hidden, frame 0 only ever appears
  for a dead member. Funk draws it as a dark slab with a red edge and `DEAD`.
- **`group_status` reads 6 for a living member with no condition.** The chip mapping
  in `STATUS` (1 MEZ, 2 DIS, 3 PSN, 4 NS) has not been checked against real mez,
  disease or poison yet: verify it before relying on it. To read raw values, temporarily
  make the chip painter print `str(k)` for values outside `STATUS`, with `drawn=24`.
- On the wire the server sends a status bitmask (0x01 dead, 0x02 mezzed, 0x04 diseased,
  0x08 poisoned, 0x10 link-dead, 0x40 range debuff). The client turns it into the
  `group_status` enumeration above, and that translation is not a plain copy.

## Design rules set by the owner

- One fixed UI, no options pickers or configuration screens.
- Clean and modern, nothing that looks off. Built for 3440x1440: err on the side of
  big and bold.
- Resource colours: health red, endurance green, power yellow. The target's name uses its
  con colour (grey to purple).
- One window style, cut from the bottom block: the chat panes' glass, a dark header strip with a hairline under
  the title, the thin violet edge, 2px corners. One accent, teal (`#2fd6b5`): selections, pressed buttons, ticks,
  the tab in front. Text sizes: 12, 13, 15 and 16 px Inter in stock windows; Barlow Condensed for baked labels.
- Upright, plain rectangular bars: no slant (`LEAN = 0`) and no tick marks or notches.
- Compass: a horizontal heading tape at the top edge, never a circular dial.
- "Psychedelic" means colour running through the skin (spectrum edges, gradient
  wordmark) while staying thin and readable. No heavy stacked text shadows.
- The bottom block (arranged by the owner in game): chat with tabs, the map square, the centre
  column (target, vitals, stats and resists, realm row, 1-3 quickbars), the character window
  standing taller, then combat over the RvR deaths feed. The group grid, two across and four
  down with touching rows, sits on the combat pane level with the character window's top.
  Everything else is 270 px tall for one bar.
- The group grid is judged from a healer's seat: state must be readable at a glance.
- Show a mockup or preview before a big visual change.

## Test loop on a local server

The owner's machine has a private local server for exactly this, kept next to this repository at
`../local-server` (its own `AGENTS.md` there; it is not part of this repository or of the server
project). With it:

1. In the test client type `/quit`.
2. Run `../local-server/ui-reload.sh`. It builds, installs into the test copy of the
   game (`install.py --local`) and starts the client straight into the world. That
   takes about 10 s.
3. Group testing: `/bot party warrior thane berserker shaman skald runemaster hunter`
   fills the group. `F2`..`F8` target members, `/player kill` kills the target, and
   `/bot dismiss <name>` frees a slot.

`install.py --local` (or `--game-dir DIR`) installs into a copy of the game and writes
layouts only into that copy's own Wine prefix (`<folder>-wine`). It never touches the
live characters.

## Committing and publishing

- Commit on `main`, then `python3 publish.py` builds and commits the skin to
  `release`. Never edit `release` by hand. Use `refs/heads/release`, because a folder is
  also called `release/`.
- Push only when the owner says so. This repository is public: no real player names in
  samples or screenshots, no non-open fonts, and no mention of the skin this one replaced.
- Placement changes in `install.py` must be mirrored by hand in `release/layout.ps1`.
  Check them with `scripts/layout_parity.py`.
