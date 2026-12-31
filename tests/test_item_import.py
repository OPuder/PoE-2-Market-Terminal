import pytest

from poe2_market_terminal.item_import import ItemTextRequest, parse_item_text


def test_parse_copied_rare_item_text_extracts_base_and_modifier_candidates():
    result = parse_item_text(
        ItemTextRequest(
            item_text="""Rarity: Rare
Doom Song
Expert Dualstring Bow
--------
Bow
Physical Damage: 100-200
--------
+2 to Level of all Projectile Skills
25% increased Attack Speed
+120 to maximum Life
"""
        )
    )
    assert result["rarity"] == "Rare"
    assert result["item_name"] == "Doom Song"
    assert result["item_base"] == "Expert Dualstring Bow"
    assert "+2 to Level of all Projectile Skills" in result["mods"]\n    assert "Physical Damage: 100-200" not in result["mods"]
    assert result["requires_review"] is True


def test_parser_rejects_text_without_item_header():
    with pytest.raises(ValueError):
        parse_item_text(ItemTextRequest(item_text="This is not a copied item at all."))
