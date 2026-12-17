from django.shortcuts import get_object_or_404, render

from .models import Student
from .services import find_matches


def student_list(request):
    students = Student.objects.prefetch_related("skills")
    return render(request, "matching/student_list.html", {"students": students})


def student_matches(request, pk):
    students = Student.objects.prefetch_related("skills")
    seeker = get_object_or_404(students, pk=pk)
    matches = find_matches(seeker, students.exclude(pk=pk))
    return render(request, "matching/student_matches.html", {"seeker": seeker, "matches": matches})
