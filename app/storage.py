from __future__ import annotations

from . import config
from .schemas import Profile


def _path():
    return config.data_dir() / "profile.json"


def load_profile() -> Profile:
    p = _path()
    if p.exists():
        return Profile.model_validate_json(p.read_text(encoding="utf-8"))
    return Profile()


def save_profile(profile: Profile) -> None:
    _path().write_text(profile.model_dump_json(indent=2), encoding="utf-8")
