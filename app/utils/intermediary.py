def validate_intermediary_numbering(intermediaries: Optional[list] = None) -> list:
    if intermediaries is None:
        return []
    placements = sorted([intermediary.placement for intermediary in intermediaries])
    if placements == list(range(1, placements[-1] + 1)):
        return intermediaries
    else:
        raise ValueError(
            "multiple intermediaries should be numbered sequentially from 1"
        )
