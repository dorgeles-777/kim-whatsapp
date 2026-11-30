from django.contrib import admin

from .models import (
    Activity,
    ApiToken,
    Conversation,
    KnowledgeDocument,
    Message,
    Request,
    Room,
)


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "category", "places", "active")
    list_filter = ("category", "active")
    search_fields = ("name", "description")


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "capacity", "active")
    list_filter = ("active",)
    search_fields = ("name", "equipment")


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "language", "validated_by", "validated_at")
    list_filter = ("status", "language")
    search_fields = ("title", "content", "source_url")


@admin.register(Request)
class RequestAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "status", "channel", "created_at")
    list_filter = ("status", "type", "channel")
    search_fields = ("id", "payload")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("session_id", "channel", "phone", "language", "updated_at")
    list_filter = ("channel",)
    search_fields = ("session_id", "phone")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("session_id", "role", "channel", "created_at")
    list_filter = ("role", "channel")
    search_fields = ("session_id", "content")


@admin.register(ApiToken)
class ApiTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "expires_at", "created_at")
