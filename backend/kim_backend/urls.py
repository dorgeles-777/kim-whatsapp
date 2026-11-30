"""Routage principal du backend KIM."""
from django.contrib import admin
from django.urls import include, path

from core.views import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health", health, name="health"),
    path("api/", include("core.urls")),
    path("webhook/", include("whatsapp.urls")),
]
