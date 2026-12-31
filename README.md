# zsedit

**English (UK)** · [Português (Brasil)](docs/pt_BR/README.md)

A command-line editor for ZERO Sievert saves with automatic backups. Requires Python 3.11 or later.

Install on Linux or macOS without Git or a release:

```sh
curl -fsSL https://raw.githubusercontent.com/pboechat/zsedit/main/install.sh | bash
zsedit add_item screw_nut 100 bulb 2 --storage chest
```

From a checkout, run `bash install.sh`. The installer creates a virtual environment under `~/.local/share/zsedit` and a launcher at `~/.local/bin/zsedit`. If that directory is not on your `PATH`, run the launcher by its full path. Set `ZSEDIT_ARCHIVE_URL` to install from a different source archive.

| Action | Parameters | Effect |
| --- | --- | --- |
| `add_item` | `<item> <quantity> [<item> <quantity> ...] [--storage chest\|inventory] [--chest-index N]` | Adds one or more items; defaults to `chest_0`. |
| `set_money` | `<amount>` | Sets player money. |
| `set_skill` | `<skill> <level>` | Sets a skill; `dmr` is an alias. |
| `repair` | `[all\|weapons\|armor]` | Repairs equipped gear. |
| `show` | — | Shows a save summary. |
| `list_items` | `[query]` | Searches item IDs and aliases. |
| `list_saves` | — | Lists detected saves. |

Use `--language en_GB` (default) or `--language pt_BR` before or after an action. Use `--save-file PATH` to select a save. Otherwise, the most recent local save is used, with a Steam Cloud copy as a fallback. The bundled catalogue contains IDs from ZERO Sievert 1.5.2 and English and Portuguese names or aliases. Close the game before editing: an in-game save may overwrite your changes.

To add a language, add its keyed message catalogue under `src/zsedit/locales/` and its command names to `src/zsedit/vocabulary.py`.

Messages use timestamped logging; severity labels are coloured when output goes to a terminal.
