"""Loaders for the bundled KBLI 2025 reference data."""
import json
import os
from functools import lru_cache

_DIR = os.path.dirname(os.path.abspath(__file__))


@lru_cache(maxsize=1)
def load_reference() -> dict:
    with open(os.path.join(_DIR, "kbli_reference.json"), encoding="utf-8") as f:
        return json.load(f)


def load_categories() -> list:
    """List of 22 category dicts: {code, name, scope, keywords}."""
    return load_reference()["categories"]


@lru_cache(maxsize=1)
def category_names() -> dict:
    """Map category code -> name."""
    return {c["code"]: c["name"] for c in load_categories()}


@lru_cache(maxsize=1)
def load_golongan_pokok() -> dict:
    """2-digit divisions. NOTE: auto-extracted, needs_verification=True."""
    with open(os.path.join(_DIR, "golongan_pokok.json"), encoding="utf-8") as f:
        return json.load(f)


def golongan_pokok_divisions() -> list:
    """List of {code, category, name} for 2-digit golongan pokok."""
    return load_golongan_pokok()["divisions"]
