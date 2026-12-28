"""Q61 opt-in source spans. No proposed event constitutes a verified premise."""

import ssm
from q61_boundary import spans
from q61_sources import carrier


class _NonEvent(Exception):
    """Stop before requesting unrelated prose feedback."""


class _EventOnly:
    def __init__(self, generator):
        self.generator = generator

    def propose(self, row):
        proposal = self.generator.propose(row)
        if proposal["route"] != "event":
            raise _NonEvent
        if len(proposal["options"]) != 9:
            raise ValueError("expected nine Q55b captions per event")
        return proposal


def decode_events(text, model, generator, embeddings, selector):
    """Return source offsets and independent, unverified Q56 selections."""
    if not isinstance(text, str) or not text.strip() or len(text) > 4096:
        raise ValueError("expected a nonblank report of at most 4096 characters")
    if embeddings is None or selector is None:
        raise ValueError("events requires Q56 and embedding feedback")
    events = []
    reader = _EventOnly(generator)
    for a, b in spans(model, text):
        key = carrier(text, a, b)
        row = embeddings.get([key])[key]
        event = {
            "span": [a, b],
            "text": text[a:b],
            "options": [],
            "index": None,
            "frame": None,
            "verified": False,
        }
        try:
            result = ssm.decode(row, reader, embeddings, selector=selector)
        except _NonEvent:
            pass
        else:
            choice = result["selected"]
            event.update(
                options=[o["text"] for o in result["options"]],
                index=choice["index"],
                frame=choice["frame"],
            )
        events.append(event)
    return {"verified": False, "events": events}
