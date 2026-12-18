from django.contrib import messages
from django.contrib.auth import login
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .current import SESSION_KEY, get_current_student
from .forms import MeetingRequestForm, RegisterForm
from .models import MeetingRequest, Student
from .services import find_matches

TOP_N = 5

Status = MeetingRequest.Status

TRANSITIONS = {
    "accept": ({Status.PENDING.value}, Status.ACCEPTED.value, {"receiver"}, "Заявка принята."),
    "decline": ({Status.PENDING.value}, Status.DECLINED.value, {"receiver"}, "Заявка отклонена."),
    "cancel": ({Status.PENDING.value, Status.ACCEPTED.value}, Status.CANCELLED.value, {"sender"}, "Заявка отменена."),
    "done": ({Status.ACCEPTED.value}, Status.DONE.value, {"sender", "receiver"}, "Встреча отмечена как проведённая."),
}


def home(request):
    students = Student.objects.prefetch_related("skills")

    if request.method == "POST":
        raw = request.POST.get("student_id", "")
        if raw.isdigit() and Student.objects.filter(pk=int(raw), user__isnull=True).exists():
            request.session[SESSION_KEY] = int(raw)
        else:
            request.session.pop(SESSION_KEY, None)
        return redirect("home")

    seeker = get_current_student(request)
    is_own = bool(seeker and request.user.is_authenticated and seeker.user_id == request.user.pk)

    matches = []
    if seeker:
        matches = find_matches(seeker, students.exclude(pk=seeker.pk))[:TOP_N]

    return render(request, "matching/home.html", {
        "students": students.filter(user__isnull=True),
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


def request_create(request, pk):
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди или выбери демо-профиль, чтобы отправлять заявки.")
        return redirect("home")

    receiver = get_object_or_404(Student, pk=pk)
    if receiver.pk == me.pk:
        messages.error(request, "Нельзя отправить заявку самому себе.")
        return redirect("home")

    subjects = sorted(
        {s.subject for s in receiver.can_help} & {s.subject for s in me.need_help})
    if not subjects:
        messages.error(request, "С этим учеником нет подходящих предметов.")
        return redirect("home")

    form = MeetingRequestForm(request.POST or None, subjects=subjects)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        duplicate = MeetingRequest.objects.filter(
            sender=me, receiver=receiver, subject=data["subject"], status=Status.PENDING.value)
        if duplicate.exists():
            form.add_error("subject", "Такая заявка уже отправлена и ждёт ответа.")
        else:
            MeetingRequest.objects.create(
                sender=me,
                receiver=receiver,
                subject=data["subject"],
                topic=data["topic"],
                preferred_time=data["preferred_time"],
                message=data["message"],
            )
            messages.success(request, f"Заявка отправлена: {receiver.name}.")
            return redirect("request_list")

    return render(request, "matching/request_form.html", {"form": form, "receiver": receiver})


def request_list(request):
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди или выбери демо-профиль, чтобы увидеть заявки.")
        return redirect("home")
    base = MeetingRequest.objects.select_related("sender", "receiver")
    return render(request, "matching/requests.html", {
        "incoming": base.filter(receiver=me),
        "outgoing": base.filter(sender=me),
    })


@require_POST
def request_action(request, pk, action):
    me = get_current_student(request)
    if me is None:
        return redirect("home")
    if action not in TRANSITIONS:
        raise Http404
    meeting = get_object_or_404(
        MeetingRequest.objects.filter(Q(sender=me) | Q(receiver=me)), pk=pk)

    allowed_from, new_status, roles, text = TRANSITIONS[action]
    role = "sender" if meeting.sender_id == me.pk else "receiver"
    if meeting.status in allowed_from and role in roles:
        meeting.status = new_status
        meeting.save(update_fields=["status"])
        messages.success(request, text)
    else:
        messages.error(request, "Это действие сейчас недоступно.")
    return redirect("request_list")
