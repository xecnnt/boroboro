from collections.abc import Iterable

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Max, OuterRef, Q, Subquery
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.views.decorators.http import require_POST

from .achievements import evaluate
from .current import get_current_student
from .leaderboard import build_top
from .levels import XP_RULES, compute_xp, level_info
from .forms import (
    DEFAULT_RATING, ChatForm, MeetingRequestForm, ProfileForm, RegisterForm, ReviewForm, profile_initial,
)
from .metrics import collect_all_xp, collect_metrics
from .models import ChatMessage, MeetingRequest, Review, Student
from .reviews import submit_review
from .services import find_matches

TOP_N: int = 5
TOP_SIZE: int = 20

Status = MeetingRequest.Status

TRANSITIONS: dict[str, tuple[set[str], str, set[str], str]] = {
    "accept": ({Status.PENDING.value}, Status.ACCEPTED.value, {"receiver"}, "Заявка принята."),
    "decline": ({Status.PENDING.value}, Status.DECLINED.value, {"receiver"}, "Заявка отклонена."),
    "cancel": ({Status.PENDING.value, Status.ACCEPTED.value}, Status.CANCELLED.value, {"sender"}, "Заявка отменена."),
    "done": ({Status.ACCEPTED.value}, Status.DONE.value, {"sender", "receiver"}, "Встреча отмечена как проведённая."),
}


def home(request: HttpRequest) -> HttpResponse:
    seeker = get_current_student(request) if request.user.is_authenticated else None
    matches = []
    if seeker:
        students = Student.objects.prefetch_related("skills")
        matches = find_matches(seeker, students.exclude(pk=seeker.pk))[:TOP_N]
    return render(request, "matching/home.html", {"seeker": seeker, "matches": matches})


def _send_verification_email(request: HttpRequest, user) -> None:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = request.build_absolute_uri(reverse("activate", args=[uid, token]))
    send_mail(
        subject="PeerUp: подтверждение почты",
        message=(
            f"Привет, {user.username}!\n\n"
            f"Чтобы завершить регистрацию, перейди по ссылке:\n{link}\n\n"
            "Если это был не ты, просто проигнорируй письмо."
        ),
        from_email=None,
        recipient_list=[user.email],
    )


def register(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        try:
            _send_verification_email(request, user)
        except Exception as exc:
            print("EMAIL ERROR:", repr(exc))
            user.delete()
            form.add_error(None, "Не удалось отправить письмо. Попробуйте позже.")
        else:
            request.session["verify_email"] = user.email
            return redirect("verify_sent")
    return render(request, "matching/register.html", {"form": form})


def verify_sent(request: HttpRequest) -> HttpResponse:
    email = request.session.get("verify_email")
    if not email:
        return redirect("login")
    return render(request, "matching/verify_sent.html", {"email": email})


def activate(request: HttpRequest, uidb64: str, token: str) -> HttpResponse:
    User = get_user_model()
    try:
        user = User.objects.get(pk=urlsafe_base64_decode(uidb64).decode())
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=["is_active"])
        request.session.pop("verify_email", None)
        login(request, user)
        messages.success(request, "Почта подтверждена. Теперь расскажи о себе.")
        return redirect("profile_setup")

    if request.user.is_authenticated:
        return redirect("home")
    messages.error(request, "Ссылка недействительна или устарела.")
    return redirect("login")


@login_required
def profile_setup(request: HttpRequest) -> HttpResponse:
    if Student.objects.filter(user=request.user).exists():
        return redirect("home")
    form = ProfileForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            next_id = (Student.objects.aggregate(m=Max("id"))["m"] or 0) + 1
            student = Student(id=next_id, user=request.user, rating=DEFAULT_RATING)
            form.save(student)
        messages.success(request, "Профиль создан. Добро пожаловать!")
        return redirect("home")
    return render(request, "matching/profile_setup.html", {"form": form})


