from django.urls import path

from . import views

urlpatterns = [
    path("version", views.version, name="version"),
    path("activities", views.activities, name="activities"),
    path("rooms", views.rooms, name="rooms"),
    path("chat", views.chat, name="chat"),
    path("ai/chat", views.chat, name="ai-chat"),
    path("requests", views.create_request, name="create-request"),
    path("admin/login", views.admin_login, name="admin-login"),
    path("admin/overview", views.admin_overview, name="admin-overview"),
    path("admin/requests", views.admin_requests, name="admin-requests"),
    path("admin/requests/<str:request_id>", views.admin_update_request, name="admin-update-request"),
    path("admin/conversations", views.admin_conversations, name="admin-conversations"),
]
