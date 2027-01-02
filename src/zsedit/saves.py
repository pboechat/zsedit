"""Save discovery, edits, and safe writes."""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from zsedit.i18n import tr

APP_ID = "1782120"
SAVE_GLOB = "save_shared_*.dat"
GRID_WIDTH = 8
INVENTORY_ROWS = 5
CHEST_ROWS = 11
Item = dict[str, Any]
Save = dict[str, Any]


class SaveError(Exception):
    """A recoverable save discovery or editing error."""


def _steam_roots(home: Path) -> list[Path]:
    roots = [
        home / ".steam" / "steam",
        home / ".steam" / "debian-installation",
        home / ".local" / "share" / "Steam",
        home / ".var" / "app" / "com.valvesoftware.Steam" / "data" / "Steam",
        home / "Library" / "Application Support" / "Steam",
    ]
    for name in ("STEAM_DIR", "STEAM_COMPAT_CLIENT_INSTALL_PATH"):
        if value := os.environ.get(name):
            roots.insert(0, Path(value).expanduser())
    return roots


def find_saves(home: Path | None = None) -> list[Path]:
    """Return live local saves first, then Steam Cloud copies."""
    home = home or Path.home()
    locations: list[Path] = []
    if local_app_data := os.environ.get("LOCALAPPDATA"):
        locations.append(Path(local_app_data) / "ZERO_Sievert")
    locations.extend(
        [
            home / ".local" / "share" / "ZERO_Sievert",
            home / ".config" / "ZERO_Sievert",
            home / "Library" / "Application Support" / "ZERO_Sievert",
        ]
    )
    prefixes = [home / ".wine"]
    if wine_prefix := os.environ.get("WINEPREFIX"):
        prefixes.insert(0, Path(wine_prefix).expanduser())
    if steam_compat := os.environ.get("STEAM_COMPAT_DATA_PATH"):
        prefixes.insert(0, Path(steam_compat) / "pfx")
    for steam_root in _steam_roots(home):
        prefixes.append(steam_root / "steamapps" / "compatdata" / APP_ID / "pfx")
        locations.append(steam_root / "userdata")
    for prefix in prefixes:
        locations.extend(prefix.glob("drive_c/users/*/AppData/Local/ZERO_Sievert"))

    found: dict[Path, int] = {}
    for location in locations:
        if location.name == "userdata":
            paths = location.glob(f"*/{APP_ID}/remote/{SAVE_GLOB}")
            rank = 1
        else:
            paths = location.glob(f"*/{SAVE_GLOB}")
            rank = 0
        for path in paths:
            if path.is_file():
                resolved = path.resolve()
                found[resolved] = min(rank, found.get(resolved, rank))
    return sorted(
        found,
        key=lambda path: (found[path], -path.stat().st_mtime),
    )


def resolve_save(path: Path | None = None) -> Path:
    if path is not None:
        path = path.expanduser().resolve()
        if not path.is_file():
            raise SaveError(tr("errors.save_not_found", path=path))
        return path
    saves = find_saves()
    if not saves:
        raise SaveError(tr("errors.no_save_found"))
    return saves[0]


def read_save(path: Path) -> Save:
    try:
        save = json.loads(path.read_bytes())
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise SaveError(tr("errors.read_save", path=path, error=exc)) from exc
    if not isinstance(save, dict) or not isinstance(save.get("data"), dict):
        raise SaveError(tr("errors.save_format", path=path))
    return save


