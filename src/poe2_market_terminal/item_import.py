"""Best-effort parser for user-pasted Path of Exile item text."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field


class ItemTextRequest(BaseModel):
    item_text: str = Field(min_length=10, max_length=20_000)


def _looks_like_modifier(line: str) -> bool:
    lowered = line.casefold()
    markers = (
        "%",
        " to ",
        "adds ",
        "increased ",
        "reduced ",
        "gain ",
        "gains ",
        "regenerate ",
        "recover ",
        "critical ",
        "attack speed",
        "cast speed",
        "movement speed",
        "resistance",
        "armour",
        "evasion",
        "energy shield",
        "damage",
        "projectile skills",
        "all skills",
        "maximum life",
        "maximum mana",
        "block chance",
        "attributes",
        "stun threshold",
        "rarity of items",
        "area contains",
        "map contains",
        "waystone drop chance",
        "monsters have",
        "additional monsters",
    )
    if lowered.startswith(
        (
            "item level",
            "requires ",
            "quality:",
            "sockets:",
            "rune:",
            "physical damage:",
            "elemental damage:",
            "armour:",
            "evasion:",
            "energy shield:",
            "attack time:",
            "critical hit chance:",
            "weapon range:",
        )
    ):
        return False
    return any(marker in lowered for marker in markers) or bool(re.match(r"^[+−-]?\d", line))


def parse_item_text(request: ItemTextRequest) -> dict[str, object]:
    """Extract editable item fields; candidates must be reviewed before saving."""
    lines = [line.strip() for line in request.item_text.splitlines() if line.strip()]
    rarity_index = next(
        (index for index, line in enumerate(lines) if line.casefold().startswith("rarity:")),
        None,
    )
    if rarity_index is None or rarity_index + 2 >= len(lines):
        raise ValueError("Could not identify item rarity, name and base type in the pasted text.")

    rarity = lines[rarity_index].split(":", 1)[1].strip()
    item_name = lines[rarity_index + 1]
    item_base = lines[rarity_index + 2]
    mods = list(
        dict.fromkeys(line for line in lines[rarity_index + 3 :] if _looks_like_modifier(line))
    )
    tier = None
    for line in lines:
        match = re.search(r"(?:Waystone\s+)?Tier\s*:\s*(\d+)", line, re.IGNORECASE)
        if match:
            tier = int(match.group(1))
            break
    lowered_base = item_base.casefold()
    item_family = (
        "waystone"
        if "waystone" in lowered_base
        else "tablet"
        if "tablet" in lowered_base
        else "equipment"
    )
    return {
        "rarity": rarity,
        "item_name": item_name,
        "item_base": item_base,
        "item_family": item_family,
        "tier": tier,
        "mods": mods[:12],
        "requires_review": True,
        "note": "Modifier candidates are extracted heuristically. Verify and edit them before recording a price.",
    }
