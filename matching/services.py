from dataclasses import dataclass, field

BOTH_FORMATS = "очно/онлайн"
GOOD_RATING = 4.8

POINTS_BASE = 40
POINTS_MUTUAL = 30
POINTS_GRADE = 15
POINTS_SCHOOL = 10
POINTS_RATING = 5


@dataclass
class Match:
    student: object
    score: int
    they_help: list = field(default_factory=list)
    you_help: list = field(default_factory=list)


def _subjects(skills):
    return {s.subject for s in skills}


def _normalize_format(value):
    return "".join(value.split()).lower()


def formats_compatible(a, b):
    fa, fb = _normalize_format(a), _normalize_format(b)
    return fa == BOTH_FORMATS or fb == BOTH_FORMATS or fa == fb


def score_pair(seeker, candidate):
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


def find_matches(seeker, candidates):
    matches = [m for m in (score_pair(seeker, c) for c in candidates) if m]
    matches.sort(key=lambda m: (-m.score, -m.student.rating, m.student.id))
    return matches
