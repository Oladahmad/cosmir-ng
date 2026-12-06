"""Curated YouTube discovery seeds.

These values are discovery aids only. They are not verified language labels.
"""

from __future__ import annotations

from typing import Final


SEARCH_QUERIES: Final[dict[str, tuple[str, ...]]] = {
    "Yoruba": ("Nigerian Yoruba song official video lyrics", "Yoruba music Nigeria official song"),
    "English": ("Nigerian music English lyrics official video", "Nigerian English song official music video"),
    "Nigerian Pidgin": ("Nigerian pidgin song official lyrics", "Naija pidgin music official video"),
    "Igbo": ("Igbo Nigerian song official lyrics", "Igbo music official video Nigeria"),
    "Hausa": ("Hausa Nigerian song official lyrics", "Hausa music official video Nigeria"),
    "Other Nigerian languages": ("Nigerian indigenous language song official video", "Edo Tiv Efik Urhobo Nupe Nigerian music"),
}


def all_discovery_groups() -> tuple[str, ...]:
    """Return configured discovery-group labels in stable order."""
    return tuple(SEARCH_QUERIES)
