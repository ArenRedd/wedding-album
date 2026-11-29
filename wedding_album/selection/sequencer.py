from __future__ import annotations

from collections import defaultdict

from ..models import Photo
from ..util import natural_key


def assign_sequence(records: list[Photo], order: str = "events") -> list[Photo]:
    """Assigns a deterministic album order per the configured ordering mode.

    events:        group by folder (natural sort), chronological within folder
    chronological: global by capture time (name as fallback)
    name:          natural sort of the full relative path
    """
    if order == "name":
        numbered = sorted(enumerate(records), key=lambda t: natural_key(str(getattr(t[1], "path", ""))))
    elif order == "chronological":
        numbered = sorted(
            enumerate(records),
            key=lambda t: (t[1].taken or 0, natural_key(str(t[1].path))),
        )
    else:  # events
        grouped: dict[str, list[Photo]] = defaultdict(list)
        for r in records:
            grouped[r.folder].append(r)
        folder_order = sorted(grouped.keys(), key=natural_key)
        ordered: list[Photo] = []
        for folder in folder_order:
            sub = sorted(
                grouped[folder],
                key=lambda r: (r.taken or 0, natural_key(str(r.path))),
            )
            ordered.extend(sub)
        numbered = list(enumerate(ordered))

    for pos, (_, rec) in enumerate(numbered):
        rec.seq = pos
    return [rec for _, rec in numbered]