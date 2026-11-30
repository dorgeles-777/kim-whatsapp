"""Middleware CORS minimal, suffisant pour l'écran admin React sur Render."""
from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse


class CorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.allowed = settings.CORS_ALLOWED_ORIGINS

    def __call__(self, request):
        origin = request.headers.get("Origin")
        if origin and (origin in self.allowed or "*" in self.allowed):
            response = self.get_response(request)
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
            return response
        if request.method == "OPTIONS":
            response = HttpResponse(status=204)
            response["Access-Control-Allow-Origin"] = origin or "*"
            response["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
            return response
        return self.get_response(request)
