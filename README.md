# zsedit

**English (UK)** · [Português (Brasil)](docs/pt_BR/README.md)

A command-line editor for ZERO Sievert saves with automatic backups. Requires Python 3.11 or later.

Install on Linux or macOS without Git or a release:

```sh
curl -fsSL https://raw.githubusercontent.com/pboechat/zsedit/main/install.sh | bash
zsedit add_item screw_nut 100 bulb 2 --storage chest
```

From a checkout, run `bash install.sh`. The installer uses `~/zsedit` when it exists, otherwise `~/.local/share/zsedit`; the virtual environment is created as `<root>/.venv`. Set `ZSEDIT_ROOT` to choose another root, or `ZSEDIT_ARCHIVE_URL` to install from a different source archive. The launcher is placed at `~/.local/bin/zsedit`; if that directory is not on your `PATH`, run it by its full path.

| Action | Parameters | Effect |
| --- | --- | --- |
| `add_item` | `<item> <quantity> [<item> <quantity> ...] [--storage chest\|inventory] [--chest-index N]` | Adds one or more items; defaults to `chest_0`. |
| `set_money` | `<amount>` | Sets player money. |
| `set_skill` | `<skill> <level>` | Sets a skill; `dmr` is an alias. |
| `repair` | `[all\|weapons\|armor\|health\|needs\|radiation]` | Restores gear, health, hunger and thirst; clears radiation. `all` includes every target. |
| `show` | — | Shows a save summary. |
| `list_items` | `[query]` | Searches item IDs and aliases. |
| `list_saves` | — | Lists detected saves. |

Use `--language en_GB` (default) or `--language pt_BR` before or after an action. Use `--save-file PATH` to select a save. Otherwise, the most recent local save is used, with a Steam Cloud copy as a fallback. The bundled catalogue contains IDs and names from ZERO Sievert 1.5.2, including its Brazilian Portuguese translation; extra aliases cover informal names. Close the game before editing: an in-game save may overwrite your changes.

Refresh the catalogue from an installed game with `python tools/build_catalog.py /path/to/ZS_vanilla/gamedata`.

To add a language, add its keyed message catalogue under `src/zsedit/locales/` and its command names to `src/zsedit/vocabulary.py`.

Backups rotate automatically, retaining the newest 20 per save by their creation timestamp. Use `--backup-limit 10` to change the limit or `--backup-limit 0` to disable rotation and keep every backup. Options work before or after the action. Cleanup runs only after a successful save write and only removes backups named by zsedit; manually named backups are preserved.

Messages use timestamped logging; severity labels are coloured when output goes to a terminal.
