import json
from pathlib import Path
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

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


class ChatListTests(TestCase):
    def setUp(self) -> None:
        from .current import SESSION_KEY
        from .models import ChatMessage, MeetingRequest, Student

        def mk(pk: int, name: str) -> Student:
            return Student.objects.create(
                id=pk, name=name, grade=9, school="Школа", format="онлайн",
                available_days="пн", rating=4.5)

        self.me, self.anna, self.bob, self.eve = mk(1, "Я"), mk(2, "Анна"), mk(3, "Боб"), mk(4, "Ева")
        Status = MeetingRequest.Status
        self.active = MeetingRequest.objects.create(
            sender=self.me, receiver=self.anna, subject="Математика", status=Status.ACCEPTED)
        self.done = MeetingRequest.objects.create(
            sender=self.bob, receiver=self.me, subject="Физика", status=Status.DONE)
        MeetingRequest.objects.create(
            sender=self.me, receiver=self.eve, subject="Химия", status=Status.PENDING)
        MeetingRequest.objects.create(
            sender=self.anna, receiver=self.eve, subject="Биология", status=Status.ACCEPTED)
        ChatMessage.objects.create(meeting=self.active, author=self.me, text="Привет!")
        ChatMessage.objects.create(meeting=self.active, author=self.anna, text="Во вторник удобно?")
        session = self.client.session
        session[SESSION_KEY] = self.me.pk
        session.save()

    def test_requires_student(self) -> None:
        self.client.session.flush()
        self.client.cookies.clear()
        self.assertRedirects(self.client.get(reverse("chat_list")), reverse("home"))

    def test_lists_only_own_accepted_and_done(self) -> None:
        response = self.client.get(reverse("chat_list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([m.pk for m in response.context["active"]], [self.active.pk])
        self.assertEqual([m.pk for m in response.context["finished"]], [self.done.pk])

    def test_shows_last_message_and_other_side(self) -> None:
        response = self.client.get(reverse("chat_list"))
        chat = response.context["active"][0]
        self.assertEqual(chat.other.pk, self.anna.pk)
        self.assertEqual(chat.last_text, "Во вторник удобно?")
        self.assertFalse(chat.last_mine)
        self.assertContains(response, "Сообщений пока нет.")
        self.assertContains(response, "Чаты</a>")


class StudentProfileTests(TestCase):
    def setUp(self) -> None:
        from .current import SESSION_KEY
        from .models import Skill, Student

        def mk(pk: int, name: str) -> Student:
            return Student.objects.create(
                id=pk, name=name, grade=9, school="Школа", format="онлайн",
                available_days="пн", rating=4.5)

        self.me, self.anna = mk(1, "Я"), mk(2, "Анна")
        Skill.objects.create(student=self.me, kind="need_help", subject="Математика", topic="дроби")
        Skill.objects.create(student=self.anna, kind="can_help", subject="Математика", topic="дроби")
        session = self.client.session
        session[SESSION_KEY] = self.me.pk
        session.save()

    def test_other_profile_is_public_and_hides_private_stats(self) -> None:
        response = self.client.get(reverse("student_profile", args=[self.anna.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Анна")
        self.assertNotContains(response, "ждут ответа")

    def test_own_profile_redirects_to_cabinet(self) -> None:
        self.assertRedirects(self.client.get(reverse("student_profile", args=[self.me.pk])), reverse("profile"))

    def test_unknown_student_is_404(self) -> None:
        self.assertEqual(self.client.get(reverse("student_profile", args=[999])).status_code, 404)

    def test_request_button_only_with_matching_subject(self) -> None:
        url = reverse("student_profile", args=[self.anna.pk])
        self.assertTrue(self.client.get(url).context["can_request"])
        self.me.skills.all().delete()
        self.assertFalse(self.client.get(url).context["can_request"])

    def test_works_without_current_student(self) -> None:
        self.client.cookies.clear()
        response = self.client.get(reverse("student_profile", args=[self.anna.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["can_request"])
