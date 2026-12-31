"""Bundled item IDs, names, aliases, and stack limits."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from importlib.resources import files
from typing import Any

from zsedit.i18n import tr


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


@dataclass(frozen=True, slots=True)
class ItemDefinition:
    id: str
    name: str
    stack_max: int
    aliases: tuple[str, ...]
    names: dict[str, str]
    weapon: dict[str, Any] | None = None

    def display_name(self, language: str) -> str:
        return self.names.get(language, self.name)


class CatalogError(Exception):
    """An unknown or ambiguous item name."""


class Catalog:
    def __init__(self, definitions: list[ItemDefinition]) -> None:
        self.items = {item.id: item for item in definitions}
        self.aliases: dict[str, set[str]] = {}
        for item in definitions:
            for label in (item.id, item.name, *item.names.values(), *item.aliases):
                self.aliases.setdefault(normalize(label), set()).add(item.id)

    @classmethod
    def bundled(cls) -> Catalog:
        resource = files("zsedit").joinpath("data/items.json")
        records = json.loads(resource.read_text(encoding="utf-8"))
        definitions = [
            ItemDefinition(
                id=record["id"],
                name=record["name"],
                stack_max=record["stack_max"],
                aliases=tuple(record.get("aliases", [])),
                names=dict(record.get("names", {})),
                weapon=record.get("weapon"),
            )
            for record in records
        ]
        return cls(definitions)

    def resolve(self, name_or_id: str) -> ItemDefinition:
        # An exact ID always wins, even if a translated alias is ambiguous.
        if name_or_id in self.items:
            return self.items[name_or_id]
        matches = self.aliases.get(normalize(name_or_id), set())
        if not matches:
            raise CatalogError(tr("errors.unknown_item", item=name_or_id))
        if len(matches) > 1:
            ids = ", ".join(sorted(matches))
            raise CatalogError(tr("errors.ambiguous_item", item=name_or_id, ids=ids))
        return self.items[next(iter(matches))]

    def search(self, query: str = "") -> list[ItemDefinition]:
        needle = normalize(query)
        return [
            item
            for item in sorted(self.items.values(), key=lambda item: item.id)
            if not needle
            or any(
                needle in normalize(label)
                for label in (item.id, item.name, *item.names.values(), *item.aliases)
            )
        ]
