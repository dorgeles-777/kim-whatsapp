"""Commandes de gestion KIM."""
from django.core.management.base import BaseCommand

from core.models import Activity, KnowledgeDocument, Room

ACTIVITIES = [
    ("ACT-01", "Taekwondo débutant", "Sport", "8–14 ans · débutant",
     "Initiation aux techniques fondamentales du taekwondo.", 4),
    ("ACT-02", "Atelier Python", "Numérique", "15 ans et +",
     "Découvrir la programmation avec Python.", 18),
    ("ACT-03", "Initiation au design numérique", "Numérique", "Tout public",
     "Créer une première interface et comprendre les bases UX.", 12),
    ("ACT-04", "Club de lecture coréenne", "Culture", "Tout public",
     "Découverte de la langue et de la culture coréennes.", 10),
    ("ACT-05", "Danse traditionnelle", "Culture", "Tout public",
     "Atelier de découverte des danses traditionnelles.", 14),
    ("ACT-06", "Échecs & stratégie", "Sport & loisirs", "Tout public",
     "Initiation et pratique des échecs.", 16),
]

ROOMS = [
    ("R-01", "Salle polyvalente", 80, "Projecteur, sonorisation"),
    ("R-02", "Salle de formation", 24, "Écran, tableau"),
    ("R-03", "Studio créatif", 16, "Écran, postes informatiques"),
    ("R-04", "Gymnase omnisport", 2000, "Terrain multisport, tribunes"),
]


class Command(BaseCommand):
    help = "Charge le catalogue de démonstration et le corpus approuvé de base."

    def handle(self, *args, **options):
        for activity in ACTIVITIES:
            Activity.objects.update_or_create(
                id=activity[0],
                defaults={
                    "name": activity[1],
                    "category": activity[2],
                    "eligibility": activity[3],
                    "description": activity[4],
                    "places": activity[5],
                    "active": True,
                },
            )
        for room in ROOMS:
            Room.objects.update_or_create(
                id=room[0],
                defaults={"name": room[1], "capacity": room[2], "equipment": room[3], "active": True},
            )
        KnowledgeDocument.objects.update_or_create(
            slug="fiche-centre",
            defaults={
                "title": "Fiche pratique du Centre",
                "source_url": "https://www.cscticao.ci/",
                "language": "fr",
                "status": KnowledgeDocument.APPROVED,
                "validated_by": "Équipe KIM",
                "content": (
                    "Le Centre Sportif, Culturel et des TIC Ivoiro-Coréen Alassane Ouattara "
                    "est situé à Abidjan-Cocody, derrière le lycée technique, dans le quartier "
                    "Ancien Washington. L'accueil se joint au +225 27 22 22 27 07 et par courriel "
                    "à info@cscticao.ci. Le site présente un gymnase omnisport, une bibliothèque, "
                    "des salles de classe, une salle multimédia et une salle polyvalente."
                ),
            },
        )
        self.stdout.write(self.style.SUCCESS("Catalogue et corpus de base chargés."))
