<<<<<<< HEAD
from collections.abc import Iterable

from django.contrib import messages
from django.contrib.auth import login
from django.db.models import Q
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .current import SESSION_KEY, get_current_student
from .forms import MeetingRequestForm, ProfileForm, RegisterForm, ReviewForm, profile_initial
from .models import MeetingRequest, Review, Student
from .reviews import submit_review
from .services import find_matches

TOP_N: int = 5

Status = MeetingRequest.Status

TRANSITIONS: dict[str, tuple[set[str], str, set[str], str]] = {
    "accept": ({Status.PENDING.value}, Status.ACCEPTED.value, {"receiver"}, "Заявка принята."),
    "decline": ({Status.PENDING.value}, Status.DECLINED.value, {"receiver"}, "Заявка отклонена."),
    "cancel": ({Status.PENDING.value, Status.ACCEPTED.value}, Status.CANCELLED.value, {"sender"}, "Заявка отменена."),
    "done": ({Status.ACCEPTED.value}, Status.DONE.value, {"sender", "receiver"}, "Встреча отмечена как проведённая."),
}
=======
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
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8

Status = MeetingRequest.Status

TRANSITIONS = {
    "accept": ({Status.PENDING.value}, Status.ACCEPTED.value, {"receiver"}, "Заявка принята."),
    "decline": ({Status.PENDING.value}, Status.DECLINED.value, {"receiver"}, "Заявка отклонена."),
    "cancel": ({Status.PENDING.value, Status.ACCEPTED.value}, Status.CANCELLED.value, {"sender"}, "Заявка отменена."),
    "done": ({Status.ACCEPTED.value}, Status.DONE.value, {"sender", "receiver"}, "Встреча отмечена как проведённая."),
}


def home(request: HttpRequest) -> HttpResponse:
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


def register(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("home")
    return render(request, "matching/register.html", {"form": form})


def student_list(request: HttpRequest) -> HttpResponse:
    students = Student.objects.prefetch_related("skills")
    return render(request, "matching/student_list.html", {"students": students})


def student_matches(request: HttpRequest, pk: int) -> HttpResponse:
    students = Student.objects.prefetch_related("skills")
    seeker = get_object_or_404(students, pk=pk)
    matches = find_matches(seeker, students.exclude(pk=pk))
    return render(request, "matching/student_matches.html", {"seeker": seeker, "matches": matches})


<<<<<<< HEAD
def request_create(request: HttpRequest, pk: int) -> HttpResponse:
=======
def request_create(request, pk):
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8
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


<<<<<<< HEAD
def _with_reviews(meetings: Iterable[MeetingRequest], me: Student) -> list[MeetingRequest]:
    result = list(meetings)
    for meeting in result:
        reviews = list(meeting.reviews.all())
        setattr(meeting, "my_review", next((r for r in reviews if r.author_id == me.pk), None))
        setattr(meeting, "review_of_me", next((r for r in reviews if r.target_id == me.pk), None))
    return result


def request_list(request: HttpRequest) -> HttpResponse:
=======
def request_list(request):
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди или выбери демо-профиль, чтобы увидеть заявки.")
        return redirect("home")
<<<<<<< HEAD
    base = MeetingRequest.objects.select_related("sender", "receiver").prefetch_related("reviews")
    return render(request, "matching/requests.html", {
        "incoming": _with_reviews(base.filter(receiver=me), me),
        "outgoing": _with_reviews(base.filter(sender=me), me),
    })


def review_create(request: HttpRequest, pk: int) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        return redirect("home")
    meeting = get_object_or_404(
        MeetingRequest.objects.select_related("sender", "receiver").filter(Q(sender=me) | Q(receiver=me)),
        pk=pk)
    if meeting.status != Status.DONE.value:
        messages.error(request, "Оценить можно только проведённую встречу.")
        return redirect("request_list")
    if Review.objects.filter(meeting=meeting, author=me).exists():
        messages.error(request, "Ты уже оценил эту встречу.")
        return redirect("request_list")

    other = meeting.receiver if meeting.sender_id == me.pk else meeting.sender
    form = ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        submit_review(meeting, me, form.cleaned_data["score"], form.cleaned_data["comment"].strip())
        messages.success(request, f"Спасибо! Оценка для {other.name} сохранена.")
        return redirect("request_list")
    return render(request, "matching/review_form.html", {"form": form, "other": other, "meeting": meeting})


@require_POST
def request_action(request: HttpRequest, pk: int, action: str) -> HttpResponse:
=======
    base = MeetingRequest.objects.select_related("sender", "receiver")
    return render(request, "matching/requests.html", {
        "incoming": base.filter(receiver=me),
        "outgoing": base.filter(sender=me),
    })


@require_POST
def request_action(request, pk, action):
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8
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
<<<<<<< HEAD


def _own_student(request: HttpRequest) -> Student | None:
    me = get_current_student(request)
    if me is not None and request.user.is_authenticated and me.user_id == request.user.pk:
        return me
    return None


def profile(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди или выбери демо-профиль, чтобы открыть кабинет.")
        return redirect("home")
    stats = {
        "helped": MeetingRequest.objects.filter(receiver=me, status=Status.DONE.value).count(),
        "received": MeetingRequest.objects.filter(sender=me, status=Status.DONE.value).count(),
        "pending_in": MeetingRequest.objects.filter(receiver=me, status=Status.PENDING.value).count(),
        "pending_out": MeetingRequest.objects.filter(sender=me, status=Status.PENDING.value).count(),
    }
    reviews = Review.objects.filter(target=me).select_related("author")[:5]
    return render(request, "matching/profile.html", {
        "me": me,
        "is_own": _own_student(request) is not None,
        "stats": stats,
        "reviews": reviews,
    })


def profile_edit(request: HttpRequest) -> HttpResponse:
    me = _own_student(request)
    if me is None:
        messages.error(request, "Редактировать можно профиль, созданный при регистрации.")
        return redirect("profile")
    form = ProfileForm(request.POST or None, initial=profile_initial(me))
    if request.method == "POST" and form.is_valid():
        form.save(me)
        messages.success(request, "Профиль обновлён.")
        return redirect("profile")
    return render(request, "matching/profile_edit.html", {"form": form})
=======
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8
