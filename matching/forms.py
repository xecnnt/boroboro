import re
from collections.abc import Iterable
from typing import Any

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import AbstractUser, User
from django.db import transaction

from .models import Skill, Student

SUBJECTS: list[str] = [
    "Информатика", "Математика", "Английский язык", "Физика", "Русский язык",
    "Обществознание", "История", "Химия", "Биология", "Литература", "Дизайн", "География",
]
SUBJECT_CHOICES: list[tuple[str, str]] = [(s, s) for s in SUBJECTS]

DEFAULT_RATING: float = 4.5
DEFAULT_TOPIC: str = "Любые темы"

# Школы, доступные для выбора. Сюда можно добавлять новые названия.
# Школы, которые уже есть у учеников в базе, добавляются в список автоматически.
SCHOOLS: list[str] = []

DAYS: list[str] = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
DAY_CHOICES: list[tuple[str, str]] = [(d, d) for d in DAYS]

TIME_SLOTS: list[str] = [
    "утром (до 12:00)", "днём (12:00–16:00)", "после 16:00",
    "вечером (после 19:00)", "в любое время",
]
TIME_SLOT_CHOICES: list[tuple[str, str]] = [("", "— выбери время —")] + [(t, t) for t in TIME_SLOTS]
AVAILABILITY_SEP: str = " · "


def school_choices(current: str | None = None) -> list[tuple[str, str]]:
    names = set(SCHOOLS) | set(Student.objects.values_list("school", flat=True))
    names = {n.strip() for n in names if len(n.strip()) > 2 and not n.strip().isdigit()}
    if current:
        names.add(current)
    return [("", "— выбери школу —")] + [(n, n) for n in sorted(names)]


def build_availability(days: Iterable[str], slot: str) -> str:
    ordered = [d for d in DAYS if d in set(days)]
    return AVAILABILITY_SEP.join([", ".join(ordered), slot])


def parse_availability(value: str) -> tuple[list[str], str]:
    head, _, tail = value.partition(AVAILABILITY_SEP)
    if tail in TIME_SLOTS:
        parts = {x.strip() for x in head.split(",")}
        return [d for d in DAYS if d in parts], tail
    tokens = set(re.findall(r"\b[А-Яа-я]{2}\b", value))
    return [d for d in DAYS if d in tokens], ""


def merge_availability(cleaned: dict[str, Any]) -> None:
    if cleaned.get("days") and cleaned.get("time_slot"):
        cleaned["available_days"] = build_availability(cleaned["days"], cleaned["time_slot"])


def check_subject_overlap(form: forms.BaseForm, cleaned: dict[str, Any]) -> None:
    both = set(cleaned.get("can_help", [])) & set(cleaned.get("need_help", []))
    if both:
        form.add_error(
            "need_help",
            "Один предмет нельзя выбрать в обоих списках: " + ", ".join(sorted(both)))


def apply_profile(student: Student, data: dict[str, Any]) -> None:
    student.name = data["name"]
    student.grade = data["grade"]
    student.school = data["school"]
    student.format = data["format"]
    student.available_days = data["available_days"]
    student.save()

    student.skills.all().delete()
    skills: list[Skill] = []
    for kind, subjects, topics in (
        (Skill.Kind.CAN_HELP, data["can_help"], data["can_topics"]),
        (Skill.Kind.NEED_HELP, data["need_help"], data["need_topics"]),
    ):
        for subject in subjects:
            skills.append(Skill(
                student=student, kind=kind, subject=subject,
                topic=topics.strip() or DEFAULT_TOPIC))
    Skill.objects.bulk_create(skills)


def profile_initial(student: Student) -> dict[str, Any]:
    def topics(skills: list[Skill]) -> str:
        return ", ".join(dict.fromkeys(s.topic for s in skills if s.topic and s.topic != DEFAULT_TOPIC))

    can, need = student.can_help, student.need_help
    days, slot = parse_availability(student.available_days)
    return {
        "name": student.name,
        "grade": student.grade,
        "school": student.school,
        "format": student.format,
        "days": days,
        "time_slot": slot,
        "can_help": [s.subject for s in can],
        "can_topics": topics(can),
        "need_help": [s.subject for s in need],
        "need_topics": topics(need),
    }


class ProfileForm(forms.Form):
    name = forms.CharField(label="Имя (например, Айтал Н.)", max_length=100)
    grade = forms.TypedChoiceField(
        label="Класс", choices=[(9, "9"), (10, "10"), (11, "11")], coerce=int)
    school = forms.ChoiceField(label="Школа", choices=[])
    format = forms.ChoiceField(label="Формат занятий", choices=Student.Format.choices)
    days = forms.MultipleChoiceField(
        label="Удобные дни", choices=DAY_CHOICES, widget=forms.CheckboxSelectMultiple)
    time_slot = forms.ChoiceField(label="Удобное время", choices=TIME_SLOT_CHOICES)
    can_help = forms.MultipleChoiceField(
        label="Могу помочь по предметам", choices=SUBJECT_CHOICES,
        widget=forms.CheckboxSelectMultiple)
    can_topics = forms.CharField(
        label="Темы, в которых могу помочь (необязательно)", max_length=200, required=False)
    need_help = forms.MultipleChoiceField(
        label="Ищу помощь по предметам", choices=SUBJECT_CHOICES,
        widget=forms.CheckboxSelectMultiple)
    need_topics = forms.CharField(
        label="Темы, в которых нужна помощь (необязательно)", max_length=200, required=False)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["school"].choices = school_choices(self.initial.get("school"))

    def clean(self) -> dict[str, Any]:
        cleaned = super().clean()
        check_subject_overlap(self, cleaned)
        merge_availability(cleaned)
        return cleaned

    def save(self, student: Student) -> Student:
        with transaction.atomic():
            apply_profile(student, self.cleaned_data)
        return student


class RegisterForm(UserCreationForm):
    email = forms.EmailField(label="Почта")

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Эта почта уже зарегистрирована.")
        return email

    def save(self, commit: bool = True) -> AbstractUser:
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.is_active = False
        user.save()
        return user


class LoginForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "inactive": "Почта не подтверждена. Перейдите по ссылке из письма.",
    }


class MeetingRequestForm(forms.Form):
    subject = forms.ChoiceField(label="Предмет")
    topic = forms.CharField(label="Тема (необязательно)", max_length=200, required=False)
    preferred_time = forms.CharField(
        label="Когда удобно (необязательно)", max_length=100, required=False,
        help_text="Например: Пт после 17:00")
    message = forms.CharField(
        label="Сообщение (необязательно)", max_length=500, required=False,
        widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args: Any, subjects: Iterable[str], **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["subject"].choices = [(s, s) for s in subjects]


class ReviewForm(forms.Form):
    score = forms.TypedChoiceField(
        label="Оценка",
        choices=[(5, "5 — отлично"), (4, "4 — хорошо"), (3, "3 — нормально"), (2, "2 — слабо"), (1, "1 — плохо")],
        coerce=int,
        widget=forms.RadioSelect,
    )
    comment = forms.CharField(
        label="Благодарность или отзыв (необязательно)", max_length=300, required=False,
        widget=forms.Textarea(attrs={"rows": 3}))


class ChatForm(forms.Form):
    text = forms.CharField(
        label="", max_length=500,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Сообщение"}))
