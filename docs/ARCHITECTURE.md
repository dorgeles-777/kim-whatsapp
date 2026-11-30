# KIM — Architecture

## Vue d'ensemble

```text
Utilisateur (téléphone)
        │  WhatsApp
        ▼
Meta — API WhatsApp Cloud
        │  webhook POST (X-Hub-Signature-256)
        ▼
Backend Django (Render)          ← chef d'orchestre
   ├── assistant/  OpenRouter  →  le moteur qui écrit
   ├── core/       Supabase/Postgres  →  les données
   ├── whatsapp/   Graph API   →  envoi de la réponse
   └── Logfire     →  le suivi
        ▲
        │  REST/JSON + jeton Bearer
        │
Écran admin (React, Render)
```

## Rôles de chaque bloc

| Bloc | Rôle | Implémentation |
|---|---|---|
| Meta — API WhatsApp | Reçoit les messages, transmet les réponses | `whatsapp/client.py`, `whatsapp/views.py` |
| Backend Django | Orchestre, valide, trace | `kim_backend/`, `assistant/service.py` |
| OpenRouter | Rédige la réponse | `assistant/openrouter.py` |
| Supabase | Stocke catalogue, documents, demandes, messages | `core/models.py` (ORM Django → Postgres) |
| Logfire | Observe les appels et les latences | `kim_backend/observability.py` |
| Écran admin React | Pilote les demandes | `admin-web/` |

## Flux d'un message utilisateur

1. Meta appelle `POST /webhook/whatsapp`.
2. Le backend vérifie la signature HMAC-SHA256 (`X-Hub-Signature-256`) avec `META_APP_SECRET`.
   Sans secret configuré, la requête est refusée.
3. `whatsapp/processing.py` extrait les messages texte et ignore les statuts de livraison.
4. `assistant/service.py` détecte l'intention, interroge le corpus approuvé (RAG), puis
   appelle OpenRouter avec le prompt système KIM.
5. Si OpenRouter est indisponible, la réponse locale contrôlée prend le relais.
6. La réponse repart par l'API Graph (`POST /{phone-number-id}/messages`).
7. Le message et la réponse sont enregistrés pour l'écran admin et l'évaluation.

## Règles métier non négociables

1. KIM informe, prépare et transmet. Il ne confirme jamais une réservation ni une inscription.
2. Toute demande entre au statut `PENDING` et attend une validation humaine.
3. Une disponibilité de salle reste indicative tant que l'équipe ne l'a pas confirmée.
4. Les faits proviennent uniquement du corpus approuvé (`KnowledgeDocument.status = approved`).
   Sans source, KIM le dit et propose un relais humain.
5. Le webhook est authentifié par signature : un tiers ne peut pas injecter de messages.

## Configuration

Tout passe par les variables d'environnement de `backend/.env.example`.

| Variable | Effet |
|---|---|
| `DATABASE_URL` | Bascule le stockage sur Supabase Postgres ; absent → SQLite local |
| `OPENROUTER_API_KEY` | Active la rédaction par IA ; absent → repli local |
| `META_APP_SECRET` | Active la vérification de signature ; absent → webhook refusé |
| `META_WHATSAPP_TOKEN` + `META_PHONE_NUMBER_ID` | Active l'envoi des réponses |
| `LOGFIRE_TOKEN` | Active l'observabilité ; absent → journalisation standard |
| `CORS_ALLOWED_ORIGINS` | Domaines autorisés à appeler l'API admin |

## Sécurité

- Écran admin protégé par jeton Bearer haché en base, à durée de vie limitée.
- Signature Meta vérifiée en temps constant (`hmac.compare_digest`).
- CORS restreint aux domaines déclarés.
- Secrets uniquement par variables d'environnement, jamais versionnés.
- Le journal n'écrit jamais le corps des conversations dans Logfire.
