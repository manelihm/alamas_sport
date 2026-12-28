from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    PermissionsMixin,
    BaseUserManager,
)
from django.utils import timezone


class UserManager(BaseUserManager):

    def create_user(self, phone_number, password=None, **extra_fields):
        if not phone_number:
            raise ValueError("Phone number is required.")

        phone_number = phone_number.strip()

        if not phone_number:
            raise ValueError("Phone number cannot be empty.")

        extra_fields.setdefault("role", "user")
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_phone_verified", False)

        user = self.model(
            phone_number=phone_number,
            **extra_fields,
        )

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        if not password:
            raise ValueError("Superuser password is required.")

        extra_fields["role"] = "super_admin"
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_active"] = True
        extra_fields["is_phone_verified"] = True

        return self.create_user(
            phone_number=phone_number,
            password=password,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("blocked", "Blocked"),
    ]

    ROLE_CHOICES = [
        ("user", "User"),
        ("admin", "Admin"),
        ("super_admin", "Super Admin"),
    ]

    phone_number = models.CharField(
        max_length=20,
        unique=True,
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="user",
    )

    is_phone_verified = models.BooleanField(
        default=False,
    )

    is_active = models.BooleanField(
        default=True,
    )

    is_staff = models.BooleanField(
        default=False,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active",
    )

    date_joined = models.DateTimeField(
        default=timezone.now,
    )

    last_login_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []

    def save(self, *args, **kwargs):
        if self.role == "super_admin":
            self.is_staff = True
            self.is_superuser = True
        elif self.role == "admin":
            self.is_staff = True
            self.is_superuser = False
        else:
            self.is_staff = False
            self.is_superuser = False

        super().save(*args, **kwargs)

    def __str__(self):
        return self.phone_number


class UserProfile(models.Model):

    GENDER_CHOICES = [
        ("male", "Male"),
        ("female", "Female"),
        ("other", "Other"),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    first_name = models.CharField(
        max_length=50,
        blank=True,
    )

    last_name = models.CharField(
        max_length=50,
        blank=True,
    )

    image = models.ImageField(
        upload_to="profile_images/",
        null=True,
        blank=True,
    )

    gender = models.CharField(
        max_length=20,
        choices=GENDER_CHOICES,
        blank=True,
    )

    birth_date = models.DateField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):
        return f"Profile: {self.user.phone_number}"


class PhoneVerification(models.Model):

    PURPOSE_CHOICES = [
        ("register", "Register"),
        ("login", "Login"),
        ("admin_login", "Admin Login"),
        ("password_reset", "Password Reset"),
        ("phone_change", "Phone Change"),
    ]
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="phone_verifications",
    )

    phone = models.CharField(
        max_length=20,
    )

    code_hash = models.CharField(
        max_length=255,
    )

    purpose = models.CharField(
        max_length=30,
        choices=PURPOSE_CHOICES,
    )

    expires_at = models.DateTimeField()

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )
