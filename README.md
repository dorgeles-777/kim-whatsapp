# KIM — Assistant WhatsApp du CSCTICAO

Implémentation de l'architecture de référence :

```text
Utilisateur → Meta (API WhatsApp) → Backend Django (Render) → OpenRouter (le moteur qui écrit)
                                            ├── Supabase (les données)
                                            └── Logfire (le suivi)
Admin → Écran admin (React sur Render) → Backend Django
```

- Backend Django : `backend/`
- Écran admin React : `admin-web/`
- Documentation : `docs/ARCHITECTURE.md`

## Démarrer maintenant

Double-clique sur **`lancer_kim.cmd`** à la racine. Les deux services démarrent :

- Écran admin : **http://127.0.0.1:5173**
- API backend : **http://127.0.0.1:8000/api/health**
- Interface Django : **http://127.0.0.1:8000/admin**

### Se connecter à l'écran admin

| Identifiant | Mot de passe |
|---|---|
| `admin-smoke` | `motdepasse-smoke-42` |

Pour changer de mot de passe :

```bash
cd backend
.venv/Scripts/python.exe manage.py changepassword admin-smoke
```

## Démarrage manuel

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
.venv/Scripts/python.exe -m pip install pytest pytest-django
cp .env.example .env
.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py seed_data
.venv/Scripts/python.exe manage.py createsuperuser
.venv/Scripts/python.exe -m pytest
.venv/Scripts/python.exe manage.py runserver 8000
```

Sur Linux/macOS, remplacer `.venv/Scripts/python.exe` par `.venv/bin/python`.

API : http://127.0.0.1:8000 — sonde de disponibilité : http://127.0.0.1:8000/api/health

Le projet démarre sans aucun secret : sans `DATABASE_URL` il utilise SQLite,
sans `OPENROUTER_API_KEY` il utilise le moteur de réponse local.

### 2. Écran admin

```bash
cd admin-web
npm install
cp .env.example .env
npm run dev
```

http://127.0.0.1:5173 — le proxy Vite renvoie `/api` vers le backend Django.

## Variables d'environnement

Voir `backend/.env.example`. Chaque variable a un effet précis :

| Variable | Sans elle |
|---|---|
| `DATABASE_URL` | Stockage SQLite local au lieu de Supabase Postgres |
| `OPENROUTER_API_KEY` | Réponses locales contrôlées au lieu de l'IA |
| `META_APP_SECRET` | Le webhook WhatsApp refuse toute requête (sécurité par défaut) |
| `META_WHATSAPP_TOKEN` + `META_PHONE_NUMBER_ID` | Les réponses ne partent pas vers WhatsApp |
| `LOGFIRE_TOKEN` | Journalisation standard au lieu de Logfire |
| `CORS_ALLOWED_ORIGINS` | Seuls les domaines listés peuvent appeler l'API admin |

## Brancher WhatsApp (Meta)

1. Dans [Meta for Developers](https://developers.facebook.com/), créer une application
   type *Business* et ajouter le produit **WhatsApp**.
2. Récupérer le jeton d'accès temporaire, l'identifiant du numéro de téléphone
   (`META_PHONE_NUMBER_ID`) et le secret de l'application (`META_APP_SECRET`).
3. Choisir un `META_VERIFY_TOKEN` au hasard et le reporter dans les variables d'env.
4. Déclarer l'URL de webhook : `https://<ton-service>.onrender.com/webhook/whatsapp`.
5. Abonner le champ **messages**.

Le `GET` de vérification renvoie `hub.challenge` si le jeton correspond, sinon 403.
Le `POST` calcule le HMAC-SHA256 du corps brut et le compare à `X-Hub-Signature-256`.

## Brancher Supabase

1. Créer un projet Supabase, puis ouvrir *Connect* et copier la chaîne de connexion.
2. La poser dans `DATABASE_URL` :
   `postgresql://postgres.PROJECT:PASSWORD@aws-0-region.pooler.supabase.com:6543/postgres`
3. Lancer `python manage.py migrate` — l'ORM Django crée les tables.

## Déploiement sur Render

`render.yaml` décrit les deux services (backend Django + site statique React).

1. Pousser le projet sur GitHub.
2. Dans Render : *New → Blueprint*, sélectionner le dépôt et le fichier `render.yaml`.
3. Renseigner les secrets synchronisés (`sync: false`) dans le tableau de bord :
   `DATABASE_URL`, `OPENROUTER_API_KEY`, `META_*`, `LOGFIRE_TOKEN`,
   `CORS_ALLOWED_ORIGINS` (URL du site admin), `ALLOWED_HOSTS`.
4. Pour `admin-web`, `VITE_API_URL` doit pointer vers l'URL publique du backend
   (`https://kim-backend.onrender.com`), car le build Vite fige la valeur.

## Tests

```bash
cd backend
.venv/Scripts/python.exe -m pytest -v               # 74 tests
.venv/Scripts/python.exe tests/smoke_whatsapp.py   # bout-en-bout webhook Meta
.venv/Scripts/python.exe tests/smoke_admin.py      # bout-en-bout administration
```

Couverture : signature du webhook Meta, extraction des messages, détection
d'intention, recherche documentaire, repli sans OpenRouter, API admin et
jetons, client OpenRouter.

## Règles métier

1. KIM informe, prépare et transmet. Il ne confirme jamais une réservation ni une inscription.
2. Toute demande entre au statut `PENDING` et attend une validation humaine.
3. Les faits viennent uniquement du corpus approuvé (`KnowledgeDocument.status = approved`).
4. Sans source vérifiée, KIM le dit et propose un relais humain.
5. Le webhook est authentifié par signature : un tiers ne peut pas injecter de messages.