def my_matches(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди, чтобы подобрать напарников.")
        return redirect("home")
    return redirect("student_matches", pk=me.pk)


def student_list(request: HttpRequest) -> HttpResponse:
    students = Student.objects.prefetch_related("skills")
    return render(request, "matching/student_list.html", {"students": students})


def student_matches(request: HttpRequest, pk: int) -> HttpResponse:
    students = Student.objects.prefetch_related("skills")
    seeker = get_object_or_404(students, pk=pk)
    matches = find_matches(seeker, students.exclude(pk=pk))
    return render(request, "matching/student_matches.html", {"seeker": seeker, "matches": matches})


def request_create(request: HttpRequest, pk: int) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди, чтобы отправлять заявки.")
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


def _with_reviews(meetings: Iterable[MeetingRequest], me: Student) -> list[MeetingRequest]:
    result = list(meetings)
    for meeting in result:
        reviews = list(meeting.reviews.all())
        setattr(meeting, "my_review", next((r for r in reviews if r.author_id == me.pk), None))
        setattr(meeting, "review_of_me", next((r for r in reviews if r.target_id == me.pk), None))
    return result


def request_list(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди, чтобы увидеть заявки.")
        return redirect("home")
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


def _own_student(request: HttpRequest) -> Student | None:
    me = get_current_student(request)
    if me is not None and request.user.is_authenticated and me.user_id == request.user.pk:
        return me
    return None


def _progress(student: Student) -> dict[str, object]:
    metrics = collect_metrics(student)
    achievements = evaluate(metrics)
    return {
        "reviews": Review.objects.filter(target=student).select_related("author")[:5],
        "achievements": achievements,
        "earned_count": sum(1 for a in achievements if a.earned),
        "level": level_info(compute_xp(metrics)),
    }


def student_profile(request: HttpRequest, pk: int) -> HttpResponse:
    student = get_object_or_404(Student.objects.prefetch_related("skills"), pk=pk)
    me = get_current_student(request)
    if me is not None and me.pk == student.pk:
        return redirect("profile")
    can_request = bool(me and {s.subject for s in student.can_help} & {s.subject for s in me.need_help})
    stats = {
        "helped": MeetingRequest.objects.filter(receiver=student, status=Status.DONE.value).count(),
        "received": MeetingRequest.objects.filter(sender=student, status=Status.DONE.value).count(),
    }
    return render(request, "matching/student_profile.html", {
        "student": student,
        "stats": stats,
        "can_request": can_request,
        **_progress(student),
    })


def profile(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди, чтобы открыть кабинет.")
        return redirect("home")
    stats = {
        "helped": MeetingRequest.objects.filter(receiver=me, status=Status.DONE.value).count(),
        "received": MeetingRequest.objects.filter(sender=me, status=Status.DONE.value).count(),
        "pending_in": MeetingRequest.objects.filter(receiver=me, status=Status.PENDING.value).count(),
        "pending_out": MeetingRequest.objects.filter(sender=me, status=Status.PENDING.value).count(),
    }
    return render(request, "matching/profile.html", {
        "me": me,
        "is_own": _own_student(request) is not None,
        "stats": stats,
        "xp_rules": XP_RULES,
        **_progress(me),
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


def leaderboard(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    scope = request.GET.get("scope", "all")
    students = list(Student.objects.all())
    if scope == "school" and me is not None:
        students = [s for s in students if s.school == me.school]
    else:
        scope = "all"

    rows = build_top(students, collect_all_xp())
    my_row = next((r for r in rows if me is not None and r.student.id == me.pk), None)
    return render(request, "matching/top.html", {
        "rows": rows[:TOP_SIZE],
        "my_row": my_row if my_row is not None and my_row.place > TOP_SIZE else None,
        "me": me,
        "scope": scope,
        "total": len(rows),
        "top_size": TOP_SIZE,
    })


def chat(request: HttpRequest, pk: int) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        return redirect("home")
    meeting = get_object_or_404(
        MeetingRequest.objects.select_related("sender", "receiver").filter(Q(sender=me) | Q(receiver=me)),
        pk=pk)
    if meeting.status not in (Status.ACCEPTED.value, Status.DONE.value):
        messages.error(request, "Чат открывается после принятия заявки.")
        return redirect("request_list")

    can_send = meeting.status == Status.ACCEPTED.value
    other = meeting.receiver if meeting.sender_id == me.pk else meeting.sender
    form = ChatForm(request.POST or None)

    if request.method == "POST":
        if not can_send:
            messages.error(request, "Встреча проведена, писать в чат уже нельзя.")
            return redirect("chat", pk=meeting.pk)
        if form.is_valid():
            ChatMessage.objects.create(meeting=meeting, author=me, text=form.cleaned_data["text"])
            return redirect("chat", pk=meeting.pk)

    return render(request, "matching/chat.html", {
        "me": me,
        "meeting": meeting,
        "other": other,
        "can_send": can_send,
        "form": form,
        "chat_messages": meeting.chat_messages.select_related("author"),
    })


def chat_list(request: HttpRequest) -> HttpResponse:
    me = get_current_student(request)
    if me is None:
        messages.error(request, "Войди, чтобы открыть чаты.")
        return redirect("home")

    last = ChatMessage.objects.filter(meeting=OuterRef("pk")).order_by("-created_at", "-id")
    meetings = (
        MeetingRequest.objects
        .filter(Q(sender=me) | Q(receiver=me), status__in=[Status.ACCEPTED.value, Status.DONE.value])
        .select_related("sender", "receiver")
        .annotate(
            last_text=Subquery(last.values("text")[:1]),
            last_at=Subquery(last.values("created_at")[:1]),
            last_author_id=Subquery(last.values("author_id")[:1]),
        )
    )

    chats = []
    for meeting in meetings:
        setattr(meeting, "other", meeting.receiver if meeting.sender_id == me.pk else meeting.sender)
        setattr(meeting, "last_mine", meeting.last_author_id == me.pk)
        setattr(meeting, "activity", meeting.last_at or meeting.created_at)
        chats.append(meeting)
    chats.sort(key=lambda m: m.activity, reverse=True)

    return render(request, "matching/chats.html", {
        "active": [m for m in chats if m.status == Status.ACCEPTED.value],
        "finished": [m for m in chats if m.status == Status.DONE.value],
    })
