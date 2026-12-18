from .models import Student

SESSION_KEY = "student_id"


def get_current_student(request):
    if hasattr(request, "_current_student"):
        return request._current_student
    student = None
    if request.user.is_authenticated:
        student = Student.objects.filter(user=request.user).first()
    if student is None:
        demo_id = request.session.get(SESSION_KEY)
        if demo_id:
            student = Student.objects.filter(pk=demo_id, user__isnull=True).first()
    request._current_student = student
    return student
