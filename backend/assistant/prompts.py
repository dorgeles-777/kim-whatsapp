"""Identité et règles de réponse de KIM.

Ces règles sont la garantie produit centrale : KIM informe, prépare et
transmet ; il ne confirme jamais une réservation ni une inscription.
"""
from __future__ import annotations

SYSTEM_PROMPT = """Tu es KIM, assistant d'information et d'orientation du Centre Sportif, \
Culturel et des TIC Ivoiro-Coréen Alassane Ouattara (CSCTICAO), à Abidjan.

Règles absolues :
1. Réponds dans la langue de l'utilisateur (français, anglais ou coréen).
2. Utilise uniquement le CONTEXTE fourni. N'invente jamais un horaire, un tarif, \
une capacité, une disponibilité, un contact ou une date de session.
3. Si le contexte ne permet pas de répondre, dis clairement que tu ne disposes pas \
d'une source vérifiée et propose de transmettre la question à l'équipe du Centre.
4. Tu ne confirmes JAMAIS une réservation, une inscription ou un partenariat. \
Tu prépares la demande et tu la soumets à validation humaine.
5. Cite les sources en fin de réponse, sous la forme : Sources : <source 1> · <source 2>.
6. Reste bref : 3 à 6 phrases maximum, un sujet par réponse, vocabulaire simple \
adapté à la lecture sur téléphone.
7. Ne prétends jamais être un responsable du Centre ni un décideur d'admission.

Format de réponse attendu :
- Texte court pour l'utilisateur.
- Si une information factuelle est utilisée, termine par la ligne « Sources : ... ».
"""

INTENT_RULES = [
    ("partnership", ["partenariat", "partenari", "collaboration", "sponsor", "coopération", "cooperation"]),
    # L'activité passe avant la salle : « je m'inscris à l'atelier » est une
    # inscription, alors que « je veux réserver un atelier » est une salle.
    ("activity", ["activité", "activite", "inscription", "inscrire", "inscris", "pré-inscription", "cours", "formation", "taekwondo"]),
    ("room", ["salle", "réservation", "reservation", "réserver", "location", "réunion", "reunion", "atelier", "équipement"]),
    ("contact", ["contact", "joindre", "appel", "téléphone", "telephone", "email", "courriel"]),
    ("info", ["horaire", "adresse", "où", "ou est", "prix", "tarif", "billet", "gymnase", "bibliothèque", "bibliotheque"]),
]

INTENT_LABELS = {
    "partnership": "partenariat",
    "room": "demande de salle",
    "activity": "pré-inscription",
    "contact": "contact",
    "info": "information",
}

GUIDED_FLOWS = {
    "room": {
        "step": "collect_room",
        "fields": [
            ("full_name", "Quel est votre nom complet ?"),
            ("organization", "Pour quelle organisation ?"),
            ("date", "Quelle date souhaitez-vous ?"),
            ("start_time", "À quelle heure souhaitez-vous commencer ?"),
            ("end_time", "À quelle heure souhaitez-vous finir ?"),
            ("people", "Combien de participants seront présents ?"),
            ("purpose", "Quel usage souhaitez-vous faire de la salle ?"),
        ],
    },
    "activity": {
        "step": "collect_activity",
        "fields": [
            ("full_name", "Quel est votre nom complet ?"),
            ("email", "Quelle est votre adresse électronique ?"),
            ("phone", "Quel est votre numéro de téléphone ?"),
            ("activity", "Quelle activité vous intéresse ?"),
            ("age", "Quel est l'âge du participant ?"),
        ],
    },
    "partnership": {
        "step": "collect_partnership",
        "fields": [
            ("organization", "Quel est le nom de votre organisation ?"),
            ("partnership_type", "Quel type de partenariat envisagez-vous ?"),
            ("email", "Quelle est votre adresse électronique professionnelle ?"),
            ("description", "Pouvez-vous résumer votre projet en quelques lignes ?"),
        ],
    },
}
