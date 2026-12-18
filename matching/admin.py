from django.contrib import admin

from .models import ChatMessage, MeetingRequest, Review, Skill, Student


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


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "target", "score", "created_at")
    list_filter = ("score",)


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "meeting", "author", "created_at")
