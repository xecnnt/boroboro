from django.conf import settings
from django.db import models


class Student(models.Model):
    """Профиль ученика (запись из students_base.json)."""

    class Format(models.TextChoices):
        OFFLINE = "очно", "очно"
        ONLINE = "онлайн", "онлайн"
        BOTH = "очно / онлайн", "очно / онлайн"

    # id берём из JSON, чтобы он совпадал с исходной базой
    id = models.PositiveIntegerField(primary_key=True)
    # аккаунт для входа; у 50 учеников из JSON его нет
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.CASCADE, related_name="student",
    )
    name = models.CharField("Имя", max_length=100)
    grade = models.PositiveSmallIntegerField("Класс")
    school = models.CharField("Школа", max_length=200)
    format = models.CharField("Формат", max_length=20, choices=Format.choices)
    available_days = models.CharField("Удобное время", max_length=100)
    rating = models.FloatField("Рейтинг")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.grade} кл.)"

    def _skills_of_kind(self, kind):
        # фильтруем в Python, чтобы работал prefetch_related("skills")
        return [s for s in self.skills.all() if s.kind == kind]

    @property
    def can_help(self):
        return self._skills_of_kind(Skill.Kind.CAN_HELP)

    @property
    def need_help(self):
        return self._skills_of_kind(Skill.Kind.NEED_HELP)


class Skill(models.Model):
    """Предмет и тема: ученик может помочь (can_help) или ищет помощь (need_help)."""

    class Kind(models.TextChoices):
        CAN_HELP = "can_help", "Может помочь"
        NEED_HELP = "need_help", "Нужна помощь"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="skills")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    subject = models.CharField("Предмет", max_length=100)
    topic = models.CharField("Тема", max_length=200)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.subject} — {self.topic}"
