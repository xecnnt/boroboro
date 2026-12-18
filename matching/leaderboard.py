from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

from .levels import level_info


class Rankable(Protocol):
    @property
    def id(self) -> int: ...

    @property
    def rating(self) -> float: ...


@dataclass
class TopRow:
    place: int
    student: Rankable
    xp: int
    level: int


def build_top(students: Iterable[Rankable], xp_by_id: Mapping[int, int]) -> list[TopRow]:
    scored = [(s, xp_by_id.get(s.id, 0)) for s in students]
    scored.sort(key=lambda pair: (-pair[1], -pair[0].rating, pair[0].id))
    return [
        TopRow(place=place, student=student, xp=xp, level=level_info(xp).number)
        for place, (student, xp) in enumerate(scored, start=1)
    ]
