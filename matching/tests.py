import json
from pathlib import Path
from types import SimpleNamespace

from django.test import SimpleTestCase

from .services import find_matches, score_pair

DATA = Path(__file__).resolve().parent / "data" / "students_base.json"


def load_profiles():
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
    def test_example_from_appendix(self):
        # Кюннэй (id 6) -> Алгыс (id 37) и обратно: по 100 баллов
        p = load_profiles()
        self.assertEqual(score_pair(p[6], p[37]).score, 100)
        self.assertEqual(score_pair(p[37], p[6]).score, 100)

    def test_no_self_match_and_sorted(self):
        p = load_profiles()
        for seeker in p.values():
            matches = find_matches(seeker, p.values())
            self.assertNotIn(seeker.id, [m.student.id for m in matches])
            keys = [(-m.score, -m.student.rating, m.student.id) for m in matches]
            self.assertEqual(keys, sorted(keys))
