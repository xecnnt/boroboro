from .current import get_current_student
from .models import MeetingRequest


def current_student(request):
    student = get_current_student(request)
    pending = 0
    if student:
        pending = student.received_requests.filter(status=MeetingRequest.Status.PENDING.value).count()
    return {"current_student": student, "pending_count": pending}
