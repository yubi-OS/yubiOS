"""Keep exposure, factual correctness and unseen examples separate."""

import pytest
from q53_data import load
from q66c_overlap import RECEIPT, audit, keys, overlap, template


def test_surface_masks_preserve_scope_order_and_voice():
    active = template("Milo sent ten maps to Iris.")
    assert active == template("Tess gave 8 keys to June.")
    assert active != template("Tess never gave 8 keys to June.")
    assert active != template("8 keys were given to June by Tess.")


def test_dyad_does_not_imply_same_roles_or_fact():
    fact = {
        "actor": "Ravi",
        "recipient": "Milo",
        "verb": "show",
        "count": 10,
        "item": "books",
        "negative": False,
    }
    test = keys([("same words", fact)])
    swapped = {**fact, "actor": "Milo", "recipient": "Ravi"}
    match = overlap([("same words", None), ("other words", swapped)], test)
    assert match["without_fact"] == 1
    shared = match["shared"]
    assert shared["dyads"] == shared["texts"] == 1
    assert shared["facts"] == shared["ordered"] == 0
    assert (
        overlap([("different words", {**fact, "negative": True})], test)["shared"][
            "facts"
        ]
        == 0
    )
    with pytest.raises(KeyError):
        keys([("partial", {"actor": "Ravi"})])


def test_public_overlap_receipt_and_exclusions():
    result = audit()
    assert result == load(RECEIPT)
    stages = result["stages"]
    assert stages["q66c_count"]["shared"]["dyads"] == 60
    assert stages["q66c_count"]["shared"]["facts"] == 0
    assert stages["q65_fields"]["shared"]["dyads"] == 64
    assert stages["q55b_roles_generator"]["shared"]["texts"] == 1
    assert stages["known_primary_union"]["shared"]["facts"] == 11
    assert result["switch"]["row_membership"] is None
    assert sum(result["switch"]["class_counts"]) == 2304
    assert result["preservation_vs_count_fit"]["primary"]["fact_hits"] == 1632
    assert result["preservation_vs_count_fit"]["undated"]["text_hits"] == 1248
    sensitivity = result["sensitivity"]
    assert sensitivity["exact_text_indices"] == [3153]
    assert len(sensitivity["same_fact_indices"]) == 110
    assert len(sensitivity["affected_blocks"]) == 9
    assert sensitivity["denominators"] == {
        "without_repeated_facts": 5010,
        "without_affected_blocks": 4400,
    }
