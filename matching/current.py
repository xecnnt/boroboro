from django.http import HttpRequest

from .models import Student

SESSION_KEY: str = "student_id"


def get_current_student(request: HttpRequest) -> Student | None:
    if hasattr(request, "_current_student"):
        cached: Student | None = getattr(request, "_current_student")
        return cached
    student: Student | None = None
    if request.user.is_authenticated:
        student = Student.objects.filter(user=request.user).first()
    if student is None:
        demo_id = request.session.get(SESSION_KEY)
        if demo_id:
            student = Student.objects.filter(pk=demo_id, user__isnull=True).first()
    setattr(request, "_current_student", student)
    return student
