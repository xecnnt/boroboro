from dataclasses import dataclass

from .achievements import Metrics

XP_HELPED = 20
XP_RECEIVED = 10
XP_REQUEST = 2
XP_REVIEW_WRITTEN = 5
XP_GOOD_REVIEW = 10

XP_RULES: list[tuple[int, str]] = [
    (XP_HELPED, "за проведённую встречу, где ты помогал"),
    (XP_RECEIVED, "за проведённую встречу, где помогали тебе"),
    (XP_GOOD_REVIEW, "за оценку 4 или 5 от партнёра"),
    (XP_REVIEW_WRITTEN, "за оценку партнёра после встречи"),
    (XP_REQUEST, "за отправленную заявку"),
]

THRESHOLDS: list[int] = [0, 50, 120, 210, 320, 450, 600, 770, 960, 1170]


@dataclass
class LevelInfo:
    number: int
    xp: int
    floor: int
    ceiling: int | None
    to_next: int
    percent: int
    is_max: bool


def compute_xp(metrics: Metrics) -> int:
    return (
        metrics.helped * XP_HELPED
        + metrics.received * XP_RECEIVED
        + metrics.sent_requests * XP_REQUEST
        + metrics.reviews_written * XP_REVIEW_WRITTEN
        + metrics.good_reviews * XP_GOOD_REVIEW
    )


def level_info(xp: int) -> LevelInfo:
    number = 1
    for index, threshold in enumerate(THRESHOLDS, start=1):
        if xp >= threshold:
            number = index
    floor = THRESHOLDS[number - 1]
    if number == len(THRESHOLDS):
        return LevelInfo(number, xp, floor, None, 0, 100, True)
    ceiling = THRESHOLDS[number]
    return LevelInfo(
        number=number,
        xp=xp,
        floor=floor,
        ceiling=ceiling,
        to_next=ceiling - xp,
        percent=(xp - floor) * 100 // (ceiling - floor),
        is_max=False,
    )
