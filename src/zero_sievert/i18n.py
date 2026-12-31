"""Keyed message catalogues and a bridge for argparse's built-in strings."""

from __future__ import annotations

import json
from contextvars import ContextVar, Token
from gettext import NullTranslations
from importlib.resources import files
from typing import Any

from zero_sievert.vocabulary import ACTION_NAMES

SUPPORTED_LANGUAGES = tuple(ACTION_NAMES)
_language: ContextVar[str] = ContextVar("zsedit_language", default="en_GB")
_catalogues: dict[str, NullTranslations] = {}

ARGPARSE_KEYS = {
    "usage: ": "argparse.usage",
    "positional arguments": "argparse.positionals",
    "options": "argparse.options",
    "subcommands": "argparse.subcommands",
    "show this help message and exit": "argparse.help_action",
    "the following arguments are required: %s": "argparse.required",
    "unrecognized arguments: %s": "argparse.unrecognized",
    "argument %(argument_name)s: %(message)s": "argparse.argument_error",
    "expected one argument": "argparse.expected_one",
    "expected at most one argument": "argparse.expected_at_most_one",
    "expected at least one argument": "argparse.expected_at_least_one",
    "invalid %(type)s value: %(value)r": "argparse.invalid_type",
    "invalid choice: %(value)r (choose from %(choices)s)": "argparse.invalid_choice",
    "invalid choice: %(value)r, maybe you meant %(closest)r? (choose from %(choices)s)": "argparse.invalid_choice_suggestion",
    "%(prog)s: error: %(message)s\n": "argparse.error",
    "%(prog)s: warning: %(message)s\n": "argparse.warning",
    "ambiguous option: %(option)s could match %(matches)s": "argparse.ambiguous_option",
    "not allowed with argument %s": "argparse.not_allowed_with",
    "one of the arguments %s is required": "argparse.one_required",
    "unexpected option string: %s": "argparse.unexpected_option",
    "ignored explicit argument %r": "argparse.ignored_argument",
    "unknown parser %(parser_name)r (choices: %(choices)s)": "argparse.unknown_parser",
    "can't open '%(filename)s': %(error)s": "argparse.cannot_open",
    'argument "-" with mode %r': "argparse.argument_dash",
    " (default: %(default)s)": "argparse.default",
}


class JsonTranslations(NullTranslations):
    def __init__(self, messages: dict[str, str]) -> None:
        super().__init__()
        self.messages = messages

    def gettext(self, message: str) -> str:
        return self.messages[message]


def activate(language: str) -> Token[str]:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    return _language.set(language)


def reset(token: Token[str]) -> None:
    _language.reset(token)


def current_language() -> str:
    return _language.get()


def _translations(language: str) -> NullTranslations:
    if language not in _catalogues:
        resource = files("zero_sievert").joinpath(f"locales/{language}.json")
        messages = json.loads(resource.read_text(encoding="utf-8"))
        _catalogues[language] = JsonTranslations(messages)
    return _catalogues[language]


def gettext(key: str) -> str:
    return _translations(_language.get()).gettext(key)


def tr(key: str, /, **values: Any) -> str:
    translated = gettext(key)
    return translated.format(**values) if values else translated


def argparse_gettext(message: str) -> str:
    key = ARGPARSE_KEYS.get(message)
    return gettext(key) if key else message
