"""Argparse entry point for the bilingual zsedit command."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Sequence

from zsedit import __version__
from zsedit.catalog import Catalog, CatalogError, ItemDefinition
from zsedit.i18n import (
    SUPPORTED_LANGUAGES,
    activate,
    argparse_gettext,
    current_language,
    reset,
    tr,
)
from zsedit.saves import (
    SaveError,
    add_item,
    find_saves,
    read_save,
    repair,
    resolve_save,
    running_game,
    set_money,
    set_skill,
    write_save,
)
from zsedit.vocabulary import (
    ACTION_NAMES,
)
from zsedit.vocabulary import REPAIR_NAMES as REPAIR_VOCABULARY
from zsedit.vocabulary import SKILL_NAMES as SKILL_VOCABULARY
from zsedit.vocabulary import STORAGE_NAMES as STORAGE_VOCABULARY
from zsedit.vocabulary import (
    flatten_names,
    names_for,
)

STORAGE_NAMES = flatten_names(STORAGE_VOCABULARY)
REPAIR_NAMES = flatten_names(REPAIR_VOCABULARY)
SKILL_NAMES = flatten_names(SKILL_VOCABULARY)
BANNER = """\
███████ ███████ ███████ ██████  ██ ████████
   ███  ██      ██      ██   ██ ██    ██
  ███   ███████ █████   ██   ██ ██    ██
 ███         ██ ██      ██   ██ ██    ██
