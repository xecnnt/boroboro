import json
from pathlib import Path
from types import SimpleNamespace

from django.test import SimpleTestCase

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
