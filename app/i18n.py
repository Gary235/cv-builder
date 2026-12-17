import json
from functools import lru_cache
from pathlib import Path

LOCALES = Path(__file__).parent / "locales"
SUPPORTED = ("es", "en")


@lru_cache
def load(lang: str) -> dict:
    lang = lang if lang in SUPPORTED else "es"
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def t(lang: str, key: str, **kw) -> str:
    s = load(lang).get(key) or load("en").get(key, key)
    return s.format(**kw) if kw else s
