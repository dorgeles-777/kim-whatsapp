"""Vues API du noyau : catalogue, demandes, administration."""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.contrib.auth import authenticate
from django.db.models import Count, Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from assistant.service import handle_message, version_info
from core.models import Activity, ApiToken, Conversation, Message, Request, Room

logger = logging.getLogger(__name__)


def _json_body(request) -> dict:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return {}


def _error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


@require_GET
def health(request) -> JsonResponse:
    """Sonde de disponibilité — utilisée par Render et par le test de fumée."""
    return JsonResponse(
        {
            "status": "ok",
            "service": "kim-backend",
            "ai": "openrouter" if settings.OPENROUTER_API_KEY else "fallback",
            "model": settings.OPENROUTER_MODEL,
            "storage": "supabase" if settings.DATABASE_URL else "sqlite",
            "whatsapp": bool(settings.META_WHATSAPP_TOKEN and settings.META_PHONE_NUMBER_ID),
            "observability": bool(settings.LOGFIRE_TOKEN),
        }
    )


@require_GET
def version(request) -> JsonResponse:
    return JsonResponse(version_info())


@require_GET
def activities(request) -> JsonResponse:
    data = list(
        Activity.objects.filter(active=True).values(
            "id", "name", "category", "eligibility", "description", "places", "active"
        )
    )
    return JsonResponse(data, safe=False)


@require_GET
def rooms(request) -> JsonResponse:
    data = list(Room.objects.filter(active=True).values("id", "name", "capacity", "equipment", "active"))
    return JsonResponse(data, safe=False)


@csrf_exempt
@require_POST
def chat(request) -> JsonResponse:
    """Route de discussion : utilisée par l'écran admin/test et par l'API IA."""
    body = _json_body(request)
    message = (body.get("message") or "").strip()
    if not message:
        return _error("Le message est vide.")
    session_id = body.get("session_id") or "visitor"
    language = body.get("language") or body.get("locale") or "fr"
    channel = body.get("channel") or "web"
    answer = handle_message(message, session_id=session_id, language=language, channel=channel)
    return JsonResponse(answer.as_dict())


@csrf_exempt
@require_POST
def create_request(request) -> JsonResponse:
    """Toute demande entre au statut PENDING : la validation reste humaine."""
    body = _json_body(request)
    request_type = body.get("type")
    allowed = {choice[0] for choice in Request.TYPE_CHOICES}
    if request_type not in allowed:
        return _error(f"Type de demande invalide. Types acceptés : {', '.join(sorted(allowed))}.")
    payload = body.get("payload")
    if not isinstance(payload, dict):
        payload = {}

    instance = Request.objects.create(
        id=Request.new_id(),
        type=request_type,
        payload=payload,
        status=Request.PENDING,
        channel=body.get("channel") or "web",
        contact_phone=body.get("phone") or "",
    )
    return JsonResponse(
        {
            "id": instance.id,
            "status": instance.status,
            "message": "Demande transmise. Elle reste en attente de validation humaine.",
        },
        status=201,
    )


# --- Administration ---------------------------------------------------------


def _authenticate_token(request) -> ApiToken | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    raw = header[7:].strip()
    if not raw:
        return None
    token = ApiToken.objects.filter(token_hash=ApiToken.hash(raw)).select_related("user").first()
    if token is None or not token.is_valid():
        return None
    return token


@csrf_exempt
@require_POST
def admin_login(request) -> JsonResponse:
    body = _json_body(request)
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    user = authenticate(request, username=username, password=password)
    if user is None or not user.is_active:
        return _error("Identifiants invalides.", status=401)
    token, raw = ApiToken.issue(user)
    return JsonResponse({"token": raw, "expires_at": token.expires_at.isoformat(), "user": user.username})


def _require_admin(request) -> ApiToken | None:
    token = _authenticate_token(request)
    if token is None:
        return None
    return token


@require_GET
def admin_overview(request) -> JsonResponse:
    if _require_admin(request) is None:
        return _error("Authentification requise.", status=401)

    by_status = dict(
        Request.objects.values_list("status").annotate(total=Count("id")).values_list("status", "total")
    )
    total = sum(by_status.values())
    recent = [
        {
            "id": item.id,
            "type": item.type,
            "payload": item.payload,
            "status": item.status,
            "created_at": item.created_at.isoformat(),
        }
        for item in Request.objects.all()[:8]
    ]
    return JsonResponse(
        {
            "total_requests": total,
            "pending": by_status.get(Request.PENDING, 0),
            "by_status": by_status,
            "activities": Activity.objects.filter(active=True).count(),
            "rooms": Room.objects.filter(active=True).count(),
            "conversations": Conversation.objects.count(),
            "recent": recent,
        }
    )


@require_GET
def admin_requests(request) -> JsonResponse:
    if _require_admin(request) is None:
        return _error("Authentification requise.", status=401)

    queryset = Request.objects.all()
    request_type = request.GET.get("type")
    status = request.GET.get("status")
    if request_type:
        queryset = queryset.filter(type=request_type)
    if status:
        queryset = queryset.filter(status=status)
    data = [
        {
            "id": item.id,
            "type": item.type,
            "payload": item.payload,
            "status": item.status,
            "admin_note": item.admin_note,
            "channel": item.channel,
            "contact_phone": item.contact_phone,
            "created_at": item.created_at.isoformat(),
        }
        for item in queryset[:200]
    ]
    return JsonResponse(data, safe=False)


@csrf_exempt
@require_POST
def admin_update_request(request, request_id: str) -> JsonResponse:
    if _require_admin(request) is None:
        return _error("Authentification requise.", status=401)

    body = _json_body(request)
    status = body.get("status")
    allowed = {choice[0] for choice in Request.STATUS_CHOICES}
    if status not in allowed:
        return _error(f"Statut invalide. Statuts acceptés : {', '.join(sorted(allowed))}.")

    updated = Request.objects.filter(id=request_id).update(
        status=status, admin_note=body.get("admin_note", "")
    )
    if not updated:
        return _error("Demande introuvable.", status=404)
    return JsonResponse({"id": request_id, "status": status})


@require_GET
def admin_conversations(request) -> JsonResponse:
    if _require_admin(request) is None:
        return _error("Authentification requise.", status=401)

    sessions = (
        Message.objects.values("session_id")
        .annotate(
            last_message=Count("id"),
        )
        .order_by("-last_message")[:100]
    )
    data = []
    for entry in sessions:
        messages = Message.objects.filter(session_id=entry["session_id"]).order_by("created_at")
        last = messages.last()
        data.append(
            {
                "session_id": entry["session_id"],
                "messages": entry["last_message"],
                "last_content": last.content if last else "",
                "last_at": last.created_at.isoformat() if last else None,
            }
        )
    return JsonResponse(data, safe=False)
