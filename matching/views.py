from django.contrib.auth import login
from django.shortcuts import get_object_or_404, redirect, render

from .forms import RegisterForm
from .models import Student
from .services import find_matches

SESSION_KEY = "student_id"   # демо-режим: выбор профиля из базы без входа
TOP_N = 5


def home(request):
    """Главный экран: свой профиль (после входа) или демо-профиль и топ напарников."""
    students = Student.objects.prefetch_related("skills")

    if request.method == "POST":
        # выбор демо-профиля из базы
        raw = request.POST.get("student_id", "")
        if raw.isdigit() and Student.objects.filter(pk=int(raw)).exists():
            request.session[SESSION_KEY] = int(raw)
        else:
            request.session.pop(SESSION_KEY, None)
        return redirect("home")

    seeker = None
    is_own = False
    if request.user.is_authenticated:
        seeker = students.filter(user=request.user).first()
        is_own = seeker is not None
    if seeker is None:
        demo_id = request.session.get(SESSION_KEY)
        if demo_id:
            seeker = students.filter(pk=demo_id).first()

    matches = []
    if seeker:
        matches = find_matches(seeker, students.exclude(pk=seeker.pk))[:TOP_N]

    return render(request, "matching/home.html", {
        "students": students,
        "seeker": seeker,
        "is_own": is_own,
        "matches": matches,
    })


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "matching/register.html", {"form": form})


def student_list(request):
    students = Student.objects.prefetch_related("skills")
    return render(request, "matching/student_list.html", {"students": students})


def student_matches(request, pk):
    students = Student.objects.prefetch_related("skills")
    seeker = get_object_or_404(students, pk=pk)
    matches = find_matches(seeker, students.exclude(pk=pk))
    return render(request, "matching/student_matches.html", {"seeker": seeker, "matches": matches})