def _backup_path(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return path.with_name(f"{path.name}.backup-{stamp}.bak")


def _prune_backups(path: Path, newest: Path, limit: int) -> None:
    if limit == 0:
        return
    pattern = re.compile(re.escape(path.name) + r"\.backup-\d{8}-\d{6}-\d{6}\.bak")
    try:
        backups = sorted(
            (
                candidate
                for candidate in path.parent.iterdir()
                if pattern.fullmatch(candidate.name)
                and candidate.is_file()
                and not candidate.is_symlink()
                and candidate != newest
            ),
            key=lambda candidate: candidate.name,
            reverse=True,
        )
        # copy2 preserves the save's mtime; the filename records backup creation time.
        for candidate in backups[limit - 1 :]:
            candidate.unlink()
    except OSError as exc:
        logging.getLogger("zsedit").warning(tr("warnings.backup_cleanup", error=exc))


def write_save(
    path: Path,
    save: Save,
    expected_original: bytes | None = None,
    *,
    backup_limit: int = 20,
) -> Path:
    """Back up the original, then replace it atomically with validated JSON."""
    if backup_limit < 0:
        raise SaveError(tr("errors.nonnegative_required"))
    encoded = json.dumps(save, ensure_ascii=False, separators=(",", ":")).encode()
    json.loads(encoded)
    backup = _backup_path(path)
    try:
        if expected_original is not None and path.read_bytes() != expected_original:
            raise SaveError(tr("errors.changed_while_editing"))
        shutil.copy2(path, backup)
        if expected_original is not None and backup.read_bytes() != expected_original:
            backup.unlink(missing_ok=True)
            raise SaveError(tr("errors.changed_during_backup"))
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".zsedit-", delete=False
        ) as fh:
            temporary = Path(fh.name)
            fh.write(encoded)
            fh.flush()
            os.fsync(fh.fileno())
        shutil.copymode(path, temporary)
        if expected_original is not None and path.read_bytes() != expected_original:
            temporary.unlink(missing_ok=True)
            raise SaveError(tr("errors.changed_while_writing"))
        os.replace(temporary, path)
    except OSError as exc:
        if "temporary" in locals():
            temporary.unlink(missing_ok=True)
        raise SaveError(
            tr("errors.write_save", path=path, error=exc, backup=backup)
        ) from exc
    _prune_backups(path, backup, backup_limit)
    return backup


