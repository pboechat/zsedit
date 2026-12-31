"""Refresh the bundled item catalog from an installed game's gamedata folder."""

from __future__ import annotations

import argparse
import csv
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

ALIASES_PT = {
    "screw_nut": ["parafuso", "porca", "porca de parafuso"],
    "bulb": ["lampada", "lâmpada"],
    "pillow": ["travesseiro"],
    "scrap_material": ["material reciclado", "materiais reciclados"],
    "scrap_armor": ["armadura reciclada", "armaduras recicladas"],
    "scrap_weapon": ["arma reciclada", "armas recicladas"],
    "hammer": ["martelo"],
    "drill": ["broca", "furadeira"],
    "dumbell": ["halter", "halteres"],
    "fan": ["ventoinha", "ventilador"],
    "wires": ["cabo", "cabos", "fio", "fios"],
    "copper_wire": ["fio de cobre", "cabo de cobre"],
    "scientific_analyzer": ["analisador científico"],
    "roubles": ["rublos", "dinheiro"],
    "bread": ["pão"],
    "water_bottle": ["garrafa de água", "água"],
    "bandage": ["bandagem"],
    "sks": ["mkm"],
    "sr_25": ["rs 25", "rs25"],
    "svd": ["frd"],
    "ammo_762x51_hp": ["munição 7.62x51 fmj"],
    "ammo_762x51_m61": ["munição 7.62x51 m61"],
    "armor_loner_3": ["armadura xtu 3"],
}
LOGGER = logging.getLogger("zsedit.catalog_builder")


class LoggingArgumentParser(argparse.ArgumentParser):
    def _print_message(self, message: str | None, file: object | None = None) -> None:
        if message:
            log = LOGGER.error if file is sys.stderr else LOGGER.info
            log(message.rstrip("\n"))


def load_game_json(path: Path) -> dict[str, Any]:
    # The game's JSON-like data allows trailing commas.
    source = re.sub(r",(?=\s*[}\]])", "", path.read_text(encoding="utf-8"))
    return json.loads(source)


def load_language(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        return {
            row["Descriptor"]: row["Text"].strip()
            for row in csv.DictReader(source)
            if row.get("Descriptor") and row.get("Text", "").strip()
        }


def load_alias_map(path: Path) -> dict[str, list[str]]:
    if not path.is_file():
        return {}
    aliases: dict[str, list[str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.reader(source):
            if len(row) >= 2:
                aliases.setdefault(row[0], []).append(row[1])
    return aliases


def translated_name(
    item_id: str,
    original_name: str,
    translations: dict[str, str],
    alias_map: dict[str, list[str]],
    english: dict[str, str],
) -> str | None:
    # Many item IDs lack a direct translation key; alias_map links their English names to one.
    english_name = english.get(original_name, original_name)
    keys = [
        f"trade.barter.{item_id}",
        original_name,
        *alias_map.get(original_name, []),
        *alias_map.get(english_name, []),
    ]
    return next((translations[key] for key in keys if key in translations), None)


def build_catalog(game_data: Path) -> list[dict[str, Any]]:
    languages = game_data.parent / "languages"
    english = load_language(languages / "english/english.csv")
    portuguese = load_language(languages / "pt_br/pt_br.csv")
    if not portuguese:
        LOGGER.warning("No pt_BR translation found under %s", languages)
    alias_map = load_alias_map(game_data / "alias_map.csv")
    records: dict[str, dict[str, Any]] = {}
    for path in sorted(game_data.glob("*.json")):
        try:
            source = load_game_json(path)
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        for item_id, value in source.get("data", {}).items():
            if item_id in {"no_item", "no_weapon"}:
                continue
            if not isinstance(value, dict):
                continue
            basic = value.get("basic")
            if not isinstance(basic, dict) or "stack_max" not in basic:
                continue
            original_name = str(basic.get("name", item_id))
            english_name = (
                translated_name(item_id, original_name, english, alias_map, english)
                or original_name
            )
            portuguese_name = translated_name(
                item_id, original_name, portuguese, alias_map, english
            )
            record: dict[str, Any] = {
                "id": item_id,
                "name": english_name,
                "stack_max": int(basic["stack_max"]),
            }
            if portuguese_name:
                record["names"] = {"pt_BR": portuguese_name}
            if aliases := ALIASES_PT.get(item_id):
                record["aliases"] = aliases
            weapon = value.get("weapon") if path.name == "weapon.json" else None
            if isinstance(weapon, dict) and "ammo" in weapon and "fire_mode" in weapon:
                record["weapon"] = {
                    "ammo": weapon["ammo"],
                    "fire_mode": weapon["fire_mode"],
                    "default_mods": {
                        key: mod["default_id"]
                        for key, mod in weapon.get("mods", {}).items()
                        if isinstance(mod, dict) and "default_id" in mod
                    },
                }
            records[item_id] = record
    return [records[item_id] for item_id in sorted(records)]


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - [%(levelname)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    parser = LoggingArgumentParser(description=__doc__)
    parser.add_argument("gamedata", type=Path, help="ZS_vanilla/gamedata directory")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "src/zsedit/data/items.json",
    )
    args = parser.parse_args()
    records = build_catalog(args.gamedata)
    args.output.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    translated = sum("pt_BR" in record.get("names", {}) for record in records)
    LOGGER.info(
        "Wrote %s item IDs (%s with pt_BR names) to %s",
        len(records),
        translated,
        args.output,
    )


if __name__ == "__main__":
    main()
