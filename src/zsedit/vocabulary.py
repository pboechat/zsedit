"""CLI names grouped by language and mapped to stable internal identifiers."""

from __future__ import annotations

from typing import Mapping

ACTION_NAMES: dict[str, dict[str, str]] = {
    "en_GB": {
        "add_item": "add_item",
        "set_money": "set_money",
        "set_skill": "set_skill",
        "repair": "repair",
        "show": "show",
        "list_items": "list_items",
        "list_saves": "list_saves",
    },
    "pt_BR": {
        "add_item": "adicionar_item",
        "set_money": "definir_dinheiro",
        "set_skill": "definir_habilidade",
        "repair": "reparar",
        "show": "mostrar",
        "list_items": "listar_itens",
        "list_saves": "listar_saves",
    },
}

STORAGE_NAMES: dict[str, dict[str, str]] = {
    "en_GB": {"chest": "chest", "inventory": "inventory", "locker": "chest"},
    "pt_BR": {"bau": "chest", "inventario": "inventory"},
}

REPAIR_NAMES: dict[str, dict[str, str]] = {
    "en_GB": {
        "all": "all",
        "weapons": "weapons",
        "armor": "armor",
        "health": "health",
        "needs": "needs",
        "radiation": "radiation",
    },
    "pt_BR": {
        "tudo": "all",
        "armas": "weapons",
        "armadura": "armor",
        "vida": "health",
        "necessidades": "needs",
        "radiacao": "radiation",
    },
}

SKILL_NAMES: dict[str, dict[str, str]] = {
    "en_GB": {"dmr": "mastery_dmr", "mastery_dmr": "mastery_dmr"},
    "pt_BR": {"dmr": "mastery_dmr", "maestria_dmr": "mastery_dmr"},
}


def names_for(identifier: str, names: Mapping[str, Mapping[str, str]]) -> list[str]:
    """All spellings for an internal command, in language declaration order."""
    return list(dict.fromkeys(language[identifier] for language in names.values()))


def flatten_names(names: Mapping[str, Mapping[str, str]]) -> dict[str, str]:
    """Merge per-language argument aliases into an argparse lookup table."""
    merged: dict[str, str] = {}
    for language in names.values():
        for spelling, identifier in language.items():
            previous = merged.setdefault(spelling, identifier)
            if previous != identifier:
                raise ValueError(f"Conflicting CLI alias: {spelling}")
    return merged
