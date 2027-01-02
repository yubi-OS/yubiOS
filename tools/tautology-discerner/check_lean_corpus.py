"""Exercise the text classifier on the pinned Lean statements, excluding proofs.

Classifier labels describe how the text parser sees Lean syntax. Only the
separate kernel replay and axiom checks determine theorem validity.
"""

from collections import Counter
from pathlib import Path
import sys

from tautology_discerner import classify, token_permutation_null

ROOT = Path(__file__).resolve().parents[2]
LEAN = ROOT / "papers/data/lean"
sys.path.insert(0, str(LEAN))
import pin_statements as pins


def read_corpus(root=ROOT):
    folder = root / "papers/data/lean"
    sources = set(folder.glob("*.lean"))
    seen = set()
    rows = []
    for path in sorted(folder.glob("*-scope.json")):
        manifest = pins.load_manifest(path)
        source = root / (manifest.get("lean_file") or manifest["file"])
        if source not in sources or source in seen:
            raise ValueError(f"Unexpected or duplicate Lean module: {source}")
        seen.add(source)
        extracted = pins.extract_theorems(source.read_text(encoding="utf-8"))
        if not extracted:
            raise ValueError(f"Empty theorem corpus: {source}")
        listed = set()
        for entry in manifest["theorems"]:
            name = entry["name"]
            if name in listed:
                raise ValueError(f"Duplicate manifest declaration: {name}")
            listed.add(name)
            # Compiler equations have no theorem text. Lean enumerates and
            # axiom-checks them. Never let one consume an authored source pin.
            if entry.get("status") == "lean-generated":
                origin = entry.get("origin")
                if (not isinstance(origin, str) or not origin.strip()
                        or "statement" in entry or "statement_sha256" in entry):
                    raise ValueError(f"Invalid generated declaration: {name}")
                continue
            if entry.get("status") != "lean-proved":
                raise ValueError(f"Unknown theorem status: {name}")
            theorem = extracted.pop(name.split(".")[-1], None)
            if not theorem or theorem["sha256"] != entry.get("statement_sha256"):
                raise ValueError(f"Missing, duplicate or changed statement: {name}")
            rows.append((name, theorem["statement"]))
        if extracted:
            raise ValueError(f"Unpinned theorems in {source}: {sorted(extracted)}")
    if not rows or seen != sources:
        raise ValueError(f"Incomplete Lean corpus: {sorted(sources - seen)}")
    return rows, len(seen)


def main():
    rows, modules = read_corpus()
    counts = Counter()
    for name, statement in rows:
        verdict = classify(statement)["verdict"]
        if verdict not in {"Tautology", "Falsifiable", "Paradox", "Undecidable"}:
            raise ValueError(f"Unexpected verdict for {name}: {verdict}")
        if verdict != classify(statement)["verdict"]:
            raise ValueError(f"Non-deterministic classifier for {name}")
        counts[verdict] += 1
        if verdict == "Falsifiable":
            check = token_permutation_null(statement, n_draws=50, seed=20260825)
            if not check["operator_mutation_sensitive"]:
                raise ValueError(f"Insensitive to operator mutation: {name}")
            if not check["alpha_renaming_invariant"]:
                raise ValueError(f"Alpha-renaming changed {name}")
    if not counts["Falsifiable"]:
        raise ValueError("No statements exercised the structural null")
    print(f"LEAN_CORPUS_OK {modules} modules, {len(rows)} pinned statements. "
          f"Text classifications: {dict(counts)}")


if __name__ == "__main__":
    main()
