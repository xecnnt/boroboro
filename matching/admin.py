from django.contrib import admin

from .models import MeetingRequest, Skill, Student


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
