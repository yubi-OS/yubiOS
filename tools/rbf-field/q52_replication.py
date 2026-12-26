"""Independent wording inventory for the second panel. Rendering only."""


def clause(a, b, v, voice, last, kind, style):
    """Render actor a and patient b with voice and mention order controlled."""
    if voice not in (0, 1) or last not in (0, 1) or style not in (0, 1):
        raise ValueError("expected binary voice, last and style")
    left, right = (b, a) if last else (a, b)
    if kind == "transfer":
        # Color and role are independent. Neither name is repeated.
        first, second = ("green", "blue") if style else ("blue", "green")
        opening = (
            f"At the reception, {left} wore {first} and {right} wore {second}. Later, "
        )
        terms = f"the person in {first}", f"the person in {second}"
    elif kind in ("former", "names"):
        # The same two openings are available to each reader.
        opening = (
            f"In the account involving {left} and {right}, "
            if style
            else f"The log mentions {left} and {right}. That evening, "
        )
        terms = ("the former", "the latter") if kind == "former" else (left, right)
    else:
        raise ValueError("unknown construction")
    agent, patient = terms[::-1] if last else terms
    action = f"{patient} was {v} by {agent}" if voice else f"{agent} {v} {patient}"
    return opening + action + "."
