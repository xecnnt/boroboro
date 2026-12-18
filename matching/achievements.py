from collections.abc import Callable
from dataclasses import dataclass


@dataclass
class Metrics:
    registered: bool = False
    sent_requests: int = 0
    done_total: int = 0
    helped: int = 0
    received: int = 0
    helped_subjects: int = 0
    good_reviews: int = 0
    comments_received: int = 0
    reviews_written: int = 0
    rating: float = 0.0
    rating_count: int = 0


@dataclass(frozen=True)
class Achievement:
    key: str
    description: str
    target: int
    value: Callable[[Metrics], int]


@dataclass
class AchievementStatus:
    achievement: Achievement
    current: int
    earned: bool
    percent: int


ACHIEVEMENTS: list[Achievement] = [
    Achievement("registered", "Зарегистрировался в PeerUp", 1,
                lambda m: int(m.registered)),
    Achievement("first_request", "Отправил первую заявку на встречу", 1,
                lambda m: m.sent_requests),
    Achievement("first_meeting", "Провёл первую встречу", 1,
                lambda m: m.done_total),
    Achievement("five_meetings", "Провёл 5 встреч", 5,
                lambda m: m.done_total),
    Achievement("exchange", "Помог другому и получил помощь сам", 2,
                lambda m: int(m.helped >= 1) + int(m.received >= 1)),
    Achievement("three_subjects", "Провёл встречи по 3 разным предметам", 3,
                lambda m: m.helped_subjects),
    Achievement("good_review", "Получил оценку 4 или 5", 1,
                lambda m: m.good_reviews),
    Achievement("thanks", "Получил отзыв с благодарностью", 1,
                lambda m: m.comments_received),
    Achievement("reviewer", "Оценил партнёра после встречи", 1,
                lambda m: m.reviews_written),
    Achievement("reliable", "Рейтинг 4.8 и выше при 3 оценках и более", 1,
                lambda m: int(m.rating >= 4.8 and m.rating_count >= 3)),
]


def evaluate(metrics: Metrics) -> list[AchievementStatus]:
    result: list[AchievementStatus] = []
    for achievement in ACHIEVEMENTS:
        current = min(achievement.value(metrics), achievement.target)
        result.append(AchievementStatus(
            achievement=achievement,
            current=current,
            earned=current >= achievement.target,
            percent=current * 100 // achievement.target,
        ))
    return result
