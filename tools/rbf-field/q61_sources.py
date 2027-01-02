"""Freeze observations and source spans. No candidate generation or ranking."""

import q61_boundary as boundary
import q61_panel as panel
import q61_slots as slots
from q53_data import save, sha
from q55_data import batches
from q55_freeze import digest
from q56v_acquire import verify


def carrier(text, a, b):
    return "The file reports that " + text[a:b] + "."


def design(folder):
    rows = panel.generate()
    audit = panel.audit(rows)
    model = boundary.fit()
    audit["boundary"] = boundary.receipt(model)
    save(folder / "panel.json", rows)
    audit["panel"] = sha(folder / "panel.json")
    cuts = {}
    texts = {r["text"] for r in rows}
    for row in rows:
        t = row["text"]
        methods = {
            "naive": panel.naive(t),
            "syntax": panel.syntax(t),
            "learned": [list(s) for s in boundary.spans(model, t)],
            "oracle": row["spans"],
        }
        cuts[row["id"]] = methods
        for intervals in methods.values():
            texts.update(carrier(t, a, b) for a, b in intervals)
    save(folder / "cuts.json", cuts)
    audit["cuts"] = sha(folder / "cuts.json")
    ordered = sorted(texts, key=digest)
    batches(folder, "source", ordered)
    audit["source_keys"] = digest("\n".join(ordered))
    audit["inputs"] = len(ordered)
    return audit


def prepare(raw, folder):
    verify(raw / "weights")
    audit = design(folder)
    audit["slots"] = slots.receipt(slots.fit(raw))
    audit["q56"] = sha(raw / "weights/direction.npz")
    audit["code"] = {
        k: sha(panel.HERE / (k + ".py"))
        for k in (
            "q61_boundary",
            "q61_slots",
            "q61_score",
            "q61_panel",
            "q61_sources",
            "q55b_generate",
            "q56_select",
        )
    }
    save(folder / "audit.json", audit)
    return audit
