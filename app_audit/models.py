from django.conf import settings
from django.db import models


class AdminVisitSession(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="admin_visit_sessions",
    )

    session_key = models.CharField(
        max_length=100,
        db_index=True,
    )

    started_at = models.DateTimeField()
    last_activity_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-started_at",)
        verbose_name = "Admin Session"
        verbose_name_plural = "Admin Sessions"
        indexes = [
            models.Index(fields=["user", "-started_at"]),
            models.Index(fields=["ended_at", "last_activity_at"]),
        ]

    def __str__(self):
        return f"Admin session #{self.pk}"


class AuditEvent(models.Model):

    ACTION_CHOICES = [
        ("login", "Login"),
        ("logout", "Logout"),
        ("page_view", "Page View"),
        ("admin_action", "Admin Action"),
        ("create", "Create"),
        ("update", "Update"),
        ("delete", "Delete"),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )

    action = models.CharField(
        max_length=30,
        choices=ACTION_CHOICES,
        db_index=True,
    )

    model_label = models.CharField(
        max_length=150,
        blank=True,
    )

    object_pk = models.CharField(
        max_length=100,
        blank=True,
    )

    object_repr = models.CharField(
        max_length=500,
        blank=True,
    )

    request_path = models.CharField(
        max_length=500,
        blank=True,
    )

    http_method = models.CharField(
        max_length=10,
        blank=True,
    )

    changes = models.JSONField(
        default=dict,
        blank=True,
    )

    details = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Admin Activity"
        verbose_name_plural = "Admin Activities"
        indexes = [
            models.Index(fields=["actor", "-created_at"]),
            models.Index(fields=["action", "-created_at"]),
            models.Index(fields=["model_label", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.actor} - {self.action}"