from django.shortcuts import get_object_or_404, redirect, render

from .models import Student
from .services import find_matches

SESSION_KEY = "student_id"
TOP_N = 5


def home(request):
    """Главный экран: выбор профиля и топ подходящих напарников."""
    students = Student.objects.prefetch_related("skills")

    if request.method == "POST":
        raw = request.POST.get("student_id", "")
        if raw.isdigit() and Student.objects.filter(pk=int(raw)).exists():
            request.session[SESSION_KEY] = int(raw)
        else:
            request.session.pop(SESSION_KEY, None)
        return redirect("home")

    seeker = None
    matches = []
    student_id = request.session.get(SESSION_KEY)
    if student_id:
        seeker = students.filter(pk=student_id).first()
        if seeker:
            matches = find_matches(seeker, students.exclude(pk=student_id))[:TOP_N]

    return render(request, "matching/home.html", {
        "students": students,
        "seeker": seeker,
        "matches": matches,
    })


def student_list(request):
    students = Student.objects.prefetch_related("skills")
    return render(request, "matching/student_list.html", {"students": students})


def student_matches(request, pk):
    students = Student.objects.prefetch_related("skills")
    seeker = get_object_or_404(students, pk=pk)
    matches = find_matches(seeker, students.exclude(pk=pk))
    return render(request, "matching/student_matches.html", {"seeker": seeker, "matches": matches})
