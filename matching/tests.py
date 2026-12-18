import json
from pathlib import Path
from types import SimpleNamespace

from django.test import SimpleTestCase

from .achievements import Metrics, evaluate
from .leaderboard import build_top
from .levels import THRESHOLDS, compute_xp, level_info
from .services import RATING_PRIOR_WEIGHT, find_matches, new_rating, score_pair

DATA: Path = Path(__file__).resolve().parent / "data" / "students_base.json"


def load_profiles() -> dict[int, SimpleNamespace]:
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    return {
        r["id"]: SimpleNamespace(
            **{k: v for k, v in r.items() if k not in ("can_help", "need_help")},
            can_help=[SimpleNamespace(**i) for i in r["can_help"]],
            need_help=[SimpleNamespace(**i) for i in r["need_help"]],
        )
        for r in rows
    }


class MatchingTests(SimpleTestCase):
    def test_example_from_appendix(self) -> None:
        p = load_profiles()
        self.assertEqual(score_pair(p[6], p[37]).score, 100)
        self.assertEqual(score_pair(p[37], p[6]).score, 100)

    def test_no_self_match_and_sorted(self) -> None:
        p = load_profiles()
        for seeker in p.values():
            matches = find_matches(seeker, p.values())
            self.assertNotIn(seeker.id, [m.student.id for m in matches])
            keys = [(-m.score, -m.student.rating, m.student.id) for m in matches]
            self.assertEqual(keys, sorted(keys))


class RatingTests(SimpleTestCase):
    def test_rating_moves_toward_score(self) -> None:
        self.assertGreater(new_rating(4.5, 0, 5), 4.5)
        self.assertLess(new_rating(4.5, 0, 5), 5.0)
        self.assertLess(new_rating(4.5, 0, 1), 4.5)

    def test_incremental_equals_weighted_average(self) -> None:
        rating, count = 4.5, 0
        scores = [5, 5, 3, 4]
        for score in scores:
            rating = new_rating(rating, count, score)
            count += 1
        expected = (RATING_PRIOR_WEIGHT * 4.5 + sum(scores)) / (RATING_PRIOR_WEIGHT + len(scores))
        self.assertAlmostEqual(rating, expected)


class AchievementTests(SimpleTestCase):
    def earned(self, metrics: Metrics) -> set[str]:
        return {s.achievement.key for s in evaluate(metrics) if s.earned}

    def test_new_user_has_only_registration(self) -> None:
        self.assertEqual(self.earned(Metrics(registered=True)), {"registered"})

    def test_first_meeting(self) -> None:
        keys = self.earned(Metrics(registered=True, done_total=1, helped=1))
        self.assertIn("first_meeting", keys)
        self.assertNotIn("five_meetings", keys)

    def test_three_subjects_progress(self) -> None:
        status = {s.achievement.key: s for s in evaluate(Metrics(helped_subjects=2))}["three_subjects"]
        self.assertFalse(status.earned)
        self.assertEqual((status.current, status.percent), (2, 66))
        self.assertIn("three_subjects", self.earned(Metrics(helped_subjects=3)))

    def test_exchange_needs_both_sides(self) -> None:
        self.assertNotIn("exchange", self.earned(Metrics(helped=2)))
        self.assertIn("exchange", self.earned(Metrics(helped=1, received=1)))

    def test_reliable_needs_enough_reviews(self) -> None:
        self.assertNotIn("reliable", self.earned(Metrics(rating=4.9, rating_count=2)))
        self.assertIn("reliable", self.earned(Metrics(rating=4.9, rating_count=3)))


class LevelTests(SimpleTestCase):
    def test_xp_sum(self) -> None:
        metrics = Metrics(helped=2, received=1, sent_requests=3, reviews_written=1, good_reviews=1)
        self.assertEqual(compute_xp(metrics), 2 * 20 + 10 + 3 * 2 + 5 + 10)

    def test_level_boundaries(self) -> None:
        self.assertEqual(level_info(0).number, 1)
        self.assertEqual(level_info(49).number, 1)
        self.assertEqual(level_info(50).number, 2)
        self.assertEqual(level_info(119).number, 2)
        self.assertEqual(level_info(120).number, 3)

    def test_progress_to_next(self) -> None:
        info = level_info(85)
        self.assertEqual((info.number, info.to_next, info.percent), (2, 35, 50))

    def test_max_level(self) -> None:
        info = level_info(THRESHOLDS[-1] + 500)
        self.assertEqual(info.number, len(THRESHOLDS))
        self.assertTrue(info.is_max)
        self.assertEqual(info.percent, 100)


class LeaderboardTests(SimpleTestCase):
    def test_sorted_by_xp_then_rating_then_id(self) -> None:
        students = [
            SimpleNamespace(id=1, rating=4.5),
            SimpleNamespace(id=2, rating=4.9),
            SimpleNamespace(id=3, rating=4.9),
            SimpleNamespace(id=4, rating=4.0),
        ]
        rows = build_top(students, {4: 100, 1: 20})
        self.assertEqual([r.student.id for r in rows], [4, 1, 2, 3])
        self.assertEqual([r.place for r in rows], [1, 2, 3, 4])
        self.assertEqual(rows[0].level, 2)
