from django.db import transaction

from .models import MeetingRequest, Review, Student
from .services import new_rating


def submit_review(meeting: MeetingRequest, author: Student, score: int, comment: str) -> Review:
    target_id = meeting.receiver_id if author.pk == meeting.sender_id else meeting.sender_id
    with transaction.atomic():
        target = Student.objects.select_for_update().get(pk=target_id)
        review = Review.objects.create(
            meeting=meeting, author=author, target=target, score=score, comment=comment)
        target.rating = new_rating(target.rating, target.rating_count, score)
        target.rating_count += 1
        target.save(update_fields=["rating", "rating_count"])
    return review
