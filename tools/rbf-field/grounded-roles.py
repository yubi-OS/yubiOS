"""Post-hoc serialization check with a verified actor, verb and patient."""

import importlib
import sys

import torch
from grounded import DATA, Grounded, fingerprint
from reciprocal import load_bank, save

reverse = importlib.import_module("grounded-reverse")

# Independent reading key for the fixed challenge. Verify each subject and object.
PASSIVE = "paid taught followed employed helped called visited interviewed thanked advised invited supervised".split()


def run(arm):
    reader = Grounded(arm)
    vectors = load_bank(DATA, "challenge", reverse.sources())[25:49]
    rows = []
    for j, ((verb, query), v) in enumerate(zip(reverse.roles(), vectors, strict=True)):
        x, y = reverse.NAMES[:: 1 if j % 2 == 0 else -1]
        ev = dict(
            actor=x, verb=verb, patient=y, source=query, vector_sha256=fingerprint(v)
        )

        def render(a, b):
            return reader.respond(v, dict(ev, actor=a, patient=b))["text"]

        text = render(x, y)
        flipped = render(y, x)

        def valid(t, a, b):
            return t in (f"{a} {verb} {b}.", f"{b} is {PASSIVE[j//2]} by {a}.")

        assert valid(text, x, y) and valid(flipped, y, x) and not valid(flipped, x, y)
        rows.append(dict(query=query, text=text, flipped=flipped))
    return rows


if __name__ == "__main__":
    torch.set_num_threads(1)
    result = {arm: run(arm) for arm in "DE"}
    path = DATA / "roles.json"
    if sys.argv[1:] == ["write"]:
        save(path, result)
    else:
        assert result == reverse.run.read(path)
        print("Q40 actor, verb and patient replay OK")
