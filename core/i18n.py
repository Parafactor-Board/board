"""Launcher language. The Hungarian text in the code is the source; translations live in
core/lang/<code>.json as {"Hungarian text": "translation"}; a missing entry stays Hungarian.

The language comes from core/config.json "language" and is passed to the games as KERET_LANG.
"""

import json
from pathlib import Path

LANGUAGES = {"hu": "Magyar", "en": "English", "de": "Deutsch", "fr": "Français", "es": "Español",
             "it": "Italiano", "pl": "Polski"}
LANG_DIR = Path(__file__).resolve().parent / "lang"

_current = "hu"
_catalogs = {}


def language():
    return _current


def set_language(code):
    global _current
    _current = code if code in LANGUAGES else "hu"


def catalog(code):
    if code not in _catalogs:
        path = LANG_DIR / f"{code}.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        except (OSError, ValueError):
            data = {}
        _catalogs[code] = {k: v for k, v in data.items() if isinstance(v, str) and v} if isinstance(data, dict) else {}
    return _catalogs[code]


def _(text):
    return text if _current == "hu" else catalog(_current).get(text, text)


def pick(value, code=None):
    """A manifest text: a string, or {"hu": ..., "en": ...} -> the given/current language, else Hungarian,
    else the first one."""
    if not isinstance(value, dict):
        return "" if value is None else str(value)
    code = code or _current
    for key in (code, "hu"):
        if value.get(key):
            return str(value[key])
    return next((str(v) for v in value.values() if v), "")
