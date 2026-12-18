from django.db.models import Count

from .achievements import Metrics
from .levels import compute_xp
from .models import MeetingRequest, Review, Student

Status = MeetingRequest.Status


def collect_metrics(student: Student) -> Metrics:
    done = MeetingRequest.objects.filter(status=Status.DONE.value)
    helped = done.filter(receiver=student)
    received = done.filter(sender=student)
    reviews_in = Review.objects.filter(target=student)
    helped_count = helped.count()
    received_count = received.count()
    return Metrics(
        registered=student.user_id is not None,
        sent_requests=MeetingRequest.objects.filter(sender=student).count(),
        done_total=helped_count + received_count,
        helped=helped_count,
        received=received_count,
        helped_subjects=helped.order_by().values("subject").distinct().count(),
        good_reviews=reviews_in.filter(score__gte=4).count(),
        comments_received=reviews_in.exclude(comment="").count(),
        reviews_written=Review.objects.filter(author=student).count(),
        rating=student.rating,
        rating_count=student.rating_count,
    )


def collect_all_xp() -> dict[int, int]:
    done = MeetingRequest.objects.filter(status=Status.DONE.value)
    helped = dict(done.order_by().values_list("receiver_id").annotate(n=Count("id")))
    received = dict(done.order_by().values_list("sender_id").annotate(n=Count("id")))
    sent = dict(MeetingRequest.objects.order_by().values_list("sender_id").annotate(n=Count("id")))
    written = dict(Review.objects.order_by().values_list("author_id").annotate(n=Count("id")))
    good = dict(
        Review.objects.filter(score__gte=4).order_by().values_list("target_id").annotate(n=Count("id")))

    result: dict[int, int] = {}
    for student_id in set(helped) | set(received) | set(sent) | set(written) | set(good):
        result[student_id] = compute_xp(Metrics(
            helped=helped.get(student_id, 0),
            received=received.get(student_id, 0),
            sent_requests=sent.get(student_id, 0),
            reviews_written=written.get(student_id, 0),
            good_reviews=good.get(student_id, 0),
        ))
    return result