███████ ███████ ███████ ██████  ██    ██"""
VERSION_LINE = "zsedit {version}"
LOGGER = logging.getLogger("zsedit")
LEVEL_COLOURS = {
    logging.DEBUG: "\x1b[34m",
    logging.INFO: "\x1b[32m",
    logging.WARNING: "\x1b[33m",
    logging.ERROR: "\x1b[31m",
    logging.CRITICAL: "\x1b[35m",
}


class LevelFormatter(logging.Formatter):
    def __init__(self, *, colour: bool) -> None:
        super().__init__()
        self.colour = colour

    def format(self, record: logging.LogRecord) -> str:
        level = record.levelname
        if self.colour:
            level = f"{LEVEL_COLOURS.get(record.levelno, '')}{level}\x1b[0m"
        prefix = f"{self.formatTime(record, '%Y-%m-%d %H:%M:%S')} - [{level}] - "
        return "\n".join(prefix + line for line in record.getMessage().split("\n"))


class _BelowWarning(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno < logging.WARNING


def _configure_logging() -> None:
    LOGGER.handlers.clear()
    LOGGER.setLevel(logging.DEBUG)
    LOGGER.propagate = False
    stdout = logging.StreamHandler(sys.stdout)
    stdout.addFilter(_BelowWarning())
    stderr = logging.StreamHandler(sys.stderr)
    stderr.setLevel(logging.WARNING)
    for handler in (stdout, stderr):
        colour = handler.stream.isatty() and "NO_COLOR" not in os.environ
        handler.setFormatter(LevelFormatter(colour=colour))
        LOGGER.addHandler(handler)


class LocalizedArgumentParser(argparse.ArgumentParser):
    def _print_message(self, message: str | None, file: object | None = None) -> None:
        if message:
            log = LOGGER.error if file is sys.stderr else LOGGER.info
            log(message.rstrip("\n"))


def _nonnegative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(tr("errors.integer_required")) from exc
    if number < 0:
        raise argparse.ArgumentTypeError(tr("errors.nonnegative_required"))
    return number


def _item_pairs(
    values: list[str], catalog: Catalog
) -> list[tuple[ItemDefinition, int]]:
    if len(values) % 2:
        raise SaveError(tr("errors.item_pairs_required"))
    pairs: list[tuple[ItemDefinition, int]] = []
    for name, raw_quantity in zip(values[::2], values[1::2]):
        try:
            quantity = int(raw_quantity)
        except ValueError as exc:
            raise SaveError(
                tr("errors.invalid_item_quantity", item=name, value=raw_quantity)
            ) from exc
        if quantity <= 0:
            raise SaveError(
                tr("errors.invalid_item_quantity", item=name, value=raw_quantity)
            )
        pairs.append((catalog.resolve(name), quantity))
    return pairs


def _requested_language(argv: Sequence[str]) -> str:
    requested = "en_GB"
    for index, argument in enumerate(argv):
        if argument in ("--language", "--idioma") and index + 1 < len(argv):
            requested = argv[index + 1]
        elif argument.startswith(("--language=", "--idioma=")):
            requested = argument.split("=", 1)[1]
    return requested if requested in SUPPORTED_LANGUAGES else "en_GB"


def build_parser() -> argparse.ArgumentParser:
    language = current_language()
    parser = LocalizedArgumentParser(
        prog="zsedit",
        description=tr("help.description"),
    )
    parser.add_argument(
        "--save-file",
        "--arquivo-save",
        type=Path,
        metavar=tr("metavar.save_file"),
        help=tr("help.save_file"),
    )
    parser.add_argument(
        "--language",
        "--idioma",
        choices=SUPPORTED_LANGUAGES,
        default="en_GB",
        help=tr("help.language"),
    )
    parser.add_argument(
        "--backup-limit",
        "--limite-backups",
        type=_nonnegative_int,
        default=20,
        help=tr("help.backup_limit"),
    )
    actions = parser.add_subparsers(
        dest="action",
        required=True,
        parser_class=LocalizedArgumentParser,
        metavar="{" + ",".join(ACTION_NAMES[language].values()) + "}",
    )

    def action_parser(identifier: str, help_text: str) -> argparse.ArgumentParser:
        local_name = ACTION_NAMES[language][identifier]
        aliases = [
            name for name in names_for(identifier, ACTION_NAMES) if name != local_name
        ]
        sub = actions.add_parser(local_name, aliases=aliases, help=help_text)
        actions._choices_actions[-1].metavar = local_name
        sub.set_defaults(command=identifier)
        # Repeating the option here also permits it after the action name.
        sub.add_argument(
            "--save-file",
            "--arquivo-save",
            type=Path,
            metavar=tr("metavar.save_file"),
            default=argparse.SUPPRESS,
        )
        sub.add_argument(
            "--language",
            "--idioma",
            choices=SUPPORTED_LANGUAGES,
            default=argparse.SUPPRESS,
            help=tr("help.language"),
        )
        sub.add_argument(
            "--backup-limit",
            "--limite-backups",
            type=_nonnegative_int,
            default=argparse.SUPPRESS,
            help=tr("help.backup_limit"),
        )
        return sub

    add = action_parser("add_item", tr("help.add_item"))
    add.add_argument(
        "item_quantities",
        nargs="+",
        metavar=tr("metavar.item_quantity"),
        help=tr("help.item_quantities"),
    )
    add.add_argument(
        "--storage",
        "--armazenamento",
        default="chest",
        choices=STORAGE_NAMES,
        metavar="{" + ",".join(STORAGE_VOCABULARY[language]) + "}",
        help=tr("help.storage"),
    )
    add.add_argument(
        "--chest-index",
        "--indice-bau",
        type=_nonnegative_int,
        default=0,
        metavar=tr("metavar.chest_index"),
        help=tr("help.chest_index"),
    )

    money = action_parser("set_money", tr("help.set_money"))
    money.add_argument(
        "amount",
        metavar=tr("metavar.amount"),
        type=_nonnegative_int,
        help=tr("help.amount"),
    )

    skill = action_parser("set_skill", tr("help.set_skill"))
    skill.add_argument("skill", metavar=tr("metavar.skill"), help=tr("help.skill"))
    skill.add_argument(
        "level",
        metavar=tr("metavar.level"),
        type=_nonnegative_int,
        help=tr("help.level"),
    )

    fix = action_parser("repair", tr("help.repair"))
    fix.add_argument(
        "target",
        nargs="?",
        default="all",
        choices=REPAIR_NAMES,
        metavar="{" + ",".join(REPAIR_VOCABULARY[language]) + "}",
        help=tr("help.repair_target"),
    )

    action_parser("show", tr("help.show"))
    listing = action_parser("list_items", tr("help.list_items"))
    listing.add_argument(
        "query",
        metavar=tr("metavar.query"),
        nargs="?",
        default="",
        help=tr("help.query"),
    )
    action_parser("list_saves", tr("help.list_saves"))
    return parser


def _show(path: Path) -> None:
    save = read_save(path)
    data = save["data"]
    LOGGER.info(tr("output.save_file", path=path))
    LOGGER.info(tr("output.money", money=data["pre_raid"]["stats"].get("money", "?")))
    items = data["pre_raid"]["Inventory"]["items"]
    slot_keys = {
        "weapon slot 1": "output.weapon_slot_1",
        "weapon slot 2": "output.weapon_slot_2",
        "armor slot": "output.armor_slot",
    }
    for item in items:
        if key := slot_keys.get(item.get("placement")):
            LOGGER.info(
                tr(
                    "output.equipment",
                    slot=tr(key),
                    item=item["item"],
                    durability=item.get("durability", "?"),
                )
            )
    try:
        skills = json.loads(data["general"]["player"]["skills"])
        LOGGER.info(tr("output.dmr", level=skills["mastery_dmr"]["value"]))
    except (KeyError, TypeError, json.JSONDecodeError):
        pass


def main(argv: Sequence[str] | None = None) -> int:
    _configure_logging()
    arguments = list(argv) if argv is not None else sys.argv[1:]
    language_token = activate(_requested_language(arguments))
    # argparse uses a module-level gettext hook; keep the override inside this call.
    original_argparse_gettext = argparse._
    argparse._ = argparse_gettext
    try:
        if sys.stdout.isatty() or any(arg in ("-h", "--help") for arg in arguments):
            LOGGER.info(BANNER)
            LOGGER.info(VERSION_LINE.format(version=__version__))
        args = build_parser().parse_args(arguments)
        try:
            if args.command == "list_saves":
                for path in find_saves():
                    LOGGER.info("%s", path)
                return 0
            if args.command == "list_items":
                for item in Catalog.bundled().search(args.query):
                    aliases = f" [{', '.join(item.aliases)}]" if item.aliases else ""
                    LOGGER.info(
                        tr(
                            "output.item_listing",
                            id=item.id,
                            name=item.display_name(current_language()),
                            stack=item.stack_max,
                            aliases=aliases,
                        )
                    )
                return 0

            path = resolve_save(args.save_file)
            if args.command == "show":
                _show(path)
                return 0
            if running_game():
                LOGGER.warning(tr("warnings.game_running"))
            original = path.read_bytes()
            save = read_save(path)
            if args.command == "add_item":
                pairs = _item_pairs(args.item_quantities, Catalog.bundled())
                storage = STORAGE_NAMES[args.storage]
                for item, quantity in pairs:
                    add_item(
                        save,
                        item.id,
                        quantity,
                        item.stack_max,
                        storage,
                        args.chest_index,
                        item.weapon,
                    )
                result = tr(
                    "output.items_added",
                    items=", ".join(
                        f"{quantity} × {item.display_name(current_language())} ({item.id})"
                        for item, quantity in pairs
                    ),
                    storage=tr(f"storage.{storage}"),
                )
            elif args.command == "set_money":
                set_money(save, args.amount)
                result = tr("output.money_set", amount=args.amount)
            elif args.command == "set_skill":
                name = SKILL_NAMES.get(args.skill, args.skill)
                set_skill(save, name, args.level)
                result = tr("output.skill_set", skill=name, level=args.level)
            elif args.command == "repair":
                target = REPAIR_NAMES[args.target]
                changed = repair(save, target)
                if not changed:
                    LOGGER.info(tr("output.no_repairs_needed"))
                    return 0
                result = tr("output.repaired", items=", ".join(changed))
            else:
                raise SaveError(
                    tr("errors.action_not_implemented", action=args.command)
                )
            backup = write_save(
                path, save, expected_original=original, backup_limit=args.backup_limit
            )
            LOGGER.info(result)
            LOGGER.info(tr("output.save_file", path=path))
            LOGGER.info(tr("output.backup_file", path=backup))
            return 0
        except (SaveError, CatalogError) as exc:
            LOGGER.error(tr("errors.cli", error=exc))
            return 2
        except (KeyError, TypeError, OSError) as exc:
            LOGGER.error(
                tr("errors.cli", error=tr("errors.invalid_save_data", detail=exc))
            )
            return 2
    finally:
        argparse._ = original_argparse_gettext
        reset(language_token)
