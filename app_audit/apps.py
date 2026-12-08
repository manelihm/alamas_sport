from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "app_audit"
    verbose_name = "Admin Activity Logs"

    def ready(self):
        from . import signals