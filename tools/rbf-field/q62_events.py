"""Opt-in SSM readout. Track possible mention groupings independently of truth."""

import ssm
from q55b_generate import parse
from q60_acquire import expand
from q61_events import _EventOnly, _NonEvent
from q61_sources import carrier
from q62_context import infer


class Expanded:
    def __init__(self, generator):
        self.generator = generator

    def propose(self, row):
        return expand(self.generator.propose(row))


def summarize(events, relation):
    """Do not merge unresolved claims or silently discard an opposing denial."""
    if (
        len(events) > 2
        or (len(events) == 2 and relation not in {"same", "distinct", "unknown"})
        or (len(events) < 2 and relation != "none")
    ):
        raise ValueError("inconsistent mention count")
    asserted = [i for i, e in enumerate(events) if e["scope"] == "asserted"]
    partitions = [[[i] for i in range(len(events))]]
    if relation == "same":
        partitions = [[[0, 1]]]
    if relation == "unknown":
        partitions.append([[0, 1]])
    state = "unresolved"
    if relation == "same" and asserted == [0, 1]:
        a, b = [e["frame"] for e in events]
        if a is not None and b is not None:
            if a == b:
                state = "agreement"
            elif a == dict(b, negative=not b["negative"]):
                state = "polarity-conflict"
            else:
                state = "different-fields"
    return {
        "identity": relation,
        "possible_partitions": partitions,
        "same_event_check": state,
        "asserted_indices": asserted,
        "verified": False,
    }


def decode_scoped(
    text,
    model,
    generator,
    embeddings,
    selector,
    *,
    identity_model=None,
    relation_reader=None,
    candidates=Expanded,
):
    if embeddings is None or selector is None:
        raise ValueError("scoped events require candidate feedback")
    status = infer(model, text)
    if relation_reader is not None:
        if identity_model is not None:
            raise ValueError("use one relation reader")
        status["identity"] = relation_reader(text, status["mentions"])
    if identity_model is not None:
        from q62_identity import relation

        status["identity"] = relation(identity_model, text, status["mentions"])
    events = []
    for m in status["mentions"]:
        a, b = m["span"]
        key = carrier(text, a, b)
        x = embeddings.get([key])[key]
        result = dict(
            m, text=text[a:b], frame=None, index=None, options=[], verified=False
        )
        try:
            answer = ssm.decode(
                x, candidates(_EventOnly(generator)), embeddings, selector=selector
            )
        except _NonEvent:
            pass
        else:
            picked = answer["selected"]
            if picked["verified"] or parse(picked["caption"]) != picked["frame"]:
                raise ValueError("invalid selected transfer")
            result.update(
                options=[o["text"] for o in answer["options"]],
                index=picked["index"],
                frame=picked["frame"],
            )
        events.append(result)
    return {"mentions": events, **summarize(events, status["identity"])}