def _cell(item: Item) -> tuple[int, int]:
    # Old and new game versions use both integer and half-pixel coordinates.
    return int(float(item["x"]) // 16), int(float(item["y"]) // 16)


def get_storage(
    save: Save, storage: str, chest_index: int = 0
) -> tuple[list[Item], str, int]:
    data = save["data"]
    try:
        if storage == "inventory":
            return (
                data["pre_raid"]["Inventory"]["items"],
                "player inventory",
                INVENTORY_ROWS,
            )
        chest = data["chest"][f"chest_{chest_index}"]
        return chest["items"], "other inventory", CHEST_ROWS
    except (KeyError, TypeError) as exc:
        label = (
            tr(f"storage.{storage}") if storage in {"chest", "inventory"} else storage
        )
        raise SaveError(
            tr("errors.storage_not_found", storage=label, index=chest_index)
        ) from exc


def free_cells(
    items: list[Item], placement: str, rows: int
) -> list[tuple[float, float]]:
    occupied = {
        _cell(item)
        for item in items
        if item.get("placement") == placement and "x" in item and "y" in item
    }
    return [
        (float(x * 16) + 0.5, float(y * 16) + 0.5)
        for y in range(rows)
        for x in range(GRID_WIDTH)
        if (x, y) not in occupied
    ]


def add_item(
    save: Save,
    item_id: str,
    quantity: int,
    stack_max: int,
    storage: str,
    chest_index: int = 0,
    weapon: dict[str, Any] | None = None,
) -> None:
    if quantity <= 0:
        raise SaveError(tr("errors.quantity_positive"))
    if stack_max <= 0:
        raise SaveError(tr("errors.invalid_stack_limit", item=item_id))
    items, placement, rows = get_storage(save, storage, chest_index)
    remaining = quantity
    if weapon is None:
        # Fill existing partial stacks before occupying new cells.
        for item in items:
            if item.get("item") == item_id and item.get("placement") == placement:
                current = float(item.get("quantity", 0))
                space = max(0, stack_max - current)
                moved = min(remaining, int(space))
                item["quantity"] = current + moved
                remaining -= moved
                if not remaining:
                    return
    stacks: list[int] = []
    while remaining:
        count = min(remaining, stack_max)
        stacks.append(count)
        remaining -= count
    cells = free_cells(items, placement, rows)
    if len(cells) < len(stacks):
        raise SaveError(
            tr(
                "errors.not_enough_room",
                storage=tr(f"storage.{storage}"),
                needed=len(stacks),
                available=len(cells),
            )
        )
    for count, (x, y) in zip(stacks, cells):
        item: Item = {
            "x": x,
            "y": y,
            "quantity": float(count),
            "seen": True,
            "placement": placement,
            "created_from_player": False,
            "durability": 100.0,
            "rotation": 0.0,
            "item": item_id,
        }
        if weapon is not None:
            mods = {
                key: "no_item"
                for key in (
                    "att_1",
                    "att_2",
                    "att_3",
                    "att_4",
                    "stock",
                    "brake",
                    "grip",
                    "barrel",
                    "scope",
                    "handguard",
                    "magazine",
                )
            }
            mods.update(weapon["default_mods"])
            item.update(
                jammed=False,
                weapon_fire_mode=weapon["fire_mode"],
                mods=mods,
                ammo_id=weapon["ammo"],
                ammo_quantity=0.0,
            )
        items.append(item)


def set_money(save: Save, amount: int) -> None:
    if amount < 0:
        raise SaveError(tr("errors.money_negative"))
    try:
        save["data"]["pre_raid"]["stats"]["money"] = float(amount)
    except (KeyError, TypeError) as exc:
        raise SaveError(tr("errors.money_not_found")) from exc


def set_skill(save: Save, skill_name: str, level: int) -> None:
    try:
        player = save["data"]["general"]["player"]
        skills = json.loads(player["skills"])
        skill = skills[skill_name]
        maximum = int(skill["value_max"])
    except (KeyError, TypeError, json.JSONDecodeError) as exc:
        raise SaveError(tr("errors.skill_not_found", skill=skill_name)) from exc
    if not 0 <= level <= maximum:
        raise SaveError(
            tr("errors.skill_level_range", skill=skill_name, maximum=maximum)
        )
    skill["value"] = float(level)
    player["skills"] = json.dumps(skills, ensure_ascii=False, separators=(",", ":"))


def repair(save: Save, target: str) -> list[str]:
    changed: list[str] = []
    try:
        items = save["data"]["pre_raid"]["Inventory"]["items"]
    except (KeyError, TypeError) as exc:
        raise SaveError(tr("errors.inventory_not_found")) from exc
    if target in {"health", "needs", "radiation", "all"}:
        player = save["data"]["pre_raid"]["player"]
        if target in {"radiation", "all"} and float(player["radiation"]) != 0.0:
            player["radiation"] = 0.0
            changed.append("radiation")
        if target in {"health", "all"}:
            maximum = float(player["hp_max"])
            if float(player["hp"]) < maximum:
                player["hp"] = maximum
                changed.append("health")
        if target in {"needs", "all"}:
            # ZERO Sievert stores hunger as `energy`; both needs use a 0–100 scale.
            for field, label in (("energy", "hunger"), ("thirst", "thirst")):
                if float(player[field]) < 100.0:
                    player[field] = 100.0
                    changed.append(label)
        if target != "all":
            return changed
    placements = {
        "weapons": {"weapon slot 1", "weapon slot 2"},
        "armor": {"armor slot"},
        "all": {"weapon slot 1", "weapon slot 2", "armor slot"},
    }[target]
    for item in items:
        if (
            item.get("placement") in placements
            and float(item.get("durability", 100)) < 100
        ):
            item["durability"] = 100.0
            changed.append(str(item["item"]))
    return changed


def running_game() -> bool:
    """Best-effort warning on Linux; edits remain possible while the game runs."""
    if sys.platform != "linux":
        return False
    for entry in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if b"ZERO Sievert.exe" in entry.read_bytes():
                return True
        except (OSError, PermissionError):
            continue
    return False
