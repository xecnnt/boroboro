from django.conf import settings
from django.db import models


class Student(models.Model):
    class Format(models.TextChoices):
        OFFLINE = "очно", "очно"
        ONLINE = "онлайн", "онлайн"
        BOTH = "очно / онлайн", "очно / онлайн"

    id = models.PositiveIntegerField(primary_key=True)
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
    rating_count = models.PositiveIntegerField("Число оценок", default=0)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.grade} кл.)"

    def _skills_of_kind(self, kind: str) -> list["Skill"]:
        return [s for s in self.skills.all() if s.kind == kind]

    @property
    def can_help(self) -> list["Skill"]:
        return self._skills_of_kind(Skill.Kind.CAN_HELP)

    @property
    def need_help(self) -> list["Skill"]:
        return self._skills_of_kind(Skill.Kind.NEED_HELP)


class Skill(models.Model):
    class Kind(models.TextChoices):
        CAN_HELP = "can_help", "Может помочь"
        NEED_HELP = "need_help", "Нужна помощь"

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="skills")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    subject = models.CharField("Предмет", max_length=100)
    topic = models.CharField("Тема", max_length=200)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()}: {self.subject} — {self.topic}"


class MeetingRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ожидает ответа"
        ACCEPTED = "accepted", "Принята"
        DECLINED = "declined", "Отклонена"
        CANCELLED = "cancelled", "Отменена"
        DONE = "done", "Проведена"

    sender = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="sent_requests")
    receiver = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="received_requests")
    subject = models.CharField("Предмет", max_length=100)
    topic = models.CharField("Тема", max_length=200, blank=True)
    preferred_time = models.CharField("Желаемое время", max_length=100, blank=True)
    message = models.TextField("Сообщение", max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.sender} -> {self.receiver}: {self.subject} ({self.get_status_display()})"


class Review(models.Model):
    meeting = models.ForeignKey(MeetingRequest, on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="reviews_written")
    target = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="reviews_received")
    score = models.PositiveSmallIntegerField("Оценка")
    comment = models.CharField("Благодарность", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["meeting", "author"], name="unique_review_per_meeting_author"),
        ]

    def __str__(self) -> str:
        return f"{self.author} -> {self.target}: {self.score}"


class ChatMessage(models.Model):
    meeting = models.ForeignKey(MeetingRequest, on_delete=models.CASCADE, related_name="chat_messages")
    author = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="chat_messages_sent")
    text = models.CharField("Текст", max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.author}: {self.text[:40]}"
