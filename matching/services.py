"""Алгоритм подбора напарников (Приложение № 1 к паспорту кейса).

Работает с любыми объектами, у которых есть поля id, grade, school, format,
rating, can_help и need_help (списки объектов с атрибутом subject),
поэтому подходит и для моделей Django, и для тестов без базы данных.
"""
from dataclasses import dataclass, field

BOTH_FORMATS = "очно/онлайн"
GOOD_RATING = 4.8

POINTS_BASE = 40      # Б может помочь по нужному предмету
POINTS_MUTUAL = 30    # А может помочь Б (взаимный обмен)
POINTS_GRADE = 15     # разница классов не больше 1
POINTS_SCHOOL = 10    # одна школа
POINTS_RATING = 5     # рейтинг кандидата >= 4.8


@dataclass
class Match:
    student: object
    score: int
    they_help: list = field(default_factory=list)  # предметы, по которым кандидат поможет искателю
    you_help: list = field(default_factory=list)   # предметы, по которым искатель поможет кандидату


def _subjects(skills):
    return {s.subject for s in skills}


def _normalize_format(value):
    # в данных «очно / онлайн», в паспорте местами «очно/онлайн»
    return "".join(value.split()).lower()


def formats_compatible(a, b):
    fa, fb = _normalize_format(a), _normalize_format(b)
    return fa == BOTH_FORMATS or fb == BOTH_FORMATS or fa == fb


def score_pair(seeker, candidate):
    """Оценка кандидата для искателя: Match или None, если не прошёл фильтрацию."""
    # Этап 1. Фильтрация
    if seeker.id == candidate.id:
        return None
    they_help = sorted(_subjects(candidate.can_help) & _subjects(seeker.need_help))
    if not they_help:
        return None
    if not formats_compatible(seeker.format, candidate.format):
        return None

    # Этап 2. Баллы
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
    """Этап 3. Сортировка: балл ↓, рейтинг ↓, id ↑."""
    matches = [m for m in (score_pair(seeker, c) for c in candidates) if m]
    matches.sort(key=lambda m: (-m.score, -m.student.rating, m.student.id))
    return matches
