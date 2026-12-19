"""Loaders for the bundled KBLI 2025 reference data and thematic extensions."""
import json
import os
from functools import lru_cache

_DIR = os.path.dirname(os.path.abspath(__file__))


@lru_cache(maxsize=1)
def load_reference() -> dict:
    with open(os.path.join(_DIR, "kbli_reference.json"), encoding="utf-8") as f:
        return json.load(f)


def load_categories(include_thematic: bool = False) -> list:
    """List of 22 KBLI category dicts (optionally + thematic non-KBLI categories)."""
    cats = list(load_reference()["categories"])
    if include_thematic:
        cats.extend(load_thematic_categories())
    return cats


@lru_cache(maxsize=1)
def load_thematic_categories() -> list:
    """Non-KBLI thematic categories (Kemiskinan, Tenaga Kerja & Pengangguran)."""
    path = os.path.join(_DIR, "thematic_categories.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("categories", [])


@lru_cache(maxsize=2)
def category_names(include_thematic: bool = True) -> dict:
    """Map category code -> name (includes thematic categories by default)."""
    return {c["code"]: c["name"] for c in load_categories(include_thematic=include_thematic)}


@lru_cache(maxsize=1)
def load_golongan_pokok() -> dict:
    """2-digit KBLI 2025 divisions (87 golongan pokok)."""
    with open(os.path.join(_DIR, "golongan_pokok.json"), encoding="utf-8") as f:
        return json.load(f)


def golongan_pokok_divisions() -> list:
    """List of {code, category, name} for 2-digit golongan pokok."""
    return load_golongan_pokok()["divisions"]
