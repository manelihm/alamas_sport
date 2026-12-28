import random

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

from app_auth.models import UserProfile


class Command(BaseCommand):
    help = "Create sample users"

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=500,
            help="Number of sample users to create",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        count = options["count"]

        if count < 1:
            self.stdout.write(
                self.style.ERROR("Count must be at least 1.")
            )
            return

        first_names = [
            "Ali", "Sara", "Reza", "Neda", "Amir", "Mina"
        ]
        last_names = [
            "Ahmadi", "Mohammadi", "Karimi", "Hosseini"
        ]

        created = 0
        skipped = 0

        for i in range(count):
            phone = f"0999{i:07d}"

            if User.objects.filter(phone_number=phone).exists():
                skipped += 1
                continue

            user = User.objects.create_user(
                phone_number=phone,
                password="Test@12345",
                role="user",
                is_phone_verified=True,
                is_active=True,
                status="active",
            )

            UserProfile.objects.create(
                user=user,
                first_name=random.choice(first_names),
                last_name=random.choice(last_names),
                gender=random.choice(["male", "female"]),
            )

            created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Finished. Created: {created}, Skipped: {skipped}"
            )
        )