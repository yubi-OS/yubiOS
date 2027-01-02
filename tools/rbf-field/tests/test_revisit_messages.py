"""Check the independent message panel, counts and three-view cosine identity."""

import json
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[3] / "papers/data/rbf-field/revisit/messages"


@pytest.mark.parametrize("style", ["explicit", "paraphrase"])
def test_receiver_without_intended_label(style):
    rows = json.loads((HERE / "messages.json").read_text())
    assert len({s[k] for s in rows for k in ("explicit", "paraphrase")}) == 56
    results = json.loads((HERE / "receivers.json").read_text())[style]
    with np.load(HERE / "differences.npz", allow_pickle=False) as gap:
        for kind, n, base in [("family", 6, "native"), ("occupation", 22, "headings")]:
            data = results[kind]
            expected = [x["label"] for x in rows if x["group"] == kind]
            assert len(expected) == n
            assert data["sent"] == expected
            for record in data["channels"].values():
                assert record["faithful"] == sum(
                    x == y for x, y in zip(expected, record["outputs"], strict=True)
                )
                assert record["faithful"] - data["channels"][base]["faithful"] == len(
                    record["repairs"]
                ) - len(record["harms"])
        # Subtracting a different constant from every view leaves the mean's rank unchanged.
        matrix = np.mean(
            [gap[f"{style}_occupation_view{k}"] for k in range(1, 4)], axis=0
        )
        np.testing.assert_allclose(
            matrix - matrix.max(axis=1, keepdims=True),
            gap[f"{style}_occupation_combined"],
            atol=1e-14,
            rtol=0,
        )
        labels = np.array(results["occupation"]["sent"])
        assert (
            labels[matrix.argmax(1)].tolist()
            == results["occupation"]["channels"]["mean"]["outputs"]
        )
