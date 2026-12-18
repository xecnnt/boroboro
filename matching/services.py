from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

BOTH_FORMATS = "очно/онлайн"
GOOD_RATING = 4.8

POINTS_BASE = 40
POINTS_MUTUAL = 30
POINTS_GRADE = 15
POINTS_SCHOOL = 10
POINTS_RATING = 5

RATING_PRIOR_WEIGHT = 5


class SkillLike(Protocol):
    @property
    def subject(self) -> str: ...


class StudentLike(Protocol):
    @property
    def id(self) -> int: ...

    @property
    def grade(self) -> int: ...

    @property
    def school(self) -> str: ...

    @property
    def format(self) -> str: ...

    @property
    def rating(self) -> float: ...

    @property
    def can_help(self) -> Sequence[SkillLike]: ...

    @property
    def need_help(self) -> Sequence[SkillLike]: ...


@dataclass
class Match:
    student: StudentLike
    score: int
    they_help: list[str] = field(default_factory=list)
    you_help: list[str] = field(default_factory=list)


def _subjects(skills: Iterable[SkillLike]) -> set[str]:
    return {s.subject for s in skills}


def _normalize_format(value: str) -> str:
    return "".join(value.split()).lower()


def formats_compatible(a: str, b: str) -> bool:
    fa, fb = _normalize_format(a), _normalize_format(b)
    return fa == BOTH_FORMATS or fb == BOTH_FORMATS or fa == fb


def score_pair(seeker: StudentLike, candidate: StudentLike) -> Match | None:
    if seeker.id == candidate.id:
        return None
    they_help = sorted(_subjects(candidate.can_help) & _subjects(seeker.need_help))
    if not they_help:
        return None
    if not formats_compatible(seeker.format, candidate.format):
        return None

    score = POINTS_BASE
    you_help = sorted(_subjects(seeker.can_help) & _subjects(candidate.need_help))
    if you_help:
        score += POINTS_MUTUAL
    if abs(seeker.grade - candidate.grade) <= 1:
        score += POINTS_GRADE
    if seeker.school == candidate.school:
        score += POINTS_SCHOOL
    if candidate.rating >= GOOD_RATING:
        score += POINTS_RATING

    return Match(candidate, score, they_help, you_help)


def find_matches(seeker: StudentLike, candidates: Iterable[StudentLike]) -> list[Match]:
    matches = [m for m in (score_pair(seeker, c) for c in candidates) if m]
    matches.sort(key=lambda m: (-m.score, -m.student.rating, m.student.id))
    return matches


def new_rating(current: float, count: int, score: int) -> float:
    weight = RATING_PRIOR_WEIGHT + count
    return (current * weight + score) / (weight + 1)
