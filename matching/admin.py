from django.contrib import admin

<<<<<<< HEAD
from .models import MeetingRequest, Review, Skill, Student
=======
from .models import MeetingRequest, Skill, Student
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8


class SkillInline(admin.TabularInline):
    model = Skill
    extra = 0


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "grade", "school", "format", "rating", "user")
    list_filter = ("grade", "format")
    search_fields = ("name", "school")
    inlines = [SkillInline]


@admin.register(MeetingRequest)
class MeetingRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "sender", "receiver", "subject", "status", "created_at")
    list_filter = ("status", "subject")
<<<<<<< HEAD


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "target", "score", "created_at")
    list_filter = ("score",)
=======
>>>>>>> b10506a4fe9e640b4f175661fbbb652a8dd86ba8
