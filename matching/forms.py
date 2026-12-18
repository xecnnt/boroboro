from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Max

from .models import Skill, Student

SUBJECTS = [
    "Информатика", "Математика", "Английский язык", "Физика", "Русский язык",
    "Обществознание", "История", "Химия", "Биология", "Литература", "Дизайн", "География",
]
SUBJECT_CHOICES = [(s, s) for s in SUBJECTS]

DEFAULT_RATING = 4.5
DEFAULT_TOPIC = "Любые темы"


class RegisterForm(UserCreationForm):
    name = forms.CharField(label="Имя (например, Айтал Н.)", max_length=100)
    grade = forms.TypedChoiceField(
        label="Класс", choices=[(9, "9"), (10, "10"), (11, "11")], coerce=int)
    school = forms.CharField(label="Школа", max_length=200)
    format = forms.ChoiceField(label="Формат занятий", choices=Student.Format.choices)
    available_days = forms.CharField(
        label="Когда удобно", max_length=100, help_text="Например: Пн, Ср после 16:00")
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

    class Meta(UserCreationForm.Meta):
        fields = ("username",)

    def clean(self):
        cleaned = super().clean()
        both = set(cleaned.get("can_help", [])) & set(cleaned.get("need_help", []))
        if both:
            self.add_error(
                "need_help",
                "Один предмет нельзя выбрать в обоих списках: " + ", ".join(sorted(both)))
        return cleaned

    def save(self, commit=True):
        data = self.cleaned_data
        with transaction.atomic():
            user = super().save(commit=True)
            next_id = (Student.objects.aggregate(m=Max("id"))["m"] or 0) + 1
            student = Student.objects.create(
                id=next_id,
                user=user,
                name=data["name"],
                grade=data["grade"],
                school=data["school"],
                format=data["format"],
                available_days=data["available_days"],
                rating=DEFAULT_RATING,
            )
            skills = []
            for kind, subjects, topics in (
                (Skill.Kind.CAN_HELP, data["can_help"], data["can_topics"]),
                (Skill.Kind.NEED_HELP, data["need_help"], data["need_topics"]),
            ):
                for subject in subjects:
                    skills.append(Skill(
                        student=student, kind=kind, subject=subject,
                        topic=topics.strip() or DEFAULT_TOPIC))
            Skill.objects.bulk_create(skills)
        return user


class MeetingRequestForm(forms.Form):
    subject = forms.ChoiceField(label="Предмет")
    topic = forms.CharField(label="Тема (необязательно)", max_length=200, required=False)
    preferred_time = forms.CharField(
        label="Когда удобно (необязательно)", max_length=100, required=False,
        help_text="Например: Пт после 17:00")
    message = forms.CharField(
        label="Сообщение (необязательно)", max_length=500, required=False,
        widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, subjects, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].choices = [(s, s) for s in subjects]
