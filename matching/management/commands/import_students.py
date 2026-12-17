import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from matching.models import Skill, Student

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "students_base.json"


class Command(BaseCommand):
    help = "Загружает учеников из students_base.json в базу данных"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default=str(DEFAULT_PATH),
                            help="Путь к JSON-файлу (по умолчанию matching/data/students_base.json)")

    def handle(self, *args, **options):
        with open(options["path"], encoding="utf-8") as f:
            rows = json.load(f)

        with transaction.atomic():
            for row in rows:
                student, _ = Student.objects.update_or_create(
                    id=row["id"],
                    defaults={
                        "name": row["name"],
                        "grade": row["grade"],
                        "school": row["school"],
                        "format": row["format"],
                        "available_days": row["available_days"],
                        "rating": row["rating"],
                    },
                )
                # при повторном импорте пересоздаём навыки, чтобы не было дублей
                student.skills.all().delete()
                Skill.objects.bulk_create(
                    Skill(student=student, kind=kind, subject=item["subject"], topic=item["topic"])
                    for kind in (Skill.Kind.CAN_HELP, Skill.Kind.NEED_HELP)
                    for item in row[kind]
                )

        self.stdout.write(self.style.SUCCESS(f"Загружено учеников: {len(rows)}"))
